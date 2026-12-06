# Cấu trúc thư mục cấu hình, log, nội dung tĩnh và tệp tạm trong Nginx

Khi cài Nginx, người học thường thấy những đường dẫn như `/etc/nginx/nginx.conf`, `/var/log/nginx/`, `/usr/share/nginx/html/` hay `/var/cache/nginx/`. Chúng không cùng chức năng: có đường dẫn chứa **cấu hình**, có đường dẫn chứa **nội dung trả cho client**, có nơi chứa **dấu vết xử lý request**, và có nơi chứa **dữ liệu tạm hoặc cache**. Hiểu rõ sự phân tách này giúp triển khai virtual host, reverse proxy, TLS/HTTPS, caching và xử lý sự cố mà không sửa nhầm thư mục.

Đây là bài thuộc chương **Cài đặt** của module `NETWORK_PROXY_NGINX`, hướng tới việc thực hành Nginx làm web server và reverse proxy trước các backend, bao gồm định tuyến `location`, `upstream`, cân bằng tải, TLS, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging. Phạm vi chính của bài là **bố trí và vận hành tệp/thư mục trên hệ thống Linux**; đường dẫn sẽ thay đổi theo bản phân phối, gói cài đặt, tham số build và container.

Sau bài học, bạn có thể:

- Xác định chính xác Nginx đang **đọc cấu hình từ đâu** bằng công cụ có sẵn.
- Phân biệt `nginx.conf`, file virtual host, tệp được `include`, chứng chỉ và PID.
- Tổ chức, kiểm tra và bảo vệ thư mục **nội dung tĩnh** do `root` hoặc `alias` ánh xạ tới.
- Tìm access/error log, giải thích rotation và quan sát request đi qua reverse proxy.
- Phân biệt **tệp tạm request body/response** với **cache lưu phản hồi**; nhận diện lỗi quyền truy cập và đầy đĩa.

## 1. Trước tiên: không có một cây thư mục đúng cho mọi Nginx

Một bản Nginx được cài qua `apt` hoặc `dnf`, biên dịch từ mã nguồn, và chạy trong Docker có thể dùng cùng các chỉ thị nhưng mang **đường dẫn mặc định khác nhau**. Bảng sau là **quy ước thường gặp**, không phải hợp đồng bắt buộc:

| Kiểu triển khai | Cấu hình chính thường gặp | Nơi chứa virtual host/include | Nội dung tĩnh mặc định thường gặp | Log thường gặp |
| --- | --- | --- | --- | --- |
| Debian/Ubuntu, gói hệ điều hành | `/etc/nginx/nginx.conf` | `/etc/nginx/sites-available/`, `sites-enabled/`, `conf.d/` | `/var/www/html/` tùy gói/site | `/var/log/nginx/` |
| RHEL/Fedora và gói RPM tương tự | `/etc/nginx/nginx.conf` | `/etc/nginx/conf.d/*.conf` | `/usr/share/nginx/html/` | `/var/log/nginx/` |
| Image Nginx chính thức trong container | `/etc/nginx/nginx.conf` | `/etc/nginx/conf.d/*.conf` | `/usr/share/nginx/html/` | Thường ánh xạ ra stdout/stderr; xem cấu hình và image thực tế |
| Biên dịch từ mã nguồn với prefix mặc định | `/usr/local/nginx/conf/nginx.conf` | Do người cài tự thiết kế | `/usr/local/nginx/html/` | `/usr/local/nginx/logs/` |

Một số điều kiện làm bảng trên thay đổi:

- Gói do bên thứ ba cung cấp có thể chọn đường dẫn khác gói hệ điều hành.
- Lệnh khởi chạy có thể ghi đè đường dẫn cấu hình bằng `-c` và prefix bằng `-p`.
- Chỉ thị `root`, `alias`, `access_log`, `error_log` và đường dẫn tạm có thể đặt **bất kỳ nơi phù hợp** với quyền của tiến trình.
- `sites-available` và `sites-enabled` là **quy ước đóng gói/phân phối**, không phải hai thư mục mà Nginx tự động quét.
- Dữ liệu tạm có thể nằm dưới `/var/lib/nginx/`, `/var/cache/nginx/`, hoặc một đường dẫn khác tùy bản build và cấu hình.

Vì vậy, hãy **điều tra instance Nginx thực sự đang chạy**, thay vì suy đoán chỉ từ tên hệ điều hành.

### 1.1. Ba lệnh quan trọng

```bash
# Xem phiên bản, module và các đường dẫn đã được ấn định lúc build
nginx -V

# Kiểm tra cú pháp và tính hợp lệ cơ bản của cấu hình đang được nạp
sudo nginx -t

# In cấu hình chính và nội dung các file include đã được đọc
sudo nginx -T
```

Lệnh `nginx -V` thường in phần `configure arguments`, trong đó có thể thấy:

```text
--prefix=/usr/share/nginx
--conf-path=/etc/nginx/nginx.conf
--error-log-path=/var/log/nginx/error.log
--http-log-path=/var/log/nginx/access.log
--pid-path=/run/nginx.pid
--http-client-body-temp-path=/var/lib/nginx/body
--http-proxy-temp-path=/var/lib/nginx/proxy
```

**Đây là ví dụ về dạng đầu ra**, không phải bộ giá trị có mặt trên mọi máy. Hãy đọc giá trị thực tế của hệ thống; một số gói chỉ xuất ra các tùy chọn được truyền khi build.

