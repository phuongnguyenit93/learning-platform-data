# Kiểm tra cú pháp, mô-đun và cấu hình hợp nhất trước khi chạy

Một file Nginx riêng lẻ có thể trông hợp lệ nhưng toàn bộ dịch vụ vẫn không khởi động được vì một file include bị thiếu, directive nằm sai context, dynamic module không tồn tại hoặc chứng chỉ không đọc được. Cấu hình thực tế thường được ghép từ nhiều file và nhiều lớp kế thừa; vì vậy, kiểm tra một đoạn cấu hình rời không đủ để xác nhận Nginx có thể nạp đúng cấu hình dự kiến.

Trước khi reload hoặc khởi động Nginx, cần xác định đúng binary đang được service sử dụng, kiểm tra phiên bản và module, chạy kiểm tra cấu hình với đúng prefix và file chính, sau đó đọc toàn bộ nội dung được include để review các context, virtual host, location, upstream và directive liên quan. Hai lệnh quan trọng nhất là **nginx -t** để kiểm tra cấu hình và **nginx -T** để kiểm tra đồng thời in ra cấu hình cùng các file include. Lệnh **nginx -V** giúp xác định phiên bản và tham số build của binary.

Bài học này hướng dẫn quy trình kiểm tra trước khi chạy, phân biệt những gì mỗi lệnh chứng minh, xác minh module tĩnh và dynamic module, đọc cấu hình hợp nhất, nhận diện lỗi thường gặp và xây dựng checklist phù hợp cho Nginx chạy trên máy chủ hoặc trong container.

## 1. Vì sao phải kiểm tra toàn bộ cấu hình?

Nginx đọc cấu hình từ file chính và các file được nạp bằng directive **include**. Một cấu hình phổ biến có thể chứa:

- File chính với các context main, events và http.
- Các file khai báo upstream và map.
- Virtual host trong thư mục sites hoặc conf.d.
- Snippet dùng chung cho TLS, proxy headers và security headers.
- Cấu hình cache, logging, rate limiting và monitoring.
- Dynamic module được nạp từ file thư viện riêng.
- File certificate, private key, MIME types, resolver hoặc đường dẫn runtime.

Một lỗi trong bất kỳ dependency nào cũng có thể khiến Nginx không nạp được cấu hình. Ví dụ:

- File include không tồn tại hoặc sai quyền đọc.
- Directive được đặt trong context không hỗ trợ.
- Một module chưa được build hoặc chưa được load.
- Module dynamic không tương thích với binary Nginx.
- Hai server block khai báo listen/default server xung đột.
- Chứng chỉ hoặc private key không mở được.
- Tham số của directive không hợp lệ với phiên bản đang chạy.
- Đường dẫn tương đối được phân giải từ prefix khác với dự kiến.

Việc kiểm tra trước khi chạy giúp phát hiện lỗi cấu hình trước khi tác động tới traffic. Tuy nhiên, kiểm tra cú pháp không thay thế kiểm thử chức năng: một cấu hình hợp lệ vẫn có thể chuyển request tới sai backend, trả sai nội dung hoặc làm lộ dữ liệu qua cache.

## 2. Phân biệt các lệnh kiểm tra Nginx

| Lệnh | Thông tin cung cấp | Dùng khi nào |
|---|---|---|
| **nginx -v** | In phiên bản Nginx | Xác định phiên bản binary |
| **nginx -V** | In phiên bản và tham số build/configure | Kiểm tra module, build options và prefix mặc định |
| **nginx -t** | Kiểm tra cú pháp và thử mở các file được tham chiếu | Xác nhận cấu hình có thể được nạp ở mức kiểm tra |
| **nginx -T** | Thực hiện kiểm tra như -t và in nội dung cấu hình đã đọc, gồm các file include | Review cấu hình hợp nhất và tìm file gây lỗi |
| **nginx -q** | Giảm thông báo không phải lỗi khi dùng với một số lệnh kiểm tra | Dùng trong script cần output gọn |

