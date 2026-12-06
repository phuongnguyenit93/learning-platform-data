# Kiểm tra HTTPS bằng curl và openssl s_client

Một website mở được trong trình duyệt chưa chắc có cấu hình TLS/HTTPS đúng. Trình duyệt có thể sử dụng chứng chỉ và chính sách HSTS đã lưu; CDN có thể kết thúc TLS thay Nginx; một virtual host khác có thể được chọn theo **SNI**; hoặc kết nối HTTPS từ Nginx đến backend có thể **không xác minh chứng chỉ**. Khi backend trả 502, người vận hành cần biết lỗi nằm ở DNS, TCP, TLS handshake, xác minh certificate, HTTP routing hay chính ứng dụng.

Bài học này thuộc chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**, nơi Nginx được sử dụng làm web server và reverse proxy với virtual host, location, upstream, TLS termination, cache, WebSocket và gRPC. Hai công cụ chính là **`curl`** (kiểm tra HTTP/HTTPS từ góc nhìn client) và **`openssl s_client`** (quan sát chi tiết phiên TLS và chứng chỉ). Chúng bổ sung cho nhau, không thay thế nhau.

Sau bài học, bạn có thể:

- Dùng `curl -v` để phân biệt DNS, kết nối TCP, xác minh chứng chỉ, HTTP status, redirect và nội dung ứng dụng.
- Dùng `openssl s_client` với SNI và kiểm tra hostname để xem phiên TLS, chuỗi chứng chỉ, ALPN và lỗi xác minh.
- Kiểm tra ngày hết hạn, SAN, intermediate CA, TLS 1.2/1.3 và HTTP/2 theo cách có thể tái lập.
- Dùng `--resolve` và `--connect-to` để kiểm tra một IP origin cụ thể mà vẫn giữ hostname/SNI của URL.
- Chẩn đoán sự cố HTTPS client → Nginx **riêng** với HTTPS Nginx → upstream.
- Xây dựng bộ kiểm thử trước và sau thay chứng chỉ, đổi DNS, thay cấu hình TLS hoặc triển khai backend.

## 1. Trước khi chạy lệnh: biết mình đang kiểm tra đoạn kết nối nào

### 1.1. HTTPS gồm nhiều lớp khác nhau

~~~mermaid
flowchart LR
    C["Client / curl"] -->|"DNS + TCP hoặc QUIC"| E["Edge: CDN / LB / Nginx"]
    E -->|"TLS handshake"| H["Chứng chỉ, SNI, TLS, ALPN"]
    H -->|"HTTP request"| N["Nginx server + location"]
    N -->|"HTTP hoặc HTTPS"| U["Upstream backend"]
    U -->|"HTTP response"| N
    N -->|"TLS application data"| C
~~~

Trong hệ thống không có CDN, Nginx có thể trực tiếp phục vụ HTTPS. Nếu có CDN/load balancer phía trước, lệnh chạy từ Internet **thường kiểm tra TLS của CDN/LB**, không nhất thiết là TLS của Nginx origin. Tương tự, việc HTTPS client → Nginx thành công **không chứng minh** HTTPS Nginx → backend đang xác minh chứng chỉ đúng.

Một lần truy cập có thể gồm:

1. **DNS:** phân giải hostname thành một hay nhiều IP.
2. **Kết nối:** TCP đến port 443 đối với HTTPS qua HTTP/1.1/HTTP/2, hoặc QUIC/UDP đối với HTTP/3.
3. **TLS handshake:** thương lượng phiên bản, thuật toán, xác thực certificate và có thể chọn ALPN.
4. **HTTP:** chọn virtual host/route, xử lý request, proxy hoặc trả file, sinh HTTP status/body.
5. **Đóng/tái sử dụng kết nối:** keepalive, session resumption, timeout và logging.

Nếu `curl` trả 200, cả đường đi liên quan đã đủ để trả kết quả, nhưng chưa xác nhận mọi nhánh khác, mọi loại client, mọi địa chỉ IP hoặc chứng chỉ origin. Nếu handshake thất bại, Nginx thường chưa có cơ hội tạo một HTTP response bình thường.

### 1.2. Những tên dễ bị nhầm

| Thành phần | Ví dụ | Dùng để làm gì? |
|---|---|---|
| Hostname trong URL | `app.example.test` | Đích mà client dự định truy cập; dùng làm tham chiếu xác minh chứng chỉ |
| Địa chỉ IP kết nối | `192.0.2.45` | Máy/edge thực sự nhận kết nối; có thể thay khi DNS hoặc routing đổi |
| TLS SNI | `app.example.test` | Client thông báo tên mong muốn trong TLS handshake để server chọn chứng chỉ/cấu hình |
| HTTP `Host` hoặc HTTP/2 `:authority` | `app.example.test` | Giúp Nginx/ứng dụng chọn virtual host, route hoặc tenant ở tầng HTTP |
| Certificate SAN | `DNS:app.example.test` | Tên mà chứng chỉ được cấp cho; phải khớp hostname được xác minh |
| ALPN | `h2` hoặc `http/1.1` | Giao thức ứng dụng được hai bên thương lượng trong TLS |
| Upstream SNI | `api.internal.example.test` | Tên TLS Nginx gửi khi kết nối backend HTTPS |

**SNI khác HTTP Host.** SNI có mặt trong giai đoạn TLS, trước khi Nginx đọc header HTTP. Một request có thể có Host đúng nhưng SNI sai, dẫn đến chứng chỉ sai hoặc lựa chọn virtual host không như mong đợi. Chứng chỉ mặc định theo `listen ... default_server` cũng không phải chứng chỉ cho mọi hostname.

### 1.3. Quy ước môi trường bài lab

Các hostname `app.example.test` và `api.internal.example.test` là ví dụ, không mặc định có DNS/chứng chỉ đang chạy. IP `192.0.2.45` thuộc dải địa chỉ tài liệu, không phải server công khai thực tế. Khi thực hành, dùng hostname, IP, cổng và CA của **môi trường đã được phép kiểm tra**. Không đưa khóa riêng, token, cookie hoặc chứng chỉ client chứa bí mật vào ảnh chụp/log công khai.

## 2. Kiểm tra HTTPS đầu tiên bằng curl

### 2.1. Yêu cầu GET có thông tin kết nối

Lệnh đầu tiên nên giữ **xác minh TLS mặc định của curl**:

~~~bash
curl -v --max-time 15 \
  https://app.example.test/health
~~~

`-v` in thông tin kỹ thuật ra stderr và response body ra stdout. Tùy hệ điều hành, bản curl và backend TLS, bạn có thể thấy các dấu hiệu:

~~~text
* Host app.example.test:443 was resolved.
*   Trying 192.0.2.45:443...
* Connected to app.example.test (192.0.2.45) port 443
* ALPN: server accepted h2
* SSL connection using TLSv1.3 / ...
* SSL certificate verify ok.
> GET /health HTTP/2
> Host: app.example.test
< HTTP/2 200
< content-type: application/json

{"ok":true}
~~~

Đây là **đầu ra minh họa**, không phải mẫu bắt buộc của mọi phiên bản curl. Những dấu hiệu cần đọc theo thứ tự:

1. **Tên phân giải tới IP nào?** Có nhiều IP IPv4/IPv6 không?
2. **Kết nối TCP/QUIC đến đúng endpoint không?** Có timeout hoặc connection refused không?
3. **TLS có thương lượng thành công không?** Phiên bản, certificate validation, ALPN có đúng không?
4. **HTTP status là gì?** 200, 301, 401, 502...; có header `Location` không?
5. **Body có đúng hợp đồng ứng dụng không?** Một 200 chứa trang lỗi HTML không nhất thiết nghĩa API khỏe.

`--max-time 15` đặt giới hạn tổng thời gian theo góc nhìn client; nó không nói Nginx/backend phải xử lý trong 15 giây và cũng không xác định riêng timeout TLS.

### 2.2. Chỉ xem response headers

~~~bash
curl -i https://app.example.test/health

curl --silent --show-error -D - -o /dev/null \
  https://app.example.test/health
~~~

- `-i` in HTTP response header và body.
- `-D -` gửi header ra stdout; `-o /dev/null` bỏ body để đầu ra gọn hơn.
- `-I`/`--head` gửi **HEAD**, không phải GET. Một số backend xử lý HEAD khác GET hoặc không hỗ trợ; không nên dùng `curl -I` làm phép thử duy nhất chứng minh một endpoint GET hoạt động.

Ví dụ:

~~~bash
curl -I https://app.example.test/
~~~

Lệnh trên phù hợp khi chỉ cần header của một route hỗ trợ HEAD, nhưng có thể tạo 405 hoặc nội dung khác so với GET trên API.

### 2.3. Lấy số liệu và mã thoát phục vụ tự động hóa

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} ip=%{remote_ip} verify=%{ssl_verify_result} tls_time=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} version=%{http_version}\n' \
  https://app.example.test/health
~~~

Giải thích:

| Biến write-out | Ý nghĩa |
|---|---|
| `%{http_code}` | HTTP status cuối của request, nếu có |
| `%{remote_ip}` | IP peer mà curl kết nối ở lần giao tiếp tương ứng |
| `%{ssl_verify_result}` | Kết quả xác minh TLS certificate từ góc nhìn curl; giá trị 0 thường là xác minh thành công |
| `%{time_appconnect}` | Thời gian đến khi kết nối tầng ứng dụng/TLS hoặc tương tự hoàn tất theo cách curl đo |
| `%{time_starttransfer}` | Thời gian đến byte đầu response; không riêng thời gian backend |
| `%{time_total}` | Tổng thời gian từ góc nhìn curl |
| `%{http_version}` | Phiên bản HTTP curl thực sự sử dụng |

`%{http_code}` không đủ để kết luận kết nối an toàn: có thể response HTTP đến qua một kết nối sử dụng `-k` đã bỏ kiểm tra chứng chỉ. Với giám sát, nên kiểm tra **mã thoát tiến trình**, status, đích URL và điều kiện TLS phù hợp.

Mặc định, curl có thể trả exit code 0 dù HTTP status là 404/503, vì phản hồi HTTP hợp lệ đã đến. Muốn coi một số HTTP 4xx/5xx là lỗi ở shell/script:

~~~bash
curl --fail-with-body --silent --show-error \
  https://app.example.test/health
~~~

`--fail-with-body` có ở các phiên bản curl mới; kiểm tra `curl --version`. Tùy trường hợp, `--fail` là tùy chọn tương tự nhưng không giữ body lỗi, và có các ngoại lệ xử lý 401/407. Không nhầm exit code curl với HTTP status.

### 2.4. Mã lỗi curl thường gặp

| Dấu hiệu | Gợi ý giai đoạn | Kiểm tra tiếp |
|---|---|---|
| `curl: (6) Could not resolve host` | DNS tên client đang dùng | Resolver, mạng, hostname, split-horizon |
| `curl: (7) Failed to connect` | Kết nối endpoint không thành công | IP/port, firewall, listener, proxy |
| `curl: (28) Operation timed out` | Hết thời gian chờ ở một giai đoạn | Xem `-v`, `--connect-timeout`, backend và LB |
| `curl: (35) SSL connect error` | Không hoàn tất TLS handshake | Protocol/cipher/SNI/TLS alert, error log |
| `curl: (60) SSL certificate problem` | Xác minh chứng chỉ thất bại | CA chain, SAN/hostname, hết hạn, trust store |
| HTTP `421` | Server cho rằng request bị gửi sai origin/connection context | SNI/Host/HTTP/2 authority và virtual host |
| HTTP `502/504` sau TLS thành công | Gateway/upstream lỗi hoặc timeout | Nginx error log, upstream TLS, backend |
| HTTP `301/308` | HTTP redirect | Đọc `Location` và kiểm tra URL đích |

Mã lỗi và câu chữ có thể khác theo bản curl, TLS backend (OpenSSL, Schannel, Secure Transport...) và nền tảng. Dùng `curl --version` để biết thư viện TLS/giao thức được hỗ trợ, không suy rằng mọi máy có cùng flags.

## 3. Kiểm tra redirect HTTP → HTTPS

### 3.1. Không dùng chế độ tự đi theo ngay từ đầu

~~~bash
curl -i http://app.example.test/docs?lang=vi
~~~

Mong đợi ở một website có chính sách HTTPS canonical:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/docs?lang=vi
~~~

Sau đó kiểm tra đích thực sự:

~~~bash
curl -i https://app.example.test/docs?lang=vi
~~~

Khi cần theo cả chuỗi:

~~~bash
curl -L -v --max-redirs 5 \
  http://app.example.test/docs?lang=vi
~~~

`-L` làm curl đi theo `Location`; `--max-redirs` giới hạn số lần để tránh vòng lặp. Redirect 301/302 có lịch sử thay đổi POST thành GET trên nhiều client; 307/308 yêu cầu bảo toàn method/body theo ngữ nghĩa HTTP nếu client tự động đi theo, nhưng một số client không tự theo hoặc không thể gửi lại body.

### 3.2. Nhận biết vòng lặp redirect

~~~text
http://app.example.test/x
    -> https://app.example.test/x
    -> https://app.example.test/x
    -> ... lặp
~~~

Các nguyên nhân:

- Cả HTTP và HTTPS virtual host cùng chứa quy tắc redirect tới HTTPS dù request đã HTTPS.
- Nginx ở sau TLS terminator chỉ thấy origin HTTP, nên mỗi request đều bị chuyển về URL public HTTPS rồi quay lại origin HTTP.
- Nginx canonicalize `www` → non-`www`, backend lại canonicalize ngược.
- Backend trả slash `/docs/`, Nginx lại bỏ slash.
- CDN/browser cache redirect vĩnh viễn từ cấu hình cũ.

Nếu dùng CDN hoặc LB, cần xem **header/response của từng tầng**; HTTPS ở trình duyệt không chứng minh Nginx origin nhận HTTPS. Đừng sửa bằng cách tắt TLS verification hay tăng `--max-redirs`.

### 3.3. HSTS làm hành vi trình duyệt khác curl