`nginx -T` hữu ích để tìm chính xác file nào được include, directive nào được đặt trong `http`, `server` hoặc `location`. Nó có thể hiển thị đường dẫn riêng tư, header cố định hoặc thông tin nhạy cảm xuất hiện trong file cấu hình; chỉ chia sẻ đầu ra đã được kiểm tra và che thông tin cần bảo vệ.

Nếu máy chạy nhiều instance, lệnh `nginx` trong PATH có thể không phải binary hoặc file cấu hình của instance đang phục vụ traffic. Khi đó cần đối chiếu **binary, tham số khởi chạy, PID và cấu hình dịch vụ** của instance đích trước khi kết luận.

## 2. Bản đồ các vùng dữ liệu trên đĩa

Một cách bố trí điển hình của máy chạy Linux có thể hình dung như sau:

```text
/etc/nginx/                     ← cấu hình (đọc khi khởi động/reload)
├── nginx.conf                  ← cấu hình chính
├── mime.types                  ← bản đồ đuôi tệp → Content-Type
├── conf.d/                     ← các file *.conf được include
│   ├── app.conf
│   └── static.conf
├── sites-available/            ← có ở một số distro; nơi lưu cấu hình site
├── sites-enabled/              ← có ở một số distro; thường chứa symlink
├── snippets/                   ← đoạn cấu hình dùng chung (nếu tổ chức)
└── certs/                      ← vị trí minh họa cho TLS cert/key; có thể ở nơi khác

/srv/nginx-lab/public/          ← nội dung tĩnh được chọn qua root
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
└── images/
    └── logo.svg

/var/log/nginx/                 ← access/error log nếu cấu hình ghi ra file
├── access.log
├── error.log
├── nginx-lab-access.log
└── nginx-lab-error.log

/var/lib/nginx/                 ← ví dụ khu vực tạm; đường dẫn thay đổi
├── body/
└── proxy/

/var/cache/nginx/               ← ví dụ nơi lưu proxy cache nếu bật
└── api-cache/

/run/nginx.pid                  ← PID file runtime; một số hệ thống dùng đường dẫn khác
```

Bốn mục dễ bị trộn lẫn:

1. **Cấu hình** điều khiển cách Nginx xử lý traffic; việc lưu file cấu hình không tự khiến cấu hình mới có hiệu lực cho worker.
2. **Nội dung tĩnh** là tài nguyên Nginx đọc để gửi về client, được ánh xạ bởi `root`/`alias`. Nó không cần sống dưới `/etc/nginx/`.
3. **Log** là dữ liệu vận hành ghi trong quá trình xử lý; thường tăng theo request/error và cần rotation hoặc xuất sang hệ thống thu thập log.
4. **Tệp tạm/cache** là dữ liệu phát sinh trong runtime; có vòng đời, giới hạn dung lượng và quyền ghi khác nội dung tĩnh. Đừng xem chúng là kho tài liệu cần lưu trữ lâu dài.

## 3. Cấu hình: file chính và chuỗi include

### 3.1. `nginx.conf` không phải nơi bắt buộc đặt mọi virtual host

Cấu hình Nginx được tổ chức theo các **context**. Ví dụ sau minh họa cấu trúc, không yêu cầu thay thế nguyên file `nginx.conf` của gói đã cài:

```nginx
# Trích đoạn minh họa cho cấu trúc nginx.conf
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    access_log /var/log/nginx/access.log combined;
    error_log  /var/log/nginx/error.log warn;

    include /etc/nginx/conf.d/*.conf;
}
```

Tại đây:

- Context **main** (cấp cao nhất) chứa `worker_processes` và có thể chứa `pid`.
- Context **events** điều khiển các kết nối và sự kiện, ví dụ `worker_connections`.
- Context **http** chứa cấu hình HTTP chung, `log_format`, các vùng cache, `upstream`, và các `server`.
- Context **server** chọn cách lắng nghe theo cổng, hostname, TLS, logging và định tuyến.
- Context **location** chọn cách xử lý nhóm URI: trả file, reverse proxy, kiểm soát truy cập, cache, v.v.

Một file `/etc/nginx/conf.d/app.conf` được include **bên trong `http`** có thể chứa `upstream` và `server`. Nếu chèn cấu hình vào context không phù hợp, `nginx -t` sẽ báo lỗi kiểu “directive is not allowed here”.

Nginx chỉ xử lý những file **thực sự nằm trong chuỗi include**. Tạo file `/etc/nginx/conf.d/app.conf` sẽ không có tác dụng nếu `nginx.conf` không include đường dẫn hoặc glob tương ứng. Tương tự, file đặt trong `sites-available` không tự bật; trên hệ thống dùng quy ước đó, thường phải có symlink tương ứng trong `sites-enabled` và có `include` tới thư mục này.

### 3.2. Phân tách cấu hình để dễ quản lý

Có thể tổ chức theo chức năng:

| Tệp/thư mục | Trách nhiệm thích hợp | Ví dụ |
| --- | --- | --- |
| `nginx.conf` | Thiết lập toàn cục, `events`, `http`, các đường `include` | `worker_processes`, `log_format`, `include conf.d/*.conf` |
| `conf.d/app.conf` | Virtual host/app và upstream dùng riêng | `server_name`, `location /api/`, `proxy_pass` |
| `snippets/*.conf` | Đoạn cấu hình cần dùng lại, được include có chủ đích | Header proxy hoặc cấu hình TLS chung |
| `mime.types` | Ánh xạ kiểu MIME của các tài nguyên | `.css` → `text/css`, `.js` → kiểu MIME phù hợp |
| Thư mục chứng chỉ | Certificate chain và private key dùng cho HTTPS | `fullchain.pem`, `privkey.pem` |