### 2.1. Kiểm tra phiên bản bằng nginx -v

~~~bash
nginx -v
~~~

Lệnh thường in phiên bản ra standard error. Ví dụ:

~~~text
nginx version: nginx/1.26.x
~~~

Giá trị chỉ minh họa. Phiên bản cần được đối chiếu với chính sách hỗ trợ, directive đang dùng và binary của môi trường đích.

### 2.2. Kiểm tra build options bằng nginx -V

~~~bash
nginx -V 2>&1
~~~

Lệnh này hiển thị phiên bản, compiler và các tham số configure được dùng khi build. Tìm các tham số như:

- **--with-http_ssl_module:** build module HTTP TLS/SSL.
- **--with-http_stub_status_module:** build module trạng thái stub_status.
- **--with-stream:** build module stream.
- **--with-stream_ssl_module:** build hỗ trợ TLS cho stream nếu module stream được build tương ứng.
- **--with-compat:** bật khả năng tương thích cho một số dynamic module trong điều kiện phù hợp.
- **--add-module** hoặc **--add-dynamic-module:** chỉ ra module bổ sung được build từ source.

Output này là bằng chứng về build options của binary đang được gọi. Nó không tự chứng minh mọi module dynamic đã được load thành công trong cấu hình đang chạy. Muốn xác minh phần đó, kiểm tra các directive load_module và chạy nginx -t.

### 2.3. Kiểm tra cấu hình bằng nginx -t

~~~bash
sudo nginx -t
~~~

Kết quả thành công thường có dạng:

~~~text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
~~~

Khi thất bại, Nginx thường nêu file, dòng và nguyên nhân. Ví dụ:

~~~text
nginx: [emerg] unknown directive "stub_status" in /etc/nginx/conf.d/status.conf:8
nginx: configuration file /etc/nginx/nginx.conf test failed
~~~

Thông báo này gợi ý directive không được nhận diện trong binary đang kiểm tra. Có thể module chưa được build, chưa được load hoặc directive được viết sai. Kiểm tra nginx -V và cấu hình load_module trước khi sửa.

**nginx -t không reload hoặc restart Nginx.** Đây là bước kiểm tra. Chỉ sau khi kết quả thành công và các review cần thiết hoàn tất mới thực hiện reload theo quy trình triển khai.

### 2.4. In cấu hình đã include bằng nginx -T

~~~bash
sudo nginx -T
~~~

Lệnh này kiểm tra cấu hình rồi in các file đã đọc, thường có phần đánh dấu tên file trước nội dung tương ứng. Nhờ đó có thể xác định directive đến từ file nào và đọc được nội dung các file được include.

Cần hiểu giới hạn: **nginx -T không tạo ra một bản cấu hình đã chuẩn hóa toàn bộ ngữ nghĩa kế thừa**. Nó in nội dung cấu hình sau khi xử lý các include, nhưng người review vẫn phải hiểu context, thứ tự, quy tắc kế thừa và matching của Nginx để xác định directive nào áp dụng cho request cụ thể.

Output của nginx -T có thể chứa hostname nội bộ, đường dẫn chứng chỉ, cấu hình xác thực hoặc thông tin nhạy cảm. Không gửi toàn bộ output lên ticket, chat công khai hay log CI không được bảo vệ. Chỉ trích phần cần thiết và che dữ liệu bí mật.

## 3. Xác định đúng binary và file cấu hình mà service sử dụng

Một máy có thể cài nhiều binary Nginx: binary từ package hệ điều hành, binary tự build, binary trong container hoặc binary nằm ở đường dẫn riêng. Lệnh nginx trong shell có thể không phải binary mà service đang chạy.

### 3.1. Xác định binary trong shell

~~~bash
command -v nginx
nginx -v
nginx -V 2>&1
~~~

Trên Linux, có thể kiểm tra thêm:

~~~bash
readlink -f "$(command -v nginx)"
~~~

