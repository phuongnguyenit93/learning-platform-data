# Kiểm tra virtual host và TLS mà không đổi DNS công khai

## 1. Mục đích và phạm vi kiểm thử

Một Nginx instance có thể phục vụ nhiều domain trên cùng địa chỉ IP. Khi cấu hình virtual host hoặc TLS mới, cần xác minh domain đi vào đúng server block, certificate được chọn theo SNI, HTTP request được định tuyến theo Host header và backend trả response mong đợi.

Trong môi trường staging, trước khi cập nhật DNS công khai, có thể ép client thử nghiệm kết nối tới IP của Nginx trong khi vẫn giữ hostname thật trong URL. Cách này cho phép kiểm tra cấu hình tại máy đích mà không thay đổi bản ghi DNS của domain.

Các tình huống thường cần kiểm tra:

- Một IP phục vụ nhiều virtual host như `app.example.test`, `api.example.test` và `admin.example.test`.
- Domain mới đã được cấu hình nhưng DNS công khai chưa trỏ tới máy chủ.
- Certificate mới cần được xác minh về hostname, SAN, thời hạn, issuer và chain.
- Load balancer hoặc reverse proxy phía trước đã thay đổi TLS termination hay forwarded headers.
- Cần kiểm tra HTTP redirect sang HTTPS, default virtual host và phản hồi với hostname không xác định.
- Cần thử IPv4/IPv6, HTTP/1.1, HTTP/2 và các phiên bản TLS được cho phép.
- Muốn xác nhận request tới đúng Nginx node trong một cụm có nhiều instance.

Nguyên tắc chính: **giữ hostname trong URL, chỉ thay địa chỉ IP mà client dùng để kết nối**. Với `curl`, option `--resolve` thực hiện việc này cho đúng lệnh gọi; nó không ghi vào DNS công khai và không sửa file hosts của hệ điều hành.

```mermaid
flowchart TD
    A["Chọn hostname cần kiểm tra"]
    B["Xác định IP Nginx / LB đích"]
    C["curl --resolve hostname:port:IP"]
    D["TLS handshake: SNI chọn certificate"]
    E["HTTP request: Host chọn virtual host"]
    F["Kiểm tra status, header, body và log"]
    G["Đối chiếu certificate, chain và ALPN"]
    A --> B --> C --> D --> E --> F --> G
```

Bài thuộc chương **Kiểm thử** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Phân biệt DNS resolution, TCP destination, TLS SNI và HTTP Host header.
- Dùng `curl --resolve` để kiểm tra domain tại IP cụ thể mà không đổi DNS công khai.
- Kiểm tra nhiều virtual host dùng chung một IP.
- Xác minh certificate, SAN, hostname, chain, thời hạn, TLS version và ALPN.
- Phân biệt TLS termination tại load balancer với TLS termination tại Nginx.
- Kiểm tra default server, HTTP-to-HTTPS redirect và IPv4/IPv6.
- Thu thập bằng chứng từ response, access log và error log để xác nhận kết quả.

## 2. Hiểu cách Nginx chọn virtual host

Nginx có thể có nhiều `server` block cùng lắng nghe một địa chỉ IP và port. Khi kết nối tới listener, Nginx xác định server block dựa trên thông tin có sẵn ở từng giai đoạn.

### HTTP: Host header chọn virtual host

Với HTTP không mã hóa, client gửi request line và header `Host`. Nginx dùng hostname này để tìm `server_name` phù hợp trong nhóm server lắng nghe cùng địa chỉ/port.

Ví dụ:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        return 200 "app virtual host\n";
    }
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        return 200 "api virtual host\n";
    }
}
```

Hai hostname có thể dùng cùng IP nhưng nhận response khác nhau. Khi kiểm tra bằng HTTP, Host header là yếu tố định tuyến virtual host.

### HTTPS: SNI và Host hoạt động ở hai thời điểm khác nhau

HTTPS bắt đầu bằng TLS handshake. Client có thể gửi hostname trong extension **Server Name Indication (SNI)** ngay trong ClientHello. Nginx dùng SNI để chọn cấu hình TLS và certificate phù hợp trước khi nhận HTTP request.

Sau khi TLS handshake hoàn tất, client mới gửi HTTP request bên trong TLS tunnel; Host header tiếp tục tham gia chọn virtual host cho HTTP.

Vì vậy:

- **SNI** giúp chọn certificate và cấu hình TLS trong handshake.
- **Host** giúp chọn server/location cho HTTP request sau handshake.
- Hai hostname nên thống nhất. Nếu SNI và Host khác nhau, Nginx có thể chọn certificate theo một hostname nhưng route request theo hostname khác; kết quả có thể khó hiểu hoặc không an toàn.
- Chỉ gửi `Host` header không đủ để kiểm tra SNI.

### Vai trò của default server

Nginx có một default server cho từng cặp địa chỉ/port listener. Nếu hostname không khớp `server_name` nào, request được xử lý bởi default server của listener đó.

`server_name _;` thường được dùng như tên không thực tế cho server block bắt request lạ, nhưng bản thân dấu gạch dưới không tạo default server. Chính tham số `default_server` trong `listen` mới đánh dấu server mặc định.

Ví dụ:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}
```

