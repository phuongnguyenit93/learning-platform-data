# Rò rỉ qua proxy: bảo vệ opaque access token trên đường đi qua gateway, CDN và service mesh

**Rò rỉ token qua proxy** xảy ra khi một thành phần trung gian chuyển tiếp HTTP hoặc kết thúc kết nối TLS vô tình **đọc, ghi, sao chép, chuyển sai đích hay lưu trữ credential**. Một access token có thể được bảo vệ tốt trong ứng dụng và Authorization Server (AS) nhưng vẫn lọt vào access log của reverse proxy, bản ghi WAF, tracing span, error report, cache key hoặc hệ thống giám sát của bên thứ ba. Với **OAuth 2.0 Bearer token**, bên có chuỗi token có thể thử sử dụng quyền đã được cấp nếu token còn hiệu lực.

Bài học thuộc chương **Token leakage** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là **opaque access token**: Resource Server (RS) thường xác minh token bằng **OAuth 2.0 Token Introspection (RFC 7662)** thay vì tự đọc claim. Tính opaque **không** bảo vệ token đã bị sao chép; attacker không cần giải mã scope, audience hay metadata để thử trình lại raw bearer secret.

> **Nguyên tắc:** proxy phải được coi là **một ranh giới xử lý bí mật**, không chỉ là thiết bị cân bằng tải. Dùng HTTPS là cần thiết nhưng chưa đủ. Hệ thống phải **giảm lượng credential mà proxy nhìn thấy, không ghi chúng vào log/trace/cache, chuyển chúng đúng đích, bảo vệ các đoạn kết nối phía sau proxy và thu hồi được token khi đã lộ**.

## 1. Proxy là gì, và proxy nào thật sự nhìn thấy token?

Trong một kiến trúc OAuth, từ “proxy” có thể chỉ nhiều thành phần với khả năng quan sát khác nhau.

| Thành phần | Vị trí thường gặp | Khả năng đọc credential | Rủi ro tiêu biểu |
| --- | --- | --- | --- |
| **Forward proxy** | Client → Internet | Có thể thấy HTTP plaintext; với HTTPS `CONNECT` không giải mã TLS thì **thường không thấy** Authorization header/body | Log destination, hoặc lộ toàn bộ HTTP nếu triển khai TLS interception |
| **Reverse proxy / load balancer L7** | Client → RS/AS | **Có thể đọc** header, URL, body khi kết thúc TLS | Access log, debug dump, chuyển nhầm upstream |
| **CDN/WAF** | Internet edge phía trước API | Thường đọc request khi TLS termination được bật | Security events, request sampling, rule logs, cache |
| **API gateway** | Trước một hoặc nhiều RS | Có thể đọc token để làm authentication/authorization | Credential xuất hiện trong plugin log, transformation, route sai |
| **Service mesh / sidecar L7** | Giữa các dịch vụ | Thấy dữ liệu nếu giải mã/điều phối HTTP tại sidecar | Trace, tap/debug, telemetry, xâm nhập sidecar |
| **L4 TCP/TLS passthrough proxy** | Forwarding ở tầng kết nối | Thường không đọc HTTP bên trong TLS được chuyển nguyên vẹn | Lộ metadata mạng; endpoint TLS cuối vẫn cần bảo vệ |
| **OAuth-aware introspection proxy** | RS ↔ AS | Có thể nhận raw token trong **form body** của introspection | Log request body, cache sai phạm vi, lộ credential của RS |

**Không suy diễn rằng mọi proxy đều đọc được Bearer token trên HTTPS.** Điều đó phụ thuộc vào **nơi TLS được giải mã**, cách định tuyến và các tính năng inspection. Ngược lại, nói “đường truyền dùng HTTPS nên proxy không thể thấy token” cũng sai nếu proxy chính là **TLS endpoint**.

### Một luồng thực tế

```mermaid
flowchart LR
    C["OAuth client\nopaque token T1"] -->|"HTTPS + Authorization"| CDN["CDN/WAF\nTLS termination"]
    CDN -->|"HTTPS nội bộ"| GW["API gateway"]
    GW -->|"Authenticated channel"| RS["Resource Server"]
    RS -->|"POST introspection\nRS credentials"| AS["Authorization Server"]
    AS --> STORE["Token/grant store"]
    CDN -.-> LOG["Edge logs / WAF events"]
    GW -.-> TRACE["APM / tracing / request samples"]
    RS -.-> AUDIT["Security audit"]
    AS -.-> AUDIT
    LOG --> OBS["Observability và backup"]
    TRACE --> OBS
```

Trong sơ đồ, mọi điểm **nhìn thấy credential dạng rõ** và mọi bản sao telemetry là một **nơi có thể lộ bí mật**. Đánh giá nguy cơ phải bao gồm cả **nhà cung cấp CDN/WAF**, quyền truy cập dashboard, thời gian lưu log và bản sao xuất sang SIEM hoặc kho lưu trữ khác.

## 2. Threat model cho token leakage tại proxy

### Tài sản cần bảo vệ

- **Raw opaque access token** mà client gửi tới RS.
- **Refresh token**, authorization code và client credential khi proxy đứng trước AS/token endpoint.
- **DPoP proof**, public-key confirmation metadata và mTLS certificate identity nếu dùng sender-constrained token.
- **Session cookie**, API key hoặc credential khác đi cùng OAuth trong cùng request.
- **Kết quả introspection**, bao gồm `active`, client ID, subject, scope, audience và expiration.
- **Bằng chứng audit**, có thể bộc lộ đường đi, định danh hoặc địa chỉ truy cập dù không chứa raw token.

### Nguồn tấn công hoặc sai sót

| Tác nhân/tình huống | Khả năng | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Người có quyền đọc access log hoặc dashboard quá rộng | Truy xuất URL, header dump hoặc trace | Sao chép credential còn hạn |
| Cấu hình proxy sai | Ghi request body, forward header sang upstream khác | Lộ token ngoài ranh giới AS/RS |
| Rule WAF/tap debug | Lưu mẫu request để phân tích | Credential bị đưa vào môi trường phân tích lâu dài |
| Hệ thống log/backup bên thứ ba bị xâm nhập | Đọc những request đã lưu | Token còn hạn có thể bị replay |
| Client điều khiển URL/header | Chèn query token, header giả mTLS/forwarded | Lộ secret hoặc vượt cơ chế binding nếu backend tin nhầm |
| Redirect hoặc lỗi ứng dụng | Gắn raw URL/Authorization vào phản hồi hoặc `Location` | Credential lan tới client/đích khác |
| Cache dùng sai khóa/chính sách | Lưu dữ liệu đã xác thực trong shared cache | Lộ **response data**, kể cả khi token không được sao chép trực tiếp |

