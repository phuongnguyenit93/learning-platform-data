# Proxy authentication, 407 và phân biệt với xác thực tại máy chủ gốc

Một ứng dụng Java gọi `https://api.example.test/v1/orders/812`. Trong mạng doanh nghiệp, lưu lượng phải đi qua một **forward proxy** ở `proxy.example.test:3128`. Client nhận:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Cache-Control: no-store
Content-Length: 0

```

Lỗi này **không đồng nghĩa** access token của Orders API đã hết hạn hay user thiếu quyền trên đơn hàng. Thành phần yêu cầu xác thực có thể chính là **proxy**, trước khi request tới máy chủ gốc (*origin server*).

Sau khi client xác thực hợp lệ với proxy, Orders API vẫn có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

Đây lại là **challenge của máy chủ gốc/resource API**. Hai lỗi đều có chữ “authentication”, nhưng **bên yêu cầu credential, header và cách xử lý khác nhau**. Gửi Bearer access token của Orders API vào `Proxy-Authorization` hoặc gửi mật khẩu của proxy vào `Authorization` có thể làm lộ bí mật mà vẫn không giải quyết được vấn đề.

Bài **“Proxy authentication, 407 và phân biệt với xác thực tại máy chủ gốc”** thuộc chương **Xác thực và phân quyền** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Bài theo dõi hành trình HTTP request–response qua **URL, method, status code, headers, body, phiên bản giao thức, kết nối**, đồng thời phân tích cache, redirect, content negotiation và lỗi truyền tải trong môi trường có proxy.

Các tên miền `example.test`, tài khoản, token, thông điệp và dữ liệu dưới đây đều là **giả định**, không phải dịch vụ hay thông tin truy cập thật. Những header chứa giá trị `<...>` chỉ là mẫu minh họa.

> **Quy tắc trọng tâm:** **`407 Proxy Authentication Required`** là yêu cầu xác thực của **proxy** đối với client; header challenge là **`Proxy-Authenticate`**, credential đáp lại là **`Proxy-Authorization`**. **`401 Unauthorized`** thuộc HTTP authentication của **origin/protected resource**, sử dụng **`WWW-Authenticate`** và **`Authorization`**. Xác thực với một bên **không** tự tạo quyền truy cập ở bên còn lại.

## 1. Trước hết: ai là client, proxy, origin?

### 1.1. Bốn vị trí thường gặp

| Thành phần | Vai trò | Có thể yêu cầu loại xác thực nào? |
|---|---|---|
| **Client** | Browser, ứng dụng Java, cURL, service khác cần lấy tài nguyên | Trình bày credentials phù hợp cho từng bên |
| **Forward proxy** | Trung gian được client/mạng cấu hình để gửi request ra ngoài | Có thể yêu cầu **407**, kiểm tra `Proxy-Authorization` |
| **Reverse proxy / API gateway / CDN** | Đầu vào đại diện cho hệ thống origin, route tới backend | Có thể thực hiện xác thực **của ứng dụng** với `401`/`403` hoặc áp dụng policy riêng |
| **Origin server** | Nơi sở hữu tài nguyên/semantics của URI, ví dụ Orders API | Có thể yêu cầu **401**, kiểm tra `Authorization`/cookie/API credential theo contract |

**Tên “proxy” chưa đủ để đoán status.** Khi nói tới `407`, ta chủ yếu nói về **HTTP proxy yêu cầu authentication của chính proxy**. Một reverse proxy có thể phát response 401 thay mặt ứng dụng; không vì sản phẩm có tên “reverse proxy” mà mọi 401 phải đổi thành 407.

### 1.2. Hai chuỗi request khác nhau

Không đi qua forward proxy:

```text
Java Client
    |
    | HTTPS + Authorization: Bearer <ACCESS_TOKEN>
    v
api.example.test (Origin / API Gateway)
    |
    +-- 401 + WWW-Authenticate (token thiếu/sai)
    +-- 403 (principal không đủ quyền)
    +-- 200/204 (yêu cầu hợp lệ và được phép)
```

Có forward proxy:

```text
Java Client
    |
    | Kết nối đến proxy.example.test
    v
Corporate Forward Proxy
    |
    +-- 407 + Proxy-Authenticate (chưa xác thực proxy)
    |
    | Sau khi proxy chấp nhận client
    v
api.example.test (Origin / API Gateway)
    |
    +-- 401 + WWW-Authenticate (xác thực API)
    +-- 403 (phân quyền API hoặc policy)
    +-- 200/204 (thành công)
```

Một request có thể cần **cả hai điều kiện**: proxy cho phép đi qua và origin cho phép truy cập tài nguyên. Chúng là hai quyết định độc lập.

### 1.3. Phân biệt authentication và authorization ở mỗi tầng

```text
Proxy:
  "Client/process này có được dùng tuyến truy cập mạng của tôi?"
  -> credential, account, network policy, allowlist, destination policy

Origin:
  "Principal này có được xem/sửa order 812?"
  -> API token/session, scope, role, owner, tenant, state
```

Proxy có thể chấp nhận account doanh nghiệp `employee-a` nhưng Orders API không biết account đó; API có thể chấp nhận Bearer token `orders:read` nhưng proxy không dùng nó để cấp quyền đi mạng.

### 1.4. Quy tắc ranh giới tin cậy

Không lấy thông tin “đã được proxy xác thực” làm bằng chứng rằng user có quyền trên mọi object API. Ngược lại, origin không nên cho rằng `Proxy-Authorization` là token của ứng dụng.

Một reverse proxy/gateway chuyển trusted user context qua header nội bộ cần **xóa hoặc ghi đè identity headers do client tự khai**, rồi bảo vệ kết nối đến origin. Không tin `X-User-ID: admin` chỉ vì request đã đi qua một proxy.

## 2. HTTP 407 mang ý nghĩa gì?

Theo HTTP Semantics (RFC 9110), **`407 Proxy Authentication Required`** tương tự khái niệm challenge của 401 nhưng chỉ ra client **cần xác thực để sử dụng proxy** cho request. Proxy tạo response 407 phải gửi **`Proxy-Authenticate`** chứa ít nhất một challenge phù hợp với proxy đó.

### 2.1. Một lần trao đổi 407 đơn giản

```http
GET http://public.example.test/docs HTTP/1.1
Host: public.example.test

HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-network"
Cache-Control: no-store
Content-Length: 0

```

Các dòng trên là bản ghép **request rồi response** để học cách đọc HTTP/1.1, không phải một thông điệp đơn nhất. Với một **HTTP forward proxy**, client có thể dùng request-target dạng **absolute-form** (bao gồm scheme và authority), nên dòng đầu là `GET http://public.example.test/docs HTTP/1.1`.

Nếu proxy chấp nhận Basic và môi trường truyền credential an toàn, request tiếp theo có thể chứa:

```http
GET http://public.example.test/docs HTTP/1.1
Host: public.example.test
Proxy-Authorization: Basic <BASE64_USER_COLON_PASSWORD>

```

Proxy xác minh giá trị `Proxy-Authorization`, rồi mới quyết định có chuyển request tới origin hay không. **Mẫu này không phải lời khuyên truyền Basic password qua một chặng proxy HTTP plaintext**; xem phần TLS và bảo mật phía dưới.

### 2.2. 407 không nói origin đã nhận request

Nếu 407 được trả **trước khi proxy chuyển request**, origin có thể **không có access log** cho request đó. Kiểm tra status 407 ở client, proxy logs và đường đi của request trước khi chẩn đoán token ở ứng dụng.

Một số hệ thống có nhiều proxies hoặc gateway khác nhau; status 407 chỉ xác định **một proxy đã yêu cầu xác thực**, không bảo đảm biết chính xác proxy nào nếu không có thông tin hạ tầng đáng tin.

### 2.3. Có phải mọi 407 đều mang body?

Không. Proxy có thể trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-network"
Content-Length: 0

```

hoặc HTML/JSON thông tin hỗ trợ theo policy. Client nên dựa trên **status và `Proxy-Authenticate`**, không dựa vào body chứa chữ “proxy login”. `Accept: application/json` của client không đảm bảo proxy trả JSON.

### 2.4. Khi nào một proxy dùng 403 thay 407?

Một proxy có thể **đã nhận diện client** nhưng không cho phép truy cập một đích hoặc một method, ví dụ chính sách không cho CONNECT tới port bị cấm. Tùy loại policy và triển khai, proxy có thể từ chối bằng **403 Forbidden** thay vì 407.

**407** yêu cầu client cung cấp credential proxy theo challenge; **403** thể hiện từ chối thực hiện. Không tự giả định mọi 403 từ proxy có thể sửa bằng cách nhập lại mật khẩu.

## 3. Bốn header quan trọng: hai cặp dành cho hai bên nhận

| Bên yêu cầu xác thực | HTTP status | Header challenge trong response | Header credential trong request |
|---|---|---|---|
| **Origin / protected resource** | **`401 Unauthorized`** | **`WWW-Authenticate`** | **`Authorization`** |
| **HTTP forward proxy** | **`407 Proxy Authentication Required`** | **`Proxy-Authenticate`** | **`Proxy-Authorization`** |

### 3.1. Cặp của origin: WWW-Authenticate và Authorization

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Client đáp lại với credential dành cho origin:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS_API>

```

Ở đây `Bearer` là authentication scheme. Origin kiểm tra issuer/audience/token purpose, rồi scope/owner/tenant/permission theo API contract.

### 3.2. Cặp của proxy: Proxy-Authenticate và Proxy-Authorization

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Cache-Control: no-store
Content-Length: 0

```

Client có thể đáp lại với credential dành cho proxy:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <PROXY_ACCOUNT_SECRET_AS_BASE64>

```

Đây là **request CONNECT tới proxy**, không phải request GET ở Orders API. Mật khẩu của proxy không phải JWT access token và **không được tự chuyển sang `Authorization` gửi origin**.

### 3.3. Header chỉ giống tên, không thể hoán đổi

Các trường sau là **hai cách xác thực hoàn toàn khác nhau**:

```http
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
Proxy-Authorization: Basic <PROXY_ACCOUNT_SECRET_AS_BASE64>
```

**Không** xử lý bằng cách:

- Copy `Authorization` sang `Proxy-Authorization` khi gặp 407.
- Copy `Proxy-Authorization` sang `Authorization` khi gặp 401.
- Gửi refresh token của OAuth tới proxy để “mở mạng”.
- Đổi proxy password thành JWT “vì API dùng Bearer”.
- Gửi cả hai credentials tới host không được phép nhận chúng.

### 3.4. Realm không đồng nghĩa permission

`realm="corporate-proxy"` là một **realm/protection-space hint** của challenge, **không phải role** `corporate-proxy` hoặc quyền API `orders:write`. Nó có thể giúp xác định phạm vi credential mà proxy chấp nhận, nhưng client còn phải gắn credential với **đúng proxy host/port/scheme và trust policy**.

Tương tự, `realm="orders"` trong Bearer challenge không có nghĩa token tự chứa role `orders`.

### 3.5. Authorization dành cho origin có thể đi qua proxy thế nào?

Với **HTTP không mã hóa** qua forward proxy, client có thể gửi cả `Proxy-Authorization` và `Authorization` trong một request tới proxy. Proxy là trung gian thấy HTTP headers, nên có rủi ro lộ token của origin.

Với **HTTPS qua CONNECT tunnel**, client thường gửi `Proxy-Authorization` ở request CONNECT tới proxy, sau đó thiết lập TLS tới origin **bên trong tunnel**; origin `Authorization` nằm trong lưu lượng HTTPS được mã hóa tới origin, không mặc định lộ cho proxy không chặn TLS.

Đây là một khác biệt cốt lõi về **kết nối và ranh giới bảo mật**, được trình bày chi tiết ở phần tiếp theo.

## 4. HTTPS qua forward proxy: CONNECT, 407 và tunnel

Đây là tình huống thường gặp nhất trong các lỗi 407 của công cụ phát triển. Client cần gọi `https://api.example.test:443`, nhưng mạng yêu cầu đi qua forward proxy `proxy.example.test:3128`. Client sẽ thiết lập **HTTP CONNECT tunnel** đến host/port của đích qua proxy, rồi bắt đầu phiên TLS với origin trên đường hầm đó.

### 4.1. Mô hình kết nối

```mermaid
sequenceDiagram
    participant C as Java/cURL Client
    participant P as Corporate Forward Proxy
    participant O as Orders Origin
    C->>P: CONNECT api.example.test:443 (chưa có proxy credential)
    P-->>C: 407 + Proxy-Authenticate
    Note over C: Chọn credential proxy được cấu hình đáng tin
    C->>P: CONNECT api.example.test:443 + Proxy-Authorization
    Note over P: Xác minh proxy account + destination policy
    P-->>C: 200 Connection Established
    Note over C,O: TLS handshake đến origin qua tunnel
    C->>O: HTTPS GET /v1/orders/812 + Authorization Bearer
    Note over O: Xác minh access token, scope, owner, tenant
    O-->>C: HTTPS 200 hoặc 401/403
```

Sơ đồ minh họa một proxy **chuyển tiếp tunnel thông thường**, không thực hiện TLS interception. Nếu tổ chức triển khai TLS interception có kiểm soát thì mô hình trust/chứng chỉ và khả năng quan sát lưu lượng sẽ khác.

### 4.2. Lượt đầu: proxy thách thức client

Client gửi request **cho proxy**:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

Proxy yêu cầu xác thực:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp-outbound"
Cache-Control: no-store
Content-Length: 0

