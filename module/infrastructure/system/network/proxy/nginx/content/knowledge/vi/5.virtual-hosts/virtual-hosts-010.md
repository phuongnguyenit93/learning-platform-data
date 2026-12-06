# Kiểm tra virtual host bằng curl, Host và --resolve

## 1. Mục tiêu và tình huống thực tế

Trong chương **Virtual host** của module **NETWORK_PROXY_NGINX**, Nginx có thể phục vụ nhiều tên miền trên cùng IP và cổng. Việc chọn đúng khối `server` quyết định request được phục vụ dưới dạng trang tĩnh hay đi đến backend qua reverse proxy; vì vậy đây là điều kiện cần trước khi cấu hình `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging.

Bài học trả lời một câu hỏi vận hành thường gặp: **Làm thế nào xác minh Nginx chọn đúng virtual host khi DNS chưa cập nhật hoặc khi muốn thử máy chủ mới mà không đổi DNS công khai?**

Sau bài này, người học sẽ:

1. Tạo hai virtual host trên cùng một địa chỉ/cổng và nhận diện server mặc định.
2. Gọi trực tiếp IP bằng `curl`, rồi chủ động đặt header `Host` bằng `-H`.
3. Dùng `--resolve` để kết nối tới IP thử nghiệm trong khi URL vẫn chứa hostname mong muốn.
4. Giải thích vì sao `-H 'Host: ...'` và `--resolve` khác nhau khi kiểm thử HTTPS/TLS.
5. Đọc thông tin kết nối, request, status và response bằng `curl -v` / `curl -i`; chẩn đoán sai cổng, DNS, SNI, chứng chỉ và default server.

Thực hành dùng `alpha.lab.test` và `beta.lab.test`. Hậu tố `.test` dành cho môi trường thử nghiệm, không đòi hỏi tên miền công khai.

## 2. Hiểu đúng IP kết nối, Host và SNI

Một HTTP request có nhiều thông tin địa chỉ khác nhau. Chúng phục vụ các giai đoạn riêng của kết nối.

| Thành phần | Chức năng | Ảnh hưởng khi test |
| --- | --- | --- |
| **IP + port** | Đích TCP thực tế | Request phải tới đúng máy Nginx và đúng socket `listen` |
| **Hostname URL** | Tên ở URL, ví dụ `alpha.lab.test` | Curl dùng để phân giải DNS và xây dựng request |
| **HTTP Host** | Tên host client gửi trong HTTP/1.1 | Nginx dùng để chọn virtual host phù hợp trên socket |
| **HTTP/2 :authority** | Pseudo-header mô tả authority của request HTTP/2 | Có vai trò tương đương Host khi chọn đích HTTP |
| **TLS SNI** | Hostname được gửi trong TLS ClientHello | Nginx có thể chọn chứng chỉ/TLS config trước khi đọc HTTP |
| **Tên trên chứng chỉ** | SAN hostname/IP mà chứng chỉ được cấp | Client kiểm tra chứng chỉ khớp với hostname của URL |

Đường đi của một request HTTPS:

```text
curl https://alpha.lab.test/
  |
  +-- Xác định IP đích bằng DNS hoặc --resolve
  +-- Mở TCP tới IP:443
  +-- TLS ClientHello (SNI: alpha.lab.test)
  +-- Kiểm tra chứng chỉ khớp alpha.lab.test và CA đáng tin
  +-- Gửi HTTP Host: alpha.lab.test (HTTP/1.1)
  |      hoặc :authority = alpha.lab.test (HTTP/2)
  v
Nginx
  +-- Nhóm server cùng địa chỉ/cổng listen
  +-- TLS: có thể chọn server theo SNI khi bắt tay
  +-- HTTP: xét Host / :authority để chọn server
  +-- Chọn location và xử lý nội dung hoặc proxy_pass