`444` là mã đặc biệt của Nginx để đóng kết nối mà không gửi response HTTP thông thường. Khi test hostname không xác định, có thể thấy curl báo kết nối bị đóng thay vì một status code chuẩn.

Với HTTPS, default server cũng cần certificate để hoàn tất TLS handshake trước khi Nginx có thể xử lý HTTP request. Ví dụ:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_certificate     /etc/nginx/tls/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default-key.pem;

    return 444;
}
```

Certificate mặc định vẫn được gửi khi client không gửi SNI phù hợp; vì thế cần dùng certificate phù hợp với policy của listener và không đặt private key có quyền truy cập rộng.

Với hostname HTTPS không xác định, curl có thể dừng ngay ở bước xác minh certificate nếu certificate default không chứa hostname đó. Đây là lỗi hostname/certificate cần ghi nhận; request HTTP có thể chưa được gửi. Hãy kiểm tra certificate default riêng bằng `openssl s_client -servername unknown.example.test`. Nếu cần xác minh server có đóng kết nối theo `return 444` sau handshake hay không, có thể dùng `curl -k` cho phép thử routing riêng, nhưng không xem kết quả đó là xác minh TLS thành công.

## 3. Dùng curl --resolve để ép IP mà vẫn giữ hostname

Cách kiểm tra phù hợp nhất cho virtual host và TLS là dùng `curl --resolve`.

Cú pháp:

```bash
curl --resolve hostname:port:IP URL
```

Ví dụ kiểm tra HTTP cho domain chưa trỏ DNS:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:80:203.0.113.10 \
  http://app.example.test/
```

Kiểm tra HTTPS:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

Trong ví dụ:

- URL vẫn là `https://app.example.test/`.
- `curl` kết nối tới `203.0.113.10:443`.
- TLS SNI là `app.example.test`.
- HTTP Host header là `app.example.test`.
- Curl kiểm tra certificate theo hostname trong URL.
- Mapping chỉ áp dụng cho lệnh curl đó, không cập nhật DNS resolver hay DNS công khai.

Trên Windows PowerShell, gọi `curl.exe` để dùng curl CLI thay vì alias `curl` của Windows PowerShell:

```powershell
curl.exe -v --noproxy "*" --resolve "app.example.test:443:10.0.1.10" "https://app.example.test/"
```

Dải `203.0.113.0/24` là địa chỉ dành cho tài liệu. Thay bằng IP thực tế của Nginx hoặc load balancer trong môi trường của bạn.

### Vì sao thêm --noproxy '*'?

Một số máy có biến môi trường `HTTP_PROXY`, `HTTPS_PROXY` hoặc cấu hình proxy trong curl. Khi đó request có thể đi qua proxy công ty thay vì kết nối trực tiếp tới IP đích. `--noproxy '*'` yêu cầu curl bỏ qua proxy cho lệnh thử nghiệm này. Chỉ dùng khi chính sách mạng cho phép kết nối trực tiếp.

Nếu môi trường bắt buộc đi qua proxy, hãy xác định rõ proxy nào đang nhận kết nối và kiểm tra DNS/SNI ở đúng hop; không giả định `--resolve` đang kiểm tra trực tiếp Nginx nếu traffic đã bị chuyển qua proxy trung gian.

### Kiểm tra nhiều domain trên cùng một IP

Chạy từng hostname với cùng IP:

```bash
curl -i --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/

curl -i --resolve api.example.test:443:203.0.113.10 \
  https://api.example.test/

curl -i --resolve admin.example.test:443:203.0.113.10 \
  https://admin.example.test/
```

So sánh status code, response body, header và certificate. Nếu ba domain dùng chung IP nhưng cần certificate khác nhau, từng lệnh sẽ gửi SNI khác nhau và cho phép xác minh Nginx chọn đúng certificate.

### Kiểm tra IPv6

Nếu Nginx có listener IPv6, dùng địa chỉ IPv6 trong dấu ngoặc vuông:

```bash
curl -v --resolve 'app.example.test:443:[2001:db8::10]' \
  https://app.example.test/
```

Dùng địa chỉ IPv6 thật của môi trường thay cho địa chỉ ví dụ. Kiểm tra riêng IPv4 và IPv6 vì hai listener có thể có cấu hình `default_server`, certificate hoặc firewall khác nhau.

## 4. Phân biệt --resolve với Host header và --connect-to

Ba cách này không thay thế cho nhau trong mọi tình huống.