```

Tại thời điểm này **tunnel chưa được thiết lập**. Client chưa thực hiện một HTTP GET bên trong TLS với Orders API; origin có thể chưa thấy request nào. **Không nên dùng `401 invalid_token` trong ứng dụng để mô tả sự kiện này.**

### 4.3. Lượt hai: credential của proxy

Nếu proxy và chính sách client hỗ trợ Basic, client có thể gửi một CONNECT mới:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <PROXY_USER_PASSWORD_BASE64>

```

Proxy kiểm tra account/scope cho phép kết nối tới đích, rồi có thể đáp:

```http
HTTP/1.1 200 Connection Established

```

Đây là **response thành công đối với CONNECT**, không phải `200 OK` của `GET /v1/orders/812`. Sau khi chuyển sang chế độ tunnel, các bytes tiếp theo là lưu lượng giao thức được truyền qua tunnel, thường bắt đầu bằng **TLS handshake** tới `api.example.test`.

Nếu client không có proxy credential hợp lệ hoặc proxy từ chối đích, tunnel **không được mở**. Client phải xử lý 407 hoặc lỗi policy, không gửi origin Bearer token ở tầng CONNECT.

### 4.4. Lượt ba: TLS tới origin và HTTP request bên trong tunnel

Sau CONNECT thành công, client xác minh certificate/hostname của origin trong TLS handshake. Chỉ sau đó client mới gửi HTTP request tới Orders API:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_API_ACCESS_TOKEN>
Accept: application/json

```

Origin có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

Lúc này **proxy authentication đã vượt qua**, nhưng **origin authentication còn thất bại**. Làm mới Bearer token theo OAuth flow được cấp phép có thể hợp lý với GET, nhưng nó **không liên quan** việc nhập proxy password.

### 4.5. Phân biệt hai mã 200 trong một kết nối

Trong quy trình HTTPS qua proxy:

1. **`200` của CONNECT:** proxy đã cho phép tunnel.
2. **`200` của GET HTTPS:** origin đã xử lý request và trả success.

Client không nên trả body của “200 Connection Established” như JSON nghiệp vụ. Thư viện HTTP thường xử lý CONNECT và chỉ lộ response của request HTTPS cuối cùng; khi debug proxy cần quan sát **cả handshake/tunnel phase** theo công cụ phù hợp.

### 4.6. Proxy biết được gì khi dùng CONNECT?

Một forward proxy chỉ chuyển tiếp tunnel thông thường thường biết:

- Client kết nối tới proxy.
- Đích CONNECT (hostname/port trong request).
- Thông tin proxy account được trình bày trực tiếp với proxy.
- Thời điểm, lượng dữ liệu, trạng thái tunnel và một số metadata kết nối.

Khi TLS được thiết lập đúng tới origin, **HTTP headers bên trong TLS như `Authorization` và body** không mặc nhiên được proxy nhìn thấy ở dạng plaintext. Tuy nhiên TLS interception, endpoint monitoring, proxy có chức năng giải mã có chính sách, hoặc cấu hình sai có thể thay đổi điều đó.

Đừng tuyên bố “HTTPS proxy không thể đọc gì”; proxy vẫn nắm giữ thông tin CONNECT và metadata, và tổ chức có thể triển khai interception với trust store của client.

### 4.7. CONNECT thất bại khác TLS thất bại

| Giai đoạn | Lỗi ví dụ | Có thể kết luận? |
|---|---|---|
| Chưa kết nối được proxy | DNS failure, TCP refused, timeout | Chưa có status HTTP từ proxy |
| Proxy nhận CONNECT, trả 407 | `Proxy-Authenticate` challenge | Proxy yêu cầu credential |
| Proxy trả 403 cho CONNECT | Destination/port bị policy cấm | Không mặc nhiên do token API |
| Proxy trả 200 cho CONNECT | Tunnel được chấp nhận | **Chưa** chứng minh TLS origin thành công |
| TLS handshake tới origin thất bại | Certificate/hostname verification fail | Chưa có origin HTTP response đáng tin |
| TLS thành công, origin trả 401 | `WWW-Authenticate: Bearer` | Xác thực origin thất bại |
| Origin trả 403 | Thiếu quyền object/tenant hoặc policy | Không tự kết luận credential proxy sai |

Việc phân biệt đúng **giai đoạn** là cách nhanh nhất tránh debug nhầm 407 thành lỗi JWT.

## 5. HTTP request-target: tại sao thấy URL đầy đủ ở proxy?

HTTP/1.1 hỗ trợ các dạng **request-target** khác nhau. Việc client kết nối trực tiếp origin hay qua forward proxy ảnh hưởng dạng request line mà proxy thấy.

### 5.1. Origin-form khi gửi tới origin

```http
GET /v1/orders/812?view=summary HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_TOKEN>

```

Ở đây request-target là **đường dẫn và query**. Host/authority xác định origin theo HTTP request.

### 5.2. Absolute-form khi gửi request HTTP qua forward proxy

```http
GET http://public.example.test/docs?lang=vi HTTP/1.1
Host: public.example.test
Proxy-Authorization: Basic <PROXY_CREDENTIAL>

```

Ở đây request-target là **URI đầy đủ**. Nó giúp proxy biết cần chuyển request tới origin nào. Không vì URL có dạng đầy đủ mà request tự được mã hóa; với `http://`, nội dung HTTP có thể đi qua chặng client–proxy dưới dạng plaintext nếu không có TLS bảo vệ chặng đó.

### 5.3. Authority-form dành cho CONNECT

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <PROXY_CREDENTIAL>

```

Ở đây request-target là **host:port**, không phải một URL với path của endpoint. Vì vậy một proxy access log ghi `CONNECT api.example.test:443 407` không tự nói GET `/v1/orders/812` đã bị từ chối.

### 5.4. Dạng OPTIONS * và những nhầm lẫn

HTTP/1.1 còn có asterisk-form:

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

Đây là dạng request-target dành cho OPTIONS cấp server theo semantics HTTP, **không phải lệnh xác thực proxy**. Một CORS preflight `OPTIONS /v1/orders/812` thường dùng resource target, không giống `OPTIONS *`.

### 5.5. Redirect không đồng nghĩa chuyển proxy

`Location` trong response 3xx chỉ ra đích request tiếp theo theo HTTP semantics. Nó **không tự trao credential proxy cho host mới**. Khi đích thay đổi scheme/host/port, HTTP client cần đánh giá:

- Có còn dùng cùng proxy theo PAC/NO_PROXY/routing không?
- Proxy credential áp dụng cho proxy mới không?
- Origin `Authorization` có được gửi tới destination mới không?
- Method và body có thể bị thay đổi/replayed theo loại redirect không?

Không copy một tập headers nguyên vẹn vào mọi hop chỉ vì thư viện đã nhận `Location`.

## 6. Proxy authentication trong HTTP/2 và HTTP/3

**Ngữ nghĩa authentication** của 407 không thay đổi chỉ vì phiên bản HTTP khác. Thay đổi chủ yếu là **framing, header representation, connection/stream management**.

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status code | `HTTP/1.1 407 Proxy Authentication Required` | `:status: 407` | `:status: 407` |
| Request method | Request line | `:method` pseudo-header | `:method` pseudo-header |
| CONNECT target | `CONNECT host:port HTTP/1.1` | `:method: CONNECT` + `:authority: host:port` | CONNECT semantics qua HTTP/3 |
| Challenge | `Proxy-Authenticate` header | `proxy-authenticate` header field | `proxy-authenticate` header field |
| Credential | `Proxy-Authorization` header | `proxy-authorization` header field | `proxy-authorization` header field |
| Header encoding | Textual HTTP/1.1 fields | HPACK header block | QPACK header block |
| Dữ liệu tunnel | Bytes sau CONNECT 2xx | DATA frames/stream theo CONNECT | HTTP/3 streams, nếu mode được hỗ trợ |

### 6.1. HTTP/2 CONNECT minh họa

Thông điệp logic trước khi mã hóa header block có thể biểu diễn:

```text
:method: CONNECT
:authority: api.example.test:443
proxy-authorization: Basic <PROXY_CREDENTIAL>
```

Proxy có thể trả:

```text
:status: 407
proxy-authenticate: Basic realm="corp-outbound"
```

hoặc `:status: 200` khi tunnel thành công. **HTTP/2 không mang reason phrase** như `Proxy Authentication Required` trên wire.

Đối với CONNECT truyền thống trong HTTP/2, request **không đơn giản là GET với `:path`/`:scheme` bắt buộc giống request thường**. Dùng thư viện/protocol implementation hỗ trợ CONNECT, không tự xây pseudo-headers sai chuẩn.

### 6.2. HTTP/3 và proxy tunneling

Trong HTTP/3, status và field semantics vẫn là HTTP, nhưng streams chạy trên QUIC và header compression dùng QPACK. CONNECT và các mở rộng tunneling trong các trường hợp khác nhau cần client/proxy hỗ trợ đúng protocol/profile; không mặc định một cấu hình HTTP/1.1 proxy đương nhiên hoạt động theo HTTP/3.

**HTTP/3 không biến lỗi 407 thành lỗi QUIC**, và một QUIC/TLS connection failure trước HTTP response cũng **không tự bằng 407**.

### 6.3. Kết nối proxy và kết nối origin có thể dùng HTTP versions khác nhau

Ví dụ:

```text
Client --HTTP/1.1 CONNECT--> Proxy
Client ==TLS qua tunnel==> Origin
Client --HTTP/2 trong TLS--> Origin
```

Trường hợp này proxy handshake hiển thị HTTP/1.1 407/200, còn request nghiệp vụ có thể sử dụng HTTP/2. **Không suy rằng cả hai chặng phải cùng HTTP version**.

### 6.4. Không retry tunnel vô hạn

HTTP/2/3 multiplexing có thể khiến nhiều streams cùng thất bại nếu proxy connection/authentication bị lỗi. Client nên có retry/circuit breaker và credential policy rõ, không biến mỗi request thành một vòng lặp 407 mới làm cạn connection pools.

Khi request có body streaming hoặc side effect, một tunnel/connection failure **không chứng minh** origin chưa xử lý thao tác trước đó. Cần idempotency/reconciliation nếu request đã có thể được gửi qua tunnel thành công rồi connection mất.

## 7. 407, 401, 403, 404, 429, 502, 504 và 511: không chẩn đoán bằng mỗi chữ “auth”

HTTP status cho biết loại kết quả theo ngữ nghĩa giao thức, nhưng chưa đủ cho biết **tầng mạng nào tạo response**. Việc đọc đồng thời status, challenge header, URI/method, proxy config và logs giúp phân biệt.

| Status | Ý nghĩa ngắn | Header/tín hiệu nổi bật | Có nhất thiết liên quan tài khoản origin? |
|---|---|---|---|
| **`401 Unauthorized`** | Protected resource cần credential hợp lệ | `WWW-Authenticate` | Thường là HTTP authentication của origin/gateway thay origin |
| **`407 Proxy Authentication Required`** | Proxy cần xác thực client | `Proxy-Authenticate` | **Không** |
| **`403 Forbidden`** | Thành phần HTTP hiểu nhưng từ chối thực hiện | Policy message; không bắt buộc auth challenge | **Không**; có thể origin, proxy hoặc WAF |
| **`404 Not Found`** | Tài nguyên không có/được che giấu | Có thể không có challenge | Có thể do origin policy, không suy là proxy password sai |
| **`408 Request Timeout`** | Request chưa được nhận đầy đủ trong thời gian giới hạn theo HTTP semantics | Status + source | Không tự chứng minh thiếu credential |
| **`429 Too Many Requests`** | Rate limit | Có thể `Retry-After` | Có thể do proxy/gateway/origin quota |
| **`502 Bad Gateway`** | Intermediary nhận lỗi upstream | Gateway logging | Không tự là 407 |
| **`503 Service Unavailable`** | Dịch vụ tạm không sẵn sàng | Có thể `Retry-After` | Không tự là lỗi credential |
| **`504 Gateway Timeout`** | Intermediary không nhận upstream kịp | Gateway timeout logs | Không tự chứng minh request chưa xử lý |
| **`511 Network Authentication Required`** | Cần xác thực để có quyền truy cập mạng | Thường gặp trong captive portal/network access | **Không** giống HTTP proxy 407 |

### 7.1. 401 của origin và 407 của proxy có thể xảy ra nối tiếp

Một hành trình hợp lệ:

```text
CONNECT (chưa có proxy credential) -> 407
CONNECT (có proxy credential)      -> 200, tunnel mở
TLS tới origin                     -> thành công
GET với access token hết hạn       -> 401 + WWW-Authenticate Bearer
GET với access token mới           -> có thể 200 hoặc 403 theo API policy
```

Không lấy số lần 407 đã xử lý để kết luận GET bên trong tunnel đã được thực hiện. **Từng lượt là một request/response khác nhau**.

### 7.2. 403 sau khi proxy authentication thành công

Proxy có thể trả 403 vì chính sách:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html><body>Destination not allowed</body></html>
```

Nếu account proxy hợp lệ nhưng đích nằm ngoài allowlist, nhập lại password có thể không giúp. Cần xem **destination policy, firewall, port rules và proxy logs**.

Tương tự, một WAF trước Orders API có thể trả 403 ngay cả khi Bearer token origin hợp lệ. Status 403 không cho biết chắc application controller đã đánh giá quyền trên order.

### 7.3. 511 từ captive portal không phải 407

Một mạng Wi‑Fi khách sạn có thể chặn HTTP request để yêu cầu user đăng nhập/đồng ý điều khoản truy cập mạng. Status **`511 Network Authentication Required`** được định nghĩa cho trường hợp access-network authentication (RFC 6585), **khác HTTP proxy-authentication framework**.