**Tài sản chính là quyền sử dụng tài nguyên**, không chỉ bản thân chuỗi token. Khi token lộ, đánh giá cả **độ dài TTL**, scope, audience, trạng thái thu hồi, token binding và các thao tác RS đã có thể thực hiện.

## 3. Những vị trí credential dễ vô tình xuất hiện

Credential không chỉ nằm trong `Authorization` header. Một proxy L7 cần có chính sách cho nhiều lớp dữ liệu:

| Nơi xuất hiện | Ví dụ | Mức nguy cơ và hướng xử lý |
| --- | --- | --- |
| **Authorization header** | `Authorization: Bearer T1` | **Đường truyền nên dùng** tới RS, nhưng phải redact khỏi log và chỉ forward đúng upstream |
| **URI query** | `/orders?access_token=T1` | **Client MUST NOT dùng** theo RFC 9700; URL thường bị log, bookmark, analytics |
| **URI path** | `/download/T1/file` | Cũng nguy hiểm nếu path chứa bearer secret; đừng coi bỏ query là đủ |
| **Cookie** | `Cookie: session=...` | Session secret có thể bị lộ qua header dump; dùng cookie và CSRF policy phù hợp |
| **Form body tại token endpoint** | `refresh_token=R1` hoặc `code=...` | Reverse proxy trước AS có thể thấy credential trong body |
| **Form body tại introspection endpoint** | `token=T1&token_type_hint=access_token` | Đây là luồng **RS → AS** chuẩn theo RFC 7662; cần bảo vệ body/log |
| **Body của revocation endpoint** | `token=T1` | RFC 7009 cũng truyền token qua form body, không phải URL query |
| **DPoP header** | `DPoP: <signed-proof-jwt>` | Không phải access token, nhưng có metadata và giá trị replay; không cần ghi raw proof |
| **Redirect/error response** | `Location`, `error_description` chứa secret | Bí mật có thể lan sang ứng dụng, log hoặc bên nhận redirect |
| **Custom headers** | `X-Access-Token: T1` | Không nên tạo đường vận chuyển credential không được định nghĩa; dễ bỏ sót redaction |

**Dùng Authorization header tốt hơn query**, nhưng **header không mặc nhiên an toàn khi proxy bật debug logging hoặc forward sai đích**. Phải kiểm cả transport, nơi lưu, quyền truy cập và vòng đời bản sao.

## 4. TLS termination: tại sao HTTPS vẫn có thể lộ token ở điểm trung gian?

Hãy xem một kiến trúc có TLS termination tại gateway:

```text
Client
  -- HTTPS (TLS #1) -->
  Reverse proxy / API gateway [đã giải mã TLS #1]
  -- HTTPS hoặc mTLS (TLS #2) -->
  Resource Server
```

**TLS #1** bảo vệ dữ liệu trên kết nối client → proxy. Tại proxy, HTTP request đã được giải mã để route hoặc inspect; vì vậy proxy có thể đọc raw `Authorization`, `Cookie` và form body.

**TLS #2** là **một kết nối khác**. Nếu backend kết nối HTTP plaintext qua mạng không được tin cậy, credential có thể bị quan sát tại đoạn proxy → RS dù client đã kết nối HTTPS. Ngay cả khi có mTLS giữa gateway và RS, proxy vẫn có thể đọc credential **trước khi gửi tiếp**.

| Mô hình | Điều được bảo vệ | Điều chưa tự được bảo vệ |
| --- | --- | --- |
| TLS passthrough end-to-end | Proxy L4 thường không đọc payload HTTP | RS/TLS endpoint cuối vẫn thấy và có thể log token |
| TLS termination ở edge, HTTPS tới backend | Hai đoạn transport đều được mã hóa | Proxy edge vẫn xử lý plaintext HTTP trong memory |
| TLS termination ở edge, HTTP tới backend | Đoạn client → edge | Đoạn edge → backend có nguy cơ trên network |
| mTLS edge → backend | Xác thực hai đầu và bảo vệ đoạn nội bộ | Không loại việc edge ghi token vào logs |
| Enterprise HTTPS inspection | Middlebox giải mã theo cấu hình tin cậy của môi trường | Middlebox có thể đọc và lưu credential; cần chính sách dữ liệu |

**Forward proxy với HTTPS CONNECT thông thường** chỉ thiết lập đường hầm và không đọc header Bearer bên trong TLS nếu không thực hiện TLS interception. Khi threat model ghi “proxy có thể thấy token”, phải chỉ rõ **proxy có giải mã TLS hay không**.

## 5. Query parameter là con đường rò rỉ đặc biệt nguy hiểm

Ví dụ **sai**:

```http
GET /v1/orders/42?access_token=opq_demo_T1&page=1 HTTP/1.1
Host: orders.example.test
```

URL đầy đủ có thể xuất hiện ở:

- NGINX/Apache access log nếu format dùng raw request line hoặc `request_uri`.
- Gateway/CDN/WAF event, APM span, error tracker hoặc sampling.
- Browser history, bookmark, chia sẻ link, nơi có quyền đọc browser profile.
- `Referer` trong **một số** trường hợp điều hướng/tải tài nguyên (phụ thuộc referrer policy, origin và loại request).
- Báo cáo hỗ trợ, ticket, chat, URL preview hoặc analytics.

**RFC 6750 mục 2.3** từng mô tả truyền bearer token trong URI query và đã khuyến cáo **SHOULD NOT**. **RFC 9700 mục 4.3.2** cập nhật hướng dẫn bảo mật: **OAuth client MUST NOT truyền access token trong URI query parameter** theo cơ chế cũ đó. Client nên dùng:

```http
GET /v1/orders/42?page=1 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

Với một API mới, thiết kế hợp lý là **từ chối `access_token` trong query**, kể cả khi header Authorization cũng có giá trị. Không “ưu tiên header nếu có” rồi giữ đường query đang làm lộ secret. Nếu client còn legacy, hãy có kế hoạch loại bỏ thay vì hợp thức hóa nó bằng một rule proxy.

### Những biện pháp giảm rủi ro không đủ

- `Cache-Control: no-store` và `Referrer-Policy: no-referrer` có thể giảm **một số** đường lưu/chia sẻ, nhưng **không xóa URL đã được proxy ghi**.
- TLS không ngăn URL được ghi tại endpoint đã giải mã.
- Opaque token có entropy cao chống **đoán**, không chống **sao chép**.
- `access_token` URL-encoded hoặc Base64-encoded vẫn là **credential có thể khôi phục**, không phải mã hóa bảo mật.
- JavaScript xóa query khỏi thanh địa chỉ **sau khi load** không ngăn request đầu tiên đã đi qua gateway.

**Lưu ý về RFC:** authorization code và `state` có thể xuất hiện trong redirect URI của Authorization Code flow theo quy tắc riêng. Chúng **không phải** giấy phép đưa **access token** vào query của protected resource.

## 6. Authorization header có thể bị lộ qua proxy như thế nào?

Với OAuth Bearer, header được gửi đúng:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

**Không khẳng định mọi access log mặc định đều ghi Authorization header.** Nhiều cấu hình access log phổ biến ghi method, URL, status và user agent **mà không** ghi raw Authorization. Rò rỉ header thường đến từ **custom log format**, debug mode, body/header capture, request dump, proxy tap, APM injection, exception handler, trace sampling hoặc công cụ hỗ trợ được cấp quyền quá rộng.

### Các lỗi cấu hình điển hình

1. Log thêm `$http_authorization` hoặc toàn bộ map headers để “debug 401”.
2. Gửi header vào **structured logging JSON** mà không có allowlist/redaction.
3. Dùng gateway/plugin ghi toàn bộ request khi gặp `5xx`.
4. Forward `Authorization` tới một upstream **không phải RS/AS đã được chọn**.
5. Để token còn trong header khi chuyển request sang **dịch vụ kiểm tra/redirect** khác.
6. Copy credential sang `X-Debug-Token`/response header hoặc ghi vào exception text.
7. Sử dụng token thực trong test snapshot, log sample hoặc hỗ trợ kỹ thuật.

**Phòng thủ tốt nhất tại observability:** **allowlist field được ghi** thay vì cố redact toàn bộ mọi cách đặt tên secret. Nếu bắt buộc log request attributes, chỉ ghi route template, method, status, latency và correlation ID, không ghi raw URL/header/body.

## 7. Introspection cũng đi qua proxy: rò rỉ token trong request body

Với opaque token, RS thường gọi AS qua **RFC 7662**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

Hai nhóm bí mật cùng hiện diện:

- **Token đang được introspect** trong body `token=...`.
- **Credential xác thực introspection caller** trong Authorization header (ví dụ Basic, mTLS client authentication hoặc phương pháp khác theo hợp đồng AS).

Một reverse proxy trước AS có thể vô tình ghi **cả hai** vào debug log hoặc trace request body. Nếu lộ credential RS, attacker có thể cố dùng introspection endpoint như một **token oracle** để phân tích token; dù AS còn phải phân quyền, đây là một rủi ro riêng cần xử lý.

**Lưu ý:** truyền `token` trong **form body của introspection** theo RFC 7662 **không giống** việc client truyền `access_token` trong **URI query của protected API**. Đừng chặn nhầm body introspection vì policy chống query token; thay vào đó **không log body và xác thực RS caller**.

AS có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Ngay cả response không chứa raw token cũng có metadata **nhạy cảm về subject, client, scope**; chỉ công bố cho RS được phép và kiểm soát log/retention của proxy. Khi token inactive:

```json
{"active": false}
```

**Lỗi DB/AS timeout không phải một phản hồi `active: false` đáng tin**. Proxy không được tự tạo response `active: true`, cũng không nên cache một lỗi hạ tầng như token inactive rồi gây từ chối kéo dài sau khi hệ thống phục hồi.

## 8. Logging, APM và tracing: đường rò rỉ có thể tồn tại lâu hơn token

Không chỉ access log mới nguy hiểm. Một request có thể xuất hiện trong nhiều pipeline:

```mermaid
flowchart TD
    R["Request chứa bearer credential"] --> P["Proxy/Gateway"]
    P --> A["Access log"]
    P --> B["WAF security event"]
    P --> C["Distributed trace/span attributes"]
    P --> D["Debug request/response dump"]
    A --> X["Log collector / SIEM"]
    B --> X
    C --> X
    D --> X
    X --> Y["Archive / backup / export / support ticket"]
    Y --> Z["Bản sao khó thu hồi hoàn toàn"]
```

### Kiểm soát theo lớp

| Lớp | Sai lầm thường gặp | Cách thiết kế |
| --- | --- | --- |
| **Access log** | Ghi `$request`, `$request_uri` chứa query token | Ghi **route template/status/latency/request ID**, không raw URL/query |
| **Structured log** | Serialize nguyên `request.headers` hoặc `body` | Allowlist thuộc tính; redact Authorization, Cookie, Set-Cookie và credential fields |
| **Tracing/APM** | Gắn toàn bộ URL/query hoặc HTTP headers vào span | Chỉ thu **sanitized URL/route**, cấu hình redaction **ở source và collector** |
| **WAF/CDN event** | “Full request sample” gồm headers/body | Giới hạn hoặc vô hiệu body capture chứa secrets, đặt retention/quyền và scrubbing |
| **Error reporting** | Exception có dump request/response | Không đưa raw secret vào exception message; dùng correlation ID |
| **Audit nghiệp vụ** | Ghi token để đối soát request | Dùng event ID, principal/client đã xác minh, token reference được bảo vệ nếu cần |
| **Backup/exports** | Dữ liệu nhạy cảm đã vào log rồi bị sao lưu | Retention, quyền truy cập, incident response và xóa có kiểm soát |

**Redaction tốt nhất xảy ra trước khi dữ liệu rời nguồn**. Nếu log collector có scrubber nhưng proxy đã gửi bản ghi raw tới hàng đợi hoặc service khác, bí mật **đã vượt qua ranh giới**.

### Regex không phải phương án duy nhất

Một rule tìm `access_token=...` có thể bỏ sót các biến thể percent-encoding, tên tham số không thống nhất, token trong path, JSON body, header tùy chỉnh hoặc request lỗi parse. Do đó:

1. Ưu tiên **không thu toàn bộ query/header/body** tại nơi không cần.
2. Dùng **parser chuẩn hóa** và redaction theo schema cho nơi buộc phải xử lý dữ liệu.
3. Kiểm tra **nhiều biến thể encoding, duplicate parameter, case và invalid request** ở gateway/backend.
4. Kiểm thử **điểm thu thập đầu tiên**, không chỉ view cuối cùng của dashboard.

## 9. Authenticated response và cache ở proxy

Proxy có thể làm lộ **dữ liệu người dùng** ngay cả khi không ghi raw token: ví dụ cache một response đã xác thực rồi dùng lại cho người dùng khác.

| Cấu hình | Rủi ro | Hướng phòng vệ |
| --- | --- | --- |
| Shared cache dùng key chỉ theo path | Response của user A có thể được trả cho B | Không cache response cá nhân hóa theo cấu hình mặc định |
| Cache key chứa toàn bộ query có token | Token có thể xuất hiện trong cache metadata/diagnostics | Không truyền token bằng URL; bỏ raw query khỏi telemetry |
| Edge bỏ qua `Authorization` khi định nghĩa cache | Phá isolation của authenticated content | Tôn trọng HTTP cache semantics và policy ứng dụng |
| Plugin cache introspection `active:true` quá lâu | RS có thể chấp nhận token đã revoke | TTL/invalidation theo SLO thu hồi |
| Cache phản hồi lỗi sai | AS outage bị hiểu thành token invalid/active | Tách lỗi phụ thuộc khỏi token state |

**Theo RFC 9111**, shared cache có những hạn chế đặc biệt với request mang `Authorization`, và chỉ có thể dùng lại trong các trường hợp được phép bởi cache directives và điều kiện liên quan. Không nên giả định một cấu hình cache tùy ý luôn tuân thủ chuẩn; với API chứa dữ liệu nhạy cảm, **tắt shared caching trừ khi có thiết kế rõ ràng**.

Ví dụ header cho response riêng tư, chỉ mang tính minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Referrer-Policy: no-referrer
```

