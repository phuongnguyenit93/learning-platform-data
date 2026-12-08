# Dùng curl tái hiện yêu cầu đồng thời giữ đúng tên máy chủ và ngữ cảnh bảo mật

Một API báo lỗi TLS, nhưng kỹ thuật viên chạy `curl -k https://203.0.113.20/health` và nhận HTTP 200. Có phải lỗi đã hết? **Không thể kết luận như vậy.** Lệnh đó đổi hostname thành IP, có thể chọn virtual host khác, làm thay đổi SNI và HTTP `Host`, đồng thời bỏ kiểm tra chứng thư server. Request cũng có thể không mang proxy, cookie, quyền hoặc body giống ứng dụng. Người chẩn đoán đã tạo một **giao dịch khác** thay vì tái hiện giao dịch bị lỗi.

Bài học thuộc chương **HTTP và gRPC** của module `NETWORK_TROUBLESHOOTING`, rèn quy trình từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP/gRPC. Trọng tâm là dùng `curl` có đối chứng, đo đạc và log để **giữ đúng tên máy chủ và ngữ cảnh bảo mật**, xác định vị trí lỗi thay vì sửa cấu hình theo phỏng đoán.

Sau bài này, bạn có thể:

1. Tái hiện đúng URL, HTTP method, path, query, headers, body, redirect và timeout của ứng dụng.
2. Phân biệt tên URL, DNS A/AAAA, remote IP, TLS SNI, danh tính trong chứng thư server và HTTP Host/HTTP/2 `:authority`.
3. Sử dụng `--resolve`, `--connect-to` và giới hạn kết nối để thử từng IP/edge **vẫn giữ TLS verification**.
4. Giữ trust store, CA, mTLS client identity, proxy, auth, cookie, tenant và chính sách quyền.
5. Phân tích `curl -v`, status/exit code, số liệu DNS/TCP/TLS/HTTP và lỗi theo đúng tầng.
6. Kiểm tra HTTP/1.1, HTTP/2, HTTP/3 mà không nhầm protocol được yêu cầu với protocol thực dùng.
7. Hiểu vì sao `curl` kiểm tra được đường HTTP/2/TLS nhưng không tự tái hiện một phương thức gRPC/Protobuf.
8. Thu bằng chứng và bảo vệ token, khóa riêng, cookie, payload và trace khi bàn giao sự cố.

> **Môi trường ví dụ:** `api.internal.example`, `grpc.internal.example`, `edge-b.internal.example`, các IP `203.0.113.20`, `198.51.100.25`, `2001:db8::20` đều minh họa. File chứng thư/secret chỉ có trong môi trường được phép. Không thực thi request có side effect, truy cập dữ liệu nhạy cảm hoặc bỏ bảo mật trên hệ thống thật nếu chưa được chủ sở hữu phê duyệt.

## 1. Mục tiêu của phép thử: giữ đúng biến quyết định kết quả

Một yêu cầu HTTPS có thể đi qua nhiều ranh giới:

```text
Ứng dụng/client thực
    |
    | URL: https://api.internal.example/v1/orders?limit=10
    | GET/POST, headers, request body, auth/cookie
    | Resolver/hosts/VPN/namespace/proxy
    v
IP được chọn: 203.0.113.20:443 (hoặc proxy trước)
    |
    | TCP (hoặc QUIC/UDP nếu HTTP/3)
    | TLS SNI api.internal.example, CA, hostname verification, mTLS
    v
Gateway / API ingress / virtual host
    |
    | HTTP Host/:authority, path, tenant, role, upstream route
    v
Backend -> HTTP response hoặc gRPC status/trailers
```

Nếu `curl` chạy từ laptop còn lỗi ứng dụng xảy ra trong pod, ta đã đổi **network namespace, DNS, source IP, proxy, policy và có thể TLS trust store**. Nếu chỉ xem cùng URL và kết luận tương đương, phép thử không đủ sức cô lập lỗi.

### 1.1. Danh sách biến cần đóng băng

| Biến | Ví dụ | Vì sao phải ghi |
|---|---|---|
| Host/source | Pod `order-client`, IP `10.20.4.18` | ACL, source routing, service mesh, DNS theo môi trường |
| URL | `https://api.internal.example/v1/orders` | SNI, authority, virtual host và API route |
| Query, method, body | GET? POST JSON? Có idempotency key? | Kiểu nghiệp vụ, side effects, cache |
| Proxy/VPN | Trực tiếp, CONNECT, HTTPS proxy | DNS origin do ai thực hiện, policy và đường đi |
| Resolver/IP | IPv4/IPv6, một hay nhiều A/AAAA | CDN/edge/backend được chọn |
| HTTP version | HTTP/1.1, h2, h3 | TCP/UDP và khả năng gateway khác nhau |
| TLS context | CA, SAN, SNI, client cert/key, ALPN | Xác minh danh tính, mTLS và lựa chọn vhost |
| Authorization | Token scope, tenant, cookie, session | 401/403 và quyết định quyền |
| Runtime | curl version/TLS backend, OS | Cách chọn cert, hỗ trợ h2/h3, trust store |
| Timeout/retry | Connect 3 s, total 12 s | Phân biệt timeouts và so lượt thử |
| Timestamp | ISO 8601 có timezone, request ID | Ghép log client, proxy và server |

**Quy tắc thực hành:** xây dựng **phép thử nền** phù hợp app, sau đó chỉ thay **một biến có chủ đích** cho từng giả thuyết. Ví dụ đổi IP edge nhưng giữ URL/SNI/CA/auth; không đồng thời đổi IP, Host header, bỏ proxy và dùng `-k`.

### 1.2. Câu hỏi nên kiểm tra theo thứ tự

1. Yêu cầu thất bại là **đúng giao dịch nào**, phát từ đâu, lúc nào?
2. Nó đã nhận DNS answer chưa, và IP nào thực sự được dùng?
3. TCP/QUIC connect được chưa?
4. TLS handshake và kiểm tra certificate đã hoàn tất chưa?
5. Gateway có nhận đúng hostname, route, identity, method và body không?
6. HTTP status, response body hoặc gRPC status nói gì? Lỗi xảy ra client-facing hay upstream?

Một response 200 chỉ có giá trị đối với **endpoint, quyền, protocol và lần thử đã ghi**.