Không gửi `Proxy-Authorization` chứa mật khẩu proxy doanh nghiệp đến captive portal. Đánh giá mạng có tin cậy không trước khi gửi tài khoản, đặc biệt khi captive portal dẫn tới trang HTTPS/hostname bất thường.

### 7.4. 502/504 sau CONNECT cần phân biệt giai đoạn

- Nếu proxy trả `502` **trước khi tunnel mở**, nó có thể không kết nối được upstream/destination.
- Nếu CONNECT đã thành công nhưng client mất TLS session hoặc nhận 504 ở một proxy/gateway bên trong đường tới origin, trạng thái request nghiệp vụ phụ thuộc chặng đã đi.
- Nếu đã gửi `POST` tạo payment mà mất response, **không tự retry mù** chỉ vì status 504.

Với request GET idempotent, retry có giới hạn đôi khi hợp lý; với POST/PATCH có side effect cần **idempotency key hoặc tra trạng thái** theo API contract.

### 7.5. 407 không phải 407 “từ JWT”

Bearer token của một protected API có thể bị từ chối với `401 invalid_token` hoặc `403 insufficient_scope`. **OAuth2 bearer authentication theo RFC 6750 không mặc định dùng 407.**

Chỉ khi một proxy được thiết kế để dùng một Bearer-compatible scheme trong **Proxy-Authenticate** thì proxy mới có thể chấp nhận Bearer credentials riêng của nó, theo contract. Không tự lấy access token dành cho Orders API làm token cho proxy.

## 8. Basic, Digest, Negotiate: proxy yêu cầu scheme nào?

**Challenge** trong `Proxy-Authenticate` có một **authentication scheme** (ví dụ Basic, Digest, Negotiate) và các tham số tùy scheme.

### 8.1. Basic: Base64 không phải encryption

Proxy có thể thách thức:

```http
Proxy-Authenticate: Basic realm="office-network"
```

Một Basic credential điển hình có cấu trúc:

```text
username:password
       |
       v
Base64 encode của user-pass octets theo scheme
       |
       v
Proxy-Authorization: Basic <BASE64_RESULT>
```

**Base64 chỉ là encoding, không bảo mật mật khẩu.** Ai thấy giá trị Basic có thể decode. Không bao giờ coi `Basic ZGVtbzpwYXNzMTIz` là “đã mã hóa đủ an toàn” chỉ vì trông khác plaintext (chuỗi này tương ứng một credential demo, không được dùng làm mật khẩu thật).

Phải bảo vệ **client-to-proxy hop** bằng transport trust thích hợp, ưu tiên proxy hỗ trợ TLS và xác minh chứng chỉ theo kiến trúc, hoặc dùng scheme/protocol doanh nghiệp phù hợp. Việc đích **HTTPS** không tự mã hóa một header Basic gửi tới **HTTP proxy plaintext** trước khi CONNECT.

### 8.2. Digest và các cơ chế challenge-response

Proxy có thể đề nghị Digest:

```http
Proxy-Authenticate: Digest realm="office-network", nonce="<SERVER_NONCE>", algorithm=SHA-256, qop="auth"
```

Credential đáp ứng phụ thuộc thuật toán, nonce, method, request target và các quy tắc của scheme. Không gửi một Base64 của user:password để “đáp lại Digest” — **Basic và Digest khác giao thức**.

Sử dụng library có hỗ trợ scheme cần thiết thay vì tự triển khai tính toán, nonce count, protection space hoặc replay handling. Một số hệ thống legacy có profile khác; kiểm tra security requirements và tương thích phiên bản.

### 8.3. Negotiate/Kerberos và proxy SSO

Mạng doanh nghiệp có thể gửi:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Content-Length: 0

```

Tùy hệ thống, client có thể dùng cơ chế **Negotiate/SPNEGO/Kerberos** với principal và service principal name phù hợp. Điều này cần cấu hình hệ điều hành, domain/identity, trust và proxy; không tự suy từ `Negotiate` rằng user/password phải được gửi dưới dạng Basic.

Một số cơ chế enterprise legacy dựa trên **connection-oriented authentication** hoặc nhiều vòng trao đổi. Multiplexing/reuse connection, connection pool và proxy failover có thể ảnh hưởng handshake. Client nên dùng thư viện/platform hỗ trợ scheme và chính sách đó, thay vì copy một challenge token vào mọi request hay mọi origin.

### 8.4. Proxy có thể đưa nhiều challenges

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Proxy-Authenticate: Basic realm="fallback"
Content-Length: 0

```

Client cần chọn scheme **được hỗ trợ và được policy cho phép**. Không tự động **downgrade xuống Basic** chỉ vì thấy Basic cũng có mặt nếu đường truyền không bảo mật hoặc tổ chức yêu cầu Negotiate.

### 8.5. Phân tích header đúng grammar

Một challenge có thể chứa nhiều auth-params:

```http
Proxy-Authenticate: Digest realm="office-network", nonce="abc,def", qop="auth"
```

**Dấu phẩy** có thể nằm trong quoted string và còn dùng để phân tách auth-params/challenges. Code `value.split(",")` không phải parser đúng cho mọi authentication header.

Khi một response có nhiều trường `Proxy-Authenticate`, thư viện cần duy trì đúng thứ tự/giá trị theo rules, xử lý scheme case-insensitive ở mức tên scheme, và bảo vệ token/parameter values khỏi lỗi parse. Nên dùng HTTP authentication library được bảo trì.

### 8.6. Không phải `Proxy-Authorization` luôn có mặt ở lần đầu

Một client có thể bắt đầu bằng request không kèm proxy credentials, nhận 407, rồi gửi request khác với credential đã được chọn. Một số clients có thể **preemptively** gửi proxy credentials cho proxy đã biết và được trust. Cả hai cách cần:

- Không gửi credentials tới proxy chưa được xác minh.
- Áp dụng phạm vi host/port/scheme và challenge policy.
- Không ghi secret vào logs hoặc URL.
- Giới hạn vòng challenge/retry.

Preemptive proxy auth không phải cách để vượt qua cơ chế challenge; chỉ hợp lý khi client đã biết rõ proxy và credential scheme.

## 9. Phạm vi Proxy-Authorization, proxy chaining và trust boundary

### 9.1. Proxy-Authorization thường dành cho proxy tiếp nhận

Theo HTTP semantics, `Proxy-Authorization` **áp dụng cho proxy nhận request kế tiếp** yêu cầu authentication bằng `Proxy-Authenticate`. Nó **không mặc nhiên là header chuyển tới origin** hay một quyền toàn mạng.

```text
Client -- Proxy-Authorization P1 --> Forward Proxy P1
                                          |
                                          | chuyển request sau khi đã
                                          | xử lý credential của P1
                                          v
                                       Origin
```

Client **không gửi** mật khẩu P1 cho origin chỉ vì origin là destination cuối cùng.

### 9.2. Trường hợp nhiều proxies

```text
Client --> Proxy A --> Proxy B --> Origin
```

Trong một số hệ thống có nhiều proxies thuộc cùng administrative domain, cơ chế quản lý credential có thể cần **forward credential theo thỏa thuận chính sách** để vượt qua cả chuỗi. Điều này là **trường hợp đặc biệt có chủ đích**, không phải lời khuyên chuyển nguyên header `Proxy-Authorization` qua mọi intermediary.

Một proxy cần biết:

- Nó đang phục vụ cho client nào và được ủy quyền làm gì.
- Credential nào **chỉ dành cho nó**.
- Có được phép chuyển credential tới proxy kế tiếp thuộc cùng trust domain hay không.
- Khi nào phải loại bỏ header để tránh rò sang origin.
- Cách audit và redaction thông tin tại từng hop.

### 9.3. Proxy A trả 407 và Proxy B trả 407 là hai chuyện khác nhau

Giả sử:

```text
Client -> Proxy A: CONNECT api.example.test:443
Proxy A -> Client: 407 Basic realm="A"

Client -> Proxy A: CONNECT + Proxy-Authorization A
Proxy A -> Proxy B: cố mở tuyến mới
Proxy B -> Proxy A: 407 Negotiate realm="B"
```

Proxy A có thể cần cấu hình credential/giao thức cho Proxy B theo mạng quản trị; **client không nên tự suy credential A cũng đúng cho B**. Nếu proxy A chuyển 407 của B nguyên vẹn tới client, client vẫn cần biết rõ trust boundary trước khi gửi bất kỳ secret nào.

### 9.4. Connection reuse không biến origin thành proxy

HTTP clients có thể tái sử dụng TCP connection hoặc HTTP/2 streams tới proxy. Proxy authentication, đặc biệt với những scheme có tính connection-oriented, có thể chịu ràng buộc session/connection. Nhưng việc tái sử dụng **một proxy connection** không làm `Authorization` tới origin biến thành `Proxy-Authorization`.

Khi thay proxy giữa các requests (failover, load balancing, PAC change), client phải xem lại **credential scope**; đừng tự động gửi Basic password P1 cho P2.

### 9.5. Reverse proxy và API gateway không phải “forward proxy cần 407”

Trong một kiến trúc:

```text
Browser --> Reverse Proxy / WAF --> Orders Service
```

reverse proxy có thể kiểm tra user session/access token **thay mặt origin** và trả `401`/`403` cho browser. Nó có thể dùng authentication ở nội bộ giữa gateway và service, nhưng **điều đó không có nghĩa** browser cần gửi `Proxy-Authorization`.

**`407` được dùng khi client đang cần xác thực để dùng HTTP proxy như một intermediary**, không phải mã lỗi mặc định cho mọi sản phẩm có chữ “proxy” trong tên.

### 9.6. Đừng tin identity headers tự khai sau proxy

Một client ác ý có thể gửi:

```http
X-Authenticated-User: admin
X-Tenant-ID: other-tenant
```

Nếu gateway chuyển nguyên headers và origin tin ngay, có nguy cơ bypass authorization. Gateway phải **strip/overwrite** các header nhận diện do Internet client tự khai, và origin chỉ tin metadata được tạo qua kênh đã xác thực/được bảo vệ.

Proxy authentication **không thay thế** principal/resource/tenant authorization của origin.

## 10. TLS ở đâu? Bảo vệ credential proxy khác bảo vệ credential origin

Đây là điểm dễ gây sai sót: **HTTPS đích không bảo đảm mật khẩu proxy đã được mã hóa trên chặng client–proxy**.

### 10.1. HTTP proxy thường: HTTPS tới origin nhưng proxy hop có thể plaintext

```text
Client -- HTTP plaintext CONNECT / Proxy-Authorization --> HTTP Proxy
Client ========= TLS through tunnel ====================> HTTPS Origin
```

Nếu proxy được cấu hình `http://proxy.example.test:3128`, chặng client–proxy có thể là **HTTP plaintext**, kể cả URL đích là `https://api.example.test`. Khi dùng **Basic proxy authentication**, `Proxy-Authorization` có thể bị đọc bởi bên theo dõi mạng trên chặng ấy.

TLS **bên trong tunnel** bảo vệ nội dung request/response với origin (khi xác minh đúng certificate và không có TLS interception). Nhưng nó được thiết lập **sau** request CONNECT/407, nên **không tự bảo vệ Basic credential gửi trong CONNECT**.

### 10.2. HTTPS proxy: TLS client–proxy và TLS tới origin là hai lớp

Một HTTP proxy được truy cập qua TLS có thể có URI cấu hình `https://proxy.example.test:8443`:

```text
Client == TLS A == > HTTPS Proxy
        CONNECT + Proxy-Authorization nằm trong TLS A
        Proxy chấp nhận tunnel
Client == TLS B through proxy == > HTTPS Origin
        GET + Authorization Bearer nằm trong TLS B
```

**TLS A** bảo vệ chặng tới proxy và credential proxy. **TLS B** bảo vệ request gốc với origin. Client cần xác minh **chứng chỉ của proxy** và **chứng chỉ của origin** theo trust model.

Không tự giả định mọi HTTP client/JDK/cURL build hỗ trợ HTTPS proxy với cùng cách cấu hình. Nếu proxy chỉ hỗ trợ HTTP plaintext và Basic, cần đánh giá security policy (mạng bảo vệ, phương thức xác thực mạnh hơn hoặc proxy có TLS) thay vì mặc nhiên bỏ qua rủi ro.

### 10.3. TLS interception / enterprise inspection

Một số proxy tổ chức được cấu hình **TLS interception**: proxy kết thúc TLS với client bằng chứng chỉ được tin qua trust store doanh nghiệp, kiểm tra lưu lượng, rồi mở một TLS connection khác tới origin.

Khi đó proxy có thể thấy origin `Authorization`, headers và body ở lớp HTTP. Đây là kiến trúc security/trust cụ thể, **không phải** giả định mặc định của CONNECT tunneling.

Nếu ứng dụng phải bảo vệ dữ liệu rất nhạy cảm, cần xem chính sách kiểm tra TLS, retention/logging, certificate trust, loại dữ liệu được phép đi qua mạng doanh nghiệp và yêu cầu compliance. **Không tắt certificate verification** để “sửa” một sự cố 407.

### 10.4. HSTS không bảo vệ mật khẩu của một HTTP proxy

HTTP Strict Transport Security (HSTS) có thể giúp browser dùng HTTPS tới một origin theo chính sách. Nó không tự biến một HTTP proxy plaintext thành HTTPS proxy. Bảo vệ proxy credentials phải xét **chặng client–proxy**, không chỉ scheme của đích trong URL.

### 10.5. DNS và destination policy cũng có phạm vi

Khi dùng CONNECT, proxy có thể là bên resolve hostname của origin; trong cấu hình khác client có thể resolve trước, hoặc policy có thể dùng hostname/IP từ nhiều nguồn. Cần xác định:

- DNS cho proxy hostname do client xử lý như thế nào.
- DNS cho origin do proxy/client xử lý theo giao thức và thư viện nào.
- Proxy allowlist dựa trên hostname, IP, port hoặc chính sách khác.
- Có nguy cơ DNS rebinding, sai route hoặc policy inconsistent không.

Một 407 xảy ra **trước khi kiểm tra permission trên đơn hàng**; một DNS failure trước khi đến proxy **không phải 407**.

### 10.6. Ngăn credentials rò qua log

Tuyệt đối tránh ghi nguyên:

```http
Proxy-Authorization: Basic <PROXY_CREDENTIAL>
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
Cookie: __Host-session=<SESSION_ID>
```

vào access logs, trace, debug bundles, support tickets, terminal transcript hoặc crash dumps. Nên lưu **proxy ID, request ID, destination host/port, status, scheme, thời gian**, cùng metadata có kiểm soát; redact credentials theo chính sách.

Khi bật verbose HTTP logging ở Java/cURL, phải kiểm tra secret masking trước khi chia sẻ kết quả. **Token được Base64-encode vẫn là secret**.

## 11. Cấu hình proxy đúng: browser, OS, môi trường, SDK và container

Một lỗi 407 có thể xuất hiện “bất ngờ” vì một proxy được cấu hình ở **hệ điều hành, biến môi trường, PAC, JVM, service mesh, CI runner hoặc công cụ build**, dù code ứng dụng không đề cập proxy.

### 11.1. Các lớp cấu hình phổ biến

| Nguồn cấu hình | Ví dụ | Rủi ro chẩn đoán |
|---|---|---|
| **Browser / OS proxy settings** | Proxy thủ công hoặc chính sách quản trị | Browser dùng proxy mà terminal chưa chắc dùng |
| **PAC / WPAD** | Script chọn proxy tùy URL/host | Một endpoint đi proxy A, endpoint khác đi trực tiếp |
| **Environment variables** | `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` hoặc biến chữ thường | Công cụ có quy tắc đọc/ưu tiên khác nhau |
| **JVM options / ProxySelector** | `http.proxyHost`, `https.proxyHost`, system proxies | Java SDK có thể khác cURL |
| **CI / container configuration** | Biến môi trường trong job/pod | Development laptop được, CI nhận 407 |
| **Application HTTP client** | Explicit proxy selector, proxy authentication provider | Có thể override cấu hình OS |
| **Egress gateway/service mesh** | Tầng outbound policy riêng | 403/407 có thể không đến từ proxy mong đợi |

Không giả định mọi thư viện hỗ trợ cả `HTTP_PROXY` và `HTTPS_PROXY` giống nhau. Một số xử lý **biến chữ hoa/chữ thường khác nhau**, một số vô hiệu hóa các tên biến nhất định để giảm nguy cơ injection, đặc biệt `HTTP_PROXY` trong môi trường CGI.

### 11.2. Ý nghĩa của HTTPS_PROXY dễ bị hiểu sai

Ví dụ:

```text
HTTPS_PROXY=http://proxy.example.test:3128
```

Trong nhiều công cụ, điều đó nghĩa là **HTTPS destinations đi qua một proxy được tiếp cận bằng HTTP**. Nó **không tự đồng nghĩa** chặng client–proxy được TLS bảo vệ. Giá trị proxy URI thường xác định scheme **của proxy endpoint**, không phải scheme của origin.

Ngược lại:

```text
HTTPS_PROXY=https://proxy.example.test:8443
```

thường nói client kết nối **TLS tới proxy** nếu công cụ hỗ trợ HTTPS proxy. Cần xác minh config thực tế và certificate thay vì suy từ **tên** biến.

### 11.3. NO_PROXY và bypass

Một công cụ có thể hỗ trợ `NO_PROXY`/`no_proxy` để chỉ định hosts/domains không cần dùng proxy:

```text
NO_PROXY=localhost,127.0.0.1,.internal.example.test
```

Cú pháp wildcard, port, CIDR và matching rules **khác nhau giữa clients**, nên không copy một giá trị rồi khẳng định mọi Java/cURL/browser đều hiểu giống nhau.

**Không cố ý bypass proxy bảo mật của tổ chức** chỉ để làm mất 407. Nếu dịch vụ nội bộ được phép bypass, hãy cấu hình theo policy. Một 407 biến mất khi đi trực tiếp có thể chỉ cho thấy request **không còn qua proxy**, không chứng minh proxy authentication đã được sửa.

### 11.4. PAC và những trường hợp chỉ lỗi ở một URL

PAC có thể chọn tuyến theo host/scheme:

```text
api-a.example.test -> PROXY proxy-a.example.test:3128
api-b.example.test -> PROXY proxy-b.example.test:8080
internal.example.test -> DIRECT
```

Đây là sơ đồ đầu ra minh họa, không phải mã PAC. Khi chỉ một endpoint nhận 407:

1. Xác định proxy **thực sự được chọn** cho URI đó.
2. Xem proxy và phương thức authentication mà client đã sử dụng.
3. Kiểm tra account có được phép dùng proxy/đích đó không.
4. Đối chiếu logs theo request ID và thời gian.
5. Không tự áp credential proxy A cho proxy B.

### 11.5. Browser và ứng dụng server có thể đi hai đường khác nhau

Browser có thể sử dụng policy proxy do OS quản lý, còn ứng dụng Java chạy trong container lại dùng `ProxySelector` riêng. Vì vậy:

```text
Browser -> proxy.company -> internet  (407)
Java container -> direct egress       (connection timeout)
```

hoặc ngược lại. **Không suy từ việc browser vào web được rằng Java HttpClient đã xác thực proxy thành công.**

### 11.6. Proxy trust và origin trust là hai cấu hình

Một proxy có certificate riêng và origin có certificate riêng. Nếu library hỗ trợ HTTPS proxy, cần đánh giá trust store/certificate của từng bên, không import bất kỳ CA lạ nào vào trust store toàn cục chỉ để dập một lỗi certificate.

Khi cần thay trust config, làm theo chính sách quản trị tin cậy của tổ chức. **Không dùng trust-all SSLContext hoặc `curl --insecure`** để đi qua 407.

## 12. Trình duyệt, JavaScript fetch và CORS: vì sao không tự đặt Proxy-Authorization?

Ở browser, việc chọn proxy và xác thực proxy thuộc **network stack/cấu hình browser hoặc hệ điều hành**, không phải một header ứng dụng JavaScript được tự do phát tới bất kỳ đích nào.

### 12.1. Proxy-Authorization là header bị hạn chế trong browser

Đoạn sau **không phải một cách hợp lệ để browser JS giải quyết 407**:

```javascript
// Ví dụ cố ý sai: browser không cho script tự đặt Proxy-Authorization.
fetch("https://api.example.test/v1/orders/812", {
  headers: {
    "Proxy-Authorization": "Basic <PROXY_PASSWORD>"
  }
});
```

Trong Fetch/browser security model, các request header names có tiền tố `Proxy-` được dành riêng và bị hạn chế; script không thể tự xử lý proxy authentication như HTTP client cấp thấp. Proxy credentials phải được cung cấp qua cơ chế browser/network configuration được phép.

### 12.2. Authorization của origin là việc khác

Browser JS có thể, theo policy và credential model của ứng dụng, gửi Bearer token cho API:

```javascript
async function readOrder(orderId, accessToken) {
  const response = await fetch(
    "https://api.example.test/v1/orders/"
      + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json, application/problem+json"
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    throw new Error("Origin authentication chưa hợp lệ");
  }
  if (response.status === 403) {
    throw new Error("Không có quyền trên order");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return response.json();
}
```

Đoạn code giả định frontend **đã được cấp** access token hợp lệ đúng audience. Nó **không** giải quyết 407, không cấp token và không mô tả cách lưu token an toàn.

### 12.3. Một 407 có thể không hiển thị như Response tới JavaScript

Browser có thể xử lý proxy challenge ở tầng network/browser UI, hoặc request thất bại khiến `fetch` reject như lỗi kết nối, tùy cấu hình và chính sách. Vì thế:

- Script có thể **không đọc được trực tiếp** `response.status === 407`.
- Lỗi `TypeError: Failed to fetch` **không chứng minh** request nhận 401 của origin.
- Cần xem proxy settings, browser network diagnostics, policy log và đường đi thực.
- Không tự chuyển sang “refresh Bearer token” khi lỗi gốc là 407.

### 12.4. CORS preflight không giải quyết proxy authentication

Với `Authorization` header cross-origin, browser thường gửi CORS preflight:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Đây là request thuộc **CORS protocol của browser** để kiểm tra cross-origin policy. Nếu proxy chặn tuyến và trả 407 trước khi tới origin, việc origin cấu hình:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Headers: Authorization
```

**không tự làm proxy chấp nhận client**. CORS và proxy authentication hoạt động ở **hai lớp quyết định khác nhau**.

### 12.5. Trường hợp 401 của origin bị CORS che

Sau khi proxy auth thành công, origin có thể thật sự trả 401 nhưng thiếu CORS headers hợp lệ trên nhánh lỗi. Browser JS có thể chỉ thấy CORS/network error thay vì đọc được `WWW-Authenticate`.

Để frontend xử lý origin authentication response, server cần áp dụng CORS policy trên cả response lỗi nếu contract yêu cầu; đọc `WWW-Authenticate` cross-origin có thể cần:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

**Expose header không cấp quyền**; nó chỉ ảnh hưởng script đọc response. Không được gửi proxy secret vào CORS headers.

### 12.6. Cookie/session login của origin vẫn không phải proxy login

Một ứng dụng browser sử dụng:

```http
Cookie: __Host-session=<SESSION_ID>
```

để xác thực phiên origin. Session cookie được gửi theo Domain/Path/SameSite/Secure/credentials mode của browser; nó **không** là thông tin đăng nhập forward proxy theo `Proxy-Authorization`.

Nếu user đã đăng nhập vào website nhưng browser vẫn nhận 407, cần xử lý **proxy login/configuration**, không bắt user đăng nhập ứng dụng lặp đi lặp lại. Ngược lại, vào mạng được rồi mà session hết hạn thì proxy account không thay user login.

## 13. Cache, redirect và content negotiation khi có proxy authentication

### 13.1. Cache không phải nơi lưu proxy password

Một proxy hoặc gateway có thể có hệ thống cache HTTP, nhưng **proxy authentication credentials là dữ liệu nhạy cảm**. Response 407 thường nên có chính sách không lưu khi chứa thông tin chẩn đoán hoặc khi có nguy cơ cache sai:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Cache-Control: no-store
Content-Length: 0

```

`Cache-Control: no-store` là **chỉ thị cho cache không lưu**, phù hợp để giảm nguy cơ lưu response lỗi nhạy cảm. Không nhất thiết mọi 407 bắt buộc có directive đó; response cacheability vẫn tuân theo HTTP caching rules (RFC 9111) và các chỉ thị thực tế.

Tránh:

- Cache một response 407 rồi phục vụ sai client/tuyến, khiến client nhập credential lặp lại.
- Lưu nguyên `Proxy-Authorization` vào cache key, access log hoặc telemetry.
- Giữ credential proxy trong một response body “debug” trả cho origin.
- Dùng proxy-auth credential của user A cho kết nối/user B khi context khác nhau.

### 13.2. Response riêng của origin không được trộn với proxy cache

Giả sử Alice đã qua proxy và origin trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":812,"owner":"alice"}
```

Một shared cache cấu hình sai có thể trả dữ liệu Alice cho Bob nếu không phân tách theo quyền/principal hoặc không tôn trọng directives.

Proxy authentication **không thay origin authorization và data isolation**. Với request có `Authorization`, shared cache chịu các hạn chế đặc biệt theo RFC 9111; với custom API key/cookie có thể cần policy riêng. Đừng coi một proxy đã cho client truy cập mạng là đủ để chia sẻ mọi response đã cache.

### 13.3. ETag và 304 không cho phép đi vòng proxy hoặc origin

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_TOKEN>
If-None-Match: "order-812-v3"

```

Một response `304 Not Modified` không chứa response content và chỉ liên quan **conditional request/cache validation**, không tạo quyền authentication. Nếu access token origin đã bị thu hồi hoặc proxy yêu cầu account mới, **ETag khớp không có tác dụng bỏ qua hai chính sách đó**.

Một cache nhận response của request có authorization phải tuân thủ cả cache rules và khả năng dùng representation của principal hiện tại.

### 13.4. Redirect và phạm vi credentials

Giả sử origin trả:

```http
HTTP/1.1 302 Found
Location: https://files.example.test/export/812
Content-Length: 0

```

Client có thể cần:

1. Quyết định origin mới có được nhận Bearer token của Orders API không (thường **không** nếu audience/host khác).
2. Quyết định URI mới có đi qua **cùng proxy** hay proxy khác theo config.
3. Xác định proxy mới có được nhận proxy credential cũ không.
4. Kiểm tra URL/scheme/port, redirect count, method và body replay.
5. Không gửi secret sang `http://` plaintext khi ban đầu dùng HTTPS.

**407 không phải một redirect.** Nó không có nghĩa “chuyển đến trang login origin theo Location” giống một số luồng web. Proxy có thể chủ động trình bày giao diện authentication, nhưng client phải hiểu đó là xác thực của proxy, không tự áp dụng OAuth token refresh của origin.

### 13.5. Content negotiation không thay đổi bên xác thực

Client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Authorization: Bearer <ORDERS_TOKEN>

```

Nếu proxy trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html><body>Proxy login required</body></html>
```

