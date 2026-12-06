# Gỡ cấu hình mặc định và chuẩn bị cấu hình thực hành tối thiểu

## 1. Vì sao cần chuẩn hóa cấu hình trước khi thực hành?

Sau khi cài Nginx, nhiều bản phân phối tự bật một virtual host mặc định. Truy cập địa chỉ máy chủ có thể thấy trang **Welcome to nginx!**, nhưng trang này chưa chứng minh rằng cấu hình của bài thực hành đang được sử dụng. Khi thêm một `server` block mới mà vẫn để cấu hình mặc định, request có thể tiếp tục vào virtual host cũ, dẫn tới nhầm lẫn khi kiểm tra `server_name`, `location`, `upstream` hoặc TLS.

Bài học thuộc chương **Cài đặt** của mô-đun **NETWORK_PROXY_NGINX**. Mục tiêu lâu dài của mô-đun là cấu hình Nginx làm web server và reverse proxy, tổ chức virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, giới hạn truy cập, giới hạn lưu lượng, logging và xử lý lỗi trước backend. Trước khi chuyển sang những chức năng đó, chúng ta cần có một môi trường **tối thiểu, chạy được, dễ kiểm tra và dễ khôi phục**.

Trong bài này, “gỡ cấu hình mặc định” có nghĩa là **ngăn virtual host mặc định không mong muốn được nạp**, không có nghĩa là gỡ phần mềm Nginx, xóa toàn bộ `nginx.conf` hoặc tắt các mô-đun cần thiết.

### Kết quả mong đợi

Sau khi hoàn thành, người học có thể:

1. Xác định chính xác file cấu hình chính và các file `include` có hiệu lực.
2. Phân biệt cách bố trí cấu hình thường gặp trên Debian/Ubuntu, các hệ dùng `conf.d` và image Docker chính thức.
3. Vô hiệu hóa đúng virtual host mặc định, giữ khả năng khôi phục.
4. Tạo một server thực hành độc lập, nghe tại **`127.0.0.1:8080`**, phục vụ trang HTML và endpoint `/healthz`.
5. Kiểm thử cú pháp, reload an toàn, xác minh HTTP response, access log và xử lý lỗi thường gặp.
6. Hiểu vì sao cấu hình tối thiểu này là điểm xuất phát để thêm reverse proxy, TLS và các chức năng nâng cao ở bài sau.

**Phạm vi:** các lệnh shell minh họa chạy trong môi trường Linux có Nginx đã cài và quyền `sudo` thích hợp. Nếu dùng container hoặc Nginx do công cụ khác quản lý, áp dụng các nguyên tắc tương đương và theo đường dẫn thực tế. Không sao chép các lệnh thay đổi file lên máy production khi chưa xác định rõ cấu hình đang phục vụ lưu lượng thật.

## 2. Tư duy đúng: Nginx nạp cấu hình như thế nào?

### 2.1. File chính và các file được include

Trên nhiều bản cài Linux, file chính là `/etc/nginx/nginx.conf`. File này thường chứa các khối `events` và `http`, trong đó `http` lại `include` những tệp định nghĩa virtual host.

