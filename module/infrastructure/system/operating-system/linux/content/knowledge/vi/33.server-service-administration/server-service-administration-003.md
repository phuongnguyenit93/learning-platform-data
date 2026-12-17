# Thiết lập virtual host, reverse proxy và TLS cho dịch vụ web

## 1. Mục tiêu và phạm vi

Trong quản trị dịch vụ máy chủ Linux, một tiến trình đang chạy chưa đủ để kết luận website hoạt động đúng. Quản trị viên còn phải đưa yêu cầu đến đúng website, chuyển tiếp đến đúng ứng dụng và xác thực đúng máy chủ qua TLS.

Sau bài này, bạn có thể:

- Phân biệt DNS, virtual host, reverse proxy và chứng chỉ TLS.
- Cấu hình hai website dùng chung địa chỉ IP bằng Nginx trên Ubuntu.
- Đặt ứng dụng phía sau reverse proxy, không công khai cổng backend.
- Kiểm tra HTTPS mà vẫn xác minh chứng chỉ và tên miền.
- Áp dụng thay đổi bằng kiểm tra cấu hình, reload và kiểm thử sau triển khai.

Môi trường tham chiếu là **Ubuntu Server 24.04 LTS**, Nginx từ APT và OpenSSL 3. Các lệnh thực hành chỉ dành cho máy ảo lab hoặc hệ thống bạn được phép quản trị. Không chép cấu hình vào máy đang phục vụ người dùng mà chưa có bản sao lưu và kế hoạch quay lui. Đây là hướng dẫn thực hành; kết quả minh họa bên dưới là kết quả mong đợi, không phải biên bản đã chạy trên máy của bạn.

## 2. Bốn thành phần không thay thế cho nhau

| Thành phần | Trách nhiệm | Không tự thực hiện |
|---|---|---|
| DNS | Ánh xạ tên miền đến địa chỉ IP | Tạo website hoặc cài chứng chỉ |
| Virtual host | Chọn website theo địa chỉ/cổng và tên được yêu cầu | Tạo bản ghi DNS |
| Reverse proxy | Nhận yêu cầu phía client rồi gọi backend thay client | Tự bảo vệ mọi lỗi trong ứng dụng |
| TLS | Mã hóa đường truyền, kiểm tra danh tính đầu cuối theo chứng chỉ | Mã hóa cả chặng backend nếu chặng đó vẫn dùng HTTP |

