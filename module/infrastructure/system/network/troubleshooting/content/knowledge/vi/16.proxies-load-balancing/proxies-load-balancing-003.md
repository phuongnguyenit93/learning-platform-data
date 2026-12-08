# Đối chiếu kết quả gọi trực tiếp backend với gọi qua proxy

## 1. Bối cảnh và mục tiêu

Một API hoạt động khi kỹ sư gọi trực tiếp `http://10.x.x.x:8080/health` từ máy chủ ứng dụng, nhưng khi người dùng gọi `https://api.example.com/health` qua reverse proxy lại nhận `502 Bad Gateway`. Đội backend khẳng định “service đang sống”, đội mạng cho biết DNS và TCP 443 bình thường. Một tình huống ngược lại: request qua load balancer trả 200, trong khi truy cập thẳng vào một backend trả 503. Vậy điểm khác biệt nằm ở proxy, chính sách mạng, endpoint, TLS, HTTP, cân bằng tải hay request thực tế?

Bài thuộc chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**. Kỹ năng trọng tâm không phải chọn phe giữa “mạng lỗi” và “ứng dụng lỗi”, mà là thiết kế **những phép thử so sánh có thể kiểm chứng** từ client, proxy và backend; kiểm tra DNS, IP, route, TCP, TLS, HTTP/gRPC và log tại đúng ranh giới, rồi khoanh vùng nguyên nhân trước khi sửa cấu hình.

Sau bài, bạn có thể:

- Vẽ đường đi **client → proxy/load balancer → backend** và phân biệt forward proxy, reverse proxy, L4 passthrough, L7 proxy, service mesh và ingress.
- So kết quả **gọi qua proxy** với **gọi thẳng backend** mà không vô tình đổi đồng thời hostname, HTTP Host, TLS SNI, ALPN, cổng, protocol, method, auth và ngữ cảnh nguồn.
- Diễn giải đúng `200`, `301/302`, `400/403/404`, `421`, `502`, `503`, `504` cùng timeout và handshake failure.
- Sử dụng `curl`, `openssl s_client`, `ss`, `ip route`, log proxy, access log backend và packet capture để xác định sự khác biệt tại chặng cụ thể.
- Đối chiếu upstream pool, health checks, routing rules, session affinity, retry, timeouts, TLS re-encryption và forwarding headers.
- Viết báo cáo có **quan sát, giới hạn bằng chứng, giả thuyết ưu tiên và phép đo tiếp theo**, không kết luận proxy hỏng chỉ vì direct backend “chạy được”.

> **Nguyên tắc:** Hai request chỉ là đối chứng tốt khi chúng thực sự phục vụ **cùng mục tiêu nghiệp vụ**, và những khác biệt trong đường đi được ghi rõ. `GET /health` tới backend từ localhost và `POST /orders` qua proxy từ Internet **không** kiểm tra cùng một điều kiện.

Trong bài, các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` dành cho tài liệu. Các hostname `api.example.com`, `backend.internal` và tên pod là minh họa; không phải dịch vụ có thật để chạy lệnh. Thay bằng endpoint **được tổ chức cho phép**. Ưu tiên request GET/health đọc-only, tránh tạo giao dịch hoặc truyền dữ liệu nhạy cảm trong phép thử.

## 2. Proxy làm thay đổi những phần nào của một request?

Sơ đồ cơ bản:

~~~text
Client C (192.0.2.10)
      |
      | A: https://api.example.com:443/orders
      |    TLS SNI=api.example.com, Host=api.example.com
      v
Reverse proxy / load balancer P (198.51.100.20)
      |   route, auth/WAF, cache, retry, headers, TLS termination...
      |
      | B: http://backend.internal:8080/orders
      |    hoặc HTTPS:8443 với SNI/CA/mTLS riêng
      v
Backend instance B1 (203.0.113.20)
      |
      +--> HTTP response / gRPC status
      |
      v
Proxy quyết định trả lại status/body/headers cho client
~~~

Ở **chặng A**, client giao tiếp với proxy theo public hostname/port. Ở **chặng B**, proxy có thể đóng vai **HTTP client mới** đối với upstream. Hai chặng có thể khác:

- IP nguồn/đích, port, network namespace, DNS resolver, NAT, firewall và route.
- TCP connection pool, keep-alive, số kết nối, timeout và retry.
- TLS: điểm terminate, có dùng TLS upstream hay không, TLS SNI, CA trust, client certificate và phiên bản giao thức.
- HTTP: version (h1/h2/h3), `Host`/`:authority`, URI/path, method, body, request headers và response headers.
- Auth, token forwarding, rate limiting, WAF, CORS, caching, compression, rewrite và session affinity.
- Backend được chọn trong một pool; có thể B1 khác B2 ở version, certificate, dữ liệu hoặc trạng thái.

Một proxy L7 có thể chủ động sinh phản hồi `301`, `401`, `403`, `429` hoặc `503` **không hề hỏi backend**. Một load balancer L4 TCP passthrough thường không hiểu hoặc sửa HTTP path/Host, và điểm TLS termination có thể nằm ở backend. **Phải biết thiết bị đang chạy ở chế độ nào**, không mặc định mọi “LB” là reverse proxy L7.

### 2.1. Forward proxy khác reverse proxy

| Khía cạnh | Forward proxy (proxy phía client) | Reverse proxy (proxy phía dịch vụ) |
| --- | --- | --- |
| Đại diện cho ai? | Client gửi yêu cầu tới proxy để đi tới đích khác | Điểm front-end nhận request rồi phân phối đến backend |
| Cấu hình thường thấy | `HTTPS_PROXY`/`HTTP_PROXY`, browser policy, egress gateway | NGINX, HAProxy, Envoy, Ingress, API gateway, CDN |
| Với HTTPS | Thường dùng `CONNECT` để thiết lập tunnel; cũng có mô hình TLS inspection | Có thể TLS terminate rồi re-encrypt, hoặc passthrough |
| DNS tại đâu? | Client có thể phân giải proxy; proxy phân giải đích | Proxy thường phân giải/định tuyến upstream; DNS client trỏ frontend |
| Lỗi thường gặp | Proxy auth 407, no-proxy rules, chặn egress, DNS proxy | Sai backend pool/port, host rewrite, TLS upstream, health, retry/timeouts |
| Phép thử phải ghi | Proxy có được dùng thật không và ai giải tên đích? | Request đã tới front-end chưa, proxy đã gửi tới upstream nào? |

Nếu ứng dụng dùng **cả forward proxy và reverse proxy**, yêu cầu có thể qua hai lớp. `curl` chạy từ host và `curl` chạy trong container có thể khác ở proxy environment, policy hoặc network namespace. Không so chúng như cùng một đường đi khi chưa xác minh.

### 2.2. Không nhầm health của proxy với health của backend

Một endpoint `/healthz` của load balancer có thể chỉ xác nhận **proxy process đang hoạt động**; một endpoint `/health` của backend có thể xác nhận app process đã khởi chạy. Cả hai không nhất thiết kiểm tra cùng dependency, database, authentication hay business API. Khi chọn endpoint so sánh, phải xác định **nó chạy ở đâu và nó kiểm tra điều gì**.

## 3. Thế nào là phép so trực tiếp–qua proxy hợp lệ?

Một phép thử chẩn đoán có thể thay **đường mạng** nhưng nên giữ các điều kiện ảnh hưởng nghiệp vụ khác càng tương đương càng tốt. Trước khi chạy lệnh, lập “hợp đồng so sánh”:

| Biến | Gọi qua proxy | Gọi trực tiếp backend | Ghi chú chênh lệch |
| --- | --- | --- | --- |
| Nguồn gọi | Máy người dùng hoặc pod client C | Máy C nếu route cho phép, hoặc pod debug trong cùng mạng với proxy | **Nguồn khác** có thể đổi ACL, DNS, NAT, NetworkPolicy |
| URL/operation | `https://api.example.com/orders?id=7` | URI tới upstream được thiết kế tương ứng | Không thay GET bằng POST hoặc `/health` |
| Method/body | GET hoặc POST cụ thể | Cùng method và body thử nghiệm đã được phép | Tránh replay thao tác có side effect |
| Host/authority | `api.example.com` | Theo virtual-host contract phía upstream | Backend có thể route theo Host |
| Scheme/port | HTTPS 443 ngoài | HTTP 8080 hoặc HTTPS 8443 trong | Nếu khác, phải **ghi đây là biến khác** |
| TLS SNI/CA/mTLS | Public SNI, CA của client | Upstream SNI, CA/trust, client cert của proxy | Không thể coi là cùng TLS handshake |
| HTTP version | h2/h1 hoặc h3 ngoài | h1/h2/h2c nội bộ | Backend có thể hỗ trợ version khác |
| Headers | Authorization/cookie và tracing | Các headers tương ứng theo thiết kế | Proxy có thể bổ sung/bỏ/chuẩn hóa |
| Path/query | `/api/v1/orders?id=7` | Có thể bị rewrite thành `/v1/orders?id=7` | So path **backend thực nhận**, không chỉ path frontend |
| Kết quả | HTTP/gRPC status, body, latency | HTTP/gRPC status, body, latency | Phải so cả dữ liệu và nguồn phản hồi |

