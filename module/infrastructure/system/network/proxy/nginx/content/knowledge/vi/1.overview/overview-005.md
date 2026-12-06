# Quan hệ giữa Nginx với DNS, HTTP, TLS và tường lửa

Khi một người dùng truy cập `https://app.example.com`, Nginx không làm việc một mình. DNS giúp trình duyệt tìm địa chỉ đích; mạng và tường lửa quyết định kết nối có đến được máy chủ hay không; TLS bảo vệ phiên HTTPS; HTTP mang yêu cầu và phản hồi; còn Nginx tiếp nhận yêu cầu, chọn virtual host, xử lý theo `location` và có thể chuyển tiếp đến ứng dụng phía sau.

Hiểu ranh giới của từng thành phần là nền tảng để cấu hình Nginx làm **web server** hoặc **reverse proxy**, cũng như để tìm đúng nguyên nhân khi gặp lỗi truy cập, chứng chỉ, định tuyến hay backend.

## 1. Nginx nằm ở đâu trong hành trình một yêu cầu?

Xét một ứng dụng chạy tại `127.0.0.1:3000` trên máy chủ Linux. Người dùng truy cập ứng dụng qua tên miền `app.example.com`:

```text
Người dùng mở https://app.example.com/
               |
               | (1) Tra cứu DNS: app.example.com -> địa chỉ IP
               v
      IP công khai / IP của load balancer
               |
               | (2) Kết nối TCP tới cổng 443
               |     Tường lửa / security group cho phép hay chặn?
               v
        Nginx lắng nghe :443
               |
               | (3) Bắt tay TLS, chọn chứng chỉ theo SNI
               | (4) Đọc HTTP request, chọn server/location
               v
       reverse proxy / web server
               |
               | (5) proxy_pass tới 127.0.0.1:3000
               v
          Ứng dụng backend
               |
               +---- HTTP response ----> Nginx ----> Trình duyệt
```

Sơ đồ thể hiện trường hợp Nginx trực tiếp nhận HTTPS. Nếu hệ thống có CDN hoặc load balancer phía trước, DNS có thể trỏ tới lớp trung gian ấy; quá trình TLS và các quy tắc tường lửa sẽ phụ thuộc vào nơi kết nối được kết thúc.

Cần phân biệt:

- **DNS** trả lời «địa chỉ nào?», thường bằng bản ghi `A` (IPv4), `AAAA` (IPv6) hoặc chuỗi `CNAME`. DNS không định nghĩa `location` trong Nginx.
- **TCP và tường lửa** quyết định «có đến được cổng của dịch vụ?».
- **TLS** trả lời «đầu bên kia có chứng chỉ hợp lệ và đường truyền có được mã hóa?».
- **HTTP** mang tên host, phương thức, đường dẫn, header và nội dung yêu cầu.
- **Nginx** dùng cấu hình để chọn cách phục vụ tệp tĩnh, chuyển hướng, hạn chế truy cập, ghi log, cache, hoặc chuyển tiếp đến một hay nhiều upstream.

Điểm mấu chốt: một thành phần hoạt động đúng không đảm bảo toàn bộ chuỗi hoạt động đúng. DNS phân giải chính xác vẫn có thể gặp tường lửa chặn cổng 443; TLS hợp lệ vẫn có thể trả về `502 Bad Gateway` nếu backend không sẵn sàng.

## 2. Quan hệ giữa DNS và Nginx

### DNS đưa client tới IP; Nginx xử lý yêu cầu tại IP đó

Giả sử người quản trị thiết lập:

| Thành phần | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Bản ghi DNS | `app.example.com A 203.0.113.10` | Trả về IPv4 công khai của máy đích |
| Bản ghi DNS tùy chọn | `app.example.com AAAA 2001:db8::10` | Trả về IPv6 nếu máy chủ thực sự có đường IPv6 |
| Nginx `listen` | `443 ssl` | Nhận kết nối HTTPS ở cổng TCP 443 |
| Nginx `server_name` | `app.example.com` | Chọn cấu hình virtual host theo tên miền |
| Ứng dụng | `127.0.0.1:3000` | Dịch vụ nội bộ được Nginx chuyển tiếp |