Trong Nginx, virtual host được biểu diễn bằng khối `server`. Nhiều khối có thể cùng nghe một IP và cổng, nhưng phục vụ các tên khác nhau. Với HTTP, sau khi xét listener, Nginx dùng tên trong yêu cầu để chọn site; tên không khớp được đưa vào server mặc định của listener. `default_server` thuộc chỉ thị `listen`, không thuộc `server_name`. [Nginx: xử lý yêu cầu](https://nginx.org/en/docs/http/request_processing.html).

Tên `_` không có phép thuật “khớp mọi tên”. Nó thường được dùng làm tên không hợp lệ để tránh trùng website thật; listener mới quyết định server mặc định. [Nginx: server names](https://nginx.org/en/docs/http/server_names.html).

Với HTTPS, bắt tay TLS diễn ra trước khi có yêu cầu HTTP. Client thông thường gửi **SNI** để máy chủ chọn chứng chỉ theo tên. Vì vậy, gọi `https://127.0.0.1` rồi chỉ thêm header `Host: app.lab.test` không phải phép thử HTTPS tương đương với truy cập tên miền. Chứng chỉ cũng phải chứa đúng tên cần dùng trong SAN, tức danh sách tên thay thế của chủ thể. [Nginx: HTTPS và SNI](https://nginx.org/en/docs/http/configuring_https_servers.html).

## 3. Tình huống lab cục bộ

Bạn cần hai website trên cùng máy:

| Đầu cuối | Chức năng |
|---|---|
| `http://app.lab.test:8088` | Chuyển hướng đến HTTPS của ứng dụng |
| `https://app.lab.test:8443` | Reverse proxy đến backend `127.0.0.1:9000` |
| `http://docs.lab.test:8088` | Chuyển hướng đến HTTPS của tài liệu |
| `https://docs.lab.test:8443` | Phục vụ tệp HTML tĩnh |
| Tên HTTP không khai báo | Trả về `404`, không hiển thị nhầm website |

```text
curl, chạy ngay trong máy ảo Ubuntu
             |
             +--> 127.0.0.1:8088 HTTP --> chuyển hướng đến :8443
             |
             +--> 127.0.0.1:8443 TLS
                        |
                        +-- app.lab.test --> HTTP 127.0.0.1:9000
                        |
                        +-- docs.lab.test --> /var/www/linux-web-lab/docs
```

Các listener do lab tạo chỉ gắn với IPv4 loopback. Không mở firewall, không cần DNS công cộng, không cần sửa `/etc/hosts`. Dùng `curl --resolve` để ánh xạ tên cho từng lệnh thử. Hai tên `.test` là tên lab, không dùng để xin chứng chỉ công cộng.

Backend của lab cũng là một khối Nginx, chỉ trả dữ liệu chẩn đoán. Cách này giúp quan sát URI và header mà không cần cài framework. Khi triển khai thật, thay nó bằng ứng dụng chạy dưới tài khoản dịch vụ riêng; không công khai trang phản hồi header này.

## 4. Chuẩn bị Ubuntu và nguyên tắc thay đổi an toàn

Thực hiện trong máy ảo riêng. Nếu máy có website khác, dừng tại đây để kiểm kê cấu hình trước.

```bash
sudo apt update
sudo apt install nginx curl openssl

nginx -v
openssl version
sudo systemctl status nginx --no-pager
sudo ss -ltnp
sudo nginx -t
```

Gói Nginx của Ubuntu có thể khởi động dịch vụ và site mặc định ngay khi cài. Hãy dùng mạng máy ảo cô lập và kiểm tra listener thực tế, không suy ra mọi cổng đều là loopback chỉ vì cấu hình lab như vậy. [Ubuntu: cài Nginx](https://ubuntu.com/server/docs/how-to/web-services/install-nginx/).

Sao lưu cấu hình trước khi sửa:

```bash
sudo cp -a /etc/nginx "/root/nginx-before-web-lab-$(date +%Y%m%d-%H%M%S)"
sudo nginx -T
```

`nginx -T` in cấu hình sau khi ghép các tệp include. Không đăng nguyên đầu ra lên nơi công cộng vì cấu hình có thể chứa thông tin riêng của hệ thống.

Với gói Ubuntu, cấu hình site thường đặt trong `/etc/nginx/sites-available/`, rồi bật bằng symlink trong `/etc/nginx/sites-enabled/`. Hãy xác nhận `nginx.conf` đang include thư mục này. Không tạo bản sao cấu hình được include hai lần. [Ubuntu: cấu hình Nginx](https://ubuntu.com/server/docs/how-to/web-services/configure-nginx/).

Chỉ trên máy ảo mới, nếu symlink site mặc định tồn tại và bạn không cần site đó, có thể gỡ riêng symlink:

```bash
if [ -L /etc/nginx/sites-enabled/default ]; then
    sudo unlink /etc/nginx/sites-enabled/default
fi
```

Không xóa các site khác. Các cổng `8088`, `8443`, `9000` phải còn trống; nếu đang được dùng, chọn một bộ cổng khác và thay nhất quán trong cả cấu hình lẫn lệnh thử.

## 5. Tạo nội dung và backend kiểm thử

### 5.1. Nội dung tĩnh có quyền đọc vừa đủ

```bash
sudo install -d -o root -g root -m 0755 /var/www/linux-web-lab/docs
printf '%s\n' '<!doctype html><html lang="vi"><meta charset="utf-8"><title>Lab</title><h1>Website tai lieu Linux</h1></html>' \
  | sudo tee /var/www/linux-web-lab/docs/index.html >/dev/null
sudo chmod 0644 /var/www/linux-web-lab/docs/index.html
```

Nginx worker cần đọc tệp và đi xuyên qua các thư mục cha, không cần sở hữu hay được ghi toàn bộ web root. Không sửa lỗi quyền bằng `chmod -R 777`. Dữ liệu tải lên của ứng dụng, nếu có, cần khu vực và quyền riêng.

### 5.2. Backend chỉ nghe ở loopback

Tạo `/etc/nginx/sites-available/linux-web-lab-backend`:

```bash
sudo tee /etc/nginx/sites-available/linux-web-lab-backend >/dev/null <<'NGINX'
server {
    listen 127.0.0.1:9000;
    server_name backend.lab.test;

    access_log /var/log/nginx/linux-web-lab-backend.access.log;
    error_log  /var/log/nginx/linux-web-lab-backend.error.log;

    location / {
        default_type text/plain;
        return 200 "lab-backend\nuri=$request_uri\nhost=$http_host\nxff=$http_x_forwarded_for\nproto=$http_x_forwarded_proto\nport=$http_x_forwarded_port\n";
    }
}
NGINX

sudo ln -s /etc/nginx/sites-available/linux-web-lab-backend \
  /etc/nginx/sites-enabled/linux-web-lab-backend
sudo nginx -t && sudo systemctl reload nginx
curl --noproxy '*' -sS http://127.0.0.1:9000/health
```

Mong đợi `lab-backend`, `uri=/health`; các header forwarded chưa có vì lần này gọi trực tiếp. Nếu `ln -s` báo đường dẫn đã tồn tại, kiểm tra symlink trước, không dùng tùy chọn ghi đè một cách máy móc.

Dấu nháy trong `<<'NGINX'` quan trọng: nó giữ nguyên các biến `$request_uri`, `$host`… cho Nginx, thay vì để shell thay chúng khi ghi tệp.

## 6. Tạo chứng chỉ tự ký dành riêng cho lab

Tạo một cặp khóa/chứng chỉ có SAN bao gồm cả hai tên:

```bash
sudo install -d -o root -g root -m 0755 /etc/nginx/tls/linux-web-lab
sudo sh -c 'umask 077; openssl req -x509 -newkey rsa:2048 -noenc \
  -sha256 -days 7 \
  -subj "/CN=app.lab.test" \
  -addext "subjectAltName=DNS:app.lab.test,DNS:docs.lab.test" \
  -keyout /etc/nginx/tls/linux-web-lab/lab.key \
  -out /etc/nginx/tls/linux-web-lab/lab.crt'
sudo chmod 0600 /etc/nginx/tls/linux-web-lab/lab.key
sudo chmod 0644 /etc/nginx/tls/linux-web-lab/lab.crt

openssl x509 -in /etc/nginx/tls/linux-web-lab/lab.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

`-x509` tạo chứng chỉ tự ký; `-addext` thêm phần mở rộng SAN. `-noenc` để khóa không yêu cầu mật khẩu khi dịch vụ khởi động, vì vậy quyền truy cập tệp khóa phải chặt chẽ. [OpenSSL: req](https://docs.openssl.org/3.0/man1/openssl-req/).

Không gửi `lab.key` cho client. Chỉ tệp chứng chỉ `lab.crt` được dùng làm điểm tin cậy tường minh trong các lệnh thử. Cách này không cài niềm tin toàn hệ thống và không biến chứng chỉ tự ký thành chứng chỉ được mọi trình duyệt tin cậy.

Nếu Nginx chạy theo mô hình rootless khác với gói mặc định Ubuntu, phải thiết kế lại quyền đọc khóa phù hợp. Không nới khóa thành tệp ai cũng đọc được để tránh lỗi khởi động.

## 7. Cấu hình virtual host và reverse proxy

Tạo `/etc/nginx/sites-available/linux-web-lab-frontend` với toàn bộ nội dung sau:

```bash
sudo tee /etc/nginx/sites-available/linux-web-lab-frontend >/dev/null <<'NGINX'
# HTTP: tên lạ không được phục vụ bởi site ứng dụng.
server {
    listen 127.0.0.1:8088 default_server;
    server_name _;
    return 404;
}

# Hai tên hợp lệ chuyển đến cổng HTTPS của lab.
server {
    listen 127.0.0.1:8088;
    server_name app.lab.test docs.lab.test;
    return 308 https://$host:8443$request_uri;
}

# HTTPS mặc định: có chứng chỉ để bắt tay TLS, nhưng không có nội dung site.
server {
    listen 127.0.0.1:8443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/tls/linux-web-lab/lab.crt;
    ssl_certificate_key /etc/nginx/tls/linux-web-lab/lab.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    return 404;
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name app.lab.test;

    ssl_certificate     /etc/nginx/tls/linux-web-lab/lab.crt;
    ssl_certificate_key /etc/nginx/tls/linux-web-lab/lab.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/linux-web-lab-app.access.log;
    error_log  /var/log/nginx/linux-web-lab-app.error.log;
    client_max_body_size 1m;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_connect_timeout 3s;
        proxy_read_timeout 15s;
    }
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name docs.lab.test;

    ssl_certificate     /etc/nginx/tls/linux-web-lab/lab.crt;
    ssl_certificate_key /etc/nginx/tls/linux-web-lab/lab.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    root /var/www/linux-web-lab/docs;
    index index.html;
    access_log /var/log/nginx/linux-web-lab-docs.access.log;
    error_log  /var/log/nginx/linux-web-lab-docs.error.log;

    location / {
        try_files $uri $uri/ =404;
    }
}
NGINX

sudo ln -s /etc/nginx/sites-available/linux-web-lab-frontend \
  /etc/nginx/sites-enabled/linux-web-lab-frontend
sudo nginx -t && sudo systemctl reload nginx
sudo systemctl is-active nginx
```

Chứng chỉ và khóa phải tồn tại **trước** khi bật cấu hình tham chiếu đến chúng. Ở đây dùng TLS 1.2 và 1.3; không bật TLS 1.0/1.1 để khắc phục lỗi client cũ. Các giới hạn thời gian và dung lượng là lựa chọn cho lab, không phải giá trị tối ưu cho mọi ứng dụng. [Nginx: SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html).

Reload cho phép worker cũ xử lý nốt các yêu cầu hiện tại trong khi worker mới nhận cấu hình. Không cần restart dịch vụ sau mỗi lần sửa site. Dù lệnh reload thành công, vẫn phải kiểm tra website từ phía client. [Nginx: quản lý cấu hình](https://nginx.org/en/docs/beginners_guide.html).

### Vì sao cần các header chuyển tiếp?

Ứng dụng nhìn thấy kết nối đến từ proxy, nên cần thông tin về yêu cầu gốc. Lab chuyển tên bằng `Host`, giao thức bằng `X-Forwarded-Proto` và cổng ngoài bằng `X-Forwarded-Port`. Nếu ứng dụng không hiểu mình đang sau HTTPS proxy, nó có thể sinh URL HTTP hoặc chuyển hướng lặp. [NGINX: reverse proxy](https://docs.f5.com/nginx/admin-guide/web-server/reverse-proxy/).

**Ranh giới tin cậy của lab:** Nginx là proxy đầu tiên nhận client, nên ghi đè `X-Forwarded-For` bằng `$remote_addr`, không tin giá trị client tự gửi. Backend thật chỉ nên tin forwarded header từ proxy đã xác định. Khi có load balancer/CDN phía trước, phải thiết kế lại danh sách proxy tin cậy, cách khôi phục IP và cách xác định giao thức; không áp nguyên cấu hình một proxy này.

## 8. Kiểm thử theo từng lớp

### 8.1. Listener và backend

```bash
sudo ss -ltnp | grep -E ':(8088|8443|9000)\b'
curl --noproxy '*' -sS http://127.0.0.1:9000/health
```

Mong đợi ba listener lab gắn với `127.0.0.1`, không phải `0.0.0.0` hoặc `[::]`. Kiểm tra toàn bộ đầu ra `ss` nếu cần đánh giá máy có listener công khai khác hay không.

### 8.2. Chuyển hướng HTTP

```bash
curl --noproxy '*' -sS -D - -o /dev/null \
  --resolve app.lab.test:8088:127.0.0.1 \
  'http://app.lab.test:8088/health?check=1'
```

Mong đợi mã `308` và `Location: https://app.lab.test:8443/health?check=1`. Lần thử này chưa theo chuyển hướng, nên chưa kiểm tra TLS.

### 8.3. HTTPS của ứng dụng

```bash
curl --noproxy '*' -sS \
  --cacert /etc/nginx/tls/linux-web-lab/lab.crt \
  --resolve app.lab.test:8443:127.0.0.1 \
  'https://app.lab.test:8443/health?check=1'
```

Kết quả mong đợi:

```text
lab-backend
uri=/health?check=1
host=app.lab.test
xff=127.0.0.1
proto=https
port=8443
```

`--resolve` giữ tên miền trong URL, đồng thời chỉ định địa chỉ kết nối. `--cacert` cung cấp chứng chỉ tin cậy cho lần gọi này. Không dùng `-k`/`--insecure` làm tiêu chí nghiệm thu vì tùy chọn đó bỏ qua xác minh danh tính máy chủ. `--noproxy '*'` tránh để proxy cấu hình trong môi trường can thiệp phép thử loopback. [curl: các tùy chọn dòng lệnh](https://curl.se/docs/manpage.html).

### 8.4. Website tĩnh và tên không khai báo

```bash
curl --noproxy '*' -sS \
  --cacert /etc/nginx/tls/linux-web-lab/lab.crt \
  --resolve docs.lab.test:8443:127.0.0.1 \
  https://docs.lab.test:8443/

curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' \
  --resolve other.lab.test:8088:127.0.0.1 \
  http://other.lab.test:8088/
```

Lệnh đầu phải trả HTML của website tài liệu, không phải dữ liệu backend. Lệnh sau phải trả `404`. Với tên HTTPS không có trong SAN, client xác minh đúng sẽ từ chối chứng chỉ trước khi nhận được phản hồi HTTP; điều đó khác với một lỗi định tuyến HTTP.

### 8.5. Kiểm tra bắt tay TLS độc lập

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername app.lab.test \
  -verify_hostname app.lab.test \
  -CAfile /etc/nginx/tls/linux-web-lab/lab.crt \
  -verify_return_error </dev/null
```

Kiểm tra giao thức thương lượng và xác minh thành công, thường hiển thị `Verify return code: 0 (ok)`. `-servername` gửi SNI; `-verify_hostname` kiểm tra tên. Chỉ gửi SNI không đồng nghĩa đã xác minh tên. `-verify_return_error` yêu cầu dừng khi xác minh lỗi. [OpenSSL: s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/).

## 9. Bẫy dấu gạch chéo trong proxy_pass

Với location tiền tố thông thường, không kèm rewrite hay biến trong `proxy_pass`:

| Cấu hình | Yêu cầu client | URI backend nhận |
|---|---|---|
| `location /api/ { proxy_pass http://127.0.0.1:9000; }` | `/api/items?id=2` | `/api/items?id=2` |
| `location /api/ { proxy_pass http://127.0.0.1:9000/; }` | `/api/items?id=2` | `/items?id=2` |
| `location /api/ { proxy_pass http://127.0.0.1:9000/v1/; }` | `/api/items?id=2` | `/v1/items?id=2` |

URI sau địa chỉ upstream thay phần tiền tố location đã khớp. Lab chính không thêm URI sau `:9000`, nên giữ đường dẫn của yêu cầu thông thường. Không áp bảng này nguyên xi cho regex location hoặc cấu hình rewrite phức tạp. [Nginx: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass).

## 10. Từ lab đến HTTPS công cộng

Phần này là quy trình triển khai riêng, **không thực hiện trên tên `.test`** và không công khai backend phản hồi header của lab. Mọi `app.example.com` dưới đây là tên minh họa, phải thay bằng tên miền thật bạn quản trị.

### 10.1. Chuẩn bị đường đi mạng

Trước khi xin chứng chỉ:

1. Tên miền phải trỏ đúng máy chủ hoặc điểm vào do bạn kiểm soát. Nếu có cả A và AAAA, xác minh cả IPv4 lẫn IPv6.
2. Backend thật đã chạy, có kiểm tra sức khỏe và chỉ chấp nhận kết nối cần thiết từ reverse proxy.
3. Cho phép đúng cổng web cần thiết ở firewall máy chủ, firewall nhà cung cấp và NAT nếu có. Giữ nguyên đường quản trị SSH; không tắt firewall để “thử cho nhanh”.
4. Kiểm tra giờ hệ thống bằng `timedatectl` và sao lưu cấu hình trước thay đổi.
5. Chuẩn bị vhost HTTP cổng 80 với đúng `server_name`; thử từ một mạng bên ngoài, không chỉ từ máy chủ.

HTTP-01 của Let's Encrypt xác minh trên cổng 80, không phải cổng 8088 của lab. Wildcard cần một cơ chế phù hợp như DNS-01. Đổi sang DNS-01 không có nghĩa phải công khai ứng dụng nội bộ; cần quyền cập nhật DNS và tự động hóa gia hạn với thông tin xác thực tối thiểu. [Let's Encrypt: challenge types](https://letsencrypt.org/docs/challenge-types/).

### 10.2. Cấp chứng chỉ trước, bật listener TLS sau

Ví dụ vhost bootstrap, đặt trong cấu hình site đã bật trên máy chủ đích:

```nginx
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
    }
}
```

Ở đây `127.0.0.1:3000` là ứng dụng thật đã chuẩn bị, không phải backend lab. Chỉ thêm `listen [::]:80;` nếu triển khai IPv6 và đã kiểm tra đường đi tương ứng. Chưa tham chiếu tệp chứng chỉ chưa tồn tại.

Chọn **một** cách cài Certbot. Ví dụ dưới đây dùng Snap trên máy Ubuntu đã có `snapd`, chưa có bản Certbot từ APT; không cài hai bản chồng nhau hoặc gỡ bản đang vận hành mà chưa kiểm tra. Dùng đường dẫn đầy đủ để rõ bản đang chạy. [EFF: cài Certbot cho Nginx](https://certbot.eff.org/instructions?os=snap&ws=nginx).

```bash
sudo nginx -t && sudo systemctl reload nginx
sudo snap install --classic certbot
sudo /snap/bin/certbot certonly --nginx -d app.example.com
sudo /snap/bin/certbot certificates
```

`certonly --nginx` dùng Nginx để xác minh quyền kiểm soát tên, nhưng bạn vẫn tự cấu hình HTTPS. Sau khi cấp thành công, lấy đúng đường dẫn từ `certificates`, rồi thay vhost bootstrap bằng cấu hình sau. Nếu tên certificate lineage khác `app.example.com`, chỉnh lại hai đường dẫn tương ứng.

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 308 https://app.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
```

Đây là mẫu một proxy biên, không phải cấu hình đầy đủ cho mọi sản phẩm. Bổ sung vhost mặc định theo các listener đang có, log riêng, giới hạn request và timeout theo ứng dụng. Với IPv6, bổ sung listener HTTPS tương ứng và kiểm thử riêng. Không tạo thêm `default_server` trùng địa chỉ/cổng đã được khai báo.

`fullchain.pem` cung cấp chứng chỉ máy chủ và chuỗi trung gian. Khóa riêng phải được bảo vệ; không sao chép sang web root, Git hoặc bản log hỗ trợ. Sau khi kiểm tra và reload, dùng client bên ngoài truy cập tên miền thật với kho tin cậy mặc định, không dùng `--cacert` của lab.

Nếu backend nằm trên máy khác hoặc đi qua mạng không tin cậy, cân nhắc TLS cho chặng proxy đến backend. Đổi `http://` thành `https://` là chưa đủ: còn cần bật xác minh chứng chỉ upstream, kho CA tin cậy và tên xác minh/SNI thích hợp.

### 10.3. Gia hạn là một phần của triển khai

Kiểm tra cơ chế gia hạn và thử quy trình:

```bash
systemctl list-timers --all | grep -i certbot
sudo /snap/bin/certbot renew --dry-run
```

Với cách cấp `certonly`, bảo đảm Nginx reload sau khi chứng chỉ thực sự được gia hạn. Ví dụ hook chạy bằng quyền quản trị, lưu tại `/etc/letsencrypt/renewal-hooks/deploy/reload-nginx` và đặt executable:

```sh
#!/bin/sh
set -eu
/usr/sbin/nginx -t
/usr/bin/systemctl reload nginx
```

Deploy hook chỉ chạy sau cấp/gia hạn thành công; `renew` trả mã thành công cũng có thể chỉ nghĩa chưa đến lúc gia hạn. Dry run mặc định không chạy deploy hook; thử hook riêng có kiểm soát hoặc dùng tùy chọn `--run-deploy-hooks` khi thử gia hạn. [Certbot: gia hạn và hooks](https://eff-certbot.readthedocs.io/en/stable/using.html#renewing-certificates).

Theo dõi hạn chứng chỉ **đang được phục vụ từ bên ngoài**, lỗi gia hạn và lỗi reload. Không chỉ kiểm tra ngày của tệp trên đĩa. Không bật HSTS dài hạn hoặc `includeSubDomains` trước khi xác minh các website liên quan đều hỗ trợ HTTPS và có phương án vận hành phù hợp.

## 11. Chẩn đoán lỗi theo lớp

| Triệu chứng | Kiểm tra trước | Hướng xử lý |
|---|---|---|
| Tên không phân giải | DNS hoặc `--resolve` có đúng tên/cổng không | Sửa ánh xạ, không chỉnh TLS trước |
| Connection refused | `ss -ltnp`, trạng thái dịch vụ | Kiểm tra listener, cổng và lỗi khởi động |
| Kết nối chờ rồi hết thời gian | Đường mạng, firewall, NAT | Kiểm tra từng đoạn; không tắt toàn bộ firewall |
| Hiện nhầm website | `server_name`, IP/cổng và server mặc định | Xem cấu hình ghép bằng `nginx -T` |
| Lỗi chứng chỉ | Tên SAN, ngày hiệu lực, chuỗi, kho tin cậy | Sửa đúng nguyên nhân, không bỏ xác minh |
| `502 Bad Gateway` | Error log proxy và gọi trực tiếp backend | Kiểm tra backend có nghe đúng cổng/giao thức không |
| `504 Gateway Timeout` | Log và độ trễ backend | Tìm điểm chậm; tăng timeout chỉ khi có lý do |
| `403` khi đọc tệp | Quyền tệp, quyền thư mục cha, index | Cấp quyền đọc/traverse vừa đủ, kiểm tra chính sách bảo mật |
| `404` qua proxy | URI backend thực nhận, quy tắc dấu `/` | Đối chiếu hợp đồng đường dẫn ứng dụng |
| Chuyển hướng lặp | Giao thức ngoài và forwarded header được tin | Sửa cấu hình proxy/application phù hợp topology |
| Reload lỗi | `nginx -t`, journal, đường dẫn khóa/chứng chỉ | Sửa cấu hình trên đĩa trước khi thử lại |

Các lệnh hữu ích trong lab:

```bash
sudo nginx -t
sudo journalctl -u nginx -n 50 --no-pager
sudo tail -n 50 /var/log/nginx/linux-web-lab-app.error.log
sudo tail -n 20 /var/log/nginx/linux-web-lab-backend.access.log
sudo namei -l /var/www/linux-web-lab/docs/index.html
```

Đọc thông báo cụ thể trước khi đổi cấu hình. `502` không tự động chứng minh lỗi firewall; có thể upstream chưa chạy, dùng sai cổng hoặc sai giao thức. Không tăng quyền, tắt AppArmor hay nới quyền khóa riêng như một bước chẩn đoán mặc định.

## 12. Quay lui và dọn lab

Nếu cấu hình mới lỗi, không restart liên tục. Sửa hoặc khôi phục tệp trên đĩa, chạy lại `nginx -t`, rồi mới reload. Một dịch vụ còn chạy với cấu hình cũ không bảo đảm lần khởi động tiếp theo thành công nếu tệp trên đĩa đang sai.

Để tắt riêng lab mà không xóa dữ liệu:

```bash
sudo unlink /etc/nginx/sites-enabled/linux-web-lab-frontend
sudo unlink /etc/nginx/sites-enabled/linux-web-lab-backend
sudo nginx -t && sudo systemctl reload nginx
sudo ss -ltnp
```

Xác minh các listener lab đã biến mất. Nếu bạn đã tắt site mặc định và muốn trở lại trạng thái ban đầu, chỉ tạo lại symlink khi tệp gốc còn tồn tại và việc bật lại site đó là chủ ý. Không khôi phục toàn bộ bản sao `/etc/nginx` trên máy có thay đổi khác mà chưa đối chiếu.

## 13. Bài tập tự kiểm tra

### Đề bài

1. Giải thích vì sao hai website dùng cùng IP/cổng vẫn có thể phục vụ nội dung khác nhau.
2. Trong lab, kiểm tra rằng website tài liệu không bị chuyển vào backend ứng dụng.
3. Gửi header `X-Forwarded-For: 198.51.100.17` trong yêu cầu HTTPS đến `app.lab.test`. Backend sẽ báo gì ở trường `xff`?
4. Tạm thêm một location `/api/` cho ứng dụng và so sánh URI backend nhận khi `proxy_pass` có hoặc không có dấu `/` cuối. Sao lưu tệp trước khi sửa, reload sau mỗi cấu hình hợp lệ và khôi phục khi xong.
5. Vì sao tệp chứng chỉ trên đĩa đã được gia hạn nhưng người dùng vẫn có thể thấy chứng chỉ cũ?

### Gợi ý tự đối chiếu

1. Listener xác định tập virtual host; tên yêu cầu chọn site. Với HTTPS còn có lựa chọn chứng chỉ qua SNI.
2. `docs.lab.test` phải trả HTML, còn `app.lab.test` trả chuỗi `lab-backend` và các trường chẩn đoán.
3. `xff=127.0.0.1`, vì proxy biên ghi đè header client bằng địa chỉ kết nối thật của lần thử cục bộ.
4. Với location tiền tố `/api/`, `proxy_pass` không có URI giữ `/api/`; có URI `/` thay phần tiền tố đã khớp bằng `/`.
5. Nginx có thể chưa reload, đang tham chiếu lineage khác, hoặc client đang tới một máy/load balancer khác. Cần kiểm tra chứng chỉ thực tế được phục vụ trên từng điểm vào.

## 14. Tiêu chí hoàn thành

- [ ] Xác định được vhost, listener, web root và upstream của từng website.
- [ ] `nginx -t` thành công và dịch vụ hoạt động sau reload.
- [ ] Listener lab không mở ra mạng ngoài; backend thật không bị công khai ngoài dự định.
- [ ] Hai tên lab trả đúng nội dung; tên HTTP không khai báo không lộ site khác.
- [ ] TLS xác minh được cả niềm tin lẫn tên miền, không dựa vào `--insecure`.
- [ ] Đường dẫn, query string và forwarded header đúng theo hợp đồng với backend.
- [ ] Nếu triển khai công cộng: DNS, firewall, chuỗi chứng chỉ, gia hạn và reload đã được kiểm tra từ ngoài.
- [ ] Có bản sao lưu, cách quay lui và bằng chứng kiểm thử sau thay đổi.