## 2. Sáu khái niệm dễ bị gọi chung là “hostname”

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Hostname trong URL | `api.internal.example` | Origin logic, cơ sở tạo SNI/Host, cookie và verify hostname |
| DNS A/AAAA | `203.0.113.20`/`2001:db8::20` | Địa chỉ mà resolver cung cấp |
| TCP/UDP remote IP | `203.0.113.20:443` | Đích socket curl thấy, **có thể là proxy** |
| TLS SNI | `api.internal.example` | Chọn virtual host/chứng thư và policy ở TLS gateway |
| TLS certificate SAN | DNS:`api.internal.example` | Danh tính server mà client xác minh |
| HTTP Host / `:authority` | `api.internal.example` | Chọn HTTP virtual host và route khi đã vào tầng HTTP |

Cùng một VIP/IP có thể phục vụ nhiều website. Gateway có thể cấp certificate khác nhau theo SNI, rồi route backend theo HTTP authority/path; do đó **kết nối đúng IP chưa chắc vào đúng dịch vụ**.

### 2.1. Thay URL bằng IP làm đổi điều kiện

```bash
# Giao dịch theo hostname thật
curl -v --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health

# Giao dịch khác: URL thành IP, có thể thay SNI và authority
curl -v --connect-timeout 3 --max-time 12 \
  https://203.0.113.20/health
```

Lệnh thứ hai thường xác minh server certificate theo **IP trong URL** nếu kiểm tra hostname áp dụng, không phải tên `api.internal.example`; có thể chọn default virtual host. Nếu certificate không chứa SAN IP tương ứng, việc verify lỗi là điều có thể dự kiến.

### 2.2. Vì sao -H 'Host:' không thay được SNI?

```bash
# Chỉ đổi HTTP Host; KHÔNG bảo đảm đổi TLS SNI hoặc verify hostname
curl -v -H 'Host: api.internal.example' \
  https://203.0.113.20/health
```

Header HTTP được gửi sau khi TLS đã thương lượng. SNI nằm trong TLS ClientHello và hostname verification theo URL/cấu hình TLS riêng. Với HTTP/2, curl có thể dùng `Host` override để tạo `:authority`, nhưng điều đó **không làm SNI đổi đồng bộ**. Muốn thử IP mà giữ tên, dùng `--resolve` hoặc `--connect-to`.

## 3. --resolve: cố định IP mà không mất tên máy chủ

### 3.1. Cú pháp cơ bản

```bash
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Trong kết nối HTTPS **trực tiếp** điển hình:

- URL hostname giữ là `api.internal.example`.
- curl dùng IP `203.0.113.20` cho host:port đó thay vì hỏi địa chỉ từ DNS theo đường thông thường của nó.
- TLS SNI, hostname được xác minh và HTTP Host/authority **vẫn dựa trên hostname URL**.
- Certificate không hợp lệ cho hostname vẫn gây lỗi; đây là **đặc điểm cần giữ**, không phải trở ngại.
- Lệnh không thay DNS authoritative, file `hosts` hoặc resolver của các ứng dụng khác.

`--resolve` rất hữu ích để kiểm chứng một edge/CDN/backend cụ thể khi DNS trả nhiều IP, hoặc để phân biệt sai DNS mapping với lỗi tại máy chủ.

### 3.2. So hai edge cùng hostname, cùng TLS context

```bash
# Edge A
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health

# Edge B
curl -v \
  --resolve api.internal.example:443:198.51.100.25 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Đối với từng lượt, ghi timestamp, remote IP, certificate, HTTP version, status, request ID và tổng thời gian. Nếu Edge A 200, Edge B 503, cần xem **gateway/backend B**; đừng tự quy “DNS server sai” nếu cả hai IP đều được phép là edge hợp lệ.

Nếu Edge B trình bày chứng thư sai hostname, ghi lỗi TLS thay vì thêm `-k` để vượt. **Lỗi khác biệt là bằng chứng.**

### 3.3. Dùng IPv6 khi có route và endpoint hợp lệ

```bash
curl -6 -v \
  --resolve 'api.internal.example:443:[2001:db8::20]' \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Cú pháp quote khác nhau giữa Bash, PowerShell hoặc CMD. Cần xác minh phiên bản curl đang dùng và địa chỉ IPv6 thực, không lấy IPv4 test thành công làm bằng chứng IPv6 tốt.

### 3.4. Cảnh báo với load balancer và proxy

Ngay cả khi cố định VIP `203.0.113.20`, phía sau LB vẫn có thể chọn nhiều backend theo connection, URL, cookie, SNI hoặc health status. Phải xem backend selection log và nhiều lượt thử.

Với **forward proxy**, client thường CONNECT theo hostname; proxy có thể **tự phân giải origin**. `--resolve` ở client không bảo đảm proxy chọn IP được chỉ định. Hãy xác định đường direct hay proxied trước khi kết luận.

## 4. --connect-to: đổi chặng kết nối mà vẫn giữ origin

```bash
curl -v \
  --connect-to api.internal.example:443:edge-b.internal.example:8443 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Trong kết nối direct, curl dùng `edge-b.internal.example:8443` để kết nối, nhưng giữ hostname của **URL** cho TLS SNI, certificate verification và HTTP authority thông thường. Có thể dùng khi muốn test endpoint ở **port hoặc hostname khác**.

| Mục đích | Tùy chọn | Điều được thay |
|---|---|---|
| Một hostname URL, ép IP cụ thể cùng port | `--resolve host:port:IP` | Ánh xạ địa chỉ qua resolver nội bộ curl |
| Một hostname URL, kết nối tới server/port khác | `--connect-to host:port:otherhost:otherport` | Destination connection |
| Đổi hostname/SNI/authority thật | Thay URL theo thiết kế | Đây là yêu cầu khác |
| Qua proxy bắt buộc | Kiểm tra CONNECT và proxy DNS/log | Không mặc định option local buộc được proxy origin IP |

Không cần phối hợp cả `--resolve`, `--connect-to`, `Host` override, `-k` nếu mục tiêu chỉ kiểm tra một edge. Đổi nhiều biến làm kết quả khó giải thích.

## 5. Phép thử curl nền: giới hạn thời gian, giữ verify

### 5.1. Linux/macOS

```bash
curl -v \
  --connect-timeout 3 --max-time 12 \
  -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.internal.example/health
```

`--connect-timeout` giới hạn thời gian thiết lập kết nối trong phạm vi curl định nghĩa (các bước như DNS/TCP/TLS tùy kiểu đường); `--max-time` giới hạn tổng request/transfer của lệnh. `-o /dev/null` **không biến GET thành HEAD**; nó chỉ bỏ body ở đầu ra, giúp test an toàn hơn về hiển thị dữ liệu.

### 5.2. Windows PowerShell

```powershell
# Dùng curl.exe để tránh alias curl trong một số PowerShell cũ
curl.exe -v --connect-timeout 3 --max-time 12 -o NUL -w "remote=%{remote_ip} code=%{http_code} total=%{time_total}\n" https://api.internal.example/health
```