`Strict-Transport-Security` (HSTS) cho phép browser nhớ chính sách kết nối HTTPS của một hostname. Một trình duyệt có HSTS từ trước có thể tự nâng HTTP thành HTTPS **mà không tạo request HTTP thường** đến origin. Curl thông thường không nhất thiết dùng cùng trạng thái HSTS của browser; curl có tùy chọn HSTS riêng trong một số build.

Vì vậy, khi browser “không gửi HTTP” nhưng `curl http://...` vẫn thấy 308, đây có thể là hành vi bình thường. Đừng suy rằng Nginx đang redirect hai lần chỉ từ thanh địa chỉ; hãy dùng DevTools/network log và `curl -v` kiểm tra rõ.

Không bật `includeSubDomains` hoặc `preload` trong HSTS nếu chưa có quy hoạch TLS cho toàn bộ tên liên quan; cấu hình HSTS sai có thể khiến browser không thể quay về HTTP để khắc phục trong thời gian max-age.

## 4. Kiểm tra SNI và một IP có nhiều virtual host

### 4.1. Vì sao `curl https://IP` thường không kiểm thử đúng virtual host?

Ví dụ Nginx có:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate     /etc/nginx/tls/api.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api.key;
}
~~~

Nếu truy cập:

~~~bash
curl -v https://192.0.2.45/
~~~

curl đang xác minh chứng chỉ theo **địa chỉ IP trong URL** (nếu công cụ vẫn bật xác minh) và có thể không gửi SNI hostname `app.example.test`. Nginx có thể chọn chứng chỉ default của listener hoặc TLS handshake không tương thích. Điều này không nhất thiết nghĩa virtual host `app.example.test` lỗi.

### 4.2. `--resolve` kiểm thử một IP nhưng giữ Host và SNI

~~~bash
curl -v \
  --resolve app.example.test:443:192.0.2.45 \
  https://app.example.test/health
~~~

`--resolve` cung cấp một entry DNS tạm cho **curl** ở host+port đã chỉ định:

- Kết nối mạng đi đến `192.0.2.45:443`.
- URL vẫn là `https://app.example.test/health`.
- TLS SNI và xác minh hostname dựa trên `app.example.test`.
- HTTP Host/authority cũng dựa trên hostname của URL.

Đây là cách rất hữu ích để kiểm tra **Nginx origin** trước khi đổi DNS public, hoặc so sánh hai máy sau load balancer. IP trong ví dụ là IP tài liệu; với lab thật, thay bằng IP đang kiểm soát.

~~~bash
curl -v \
  --resolve app.example.test:443:192.0.2.46 \
  https://app.example.test/health
~~~

Nếu một IP trả đúng certificate còn IP kia trả sai certificate, vấn đề có thể là triển khai chứng chỉ/cấu hình không đồng bộ giữa các node, không phải DNS “sai”.

### 4.3. `--connect-to` là một lựa chọn khác

~~~bash
curl -v \
  --connect-to app.example.test:443:192.0.2.45:443 \
  https://app.example.test/health
~~~

`--connect-to` yêu cầu curl kết nối đến endpoint khác, trong khi URL và logic Host/SNI vẫn theo hostname gốc trong trường hợp thông thường. Nó thích hợp khi muốn thay **đích kết nối** mà không sửa URL.

Khác với `--resolve` (ghi đè ánh xạ DNS cục bộ theo host+port), `--connect-to` ánh xạ endpoint cần kết nối. Với HTTP proxy cấu hình sẵn, proxy tunnel hoặc HTTP/3, phải kiểm tra semantics và đầu ra `-v` của phiên bản curl để biết đường đi thực tế.

### 4.4. Chỉ đặt header Host không đủ

Cấu hình dễ gây nhầm:

~~~bash
curl -v -H 'Host: app.example.test' \
  https://192.0.2.45/health
~~~

Header `Host` thuộc HTTP, xuất hiện **sau TLS handshake**. Nó không buộc curl kiểm tra certificate theo `app.example.test` và không bảo đảm gửi SNI đúng. Có thể gặp lỗi certificate trước khi server đọc Host.

Muốn kiểm tra một virtual host HTTPS theo hostname, ưu tiên `--resolve` với URL có hostname đúng. Nếu cần kiểm tra tình huống SNI và HTTP Host cố tình khác nhau, chỉ làm trong lab để quan sát chính sách default server và status như 421.

## 5. Bước đầu với openssl s_client

`openssl s_client` là công cụ kiểm tra TLS ở mức thấp. Nó cho thấy version, certificate, verification, SNI, ALPN và các thông báo handshake mà một HTTP client thường che bớt.

### 5.1. Kiểm tra TLS với SNI tường minh

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts \
  </dev/null
~~~

Các tham số:

- `-connect host:port`: endpoint mạng.
- `-servername name`: SNI để server chọn chứng chỉ/virtual host.
- `-showcerts`: in những certificate mà peer gửi trong handshake, hữu ích để quan sát chain.
- `</dev/null`: không để phiên chờ nhập từ bàn phím sau khi kết nối (trên shell POSIX).

Khi dùng PowerShell, cách redirect stdin khác shell POSIX; trong Windows PowerShell có thể dùng một tiến trình cung cấp input phù hợp (ví dụ chuỗi rỗng qua pipeline) hoặc thực hiện kiểm tra tương tác rồi kết thúc. Tài liệu này minh họa cú pháp bash/POSIX để thuận tiện diễn giải.

Đầu ra có thể có:

~~~text
CONNECTED(00000003)
depth=2 ... CN = Example Root CA
verify return:1
depth=1 ... CN = Example Intermediate CA
verify return:1
depth=0 ... CN = app.example.test
verify return:1
...
Certificate chain
 0 s:CN = app.example.test
   i:CN = Example Intermediate CA
 1 s:CN = Example Intermediate CA
   i:CN = Example Root CA
...
Verification: OK
Verify return code: 0 (ok)
~~~

Đây chỉ là ví dụ format. Một số bản OpenSSL 3 in ngắn hơn nếu dùng `-brief`; độ chi tiết phụ thuộc build và phiên bản.

### 5.2. SNI không phải kiểm tra hostname

**`-servername app.example.test` chỉ gửi SNI.** Nó không tự chứng minh certificate được xác minh theo đúng hostname ứng dụng. Để biến lệnh thành phép thử certificate có ý nghĩa, dùng:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief \
  </dev/null
~~~

- `-verify_hostname` đặt tên cần đối chiếu với SAN/các quy tắc xác minh hostname.
- `-verify_return_error` yêu cầu kết thúc khi gặp lỗi xác minh, tránh tình huống s_client vẫn tiếp tục bắt tay để chẩn đoán dù certificate có vấn đề.
- `-brief` rút gọn báo cáo ở các phiên bản hỗ trợ.

Nếu dùng CA nội bộ:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile /etc/ssl/certs/internal-root-ca.pem \
  -brief \
  </dev/null
~~~