Đường dẫn và tên file trong bảng mang tính tổ chức. Phân tách file **không thay đổi scope** của directive: một đoạn `include` vẫn được xử lý tại **context nơi nó được gọi**.

### 3.3. Đường dẫn tương đối và tiền tố Nginx

Nginx có khái niệm **prefix path** (xem `--prefix` khi build và tùy chọn `-p` lúc chạy). Nhiều directive cho phép dùng đường dẫn tương đối, chẳng hạn `logs/error.log` hoặc `html`, và khi đó đường dẫn được giải quyết theo prefix hay quy tắc cụ thể của directive. Ngược lại, đường dẫn bắt đầu bằng `/` là đường dẫn tuyệt đối trên Linux.

Ví dụ:

```nginx
# Dạng đường dẫn tương đối: chịu ảnh hưởng của prefix
error_log logs/error.log warn;

# Dạng tuyệt đối: vị trí được chỉ rõ
error_log /var/log/nginx/error.log warn;
```

Để vận hành dễ dự đoán, nên dùng **đường dẫn tuyệt đối cho site content, log, certificate, temp/cache** trong ví dụ triển khai và xác nhận binary đang chạy dùng prefix nào. Đừng chuyển các đường dẫn tương đối từ máy này sang máy khác rồi mặc định chúng sẽ trỏ cùng một vị trí.

## 4. Tổ chức virtual host và reverse proxy trong file cấu hình

Giả sử bạn muốn một Nginx nhận request đến `nginx-lab.example`, phục vụ file tĩnh dưới `/static/` và chuyển `/api/` sang hai backend nội bộ. Trên môi trường có `include /etc/nginx/conf.d/*.conf;` trong context `http`, có thể đặt nội dung sau vào **file cấu hình site**.

```nginx
# Ví dụ: /etc/nginx/conf.d/nginx-lab.conf
# File này được include trong context http {}

upstream app_pool {
    server 127.0.0.1:8081;
    server 127.0.0.1:8082;
    keepalive 16;
}

server {
    listen 80;
    server_name nginx-lab.example;

    root /srv/nginx-lab/public;
    index index.html;

    access_log /var/log/nginx/nginx-lab-access.log combined;
    error_log  /var/log/nginx/nginx-lab-error.log warn;

    location / {
        try_files $uri $uri/ =404;
    }

    location /static/ {
        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Các đường dẫn ở ví dụ thực hiện hai công việc **rất khác nhau**:

- `root /srv/nginx-lab/public;` là nơi **đọc tệp cho request nội dung tĩnh**. Ví dụ `GET /static/app.css` tìm tệp `/srv/nginx-lab/public/static/app.css`.
- `access_log` và `error_log` là nơi **ghi sự kiện trong quá trình chạy**, không phải nguồn nội dung trả về trình duyệt.
- `proxy_pass http://app_pool;` định tuyến `/api/` qua mạng đến backend. Nội dung backend không bắt buộc được lưu trong `/srv/nginx-lab/public`.
- `keepalive 16` ở upstream mô tả cache các kết nối upstream nhàn rỗi theo worker, không phải đường dẫn đĩa hay số kết nối đồng thời tối đa.

Trong ví dụ, `proxy_pass` **không có phần URI ở cuối**; Nginx thường chuyển tiếp URI gốc của `/api/...` tới backend (trừ trường hợp xử lý rewrite/internal redirect làm thay đổi URI). Đừng chỉ nhìn tên thư mục để suy đoán URI sẽ bị bỏ tiền tố.

### 4.1. Tách file cấu hình, mã nguồn và dữ liệu ứng dụng

Một cấu trúc triển khai dễ quản trị có thể là:

```text
/etc/nginx/conf.d/nginx-lab.conf      # Nginx đọc cấu hình
/srv/nginx-lab/public/index.html      # Nginx đọc để trả tệp
/srv/nginx-lab/public/static/app.css  # Nginx đọc để trả tệp
/srv/nginx-lab/private/               # Không ánh xạ trực tiếp qua root/alias
/var/log/nginx/nginx-lab-access.log   # Nginx ghi log nếu được cấu hình
```

Không đặt private key, mật khẩu, file `.env`, tệp backup hoặc cấu hình nội bộ trong document root. Nếu không cần client tải một tài nguyên, tránh để nó nằm dưới cây thư mục được phục vụ công khai. Phân quyền filesystem vẫn cần thiết dù có rule chặn URI.

## 5. Nội dung tĩnh: hiểu chính xác `root` và `alias`

Đây là nguồn của rất nhiều lỗi “đã chép file đúng thư mục nhưng Nginx vẫn trả 404”.

### 5.1. `root`: ghép đường dẫn gốc với URI

Ví dụ:

```nginx
server {
    listen 80;
    server_name static.example;
    root /srv/web/public;

    location /images/ {
        try_files $uri =404;
    }
}
```

Ánh xạ:

| Request URI | Tệp mà Nginx sẽ tìm theo `root` |
| --- | --- |
| `/index.html` | `/srv/web/public/index.html` |
| `/images/logo.png` | `/srv/web/public/images/logo.png` |
| `/images/icons/menu.svg` | `/srv/web/public/images/icons/menu.svg` |

Với `root`, phần URI vẫn nằm trong đường dẫn filesystem.

### 5.2. `alias`: thay thế tiền tố URI bằng đường dẫn khác

Ví dụ:

```nginx
location /downloads/ {
    alias /srv/releases/;
}
```

