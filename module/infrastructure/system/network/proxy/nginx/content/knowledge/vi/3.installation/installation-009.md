# Kiểm tra cổng lắng nghe và gửi yêu cầu HTTP đầu tiên

## 1. Mục tiêu và bối cảnh

Sau khi cài Nginx, bước kiểm chứng có ý nghĩa nhất là xác định **Nginx đang lắng nghe ở địa chỉ IP và cổng nào**, sau đó **gửi một yêu cầu HTTP thật** đến đúng địa chỉ ấy và đọc phản hồi. Hai việc này trả lời hai câu hỏi khác nhau:

- **Kiểm tra cổng:** hệ điều hành có socket đang ở trạng thái `LISTEN`, do Nginx sở hữu, tại địa chỉ/cổng mong đợi hay không?
- **Kiểm tra HTTP:** một client có thiết lập kết nối và nhận được phản hồi HTTP đúng virtual host, đường dẫn và hành vi cấu hình hay không?

Chỉ thấy tiến trình `nginx` đang chạy chưa chứng minh cấu hình web đã đúng. Ngược lại, nhận được phản hồi HTTP không nhất thiết chứng minh đang truy cập **đúng** Nginx hoặc **đúng** virtual host: có thể một dịch vụ khác đang chiếm cổng, hoặc Nginx chọn server mặc định.

Bài thuộc chương **Cài đặt** của module `NETWORK_PROXY_NGINX`. Phép thử đầu tiên sẽ phục vụ một phản hồi văn bản đơn giản. Sau khi nắm được quy trình, bạn có thể dùng chính các bước này để kiểm tra Nginx làm web server, reverse proxy, virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; các chủ đề cache, WebSocket, gRPC, kiểm soát truy cập, rate limiting và logging cũng đều dựa trên việc kiểm chứng đường đi request.

**Sau bài học, bạn có thể:**

1. Phân biệt địa chỉ bind, cổng TCP, URL, hostname và HTTP `Host` header.
2. Kiểm tra trạng thái dịch vụ và cấu hình trước khi thử truy cập.
3. Dùng `ss` để xác định chính xác socket `LISTEN` của Nginx trên Linux.
4. Dùng `curl` để gửi `GET` và đọc status code, header, body.
5. Tạo một endpoint kiểm tra `/healthz` trong Nginx và xác minh bằng yêu cầu đầu tiên.
6. Chẩn đoán lỗi `Connection refused`, timeout, `404`, `403`, `502` và sai virtual host.

### Các giả định cho bài thực hành

Các ví dụ chính dùng **Linux với Nginx đã cài** và `curl` có sẵn. Một số lệnh cần quyền `sudo`. Tên service, nơi đặt file cấu hình và công cụ quản lý tiến trình có thể khác giữa các bản phân phối; `systemctl` áp dụng khi máy dùng systemd.

Ta sẽ kiểm tra endpoint thử nghiệm trên **`127.0.0.1:8080`** trước. Đây là địa chỉ loopback IPv4, chỉ có ý nghĩa trên chính máy/chính namespace mạng chạy Nginx. Chọn cổng 8080 giúp tránh xung đột với website đang phục vụ tại 80/443 và dễ tách thí nghiệm. Nếu dùng container, mục về Docker ở gần cuối giải thích vì sao `localhost` có thể trỏ đến nơi khác.

## 2. Từ cấu hình `listen` đến yêu cầu HTTP

Nginx nhận kết nối tại một hoặc nhiều **listening socket**. Socket TCP được xác định bởi giao thức cùng địa chỉ IP và cổng mà tiến trình bind. Ví dụ:

| Cấu hình/ngữ cảnh | Ý nghĩa |
|---|---|
| `listen 80;` | Lắng nghe cổng 80 trên các địa chỉ IPv4 phù hợp theo cấu hình phổ biến |
| `listen 127.0.0.1:8080;` | Chỉ lắng nghe IPv4 loopback cổng 8080 |
| `listen 192.0.2.10:8080;` | Lắng nghe cổng 8080 trên IP đó **nếu IP đã gắn với máy**; IP ở đây chỉ là ví dụ tài liệu |
| `listen [::]:80;` | Lắng nghe IPv6 trên địa chỉ wildcard; cách nhận IPv4 còn tùy thiết lập `ipv6only` |
| `listen 443 ssl;` | Lắng nghe HTTPS/TLS trên cổng 443, cần cấu hình chứng chỉ và khóa hợp lệ |

Các địa chỉ như `0.0.0.0:8080` và `127.0.0.1:8080` **khác nhau**:

- `0.0.0.0` là địa chỉ wildcard IPv4, có nghĩa là dịch vụ có thể nhận kết nối trên các địa chỉ IPv4 của máy; firewall, mạng và các chính sách khác vẫn có thể chặn lưu lượng từ xa.
- `127.0.0.1` chỉ nhận kết nối gửi vào loopback của cùng hệ điều hành/namespace; máy khác không thể kết nối trực tiếp đến socket đó qua IP mạng của máy.
- `[::]` là wildcard IPv6; không nên suy từ một socket IPv6 rằng IPv4 cũng hoạt động. Hãy kiểm tra từng họ địa chỉ.

Trong HTTP, **cổng lắng nghe và virtual host là hai bước chọn khác nhau**:

```text
curl http://127.0.0.1:8080/healthz
       │         │      │
       │         │      └── Request target /healthz
       │         └───────── TCP port 8080
       └─────────────────── IPv4 destination
                 │
           Nginx LISTEN
                 │
          Chọn server block
          bằng listen + Host
                 │
           Chọn location
                 │
             HTTP response
```

Để chọn đúng virtual host, Nginx còn xét hostname của request (`Host` trong HTTP/1.1 hoặc `:authority` trong HTTP/2) và `server_name`. Vì vậy **TCP kết nối được** chưa đủ để khẳng định **request đã vào đúng khối `server`**.

## 3. Kiểm tra dịch vụ và cấu hình Nginx trước khi gửi request

### 3.1. Xem trạng thái dịch vụ

Trên hệ thống dùng systemd:

```bash
sudo systemctl status nginx --no-pager
```

Nếu service đang chạy, bạn thường thấy `Active: active (running)`. Nếu không, có thể thử khởi động trong môi trường thử nghiệm:

```bash
sudo systemctl start nginx
sudo systemctl status nginx --no-pager
```

Việc này áp dụng cho dịch vụ có tên `nginx`. Trong container hoặc khi Nginx được chạy thủ công, có thể **không có systemd**; khi đó, kiểm tra tiến trình bằng:

```bash
ps -ef | grep '[n]ginx'
```

Một hệ thống Nginx điển hình có master process và một hoặc nhiều worker process. Trạng thái tiến trình chỉ cho thấy dịch vụ tồn tại, chưa cho biết cổng có mở hay HTTP trả lời đúng không.

### 3.2. Kiểm tra cấu hình trước khi reload

```bash
sudo nginx -t
```

Khi thành công, Nginx thường báo cú pháp hợp lệ và phép thử cấu hình thành công. Nếu thất bại, cần đọc thông báo kèm file và dòng lỗi, sửa rồi chạy lại; **không reload một cấu hình chưa hợp lệ**.

Để xem cấu hình đã được Nginx hợp nhất từ các file `include`:

```bash
sudo nginx -T
```

`nginx -T` vừa kiểm tra vừa in cấu hình; output có thể dài và có thông tin triển khai, nên chỉ xem trong môi trường có quyền phù hợp. Khi cần tìm cổng mà không đọc thủ công toàn bộ output, có thể tìm các dòng `listen` trong kết quả, nhưng nhớ rằng **file được khai báo** không đồng nghĩa chắc chắn **socket đã bind thành công**.

### 3.3. Những điều chưa thể kết luận từ `nginx -t`

Lệnh này kiểm tra cấu hình, không gửi HTTP request. Nó không xác nhận backend đang chạy hay endpoint nghiệp vụ đáp ứng. Ví dụ, một `proxy_pass http://127.0.0.1:9000;` có thể đúng cú pháp dù port 9000 không có ứng dụng nào lắng nghe. Vì vậy, sau phép thử cấu hình vẫn cần xem socket và dùng `curl`.

## 4. Kiểm tra socket `LISTEN` bằng `ss`

Trên đa số Linux hiện đại, `ss` thuộc bộ công cụ iproute2 và là lựa chọn phù hợp để xem TCP socket:

```bash
sudo ss -ltnp
```

Giải thích các tùy chọn:

| Tùy chọn | Tác dụng |
|---|---|
| `-l` | Chỉ lấy socket ở trạng thái lắng nghe |
| `-t` | Chỉ lấy TCP socket |
| `-n` | Hiển thị IP và cổng dưới dạng số, tránh phân giải tên dịch vụ/DNS |
| `-p` | Hiển thị tiến trình liên quan nếu có đủ quyền |

