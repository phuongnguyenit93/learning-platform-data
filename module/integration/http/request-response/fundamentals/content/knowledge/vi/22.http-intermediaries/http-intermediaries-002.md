# API gateway, cân bằng tải và định tuyến theo host hoặc path

Khi ứng dụng chỉ có một server, một HTTP client thường kết nối với một tên miền, gửi request và đọc response. Nhưng một nền tảng thực tế có thể có hàng chục dịch vụ: quản lý đơn hàng, khách hàng, thanh toán, tệp tĩnh và báo cáo. Người dùng vẫn muốn gọi các URL dễ hiểu như `https://api.example/v1/orders/42` hoặc `https://static.example/assets/logo.svg`, thay vì phải biết địa chỉ IP, port và tình trạng của từng backend.

**API gateway** và **load balancer** là hai cơ chế quan trọng để giải quyết bài toán đó. Gateway thường cung cấp điểm vào API và thực thi các chính sách chung; load balancer chọn một trong những backend có thể phục vụ request hoặc kết nối. Ở tầng HTTP, các thành phần này có thể định tuyến theo **host/authority**, **path**, method và nhiều điều kiện khác. Nhưng định tuyến đúng không đơn giản là kiểm tra `path.startsWith("/api")`: còn phải xét HTTP version, URI encoding, proxy trust, rewrite, trạng thái backend, credentials và khả năng retry an toàn.

Bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Chúng ta sẽ nối kiến thức URL, method, status code, header, body, phiên bản giao thức và kết nối với việc phân tích redirect, content negotiation, cache và các lỗi truyền tải trong một hệ thống có nhiều dịch vụ.

Sau bài học, bạn có thể:

- Phân biệt API gateway, reverse proxy, ingress, load balancer **L4** và **L7** theo chức năng.
- Đọc đường đi của request/response từ public URL tới virtual host, route, upstream pool và backend.
- Giải thích cách so khớp **Host/`:authority`** và **path prefix**, thứ tự ưu tiên, fallback, rewrite và canonical URL.
- Mô tả các thuật toán cân bằng tải, health check, service discovery, sticky sessions và graceful draining.
- Giải thích tác động của gateway lên authentication, authorization, quota, rate limiting, CORS, cache, compression và tracing.
- Phân tích `400`, `404`, `421`, `429`, `502`, `503` và `504` theo từng chặng.
- Nhận diện các lỗi bảo mật do host/path không nhất quán, `Forwarded` giả mạo, retry POST, request smuggling hoặc cache trộn tài khoản.
- Xây một ví dụ định tuyến trong Java 11 **không thực hiện kết nối mạng** để phân biệt chọn route với xử lý HTTP thực tế.

## 1. API gateway, reverse proxy và load balancer: giao nhau ở đâu?

Trước tiên cần phân biệt **vai trò** với **sản phẩm triển khai**. Một tiến trình phần mềm có thể kiêm nhiều vai trò; không có quy tắc nói “đã là gateway thì không thể cân bằng tải”.

| Thành phần | Chức năng trọng tâm | Có nhất thiết đọc HTTP method/path? |
|---|---|---|
| **Reverse proxy** | Nhận request ở địa chỉ công khai rồi tạo/chuyển request tới upstream | Thường có, nếu hoạt động ở tầng HTTP |
| **API gateway** | Điểm vào API; routing kèm xác thực, quota, phiên bản, policy, quan sát và đôi khi biến đổi giao diện | Thường có |
| **Load balancer L4** | Phân phối kết nối/luồng ở tầng transport dựa trên địa chỉ, port, giao thức và trạng thái đích | **Không nhất thiết** |
| **Load balancer L7** | Phân phối request HTTP theo host, path, header, method hoặc điều kiện được cấu hình | Có |
| **Ingress / edge gateway** | Điểm vào dịch vụ trong hạ tầng; có thể thực hiện TLS, virtual hosting, routing | Phụ thuộc triển khai |
| **Service mesh proxy** | Proxy inbound/outbound giữa các service với policy, balancing, observability | Thường có khả năng HTTP-aware |
| **CDN / edge cache** | Phục vụ nội dung gần client và cache hợp lệ; có thể chuyển request tới origin | Có thể kiêm reverse proxy/gateway |

**API gateway không đồng nghĩa với “load balancer có thêm vài header”.** Gateway thường gánh **hợp đồng API**: ai được phép gọi, định dạng gì, mức quota nào, endpoint nào thuộc phiên bản nào. Trong khi đó một load balancer có thể chỉ chọn một backend trong một pool mà không can thiệp contract ứng dụng.

### 1.1. Mô hình kết hợp

~~~mermaid
flowchart LR
    C["Client"] --> E["Edge / TLS"]
    E --> G["API gateway"]
    G -->|"Host + path route"| R{"Pool được chọn"}
    R --> O1["orders-1"]
    R --> O2["orders-2"]
    R --> U1["users-1"]
    R --> U2["users-2"]
~~~

Trong sơ đồ, gateway **chọn nhóm dịch vụ** bằng route; một load-balancing policy **chọn instance** trong nhóm đó. Ví dụ:

~~~text
Host: api.example
Path: /v1/orders/42
    → route: orders-api
    → pool: orders
    → instance: orders-2
~~~

Đây là **hai quyết định khác nhau**: *gửi tới dịch vụ nào* và *gửi tới bản sao nào*. Việc chọn đúng instance không cứu được một request đã bị route nhầm sang dịch vụ khác.

### 1.2. Reverse proxy và forward proxy

Gateway ở public edge thông thường đóng vai **reverse proxy**. Ngược lại, **forward proxy** đại diện cho phía client khi truy cập tài nguyên ngoài mạng, thường được client cấu hình riêng.

~~~text
Forward proxy:
  Client → proxy của mạng client → website đích

Reverse proxy / API gateway:
  Client → địa chỉ công khai của dịch vụ → backend nội bộ
~~~

Chúng có thể cùng xuất hiện trong một hành trình. Một HTTP client trong mạng doanh nghiệp có thể đi qua forward proxy của công ty rồi đến API gateway công khai. Đừng suy luận loại proxy chỉ từ việc có thêm một hop.

## 2. Đường đi của một HTTP request trong kiến trúc nhiều dịch vụ

Giả sử hệ thống công bố:

~~~text
https://api.example/v1/orders/42?view=summary
~~~

Gateway nhận request và dùng bảng route minh họa:

| Public host | Path condition | Route | Upstream pool |
|---|---|---|---|
| `api.example` | `/v1/orders` và các segment con | `orders-route` | `orders-service` |
| `api.example` | `/v1/users` và các segment con | `users-route` | `users-service` |
| `api.example` | `/v1/reports` và các segment con | `reports-route` | `reports-service` |
| `static.example` | `/assets` và các segment con | `assets-route` | `static-service` |
| Host không được chấp nhận | Bất kỳ | **Reject** | Không chọn upstream |

Một vòng đời hợp lý:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant B as Orders instance
    C->>G: GET /v1/orders/42?view=summary
    Note over G: Kiểm tra authority, route, policy
    Note over G: Chọn orders-service + healthy instance
    G->>B: GET /orders/42?view=summary
    B-->>G: 200 + JSON
    Note over G: Kiểm tra/biến đổi header nếu cần
    G-->>C: 200 + JSON
~~~

Ở đây, gateway đã **rewrite path** từ `/v1/orders/42` thành `/orders/42` theo một hợp đồng upstream giả định. Gateway không bắt buộc phải rewrite: có hệ thống giữ nguyên toàn bộ path và backend tự hiểu tiền tố `/v1`.

### 2.1. Một request logic, nhiều hop

Trong trao đổi trên:

- Client ↔ gateway là **một hop HTTP**.
- Gateway ↔ backend là **một hop HTTP khác**.
- Hai hop có thể dùng HTTP/2 và HTTP/1.1 khác nhau, TLS policy khác nhau và connection pools khác nhau.
- Client thấy URL **công khai**; backend có thể thấy path/authority đã được gateway biến đổi.
- Response mà client nhận có thể do backend, gateway hoặc cache hợp lệ tạo ra.

Gateway không thể đơn giản copy byte của socket inbound sang socket outbound nếu có protocol conversion, TLS termination, chunked framing, rewriting hoặc response transformation.

### 2.2. Phân biệt request đi qua gateway với redirect

Khi gateway forward `GET /v1/orders/42` sang backend, client **không nhận một status redirect**. Ngược lại, nếu server trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders/42
Content-Length: 0

~~~