Header không ngăn **access log** hoặc **WAF sample** lưu credential; chúng là **lớp phòng thủ bổ sung**, không thay chính sách logging. Tránh cache kết quả introspection qua một shared intermediary không có key/isolation, thời hạn và quyền caller rõ ràng.

## 10. Redirect, error page và HTTP rewriting có thể chuyển secret sai đích

Một số cấu hình proxy chuyển hướng hoặc rewrite request:

```text
Client --Bearer T1--> Gateway
Gateway --redirect hoặc forward sai--> Destination B
```

Những lỗi cần nghĩ tới:

- Upstream trả `302 Location` tới origin khác; HTTP client có thể có hành vi xử lý Authorization khác nhau. **Không dựa vào mặc định thư viện** để bảo đảm không forward credential; kiểm soát redirect policy và destination.
- Gateway thay path/host nhưng ghi nguyên raw URL ở response error hoặc trang debug.
- Rule fallback gửi request đang có Authorization tới **static service**, test server hoặc host không thuộc allowlist.
- Reverse proxy mirror request/traffic shadowing sang môi trường staging **kèm raw token**.
- Dùng URL chứa token để “đơn giản hóa” signed download hoặc SSE/WebSocket endpoint.

**Một phương án an toàn:** chỉ forward credential tới upstream đã định danh, dùng service allowlist và secure backend transport; khi đổi origin/tenant/API, **không tái sử dụng token không dành cho nơi đó**. Nếu cần delegation, dùng grant/Token Exchange theo chính sách AS, không biến proxy thành nơi phát lại Bearer credential cho mọi backend.

### Không nên gửi token bằng query để giải quyết giới hạn công cụ

Nếu browser API/download, EventSource hoặc WebSocket không tiện đặt Authorization header, **không chuyển OAuth access token sang query** để “lách” vấn đề. Cân nhắc **BFF với session bảo vệ**, reverse proxy xác thực theo cơ chế riêng được thiết kế, hoặc ticket một lần/ngắn hạn **khác OAuth access token**; vẫn phải đánh giá rò rỉ URL đối với mọi capability link.

## 11. Proxy headers, mTLS binding và khả năng giả mạo identity

Không chỉ credential bị lộ, một proxy thiết kế sai có thể làm **Resource Server tin nhầm bằng chứng xác thực**.

Ví dụ token ràng buộc mTLS có confirmation metadata:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

Theo **RFC 8705**, RS phải so thumbprint chứng chỉ client thực sự đã được **xác minh trong mTLS** với `cnf.x5t#S256` do AS công bố. Nếu TLS chấm dứt tại gateway, backend có thể nhận metadata cert, nhưng chỉ khi:

1. Gateway **thực sự yêu cầu và kiểm tra client certificate/private-key possession**.
2. Gateway **loại bỏ** các header client tự khai như `X-Client-Cert` hoặc `X-Forwarded-Client-Cert` trước khi bổ sung dữ liệu đã xác minh.
3. Gateway → backend dùng kênh có **xác thực và bảo vệ toàn vẹn**, không cho client đi thẳng vào backend.
4. Backend chỉ tin metadata **từ gateway được chỉ định**, không coi “header có cert” là bằng chứng mTLS.
5. Thumbprint trong certificate metadata phải khớp **binding của token**, và token còn hiệu lực, đúng audience/scope.

Nếu attacker tự gửi `X-Client-Cert` chứa **public certificate** của client hợp lệ, bản thân header **không chứng minh attacker sở hữu private key**. Một proxy không sanitize header đã tạo đường bypass sender constraint.

### DPoP qua reverse proxy

Với DPoP (RFC 9449), client gửi:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opq_demo_T1
DPoP: <signed-proof-jwt>
```

RS xác minh chữ ký proof, `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi áp dụng; đối chiếu public-key thumbprint với `cnf.jkt` từ AS. Proxy phải bảo toàn/cấu hình đúng **public URI** dùng để kiểm `htu`. Nếu proxy rewrite host/path hoặc nhận `X-Forwarded-Host` do client tự khai mà RS dùng làm `htu`, dễ tạo **false reject** hoặc **lỗ hổng kiểm tra URI**.

**DPoP proof không thay OAuth token**, cũng không nên bị đưa nguyên vào log debug. Proxy phải có **hợp đồng trusted external URI** rõ ràng; không lấy header forwarding từ Internet làm nguồn thẩm quyền.

## 12. Ví dụ cấu hình NGINX hướng giảm rò rỉ

Đây là **cấu hình minh họa** cho reverse proxy nhận HTTPS ở edge, chuyển request tới một RS nội bộ qua HTTPS. Nó thể hiện **tư duy logging allowlist và forward credential có chủ đích**, không phải file cấu hình production đầy đủ.