Một số tùy chọn có thể phụ thuộc phiên bản curl/TLS backend; ghi `curl -V` để so. Đừng dùng một HTTP 200 từ endpoint `/health` làm bằng chứng tất cả nghiệp vụ đều khỏe; endpoint đó có thể ở gateway trong khi backend đang lỗi.

### 5.3. Những dòng verbose quan trọng

- `Trying <ip>:<port>`: IP/port curl đang thử; qua proxy có thể là proxy.
- `Connected to ...`: kết nối ở lớp transport đã được thiết lập.
- Thông tin proxy và CONNECT: đường mạng đang đi qua đâu?
- TLS version, certificate verify, ALPN: TLS và HTTP version đã thương lượng.
- Request method/path/headers, response status và `Location` khi redirect.
- Curl exit code và error text từ stderr: kết quả thuộc DNS, connect, TLS hay HTTP?

**Cẩn trọng:** `-v` có thể hiển thị Authorization, cookie, query token hoặc headers nội bộ. Không đưa nguyên log lên ticket/chat. Cần che dữ liệu và tránh logging bí mật trước khi chia sẻ.

## 6. HTTP method và request body: phải giống nghiệp vụ

### 6.1. GET, HEAD và query string

```bash
# GET với query được URL-encode; cần đúng tham số của request thực
curl --get -v \
  --data-urlencode 'tenant=demo' \
  --data-urlencode 'limit=10' \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/v1/orders
```

Không dùng `curl -I` thay GET khi điều tra lỗi tải response; `-I` phát **HEAD** và không lấy body. HEAD có thể 200 nhưng GET vẫn lỗi do logic hoặc kích thước response.

Với URL gốc có query, cần giữ đúng encoding, param trùng lặp/thứ tự khi logic app hoặc signature nhạy với query, đồng thời giữ cookie/tenant và request ID.

### 6.2. POST JSON đúng format

```bash
# Payload giả định, không chứa secret hoặc dữ liệu production
curl -v --connect-timeout 3 --max-time 12 \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"region":"test","limit":10}' \
  https://api.internal.example/v1/reports/query
```

`--data-binary` gửi dữ liệu bytes theo cách phù hợp với body cần giữ nguyên và mặc định tạo request POST nếu không có method được chọn khác. Trái lại `-X POST` chỉ đặt request method, **không tự tạo body hoặc Content-Type**. Một số option `--data` mặc định Content-Type dạng form. Nếu body cần chính xác (newline, UTF-8, JSON/protobuf), chọn cách gửi tương ứng và so actual request mà app dùng.

Nếu dùng `--data-binary @payload.json`, file phải được quản lý an toàn; tránh copy dữ liệu cá nhân/token production vào máy kiểm thử. Với curl mới hơn có `--json` tiện lợi, nhưng không phải bản nào cũng hỗ trợ; kiểm tra version.

### 6.3. PUT/PATCH/DELETE và POST không idempotent

Chỉ tái hiện request tạo/sửa dữ liệu trong lab hoặc theo quy trình production đã được duyệt. Timeout không chứng minh server chưa xử lý yêu cầu. **Không tự động bật retry cho POST tạo đơn hàng/thanh toán** khi chưa biết idempotency key hoặc cơ chế đối soát, vì có thể gây giao dịch trùng.

### 6.4. Headers và content negotiation

Các header thường cần đối chiếu:

- `Accept`, `Content-Type`, `Accept-Encoding`, `User-Agent`.
- `Authorization`, cookie, CSRF token, `Origin` khi có bảo mật browser.
- Tenant/organization header, request/correlation ID, feature flags.
- HTTP `Host`/`:authority`: thường nên để curl suy ra từ URL đúng.
- Redirect, compression, CORS hoặc cache-control nếu ứng dụng phụ thuộc.

Một response `415 Unsupported Media Type` có thể do test gửi sai Content-Type, không liên quan DNS/TCP. Một request gửi thiếu token có thể 401 dù TLS hoàn toàn hoạt động.

## 7. Giữ đúng TLS server identity: CA, SNI và hostname verification

### 7.1. Dùng CA đúng, đừng vô hiệu hóa kiểm tra

```bash
curl -v \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Ở đây `--cacert server-root-ca.pem` dùng để **client kiểm tra chứng thư server**, không cấp cho server quyền tin client certificate. Nếu certificate server không có SAN cho `api.internal.example`, curl vẫn phải báo hostname mismatch khi xác minh đúng.

| Dấu hiệu | Hướng điều tra |
|---|---|
| `unable to get local issuer certificate` | Thiếu intermediate/CA client tin, chain gửi từ server |
| Hostname mismatch | URL, SNI, SAN và lựa chọn virtual host |
| Expired/not yet valid | Certificate chain thực, đồng hồ |
| TLS handshake alert | TLS version, cipher/ALPN, mTLS, gateway log |
| TCP timeout trước TLS | Route/ACL/TCP path, chưa quy cho CA |
| TLS thành công, HTTP 403 | Authorization/policy ứng dụng, không phải tự động CA lỗi |

**Không dùng `-k`/`--insecure` như phương án “sửa”.** Nó bỏ việc xác minh certificate server, làm suy yếu bảo mật và có thể che nguyên nhân. Nếu được dùng trong lab để so chẩn đoán, phải ghi đây là đường thử **khác ngữ cảnh an toàn**, không dùng kết quả để xác nhận production đã khỏe.

### 7.2. Giữ SNI khi thử edge riêng

```bash
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --cacert server-root-ca.pem \
  https://api.internal.example/health
```

SNI và hostname verification theo URL hostname bình thường; địa chỉ IP chỉ đổi nơi kết nối. Nếu endpoint dùng tên khác để chọn certificate/mTLS policy, kết quả là một phép thử khác. Luôn ghi hostname thực và cert issuer/SAN/serial khi điều tra rotation.

### 7.3. TLS version và ALPN

Có thể dùng HTTP version option để kiểm tra ALPN/protocol cụ thể, nhưng **phải xác minh version thực thương lượng**. Không hạ TLS policy theo phỏng đoán. Các option TLS minimum/maximum có semantics theo phiên bản curl; chỉ dùng khi biết chính xác điều muốn thử.

## 8. mTLS: client certificate và private key là phần của request context

Một endpoint yêu cầu **mutual TLS** có thể chấp nhận TCP và server-cert verify nhưng từ chối vì client không gửi chứng thư đúng.

```bash
curl -v \
  --cacert server-root-ca.pem \
  --cert client-chain.pem \
  --key client.key \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Giải thích:

- `--cacert`: CA phía **client tin server**.
- `--cert`: client leaf/chain được trình bày theo backend TLS hỗ trợ.
- `--key`: private key phù hợp để chứng minh sở hữu danh tính client.
- Gateway/server có **client CA trust store riêng**; lệnh curl không chỉnh trust bundle server.

Nếu dùng PKCS#12/PFX, hardware key, Windows certificate store hoặc HSM, syntax/provider thay đổi theo curl TLS backend. Ghi `curl -V`, OS, certificate serial và key provider theo quyền; không export private key plaintext để thử.

### 8.1. TLS authentication khác HTTP authorization

Nếu gateway xác minh client certificate thành công nhưng HTTP trả 403, đó có thể là lỗi **SAN/role/scope/tenant** ở tầng quyền. Không nới CA trust hoặc tắt TLS verification khi nguyên nhân là policy ứng dụng.

Nếu client→ingress mTLS thành công nhưng ingress→backend mTLS lỗi, client vẫn có thể nhận HTTP 502/503. Cần kiểm tra **hai phiên TLS độc lập**, không sửa laptop cert khi lỗi thuộc upstream.

### 8.2. Những thứ tuyệt đối không in vào log

- Private key/passphrase của client cert.
- P12/PFX password, token bearer, cookie phiên.
- TLS session secrets/keylog.
- Header Authorization, query string chứa signed URL.
- Dữ liệu body nhạy cảm và trace HTTP chưa biên tập.

Một password đặt trực tiếp trên command line có thể hiện trong process list và shell history. Ưu tiên secret store/prompt hoặc file cấu hình được bảo vệ theo policy, không commit secret.

## 9. Authentication và session: vì sao curl 401 nhưng browser chạy?

Browser có thể giữ cookie, CSRF token, SPA auth state hoặc đăng nhập qua redirect; một lệnh curl mới không mang session đó.

Ngữ cảnh cần ghi:

- Cơ chế Bearer/JWT/mTLS/API key/cookie và quyền (scope, role, tenant).
- Token còn hạn, audience/issuer hợp lệ, gateway có xác minh đúng identity không.
- Redirect tới login service và URL cuối cùng.
- Cookie domain/path/Secure/SameSite hoặc CSRF/Origin policy.
- Proxy có thay hoặc loại header không.

**Không gõ token thật vào `curl -H 'Authorization: Bearer ...'` trên lệnh dễ bị ghi lại.** Khi cần token test được phép, dùng cơ chế secret injection/secure configuration của tổ chức. Cú pháp file cấu hình curl minh họa:

```text
# Chỉ là ví dụ nội dung file riêng có quyền hạn chế
header = "Accept: application/json"
header = "Authorization: Bearer [REDACTED]"
```

Một file chứa token thật **vẫn là secret**, cần phân quyền, thời hạn và quản lý vòng đời phù hợp. Không tạo file đó trong repo bài học.

### 9.1. Redirect cần được kiểm tra từng bước

```bash
# Không theo redirect; xem status và Location
curl -v -o /dev/null \
  -w 'code=%{http_code} redirect=%{redirect_url}\n' \
  https://api.internal.example/v1/orders

# Follow tối đa 3 redirect chỉ khi đích/policy đã được xác minh
curl -L --max-redirs 3 -v \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/v1/orders
```

Một request trả 302 sang `login.internal.example` và sau `-L` nhận 200 của trang login **không chứng minh API ban đầu thành công**. Redirect có thể đổi hostname/SNI/CA và điều kiện gửi credential. Hành vi chuyển Authorization/cookie qua redirect phụ thuộc version và option; **tránh `--location-trusted` tùy tiện** vì có thể mở rộng phạm vi gửi credential.

## 10. Proxy và CONNECT: phép thử trực tiếp không đại diện ứng dụng

### 10.1. Hai đường kết nối riêng

```text
curl client
   |
   | TCP hoặc TLS đến proxy.internal.example:8443
   v
HTTPS forward proxy
   |
   | CONNECT api.internal.example:443
   v
Origin gateway / API
   |
   | TLS với SNI api.internal.example (trừ kiến trúc inspection khác)
   v
Backend
```

Ở đây:

- Curl có thể nhìn `remote_ip` là IP **proxy**.
- Proxy có thể dùng DNS riêng để giải `api.internal.example`.
- HTTPS proxy cert (chặng client→proxy) khác origin cert (chặng client→origin).
- Corporate TLS inspection có thể cấp chứng thư thay mặt origin theo policy.
- HTTP proxy 407 là **Proxy Authentication Required**, không phải API origin 401.

### 10.2. Xác định cấu hình proxy hiện tại

Linux/macOS:

```bash
# Chỉ xem biến môi trường proxy; phải che URL nếu chứa credential
env | grep -iE '^(http_proxy|https_proxy|all_proxy|no_proxy)='
```

Windows PowerShell:

```powershell
Get-ChildItem Env:*proxy*
```

Browser có thể dùng PAC/WPAD/system proxy mà curl không dùng; ngược lại shell có `HTTPS_PROXY` mà app production không dùng. Phải xem đúng nguồn cấu hình và `curl -v`.

### 10.3. Thử đúng đường qua proxy

```bash
# HTTP proxy với origin HTTPS
curl -v \
  --proxy http://proxy.internal.example:8080 \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health

# HTTPS proxy với hai phía CA khác nhau
curl -v \
  --proxy https://proxy.internal.example:8443 \
  --proxy-cacert proxy-root-ca.pem \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

`--proxy-cacert` dùng xác minh HTTPS proxy (khi TLS backend hỗ trợ), `--cacert` xác minh origin. Không thay bằng `--proxy-insecure` hoặc `--insecure` để che lỗi trust.

### 10.4. Bypass proxy là đối chứng có điều kiện

```bash
# Chỉ dùng khi được phép kết nối direct; đây là đường khác với app qua proxy
curl --noproxy '*' -v \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Direct thành công, proxy lỗi → điều tra proxy authentication, CONNECT ACL, DNS từ proxy, origin routing/TLS inspection. **Không** đề xuất bỏ proxy doanh nghiệp nếu chính sách yêu cầu nó.

### 10.5. --resolve qua proxy không ép được proxy DNS

Với forward proxy, CONNECT có thể chứa hostname origin để proxy tự resolve. `--resolve hostname:443:IP` ở curl **không đảm bảo** proxy dùng IP đó. Muốn xác minh backend origin của chặng proxy, cần log/telemetry tại proxy hoặc phép thử direct được phê duyệt. Đừng ghi “proxy đã kết nối tới IP X” chỉ dựa trên cấu hình resolver cục bộ.

## 11. Phân biệt HTTP/1.1, HTTP/2 và HTTP/3