Để kết luận, ghi rõ **biến giữ nguyên**, **biến bắt buộc khác** và **điều gì chưa tương đương**. Nếu backend chỉ có API nội bộ, chưa chắc có một phép so direct 100% tương đương với public request; lúc đó có thể so **theo từng chặng** thay vì ép hai URL thành giống nhau.

### Một điều tưởng nhỏ nhưng rất quan trọng: Host khác SNI

Trong HTTPS:

- **TLS SNI** nằm trong ClientHello và giúp điểm kết thúc TLS chọn certificate/configuration/virtual host.
- **HTTP Host** (HTTP/1.1) hoặc **`:authority`** (HTTP/2, HTTP/3) được xử lý ở tầng HTTP sau khi thiết lập kết nối phù hợp.
- **Tên trong URL** chi phối DNS, SNI mặc định, hostname verification và HTTP authority khi client không được cấu hình đặc biệt.

Ví dụ `curl -H 'Host: api.example.com' https://192.0.2.20/...` **không phải** phương pháp chuẩn để tái hiện HTTPS tới hostname, vì URL IP có thể khiến SNI/kiểm tra chứng chỉ dùng IP. Khi kiểm tra frontend ở một IP cố định, hãy giữ hostname trong URL và dùng `--resolve` (trong đường kết nối trực tiếp được phép).

## 4. Phương pháp ba điểm đo: Client, proxy và backend

Để khoanh chặng, lý tưởng có ba quan sát:

~~~text
Điểm C: client
  DNS chọn IP nào? TCP/TLS tới proxy được?
  Nhận HTTP status/headers/body/latency gì?
       |
       v
Điểm P: proxy
  Request có tới proxy không? Route/cluster nào được chọn?
  Upstream IP:port nào, connect/TLS/response ra sao?
       |
       v
Điểm B: backend
  Có nhận đúng request từ proxy không?
  Host/path/auth là gì? Có trả HTTP/gRPC status gì?
~~~

### Câu hỏi phân biệt theo từng điểm

| Client C | Proxy P | Backend B | Nhận định tạm |
| --- | --- | --- | --- |
| Timeout trước TCP/TLS | Không có request liên quan | Không có | Nghi DNS/route/firewall/TLS trước proxy; chưa quy backend |
| Nhận 403 | Access log ghi policy deny, không có upstream attempt | Không có | Proxy/WAF/auth có thể chủ động từ chối |
| Nhận 502 | Log upstream connect refused/TLS failure | Không thấy request hợp lệ | Ưu tiên chặng proxy→backend; tìm cổng, bind, route, TLS |
| Nhận 504 | Upstream connect hoặc response timeout | Có thể có hoặc không | Cần phân biệt chậm kết nối, chậm header/response, hoặc mất chiều về |
| Nhận 200 | Proxy ghi đã chọn B2 | B2 có access log 200 | Giao dịch qua P→B2 hoạt động; **không kết luận B1 cũng tốt** |
| Nhận redirect sai | Proxy có thể ghi generated redirect | Không thấy request | Proxy có thể tạo Location; nếu backend có 302 thì cần so nguyên bản |
| Nhận gRPC error | Proxy HTTP status khác 200 hoặc thiếu trailers | Backend trả grpc-status khác | Phải đối chiếu HTTP/2 và gRPC semantics riêng |

**Không nhìn thấy access log ở backend chưa chứng minh gói không tới backend.** Log có thể chỉ được ghi sau khi trả response, request có thể bị chặn ở listener/TLS, logging bị lọc hoặc ghi ở tiến trình khác. Kết hợp packet capture, metrics và log có timestamp.

## 5. Quy trình kiểm tra ở client: lưu baseline trước

Chọn một endpoint **GET hoặc HEAD được cho phép**; kiểm tra HEAD có được xử lý giống GET trong ứng dụng không trước khi thay method. Giả định `https://api.example.com/health` là endpoint kiểm tra an toàn.

### 5.1. Một lệnh curl đo lớp mạng và HTTP

~~~bash
# Baseline từ client thật hoặc một điểm có đường đi tương đương
curl -sS -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  -w 'code=%{http_code} remote=%{remote_ip} local=%{local_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} firstbyte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
~~~

Đọc kết quả với **exit code và stderr**, không chỉ `code`:

- `code=000`: curl chưa nhận một HTTP status hợp lệ; có thể do DNS, TCP, TLS, proxy hoặc timeout; chưa đủ để xác định tầng.
- `remote`: peer IP mà curl kết nối theo bối cảnh phiên; khi qua forward proxy, đây có thể là IP **proxy**, không phải backend.
- `dns`, `tcp`, `tls`, `firstbyte`, `total` là mốc thời gian tích lũy, không phải các khoảng độc lập. Trong kết nối được tái sử dụng hoặc qua proxy, ý nghĩa phải đọc theo đường thực.
- `code=200` chỉ là HTTP response cho một request cụ thể, không chứng minh mọi chức năng/backend đều khỏe.

Với lệnh cần phân tích headers:

~~~bash
# Chụp response headers, không tự theo redirect
curl -sS -D - -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health

# Đọc một request theo chế độ verbose khi được phép.
# Log có thể chứa Authorization, cookie, URL query, tên nội bộ.
curl -v --connect-timeout 4 --max-time 15 \
  https://api.example.com/health -o /dev/null
~~~

Không gửi bản `curl -v` nguyên vẹn vào ticket nếu nó chứa credential/token hoặc dữ liệu cá nhân. Ghi status, Location, Content-Type, request ID, server/edge ID được phép và **giá trị đã che** của metadata nhạy cảm.

### 5.2. Kiểm tra DNS/IP rồi mới so backend

~~~bash
# Địa chỉ nhận được từ resolver của điểm đo Linux
getent ahosts api.example.com

# DNS query trực tiếp (nếu có dig) khác với NSS/app cache
dig +noall +comments +question +answer api.example.com. A
dig +noall +comments +question +answer api.example.com. AAAA

# Đường route tới IP proxy được kỳ vọng; thay IP minh họa khi chạy thật
ip -4 route get 198.51.100.20
~~~

Nếu hostname trả nhiều A/AAAA hay CDN IP thay đổi, lưu **IP thực mà curl đã chọn**. Khi proxy và backend là hai chặng TLS khác nhau, xác nhận chính xác IP và SNI từng chặng; đừng lấy “DNS của backend từ host” làm đại diện cho resolver của process proxy.

## 6. Cố định IP frontend mà vẫn giữ hostname, SNI và Host

### 6.1. Dùng `--resolve` để kiểm tra một proxy edge

~~~bash
# Tới IP frontend 198.51.100.20, nhưng vẫn giữ URL hostname.
# Hữu ích khi so các edge có certificate cho api.example.com.
curl -sS -D - -o /dev/null \
  --resolve 'api.example.com:443:198.51.100.20' \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health
~~~

Lệnh giữ hostname `api.example.com` trong URL, nên với kết nối trực tiếp curl vẫn có cơ sở dùng SNI và hostname verification theo tên đó. Nó giúp phát hiện **một frontend IP trả 502 còn IP khác trả 200**, từ đó kiểm tra lệch policy/pool/config giữa các proxy node.

**Giới hạn:** Nếu curl dùng HTTP/HTTPS forward proxy, proxy có thể tự phân giải tên hoặc quyết định upstream IP. `--resolve` ở máy client **không chắc** thay đổi được IP mà forward proxy dùng. Phải đọc `curl -v`, proxy configuration và log peer thực. Không tự tắt proxy bắt buộc hoặc vượt egress policy chỉ để ép kết quả.

### 6.2. Dùng `--connect-to` để chọn điểm kết nối có kiểm soát

~~~bash
# Kết nối tới một địa chỉ khác cho URL hostname và port gốc.
# Tùy chọn này không thay đổi hostname trong URL.
curl -sS -D - -o /dev/null \
  --connect-to 'api.example.com:443:198.51.100.20:443' \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health
~~~

`--connect-to` hữu ích khi cần đổi cả điểm kết nối/cổng thực trong các phép thử hợp lệ mà vẫn giữ hostname logic. Tuy nhiên nó **không biến backend thành frontend thật**: các virtual-host routes, upstream SNI, mTLS và forwarding headers vẫn có thể khác. Khi dùng với forward proxy phải xác minh cơ chế thực tế và không coi nó là một cách bypass policy.

### 6.3. Tránh HTTPS bằng IP không giữ SNI

So sai:

~~~text
Qua proxy: https://api.example.com/health
Trực tiếp: https://192.0.2.20/health
~~~

Phép thử IP thay hostname có thể đổi TLS SNI, certificate validation và HTTP authority, khiến backend trả certificate/route mặc định hoặc lỗi `421 Misdirected Request`. Nếu backend có certificate cho external hostname và được phép kết nối trực tiếp, thử:

~~~bash
# Backend HTTPS PHẢI thực sự phục vụ hostname này và có certificate hợp lệ.
curl -sS -D - -o /dev/null \
  --resolve 'api.example.com:443:203.0.113.20' \
  --connect-timeout 4 --max-time 15 \
  https://api.example.com/health
~~~

Nếu upstream dùng **tên nội bộ, trust store riêng hoặc mTLS**, phép thử trên **không tương đương**. Khi đó cần đo theo hợp đồng upstream thật (hostname/SNI, CA, client certificate, port và source identity của proxy) thay vì cố ép external hostname lên backend.