client phải đọc **status và Content-Type thực nhận**, không cố parse HTML thành JSON chỉ vì request có `Accept: application/json`.

Với một origin API, body lỗi có thể là `application/problem+json` theo RFC 9457; proxy/WAF có thể có định dạng khác. Một code path kiểu “bất kỳ 4xx nào cũng là Problem Details” sẽ tạo thêm lỗi parsing che khuất nguyên nhân 407.

### 13.6. HEAD, 204 và 304 không có response content

Một HEAD request đi qua proxy có thể bị thách thức 407 trước khi origin nhận HEAD. Nhưng **method HEAD** nói response của request không có content body theo HTTP semantics; client cần dựa vào status/challenge/headers thay vì mong body JSON.

Tương tự, `204 No Content` và `304 Not Modified` không mang content theo semantics. Một proxy trả `200` cho CONNECT cũng không có một JSON “business result” tương ứng để parse; sau CONNECT 2xx là tunnel dữ liệu.

### 13.7. Proxy-Authorization là một header nhạy cảm đối với logs và caching

Tránh sao chép hoặc tái sử dụng `Proxy-Authorization` qua tầng:

```text
Browser / SDK
   -> Forward Proxy A: Proxy-Authorization A
   -> Forward Proxy B: chỉ theo policy nếu có quan hệ được tin
   -> Origin: KHÔNG nhận credential proxy của A/B theo mặc định
```

Với dữ liệu diagnosis, lưu account ID không nhạy cảm và request ID thay vì lưu Basic value. Nếu dùng SSO tokens ở proxy, chúng cũng có thể là bearer-like secrets và phải được bảo vệ.

## 14. Java 11 HttpClient: ProxySelector và Authenticator

Java có thể sử dụng `java.net.http.HttpClient` với **ProxySelector** để chọn proxy và **Authenticator** để cung cấp proxy credentials. Mục tiêu ví dụ là **giới hạn credential chỉ cho proxy đã được cấu hình**, không tự gửi password của proxy tới Orders API.

### 14.1. Mẫu cấu hình có kiểm tra đúng proxy

```java
import java.io.IOException;
import java.net.Authenticator;
import java.net.InetSocketAddress;
import java.net.PasswordAuthentication;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ProxyAuthenticationHttpClient {
    private static final String PROXY_HOST = "proxy.example.test";
    private static final int PROXY_PORT = 3128;

    public static void main(String[] args) {
        String proxyUser = System.getenv("PROXY_USER");
        String proxyPassword = System.getenv("PROXY_PASSWORD");

        if (proxyUser == null || proxyUser.isBlank()
                || proxyPassword == null || proxyPassword.isBlank()) {
            System.err.println("Cần proxy credentials của môi trường test.");
            return;
        }

        Authenticator proxyAuthenticator = new Authenticator() {
            @Override
            protected PasswordAuthentication getPasswordAuthentication() {
                // Quan trọng: chỉ cung cấp credentials cho PROXY,
                // không cung cấp cho HTTP origin khi origin trả 401.
                if (getRequestorType() != RequestorType.PROXY) {
                    return null;
                }
                if (!PROXY_HOST.equalsIgnoreCase(getRequestingHost())
                        || getRequestingPort() != PROXY_PORT) {
                    return null;
                }
                // Schema Basic chỉ dùng khi policy cho phép và
                // đường truyền tới proxy được bảo vệ thích hợp.
                if (!"basic".equalsIgnoreCase(getRequestingScheme())) {
                    return null;
                }
                return new PasswordAuthentication(
                        proxyUser, proxyPassword.toCharArray());
            }
        };

        HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                        new InetSocketAddress(PROXY_HOST, PROXY_PORT)))
                .authenticator(proxyAuthenticator)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            System.out.println("HTTP status (API-level nếu tunnel thành công): "
                    + response.statusCode());
            System.out.println("Content-Type: "
                    + response.headers()
                              .firstValue("Content-Type").orElse("(none)"));
        } catch (IOException e) {
            // Lỗi proxy CONNECT/407 có thể được HttpClient
            // báo thành I/O exception tùy JDK/challenge/config.
            System.err.println("Transport/Proxy error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request interrupted.");
        }
    }
}
```

**Giới hạn cần đọc kỹ:**

1. Đây là ví dụ **cấu hình và trust boundary**, không phải bảo đảm mọi JDK/HTTP proxy đều chấp nhận Basic với CONNECT. Một số bản Java mặc định **vô hiệu hóa Basic cho HTTPS tunneling** qua thuộc tính bảo mật/chính sách JDK như `jdk.http.auth.tunneling.disabledSchemes`.
2. **Không khuyến nghị tắt chính sách Basic bị vô hiệu hóa** chỉ để qua 407. Thay vào đó nên dùng proxy có TLS/phương thức authentication đáp ứng security policy, hoặc cấu hình approved by organization.
3. Java built-in `ProxySelector.of` biểu diễn proxy endpoint nhưng không làm proxy hop **tự trở thành HTTPS proxy có TLS**; xác minh khả năng và trust của thư viện/triển khai thực tế.
4. Callback chỉ trả credential khi `RequestorType.PROXY` **và** host/port/scheme mong đợi. Nếu nhận `401` từ origin, callback trả `null`, tránh lộ password cho origin.
5. `proxyPassword` vẫn là secret trong Java process; ví dụ đọc environment chỉ để minh họa. Production nên dùng secret manager và không in credentials trong logs/heap dumps.
6. `HttpClient.send()` thường trả `HttpResponse` khi origin trả 401/403, nhưng lỗi **CONNECT/proxy challenge** có thể được surfacing theo cách khác nhau tùy implementation, scheme và phase. Không tự tin status của mọi 407 đều là `response.statusCode()==407`.
7. `BodyHandlers.discarding()` tiêu thụ body hữu hạn khi có response, tránh giữ stream lỗi; với streaming handlers cần đóng/hủy đúng cách.
8. Không có Bearer token origin trong ví dụ. Nếu API yêu cầu token, nó phải được cung cấp riêng qua contract của Orders API, không phải bằng proxy password.

### 14.2. Hai Authenticator roles trong Java

`java.net.Authenticator` có thể nhận yêu cầu cho:

- **`RequestorType.PROXY`:** proxy authentication, liên quan 407.
- **`RequestorType.SERVER`:** authentication của HTTP server/origin, liên quan 401.

Đừng viết callback luôn trả một `PasswordAuthentication` bất kể requestor type; nó có thể khiến credential proxy được đề nghị cho origin hoặc host ngoài ý muốn.

### 14.3. Vì sao `407` có thể thành IOException trong Java?

Với HTTPS qua proxy, handshake CONNECT là bước **thiết lập đường truyền** trước request API. Thư viện HTTP có thể tự xử lý proxy challenge trong network stack; khi không mở được tunnel, nó có thể báo một IOException thay vì trả lại một response object của `GET`.

Một số thư viện/cấu hình cho phép quan sát 407 qua status trực tiếp, số khác phát một exception với thông tin proxy. Vì vậy **Java API contract và phiên bản client quyết định đường chẩn đoán**, không dùng một nhánh `if (status == 407)` duy nhất làm bảo đảm.

### 14.4. Không nên tự đính Proxy-Authorization trong request tới origin

Tránh:

```java
// Cố ý sai: không tự gửi proxy credential như application header.
HttpRequest wrong = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/v1/orders/812"))
        .header("Proxy-Authorization", "Basic <PROXY_SECRET>")
        .GET()
        .build();
```

Java `HttpClient` có thể giới hạn một số headers và quản lý proxy authentication nội bộ. Dù framework khác cho phép tạo header này, credential phải được gắn **đúng hop tới proxy**, không nhét bừa vào header list của origin request.

### 14.5. Origin 401 vẫn cần xử lý riêng

Giả sử proxy đã mở tunnel nhưng origin trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Khi đó Java client có thể cần một **access token dành cho Orders API** theo OAuth/API contract. Proxy `Authenticator` ở trên không tự cấp token đó. Không lấy proxy account để làm `Authorization: Bearer ...`.

## 15. cURL: xem 407, thử proxy auth và phân biệt origin 401

Các lệnh dùng domain `example.test` minh họa và cú pháp **shell Unix**. Chỉ thực hành với proxy/sandbox được phép. **Không nhập mật khẩu thật trực tiếp vào command line, source code, terminal history hoặc ticket hỗ trợ.**

### 15.1. Đi qua một HTTP proxy không gửi credential

```bash
curl --http1.1 \
  --proxy http://proxy.example.test:3128 \
  --noproxy "" \
  --max-time 15 \
  -i \
  https://api.example.test/v1/orders/812
```

Đối với HTTPS origin, cURL thường thiết lập **CONNECT tunnel**. Nếu proxy yêu cầu xác thực và client chưa trình bày credential, có thể thấy **407 và Proxy-Authenticate** ở pha CONNECT.

Lưu ý:

- `--proxy` chỉ định proxy cụ thể. `--noproxy ""` trong ví dụ nhằm **tránh các bypass rules có thể ảnh hưởng phép thử**; chỉ dùng khi chính sách mạng cho phép đi qua proxy đó.
- `--max-time 15` giới hạn thời gian toàn lệnh, tránh chờ vô hạn.
- `-i` yêu cầu in response headers, nhưng cURL có thể hiển thị/ẩn chi tiết CONNECT theo phiên bản và tùy chọn.
- Không có origin Bearer token trong request ví dụ. Nếu proxy auth thành công, origin có thể trả **401** vì API chưa được xác thực.

### 15.2. HTTPS proxy được bảo vệ bằng TLS

Khi công cụ, proxy và chính sách hỗ trợ **HTTPS proxy**:

```bash
curl --http1.1 \
  --proxy https://proxy.example.test:8443 \
  --proxy-user "$PROXY_USER" \
  --proxy-basic \
  --max-time 20 \
  -i \
  https://api.example.test/v1/orders/812
```

Tùy môi trường/cURL, khi chỉ đưa username, công cụ có thể **hỏi password tương tác** thay vì nhận password trên command line. Tránh `--proxy-user "user:plaintext-password"` trong terminal dùng chung vì có thể lộ qua history hoặc process diagnostics.

`--proxy-basic` ở đây chỉ chọn Basic scheme **nếu tổ chức cho phép** và TLS tới proxy được xác minh đúng. Nếu proxy dùng Negotiate/Digest hoặc không hỗ trợ HTTPS proxy, **không cố ép Basic/trust-all**. Dùng phương thức được approved bởi proxy administrator.

### 15.3. Nếu proxy yêu cầu Negotiate hoặc scheme khác

Một proxy có thể trả:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Content-Length: 0

```

Khi đó cần cấu hình client để sử dụng cơ chế Negotiate/SPNEGO/Kerberos được hệ điều hành và proxy chấp nhận. cURL có những tùy chọn hỗ trợ tùy build; đừng chuyển username/password sang Basic chỉ vì Basic dễ gõ.

**Scheme do proxy challenge và policy quyết định**, không phải do tên endpoint origin.

### 15.4. Proxy credential và origin Bearer credential trong cùng hành trình

Nếu proxy auth đã được thiết lập an toàn, client có thể gửi **access token của origin** trong GET HTTPS:

```bash
curl --http1.1 \
  --proxy https://proxy.example.test:8443 \
  --proxy-user "$PROXY_USER" \
  --proxy-basic \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  --max-time 20 \
  -i \
  https://api.example.test/v1/orders/812
```

Hai credentials có **đối tượng nhận khác nhau**:

1. `PROXY_USER` và password dùng để xác thực proxy.
2. `ACCESS_TOKEN` được cấp cho Orders API.

Không copy `ACCESS_TOKEN` vào `--proxy-user`, và không đổi `Authorization: Bearer` thành `Proxy-Authorization: Bearer` khi 407.

**Cảnh báo:** vì lệnh có Authorization header, không bật trace/verbose rồi chia sẻ đầu ra thô. Các biến môi trường và arguments của process cũng có thể bị lộ tùy hệ điều hành và công cụ; dùng secret manager/interactive credential provider theo threat model.

### 15.5. Quan sát status của CONNECT và HTTP response cuối

Một số phiên bản cURL hỗ trợ:

```bash
curl --http1.1 \
  --proxy http://proxy.example.test:3128 \
  --max-time 15 \
  -sS \
  -o /dev/null \
  -w 'CONNECT=%{http_connect} FINAL=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

Ý nghĩa tham khảo:

- `%{http_connect}`: status của **CONNECT response từ HTTP proxy**, khi có CONNECT.
- `%{http_code}`: HTTP response status cuối mà cURL báo cho transfer theo công cụ.
- `000` trong write-out khi chưa có HTTP response không phải status HTTP do server phát.

Các biến write-out, hành vi khi CONNECT fail và cách hiển thị có thể khác theo phiên bản/cURL build. **Không chỉ dựa vào một số cuối** khi phân tích 407; kiểm tra cả stderr/exit code, proxy logs và chặng kết nối.

### 15.6. HEAD không có content

```bash
curl --http1.1 \
  --proxy https://proxy.example.test:8443 \
  --proxy-user "$PROXY_USER" \
  --proxy-basic \
  -I \
  https://api.example.test/v1/orders/812
```

`-I` yêu cầu HEAD. Nếu origin trả 401, response HEAD **không có content body**; nếu proxy trả 407 trong pha CONNECT thì cũng có thể không có body. **Không lấy thiếu JSON body làm lý do để retry vô hạn**.

### 15.7. Kiểm soát certificate của HTTPS proxy