### 11.1. Thử HTTP/1.1 và HTTP/2

```bash
curl --http1.1 -sS -o /dev/null \
  -w 'http_version=%{http_version} code=%{http_code}\n' \
  https://api.internal.example/health

curl --http2 -sS -o /dev/null \
  -w 'http_version=%{http_version} code=%{http_code}\n' \
  https://api.internal.example/health
```

`--http2` đề nghị HTTP/2 nhưng qua TLS có thể fallback HTTP/1.1 theo ALPN/server; **đọc `%{http_version}`** để chốt. HTTP/2 multiplex nhiều streams trong một TCP connection, nên lỗi HTTP/2 RST_STREAM khác TCP RST.

### 11.2. HTTP/3 qua QUIC/UDP

Nếu `curl -V` công bố HTTP/3 support:

```bash
curl --http3-only -v \
  --connect-timeout 4 --max-time 15 \
  -o /dev/null \
  -w 'version=%{http_version} http=%{http_code} remote=%{remote_ip}\n' \
  https://api.internal.example/health
```

`--http3-only` yêu cầu HTTP/3 mà không fallback về TCP/HTTP2 trong phép thử (ở bản curl hỗ trợ), giúp kiểm tra đúng UDP/QUIC path. Trang web mở được trong browser không có nghĩa HTTP/3 khỏe: browser có thể fallback khi UDP bị chặn. TCP test `Test-NetConnection -Port 443` không kiểm tra UDP/443.

### 11.3. Nếu app dùng HTTP/2, thử HTTP/1.1 chỉ là đối chứng

Giữ IP, SNI, auth, proxy, method và body, rồi thay protocol có chủ đích. Nếu HTTP/1.1 200 còn HTTP/2 có stream reset, điều đó gợi ý HTTP/2 gateway/limits/ALPN/proxy path, **không** chứng minh DNS hoặc TCP toàn bộ bị hỏng.

## 12. Với gRPC, curl chỉ kiểm tra một phần

### 12.1. gRPC là HTTP/2 + protocol semantics riêng

Một gRPC unary method thông thường:

```text
gRPC client / generated stub
   |
   | package.Service/Method
   | Protobuf request bytes, metadata, deadline, auth
   v
HTTP/2 POST :path /package.Service/Method
   | content-type: application/grpc
   | :authority grpc.internal.example
   | gRPC framing: compression flag + length + message
   v
TLS (có thể mTLS), ALPN h2, TCP/IP
   v
gRPC backend
   |
   | HTTP/2 response + trailers grpc-status, grpc-message
   v
Client hiểu RPC result
```

Lệnh curl gửi `POST` với Content-Type `application/grpc` và body JSON **không tự trở thành gRPC hợp lệ**: phần lớn dịch vụ dùng binary Protocol Buffers có framing riêng. Curl không tự biết service definition, reflection, message schema hay gRPC status semantics.

### 12.2. Curl có thể chẩn đoán gì ở gRPC ingress?

```bash
# Chỉ xác minh đường TLS/HTTP tới ingress; KHÔNG phải RPC nghiệp vụ
curl --http2 -v \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://grpc.internal.example/
```

Nếu kết quả cho thấy TCP/TLS/ALPN h2 hoàn tất, điều đó hữu ích cho network troubleshooting. HTTP 404/405 ở `/` có thể bình thường do gRPC chỉ chấp nhận path method cụ thể. **Không ghi “gRPC khỏe” chỉ từ phép thử GET root.**

### 12.3. Tái hiện RPC đúng bằng client hiểu Protobuf

Nếu được phép dùng schema hoặc server reflection, `grpcurl` (công cụ **khác** `curl`) là lựa chọn chẩn đoán RPC:

```bash
# Chỉ là ví dụ: method và field phải tồn tại đúng trong schema thật
grpcurl -vv \
  -cacert server-root-ca.pem \
  -cert client-chain.pem \
  -key client.key \
  -d '{"item_id":"item-test-01"}' \
  grpc.internal.example:443 \
  inventory.v1.InventoryService/GetItem
```

Tùy server cần reflection hoặc `-proto`/`-protoset`. Cũng phải giữ authority, CA, client cert, metadata authentication, deadline và proxy/mesh context khi so với app thật. Không dùng cờ bỏ TLS verification làm giải pháp.

### 12.4. HTTP status và grpc-status độc lập

Một gRPC call có thể trả HTTP/2 `:status 200` nhưng trailers:

```text
grpc-status: 14
grpc-message: upstream unavailable
```

Trong gRPC, status 14 biểu diễn `UNAVAILABLE`, dù HTTP status là 200; status 7 thường `PERMISSION_DENIED`, status 4 thường `DEADLINE_EXCEEDED`. Cần đọc gRPC trailers/error, metadata, deadline và backend logs. HTTP 200 của gateway không đồng nghĩa RPC nghiệp vụ OK.

### 12.5. gRPC-Web là trường hợp khác

Browser có thể dùng gRPC-Web qua proxy; wire format, CORS, trailers và gateway translation khác gRPC HTTP/2 thuần. `grpcurl` gọi backend thành công vẫn chưa chứng minh request gRPC-Web từ browser chạy. Tách chặng browser→gateway và gateway→backend.

