# Quyền ghi thư mục tạm, filesystem chỉ đọc và chạy container không có quyền root

## 1. Vì sao Nginx cần vùng ghi khi filesystem chỉ đọc?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Khi triển khai trong container, một lựa chọn tăng khả năng bảo vệ là chạy process bằng user không phải root và đặt filesystem gốc ở chế độ chỉ đọc.

Hai thiết lập này làm giảm quyền mà process có thể sử dụng nếu cấu hình Nginx hoặc ứng dụng bị khai thác. Tuy nhiên, Nginx vẫn cần ghi một số dữ liệu trong quá trình phục vụ request. Tùy cấu hình, các dữ liệu đó có thể gồm:

- Request body tạm thời khi client upload dữ liệu lớn.
- Response upstream tạm thời khi proxy buffering phải ghi ra đĩa.
- Cache file nếu bật proxy cache hoặc FastCGI cache.
- PID file và một số file runtime.
- Access log và error log nếu ghi vào file.
- File tạm của FastCGI, uWSGI hoặc SCGI nếu dùng các module tương ứng.

Nếu filesystem gốc bị mount read-only mà các đường dẫn trên vẫn nằm trong filesystem đó, Nginx có thể khởi động thất bại hoặc chỉ lỗi khi xử lý một loại request cụ thể. Một request GET nhỏ vẫn có thể thành công, trong khi upload lớn hoặc response upstream lớn lại trả lỗi vì Nginx không tạo được temporary file.

Giải pháp triển khai là xác định chính xác các đường dẫn cần ghi, gắn writable volume hoặc tmpfs vào những đường dẫn đó, cấp quyền đúng cho UID/GID chạy Nginx và giữ phần filesystem còn lại ở chế độ chỉ đọc.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Liệt kê các đường dẫn Nginx có thể cần ghi khi chạy web server và reverse proxy.
2. Phân biệt client body temporary files, proxy temporary files và cache files.
3. Giải thích ảnh hưởng của read-only root filesystem tới Nginx.
4. Chạy Nginx bằng UID/GID không phải root.
5. Hiểu vì sao directive user không đổi UID khi master process đã chạy non-root.
6. Cấu hình Nginx lắng nghe trên port không đặc quyền.
7. Cấp quyền thư mục theo nguyên tắc least privilege.
8. Chọn tmpfs, emptyDir hoặc persistent volume cho dữ liệu ghi.
9. Cấu hình Docker container với read-only root filesystem.
10. Cấu hình Kubernetes securityContext và writable volumes.
11. Chẩn đoán Permission denied, Read-only file system và No space left on device.
12. Kiểm thử upload, proxy buffering, cache và logging trong môi trường không root.

## 2. Những đường dẫn Nginx có thể cần ghi

Không phải mọi request đều tạo temporary file. Nginx thường giữ dữ liệu nhỏ trong memory buffer; khi dữ liệu vượt ngưỡng hoặc tính năng được bật, nó có thể cần ghi ra filesystem.

| Dữ liệu | Directive hoặc cấu hình | Mục đích | Khi nào có thể cần ghi |
| --- | --- | --- | --- |
| Request body tạm | client_body_temp_path | Lưu body client khi cần buffer ra file | Upload lớn hoặc body không thể giữ hoàn toàn trong memory buffer. |
| Proxy response tạm | proxy_temp_path | Lưu response upstream khi proxy buffering cần temporary file | Response lớn, client đọc chậm hoặc buffer memory không đủ. |
| FastCGI response tạm | fastcgi_temp_path | Lưu response FastCGI tạm | Khi FastCGI buffering cần file tạm. |
| uWSGI response tạm | uwsgi_temp_path | Lưu response uWSGI tạm | Khi uWSGI buffering cần file tạm. |
| SCGI response tạm | scgi_temp_path | Lưu response SCGI tạm | Khi SCGI buffering cần file tạm. |
| Proxy cache | proxy_cache_path | Lưu cache response | Khi bật proxy_cache và cache được ghi. |
| FastCGI cache | fastcgi_cache_path | Lưu cache response FastCGI | Khi bật fastcgi_cache. |
| PID file | pid | Ghi PID của master process | Khi Nginx khởi động hoặc thay đổi process state. |
| Access log | access_log | Ghi request log | Khi request được ghi vào file. |
| Error log | error_log | Ghi lỗi và cảnh báo | Khi log được cấu hình tới file. |
| Static content | root, alias | Đọc file web | Thường chỉ cần quyền đọc; Nginx không cần ghi vào document root để phục vụ static file. |

Các đường dẫn mặc định phụ thuộc package, build và image. Không giả định mọi image đều dùng cùng một vị trí. Xem cấu hình thực tế bằng nginx -T và kiểm tra filesystem của đúng image.

## 3. Request body temporary files

Khi client gửi request body, Nginx có thể giữ dữ liệu trong memory buffer hoặc ghi phần body ra temporary file. Điều này thường gặp với upload file, API nhận payload lớn hoặc request được chuyển tiếp tới upstream.

Directive liên quan:

~~~nginx
http {
    client_body_temp_path /tmp/nginx;
    client_body_buffer_size 128k;
    client_max_body_size 20m;
}
~~~

- client_body_temp_path chỉ định nơi lưu request body tạm.
- client_body_buffer_size điều khiển kích thước buffer dùng để đọc request body.
- client_max_body_size giới hạn kích thước body được chấp nhận.

Khi request body vượt khả năng buffer, Nginx có thể ghi body vào temporary file. Vì vậy, chỉ kiểm thử GET nhỏ là chưa đủ để xác nhận deployment read-only hoạt động.

### 3.1. Tách quyền upload khỏi document root

Không cấp quyền ghi cho thư mục chứa website chỉ vì Nginx cần temporary storage. Ví dụ:

~~~nginx
server {
    root /usr/share/nginx/html;

    client_body_temp_path /tmp/nginx;

    location / {
        try_files $uri $uri/ =404;
    }

    location /upload/ {
        client_max_body_size 20m;
        proxy_pass http://upload_backend;
    }
}
~~~

Document root có thể được mount read-only. Nginx ghi request body vào vùng tạm riêng, sau đó chuyển body tới backend.

Nếu ứng dụng cần lưu file upload lâu dài, backend nên quản lý vùng lưu trữ của nó. Không biến document root của Nginx thành thư mục ghi tùy tiện.

## 4. Proxy temporary files và response buffering

