# Lỗi 403 do quyền tệp, chính sách truy cập hoặc đường dẫn thư mục

## 1. Hiểu đúng một response 403

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Một lỗi 403 Forbidden có thể xuất hiện khi Nginx phục vụ static file, chuyển request tới ứng dụng hoặc đứng sau CDN/WAF/load balancer.

403 có nghĩa request đã được hiểu nhưng thành phần xử lý từ chối cho phép truy cập. Status này không tự chỉ ra nguyên nhân. Các nhóm nguyên nhân thường gặp:

- **Quyền filesystem:** worker Nginx không có quyền đọc file hoặc không thể đi qua một thư mục cha.
- **Đường dẫn:** root/alias/index trỏ tới vị trí không đúng; directory không có index file và autoindex đang tắt; symlink bị chính sách chặn.
- **Chính sách tại Nginx:** allow/deny, auth_basic, auth_request, limit_except, return 403 hoặc cấu hình WAF.
- **Chính sách phía trước:** CDN, API gateway, ingress controller hoặc WAF chặn request trước khi tới Nginx.
- **Ứng dụng upstream:** backend chủ động trả 403 do authentication, authorization, tenant policy hoặc route policy.
- **Hệ điều hành/container:** SELinux, AppArmor, mount read-only, ACL, NFS hoặc quyền volume chặn worker dù mode của file có vẻ hợp lệ.

Cần xác định thành phần nào phát response trước khi sửa quyền hoặc nới chính sách. Nếu backend trả 403 do người dùng không có quyền nghiệp vụ, đổi mode file trên máy Nginx sẽ không giải quyết được vấn đề. Nếu Nginx không đọc được file, thay đổi role trong ứng dụng cũng không có tác dụng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt 403 do filesystem, Nginx access rule, WAF và upstream.
2. Đọc các thông báo phổ biến trong Nginx error log.
3. Xác định UID/GID thực tế của worker process.
4. Kiểm tra quyền đọc file và quyền traverse của từng thư mục cha.
5. Phân biệt quyền read, write và execute trên file/thư mục.
6. Chẩn đoán ACL, SELinux, AppArmor, NFS và volume mount.
7. Phân tích ánh xạ URI bằng root, alias, index và try_files.
8. Nhận diện directory index forbidden và symlink restrictions.
9. Đọc access log, error log, $request_filename và $upstream_status.
10. Kiểm tra allow/deny, auth_basic, auth_request và limit_except.
11. Phân biệt 403 do Nginx với 403 do backend hoặc CDN.
12. Xây dựng quy trình sửa lỗi theo nguyên tắc least privilege.
13. Kiểm thử cả request hợp lệ và request cần bị từ chối sau khi thay đổi.

## 2. Luồng request và các điểm có thể tạo 403

~~~text
Browser / API client
        |
        v
CDN / WAF / Load balancer (nếu có)
        |
        v
Nginx
  |-- chọn server theo address/port và Host/SNI
  |-- chọn location theo URI
  |-- kiểm tra filesystem nếu phục vụ static
  |-- allow/deny, auth_basic, auth_request
  |-- limit_except / WAF / policy
  |-- cache lookup hoặc proxy request
        |
        +---- static response
        |
        +---- Application upstream
                  |
                  +-- authentication
                  +-- authorization
                  +-- tenant/resource policy
~~~

Một request có thể bị chặn ở nhiều lớp. Để khoanh vùng:

- Nếu request chưa tới Nginx, access/error log của Nginx sẽ không có request tương ứng; kiểm tra CDN/WAF/load balancer.
- Nếu Nginx từ chối trước khi proxy, thường không có upstream HTTP response cho request đó; xem error log và cấu hình location/access.
- Nếu Nginx phục vụ static file, kiểm tra path và quyền filesystem của worker.
- Nếu upstream trả 403, tìm request tương ứng trong application log và authorization policy.
- Nếu cache trả một response cũ, kiểm tra cache status và cache key; không mặc định response 403 hiện tại được tạo bởi filesystem.

Sơ đồ này giúp xác định vị trí điều tra. Một status 403 trong browser chưa đủ để xác định Nginx có phải thành phần tạo response hay không.

## 3. Đọc access log và error log trước khi thay đổi

Access log cho biết request kết thúc với status nào. Error log thường cho biết Nginx gặp lỗi gì khi mở file, chọn directory index hoặc thực thi access rule.

Các thông báo thường gặp:

~~~text
open() "/srv/www/site/private/report.pdf" failed (13: Permission denied)
~~~

Nginx không thể mở file theo quyền của worker process hoặc bị một lớp bảo vệ hệ điều hành từ chối.

~~~text
directory index of "/srv/www/site/manual/" is forbidden
~~~

Request trỏ tới directory, nhưng Nginx không tìm thấy index file phù hợp và directory listing bị tắt. Đây có thể là cấu hình mong muốn hoặc là dấu hiệu index/root/alias bị sai.

~~~text
access forbidden by rule, client: 192.0.2.25
~~~

Một access rule hoặc cơ chế từ chối tại Nginx có thể đã khớp. Cần xem location và các directive allow/deny, auth hoặc policy liên quan.

Không phải mọi 403 đều tạo error log. Một ứng dụng trả 403 hợp lệ có thể chỉ xuất hiện trong access log của Nginx và application log. Hãy đọc cả hai loại log.

### 3.1. Kiểm tra đúng virtual host và location

~~~bash
sudo nginx -t
sudo nginx -T
~~~

nginx -t xác nhận cấu hình có thể nạp. nginx -T in cấu hình hiệu lực sau khi mở các file include. Tìm server block, location, root, alias, index, allow/deny, auth và error_page liên quan tới URI.

Nếu có nhiều server block cùng listen trên một địa chỉ/port, request có thể rơi vào default server vì Host hoặc SNI không khớp. Đừng chỉnh đúng server block theo tên miền trong suy đoán; xác minh request đang tới listener và virtual host nào.