## 13. Số liệu curl: HTTP code, exit code và thời gian

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} local=%{local_ip} version=%{http_version} http=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.internal.example/health
```

| Trường | Cách hiểu | Điều kiện/giới hạn |
|---|---|---|
| `remote_ip` | Remote socket IP từ góc nhìn curl | Qua proxy có thể là proxy, không phải origin |
| `local_ip` | Source IP socket curl | NAT có thể đổi thành IP khác tại server |
| `http_version` | HTTP protocol thực sự dùng | Hữu ích khi `--http2` có fallback |
| `http_code` | HTTP status nếu có | 000 khi chưa nhận response HTTP; chưa nói nguyên nhân |
| `time_namelookup` | Mốc hoàn thành name lookup | Không chắc phản ánh DNS origin khi proxy resolve |
| `time_connect` | Mốc hoàn thành connect theo curl | Có thể là proxy; QUIC semantics khác TCP |
| `time_appconnect` | Mốc app-layer connect (thường TLS handshake) | **Không** phải thời lượng riêng của TLS |
| `time_starttransfer` | Mốc nhận byte đầu response | Chịu backend/queue/buffering/network |
| `time_total` | Thời gian tổng transfer | Cần biết redirects/retries và connection reuse |

Các biến thời gian là **mốc tích lũy từ lúc bắt đầu transfer**. Với HTTPS/TCP direct và một connection mới, thời gian từ TCP connect đến TLS completion có thể ước lượng `time_appconnect - time_connect`. Không diễn giải phép trừ đó vô điều kiện với proxy, HTTP/3, redirect hoặc connection reuse.

### 13.1. Curl exit code khác HTTP status

| Exit code | Ý nghĩa thường gặp | Hướng chẩn đoán |
|---|---|---|
| 0 | Curl hoàn tất theo tiêu chí của curl | Không bảo HTTP 2xx nếu không bật fail option |
| 6 | Could not resolve host | DNS, hosts, resolver/proxy hostname |
| 7 | Failed to connect | IP/port/TCP/connect ACL |
| 22 | HTTP error khi bật `--fail` hoặc tùy chọn tương tự | Đọc HTTP code và response body |
| 28 | Operation timed out | Xác định timeout ở DNS/connect/TLS/first byte/body |
| 35 | TLS/SSL connect error | TLS/ALPN/mTLS/cipher/cert |
| 52 | Empty reply from server | Chưa nhận HTTP response phù hợp, xem proxy/closing behavior |
| 56 | Failure receiving network data | Reset/recv error, đường/trạng thái peer |
| 60 | Chứng thư peer/remote key verification không thành công | CA/SAN/chain/hostname/clock |

Curl có thể exit 0 khi HTTP 404/500 nếu không dùng `--fail`; cần ghi `%{http_code}`. `--fail-with-body` khi curl phiên bản hỗ trợ giúp coi HTTP >=400 là lỗi trong khi giữ body; nhưng không được dùng làm thay thế việc đọc response/error semantics.

### 13.2. Đo tỷ lệ lỗi, không dựa vào một lượt

Nếu được phép, thực hiện số lượt hạn chế và ghi timestamp, remote IP, HTTP version, status, curl code, duration và request ID. Tránh vòng lặp bắn request tốc độ cao vào production. Lỗi 3/20 có thể liên quan một edge/backend cụ thể; hãy giữ cùng nguồn/đích và thời điểm để kiểm chứng.

## 14. Logging có trách nhiệm: verbose, trace, secrets

`curl -v` in nhiều thông tin hữu ích nhưng có thể lộ URL token, Authorization header, cookie hoặc hostname nội bộ. `--trace`/`--trace-ascii` có thể ghi cả payload và TLS-related bytes theo giao thức, mức độ nguy hiểm cao hơn. `--trace-time` thêm timestamp khi dùng với trace option.

**Nguyên tắc:**

1. Ưu tiên `--write-out` và metrics ít dữ liệu nhạy cảm khi đủ để quyết định.
2. Khi phải bật verbose/trace, giới hạn endpoint, số request và nơi lưu.
3. Bảo vệ toàn bộ log, che token/cookie/PII/header/body trước khi chia sẻ.
4. Không ghi passphrase P12/key hoặc mTLS private key trong argument, query hoặc lịch sử shell.
5. Không thu TLS secrets/keylog khi chưa có quy trình được phê duyệt.

Một phần cấu hình **ngầm** cũng có thể ảnh hưởng kết quả. Curl có thể đọc `.curlrc` mặc định; thêm `-q` làm **đối số đầu tiên** có thể bỏ cấu hình đó như phép thử đối chứng:

```bash
curl -q -v --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Điều này không tự tắt biến môi trường proxy, hệ điều hành trust store hay policy khác. Nó cũng làm **thay đổi điều kiện** so với app phụ thuộc curlrc, nên phải ghi rõ.

## 15. Ca thực hành A: -k và URL IP cho kết quả 200 giả

**Triệu chứng:** app gọi `https://api.internal.example/health` nhận hostname mismatch. Kỹ thuật viên thử `curl -k https://203.0.113.20/health` và thấy 200.

**Phân tích:** đã thay hostname/SNI/Host và bỏ xác minh cert; có thể nhận HTTP 200 từ default virtual host. Chưa chứng minh endpoint thật khỏe.

**Phép thử đúng:**

```bash
curl -v \
  --resolve api.internal.example:443:203.0.113.20 \
  --cacert server-root-ca.pem \
  --connect-timeout 3 --max-time 12 \
  https://api.internal.example/health
```

Nếu vẫn hostname mismatch, xem cert SAN/SNI/edge config. **Giữ lỗi TLS làm bằng chứng**, không thêm `-k`.

## 16. Ca thực hành B: cùng hostname, hai edge trả khác HTTP status

DNS trả `203.0.113.20` và `198.51.100.25`. Lỗi ngẫu nhiên ~30% request.

| Phép thử | IP được ép bằng --resolve | TLS/hostname | HTTP |
|---|---|---|---|
| A | `203.0.113.20` | PASS | 200 |
| B | `198.51.100.25` | PASS | 503 |

Giữ URL/SNI/CA/auth/method và chỉ thay IP. Đối chiếu request IDs và gateway/backend logs của edge B. Hai IP có thể đều là bản ghi hợp lệ, vì vậy chưa đủ cơ sở gọi DNS sai; lỗi có thể thuộc upstream/backends ở B.

**Kết luận có giới hạn:** với điều kiện đã ghi, edge B trả 503 còn A trả 200; root cause của 503 cần log tương ứng.

## 17. Ca thực hành C: qua proxy nhận 407, direct nhận 200

Trong CI, `HTTPS_PROXY` trỏ HTTPS proxy. Curl verbose cho thấy CONNECT tới origin và phản hồi `407 Proxy Authentication Required`; từ laptop direct lại nhận 200. Đây là **hai đường khác nhau**.

Cần kiểm tra proxy account/policy, CONNECT allowlist, DNS từ proxy và trust CA của proxy; không thay token API origin vì 407 xảy ra trước khi origin nhận HTTP request. Nếu proxy bắt buộc theo policy, không bypass nó để “sửa” production.

## 18. Ca thực hành D: mTLS thành công nhưng authorization thất bại

Lượt 1: curl không cung cấp client cert, gateway trả TLS alert yêu cầu chứng thư.

Lượt 2: curl có `--cert client-chain.pem --key client.key`, gateway log báo client verified, nhưng HTTP 403 vì SAN URI không thuộc role của API.

**Diễn giải:** lượt 1 lỗi mTLS; lượt 2 mTLS **đã qua** và authorization ở HTTP không cho phép. Không nới CA trust để sửa 403.

## 19. Ca thực hành E: HTTP/2 200 nhưng gRPC UNAVAILABLE

Một kỹ thuật viên chạy `curl --http2 https://grpc.internal.example/` và nhận HTTP 200. Client gRPC lại báo:

```text
HTTP/2 :status = 200
grpc-status = 14
grpc-message = upstream unavailable
```