`203.0.113.10` và `2001:db8::10` là địa chỉ dành cho tài liệu minh họa; phải thay bằng địa chỉ thật khi triển khai.

DNS **không quyết định cổng 80/443**, không cấp chứng chỉ TLS, không chọn `location /api/` và không tự mở tường lửa. Cổng được xác định từ URL hoặc giao thức mặc định: HTTP thường dùng 80, HTTPS thường dùng 443.

Nhiều tên miền có thể cùng trỏ đến một IP. Khi đó, Nginx dùng `server_name` và thông tin tên miền trong yêu cầu để phục vụ các virtual host khác nhau:

```nginx
# Hai khối server minh họa cùng lắng nghe trên cổng 80.
server {
    listen 80;
    server_name app.example.com;
    location / { return 200 "App host\n"; }
}

server {
    listen 80;
    server_name docs.example.com;
    location / { return 200 "Docs host\n"; }
}
```

Với HTTP/1.1, tên host thường nằm trong header `Host`; với HTTP/2, thông tin tương ứng là pseudo-header `:authority`. Nếu không có cấu hình khớp, Nginx sẽ dùng `default_server` của cặp địa chỉ/cổng tương ứng, hoặc server mặc định được chọn theo thứ tự cấu hình.

### DNS của client và DNS của upstream là hai việc khác nhau

Client cần phân giải `app.example.com` để đến Nginx. Ngược lại, Nginx đôi khi phải phân giải **tên backend** nếu cấu hình `proxy_pass` hoặc `upstream` dùng hostname thay cho IP. Quy tắc tra cứu và thời điểm làm mới IP backend tùy dạng cấu hình Nginx; không nên mặc định rằng mỗi yêu cầu đều tra DNS lại.

TTL của bản ghi DNS ảnh hưởng thời gian bộ phân giải có thể lưu kết quả. Khi thay IP, một số client có thể tiếp tục sử dụng kết quả cũ cho tới khi cache hết hạn. Vì vậy cần kiểm tra cả DNS đang trả IP nào lẫn dịch vụ trên IP cũ/mới trong giai đoạn chuyển đổi.

## 3. Quan hệ giữa HTTP và Nginx

Nginx là một HTTP server: nó đọc request, chọn cấu hình xử lý và gửi HTTP response. Với vai trò reverse proxy, Nginx đứng giữa client và backend; client chỉ cần biết địa chỉ Nginx, không cần kết nối trực tiếp tới cổng nội bộ của ứng dụng.

Một yêu cầu HTTP có thể được hình dung như sau:

```http
GET /api/orders?id=42 HTTP/1.1
Host: app.example.com
Accept: application/json
```

Ở mức khái niệm, Nginx sẽ:

1. Chọn nhóm `server` đang lắng nghe trên địa chỉ/cổng nhận kết nối; kết hợp tên host để chọn virtual host.
2. Xét các quy tắc `location` thích hợp cho URI; thứ tự ưu tiên của prefix và regex phụ thuộc cú pháp `location`.
3. Thực thi hành động tương ứng: `return`, `root`/`try_files`, `proxy_pass`, `grpc_pass`, giới hạn truy cập, v.v.
4. Trả response trực tiếp hoặc nhận response từ upstream và gửi lại cho client.

Ví dụ, `location /static/` có thể đọc tệp từ đĩa, trong khi `location /api/` chuyển tiếp đến ứng dụng. Cấu hình reverse proxy cũng có thể khai báo nhiều máy backend trong `upstream` để chia tải. Các cơ chế này thuộc lớp xử lý HTTP của Nginx; DNS không biết request đang truy cập `/static/logo.svg` hay `/api/orders`.

Mặc định backend thường thấy địa chỉ IP của Nginx là peer kết nối; những header như `X-Forwarded-For` và `X-Forwarded-Proto` giúp truyền ngữ cảnh của request ban đầu. Backend chỉ nên tin những header do reverse proxy đáng tin cậy kiểm soát, tránh lấy giá trị do client tự giả mạo làm căn cứ xác thực hoặc phân quyền.