### 3.2. Tái hiện request với Host và SNI đúng

Với HTTP:

~~~bash
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/private/report.pdf
~~~

Với HTTPS, dùng --resolve để giữ hostname/SNI nhưng kết nối tới IP kiểm thử:

~~~bash
curl -i --resolve app.example.test:443:192.0.2.10 \
  https://app.example.test/private/report.pdf
~~~

Thay IP và hostname bằng môi trường của bạn. Nếu test certificate tự ký trong lab, dùng CA lab phù hợp hoặc ghi rõ khi test đã bỏ xác minh TLS; không coi -k là phép thử trust hợp lệ.

## 4. Phân biệt 403 do Nginx hay upstream

Trong HTTP access log, các biến sau giúp khoanh vùng:

| Biến | Ý nghĩa |
| --- | --- |
| $status | Status cuối cùng Nginx ghi cho response gửi tới client. |
| $upstream_status | HTTP status nhận từ upstream cho từng lần thử, nếu có. |
| $upstream_addr | Địa chỉ upstream được dùng. |
| $request_filename | Đường dẫn filesystem được Nginx tính cho request hiện tại. |
| $document_root | Giá trị root hoặc alias áp dụng theo context hiện tại. |
| $realpath_root | Đường dẫn thực sau khi resolve symlink cho document root. |
| $upstream_cache_status | Trạng thái cache upstream như HIT, MISS, BYPASS hoặc EXPIRED khi có proxy cache. |

Một format chẩn đoán nội bộ:

~~~nginx
http {
    log_format access_diag
        '$remote_addr [$time_iso8601] '
        '"$request_method $uri" status=$status '
        'file=$request_filename root=$document_root '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'cache=$upstream_cache_status';

    access_log /var/log/nginx/access-diag.log access_diag;
}
~~~

Dùng $uri thay vì $request_uri để tránh ghi query string theo mặc định. Đường dẫn filesystem vẫn có thể tiết lộ cấu trúc nội bộ, vì vậy chỉ ghi vào log có kiểm soát truy cập và retention phù hợp.

Diễn giải:

- $status=403, $upstream_status=403: thường upstream đã trả 403 và Nginx chuyển tiếp status đó. Xác nhận bằng application log.
- $status=403, $upstream_status là dấu gạch ngang: request có thể bị chặn tại Nginx, được phục vụ local hoặc đến từ cache. Kiểm tra error log, location, cache status và access rule.
- $status=403, $upstream_status có nhiều giá trị: có thể đã có nhiều lần thử hoặc internal redirect. Đọc toàn bộ chuỗi, không chỉ status cuối.
- $status=403, cache status là HIT: response có thể được lấy từ cache. Kiểm tra cache key, thời điểm tạo entry và policy cache.

$upstream_status là dấu hiệu điều tra, không phải bằng chứng duy nhất. error_page, auth_request, internal redirect, cache và nhiều lớp proxy có thể làm luồng request phức tạp hơn.

## 5. Quyền Unix: worker cần quyền gì để đọc file?

Nginx thường có master process và worker process. Trong cài đặt truyền thống, master có thể chạy bằng root trong khi worker chạy dưới user được cấu hình bằng directive user. Trong container non-root, master và worker thường chạy dưới UID đã chỉ định khi khởi động.

File static được worker đọc, vì vậy hãy kiểm tra quyền của **worker process**, không chỉ nhìn user đăng nhập shell hoặc master process.

### 5.1. Quyền trên file

Để đọc file, worker cần quyền read (r) theo owner, group hoặc other, sau khi xét ACL và security policy.

Ví dụ file có mode 0640:

- Owner có read/write.
- Group có read.
- Other không có quyền.

Nếu worker thuộc group của file, worker có thể đọc. Nếu không thuộc group, file có thể bị từ chối dù owner là một tài khoản deploy khác.

### 5.2. Quyền trên directory

Quyền thư mục khác quyền file:

- r cho phép liệt kê tên entry trong thư mục.
- x cho phép traverse/search một thư mục để truy cập entry bên trong.
- w cho phép tạo, xóa hoặc đổi tên entry khi kết hợp với x.

Để mở /srv/www/site/index.html, worker cần quyền traverse (x) trên từng thư mục cha như /, /srv, /srv/www, /srv/www/site, và quyền read trên file. Nếu một thư mục cha thiếu x, file có thể có mode 0644 nhưng vẫn không mở được.

Không cần cấp quyền write cho Nginx để phục vụ static content. Quyền write chỉ cần cho những tính năng/path thực sự ghi dữ liệu như cache, temp hoặc upload mà Nginx trực tiếp quản lý.

### 5.3. Xác định worker identity

~~~bash
ps -eo user,group,pid,comm | grep '[n]ginx'
~~~

Trên Linux, xem cấu hình user:

~~~bash
sudo nginx -T
~~~

Tìm directive user. Nếu chạy trong container, kiểm tra từ đúng container:

~~~bash
id
ps -o user,group,pid,comm -C nginx
~~~

Một số image tối giản không có ps. Khi đó dùng id, /proc hoặc công cụ runtime/host để xác minh UID/GID của process.

## 6. Kiểm tra toàn bộ đường dẫn bằng namei và stat

Đừng chỉ kiểm tra file cuối cùng. Dùng namei để thấy từng thành phần của path:

~~~bash
namei -l /srv/www/site/private/report.pdf
~~~

Dùng stat để kiểm tra owner và mode:

~~~bash
stat -c '%A %a %U:%G %n' /srv
stat -c '%A %a %U:%G %n' /srv/www
stat -c '%A %a %U:%G %n' /srv/www/site
stat -c '%A %a %U:%G %n' /srv/www/site/private
stat -c '%A %a %U:%G %n' /srv/www/site/private/report.pdf
~~~

Thử quyền đọc dưới đúng worker account. Thay nginx bằng tên user thực tế:

~~~bash
sudo -u nginx test -r /srv/www/site/private/report.pdf
sudo -u nginx test -x /srv
sudo -u nginx test -x /srv/www
sudo -u nginx test -x /srv/www/site
~~~

Lệnh test trả exit code 0 khi điều kiện đúng. Nếu Nginx chạy bằng UID số hoặc trong container, cần chạy phép thử dưới identity và namespace tương ứng; sudo -u nginx trên host không mô phỏng chính xác container UID mapping.

### 6.1. Ví dụ cách sửa quyền theo least privilege

Giả sử worker thuộc group nginx, nội dung website do user deploy sở hữu. Một layout có thể là:

~~~bash
sudo chown -R deploy:nginx /srv/www/site
sudo find /srv/www/site -type d -exec chmod 0750 {} \;
sudo find /srv/www/site -type f -exec chmod 0640 {} \;
~~~

Các thư mục cha ngoài document root cần cho phép traverse. Có thể để /srv và /srv/www thuộc root với mode 0755 nếu chính sách host cho phép.

Các lệnh trên là ví dụ cho một cây nội dung riêng đã xác định. Trước khi chạy trên máy thật, xác minh đường dẫn và owner hiện tại; không áp dụng chown -R hoặc chmod -R vào thư mục dùng chung hay toàn bộ /srv một cách máy móc.

## 7. ACL: khi mode truyền thống trông đúng nhưng vẫn bị từ chối

POSIX ACL có thể bổ sung quyền cho user/group cụ thể. Vì vậy, ls -l không luôn cho thấy toàn bộ quyền hiệu lực.

Kiểm tra:

~~~bash
getfacl -p /srv/www/site
getfacl -p /srv/www/site/private
getfacl -p /srv/www/site/private/report.pdf
~~~

Ví dụ ACL có thể cấp quyền read cho user worker trên file và execute trên các directory cần traverse:

~~~bash
sudo setfacl -m u:nginx:--x /srv
sudo setfacl -m u:nginx:--x /srv/www
sudo setfacl -m u:nginx:r-x /srv/www/site
sudo setfacl -m u:nginx:r-x /srv/www/site/private
sudo setfacl -m u:nginx:r-- /srv/www/site/private/report.pdf
~~~

Các ACL này chỉ minh họa nguyên tắc; cần bảo đảm quyền traverse trên mọi directory cha và kiểm tra ACL mask. ACL mask có thể giới hạn quyền hiệu lực dù entry user/group hiển thị rộng hơn.

Nếu nội dung được deploy hoặc thay thế định kỳ, ACL có thể không được giữ lại trên file mới. Đưa ownership/ACL vào quy trình deploy và kiểm tra sau mỗi lần publish.

Không dùng ACL để cấp quyền rộng hơn yêu cầu. Một group hoặc user có quyền đọc cả cây private content có thể làm lộ dữ liệu không liên quan.

## 8. SELinux và AppArmor

Mode Unix và ACL đúng vẫn chưa bảo đảm process được phép truy cập. SELinux và AppArmor có thể áp dụng lớp kiểm soát bổ sung.

### 8.1. SELinux

Kiểm tra trạng thái:

~~~bash
getenforce
ls -Z /srv/www/site
ls -Z /srv/www/site/private/report.pdf
~~~

Nếu SELinux đang enforcing và file nằm ở context không phù hợp với web server, kernel có thể từ chối truy cập dù mode Unix cho phép.

Xem AVC denial gần đây:

~~~bash
sudo ausearch -m AVC -ts recent
~~~

Trên hệ thống dùng auditd, kết quả có thể chỉ ra process domain, object type và operation bị từ chối. Với thư mục web content tùy chỉnh, quản trị viên có thể thiết lập file context phù hợp bằng semanage fcontext rồi áp dụng bằng restorecon.

Không chạy setenforce 0 như cách sửa production. Nếu cần thử để khoanh vùng trong lab, phải ghi rõ trạng thái thay đổi và khôi phục policy ngay sau phép thử.

### 8.2. AppArmor

Kiểm tra profile:

~~~bash
sudo aa-status
sudo journalctl -k --since "10 minutes ago"
~~~

Tìm denial liên quan tới Nginx process và path đang truy cập. AppArmor profile có thể giới hạn đường dẫn dù file permission đúng.

Sửa profile theo nguyên tắc chỉ cho phép path cần thiết. Không tắt AppArmor toàn hệ thống để khắc phục một endpoint 403.

## 9. Container, volume và NFS

Trong container, path nhìn thấy từ Nginx có thể là bind mount, named volume, Kubernetes volume hoặc filesystem của image.

Các tình huống thường gặp:

- UID/GID trong container khác owner trên host.
- User namespace remap khiến UID trong container ánh xạ sang UID khác trên host.
- Bind mount có quyền read-only.
- Volume mount che khuất thư mục đã chuẩn bị quyền trong image.
- Kubernetes runAsUser/fsGroup không khớp với quyền volume hoặc CSI driver.
- SELinux label của volume không cho phép container đọc.
- NFS export dùng root_squash hoặc map UID/GID khác.
- Nội dung mới được deploy có owner/mode/ACL/context khác nội dung cũ.

### 9.1. Kiểm tra mount

~~~bash
findmnt -T /srv/www/site
mount
~~~

Trong Docker, kiểm tra mount của container bằng runtime/inspect và xác nhận đường dẫn host tương ứng. Trong Kubernetes, kiểm tra volumeMounts, readOnly, runAsUser, runAsGroup, fsGroup và event của Pod.

Nếu volume được mount read-only, Nginx vẫn có thể đọc static file nếu quyền read hợp lệ; mount read-only tự nó không tạo 403 cho thao tác đọc. Tuy nhiên, SELinux label hoặc UID/GID không phù hợp vẫn có thể chặn.

### 9.2. Kiểm tra từ đúng namespace