Khi reverse proxy, Nginx có thể đọc response upstream vào buffer trước khi gửi cho client. Nếu response lớn hơn vùng buffer memory, Nginx có thể ghi một phần response ra temporary file.

Directive:

~~~nginx
http {
    proxy_temp_path /tmp/nginx;

    proxy_buffering on;
    proxy_buffer_size 8k;
    proxy_buffers 8 16k;
}
~~~

proxy_buffering on là mặc định. Kích thước buffer và response thực tế quyết định việc Nginx có cần temporary file hay không.

### 4.1. Không tắt buffering chỉ để che lỗi quyền ghi

Có thể cấu hình:

~~~nginx
location /stream/ {
    proxy_buffering off;
    proxy_pass http://stream_backend;
}
~~~

Cách này phù hợp với một số luồng streaming, Server-Sent Events hoặc response cần được chuyển tiếp ngay. Tuy nhiên, tắt buffering có thể giữ kết nối upstream lâu hơn và làm backpressure từ client ảnh hưởng trực tiếp tới backend.

Không tắt buffering toàn hệ thống chỉ để né lỗi permission. Hãy cấp vùng tạm đúng quyền, sau đó chọn buffering theo đặc điểm từng endpoint.

### 4.2. Giới hạn proxy temporary file

Directive proxy_max_temp_file_size có thể giới hạn dung lượng response proxy được ghi vào temporary file. Đặt giá trị 0 sẽ tắt việc ghi response vào proxy temporary file:

~~~nginx
location /api/ {
    proxy_max_temp_file_size 0;
    proxy_pass http://application;
}
~~~

Điều này không tắt mọi loại temporary file của Nginx. Request body vẫn có thể cần client_body_temp_path; FastCGI/uWSGI/SCGI có các temp path riêng; cache cũng cần vùng lưu trữ riêng.

Nếu response buffering vẫn bật nhưng không cho phép ghi proxy temp file, cần đánh giá tác động lên memory buffer, tốc độ client và số kết nối đồng thời.

## 5. Cache cũng là dữ liệu ghi

Nếu bật proxy cache, Nginx cần ghi cache file. Directive proxy_cache_path xác định vùng cache:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2
        keys_zone=app_cache:10m
        max_size=200m
        inactive=30m
        use_temp_path=off;
}
~~~

Trong ví dụ:

- /var/cache/nginx là thư mục cache trên filesystem.
- levels tạo các cấp thư mục con cho cache key.
- keys_zone lưu metadata cache trong shared memory.
- max_size giới hạn kích thước cache theo cấu hình quản lý cache.
- inactive xác định thời gian entry không được truy cập trước khi bị loại.
- use_temp_path=off đặt temporary cache files trực tiếp trong cache directory thay vì một temp path riêng.

Thư mục gốc cache phải tồn tại và worker phải có quyền ghi. Các thư mục con theo levels có thể được Nginx tạo trong quá trình sử dụng.

Nếu container dùng read-only root filesystem, hãy mount writable volume tại /var/cache/nginx hoặc tắt cache nếu workload không cần. Không cấp quyền ghi cho toàn bộ /var/cache hay toàn bộ filesystem.

### 5.1. Cache có cần persistent volume không?

Cache thường có thể được tái tạo từ upstream, vì vậy emptyDir hoặc tmpfs có thể phù hợp nếu mất cache khi container restart là chấp nhận được.

Persistent volume có thể hữu ích khi cache lớn và chi phí warm-up cao, nhưng cần cân nhắc:

- Nhiều Nginx instance có chia sẻ cache path hay không.
- Storage có đủ IOPS và latency không.
- Cơ chế cleanup và max_size.
- Hành vi khi pod chuyển node.
- Quyền sở hữu file trên volume.
- Cache consistency và tác động khi nhiều instance cùng ghi.

Không dùng shared filesystem cho cache chỉ vì muốn giữ cache sau restart. Kiểm thử locking, performance và semantics của storage trước khi chia sẻ giữa nhiều replica.

## 6. Read-only root filesystem thay đổi điều gì?

Khi bật read-only root filesystem, process không thể tạo hoặc sửa file trong filesystem gốc của container. Những đường dẫn như /etc/nginx, /usr/share/nginx/html, /var/cache/nginx, /var/log/nginx và /var/run có thể nằm trên cùng root filesystem tùy image.

Nếu Nginx cần ghi vào một trong các đường dẫn read-only, lỗi có thể xuất hiện khi tạo PID file, ghi access/error log vào file, tạo request body temp file, ghi proxy temp file, ghi cache file hoặc tạo file runtime khác do module/entrypoint yêu cầu.

Read-only rootfs không có nghĩa container không thể ghi ở bất kỳ đâu. Các volume được mount writable vẫn có thể nhận dữ liệu ghi. Thiết kế đúng là giữ image và config read-only, chỉ mount những vùng dữ liệu cần ghi.

### 6.1. Phân biệt ba lỗi filesystem thường gặp

| Thông báo | Mã lỗi thường thấy | Ý nghĩa | Hướng xử lý |
| --- | --- | --- | --- |
| Permission denied | EACCES (13) | User/group không có quyền truy cập hoặc ghi | Kiểm tra UID/GID, mode, ACL, quyền traverse của thư mục cha, SELinux/AppArmor. |
| Read-only file system | EROFS (30) | Filesystem hoặc mount point không cho ghi | Mount writable volume/tmpfs đúng đường dẫn hoặc đổi cấu hình path. |
| No space left on device | ENOSPC (28) | Hết dung lượng hoặc inode/giới hạn volume | Kiểm tra dung lượng, inode, sizeLimit, tmpfs và ephemeral storage. |

Ba lỗi này cần cách xử lý khác nhau. Tăng quyền không giải quyết được filesystem read-only; remount writable không giải quyết được volume đầy; tăng dung lượng không giải quyết được UID/GID sai.

## 7. Chạy Nginx bằng user không phải root

Container có thể chạy Nginx bằng UID/GID không phải 0. User này cần:

- Đọc file cấu hình và certificate.
- Đọc document root hoặc static assets.
- Ghi các temp/cache/runtime path được chỉ định.
- Ghi log nếu log không chuyển ra stdout/stderr.
- Bind các port được phép.

### 7.1. Directive user có vai trò gì?

Trong cấu hình Nginx truyền thống, directive:

~~~nginx
user nginx;
~~~

xác định user/group của worker process khi master process được khởi chạy với quyền superuser.

