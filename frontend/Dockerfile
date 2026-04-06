FROM nginx:1.27-alpine

# Remove default config and page
RUN rm /etc/nginx/conf.d/default.conf

# Copy our config and static files
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html

EXPOSE 80