```nginx
# Đặt trong ngữ cảnh http {}.
# KHÔNG dùng $request, $request_uri, $args, $http_authorization,
# $http_cookie hoặc $request_body trong access_log.
log_format safe_orders
    'ts=$time_iso8601 rid=$request_id '
    'route=orders_api method=$request_method '
    'status=$status upstream_status=$upstream_status '
    'duration=$request_time';

upstream orders_backend {
    server orders.internal.example.test:443;
}

server {
    listen 443 ssl;
    server_name orders.example.test;

    # TLS certificate, trusted roots, protocol/cipher policy,
    # rate limits và các controls khác được cấu hình riêng.
    access_log /var/log/nginx/orders_access.log safe_orders;

    location /v1/orders/ {
        # Bảo vệ API có dữ liệu nhạy cảm khỏi shared proxy cache.
        proxy_cache off;

        # Chỉ forward Authorization tới đúng upstream orders-api.
        proxy_set_header Authorization $http_authorization;
        proxy_set_header Host orders.internal.example.test;

        # Không chấp nhận identity giả từ client.
        proxy_set_header X-Client-Cert "";
        proxy_set_header X-Forwarded-Client-Cert "";

        # Proxy -> RS phải xác minh TLS upstream;
        # ca file / trusted chain được triển khai riêng.
        proxy_ssl_server_name on;
        proxy_ssl_name orders.internal.example.test;
        proxy_ssl_verify on;

        proxy_pass https://orders_backend;
    }
}
```

**Giới hạn quan trọng của ví dụ:**

- Cần khai báo **`ssl_certificate`, `ssl_certificate_key`**, cấu hình CA tin cậy cho `proxy_ssl_verify on` (`proxy_ssl_trusted_certificate` hoặc chain phù hợp), HTTP parser limits, timeout, hostname, ACL và kiểm thử theo môi trường thật. Không copy vào production nguyên văn.
- Cấu hình không có logic **chặn query `access_token`**. Phải kiểm ở gateway/backend bằng parser chuẩn hóa; **đừng cho rằng regex trên raw URL bắt được mọi kiểu encoding**. Nếu đặt rule chặn ở NGINX, phải bảo đảm proxy **không log raw URL trước khi rule chạy**.
- Log đã dùng tên route tĩnh `orders_api` thay vì raw path. `$uri`/`$request_uri` có thể chứa identifier hoặc secret nếu API đặt chúng trong path/query.
- `Authorization` được chuyển **chỉ tới RS đã định danh**. Nếu có thêm location/upstream, cần xác định rõ endpoint nào được nhận header, không tái sử dụng cấu hình thiếu kiểm soát.
- Nếu API dùng **DPoP**, phải forward header `DPoP` qua kênh đáng tin, không ghi vào log; cấu hình external URI để RS kiểm `htu`.
- Nếu dùng **mTLS-bound token**, ví dụ đang **xóa** header certificate tự khai; cần cơ chế riêng từ TLS stack hoặc gateway đã xác thực để cung cấp certificate identity cho RS. Đừng thay bằng việc chuyển header client gửi trực tiếp.
- `proxy_cache off` ở NGINX không có nghĩa CDN phía trước hoặc ứng dụng phía sau đều đã tắt cache. Đánh giá **từng lớp**.
- NGINX `error_log` mức debug, mirror modules, Lua/plugin và APM độc lập với `access_log`. Giảm log format không đủ nếu các công cụ khác vẫn dump request.

### So sánh log format sai và đúng

```nginx
# KHÔNG NÊN: request line có thể chứa query secret;
# Authorization header được log rõ ràng.
log_format unsafe '$request authorization=$http_authorization';

# NÊN: chỉ ghi dữ liệu vận hành tối thiểu,
# không raw URI/query/headers/body.
log_format safer 'rid=$request_id route=orders_api '
                 'method=$request_method status=$status rt=$request_time';
```

Ví dụ `unsafe` chỉ để nhận biết anti-pattern. **Không triển khai** dòng đó trên hệ thống có credential thật.

## 13. Chính sách ở API gateway/CDN/WAF và service mesh

Khi có nhiều lớp trung gian, mỗi lớp có **cấu hình log, sampling, retry và caching riêng**.

| Tầng | Policy nên xác định | Điều cần kiểm tra thực tế |
| --- | --- | --- |
| **CDN/WAF** | Không thu full headers/body chứa secret; TTL/retention phù hợp | Sampled requests, WAF event, managed rule debug, dashboard exports |
| **Edge load balancer** | TLS termination/reencryption, identity upstream, logging allowlist | Có ghi raw URL/query hoặc request headers không? |
| **API gateway** | Chỉ chấp nhận credential transport được phép; route token đúng RS | Authentication plugin, retries, shadow traffic, route defaults |
| **Service mesh sidecar** | mTLS service identity, hạn chế tap/debug và propagation | Trace tags, header capture, trusted ingress/egress |
| **AS ingress** | Token/refresh/introspection endpoint không log form body/Basic secret | Body sampling, `auth_request` hooks, audit |
| **RS ingress** | Không bypass authorization; sender constraint được giữ nguyên | Forwarded URI, DPoP proof, cert identity đã xác minh |

Không nên tin vào một chính sách “redact ở SIEM” rồi bỏ qua cấu hình gốc. **Credential có thể đã tới nền tảng trung gian trước khi SIEM nhận được dữ liệu**.

### Retry và traffic mirroring

Proxy retry một request POST tới upstream khác có thể tạo **tác động nghiệp vụ lặp lại** dù token chưa lộ. Đối với thao tác có side effect, cần **idempotency nghiệp vụ** và retry policy theo method/điểm commit. Traffic mirroring chứa Bearer token đến staging có thể làm lộ secret và dữ liệu cho nhóm/môi trường không được phép; nếu cần thử nghiệm, hãy dùng **request synthetic đã loại mọi credential** hoặc hệ thống replay được kiểm soát.

**Không log, mirror hoặc xuất production OAuth access token chỉ để debug hạ tầng.**

## 14. Proxy không được quyết định quyền chỉ từ định dạng token

Giả sử gateway nhìn thấy một opaque token dạng `opq_...`. Nó **không thể tự biết** scope, audience, thời hạn hay trạng thái revoke chỉ từ tiền tố. Nếu gateway làm authentication:

1. Cấu hình **issuer/AS tin cậy** từ phía server, không từ header `X-Issuer` của caller.
2. Sử dụng introspection qua kênh xác thực hoặc cơ chế xác minh token đã được phê duyệt.
3. Chỉ coi token hợp lệ nếu `active: true` từ nguồn tin cậy, đúng expected audience và đủ scope theo route.
4. Nếu token **sender-constrained**, RS/gateway phải kiểm DPoP/mTLS proof **ở request hiện tại**, đối chiếu `cnf` từ AS.
5. RS vẫn nên thực hiện **authorization trên tài nguyên/tenant**; gateway không thể suy được mọi quyền nghiệp vụ chỉ từ một scope.
6. Không trả `active: true` giả hoặc dùng kết quả cache hết hạn khi AS lỗi.