Khi client yêu cầu `/downloads/app.zip`, Nginx tìm `/srv/releases/app.zip`, **không phải** `/srv/releases/downloads/app.zip`. Ở dạng location prefix như trên, cặp dấu `/` cuối của `/downloads/` và `/srv/releases/` giúp ánh xạ rõ ràng.

| Directive | URI `/downloads/app.zip` | Đường dẫn tệp |
| --- | --- | --- |
| `root /srv/releases;` trong `location /downloads/` | Giữ tiền tố `/downloads/` | `/srv/releases/downloads/app.zip` |
| `alias /srv/releases/;` trong `location /downloads/` | Thay `/downloads/` bằng thư mục alias | `/srv/releases/app.zip` |

`alias` là cơ chế tiện lợi nhưng cần thận trọng khi dùng location regex, biến và các quy tắc kiểm soát truy cập. Bắt đầu từ prefix location rõ ràng, kiểm tra từng URI thực tế, và không dùng một alias trỏ rộng vào thư mục chứa dữ liệu bí mật.

### 5.3. Quyền đọc, đường dẫn cha và 403

Nginx worker phải có quyền **đọc file** và quyền **đi xuyên qua từng thư mục cha** trên đường dẫn để đọc nội dung tĩnh. Quyền đọc trên `app.css` không giúp ích nếu worker không có quyền truy cập `/srv/nginx-lab/public`.

Các yếu tố cần kiểm tra khi thấy `403 Forbidden`:

- Quyền filesystem và owner/group của file **và các thư mục cha**.
- User/group mà Nginx worker thực sự chạy; có thể là `www-data`, `nginx` hoặc UID khác.
- SELinux/AppArmor hay ràng buộc sandbox nếu hệ thống sử dụng.
- Có file index đúng tên không; Nginx có thể trả 403 khi request một directory không có index và tắt directory listing.
- Có `deny`, `auth_basic`, rule kiểm soát truy cập hay location khác ghi đè không.

Có thể kiểm tra trên máy Linux:

```bash
# Thay đường dẫn bằng tài nguyên thực tế
ls -ld /srv /srv/nginx-lab /srv/nginx-lab/public
ls -l /srv/nginx-lab/public/index.html
namei -l /srv/nginx-lab/public/index.html

# Xem Nginx process; tài khoản worker có thể khác tài khoản master
ps -eo user,pid,ppid,comm | grep nginx
```

Tránh cách khắc phục bằng `chmod -R 777`. Hãy thiết lập quyền đọc và traverse đúng cho tài khoản worker, giữ quyền ghi cho tài khoản triển khai nội dung, và không cho web server ghi vào toàn bộ code/config nếu không cần.

## 6. Log: access, error, nơi ghi thực tế và vòng đời

### 6.1. Access log ghi request; error log ghi sự kiện và lỗi