Với HTTPS proxy dùng private CA được tổ chức phê duyệt, một số công cụ hỗ trợ cấu hình CA riêng cho proxy (ví dụ cURL option về proxy CA certificate). Cần lấy CA từ **nguồn tin cậy** và xác minh đúng certificate/hostname.

Không dùng:

```bash
# CỐ Ý KHÔNG KHUYẾN NGHỊ:
curl --proxy-insecure --insecure ...
```

để bỏ xác minh TLS tới proxy/origin. Nếu certificate không hợp lệ, xử lý trust chain/hostname/configuration thay vì tắt kiểm tra.

### 15.8. Không dùng redirect và retry tự động một cách mù quáng

- `-L` follow redirects; phải xét origin và credential forwarding trước khi bật.
- `--retry N` chỉ áp dụng chính sách retry của cURL cho các lỗi phù hợp, **không tự giải quyết 407** bằng cách lấy proxy password đúng.
- `--retry-all-errors` có thể nguy hiểm với request có side effect.
- `-v`/trace có thể lộ `Proxy-Authorization`, `Authorization`, `Cookie` và URL nhạy cảm.
- Không mặc định chuyển `POST` thành nhiều attempts sau 407/timeout nếu kết quả thao tác nghiệp vụ không rõ.

### 15.9. PowerShell và các shell khác

Lệnh bên trên dùng `$PROXY_USER`, `$ACCESS_TOKEN` và `/dev/null` theo shell Unix. Trong PowerShell, biến môi trường thường truy cập qua `$env:PROXY_USER`; dấu nối dòng và null device cũng khác. Đọc help của bản cURL thực thi và **đừng copy lệnh Unix rồi bỏ qua lỗi trích dẫn**.

## 16. Quy trình chẩn đoán 407 không làm lộ credentials

Giả sử một API call bị lỗi. Hãy xác định **đã nhận response HTTP ở tầng nào** trước khi sửa token hoặc code ứng dụng.

### 16.1. Quy trình tổng quát

```mermaid
flowchart TD
    A["Client báo request thất bại"] --> B{"Có HTTP response status không?"}
    B -- "Không" --> C["Kiểm tra DNS/TCP/TLS/timeout và proxy routing"]
    B -- "Có" --> D{"Status và headers là gì?"}
    D -- "407 + Proxy-Authenticate" --> E["Xác định forward proxy thực; credential/proxy scheme/trust"]
    D -- "401 + WWW-Authenticate" --> F["Xác thực origin/gateway, token/session đúng audience"]
    D -- "403" --> G["Kiểm tra proxy/WAF/origin policy và resource authorization"]
    D -- "429/503/502/504" --> H["Kiểm tra throttling/upstream và retry budget"]
    D -- "3xx" --> I["Kiểm tra Location, origin, proxy route và credential forwarding"]
    D -- "2xx" --> J["Phân tích body/content theo API contract"]
    E --> K{"Proxy CONNECT đã thành công?"}
    K -- "Không" --> L["Chưa có HTTPS request tới origin"]
    K -- "Có" --> M["Kiểm tra TLS origin và status API bên trong tunnel"]
```

**Phải đọc status thực của từng pha**: mã 407 có thể thuộc CONNECT, còn status cuối của application có thể không có nếu tunnel chưa mở.

### 16.2. Bước 1 — Xác định proxy nào đang được dùng

Đối chiếu:

1. Request URI thực: scheme, hostname, port và method.
2. Proxy settings của đúng process/container/JVM.
3. PAC/NO_PROXY rules, không chỉ biến môi trường hiển thị ở terminal.
4. Proxy hostname/port đã được resolve và kết nối chưa.
5. Có proxy chaining/failover hay service mesh egress không.

Không tự bật direct connection để tránh proxy policy của tổ chức. Nếu request cần đi trực tiếp theo kiến trúc, cấu hình bypass phải được cho phép và kiểm chứng.

### 16.3. Bước 2 — Phân biệt request tới proxy và origin

Đọc log có phân quyền:

```text
proxy_access:
  client=approved-job
  proxy=proxy.example.test:3128
  target=api.example.test:443
  method=CONNECT
  status=407
  auth_scheme=Basic
  request_id=req-10f2

origin_access:
  [không có request req-10f2]
```

Nếu tunnel chưa mở, không nên tìm nguyên nhân trong **OrdersController.java** hoặc làm mới JWT của user.

### 16.4. Bước 3 — Kiểm tra challenge và authentication scheme

Các câu hỏi:

- `Proxy-Authenticate` yêu cầu **Basic, Digest, Negotiate** hay scheme riêng?
- Client library có hỗ trợ scheme đó không?
- Proxy account có còn hiệu lực/được cấp quyền sử dụng proxy không?
- Có giới hạn host/port/realm hoặc trusted identity provider không?
- Có authentication loop vì client không lưu/sử dụng credential đúng không?
- Java JDK có policy disabled schemes cho CONNECT không?

Không thử ngẫu nhiên hàng chục passwords hoặc tắt policy chỉ để “xác nhận”. Theo nguyên tắc least privilege và security monitoring, điều tra bằng cấu hình và log hợp lệ.

### 16.5. Bước 4 — Đảm bảo credential đến đúng bên

| Credential | Được dùng tại đâu | Không đưa vào |
|---|---|---|
| Proxy account/password | Proxy được cấu hình, theo scheme của proxy | Origin `Authorization`, URL query, redirect host |
| Orders API access token | `Authorization: Bearer` tới Orders API đúng audience | `Proxy-Authorization`, proxy login form |
| OAuth refresh token | Authorization server/token endpoint | Orders API, forward proxy |
| Session cookie origin | Browser/origin theo cookie scope | Proxy auth field, arbitrary origins |
| Proxy Kerberos ticket | Scheme của service/proxy đúng trust/SPN | Origin không được chỉ định hoặc logs |

Không vì proxy và origin cùng thuộc tổ chức mà coi chúng là một security principal hoặc có thể dùng chung password/token.

### 16.6. Bước 5 — Kiểm tra TLS ở cả hai chặng

Với HTTPS proxy:

- TLS client–proxy có hoàn tất với certificate hợp lệ?
- Proxy có yêu cầu client authentication bổ sung không?
- Sau CONNECT, TLS tới origin có hoàn tất với certificate/hostname đúng?
- Có TLS inspection khiến chuỗi tin cậy khác đi không?

Đừng map một `SSLHandshakeException` thành 407 nếu chưa từng nhận `Proxy-Authenticate`. Ngược lại, một 407 HTTP response hoàn chỉnh không phải lỗi certificate của origin.

### 16.7. Bước 6 — Kiểm tra retry policy

Sau 407:

1. Có credential proxy được phép sử dụng và đúng scheme không?
2. Có thể đáp lại challenge an toàn cho proxy đã xác minh không?
3. Đã thử authentication lại bao nhiêu lần?
4. Tunnel đã mở hay vẫn 407?
5. Request có thể được phát lại an toàn ở pha hiện tại không?

**Giới hạn số vòng 407**. Nếu Basic credentials bị từ chối lặp lại, dừng và điều tra account/policy; không tạo một vòng đăng nhập khiến tài khoản bị khóa hoặc hạ tầng quá tải.

Sau origin 401, xử lý token của origin riêng. Sau origin 403, không retry cùng credential để lách quyền. Với timeout sau thao tác ghi, cần idempotency/tra trạng thái.

### 16.8. Bước 7 — Phân biệt vấn đề cache/redirect/browser

- Browser có đang tự xử lý proxy challenge và che status khỏi JavaScript không?
- CORS preflight có bị proxy chặn trước request GET thực không?
- Redirect có đưa request tới proxy/host khác không?
- CDN có cache response riêng sai cách không?
- Client có tự follow redirect để nhận 200 HTML login page rồi tưởng là JSON API không?
- Proxy log có status 407 trong khi origin log không có gì không?

Những câu hỏi trên tránh sửa nhầm authentication code khi lỗi thuộc **network path**.

## 17. Phân tích các trace hoàn chỉnh

Các trace ở đây ghép nhiều **HTTP messages riêng biệt** để minh họa quá trình. Những marker như `[PROXY PHASE]` và `[ORIGIN PHASE]` **không phải HTTP header**, chỉ giúp phân biệt các tầng.

### 17.1. Trace A — 407 trước CONNECT, origin chưa được gọi

```text
[CLIENT -> PROXY]
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

[PROXY -> CLIENT]
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

[NO TLS TUNNEL]
[NO ORIGIN HTTP REQUEST]
```

**Đọc kết quả:** Proxy yêu cầu client chứng minh quyền dùng proxy. Origin chưa nhận GET. Dùng `Proxy-Authorization` với credential đúng scheme/trust, không làm mới Orders API access token.

### 17.2. Trace B — CONNECT thành công nhưng origin trả 401

```text
[CLIENT -> PROXY]
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <CORP_PROXY_CREDENTIAL>

[PROXY -> CLIENT]
HTTP/1.1 200 Connection Established

[TLS HANDSHAKE TO api.example.test THROUGH TUNNEL]

[CLIENT -> ORIGIN INSIDE TLS]
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_ACCESS_TOKEN>

[ORIGIN -> CLIENT INSIDE TLS]
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0
```

**Đọc kết quả:** Proxy đã nhận credential và mở tunnel. Origin nhận GET, nhưng Bearer token không được chấp nhận. **Đừng nhập mật khẩu proxy lần nữa** vì status 401 thuộc authentication của API.

### 17.3. Trace C — Origin token hợp lệ nhưng không đủ quyền

```text
[PROXY AUTH AND CONNECT: SUCCESS]
[TLS TO ORIGIN: SUCCESS]

[CLIENT -> ORIGIN]
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_ONLY_ACCESS_TOKEN>
Content-Type: application/json

{"note":"Giao buổi chiều"}

[ORIGIN -> CLIENT]
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope",
                  scope="orders:write"
Content-Length: 0
```

**Lưu ý biểu diễn:** Dòng `scope="orders:write"` được xuống dòng trong trace chỉ để dễ đọc; trên wire cần biểu diễn header theo cú pháp hợp lệ, không tạo một trường header mới bằng leading whitespace tùy tiện.

**Đọc kết quả:** Xác thực proxy và token có thể đã thành công, nhưng policy không cho PATCH. Gửi lại cùng token hoặc đổi proxy password không tạo `orders:write`.

### 17.4. Trace D — Proxy từ chối destination, không thách thức lại

```text
[CLIENT -> PROXY]
CONNECT blocked.example.test:25 HTTP/1.1
Host: blocked.example.test:25
Proxy-Authorization: Basic <VALID_PROXY_CREDENTIAL>

[PROXY -> CLIENT]
HTTP/1.1 403 Forbidden
Content-Length: 0
```

**Đọc kết quả:** Proxy credential có thể hợp lệ, nhưng destination/port không được policy cho phép. Đây là vấn đề **authorization ở proxy** (theo cấu hình), không mặc định là 407 hay Orders API 403.

### 17.5. Trace E — Proxy authentication dùng scheme không được client hỗ trợ

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Content-Length: 0

```

Client chỉ biết HTTP Basic hoặc không có Kerberos configuration. Nó không nên gửi mật khẩu doanh nghiệp dạng Basic vì **proxy chưa đề nghị Basic**. Giải pháp là cấu hình client/SSO đúng, hoặc hỏi quản trị viên về phương thức được hỗ trợ. Không tự tải plugin/credential handler từ nguồn không tin cậy.

### 17.6. Trace F — Java 11 không thiết lập được HTTPS tunnel

```text
Client config:
  ProxySelector = proxy.example.test:3128
  Authenticator = proxy account
  Target URI = https://api.example.test/v1/orders/812

Proxy:
  407 + Proxy-Authenticate: Basic

Java:
  HTTP client reports CONNECT/proxy authentication failure
  No origin HTTP response object
```

**Đọc kết quả:** Cần kiểm tra **JDK auth scheme policy** (ví dụ Basic bị disabled cho tunneling), cấu hình proxy, trust và `Authenticator.RequestorType.PROXY`. Đừng tự sửa origin JWT parsing vì GET chưa tới origin. Không khuyến nghị tắt cơ chế bảo vệ của JDK để gửi Basic qua chặng proxy không an toàn.

### 17.7. Trace G — Browser báo CORS nhưng proxy đã trả 407

```text
Browser:
  fetch("https://api.example.test/v1/orders/812",
        { headers: { Authorization: "Bearer ..." } })

Network:
  Browser chooses corporate forward proxy
  Proxy returns 407 before CONNECT tunnel opens
  Browser JS sees network/CORS-style failure

Origin:
  no request
```

**Đọc kết quả:** Đây không phải bằng chứng browser token thiếu scope hoặc Orders API CORS header sai. Cần xử lý **proxy settings/authentication** ở network/browser layer trước; chỉ sau tunnel thành công mới biết request origin có cần CORS configuration hay không.

### 17.8. Trace H — 200 HTML login page sau redirect

```text
Forward Proxy CONNECT -> 200, tunnel established
Origin GET /v1/orders/812 -> 302 Location: /login
Client auto-follows /login -> 200 Content-Type: text/html
SDK tries JSON parse -> error
```

**Đọc kết quả:** 200 cuối thuộc **trang login** chứ không phải JSON order. Không quy parser error thành 407. Cần quan sát redirect chain, origin authentication contract và content type; hạn chế auto-follow redirects khi dùng API credentials.

### 17.9. Trace I — Proxy đã mở tunnel nhưng TCP/TLS đứt giữa POST

```text
Proxy CONNECT -> 200
TLS origin handshake -> success
Client sends POST /v1/payments with an access token
Origin may commit payment
Connection resets before client receives response
```

**Đọc kết quả:** Client **không có HTTP response đủ tin cậy để kết luận operation failed**. Nó không được gán `407` hay `401` cho lỗi này nếu không có status. Dùng idempotency key, reconciliation hoặc tra trạng thái theo API contract trước khi phát lại POST.

### 17.10. Trace J — Proxy chain nhiều tầng

```text
Client -> Proxy A:
  407 Basic realm="proxy-a"