Nếu kết quả là /usr/sbin/nginx, dùng chính đường dẫn đó khi kiểm tra. Nếu shell gọi binary ở /usr/local/nginx/sbin/nginx nhưng systemd chạy /usr/sbin/nginx, kết quả kiểm tra có thể khác với cấu hình service sẽ nạp.

### 3.2. Kiểm tra systemd unit

~~~bash
systemctl cat nginx
systemctl show nginx -p ExecStart -p ExecReload -p Environment
systemctl status nginx
~~~

Xác định:

- Binary được gọi trong ExecStart.
- File cấu hình có được chỉ định bằng tham số -c hay không.
- Prefix có được chỉ định bằng -p hay không.
- Biến môi trường hoặc wrapper script có ảnh hưởng tới cách chạy không.
- ExecReload gửi tín hiệu hoặc gọi lệnh nào.

Sau đó chạy kiểm tra bằng đúng binary, prefix và file cấu hình tương ứng. Ví dụ:

~~~bash
sudo /usr/sbin/nginx -t -p /etc/nginx/ -c nginx.conf
sudo /usr/sbin/nginx -T -p /etc/nginx/ -c nginx.conf
~~~

Thay đường dẫn bằng thông tin thực tế của unit. Nếu service chạy qua wrapper hoặc tham số global bổ sung, cần tái hiện đầy đủ các tham số liên quan khi kiểm tra.

### 3.3. Kiểm tra trong container

Nếu Nginx chạy trong Docker, chạy lệnh bên trong đúng container:

~~~bash
docker exec nginx-proxy nginx -v
docker exec nginx-proxy nginx -V 2>&1
docker exec nginx-proxy nginx -t
docker exec nginx-proxy nginx -T
~~~

Tên **nginx-proxy** là ví dụ, thay bằng container thực tế. Kiểm tra trên host không đủ nếu binary, file include hoặc module chỉ tồn tại bên trong image/container.

Với Kubernetes, có thể kiểm tra bên trong container đang chạy:

~~~bash
kubectl exec deploy/nginx-proxy -c nginx -- nginx -t
kubectl exec deploy/nginx-proxy -c nginx -- nginx -V
~~~

Tên deployment và container phải khớp manifest thực tế. Nếu Pod có nhiều replica, kiểm tra đúng Pod/replica cần triển khai; không giả định mọi replica đều có cùng file mount hoặc image digest.

## 4. Hiểu context và cấu trúc include

Nginx dùng các context để xác định nơi directive được phép xuất hiện và phạm vi áp dụng. File được include được đọc như nội dung tại vị trí directive include, vì vậy context của file include chính là context nơi nó được nạp.

### 4.1. Các context chính

| Context | Ví dụ directive | Vai trò |
|---|---|---|
| Main | worker_processes, error_log, pid, load_module | Cấu hình cấp tiến trình |
| Events | worker_connections, use | Cấu hình xử lý kết nối |
| HTTP | upstream, map, log_format, proxy_cache_path, limit_req_zone | Cấu hình HTTP dùng chung |
| Server | listen, server_name, access_log, ssl_certificate | Virtual host |
| Location | root, alias, proxy_pass, limit_req, add_header | Xử lý URI cụ thể |
| Stream | server, upstream, proxy_pass trong TCP/UDP | Proxy tầng transport khi module stream có mặt |

Ví dụ cấu trúc:

~~~nginx
worker_processes auto;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    include mime.types;
    default_type application/octet-stream;

    upstream app_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 80;
        server_name app.example.com;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

Directive upstream HTTP phải nằm trong context http; server HTTP nằm trong http; location nằm trong server hoặc một số context phù hợp khác. Nếu đưa upstream vào bên trong location hoặc đặt worker_connections trong http, nginx -t sẽ báo lỗi context.

### 4.2. Include file phải đúng context

Ví dụ file chính:

~~~nginx
events {
    worker_connections 2048;
}