Lệnh curl GET root path không gọi gRPC method. Giao dịch gRPC có `grpc-status` lỗi dù HTTP status 200. Dùng grpcurl hoặc client thật với schema/metadata/identity để tái hiện, xem upstream mTLS hoặc backend logs. Không quy DNS lỗi chỉ vì từ “unavailable”.

## 20. Ca thực hành F: HEAD khỏe, GET timeout

App tải file bằng GET và bị timeout; `curl -I https://api.internal.example/reports/export` nhận 200 nhanh. `-I` phát **HEAD**, không tải body, nên không đại diện GET.

```bash
# Giữ GET nhưng bỏ output body khỏi màn hình
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 30 \
  -w 'code=%{http_code} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.internal.example/reports/export
```

Cần xét kích thước body, buffering, backend timeout, proxy và quyền; không lặp request tải lớn với tần suất cao.

## 21. Ca thực hành G: h2 lỗi, HTTP/1.1 bình thường

Trên cùng hostname/IP/SNI/cert/auth, `curl --http2` xác nhận `http_version=2` và ghi lỗi stream reset; `curl --http1.1` nhận 200. Có cơ sở điều tra HTTP/2 framing, RST_STREAM, gateway connection/stream limits hoặc upstream conversion. Không gán RST_STREAM bằng TCP RST; kiểm tra logs HTTP/2 và điều app thật dùng.

## 22. Ca thực hành H: -L nhận 200 trang login, không phải API

Request ban đầu trả 302:

```text
HTTP/1.1 302 Found
Location: https://login.internal.example/signin
```

Với `-L`, curl nhận 200 HTML của login. Nếu chỉ đọc final status, sẽ đóng nhầm sự cố. Ghi redirect chain, `url_effective` (nếu curl hỗ trợ), cookies/auth và SNI mỗi host; không follow redirect với credential sang đích chưa được chấp thuận.

## 23. Ca thực hành I: HTTP/3 chậm trên VPN, curl mặc định 200

Browser sau Alt-Svc cố dùng QUIC/UDP 443, gặp UDP block và fallback h2/TCP. Một lệnh `curl https://...` có thể dùng HTTP/2 nên vẫn 200. Trong môi trường curl có HTTP/3:

```bash
curl --http3-only -v --connect-timeout 4 --max-time 15 \
  https://api.internal.example/health
curl --http1.1 -v --connect-timeout 4 --max-time 15 \
  https://api.internal.example/health
```

Nếu h3 fail và h1 OK, cần capture UDP/443 hai đầu và log policy/QUIC server. Chưa thể khẳng định firewall block chỉ dựa trên h3 timeout.

## 24. Quy trình thực hành tám bước

### Bước 1 — Ghi yêu cầu lỗi gốc

Nguồn, namespace, VPN/proxy, URL/hostname, method, query/body, headers, auth identity (không bí mật), HTTP version, timeout/retry, timestamp và request ID. Đánh dấu biến chưa xác minh.

### Bước 2 — Chọn endpoint thử được phép

Ưu tiên GET/health không gây side effect hoặc staging. Request nghiệp vụ ghi dữ liệu phải có phê duyệt và kiểm soát idempotency.

### Bước 3 — Xác minh công cụ và bối cảnh

```bash
curl -V
```

Ghi TLS backend, hỗ trợ HTTP/2/HTTP/3, proxy env, source interface, trust store và OS. Hai máy chạy cùng option có thể khác vì Schannel/OpenSSL, cert store hoặc cấu hình proxy.

### Bước 4 — Tạo baseline bằng hostname và TLS verification

Chạy URL nguyên bản với timeout/metrics, không dùng `-k`. Ghi DNS/remote IP, TLS verify result, status và error. Nếu CA mismatch, giữ nguyên để điều tra.

### Bước 5 — Thử một giả thuyết mỗi lần

- IP edge: `--resolve`.
- Đích connect khác: `--connect-to`.
- Họ IP: `-4` và `-6`.
- HTTP version: `--http1.1` và `--http2`/`--http3-only`.
- Proxy: so đường proxy/direct khi được phép.
- Identity/authorization: dùng tài khoản test và gateway logs, tránh lộ token.

### Bước 6 — Ghép log ở đúng ranh giới

DNS failure → resolver, TCP timeout → route/firewall, TLS verify → chain/SNI, HTTP 401/403 → auth, 502/503/504 → gateway/upstream, gRPC status → RPC/client/backend. Nếu có proxy hoặc service mesh, xác định các kết nối độc lập.

### Bước 7 — Ghi kết luận không vượt bằng chứng

Mẫu: “Từ client S, URL H, qua proxy P, khi ép edge I, TLS xác minh thành công và HTTP trả K trong N lượt; điều này ủng hộ giả thuyết G, nhưng chưa chứng minh X.” Tách hiện tượng đã thấy và nguyên nhân còn nghi ngờ.

### Bước 8 — Xác minh sau thay đổi có phê duyệt

Tái chạy **đúng request và security context**. Kiểm tra tỷ lệ lỗi, latency, HTTP body, gRPC status, auth, TLS cert, edge/replica và log, không dừng ở một 200 từ endpoint không tương đương.

## 25. Mẫu biên bản curl

```text
Incident: HTTPS intermittent on edge B
Time: 2026-12-08T10:10:00+07:00
Client/source: client-17 / 10.20.4.18 / corporate VPN
URL: https://api.internal.example/v1/orders?limit=10
Method: GET
Auth context: test service role reports:read (token omitted)
Proxy: none for this direct test (verified)
curl version/TLS backend: recorded from curl -V
TLS: SNI api.internal.example; CA server-root-ca.pem; verified
HTTP version: h2 actually negotiated

Test A: --resolve api.internal.example:443:203.0.113.20
  HTTP 200, request ID req-a-72
Test B: --resolve api.internal.example:443:198.51.100.25
  HTTP 503, request ID req-b-88

Assessment:
  Same logical origin/security context; edge B fails for observed requests
Not established:
  Root cause of upstream 503 or impact across all clients
Next:
  Correlate req-b-88 with edge/backends and policy logs
Validation:
  Retest A/B, response completeness, error rate and HTTP latency
Sensitive data:
  No bearer token, session cookie or private key in report
```

Đây là ví dụ giả định. Báo cáo thật cần lưu lệnh đã làm sạch, source/target, protocol, timestamp, remote IP, HTTP status, curl exit code và request ID. Không công khai trace/header chứa credential.

## 26. Bài tập luyện tập có đáp án

### Bài 1 — curl -k vào IP có chứng minh dịch vụ an toàn?

App lỗi certificate hostname, nhưng `curl -k https://203.0.113.20/` được 200.