## 7. Gọi trực tiếp backend HTTP đúng cách

Giả sử proxy terminate HTTPS ngoài và gọi upstream **HTTP/1.1 tới port 8080**, backend được thiết kế hỗ trợ `Host: api.example.com`:

~~~bash
# CHỈ từ điểm mạng được phép đến backend và endpoint GET an toàn.
# -H Host tái hiện authority mong muốn ở HTTP upstream.
curl -sS -D - -o /dev/null \
  -H 'Host: api.example.com' \
  --connect-timeout 4 --max-time 12 \
  http://203.0.113.20:8080/health
~~~

Đoạn này giả định upstream **HTTP plaintext theo đúng thiết kế**. Không dùng HTTP nếu upstream yêu cầu HTTPS/mTLS; không mở port backend ra Internet để chạy thử. Trong hệ thực, proxy có thể rewrite `/api/health` thành `/health`, đặt `Host: backend.internal`, thêm auth service identity hoặc chỉ nhận traffic từ một namespace/proxy cụ thể. Vì vậy, trước khi so với frontend, phải xem **request backend thực nhận**.

### 7.1. Phép thử nào đại diện tốt cho backend?

| Phương án | Điểm mạnh | Hạn chế |
| --- | --- | --- |
| Curl trực tiếp từ host kỹ sư tới IP backend | Kiểm tra endpoint khi host có quyền đi tới | Nguồn khác proxy; ACL, firewall, mesh policy khác |
| Curl từ proxy node/namespace tới backend | Gần với đường mạng chặng P→B | Shell curl không giống process proxy, TLS config/cert/connection pool khác |
| Curl từ pod debug cùng namespace Kubernetes | Quan sát DNS/route/policy ở một workload lân cận | Pod khác label/service account/sidecar có thể có policy khác |
| Request instrumented của proxy tới backend | Gần với request thật nhất nếu có tracing/log | Cần quyền và telemetry; log có thể chỉ một phần metadata |
| Kiểm tra qua Service VIP thay vì Pod IP | Kiểm tra cả service routing/load balancing | Không định danh cụ thể backend được chọn nếu thiếu log |
| Kiểm tra thẳng một Pod IP | Định vị được một replica cụ thể | Bỏ qua service proxy/health/affinity; không thay thế thử qua Service |

**Một curl từ proxy host chưa chắc bằng request của chính NGINX/Envoy.** Process proxy có thể chạy trong container/netns, dùng outbound source IP khác, client certificate/mTLS identity, DNS cache, retry policy, SNI, custom headers hoặc service mesh interception. Ghi **khoảng cách giữa phép thử và đường dữ liệu thật**.

### 7.2. Đúng path phía backend, không chỉ path phía người dùng

Ví dụ ingress rewrite:

~~~text
Client:  GET https://api.example.com/store/v1/orders/7
Proxy:   route /store/* → orders-service
Proxy:   rewrite /store/v1/orders/7 → /v1/orders/7
Backend: GET http://orders:8080/v1/orders/7
~~~

Nếu bạn curl thẳng backend bằng `/store/v1/orders/7` và nhận 404, kết quả **không** chứng minh backend sai: đây có thể là path frontend mà backend không được thiết kế nhận. Đối chiếu route/rewrite thực từ log proxy và access log backend.

## 8. Backend HTTPS và TLS re-encryption

Nhiều tổ chức bắt buộc mã hóa cả chặng proxy→backend:

~~~text
Client -- HTTPS (TLS A) --> Reverse proxy
          SNI=api.example.com

Proxy  -- HTTPS (TLS B) --> Backend
          SNI=backend.internal
          CA nội bộ / có thể mTLS
~~~

Hai handshake **độc lập**. TLS A hoạt động chỉ chứng minh **client↔proxy** tốt; nếu proxy không tin CA backend hoặc chọn sai SNI, người dùng có thể nhận `502` dù TCP 443 ở proxy mở.

### 8.1. Kiểm tra certificate, SNI và cổng upstream

Trong đường kiểm tra được phê duyệt, giả sử backend cấp chứng chỉ cho `backend.internal` trên cổng 8443 và máy thử có cấu hình CA nội bộ phù hợp:

~~~bash
# Chỉ đọc handshake upstream; không bỏ xác minh certificate.
openssl s_client \
  -connect 203.0.113.20:8443 \
  -servername backend.internal \
  -verify_hostname backend.internal \
  -verify_return_error \
  -brief < /dev/null
~~~

Nếu CA nội bộ không nằm trong trust store của công cụ thử, có thể cần cung cấp **CA file được quản lý** bằng tùy chọn tương ứng của bản OpenSSL đang dùng; không dùng `-k/--insecure` để tuyên bố backend TLS khỏe. Kể cả khi phép thử OpenSSL thành công, TLS config của proxy **vẫn có thể khác**: giao thức, cipher, CA, client cert, ALPN và SNI có thể khác runtime CLI.

### 8.2. mTLS upstream

Nếu backend chỉ chấp nhận **client certificate từ proxy**, curl/OpenSSL từ máy khác không có credential được phê duyệt có thể thất bại một cách **đúng theo thiết kế**. Không xin/chép private key của proxy ra laptop; dùng log chính proxy, truy vết handshake hoặc credential thử nghiệm riêng qua quy trình bảo mật. Một kết quả direct thất bại ở mTLS **chưa** chứng minh backend không khỏe.

### 8.3. Phiên bản TLS và cipher không đồng nhất giữa hai chặng

Ví dụ:

| Chặng | Kết quả |
| --- | --- |
| Client→proxy | TLS 1.3, certificate công khai, HTTP/2 |
| Proxy→backend | TLS 1.2, certificate CA nội bộ, HTTP/1.1 |
| Backend vừa harden | Chỉ nhận TLS 1.3 |
| Triệu chứng | Client TLS tốt nhưng proxy upstream handshake fail và trả 502 |

Nguyên nhân nghi vấn là **không có phiên bản TLS phù hợp ở chặng B**. Không dùng `curl --tlsv1.3` từ client tới frontend như bằng chứng proxy đã dùng TLS 1.3 tới backend. Phải đọc upstream handshake/proxy config và log backend; điều chỉnh theo policy đã được phê duyệt.

## 9. Đọc mã HTTP và lỗi kết nối theo nguồn phát

Một proxy có thể **tạo mã lỗi** hoặc **chuyển tiếp mã lỗi do backend trả**. Cùng `502`/`503`/`504` có thể khác nghĩa theo sản phẩm, cấu hình hoặc tầng trung gian, nên phải đọc log và upstream status.

| Triệu chứng ở client | Nhánh nghi vấn | Dữ kiện phân biệt |
| --- | --- | --- |
| TCP tới frontend timeout | DNS/IP/route/firewall/L4 LB, không nhất thiết HTTP proxy | SYN/SYN-ACK, listener, source/destination |
| TLS fail trước HTTP | SNI/certificate/protocol/cipher tại edge, forward proxy hoặc interception | TLS alert và log đúng điểm terminate |
| `301/302/307/308` sai đích | Canonical URL, TLS offload scheme, rewrite, auth flow | `Location` đầu tiên, `Host`, `Forwarded`/`X-Forwarded-*` |
| `400` hoặc `421` | Host/authority/SNI không hợp route, HTTP version/proxy protocol | Header/request path và virtual host/certificate |
| `401/403` | Auth tại frontend hoặc backend, WAF, ACL | Proxy policy log, upstream attempt, backend response |
| `404` | Sai path/Host, route không khớp, backend trả 404 | Proxy route ID, rewritten URI, upstream_status |
| `429` | Rate limit/quota ở proxy hoặc app | Limit policy, response headers và logs |
| `502 Bad Gateway` | Upstream connect refused, TLS failure, response không hợp lệ hoặc proxy issue | Upstream connect/TLS logs, backend access/packet capture |
| `503 Service Unavailable` | Không có upstream healthy, overload, maintenance hoặc backend trả 503 | Healthy endpoints, pool metrics, upstream_status |
| `504 Gateway Timeout` | Proxy không nhận upstream response kịp một giới hạn | Connect timeout hay response/header timeout? Log timing, backend duration |
| `200` nhưng dữ liệu sai | Cache, route sang tenant/backend khác, rewrite, auth context | Cache hit, selected backend, response body/hash, trace ID |
| `200` qua proxy, direct 503 | LB chọn backend khỏe; direct đụng một instance lỗi hoặc điều kiện khác | Endpoint/IP, selected upstream, health/affinity, request equivalence |

**Phân biệt lỗi tầng TCP và HTTP:** `ECONNREFUSED` từ phép thử direct backend thường nghĩa là không có listener phù hợp hoặc có thiết bị từ chối TCP theo điều kiện thử; `502` là **phản hồi HTTP do một thành phần trung gian tạo** sau khi có sự cố upstream. Hai điều có thể cùng tồn tại, nhưng không được đồng nhất.

### 9.1. “502” có thể đi kèm nhiều nguyên nhân hoàn toàn khác nhau

~~~text
Client nhận HTTP 502 từ proxy
       |
       +-- P không resolve được tên B
       +-- P không route được tới B hoặc timeout TCP
       +-- B từ chối TCP do sai port/bind/listener
       +-- TLS P→B thất bại vì SNI/CA/cipher/mTLS
       +-- B reset connection trước khi P nhận headers
       +-- B trả response protocol không hợp lệ
       +-- P có bug/resource pressure/connection pool lỗi
~~~

Sơ đồ là các nhánh có thể; **không** mặc định một proxy cụ thể dùng mã 502 cho mọi nhánh. Log error/upstream reason và endpoint/backend correlation là bằng chứng quyết định.

### 9.2. Đọc các mốc thời gian proxy đúng cách

Một access log L7 có thể ghi:

- Tổng thời gian request nhìn từ proxy.
- Thời gian thiết lập kết nối tới upstream.
- Thời gian chờ response header/first byte từ upstream.
- Thời gian đọc đầy đủ upstream response và gửi tới client.

Nếu connect time dài rồi timeout, điều tra route/listener/TLS chặng B. Nếu connect nhanh nhưng header time lớn, điều tra server xử lý request/DB/worker. Nếu backend trả nhanh nhưng client chậm, xét downstream network, buffering, client đọc chậm hoặc congestion. Không gán mọi `504` cho “backend CPU cao”.

Với `curl -w`, các giá trị thời gian thường là **mốc tích lũy**; với NGINX/Envoy/HAProxy, định nghĩa log field khác nhau. Trước khi so, đọc đúng semantic và đơn vị metric của sản phẩm đang chạy.

## 10. Log reverse proxy: gắn mỗi request với upstream thật

### 10.1. NGINX: các trường hữu ích

Trong access log đã được **đội vận hành cấu hình từ trước**, các trường thường giúp điều tra:

| Biến NGINX | Nội dung thường biểu diễn | Giới hạn |
| --- | --- | --- |
| `$status` | HTTP status gửi cho client | Không nói được ai gốc phát lỗi nếu thiếu upstream info |
| `$request_method`, `$request_uri` | Method/URI proxy nhận | Backend URI có thể bị rewrite |
| `$host`, `$scheme` | Host/scheme ở góc nhìn proxy | Có thể không phải scheme ngoại vi nếu nhiều proxy |
| `$upstream_addr` | IP:port upstream đã thử | Có thể là nhiều giá trị khi retry |
| `$upstream_status` | HTTP status của các upstream attempts nếu có | Có thể trống/“–” khi proxy tự trả response |
| `$upstream_connect_time` | Thời gian connect tới upstream theo log NGINX | Phải hiểu timeout, nhiều attempts và TLS connection |
| `$upstream_header_time` | Thời gian tới upstream header | Không phải toàn bộ thời gian người dùng nhận body |
| `$upstream_response_time` | Thời gian upstream response | Có thể nhiều giá trị tương ứng các attempts |
| `$request_time` | Tổng thời gian xử lý request trong phạm vi NGINX | Không đồng nghĩa end-to-end thời gian của client |

Ví dụ **log mô phỏng, đã làm sạch**:

~~~text
2026-12-08T10:15:01+07:00
req_id=R100 method=GET uri=/health status=502
upstream_addr=203.0.113.20:8443 upstream_status=-
upstream_connect_time=0.021 request_time=0.022
error="upstream TLS handshake failed"

2026-12-08T10:15:05+07:00
req_id=R101 method=GET uri=/health status=200
upstream_addr=203.0.113.21:8443 upstream_status=200
upstream_connect_time=0.004 upstream_response_time=0.018
~~~

Điều có thể suy ra: R100 chưa nhận upstream HTTP response hợp lệ từ B1 theo log, và có lỗi TLS upstream được báo; R101 tới B2 thành công. **Chưa thể kết luận** B1 có chứng chỉ sai hay proxy thiếu CA cho đến khi xem SNI, TLS policy, certificate và backend logs của chính chặng đó.

Không tự sửa NGINX access log format/reload production để lấy thêm trường nếu chưa được phép. Có thể dùng logging/metrics đang có, log của ingress controller hoặc tracing chuẩn của tổ chức. **Không in đầy đủ Authorization/Cookie/Set-Cookie** vào log để debug.

### 10.2. HAProxy, Envoy, Ingress và cloud load balancers

Tên field khác nhau nhưng nên tìm các thông tin tương đương:

- Route/virtual host/cluster hoặc backend pool đã chọn.
- Upstream endpoint IP:port, attempt count và reason (reset, connect fail, TLS failure, timeout).
- Downstream status, upstream status/gRPC status, retries và health trạng thái.
- Connection/response timings; pending queue và connection pool saturation.
- Proxy-generated redirect, WAF/auth deny, caching, rate limiting.
- Revision/config hash, node/zone và request/trace ID.

**Đừng suy một response 200 từ proxy có nghĩa tất cả backends đều đã được thử và tốt.** Nó có thể chỉ được lấy từ **một backend**, từ cache, từ một response đã retry thành công hoặc chính proxy trả health response.

### 10.3. Backend access log chỉ có ý nghĩa khi ghép đúng request

Một request HTTP đi qua proxy có thể được gắn một request ID từ edge, một trace ID nội bộ hoặc cả hai. Ghép theo timestamp, path, method, upstream endpoint, status và một ID không chứa dữ liệu nhạy cảm. Khi có retry, **một request client có thể sinh nhiều upstream attempts** và nhiều backend logs. Cần ghi điều đó thay vì xem các bản ghi trùng là lỗi thống kê.

## 11. Forwarding headers và danh tính nguồn

Proxy thường bổ sung metadata để backend biết request công khai:

| Header/trường | Công dụng thường gặp | Bẫy chẩn đoán |
| --- | --- | --- |
| `Host` hoặc `:authority` | Host HTTP mà backend route | Gọi direct bằng IP có thể vào default virtual host |
| `Forwarded` | Thông tin chuẩn hóa `for`, `proto`, `host` theo hop | Có thể bị client giả mạo nếu edge không chuẩn hóa |
| `X-Forwarded-For` | Chuỗi địa chỉ nguồn qua proxy | Không phải lúc nào IP đầu/ cuối là “real client” nếu trust chain chưa rõ |
| `X-Forwarded-Proto` | Scheme public thường là `https` khi proxy offload TLS | Backend nhìn HTTP nội bộ và lặp redirect HTTPS nếu không hiểu |
| `X-Forwarded-Host` | Host public client gọi | Nếu app tin header không kiểm soát có nguy cơ open redirect |
| `X-Forwarded-Prefix` | Prefix URL do proxy rewrite | Redirect thiếu/thừa path prefix |
| `X-Request-ID` / trace context | Liên kết log giữa các hop | Có thể bị reset/tạo lại hoặc nhân lên bởi retries |
| PROXY protocol | Metadata nguồn ở mức transport dành cho listener tương thích | Gửi PROXY header vào listener không bật PROXY protocol có thể gây lỗi |

**Bảo mật:** Không tự gửi headers `X-Forwarded-*` giả mạo tới production để “làm backend trả đúng”. Backend phải tin chúng **chỉ** từ các proxy/địa chỉ được tin cậy sau khi ingress đã chuẩn hóa. Bật chế độ “trust all proxies” để xử lý redirect hoặc client IP sai có thể dẫn tới Host header poisoning, open redirect và sai kiểm tra quyền.

### 11.1. Vì sao backend direct trả HTTP khác?

Giả định backend dựa vào client IP:

~~~text
Gọi qua proxy:
    TCP peer backend thấy: 198.51.100.20 (IP proxy)
    Client public IP chỉ được chuyển qua metadata được tin cậy

Gọi trực tiếp:
    TCP peer backend thấy: 192.0.2.10 (IP máy thử)
~~~

Nếu backend whitelist IP proxy, gọi trực tiếp từ máy kỹ sư có thể bị `403` hoặc connection reset **đúng thiết kế**. Ngược lại, direct backend được phép từ pod nội bộ nhưng public request bị WAF chặn là hai chính sách khác nhau. **Không** mở whitelist hoặc bỏ rate limit để làm hai phép thử “trông giống nhau”; phải xác định chính sách áp ở đâu.

## 12. Cân bằng tải: một backend tốt không đại diện cả pool

Một pool có thể gồm:

~~~text
Load Balancer P
   |
   +-- B1 203.0.113.20:8080   (healthy / revision A)
   +-- B2 203.0.113.21:8080   (healthy / revision A)
   +-- B3 203.0.113.22:8080   (unhealthy / revision B)
~~~

Nếu kỹ sư chỉ gọi trực tiếp B1 và nhận 200, nhưng người dùng qua LB đôi lúc nhận 503, **không đủ** kết luận LB tạo lỗi. Có thể B3 lỗi, LB health checking lệch, routing sticky đưa một nhóm vào backend xấu, hoặc proxy áp chính sách khác.

### 12.1. Bốn câu hỏi về pool

1. Proxy đã chọn **backend nào cho request lỗi**? Có request ID/upstream address không?
2. Backend này có ở trạng thái **healthy/ready** theo proxy không, và health check đo endpoint/port/protocol nào?
3. Có **session affinity**, consistent hashing, cookie stickiness, topology/zone preference hoặc weighted/canary routing không?
4. Proxy có **retry** làm một request tới nhiều backend, che thất bại ban đầu hoặc gây side effect không?

### 12.2. Health check không nhất thiết đại diện nghiệp vụ

| Health check | Có thể xác minh | Không chứng minh |
| --- | --- | --- |
| TCP connect tới port | Listener TCP tiếp nhận handshake | TLS, HTTP, DB hoặc business API tốt |
| HTTP GET `/health` trả 200 | Handler health trả response | Tác vụ thật không lỗi; dependency cũng được kiểm? |
| HTTP readiness phức hợp | Một số dependency/điều kiện đã kiểm | Mọi tenant, route, auth và dữ liệu đều tốt |
| gRPC health check | Trạng thái health service được khai báo | Mọi RPC method và stream đều thành công |
| Custom active checks theo mTLS/SNI | Điều kiện TLS/client identity được mô phỏng | Tất cả loại client hoặc đường mạng đều tương đương |

Nếu LB dùng HTTP health mà backend chỉ hỗ trợ HTTPS ở port đó, hoặc health check thiếu Host phù hợp, nó có thể đánh dấu B healthy/unhealthy sai so với request thật. Kiểm tra **probe configuration, source address, SNI/Host, expected status, interval/threshold** và health logs.

### 12.3. Retry và idempotency

Proxy có thể retry khi connect fail, reset hoặc một số HTTP status. Với GET/idempotent operation, retry hợp lý có thể che một backend lỗi. Với POST tạo đơn hàng, **retry không được thiết kế cẩn thận có nguy cơ tạo tác vụ lặp**. Do đó:

- Khi chẩn đoán, ghi số upstream attempts, từng IP và status; một 200 cuối không nói tất cả attempts thành công.
- Không tự thử POST với `--retry`/`-L` nếu có side effect; dùng dữ liệu thử nghiệm và cơ chế idempotency được thiết kế.
- Không tăng retry vô hạn để làm giảm 502 hiển thị; retry storm có thể tăng tải và làm sự cố xấu hơn.

### 12.4. Session affinity

User A luôn vào B3 và lỗi, còn user B vào B1 và tốt. Nếu routing dựa vào cookie/consistent hash, **khác biệt theo người dùng** có thể là khác backend chứ không phải đường WAN/VPN. Khi đối chiếu, ghi route/upstream ID (đã ẩn thông tin nhạy cảm), không xuất nguyên giá trị session cookie.

## 13. Timeout, connection pool và backpressure

Proxy và backend đều có những giới hạn riêng:

| Lớp | Ví dụ giới hạn | Dấu hiệu gợi ý |
| --- | --- | --- |
| Client→proxy | TCP connect timeout, TLS handshake timeout, idle timeout | Không có upstream attempt; client không nhận HTTP |
| Proxy upstream connect | Connect timeout, backend port refused, SYN retransmit | 502/504, upstream connect time tăng |
| Proxy upstream TLS | SNI/CA/mTLS failure, handshake timeout | 502 hoặc proxy-specific error, backend không thấy HTTP |
| Proxy upstream read/header | Response header deadline, request timeout | 504 khi backend đã accept nhưng chậm xử lý |
| Proxy connection pool | Hết max connections, pending requests/queues, connection reuse lỗi | 503/overload hoặc latency tăng theo concurrency |
| Backend worker | Accept backlog, thread/event loop, DB pool, GC | Direct request cũng chậm khi cùng tải và method |
| Downstream response | Client đọc chậm, buffering, HTTP/2 flow control | Proxy có upstream response sớm nhưng thời gian trả client kéo dài |

### 13.1. Phân biệt “proxy timeout” với “backend chậm”

Giả sử proxy timeout chờ upstream header sau 5 giây. Khi backend xử lý mất 7 giây và cuối cùng trả 200, client có thể đã nhận 504 từ proxy. Kết quả direct backend với timeout 15 giây sẽ trả 200 — **điều này không chứng minh proxy sai cấu hình**; nó chứng minh hai đường có **deadline khác nhau** và backend vượt giới hạn mà proxy áp.

Kiểm tra yêu cầu latency/SLO: backend có cần được tối ưu, proxy timeout có nên lớn hơn, hay phải tách tác vụ dài thành job bất đồng bộ? Không tự tăng mọi timeout để che nghẽn, vì có thể làm cạn connection pool và tăng tail latency.

### 13.2. Keep-alive, connection reuse và lỗi gián đoạn

Một kết nối upstream được proxy tái sử dụng có thể bị backend/LB đóng do idle timeout không đồng bộ, dẫn tới reset ở request đầu tiên sau thời gian nhàn rỗi. Một `curl` direct thường mở kết nối mới và không tái hiện lỗi. Cần đọc:

- Upstream keep-alive pool, idle/max lifetime, connection reuse.
- Error log “upstream prematurely closed connection” hay reset timing, và retry behavior.
- HTTP/2 multiplexing, max concurrent streams và connection draining sau deploy.
- Backend graceful shutdown, readiness và deregistration khỏi LB.

Không kết luận “proxy có bug” chỉ vì curl direct mới thành công: phép thử có thể **không sử dụng lại cùng socket và timing**.

## 14. HTTP/1.1, HTTP/2, HTTP/3 và gRPC qua proxy

### 14.1. Không mặc định HTTP version giống nhau

Client có thể dùng HTTP/2 qua TLS tới proxy nhưng proxy dùng HTTP/1.1 tới backend. HTTP/3 dùng QUIC qua UDP từ client tới edge, rồi edge có thể dùng TCP/HTTP tới backend. Điều này tạo nhiều điểm có thể khác nhau về buffering, concurrency, header mapping, trailers và timeouts.

~~~text
Client -- HTTP/3 QUIC UDP 443 --> Edge proxy
Edge proxy -- HTTP/2 TCP TLS --> Backend

hoặc

Client -- HTTP/2 TCP TLS --> Ingress
Ingress -- HTTP/1.1 TCP --> Backend
~~~

**TCP 443 tốt không chứng minh HTTP/3/QUIC UDP 443 hoạt động.** Khi so direct backend, ghi rõ protocol được thương lượng thay vì chỉ cùng URL. Nếu client HTTP/3 lỗi còn HTTP/2 tốt, kiểm tra UDP 443, edge QUIC listener, path/loss và HTTP/3-specific policy trước khi gán lỗi backend.

### 14.2. gRPC native: HTTP 200 không đủ

gRPC native thường dùng HTTP/2, với **gRPC status trong trailers** (hoặc metadata tương ứng). Một HTTP/2 status 200 có thể đi kèm `grpc-status` khác 0 (RPC thất bại). Một proxy trả 502/503 không có gRPC trailers hợp lệ có thể bị client map thành lỗi RPC khác nhau tùy implementation.

| Điểm cần so | Qua proxy | Trực tiếp backend |
| --- | --- | --- |
| Scheme/TLS/ALPN | TLS, ALPN `h2`, mTLS nếu có | h2 TLS hoặc h2c được thiết kế |
| Authority/Host | Public authority | Upstream authority được mong đợi |
| Path | `/package.Service/Method` | Cùng RPC path trừ rewrite có chủ đích |
| Content-Type | `application/grpc` hoặc biến thể | Đúng gRPC content type |
| Status | HTTP status **và** `grpc-status`/message | HTTP/gRPC status tương ứng |
| Stream behavior | Deadline, flow control, idle timeout, trailers | Same streaming method, timeout và metadata |

Ví dụ công cụ `grpcurl` với dịch vụ đã cấp quyền:

~~~bash
# Liệt kê services chỉ khi server có reflection được bật.
grpcurl -vv api.example.com:443 list

# Khi có proto/descriptor và method health được phê duyệt,
# sử dụng lời gọi thích hợp qua công cụ/thư viện gRPC của tổ chức.
~~~

Không coi lỗi “reflection unavailable” là backend gRPC chết: nhiều server tắt reflection. Không tự dùng `-plaintext` hoặc bỏ TLS certificate verification nếu endpoint yêu cầu TLS/mTLS. Khi cần so gRPC proxy/direct, sử dụng **cùng method, metadata và deadline** theo cơ chế được phê duyệt.

### 14.3. gRPC streaming và long-lived connections

Một unary RPC trả nhanh không chứng minh bidi streaming hoạt động. Proxy có thể có idle timeout, max stream duration, HTTP/2 flow-control, max concurrent streams hoặc buffering khác backend direct. Với stream lỗi sau đúng một khoảng thời gian, đo:

- Mốc bắt đầu stream, last message, PING/keepalive (nếu có), close/reset.
- Deadline ở client/proxy/backend; proxy gRPC timeout và TCP idle timeout.
- Trailers `grpc-status`, HTTP/2 reset/error code, upstream connection reuse.
- Stream count, rate và buffer pressure.

Không bật keepalive quá dày để né timeout khi chưa xác minh giới hạn và chi phí tài nguyên.

## 15. Kubernetes, container và service mesh: phải so đúng ngữ cảnh

Một topology phổ biến:

~~~text
External client
      |
      v
Ingress / Gateway
      |
      v
Kubernetes Service VIP
      |
      +---- Pod B1: app container + sidecar
      +---- Pod B2: app container + sidecar
      +---- Pod B3: app container + sidecar
~~~

**Không nhầm các địa chỉ:**

- `Ingress IP/hostname`: điểm vào ngoài cluster, có thể terminate TLS.
- `Service ClusterIP`: địa chỉ ảo được service proxy/CNI thực thi; không bắt buộc có process LISTEN trên node.
- `Pod IP`: địa chỉ workload cụ thể; route/policy có thể khác VIP.
- `127.0.0.1` trong pod: loopback **của network namespace pod**; các container cùng pod thường dùng chung, host hoặc pod khác không.
- `containerPort` trong manifest là metadata, không tự làm ứng dụng bind/nhận traffic.

### 15.1. Các lệnh quan sát read-only

~~~bash
# Tìm pod, node, IP; namespace demo chỉ là ví dụ
kubectl get pod -n demo -o wide

# Xem cấu hình Service và endpoints hiện có
kubectl get svc -n demo
kubectl get svc -n demo api-service -o yaml
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api-service

# Xem policy, label liên quan
kubectl get networkpolicy -n demo
kubectl get pod -n demo --show-labels

# Nếu container có ss, xác định listener trong pod
kubectl exec -n demo api-abc123 -c app -- ss -lnt
~~~

`kubectl get svc -o yaml` có thể chứa annotation/metadata nội bộ; chỉ chia sẻ những trường port, targetPort, protocol, selector, sessionAffinity và thông tin cần điều tra đã làm sạch. Image tối giản thiếu shell/`ss` **không phải** chứng minh socket không tồn tại. Dùng telemetry hoặc debug process được cấp quyền.

### 15.2. NetworkPolicy và service mesh

Proxy sidecar có thể tự intercept traffic, thêm mTLS, rewrite authority, giới hạn retry hoặc route tới service khác. Một lệnh `curl` trong app container **có thể bị sidecar bắt**, ngay cả khi URL trỏ Pod IP; “direct pod” chưa chắc bypass proxy/mesh. Nếu dùng debug pod khác, nó có thể khác service account, labels, mTLS identity và NetworkPolicy.

Không tắt sidecar injection, sửa `iptables` hay nới toàn bộ NetworkPolicy để “chứng minh lỗi do proxy”. Hãy quan sát cấu hình route/cluster, telemetry inbound/outbound và policy từ đúng workload; thử đối chứng trong môi trường được phép.

### 15.3. Service endpoint đúng nhưng app chỉ listen loopback

Nếu Service chuyển traffic đến `PodIP:8080`, còn app chỉ bind `127.0.0.1:8080` trong pod, gọi curl từ bên trong pod tới localhost có thể thành công nhưng qua Service thất bại. Đây là **khác biệt bind address/đường đến listener**, không cần giả định kube-proxy hỏng. So listener `ss -lnt`, PodIP, Service targetPort và log ingress.

## 16. Packet capture và kiểm tra đường TCP/TLS của proxy→backend

Khi kết quả proxy báo connect timeout/refused hoặc upstream TLS handshake fail, packet capture trong phạm vi được phép giúp chỉ ra gói bị mất tại đâu.

~~~bash
# Từ điểm quan sát có traffic chặng proxy→backend.
# Thay interface/IP/cổng minh họa bằng giá trị thật.
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 203.0.113.20 and tcp port 8443'
~~~

| Ở proxy | Ở backend | Giả thuyết ưu tiên |
| --- | --- | --- |
| SYN gửi, không thấy SYN-ACK | Không thấy SYN | Route, firewall/NAT/CNI, capture sai điểm hoặc mất trên đường |
| SYN gửi, không thấy SYN-ACK | SYN đến, SYN-ACK đã gửi | Đường về/asymmetric routing, firewall state, NAT |
| SYN gửi, RST nhận | RST từ backend hoặc middlebox | Sai port, không có listener hoặc policy reject |
| TCP handshake tốt, TLS alert | Backend nhận ClientHello | SNI, CA, mTLS, phiên bản/cipher/thuật toán |
| TCP/TLS tốt, request đi | Backend không có access log | Có thể app log lọc, request chưa đọc, proxy path hoặc timing; cần thêm telemetry |
| Backend trả HTTP 200 | Proxy gửi 503/504 cho client | Proxy policy, buffer/timeout, response parser, downstream path; ghép đúng request ID |

**NAT và service mesh:** IP nguồn/cổng có thể đổi giữa điểm capture proxy, node và backend. Phải ghép phiên bằng timestamp, 5-tuple trước/sau NAT, connection metadata hoặc trace ID. Không thấy SYN tại một interface không chứng minh SYN chưa từng rời host; có thể dùng veth, overlay, loopback, eBPF hay nhầm namespace.

TLS mã hóa nội dung; capture không phải luôn thấy được HTTP status/headers. Dùng log proxy/backend để đối chiếu request/response đã giải mã tại đúng termination point. Không thu private key/session keys hay payload nhạy cảm trái quy trình.

## 17. Một ma trận thực nghiệm tối thiểu, có thể tái hiện

Giả sử client C, proxy P, hai backend B1/B2; kiểm tra cùng GET `/health` mà tất cả điểm đo được phép phục vụ.

| Test | Nơi chạy | Đích/đường | Giữ nguyên | Dùng để phân biệt |
| --- | --- | --- | --- | --- |
| T1 | Client C | Public URL qua proxy/LB | URL, method, auth state | Triệu chứng người dùng thực |
| T2 | Client C | Cố định IP edge P1 với `--resolve` | Host/SNI/URL và nguồn | Lệch cấu hình giữa frontend nodes |
| T3 | Proxy environment được phép | Upstream B1:port, Host/SNI theo contract | Endpoint/method, auth được chuẩn hóa | Chặng P→B1 và backend B1 |
| T4 | Proxy environment được phép | Upstream B2:port | Cùng điều kiện T3 | Khác biệt giữa B1/B2 |
| T5 | Client C | T1 lặp theo cửa sổ thời gian/load | Giữ điều kiện, có trace ID | Intermittent, pool/health/affinity |
| T6 | Chỉ khi có telemetry | Request thực qua P đến Bn | Không tạo request khác | Gắn HTTP/gRPC status với upstream và retry attempts |

**Lưu ý:** T3/T4 thường không thể giữ hoàn toàn giống T1 vì TLS scheme, source identity và headers được thiết kế thay đổi ở proxy. Đây là tính chất cần ghi, không phải lý do bỏ đối chứng.

### 17.1. Bảng ghi dữ kiện từng lần thử

~~~text
Thời điểm: ...
Test ID: T1/T2/T3/T4...
Nguồn và network namespace, source IP: ...
Client library/version và proxy environment/policy: ...
URL method path/query (đã che token): ...
DNS, IP kết nối, port, route: ...
TLS SNI/verify/mTLS, ALPN/HTTP version: ...
Request Host/authority và upstream path: ...
HTTP status, gRPC status, Location, response fingerprint: ...
curl exit code/stderr, DNS/TCP/TLS/TTFB/total: ...
Proxy route/cluster, upstream address, retry attempts: ...
Backend process/version, log/request ID: ...
Giới hạn tương đương với test khác: ...
~~~

Đừng dựa vào response body chứa dữ liệu khách hàng để so. Với endpoint thử nghiệm, có thể đối chiếu status, response size/hash an toàn, header version hoặc mã request ID được tổ chức cho phép.

## 18. Sáu tình huống chẩn đoán có lời giải

### Tình huống A — Backend trực tiếp 200, proxy trả 502 do TLS upstream

**Bối cảnh giả định:** Backend B1 nghe `https://backend.internal:8443`, có CA nội bộ. Kỹ sư từ bastion được phép dùng đúng upstream SNI/CA nhận HTTP 200; người dùng gọi `https://api.example.com` qua proxy lại nhận 502.

| Bằng chứng | Quan sát |
| --- | --- |
| Client→proxy TCP/TLS | Thành công |
| Proxy access/error log | 502; upstream TLS verify failure |
| Proxy upstream endpoint | B1:8443; SNI gửi là một tên sai theo config |
| Backend | Có TLS listener, không có HTTP request ứng với lần lỗi |
| Bastion→B1 với đúng SNI và CA | TLS verify OK, HTTP 200 |

**Nhận định:** Nghi vấn mạnh nằm ở **TLS proxy→backend**: proxy sử dụng SNI/CA/verification không tương thích với chứng chỉ backend. Bằng chứng direct 200 không phủ nhận điều này vì bastion và proxy có TLS config khác. Cần đối chiếu upstream SSL server_name, CA, mTLS và log hai đầu; sửa theo policy, không dùng `proxy_ssl_verify off`/`curl -k` để coi là khắc phục.

### Tình huống B — Proxy trả 504, direct backend 200 sau 8 giây

**Bối cảnh giả định:** Một API báo cáo tổng hợp xử lý trong 8 giây. Backend direct nhận `200` khi client cho thời gian chờ 15 giây; proxy có upstream response timeout 5 giây nên client nhận `504`.

**Bằng chứng:** Proxy connect time thấp, nhưng không nhận upstream response header trước mốc 5 giây; backend log cho thấy xử lý 8 giây rồi trả 200, có request ID đối chiếu.

**Nhận định:** Khác biệt **deadline/latency** giải thích hai kết quả. Không cần đoán route hay DNS hỏng khi TCP/TLS upstream đã thành công. Xem SLO nghiệp vụ, tối ưu handler/DB hoặc kiến trúc async; nếu timeout policy cần thay, đánh giá tác động lên connection pool và rollout có kiểm soát. Tăng timeout chưa chắc là sửa nguyên nhân chậm.

### Tình huống C — Một backend trong pool trả 500, direct vào backend khác 200

**Bối cảnh giả định:** LB phân phối giữa B1, B2, B3. Kỹ sư gọi direct B1 liên tục 200, nhưng người dùng qua LB có 1/3 request nhận 500. Access log proxy cho thấy lỗi đều chọn B3; B3 chạy revision khác và không đọc được cấu hình phụ thuộc.

**Nhận định:** Trục ưu tiên là **lệch trạng thái/phiên bản giữa replicas hoặc health check không bao phủ nghiệp vụ thật**, không phải “LB luôn hỏng”. Xác định backend được chọn theo trace ID, đối chiếu revision/config/health và tác vụ cần thiết; áp remediation theo quy trình. Không xóa B3 khỏi pool bằng tay khi chưa kiểm tra tác động hoặc policy của hệ thống.

### Tình huống D — Gọi direct thành công, qua proxy nhận 403

**Bối cảnh giả định:** Cùng GET `/v1/data` từ pod nội bộ đến backend trả 200, từ public URL qua API gateway trả `403 Forbidden`.

**Bằng chứng:** Gateway log ghi WAF/authz deny trước khi có upstream attempt; backend không có request tương ứng. Policy gateway yêu cầu token/scope hoặc chặn một nhóm source.

**Nhận định:** Proxy đang **chủ động áp chính sách**; `403` không chứng minh backend lỗi và cũng chưa chứng minh policy cấu hình sai. Cần xem yêu cầu quyền và request thực (method/path/headers đã làm sạch), đánh giá đó là deny mong đợi hay rule sai; không tự bỏ WAF/auth để phép thử trả 200.

### Tình huống E — Ingress rewrite path sai, backend direct trả 200 cho path đúng

**Bối cảnh giả định:** Client gọi `https://api.example.com/store/items/7`. Backend được thiết kế nhận `/v1/items/7`. Proxy rewrite nhầm thành `/items/7` nên backend trả 404. Kỹ sư direct `/v1/items/7` nhận 200.

**Bằng chứng:** Proxy log ghi request external `/store/items/7`, upstream URI `/items/7`; backend access log ghi 404 cho `/items/7`. Các phép thử với `/v1/items/7` trả 200 khi cùng auth context.

**Nhận định:** Đã khoanh được **rewrite/routing policy sai** trước backend, không phải backend không có route hợp lệ. Cần xác nhận contract path mapping và sửa có kiểm thử regression cho query encoding, trailing slash và method; không mở thêm endpoint public theo phỏng đoán.

### Tình huống F — gRPC unary tốt trực tiếp, stream lỗi sau một phút qua proxy

**Bối cảnh giả định:** gRPC client gọi thẳng backend trong mạng lab thành công với stream dài; qua ingress, stream dừng gần đúng 60 giây dù các unary RPC vẫn tốt.

**Bằng chứng:** Ingress có idle/max stream duration gần 60 giây; proxy log ghi stream timeout/reset và backend vẫn chạy. TLS/ALPN `h2` đúng; backend không báo lỗi nghiệp vụ.

**Nhận định:** Nghi vấn ưu tiên là **giới hạn timeout/stream handling của proxy**, không phải không chung TLS cipher hoặc DNS. Cần so phương thức stream, keepalive/flow-control, deadline client, ingress timeout và log hai đầu; thay đổi nếu thiết kế streaming yêu cầu và đã được đánh giá, không bật keepalive dày hoặc timeout vô hạn một cách tùy tiện.

### Tình huống G — Public URL trả 301 sai scheme vì TLS termination

**Bối cảnh giả định:** Client đã dùng `https://api.example.com/portal` nhưng proxy→backend là HTTP; backend luôn trả `301 Location: https://api.example.com/portal` vì nó nghĩ inbound scheme là HTTP, gây redirect loop.

**Bằng chứng:** Mỗi request client qua proxy đều nhận 301 về cùng URL; backend log ghi scheme HTTP và chưa nhận đúng metadata trusted proxy; trực tiếp backend với URL HTTP cũng bị redirect.

**Nhận định:** Gốc nghi vấn là **URL generation/HTTPS enforcement không hiểu external scheme**. Phải xác minh TLS termination, `Forwarded`/`X-Forwarded-Proto`, trusted proxy chain và nơi thực hiện canonical redirect; không tin headers do client tùy ý gửi hoặc tắt HTTPS.

### Tình huống H — Proxy 200 từ cache, backend direct trả 503

**Bối cảnh giả định:** CDN/proxy trả 200 cho GET của người dùng từ bản cache còn hợp lệ theo policy, trong khi backend gốc hiện trả 503 vì maintenance.

**Bằng chứng:** Proxy log/cache metrics xác nhận cache HIT; không có upstream attempt cho request 200; direct backend trả 503 đúng thời điểm. Response có thông tin cache tuổi/phiên bản phù hợp.

**Nhận định:** Hai kết quả không mâu thuẫn: proxy phục vụ **cached response** còn backend đang lỗi. Phải xác định freshness, stale-while-revalidate/stale-if-error policy, tác động nghiệp vụ và khả năng dữ liệu stale. Không dùng 200 từ CDN để tuyên bố backend khỏe hoặc purge cache toàn cục thiếu đánh giá.

## 19. Những sai lầm chẩn đoán phải tránh

1. **So hai endpoint khác chức năng:** `/health` direct 200 không chứng minh `/orders` qua proxy tốt.
2. **Đổi scheme/hostname/port/path đồng thời:** Không biết biến nào gây lỗi.
3. **Gọi HTTPS qua IP rồi bỏ SNI:** Có thể trúng virtual host hoặc certificate khác.
4. **Chỉ xem HTTP status mà bỏ nguồn tạo phản hồi:** 503 do backend và 503 do “no healthy upstream” có nguyên nhân khác.
5. **Xem direct từ laptop là đường proxy→backend:** ACL, DNS, source IP, mTLS và network namespace thường khác.
6. **Bỏ qua request rewrite:** Proxy dùng `/store/v1` nhưng backend nhận `/v1`; direct phải đối chiếu đúng URI đã rewrite.
7. **Cho rằng TCP frontend 443 thành công thì upstream TLS cũng tốt:** Hai handshake độc lập.
8. **Cho rằng một backend 200 nghĩa mọi replica khỏe:** LB có thể chọn nhiều backend và dùng retry/affinity.
9. **Coi không thấy upstream access log là backend không nhận gói:** TLS hoặc connection có thể thất bại trước HTTP log, và logging có thể bị lọc.
10. **Gộp gRPC với REST:** HTTP 200 chưa đủ khi `grpc-status` lỗi; stream còn bị proxy timeouts/flow control.
11. **Dùng curl -k, trust-all-proxies, mở firewall hoặc tắt mTLS để “chữa”:** Làm thay đổi bảo mật và che nguyên nhân.
12. **Không xem cache/retry:** Proxy 200 có thể từ cache, hoặc từ lần thử backend thứ hai sau khi lần đầu lỗi.
13. **Tăng tất cả timeout:** Có thể đẩy nghẽn sang connection pool, không sửa backend xử lý chậm.
14. **Đọc nhầm log timing/units:** Các biến timing của curl và từng proxy có semantics khác nhau; phải đọc đúng công cụ.
15. **Lấy một mẫu đo làm kết luận cho lỗi gián đoạn:** Cần thời điểm lỗi, selected backend, config revision và sample đủ.

## 20. Quy trình ra quyết định nhanh

~~~text
Ứng dụng lỗi khi gọi qua proxy/LB
                 |
                 v
  Xác định URL/method, client, DNS/IP, scheme/proxy policy
                 |
                 v
  Client có tới proxy và nhận HTTP response không?
      | Không → DNS, routing, TCP, TLS front-end, WAF/L4
      | Có
      v
  Response do proxy tạo hay backend trả?
      | Proxy tạo → auth/WAF/cache/route/health/timeouts
      | Upstream có tham gia
      v
  Proxy chọn upstream IP:port nào, request được rewrite gì?
      | Chưa biết → access/error logs, request ID, selected pool
      | Đã biết
      v
  TCP/TLS P→B có hoàn tất với đúng SNI/CA/mTLS?
      | Không → route, listener, firewall, cert/trust, policy
      | Có
      v
  Backend nhận đúng Host/path/method/auth và trả status gì?
      | Không nhận → proxy path/stream buffering/timing
      | Trả lỗi → backend/app/dependency hoặc contract khác
      | Trả tốt nhưng client lỗi → proxy transform/cache/retry,
                                 downstream/TLS/HTTP version
                 |
                 v
  So T1–T4 giữ các biến đã xác minh, ghi giới hạn tương đương
~~~

### Quy trình tám bước có thể lặp lại

1. **Chốt request thất bại:** client/runtime, URL/method/path, auth state đã che dữ liệu nhạy cảm, thời điểm, HTTP/gRPC status, request ID và phạm vi ảnh hưởng.
2. **Vẽ hai chặng mạng:** Điểm terminate TLS, proxy mode L4/L7, forward proxy hay reverse proxy, DNS/IP/route/port/SNI cho từng chặng.
3. **Đo baseline từ client:** `curl`/client telemetry giữ nguyên hostname, ghi peer IP, TCP/TLS/HTTP, header/latency và exit code; không tự tắt proxy bắt buộc.
4. **Truy request ở proxy:** Đã nhận request chưa? Tạo status hay upstream trả? Route/cluster/backend/IP nào, health và retry attempts?
5. **Đo đúng chặng upstream:** Từ context được phép, cùng path đã rewrite, Host/SNI/protocol/trust theo hợp đồng upstream; nếu khác process proxy thật, ghi giới hạn.
6. **Ghép backend log và capture khi cần:** Server có nhận TCP/TLS/HTTP không, trả status/bytes/latency nào, có khác revision hoặc resource pressure?
7. **Chọn giả thuyết phân biệt:** Ví dụ sai upstream TLS SNI, sai backend port, health mismatch, path rewrite, policy deny, response timeout hoặc cache. Thiết kế phép thử chỉ thay một biến.
8. **Báo cáo và kiểm chứng sau sửa:** Đo lại cả đường via proxy **và** direct backend cùng thao tác an toàn; xác minh tác động nghiệp vụ, không chỉ một lệnh curl trả 200.

## 21. Mẫu báo cáo kỹ thuật để bàn giao

~~~text
Mô tả sự cố và tác động: ...
Thời gian/múi giờ; tần suất; node/site/user cohort: ...
Client app/runtime và proxy policy/forward proxy: ...
Public URL, method, path/query đã che bí mật: ...
DNS và peer IP thực, source IP, TCP/TLS status, ALPN/HTTP version: ...
Reverse proxy/LB mode: L4/L7, terminate/re-encrypt/passthrough: ...
Proxy route/virtual host, cluster/pool, instance/revision: ...
Upstream contract: scheme, address:port, Host/authority, SNI, CA/mTLS: ...
Rewrite path/query/header và identity propagation: ...
T1 client→proxy: status, body summary, timings, request ID: ...
T2 cố định frontend IP nếu cần: status, IP, differences: ...
T3 proxy context→B1: endpoint, status, limitations: ...
T4 proxy context→B2: endpoint, status, limitations: ...
Proxy upstream_addr/status/attempts/timings/health/cache: ...
Backend access/error log: có request? status? latency? ...
Packet capture hai đầu (nếu cần): SYN/SYN-ACK/TLS/RST: ...
HTTP redirect/Location hoặc gRPC trailers nếu liên quan: ...
Bằng chứng đã xác minh và mức chắc chắn: ...
Điều chưa tương đương/chưa kiểm chứng: ...
Giả thuyết ưu tiên, phép thử tiếp theo, đội phụ trách và rollback: ...
~~~

Khi thu thập, **không ghi mật khẩu, API key, session token, Cookie/Set-Cookie, client certificate private key hoặc nguyên dữ liệu người dùng** vào ticket. Cũng không sao chép raw `docker inspect`, toàn bộ environment, HAR/pcap hay tracing nhạy cảm nếu không được cấp quyền. Chỉ trích metadata phục vụ điều tra; đảm bảo log và phép thử nằm trong scope được tổ chức cho phép.

## 22. Tự kiểm tra

**Câu 1.** `curl http://203.0.113.20:8080/health` từ backend host trả 200, còn public URL qua LB trả 502. Có đủ kết luận LB lỗi?

**Đáp án:** Chưa. Hai request khác source, scheme, Host, đường mạng và TLS. Cần upstream endpoint thực, logs proxy, route/port/TLS P→B và phép đối chứng phù hợp.

**Câu 2.** Khi gọi HTTPS bằng IP, chỉ thêm `-H 'Host: api.example.com'` có bảo đảm tái hiện đúng request SNI bằng hostname không?

**Đáp án:** Không. SNI và hostname verification gắn với TLS URL/config. Để thử một IP cụ thể mà vẫn giữ hostname logic trong đường curl trực tiếp, dùng `--resolve` với URL hostname.

**Câu 3.** Proxy trả 403 nhưng backend không có access log. Nên kiểm tra gì?

**Đáp án:** Proxy/WAF/authz policy và upstream attempt. 403 có thể do proxy tạo đúng chính sách, không chứng minh backend từ chối hoặc lỗi.

**Câu 4.** Backend trả 200 sau 8 giây, proxy hết hạn chờ header ở giây thứ 5 và trả 504. Mâu thuẫn không?

**Đáp án:** Không. Direct và via proxy dùng deadline khác nhau. Cần so request ID, upstream timing, SLO và nguyên nhân backend chậm; không tự tăng timeout.

**Câu 5.** LB pool có B1 tốt, B2 xấu. Một phép thử direct B1 có đại diện toàn pool?

**Đáp án:** Không. Phải xác định selected backend cho request thất bại, health check, affinity, retry và revision từng instance.

**Câu 6.** Client kết nối TLS 1.3 với proxy thành công. Có chứng minh HTTPS từ proxy tới backend cũng dùng TLS 1.3?

**Đáp án:** Không. Hai chặng TLS độc lập. Proxy→backend có thể dùng TLS 1.2, CA nội bộ, SNI khác hoặc mTLS.

**Câu 7.** Proxy trả 404 cho `/store/items/7`, backend direct `/v1/items/7` trả 200. Hướng nghi vấn?

**Đáp án:** Path routing/rewrite giữa frontend và backend. Xem upstream URI thực và backend access log trước khi sửa endpoint.

**Câu 8.** gRPC gọi qua proxy có HTTP/2 status 200 nhưng client báo RPC thất bại. Vì sao?

**Đáp án:** gRPC status/trailers có thể khác 0 hoặc stream/proxy có lỗi. Cần đọc `grpc-status`, HTTP/2, trailers và log RPC, không chỉ HTTP status.

**Câu 9.** Direct từ một debug pod tới Pod IP tốt, còn qua Service VIP lỗi. Có thể kết luận DNS sai?

**Đáp án:** Chưa. Service routing, EndpointSlice, readiness, targetPort, CNI/NetworkPolicy hoặc LB policy khác đường direct. Cần so cả tên Service, IP thực, endpoints và rule.

**Câu 10.** Proxy trả 200 nhưng backend direct đang 503, nguyên nhân có thể là gì?

**Đáp án:** Proxy có thể phục vụ cache, retry sang instance khác hoặc trả health riêng. Đọc cache hit, upstream attempts/addr và trạng thái backend trước khi kết luận.

**Câu 11.** Proxy nhìn thấy IP nguồn khác IP của người dùng. Có phải lỗi?

**Đáp án:** Không nhất thiết. NAT/reverse proxy thay source IP; backend có thể xem IP proxy. Nếu cần danh tính client, dùng proxy metadata như `Forwarded/X-Forwarded-For` chỉ theo trusted proxy chain đã chuẩn hóa.

**Câu 12.** Gọi thẳng backend không thành công do yêu cầu mTLS client certificate; proxy lại hoạt động. Có chứng minh backend không khỏe?

**Đáp án:** Không. Direct test thiếu identity cần thiết theo thiết kế. Cần log upstream mTLS của proxy và credential thử nghiệm được quản lý, không copy private key ra máy cá nhân.

**Câu 13.** Một unary gRPC RPC tốt nhưng bidi stream lỗi sau 60 giây qua ingress. Nên xem gì?

**Đáp án:** Stream/idle timeout, deadline, gRPC HTTP/2 flow control, keepalive, trailers/reset và log ingress/backend, không chỉ DNS hoặc khả năng TLS handshake ban đầu.

**Câu 14.** `curl --resolve` ở client có luôn bắt proxy doanh nghiệp kết nối tới IP được ép không?

**Đáp án:** Không. Forward proxy có thể tự phân giải/chọn đích. Phải xác nhận đường proxy và peer thực; không tự bỏ chính sách proxy bắt buộc.

**Câu 15.** Một request client có upstream_status gồm nhiều giá trị và cuối cùng 200. Điều đó gợi ý gì?

**Đáp án:** Có thể proxy đã retry hoặc thử nhiều upstream attempts. Cần ghép từng upstream address/status/timing để biết lỗi ban đầu, tránh kết luận toàn pool tốt chỉ nhờ 200 cuối.

**Câu 16.** Nếu HTTP/3 qua proxy lỗi nhưng HTTP/2 tốt, một lệnh thử TCP 443 thành công có giải quyết nghi vấn không?

**Đáp án:** Không. HTTP/3 đi qua QUIC/UDP 443; cần kiểm tra UDP path, QUIC listener, edge config và protocol thật đã thương lượng.

**Bài thực hành cuối bài:** Trong môi trường lab hoặc dịch vụ thử nghiệm được phép, dựng mô hình **một reverse proxy và ít nhất hai backends** (có thể dùng mô phỏng hoặc log đã làm sạch). Chọn một GET endpoint an toàn, ghi baseline qua frontend và direct từng backend; giữ hostname/SNI/Host và path theo hợp đồng của mỗi chặng. Tạo hoặc phân tích ba lỗi giả định: (1) upstream port/SNI sai tạo 502, (2) một backend chậm gây 504 qua proxy nhưng direct hoàn tất muộn, (3) một backend trả 500 trong pool còn backend khác trả 200. Với mỗi tình huống, lập bảng **T1–T4, selected upstream, status/latency, log/capture** và chỉ ra **bước đầu tiên hai đường khác nhau**. Kết luận đạt yêu cầu khi phân biệt được **sự khác biệt do chính sách/proxy**, **lỗi riêng backend**, **lỗi đường proxy→backend**, **sự không tương đương của phép thử** và **những điều vẫn cần xác minh**, không cần tắt TLS, bỏ WAF hoặc thay cấu hình sản xuất theo phỏng đoán.