Nếu master process đã chạy bằng user không phải root, directive user không thể nâng hoặc đổi UID của process. Nginx sẽ bỏ qua chỉ thị này theo cơ chế của nó; worker tiếp tục chạy dưới tài khoản đã khởi chạy master.

Với container chạy non-root, thường bỏ directive user để tránh hiểu nhầm rằng nó sẽ chuyển worker sang một tài khoản khác.

### 7.2. Kiểm tra UID/GID thực tế

Không suy luận UID từ tên user trong Dockerfile hoặc tài liệu image. Kiểm tra trong container:

~~~bash
id
ps -o user,group,pid,comm -C nginx
~~~

Nếu image không có lệnh ps, có thể kiểm tra /proc hoặc dùng công cụ của runtime trên host.

UID/GID của process phải khớp với quyền trên volume. Một image dùng user nginx có thể có UID khác giữa các bản build hoặc distro.

### 7.3. Non-root process khác rootless container engine

Hai khái niệm thường bị nhầm:

- **Non-root process trong container**: Nginx chạy bằng UID khác 0 bên trong container. Docker Engine hoặc container runtime trên host vẫn có thể do root quản lý.
- **Rootless Docker**: Docker daemon và container chạy trong user namespace dưới tài khoản thường, không cần daemon có quyền root trên host.

Rootless Docker bổ sung một lớp giảm quyền ở host, nhưng không thay thế việc đặt USER non-root trong image và cấp quyền volume đúng cho process. Ngược lại, chạy process non-root trong container không có nghĩa Docker daemon cũng rootless.

### 7.4. Chuẩn bị quyền ở thời điểm build image

Nếu thư mục được tạo trong image và không bị volume mount che phủ, có thể chuẩn bị owner tại build time:

~~~dockerfile
FROM nginx:stable

RUN mkdir -p /tmp/nginx /var/cache/nginx \
    && chown -R 10001:10001 /tmp/nginx /var/cache/nginx

COPY nginx.conf /etc/nginx/nginx.conf

USER 10001:10001

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
~~~

Ví dụ dùng UID/GID 10001. Hãy kiểm tra image nền và thư mục cần thiết trước khi áp dụng.

Lưu ý: nếu runtime mount volume lên /tmp/nginx hoặc /var/cache/nginx, nội dung và owner đã chuẩn bị trong image tại đường dẫn đó sẽ bị volume che khuất. Quyền của volume phải được thiết lập riêng bằng tùy chọn runtime, fsGroup, CSI driver hoặc cơ chế phù hợp.

## 8. Port không đặc quyền khi chạy non-root

Trên Linux, bind port dưới 1024 thường cần quyền đặc biệt hoặc capability phù hợp. Một process non-root không có capability đó có thể không bind được port 80 hoặc 443.

Một cách triển khai phổ biến là để Nginx trong container lắng nghe port cao:

~~~nginx
server {
    listen 8080;
    server_name _;
    
    location / {
        proxy_pass http://application;
    }
}
~~~

Sau đó map port public/Service tới port container:

~~~text
Client
  |
  v
Host port 80 / 443 hoặc Kubernetes Service port 80
  |
  v
Container Nginx port 8080
  |
  v
Application upstream
~~~

Docker có thể publish host port 80 tới container port 8080 mà process trong container vẫn chỉ bind port 8080:

~~~bash
docker run -p 80:8080 nginx-image
~~~

Kubernetes Service có thể dùng port 80 và targetPort 8080.

Nếu Nginx trực tiếp terminate TLS trong container, có thể dùng port 8443 và mount certificate/key ở chế độ read-only. Không cần chạy master process bằng root chỉ để bind port thấp nếu kiến trúc cho phép dùng port cao hoặc một lớp ingress/load balancer phía trước.

### 8.1. Capability NET_BIND_SERVICE

Một lựa chọn khác là cấp capability NET_BIND_SERVICE để process non-root bind port thấp. Tuy nhiên, nếu dùng port 8080/8443 và lớp mạng bên ngoài thực hiện port mapping, thường không cần capability này.

Chỉ cấp capability khi yêu cầu triển khai thực sự cần. Không thêm toàn bộ Linux capabilities hoặc chạy privileged container để giải quyết một vấn đề bind port đơn giản.

## 9. Thiết kế vùng writable tối thiểu

Một layout tham khảo:

~~~text
Container root filesystem (read-only)
|
+-- /etc/nginx/              config, read-only
+-- /usr/share/nginx/html/   static content, read-only
+-- /usr/sbin/nginx          binary, read-only
|
+-- /tmp/nginx/              writable tmpfs/emptyDir
|   +-- nginx.pid and temporary files
|
+-- /var/cache/nginx/        writable volume nếu bật cache
|
+-- /dev/stdout              access log
+-- stderr                  error log
~~~

Không phải mọi deployment đều cần tất cả thư mục. Chỉ tạo và mount những path mà cấu hình thực sự sử dụng.

### 9.1. Dùng một tmpfs cho dữ liệu tạm

Ví dụ cấu hình:

~~~nginx
pid /tmp/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    access_log /dev/stdout;

    client_body_temp_path /tmp/nginx;
    proxy_temp_path /tmp/nginx;
    fastcgi_temp_path /tmp/nginx;
    uwsgi_temp_path /tmp/nginx;
    scgi_temp_path /tmp/nginx;

    server {
        listen 8080;
        server_name _;

        location / {
            proxy_pass http://application;
        }
    }
}
~~~

Trong ví dụ, các loại temporary file dùng chung một thư mục writable. Có thể tách thành các thư mục con nếu cần phân tích dung lượng hoặc áp dụng giới hạn riêng, nhưng phải bảo đảm các thư mục gốc đã tồn tại và có quyền truy cập phù hợp. Nếu volume được mount lên /tmp/nginx, nó che khuất các thư mục con đã tạo trong image; hãy tạo các thư mục con sau khi mount hoặc dùng một thư mục gốc chung như ví dụ.

/tmp/nginx là vùng tạm, không phải nơi lưu dữ liệu nghiệp vụ lâu dài.

### 9.2. Log ra stdout/stderr

Trong container, có thể chuyển access log và error log tới output stream:

~~~nginx
access_log /dev/stdout;
error_log stderr warn;
~~~

Container runtime hoặc nền tảng orchestration có thể thu thập output này. Cần cấu hình retention/rotation ở lớp logging platform.