**Một proxy chỉ kiểm “header Authorization tồn tại” là không đủ**. Một proxy chỉ gọi introspection rồi cho mọi endpoint đi qua nếu `active: true` cũng chưa đủ: thiếu audience/scope/object authorization có thể tạo confused-deputy hoặc token forwarding vulnerability.

### Phân biệt gateway xác thực và RS xác thực

Có hai mô hình hợp lệ khi thiết kế cẩn thận:

- **RS tự introspect:** gateway chuyển đúng credential qua đường đáng tin, RS kiểm đầy đủ token và quyền.
- **Gateway thực thi một phần xác minh:** gateway tạo **identity assertion/headers nội bộ đã xác thực** mà RS được phép tin theo hợp đồng, nhưng backend phải được chống truy cập trực tiếp và gateway phải bảo vệ mapping, TTL, issuer, audience, proof và revoke.

Nếu chọn mô hình thứ hai, **client không được tự gắn identity header** giống header gateway dùng; gateway phải xóa/ghi đè. RS không nên dựa vào metadata được relay trong kênh HTTP nội bộ không xác thực.

## 15. Phát hiện rò rỉ qua proxy mà không dùng token production

Để kiểm chứng **end-to-end**, có thể phát một **canary credential giả dành riêng cho staging** hoặc chuỗi nhận diện không có quyền truy cập dữ liệu thật; gửi request qua toàn bộ chuỗi proxy.

### Một bài kiểm tra cho log redaction

Giả sử dùng chuỗi canary `LEAK_CANARY_7D4B_NOT_A_TOKEN`:

1. Gửi request thử tới route kiểm thử được phép, với query/header/body mang canary theo chính sách của test.
2. Truy vấn access log, gateway log, WAF event, tracing backend, error tracker và hệ thống backup/export **trong phạm vi test**.
3. Kiểm tra canary **không xuất hiện** ở những kho lẽ ra không lưu raw credential. Nếu có, ghi nhận **vị trí, loại field, cấu hình thu thập và quyền truy cập**, không copy raw token thật.
4. Kiểm các biến thể: query đầu/cuối, tên tham số encode, duplicate params, path chứa secret giả, header tùy chỉnh, lỗi `400/401/500`, debug mode.
5. Xác nhận query token bị **từ chối** ở tầng xử lý yêu cầu; nếu vẫn xuất hiện trong log **trước khi bị chặn**, redaction ingress vẫn chưa đạt.

**Không dùng token production làm canary**, không chủ động phát tán bí mật thật qua email, chat, issue tracker hoặc dịch vụ logging.

### Các metric hữu ích

- `oauth_query_token_rejections_total` theo route/môi trường, không gắn raw URL.
- `sensitive_log_field_redactions_total` theo loại field và collector.
- `proxy_upstream_tls_failures_total`, `proxy_route_mismatch_total` và các sự cố forwarding sai đích.
- `introspection_dependency_failures_total`, cache hit/miss và `active:false` theo outcome đã chuẩn hóa.
- `token_revocation_propagation_delay_seconds` đo từ revoke commit đến RS ngừng chấp nhận.
- `security_incidents_token_leakage_total` theo nguồn rò rỉ (proxy, client, AS, observability).

Tránh metric label chứa **token, hash/token fingerprint, user ID, email hoặc full URL**; chúng vừa nhạy cảm vừa tạo cardinality không kiểm soát. Audit có định danh nội bộ cần thiết phải được phân quyền, mã hóa/lưu giữ theo retention policy.

## 16. Khi token đã lộ vào log proxy: ứng phó sự cố

Một khi token xuất hiện trong access log hoặc APM, hãy xử lý như một **sự cố rò rỉ credential có nguy cơ replay**, ngay cả khi chưa có bằng chứng attacker đã sử dụng nó.

### Bước 1 — Ngăn nguồn phát tán tiếp

Ngừng logging raw URL/header/body ở điểm sớm nhất có thể, tắt request dump/traffic mirroring không cần thiết, chỉnh CDN/WAF capture và sửa client dùng query token. **Đừng tạo thêm raw token logs để tìm nguyên nhân**.

### Bước 2 — Phân loại phạm vi và thời gian

Xác định **nơi token được lưu**, khoảng thời gian, issuer, client, audience, scope, token family và quyền truy cập log. Dùng correlation ID, event ID hoặc fingerprint nội bộ có kiểm soát; không phát tán token thực qua kênh điều tra.

### Bước 3 — Thu hồi credential bị ảnh hưởng

- Revoke **access token** đã lộ tại AS qua cơ chế AS/RFC 7009 phù hợp.
- Nếu log có **refresh token**, cần xem xét thu hồi **token family/grant**; chỉ revoke access token không chặn cấp token mới từ refresh token còn lộ.
- Nếu log có **client secret**, credential xác thực introspection hoặc mTLS/DPoP private key, phải xử lý **rotation/vô hiệu hóa** tương ứng.
- Nếu rò rỉ xảy ra khi client còn bị compromise, phải khắc phục **nguồn xâm nhập**, không chỉ cấp token mới vào môi trường đó.

**RFC 7009** định nghĩa việc OAuth client gọi revocation endpoint; chức năng thu hồi grant bởi người dùng là luồng quản trị khác có xác thực/ủy quyền riêng. Không giả định một thao tác logout frontend sẽ vô hiệu toàn bộ token.

### Bước 4 — Xác minh hiệu lực trên RS

Sau khi AS commit revoke, introspection đáng tin thường trả `active: false`. Nhưng RS có thể còn **cache `active: true`**. Kiểm SLO thu hồi, TTL cache, replica lag và event invalidation; ưu tiên chặn token bị ảnh hưởng trong trường hợp sự cố nghiêm trọng theo cơ chế được thiết kế trước.

### Bước 5 — Rà soát những bản sao đã lưu

Kiểm quyền truy cập và retention của CDN/WAF, gateway, collector, SIEM, APM, error report, backup, exports và ticket. Yêu cầu xóa/scrub bản sao theo khả năng và quy định áp dụng, nhưng **không giả định xóa log đồng nghĩa token chưa từng lộ**.

### Bước 6 — Điều tra và phục hồi

Đối chiếu hành vi truy cập theo audience/scope, timeline và dấu hiệu bất thường; kiểm dữ liệu đã bị đọc/xuất hoặc thao tác đã commit. Cập nhật redaction rules, test canary và triển khai quy trình review cấu hình proxy trước thay đổi tiếp theo.