| Cách kiểm tra | Địa chỉ kết nối | Host header | TLS SNI | Phù hợp |
| --- | --- | --- | --- | --- |
| `curl --resolve domain:port:IP https://domain/` | IP được chỉ định | Theo domain URL | Theo domain URL | Kiểm tra HTTPS virtual host đầy đủ |
| `curl -H 'Host: domain' http://IP/` | IP trong URL | Host tự đặt | Không có TLS | Kiểm tra HTTP virtual host |
| `curl -H 'Host: domain' https://IP/` | IP trong URL | Host tự đặt | Không dùng domain Host làm SNI | Không phù hợp để xác minh domain TLS |
| `curl --connect-to domain:443:IP:443 https://domain/` | IP đích thay thế | Theo domain URL | Theo domain URL | Thay đích kết nối trong khi giữ URL hostname |

### Dùng Host header cho HTTP

Ví dụ:

```bash
curl -i -H 'Host: app.example.test' http://203.0.113.10/
```

Cách này hữu ích để xác minh HTTP routing theo Host. Nó không kiểm tra DNS và cũng không kiểm tra TLS certificate.

### Không dùng Host header để kết luận SNI đúng

Ví dụ sau có thể gây hiểu nhầm:

```bash
curl -vk -H 'Host: app.example.test' https://203.0.113.10/
```

URL dùng IP, nên client không thực hiện kiểm tra hostname TLS theo `app.example.test`; SNI cũng không phải domain được đặt trong Host header. `-k` còn tắt kiểm tra certificate. Lệnh này có thể hữu ích để điều tra thô một listener, nhưng không chứng minh virtual host TLS hoạt động đúng cho domain.

Dùng `--resolve` với hostname trong URL để kiểm tra đúng cả SNI, Host và hostname verification.

### Khi nào dùng --connect-to?

`--connect-to` thay địa chỉ/port mà curl dùng để thiết lập kết nối, trong khi hostname trên URL vẫn giữ nguyên. Ví dụ:

```bash
curl -v --connect-to app.example.test:443:203.0.113.10:443 \
  https://app.example.test/
```

Đây là lựa chọn khác khi cần điều khiển đích kết nối mà không thay URL hostname. Với một IP tĩnh, `--resolve` thường dễ đọc và dễ hiểu hơn.

## 5. Kiểm tra HTTP virtual host và redirect

Trước khi kiểm tra TLS, xác nhận HTTP listener nhận đúng hostname và response dự kiến.

Ví dụ:

```bash
curl -sS -D - -o /dev/null \
  --resolve app.example.test:80:203.0.113.10 \
  http://app.example.test/
```

Các trường cần quan sát:

- Status code: 200, 301, 302, 403, 404 hoặc kết quả theo policy.
- `Location`: đích redirect, nếu response là 301/302/307/308.
- `Server`, `Content-Type` và header ứng dụng nếu được bật.
- Access log: `$host`, `$server_name`, `$request`, `$status` và `$request_id` nếu có.
- Error log: lỗi mở file, quyền truy cập, upstream hoặc server block.

### Kiểm tra HTTP chuyển sang HTTPS

Nếu HTTP server block chuyển hướng HTTPS:

```nginx
server {
    listen 80;
    server_name app.example.test;
    return 301 https://$host$request_uri;
}
```

Kiểm tra:

```bash
curl -sS -D - -o /dev/null \
  --resolve app.example.test:80:203.0.113.10 \
  http://app.example.test/
```

Response mong đợi có status redirect và `Location: https://app.example.test/...`. Nếu redirect sang hostname khác hoặc mất path/query, kiểm tra `$host`, `$request_uri`, canonical hostname và cấu hình proxy phía trước.

Không dùng `-L` ngay từ đầu nếu mục tiêu là kiểm tra redirect đầu tiên. Khi cần theo redirect, thêm `-L` và cung cấp `--resolve` cho mọi hostname/port mà chuỗi redirect có thể đi tới. Nếu không, request thứ hai có thể dùng DNS bình thường và rời khỏi IP đang thử.

### Kiểm tra default virtual host

Gửi hostname không nằm trong server_name:

```bash
curl -v --resolve unknown.example.test:80:203.0.113.10 \
  http://unknown.example.test/
```

Quan sát default server trả 404, 444 hoặc response được cấu hình. Với HTTPS, dùng `openssl s_client -servername unknown.example.test` để xem certificate default. Nếu certificate không bao phủ hostname thử nghiệm, curl xác minh chuẩn sẽ dừng trước HTTP request; chỉ dùng `curl -k` riêng để kiểm tra hành vi routing/đóng kết nối sau handshake và ghi rõ đây không phải kết quả xác minh certificate.

## 6. Kiểm tra HTTPS và certificate bằng curl

Lệnh cơ bản:

```bash
curl -v --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

`-v` hiển thị quá trình kết nối, TLS handshake, certificate information và request/response header. Curl mặc định xác minh certificate bằng trust store của nó và xác minh hostname URL. Nếu certificate không hợp lệ, request sẽ thất bại; đây là kết quả cần xử lý chứ không nên bỏ qua.

### Certificate do CA nội bộ cấp

Nếu staging dùng private CA, cung cấp CA certificate đáng tin cậy:

```bash
curl -v --cacert ./internal-root-ca.pem \
  --resolve app.example.test:443:10.0.1.10 \
  https://app.example.test/
```

`--cacert` thêm trust anchor cho lần kiểm tra. Không dùng leaf certificate tùy tiện làm root CA; dùng CA root/intermediate theo mô hình trust của tổ chức. Nếu chain server gửi thiếu intermediate, cần sửa cấu hình `ssl_certificate` để phục vụ full chain thích hợp.

### Vì sao không nên dùng -k hoặc --insecure?

`-k`/`--insecure` bỏ qua xác minh certificate. Nó có thể giúp xác định listener có hoàn tất handshake và trả response hay không, nhưng không xác minh được:
- Certificate có được CA tin cậy ký hay không.
- Hostname có khớp SAN hay không.
- Certificate có hết hạn hay chưa.
- Chain có đầy đủ và hợp lệ hay không.

Không dùng kết quả từ `curl -k` làm bằng chứng TLS đã được cấu hình đúng. Nếu chỉ dùng tạm để phân biệt lỗi handshake với lỗi trust, hãy chạy lại bằng lệnh xác minh chuẩn trước khi kết luận.

## 7. Kiểm tra certificate, SAN, thời hạn và chain bằng OpenSSL

`openssl s_client` cho phép kết nối tới IP cụ thể trong khi gửi SNI theo hostname.

Ví dụ dùng CA bundle của môi trường:

```bash
openssl s_client \
  -connect 10.0.1.10:443 \
  -servername app.example.test \
  -showcerts \
  -verify 5 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./internal-root-ca.pem \
  -alpn h2,http/1.1
```

Các tham số:

- `-connect`: IP và port thực tế cần kiểm tra.
- `-servername`: hostname gửi trong TLS SNI.
- `-showcerts`: hiển thị các certificate server gửi trong handshake.
- `-verify 5`: bật xác minh chain với độ sâu tối đa 5.
- `-verify_hostname`: xác minh tên host với certificate.
- `-verify_return_error`: trả lỗi khi xác minh peer thất bại.
- `-CAfile`: CA bundle được dùng làm trust anchor.
- `-alpn`: đề nghị các application protocol như HTTP/2 và HTTP/1.1.

Thay CA file bằng root CA phù hợp. Với public certificate, dùng trust store/CA bundle đáng tin cậy của hệ điều hành hoặc OpenSSL. Nếu OpenSSL không tìm thấy CA store mặc định, cần chỉ rõ đường dẫn CA bundle.

### Đọc thông tin certificate

Lưu leaf certificate vào file rồi xem subject, issuer, ngày hiệu lực và SAN:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -showcerts </dev/null 2>/dev/null \
  | openssl x509 -out leaf.pem

openssl x509 -in leaf.pem -noout \
  -subject -issuer -dates -ext subjectAltName
```

Pipeline trên lấy certificate đầu tiên (leaf) từ output handshake để đọc thông tin. Dùng lệnh `s_client -showcerts` đầy đủ ở phần trước để xem các certificate khác mà server gửi trong chain.

Kiểm tra các trường:
- `subject`: chủ thể certificate.
- `issuer`: CA đã ký certificate.
- `notBefore` và `notAfter`: khoảng thời gian certificate có hiệu lực.
- `X509v3 Subject Alternative Name`: domain/IP được certificate bảo vệ.

Hostname cần kiểm tra phải khớp SAN theo quy tắc xác minh certificate. Trình duyệt và client hiện đại dựa vào SAN; không nên chỉ nhìn Common Name rồi kết luận certificate đúng.

### Kiểm tra certificate sắp hết hạn

Ví dụ kiểm tra certificate còn hiệu lực ít nhất 30 ngày:

```bash
openssl x509 -in leaf.pem -checkend 2592000 -noout
```

Lệnh trả exit code 0 nếu certificate không hết hạn trong khoảng thời gian chỉ định; khác 0 nếu sắp hết hạn hoặc không đọc được file. Hãy kiểm tra certificate mà server thực sự gửi, không chỉ file trên disk.

### Kiểm tra chain

`-showcerts` cho biết chain server gửi. Nếu chain thiếu intermediate, client có thể báo `unable to get local issuer certificate` hoặc lỗi xác minh tương tự. Đối chiếu:
- Leaf certificate có đúng hostname không?
- Intermediate cần thiết có được server gửi không?
- Root CA có nằm trong trust store của client không?
- File `ssl_certificate` có chứa leaf và intermediate theo thứ tự phù hợp không?

Nginx thường dùng file full chain cho `ssl_certificate`; private key tương ứng đặt ở `ssl_certificate_key`. Không đưa private key vào log, ticket hoặc output chia sẻ.