## 4. Quan hệ giữa TLS/HTTPS và Nginx

**HTTPS là HTTP truyền qua kết nối được bảo vệ bởi TLS.** Trong cách triển khai phổ biến, trình duyệt kết nối TCP tới cổng 443 rồi thực hiện bắt tay TLS **trước khi** gửi request HTTP. Nginx cần có chứng chỉ phù hợp với tên miền và khóa riêng tương ứng để cung cấp HTTPS.

### SNI, chứng chỉ và `Host` không phải cùng một thứ

Trong quá trình bắt tay TLS, trình duyệt thường gửi **SNI** (Server Name Indication), ví dụ `app.example.com`, để Nginx biết nên chọn cấu hình/chứng chỉ TLS nào khi nhiều website dùng chung IP/cổng. Sau khi kết nối TLS hình thành, request HTTP mới mang `Host` hoặc `:authority`, phục vụ định tuyến ở lớp HTTP.

Do thứ tự này, **đổi `Host` trong một request không thể sửa lỗi chọn chứng chỉ xảy ra ở bước TLS trước đó**. Chứng chỉ phải còn hiệu lực, có chuỗi tin cậy hợp lệ và bao phủ tên miền bằng Subject Alternative Name (SAN). Lỗi có thể đến từ DNS trỏ sai IP, SNI không khớp, chứng chỉ hết hạn hoặc thiếu intermediate certificate.

Một chứng chỉ TLS không được tạo ra chỉ bằng cách thêm `listen 443 ssl`. Trước khi bật cấu hình HTTPS, cần có chứng chỉ và khóa riêng tại đường dẫn đã khai báo; chứng chỉ thường được cấp và gia hạn bởi CA thông qua quy trình ACME hoặc hệ thống quản lý chứng chỉ của tổ chức.

### TLS kết thúc ở đâu?

```text
(A) TLS termination tại Nginx
Client === HTTPS/TLS ===> Nginx ---- HTTP ----> Backend
              mã hóa         mạng nội bộ tùy thiết kế

(B) Mã hóa tiếp tới upstream
Client === HTTPS/TLS ===> Nginx === HTTPS/TLS ===> Backend

(C) Có CDN hoặc load balancer phía trước
Client == HTTPS ==> CDN/LB == HTTP hoặc HTTPS ==> Nginx ==> Backend
```

Trong (A), kết nối **client → Nginx** được mã hóa nhưng kết nối **Nginx → backend** có thể là HTTP thuần. Đó là lựa chọn thường gặp khi backend chỉ nghe trên loopback cùng máy. Nếu đi qua mạng không đáng tin cậy hoặc có yêu cầu bảo vệ giữa các máy, cân nhắc HTTPS tới upstream và cấu hình kiểm tra chứng chỉ upstream (`proxy_ssl_verify`, CA tin cậy và SNI khi cần).

Chuyển hướng HTTP sang HTTPS bằng mã `301` hoặc `308` giúp đưa người dùng sang địa chỉ an toàn; việc chuyển hướng chỉ xảy ra **sau khi client đã kết nối được cổng 80**. Nếu tường lửa chặn 80, client HTTP sẽ không nhận được redirect. Một số cách xác thực ACME, như HTTP-01, cũng cần lưu lượng đến cổng 80 hoặc cơ chế xử lý challenge phù hợp.

HSTS chỉ nên bật sau khi HTTPS và phạm vi tên miền liên quan vận hành ổn định vì trình duyệt sẽ ghi nhớ yêu cầu dùng HTTPS trong thời gian cấu hình.

## 5. Quan hệ giữa tường lửa và Nginx

Nginx chỉ có thể xử lý kết nối đã đến được socket mà nó đang lắng nghe. Luồng TCP từ Internet có thể đi qua router/NAT, bộ cân bằng tải, firewall của nhà cung cấp đám mây, firewall hệ điều hành, rồi mới đến tiến trình Nginx.