thì client nhận `308` và có thể tạo **request mới** theo redirect policy. `Location` là một hướng dẫn ở response, không phải bản mô tả upstream mà gateway đã chọn trong nội bộ.

## 3. Cân bằng tải L4 và L7: chọn connection hay chọn HTTP request?

### 3.1. Load balancer lớp 4

Một load balancer **L4** có thể phân phối kết nối TCP hoặc luồng transport dựa trên source/destination address, port và trạng thái backend, **không cần hiểu HTTP path**.

~~~text
TCP client:52344 → public-api:443
    → chọn backend endpoint A
    → chuyển transport traffic theo kiến trúc L4
~~~

Nếu load balancer không kết thúc HTTP hoặc TLS, nó **không thể mặc nhiên nhìn thấy** `GET /v1/orders` hoặc `Host` trong request HTTPS đã mã hóa. Do đó, đừng cấu hình “route `/v1/users` ở một bộ cân bằng tải thuần L4” nếu nó không có khả năng L7 hoặc TLS/HTTP inspection.

Một số thiết bị có thể dùng thông tin tầng TLS, chẳng hạn SNI khi thấy được, để định tuyến trước khi giải mã HTTP. Tuy nhiên, **SNI không giống HTTP `Host`** và không chứa path. Khả năng quan sát SNI còn phụ thuộc cách triển khai TLS và các cơ chế bảo vệ metadata.

### 3.2. Load balancer lớp 7

Một bộ cân bằng tải **L7** hiểu được HTTP request sau khi kết nối/giao thức được xử lý. Nó có thể chọn upstream theo:

- `Host` hoặc `:authority`.
- Path prefix như `/v1/orders`.
- Method như `GET` hay `POST`, khi chính sách yêu cầu.
- Một số field hoặc query parameters đã được parse và cho phép trong cấu hình.
- Cookie/session affinity, policy rollout hoặc các metadata đáng tin.

**Càng nhiều tín hiệu dùng cho routing, càng cần nhất quán parser và trust boundary.** Đừng để một tầng route theo raw path, tầng auth theo decoded path và backend theo một dạng path chuẩn hóa khác.

### 3.3. Multiplexing ảnh hưởng cách chọn instance

Trong HTTP/2 và HTTP/3, một kết nối có thể mang **nhiều stream HTTP**. Nếu muốn routing từng request tới các upstream khác nhau, một thành phần L7 phải đọc đúng field block và chọn route **cho từng stream/request**, không coi “một kết nối = một tài nguyên hoặc một endpoint nghiệp vụ”.

Một thiết bị L4 chọn backend theo kết nối không có khả năng tự phân phối các stream HTTP/2 đã mã hóa tới nhiều service theo path. Đây là lý do cần xác định tầng hoạt động trước khi so sánh chiến lược cân bằng tải.

## 4. Định tuyến theo host: public authority và virtual hosting

**Host routing** chọn dịch vụ theo tên/authority mà client yêu cầu. Ví dụ:

~~~http
GET /login HTTP/1.1
Host: accounts.example
Accept: text/html

~~~

và:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Accept: application/json

~~~

Hai request có thể đến **cùng một địa chỉ IP/edge**, nhưng gateway route tới các upstream khác nhau. Đây là nền tảng của **name-based virtual hosting**.

### 4.1. `Host` của HTTP/1.1

Trong HTTP/1.1, `Host` là request field quan trọng để xác định authority. Một request thiếu `Host` hoặc có nhiều field line `Host` không hợp lệ cần được xử lý theo quy tắc HTTP/1.1, không chọn ngẫu nhiên dòng đầu/cuối.

~~~http
GET /v1/orders HTTP/1.1
Host: api.example

~~~

Giá trị có thể có **port**:

~~~http
Host: api.example:8443
~~~

Gateway phải có **quy tắc match authority** rõ ràng, bao gồm scheme, host, port và các trường hợp IPv6 literal khi được hỗ trợ. Host name được xử lý không phân biệt chữ hoa–thường theo DNS/URI semantics thích hợp, nhưng không có nghĩa mọi byte của request-target hoặc toàn bộ header values đều không phân biệt hoa–thường.

### 4.2. `:authority` của HTTP/2 và HTTP/3

Trong HTTP/2/3, thông tin request target được biểu diễn qua các **pseudo-headers**. Một field block logic có thể như:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42?view=summary
accept: application/json
~~~

Gateway chuyển H2/H3 sang HTTP/1.1 phải tạo request-target và `Host` hợp lệ cho hop đầu ra. Nếu có cả thông tin authority ở nhiều chỗ, phải tuân thủ quy tắc nhất quán của giao thức; không ưu tiên tùy hứng một giá trị mâu thuẫn.

### 4.3. TLS SNI và HTTP authority

| Tín hiệu | Được sử dụng ở tầng nào? | Có thể quyết định điều gì? |
|---|---|---|
| DNS | Phân giải hostname | Địa chỉ public endpoint mà client kết nối |
| TLS SNI (khi có) | TLS handshake | Chọn TLS context/chứng thư hoặc hỗ trợ định tuyến ở edge |
| HTTP/1.1 `Host` | HTTP request | Target authority và virtual host |
| HTTP/2/3 `:authority` | HTTP request field block | Authority của request |
| Upstream pool | Cấu hình gateway | Endpoint nội bộ được chọn để kết nối |

**SNI không thay thế Host/`:authority`**. Một connection TLS có thể được tái sử dụng cho nhiều request HTTP/2 phù hợp với quy tắc origin coalescing; gateway không nên giả định mọi request trên connection đều có authority giống SNI ban đầu. Cần kiểm tra xem server có quyền xử lý origin được yêu cầu và phản hồi đúng khi không phù hợp.

### 4.4. Không tạo URL công khai từ Host không tin cậy

Một anti-pattern:

~~~text
resetPasswordLink = "https://" + request.headers["Host"] + "/reset?token=..."
~~~

Nếu gateway/app chấp nhận `Host: attacker.example` không được phép, attacker có thể thao túng link đặt lại mật khẩu hoặc `Location` redirect. Giải pháp là allowlist public host, mapping tenant đã xác thực, cấu hình canonical base URL và kiểm chứng toàn bộ authority.

### 4.5. Exact host, wildcard và default host

Một bảng route minh họa:

| Host rule | Kết quả |
|---|---|
| Exact `api.example` | `api-gateway-service` |
| Exact `admin.example` | `admin-service`, yêu cầu policy chặt |
| Wildcard `*.tenant.example` | Chọn tenant sau khi xác thực domain được cấp |
| Không match | Trả lỗi hoặc default backend đã được xác định rõ |

Không giả định mọi proxy tự ưu tiên **exact > wildcard > default** giống nhau trong mọi cấu hình. Nhiều sản phẩm có hệ thống priority riêng. Cần **chỉ định và kiểm thử** thứ tự match, nhất là nơi có wildcard bao phủ host nhạy cảm.

## 5. Định tuyến theo path: prefix, exact, segment và thứ tự ưu tiên

Path routing dùng phần đường dẫn của URI để chọn API. Ví dụ với host `api.example`:

~~~text
/v1/orders/42      → orders-service
/v1/users/12       → users-service
/v1/reports/daily  → reports-service
~~~

Nhìn có vẻ đơn giản nhưng **match theo chuỗi ký tự** có thể khác **match theo segment đường dẫn**.

### 5.1. Vì sao `startsWith("/api")` không đủ?

| Path | Có nên match route prefix `/api` theo segment không? |
|---|---|
| `/api` | Có |
| `/api/orders` | Có |
| `/apis` | **Không** |
| `/api-v2` | **Không** |
| `/Api/orders` | Phụ thuộc quy tắc case/path do ứng dụng định nghĩa |
| `/api%2Forders` | **Không thể đoán** nếu chưa xác định cách percent-encoding được xử lý |

Nếu chỉ dùng `path.startsWith("/api")`, `/apis` cũng bị route tới API. Một chính sách prefix theo **ranh giới segment** thường yêu cầu path bằng đúng prefix hoặc có dấu `/` ngay sau prefix.

Không phải mọi proxy mặc định dùng segment-prefix matching. Cần cấu hình rõ cách match và kiểm thử với sản phẩm đang dùng.

### 5.2. Exact path và prefix path

~~~text
Exact:
  /health        → health-handler

Segment prefix:
  /v1/orders     → orders-service
  /v1/users      → users-service

Fallback:
  không match    → 404 hoặc fallback được cấu hình
~~~