## 8. Kiểm tra TLS version, cipher và ALPN

TLS handshake có thể thành công nhưng client/server không thương lượng được protocol mong muốn. Kiểm tra riêng TLS version và ALPN.

### Dùng curl

Xem version và feature của curl:

```bash
curl -V
```

Nếu build hỗ trợ HTTP/2, thử:

```bash
curl -v --http2 \
  --resolve app.example.test:443:10.0.1.10 \
  https://app.example.test/
```

Quan sát output verbose để xác định HTTP version thực tế. `--http2` yêu cầu HTTP/2 qua TLS khi build và server hỗ trợ; nó không đảm bảo mọi request đều được thương lượng HTTP/2 nếu ALPN không chọn `h2`.

### Dùng OpenSSL để thử từng TLS version

Ví dụ kiểm tra TLS 1.2:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -tls1_2 \
  -CAfile ./internal-root-ca.pem \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error
```

Kiểm tra TLS 1.3 nếu OpenSSL build hỗ trợ:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -tls1_3 \
  -CAfile ./internal-root-ca.pem \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error
```

Lệnh có thể thất bại nếu client OpenSSL quá cũ hoặc server chủ động tắt version đó. Chỉ cho phép TLS version theo baseline bảo mật của hệ thống; không bật TLS cũ để làm cho một client lỗi thời kết nối được nếu chưa đánh giá rủi ro.

### ALPN và HTTP/2

ALPN chọn application protocol trong TLS handshake. Có thể đề nghị `h2` và `http/1.1`:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -CAfile ./internal-root-ca.pem \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error
```

Tìm dòng `ALPN protocol` trong output. Nếu không có protocol được chọn, kiểm tra cấu hình HTTP/2, build Nginx, OpenSSL, client support và TLS topology. Với TLS termination tại load balancer, ALPN mà client thương lượng là ở LB; hop LB tới Nginx có thể dùng protocol khác.

## 9. Kiểm tra virtual host và certificate khi có load balancer

Trong môi trường production hoặc staging, hostname có thể đi qua nhiều hop. Phải xác định endpoint đang được thử là LB hay Nginx node.

### TLS kết thúc tại load balancer

```text
Client -- HTTPS / SNI app.example.test --> LB
LB -- HTTP + Host / forwarded headers --> Nginx
Nginx --> Application
```

Nếu LB terminate TLS:
- Certificate client nhìn thấy là certificate của LB.
- `curl --resolve app.example.test:443:LB_IP https://app.example.test/` kiểm tra certificate và virtual host ở LB.
- Để kiểm tra Nginx backend, cần truy cập listener backend bằng scheme/port thực tế, đồng thời gửi Host phù hợp.
- TLS variable tại Nginx backend có thể không có giá trị vì hop LB → Nginx dùng HTTP.
- `X-Forwarded-Proto` chỉ đáng tin khi LB ghi đè header và backend chỉ nhận traffic từ LB được xác thực.

### TLS re-encryption

```text
Client -- HTTPS --> LB -- HTTPS --> Nginx -- HTTP/HTTPS --> App
```

Có hai TLS session riêng. Kiểm tra certificate ở endpoint public và certificate ở listener Nginx backend bằng hai lần thử riêng. Client bên ngoài không nhìn thấy certificate nội bộ của hop LB → Nginx.

### TLS pass-through

```text
Client -- TLS --> L4 LB (không giải mã) --> Nginx TLS listener
```

Trong pass-through, Nginx chọn certificate theo SNI của client. Dùng `curl --resolve` trỏ hostname tới IP của LB để kiểm tra end-to-end; nếu cần kiểm tra riêng node, trỏ tới IP node nhưng vẫn giữ hostname trong URL.

### Kiểm tra từng node trong cụm

Chạy cùng một bộ test tới từng IP Nginx:

```bash
curl -sS -D - -o /dev/null \
  --resolve app.example.test:443:10.0.1.11 \
  https://app.example.test/

curl -sS -D - -o /dev/null \
  --resolve app.example.test:443:10.0.2.11 \
  https://app.example.test/
```

So sánh status, response header, certificate fingerprint, version ứng dụng và log. Nếu chỉ một node lỗi, điều tra config drift, certificate chưa đồng bộ, module khác version, firewall hoặc upstream khác nhau.

## 10. Kiểm tra local bằng file hosts khi cần dùng trình duyệt

`curl --resolve` phù hợp cho kiểm thử dòng lệnh. Nếu cần mở domain trong browser để kiểm tra cookie, redirect, JavaScript, CORS hoặc mixed content, có thể thêm mapping tạm vào file hosts của máy kiểm thử.

- Linux/macOS: `/etc/hosts`.
- Windows: `C:\Windows\System32\drivers\etc\hosts`.

Ví dụ mapping:

```text
203.0.113.10 app.example.test
203.0.113.10 api.example.test
```