| Luồng kết nối | Cổng/giao thức thường gặp | Chính sách điển hình |
| --- | --- | --- |
| Client → Nginx (HTTP/redirect) | TCP 80 | Cho phép nếu phục vụ HTTP, redirect hoặc ACME HTTP-01 |
| Client → Nginx (HTTPS) | TCP 443 | Cho phép nếu phục vụ HTTPS |
| Nginx → backend cùng máy | TCP 3000 trên `127.0.0.1` | Chỉ nội bộ; không mở công khai |
| Nginx → backend máy khác | Cổng backend đã thiết kế | Chỉ cho phép từ Nginx đến backend qua mạng riêng |
| Nginx/host → DNS resolver | UDP/TCP 53 khi cần | Cho phép theo chính sách DNS và cấu hình resolver |
| Client → Nginx khi bật HTTP/3 | UDP 443 | Chỉ cần nếu thực sự triển khai QUIC/HTTP/3 |

Đối với TCP 80/443, phải đồng thời đáp ứng: cấu hình `listen` phù hợp, tiến trình Nginx thực sự đang chạy, địa chỉ được định tuyến tới máy và **mọi lớp kiểm soát mạng liên quan** đều cho phép kết nối. Khi có bản ghi `AAAA`, phải kiểm tra riêng đường IPv6 và bộ lọc IPv6; website có thể hoạt động qua IPv4 nhưng thất bại qua IPv6.

Tường lửa mạng khác với cơ chế `allow`/`deny`, authentication hoặc `limit_req` của Nginx:

- Tường lửa mạng lọc gói/luồng kết nối theo địa chỉ, cổng và giao thức; một kết nối có thể bị drop hoặc reject trước khi Nginx nhận request.
- Nginx có thể **nhận được** request rồi chủ động trả `403`, `401`, `429` hoặc mã khác tùy cấu hình.
- `502` và `504` thường xuất hiện khi Nginx đã nhận request nhưng gặp vấn đề lúc giao tiếp với upstream; chúng không mặc nhiên có nghĩa tường lửa đầu vào đang chặn client.

Nếu backend chỉ phục vụ Nginx trên cùng máy, cho ứng dụng lắng nghe `127.0.0.1:3000` là cách giảm bề mặt phơi lộ hữu ích. Trong môi trường container, Kubernetes hoặc nhiều máy, địa chỉ loopback của từng namespace/máy khác nhau; cần dùng đúng địa chỉ mạng backend và áp dụng chính sách giới hạn tương ứng.

## 6. Ví dụ cấu hình tối thiểu: DNS → HTTPS → reverse proxy

Giả sử triển khai `app.example.com` với các điều kiện:

- DNS `A` đã trỏ tới IPv4 công khai thật của máy chạy Nginx; nếu có `AAAA` thì IPv6 cũng phải hoạt động.
- Firewall mạng và firewall của máy cho phép TCP 80, 443; Nginx có thể bind các cổng đó.
- Backend trả HTTP trên `127.0.0.1:3000`.
- Chứng chỉ hợp lệ đã tồn tại tại các đường dẫn cấu hình bên dưới.

Ví dụ hai khối `server` đặt bên trong ngữ cảnh `http` của cấu hình Nginx:

```nginx
# HTTP: chuyển hướng sang tên miền HTTPS cố định.
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}

# HTTPS: kết thúc TLS và chuyển tiếp tới backend.
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
    }
}
```

Ý nghĩa theo thứ tự đường đi:

1. DNS đưa client đến địa chỉ máy chạy Nginx.
2. Port 80 nhận HTTP và trả redirect tới `https://app.example.com/...`.
3. Port 443 nhận HTTPS; Nginx trình chứng chỉ phù hợp với SNI, giải mã TLS rồi đọc HTTP request.
4. Khối `server_name app.example.com` và `location /` định tuyến request.
5. `proxy_pass` chuyển request đến backend; header `X-Forwarded-Proto` giúp backend biết client đã dùng HTTPS ở phía ngoài, nếu ứng dụng được cấu hình tin reverse proxy.
6. Nginx nhận response từ backend, ghi access/error log theo tình huống và gửi response về client qua kết nối TLS.