## 17. Introspection caching và khả năng chịu lỗi sau khi proxy bị lộ

Trong kiến trúc opaque token, rủi ro rò rỉ và hiệu lực thu hồi gắn chặt với nhau.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant GW as Gateway / Proxy
    participant RS as Resource Server
    participant AS as Authorization Server
    participant SOC as Security operator
    C->>GW: Authorization: Bearer T1
    GW->>RS: Chuyển T1 đúng RS, nhưng logging config sai
    RS->>AS: Introspection T1
    AS-->>RS: active=true
    Note over RS: Cache positive result trong TTL
    SOC->>AS: Phát hiện log leak, revoke T1
    AS->>AS: Commit revoked
    C->>GW: Một request khác với T1
    GW->>RS: Forward đúng đích
    Note over RS: Có thể còn cache active trước revoke
    RS-->>C: Quyết định theo cache policy và quyền
    Note over RS: Cache hết hạn / invalidation có hiệu lực
    RS->>AS: Introspection lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Các nguyên tắc an toàn:**

1. **Introspection cache** nên có key ràng buộc issuer/AS, token fingerprint và ngữ cảnh RS/caller khi AS giới hạn metadata; không dùng raw token làm metric label.
2. TTL không vượt `exp` nếu có, và phải tương thích **revocation SLO**. Một cache hit vẫn phải kiểm audience, scope và quyền dữ liệu của từng request.
3. Nếu AS **timeout**, RS không có kết luận token active. Khi không có cache được phê duyệt còn TTL, RS **không cấp quyền**, có thể trả `503`.
4. Nếu AS trả `active: false`, RS không được dùng một bản cache active cũ sau khi nó đã bị invalidated/hết hạn.
5. Nếu token dùng **DPoP/mTLS**, cached introspection metadata **không thay proof của request hiện tại**.
6. **Replication lag** và proxy cache là hai nguồn staleness khác nhau; cần đo tổng thời gian **AS revoke commit → RS từ chối**.

**Tránh nhầm lẫn lỗi:** `401 invalid_token` nghĩa token không được công nhận, `403 insufficient_scope` là token thiếu quyền, còn `503` có thể biểu thị dependency xác minh không khả dụng. Proxy không được chuyển toàn bộ timeout thành `200` thành công vì muốn đảm bảo availability.

## 18. Tình huống xuyên suốt: token lọt vào CDN/WAF event

Giả sử công ty có ứng dụng `sales-portal` gọi `orders-api` bằng opaque Bearer access token T1; T1 có `aud=orders-api`, `scope=orders.read` và TTL 15 phút.

| Mốc giả định | Sự kiện | Hệ quả/việc cần kiểm |
| --- | --- | --- |
| **10:00** | Client nhận T1 từ AS | T1 hợp lệ theo scope/audience và grant |
| **10:01** | SDK cũ gửi `?access_token=T1` qua CDN | Vi phạm quy tắc truyền access token trong query |
| **10:01:01** | WAF lưu full request URI vào security event | Raw T1 có thể có mặt trong dashboard/export |
| **10:02** | Reverse proxy trả 400 do query token bị cấm | **Việc từ chối không xóa event đã được WAF tạo trước đó** |
| **10:03** | Công cụ SIEM nhận bản sao sự kiện | Phạm vi điều tra mở rộng sang collector/backup |
| **10:04** | Đội an ninh phát hiện và ngừng logging raw URI | Chặn phát tán tiếp, sửa client sang header |
| **10:05** | AS revoke T1 | Token không còn hợp lệ tại nguồn trạng thái |
| **10:05–10:05+TTL** | RS có thể vẫn cache `active: true` | Cần invalidation/SLO phù hợp, không giả định revoke tức thì |
| **10:06** | Các thành phần đã scrub, RS từ chối T1 sau cập nhật | Không còn quyền truy cập token cũ; vẫn điều tra các bản sao |
| **10:10** | Client nhận T2 an toàn qua flow hợp lệ | Chỉ sau khi sửa SDK/logging và giới hạn blast radius |

**Bài học từ tình huống:** chỉ thêm một rule gateway `400` cho query token **không bảo đảm bí mật**, vì CDN hoặc WAF phía trước có thể đã ghi request. Redaction và chặn query phải được kiểm chứng **xuyên từng lớp**, từ điểm nhận Internet đến nơi lưu log cuối.

### Nếu T1 là DPoP-bound token?

Chỉ rò rỉ T1 có thể **chưa đủ** để replay nếu attacker không nắm DPoP private key. Nhưng vẫn phải coi đây là security event: kiểm xem log có chứa proof, key, session hay các credential khác không; thu hồi token theo policy và sửa đường rò rỉ. Nếu attacker **điều khiển client ký proof** hoặc lấy được private key, binding có thể không còn bảo vệ đủ.

## 19. Ma trận kiểm thử chống rò rỉ qua proxy

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Client gửi `?access_token=T1` | Gateway/RS từ chối; không introspect query token như credential hợp lệ |
| Query token xuất hiện sau `page=1` | Vẫn từ chối sau khi parse chuẩn hóa |
| Query `access%5Ftoken=T1` hoặc duplicate `access_token` | Không bypass parser/security policy |
| Có cả Authorization header và query `access_token` | `400 invalid_request` theo policy, không chọn một token tùy ý |
| Proxy access log khi chặn query token | **Không chứa raw T1** hoặc full query |
| Path có canary trông như credential | Log policy không ghi secret trong path |
| Header `Authorization: Bearer T1` đến đúng RS | RS nhận token qua kênh tin cậy; log không chứa T1 |
| API gateway HTTP debug bật trong staging | Không xuất Authorization/Cookie/DPoP/body ra external sink |
| WAF/CDN sampled request | Field nhạy cảm được bỏ/redact trước khi lưu hoặc export |
| Tracing gắn full HTTP URL | Sanitization loại query/credential, không chỉ che trên dashboard |
| RS introspection body `token=T1` | AS xử lý token, proxy không log body hoặc Basic caller secret |
| Revocation body `token=T1` | Không log body, giữ đúng quyền xác thực client |
| Reverse proxy mirror sang staging | Không gửi raw credential hoặc production personal data tới staging |
| Gateway forward Authorization sang upstream không thuộc allowlist | Bị chặn hoặc credential được loại khỏi request không được phép |
| Redirect từ RS sang origin khác | Client không phát tán Authorization/secret; kiểm tra policy thư viện HTTP |
| Edge HTTPS nhưng backend HTTP plaintext | Threat model/test phát hiện transport không được bảo vệ |
| Gateway mTLS: client gửi giả `X-Client-Cert` | Header bị xóa/ghi đè; backend không tin dữ liệu chưa xác minh |
| DPoP `htu` sau rewrite path/host | RS dùng trusted public URI, không tin forwarded headers giả |
| DPoP proof bị log | Redaction bao phủ header `DPoP` và metadata nhạy cảm |
| Shared cache xử lý response mang Authorization | Không để user B nhận response cá nhân hóa của A |
| Gateway cache introspection `active: true` | TTL/issuer/audience/caller scope đúng và revoke theo SLO |
| AS introspection timeout khi không cache hợp lệ | Không cấp quyền, lỗi phụ thuộc được phân loại |
| Token active nhưng `aud` sai RS | Bị từ chối dù proxy đã xác thực request |
| Token active nhưng `scope` thiếu | `403 insufficient_scope` tại lớp authorization phù hợp |
| Token active, scope đúng nhưng khác tenant | Bị từ chối vì quyền đối tượng |
| Log collector/backend lỗi | Không fallback sang debug dump raw credentials |
| Restore backup của log cũ | Kiểm điều tra và scrub theo chính sách, không coi credential cũ an toàn |
| Client secret/introspection caller credential xuất hiện trong log | Incident response đánh giá và rotate credential liên quan |
| Canary test lặp sau sửa gateway | Không có raw canary ở bất kỳ điểm log/trace nào được kiểm |
| Một proxy route backend bị bypass | RS vẫn xác minh token/quyền hoặc chặn đường direct access |