Mapping này chỉ ảnh hưởng máy đã sửa file hosts; không cập nhật DNS công khai. Trước khi thêm:
- Lưu bản gốc hoặc chỉ thêm dòng có thể nhận diện.
- Xác nhận IP đích đúng.
- Không ghi đè mapping đang do VPN/MDM quản lý.
- Chỉ áp dụng trên máy kiểm thử hoặc môi trường staging được phép.

Sau khi thử:
1. Xóa đúng các dòng đã thêm.
2. Windows có thể chạy `ipconfig /flushdns`.
3. Linux dùng resolver cache của distro (ví dụ `resolvectl flush-caches` nếu systemd-resolved đang hoạt động).
4. Đóng/mở lại browser hoặc xóa DNS cache của browser nếu cần.
5. Xác minh hostname lại được phân giải theo DNS bình thường.

Không dùng file hosts trên một máy production dùng chung để thử nghiệm tùy tiện; mapping sai có thể làm các ứng dụng khác trên máy đi tới nhầm endpoint.

## 11. Lab: kiểm tra domain staging trước khi đổi DNS

Lab dùng một Nginx local hoặc staging có IP kiểm thử. Giả sử hostname `app.example.test` đã được khai báo trong `server_name` nhưng DNS công khai chưa được thay đổi.

### Bước 1 — xác nhận IP đích

Ghi nhận:
- IP của Nginx node hoặc LB.
- Port HTTP/HTTPS đang listen.
- Hostname cần test.
- CA bundle cần tin cậy nếu certificate do CA nội bộ cấp.

Không lấy IP từ một DNS cache cũ rồi cho rằng đó là IP đích hiện tại; xác nhận từ inventory/hạ tầng hoặc người quản trị endpoint.

### Bước 2 — kiểm tra cấu hình Nginx

Trên máy Nginx:

```bash
sudo nginx -t
sudo nginx -T
```

Kiểm tra đúng server block, `listen`, `server_name`, `ssl_certificate`, `ssl_certificate_key`, redirect và default server. Nếu vừa sửa cấu hình, chỉ reload sau khi test thành công:

```bash
sudo nginx -s reload
```

Hoặc dùng cơ chế reload của service manager đã được xác minh trên môi trường.

### Bước 3 — kiểm tra HTTP

Từ máy client:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:80:10.0.1.10 \
  http://app.example.test/
```

Xác minh request đến đúng node, đúng server block và response mong đợi. Nếu domain phải redirect HTTPS, xác minh `Location` trước khi follow redirect.

### Bước 4 — kiểm tra HTTPS và certificate

```bash
curl -v --cacert ./internal-root-ca.pem \
  --resolve app.example.test:443:10.0.1.10 \
  https://app.example.test/
```

Nếu dùng public CA, dùng trust store phù hợp thay cho file CA nội bộ. Xác minh hostname, thời hạn, issuer, SAN và chain.

### Bước 5 — kiểm tra SNI bằng OpenSSL

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -showcerts \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error -CAfile ./internal-root-ca.pem
```

So sánh certificate được gửi với certificate mong đợi. Nếu không có SNI đúng, Nginx có thể trả certificate của default server.

### Bước 6 — kiểm tra domain khác và hostname lạ

```bash
curl -v --resolve api.example.test:443:10.0.1.10 \
  https://api.example.test/

curl -v --resolve unknown.example.test:443:10.0.1.10 \
  https://unknown.example.test/
```

Domain đã khai báo phải nhận đúng certificate/route. Hostname lạ phải đi vào default server theo policy, ví dụ trả 404/444 hoặc đóng kết nối.

### Bước 7 — xác minh log

Trên Nginx, đối chiếu:
- `$host`: hostname từ request.
- `$server_name`: server name của server block xử lý request.
- `$server_addr` và `$server_port`: listener nhận request.
- `$status`: response status.
- `$ssl_server_name`: SNI được nhận nếu biến có trong build/context.
- `$ssl_protocol` và `$ssl_cipher`: TLS session tới Nginx.
- `$request_id`: ID liên kết log nếu cấu hình có.

Với Nginx sau LB terminate TLS, log backend có thể không có TLS session; kiểm tra log tại LB để xác nhận SNI/certificate mà client đã dùng.

### Bước 8 — xác nhận DNS công khai không bị thay đổi

`curl --resolve` không ghi bản ghi DNS. Nếu cần đối chiếu, truy vấn DNS bằng công cụ như `dig` hoặc `nslookup` trước và sau thử nghiệm, từ cùng resolver và cùng loại record. Kết quả DNS công khai phải giữ nguyên vì lab không thực hiện thay đổi DNS.

Ví dụ trên Linux/macOS:

```bash
dig +short app.example.test A
dig +short app.example.test AAAA
```

Trên Windows:

```powershell
nslookup app.example.test
```

### Bước 9 — hoàn nguyên