**Giới hạn của ví dụ:** Cấu hình trên giả định Nginx trực tiếp nhận kết nối từ Internet và chỉ dùng HTTP/1.1 khi giao tiếp với backend. Nó chưa bổ sung cấu hình dành riêng cho WebSocket, gRPC, cache, cân bằng tải hoặc reverse proxy đứng sau CDN/load balancer. Các tính năng đó cần thiết kế thêm theo ứng dụng và hạ tầng.

Nếu máy chủ có IPv6 hoạt động và DNS xuất bản `AAAA`, có thể bổ sung `listen [::]:80;` và `listen [::]:443 ssl;` trong khối tương ứng, đồng thời mở đúng cổng qua firewall IPv6. Không nên xuất bản `AAAA` khi hạ tầng chưa xử lý được đường kết nối này.

**Về vị trí cấu hình:** Trên một số bản phân phối, file site nằm trong `sites-available` và được liên kết vào `sites-enabled`; trên hệ thống khác có thể dùng `conf.d`. Điều quan trọng là các khối `server` nằm trong ngữ cảnh `http` được Nginx nạp. Đường dẫn chứng chỉ minh họa theo kiểu Let’s Encrypt và phải thay nếu môi trường sử dụng nơi lưu khác.

### Từ một backend đến nhiều backend

Nginx có thể dùng `upstream` để nhóm các đích và chia tải. Khối `upstream` cũng được khai báo trong ngữ cảnh `http`:

```nginx
upstream app_backend {
    server 127.0.0.1:3000;
    server 127.0.0.1:3001;
}

# Trong location / của HTTPS server:
# proxy_pass http://app_backend;
```

Trong ví dụ này, cả hai backend phải thực sự chạy và trả phản hồi tương thích. Cân bằng tải không giải quyết được lỗi DNS public, chứng chỉ TLS ở cổng 443 hay firewall đầu vào: chúng xảy ra trước khi Nginx chọn backend.

## 7. Kiểm tra theo lớp để khoanh vùng lỗi

Nên thực hiện phép thử tại từng ranh giới, bắt đầu từ hệ thống ở phía client và tiến dần về backend. Các lệnh sau mang tính minh họa cho Linux; `nslookup` có thể thay `dig` trên hệ điều hành chưa cài `dig`.

| Lớp cần kiểm tra | Lệnh hoặc thao tác | Điều cần xác minh |
| --- | --- | --- |
| DNS public | `dig +short app.example.com A` và `dig +short app.example.com AAAA` | IP trả về đúng địa chỉ dự kiến; có IPv6 thì đường IPv6 hoạt động |
| Backend cùng máy | `curl -I http://127.0.0.1:3000/` | Ứng dụng có phản hồi, hoặc phản hồi HTTP đủ để xác nhận dịch vụ tồn tại |
| Cổng Nginx trên server | `sudo ss -lntp` | Có socket lắng nghe TCP 80/443 trên địa chỉ phù hợp |
| Cú pháp cấu hình | `sudo nginx -t` | Cấu hình và đường dẫn chứng chỉ được Nginx chấp nhận |
| HTTP và redirect | `curl -I http://app.example.com/` | Có kết nối được cổng 80 và nhận redirect đúng |
| HTTPS thực tế | `curl -Iv https://app.example.com/` | TLS hợp lệ, host đúng và nhận HTTP response |
| Bắt tay TLS/SNI | `openssl s_client -connect app.example.com:443 -servername app.example.com -verify_return_error` | Quan sát chứng chỉ, chuỗi tin cậy và lỗi handshake |
| Log Nginx | `sudo tail -n 100 /var/log/nginx/app-error.log` | Tìm thông báo tương ứng lúc phát sinh lỗi |

Để thử trực tiếp **một IP cụ thể** mà vẫn giữ đúng tên miền cho kiểm tra SNI và HTTP Host, dùng:

```bash
curl -Iv --resolve app.example.com:443:203.0.113.10 https://app.example.com/
```