Nếu dùng format riêng, khai báo log_format trong http rồi tham chiếu tên format ở access_log. Không ghi token, cookie, Authorization hoặc request body nhạy cảm vào stdout chỉ vì log được gửi tới hệ thống tập trung.

## 10. Chọn tmpfs, emptyDir hay persistent volume

| Loại vùng ghi | Đặc điểm | Phù hợp với | Rủi ro/cần kiểm tra |
| --- | --- | --- | --- |
| tmpfs | Dữ liệu nằm trong memory, mất khi container/pod kết thúc | PID, request body/temp nhỏ, dữ liệu tạm cần tốc độ cao | Dùng memory của node/container; có giới hạn kích thước và có thể gây memory pressure. |
| Docker writable volume | Tách dữ liệu ghi khỏi image layer | Cache hoặc dữ liệu tạm cần sống qua vòng đời container | Cần quản lý owner, mount path, dung lượng và cleanup. |
| Kubernetes emptyDir | Volume tạm theo vòng đời Pod | Temp files, cache có thể tái tạo | Pod bị xóa thì dữ liệu mất; disk-backed dùng ephemeral storage của node. |
| Kubernetes emptyDir medium Memory | emptyDir được hỗ trợ bởi tmpfs | Dữ liệu tạm nhỏ và cần tránh ghi vào node filesystem | Dung lượng được tính vào memory của Pod; cần sizeLimit và memory limit phù hợp. |
| PersistentVolumeClaim | Storage có vòng đời độc lập với Pod | Cache cần giữ qua restart hoặc dữ liệu được thiết kế để lưu bền | Cần quản lý performance, access mode, quyền và hành vi khi nhiều replica dùng chung. |
| HostPath | Mount đường dẫn trực tiếp từ node | Một số workload node-specific có kiểm soát | Rủi ro bảo mật và phụ thuộc node; tránh dùng làm mặc định cho temp/cache. |

### 10.1. Temp files nên có giới hạn

Nếu request body hoặc response lớn được ghi vào tmpfs, dung lượng đó tiêu thụ memory. Nếu dùng disk-backed emptyDir, dữ liệu tiêu thụ ephemeral storage của node.

Thiết lập sizeLimit và theo dõi dung lượng. Cân nhắc giới hạn upload, concurrency và buffering để một nhóm request không chiếm hết vùng tạm.

### 10.2. Không dùng tmpfs cho dữ liệu cần giữ lâu dài

tmpfs bị mất khi container/pod kết thúc. Không lưu upload nghiệp vụ, nội dung website cần giữ hoặc dữ liệu ứng dụng lâu dài trong vùng này. Chuyển dữ liệu đó tới backend storage phù hợp.

## 11. Cấu hình Nginx mẫu cho read-only root filesystem

Ví dụ sau giả định Nginx chạy với UID/GID non-root, lắng nghe port 8080 và dùng các mount point writable đã được cấp quyền.

~~~nginx
pid /tmp/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    log_format main
        '$remote_addr [$time_iso8601] '
        '"$request_method $uri" $status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    access_log /dev/stdout main;

            client_body_temp_path /tmp/nginx;
            proxy_temp_path /tmp/nginx;

    upstream application {
        server app:8080;
    }

    server {
        listen 8080;
        server_name _;

        client_max_body_size 10m;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_pass http://application;
        }
    }
}
~~~

Nếu bật FastCGI, uWSGI hoặc SCGI, khai báo temp path tương ứng. Nếu bật proxy cache, thêm proxy_cache_path trỏ tới volume writable.

Cấu hình này không yêu cầu ghi vào /etc/nginx hoặc document root khi Nginx đang chạy. Những đường dẫn cần ghi được tập trung trong /tmp/nginx; log được chuyển ra stdout/stderr.

## 12. Docker: chạy read-only và non-root

### 12.1. Dockerfile tham khảo

~~~dockerfile
FROM nginx:stable

RUN mkdir -p /tmp/nginx /var/cache/nginx \
    && chown -R 10001:10001 /tmp/nginx /var/cache/nginx

COPY nginx.conf /etc/nginx/nginx.conf

USER 10001:10001

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
~~~

Cấu hình nginx.conf phải dùng port 8080 và các path writable đã thống nhất. Nếu image nền có entrypoint yêu cầu ghi vào /var/run hoặc sửa file cấu hình khi startup, cần điều chỉnh entrypoint hoặc dùng image đã được chuẩn bị cho non-root.

### 12.2. Chạy container

Ví dụ trên Docker Engine Linux:

~~~bash
docker run --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --tmpfs /tmp/nginx:rw,noexec,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  --tmpfs /var/cache/nginx:rw,noexec,nosuid,nodev,size=256m,uid=10001,gid=10001,mode=0700 \
  -p 8080:8080 \
  nginx-nonroot:lab
~~~

Directive EXPOSE trong Dockerfile chỉ khai báo port dự kiến của image; nó không tự publish port ra host. Việc publish được thực hiện bằng -p hoặc cấu hình network/service của nền tảng. Với Docker rootless, khả năng publish host port thấp còn phụ thuộc cấu hình runtime và host.

Ý nghĩa:

- --read-only khóa filesystem gốc của container.
- --cap-drop=ALL loại bỏ Linux capabilities không cần thiết.
- no-new-privileges ngăn process nhận thêm privilege qua exec.
- --tmpfs cấp vùng ghi tạm với owner là UID/GID 10001.
- -p 8080:8080 publish port container không đặc quyền.

Nếu không dùng proxy cache, có thể bỏ mount /var/cache/nginx. Nếu dùng cache, phải cấu hình proxy_cache_path vào đúng mount point.

Tùy chọn tmpfs và UID/GID cần được kiểm tra trên Docker Engine/OS mục tiêu. Không sao chép nguyên lệnh này sang nền tảng không hỗ trợ cùng cú pháp mount.

### 12.3. Kiểm tra user và filesystem

~~~bash
docker exec <container_name> id
docker exec <container_name> nginx -t
docker exec <container_name> sh -c 'touch /tmp/nginx/write-test'
docker exec <container_name> sh -c 'touch /etc/nginx/read-only-test'
~~~

Kết quả mong đợi:

- id hiển thị UID/GID non-root.
- nginx -t thành công.
- Tạo file trong /tmp/nginx thành công.
- Tạo file trong /etc/nginx thất bại vì root filesystem read-only.

Xóa file thử nghiệm sau khi kiểm tra nếu nó được tạo thành công.

## 13. Kubernetes: readOnlyRootFilesystem và writable emptyDir