**Exact match** hữu ích cho health check, static route hoặc endpoint cụ thể. **Prefix match** hữu ích cho nhóm tài nguyên. Nếu vừa có `/v1` vừa có `/v1/orders`, phải xác định route nào thắng khi đều match.

### 5.3. Route priority và longest-prefix

Ví dụ:

| Thứ tự cấu hình | Route condition | Upstream |
|---|---|---|
| 1 | `/v1/orders/admin` | `orders-admin` |
| 2 | `/v1/orders` | `orders` |
| 3 | `/v1` | `legacy-api` |

Một chính sách có thể chọn **prefix cụ thể nhất** (*longest matching prefix*). Một sản phẩm khác có thể dùng **priority**, **first-match** hoặc bộ quy tắc chi tiết hơn. Đừng để cấu hình route phụ thuộc vào một assumption chưa được tài liệu hóa.

Quy trình rõ ràng thường là:

1. Xác định virtual host phù hợp.
2. Liệt kê các path rules match theo cách normalize đã định nghĩa.
3. Áp dụng thứ tự/priority được công bố.
4. Chọn route và các policy của route đó.
5. Chọn upstream pool rồi instance.

Nếu không match, hệ thống nên có **fallback tường minh**: `404`, error JSON, static fallback hoặc route mặc định đã cho phép. Không nên chuyển tùy tiện mọi path không biết tới backend có quyền cao nhất.

### 5.4. Query string có quyết định path route không?

URI:

~~~text
https://api.example/v1/orders?status=pending&page=2
~~~

Có path `/v1/orders` và query `status=pending&page=2`. Một route **chỉ dựa trên path** không được coi `?status=pending` là một phần của path prefix. Một số gateway **có khả năng** route theo query, nhưng phải được cấu hình rõ và parse/canonicalize đúng.

Nếu route theo query, cần thống nhất xử lý tên tham số lặp, thứ tự, percent-encoding và trường hợp rỗng. Không tự chuyển một query parameter thành quyền truy cập.

## 6. URL normalization và path security: cùng một request, nhiều cách biểu diễn

Các tầng HTTP có thể nhìn khác nhau vào cùng một URI nếu parse không nhất quán. Những ví dụ cần test:

~~~text
/v1/orders/42
/v1/orders//42
/v1/orders/../admin
/v1/orders/%2e%2e/admin
/v1/orders/%2Fadmin
/v1/orders%2Fadmin
~~~

Ý nghĩa của các dạng này tùy chuẩn URI, quy tắc percent-decoding, cấu hình proxy, framework và route contract. **Không suy rằng tất cả đều tương đương hoặc đều khác nhau trong mọi hệ thống.**

### 6.1. Rủi ro nếu các tầng không đồng nhất

Giả sử:

- Gateway dùng raw path và quyết định `/public/%2e%2e/admin` thuộc route `/public`.
- Backend lại decode rồi normalize thành đường dẫn truy cập `/admin`.

Nếu gateway cho phép route public nhưng backend phục vụ tài nguyên admin, ranh giới phân quyền đã bị phá. Đây là một dạng **path confusion/routing bypass**.

Biện pháp:

1. Xác định **dạng URI canonical** được dùng cho routing, auth và cache; áp dụng nhất quán.
2. Dùng URI parser chuẩn và quy tắc percent-encoding được kiểm soát, không tự decode nhiều lần.
3. Không tự coi encoded slash `%2F` là dấu phân đoạn nếu contract không quy định.
4. Từ chối các dạng mơ hồ/nguy hiểm theo policy, đặc biệt khi gateway và upstream có parser khác nhau.
5. Test path dot-segment, dấu `//`, encoded characters, case sensitivity, trailing slash và Unicode.
6. Không chỉ bảo vệ route bằng một phép so khớp raw string trong khi backend dùng path đã normalize khác.

### 6.2. Host và path phải được kiểm tra **cùng nhau**

Một request tới `admin.example/v1/orders` khác với request tới `api.example/v1/orders`. Nếu gateway chỉ match path rồi route vào service nhạy cảm mà bỏ qua host, domain công khai bình thường có thể vô tình truy cập chức năng nội bộ.

**Route key thực tế thường là tổ hợp authority + path + policy**, không phải “một field bất kỳ được client gửi”. Kể cả sau khi chọn route, authorization vẫn phải kiểm tra principal, quyền và tenant.

## 7. Rewrite path: public API và đường dẫn của backend

Một gateway có thể công bố API ổn định nhưng backend chỉ biết đường dẫn nội bộ:

~~~http
GET /v1/orders/42?view=summary HTTP/1.1
Host: api.example
Accept: application/json

~~~

Sau khi chọn route, gateway có thể tạo request upstream:

~~~http
GET /orders/42?view=summary HTTP/1.1
Host: orders.internal
Accept: application/json

~~~

Đây là **ví dụ hợp đồng rewrite cụ thể**: bỏ tiền tố `/v1` và thay upstream authority. Không phải một quy tắc HTTP bắt buộc cho mọi API gateway.

### 7.1. Việc rewrite ảnh hưởng gì?

- **Backend routing:** backend phải nhận đúng path theo hợp đồng.
- **Request signature:** nếu chữ ký bao gồm path/host, việc rewrite cần có cơ chế xác thực phù hợp; không thể giả định signature của client vẫn hợp lệ.
- **Cache key:** gateway/cache có thể lưu theo public URI hoặc representation key khác; phải tránh trộn biến thể/tenant.
- **Logging:** nên ghi nhận URI public và upstream target theo cách có che dữ liệu nhạy cảm.
- **Redirect và link:** backend tạo absolute URL từ host nội bộ có thể khiến client bị điều hướng sai.
- **Cookie:** `Domain`/`Path` của `Set-Cookie` phải phù hợp URL browser nhìn thấy, không phải tùy tiện gắn tên backend.

### 7.2. Response Location phải dùng URI client có thể truy cập

Backend trả:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

Nếu gateway chuyển nguyên `Location` về browser, client có thể không truy cập được hostname nội bộ, hoặc nội bộ bị lộ. Thiết kế tốt nên để backend/gateway **tạo Location theo public API contract**:

~~~http
HTTP/1.1 201 Created
Location: https://api.example/v1/orders/42
Content-Length: 0

~~~

`201 Created` không phải lệnh tự động redirect; `Location` nhận diện tài nguyên mới tạo. Nếu backend muốn client **GET** một tài nguyên khác sau POST, hãy dùng redirect status phù hợp như `303 See Other` theo ngữ nghĩa HTTP.

### 7.3. Cookie scope và TLS termination

Browser chỉ biết public host `api.example`. Khi backend trả cookie session:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Gateway cần bảo đảm response đến browser có cookie attributes thích hợp. Nếu backend gắn `Domain=orders.internal`, browser ở `api.example` thường không chấp nhận cookie đó do phạm vi domain không phù hợp.

Với HTTPS kết thúc ở gateway rồi HTTP nội bộ tới backend, ứng dụng phải biết **public scheme** một cách tin cậy để không tạo redirect hạ cấp hoặc bỏ `Secure`. Đừng lấy `X-Forwarded-Proto` do client bên ngoài tự gửi làm bằng chứng.

## 8. Chọn instance trong upstream pool: các thuật toán cân bằng tải

Sau khi route được chọn, gateway/load balancer thường có **pool** gồm nhiều backend khỏe mạnh:

~~~text
Route orders-service
  ├─ orders-1:8080
  ├─ orders-2:8080
  └─ orders-3:8080
~~~

**Chọn dịch vụ** và **chọn instance** là hai bước. Có thể thực hiện trong cùng một proxy, nhưng cần hiểu độc lập để debug.

### 8.1. Round robin

Mỗi request hợp lệ được phân lần lượt cho các instance theo một chu trình.

~~~text
Request 1 → orders-1
Request 2 → orders-2
Request 3 → orders-3
Request 4 → orders-1
~~~

Ưu điểm: đơn giản, dễ quan sát khi backend tương đối đồng đều. Nhược điểm: không tự biết request nào tốn CPU/độ trễ hơn hoặc instance nào đang bận.

### 8.2. Weighted round robin

Khi instance có năng lực không đồng đều, có thể gán trọng số:

| Instance | Trọng số cấu hình |
|---|---:|
| `orders-1` | 3 |
| `orders-2` | 1 |

Một chính sách weighted balancing cố gắng phân phối tải theo tỷ lệ tương ứng, **không bảo đảm chính xác từng nhóm bốn request luôn ra 3–1**. Thuật toán cụ thể, trọng số động, readiness và việc kết nối lại có thể thay đổi phân phối thực tế.