~~~text
nginx (master process)
└── đọc nginx.conf
    ├── cấu hình process/events
    └── http { ... }
        ├── include .../conf.d/*.conf
        │   └── các server { ... }
        └── include .../sites-enabled/*
            └── các server { ... }
~~~

Sơ đồ chỉ mô tả **cách tổ chức thường gặp**. Nginx không bắt buộc mọi bản phân phối phải có cả hai thư mục; những đường dẫn được nạp phụ thuộc vào `include` thực sự trong file chính. Có bản cài không dùng `sites-available`, có bản dùng cả hai nhóm, có bản đặt cấu hình ở đường dẫn riêng với tùy chọn `-c`.

Ví dụ một file virtual host **được include bên trong `http`**:

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name localhost;

    location / {
        return 200 "Hello from nginx\n";
    }
}
~~~

Đoạn trên chỉ chứa `server` block. **Không** đặt thêm `http { ... }` bao quanh nó nếu file đã được include từ bên trong `http`; làm vậy sẽ tạo lỗi ngữ cảnh cấu hình.

### 2.2. Vì sao virtual host mặc định gây nhầm lẫn?

Nginx chọn `server` block dựa trên địa chỉ IP/port nhận kết nối, `listen`, tên host từ request và các quy tắc mặc định. Khi không tìm được tên host khớp, Nginx sử dụng **default server** của cặp địa chỉ/port tương ứng. Default server có thể được chỉ định bằng tham số `default_server`; nếu không, server đầu tiên được nạp cho cặp địa chỉ/port có thể đảm nhiệm vai trò mặc định.

Điều này tạo ra ba tình huống:

- Bạn thêm file `lab.conf` nhưng trình duyệt vẫn thấy trang chào Nginx: request có thể đang vào virtual host mặc định ở cổng 80.
- Bạn cấu hình `server_name example.test` nhưng truy cập bằng IP: tên host không khớp nên request có thể rơi vào default server của port đó.
- Bạn thêm `default_server` trùng cho cùng một cặp địa chỉ/port: `nginx -t` có thể báo duplicate default server.

**Không nên giải quyết bằng cách xóa hàng loạt file trong `/etc/nginx`.** Phải nhìn vào cấu hình hiệu lực và đường dẫn include trước khi chỉnh.

## 3. Xác định trạng thái hiện tại

### 3.1. Kiểm tra bản cài và tiến trình

Trước khi thay đổi, dùng:

~~~bash
nginx -v
nginx -V 2>&1
sudo nginx -t
systemctl status nginx --no-pager
~~~

- `nginx -v` hiển thị phiên bản Nginx.
- `nginx -V` cho thấy tùy chọn build, trong đó có thể có `--conf-path=...` chỉ file chính, cũng như các module/đường dẫn liên quan.
- `nginx -t` xác minh cú pháp và một số điều kiện file/chứng chỉ theo cấu hình được đọc; không chứng minh mọi request sẽ được định tuyến đúng.
- `systemctl status nginx` hữu ích trên Linux chạy systemd. Container tối giản có thể không dùng `systemctl`.

Một lệnh kiểm tra đang nghe cổng HTTP trên Linux:

~~~bash
sudo ss -ltnp
~~~

Quan sát port `80`, `443` và `8080` nếu có. Nếu một tiến trình khác đã dùng `127.0.0.1:8080`, hãy chọn cổng thực hành khác và cập nhật nhất quán cấu hình/lệnh `curl`.

### 3.2. Xác định file nào thực sự được nạp

~~~bash
sudo nginx -T
~~~

`nginx -T` kiểm tra và in cấu hình đã được xử lý cùng các file include, thường có dòng đánh dấu đường dẫn nguồn của mỗi tệp. Tìm các dòng `include`, `server {`, `listen` và những file đang định nghĩa virtual host mặc định.

**Lưu ý:** đầu ra cấu hình có thể chứa thông tin nhạy cảm như đường dẫn, header bí mật hoặc token được ghi trực tiếp trong cấu hình. Không đăng nguyên đầu ra `nginx -T` lên nơi công khai.

Có thể đọc `/etc/nginx/nginx.conf` và kiểm tra phần `http` để biết nơi nên đặt file mới. Không suy đoán rằng mọi máy đều include cả `sites-enabled/*` và `conf.d/*.conf`.

### 3.3. Sơ đồ đường dẫn phổ biến

| Môi trường | Vị trí thường gặp | Lưu ý |
|---|---|---|
| Debian/Ubuntu với gói Nginx thông dụng | `/etc/nginx/sites-available/default` và symlink `/etc/nginx/sites-enabled/default` | Chỉ file/symlink dưới đường dẫn được include mới tham gia cấu hình; `sites-available` thường là kho lưu cấu hình chưa kích hoạt |
| Bản đóng gói dùng `conf.d` | `/etc/nginx/conf.d/*.conf` | Tên file mặc định có thể là `default.conf` hoặc tên khác; phải xem `nginx -T` |
| Image Docker Nginx chính thức | `/etc/nginx/conf.d/default.conf` | Thường là server mặc định của image; nên mount hoặc thay file đúng phạm vi container |
| Bản tự build hoặc triển khai đặc thù | Do `--conf-path` và `include` quyết định | Không áp dụng máy móc lệnh của Debian/Ubuntu |

Các vị trí trên chỉ là mẫu thường gặp, **không phải cam kết về mọi phiên bản**. Một host có thể có nhiều instance Nginx hoặc có công cụ khác tự sinh file; cần biết đúng instance và người quản lý cấu hình.

## 4. Chọn chiến lược gỡ cấu hình mặc định an toàn

Trước khi thay đổi:

1. Xác định virtual host mặc định nào đang được nạp và liệu nó có phục vụ ứng dụng thật hay không.
2. Ghi nhận/backup cấu hình hiện hành để có đường khôi phục.
3. Chuẩn bị server mới độc lập tại cổng `8080`, tránh đụng cổng `80/443` đang sử dụng.
4. Kiểm tra cấu hình mới và trạng thái dịch vụ trước khi mở truy cập từ ngoài.

### 4.1. Debian/Ubuntu: tháo symlink trong `sites-enabled`

Trên các máy có `/etc/nginx/sites-enabled/default` **là symbolic link** tới file trong `sites-available`, kiểm tra:

~~~bash
ls -l /etc/nginx/sites-enabled/default
ls -l /etc/nginx/sites-available/default
~~~

Nếu đã xác nhận đây đúng là virtual host mặc định cần vô hiệu hóa và file dưới `sites-enabled` là symlink, có thể tháo symlink:

~~~bash
sudo unlink /etc/nginx/sites-enabled/default
~~~

Việc này chỉ tháo **một đường dẫn symlink**, không xóa file gốc `/etc/nginx/sites-available/default`. Để phục hồi sau đó:

~~~bash
sudo ln -s /etc/nginx/sites-available/default /etc/nginx/sites-enabled/default
~~~

Chỉ tạo lại symlink khi chưa tồn tại đường dẫn đích; nếu cấu hình đã được hệ thống quản lý khác thay đổi, hãy đối chiếu trước khi khôi phục.

**Lỗi thường gặp:** đổi tên symlink thành `default.disabled` nhưng vẫn để trong `sites-enabled`. Nếu `nginx.conf` include `sites-enabled/*`, file đổi tên **vẫn được nạp**. Muốn tắt, hãy tháo symlink hoặc chuyển nó ra khỏi đường dẫn include.

Nếu `sites-enabled/default` là file thông thường thay vì symlink, **không dùng các lệnh trên theo giả định**. Hãy sao lưu file và xác nhận cách triển khai trước khi chuyển file ra khỏi vùng include.

### 4.2. Hệ dùng `conf.d/*.conf`: chuyển file khỏi thư mục include

Trên hệ mà cấu hình hiệu lực chứa `include /etc/nginx/conf.d/*.conf;`, file default thường có tên `default.conf`. Trước hết phải xác nhận tên đó bằng `nginx -T` hoặc kiểm tra đường dẫn trực tiếp.

Khi chắc chắn file đúng là virtual host mẫu không cần nữa, có thể chuyển ra khỏi thư mục được include:

~~~bash
sudo mkdir -p /etc/nginx/lab-backup
sudo mv /etc/nginx/conf.d/default.conf /etc/nginx/lab-backup/default.conf
~~~

Để phục hồi cấu hình mặc định nếu cần:

~~~bash
sudo mv /etc/nginx/lab-backup/default.conf /etc/nginx/conf.d/default.conf
~~~

Đường dẫn `lab-backup` ở ngoài mẫu `conf.d/*.conf` nên file đã chuyển không được nạp bởi mẫu include đó. Nếu file `default.conf` không tồn tại, **không tạo file giả hoặc di chuyển một cấu hình khác theo tên suy đoán**; hãy xác định file thực tế.

Có thể giữ bản sao backup độc lập với cấu hình trước khi thao tác, đặc biệt trên server dùng thực tế. Trên hệ bật SELinux, file và thư mục mới có thể cần kiểm tra hoặc phục hồi security context phù hợp trước khi phục vụ nội dung.

### 4.3. Container: cách nghĩ khác với host Linux

Container Nginx thường được tạo lại từ image. Việc sửa file trong container đang chạy có thể bị mất khi container bị thay thế. Với môi trường container, ưu tiên quản lý file cấu hình trong nguồn triển khai và mount đúng file vào vị trí được include, hoặc build image tùy biến có kiểm soát.

Nếu dùng image chính thức có `/etc/nginx/conf.d/default.conf`, một cách là **thay thế cấu hình ở đúng đường dẫn này trong image/container** bằng server thực hành thay vì để hai server mặc định cạnh tranh cổng.

Lưu ý thêm: `127.0.0.1` **bên trong container** chỉ lắng nghe loopback của chính container. Nếu cần truy cập qua Docker port publishing, server trong container phải nghe trên interface có thể nhận kết nối từ mạng container, chẳng hạn `listen 8080;`, còn cổng host có thể giới hạn bằng ánh xạ `-p 127.0.0.1:8080:8080`. Ví dụ cấu hình ở phần tiếp theo sử dụng loopback để bảo vệ bài lab trên **host Linux**, nên phải điều chỉnh khi chuyển vào container.

## 5. Tạo cấu hình thực hành tối thiểu trên Linux host

Mục tiêu là tạo một instance Nginx chạy ổn định với:

- Cổng HTTP **`127.0.0.1:8080`**: chỉ truy cập trực tiếp từ máy đang chạy Nginx.
- Trang tĩnh trả về nội dung từ `/srv/nginx-lab/www`.
- Endpoint `/healthz` trả plain text `ok` mà không cần backend.
- Không phụ thuộc chứng chỉ TLS, DNS công khai, upstream hoặc dịch vụ ngoài.

Môi trường này đủ để học cách `server` và `location` hoạt động; những cấu hình reverse proxy, TLS, cache và WebSocket/gRPC sẽ được thêm sau theo từng bài học.

### 5.1. Tạo thư mục và trang kiểm tra

Trên máy Linux thực hành:

~~~bash
sudo mkdir -p /srv/nginx-lab/www

sudo tee /srv/nginx-lab/www/index.html >/dev/null <<'HTML'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Nginx Lab</title>
</head>
<body>
  <h1>Nginx lab sẵn sàng</h1>
  <p>Trang này được phục vụ bởi virtual host thực hành.</p>
</body>
</html>
HTML

sudo chmod 755 /srv/nginx-lab /srv/nginx-lab/www
sudo chmod 644 /srv/nginx-lab/www/index.html
~~~

Các lệnh trên đặt quyền đọc/traverse thông thường cho thư mục của bài lab để worker Nginx có thể tìm và phục vụ file. Thư mục cha `/srv` cũng phải cho phép truy cập đường dẫn; hãy kiểm tra quyền hiện có, tránh thay đổi quyền của thư mục dùng chung nếu không cần thiết. Trên môi trường có ACL hoặc SELinux, quyền Unix chưa chắc là điều kiện duy nhất; cần kiểm tra thêm policy và context khi gặp `403 Forbidden`.

Không dùng `chmod 777` để giải quyết lỗi quyền truy cập. Đừng đưa secret, token hoặc file nội bộ vào thư mục public.

### 5.2. Nội dung virtual host thực hành

Tạo **một** file cấu hình với nội dung sau:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name localhost;

    root /srv/nginx-lab/www;
    index index.html;

    access_log /var/log/nginx/nginx-lab.access.log;
    error_log  /var/log/nginx/nginx-lab.error.log warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Giải thích:

| Chỉ thị | Vai trò |
|---|---|
| `listen 127.0.0.1:8080 default_server` | Lắng nghe loopback trên port 8080; server này là mặc định cho cặp IP/port tương ứng |
| `server_name localhost` | Mô tả tên host mong muốn cho server này |
| `root /srv/nginx-lab/www` | Thư mục gốc để ánh xạ request thành đường dẫn file |
| `index index.html` | File hiển thị khi request chỉ tới một thư mục có chỉ mục |
| `location = /healthz` | Exact match; trả phản hồi ngay từ Nginx, không cần backend hay đọc `index.html` |
| `location /` | Prefix location cho URL còn lại; thử file, thư mục và trả 404 khi không tồn tại |
| `access_log`, `error_log` | Tách log thực hành để dễ đối chiếu response và lỗi |

`server_name` **không phải** cơ chế kiểm soát truy cập; giới hạn truy cập ở ví dụ này chủ yếu đến từ địa chỉ `127.0.0.1` được dùng trong `listen`.

**Vì sao chưa thêm `upstream`, TLS, WebSocket hay gRPC?** Mục tiêu của bước nền tảng là xác nhận Nginx đang đọc đúng server block và phục vụ HTTP tĩnh. Thêm quá nhiều phụ thuộc ngay lúc này làm khó phân biệt lỗi cài đặt với lỗi backend hoặc chứng chỉ.

### 5.3. Cách đặt file trên Debian/Ubuntu

Nếu `nginx.conf` có include `/etc/nginx/sites-enabled/*` trong `http`, có thể tạo file ở `sites-available` rồi kích hoạt bằng symlink:

~~~bash
sudo tee /etc/nginx/sites-available/nginx-lab.conf >/dev/null <<'NGINX'
server {
    listen 127.0.0.1:8080 default_server;
    server_name localhost;

    root /srv/nginx-lab/www;
    index index.html;

    access_log /var/log/nginx/nginx-lab.access.log;
    error_log  /var/log/nginx/nginx-lab.error.log warn;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
NGINX

sudo ln -s /etc/nginx/sites-available/nginx-lab.conf \
    /etc/nginx/sites-enabled/nginx-lab.conf
~~~

Tạo symlink một lần; nếu đường dẫn đích đã tồn tại, hãy đọc/đối chiếu nó trước khi quyết định thay thế. Nginx chỉ nạp file khi `sites-enabled/*` đúng là đường dẫn được include.

### 5.4. Cách đặt file trên hệ dùng `conf.d/*.conf`

Trên hệ có `include /etc/nginx/conf.d/*.conf;`, tạo **một file** `/etc/nginx/conf.d/nginx-lab.conf` với đúng nội dung `server` block ở mục 5.2.

Ví dụ cách mở file bằng trình soạn thảo:

~~~bash
sudoedit /etc/nginx/conf.d/nginx-lab.conf
~~~

Dán đoạn cấu hình mục 5.2, lưu lại, rồi kiểm tra cú pháp trước khi reload. Không dùng cả cách `sites-enabled` và `conf.d` trên cùng máy nếu điều đó khiến **cùng server block** bị nạp hai lần.

Nếu máy đang dùng hệ quản lý cấu hình (Ansible, Helm, package hooks, container build, v.v.), cần cập nhật nguồn cấu hình do hệ đó quản lý để thay đổi không bị ghi đè ở lần triển khai kế tiếp.

## 6. Kiểm tra cú pháp và áp dụng cấu hình

### 6.1. Kiểm tra trước khi reload

~~~bash
sudo nginx -t
~~~

Một kết quả thành công thường chứa những dòng có nghĩa tương tự:

~~~text
nginx: the configuration file ... syntax is ok
nginx: configuration file ... test is successful
~~~

Hai dòng trên xác nhận Nginx đọc và kiểm tra được cấu hình. Nó **không đảm bảo** cổng `8080` còn trống khi tiến trình bind, file HTML có thể được đọc dưới mọi chính sách bảo mật hoặc HTTP response khớp mong muốn. Vì vậy phải kiểm tra sau khi áp dụng.

Nếu `nginx -t` thất bại, **không reload**. Đọc đúng thông báo và đường dẫn/dòng lỗi trước.

### 6.2. Reload nếu Nginx đã chạy

Với hệ dùng systemd:

~~~bash
sudo systemctl reload nginx
~~~

Nếu service chưa chạy, sau khi cấu hình kiểm tra thành công, có thể khởi động bằng:

~~~bash
sudo systemctl start nginx
~~~

Trên môi trường không dùng systemd nhưng Nginx đã chạy đúng instance, có thể dùng `nginx -s reload` với quyền phù hợp. Tránh chạy một instance Nginx thứ hai ngẫu nhiên khi port đã được tiến trình hiện tại giữ.

**Reload** yêu cầu Nginx nạp lại cấu hình và chuyển dần request qua worker mới theo cơ chế của nó. Nếu cấu hình không hợp lệ, Nginx thường không áp dụng cấu hình mới; dù vậy vẫn phải xem thông báo và xác minh dịch vụ sau lệnh reload. **Restart** có tác động khác đến kết nối đang chạy và không cần thiết cho bước cấu hình thông thường này.

### 6.3. Kiểm tra trực tiếp bằng curl

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/khong-ton-tai
~~~

Kỳ vọng:

- `GET /`: HTTP **200**, có tiêu đề `Nginx Lab` và chuỗi `Nginx lab sẵn sàng` trong HTML.
- `GET /healthz`: HTTP **200**, body `ok`.
- `GET /khong-ton-tai`: HTTP **404**.
- Request tới cổng khác, ví dụ `80`, **không phải** phép thử của virtual host này.

Để kiểm tra cụ thể header `Host` và tránh nhầm với virtual host dùng tên khác:

~~~bash
curl -i -H 'Host: localhost' http://127.0.0.1:8080/healthz
~~~

Kiểm tra process đang nghe cổng:

~~~bash
sudo ss -ltnp '( sport = :8080 )'
~~~

Lệnh `ss` trên có thể có khác biệt theo phiên bản công cụ. Nếu không dùng được bộ lọc, xem `sudo ss -ltnp` và tìm `:8080`.

### 6.4. Xem log khi cần

~~~bash
sudo tail -n 30 /var/log/nginx/nginx-lab.access.log
sudo tail -n 30 /var/log/nginx/nginx-lab.error.log
~~~

Access log thường có bản ghi sau các lệnh `curl`. Error log có thể trống nếu không xảy ra lỗi đủ mức `warn`; điều này bình thường. Trên container, log thường được cấu hình đưa ra `stdout`/`stderr` thay vì các tệp nêu trên.

Không suy ra thất bại chỉ vì file error log không có thêm dòng. Ngược lại, mã HTTP 200 không đủ để khẳng định bạn đang truy cập đúng server nếu trên hệ có nhiều virtual host. Đối chiếu đồng thời **cổng, Host, body response và access log**.

## 7. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân đáng kiểm tra | Cách xử lý |
|---|---|---|
| Vẫn thấy trang “Welcome to nginx!” | Đang vào cổng 80/server mặc định; file lab chưa được include; header Host khác | Dùng đúng URL `http://127.0.0.1:8080/`; xem `nginx -T`, `listen`, symlink và response |
| `nginx -t` báo `unknown directive` hoặc `directive is not allowed here` | Sai chính tả hoặc đặt `server` vào sai ngữ cảnh | Xem dòng báo lỗi; file snippet phải được include trong `http` |
| `duplicate default server` | Hai `server` cùng khai báo `default_server` cho một địa chỉ/port | Tìm các `listen` trùng trên cấu hình hiệu lực và loại bỏ sự trùng lặp ngoài ý muốn |
| Reload báo `bind() ... address already in use` | Port đã có tiến trình giữ, hoặc cấu hình listen cạnh tranh | Xem `ss -ltnp`; dùng port khác và cập nhật lệnh kiểm tra |
| `403 Forbidden` cho `/` | Quyền thư mục/file, SELinux/ACL, thiếu index hoặc policy khác | Xem error log, kiểm tra quyền từng thư mục, `index` và context bảo mật |
| `404 Not Found` cho `/` | Sai `root`, không có `index.html`, hoặc request vào server khác | Kiểm tra `/srv/nginx-lab/www/index.html`, `location` và `nginx -T` |
| `curl: (7) Failed to connect` | Nginx chưa chạy/chưa bind 8080, hoặc dùng sai namespace mạng | Xem service status và `ss`, nhất là khi Nginx chạy trong container |
| `curl` chạy được trên host nhưng máy khác không vào được | `listen 127.0.0.1:8080` chỉ nhận loopback | Đây là chủ ý cho lab cục bộ; khi mở mạng cần thiết kế lại listen/firewall/TLS |
| Chỉnh file nhưng response không đổi | Chỉnh file không được include, chưa reload, hoặc deployment đã ghi đè | Xem `nginx -T` và thời điểm reload; xác định nguồn cấu hình đang quản lý |
| `nginx -t` báo không tạo được log | Thư mục log không tồn tại hoặc quyền/SELinux không hợp lệ | Kiểm tra đường dẫn, quyền ghi của master/worker và context của thư mục log |
| `No such file or directory` trên symlink | File đích đã bị xóa/đổi tên hoặc symlink sai | Xem `ls -l` và đường dẫn thực, tạo lại symlink đúng khi đã xác nhận file gốc |

### Tình huống 1: file bị vô hiệu hóa nhưng vẫn được nạp

Giả sử cấu hình chính có:

~~~nginx
include /etc/nginx/sites-enabled/*;
~~~

Bạn đổi `sites-enabled/default` thành `sites-enabled/default.bak`. Vì dấu `*` khớp **cả file .bak**, Nginx vẫn đọc nó. Hướng xử lý là chuyển file ra ngoài vùng include hoặc tháo symlink, sau đó `nginx -t` và reload. Đổi đuôi chỉ có hiệu lực nếu mẫu include thực sự bỏ qua đuôi đó, ví dụ `*.conf` sẽ không khớp `.bak`.

### Tình huống 2: chạy đúng config nhưng thiếu HTML

`nginx -t` có thể thành công khi file cấu hình trỏ tới `root /srv/nginx-lab/www;` dù trang `index.html` chưa tồn tại. Với `location / { try_files $uri $uri/ =404; }`, việc giải quyết URL thư mục kết hợp `index`; nếu thiếu index, tùy diễn tiến xử lý có thể trả 403 thay vì 404. Do đó cần đối chiếu error log và file thực tế thay vì suy luận mã lỗi duy nhất từ `try_files`.

### Tình huống 3: hai môi trường cùng nghe `127.0.0.1`

Một service Nginx chạy trên host Linux và một Nginx chạy trong container có **network namespace khác nhau**. `127.0.0.1:8080` bên trong container không phải `127.0.0.1:8080` của host. Truy cập từ host cần cấu hình cổng publish và địa chỉ `listen` phù hợp trong container. Vấn đề này thường bị hiểu nhầm thành lỗi `location` hoặc firewall.

## 8. Cách quay lại cấu hình trước đó

Trong bài lab, rollback phải được nghĩ tới ngay từ đầu.

**Nếu dùng Debian/Ubuntu với symlink mặc định** và chưa thay file gốc:

1. Kiểm tra `/etc/nginx/sites-enabled/default` hiện không tồn tại.
2. Tháo symlink `/etc/nginx/sites-enabled/nginx-lab.conf` **nếu đúng là symlink bạn vừa tạo**.
3. Tạo lại symlink `/etc/nginx/sites-available/default` → `/etc/nginx/sites-enabled/default`.
4. Chạy `sudo nginx -t`; chỉ reload khi kiểm tra thành công.

**Nếu dùng `conf.d`** và đã chuyển `default.conf` ra `/etc/nginx/lab-backup/`:

1. Đưa `nginx-lab.conf` ra ngoài mẫu include hoặc loại bỏ sau khi xác định nó đúng là file do bài lab tạo.
2. Chuyển `/etc/nginx/lab-backup/default.conf` về `/etc/nginx/conf.d/default.conf`.
3. Chạy `sudo nginx -t` và reload khi hợp lệ.

Nếu trước bài lab server đã phục vụ website khác, cần khôi phục **đúng trạng thái ban đầu**, kể cả port, tên miền, symlink và những file do công cụ quản lý. Không xóa nội dung của ứng dụng thật chỉ để đưa Nginx về trạng thái “sạch”.

Trang tĩnh ở `/srv/nginx-lab/www` có thể được giữ lại để học các bài sau. Việc xóa thư mục này là việc riêng và không bắt buộc để rollback cấu hình.

## 9. Mở rộng từ cấu hình tối thiểu

Khi ba request `/`, `/healthz` và đường dẫn không tồn tại đã cho kết quả mong đợi, ta có một nền tảng đáng tin để mở rộng theo từng lớp:

~~~text
Bước hiện tại
  localhost:8080
       │
       ├─ /healthz → Nginx trả 200
       └─ /        → tệp trong /srv/nginx-lab/www
                         │
Các bước tiếp theo      ├─ thêm location /api/ → proxy_pass tới backend
                        ├─ thêm upstream → cân bằng tải nhiều backend
                        ├─ mở HTTPS với chứng chỉ hợp lệ
                        ├─ cấu hình access control / limit_req / log
                        └─ thử cache, WebSocket và gRPC theo nhu cầu
~~~

Ví dụ cấu hình **tùy chọn cho bài sau**, chỉ thêm khi backend HTTP đang chạy trên `127.0.0.1:9000`:

~~~nginx
# Đặt bên trong server block đang hoạt động.
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Với ví dụ này, do `proxy_pass` **không có URI đi kèm sau phần địa chỉ**, URI gốc như `/api/users` thường được chuyển nguyên sang backend. Nếu muốn bỏ prefix `/api/`, cần hiểu rõ quy tắc rewrite URI khi `proxy_pass` có phần đường dẫn, thay vì thay dấu slash theo cảm tính.

Không thêm đoạn này vào lab tối thiểu khi chưa có backend: nó tạo thêm lỗi `502 Bad Gateway` không cần thiết cho mục tiêu kiểm tra cài đặt.

## 10. Bài tập tự kiểm tra

### Bài 1: Xác định đường dẫn thực sự có hiệu lực

Một máy có file `/etc/nginx/sites-available/nginx-lab.conf` nhưng `nginx -T` không hiển thị nội dung của nó. Trình duyệt vẫn thấy trang mặc định.

**Câu hỏi:** Điều gì có thể thiếu? Cần kiểm tra bước nào?

**Gợi ý đáp án:** File ở `sites-available` chưa chắc đã được include. Kiểm tra mẫu include trong `nginx.conf`, symlink trong `sites-enabled` và trạng thái reload; không sửa `server_name` trước khi biết file đã được nạp.

### Bài 2: Phân biệt lỗi lắng nghe và lỗi location

`curl http://127.0.0.1:8080/healthz` báo không kết nối được, nhưng `curl http://127.0.0.1:80/` trả trang Nginx.

**Câu hỏi:** Nên kiểm tra gì trước?

**Gợi ý đáp án:** Kiểm tra tiến trình và listen port bằng `ss -ltnp`, cấu hình hiệu lực, kết quả `nginx -t` và trạng thái reload/start. Lỗi chưa đến bước chọn `location` nên không nên chỉnh logic `location = /healthz` ngay.

### Bài 3: Cấu hình mặc định vẫn được nạp

`nginx.conf` dùng `include /etc/nginx/sites-enabled/*;`. Bạn đổi tên `default` thành `default.off` trong cùng thư mục.

**Câu hỏi:** Vì sao vẫn nhận trang mặc định?

**Gợi ý đáp án:** Mẫu `*` vẫn khớp `default.off`. Tháo symlink hoặc chuyển file ra ngoài include path, sau đó test/reload.

### Bài 4: Kiểm thử kết quả

Một người chỉ chạy `sudo nginx -t` rồi kết luận bài lab hoàn tất. Một người khác chạy thêm các request `curl` và kiểm tra log.

**Câu hỏi:** Tại sao cách thứ hai cho bằng chứng tốt hơn?

**Gợi ý đáp án:** `nginx -t` kiểm tra cấu hình được đọc, còn `curl` kiểm tra runtime: port, server selection, file phục vụ, mã status và endpoint. Access log giúp xác nhận request đã đi vào server mong muốn.

### Bài 5: Lập kế hoạch rollback

Bạn chuẩn bị chuyển `/etc/nginx/conf.d/default.conf` sang thư mục backup rồi nạp `nginx-lab.conf`. Hãy ghi ra thứ tự các bước cần làm khi `nginx -t` báo lỗi.

**Gợi ý đáp án:** Không reload; đọc thông báo lỗi và sửa file mới trước. Nếu cần khôi phục, đưa file lab ra ngoài include, trả file default về đúng đường dẫn, chạy `nginx -t` rồi reload khi đạt. Không xóa backup trước khi hoàn tất kiểm thử.

## 11. Ghi nhớ

- “Gỡ cấu hình mặc định” là **vô hiệu hóa virtual host mẫu được include**, không phải xóa file cấu hình chính hay gỡ Nginx.
- Đường dẫn và cách nạp file **phụ thuộc bản phân phối/instance**; dùng `nginx -V` và `nginx -T` để xác định nguồn cấu hình thực sự.
- Với `sites-enabled/*`, đổi tên file thành `.disabled` có thể **không** vô hiệu hóa file; tháo symlink hoặc đưa ra ngoài đường dẫn include.
- Một lab tốt nên bắt đầu ở cổng loopback riêng, không cần backend/TLS; kiểm tra bằng `nginx -t`, reload, `curl` và log.
- Luôn có đường rollback trước khi chỉnh virtual host. Sau khi nền tảng tối thiểu chạy ổn định mới thêm `location` proxy, `upstream`, TLS, cache và chính sách vận hành phức tạp hơn.