**Không tắt verify chỉ vì test thất bại.** Cần kiểm tra server có gửi đủ intermediate và client có tin đúng CA hay không. Với certificate tự ký trong lab, `-CAfile` phải chỉ đến certificate CA/root đã được phê duyệt, không phải một file bất kỳ tải từ máy chủ lỗi.

### 5.3. Kiểm tra một IP cụ thể với đúng SNI

~~~bash
openssl s_client \
  -connect 192.0.2.45:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -brief \
  </dev/null
~~~

Khác với `curl --resolve`, ở đây tách rõ **địa chỉ kết nối** `192.0.2.45` và **hostname SNI/xác minh** `app.example.test`. Rất hữu ích để so sánh chứng chỉ trên các node hoặc quan sát default server.

Nếu bỏ `-servername`, một số server có thể trả certificate mặc định khác; đừng kết luận chain của virtual host cần thử đã sai khi thực tế bạn chưa gửi đúng SNI.

## 6. Kiểm tra certificate chain, SAN và thời hạn

### 6.1. Kiểm tra certificate đầu tiên mà server gửi

Có thể kết hợp s_client với công cụ `openssl x509`:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -showcerts </dev/null 2>/dev/null |
openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Kết quả minh họa:

~~~text
subject=CN = app.example.test
issuer=CN = Example Intermediate CA
notBefore=Nov 01 00:00:00 2026 GMT
notAfter=Feb 01 23:59:59 2027 GMT
X509v3 Subject Alternative Name:
    DNS:app.example.test, DNS:www.app.example.test
~~~

Các trường quan trọng:

| Trường | Câu hỏi |
|---|---|
| `subject` | Certificate mô tả chủ thể nào? Không thay thế SAN hostname |
| `issuer` | Ai ký certificate này? Có thuộc đường chain tin cậy không? |
| `notBefore` | Certificate đã đến thời điểm hiệu lực chưa? |
| `notAfter` | Certificate hết hạn khi nào? |
| `subjectAltName` (SAN) | Hostname cần truy cập có nằm trong các tên hợp lệ của certificate không? |

Một certificate `CN=app.example.test` chưa bảo đảm client hiện đại sẽ chấp nhận nếu SAN thiếu/sai. Khi kiểm tra hostname, cần dựa trên cơ chế xác minh phù hợp (như `curl` mặc định và `s_client -verify_hostname`), không chỉ nhìn một dòng CN.

### 6.2. Kiểm tra thời hạn còn lại

Để kiểm tra certificate có hết hạn trong 7 ngày tới không:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  </dev/null 2>/dev/null |
openssl x509 -noout -checkend 604800
~~~

`604800` là số giây trong 7 ngày. `openssl x509 -checkend` có thể trả exit code khác 0 nếu certificate hết hạn hoặc sẽ hết hạn trong khoảng đó. Kiểm tra mã thoát trong automation, không chỉ chuỗi văn bản.

Lệnh kiểm tra hạn chỉ xem certificate được trích ra; nó **không thay thế xác minh trust chain và hostname**. Trong hệ thống nhiều node, cần kiểm tra từng IP/listener phù hợp, vì có thể có máy chưa được thay certificate mới.

### 6.3. Intermediate CA bị thiếu

Một deployment thường dùng file `fullchain.pem` chứa leaf certificate và các intermediate cần thiết, **không cần tự thêm root CA vào mọi server response**. Nếu chỉ cung cấp leaf mà thiếu intermediate:

- Một số client có thể vẫn hoạt động nhờ certificate đã cache hoặc cơ chế lấy intermediate riêng.
- Một số client `curl` hoặc OpenSSL lại thất bại với lỗi thiếu issuer/trust chain.
- `-showcerts` giúp quan sát server **thực sự gửi những certificate nào**, nhưng việc gửi nhiều certificate không tự chứng minh chain hợp lệ.

Để kết luận chain đúng, phải xác minh đường tin cậy với CA store/`-CAfile` và hostname, không chỉ đếm số entry trong `Certificate chain`.

### 6.4. Wildcard và SAN

Một certificate `*.example.test` thường khớp một nhãn con như `app.example.test`, nhưng không tự bao phủ `example.test` hoặc tên nhiều nhãn như `api.dev.example.test` theo quy tắc hostname thông thường. Nếu đổi virtual host từ `app.example.test` thành `api.dev.example.test`, cần kiểm tra SAN thay vì suy rằng wildcard cũ đủ rộng.

IP literal cũng yêu cầu SAN kiểu địa chỉ IP phù hợp khi client xác minh theo IP; SAN `DNS:app.example.test` không đồng nghĩa chứng chỉ hợp lệ cho URL `https://192.0.2.45/`.

## 7. TLS version, cipher suites và ALPN

### 7.1. Kiểm tra TLS 1.2 và TLS 1.3

Với OpenSSL hỗ trợ hai phiên bản:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 -brief </dev/null

openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 -brief </dev/null
~~~

Kết quả thành công cho thấy server và client thử nghiệm **có thể thương lượng** phiên bản đó. Kết quả thất bại có thể do server không cho phép protocol, bản OpenSSL không hỗ trợ, cipher/key exchange không tương thích hoặc thiết bị giữa đường; cần đọc TLS alert/error cụ thể.

Kiểm tra với curl khi cần giới hạn phiên bản:

~~~bash
curl -v --tlsv1.2 --tls-max 1.2 \
  https://app.example.test/health

curl -v --tlsv1.3 --tls-max 1.3 \
  https://app.example.test/health
~~~

Ở curl, các tùy chọn `--tlsv1.2`/`--tlsv1.3` thường biểu thị **mức tối thiểu**, nên thêm `--tls-max` nếu muốn ép đúng phiên bản. Khả năng hoạt động phụ thuộc thư viện TLS build của curl.

Không bật lại TLS 1.0/1.1 chỉ để một client cũ truy cập, nếu chưa có đánh giá an ninh/chính sách rõ ràng. Thực hành thông thường ưu tiên TLS 1.2 và TLS 1.3 với cấu hình phù hợp.

### 7.2. Cipher của TLS 1.2 khác TLS 1.3

Khi điều tra cipher suite, OpenSSL có các tùy chọn khác nhau:

~~~bash
# Ví dụ thử một cipher phù hợp TLS 1.2, nếu build hỗ trợ:
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_2 \
  -cipher ECDHE-RSA-AES128-GCM-SHA256 \
  -brief </dev/null

# TLS 1.3 dùng nhóm cipher suite riêng:
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -tls1_3 \
  -ciphersuites TLS_AES_128_GCM_SHA256 \
  -brief </dev/null
~~~

Đây là **phép thử khả năng thương lượng**, không phải danh sách cipher bắt buộc. Nếu certificate server là ECDSA thay vì RSA, cipher TLS 1.2 nêu trên có thể không phù hợp; thất bại không đồng nghĩa server hỏng, mà có thể do chính phép thử áp một ràng buộc không hỗ trợ.

### 7.3. ALPN và HTTP/2

ALPN giúp client và server chọn protocol chạy trên TLS. Để thử:

~~~bash
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -brief </dev/null
~~~

Đầu ra có thể cho thấy:

~~~text
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_128_GCM_SHA256
ALPN protocol: h2
Peer certificate: CN = app.example.test
Verification: OK
~~~