Kubernetes cho phép đặt securityContext ở cấp Pod và container. Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge
spec:
  replicas: 2
  selector:
    matchLabels:
      app: nginx-edge
  template:
    metadata:
      labels:
        app: nginx-edge
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: nginx
          image: registry.example.com/nginx-nonroot:stable
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: nginx-tmp
              mountPath: /tmp/nginx
            - name: nginx-cache
              mountPath: /var/cache/nginx
      volumes:
        - name: nginx-tmp
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
        - name: nginx-cache
          emptyDir:
            sizeLimit: 256Mi
~~~

Các điểm cần hiểu:

- runAsNonRoot yêu cầu container chạy bằng user không phải root.
- runAsUser và runAsGroup xác định UID/GID process.
- fsGroup cung cấp group bổ sung cho volume trong các trường hợp Kubernetes/storage driver hỗ trợ.
- fsGroupChangePolicy điều khiển cách Kubernetes xử lý quyền volume theo điều kiện.
- readOnlyRootFilesystem khóa filesystem gốc của container.
- emptyDir tạo vùng ghi có vòng đời gắn với Pod.
- medium: Memory tạo vùng emptyDir dựa trên tmpfs.
- sizeLimit giới hạn dung lượng volume theo cấu hình.

Trong ví dụ, /tmp/nginx là vùng tmpfs dành cho temporary files và PID; /var/cache/nginx là vùng cache disk-backed có thể tái tạo. Nếu không dùng cache, bỏ volume và path tương ứng.

### 13.1. Service map port ngoài vào port container

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-edge
spec:
  selector:
    app: nginx-edge
  ports:
    - name: http
      port: 80
      targetPort: 8080
  type: ClusterIP
~~~

Client trong cluster truy cập Service port 80; Pod Nginx chỉ bind port 8080. Ingress hoặc load balancer có thể kết nối tới Service theo kiến trúc triển khai.

### 13.2. fsGroup không giải quyết mọi storage driver

Kubernetes có thể thay đổi ownership/permission của volume theo fsGroup, nhưng hành vi phụ thuộc volume type và CSI driver. Một số storage backend có thể không hỗ trợ hoặc xử lý khác.

Nếu Nginx vẫn gặp Permission denied:

1. Xác định UID/GID thực tế trong container.
2. Kiểm tra mount point và owner/group sau khi Pod chạy.
3. Kiểm tra storage driver có hỗ trợ fsGroup không.
4. Kiểm tra ACL và SELinux label nếu cluster bật SELinux.
5. Dùng cơ chế cấp quyền được cluster cho phép.

Không thêm initContainer chạy root hoặc privileged chỉ để sửa quyền nếu cluster policy không cho phép. Hãy dùng securityContext và cơ chế quyền của volume trước.

## 14. User tùy ý và môi trường OpenShift

Một số nền tảng như OpenShift có thể cấp UID ngẫu nhiên cho container thay vì dùng UID cố định trong image. Trong trường hợp đó:

- Không giả định process luôn chạy bằng UID 10001.
- Không chỉ chown một thư mục cho một UID cố định nếu nền tảng dùng arbitrary UID.
- Có thể dùng group được nền tảng cấp và quyền group-write phù hợp theo policy.
- Xác minh owner, group và mode trên volume tại runtime.
- Không dùng chmod 777 cho mọi đường dẫn để né lỗi.

Nếu image cần tương thích arbitrary UID, thiết kế thư mục và group permission theo hướng dẫn của nền tảng. Không mặc định group 0 luôn an toàn hoặc phù hợp trên mọi cluster.

## 15. SELinux, AppArmor và quyền truy cập volume

Ngay cả khi mode hiển thị là 0770 và UID/GID có vẻ đúng, SELinux hoặc AppArmor vẫn có thể chặn truy cập.

Các dấu hiệu:

- Nginx báo Permission denied dù file owner/mode hợp lệ.
- Cùng image chạy được trên một node nhưng lỗi ở node khác.
- Volume mount hoạt động trong môi trường dev nhưng thất bại trên cluster production.
- Audit log của host ghi denial liên quan container process hoặc mount path.

Kiểm tra policy và label trên host/cluster. Với Docker trên SELinux host, volume bind mount có thể cần label phù hợp theo chính sách, ví dụ tùy chọn :Z hoặc :z trong môi trường hỗ trợ. Không tắt SELinux/AppArmor để khắc phục tạm thời.

## 16. Quyền thư mục: cần quyền traverse trên mọi thư mục cha

Để process ghi file tại /tmp/nginx/client_body, process cần quyền phù hợp trên từng thư mục trong đường dẫn:

- Quyền execute/traverse trên các thư mục cha.
- Quyền ghi và execute trên thư mục đích nếu cần tạo file.
- Quyền đọc/ghi file hiện có theo thao tác.
- Quyền truy cập do ACL/SELinux/AppArmor cho phép.

Ví dụ:

~~~bash
id
namei -l /tmp/nginx/client_body
stat -c '%A %U:%G %n' /tmp/nginx
stat -c '%A %U:%G %n' /var/cache/nginx
~~~

Không chỉ kiểm tra file cuối cùng. Nếu /tmp/nginx có quyền 0700 nhưng thuộc user khác, worker không thể traverse dù thư mục con có quyền rộng hơn.

### 16.1. Ví dụ quyền thư mục

Một thư mục riêng cho UID/GID 10001 có thể dùng mode 0700:

~~~bash
install -d -o 10001 -g 10001 -m 0700 /tmp/nginx
~~~

Lệnh trên cần quyền tạo/chown ở môi trường chạy. Trong image build, thực hiện trước USER. Với volume runtime, dùng tùy chọn volume hoặc fsGroup thay vì giả định container non-root có thể chown.

Nếu nhiều process cần cùng ghi qua group, có thể dùng group ownership và mode 0770/2770 theo policy. Chỉ cấp group access cho nhóm cần thiết.

## 17. Chẩn đoán lỗi ghi temporary file

Một số thông báo thường gặp trong error log:

~~~text
open() "/tmp/nginx/client_body/0000000001" failed (13: Permission denied)
~~~

~~~text
open() "/tmp/nginx/proxy_temp/0000000002" failed (30: Read-only file system)
~~~

~~~text
writev() failed (28: No space left on device)
~~~

### 17.1. Permission denied

Kiểm tra:

1. UID/GID của master và worker.
2. Owner/group/mode của thư mục temp.
3. Quyền traverse trên mọi thư mục cha.
4. fsGroup hoặc volume permission.
5. ACL, SELinux và AppArmor.
6. Volume có bị mount read-only riêng hay không.

### 17.2. Read-only file system

Kiểm tra:

~~~bash
findmnt -T /tmp/nginx
mount
~~~

Xác nhận mount point có writable không. Nếu root filesystem read-only, gắn volume/tmpfs vào đúng path hoặc đổi path trong Nginx sang vùng writable đã thiết kế.

Không remount toàn bộ root filesystem thành read-write chỉ để sửa một thư mục tạm.

### 17.3. No space left on device

Kiểm tra:

~~~bash
df -h
df -i
du -sh /tmp/nginx /var/cache/nginx
~~~

- df -h kiểm tra dung lượng filesystem.
- df -i kiểm tra inode.
- du -sh kiểm tra dung lượng các thư mục được chỉ định.

Với Kubernetes, kiểm tra sizeLimit của emptyDir, Pod memory limit nếu dùng tmpfs, ephemeral-storage request/limit và dung lượng node. Với Docker, kiểm tra tmpfs size, writable volume và dung lượng host.

### 17.4. Tại sao lỗi chỉ xuất hiện với upload hoặc response lớn?

Request nhỏ có thể nằm hoàn toàn trong memory buffer. Khi body/response lớn hơn ngưỡng, Nginx bắt đầu dùng temporary file. Do đó, health check và GET đơn giản không đủ để kiểm thử mọi đường ghi.

Hãy tạo bài test upload vượt client_body_buffer_size và response upstream lớn hơn proxy buffers, sau đó kiểm tra log và filesystem.

## 18. Các lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Container thoát ngay sau khi start | PID file hoặc log path không ghi được | Chuyển PID sang writable path; log ra stdout/stderr. |
| nginx -t báo permission denied | Config, certificate hoặc thư mục tham chiếu không đọc được | Mount config/secret read-only và cấp quyền đọc đúng UID/GID. |
| GET nhỏ chạy, upload lớn thất bại | client_body_temp_path nằm trên rootfs read-only hoặc không có quyền | Mount writable temp volume và kiểm tra body size. |
| Response lớn trả 502/500 | Proxy temp path không ghi được hoặc filesystem đầy | Kiểm tra error log, proxy_temp_path, buffer và dung lượng. |
| Cache không ghi được | proxy_cache_path trỏ tới directory read-only | Mount writable cache volume và cấp quyền. |
| Port 80 bind thất bại | Non-root process không có quyền bind port thấp | Dùng 8080 hoặc cấp đúng NET_BIND_SERVICE khi thật sự cần. |
| user directive không đổi worker UID | Master đã chạy non-root | Đặt USER/runtime securityContext đúng từ đầu. |
| Volume mount làm mất owner đã chown trong image | Mount che nội dung/metadata của directory image | Cấp quyền volume qua fsGroup/runtime mount options. |
| Chạy được Docker nhưng lỗi Kubernetes | UID, fsGroup, CSI, SELinux hoặc mount options khác nhau | Kiểm tra identity và mount thực tế trong Pod. |
| tmpfs đầy dù node còn disk | tmpfs bị giới hạn hoặc memory pressure | Tăng sizeLimit có kiểm soát, giảm buffering/concurrency hoặc dùng disk-backed emptyDir. |
| Pod bị OOM sau upload lớn | Request body temp trên memory emptyDir tiêu thụ memory | Chọn disk-backed emptyDir hoặc giảm size/concurrency và đặt memory limit phù hợp. |
| Không thấy log file | Log đã chuyển sang stdout/stderr | Dùng docker logs hoặc hệ thống thu thập log của cluster. |
| SELinux chặn dù mode đúng | Security label không cho container ghi | Điều chỉnh volume label/policy theo quản trị nền tảng. |
| Nginx ghi vào root filesystem ngoài dự kiến | Một path mặc định chưa được đổi | Kiểm tra nginx -T, pid, cache, temp và log path. |

## 19. Lab A: chạy Nginx non-root với root filesystem chỉ đọc

### 19.1. Mục tiêu

- Chạy process bằng UID/GID 10001.
- Đặt root filesystem ở chế độ read-only.
- Chỉ cho phép ghi vào /tmp/nginx; thêm cache volume nếu cấu hình bật proxy cache.
- Ghi access log ra stdout và error log ra stderr.
- Xác nhận GET, upload và proxy response hoạt động.

### 19.2. Cấu hình Nginx

~~~nginx
pid /tmp/nginx/nginx.pid;
error_log stderr warn;

events {
    worker_connections 1024;
}

http {
    log_format lab
        'client=$remote_addr '
        'uri=$uri '
        'status=$status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    access_log /dev/stdout lab;

    client_body_temp_path /tmp/nginx;
    proxy_temp_path /tmp/nginx;

    upstream app {
        server application:8080;
    }

    server {
        listen 8080;
        server_name _;

        client_max_body_size 10m;

        location / {
            proxy_pass http://app;
        }
    }
}
~~~

### 19.3. Build image

~~~dockerfile
FROM nginx:stable

RUN mkdir -p /tmp/nginx /var/cache/nginx \
    && chown -R 10001:10001 /tmp/nginx /var/cache/nginx

COPY nginx.conf /etc/nginx/nginx.conf

USER 10001:10001

EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
~~~

Build:

~~~bash
docker build -t nginx-nonroot:lab .
~~~

### 19.4. Run container read-only

~~~bash
docker run --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --tmpfs /tmp/nginx:rw,noexec,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  -p 8080:8080 \
  nginx-nonroot:lab
~~~

Nếu image bật proxy cache, thêm writable mount cho cache path tương ứng. Ví dụ này chưa bật cache nên không cần mount cache volume trong lệnh run.

### 19.5. Kiểm tra

~~~bash
docker ps
docker logs <container_name>
docker exec <container_name> id
docker exec <container_name> nginx -t
~~~

Gửi request nhỏ và upload body lớn hơn buffer:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i -X POST --data-binary @sample.bin http://127.0.0.1:8080/upload/
~~~

Backend lab cần có endpoint upload. Kiểm tra Nginx log và backend log để xác nhận request được chuyển tiếp.

## 20. Lab B: mô phỏng lỗi permission và read-only

### 20.1. Tạo thư mục thử nghiệm

Trong môi trường Linux lab có quyền quản trị, tạo vùng tạm và gán owner:

~~~bash
sudo install -d -o 10001 -g 10001 -m 0700 /srv/nginx-lab/tmp
~~~

Chạy container hoặc process với UID 10001 và cấu hình temp path vào thư mục này.

### 20.2. Tạo tình huống Permission denied

Thay owner hoặc mode của thư mục để UID 10001 không thể ghi. Gửi upload lớn hơn client_body_buffer_size.

Quan sát error log, sau đó khôi phục owner/mode đúng. Không dùng chmod 777 làm cách sửa cuối cùng.

### 20.3. Tạo tình huống Read-only

Mount thư mục thử nghiệm read-only hoặc đặt root filesystem read-only nhưng không cấp volume writable cho temp path. Gửi request cần tạo temp file.

Quan sát thông báo Read-only file system. Sau đó mount writable volume đúng vào path và thử lại.

### 20.4. Tạo tình huống hết dung lượng

Trong một tmpfs lab có size nhỏ, tạo tải ghi có kiểm soát hoặc dùng file test để chiếm dung lượng. Quan sát No space left on device, rồi dọn dữ liệu và kiểm tra lại.

Không thực hiện thử nghiệm hết dung lượng trên host hoặc filesystem production.

## 21. Lab C: triển khai Kubernetes với readOnlyRootFilesystem

### 21.1. Mục tiêu

- Pod chạy non-root.
- Root filesystem chỉ đọc.
- Temporary files dùng memory-backed emptyDir.
- Cache dùng disk-backed emptyDir.
- Service bên ngoài dùng port 80, container lắng nghe 8080.

### 21.2. Manifest tham khảo

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-edge-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: nginx-edge-lab
  template:
    metadata:
      labels:
        app: nginx-edge-lab
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: nginx
          image: nginx-nonroot:lab
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: nginx-tmp
              mountPath: /tmp/nginx
            - name: nginx-cache
              mountPath: /var/cache/nginx
      volumes:
        - name: nginx-tmp
          emptyDir:
            medium: Memory
            sizeLimit: 64Mi
        - name: nginx-cache
          emptyDir:
            sizeLimit: 128Mi
~~~

Nếu cấu hình Nginx không dùng cache, có thể bỏ volume nginx-cache. Nếu có proxy_cache_path, bảo đảm directory được mount và writable.

### 21.3. Service map port ngoài vào port container

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-edge-lab
spec:
  selector:
    app: nginx-edge-lab
  ports:
    - port: 80
      targetPort: 8080
  type: ClusterIP
~~~

### 21.4. Áp dụng và kiểm tra

~~~bash
kubectl apply -f nginx-edge-lab.yaml
kubectl get pods -l app=nginx-edge-lab
kubectl describe pod -l app=nginx-edge-lab
kubectl logs -l app=nginx-edge-lab
~~~

Kiểm tra process identity và quyền volume:

~~~bash
kubectl exec deploy/nginx-edge-lab -- id
kubectl exec deploy/nginx-edge-lab -- nginx -t
kubectl exec deploy/nginx-edge-lab -- sh -c 'touch /tmp/nginx/permission-test'
~~~

Thử tạo file dưới /etc/nginx; thao tác cần thất bại do root filesystem read-only. Xóa file permission-test sau khi kiểm tra.

### 21.5. Quan sát khi upload

Gửi request upload qua Service/Ingress với body lớn hơn client_body_buffer_size. Theo dõi Pod log, error log, dung lượng tmpfs, memory usage của Pod, status response và backend có nhận đủ request hay không.

Nếu Pod bị OOM hoặc tmpfs đầy, đánh giá lại medium, sizeLimit, memory limit, client_max_body_size và concurrency.

## 22. Checklist trước production

### Process và port

- Xác minh Nginx thực sự chạy với UID/GID non-root.
- Bỏ hoặc hiểu đúng tác dụng của directive user.
- Dùng port không đặc quyền nếu không cần bind 80/443 trực tiếp.
- Drop Linux capabilities không cần thiết.
- Tắt privilege escalation.
- Không chạy container privileged chỉ để giải quyết quyền ghi.

### Filesystem và temporary paths

- Liệt kê client_body_temp_path, proxy_temp_path và các temp path module đang dùng.
- Xác định PID path và log path.
- Nếu bật cache, xác định cache path và quyền ghi.
- Giữ config, binary, certificate và static document root read-only.
- Chỉ mount writable volume vào các path cần ghi.
- Cấp quyền UID/GID và group đúng với runtime identity.
- Kiểm tra quyền traverse trên thư mục cha.
- Không dùng chmod 777 như giải pháp mặc định.

### Dung lượng và vận hành

- Đặt sizeLimit cho tmpfs/emptyDir phù hợp.
- Theo dõi disk, inode, memory và ephemeral storage.
- Kiểm thử upload lớn và response upstream lớn.
- Có cleanup/rotation cho cache và log.
- Log ra stdout/stderr nếu dùng container log collector.
- Không ghi dữ liệu nhạy cảm vào log.
- Xác minh behavior khi container/pod restart.
- Có rollback nếu volume permission hoặc rootfs policy làm service không khởi động.

### Kubernetes và platform

- Dùng runAsNonRoot, runAsUser, runAsGroup và fsGroup phù hợp.
- Xác minh CSI driver hỗ trợ fsGroup/permission semantics.
- Không giả định arbitrary UID giống UID trong Dockerfile.
- Kiểm tra SELinux/AppArmor policy.
- Tránh hostPath nếu không có yêu cầu rõ.
- Đảm bảo Pod memory limit đủ cho memory-backed emptyDir.
- Kiểm tra Service targetPort khớp port Nginx thực sự lắng nghe.

## 23. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Liệt kê write paths

Một Nginx reverse proxy nhận upload, proxy response buffering, ghi access log và bật proxy cache. Liệt kê các đường dẫn có thể cần ghi và đề xuất mount point riêng.

### Bài 2. Permission denied

Error log ghi open() failed (13: Permission denied) tại client body temp path. Hãy mô tả cách kiểm tra UID/GID, owner/mode, quyền thư mục cha, fsGroup và SELinux.

### Bài 3. Read-only file system

Một container khởi động được nhưng upload lớn thất bại với EROFS. Vì sao GET nhỏ vẫn thành công? Đề xuất cấu hình temp path và writable volume.

### Bài 4. Chạy non-root

Giải thích vì sao directive user nginx không chuyển worker sang user nginx khi master process đã chạy bằng UID 10001. Nêu cách kiểm tra identity thực tế.