Client authenticates to A
A -> Proxy B:
  B requires Negotiate authentication
Origin:
  not reached until all required proxy policies succeed
```

**Đọc kết quả:** Không dùng Basic password của Proxy A để vượt qua scheme của Proxy B. Cần trust/credential delegation và routing policy rõ ràng. Vấn đề có thể phải xử lý giữa hai proxies thuộc mạng quản trị, không phải từ Orders API.

## 18. Ma trận kiểm thử proxy authentication

Để test một HTTP client/gateway có proxy, không chỉ xác nhận “gọi API cuối cùng được 200”. Cần đo **status/tầng/challenge/credentials leak, body, redirect, kết nối và retry**.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Không có proxy configured, mạng không cho egress trực tiếp | Chẩn đoán routing/timeout đúng, không gán thành 407 nếu không có response |
| Có proxy, client không gửi credential | Proxy có thể trả **407 + Proxy-Authenticate** |
| Proxy Basic account sai | Dừng sau số lần challenge giới hạn, không brute-force |
| Proxy account đúng, destination được phép | CONNECT thành công hoặc proxy chuyển request |
| Proxy account đúng nhưng destination bị cấm | Có thể 403 policy, không tự refresh token |
| Client dùng Basic khi proxy chỉ hỗ trợ Negotiate | Không tự downgrade/đoán password; báo scheme mismatch |
| Proxy đưa nhiều challenges | Client chọn scheme theo policy, parser xử lý nhiều fields đúng |
| Proxy không gửi Proxy-Authenticate khi 407 | Phát hiện response không đầy đủ theo HTTP semantics |
| Origin trả 401 Bearer sau CONNECT 200 | Origin authentication được xử lý tách proxy auth |
| Origin trả 403 insufficient_scope | Không gửi lại Proxy-Authorization để giải quyết quyền API |
| Origin trả 404 masked resource | Không suy proxy authentication thất bại |
| Forward proxy trả 407 trên CONNECT HTTPS | Không có origin GET cho tới khi tunnel mở |
| Proxy 200 CONNECT, TLS origin lỗi | Không map lỗi certificate thành 407 |
| HTTP proxy plaintext + Basic | Security test cảnh báo exposure credentials trên proxy hop |
| HTTPS proxy dùng CA được tin | TLS client–proxy và TLS origin đều được xác minh |
| TLS interception có chính sách | Kiểm chứng trust store, thông tin nhìn thấy/không được log |
| Java Authenticator gặp SERVER 401 | Không cấp proxy password cho origin |
| Java Authenticator gặp PROXY 407 từ host khác | Không cấp credentials của proxy đã biết cho host khác |
| JVM Basic CONNECT scheme bị disabled | Chẩn đoán policy rõ; không tự bypass security default |
| Browser fetch cố set Proxy-Authorization | Browser không tự gửi forbidden header theo script |
| Browser có CORS preflight, proxy trả 407 | Không gán preflight failure thành origin 401 |
| Redirect từ origin sang host khác | Không forward origin Bearer credential hoặc proxy secret sai phạm vi |
| Request được route qua Proxy A hoặc B bằng PAC | Chọn đúng account/trust context cho từng proxy |
| NO_PROXY làm request đi trực tiếp | Phát hiện routing thật, không coi 407 biến mất là đã xác thực |
| Shared cache có response riêng của user | Không trộn dữ liệu/principal, áp cache policy |
| Proxy/gateway tạo HTML 407 | Client đọc Content-Type, không parse như Problem Details |
| HEAD bị 401 hoặc CONNECT bị 407 không content | Client không ép parse body JSON |
| Request GET bị proxy challenge nhiều vòng | Có retry budget, connection cleanup và deadline |
| POST bị mất response sau CONNECT thành công | Không tự nhân đôi side effect |
| Proxy authentication headers trong debug logs | Secret redaction bắt buộc |
| HTTP/2 CONNECT | `:status: 407`, pseudo-headers được parse đúng |
| HTTP/3 proxy mode không được hỗ trợ | Báo protocol/config mismatch, không giả định là JWT expiry |

### 18.1. Kiểm thử 407 rồi 401 trên cùng logical GET

Ví dụ test harness giả định:

```text
Attempt 1: CONNECT -> 407
Attempt 2: CONNECT with proxy credential -> 200
TLS origin -> success
GET /orders/812 with expired Bearer -> 401
Origin token renewal -> valid access token
GET /orders/812 with new Bearer -> 200

Assertions:
  proxy auth secret never appears at origin
  origin Bearer token never appears in CONNECT headers
  no infinite 407 or 401 loop
  every retry respects deadline
  response body belongs to correct principal
```

**Không coi** hai challenge attempts và hai GET attempts là một request HTTP duy nhất. Retry budget cần định nghĩa rõ tầng/lượt nào được tính và ai sở hữu giới hạn.

### 18.2. Kiểm thử proxy credential scope

```text
Proxy A = proxy-a.example.test:3128
Proxy B = proxy-b.example.test:3128
Authenticator configured only for Proxy A

Expected:
  challenge from Proxy A -> may supply credential A
  challenge from Proxy B -> must not supply credential A
  origin 401 -> must not supply credential A
```

Với Java callback, kiểm tra `RequestorType.PROXY`, hostname, port và scheme. Trong hệ thống nhiều tenants/users, credential storage cũng phải tách theo principal và policy.

### 18.3. Kiểm thử content và body cleanup

Nếu proxy trả HTML 407 hoặc origin trả JSON 401, client phải:

1. Đọc status trước.
2. Kiểm tra Content-Type nếu muốn parse body.
3. Không log toàn bộ response chứa secrets.
4. Đọc hết, đóng hoặc hủy response stream trong mọi nhánh lỗi.
5. Không giữ connection pool bị cạn sau nhiều 407.

Đặc biệt, Java `BodyHandlers.ofInputStream()` đòi lifecycle stream rõ ràng; không tự bỏ reference và mong resource được dọn ngay.

### 18.4. Kiểm thử HTTP version và phase kết nối

Test cả:

- HTTP/1.1 CONNECT 407 trước TLS origin.
- HTTP/2 `:method: CONNECT` / `:authority` / `:status: 407` khi client/proxy hỗ trợ.
- Một proxy connection HTTP/1.1 nhưng HTTP/2 bên trong TLS origin.
- HTTP/3 mode nếu mạng/thư viện hỗ trợ.
- TLS certificate error tới proxy và certificate error tới origin — phải được phân loại tách biệt.

Không tự chuyển tất cả exceptions thành `Proxy Authentication Required`; status 407 chỉ là **HTTP response code đã thực sự nhận** hoặc được thư viện xác định từ proxy exchange.

## 19. Bài tập tình huống: xác định đúng bên yêu cầu authentication

### A — CONNECT nhận 407

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office"
Content-Length: 0

```

**Hỏi:** Đây có phải Orders API báo access token hết hạn không? Header request nào thuộc proxy?

### B — CONNECT thành công, origin nhận Bearer sai

```text
Proxy CONNECT -> 200 Connection Established
TLS to origin -> success
GET /v1/orders/812 -> 401
WWW-Authenticate: Bearer error="invalid_token"
```

**Hỏi:** Có nên nhập lại password proxy không? Bên nào đang yêu cầu credentials?

### C — Có thể cần hai credentials khác nhau

```text
Corporate proxy requests Basic.
Orders API requires OAuth Bearer access token.
```

**Hỏi:** Hai credentials có thể tồn tại trong một hành trình không? Có được tráo chúng không?

### D — Proxy account hợp lệ nhưng đích bị chặn

```http
CONNECT blocked.example.test:25 HTTP/1.1
Host: blocked.example.test:25
Proxy-Authorization: Basic <VALID_CREDENTIAL>

HTTP/1.1 403 Forbidden
Content-Length: 0

```

**Hỏi:** 403 này nhất thiết là thiếu `orders:write` ở API hay policy của proxy?

### E — Reverse proxy kiểm tra session

```text
Browser -> Reverse Proxy -> Orders Service.
Reverse Proxy kiểm tra session và trả:
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

**Hỏi:** Có cần đổi status thành 407 vì component là reverse proxy không?

### F — HTTP proxy plaintext, Basic và HTTPS origin

```text
Client -> http://proxy.example.test:3128
CONNECT api.example.test:443
Proxy-Authorization: Basic <BASE64_CREDENTIAL>
Sau đó client dùng TLS tới origin.
```

**Hỏi:** TLS tới origin có mã hóa Basic proxy credential đã gửi trước CONNECT không?

### G — HTTPS proxy và HTTPS origin

```text
Client == TLS A ==> HTTPS Proxy
Client == TLS B qua tunnel ==> HTTPS Origin
```

**Hỏi:** Hai phiên TLS bảo vệ những chặng nào?

### H — Proxy trả 407, origin không có log

```text
Client nhận 407.
Proxy log: CONNECT api.example.test:443 407.
Origin log: không có request.
```

**Hỏi:** Có thể kết luận OrdersController đã kiểm tra JWT và trả 407 không?

### I — Proxy trả 407 nhưng thiếu challenge

```http
HTTP/1.1 407 Proxy Authentication Required
Content-Length: 0

```

**Hỏi:** Header quan trọng nào bị thiếu theo HTTP semantics?

### J — Proxy hỗ trợ nhiều schemes

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Proxy-Authenticate: Basic realm="fallback"
Content-Length: 0

```

**Hỏi:** Có được tự chọn Basic ngay cả khi đường tới proxy không được bảo vệ và policy yêu cầu Negotiate không?

### K — Header proxy bị đặt nhầm cho origin

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Basic <PROXY_USER_PASSWORD>

```

**Hỏi:** Điều gì nguy hiểm trong request này?

### L — Origin access token gửi trong CONNECT

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Bearer <ORDERS_ACCESS_TOKEN>

```

**Hỏi:** Vì sao proxy không tự có quyền chấp nhận token này?

### M — Dùng refresh token giải quyết 407

```text
Proxy trả 407 Basic.
Client gọi OAuth /token để lấy refresh/access token mới.
Proxy vẫn trả 407.
```

**Hỏi:** Client đã nhầm hai hệ thống authentication như thế nào?

### N — Origin có quyền GET nhưng không được PATCH

```text
Proxy auth thành công.
GET /orders/812 với Bearer hợp lệ -> 200.
PATCH /orders/812 cùng token -> 403 insufficient_scope.
```

**Hỏi:** Có cần thay proxy account không?

### O — cURL có hai tùy chọn username

```text
curl --user <USER> ...
curl --proxy-user <PROXY_USER> ...
```

**Hỏi:** Hai tùy chọn có cùng đối tượng nhận credentials không?

### P — Java Authenticator trả password cho mọi challenge

```java
@Override
protected PasswordAuthentication getPasswordAuthentication() {
    return new PasswordAuthentication(
        "proxy-user", "secret".toCharArray());
}
```

**Hỏi:** Vì sao callback này nguy hiểm nếu không kiểm tra RequestorType, host/port và scheme?

### Q — Browser script muốn tự đặt Proxy-Authorization

```javascript
fetch("https://api.example.test/orders", {
  headers: { "Proxy-Authorization": "Basic <CREDENTIAL>" }
});
```

**Hỏi:** Đây có phải cách browser JavaScript chuẩn để đăng nhập forward proxy không?

### R — CORS preflight bị chặn từ proxy

```text
Browser muốn GET cross-origin có Authorization.
Proxy trả 407 trước khi CONNECT tunnel mở.
Frontend chỉ thấy TypeError: Failed to fetch.
```

**Hỏi:** Có thể kết luận origin từ chối CORS vì thiếu Allow-Origin không?

### S — Wi-Fi khách sạn trả 511

```http
HTTP/1.1 511 Network Authentication Required
Content-Length: 0

```

**Hỏi:** Đây có phải `407 Proxy Authentication Required` không? Có nên gửi credential của corporate proxy?

### T — POST bị mất response sau khi tunnel đã mở

```text
CONNECT -> 200.
TLS origin -> success.
POST /payments đã được gửi.
Client timeout trước khi nhận response.
```

**Hỏi:** Có thể tự retry POST vì “proxy 200 đã thành công” không?

### U — Redirect tới origin khác

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Hỏi:** Có được tự động gửi cả origin Bearer token và proxy password tới Location mới không?

### V — Proxy A và B thuộc hai mạng khác nhau

```text
Client được cấp Basic credential cho proxy-a.example.test.
PAC đổi tuyến sang proxy-b.example.test.
Proxy B trả 407.
```

**Hỏi:** Client có thể chuyển nguyên password của proxy A sang proxy B không?

### W — Request-target ở ba trường hợp

```http
GET /orders/812 HTTP/1.1
GET http://public.example.test/docs HTTP/1.1
CONNECT api.example.test:443 HTTP/1.1
```

**Hỏi:** Các request-target trên là origin-form, absolute-form hay authority-form?

### X — HTTP/2 CONNECT có dấu hai chấm

```text
:method: CONNECT
:authority: api.example.test:443
proxy-authorization: Basic <PROXY_SECRET>

:status: 407
proxy-authenticate: Negotiate
```

**Hỏi:** Có cần một status line `HTTP/1.1 407 ...` trong HTTP/2 không?

### Y — Shared cache lưu response 407