**Không dùng token thật để kiểm thử rò rỉ.** Sử dụng canary hoặc credential test của môi trường được phép, đo tại **mọi proxy và data sink** vì một bài test đơn lẻ ở RS không đủ.

## 20. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist bảo mật proxy

- Đã vẽ sơ đồ **forward proxy, CDN/WAF, reverse proxy, gateway, service mesh**, nơi TLS chấm dứt và nơi token được giải mã.
- Mọi đoạn kết nối chứa credential đều sử dụng **TLS/mTLS và endpoint identity** phù hợp; không giả định HTTPS phía client bảo vệ backend plaintext.
- Client **không gửi OAuth access token trong URI query**; gateway/RS từ chối và log trước gateway **không ghi raw URL**.
- Chỉ forward `Authorization` tới **upstream RS/AS đáng tin cậy**, không mirror/redirect raw credential sang dịch vụ khác.
- Không log full request line, query, token path, `Authorization`, `Cookie`, `Set-Cookie`, DPoP proof, client secret hoặc form body của token/introspection/revocation endpoints.
- Observability dùng **allowlist fields** và sanitization tại **điểm thu thập đầu tiên**, không chỉ ẩn nội dung ở dashboard.
- CDN/WAF sampling, trace exporter, error reporter, backup và ticket đều có policy **retention và quyền truy cập** cho dữ liệu nhạy cảm.
- Shared cache không lưu/trao nhầm authenticated response; metadata introspection cache có TTL và context, không fail-open.
- Nếu dùng DPoP/mTLS, gateway giữ đúng **trusted public URI** hoặc client certificate đã được TLS xác minh; xóa/ghi đè header giả mạo.
- RS kiểm `active`, audience, scope, expiry, revocation/grant state và object-level authorization, kể cả khi gateway đã kiểm một phần.
- AS introspection caller được xác thực; request body `token` và credential caller không xuất hiện trong log.
- Có **SLO thu hồi** tính cả RS cache, AS cache, replica lag và invalidation.
- Có **runbook xử lý token lộ**: chặn nguồn, phân loại, revoke token/family/key thích hợp, điều tra log copies và xác minh RS.
- Có **negative tests xuyên tầng** với canary, query encoding, header forwarding, WAF events, APM, cache, mTLS/DPoP và AS outage.

### Câu hỏi tự kiểm tra

1. Một forward proxy chỉ làm HTTPS CONNECT có đọc được `Authorization` header bên trong TLS không? Khi nào câu trả lời thay đổi?
2. Vì sao HTTPS từ client tới gateway **không đủ** khi gateway kết thúc TLS rồi gọi backend qua HTTP?
3. Opaque token bị ghi vào log có an toàn hơn JWT bearer token không? Tại sao?
4. RFC 9700 thay đổi khuyến cáo lịch sử của RFC 6750 mục 2.3 về token trong URI query như thế nào?
5. Tại sao log format sử dụng `$request` hoặc `$request_uri` có thể nguy hiểm dù không log `Authorization`?
6. Introspection theo RFC 7662 truyền token trong vị trí nào và vì sao reverse proxy trước AS vẫn cần bảo vệ body?
7. Vì sao một rule từ chối query token ở API gateway không đủ nếu WAF phía trước đã lưu full URL?
8. Sự khác nhau giữa **lộ raw token** và **shared cache trả nhầm response được xác thực** là gì?
9. Khi backend nhận `X-Client-Cert` do client tự khai, điều gì thiếu để nó trở thành bằng chứng mTLS?
10. Vì sao gateway phải có nguồn **public URI tin cậy** nếu RS xác minh DPoP `htu`?
11. Khi AS đã revoke T1 nhưng RS còn cache `active: true`, cần đo SLO dựa trên mốc nào?
12. Nếu AS introspection timeout, proxy có thể tự trả `active: true` để bảo đảm availability không?
13. Khi phát hiện cả access token và refresh token trong proxy logs, cách chọn phạm vi thu hồi khác gì so với chỉ lộ access token?
14. Tại sao xóa log cuối cùng tại SIEM không chắc đã xóa mọi bản sao credential?

**Ghi nhớ:** rò rỉ qua proxy chủ yếu xảy ra ở **những lớp được phép nhìn thấy HTTP request**, nơi credential đi vào **URL/header/body, logs, traces, WAF events, caches hoặc forwarding sai đích**. Đừng chỉ bảo vệ client và AS: hãy bảo vệ **mọi TLS termination point, đường proxy → backend, observability pipeline và bản sao backup**. Với opaque token, việc **introspection, audience, scope, expiry, thu hồi và RS cache** vẫn phải đúng khi có sự cố. Nếu token đã lộ, **redact nguồn, thu hồi credential đúng phạm vi và xác minh độ trễ chặn ở RS** — không giả định “không đọc được opaque token” hoặc “HTTPS đã bật” là đủ.

**Tài liệu chuẩn tham khảo:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9111** — *HTTP Caching*: https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