**Đáp án:** Không. Lệnh đổi URL/SNI/Host và bỏ xác minh. Dùng URL hostname kèm `--resolve` và CA phù hợp.

### Bài 2 — Cố định IP edge nhưng giữ server identity

Bạn muốn test IP `198.51.100.25` cho `api.internal.example`.

**Đáp án:** Dùng `curl --resolve api.internal.example:443:198.51.100.25 https://api.internal.example/health` với CA, auth và proxy đúng. Kiểm tra remote IP và HTTP/cert.

### Bài 3 — Thay Host header có đổi SNI không?

**Đáp án:** Không theo cách cần để tái hiện HTTPS. `Host` ở tầng HTTP; SNI/hostname verification theo tên URL. Dùng hostname trong URL, `--resolve` hoặc `--connect-to`.

### Bài 4 — Curl HTTP 404 nhưng exit code 0

**Đáp án:** Curl thường coi transfer đã hoàn thành dù HTTP trả 404. Ghi `%{http_code}` và cân nhắc `--fail`/`--fail-with-body` theo version; không bỏ qua body lỗi.

### Bài 5 — mTLS cert được gateway chấp nhận nhưng API 403

**Đáp án:** TLS client authentication có thể đã thành công; authorization thiếu role/scope/tenant. Cần request ID và authz logs, không nới CA trust.

### Bài 6 — gRPC trả HTTP/2 200 nhưng grpc-status 14

**Đáp án:** RPC lỗi `UNAVAILABLE` dù HTTP status 200. Dùng client hiểu gRPC/Protobuf và xem trailers/log backend; curl GET root không kiểm tra RPC.

### Bài 7 — HEAD 200, GET timeout

**Đáp án:** HEAD không thực hiện download body như GET. Thử GET có kiểm soát với `-o /dev/null` và đo thời gian/content; kiểm tra gateway/body streaming.

### Bài 8 — Forward proxy hiển thị remote_ip là proxy

**Đáp án:** Peer mà curl nối tới là proxy; origin có thể được proxy resolve. `--resolve` local không đủ chứng minh origin IP; xem proxy logs.

### Bài 9 — --http2 có chắc đang dùng h2?

**Đáp án:** Không phải mọi server đều chấp nhận h2; qua TLS có thể fallback HTTP/1.1. Xác minh `%{http_version}` và ALPN trong log.

### Bài 10 — POST timeout có thể retry không?

**Đáp án:** Không retry mù quáng nếu request có side effect; timeout không chứng minh server chưa commit. Kiểm tra idempotency key và transaction state trước.

### Bài 11 — Redirect tới login cuối cùng 200

**Đáp án:** 200 của trang login không phải API response. Bỏ `-L` để thấy 302, đối chiếu redirect chain, cookie/auth và hostname.

### Bài 12 — HTTP/3 lỗi trên VPN, TCP/443 khỏe

**Đáp án:** Cần test `--http3-only` với client hỗ trợ, packet/log UDP/443 và server QUIC. TCP/HTTPS thành công không chứng minh UDP/443.

### Bài 13 — Thời gian curl 0.030, 0.110, 0.300

`time_connect=0.030`, `time_appconnect=0.110`, `time_total=0.300` trên HTTPS/TCP direct, connection mới.

**Đáp án:** Mốc TLS sau connect xấp xỉ 0.080 giây; `time_appconnect` là mốc tích lũy, không phải thời gian TLS riêng 0.110 giây. Với proxy/HTTP3/reuse phải diễn giải khác.

### Bài 14 — Hai máy cùng lệnh nhưng dùng TLS backend khác

**Đáp án:** Ghi `curl -V`, trust store, certificate selection, key provider, proxy và OS. Cùng option không đảm bảo cùng ngữ cảnh bảo mật.

### Bài 15 — Cert server đúng nhưng trust của proxy sai

HTTPS origin cert verify được, nhưng curl báo SSL error khi kết nối HTTPS proxy.

**Đáp án:** Xác minh CA của proxy bằng `--proxy-cacert` và trust/policy của proxy; `--cacert` của origin không tự khắc phục proxy certificate. Không dùng `--proxy-insecure` để bypass.

### Bài 16 — Chạy curl từ laptop thay vì container

**Đáp án:** Laptop có source IP, DNS, proxy và sidecar khác container. Thành công từ laptop không bác bỏ lỗi trong container namespace; cần đo tại nguồn thực, theo quyền vận hành.

## 27. Checklist trước khi kết luận

- [ ] Nêu đúng triệu chứng, client/source namespace, timestamp, URL, IP và proxy/VPN.
- [ ] Giữ scheme/hostname, method, query, body, headers, auth/tenant và redirect behavior của request thật.
- [ ] Không thay URL thành IP trần; khi ép IP dùng `--resolve`/`--connect-to` giữ SNI/hostname verification.
- [ ] Hiểu remote IP là origin hay proxy, và DNS origin được giải ở client hay proxy.
- [ ] Xác minh certificate server, CA, SAN, SNI; không dùng `--insecure` để tuyên bố thành công.
- [ ] Với mTLS, có đúng client cert/key và server-side trust policy; không để lộ private key.
- [ ] Kiểm tra HTTP version **thực sử dụng**, phân biệt TCP HTTP1/2 và QUIC HTTP3.
- [ ] Với gRPC, biết curl chỉ test một phần; cần gRPC status, schema, metadata, deadline và method thực.
- [ ] Đọc đồng thời curl exit code, HTTP status, TLS result, response body/headers và timing.
- [ ] Phân biệt HEAD với GET, tránh retry POST không idempotent, không follow redirect vô điều kiện.
- [ ] Thu log/trace tối thiểu đủ dùng, che token/cookie/PII và không ghi TLS secret.
- [ ] So A/B chỉ thay một biến có chủ đích; luôn ghi điều chưa được chứng minh.
- [ ] Sau khi xử lý ở nguồn có thẩm quyền, xác minh lại đúng request bảo mật/ứng dụng qua nhiều lượt.

**Kết luận:** Dùng `curl` để tái hiện lỗi không chỉ là “gửi một URL và xem 200”. Phải giữ **tên máy chủ, SNI, danh tính TLS, proxy, auth, HTTP version, request method và body**, rồi chỉ đổi một biến để thử giả thuyết. `--resolve` cho phép thử IP cụ thể mà không phá hostname verification; log và packet giúp đối chiếu DNS, TCP, TLS, HTTP. Khi là gRPC, phải bổ sung gRPC client/status/trailers mới kết luận về RPC. Nhờ vậy có thể chẩn đoán đúng ranh giới lỗi thay vì vô hiệu hóa bảo mật hoặc sửa cấu hình theo phỏng đoán.