Một phép thử trên host không nhất thiết đại diện cho process trong container. Kiểm tra từ đúng container/Pod:

~~~bash
docker exec <container_name> id
docker exec <container_name> sh -c 'test -r /usr/share/nginx/html/index.html'
~~~

Trong Kubernetes:

~~~bash
kubectl exec deploy/nginx-edge -- id
kubectl exec deploy/nginx-edge -- sh -c 'test -r /usr/share/nginx/html/index.html'
~~~

Thay deployment và path bằng tên thật. Image tối giản có thể không có shell hoặc test; khi đó dùng debug container/ephemeral container được nền tảng cho phép hoặc kiểm tra qua runtime.

## 10. Kiểm tra root, alias và index

Một nguyên nhân phổ biến của 403 là URI được ánh xạ tới path khác với dự kiến.

### 10.1. root nối URI vào document root

~~~nginx
server {
    listen 8080;
    server_name files.example.test;

    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Với request /images/logo.svg, Nginx kiểm tra path:

/srv/www/site/images/logo.svg

Nếu file tồn tại nhưng worker không đọc được, có thể xuất hiện 403 với thông báo Permission denied. Nếu file không tồn tại, thường là 404 theo luồng try_files ở ví dụ.

### 10.2. alias thay thế prefix của location

~~~nginx
location /downloads/ {
    alias /srv/files/public/;
    autoindex off;
}
~~~

Với request /downloads/report.pdf, path tương ứng là /srv/files/public/report.pdf.

Khi dùng alias cho location dạng prefix, giữ dấu / ở cuối cả location và alias để ánh xạ rõ ràng. Kiểm tra $request_filename và cấu hình thực tế nếu path không như dự kiến.

### 10.3. Phân biệt root và alias

| Directive | Cách ánh xạ | Ví dụ request /img/a.png |
| --- | --- | --- |
| root /srv/www; | Nối URI vào root | /srv/www/img/a.png |
| location /img/ { alias /data/images/; } | Thay prefix location bằng alias | /data/images/a.png |

Dùng nhầm root/alias có thể khiến Nginx tìm sai file, rơi vào directory không có index hoặc chạm tới một path bị policy chặn.

### 10.4. Directory index forbidden

Khi request trỏ tới directory, Nginx thử các file được khai báo trong index. Nếu không tìm thấy index file và autoindex tắt, Nginx thường trả 403 với thông báo directory index forbidden.

Ví dụ:

~~~nginx
location /manual/ {
    root /srv/www/site;
    index index.html index.htm;
    autoindex off;
}
~~~

Kiểm tra:

- URI có thực sự trỏ tới directory không?
- File index.html/index.htm có tồn tại không?
- Nginx worker có quyền traverse directory và đọc file index không?
- root/alias có tạo ra path dự kiến không?
- Deploy có bỏ sót index file không?

Bật autoindex on sẽ hiển thị directory listing và có thể làm lộ tên file. Chỉ bật nếu yêu cầu sản phẩm và chính sách bảo mật cho phép; không dùng nó như cách chữa mọi 403.

## 11. Symlink và đường dẫn thực

Static content có thể được triển khai bằng symlink, ví dụ current trỏ tới releases/2026-12-06. Nếu Nginx dùng disable_symlinks, symlink có thể bị từ chối theo policy.

Ví dụ:

~~~nginx
location /downloads/ {
    root /srv/www/site;
    disable_symlinks on;
}
~~~

Kiểm tra symlink và đích thực:

~~~bash
readlink -f /srv/www/site/downloads/report.pdf
namei -l /srv/www/site/downloads/report.pdf
~~~

Cần xác minh:

- Symlink có trỏ tới path tồn tại không?
- Worker có quyền traverse mọi directory của đích không?
- disable_symlinks on hoặc if_not_owner có áp dụng không?
- Symlink có vượt ra ngoài vùng nội dung dự kiến không?
- Quy trình deploy có đổi symlink release đúng thời điểm không?

Không bỏ disable_symlinks nếu nó là một phần của security boundary mà chưa đánh giá tác động. Nếu symlink hợp lệ bị chặn, sửa layout/ownership hoặc cấu hình theo đúng chính sách đã chọn.

## 12. Chính sách allow/deny tại Nginx

Module access cho phép giới hạn truy cập theo địa chỉ IP. Các rule được kiểm tra theo thứ tự; rule đầu tiên khớp sẽ quyết định.

~~~nginx
location /internal/ {
    allow 10.20.0.0/16;
    allow 192.0.2.50;
    deny all;

    proxy_pass http://internal_backend;
}
~~~

Trong ví dụ, request từ các dải/IP được allow trước khi gặp deny all; client khác bị từ chối.

Nếu viết deny all trước các allow rule, rule từ chối có thể khớp trước và làm các rule allow phía sau không có tác dụng. Kiểm tra thứ tự và context kế thừa.

### 12.1. Client IP khi có reverse proxy phía trước

Nếu Nginx đứng sau CDN/load balancer, $remote_addr mặc định có thể là IP của proxy peer. Rate limit hoặc allow/deny theo IP đó có thể chặn nhầm toàn bộ người dùng hoặc tin nhầm header do client giả mạo.

Chỉ cấu hình Real IP module với các proxy thực sự tin cậy:

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

Không tin cậy mọi địa chỉ hoặc chấp nhận X-Forwarded-For từ Internet tùy ý. Nếu trust boundary sai, client có thể giả mạo địa chỉ để vượt allow/deny.

### 12.2. allow/deny không thay thế authorization nghiệp vụ

IP allowlist chỉ là một lớp kiểm soát mạng. Nó không xác minh user có quyền đọc một invoice, tenant hoặc record cụ thể. Dữ liệu nghiệp vụ cần authorization ở ứng dụng hoặc auth service.

## 13. Authentication và authorization tại Nginx

### 13.1. Basic authentication

~~~nginx
location /admin/ {
    auth_basic "Restricted area";
    auth_basic_user_file /etc/nginx/.htpasswd;

    proxy_pass http://admin_backend;
}
~~~

Nếu file .htpasswd không đọc được, Nginx có thể ghi lỗi và không xác thực được user. Trường hợp này thường cần xem error log; response có thể là lỗi cấu hình/server thay vì 403 tùy tình huống.

Basic authentication thất bại thường trả 401 với WWW-Authenticate. Nếu user đã xác thực nhưng bị policy từ chối, ứng dụng có thể trả 403.

### 13.2. Auth request

auth_request cho phép Nginx hỏi một subrequest tới auth service để quyết định có cho request chính đi tiếp hay không.

~~~nginx
location /private/ {
    auth_request /_auth;
    proxy_pass http://application;
}

location = /_auth {
    internal;
    proxy_pass http://auth_backend/verify;
    proxy_pass_request_body off;
    proxy_set_header Content-Length "";
    proxy_set_header X-Original-URI $request_uri;
}
~~~

Theo cơ chế auth_request, response 2xx cho phép request chính tiếp tục; 401 hoặc 403 từ auth subrequest sẽ được xử lý tương ứng; các status khác có thể trở thành lỗi xử lý auth. Kiểm tra log của auth service và Nginx để xác định policy nào từ chối.

Auth service phải nhận đúng identity/token và URI cần kiểm tra. Không tin header user/role do client tự gửi nếu gateway chưa xác thực.

### 13.3. Giới hạn method bằng limit_except

~~~nginx
location /reports/ {
    limit_except GET HEAD {
        deny all;
    }

    root /srv/www/site;
}
~~~

Ví dụ cho phép GET/HEAD và từ chối method khác. Nếu API cần POST/PUT, không áp dụng mẫu này nguyên xi. Kiểm tra method mà client gửi và method policy thực tế.

### 13.4. satisfy và nhiều cơ chế access

Nginx có directive satisfy để kết hợp access module với authentication. Với satisfy all, mọi cơ chế cần được đáp ứng; với satisfy any, một cơ chế được phép có thể đủ. Cấu hình sai có thể tạo kết quả khác với kỳ vọng.

Khi nhiều lớp auth/access cùng tồn tại, vẽ rõ điều kiện cho phép và từ chối, sau đó test các trường hợp:

- IP được allow, user hợp lệ.
- IP được allow, user không hợp lệ.
- IP không được allow, user hợp lệ.
- IP không được allow, user không hợp lệ.

Không suy luận kết quả từ một directive riêng lẻ khi còn các module khác tham gia.

## 14. WAF, CDN và policy ở lớp trước Nginx

Một WAF có thể trả 403 khi phát hiện request khớp rule, ví dụ:

- Path traversal hoặc encoded path đáng ngờ.
- SQL injection/XSS signature.
- Header bất thường.
- Request body vượt policy.
- IP reputation hoặc geo policy.
- Bot/rate policy.

Nếu response 403 xuất hiện ở client nhưng Nginx không có access log tương ứng trong cùng khoảng thời gian, kiểm tra CDN/WAF/load balancer. Dùng request ID hoặc edge trace ID do lớp đó cung cấp để tra log.

Nếu WAF chạy như module tại Nginx, kiểm tra audit log của module. Nếu WAF là gateway riêng, kiểm tra policy/rule ID ở gateway.

Không tắt toàn bộ WAF chỉ vì một endpoint bị false positive. Xác định rule ID, request component gây match và phạm vi ngoại lệ tối thiểu; sau đó thêm regression test để bảo đảm rule vẫn chặn payload độc hại.

## 15. 403 do upstream application

Khi Nginx proxy tới ứng dụng, backend có thể trả 403 do:

- User chưa đăng nhập hoặc token không hợp lệ.
- User không có role/permission.
- Resource thuộc tenant khác.
- CSRF/origin policy.
- IP/device policy của ứng dụng.
- Route hoặc feature bị khóa.
- Application WAF hoặc authorization middleware.

Kiểm tra $upstream_status, $upstream_addr và request ID. Tìm request tương ứng trong application log; xác minh principal, role, tenant, resource và policy decision.

Một cấu hình proxy_intercept_errors on cùng error_page có thể thay response body hoặc chuyển request sang internal location. Status cuối cùng vẫn có thể là 403, vì vậy cần xem cả upstream variables và error handling config.

Không sửa filesystem permission của Nginx khi backend đã chủ động từ chối truy cập nghiệp vụ. Sửa role/policy chỉ khi bằng chứng cho thấy policy đang sai và người dùng thực sự phải có quyền.

## 16. Cấu hình log hỗ trợ điều tra 403

Ví dụ cấu hình access log ghi status, path đã chuẩn hóa, path filesystem và upstream:

~~~nginx
http {
    log_format forbidden_diag
        '$time_iso8601 '
        'client=$remote_addr '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'filename=$request_filename '
        'root=$document_root '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'cache=$upstream_cache_status';

    access_log /var/log/nginx/forbidden-diag.log forbidden_diag;
    error_log /var/log/nginx/error.log warn;
}
~~~

Lưu ý:

- $request_filename hữu ích khi Nginx phục vụ static content; với proxy location, giá trị có thể không đại diện file backend.
- $document_root phản ánh root/alias context hiện hành, không thay thế kiểm tra path thực.
- Không ghi $request hoặc $request_uri nếu query string có thể chứa token hoặc dữ liệu nhạy cảm; format mẫu chỉ ghi $uri.
- Error log có thể chứa path và IP; giới hạn quyền đọc và retention.
- Nếu cần request correlation, ghi request ID trong access log và truyền tới upstream theo trust policy.

Trong lúc điều tra có thể tăng error log level ở phạm vi cần thiết. Debug log yêu cầu Nginx build với --with-debug, có thể rất lớn và chứa thông tin nhạy cảm; chỉ bật có kiểm soát và tắt sau khi hoàn tất.

## 17. Quy trình chẩn đoán 403 theo thứ tự

1. **Ghi nhận request:** thời điểm, hostname, URI, method, client IP, status và request ID. Loại bỏ token/query nhạy cảm khỏi ticket.
2. **Xác định đường đi:** client tới trực tiếp Nginx hay qua CDN/WAF/load balancer/Ingress?
3. **Tái hiện đúng virtual host:** dùng Host header hoặc curl --resolve cho HTTPS để tránh kiểm tra nhầm default server.
4. **Đọc access log:** lấy $status, $upstream_status, $upstream_addr, $request_filename và cache status nếu có.
5. **Đọc error log:** tìm Permission denied, directory index ... is forbidden, access forbidden by rule hoặc lỗi liên quan.
6. **Xác định nguồn response:** upstream status có phải 403 không? Có request tương ứng trong application log không? Nginx có chặn trước proxy không?
7. **Kiểm tra location:** xem server block, location matching, root/alias, index, try_files, symlink và error_page trong nginx -T.
8. **Kiểm tra identity:** xác định UID/GID worker hoặc container process thực tế.
9. **Kiểm tra filesystem:** dùng namei -l, stat, getfacl và test read/traverse dưới đúng identity.
10. **Kiểm tra policy hệ điều hành:** SELinux AVC, AppArmor denial, mount options, NFS export và volume permission.
11. **Kiểm tra access policy:** allow/deny, auth_basic, auth_request, limit_except, satisfy và WAF.
12. **Sửa nguyên nhân nhỏ nhất:** chỉnh owner/group/ACL, path hoặc policy cụ thể theo least privilege.
13. **Kiểm thử dương và âm:** tài khoản/IP hợp lệ truy cập được; tài khoản/IP không hợp lệ vẫn bị từ chối.
14. **Xác minh sau deploy:** đọc lại log, thử request qua đúng đường đi và xác nhận không phát sinh quyền rộng hơn.
15. **Ghi kết luận:** nguyên nhân, bằng chứng, thay đổi, test đã chạy và cách rollback.

## 18. Bảng phân loại nhanh

| Dấu hiệu | Khả năng chính | Bằng chứng tiếp theo |
| --- | --- | --- |
| open() failed (13: Permission denied) | DAC, ACL hoặc security policy chặn mở file | Worker UID/GID, namei, stat, getfacl, SELinux/AppArmor. |
| directory index ... is forbidden | Directory không có index hoặc index không được tìm thấy; autoindex tắt | root/alias, index directive, file tồn tại và quyền traverse/read. |
| access forbidden by rule | allow/deny hoặc access policy tại Nginx | nginx -T, client IP, rule order, real IP trust. |
| 403 và upstream_status=403 | Upstream/auth service trả 403 | Application authorization log, principal, tenant và resource. |
| 403 và upstream_status là dấu gạch ngang | Nginx local policy/static/cache hoặc request chưa được proxy | Error log, location, cache status, access module. |
| Chỉ một URL 403 | Path, file owner/mode, location hoặc resource policy riêng | request_filename, namei, route và application log. |
| Toàn bộ static site 403 | Parent directory, mount, SELinux label hoặc worker UID sai | Worker identity, mount path, namei từ root tới document root. |
| Chỉ file mới deploy bị 403 | Owner/mode/ACL/context của artifact mới khác | stat, getfacl, ls -Z, pipeline deploy. |
| Chỉ container bị 403 | UID mapping, bind mount, volume readOnly, SELinux label | docker inspect, id trong container, mount options. |
| Chạy qua CDN/WAF mới 403 | Edge policy, IP reputation, WAF rule | Edge request ID, WAF audit/rule ID, direct-origin test có kiểm soát. |
| 403 thay đổi theo IP | allow/deny, Real IP hoặc policy theo IP | $remote_addr, trusted proxy list, forwarded headers. |
| 403 thay đổi theo method | limit_except hoặc application method authorization | Request method, location config, backend policy. |
| 403 sau đăng nhập | Authorization/role/tenant hoặc session cookie không được chuyển | Cookie/header handling, principal và application audit log. |
| 403 khi truy cập directory nhưng file cụ thể chạy | Thiếu index hoặc directory listing bị tắt | index file, autoindex và URI trailing slash. |

## 19. Lab A: sửa 403 do quyền filesystem

### 19.1. Chuẩn bị nội dung

Trong môi trường Linux lab, tạo website:

~~~bash
sudo install -d -o root -g nginx -m 0750 /srv/www/lab
sudo install -o root -g nginx -m 0640 /dev/null /srv/www/lab/index.html
sudo sh -c 'printf "nginx permission lab\n" > /srv/www/lab/index.html'
~~~

Thay group nginx bằng group worker thực tế của môi trường lab. Cấu hình Nginx:

~~~nginx
server {
    listen 8080;
    server_name localhost;

    root /srv/www/lab;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Kiểm tra cú pháp và reload:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

### 19.2. Kiểm tra trường hợp hợp lệ

~~~bash
curl -i http://127.0.0.1:8080/
~~~

Mong đợi 200 và body nginx permission lab.

### 19.3. Tạo lỗi quyền có chủ đích

Đổi quyền file để worker không đọc được:

~~~bash
sudo chmod 0600 /srv/www/lab/index.html
~~~

Gửi lại request. Có thể nhận 403 và error log ghi Permission denied.

Kiểm tra identity và path:

~~~bash
ps -eo user,group,pid,comm | grep '[n]ginx'
namei -l /srv/www/lab/index.html
stat -c '%A %a %U:%G %n' /srv/www/lab/index.html
~~~

### 19.4. Khôi phục quyền least privilege

~~~bash
sudo chown root:nginx /srv/www/lab/index.html
sudo chmod 0640 /srv/www/lab/index.html
~~~

Gửi request lại và xác nhận 200. Worker chỉ cần quyền đọc file và traverse directory; không cần quyền ghi vào document root.

## 20. Lab B: phân biệt directory index và access rule

### 20.1. Kiểm tra directory không có index

Tạo directory rỗng:

~~~bash
sudo install -d -o root -g nginx -m 0750 /srv/www/lab/manual
~~~

Request:

~~~bash
curl -i http://127.0.0.1:8080/manual/
~~~

Nếu directory không có index file và autoindex tắt, Nginx có thể trả 403 với directory index forbidden.

Tạo index:

~~~bash
sudo sh -c 'printf "manual index\n" > /srv/www/lab/manual/index.html'
sudo chown root:nginx /srv/www/lab/manual/index.html
sudo chmod 0640 /srv/www/lab/manual/index.html
~~~

Thử lại. Mong đợi 200 nếu path và quyền đều đúng.

### 20.2. Kiểm tra allow/deny

Tạo location thử nghiệm:

~~~nginx
location /internal/ {
    allow 127.0.0.1;
    deny all;
    root /srv/www/lab;
    index index.html;
}
~~~

Tạo file /srv/www/lab/internal/index.html có quyền đọc cho worker trước khi thử. Từ localhost, request được phép và Nginx phục vụ file. Từ một máy có IP không nằm trong allowlist, request bị từ chối với 403. Không dùng return 200 trong ví dụ này: return có thể kết thúc request ở rewrite phase trước khi access phase kiểm tra allow/deny.

Kiểm tra thứ tự rule và client IP mà Nginx thực sự nhìn thấy. Nếu test qua proxy, $remote_addr có thể là proxy peer cho tới khi Real IP được cấu hình tin cậy.

### 20.3. Tiêu chí hoàn thành

- Directory không có index tạo được tình huống 403 có thể giải thích.
- Bổ sung index hợp lệ làm request directory trả 200.
- allow/deny chỉ cho phép đúng client được dự kiến.
- Error log và access log giúp phân biệt hai nguyên nhân.

## 21. Lab C: phân biệt 403 do upstream và do Nginx

### 21.1. Chuẩn bị hai endpoint

Backend thử nghiệm cung cấp:

- /public: trả 200.
- /private: trả 403 theo policy của backend.

Nginx reverse proxy:

~~~nginx
http {
    log_format lab403
        '$uri status=$status upstream=$upstream_addr upstream_status=$upstream_status';
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8081;
        server_name localhost;
        access_log /var/log/nginx/403-lab.log lab403;

        location / {
            proxy_pass http://app_backend;
        }

        location /blocked/ {
            deny all;
        }
    }
}
~~~

### 21.2. Gọi endpoint backend

~~~bash
curl -i http://127.0.0.1:8081/public
curl -i http://127.0.0.1:8081/private
curl -i http://127.0.0.1:8081/blocked/
~~~

Đối chiếu:

- /public: Nginx chuyển tiếp 200 từ backend.
- /private: nếu backend trả 403, $upstream_status thường cho thấy 403.
- /blocked/: Nginx từ chối theo deny rule trước khi proxy; không có upstream HTTP response tương ứng.

### 21.3. Đọc log và xác nhận

~~~bash
sudo tail -n 30 /var/log/nginx/403-lab.log
sudo tail -n 50 /var/log/nginx/error.log
~~~

Tìm cùng URI, thời điểm và upstream status. Trong thực tế, thêm request ID và đối chiếu application log để xác định policy decision.

## 22. Checklist trước khi kết thúc một sự cố 403

### Nguồn response

- Đã xác định request có tới Nginx không?
- Đã xác định Nginx hay upstream tạo 403?
- Đã kiểm tra CDN/WAF/Ingress nếu có?
- Đã đọc access log và error log cùng thời điểm?

### Filesystem

- Đã xác minh worker UID/GID?
- Đã kiểm tra file read permission?
- Đã kiểm tra execute/traverse trên mọi directory cha?
- Đã kiểm tra ACL và ACL mask?
- Đã kiểm tra symlink và đích thực?
- Đã kiểm tra mount read-only, NFS và volume ownership?
- Đã kiểm tra SELinux/AppArmor denial?

### Nginx config và access policy

- Đã kiểm tra server_name, Host/SNI và location matching?
- Đã xác minh root/alias/index/try_files?
- Đã kiểm tra autoindex và disable_symlinks?
- Đã kiểm tra allow/deny và thứ tự rule?
- Đã kiểm tra auth_basic, auth_request, limit_except và satisfy?
- Đã kiểm tra WAF/error_page/cache policy?

### Xác minh sau sửa

- User/client hợp lệ truy cập thành công?
- User/client không hợp lệ vẫn bị từ chối?
- Không mở quyền write không cần thiết?
- Không dùng chmod 777 hoặc tắt SELinux/AppArmor để che lỗi?
- Log đủ bằng chứng và không ghi dữ liệu nhạy cảm?
- Có ghi lại thay đổi và cách rollback?

## 23. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Quyền thư mục cha

File có mode 0644 nhưng Nginx trả 403. Một thư mục cha có mode 0700 và thuộc user deploy. Giải thích vì sao worker không đọc được file và đề xuất thay đổi quyền nhỏ nhất.

### Bài 2. Directory index

Request /docs/ trả 403 nhưng /docs/guide.pdf trả 200. Error log có directory index forbidden. Xác định nguyên nhân và cách xử lý nếu không muốn bật autoindex.

### Bài 3. Root và alias

Một location /assets/ dùng alias /srv/static/ nhưng Nginx tìm file sai path. Hãy xác định URI mapping và sửa trailing slash/cấu hình.

### Bài 4. Upstream 403

Access log có $status=403 và $upstream_status=403. Xây dựng quy trình kiểm tra authorization, tenant và application log.

### Bài 5. Nginx deny

Access log có 403 nhưng $upstream_status là dấu gạch ngang. Error log ghi access forbidden by rule. Tìm rule nào có thể gây ra và kiểm tra thứ tự allow/deny.

### Bài 6. ACL

ls -l cho thấy group có read nhưng worker vẫn bị từ chối. Giải thích ACL mask và dùng getfacl để tìm quyền hiệu lực.

### Bài 7. SELinux

Mode/owner đúng, worker có thể đọc file trên một node nhưng không thể đọc trên node khác. Xác định các bước kiểm tra SELinux context và AVC log.

### Bài 8. Container volume

Nginx chạy được trong image nhưng sau khi mount bind volume thì static file trả 403. Kiểm tra UID mapping, owner trên host, mount options và SELinux label.

### Bài 9. CDN/WAF

Browser nhận 403 nhưng Nginx không có access log tương ứng. Hãy xác định các lớp cần kiểm tra và cách tương quan request ID ở edge.

### Bài 10. Regression test

Thiết kế test cho một thư mục private: user được phép phải đọc được file; user không được phép và IP ngoài allowlist phải nhận response từ chối. Nêu bằng chứng log cho cả hai trường hợp.

### Câu hỏi tự kiểm tra

1. 403 khác 401 ở ý nghĩa nào?
2. Vì sao 403 không tự cho biết thành phần tạo response?
3. Nginx error log có thể ghi gì khi worker không đọc được file?
4. Quyền x trên directory có ý nghĩa gì?
5. Vì sao file 0644 vẫn có thể không đọc được?
6. Worker UID/GID khác master process như thế nào?
7. namei -l giúp tìm vấn đề gì?
8. ACL mask ảnh hưởng quyền hiệu lực ra sao?
9. SELinux có thể chặn truy cập khi mode Unix đúng không?
10. root ánh xạ URI thế nào?
11. alias khác root ở đâu?
12. Vì sao directory không có index có thể trả 403?
13. autoindex on có rủi ro gì?
14. disable_symlinks có thể ảnh hưởng request thế nào?
15. allow/deny được xét theo thứ tự nào?
16. Vì sao Real IP chỉ nên tin proxy đã xác định?
17. auth_request dùng status nào để cho phép hoặc từ chối?
18. limit_except kiểm soát điều gì?
19. satisfy any khác satisfy all như thế nào?
20. Vì sao $upstream_status=403 là dấu hiệu backend trả 403?
21. $upstream_status là dấu gạch ngang có chứng minh Nginx tạo 403 không?
22. CDN/WAF có thể trả 403 trước khi request tới Nginx không?
23. Bind mount có thể làm thay đổi quyền file trong container như thế nào?
24. NFS root_squash có thể ảnh hưởng owner/quyền ra sao?
25. Vì sao không dùng chmod 777 để sửa 403?
26. Khi nào cần xem SELinux AVC hoặc AppArmor denial?
27. Vì sao cần kiểm tra đúng Host/SNI?
28. $request_filename hỗ trợ chẩn đoán điều gì?
29. Khi nào cần kiểm tra $upstream_cache_status?
30. Sau khi sửa 403, cần chạy cả positive test và negative test nào?

## 24. Kiến thức cần ghi nhớ

- 403 chỉ cho biết request bị từ chối; cần xác định response do filesystem, Nginx policy, WAF/CDN hay upstream tạo ra.
- Access log cho biết status cuối cùng; error log có thể chỉ ra Permission denied, directory index forbidden hoặc access forbidden by rule.
- Worker process là identity thường đọc static file; kiểm tra đúng UID/GID và namespace thực tế.
- Để đọc file, worker cần quyền read trên file và execute/traverse trên mọi directory cha.
- ACL, SELinux, AppArmor, NFS và volume mount có thể chặn truy cập dù mode Unix nhìn có vẻ đúng.
- root nối URI vào document root; alias thay prefix location bằng filesystem path. Kiểm tra trailing slash và $request_filename.
- Directory không có index file có thể trả 403 khi autoindex tắt; bật autoindex có thể làm lộ danh sách file.
- allow/deny, auth_basic, auth_request, limit_except, satisfy và WAF có thể từ chối request trước khi proxy.
- $upstream_status=403 gợi ý upstream trả 403; giá trị dấu gạch ngang cần kiểm tra local policy, static response, cache và error handling.
- CDN/WAF có thể chặn request trước Nginx; không có access log tại origin là dấu hiệu cần kiểm tra edge logs.
- Container UID/GID, user namespace, read-only mount và SELinux label phải được kiểm tra tại runtime.
- Sửa theo least privilege: cấp đúng quyền đọc/traverse hoặc sửa đúng policy; không dùng chmod 777 hay tắt security control.
- Sau khi sửa, xác nhận cả người dùng hợp lệ truy cập được và người dùng không hợp lệ vẫn bị từ chối.

### Tài liệu chính thức để đối chiếu

- Nginx — Core module (root, alias, index, disable_symlinks): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — Access module (allow/deny/satisfy): https://nginx.org/en/docs/http/ngx_http_access_module.html
- Nginx — Auth Basic module: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html
- Nginx — Auth Request module: https://nginx.org/en/docs/http/ngx_http_auth_request_module.html
- Nginx — Log module: https://nginx.org/en/docs/http/ngx_http_log_module.html
- Nginx — Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Linux man-pages — path_resolution(7): https://man7.org/linux/man-pages/man7/path_resolution.7.html
- Linux man-pages — acl(5): https://man7.org/linux/man-pages/man5/acl.5.html
- Red Hat — SELinux and services: https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/using_selinux/

Các hostname, user/group, path, IP và quyền trong ví dụ chỉ để minh họa. Trước khi thay đổi production, xác minh worker identity, virtual host, location, nguồn response và policy đang áp dụng; thực hiện thay đổi nhỏ nhất rồi kiểm thử lại cả trường hợp được phép và bị từ chối.