```text
Proxy/cache được cấu hình lưu 407 theo URL.
Alice đã cung cấp proxy credential mới nhưng vẫn nhận 407 cũ.
```

**Hỏi:** Làm mới origin Bearer token có sửa được lỗi cache ở proxy không? Cần kiểm tra gì?

### Z — TLS tới origin thất bại sau CONNECT 200

```text
CONNECT thành công -> 200.
TLS handshake origin -> certificate name mismatch.
Không có HTTP GET response từ origin.
```

**Hỏi:** Đây có phải 407 hay 401 không? Có nên bỏ qua certificate verification?

### AA — 407 với HTML thay vì JSON

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Type: text/html

<html><body>Proxy login</body></html>
```

**Hỏi:** Client đã gửi `Accept: application/json` có được parse response như Problem Details không?

### AB — HEAD qua proxy

```text
Client gửi HEAD /orders/812.
Proxy yêu cầu authentication, trả 407 không body.
```

**Hỏi:** Không có body có phải phản hồi HTTP hỏng cần retry vô hạn không?

### AC — 407 lặp lại hàng nghìn lần

```text
HTTP client nhận 407.
Client gửi lại cùng password không đúng scheme 1000 lần.
Proxy khóa tài khoản và tăng tải.
```

**Hỏi:** Một retry policy an toàn cần điều gì?

### AD — 200 Connection Established bị hiểu là API success

```http
HTTP/1.1 200 Connection Established

```

**Hỏi:** Có được hiểu đó là JSON order 812 đã tải xong không?

### Đáp án và giải thích

1. **A:** Không. 407 là proxy yêu cầu xác thực; dùng credential riêng cho proxy qua `Proxy-Authorization` sau khi xác minh proxy và scheme được phép. Không kết luận Bearer token origin đã hết hạn.
2. **B:** Không. CONNECT đã mở tunnel; `401 + WWW-Authenticate: Bearer` là authentication của origin. Cần kiểm tra access token/API contract, không phải proxy password.
3. **C:** Có, một hành trình có thể cần cả proxy credential lẫn origin credential. Chúng **không được hoán đổi**, có phạm vi chủ thể/đích khác nhau.
4. **D:** Đây có thể là **proxy destination/port authorization policy**. Không được suy ra thiếu `orders:write` ở origin khi tunnel bị chặn.
5. **E:** Không. Reverse proxy kiểm tra authentication của protected resource thay origin thường trả **401/403 theo app contract**. 407 dành cho proxy authentication của HTTP proxy client đang sử dụng.
6. **F:** Không. Basic đã đi qua chặng client–HTTP-proxy **trước khi TLS tới origin bắt đầu**. HTTPS origin không tự bảo vệ chặng proxy plaintext.
7. **G:** TLS A bảo vệ client–proxy, TLS B bảo vệ client–origin qua tunnel (trừ khi có interception/trust model khác). Cả hai certificate/trust chain cần được kiểm tra.
8. **H:** Không. 407 ở CONNECT có thể xảy ra trước GET; origin không có log là phù hợp. Kiểm tra proxy account/challenge/routing.
9. **I:** Thiếu **`Proxy-Authenticate` challenge**; proxy phát 407 theo HTTP semantics phải có challenge áp dụng.
10. **J:** Không tự downgrade. Chọn scheme theo security policy và môi trường được bảo vệ; Negotiate có thể yêu cầu Kerberos/SSO. Basic trên chặng proxy plaintext có rủi ro lộ password.
11. **K:** Credential proxy bị gửi vào **Authorization của origin**, có thể làm lộ password và không xác thực đúng Orders API.
12. **L:** Orders access token có audience/mục đích cho origin API, không mặc nhiên là proxy credential. Chỉ scheme do proxy định nghĩa và client được cấp hợp lệ mới có thể dùng tại proxy.
13. **M:** Làm mới OAuth token của origin **không giải quyết** proxy Basic challenge. Cần cung cấp proxy credential đúng scheme/host/trust.
14. **N:** Không. `403 insufficient_scope` nói principal/token origin thiếu quyền PATCH; proxy auth đã thành công. Cần quy trình cấp quyền origin theo policy.
15. **O:** Không. Trong cURL, `--user/-u` chủ yếu phục vụ **server/origin authentication** theo scheme được cấu hình; `--proxy-user/-U` dành cho **proxy authentication**.
16. **P:** Callback có thể đưa mật khẩu proxy cho **origin hoặc host khác** khi gặp 401/407. Phải giới hạn RequestorType.PROXY, host/port/scheme và security policy.
17. **Q:** Không. Browser không cho script tùy ý tự đặt header `Proxy-Authorization`; network/browser proxy stack xử lý xác thực theo cấu hình được phép.
18. **R:** Không. Proxy 407 trước khi tunnel mở khiến request origin có thể chưa tới nơi. Kiểm tra proxy config và network path, sau đó mới điều tra CORS origin nếu còn lỗi.
19. **S:** Không. `511` là **Network Authentication Required** của access network/captive portal, không phải 407 HTTP proxy. Không gửi corporate proxy credentials đến mạng không tin cậy.
20. **T:** Không. Sau CONNECT/TLS thành công, POST có thể đã được origin xử lý dù client không thấy response. Cần idempotency key hoặc tra trạng thái theo contract.
21. **U:** Không. Cần kiểm tra new origin, token audience, proxy routing/credential scope, scheme và redirect semantics. Không gửi credentials vào đích tùy ý.
22. **V:** Không. Credential của proxy A không tự dùng được ở proxy B. Phải xác minh proxy mới và chính sách được phép.
23. **W:** Lần lượt **origin-form** (`/orders/812`), **absolute-form** (URI đầy đủ cho HTTP proxy), **authority-form** (`CONNECT host:port`).
24. **X:** Không. HTTP/2 biểu diễn status bằng **`:status: 407`**, không có status line hoặc reason phrase kiểu HTTP/1.1.
25. **Y:** Refresh origin token không sửa cache proxy sai. Kiểm tra caching `407`, cache key, Cache-Control, proxy authentication state, TTL/invalidation và logs.
26. **Z:** Không phải 407/401 đã xác nhận. CONNECT đã mở nhưng TLS origin thất bại. **Không tắt certificate verification**; sửa cấu hình hostname/trust/certificate.
27. **AA:** Không. Content-Type là `text/html`; parse theo loại thực nhận, hoặc xử lý status/challenge. `Accept: application/json` không buộc proxy trả Problem Details.
28. **AB:** Không. HEAD không có response content theo HTTP semantics; 407 có thể có body rỗng. Đọc status/Proxy-Authenticate và dừng retry theo policy.
29. **AC:** Giới hạn số challenge rounds, overall deadline, backoff thích hợp, user interaction/credential provider và dừng khi scheme/password không hợp lệ; không brute-force hoặc retry vô hạn.
30. **AD:** Không. 200 Connection Established **chỉ xác nhận CONNECT tunnel**, chưa có TLS origin + GET/response body của tài nguyên.

## 20. Checklist triển khai và chẩn đoán proxy authentication

### Xác định đúng tầng HTTP

1. **Xác định có forward proxy thật hay không:** không tự suy từ tên một reverse proxy/gateway.
2. **Xác định target URI, method, proxy host/port và route thực:** proxy selector, PAC và NO_PROXY đều có thể ảnh hưởng.
3. **Phân biệt 407 với 401:** proxy authentication dùng `Proxy-Authenticate`; origin dùng `WWW-Authenticate`.
4. **Không tráo credential headers:** proxy dùng `Proxy-Authorization`, origin dùng `Authorization`.
5. **Hiểu 407 có thể xảy ra trước khi origin nhận request:** kiểm tra CONNECT/tunnel phase.
6. **Đừng nhầm 200 của CONNECT với 200 của API GET:** cần có TLS và request nghiệp vụ riêng.
7. **Phân loại 403 theo tầng:** proxy destination policy khác origin object permission.
8. **Phân biệt 407 và 511:** corporate HTTP proxy authentication khác captive portal/network authentication.
9. **Không gán 502/503/504/TLS failure thành 407:** status và phase kết nối quyết định.
10. **Kiểm tra request-target:** origin-form, absolute-form và CONNECT authority-form.

### Bảo vệ credentials đúng phạm vi

11. **Ràng buộc proxy credential với proxy được tin:** host, port, scheme/realm và account scope.
12. **Không gửi proxy secret tới origin:** `Authorization: Basic <PROXY_SECRET>` là lỗi bảo mật.
13. **Không gửi origin bearer token tới proxy:** access token có audience/purpose riêng.
14. **Không gửi refresh token tới proxy:** chỉ dùng ở authorization server/token endpoint theo flow.
15. **Basic là Base64, không phải encryption:** bảo vệ chặng client–proxy.
16. **Đánh giá HTTPS proxy nếu cần mã hóa proxy hop:** TLS tới origin không tự bảo vệ Basic trên HTTP proxy.
17. **Xác minh certificates của cả proxy và origin:** không dùng trust-all hoặc insecure flags.
18. **Dùng scheme đã được policy cho phép:** Basic/Digest/Negotiate/SSO không thay nhau tùy ý.
19. **Không downgrade từ Negotiate sang Basic thiếu bảo vệ:** authentication policy là ràng buộc bảo mật.
20. **Proxy chains cần delegation rõ:** không forward credential xuyên mọi proxy/origin mặc định.
21. **Redact secrets trong logs:** Proxy-Authorization, Authorization, Cookie, ticket, token, password.
22. **Không đưa credentials vào URL hoặc source control:** query và process diagnostics có thể lộ secret.
23. **Gateway phải strip/overwrite identity headers tự khai:** không tin một header do client gửi mà không kiểm chứng.

### Client, kết nối và hành vi browser

24. **Ở Java, tách RequestorType.PROXY và SERVER:** chỉ cấp proxy password cho đúng proxy.
25. **Hiểu giới hạn Basic khi CONNECT trên JDK:** không tự vô hiệu hóa security defaults.
26. **Dùng ProxySelector/Authenticator hoặc HTTP client facility đúng:** không tự nhét Proxy-Authorization vào origin request.
27. **Browser script không quản lý proxy auth bằng header tùy ý:** proxy login thuộc network/browser configuration.
28. **CORS không thay proxy authentication:** preflight có thể bị chặn trước origin.
29. **Đọc Content-Type thực nhận:** proxy 407 HTML không phải origin Problem Details JSON.
30. **Không ép parse body của HEAD/204/304:** tuân thủ HTTP content semantics.
31. **Xem HTTP/2/3 status pseudo-header:** không đòi reason phrase HTTP/1.1.
32. **Biết proxy và origin có thể dùng HTTP versions khác nhau:** HTTP/1.1 CONNECT, origin HTTP/2 qua TLS.
33. **Giải phóng response body/streams:** nhiều lỗi 407 không được làm cạn connection pool.

### Caching, redirect, retry và vận hành

34. **Chống caching sai response 407 hoặc dữ liệu riêng:** thiết kế Cache-Control, key/isolation và expiry phù hợp.
35. **ETag/304 không thay authentication hoặc authorization:** cache không cho phép bypass proxy/origin policy.
36. **Không tự forward credentials qua Location:** kiểm tra host, scheme, port, audience, proxy routing.
37. **Giới hạn vòng 407:** một credential sai không được gửi lặp hàng nghìn lần.
38. **Sau 401 origin, xử lý token của origin riêng:** không lặp proxy password.
39. **Sau 403 origin, kiểm tra quyền:** không retry cùng credential để lách quyền.
40. **Sau timeout/504 của POST, xét idempotency:** không giả định server chưa xử lý.
41. **Có overall deadline và retry budget:** không khuếch đại tải giữa client/proxy/gateway.
42. **Có request ID/trace tương ứng từng tầng:** proxy CONNECT, origin request và downstream.
43. **Kiểm thử các đường lỗi khác nhau:** proxy 407, origin 401, WAF 403, rate-limit 429 và transport failures.
44. **Không tắt kiểm tra bảo mật để “qua 407”:** xử lý đúng proxy policy và authentication configuration.

### 20.1. Quy tắc nhớ nhanh

```text
HTTP 407 + Proxy-Authenticate:
    Proxy muốn client xác thực quyền dùng proxy
    -> Proxy-Authorization đúng scheme/trust, có giới hạn retry

HTTP 401 + WWW-Authenticate:
    Protected resource/origin muốn credential hợp lệ
    -> Authorization hoặc cơ chế auth phù hợp API contract

CONNECT 200:
    Proxy chấp nhận tunnel
    -> tiếp tục TLS tới origin rồi gửi HTTP request riêng

HTTP 403:
    Thành phần từ chối request theo policy
    -> xác định proxy/WAF/origin trước khi sửa quyền

TLS/DNS/timeout trước HTTP response:
    Có thể không có HTTP status nào
    -> không tự gán thành 407 hay 401
```

**Kết luận:** **`407 Proxy Authentication Required`** là challenge của **HTTP proxy** và cần xử lý qua **`Proxy-Authenticate`/`Proxy-Authorization`**. **`401 Unauthorized`** là challenge của **origin/protected resource** qua **`WWW-Authenticate`/`Authorization`**. Khi HTTPS đi qua forward proxy, client thường phải vượt qua **CONNECT và proxy authentication** trước, rồi mới thiết lập TLS và gửi Bearer token tới Orders API. Hai tầng có **credentials, trust boundaries, logs và failure modes khác nhau**. Hiểu đúng request-target, status, header, cache, redirect, TLS và HTTP/1.1–3 giúp phân biệt 407 với origin 401/403, tránh làm lộ bí mật hoặc retry sai, và xác định chính xác bên cần được cấu hình để request–response hoạt động an toàn.