```

`server_name` chỉ giúp Nginx chọn cấu hình cho request đã đến máy. Nó **không tạo DNS record**. `listen` quyết định địa chỉ/cổng nhận kết nối; `server_name` quyết định hostname được xử lý trong nhóm socket tương ứng.

## 3. Cấu hình lab: hai hostname cùng một socket

### 3.1. Chuẩn bị

Cần một máy Linux có Nginx, `curl` và quyền quản lý cấu hình. Chọn địa chỉ `127.0.0.1:8080` để thử tại máy, tránh ảnh hưởng cổng 80/443 đang có dịch vụ.

Kiểm tra:

```bash
nginx -v
curl --version
sudo nginx -T
```

Trên nhiều bản cài, file `/etc/nginx/conf.d/*.conf` được include bên trong `http { ... }`. Xác nhận cấu trúc thực tế bằng `nginx -T` trước khi đặt cấu hình; **không bọc thêm một khối `http`** nếu file đã được include trong ngữ cảnh `http`.

### 3.2. Ba khối server

Giả sử file `/etc/nginx/conf.d/virtual-host-lab.conf` được include từ `http`, thêm nội dung:

```nginx
# Server mặc định cho socket 127.0.0.1:8080.
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;
    default_type text/plain;
    add_header X-Lab-VHost default always;

    location / {
        return 200 "DEFAULT\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name alpha.lab.test;
    default_type text/plain;
    add_header X-Lab-VHost alpha always;

    location / {
        return 200 "ALPHA\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name beta.lab.test;
    default_type text/plain;
    add_header X-Lab-VHost beta always;

    location / {
        return 200 "BETA\n";
    }
}
```

Chú ý:

- Cả ba khối cùng `listen 127.0.0.1:8080`. Có nhiều `server_name` nhưng chỉ một socket nhận kết nối.
- `default_server` của `listen` xác định server xử lý hostname không khớp. Dòng `server_name _;` **không** có nghĩa dấu `_` là wildcard.
- Header `X-Lab-VHost` và body `DEFAULT`, `ALPHA`, `BETA` giúp phân biệt từng server mà không cần backend.
- Cổng lab chỉ bind vào loopback, nên lệnh curl phải chạy trên cùng máy hoặc trong môi trường có thể kết nối đến loopback đó.

Kiểm tra và áp dụng:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Nếu Nginx không chạy dưới systemd, có thể dùng `sudo nginx -s reload` khi instance đã khởi động. Nếu `nginx -t` báo trùng `default_server` hoặc `bind() failed`, kiểm tra các `listen` đang có trên cùng IP/cổng, rồi chọn cổng lab khác. Không nạp lại cấu hình chưa hợp lệ.

## 4. Bước đầu: gửi request bằng IP

```bash
curl --noproxy '*' -i http://127.0.0.1:8080/
```

Kết quả điển hình (các header phụ có thể khác):

```http
HTTP/1.1 200 OK
Server: nginx
Content-Type: text/plain
X-Lab-VHost: default

DEFAULT
```

Curl tạo header Host từ URL. Vì URL là `http://127.0.0.1:8080/`, HTTP/1.1 Host tương ứng là `127.0.0.1:8080`, không khớp hai hostname khai báo. Request đi vào server mặc định.

Xem request thực tế:

```bash
curl --noproxy '*' --http1.1 -v http://127.0.0.1:8080/
```

Có thể tìm các dòng tương tự:

```text
*   Trying 127.0.0.1:8080...
> GET / HTTP/1.1
> Host: 127.0.0.1:8080
< X-Lab-VHost: default
```

Đừng kết luận virtual host đúng chỉ vì mã `200`. Nhiều server khác nhau đều có thể trả `200`. Dùng header hoặc nội dung phản hồi đặc trưng để xác nhận.

## 5. Phương pháp 1: ép HTTP Host bằng `-H`

Giữ IP kết nối cố định nhưng đổi HTTP Host:

```bash
curl --noproxy '*' -i \
  -H 'Host: alpha.lab.test' \
  http://127.0.0.1:8080/
```

Dấu hiệu mong đợi:

```text
HTTP/1.1 200 OK
X-Lab-VHost: alpha

ALPHA
```

Kiểm tra tên thứ hai:

```bash
curl --noproxy '*' -i \
  -H 'Host: beta.lab.test' \
  http://127.0.0.1:8080/
```

Lần này phải nhận `X-Lab-VHost: beta` và `BETA`.

Trong cả hai lệnh, client vẫn mở TCP đến `127.0.0.1:8080`; khác biệt duy nhất liên quan đến chọn server là header Host. Như vậy, bài test cô lập được hành vi định tuyến theo `server_name` trong HTTP.

### 5.1. Test hostname không tồn tại

```bash
curl --noproxy '*' -i \
  -H 'Host: unknown.lab.test' \
  http://127.0.0.1:8080/
```

Dự kiến trả `DEFAULT` và `X-Lab-VHost: default` vì không có server_name phù hợp.

Trên hệ thống thực, server mặc định có thể cố ý trả 404, 421 hoặc đóng kết nối thay vì trả trang. Quan trọng là kiểm tra **đúng hành vi đã định nghĩa**, không giả định mọi hostname lạ đều trả 200.

### 5.2. Host có cổng

```bash
curl --noproxy '*' -i \
  -H 'Host: alpha.lab.test:8080' \
  http://127.0.0.1:8080/
```

Host HTTP/1.1 hợp lệ có thể chứa cổng. Khi so `server_name`, Nginx xử lý đúng phần tên host; `alpha.lab.test:8080` vẫn được định tuyến tới server alpha.

### 5.3. Giới hạn quan trọng

`-H 'Host: alpha.lab.test'` chỉ đặt HTTP header. Nó không làm DNS phân giải alpha về IP mới và **không tự thay đổi TLS SNI**. Với HTTPS, chỉ thay Host thường chưa đủ để kiểm tra chứng chỉ và lựa chọn server trong bắt tay TLS.

## 6. Phương pháp 2: ép phân giải bằng `--resolve`

### 6.1. Cú pháp và tác dụng

```text
curl --resolve 'HOST:PORT:ADDRESS' 'SCHEME://HOST:PORT/PATH'
```

`--resolve` ghi đè phân giải hostname/cổng sang IP đã chỉ định **trong tiến trình curl hiện tại**. Nó không sửa `/etc/hosts`, không đổi DNS công khai và không tác động các ứng dụng khác.

Chạy với alpha:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:8080:127.0.0.1' \
  http://alpha.lab.test:8080/
```

Vẫn kết nối đến `127.0.0.1:8080`, nhưng URL hostname là `alpha.lab.test`, vì vậy curl tự gửi Host phù hợp. Kết quả mong đợi là `ALPHA`.

Thử beta:

```bash
curl --noproxy '*' -i \
  --resolve 'beta.lab.test:8080:127.0.0.1' \
  http://beta.lab.test:8080/
```

Kết quả mong đợi là `BETA`.

### 6.2. Kiểm chứng địa chỉ thực bằng verbose

```bash
curl --noproxy '*' --http1.1 -v \
  --resolve 'alpha.lab.test:8080:127.0.0.1' \
  http://alpha.lab.test:8080/
```

Trong output, đối chiếu ba yếu tố: kết nối đã thử tới IP nào, Host đã gửi là gì và server nào trả về.

```text
* Added alpha.lab.test:8080:127.0.0.1 to DNS cache
*   Trying 127.0.0.1:8080...
> GET / HTTP/1.1
> Host: alpha.lab.test:8080
< X-Lab-VHost: alpha

ALPHA
```

Tên dòng và trình tự log tùy phiên bản curl. Nếu log cho thấy request đi qua proxy bên ngoài, thêm `--noproxy '*'` như ví dụ để kết nối trực tiếp.

### 6.3. Khớp chính xác hostname và port

`--resolve 'alpha.lab.test:8080:127.0.0.1'` chỉ có tác dụng với kết nối đến **alpha.lab.test:8080**. Nó không áp dụng cho `beta.lab.test:8080` hoặc `alpha.lab.test:443`.

Một ví dụ kiểm tra Nginx thử nghiệm ở IP `203.0.113.10` và cổng HTTPS mặc định 443:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:443:203.0.113.10' \
  https://alpha.lab.test/
```

`203.0.113.10` là địa chỉ tài liệu minh họa, không đại diện server đang có. Khi dùng thật, thay bằng IP cần test và bảo đảm chứng chỉ phù hợp.

### 6.4. So sánh nhanh

| Trường hợp | IP TCP | Host HTTP | SNI HTTPS |
| --- | --- | --- | --- |
| URL bằng IP | IP trong URL | IP (và cổng nếu khác mặc định) | Không phải hostname alpha |
| URL IP + `-H 'Host: alpha.lab.test'` | IP trong URL | Ép alpha | Vẫn theo URL IP |
| URL alpha + `--resolve alpha:port:IP` | IP chỉ định | Theo hostname alpha trong URL | Alpha, nếu dùng HTTPS |

**Kết luận từ phép thử:** `-H` thích hợp để cô lập định tuyến Host ở HTTP; `--resolve` giữ URL và các thông tin hostname nhất quán, đặc biệt hữu ích khi thử HTTPS trước khi đổi DNS.

## 7. HTTPS: vì sao Host và SNI khác nhau?

### 7.1. Bắt tay TLS xảy ra trước HTTP

Xét lệnh:

```bash
curl --noproxy '*' -H 'Host: alpha.lab.test' \
  https://127.0.0.1:8443/
```

URL vẫn dùng IP. Trước khi gửi header Host, curl đã phải bắt tay TLS và kiểm tra chứng chỉ theo địa chỉ trong URL. Chứng chỉ chỉ chứa hostname `alpha.lab.test` thường không hợp lệ cho URL dạng IP; `-H` không tự thêm SNI alpha.

Cách test phù hợp hơn:

```bash
curl --noproxy '*' \
  --resolve 'alpha.lab.test:8443:127.0.0.1' \
  https://alpha.lab.test:8443/
```

Khi đó IP kết nối được ép về loopback, nhưng HTTP Host, TLS SNI và tên dùng để xác minh chứng chỉ đều dựa trên `alpha.lab.test`.

### 7.2. Lab TLS với chứng chỉ tự ký (tùy chọn)

Để chạy minh họa độc lập với CA công khai, tạo một chứng chỉ tự ký ngắn hạn có SAN cho hai tên lab. Lệnh dùng OpenSSL hỗ trợ `-addext`:

```bash
sudo install -d -m 0755 /etc/nginx/lab-certs
sudo openssl req -x509 -nodes -newkey rsa:2048 \
  -sha256 -days 7 \
  -keyout /etc/nginx/lab-certs/lab.key \
  -out /etc/nginx/lab-certs/lab.crt \
  -subj '/CN=alpha.lab.test' \
  -addext 'subjectAltName=DNS:alpha.lab.test,DNS:beta.lab.test'
sudo chmod 600 /etc/nginx/lab-certs/lab.key
```

Khóa riêng chỉ dùng trong lab và phải được bảo vệ. Không đưa file `lab.key` vào kho mã nguồn hoặc chia sẻ cho client.

Thêm các server HTTPS bên dưới vào ngữ cảnh `http`, cạnh ba server cổng 8080:

```nginx
server {
    listen 127.0.0.1:8443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/lab-certs/lab.crt;
    ssl_certificate_key /etc/nginx/lab-certs/lab.key;
    default_type text/plain;
    add_header X-Lab-VHost tls-default always;
    return 421 "TLS_DEFAULT\n";
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name alpha.lab.test;
    ssl_certificate     /etc/nginx/lab-certs/lab.crt;
    ssl_certificate_key /etc/nginx/lab-certs/lab.key;
    default_type text/plain;
    add_header X-Lab-VHost alpha-https always;
    return 200 "ALPHA HTTPS\n";
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name beta.lab.test;
    ssl_certificate     /etc/nginx/lab-certs/lab.crt;
    ssl_certificate_key /etc/nginx/lab-certs/lab.key;
    default_type text/plain;
    add_header X-Lab-VHost beta-https always;
    return 200 "BETA HTTPS\n";
}
```

Kiểm tra rồi reload Nginx:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Thử kết nối và **vẫn xác minh chứng chỉ**, bằng cách chỉ tin chứng chỉ tự ký của lab trong request:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:8443:127.0.0.1' \
  --cacert /etc/nginx/lab-certs/lab.crt \
  https://alpha.lab.test:8443/
```

Kỳ vọng `X-Lab-VHost: alpha-https` và `ALPHA HTTPS`. Thử beta tương tự:

```bash
curl --noproxy '*' -i \
  --resolve 'beta.lab.test:8443:127.0.0.1' \
  --cacert /etc/nginx/lab-certs/lab.crt \
  https://beta.lab.test:8443/
```

Kỳ vọng `X-Lab-VHost: beta-https` và `BETA HTTPS`. File chứng chỉ công khai phải có trên máy chạy curl, nhưng không cần chuyển khóa riêng sang máy client.

`--resolve` lựa chọn IP; `--cacert` thiết lập điểm tin cậy chứng chỉ cho request. Đây là hai chức năng khác nhau. `-k` / `--insecure` có thể giúp chẩn đoán tạm thời nhưng **bỏ qua xác minh chứng chỉ** và không được coi là bằng chứng HTTPS cấu hình đúng.

### 7.3. Khi SNI và Host không nhất quán

Có thể cố tình kết nối bằng URL `https://alpha.lab.test:8443/`, dùng `--resolve` về loopback, nhưng lại đặt `-H 'Host: beta.lab.test'`. Trong trường hợp này, SNI dựa trên hostname của URL (alpha), còn Host/authority mô tả beta.

Hành vi cụ thể tùy phiên bản Nginx, cách cấu hình SSL và lựa chọn server khi xử lý HTTP: có thể vào một server khác hoặc bị từ chối (chẳng hạn mã 421). **Không suy ra quy luật chung chỉ từ thử nghiệm lệch SNI/Host.** Với kiểm thử chức năng bình thường, giữ hostname trong URL, SNI và Host đồng nhất.

### 7.4. HTTP/2 và `:authority`

Với HTTP/2, tên đích thường được biểu diễn bằng pseudo-header `:authority`. Nếu cần kiểm tra trace có header HTTP/1.1 dễ đọc, dùng:

```bash
curl --http1.1 --noproxy '*' -v \
  --resolve 'alpha.lab.test:8443:127.0.0.1' \
  --cacert /etc/nginx/lab-certs/lab.crt \
  https://alpha.lab.test:8443/
```

Cấu hình TLS lab nói trên không bắt buộc kích hoạt HTTP/2; chỉ dùng `--http1.1` để kết quả minh họa nhất quán.

## 8. Khi gặp redirect, proxy hoặc IPv6

### 8.1. Redirect qua cổng khác

Giả sử một server HTTP trả:

```http
HTTP/1.1 301 Moved Permanently
Location: https://alpha.lab.test/
```

Nếu dùng `curl -L` để theo redirect sang HTTPS, phải có ánh xạ cho **cổng 443**. Ánh xạ cổng 80 không tự được áp dụng ở cổng 443:

```bash
curl --noproxy '*' -L -i \
  --resolve 'alpha.lab.test:80:203.0.113.10' \
  --resolve 'alpha.lab.test:443:203.0.113.10' \
  http://alpha.lab.test/
```

IP ở đây chỉ là ví dụ. Thay bằng IP thật, và sử dụng chứng chỉ HTTPS hợp lệ. Khi thử lab cổng 8080/8443, phải cấu hình redirect tương ứng rồi dùng ánh xạ đúng 8443.

### 8.2. Proxy môi trường

Một máy có thể đặt `HTTP_PROXY`, `HTTPS_PROXY` hoặc `ALL_PROXY`. Khi curl sử dụng proxy, DNS/kết nối có thể diễn ra tại proxy thay vì tại máy đang test. Dùng `--noproxy '*'` để ép curl kết nối trực tiếp trong lab và quan sát `curl -v` để xác nhận IP cuối cùng.

### 8.3. IPv6

Nếu Nginx có `listen [::1]:8080`, curl có thể ép hostname về IPv6 loopback:

```bash
curl --noproxy '*' -i \
  --resolve 'alpha.lab.test:8080:[::1]' \
  http://alpha.lab.test:8080/
```

Lệnh chỉ hoạt động khi Nginx thực sự lắng nghe IPv6 loopback ở cổng này. Đừng dùng IPv6 mapping rồi suy rằng nó sẽ vào `listen 127.0.0.1:8080`, bởi đó là socket IPv4 khác.

## 9. Chẩn đoán sai virtual host có hệ thống

| Biểu hiện | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| HTTP 200 nhưng trả `DEFAULT` | Host không khớp; request đi vào default server | Xem Host trong `curl -v`, đối chiếu `server_name` và `listen` |
| `Could not resolve host` | URL hostname không có DNS; mapping `--resolve` sai hostname/port | Kiểm tra cú pháp `HOST:PORT:IP` và URL |
| `Connection refused` | Không có tiến trình nghe trên IP:port | `sudo ss -lntp`, `systemctl status nginx` |
| Timeout | Không định tuyến được, firewall chặn hoặc dịch vụ không phản hồi | Xem `Trying IP:port`, thử từ cùng máy và kiểm tra mạng |
| HTTPS lỗi hostname mismatch | SAN không khớp hostname URL | Kiểm tra URL, SNI, SAN chứng chỉ; dùng `--cacert` đúng |
| `-H Host` nhưng HTTPS trả cert khác | Host không thay hostname TLS | Dùng URL hostname + `--resolve` |
| Chạy `-L` rồi đi sang IP khác | Redirect thay host/cổng; ánh xạ không còn khớp | Xem header `Location`; bổ sung `--resolve` cho host/cổng mới |
| `403` / `404` trên đúng server | Cấu hình `location`, quyền file hoặc backend | Xem dấu hiệu vhost trước, sau đó xem URI và error log |
| Trùng server hoặc default server | Hai server khai báo trùng IP/cổng, tên hoặc `default_server` | `nginx -t` và `nginx -T` |
| Kết quả khác dự kiến khi dùng HTTP/2 | Thay đổi biểu diễn Host thành `:authority` | Dùng `--http1.1 -v` để cô lập HTTP/1.1 |

### 9.1. Xem log để nhận diện server được chọn

Có thể định nghĩa format dưới ngữ cảnh `http`:

```nginx
log_format vhost_lab
    '$remote_addr host=$host http_host="$http_host" '
    'server="$server_name" request="$request" status=$status';
```

Sau đó dùng trong một hoặc nhiều `server`:

```nginx
access_log /var/log/nginx/vhost-lab-access.log vhost_lab;
```

Các biến cần phân biệt:

- `$http_host`: giá trị header Host nhận được nếu client gửi.
- `$host`: tên host được Nginx xác định theo request line, Host hoặc tên server dự phòng.
- `$server_name`: tên server đang xử lý request.

Các giá trị không nhất thiết giống hệt nhau, nhất là request bằng IP, Host có port hoặc không gửi Host. Khi có proxy/CDN phía trước, `$remote_addr` có thể là IP của proxy; không dùng nó để suy ra hostname.

Các lệnh chẩn đoán tại máy chủ:

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntp
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Đường dẫn log tùy bản cài. Output `nginx -T` có thể chứa dữ liệu cấu hình nhạy cảm, nên cần kiểm tra trước khi chia sẻ.

**Thứ tự khoanh vùng lỗi:** IP kết nối → port → TLS/SNI (nếu có) → HTTP Host/authority → `server_name` → `location` → backend. Làm đúng thứ tự giúp phân biệt lỗi virtual host với lỗi ứng dụng phía sau.

## 10. Ma trận kiểm thử và bài thực hành

Sau khi áp dụng đúng cấu hình HTTP mục 3, chạy bảng test:

| Mã | Request | Vhost kỳ vọng |
| --- | --- | --- |
| T1 | `curl -i http://127.0.0.1:8080/` | default |
| T2 | `curl -i -H 'Host: alpha.lab.test' http://127.0.0.1:8080/` | alpha |
| T3 | `curl -i -H 'Host: beta.lab.test' http://127.0.0.1:8080/` | beta |
| T4 | `curl -i -H 'Host: unknown.lab.test' http://127.0.0.1:8080/` | default |
| T5 | `curl -i --resolve 'alpha.lab.test:8080:127.0.0.1' http://alpha.lab.test:8080/` | alpha |
| T6 | `curl -i --resolve 'beta.lab.test:8080:127.0.0.1' http://beta.lab.test:8080/` | beta |

Trong bảng đã lược `--noproxy '*'` để ngắn gọn; thêm khi môi trường có proxy.

Lệnh thu thập metadata kết nối:

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} ip=%{remote_ip} url=%{url_effective}\n' \
  --resolve 'alpha.lab.test:8080:127.0.0.1' \
  http://alpha.lab.test:8080/
```

Cần xem thêm header `X-Lab-VHost` hoặc body để khẳng định chính xác server.

Thử thêm bốn tình huống:

1. **Sai hostname:** Dùng `-H Host` với một tên chưa khai báo và giải thích đường fallback đến default server.
2. **Sai port:** Đặt `--resolve` cho cổng 8081 nhưng URL vẫn là 8080; giải thích vì sao mapping không áp dụng, sau đó sửa thành 8080.
3. **HTTPS:** Nếu đã tạo lab TLS, xác nhận alpha và beta bằng `--resolve` + `--cacert`. So với URL IP + `-H Host` và nêu rõ sự khác nhau ở bước TLS.
4. **Chẩn đoán:** Cố ý khai báo một `server_name` khác hostname đang test, chạy `nginx -t`, request và kiểm tra kết quả. Khôi phục cấu hình đúng sau bài tập.

**Tiêu chí hoàn thành:** Có tệp cấu hình hợp lệ; kết quả request thực tế cho đủ T1–T6; giải thích vì sao hai hostname có chung IP mà vào hai server; chứng minh đúng IP TCP và Host; không dùng `-k` làm bằng chứng chứng chỉ đúng; trình bày được bước kiểm tra khi request đi nhầm server.

## 11. Tài liệu tham khảo

- [curl manual – --resolve](https://curl.se/docs/manpage.html#--resolve): ghi đè DNS theo hostname/cổng.
- [curl manual – --header](https://curl.se/docs/manpage.html#-H): thay header HTTP.
- [NGINX – How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): thứ tự chọn server và xử lý tên host.
- [NGINX – Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS, SNI và chứng chỉ.