Lệnh trên ép riêng request `app.example.com:443` đến IP minh họa, giúp phân biệt vấn đề DNS với vấn đề tại máy chủ. Thay `203.0.113.10` bằng IP đang kiểm tra. Không dùng `-k` trong phép thử chứng chỉ chuẩn, vì tùy chọn này bỏ qua xác thực chứng chỉ và có thể che giấu lỗi thật.

Sau khi thay đổi cấu hình, quy trình thông thường là kiểm tra trước rồi mới áp dụng:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

`reload` chỉ nên thực hiện khi `nginx -t` thành công. Việc thay firewall, DNS hoặc phát hành chứng chỉ có quy trình riêng, không thể thay thế bằng reload Nginx.

### Ma trận lỗi thường gặp

| Triệu chứng | Lớp nghi ngờ đầu tiên | Hướng xác minh |
| --- | --- | --- |
| `NXDOMAIN` hoặc không phân giải được tên miền | DNS | Bản ghi, zone, nameserver, TTL và resolver của client |
| Truy cập nhầm máy hoặc hiện website khác | DNS / virtual host | IP public, `server_name`, `default_server` và `Host` |
| TCP timeout tới 443 | Mạng / firewall / route | Security group, firewall host, IPv4/IPv6, NAT và kết nối từ mạng ngoài |
| `Connection refused` | TCP / tiến trình | Nginx đã chạy và `listen` đúng địa chỉ/cổng chưa; có thiết bị reject không |
| Trình duyệt báo chứng chỉ không hợp lệ | TLS | SNI, SAN, hạn chứng chỉ, chuỗi CA và IP đích |
| Vòng lặp redirect HTTP ↔ HTTPS | HTTP / proxy headers | Nhiều lớp proxy có nhận diện đúng giao thức gốc và `X-Forwarded-Proto` không |
| `404 Not Found` | Nginx location / backend route | `server_name`, `location`, URI và route của ứng dụng |
| `403 Forbidden` | HTTP / quyền truy cập | Quy tắc Nginx, quyền đọc tệp, chính sách của backend |
| `502 Bad Gateway` | Nginx → upstream | Backend có chạy, đúng IP/port, giao thức đúng và log có `connect() failed` không |
| `504 Gateway Timeout` | Nginx → upstream | Backend chậm, timeout, kết nối từ Nginx tới upstream bị chặn hoặc mất phản hồi |

Một số lỗi có nhiều nguyên nhân; ma trận đưa ra **điểm kiểm tra đầu tiên**, không phải kết luận chắc chắn. Ví dụ, `502` có thể do backend tắt, Nginx cấu hình nhầm HTTPS/HTTP tới upstream, hoặc lỗi TLS khi kết nối upstream; cần đọc log để phân biệt.

Nếu client không thể thiết lập kết nối tới Nginx, access log thường không có dòng tương ứng. Nếu access log có request và mã lỗi HTTP, việc truy tìm nên bắt đầu từ cấu hình Nginx và kết nối backend. Đây là dấu hiệu khoanh vùng hữu ích, dù log có thể bị thay đổi vị trí hoặc bị tắt bởi cấu hình.

## 8. Những trường hợp có thêm tầng mạng

### Nginx sau CDN hoặc load balancer

Lúc này DNS public có thể trả về địa chỉ của CDN/load balancer thay vì địa chỉ Nginx. Cần xác định rõ:

- TLS kết thúc ở CDN/load balancer, ở Nginx, hay ở cả hai chặng.
- Firewall của Nginx có cho phép traffic từ lớp trung gian, đồng thời hạn chế đường truy cập trực tiếp nếu cần.
- Địa chỉ IP client và giao thức gốc được chuyển tiếp bằng cơ chế đáng tin cậy nào (ví dụ `X-Forwarded-For`, `X-Forwarded-Proto` hoặc PROXY protocol nếu hai đầu hỗ trợ).
- Nginx có cấu hình `set_real_ip_from` đúng dải proxy tin cậy trước khi dùng IP chuyển tiếp để log, rate limit hay kiểm soát truy cập không.