### 8.3. Least connections / least requests

- **Least connections:** ưu tiên backend có ít kết nối đang mở theo cách đếm của bộ cân bằng tải.
- **Least requests:** ưu tiên backend có ít request đang thực hiện, đôi khi kết hợp trọng số.

Trong HTTP/2, một kết nối có thể chứa nhiều stream, nên **đếm connection không tương đương đếm request**. Với tác vụ dài, streaming hoặc gRPC, phải chọn metric phù hợp thay vì suy “ít connection tức ít tải”.

### 8.4. Hashing và consistent hashing

Một load balancer có thể chọn instance dựa trên một khóa được xác định, ví dụ session key hoặc object ID:

~~~text
hash(user-key) → chọn shard/instance theo cấu hình
~~~

*Consistent hashing* được dùng nhằm giảm số khóa phải chuyển vị trí khi pool thay đổi, tùy thuật toán triển khai. Nhưng hashing **không phải authentication**: client không được tự gửi `X-User-ID: admin` để được route vào phân vùng chứa dữ liệu admin.

### 8.5. Latency-aware và locality-aware policies

Một số hệ thống cân nhắc độ trễ quan sát, zone/region, tình trạng lỗi, circuit breaker hoặc năng lực instance. Đây là **chính sách sản phẩm**, không phải tính năng bắt buộc của HTTP.

Trước khi chọn thuật toán, hãy xác định workload:

- Request ngắn hay streaming lâu?
- Backend đồng đều hay có node mạnh/yếu?
- Session có state cục bộ?
- Có giới hạn vùng dữ liệu hoặc tenant locality?
- Health check có đủ phản ánh readiness thực tế không?

## 9. Health checks, readiness và service discovery

Load balancer không nên tiếp tục gửi traffic tới instance đã ngừng phục vụ. Muốn vậy, cần cơ chế **phát hiện backend có thể nhận request**.

### 9.1. Liveness khác readiness

| Kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| **Liveness** | Tiến trình còn chạy/không bị treo không? | Kiểm tra server vẫn phản hồi một endpoint nhẹ |
| **Readiness** | Instance đã sẵn sàng nhận workload hiện tại chưa? | Có cấu hình, kết nối phụ thuộc cần thiết và tài nguyên cơ bản |
| **Active health check** | Bộ cân bằng tải chủ động gửi probe | `GET /health/ready` theo hợp đồng |
| **Passive health check** | Dùng lỗi/latency của traffic thực để đánh giá | Nhiều lần kết nối thất bại, reset hoặc response lỗi |

Một endpoint `/health/ready` có thể trả:

~~~http
GET /health/ready HTTP/1.1
Host: orders.internal

~~~

~~~http
HTTP/1.1 200 OK
Content-Length: 2

OK
~~~

Đây là **mẫu hợp đồng health check**: một instance có thể được coi healthy khi đáp ứng quy tắc status, body và thời gian được cấu hình. Không có HTTP rule bắt buộc mọi ứng dụng phải dùng `/health/ready` hoặc `200` cho mọi loại kiểm tra.

### 9.2. Một health check thành công không bảo đảm request nghiệp vụ thành công

Một server có thể trả `200` tại `/health/ready` nhưng endpoint thanh toán vẫn thất bại do dịch vụ ngân hàng không phản hồi. Ngược lại, phụ thuộc phụ trợ không quan trọng bị lỗi không nhất thiết nên loại toàn bộ instance khỏi pool.

Tách health check **nhẹ, ổn định** khỏi endpoint thực thi tác dụng phụ, tránh health probe vô tình tạo dữ liệu hoặc tăng tải. Cần định nghĩa threshold loại/trả instance, thời gian warm-up và tránh dao động healthy/unhealthy liên tục.

### 9.3. Service discovery và pool động

Trong hệ thống container/orchestrator, instance có thể thay IP và số lượng. Gateway/load balancer cần cơ chế cập nhật pool qua:

- DNS với chính sách cache/refresh phù hợp.
- Registry hoặc control plane có API discovery.
- Service mesh, orchestration hoặc cấu hình được cập nhật.

Không hard-code IP của một pod tạm thời làm URL công khai. Mọi thay đổi pool phải xét **readiness, draining, TLS identity, phiên bản backend và khả năng kết nối lại**.

### 9.4. Draining và graceful shutdown

Khi triển khai phiên bản mới:

1. Đánh dấu instance **không nhận request mới**.
2. Để request đang chạy hoàn thành trong giới hạn thời gian.
3. Thông báo kết thúc stream/kết nối theo cơ chế giao thức phù hợp.
4. Chỉ sau đó mới dừng instance.

HTTP/2 có tín hiệu như `GOAWAY`, còn HTTP/1.1 có quản lý persistent connections riêng. **`Connection: close` chỉ thuộc HTTP/1.x**, không dùng làm cách điều khiển HTTP/2/3. Với streaming request dài, cần deadline/logic drain phù hợp.

## 10. Sticky sessions: khi request cùng người dùng cần quay về cùng instance

Nếu trạng thái phiên được giữ **chỉ trong RAM của backend**, request tiếp theo chuyển instance có thể mất đăng nhập hoặc mất tiến trình thao tác. Một load balancer có thể dùng **session affinity/sticky session** để ưu tiên cùng backend trong một thời gian.

~~~text
Browser có cookie LB_SESSION=abc
  → gateway ánh xạ abc tới orders-2
  → request tiếp theo có thể tiếp tục vào orders-2
~~~

Tuy nhiên:

- Cookie affinity không phải cookie authentication.
- Cookie từ browser có thể bị mất, hết hạn hoặc bị chặn theo chính sách.
- Backend vẫn có thể chết hoặc bị drain, nên affinity **không bảo đảm** luôn tới một instance.
- Sticky sessions có thể gây phân phối tải không đều và cản trở scale.
- Nếu sử dụng hashing theo IP, nhiều người dùng có thể cùng địa chỉ NAT; IP cũng có thể thay đổi.

**Thiết kế thường bền vững hơn** là backend tương đối stateless, với session/data cần thiết trong store dùng chung có kiểm soát. Sticky sessions có thể hữu ích, nhưng không thay cho thiết kế failover và quản lý session đúng.

## 11. API gateway là nơi áp dụng policy, không phải nơi tin mọi header

Một API gateway có thể chịu trách nhiệm:

~~~mermaid
flowchart TD
    I["Inbound request"] --> V["Validate authority, path, method"]
    V --> A["Authenticate / authorize"]
    A --> Q["Quota / rate limit / policy"]
    Q --> R["Route + chọn healthy upstream"]
    R --> U["Forward HTTP message"]
    U --> S["Observe / transform response hợp lệ"]
    S --> O["Outbound response"]
~~~

Sơ đồ minh họa **một pipeline hợp lý**, không phải thứ tự cố định của mọi sản phẩm. Thứ tự thực tế quan trọng: nếu cache trả response trước khi authentication/cache policy được áp dụng đúng, dữ liệu cá nhân có thể bị lộ; nếu rate limiting xảy ra quá muộn, backend có thể đã bị quá tải.

### 11.1. Authentication và authorization

Request:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Accept: application/json

~~~

Gateway có thể xác thực token qua cơ chế được ủy quyền. Nhưng **xác thực danh tính** chưa đủ để cho phép đọc mọi đơn hàng. Authorization còn cần kiểm tra quyền theo order ID, tenant và scope, tại gateway, backend hoặc phối hợp theo mô hình rõ.

Không được lấy:

~~~http
X-Authenticated-User: admin
~~~

do client gửi làm bằng chứng danh tính. Nếu gateway truyền principal metadata tới backend, edge phải loại giá trị giả mạo từ client, bảo vệ kênh upstream và backend chỉ tin gateway được cấu hình.

### 11.2. Rate limiting và quota

Gateway có thể giới hạn:

- Request trên mỗi principal/API key trong một khoảng thời gian.
- Lưu lượng trên mỗi tenant/route.
- Concurrent requests hoặc chi phí tính toán.
- Số lần gọi tới upstream nhạy cảm.

Khi vượt giới hạn:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

~~~

`429` thông báo vượt giới hạn; `Retry-After: 30` đề nghị chờ theo đơn vị **giây**. Không phải gateway nào cũng trả `Retry-After`; client phải có backoff và deadline riêng. Đừng dùng IP client tự khai trong `X-Forwarded-For` làm khóa rate limit nếu không kiểm chứng chuỗi proxy.

### 11.3. Bảo vệ response và CORS