Một kết quả **minh họa**:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      511     127.0.0.1:8080    0.0.0.0:*   users:(("nginx",pid=1234,fd=8))
LISTEN 0      511     0.0.0.0:80        0.0.0.0:*   users:(("nginx",pid=1234,fd=9))
```

Đây là dữ liệu ví dụ, không phải đầu ra thực của máy đang học. PID, FD, queue và địa chỉ thực tế sẽ khác.

Cách đọc:

- `Local Address:Port` là địa chỉ/cổng mà tiến trình đang listen.
- `127.0.0.1:8080` nghĩa là chỉ có endpoint loopback IPv4 tại 8080.
- `0.0.0.0:80` nghĩa là TCP/IPv4 đang listen trên các interface IPv4 của máy.
- `Process` giúp xác nhận đây là `nginx` chứ không phải dịch vụ khác. Tên/PID có thể không hiện nếu thiếu quyền.
- `Recv-Q` và `Send-Q` của listening socket trên Linux liên quan đến các hàng đợi accept/backlog; không diễn giải chúng thành số HTTP request đã hoàn tất.

Để lọc kết quả theo cổng:

```bash
sudo ss -ltnp | grep ':8080'
sudo ss -ltnp | grep ':80 '
```

Nếu công cụ `ss` không có sẵn, có thể dùng `lsof` khi đã cài:

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

Chỉ xem `ss -ltnp` là **bằng chứng socket listen**. Nó không kiểm tra HTTP routing, response body hay chứng chỉ HTTPS.

### Phân biệt socket `LISTEN` với kết nối đã thiết lập

Sau khi có client kết nối, `ss -tn` có thể hiển thị socket ở trạng thái `ESTAB`. Hai loại không giống nhau:

- `LISTEN`: Nginx sẵn sàng nhận kết nối TCP mới.
- `ESTAB`: một kết nối TCP đã được thiết lập giữa hai đầu.

Nginx có thể listen đúng cổng nhưng không có client nào đang kết nối. Ngược lại, số lượng `ESTAB` lớn không cho biết mỗi kết nối đang phục vụ bao nhiêu HTTP request, vì keepalive/HTTP/2 có thể tái sử dụng socket.

## 5. Gửi yêu cầu HTTP đầu tiên bằng `curl`

Nếu `ss` cho thấy Nginx lắng nghe `127.0.0.1:8080`, thử trước với:

```bash
curl -i http://127.0.0.1:8080/
```

`curl` mặc định gửi phương thức `GET` cho URL HTTP này. Tùy chọn `-i` in **response header và response body** cùng nhau.

Một phản hồi có thể là:

```http
HTTP/1.1 200 OK
Server: nginx
Content-Type: text/html
Content-Length: 123

<!doctype html>
<html><body>Welcome to nginx!</body></html>
```

Đây là phản hồi minh họa. Nội dung, kích thước, header và status sẽ phụ thuộc cấu hình thực tế; một trang mặc định của bản phân phối cũng có thể khác ví dụ.

Điểm cần đọc:

1. Dòng `HTTP/1.1 200 OK`: server trả status **200**. Với HTTP/2, cách `curl` hiển thị dòng trạng thái có thể khác.
2. `Content-Type`: loại nội dung mà server khai báo.
3. `Content-Length`: số byte của body nếu header này xuất hiện; HTTP không bắt buộc mọi phản hồi phải có `Content-Length`.
4. Body: dữ liệu Nginx thực sự trả về.

Thành công của `curl` chứng minh yêu cầu HTTP đã có phản hồi, nhưng **chỉ khi đối chiếu với endpoint kỳ vọng** mới kết luận đúng virtual host hoặc ứng dụng.

### Các tùy chọn `curl` cần nhớ

| Lệnh | Mục đích |
|---|---|
| `curl http://127.0.0.1:8080/` | Gửi GET và hiển thị body |
| `curl -i http://127.0.0.1:8080/` | Hiển thị response header và body |
| `curl -v http://127.0.0.1:8080/` | Hiện thông tin kết nối, request gửi đi và response nhận về |
| `curl -I http://127.0.0.1:8080/` | Gửi **HEAD**, chỉ yêu cầu header; không hoàn toàn tương đương GET |
| `curl --connect-timeout 3 --max-time 10 -i http://127.0.0.1:8080/` | Giới hạn thời gian kết nối và tổng thời gian chạy request |
| `curl -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/` | Chỉ in mã trạng thái HTTP; phù hợp khi theo dõi nhanh |

Dùng `-v` khi cần thấy client đang kết nối tới IP/cổng nào và đã gửi header `Host` nào. Với HTTP/1.1, request thông thường có dạng:

```http
GET / HTTP/1.1
Host: 127.0.0.1:8080
User-Agent: curl/...
Accept: */*

```

Sau dòng trống kết thúc phần header, server xử lý request và trả response. Nội dung `User-Agent`/phiên bản do phiên bản `curl` quyết định; ví dụ trên chỉ minh họa cấu trúc.