Không nên tin vô điều kiện header `X-Forwarded-For` do client bất kỳ gửi tới. Nếu proxy ở ngoài hệ thống không lọc header hoặc Nginx cho phép truy cập trực tiếp, thông tin IP có thể bị giả mạo.

### WebSocket, gRPC và HTTP/3

Quan hệ nền tảng giữa DNS, đường mạng, TLS và Nginx vẫn giữ nguyên, nhưng giao thức phía trên yêu cầu cấu hình phù hợp:

- **WebSocket:** kết nối ban đầu dùng HTTP Upgrade; reverse proxy thông thường cần xử lý các header `Upgrade`/`Connection` và timeout thích hợp.
- **gRPC:** thường sử dụng HTTP/2 và cơ chế `grpc_pass`; không nên coi nó như HTTP/1.1 thông thường qua `proxy_pass`.
- **HTTP/3:** sử dụng QUIC trên **UDP**, thường là cổng 443; cần hỗ trợ HTTP/3 từ Nginx, chứng chỉ và rule firewall UDP 443, bên cạnh những cổng TCP đang dùng.

Những phần mở rộng này cho thấy mở đúng cổng vẫn chưa đủ: giao thức giữa Nginx và backend phải tương thích với cách ứng dụng trao đổi dữ liệu.

## 9. Bài tập tự kiểm tra

**Tình huống 1:** DNS của `app.example.com` trỏ đúng IP, `curl -I http://127.0.0.1:3000` trên server trả về `200`, nhưng người dùng ngoài Internet bị timeout khi truy cập HTTPS. Có nên sửa `proxy_pass` trước không?

**Gợi ý:** Chưa. Hãy kiểm tra kết nối TCP 443 từ ngoài, firewall/security group, NAT, trạng thái `listen` và nếu có, đường IPv6. Request chưa chắc đã đi đến Nginx hay backend.

**Tình huống 2:** `curl --resolve app.example.com:443:203.0.113.10 https://app.example.com/` hoạt động với chứng chỉ hợp lệ nhưng truy cập bình thường lại vào máy khác. Thành phần nào cần kiểm tra trước?

**Gợi ý:** DNS public, cache DNS, bản ghi `A`/`AAAA` và các tầng CDN/load balancer. Phép thử `--resolve` cho thấy đường tới IP cụ thể có thể hoạt động.

**Tình huống 3:** Nginx phản hồi HTTPS bình thường cho trang tĩnh, nhưng request API trả `502`. Chứng chỉ TLS có phải nguyên nhân nhiều khả năng nhất không?

**Gợi ý:** Ít khả năng vì client đã vượt qua bước TLS để nhận response HTTP từ Nginx. Kiểm tra port backend, protocol upstream, địa chỉ `proxy_pass` và `error_log`.

**Tình huống 4:** Người dùng nhận chứng chỉ của `docs.example.com` khi truy cập `app.example.com` trên cùng một IP. Cần phân biệt hai thông tin tên miền nào?

**Gợi ý:** Kiểm tra SNI khi bắt tay TLS và `Host`/`:authority` trong HTTP. Chứng chỉ được chọn trước khi Nginx đọc nội dung request HTTP.

## 10. Ghi nhớ khi triển khai

Một hệ thống Nginx public hoạt động đúng cần **DNS phân giải tới đúng điểm nhận kết nối**, **đường mạng và firewall cho phép giao thức/cổng tương ứng**, **TLS trình chứng chỉ hợp lệ** nếu là HTTPS, **Nginx chọn đúng virtual host và `location`**, và **backend trả phản hồi qua kết nối được cấu hình**. Khi xảy ra sự cố, kiểm tra lần lượt các ranh giới đó sẽ hiệu quả hơn việc thay nhiều cấu hình cùng lúc.

Bài này tập trung vào mối quan hệ giữa các lớp. Khi học tiếp virtual host, upstream, cân bằng tải, TLS, cache, WebSocket, gRPC, kiểm soát truy cập và logging, hãy luôn xác định **lớp nào đang xử lý yêu cầu** và **lớp nào có thể chặn hoặc làm biến đổi yêu cầu** trước khi nó đến ứng dụng.