```nginx
http {
    log_format upstream_trace
        '$remote_addr "$request" status=$status '
        'rt=$request_time upstream=$upstream_addr '
        'urt=$upstream_response_time';

    server {
        listen 80;
        server_name logs.example;

        access_log /var/log/nginx/logs-example-access.log upstream_trace;
        error_log  /var/log/nginx/logs-example-error.log warn;

        location /api/ {
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

`log_format` thuộc context `http`; `access_log` có thể đặt trong `http`, `server` hoặc `location` (với phạm vi áp dụng tương ứng). `error_log` có thể được đặt ở các context thích hợp và quy định mức log.

Hai dạng log trả lời những câu hỏi khác nhau:

| Dữ liệu | Dùng để làm gì? | Ví dụ chỉ dấu |
| --- | --- | --- |
| **Access log** | Ai gọi URL nào, trạng thái đáp ứng, thời gian, upstream nào được sử dụng | `GET /api/users`, `200`, `$request_time`, `$upstream_addr` |
| **Error log** | Lỗi file, upstream, socket, timeout, cấu hình runtime, cảnh báo | `permission denied`, `no live upstreams`, `upstream timed out` |

Một HTTP 404 vẫn có thể xuất hiện trong access log; điều này không có nghĩa Nginx nhất thiết ghi một dòng error log tương ứng. Log phụ thuộc `log level`, vị trí đặt directive và tình trạng request.

### 6.2. Log có thể không nằm trong `/var/log/nginx`

Trong container, image Nginx chính thức thường dùng liên kết từ đường dẫn access/error log đến `/dev/stdout` và `/dev/stderr`. Khi đó ứng dụng điều phối container thu thập chúng, ví dụ qua:

```bash
docker logs <nginx-container-name>
```

Trên máy dùng systemd, thông tin start/stop của service cũng có thể được thu thập bằng:

```bash
journalctl -u nginx
```

Tuy nhiên, `journalctl` **không tự thay thế** access log cấu hình ghi vào file. Cũng có triển khai gửi log tới `syslog` hoặc pipeline tập trung. Khi “không thấy log”, kiểm tra directive và môi trường thu thập trước khi kết luận Nginx không ghi nhận request.

### 6.3. Log rotation và quyền ghi

Log tăng liên tục theo lưu lượng. Trên nhiều Linux distribution, `logrotate` hoặc một dịch vụ thu thập log quản lý thời gian lưu giữ và kích thước. Khi xoay log bằng cách đổi tên file cũ, Nginx có thể vẫn giữ **file descriptor** trỏ tới file đã đổi tên. Sau rotation, có thể yêu cầu Nginx mở lại file log:

```bash
sudo nginx -s reopen
```

Cách chính xác cần phù hợp với hệ thống logrotate/service hiện hành. Không xóa hoặc đổi tên file log thủ công rồi mặc định worker sẽ tự ghi sang file mới ngay.

Log cũng có thể chứa địa chỉ IP, URL query, cookie hoặc header nhạy cảm nếu được cấu hình ghi chúng. Chỉ log dữ liệu cần chẩn đoán, phân quyền đọc log và đặt chính sách lưu giữ hợp lý.

## 7. Thư mục tạm: request body và response buffering

Nginx có thể phải ghi dữ liệu tạm xuống đĩa, đặc biệt khi request hoặc response **lớn hơn vùng buffer** hoặc khi tính năng cụ thể yêu cầu.

### 7.1. Những loại đường dẫn tạm phổ biến

| Chỉ thị | Dữ liệu tương ứng | Khi thường cần quan tâm |
| --- | --- | --- |
| `client_body_temp_path` | Body request client cần lưu tạm | Upload file lớn, request buffering, body vượt buffer |
| `proxy_temp_path` | Response từ HTTP upstream được Nginx buffer ra đĩa | Reverse proxy, response lớn, client đọc chậm |
| `fastcgi_temp_path` | Response tạm của FastCGI | Nginx trước PHP-FPM/FastCGI |
| `uwsgi_temp_path` | Response tạm của uWSGI | Ứng dụng uWSGI |
| `scgi_temp_path` | Response tạm của SCGI | Backend SCGI |

Nginx có thể xử lý dữ liệu **hoàn toàn trong bộ nhớ**, tùy kích thước, bộ đệm và cấu hình. Không nên khẳng định mọi request đều tạo ra một tệp tạm.

Ví dụ cấu hình đặt hai vùng tạm riêng:

```nginx
http {
    client_body_temp_path /var/lib/nginx/body 1 2;
    proxy_temp_path       /var/lib/nginx/proxy 1 2;

    client_max_body_size 20m;

    server {
        listen 80;

        location /upload/ {
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

Tham số `1 2` quy định cấu trúc thư mục con dùng cho tệp tạm, không phải số lượng body hoặc số giờ giữ tệp. Bạn phải bảo đảm phân vùng tồn tại, đủ dung lượng và Nginx có quyền phù hợp; việc tạo cấu trúc con cũng phụ thuộc quá trình khởi tạo và quyền của instance.

Lưu ý sự khác biệt:

- `client_max_body_size 20m` kiểm soát kích thước body request tối đa và có thể dẫn đến **413 Request Entity Too Large** khi vượt ngưỡng.
- `client_body_buffer_size` kiểm soát mức buffer cho body trước khi Nginx cần ghi xuống file tạm, tùy cách xử lý request.
- `proxy_buffering` và các chỉ thị buffer/temp liên quan ảnh hưởng cách Nginx nhận và giữ response upstream; khi tắt `proxy_buffering`, luồng response được chuyển tiếp theo hướng streaming và không dùng cơ chế proxy response temp file thông thường.
- `proxy_max_temp_file_size` giới hạn kích thước proxy temp file cho response buffering; đặt `0` có thể vô hiệu việc ghi **proxy response** xuống tệp tạm, không đồng nghĩa vô hiệu tất cả tệp tạm của Nginx.

Trong một tải upload lớn, giới hạn body, dung lượng phân vùng temp, timeout và tốc độ backend cần được xem xét cùng nhau. Tăng `client_max_body_size` một mình không giải quyết lỗi hết đĩa ở nơi lưu body.

### 7.2. Thư mục tạm không phải cache

Tệp tạm hỗ trợ xử lý request/response trong thời gian ngắn. **Proxy cache** lưu response có thể được tái sử dụng cho request khác và có chính sách khóa cache, hạn sử dụng, mức dung lượng.

Ví dụ vùng cache:

```nginx
http {
    proxy_cache_path /var/cache/nginx/api-cache
        levels=1:2
        keys_zone=api_cache:10m
        max_size=1g
        inactive=30m
        use_temp_path=off;

    upstream app_pool {
        server 127.0.0.1:8081;
    }

    server {
        listen 80;

        location /public-api/ {
            proxy_pass http://app_pool;
            proxy_cache api_cache;
            proxy_cache_valid 200 1m;
        }
    }
}
```

Giải nghĩa:

- `proxy_cache_path` định nghĩa **vị trí cache trên đĩa** và vùng metadata dùng chung trong shared memory; `keys_zone=api_cache:10m` không đồng nghĩa cache chỉ được lưu 10 MB trên đĩa.
- `max_size=1g` đặt ngưỡng dung lượng cache để quá trình quản lý cache loại bớt dữ liệu; nó không thay thế giám sát dung lượng phân vùng.
- `inactive=30m` quy định ngưỡng không được truy cập để cache item có thể bị loại; khác với thời gian tươi mới của response.
- `proxy_cache_valid 200 1m` quy định thời hạn cache cho response 200 trong phạm vi ví dụ, nếu không bị những quy tắc khác chi phối.
- `use_temp_path=off` khiến Nginx đặt các tệp tạm phục vụ ghi cache trong cùng cây cache, giúp tránh tình huống đổi tên file qua hai filesystem khác nhau.
- `proxy_cache` trong `location` mới bật việc **sử dụng cache đã định nghĩa** cho các request được khớp.

Cấu hình này chỉ dùng để học cơ chế và giả định endpoint là dữ liệu công khai có thể cache. Với API có dữ liệu theo user, cookie, `Authorization`, nội dung nhạy cảm hoặc chính sách `Cache-Control`, cần thiết kế cache key, điều kiện bypass/no-cache và hành vi header đúng trước khi bật cache.

### 7.3. Dấu hiệu lỗi từ thư mục tạm/cache

| Dấu hiệu | Khả năng liên quan filesystem | Hướng kiểm tra |
| --- | --- | --- |
| Upload lớn thất bại nhưng request nhỏ bình thường | Body vượt giới hạn hoặc thư mục body temp không ghi được/đầy | `client_max_body_size`, error log, dung lượng, quyền temp |
| Error log báo `No space left on device` | Hết dung lượng hoặc inode ở phân vùng temp/cache/log | `df -h`, `df -i`, đường dẫn temp/cache thực tế |
| Error log báo `Permission denied` khi mở tệp tạm | Worker không có quyền cần thiết | User worker, quyền đường dẫn và thư mục cha, SELinux |
| Cache MISS liên tục | Cache chưa bật, key khác, cache không hợp lệ hoặc không ghi được | `proxy_cache`, header upstream, cache log/status nếu có, quyền cache |
| Response lớn gây I/O disk tăng | Buffering hoặc cache đang ghi xuống đĩa | `proxy_buffering`, `proxy_temp_path`, `proxy_cache_path` và phân vùng đích |

Nên giám sát **dung lượng, inode và I/O** của filesystem chứa temp/cache; các request HTTP có thể thất bại khi những khu vực này cạn tài nguyên, ngay cả khi dung lượng document root còn nhiều.

## 8. TLS/HTTPS: tệp chứng chỉ thuộc vùng cấu hình bảo mật

Nginx ở cổng 443 thường cần các file chứng chỉ và private key:

```nginx
server {
    listen 443 ssl;
    server_name secure.example;

    ssl_certificate     /etc/letsencrypt/live/secure.example/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/secure.example/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8081;
    }
}
```

Đường dẫn trên chỉ là một ví dụ khi sử dụng Let’s Encrypt. Máy khác có thể dùng `/etc/nginx/certs/`, secret mount của container hoặc cơ chế quản lý chứng chỉ khác.

Nguyên tắc vận hành:

- File **private key** cần được bảo vệ nghiêm ngặt, không đưa vào document root hay repository công khai.
- Nginx phải đọc được đường dẫn chứng chỉ/key trong giai đoạn khởi động hoặc reload theo đặc quyền của tiến trình và cách triển khai.
- Một số file chứng chỉ trong `/etc/letsencrypt/live/` là **symlink**; quyền và tồn tại của đích symlink cũng quan trọng.
- Khi đổi hoặc gia hạn chứng chỉ trên đĩa, cần bảo đảm Nginx nạp lại chứng chỉ đúng quy trình; việc thay nội dung file không tự đảm bảo worker hiện tại sử dụng ngay bản mới.
- Thư mục cert/key **không** phải thư mục proxy cache, nội dung tĩnh hay log.

Cấu trúc filesystem không thay đổi bản chất reverse proxy TLS: client có thể kết nối HTTPS/HTTP/2 đến Nginx, trong khi backend dùng một kết nối HTTP/1.1 riêng hoặc giao thức khác theo `proxy_pass`, `grpc_pass` và cấu hình tương ứng.

## 9. Phân quyền theo mục đích

Các vùng dữ liệu cần quyền khác nhau:

| Vùng | Nginx thường cần | Quyền quản trị mong muốn |
| --- | --- | --- |
| `/etc/nginx/` và các file cấu hình | Đọc khi khởi động/reload; các file cấu hình nhạy cảm được bảo vệ | Chỉ người/quy trình triển khai được sửa |
| File TLS private key | Đọc bằng ngữ cảnh đủ quyền lúc khởi động/reload | Hạn chế tối đa người dùng có quyền đọc |
| Document root | Worker đọc file, traverse các thư mục | Quản lý nội dung bởi tài khoản deploy; hạn chế quyền ghi của worker |
| `/var/log/nginx/` | Nginx cần có thể mở/ghi log theo cách khởi động và phân quyền | Log được bảo vệ, rotation và retention |
| Temp/cache | Worker và tiến trình liên quan cần tạo/đọc/ghi dữ liệu | Chỉ cấp quyền cho tài khoản cần thiết, quản lý dung lượng |
| PID/runtime | Tiến trình quản lý tạo/cập nhật PID, socket nếu có | Phù hợp với service manager và quyền thư mục runtime |

Trên hệ thống Linux phổ biến, Nginx **master** có thể chạy với đặc quyền cao để bind cổng thấp và mở một số tài nguyên, trong khi **worker** chạy bằng tài khoản hạn chế theo `user`. Không dựa vào giả định “master là root nên worker đọc được mọi tệp”.

Khi chạy container, UID/GID, volume bind mount, read-only root filesystem, tmpfs và chính sách orchestrator có thể quyết định Nginx có quyền đọc config/static hoặc ghi temp/cache/log hay không. Ví dụ một container bật read-only root filesystem thường cần một volume hoặc tmpfs ghi được cho các đường dẫn runtime thiết yếu, cùng cấu hình phù hợp nếu dùng Nginx không đặc quyền.

## 10. Tổ chức thư mục trong container và volume mount

Trong container, hãy phân biệt **filesystem của image**, **filesystem trong container đang chạy** và **filesystem host được mount**.

Ví dụ minh họa:

```yaml
services:
  nginx:
    image: nginx:stable
    ports:
      - "8080:80"
    volumes:
      - ./nginx/conf.d:/etc/nginx/conf.d:ro
      - ./site/public:/usr/share/nginx/html:ro
```

Với cấu hình này:

- File `./nginx/conf.d/*.conf` trên máy chạy Compose xuất hiện trong `/etc/nginx/conf.d/` của container dưới dạng **read-only mount**.
- File `./site/public/index.html` được đưa tới `/usr/share/nginx/html/index.html` trong container.
- Việc mount thư mục host lên `/etc/nginx/conf.d` **che nội dung sẵn có của thư mục đích trong image**. Phải bảo đảm thư mục mount có đủ file cấu hình cần thiết.
- Cấu hình site phải dùng đúng `root` theo đường dẫn **bên trong container**. Nếu file cấu hình site viết `root /srv/nginx-lab/public;` nhưng Compose chỉ mount vào `/usr/share/nginx/html`, Nginx sẽ không tự tìm được file.
- Ví dụ không cấu hình riêng temp/cache; vị trí thật và khả năng ghi phụ thuộc image/container runtime.

Trong container, thường xem log bằng `docker logs` hoặc hệ thống log tập trung; không nên tự ý thay symlink log của image mà chưa có kế hoạch thu thập log. Tài nguyên tĩnh và cấu hình có thể mount read-only, nhưng thư mục tạm và cache (nếu dùng) cần quyền ghi phù hợp.

## 11. Quy trình kiểm tra thực tế sau khi cài Nginx

Đây là trình tự kiểm tra mang tính học tập trên một Linux host. Không cần thực hiện các lệnh thay đổi hệ thống nếu chỉ đang đọc bài; khi triển khai thực tế, thay đường dẫn và domain theo instance của bạn.

### Bước 1. Xác định Nginx thực sự dùng file nào

```bash
nginx -V
sudo nginx -t
sudo nginx -T
```

Đối chiếu `--conf-path`, `--prefix`, `--error-log-path` và các `--http-...-temp-path`. Trong `nginx -T`, tìm các directive `include`, `root`, `alias`, `access_log`, `error_log`, `proxy_cache_path` và `client_body_temp_path`, `proxy_temp_path`.

### Bước 2. Lập bảng đường dẫn của site

Ví dụ, từ cấu hình đang chạy:

| Câu hỏi | Đường dẫn mẫu cần xác nhận |
| --- | --- |
| Cấu hình chính nằm ở đâu? | `/etc/nginx/nginx.conf` |
| Site được include từ đâu? | `/etc/nginx/conf.d/nginx-lab.conf` |
| URI `/static/app.css` lấy file nào? | `/srv/nginx-lab/public/static/app.css` |
| Log cho site này ghi ở đâu? | `/var/log/nginx/nginx-lab-access.log` và `nginx-lab-error.log` |
| Request body tạm ghi ở đâu? | Kết quả `client_body_temp_path` hoặc đường dẫn mặc định build |
| Proxy cache có bật không, lưu ở đâu? | Cặp `proxy_cache_path` và `proxy_cache` tương ứng |

### Bước 3. Kiểm tra tồn tại, quyền và dung lượng

```bash
ls -ld /etc/nginx /var/log/nginx /srv/nginx-lab/public
ls -l /srv/nginx-lab/public/index.html
namei -l /srv/nginx-lab/public/index.html

# Kiểm tra dung lượng và inode trên filesystem liên quan
df -h /var/log/nginx
df -i /var/log/nginx

# Nếu có /var/lib/nginx, xem dung lượng trong vùng runtime
du -sh /var/lib/nginx
```

Không áp dụng `du -sh /var/lib/nginx` nếu đường dẫn thực tế khác. Đặc biệt, không xóa hàng loạt tệp tạm/cache khi instance đang phục vụ traffic mà chưa hiểu tác động tới request và cache.

### Bước 4. Kiểm tra cấu hình và thử HTTP

```bash
sudo nginx -t

# Với cấu hình server_name ở ví dụ trước:
curl -i -H 'Host: nginx-lab.example' http://127.0.0.1/static/app.css
curl -i -H 'Host: nginx-lab.example' http://127.0.0.1/api/health
```

Lệnh `curl` thứ nhất kiểm tra **document root và URI mapping**. Lệnh thứ hai kiểm tra **routing reverse proxy và backend**. Kết quả phụ thuộc nội dung triển khai: 404 có thể là thiếu file, 403 liên quan quyền hoặc policy, 502/504 thường dẫn tới kiểm tra upstream.

Khi thay cấu hình, chỉ reload sau khi `nginx -t` hợp lệ và theo quy trình dịch vụ phù hợp, ví dụ:

```bash
sudo systemctl reload nginx
# Hoặc trên instance được quản lý bằng nginx signal:
sudo nginx -s reload
```

Hai cách trên là các **phương thức thay thế theo cách Nginx được quản lý**, không cần chạy cả hai liên tiếp.

### Bước 5. Đối chiếu access/error log

```bash
# Chỉ dùng các file này nếu chúng đúng với cấu hình thực tế
tail -n 30 /var/log/nginx/nginx-lab-access.log
tail -n 30 /var/log/nginx/nginx-lab-error.log
```

Đối chiếu URI, HTTP status, response time, upstream address và error message (nếu có). Nếu chạy trong container, ưu tiên nguồn log thực tế của image/orchestrator.

## 12. Các tình huống chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác nhận / xử lý |
| --- | --- | --- |
| Đã thêm `conf.d/new.conf` nhưng virtual host chưa chạy | File không nằm trong chuỗi `include`; chưa reload; instance khác | Xem `nginx -T` đúng instance, kiểm tra include, `nginx -t` và reload |
| Có file `/srv/web/public/app.js` nhưng URL `/assets/app.js` trả 404 | `root` ghép URI thành một đường dẫn khác | Ánh xạ lại đường dẫn thực; cân nhắc `alias` khi muốn bỏ prefix URL |
| Trả 403 cho nội dung tĩnh | Thiếu quyền traverse/read; thiếu index; deny rule; SELinux | Xem error log, `namei -l`, user worker, rule truy cập |
| Tạo file access log nhưng không thấy request | `access_log` đang dùng path khác, tắt log, container log ra stdout hoặc request đi tới server khác | `nginx -T`, kiểm tra server/location match, pipeline log |
| Đổi tên `access.log` nhưng Nginx vẫn ghi file cũ | Worker giữ file descriptor cũ | Áp dụng logrotate/reopen đúng quy trình |
| Upload lớn nhận 413 | `client_max_body_size` thấp hơn body | Kiểm tra cấu hình tại `http`/`server`/`location` |
| Request lớn báo không thể ghi temporary file | Temp path không có quyền hoặc không còn dung lượng/inode | Kiểm tra đường dẫn thực, `df -h`, `df -i`, error log |
| Cache không có file trên đĩa | Chưa bật `proxy_cache`, không đủ điều kiện cache hoặc đường dẫn cache khác | Xem cặp directive cache, policy response, cache logging |
| Container trả 404 dù host có file | Mount nhầm thư mục, sai path trong container, host path bị thay | Đối chiếu mount thực tế và `root` bên trong container |
| Nginx không start sau khi thêm TLS | Cert/key path sai, symlink hỏng hoặc quyền đọc không phù hợp | `nginx -t`, error log, sự tồn tại và quyền đường dẫn |
| Log xuất hiện `upstream timed out` | Backend chậm, không phản hồi hoặc route/network sai | Phân tích upstream addr/time, kiểm tra tiến trình backend và socket; không vội sửa document root |
| Cấu hình đặt `log_format` trong `server` báo lỗi | Directive được đặt sai context | Chuyển `log_format` lên context `http` tương ứng |

## 13. Bài tập vận dụng

### Bài tập 1: Phân loại đường dẫn

Xem danh sách sau và xác định nhóm chức năng:

```text
/etc/nginx/conf.d/app.conf
/srv/app/public/logo.svg
/var/log/nginx/app-error.log
/var/lib/nginx/body
/var/cache/nginx/api-cache
/run/nginx.pid
/etc/letsencrypt/live/site.example/privkey.pem
```

**Đáp án:** Lần lượt là cấu hình site; nội dung tĩnh; error log; body request tạm; proxy cache; PID runtime; TLS private key. Mỗi nhóm có yêu cầu bảo mật, vòng đời và quyền truy cập khác nhau.

### Bài tập 2: Truy tìm đường dẫn khi dùng `root`/`alias`

Với:

```nginx
location /media/ {
    root /srv/site;
}

location /downloads/ {
    alias /srv/releases/;
}
```

Hỏi:

1. `GET /media/a.jpg` tìm tệp nào?
2. `GET /downloads/a.zip` tìm tệp nào?

**Đáp án:** Lần lượt là `/srv/site/media/a.jpg` và `/srv/releases/a.zip`. `root` giữ lại toàn bộ URI; `alias` thay tiền tố khớp location.

### Bài tập 3: Tìm nguyên nhân lỗi upload

Nginx trả lỗi 500/502 khi upload file rất lớn. File nhỏ vẫn hoạt động. Error log cho thấy `No space left on device` tại thư mục body temp; trong khi `/srv/site/public` còn trống 50 GB. Giải thích và đề xuất hướng xử lý.

**Đáp án:** Document root và body temp có thể nằm ở **hai filesystem khác nhau**. Kiểm tra chính xác `client_body_temp_path`, dung lượng/inode, quyền ghi và giới hạn upload; giải quyết tài nguyên của filesystem temp theo quy trình vận hành. Việc tăng dung lượng document root hoặc chỉ tăng `client_max_body_size` sẽ không giải quyết tình huống hết đĩa ở temp.

### Bài tập 4: Nginx chạy trong Docker

Bạn mount `./public` vào `/usr/share/nginx/html` nhưng cấu hình site giữ `root /srv/app/public;`. Trình duyệt nhận 404 cho `/index.html`. Vì sao?

**Đáp án:** Nginx ánh xạ URI theo `root` **trong namespace filesystem của container**. File đã được mount vào `/usr/share/nginx/html` nhưng cấu hình lại tìm `/srv/app/public/index.html`. Sửa `root` phù hợp với mount hoặc mount dữ liệu vào đường dẫn mong muốn.

## 14. Những nguyên tắc cần giữ khi vận hành

Khi bắt đầu với một Nginx chưa quen thuộc, luôn xác định **binary đang chạy → file cấu hình chính → chuỗi include → virtual host/location → đường dẫn tệp thực**. Từ đó, phân biệt khu vực **chỉ đọc để phục vụ client**, nơi **ghi log**, nơi **ghi tạm để xử lý request/response** và nơi **cache có chính sách**.

Một site Nginx vận hành ổn định không chỉ cần cú pháp hợp lệ: còn cần đúng đường dẫn, đúng quyền của worker, đủ dung lượng cho log/temp/cache, quy trình TLS certificate và log rotation phù hợp. Các kiểm tra này tạo nền tảng để tiếp tục học reverse proxy, cân bằng tải, caching và chẩn đoán lỗi trước backend.