Để phân biệt “có phản hồi HTTP lỗi” với “không kết nối được”, hãy nhớ: **`curl -i` vẫn có thể hoàn tất quá trình truyền HTTP khi nhận 404/502**. Lệnh `curl` không mặc nhiên coi mọi mã HTTP 4xx/5xx là lỗi kết nối. Trong script, có thể dùng `--fail-with-body` (nếu phiên bản `curl` hỗ trợ) hoặc kiểm tra `%{http_code}`.

## 6. Tạo endpoint kiểm tra riêng: `/healthz`

Trang mặc định có thể bị thay đổi hoặc không tồn tại. Để kiểm tra dễ lặp lại, hãy tạo một endpoint trả văn bản cố định từ chính Nginx. Dưới đây là **khối `server`** dùng trong môi trường thử nghiệm:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name hello.test;

    location = /healthz {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location / {
        return 404;
    }
}
```

Giải thích các thành phần:

- `listen 127.0.0.1:8080;`: chỉ bind loopback IPv4 cổng 8080; phù hợp phép thử cục bộ.
- `server_name hello.test;`: tên virtual host **giả lập dành cho tài liệu/thử nghiệm**, không cần đưa ra Internet.
- `location = /healthz`: khớp chính xác đường dẫn `/healthz`.
- `default_type text/plain;`: khai báo content type cho response dạng văn bản.
- `return 200 "nginx ok\n";`: trả ngay status 200 và body, không gọi backend.
- `location / { return 404; }`: các đường dẫn khác trả 404 trong server block này.

**Vị trí đặt cấu hình:** `server` phải nằm trong ngữ cảnh `http`. Ở nhiều bản cài Linux, các file `/etc/nginx/conf.d/*.conf` được include bên trong `http`; ở một số hệ thống Debian/Ubuntu còn có `sites-available`/`sites-enabled`. Hãy dựa vào cấu trúc hiện hữu qua `nginx -T` để chọn nơi đặt phù hợp. Không chèn một khối `http` thứ hai vào một file vốn đã được include trong `http` và không ghi đè cấu hình production.

Sau khi thêm cấu hình vào một file được Nginx nạp, chạy:

```bash
sudo nginx -t
sudo nginx -s reload
```

Lệnh đầu kiểm tra cấu hình; chỉ chạy lệnh reload khi kiểm tra thành công. Khi Nginx chạy qua service, có thể reload bằng `sudo systemctl reload nginx` nếu service hỗ trợ.

Kiểm tra socket:

```bash
sudo ss -ltnp | grep ':8080'
```

Sau đó gửi request với **đúng Host**:

```bash
curl -i -H 'Host: hello.test' http://127.0.0.1:8080/healthz
```

Phản hồi kỳ vọng về mặt nội dung:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 9

nginx ok
```

Tùy phiên bản/cấu hình, response có thể có thêm header `Server`, `Date`, `Connection` và các header khác. `Content-Length: 9` trong ví dụ là số byte của `nginx ok\n` theo ASCII/UTF-8.

Đây là **bài kiểm tra Nginx tự trả HTTP**. Nó giúp kiểm tra cổng, HTTP parser, định tuyến `server`/`location` và phần phản hồi; nó chưa chứng minh ứng dụng backend hoạt động, bởi cấu hình không có `proxy_pass`.

### Tránh nhầm giữa tên miền và địa chỉ kết nối

Bạn cũng có thể thử:

```bash
curl -i --resolve hello.test:8080:127.0.0.1 \
  http://hello.test:8080/healthz
```

`--resolve` bảo `curl` ánh xạ tạm tên `hello.test` với IP `127.0.0.1` **cho cổng 8080 trong request này**. URL vẫn giữ tên host để client gửi header Host phù hợp. Không cần chỉnh file `/etc/hosts` hoặc cấu hình DNS hệ thống.

Nếu môi trường đặt biến `HTTP_PROXY`/`http_proxy` để ép `curl` dùng proxy đi ra ngoài, có thể dùng `--noproxy '*'` khi kiểm tra localhost để đảm bảo phép thử đi trực tiếp tới máy cục bộ.

## 7. Kiểm tra đúng virtual host và `location`

Một Nginx có thể phục vụ nhiều website trên **cùng cổng**:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name app-one.test;

    location / {
        default_type text/plain;
        return 200 "app one\n";
    }
}

server {
    listen 127.0.0.1:8080;
    server_name app-two.test;

    location / {
        default_type text/plain;
        return 200 "app two\n";
    }
}
```

Khi cả hai block được nạp, có thể so sánh:

```bash
curl -i -H 'Host: app-one.test' http://127.0.0.1:8080/
curl -i -H 'Host: app-two.test' http://127.0.0.1:8080/
```

Cùng địa chỉ `127.0.0.1:8080`, nhưng HTTP `Host` khác nhau khiến Nginx chọn server block khác nhau. Nếu không khớp `server_name`, Nginx chọn **default server** của nhóm địa chỉ/cổng `listen` tương ứng, được xác định bởi `default_server` hoặc thứ tự cấu hình trong nhóm; nó không nhất thiết trả 404.

Vì thế, nếu `curl http://127.0.0.1:8080/` trả trang không mong muốn, trước khi kết luận Nginx cài sai hãy kiểm tra:

1. `Host` mà client đã gửi.
2. Các `server_name` và `listen` trong cấu hình được Nginx thực sự nạp.
3. Có nhiều server block cùng địa chỉ/cổng hay không; block nào là default.
4. `location` khớp đường dẫn và có `return`, `root`, `proxy_pass` hoặc quy tắc rewrite nào.

Một câu trả lời `200` từ **sai virtual host** vẫn là sai đối với mục tiêu bài kiểm thử.

## 8. Vì sao kiểm tra trên localhost thành công nhưng từ máy khác thất bại?

Vấn đề này phổ biến khi chuyển từ bài cài đặt sang triển khai Nginx phía trước backend.

### 8.1. Socket chỉ bind loopback

Nếu cấu hình:

```nginx
listen 127.0.0.1:8080;
```

thì máy khác không thể kết nối trực tiếp đến `IP_MAY_CHU:8080`. Nếu thực sự cần cho client ở ngoài máy truy cập, có thể cấu hình bind địa chỉ interface phù hợp hoặc wildcard IPv4:

```nginx
listen 8080;
```

Sau đó kiểm tra lại `nginx -t`, reload và `ss -ltnp`. Việc bind ra nhiều interface phải phù hợp phạm vi dịch vụ dự định, firewall và chính sách truy cập. Với hệ thống public, thường đặt Nginx tại 80/443, TLS và cấu hình kiểm soát truy cập thích hợp.

### 8.2. Firewall hoặc đường mạng không cho đi qua

Ngay cả khi `ss` hiện `0.0.0.0:8080`, máy ngoài vẫn có thể bị chặn bởi:

- Tường lửa trên máy Linux.
- Firewall hoặc security group của nhà cung cấp cloud.
- NAT/port forwarding, mạng container hoặc hạ tầng phía trước.
- Định tuyến, DNS hoặc địa chỉ IP truy cập sai.

Hãy thử từ **chính máy Nginx** trước, sau đó từ một client khác trong cùng mạng, cuối cùng mới từ điểm truy cập đích. Cách kiểm tra theo từng chặng giúp tránh sửa nhầm cấu hình Nginx khi nguyên nhân nằm ở mạng.

### 8.3. Địa chỉ IPv4 và IPv6 khác nhau

`localhost` có thể phân giải thành `127.0.0.1` và `::1`. Nếu Nginx chỉ listen IPv4, lệnh dùng IPv6 loopback có thể thất bại:

```bash
curl -4 -i http://localhost:8080/healthz
curl -6 -i http://localhost:8080/healthz
```

Kết quả tùy cấu hình DNS/`hosts` và socket IPv6 thực tế. Kiểm tra `ss -ltnp` để biết Nginx đang listen họ địa chỉ nào. Không suy rằng IPv4 thành công thì IPv6 cũng sẽ thành công.

## 9. Khi Nginx làm reverse proxy: cần hai phép thử

Endpoint `/healthz` tự trả 200 kiểm tra phần phía trước. Nhưng khi dùng `proxy_pass`, một request phải đi qua **hai chặng kết nối**:

```text
Client / curl
    │ HTTP tới Nginx (ví dụ :8080)
    ▼
Nginx reverse proxy
    │ HTTP tới backend (ví dụ :9000)
    ▼
Ứng dụng backend
```

Ví dụ cấu hình cần **backend có thật** lắng nghe tại `127.0.0.1:9000`:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name api.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ok\n";
    }

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Sau khi kiểm tra và reload, hãy chạy hai phép thử:

```bash
curl -i -H 'Host: api.test' \
  http://127.0.0.1:8080/nginx-health

curl -i -H 'Host: api.test' \
  http://127.0.0.1:8080/api/orders
```

Nếu phép thử đầu trả `200 nginx ok` nhưng phép thứ hai trả `502 Bad Gateway`, điều đó gợi ý **Nginx đang nhận và xử lý HTTP bình thường**, nhưng gặp lỗi khi liên hệ hoặc nhận phản hồi phù hợp từ backend. Cần xác minh backend, mạng nội bộ và giao thức upstream, thay vì tiếp tục chỉ kiểm tra cổng 8080.

Với nhiều backend trong một `upstream`, cách kiểm tra tương tự nhưng cần biết backend nào nhận request. Có thể cấu hình logging thêm `$upstream_addr`, `$upstream_status` và `$upstream_response_time` để phân biệt lỗi từng backend. Các phép thử tải/cân bằng tải chuyên sâu sẽ là bước tiếp theo.

## 10. Kiểm tra HTTPS/TLS: thêm lớp bắt tay trước HTTP

Một listener HTTPS tại `443` yêu cầu cả TCP **và** TLS trước khi xử lý HTTP. Ví dụ:

```nginx
server {
    listen 443 ssl;
    server_name secure.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/private.key;

    location = /healthz {
        default_type text/plain;
        return 200 "https ok\n";
    }
}
```

Đường dẫn certificate/key trên là ví dụ, chỉ hợp lệ khi tồn tại các file tương ứng và chứng chỉ phù hợp hostname. Khi thử trên máy cục bộ mà DNS chưa trỏ về `127.0.0.1`, có thể dùng:

```bash
curl -v --resolve secure.example.test:443:127.0.0.1 \
  https://secure.example.test/healthz
```

`--resolve` giữ hostname cho cả HTTP Host và **TLS SNI**, đồng thời ép kết nối đến `127.0.0.1`. `curl` vẫn xác minh chuỗi tin cậy và tên miền của chứng chỉ theo mặc định. Nếu chứng chỉ không được client tin cậy, quá trình sẽ báo lỗi xác minh; đó là vấn đề TLS, không đồng nghĩa Nginx không listen. Trong môi trường thử nghiệm nên dùng CA/chứng chỉ được tin cậy hoặc cung cấp CA kiểm thử phù hợp, thay vì mặc định tắt xác minh.

Cần phân biệt:

| Kiểm tra | Xác nhận được |
|---|---|
| `ss -ltnp` thấy `:443` | Có TCP socket đang listen |
| `curl -v https://...` bắt tay TLS thành công | TLS có thể thiết lập với server |
| `curl -i https://.../healthz` trả nội dung đúng | Sau TLS, HTTP routing/response hoạt động |
| `curl -i https://.../api/...` trả dữ liệu đúng | Thêm kiểm tra đường reverse proxy và backend |

Mở `http://IP:443` vào một listener chỉ chấp nhận TLS không phải phép thử HTTP hợp lệ; có thể nhận lỗi `400` hoặc kết nối bị đóng tùy cấu hình.

## 11. Chẩn đoán lỗi thường gặp

Bắt đầu từ lỗi cụ thể, rồi kiểm tra chặng liên quan.

| Hiện tượng | Ý nghĩa thường gặp | Bước kiểm tra đầu |
|---|---|---|
| `curl: (7) Failed to connect ... Connection refused` | Không có listener chấp nhận tại đích, hoặc có thiết bị trả từ chối | `ss -ltnp`, IP, port, trạng thái Nginx, kiểu bind |
| `curl: (28) Connection timed out` | Client không nhận được kết nối/phản hồi đúng hạn | IP, route, firewall, security group, backend và timeout |
| `curl: (6) Could not resolve host` | Không phân giải được hostname | DNS/`hosts` hoặc dùng `--resolve` để thử |
| HTTP `200` nhưng body không đúng | Sai virtual host, `location` hoặc trang mặc định | `Host`, `server_name`, `location`, cấu hình nạp |
| HTTP `301`/`302` | Server yêu cầu chuyển hướng | Đọc header `Location`; dùng `curl -i`, cân nhắc `-L` để theo redirect khi cần |
| HTTP `403 Forbidden` | Từ chối truy cập ở lớp HTTP | Quyền file, `deny`/`allow`, authentication, chính sách |
| HTTP `404 Not Found` | URL không khớp nội dung/route được phục vụ | `location`, `root`, `try_files`, URL backend |
| HTTP `502 Bad Gateway` | Nginx gặp lỗi giao tiếp hay phản hồi upstream không hợp lệ | Backend còn chạy? IP/cổng/giao thức đúng? `error.log` nói gì? |
| HTTP `504 Gateway Timeout` | Nginx không nhận upstream response đúng thời hạn chờ | Độ trễ backend, kết nối upstream, timeout, mạng |
| HTTPS báo lỗi certificate | Client không xác minh được chứng chỉ/TLS | Hostname, SNI, chuỗi CA, thời hạn chứng chỉ |
| `Address already in use` khi start/reload | Cổng/địa chỉ đang được tiến trình khác dùng hoặc cấu hình listen xung đột | `ss -ltnp` xác định PID và địa chỉ/cổng đang bị chiếm |

Lỗi `404`/`403` có thể đến từ Nginx **hoặc backend**, tùy cấu hình; chỉ nhìn status code thường chưa đủ để kết luận nguồn gốc. Tương tự, timeout có thể phát sinh ở giai đoạn TCP hoặc khi chờ backend trả HTTP. `curl -v` và log giúp phân biệt các giai đoạn.

### Quy trình khoanh vùng bốn bước

**Bước 1 — Xác nhận cấu hình và tiến trình.**

```bash
sudo nginx -t
sudo systemctl status nginx --no-pager
```

Nếu không dùng systemd, thay bằng `ps` hoặc công cụ quản lý tiến trình thực tế.

**Bước 2 — Xác nhận socket đang listen.**

```bash
sudo ss -ltnp
```

Kiểm tra đúng IP, đúng port và đúng tiến trình.

**Bước 3 — Thử HTTP cục bộ với Host đúng.**

```bash
curl -v --connect-timeout 3 --max-time 10 \
  -H 'Host: hello.test' http://127.0.0.1:8080/healthz
```

Dùng `-v` để thấy IP đích, request header, status và lỗi kết nối nếu có.

**Bước 4 — Xem lỗi và thử backend khi cần.**

```bash
sudo journalctl -u nginx -n 50 --no-pager
sudo tail -n 50 /var/log/nginx/error.log
```

Vị trí log tùy bản cài và chỉ có `journalctl` khi hệ thống dùng systemd. Nếu `/healthz` trả đúng nhưng `/api` lỗi, cần thử kết nối trực tiếp đến backend từ chính môi trường Nginx đang chạy và kiểm tra `proxy_pass`.

## 12. Lưu ý khi chạy Nginx trong Docker/container

Trong container, `127.0.0.1` bên trong Nginx là **loopback của container**, không phải mặc nhiên là loopback của máy host. Nginx trong container thường cần listen trên interface phù hợp, ví dụ `0.0.0.0:80`, để nhận kết nối qua cơ chế port publishing.

Ví dụ thử một image Nginx tiêu chuẩn trong môi trường Docker đã cài và có thể tải image:

```bash
docker run --rm -d --name nginx-http-lab \
  -p 127.0.0.1:8080:80 nginx:stable
```

Ý nghĩa của mapping `-p 127.0.0.1:8080:80`:

- Máy host mở cổng `127.0.0.1:8080`.
- Docker chuyển lưu lượng được publish đến cổng `80` của container.
- Nginx trong container phải thực sự listen tại cổng 80 trên interface có thể nhận kết nối được publish.

Kiểm tra từ host:

```bash
docker ps
docker port nginx-http-lab
curl -i http://127.0.0.1:8080/
```

Dừng thí nghiệm:

```bash
docker stop nginx-http-lab
```

Đây là ví dụ tùy chọn, **không cần Docker để hoàn thành bài học**. Nếu host đã có một service chiếm cổng 8080, cần chọn cổng host khác. Một số môi trường có proxy/cơ chế mạng container riêng, vì vậy hãy đối chiếu `docker port`, cấu hình bind trong container và kết quả `curl` thay vì giả định listener của host và listener của container là một socket.

## 13. Thực hành có hướng dẫn và tiêu chí đạt

### Bài thực hành A — HTTP đầu tiên do Nginx tự trả

**Yêu cầu:** Nginx trả HTTP 200 với body đúng `nginx ok\n` tại `http://hello.test:8080/healthz`, trong khi socket chỉ mở tại `127.0.0.1:8080`.

Thực hiện lần lượt:

1. Xác định cấu trúc file cấu hình Nginx, thêm khối `server` ở mục 6 vào vị trí được `http` include.
2. Chạy `sudo nginx -t`; chỉ reload nếu cấu hình hợp lệ.
3. Dùng `ss -ltnp` xác nhận socket `127.0.0.1:8080` và tiến trình `nginx`.
4. Chạy `curl -i -H 'Host: hello.test' http://127.0.0.1:8080/healthz`.
5. Ghi lại status, `Content-Type` và body. Dùng `curl -v` nếu kết quả chưa như dự kiến.
6. Thử đường dẫn không khai báo như `/missing`; với khối `server` mẫu, bạn sẽ nhận `404`.

**Tiêu chí đạt:** phép thử cấu hình thành công; cổng listen đúng; request `/healthz` trả HTTP 200 với body dự kiến; `/missing` trả 404. Nếu trên máy có những virtual host khác cùng cổng, cần đối chiếu `Host` và block đang được Nginx chọn.

### Bài thực hành B — Phân biệt lỗi TCP và lỗi HTTP

So sánh:

```bash
# Đường dẫn không có, nhưng TCP/HTTP vẫn hoạt động.
curl -i -H 'Host: hello.test' http://127.0.0.1:8080/missing

# Một cổng giả định chưa có service: có thể bị từ chối.
curl -v --connect-timeout 2 http://127.0.0.1:18081/
```

Nếu cổng 18081 tình cờ có service khác, kết quả có thể khác dự kiến; kiểm tra bằng `ss` trước khi diễn giải. Trong tình huống 404, đã có HTTP response. Với `Connection refused`, request chưa đạt tới tầng xử lý HTTP của Nginx tại đích.

### Bài thực hành C — Sai Host nhưng đúng IP

Giữ cấu hình `server_name hello.test`. Chạy:

```bash
curl -i -H 'Host: hello.test' http://127.0.0.1:8080/healthz
curl -i -H 'Host: another.test' http://127.0.0.1:8080/healthz
```

Nếu đây là **server block duy nhất trên địa chỉ/cổng đó**, cả hai request có thể vẫn đi vào cùng block vì nó là default. Từ thử nghiệm này rút ra rằng **`server_name` không tự tạo quy tắc “Host sai thì từ chối”**. Muốn kiểm tra nghiêm ngặt virtual host cần thêm một default server có hành vi rõ ràng và định tuyến cho host mong muốn; cách đặt các server block phải phù hợp chính sách truy cập của hệ thống.

## 14. Câu hỏi tự kiểm tra

**1. `systemctl status nginx` báo `active (running)`. Đã đủ kết luận website hoạt động chưa?**

Chưa. Cần xác nhận socket `LISTEN` thực tế, gửi request tới đúng IP/cổng/Host và kiểm tra status/body. Website có thể lỗi định tuyến hoặc backend ngay cả khi service còn chạy.

**2. Tại sao `curl http://127.0.0.1:8080/` có thể trả trang khác `curl -H 'Host: hello.test' ...`?**

Vì virtual host được chọn dựa trên cả địa chỉ/cổng listen và hostname HTTP. Host khác có thể chọn một `server` khác hoặc default server.

**3. `curl -I` có phải là cách gửi GET và chỉ ẩn body không?**

Không. `-I` gửi phương thức HTTP `HEAD`; để thực sự kiểm tra GET hãy dùng `curl -i`, hoặc bỏ output body bằng `-o /dev/null` khi muốn.

**4. `ss` hiển thị `127.0.0.1:8080`, nhưng máy khác không truy cập được qua IP mạng của server. Vì sao?**

Vì socket chỉ bind loopback. Cần bind interface phù hợp để tiếp nhận kết nối từ mạng khác và bảo đảm firewall/route cho phép.

**5. Vì sao `curl` trả 404 lại là thông tin hữu ích khi cài Nginx?**

Nó cho thấy đã nhận phản hồi HTTP từ một thành phần phục vụ request. Cần kiểm tra URL, Host, server/location và phân biệt 404 do Nginx hay upstream để tìm nguyên nhân ứng dụng.

**6. `/healthz` của Nginx trả 200 nhưng `/api/orders` trả 502. Điều đó gợi ý gì?**

Phần TCP/HTTP và routing cho endpoint tự trả đang hoạt động. Cần kiểm tra đường `proxy_pass`, khả năng kết nối/tình trạng ứng dụng backend và log upstream.

**7. Có thể dùng `curl --resolve` để kiểm tra virtual host trước khi DNS public được cập nhật không?**

Có. Nó ánh xạ hostname và cổng tới địa chỉ thử nghiệm chỉ cho lời gọi `curl`, đồng thời giữ tên host trong URL. Khi dùng HTTPS, hostname còn được dùng cho SNI và xác minh chứng chỉ.

**8. Vì sao nghe thấy “đã mở cổng 443” chưa đủ để khẳng định HTTPS thành công?**

Vì TLS handshake, SNI, chứng chỉ, khóa và HTTP routing sau khi giải mã còn có thể lỗi. Phải kiểm tra bằng một yêu cầu HTTPS thật và đọc kết quả xác minh TLS.

### Ghi nhớ

**Cấu hình hợp lệ → tiến trình chạy → socket `LISTEN` đúng → client kết nối được → HTTP trả response đúng** là chuỗi xác minh tối thiểu sau khi cài Nginx. Với reverse proxy, bổ sung bước xác minh **Nginx kết nối được backend và backend trả nội dung mong đợi**. Nắm vững phép thử đầu tiên này sẽ giúp bạn khoanh vùng nhanh sự cố khi tiếp tục thực hành virtual host, `location`, `upstream`, TLS, caching và các giao thức nâng cao.