Nếu đã thêm file hosts hoặc cấu hình test:
- Xóa mapping hosts đã thêm.
- Khôi phục file cấu hình nếu chỉ phục vụ lab.
- Chạy `nginx -t` trước khi reload cấu hình khôi phục.
- Xác minh lại domain không còn bị ép tới IP thử nghiệm.
- Lưu output curl/OpenSSL và request ID làm bằng chứng kiểm thử.

## 12. Bảng chẩn đoán lỗi virtual host và TLS

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Domain trả nội dung của site khác | Host header không đúng, server_name sai hoặc default server nhận request | Dùng `curl --resolve` với hostname chính xác; kiểm tra `$host` và `$server_name` |
| HTTPS trả certificate của domain khác | SNI không đúng, thiếu server block TLS hoặc default server được chọn | Dùng `openssl s_client -servername`; kiểm tra `listen 443 ssl` và `server_name` |
| HTTP đúng nhưng HTTPS sai | Hai listener có server block/certificate khác nhau | Kiểm tra riêng port 80 và 443, SNI và default server |
| Curl báo certificate subject/SAN mismatch | Certificate không chứa hostname hoặc SNI trỏ sai | Kiểm tra SAN bằng `openssl x509`; dùng hostname trong URL |
| Curl báo certificate expired | Certificate server gửi đã hết hạn hoặc node chưa cập nhật | Kiểm tra `notAfter` của leaf thực tế trên từng node |
| Curl báo unable to get local issuer | Thiếu intermediate hoặc CA không nằm trong trust store | Kiểm tra `-showcerts`, full chain và CA bundle |
| TLS handshake failure | Protocol/cipher/SNI/ALPN không tương thích hoặc listener lỗi | Dùng `openssl s_client`, `curl -v` và error log |
| HTTP/2 không được thương lượng | ALPN không chọn h2, curl/OpenSSL thiếu support hoặc LB dùng protocol khác | Kiểm tra `curl -V`, `-alpn` và TLS termination hop |
| `curl --resolve` vẫn tới endpoint khác | Proxy environment, sai port/IP hoặc IPv6/IPv4 route khác | Dùng `--noproxy '*'`, `-v`, xác minh resolve entry và socket |
| Redirect đi tới domain không mong muốn | `$host`, canonical host hoặc forwarded proto sai | Kiểm tra `Location`, `Host`, `X-Forwarded-Proto` và TLS topology |
| Chỉ một Nginx node trả lỗi | Certificate/config drift hoặc node chưa reload | Test trực tiếp từng IP bằng `--resolve`; so sánh revision và log |
| Domain lạ vẫn trả ứng dụng mặc định | Default server chưa được khai báo theo listener | Kiểm tra `listen ... default_server` trên đúng IP/port |
| Domain lạ bị đóng kết nối | Default server dùng `return 444` | Xác nhận đây là policy mong muốn; dùng curl verbose để nhận diện close |
| Browser vẫn tới IP cũ sau khi sửa hosts | DNS/browser cache hoặc mapping hosts chưa đúng | Xóa cache resolver/browser và xác minh hosts file |
| Curl chạy qua proxy thay vì Nginx | Biến môi trường proxy hoặc curl config | Dùng `--noproxy '*'` hoặc kiểm tra proxy đang được áp dụng |
| Kiểm tra HTTPS bằng `-H Host` cho kết quả sai | Host header không thay SNI trong TLS handshake | Dùng domain trong URL và `--resolve` |

### Trình tự khoanh vùng

1. Xác nhận hostname, port và IP đích từ inventory.
2. Dùng `curl --resolve` để ép IP nhưng giữ hostname trong URL.
3. Kiểm tra response Host/server block bằng status, header và access log.
4. Với HTTPS, xác minh SNI và certificate bằng `openssl s_client`.
5. Kiểm tra SAN, thời hạn, issuer và chain của certificate server thực sự gửi.
6. Kiểm tra TLS version, cipher và ALPN nếu handshake hoặc HTTP/2 lỗi.
7. Lặp lại test với từng Nginx node và public LB endpoint để tìm config drift.
8. Đối chiếu TLS termination, forwarded headers, proxy environment và route mạng.
9. Hoàn nguyên file hosts/config test và lưu bằng chứng.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Làm thế nào kiểm tra `app.example.test` trên IP `10.0.1.10` mà không đổi DNS?

*Gợi ý:* Dùng `curl --resolve app.example.test:443:10.0.1.10 https://app.example.test/`.

**Bài 2.** Vì sao giữ hostname trong URL khi dùng `--resolve`?

*Gợi ý:* Để curl dùng hostname đó cho SNI, Host header và xác minh certificate, trong khi địa chỉ kết nối được ép sang IP chỉ định.

**Bài 3.** Host header và SNI khác nhau thế nào?

*Gợi ý:* SNI được gửi trong TLS handshake để chọn certificate; Host được gửi sau handshake trong HTTP request để chọn virtual host.