### Bài 5. Port 80

Một container non-root không bind được port 80. Đề xuất kiến trúc dùng port 8080 trong container và port 80 ở Docker host hoặc Kubernetes Service.

### Bài 6. tmpfs hay emptyDir?

So sánh memory-backed emptyDir và disk-backed emptyDir cho request body temp. Phân tích ảnh hưởng lên memory limit, ephemeral storage và hành vi khi Pod bị xóa.

### Bài 7. Proxy buffering

Một response lớn gây lỗi ghi proxy temp file. Hãy nêu cách kiểm tra proxy_temp_path, proxy buffers và proxy_max_temp_file_size. Vì sao không nên tắt proxy_buffering trên toàn hệ thống?

### Bài 8. Cache path

Nginx bật proxy_cache nhưng báo Permission denied khi ghi cache. Hãy thiết kế volume và quyền cho proxy_cache_path.

### Bài 9. Kubernetes fsGroup

Một Pod dùng runAsUser 10001 và fsGroup 10001 nhưng vẫn không ghi được PVC. Nêu các yếu tố storage driver, ACL, SELinux và volume mount cần xác minh.

### Bài 10. Production hardening

Thiết kế một deployment Nginx có read-only rootfs, non-root, capabilities drop ALL, tmpfs cho temp, cache volume, log stdout/stderr và port 8080. Nêu các test bắt buộc trước khi rollout.

### Câu hỏi tự kiểm tra

1. Nginx cần temporary files trong những trường hợp nào?
2. client_body_temp_path lưu loại dữ liệu gì?
3. proxy_temp_path khác proxy_cache_path ra sao?
4. Khi nào FastCGI/uWSGI/SCGI temp path được dùng?
5. Read-only root filesystem ảnh hưởng PID file như thế nào?
6. Vì sao log ra stdout/stderr hữu ích trong container?
7. Directive user có tác dụng gì khi master process chạy root?
8. Điều gì xảy ra với user directive khi master process chạy non-root?
9. Vì sao port 8080 thường phù hợp cho container non-root?
10. NET_BIND_SERVICE dùng để làm gì?
11. Tại sao không nên cấp toàn bộ capabilities?
12. UID/GID trong image có nhất thiết giống runtime UID/GID không?
13. Volume mount có thể che owner đã tạo ở image build như thế nào?
14. fsGroup có vai trò gì?
15. fsGroup có hoạt động giống nhau với mọi CSI driver không?
16. tmpfs dùng loại tài nguyên nào?
17. emptyDir tồn tại trong vòng đời nào?
18. Khi nào nên dùng persistent volume cho cache?
19. EACCES, EROFS và ENOSPC khác nhau ra sao?
20. Vì sao cần quyền execute trên thư mục cha?
21. Tại sao GET nhỏ không đủ kiểm thử temp storage?
22. proxy_buffering off có tác động nào lên backend?
23. proxy_max_temp_file_size 0 có tắt mọi temporary files không?
24. Vì sao không nên lưu dữ liệu upload lâu dài trong tmpfs?
25. Cần theo dõi những metric nào cho temp volume?
26. Khi nào SELinux có thể chặn dù mode file đúng?
27. Tại sao không nên dùng chmod 777 để sửa permission?
28. Khi nào nên dùng read-only mount cho certificate và config?
29. Cần kiểm tra điều gì khi Docker chạy được nhưng Kubernetes thất bại?
30. Những đường dẫn nào cần rà soát bằng nginx -T trước production?

## 24. Kiến thức cần ghi nhớ

- Nginx có thể cần ghi request body temp, proxy/FastCGI/uWSGI/SCGI temp, cache, PID và log file.
- GET nhỏ thành công không chứng minh temporary storage đã hoạt động; phải kiểm thử upload và response đủ lớn để kích hoạt file buffering.
- Read-only root filesystem vẫn có thể dùng writable volume/tmpfs tại những mount point được chọn.
- Chạy Nginx non-root yêu cầu UID/GID có quyền đọc config/certificate/static content và ghi đúng các vùng temp/cache/runtime.
- Directive user chỉ điều chỉnh worker credentials khi master có quyền superuser; khi master đã non-root, process chạy dưới identity hiện tại.
- Container non-root thường nên bind port 8080/8443; Docker/Kubernetes map port ngoài vào port container.
- Không cần cấp NET_BIND_SERVICE nếu dùng port cao; drop capabilities không cần thiết.
- Volume mount có thể che nội dung và owner đã chuẩn bị trong image, vì vậy phải kiểm tra quyền volume ở runtime.
- tmpfs dùng memory và mất khi container/pod kết thúc; disk-backed emptyDir dùng ephemeral storage và cũng mất theo Pod.
- fsGroup có thể hỗ trợ quyền volume nhưng phụ thuộc volume type và storage driver.
- EACCES là lỗi quyền, EROFS là filesystem read-only, ENOSPC là hết dung lượng hoặc inode; mỗi lỗi có hướng xử lý khác nhau.
- Không dùng chmod 777, privileged container hoặc remount toàn bộ rootfs read-write chỉ để xử lý một path.
- Proxy buffering, cache và upload cần được kiểm thử cùng dung lượng temp, concurrency, memory limit và storage quota.
- Trước production, kiểm tra nginx -T, UID/GID, mount permissions, temp/cache/PID/log paths, port, capabilities và hành vi khi restart.

### Tài liệu chính thức để đối chiếu

- Nginx — Core module (user, pid, error_log): https://nginx.org/en/docs/ngx_core_module.html
- Nginx — HTTP Core module (client_body_temp_path, client_max_body_size): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — Proxy module (proxy_temp_path, buffering, temporary files): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — FastCGI module: https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html
- Nginx — uWSGI module: https://nginx.org/en/docs/http/ngx_http_uwsgi_module.html
- Nginx — SCGI module: https://nginx.org/en/docs/http/ngx_http_scgi_module.html
- Docker — Run a container with a read-only root filesystem: https://docs.docker.com/reference/cli/docker/container/run/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — emptyDir volumes: https://kubernetes.io/docs/concepts/storage/volumes/#emptydir

Các UID/GID, port, path, dung lượng và image tag trong ví dụ chỉ để minh họa. Trước production, xác minh cấu hình và UID/GID của image thực tế, kiểm tra quyền volume tại runtime, giới hạn dung lượng temp/cache, và thử các request có khả năng tạo temporary files.