Với browser fetch cross-origin, gateway có thể xử lý preflight:

~~~http
OPTIONS /v1/orders/42 HTTP/1.1
Host: api.example
Origin: https://app.example
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

~~~

Một policy cho phép origin cụ thể có thể trả:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

~~~

Đây là **response minh họa của policy CORS**; với credentials còn cần đánh giá `Access-Control-Allow-Credentials` và chính sách browser tương ứng. **CORS không phải authentication**: HTTP client không phải trình duyệt vẫn có thể gọi API, nên backend/gateway phải kiểm tra quyền độc lập.

### 11.4. API versioning và transformation

Gateway có thể route:

~~~text
/v1/orders/* → legacy-orders
/v2/orders/* → orders-v2
~~~

Hoặc dùng một hợp đồng rõ theo media type để chọn phiên bản, ví dụ thông qua `Accept`. Đừng tự tạo nhiều header `X-Api-Version` mâu thuẫn với path hoặc media type mà không quy định **tín hiệu nào thắng**.

Nếu gateway biến đổi JSON, nén/giải nén hoặc chuyển đổi mã lỗi, nó cần cập nhật `Content-Type`, `Content-Encoding`, `Content-Length`, `ETag` và cache metadata khi thích hợp. Không được thay body mà giữ metadata không còn đúng.

## 12. Cache, content negotiation và định tuyến

Một gateway/CDN có thể trả response từ cache mà **không chọn backend instance cho request hiện tại**. Đó là hành vi hợp lệ nếu đáp ứng HTTP Caching.

### 12.1. Cache key thường nhiều hơn URL path

Một response được chọn theo:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

và có:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
~~~

Cache phải đánh giá **target URI**, freshness và lựa chọn biến thể qua `Vary` theo quy tắc caching. Nếu chỉ dùng path `/docs` mà bỏ host hoặc request fields liên quan, có thể trả nội dung sai domain/ngôn ngữ/encoding.

### 12.2. Route theo host không tự cách ly cache

Hai host:

~~~text
tenant-a.example/profile
tenant-b.example/profile
~~~

có thể cùng path `/profile` nhưng khác tenant. Nếu một cache dùng key chỉ gồm path và không xét authority/điều kiện cần thiết, dữ liệu có thể trộn. **Tenant isolation không thể chỉ dựa trên một custom header do client khai báo**.

### 12.3. Response có Authorization và Cookie

Shared cache có giới hạn đặc biệt với request mang `Authorization`. Với dữ liệu tài khoản cá nhân, một response thường sử dụng:

~~~http
Cache-Control: private, no-store
~~~

`private`/`no-store` là các chỉ thị cache với ngữ nghĩa riêng. Cookie request/`Set-Cookie` cũng không tự làm mọi response không cacheable; cần hiểu đầy đủ policy thay vì suy từ sự hiện diện của một field.

### 12.4. Compression và proxy transform

Gateway có thể chọn nén response theo `Accept-Encoding`, nhưng phải bảo đảm `Content-Encoding` khớp byte được gửi. Nếu chuyển HTTP/1.1 chunked sang HTTP/2, gateway phải dechunk trước khi gửi DATA frames; **Transfer-Encoding** là transport/message framing, khác **Content-Encoding** là metadata của representation.

Đừng lạm dụng `Vary: Authorization` hoặc `Vary: Cookie` như một giải pháp an toàn duy nhất cho dữ liệu nhạy cảm; cache key và authentication phải được thiết kế tổng thể.

## 13. HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3: routing và kết nối

Gateway có thể nhận:

~~~text
Client ── HTTP/2 over TLS ──> Gateway ── HTTP/1.1 ──> Backend
~~~

hoặc:

~~~text
Client ── HTTP/3 over QUIC ──> Edge ── HTTP/2 ──> Service
~~~

### 13.1. Khác biệt ở dạng message

**HTTP/1.1**:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

**HTTP/2/3 field block logic**:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42
accept: application/json
~~~

H2/H3 yêu cầu field names chữ thường, dùng pseudo-header để biểu diễn thành phần của request, và có cấu trúc frame/stream riêng. Gateway phải **tạo request phù hợp phiên bản đích**, không copy nguyên request line H1.

### 13.2. Connection-specific headers không đi xuyên hop

Trong HTTP/1.1:

~~~http
Connection: X-Hop-Marker, close
X-Hop-Marker: edge-3
~~~

Khi forward, intermediary phải xử lý `Connection` và loại field được nêu như `X-Hop-Marker` khỏi hop sau. HTTP/2 và HTTP/3 **cấm các connection-specific fields kiểu H1**, ví dụ `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade`. `TE: trailers` là ngoại lệ giới hạn khi được dùng trong request H2/H3.

### 13.3. Connection reuse và request routing

Một gateway có thể dùng **pool kết nối** tới backend. Một kết nối H1 persistent có thể mang nhiều request tuần tự; một kết nối H2 có thể có nhiều stream. Điều đó:

- Giảm chi phí thiết lập kết nối mới.
- Đòi hỏi xử lý timeout/draining chính xác.
- Không làm route selection biến mất: mỗi request vẫn có target, method và chính sách riêng.
- Không có nghĩa một request trên cùng connection đương nhiên thuộc cùng tenant.

Việc response `Connection: close` ở upstream H1 **không bắt buộc** gateway đóng toàn bộ kết nối client HTTP/2. Hai chặng có connection lifecycle riêng.

## 14. Forwarded, Via và việc xác định client gốc

Một gateway thường có nhiều request identities:

~~~text
TCP peer mà gateway nhìn thấy: địa chỉ CDN
Public client IP được CDN khai báo: địa chỉ ngoài
Authenticated principal: người dùng hoặc service
Tenant: thuộc hợp đồng authorization
~~~

**Bốn khái niệm này khác nhau**. IP không phải danh tính đã xác thực, và `Forwarded` không phải token bảo mật.

### 14.1. `Forwarded` và `X-Forwarded-*`

Ví dụ:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=api.example
~~~

hoặc:

~~~http
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

`192.0.2.10` là **địa chỉ dành cho tài liệu**, không phải client thực. Những field này chỉ đáng tin khi nguồn là **proxy được cấu hình tin cậy**, đã loại/chuẩn hóa giá trị attacker tự gửi từ bên ngoài.

### 14.2. Trust boundary cụ thể

~~~mermaid
flowchart LR
    U["Untrusted client"] --> C["Trusted CDN / edge"]
    C --> G["Gateway"]
    G --> B["Backend"]
~~~

Một mô hình tốt:

1. Edge loại những forwarded identity fields do client không được phép điều khiển.
2. Edge thêm dữ liệu về hop thực và public scheme/authority theo policy.
3. Gateway chỉ nhận metadata từ edge được xác thực; nếu nhận trực tiếp từ client thì không coi field là đáng tin.
4. Backend chỉ tin principal metadata do gateway có quyền tạo và truyền qua kênh phù hợp.
5. Authorization kiểm tra subject/scope/tenant/resource, không dựa vào `X-User-Role` không thể xác thực.

### 14.3. `Via`

~~~http
Via: 1.1 gateway.example
~~~

`Via` mô tả các HTTP intermediaries tham gia forwarding theo ngữ nghĩa của trường, hỗ trợ chẩn đoán chuỗi. Nhưng nó không tự xác thực proxy nào đã tạo một giá trị; không nên dựa vào một dòng `Via` để cấp quyền truy cập.

### 14.4. Correlation ID và tracing

Một gateway có thể tạo hoặc truyền request ID/tracing metadata, ví dụ W3C `traceparent`/`tracestate` nếu dùng tracing phân tán. Các hop cần liên kết trace spans mà không ghi nguyên `Authorization`, `Cookie` hay thông tin cá nhân không cần thiết.

**Correlation ID là công cụ quan sát, không phải credential.** Request ID do client đưa vào có thể bị giả mạo hoặc trùng; gateway phải áp dụng policy xác nhận độ dài, định dạng và quyền tin cậy.

## 15. Những lỗi thường gặp ở gateway và upstream

### 15.1. Đọc status cùng hop tạo ra status đó

| Status | Ý nghĩa thông thường | Nguồn có thể tạo và hướng kiểm tra |
|---|---|---|
| `400 Bad Request` | Request không hợp lệ hoặc không thể xử lý theo quy tắc HTTP | Edge/gateway parser, authority, header size/framing |
| `401 Unauthorized` | Thiếu credentials hợp lệ cho tài nguyên | Authentication middleware hoặc origin; xem `WWW-Authenticate` |
| `403 Forbidden` | Hiểu request nhưng từ chối | WAF, authorization, policy tại gateway hoặc backend |
| `404 Not Found` | Không có representation/resource phù hợp | Không match route hoặc backend trả 404; phải phân biệt |
| `421 Misdirected Request` | Request được gửi trên kết nối mà server không phù hợp để xử lý authority này | HTTP origin/coalescing/TLS/connection routing |
| `429 Too Many Requests` | Rate limit/quota bị vượt | Gateway hoặc backend; xem `Retry-After` nếu có |
| `502 Bad Gateway` | Gateway gặp phản hồi upstream không hợp lệ khi hoàn thành request | Upstream protocol, TLS/DNS, response framing |
| `503 Service Unavailable` | Tạm thời không thể phục vụ | Không healthy instance, overload, maintenance, origin |
| `504 Gateway Timeout` | Gateway không nhận upstream response đúng hạn | Connect/read timeout, upstream latency, network |

**Không thể xác định tầng phát status chỉ từ con số.** Gateway có thể trả `404` khi không match route, còn backend cũng có thể trả `404` cho order không tồn tại. Hai trường hợp này cần log, route name, upstream address và trace để phân biệt.

### 15.2. 502, 503 và 504

Một chuỗi điển hình:

~~~text
Client → Gateway → orders-service
                ├─ Upstream response không hợp lệ → có thể 502
                ├─ Không backend sẵn sàng / overload → có thể 503
                └─ Upstream không trả lời kịp → có thể 504
~~~

Đó là **phân loại theo ngữ nghĩa phổ biến**, còn status thực phụ thuộc tình huống và cấu hình. `504` không chứng minh backend chưa xử lý request: nó có thể đã commit giao dịch nhưng response chưa về kịp.

### 15.3. Timeout theo từng chặng

Một request có nhiều loại thời gian:

- TLS/transport connection establishment.
- Chờ pool có kết nối trống.
- Gửi request headers/body tới upstream.
- Chờ response headers đầu tiên.
- Đọc response content/stream.
- Tổng deadline của client.

Nếu gateway `timeout=5s` nhưng client deadline `3s`, client có thể đã bỏ cuộc trước gateway. Nếu backend mất `8s`, gateway có thể tạo `504` sau khi `5s`; backend vẫn tiếp tục xử lý nếu không có cơ chế hủy hiệu quả.

### 15.4. Retry: đừng nhân request gây tác dụng phụ

Gateway tự retry vì connect failure, và client cũng retry vì `504` có thể tạo **retry amplification**. Với `POST /payments`, request trước có thể đã tạo giao dịch. Cần:

1. Chỉ thử lại khi method/idempotency contract phù hợp.
2. Dùng idempotency key được backend thực thi nếu API hỗ trợ.
3. Giới hạn attempts, deadline và total retry budget.
4. Backoff/jitter để không gây thêm quá tải.
5. Quan sát retry tại **cả client và gateway**.
6. Không replay stream body không thể đọc lại.

Không có HTTP status chung mang nghĩa “mọi POST được phép gửi lại ngay”. `Retry-After` là một hướng dẫn về thời gian, không thay thế idempotency.

## 16. Bảo mật khi route theo host/path và cân bằng tải

### 16.1. Host header injection và virtual-host confusion

Nếu gateway nhận mọi `Host` và chuyển đến backend nhạy cảm bằng fallback không kiểm soát, một client có thể truy cập host “nội bộ” theo tên giả. Bảo vệ:

- Allowlist public host/authority.
- Route default **deny** hoặc fallback có chủ đích.
- Tách tenant routing khỏi xác thực và authorization.
- Kiểm tra SNI/authority/HTTP origin phù hợp với chính sách.
- Không dùng host không xác thực làm URL phục hồi tài khoản hoặc cache identity.

### 16.2. Path confusion và encoded paths

Raw path `/public/%2e%2e/admin` có thể được các tầng normalize khác nhau. Gateway cần cùng một canonical path policy cho **routing, auth, rewrite, cache** và backend. Nếu không thống nhất, có thể xuất hiện path traversal/routing bypass.

Không tùy tiện decode `%2F` thành dấu `/` ở một tầng nhưng giữ encoded ở tầng khác. Cần test cả path case, duplicate slashes, dot-segments và trailing slash.

### 16.3. Request smuggling do framing không nhất quán

Một HTTP/1.1 message đáng ngờ:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Sender không được tạo message mang đồng thời `Transfer-Encoding` và `Content-Length`. Nếu gateway và backend xác định ranh giới request khác nhau, có thể phát sinh **HTTP request smuggling**.

Hãy từ chối framing mâu thuẫn/không hợp lệ; khi chuyển HTTP/1.1 ↔ H2/H3 phải parse/dechunk và tạo đúng framing phiên bản đầu ra. **Chỉ xóa tên header mà giữ chunk markers không đủ.**

### 16.4. SSRF và open proxy

Gateway/backend có endpoint fetch URL bên ngoài theo tham số người dùng có thể bị dẫn tới mạng riêng hoặc metadata service. Bảo vệ phải áp dụng trên **mỗi URL redirect hop**, sau DNS resolution và tại địa chỉ đích kết nối thực tế, theo allowlist scheme/host/port/IP phù hợp.

Đừng để chức năng định tuyến gateway trở thành **open forward proxy** cho bất kỳ client nào chỉ vì cấu hình có wildcard route. Giới hạn outbound destinations, quyền sử dụng và lưu lượng.

### 16.5. Rò secrets trong logs và policy metadata

Không ghi nguyên `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, token URL query hoặc payload nhạy cảm vào access log/tracing. Log hữu ích nên có **route name, backend pool, status, latency, retry count và correlation ID** đã được kiểm tra.

Một API gateway có nhiều quyền hơn một backend nhỏ: đây là lý do cần least privilege, kiểm soát cấu hình, audit và giới hạn quyền admin của gateway.

## 17. Java 11+: mô phỏng chọn route theo host/path, không gọi mạng

Ví dụ Java dưới đây **không mở socket**, không tạo reverse proxy thật. Nó nhận host và path **đã được kiểm tra/canonicalize theo một contract giả định**, chọn route và in pool được chọn. Ta cố ý tách **quyết định route** khỏi **load-balancing/protocol handling**.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Locale;

public class GatewayRoutingDemo {
    static final class Route {
        final String host;
        final String prefix;
        final String pool;

        Route(String host, String prefix, String pool) {
            this.host = host;
            this.prefix = prefix;
            this.pool = pool;
        }
    }

    // Cấu hình minh họa: thứ tự và mức độ cụ thể cần được xác định.
    static final List<Route> ROUTES = List.of(
        new Route("api.example", "/v1/orders/admin", "orders-admin"),
        new Route("api.example", "/v1/orders", "orders-service"),
        new Route("api.example", "/v1/users", "users-service"),
        new Route("static.example", "/assets", "static-service")
    );

    static boolean matchesSegmentPrefix(String path, String prefix) {
        return path.equals(prefix) || path.startsWith(prefix + "/");
    }

    // Input phải là authority/path đã được tầng HTTP validate và normalize.
    static String selectPool(String validatedHost, String validatedPath) {
        String host = validatedHost.toLowerCase(Locale.ROOT);
        for (Route route : ROUTES) {
            if (route.host.equals(host)
                    && matchesSegmentPrefix(validatedPath, route.prefix)) {
                return route.pool;
            }
        }
        return "(no route)";
    }

    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/v1/orders/42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        // Demo lấy host và path từ URI cấu hình, không parse raw H1/H2.
        String host = request.uri().getHost();
        String path = request.uri().getRawPath();

        System.out.println(selectPool(host, path));
        // orders-service
        System.out.println(selectPool("api.example", "/v1/orders/7"));
        // orders-service
        System.out.println(selectPool("api.example", "/v1/orders-admin"));
        // (no route)
        System.out.println(selectPool("api.example", "/v1/orders/admin/9"));
        // orders-admin
        System.out.println(selectPool("static.example", "/assets/app.js"));
        // static-service
        System.out.println(selectPool("unknown.example", "/v1/orders"));
        // (no route)
    }
}
~~~

### 17.1. Ví dụ minh họa điều gì?

- Host và path **đều là điều kiện** chọn route.
- Prefix segment `/v1/orders` không match `/v1/orders-admin`.
- Route cụ thể `/v1/orders/admin` được xét trước route chung `/v1/orders` vì **chúng ta đã cố ý viết theo thứ tự đó**. Trong sản phẩm thật, hãy xác định route priority/longest-prefix rõ ràng; đừng dựa vào thứ tự ngẫu nhiên.
- Một route có thể chọn **pool**, nhưng code chưa chọn một instance cụ thể.
- Host không biết nhận kết quả `(no route)` thay vì vô tình được đưa tới một service đặc quyền.

### 17.2. Những việc code chưa làm và không được giả định

1. `getRawPath()` không tự canonicalize path phục vụ security. Ví dụ chỉ an toàn trong phạm vi input đã được kiểm chứng; **không** dùng trực tiếp trên request thô từ Internet.
2. Không validate `Host` trùng, SNI, `:authority`, port, IDNA, percent-encoding hoặc dot-segments.
3. Không parse HTTP/1.1 wire bytes, không nhận kết nối, không thực thi TLS, CORS, authentication hoặc authorization.
4. Không thực hiện rewrite path, chọn healthy instance, rate limiting, retry, proxy cache hoặc stream forwarding.
5. Không xử lý `Content-Length`, `Transfer-Encoding`, trailer, request body hay HTTP/2/3 frames.
6. Không mang production routing rules, service discovery hay observability.

Để viết gateway thật, cần sử dụng một HTTP server/proxy framework hỗ trợ các quy tắc giao thức và security tương ứng, rồi kiểm thử toàn bộ pipeline. Ví dụ này chỉ giúp hiểu **route matching**.

### 17.3. Một test matrix nhỏ cho routing

| Host | Path | Kỳ vọng theo code minh họa |
|---|---|---|
| `api.example` | `/v1/orders` | `orders-service` |
| `api.example` | `/v1/orders/42` | `orders-service` |
| `api.example` | `/v1/orders/admin/9` | `orders-admin` |
| `api.example` | `/v1/orders-admin` | Không match |
| `api.example` | `/v1/users/10` | `users-service` |
| `static.example` | `/assets/app.js` | `static-service` |
| `unknown.example` | `/v1/orders` | Không match |
| `api.example` | `/v1/orders%2Fadmin` | Phải kiểm tra canonicalization; không dùng code thô để quyết định bảo mật |

## 18. Debug theo đường đi: tìm hop đầu tiên sai

Khi client nói “API trả 404 nhưng backend có endpoint”, trước tiên không nên sửa ngay backend. Hãy vẽ đường đi:

~~~text
Client
  → CDN/edge (TLS, virtual host)
  → API gateway (path route, auth, quota)
  → upstream pool (health check, balancing)
  → backend instance (endpoint / data)
  ← response qua các tầng
~~~

### 18.1. Checklist điều tra

1. **URL public và method:** `https://api.example/v1/orders/42` hay một host/path khác?
2. **Điểm nhận TLS:** DNS/SNI/certificate/ALPN đúng không? Có thay origin trong redirect không?
3. **Host/`:authority`:** Có match virtual host? Port, case, wildcard, default host có đúng không?
4. **Path rule:** Exact/prefix/regex, priority và canonicalization có đúng không?
5. **Rewrite:** Upstream nhận `/orders/42` hay `/v1/orders/42`? Query có được giữ đúng?
6. **Policy tại gateway:** Authentication, authorization, rate limit, CORS hoặc WAF có chặn trước upstream không?
7. **Upstream pool:** Có healthy instances? Service discovery, readiness và TLS upstream đúng không?
8. **Balancing:** Instance nào được chọn? Sticky session, zone, weight hay least-requests?
9. **Framing:** H1/H2/H3 conversion, Content-Length, chunked, body/stream có được chuyển đúng?
10. **Response source:** Gateway tạo 404/429/503 hay backend trả? Cache có hit hoặc stale response?
11. **Timeout/retry:** Có 502/504, số lần retry, deadline và idempotency?
12. **Logs/tracing:** Request ID, route name, upstream status, elapsed time ở **hai phía mỗi hop**; che secrets.

### 18.2. Bảng triệu chứng thường gặp

| Triệu chứng | Nghi ngờ đầu tiên | Kiểm tra |
|---|---|---|
| `404` chỉ trên một host | Virtual host không match | Host/authority, wildcard, default route |
| `404` tại gateway, backend trả `200` khi gọi trực tiếp | Rewrite/prefix sai | Route priority, path backend thực nhận |
| `421` trên HTTP/2 | Authority/connection không phù hợp | Origin coalescing, SNI/TLS, virtual host policy |
| `429` theo từng user không ổn định | Rate-limit key hoặc principal không chuẩn | Authentication source, trusted forwarded fields |
| `502` sau deploy | Upstream handshake/protocol mismatch | Service port, TLS, HTTP version, response framing |
| `503` khi nhiều instance vẫn chạy | Readiness hoặc pool discovery | Healthy endpoints, thresholds, route pool |
| `504` sau POST | Upstream latency/timeouts | Deadline, backend logs, giao dịch đã commit chưa |
| Cookie chỉ hoạt động khi gọi backend trực tiếp | Domain/Path/Secure/public scheme | Rewrite và Set-Cookie qua gateway |
| Redirect tới `orders.internal` | Location sinh theo upstream host | Public base URL, trusted Forwarded |
| Response tiếng Việt và tiếng Anh bị trộn | Cache key/Vary sai | Accept-Language, authority, cache policy |
| HTTP/2 malformed header | Connection/Transfer-Encoding H1 lọt vào H2 | Gateway protocol conversion |
| Admin path truy cập từ public host | Wildcard/fallback/prefix hoặc authorization sai | Host+path rule, principal/tenant policy |
| Một instance luôn quá tải | Weight, sticky sessions, slow requests | Balancing algorithm, active requests, health |
| Retry storms khi upstream quá tải | Client và gateway cùng retry | Retry budget, backoff, deadlines |

## 19. Bài tập tình huống có đáp án

### Bài A — Gateway và load balancer khác gì?

Hệ thống có một thành phần chọn route `/v1/orders` vào pool orders, rồi chọn `orders-2` trong ba instance.

**Hỏi:** Có bao nhiêu quyết định logic?

**Lời giải:** Ít nhất hai: **route selection** chọn service/pool; **load balancing** chọn instance. Một sản phẩm có thể thực hiện cả hai.

### Bài B — L4 có đọc path trong HTTPS không?

Một TCP load balancer không kết thúc TLS, chỉ phân phối flow tới các backend.

**Hỏi:** Nó có tự route `/v1/orders` và `/v1/users` tới hai service theo HTTP path không?

**Lời giải:** Không, nếu chỉ làm L4 và không đọc HTTP sau TLS. Cần một HTTP-aware L7 proxy/gateway hoặc kiến trúc phù hợp.

### Bài C — Hai host cùng IP

~~~http
GET / HTTP/1.1
Host: api.example

~~~

và:

~~~http
GET / HTTP/1.1
Host: admin.example

~~~

**Hỏi:** Vì cùng IP, có bắt buộc cùng upstream không?

**Lời giải:** Không. Gateway L7 có thể dùng **virtual host** để chọn pool khác nhau. Cả hai authority phải được kiểm tra và route theo policy.

### Bài D — Prefix /api có match /apis không?

Gateway định nghĩa route prefix theo **path segment** là `/api`.

**Lời giải:** `/api` và `/api/orders` match; `/apis` và `/api-v2` **không** match. Một phép `startsWith("/api")` thuần túy sẽ có hành vi khác và có thể sai hợp đồng.

### Bài E — Hai path rules chồng nhau

Rules: `/v1/orders` và `/v1/orders/admin`.

**Hỏi:** Chọn route nào cho `/v1/orders/admin/5`?

**Lời giải:** Nếu chính sách là **longest matching segment-prefix**, chọn `/v1/orders/admin`. Nhưng cần kiểm tra sản phẩm có dùng quy tắc ấy hay cần priority/first-match được cấu hình.

### Bài F — Encoded slash và path confusion

Request path `/v1/orders%2Fadmin` được gateway và backend diễn giải khác nhau.

**Hỏi:** Có thể cho backend quyết định hết để gateway khỏi validate không?

**Lời giải:** Không. Route, auth và backend phải thống nhất canonicalization hoặc từ chối dạng mơ hồ. Parser khác nhau có thể gây routing bypass.

### Bài G — 201 Location là URL backend

Backend trả:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal/orders/42
Content-Length: 0

~~~

**Hỏi:** Vì sao browser có thể lỗi?

**Lời giải:** Host upstream nội bộ có thể không truy cập được từ bên ngoài. Backend/gateway nên tạo URI tài nguyên **public**, chẳng hạn `https://api.example/v1/orders/42`, theo hợp đồng. `201` không phải redirect status.

### Bài H — Weighted balancing

Hai backend được gán weight 3 và 1.

**Hỏi:** Có chắc mỗi bốn request liên tiếp được chia đúng 3/1 không?

**Lời giải:** Không. Weight mô tả xu hướng phân phối theo thuật toán; sức khỏe instance, policy và scheduling ảnh hưởng thực tế.

### Bài I — Least connections với HTTP/2

Backend A có một connection nhưng 100 stream đang chạy; B có hai connections, mỗi connection một stream.

**Hỏi:** Có thể kết luận A ít tải hơn B vì chỉ một connection không?

**Lời giải:** Không. H2 multiplex nhiều request/stream trên một kết nối; đếm connection không phản ánh số active requests hoặc chi phí xử lý.

### Bài J — Health check

Instance trả `200` ở `/health` nhưng nhiều nghiệp vụ liên tục `500`.

**Hỏi:** Có thể khẳng định instance hoàn toàn khỏe?

**Lời giải:** Không. Health endpoint đo một điều kiện được định nghĩa; cần xem readiness, lỗi dependency và passive health metrics. Tránh đưa nghiệp vụ có tác dụng phụ vào health probe.

### Bài K — Sticky sessions

Browser có affinity cookie trỏ `orders-2`; instance này chết.

**Hỏi:** Cookie có bảo đảm request tiếp theo vẫn thành công trên orders-2 không?

**Lời giải:** Không. Cần failover/session store dùng chung hoặc policy mất phiên rõ. Sticky sessions không thay thế thiết kế chịu lỗi.

### Bài L — Rate limit từ X-Forwarded-For

Client gửi:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

**Hỏi:** Gateway được phép cho bypass quota vì cho rằng đó là localhost không?

**Lời giải:** Không. Header có thể do client giả mạo; chỉ tin forwarded metadata từ trusted edge. Rate-limit key nên dựa trên identity/quan sát đã được xác thực phù hợp.

### Bài M — API gateway xử lý CORS

Browser cross-origin gọi API có `Authorization`, preflight `OPTIONS` nhận `403`.

**Hỏi:** Có thể kết luận Bearer token bị sai không?

**Lời giải:** Không. Preflight thường kiểm tra CORS policy về origin/method/request headers trước request chính; có thể bị chặn vì chính sách CORS. Authentication của API cần được debug riêng.

### Bài N — 404 từ đâu?

Client nhận `404`; gateway logs không có upstream status.

**Hỏi:** Lỗi chắc chắn do backend thiếu endpoint?

**Lời giải:** Không. Gateway có thể chưa tìm thấy route phù hợp nên trả `404` ngay. Kiểm tra host/path/priority và các policy routing trước.

### Bài O — 504 sau POST thanh toán

Gateway đã gửi POST, chờ upstream 5 giây rồi trả `504` cho client.

**Hỏi:** Client có nên POST lại ngay?

**Lời giải:** Không mặc định. Backend có thể đã commit nhưng response về muộn. Dùng idempotency contract/transaction ID, tra cứu trạng thái và giới hạn retry hợp lý.

### Bài P — HTTP/2 không dùng Connection: close

Một gateway cố gửi vào H2 field block:

~~~text
connection: close
transfer-encoding: chunked
~~~

**Hỏi:** Hợp lệ không?

**Lời giải:** Không. Đây là connection-specific fields kiểu HTTP/1.1 bị cấm trong H2/H3. Phải chuyển framing/stream và quản lý connection bằng cơ chế của phiên bản mới.

### Bài Q — Cache trộn tenant

Gateway route đúng `tenant-a.example` và `tenant-b.example` nhưng shared cache key chỉ gồm `/profile`.

**Hỏi:** Chỉ sửa route có đủ không?

**Lời giải:** Không. Cache key/authorization và policy tái sử dụng phải phân biệt authority, principal và những điều kiện cần thiết; tránh phục vụ dữ liệu cá nhân qua shared cache không an toàn.

### Bài R — Rewrite và request signature

Client ký request dựa trên path `/v1/orders/42`, gateway rewrite thành `/orders/42` rồi gửi backend.

**Hỏi:** Backend có thể xác minh chữ ký như thể path không đổi không?

**Lời giải:** Không thể mặc định. Cần đặc tả signature xác định thành phần ký, ranh giới xác minh và cách gateway truyền kết quả xác thực; không tự bỏ qua kiểm tra chữ ký do rewrite.

### Bài S — Route mặc định

Gateway có wildcard catch-all route tới admin-service khi host không match.

**Hỏi:** Đây có phải fallback an toàn?

**Lời giải:** Thường không. Host/path không hợp lệ nên được từ chối hoặc xử lý bằng fallback có chủ đích và phân quyền. Đưa mọi request không biết vào service đặc quyền có nguy cơ mở rộng bề mặt tấn công.

### Bài T — Gateway và response từ cache

CDN trả `200` từ bản cache còn hợp lệ, không có log request ở orders-service.

**Hỏi:** Có phải gateway đã làm mất request?

**Lời giải:** Không nhất thiết. Cache hit là kết quả hợp lệ nếu tuân thủ `Cache-Control`, `Vary`, authority, authentication và các quy tắc HTTP Caching.

## 20. Checklist vận hành và nguồn tham khảo

### 20.1. Khi thiết kế routing

1. **Public URL contract:** xác định host/authority, path, scheme, port và version rõ.
2. **Host validation:** exact/wildcard/default có priority, allowlist và kiểm tra host không hợp lệ.
3. **Path matching:** exact/prefix/segment/regex và precedence phải được tài liệu hóa.
4. **Canonicalization:** xử lý encoded slash, dot-segments, double slash và case nhất quán giữa routing/auth/backend.
5. **Rewrite:** backend nhận path gì, public `Location` và `Set-Cookie` được sinh đúng ra sao?
6. **Upstream pool:** healthy instances, weights, balancing algorithms, discovery và failover.
7. **Sessions:** tránh ràng buộc trạng thái quan trọng vào instance đơn lẻ; sticky phải có fallback.
8. **Security:** TLS upstream, trusted Forwarded, authentication, authorization và rate limit key đáng tin.
9. **Caching:** phân biệt authority, biến thể `Vary`, private response và response transforms.
10. **Protocol:** HTTP/1.1 ↔ H2/H3 framing, hop-by-hop fields và connection draining.

### 20.2. Khi debug lỗi

1. Vẽ đường đi thật: client → CDN → gateway → route → pool → instance.
2. Kiểm tra **hop đầu tiên** khác kỳ vọng, không chỉ dựa trên status cuối.
3. Đọc method, URI, Host/`:authority`, path sau rewrite và status của từng hop.
4. Đối chiếu route name, backend address, health, retries, timeout và log đã che secrets.
5. Phân biệt request được **forward**, **redirect**, **retry**, hoặc trả từ **cache**.
6. Kiểm tra khả năng mất idempotency, rò credentials, cache trộn tài khoản hoặc parser không nhất quán.

**Kết luận:** **API gateway chọn cách một request được tiếp nhận và áp dụng policy; host/path routing chọn dịch vụ; load balancer chọn backend instance.** Ba việc này có thể nằm trong cùng một hệ thống, nhưng khác nhau về ngữ nghĩa và cách chẩn đoán. Đường đi HTTP chỉ đúng khi authority, path, method, content, cache, credentials và các kết nối trung gian được xử lý nhất quán từ public URL đến backend và trở lại.

### Tài liệu quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method, status, proxy/gateway, routing, authority, authentication, representation metadata và `Location`.
- [RFC 9110 — mục 7: Routing HTTP Messages](https://www.rfc-editor.org/rfc/rfc9110.html#section-7): target URI, authority, intermediaries và message forwarding.
- [RFC 9110 — mục 3.7: Intermediaries](https://www.rfc-editor.org/rfc/rfc9110.html#section-3.7): proxy, gateway, tunnel và vai trò của trung gian HTTP.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target, `Host`, framing, `Content-Length` và `Transfer-Encoding`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, streams, routing/coalescing và connection-specific fields.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP qua QUIC, field sections, streams và connection management.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, `Age`, validator và shared caches.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): URI authority, path segments, dot-segments và percent-encoding.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): cú pháp `Forwarded` và mô hình chuỗi proxy.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và các mã bổ sung.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): giới hạn tin cậy khi truyền Bearer token.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` và `tracestate` cho tracing phân tán, không phải authentication.