Nếu server chọn `h2`, hai bên đã thương lượng HTTP/2. Nhưng **`openssl s_client` không tự phát một HTTP/2 request hợp lệ chỉ vì ALPN là h2**. HTTP/2 dùng frame nhị phân, không thể gõ một request HTTP/1.1 plain text vào kết nối h2 rồi kỳ vọng server hiểu.

Dùng curl để kiểm tra HTTP/2 thực:

~~~bash
curl -v --http2 https://app.example.test/health
~~~

`--http2` yêu cầu curl thử HTTP/2 khi khả dụng, nhưng cần đọc kết quả `-v` hoặc `%{http_version}` để biết protocol thực sự được dùng; tùy build, curl có thể fallback HTTP/1.1. Kiểm tra:

~~~bash
curl --silent --show-error -o /dev/null \
  -w 'HTTP=%{http_version} status=%{http_code}\n' \
  --http2 https://app.example.test/health
~~~

Với Nginx, cú pháp bật HTTP/2 thay đổi giữa phiên bản: các bản mới hỗ trợ `http2 on;` ở context phù hợp, còn cú pháp `listen 443 ssl http2;` có lịch sử sử dụng lâu hơn và bị đánh dấu deprecated ở những phiên bản mới. Đừng copy một đoạn cấu hình HTTP/2 giữa các bản Nginx mà không kiểm tra `nginx -V` và `nginx -t`.

### 7.4. HTTP/3 là một nhánh kiểm tra khác

HTTP/3 sử dụng QUIC/UDP, không dùng cùng cách bắt tay TLS-over-TCP như `openssl s_client -connect host:443`. Một `s_client` kết nối TCP thành công chỉ kiểm tra TLS phía TCP, **không xác minh** server HTTP/3 trên UDP.

Nếu bản curl có hỗ trợ HTTP/3, có thể thử bằng `curl --http3-only -v https://app.example.test/` rồi xác nhận protocol thực tế và UDP reachability; tùy phiên bản, build có thể không có tính năng này. Không suy rằng trả `Alt-Svc: h3=...` chứng minh HTTP/3 chắc chắn đang hoạt động.

## 8. Dùng s_client gửi một request HTTP/1.1 thực sự

`s_client` không chỉ xem certificate: sau handshake, ta có thể gửi HTTP request bằng text nếu ALPN không chọn HTTP/2.

~~~bash
printf 'GET /health HTTP/1.1\r\nHost: app.example.test\r\nConnection: close\r\n\r\n' |
openssl s_client \
  -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error \
  -quiet
~~~

Phần request gồm:

~~~http
GET /health HTTP/1.1
Host: app.example.test
Connection: close

~~~

Sau handshake, server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

Trong shell thực, request HTTP/1.1 phải có **CRLF (`\r\n`)** cho mỗi dòng và dòng trống kết thúc phần headers; `printf` ở ví dụ đã tạo đúng cấu trúc. Nếu kết nối không tự đóng, `Connection: close` giúp server kết thúc response trong tình huống thích hợp.

Lệnh này hữu ích để tách **TLS handshake đã thành công** khỏi **HTTP route sau handshake**. Nhưng để thử HTTP/2, compressed response, redirect hoặc cookie phức tạp, `curl` thường thuận tiện hơn. Với `-quiet`, stderr vẫn có thể hiện chi tiết verification/error tùy phiên bản.

**Lưu ý:** request ở đây gửi GET không có credential và không gây thay đổi dữ liệu. Không dùng `s_client` thủ công để gửi API key/token sản xuất vào một endpoint chưa xác minh chứng chỉ.

## 9. Kiểm tra TLS với chứng chỉ CA nội bộ và mTLS

### 9.1. Public CA và private CA

`curl` mặc định dùng kho CA được build/hệ điều hành cấu hình. Nếu backend dùng private CA, cần chỉ ra CA đáng tin trong môi trường kiểm thử:

~~~bash
curl -v \
  --cacert /etc/ssl/certs/company-root-ca.pem \
  https://api.internal.example.test/health
~~~

Với s_client:

~~~bash
openssl s_client \
  -connect api.internal.example.test:443 \
  -servername api.internal.example.test \
  -verify_hostname api.internal.example.test \
  -verify_return_error \
  -CAfile /etc/ssl/certs/company-root-ca.pem \
  -brief </dev/null
~~~

Nếu cả hai đều thất bại vì certificate verify, hãy xem chain, SAN và CA root/intermediate. Đừng chỉ thêm `-k` rồi coi HTTPS đã được kiểm tra.

### 9.2. `curl -k` và `--insecure` có tác dụng gì?

~~~bash
# Chỉ dùng tạm trong môi trường test để tách lỗi TLS khỏi HTTP:
curl -k -v https://app.example.test/health
~~~

`-k` bỏ qua xác minh certificate của kết nối TLS tương ứng. Nếu request chỉ thành công khi có `-k`, đây là **tín hiệu cần điều tra vấn đề trust hoặc hostname**, không phải giải pháp triển khai. HTTPS vẫn mã hóa lưu lượng, nhưng nếu bỏ xác minh danh tính server, client dễ bị kết nối tới máy mạo danh.

Không lưu `-k` vào cron, health check hoặc SDK production chỉ để làm dashboard xanh. Hãy sửa chain, CA, hostname và thời gian hệ thống.

### 9.3. mTLS yêu cầu client certificate

Với mutual TLS, server không chỉ xuất trình certificate cho client; server còn xác minh certificate mà **client gửi**.

~~~bash
curl -v \
  --cacert /etc/ssl/certs/company-root-ca.pem \
  --cert /path/to/client.crt \
  --key /path/to/client.key \
  https://mtls.example.test/health
~~~

Với OpenSSL:

~~~bash
openssl s_client \
  -connect mtls.example.test:443 \
  -servername mtls.example.test \
  -verify_hostname mtls.example.test \
  -verify_return_error \
  -CAfile /etc/ssl/certs/company-root-ca.pem \
  -cert /path/to/client.crt \
  -key /path/to/client.key \
  -brief </dev/null
~~~

Đường dẫn certificate/key chỉ là placeholder. Giữ khóa riêng ngoài thư mục web root, phân quyền đọc tối thiểu và không gửi cho người khác. Một số client dùng file PKCS#12/PFX, phần cứng bảo mật hoặc kho certificate OS, khi đó flags cần phù hợp build/platform.

Nếu server yêu cầu mTLS mà client không gửi certificate, TLS handshake có thể thất bại hoặc server có thể từ chối truy cập ở tầng HTTP tùy cách triển khai. Mã/status cuối **không đủ** để biết client cert đã được tin: kiểm tra Nginx config, access log TLS và kết quả xác minh.

### 9.4. Nginx xác minh client certificate

Ví dụ phần `server` HTTPS:

~~~nginx
server {
    listen 443 ssl;
    server_name mtls.example.test;

    ssl_certificate     /etc/nginx/tls/mtls.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/mtls.key;

    ssl_client_certificate /etc/nginx/pki/client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location /health {
        default_type text/plain;
        return 200 "mTLS accepted\n";
    }
}
~~~