**Bài 4.** `curl -H 'Host: app.example.test' https://10.0.1.10/` có kiểm tra đúng certificate của domain không?

*Gợi ý:* Không. Host header không thay hostname của URL và không điều khiển SNI; dùng `--resolve`.

**Bài 5.** `server_name _;` có tự động tạo default server không?

*Gợi ý:* Không. Phải khai báo `default_server` trên đúng listen address/port; dấu gạch dưới chỉ là tên quy ước.

**Bài 6.** Khi TLS kết thúc ở load balancer, certificate client nhìn thấy thuộc về đâu?

*Gợi ý:* Certificate của LB. Muốn kiểm tra certificate Nginx backend phải kiểm tra riêng hop LB tới Nginx nếu hop đó dùng TLS.

**Bài 7.** Vì sao `curl -k` không phải kiểm thử TLS hoàn chỉnh?

*Gợi ý:* Nó bỏ qua xác minh trust chain và hostname, nên có thể che lỗi certificate.

**Bài 8.** Certificate SAN đúng nhưng curl vẫn báo issuer error. Cần kiểm tra gì?

*Gợi ý:* Intermediate chain server gửi và CA root trong trust store của client.

**Bài 9.** Làm sao kiểm tra certificate còn hạn ít nhất 30 ngày?

*Gợi ý:* Dùng `openssl x509 -checkend 2592000 -noout -in leaf.pem`.

**Bài 10.** ALPN dùng để làm gì?

*Gợi ý:* Thương lượng application protocol như h2 hoặc http/1.1 trong TLS handshake.

**Bài 11.** Vì sao test từng Nginx IP quan trọng trong cụm nhiều node?

*Gợi ý:* Phát hiện node chưa nhận certificate/cấu hình mới hoặc có version/module khác với các node còn lại.

**Bài 12.** `curl --resolve` có làm thay đổi DNS công khai không?

*Gợi ý:* Không. Nó chỉ cung cấp mapping hostname/IP cho lệnh curl đang chạy.

## 14. Checklist kiểm thử và kết luận

- [ ] Xác định hostname, IP, port và endpoint cần kiểm tra.
- [ ] Giữ hostname trong URL và dùng `curl --resolve` để ép IP đích.
- [ ] Dùng `--noproxy '*'` khi cần bảo đảm curl kết nối trực tiếp, không qua proxy môi trường.
- [ ] Phân biệt SNI ở TLS handshake với Host header trong HTTP.
- [ ] Kiểm tra HTTP và HTTPS riêng, gồm redirect và default server.
- [ ] Kiểm tra từng domain dùng chung IP và hostname không xác định.
- [ ] Xác minh certificate hostname/SAN, issuer, thời hạn và chain.
- [ ] Dùng CA bundle tin cậy với `--cacert` hoặc `-CAfile`; không lấy `-k` làm kết quả xác nhận.
- [ ] Kiểm tra TLS version, cipher và ALPN khi có yêu cầu tương thích.
- [ ] Kiểm tra riêng IPv4 và IPv6.
- [ ] Nếu có LB, xác định TLS termination, re-encryption hoặc pass-through trước khi kết luận.
- [ ] Test từng Nginx node và public endpoint để phát hiện config/certificate drift.
- [ ] Đối chiếu `$host`, `$server_name`, SNI, status và request ID trong log.
- [ ] Nếu dùng file hosts, lưu và hoàn nguyên mapping sau kiểm thử.
- [ ] Xác nhận DNS công khai không thay đổi và lưu bằng chứng curl/OpenSSL.

**Kết luận:** Có thể kiểm tra virtual host và TLS trước khi đổi DNS công khai bằng cách giữ hostname trong URL và ép client kết nối tới IP thử nghiệm với `curl --resolve`. Cách này giữ đúng SNI, Host header và hostname verification. Khi kiểm tra HTTPS, cần xác minh certificate/SAN/chain bằng trust store đáng tin cậy; Host header đơn lẻ hoặc `-k` không chứng minh cấu hình TLS đúng. Nếu có load balancer, phải kiểm tra riêng từng hop và từng Nginx node để biết certificate, route và cấu hình nào đang được client thực sự sử dụng.

### Tài liệu tham khảo chính thức

- [NGINX — Server names](https://nginx.org/en/docs/http/server_names.html): cách Nginx chọn server block và server_name.
- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS, SNI và certificate.
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): listen, default_server và Host routing.
- [curl — Name resolve tricks](https://curl.se/docs/manpage.html#--resolve): ép hostname/port tới địa chỉ IP cụ thể.
- [curl — connect-to](https://curl.se/docs/manpage.html#--connect-to): thay địa chỉ kết nối mà giữ URL hostname.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): kiểm tra TLS handshake, SNI, certificate và ALPN.
- [OpenSSL — x509](https://docs.openssl.org/3.0/man1/openssl-x509/): đọc subject, issuer, SAN, thời hạn và kiểm tra expiry.