http {
    include conf.d/upstreams.conf;
    include sites/*.conf;
}
~~~

File **conf.d/upstreams.conf** chứa:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
}
~~~

File **sites/app.example.com.conf** chứa:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

Cả hai file được include bên trong context http, vì vậy các directive bên trong phải hợp lệ tại context đó.

Không include một file có chứa block http vào bên trong một block http khác. Không include file chứa server block ở vị trí main hoặc events. Khi chia cấu hình thành nhiều file, ghi rõ context dự kiến của từng file trong tên hoặc tài liệu repository.

### 4.3. Thứ tự include và xung đột

Các file được include tại đúng vị trí directive include. Vì vậy, thứ tự include có thể ảnh hưởng đến cấu hình, nhất là khi dùng:

- Directive có thể khai báo nhiều lần.
- Các biến map và upstream được tham chiếu ở nơi khác.
- Các directive cùng cấp có quy tắc kế thừa hoặc ghi đè.
- Nhiều file server block cùng listen trên một địa chỉ và port.
- Default server hoặc server_name trùng nhau.

Không dựa vào thứ tự file wildcard như một cơ chế ưu tiên khó nhìn thấy. Nếu thứ tự là quan trọng, khai báo include tường minh hoặc thiết kế cấu hình để không phụ thuộc vào thứ tự file.

Đối với các directive có quy tắc kế thừa, không thể kết luận chỉ bằng cách tìm dòng xuất hiện cuối cùng. Ví dụ, access_log và error_log có quy tắc kế thừa riêng; proxy_set_header có thể được kế thừa theo điều kiện; add_header có quy tắc kế thừa theo context. Phải đọc tài liệu của directive cụ thể và kiểm tra context chứa nó.

## 5. Kiểm tra module tĩnh và dynamic module

Một directive chỉ hoạt động nếu module cung cấp nó đã có trong binary hoặc được load đúng cách.

### 5.1. Module tĩnh

Module tĩnh được liên kết vào binary lúc build. Nếu build có module tương ứng, directive có thể dùng mà không cần load_module.

Ví dụ, nếu binary được build với HTTP SSL module, cấu hình có thể dùng các directive như ssl_certificate trong server HTTPS. Nếu module không có, nginx -t có thể báo unknown directive.

Kiểm tra:

~~~bash
nginx -V 2>&1
~~~

Tìm tham số build tương ứng như --with-http_ssl_module hoặc --with-http_stub_status_module.

Không nhầm tên module với directive. Ví dụ **ngx_http_stub_status_module** là tên module, còn **stub_status** là directive được dùng trong cấu hình.

### 5.2. Dynamic module

Dynamic module được build thành thư viện riêng và nạp bằng directive **load_module** trong context main, trước khi các directive của module được sử dụng.

Ví dụ minh họa:

~~~nginx
load_module modules/ngx_http_example_module.so;

worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # Cấu hình HTTP
}
~~~

Tên file ngx_http_example_module.so chỉ là placeholder. Thay bằng module thực tế đã được cài và tương thích với binary đang chạy.

Các điểm cần xác minh:

- File thư viện dynamic module có tồn tại ở đường dẫn được khai báo.
- User/process có quyền đọc file và các dependency thư viện cần thiết.
- Module được build cho phiên bản Nginx tương thích.
- ABI và các build options phù hợp; --with-compat chỉ hỗ trợ một số trường hợp, không bảo đảm mọi module đều tương thích.
- Directive load_module nằm trong context main.
- Module được load trước khi cấu hình dùng directive của module.

Nếu module không load được, Nginx có thể báo không tìm thấy file, không mở được shared library hoặc module binary không tương thích. Không khắc phục bằng cách sao chép một file .so bất kỳ vào thư mục modules. Phải cài đúng package hoặc build module theo quy trình có kiểm soát.

### 5.3. Xác minh module đang được nạp

nginx -V cho biết build options, nhưng không phải danh sách đầy đủ các dynamic module đã nạp trong runtime. Hãy kết hợp:

1. Đọc cấu hình load_module trong nginx -T.
2. Kiểm tra file thư viện và quyền truy cập.
3. Kiểm tra package/module version.
4. Chạy nginx -t để yêu cầu binary thực sự nạp module và parse directive.
5. Đọc error output nếu module hoặc dependency không hợp lệ.

Một module được cài trên máy nhưng không có load_module trong cấu hình chưa chắc đã được nạp. Ngược lại, một dòng load_module tồn tại nhưng file thư viện bị thiếu vẫn khiến kiểm tra thất bại.

## 6. Đọc cấu hình hợp nhất bằng nginx -T

### 6.1. Tìm nguồn của directive

Chạy:

~~~bash
sudo nginx -T
~~~

Output thường có phần tiêu đề cho từng file, giúp xác định:

- File chính đang được đọc.
- File nào được include.
- Nội dung thực tế của server block.
- Các directive được định nghĩa ở cấp http, server hoặc location.
- Một file include có được nạp hay không.

Khi output dài, có thể ghi vào file tạm được bảo vệ quyền truy cập rồi tìm theo directive hoặc hostname. Ví dụ:

~~~bash
umask 077
dump_file="$(mktemp /tmp/nginx-config-dump.XXXXXX)"
sudo nginx -T > "$dump_file" 2>&1
grep -n "server_name app.example.com" "$dump_file"
grep -n "proxy_pass" "$dump_file"
~~~

File tạm có thể chứa dữ liệu nhạy cảm; giới hạn quyền đọc và xóa theo chính sách sau khi kiểm tra. Không đưa dump nguyên vẹn vào hệ thống log hoặc nơi chia sẻ công khai.

### 6.2. Kiểm tra virtual host và listen

Khi review các server block, kiểm tra:

- Có server block nào dùng listen trùng địa chỉ/port ngoài dự kiến không?
- Default server có được chọn đúng không?
- server_name có trùng hoặc bao phủ hostname không mong muốn không?
- IPv4 và IPv6 có được khai báo phù hợp không?
- HTTP và HTTPS có cùng chính sách redirect/host không?
- Certificate và SNI có khớp hostname không?

Nginx có thể chọn default server cho một địa chỉ/port khi Host không khớp server_name nào. Một cấu hình có cú pháp hợp lệ vẫn có thể gửi request tới default server ngoài dự kiến.

### 6.3. Kiểm tra location matching

Đọc các location cùng nhau thay vì chỉ nhìn location vừa sửa. Những dạng thường gặp:

~~~nginx
location = /health {
    return 200 "ok\n";
}

location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(css|js|png)$ {
    expires 1h;
}

location / {
    proxy_pass http://app_backend;
}
~~~

Cần xác định:

- Exact match có áp dụng cho URI đang kiểm tra không?
- Prefix dài nhất được chọn là location nào?
- ^~ có ngăn việc kiểm tra regex theo quy tắc matching không?
- Regex location nào có thể được chọn?
- Internal redirect hoặc rewrite có đưa request sang location khác không?
- proxy_pass có URI suffix hay không và URI gửi tới upstream thay đổi ra sao?

nginx -T giúp thấy các location được nạp, nhưng không mô phỏng request để chỉ ra location nào sẽ được chọn. Cần review quy tắc matching và kiểm thử bằng request đại diện.

### 6.4. Kiểm tra upstream và dependency

Đọc toàn bộ upstream group và nơi được tham chiếu:

- Tên upstream có được khai báo trước hoặc trong phạm vi cấu hình hợp lệ không?
- Địa chỉ IP, port hoặc hostname có đúng môi trường không?
- Có peer trùng hoặc bị đánh dấu backup/down ngoài dự kiến không?
- Resolver có cần thiết nếu dùng hostname động không?
- Timeout và retry có phù hợp với loại request không?
- Backend có thực sự listen và có thể được truy cập từ Nginx không?

nginx -t không mở kết nối tới mọi upstream để xác nhận chúng đang hoạt động. Sau khi cấu hình qua kiểm tra cú pháp, dùng curl, health check hoặc smoke test để xác minh kết nối thực tế.

## 7. Kiểm tra các file và quyền truy cập được tham chiếu

nginx -t có thể phát hiện nhiều file không mở được khi kiểm tra cấu hình, ví dụ:

- TLS certificate và private key.
- Access log và error log.
- File include.
- File map hoặc MIME types.
- File password hoặc file xác thực.
- Dynamic module.

Tuy nhiên, việc kiểm tra thành công không chứng minh mọi file sẽ tiếp tục tồn tại hoặc mọi worker đều có quyền đọc trong runtime. Cần kiểm tra owner, permission, mount và security policy.

### 7.1. Certificate và private key

Ví dụ:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;
}
~~~

Xác nhận:

- File tồn tại trên host/container thực tế.
- Nginx master có quyền đọc private key.
- Certificate và key khớp nhau.
- Certificate chain đầy đủ theo yêu cầu.
- Thời hạn và hostname phù hợp.
- Đường dẫn mount đúng trong container.

Không in private key ra terminal hoặc pipeline log. Nếu cần kiểm tra chứng chỉ, dùng công cụ chỉ hiển thị metadata công khai và bảo vệ quyền truy cập file key.

### 7.2. Include và đường dẫn tương đối

Đường dẫn tương đối được phân giải theo prefix của Nginx, không nhất thiết theo thư mục hiện tại của shell. Khi dùng -p hoặc -c, cách phân giải có thể khác với lệnh mặc định.

Ví dụ:

~~~bash
sudo nginx -t -p /etc/nginx/ -c nginx.conf
~~~

Trong cấu hình:

~~~nginx
include conf.d/*.conf;
~~~

Nginx sẽ tìm file theo prefix và đường dẫn tương ứng. Nếu prefix bị đặt khác, file có thể không được tìm thấy hoặc một cấu hình khác có thể được nạp. Luôn dùng đúng prefix của service.

### 7.3. Quyền file và thư mục

Kiểm tra các thành phần đường dẫn:

~~~bash
namei -l /etc/nginx/tls/app.example.com.key
stat /etc/nginx/nginx.conf
stat /etc/nginx/tls/app.example.com.crt
~~~

Quyền đọc file còn phụ thuộc user master process, worker, group, ACL và cơ chế bảo vệ như SELinux hoặc AppArmor. Không nới quyền private key thành world-readable chỉ để làm cho nginx -t thành công. Sửa owner/group hoặc policy theo nguyên tắc quyền tối thiểu.

## 8. Quy trình kiểm tra trước khi khởi động hoặc reload

Một quy trình có thể lặp lại:

1. Xác định đúng host/container và binary Nginx sẽ chạy.
2. Ghi nhận phiên bản bằng nginx -v.
3. Kiểm tra build options bằng nginx -V.
4. Xác nhận file chính, prefix và tham số service.
5. Kiểm tra diff hoặc thay đổi cấu hình đang chuẩn bị.
6. Chạy nginx -t bằng đúng binary, prefix và file chính.
7. Chạy nginx -T để review các file include và nội dung cấu hình hợp nhất.
8. Xác minh module, certificate, file path và quyền truy cập.
9. Kiểm tra logic virtual host, location, upstream và chính sách bảo mật.
10. Chạy smoke test trong môi trường thử nghiệm.
11. Chỉ khi các bước phù hợp đều đạt, mới reload hoặc khởi động theo quy trình triển khai.
12. Sau khi reload, kiểm tra status, log và request thực tế.

### 8.1. Ví dụ kiểm tra trước reload trên Linux

~~~bash
NGINX_BIN="/usr/sbin/nginx"
NGINX_PREFIX="/etc/nginx/"
NGINX_CONF="nginx.conf"

sudo "$NGINX_BIN" -v
sudo "$NGINX_BIN" -V 2>&1
sudo "$NGINX_BIN" -t -p "$NGINX_PREFIX" -c "$NGINX_CONF"
sudo "$NGINX_BIN" -T -p "$NGINX_PREFIX" -c "$NGINX_CONF"
~~~

Các biến chỉ là ví dụ. Thay chúng bằng binary, prefix và file cấu hình mà service thực tế sử dụng. Lệnh -T có thể in nhiều nội dung nhạy cảm; bảo vệ output.

Sau khi kiểm tra và review xong, reload:

~~~bash
sudo systemctl reload nginx
~~~

Sau đó kiểm tra:

~~~bash
sudo systemctl status nginx
sudo journalctl -u nginx -n 100 --no-pager
curl -i -H 'Host: app.example.com' http://127.0.0.1/
~~~

Nếu dùng HTTPS, kiểm tra thêm certificate và SNI:

~~~bash
curl -i --resolve app.example.com:443:127.0.0.1 \
  https://app.example.com/
~~~

nginx -t thành công chỉ cho biết cấu hình qua được bước kiểm tra nạp. Smoke test xác nhận một luồng request cụ thể; cần thêm test cho những tính năng bị thay đổi như WebSocket, gRPC, cache hoặc access control.

## 9. Những lỗi thường gặp khi kiểm tra cấu hình

| Thông báo hoặc hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| **unknown directive** | Module thiếu/chưa load, directive sai tên hoặc phiên bản không hỗ trợ | Kiểm tra nginx -V, load_module và tài liệu phiên bản |
| **directive is not allowed here** | Directive đặt sai context | Đưa directive vào main/http/server/location phù hợp |
| **unexpected end of file** | Thiếu dấu ngoặc nhọn hoặc file include bị cắt | Đọc file và kiểm tra cặp block |
| **open() failed (2: No such file or directory)** | File include, certificate hoặc log path không tồn tại | Kiểm tra đường dẫn theo prefix thực tế |
| **Permission denied** | User Nginx không có quyền đọc/ghi file | Kiểm tra owner, group, ACL, SELinux/AppArmor |
| **cannot load module** | Dynamic module thiếu, thiếu dependency hoặc không tương thích | Kiểm tra file .so, package, ABI và build profile |
| **duplicate listen options** | Server block có listen option xung đột | Review các server block cùng địa chỉ/port |
| **conflicting server name** | Hostname bị khai báo ở nhiều server block cùng listener | Xác định virtual host sở hữu hostname |
| **host not found in upstream** | Hostname upstream không phân giải được khi nạp cấu hình hoặc resolver không phù hợp | Kiểm tra DNS, resolver và môi trường chạy |
| nginx -t thành công nhưng trả 502 | Backend không reachable hoặc từ chối kết nối | Kiểm tra mạng, port, backend và error log |
| nginx -t thành công nhưng sai virtual host | Cấu hình hợp lệ nhưng Host/listen/default server không như dự kiến | Dùng request có Host/SNI và kiểm tra server selection |
| nginx -T không có file mong đợi | Đang kiểm tra sai binary, prefix hoặc file chính; include không được nạp | Kiểm tra tham số service và include path |

### 9.1. Phân biệt lỗi cấu hình và lỗi runtime

**Lỗi cấu hình** thường được phát hiện bởi nginx -t: sai cú pháp, directive không hợp lệ, module thiếu, file tham chiếu không mở được.

**Lỗi runtime** có thể chỉ xuất hiện khi có traffic: backend từ chối kết nối, DNS thay đổi, upstream timeout, certificate chain không phù hợp với client, quyền truy cập tài nguyên runtime hoặc logic location không đúng như dự kiến.

Một lần nginx -t thành công không phải bằng chứng toàn bộ hệ thống hoạt động. Sau khi nạp cấu hình, phải kiểm tra log, metrics và request thực tế.

## 10. Bài thực hành: kiểm tra một cấu hình nhiều file trước khi chạy

**Tình huống:** Một Nginx reverse proxy có file chính, upstream riêng, virtual host riêng và một dynamic module. Trước khi reload, nhóm vận hành cần xác nhận binary đúng, module có thể nạp, include đầy đủ và route được cấu hình đúng.

**Thực hiện:**

1. Xác định binary và file cấu hình mà service sử dụng bằng command -v, systemctl cat và systemctl show.
2. Chạy nginx -v và nginx -V; ghi nhận phiên bản, build flags và module cần thiết.
3. Đọc file chính để xác định context và các directive include.
4. Kiểm tra file include có tồn tại trong prefix của service.
5. Kiểm tra các directive load_module ở context main, file .so và dependency.
6. Chạy nginx -t bằng đúng binary, prefix và file chính.
7. Chạy nginx -T; tìm server_name, listen, location, upstream và proxy_pass.
8. Review quy tắc location matching, default server, URI forwarding, timeout và retry.
9. Xác minh certificate, key, file log, quyền truy cập và các dependency bên ngoài.
10. Trong staging, gửi request với đúng Host và SNI; xác nhận route, status và backend.
11. Nếu có thay đổi WebSocket, gRPC, cache hoặc access control, chạy smoke test tương ứng.
12. Chỉ sau khi kiểm tra đạt, thực hiện reload; đọc error log và kiểm tra request sau reload.
13. Lưu kết quả kiểm tra cùng commit/release ID và phiên bản binary.

Ví dụ file chính:

~~~nginx
load_module modules/ngx_http_example_module.so;

worker_processes auto;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    include mime.types;
    default_type application/octet-stream;

    include conf.d/upstreams.conf;
    include sites/*.conf;
}
~~~

Ví dụ file upstream:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}
~~~

Ví dụ virtual host:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    location = /health {
        access_log off;
        return 200 "ok\n";
    }

    location /api/ {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
~~~

Trong ví dụ, file dynamic module chỉ là tên minh họa và phải được thay bằng module thực tế đã build. Nếu module không cần thiết, bỏ dòng load_module. File MIME types, upstream và virtual host phải tồn tại đúng vị trí tương ứng với prefix. Chạy nginx -t trước khi reload; không sao chép cấu hình minh họa vào production mà chưa điều chỉnh hostname, upstream, module và đường dẫn.

**Tiêu chí hoàn thành:**

- Phân biệt được nginx -v, nginx -V, nginx -t và nginx -T.
- Xác định được đúng binary, prefix và file cấu hình của service.
- Giải thích được module tĩnh và dynamic module.
- Xác minh được load_module, file thư viện và tính tương thích.
- Đọc được các file include và context chứa chúng.
- Review được virtual host, location matching và upstream từ cấu hình hợp nhất.
- Phân biệt được lỗi cấu hình với lỗi runtime.
- Biết bảo vệ output nginx -T và thông tin private key.
- Chỉ reload sau khi kiểm tra và smoke test cần thiết đạt yêu cầu.

## 11. Câu hỏi tự kiểm tra

1. nginx -t khác nginx -T ở điểm nào?
2. nginx -V giúp xác định điều gì về module và build options?
3. Vì sao cần dùng đúng binary mà systemd hoặc container đang chạy?
4. Directive include được xử lý trong context nào?
5. Vì sao một file include chứa server block không nên được nạp ở context main?
6. Module tĩnh khác dynamic module ở cách nạp như thế nào?
7. load_module được phép đặt ở context nào?
8. nginx -T có cung cấp một bản cấu hình đã chuẩn hóa hoàn toàn theo quy tắc kế thừa không?
9. Vì sao nginx -t thành công vẫn có thể gặp 502 khi có traffic?
10. Những thông tin nhạy cảm nào có thể xuất hiện trong output nginx -T?
11. Khi Kubernetes hoặc Docker chạy Nginx, vì sao cần kiểm tra từ bên trong đúng container?
12. Cần kiểm tra những gì trước khi reload cấu hình mới?

Kiểm tra cấu hình trước khi chạy cần xác nhận đúng binary, đúng prefix, đúng file chính, module đầy đủ và toàn bộ nội dung được include. Dùng nginx -V để hiểu build, nginx -t để kiểm tra khả năng nạp và nginx -T để review các file cấu hình đã được đọc. Sau đó kiểm tra logic virtual host, location, upstream và dependency bằng smoke test phù hợp. Chỉ reload khi cấu hình đã qua kiểm tra và có thể xác minh được kết quả sau khi nạp.