`ssl_client_certificate` xác định CA dùng xác minh certificate client; `ssl_verify_client on` yêu cầu client certificate ở phạm vi server này. Nếu muốn bảo vệ chỉ một API nhạy cảm thay vì cả virtual host, phải thiết kế đúng cơ chế TLS handshake và phân quyền ở HTTP; không suy rằng có thể bắt đầu yêu cầu client certificate tùy ý **sau** khi mọi phần handshake đã hoàn tất.

mTLS xác minh danh tính certificate theo chính sách CA, nhưng ứng dụng vẫn cần kiểm soát quyền cụ thể của người dùng/service; “có certificate hợp lệ” không mặc định cho phép mọi thao tác.

## 10. Ví dụ cấu hình Nginx để so khớp kết quả kiểm thử

### 10.1. Edge Nginx kết thúc HTTPS và proxy tới HTTP backend

Giả sử client cần truy cập `app.example.test` và backend lắng nghe `127.0.0.1:9000`. Ví dụ dưới đây chỉ là các block trong `http` hiện hữu:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    location = /health {
        default_type application/json;
        return 200 '{"ok":true}';
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Giải thích:

- HTTP port 80 chỉ chuyển sang hostname HTTPS cố định.
- Certificate `fullchain.pem` phải chứa leaf cùng intermediate cần thiết và khớp hostname.
- `/health` là response do Nginx tạo ra: HTTPS thành công và HTTP 200 **không chứng minh backend `/api/` khỏe**.
- `/api/` thực hiện reverse proxy qua HTTP nội bộ; TLS ở client dừng tại Nginx, backend không tự nhận được kết nối HTTPS.
- `X-Forwarded-Proto` cho backend biết scheme phía Nginx đã thấy. Nếu Nginx đứng sau proxy TLS khác, phải xác định **trust boundary** thay vì tin mọi header `X-Forwarded-Proto` client gửi.

Cấu hình trên chưa bao gồm default HTTPS server cho tên không mong đợi, chứng chỉ backup, IPv6, chính sách HSTS hoặc các cấu hình production khác. Đây là ví dụ đủ để liên hệ lệnh curl/s_client với listener đã chọn.

### 10.2. Test từng lớp của cấu hình mẫu

~~~bash
# Kiểm tra HTTP redirect (nếu cổng 80 truy cập được):
curl -i http://app.example.test/health

# Kiểm tra TLS + Nginx trả trực tiếp:
curl -v https://app.example.test/health

# Kiểm tra TLS + đường proxy đến backend:
curl -v https://app.example.test/api/orders

# Xác minh handshake, certificate, SNI:
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error -brief </dev/null
~~~

Nếu `/health` trả 200 nhưng `/api/orders` trả 502, hãy xem **upstream và error log**, không quy ngay lỗi cho certificate public. Client đã qua được TLS; lỗi có thể nằm ở TCP backend, DNS upstream, HTTP/HTTPS upstream, proxy timeout hoặc cấu hình URI.

## 11. Kiểm tra HTTPS giữa Nginx và upstream backend

### 11.1. Hai phiên TLS là hai lần xác minh độc lập

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS A: app.example.test"| N["Nginx"]
    N -->|"TLS B: api.internal.example.test"| U["Backend"]
    C -->|"Xác minh cert A"| N
    N -->|"Xác minh cert B nếu được cấu hình"| U
~~~

Khi dùng `proxy_pass https://...`, Nginx là **TLS client của upstream**. Certificate public cho `app.example.test` ở phía client **không liên quan trực tiếp** đến việc certificate `api.internal.example.test` bên trong có được Nginx xác minh hay không.

### 11.2. Cấu hình xác minh upstream certificate

~~~nginx
location /api/ {
    proxy_pass https://api.internal.example.test:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host api.internal.example.test;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

- `proxy_ssl_server_name on` cho phép Nginx gửi SNI tới HTTPS upstream.
- `proxy_ssl_name` đặt hostname Nginx dùng khi xác minh certificate/SNI theo cấu hình.
- `proxy_ssl_verify on` **bật xác minh chứng chỉ backend**; không mặc định giả định tính năng này đã bật.
- `proxy_ssl_trusted_certificate` cung cấp CA mà Nginx dùng để xác minh upstream.
- `proxy_set_header Host` đặt **HTTP Host**, không thay thế SNI/certificate verification.

Nếu DNS nội bộ trỏ sai IP, xác minh certificate giúp giảm rủi ro kết nối đến máy mạo danh không có chứng chỉ đúng. Nhưng nếu kẻ tấn công có certificate hợp lệ cho cùng tên hoặc CA tin cậy bị xâm nhập, TLS đơn lẻ không giải quyết mọi rủi ro; cần chính sách mạng và quyền quản lý DNS/CA thích hợp.

### 11.3. Test từ máy Nginx, không chỉ từ laptop bên ngoài

Trên host/container **có cùng network namespace hoặc đường mạng tương ứng** với tiến trình Nginx, kiểm tra:

~~~bash
curl -v \
  --cacert /etc/nginx/pki/internal-ca.pem \
  https://api.internal.example.test:8443/health

openssl s_client \
  -connect api.internal.example.test:8443 \
  -servername api.internal.example.test \
  -verify_hostname api.internal.example.test \
  -verify_return_error \
  -CAfile /etc/nginx/pki/internal-ca.pem \
  -brief </dev/null
~~~

Hai phép thử trên giúp tách lỗi TLS backend khỏi cấu hình HTTP proxy:

- Nếu từ máy Nginx curl/s_client lỗi certificate, kiểm tra CA, SAN, chain, SNI và thời gian.
- Nếu từ máy Nginx TLS đúng nhưng client public `/api/` nhận 502, xem cấu hình `proxy_pass`, `proxy_ssl_name`, timeout, routing, Host và log upstream.
- Nếu lệnh thành công trên laptop ngoài mạng nhưng lỗi trong container, DNS/route/firewall/CA của hai môi trường có thể khác nhau.

**Không dùng `proxy_ssl_verify off` như cách sửa lâu dài** chỉ để endpoint khỏi 502. Nó bỏ đi một lớp kiểm tra danh tính backend đúng lúc Nginx đang gửi request nội bộ có thể chứa credential.

### 11.4. mTLS tới upstream

Nếu backend yêu cầu Nginx gửi client certificate, kết nối HTTPS upstream có thể cần thêm:

~~~nginx
proxy_ssl_certificate     /etc/nginx/mtls/client.crt;
proxy_ssl_certificate_key /etc/nginx/mtls/client.key;
~~~

Các directive này đặt chứng chỉ **mà Nginx xuất trình cho backend**, khác với `ssl_certificate`/`ssl_certificate_key` dùng cho certificate **Nginx xuất trình cho client public**. Kiểm soát quyền key, CA backend và chính sách danh tính. Một lỗi gRPC/WebSocket qua HTTPS upstream cũng có thể bắt nguồn từ mTLS hoặc CA không đúng trước khi handshake ứng dụng diễn ra.

## 12. Logging và đối chiếu với curl, s_client

### 12.1. Thêm thông tin TLS vào access log

Định nghĩa `log_format` tại `http`:

~~~nginx
log_format tls_audit
    'rid=$request_id host="$host" '
    'sni="$ssl_server_name" tls="$ssl_protocol" cipher="$ssl_cipher" '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_connect="$upstream_connect_time"';

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app.key;

    access_log /var/log/nginx/tls-audit.log tls_audit;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Các biến `$ssl_protocol`, `$ssl_cipher` và `$ssl_server_name` cho thấy phiên TLS phía client mà Nginx đã thiết lập. Khi có CDN/TLS termination trước origin, chúng phản ánh **kết nối đến Nginx**, không nhất thiết kết nối TLS ngoài cùng của người dùng.

| Trường | Cách sử dụng |
|---|---|
| `$ssl_server_name` | SNI từ client TLS, giúp phát hiện client thiếu/sai SNI |
| `$ssl_protocol` | TLS version thực tế được dùng |
| `$ssl_cipher` | Cipher thương lượng, dùng xác nhận chính sách TLS |
| `$status` | HTTP status sau khi request đi qua Nginx |
| `$upstream_addr` | IP:port backend được kết nối |
| `$upstream_status` | Mã/lỗi từ upstream, có thể có nhiều attempt |
| `$request_id` | Liên hệ request với log ứng dụng khi đã chuyển header |
| `$request_time` | Thời gian tổng tại Nginx, không phải riêng handshake TLS |

**Handshake TLS thất bại trước khi Nginx tạo HTTP request có thể không xuất hiện trong access log HTTP.** Khi đó, cần error log mức thích hợp, logs CDN/LB hoặc quan sát kết nối/TLS; đừng coi access log trống là bằng chứng không có cố gắng kết nối.

### 12.2. Nginx error log giúp phân biệt lỗi frontend và upstream

Các dấu hiệu thường gặp:

| Dấu hiệu | Ý nghĩa điều tra |
|---|---|
| `SSL_do_handshake() failed` | Lỗi TLS handshake phía Nginx tương ứng; xem chi tiết alert, SNI, protocol |
| `no shared cipher` | Client và server không tìm được cipher phù hợp; kiểm tra protocol/certificate |
| `certificate verify failed` ở upstream | Backend certificate chain/hostname/CA có vấn đề |
| `upstream SSL certificate does not match ...` | Tên xác minh upstream khác SAN/identity |
| `connect() failed (111: Connection refused) while connecting to upstream` | Port/service backend không nhận kết nối; không nhất thiết là TLS lỗi |
| `upstream timed out ...` | Timeout giữa Nginx và backend |
| `host not found in upstream` | Nạp cấu hình không phân giải được hostname tĩnh |
| `no resolver defined to resolve ...` | Cấu hình runtime hostname cần DNS nhưng chưa có resolver |

Thông báo, số errno và mức log phụ thuộc OS, phiên bản Nginx và bối cảnh; không dùng một chuỗi error log duy nhất như điều kiện tuyệt đối.

### 12.3. Tránh lộ bí mật trong lệnh chẩn đoán

`curl -v` có thể in request headers, cookie, thông tin authentication hoặc URL chứa token. `nginx -T` có thể in cấu hình có đường dẫn tới certificate, endpoint nội bộ hoặc secret nhúng sai cách. Log TLS cũng có thể chứa tên miền nội bộ, IP và request path nhạy cảm.

Khi chia sẻ kết quả, che Authorization, Cookie, query token, private key và địa chỉ mạng nội bộ nếu không cần thiết. Không copy nguyên file key/CA private vào bài báo cáo sự cố.

## 13. Ma trận triệu chứng và cách khoanh vùng

| Triệu chứng | Nghi vấn trước | Lệnh/quan sát tiếp |
|---|---|---|
| `curl (6)` | Client không phân giải DNS | `dig`/resolver của client; thử `--resolve` một IP đã biết |
| `curl (7)` | Port 443 không nghe, firewall/route lỗi | `curl -v`, listener Nginx, security group, LB |
| TLS protocol alert hoặc `curl (35)` | Version/cipher/SNI không tương thích | `openssl s_client -tls1_2/-tls1_3 -servername ...` và error log |
| `curl (60)` thiếu CA | Chain hoặc trust store sai | `s_client -showcerts`, `-CAfile`, `curl --cacert` |
| Certificate đúng CA nhưng sai hostname | SAN không có tên URL; SNI/Host nhầm | `s_client -verify_hostname ... -servername ...` |
| Certificate quá hạn/chưa hiệu lực | Rotation lỗi hoặc đồng hồ sai | `openssl x509 -dates`, thời gian máy |
| Một IP lỗi, IP khác đúng | Deployment certificate/TLS không đồng bộ | `curl --resolve hostname:443:IP` cho từng IP |
| TLS thành công nhưng HTTP `404` | Host/path/location/backend route | `curl -i`, Nginx server/location, upstream log |
| TLS thành công nhưng HTTP `421` | Misrouted request/SNI/authority mismatch | Kiểm tra `$ssl_server_name`, Host, HTTP/2 connection |
| TLS thành công nhưng HTTP `502` | Backend TCP/TLS, DNS, HTTP response lỗi | Nginx error log, `$upstream_addr`, s_client tới backend |
| HTTPS redirect lặp | Scheme/hostname canonical giữa CDN, Nginx, app xung đột | `curl -v -L --max-redirs 5`, so `Location` từng bước |
| ALPN không chọn `h2` | HTTP/2 không bật hoặc client/server không cùng hỗ trợ | `s_client -alpn h2,http/1.1`, `curl --http2 -v` |
| HTTP/2 thành công nhưng ứng dụng lỗi | TLS/ALPN không bảo đảm route/backend khỏe | GET endpoint thật, log backend, HTTP status/body |
| WebSocket `wss://` handshake thất bại | TLS, Upgrade headers, reverse proxy hoặc backend | Kiểm tra TLS trước, sau đó handshake/101 và proxy |
| gRPC TLS thành công nhưng RPC lỗi | HTTP/2, grpc-status/trailers, grpc_pass, backend | gRPC client/log RPC, không chỉ s_client |
| Không có access log khi TLS fail | Lỗi trước khi HTTP request được tạo | Nginx error log, CDN/LB logs và kiểm tra SNI |

**Thứ tự chẩn đoán hiệu quả:** DNS → TCP/QUIC → TLS certificate/protocol → HTTP routing/status → upstream → nội dung ứng dụng. Đừng tăng timeout hay tắt xác minh chứng chỉ trước khi xác định lỗi thực sự thuộc lớp nào.

## 14. Quy trình kiểm tra sau khi thay chứng chỉ hoặc cấu hình TLS

### 14.1. Trước khi triển khai

1. Kiểm tra certificate SAN có đủ hostname thực sự phục vụ, gồm tên alias cần hỗ trợ.
2. Kiểm tra `notBefore`/`notAfter`, intermediate chain, private key khớp certificate và quyền đọc file cho Nginx.
3. Nếu dùng nhiều node, chuẩn bị đồng bộ certificate/config trên tất cả listener/IP.
4. Kiểm tra TLS policy (TLS 1.2/1.3, ALPN/HTTP2) tương thích client mục tiêu.
5. Kiểm tra Nginx nhận certificate đúng khi có **SNI tương ứng**, và có chính sách default TLS server cho hostname lạ.
6. Với HTTPS upstream, kiểm tra riêng CA, SAN, `proxy_ssl_verify on` và khả năng kết nối từ môi trường Nginx.

### 14.2. Sau khi triển khai

Dùng một tập phép thử có thể tái lập:

~~~bash
# 1. Cấu hình và version:
nginx -V
sudo nginx -t

# 2. Kiểm tra GET bình thường và TLS validation:
curl -v https://app.example.test/health

# 3. Xác minh hostname và TLS từ OpenSSL:
openssl s_client -connect app.example.test:443 \
  -servername app.example.test \
  -verify_hostname app.example.test \
  -verify_return_error -brief </dev/null

# 4. Kiểm tra HTTP redirect:
curl -i http://app.example.test/health

# 5. Kiểm tra HTTP/2 nếu được hỗ trợ:
curl --http2 -v https://app.example.test/health

# 6. Kiểm tra một IP origin cụ thể:
curl --resolve app.example.test:443:192.0.2.45 \
  -v https://app.example.test/health
~~~

Đây là **các lệnh mẫu**, không phải lời khẳng định server ví dụ tồn tại. Với production, chỉ thử host/IP thuộc phạm vi bạn được phép, kiểm tra cả IPv4/IPv6 và các địa chỉ thực tế đang nhận traffic.

### 14.3. Tiêu chí chấp nhận

| Hạng mục | Kết quả đạt |
|---|---|
| TCP/TLS | Không có lỗi handshake, phiên bản và cipher phù hợp chính sách |
| Hostname | SAN và verification khớp **tên URL** |
| Chain | CA tin cậy xác minh thành công và intermediate đầy đủ |
| Expiry | Certificate chưa hết hạn; rotation còn đủ thời gian |
| SNI | Đúng certificate cho từng virtual host/IP |
| ALPN | `h2` hoặc `http/1.1` đúng yêu cầu; không suy từ config chưa kiểm |
| HTTP redirect | Chuyển về hostname/scheme canonical, không loop |
| HTTP status/body | Endpoint thật trả nội dung đúng; health Nginx khác health backend |
| HTTPS upstream | Nginx xác minh certificate/backend identity khi yêu cầu |
| Observability | Có log/metrics cho request thành công và lỗi TLS/upstream |

Thay certificate là công việc vận hành có **ngày hết hạn trong tương lai**: nên có theo dõi hạn certificate trên từng endpoint và cảnh báo trước khi hết hạn. Đừng chờ khách hàng phát hiện `curl (60)` mới bắt đầu rotation.

## 15. Bài tập thực hành và câu hỏi tự kiểm tra

1. Chạy `curl -v https://app.example.test/`. Hãy phân loại từng dòng đầu ra thuộc DNS, TCP, TLS handshake, certificate verification, ALPN hay HTTP.
2. Vì sao `curl -I` không chứng minh GET API thành công? Đề xuất lệnh xem status/headers của GET mà không in toàn bộ body.
3. So sánh `curl https://192.0.2.45/`, `curl -H 'Host: app.example.test' https://192.0.2.45/` và `curl --resolve app.example.test:443:192.0.2.45 https://app.example.test/`. Trường hợp nào giữ đúng tên SNI/hostname verification?
4. Một máy có hai virtual host HTTPS dùng chung IP. Vì sao `openssl s_client -connect IP:443` không có `-servername` có thể trả certificate khác tên mong muốn?
5. `-servername` có đủ để xác minh certificate theo hostname không? Giải thích vai trò `-verify_hostname` và `-verify_return_error`.
6. Server gửi leaf nhưng thiếu intermediate. Vì sao một browser có thể vẫn mở được trong khi một client OpenSSL/curl khác báo lỗi chain?
7. Dùng `openssl x509` kiểm tra `notBefore`/`notAfter` và SAN; làm sao xác định certificate còn ít hơn 7 ngày hiệu lực?
8. Tại sao wildcard `*.example.test` không tự bảo đảm hợp lệ cho `api.dev.example.test`?
9. So sánh `openssl s_client -tls1_2` và `-tls1_3`. Nếu một phép thử thất bại, có thể kết luận server đã hỏng không? Cần xem thêm điều gì?
10. ALPN trả `h2`, nhưng nhập một request HTTP/1.1 text thủ công vào s_client không nhận response mong muốn. Vì sao? Dùng công cụ nào để thử HTTP/2 thật?
11. `curl --http2` có tự chứng minh HTTP/2 đã được thương lượng không? Hãy dùng `%{http_version}` và verbose output để xác nhận.
12. Giải thích vì sao HTTPS client → Nginx thành công nhưng Nginx vẫn trả 502 khi `proxy_pass https://backend` và backend certificate sai.
13. Viết cấu hình HTTPS upstream yêu cầu `proxy_ssl_verify on`, CA nội bộ, SNI và hostname verification đúng. Chỉ ra sự khác biệt giữa `proxy_set_header Host` và `proxy_ssl_name`.
14. Với mTLS, so sánh `curl --cacert`, `--cert` và `--key`. Server xác minh bên nào, client xác minh bên nào?
15. Một browser đã có HSTS khiến URL HTTP tự thành HTTPS, trong khi curl thấy 308 từ server. Giải thích vì sao hai quan sát không mâu thuẫn.
16. Một HTTPS hostname sau đổi DNS trỏ đến hai IP, một IP vẫn trả certificate cũ. Hãy đề xuất bộ lệnh `curl --resolve` và `s_client -connect IP:443 -servername ...` để kiểm tra từng máy.
17. Phân biệt lỗi `curl (6)`, `(7)`, `(35)`, `(60)` và HTTP 502. Nêu lớp lỗi và phép thử kế tiếp của từng trường hợp.
18. Một request TLS bị từ chối trước khi Nginx tạo HTTP request. Vì sao access log HTTP có thể không có dòng nào? Kiểm tra nguồn log nào khác?
19. Thiết kế một test matrix cho `www.example.test`, `app.example.test` và `api.example.test` trên cả port 80/443: hostname, SNI, certificate, redirect, response và backend.
20. Hãy thiết kế checklist thay certificate có failback/rollback: kiểm tra version, chain, SAN, expiry, nhiều node, ALPN, HTTP request và alert chứng chỉ sắp hết hạn.

Khi thực hành, ghi **URL gốc**, **IP thực sự kết nối**, **SNI**, **certificate subject/SAN/issuer/expiry**, **kết quả xác minh**, **TLS version/cipher**, **ALPN**, **HTTP status**, **redirect chain** và **upstream status**. Nhờ tách rõ các lớp, bạn có thể xác định liệu một lỗi HTTPS xuất phát từ chứng chỉ, cấu hình Nginx, proxy phía trước hay backend thay vì khắc phục bằng cách vô hiệu hóa xác minh TLS.
