# Phân tích 400, 401, 403 và 404 theo nguồn phản hồi

Khi một client nhận HTTP **400, 401, 403 hoặc 404**, câu hỏi đầu tiên không nên là “ứng dụng đã làm gì sai?”, mà là: **thiết bị hoặc thành phần nào đã tạo ra phản hồi này?** Trong hệ thống hiện đại, trình duyệt có thể đi qua CDN, WAF, load balancer, ingress proxy, API gateway, bộ xác thực và một hoặc nhiều service trước khi nhận được một dòng status. Một mã 403 từ WAF không có cùng nguyên nhân với 403 do kiểm tra quyền trên ứng dụng; một 404 từ ingress không có nghĩa tài nguyên trong database không tồn tại.

Bài học thuộc chương **HTTP và gRPC** của **NETWORK_TROUBLESHOOTING**, tập trung vào cách **phân tích 400, 401, 403 và 404 theo nguồn phản hồi**. Mục tiêu là xác định triệu chứng, phạm vi, điểm phát sinh status, và bằng chứng ở từng tầng DNS/IP/routing/TCP/TLS/HTTP hoặc HTTP/2/gRPC bằng công cụ đo, log và packet capture. Chỉ thay đổi cấu hình sau khi có giả thuyết được kiểm chứng và được phép thực hiện.

> **Quy ước:** `api.demo.example`, `auth.demo.example` và các IP `192.0.2.10`, `198.51.100.20`, `203.0.113.15` là ví dụ dành cho tài liệu, không phải endpoint hoạt động. Dải TEST-NET `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` không dành để đo Internet thực. Các mẩu log trong bài là dữ liệu giả định; chỉ kiểm tra hệ thống và tài khoản bạn có quyền.

## 1. Mục tiêu học tập và tiêu chí tư duy

Sau bài này, bạn có thể:

1. Diễn giải đúng ý nghĩa giao thức của HTTP **400 Bad Request**, **401 Unauthorized**, **403 Forbidden** và **404 Not Found**, đồng thời tránh quy kết nguyên nhân theo status đơn lẻ.
2. Vẽ chuỗi proxy/CDN/WAF/gateway/service và phân biệt **status phát sinh tại chỗ**, **status từ upstream được chuyển tiếp**, **status bị viết lại**, và **status từ cache**.
3. Kiểm tra request-target, method, path, query, Host/`:authority`, TLS SNI, HTTP version, Authorization và route/identity context **mà không lộ thông tin bí mật**.
4. Sử dụng `curl`, browser DevTools, gateway access logs, trace ID, server logs và phép đo thời gian để tìm **điểm đầu tiên trả status**.
5. Phân biệt **HTTP status** với **gRPC status**, biết vai trò `grpc-status` trong trailers và các khác biệt khi gRPC chưa đi tới server.
6. Nhận diện khi **HTTP/2, gRPC-Web, reverse proxy, mTLS, load balancer hoặc CDN** có thể thay đổi cách client nhìn lỗi.
7. Xây dựng timeline nhiều vị trí với một request ID, ghi kết luận có giới hạn, thử nghiệm xác nhận an toàn và tiêu chí phục hồi.

Nguyên tắc xuyên suốt: **status code mô tả kết quả mà một thành phần muốn báo cho client; nó không tự chứng minh thành phần nào tạo status hay lý do nội bộ của thành phần đó**.

## 2. Đường đi một request: ai có thể trả lỗi?

Sơ đồ giả định cho API HTTPS:

```mermaid
flowchart LR
    C["Client / browser / grpc client"] --> D["DNS / routing / TCP / TLS"]
    D --> E["CDN / WAF / edge proxy"]
    E --> G["Load balancer / ingress"]
    G --> A["API gateway / auth middleware"]
    A --> S["Service / app router"]
    S --> B["Database / dependency"]
    L["Access log / trace / audit log"] -. "Đối chiếu từng hop" .-> E
    L -.-> G
    L -.-> A
    L -.-> S
```

Một request có thể được trả ngay ở bất kỳ thành phần nào **trước khi đi đến service S**:

- **Client hoặc browser:** có thể tạo lỗi cục bộ (ví dụ không gửi được request vì certificate/DNS) nhưng khi **không nhận được HTTP response thật**, không nên ghi một mã HTTP tưởng tượng.
- **CDN/edge:** có thể trả response từ cache, WAF rule, bot policy, hostname mapping hoặc access control.
- **Load balancer/ingress:** có thể tạo 400 vì request không hợp lệ, 404 vì không có route theo host/path, hoặc 403 theo access policy.
- **API gateway/auth middleware:** có thể trả 401 vì thiếu/chưa đạt xác thực, 403 vì chính sách, 404 vì route/tenant không khớp.
- **Ứng dụng:** có thể trả 400 vì validation, 401/403 theo quyền và 404 vì resource không có hoặc cố ý che thông tin.
- **Upstream dependency:** có thể trả lỗi rồi được ứng dụng/gateway chuyển nguyên status, bọc thành body khác hoặc **chuyển đổi mã**.
- **Cache:** có thể phục vụ lại một response lỗi trước đó theo cơ chế cache và policy; status nhận được không chứng minh origin vừa được gọi.

### 2.1. Ba câu hỏi độc lập

| Câu hỏi | Bằng chứng phù hợp | Sai lầm thường gặp |
| --- | --- | --- |
| **Client thực sự nhận mã gì?** | HTTP status line/`:status`, header, body, thời điểm, HTTP version | Chỉ nhìn thông báo UI “Access denied” rồi đoán 403 |
| **Thành phần nào phát sinh mã đó?** | Access log edge/gateway/origin, request ID, upstream status, response flags, trace | Chỉ dựa vào `Server` hoặc `Via` trong response |
| **Vì sao thành phần đó tạo status?** | Rule ID, route match, auth decision, validation error code, resource lookup, audit log | Suy lý do từ số 400/401/403/404 mà không xem log |

**Nguồn phản hồi** (*response origin*) có thể khác **máy chủ kết nối TCP/TLS**. Nếu CDN terminate TLS và tạo 403, TCP peer thấy ở client chính là CDN. Nếu CDN nhận 403 từ origin rồi chuyển tiếp, client vẫn thấy peer CDN nhưng **nguyên nhân có thể ở origin**.

## 3. Ý nghĩa giao thức của bốn mã HTTP

| HTTP status | Ý nghĩa cốt lõi | Những nguyên nhân thường cần phân biệt |
| --- | --- | --- |
| **400 Bad Request** | Server không thể hoặc không muốn xử lý request do vấn đề được xem là lỗi ở request | Request syntax/framing, invalid target/headers, Host/authority không hợp lệ, validation payload, giới hạn/protocol checking tại proxy |
| **401 Unauthorized** | Request thiếu thông tin xác thực hợp lệ cho tài nguyên đích; thực tế là **authentication required/failed** | Thiếu token/cookie, token hết hạn/sai issuer/audience, challenge auth, session invalid |
| **403 Forbidden** | Server hiểu request nhưng **từ chối thực hiện** | User đã xác thực nhưng thiếu quyền, WAF/geo/IP deny, mTLS/identity policy, tenant access, service policy |
| **404 Not Found** | Server không tìm thấy tài nguyên tương ứng hoặc không muốn tiết lộ sự tồn tại | Ingress route không khớp, API path/version sai, resource thực sự thiếu, tenant namespace, deliberate concealment, cache 404 |

### 3.1. 400 không có nghĩa “client viết JSON sai” trong mọi trường hợp

HTTP 400 có thể được tạo **trước khi ứng dụng đọc body** vì gateway phát hiện header hoặc request framing không hợp lệ. Ngược lại, ứng dụng có thể trả 400 khi nhận được HTTP request hợp lệ nhưng dữ liệu nghiệp vụ không qua validation. Một số API dùng 422 cho validation, 413 cho body quá lớn, 431 cho header fields quá lớn hoặc 405 cho method không được hỗ trợ; **đừng gộp mọi lỗi request vào 400** nếu hệ thống đã trả mã khác.

### 3.2. 401 liên quan xác thực, không đồng nghĩa thiếu quyền

Với HTTP authentication chuẩn, response **401** từ origin phải kèm **`WWW-Authenticate`** challenge phù hợp. Trong thực tế, một số API/session-based ứng dụng có thể trả 401 mà không kèm challenge chuẩn; sự thiếu header đó là một điểm cần ghi nhận, **không tự xác định gateway hay ứng dụng đã tạo status**. **`Authorization`** trong request mang credentials/secret và không nên in nguyên giá trị vào ticket.

**407 Proxy Authentication Required** là mã riêng cho proxy authentication, với `Proxy-Authenticate`, không phải 401; nếu gặp 407 cần điều tra proxy chain thay vì token của API đích.

### 3.3. 403 có thể xuất hiện trước hoặc sau xác thực

403 thường được dùng khi policy quyết định không cho phép request. Điều này có thể xảy ra **sau khi** xác thực thành công nhưng user thiếu role/scope, hoặc **trước khi** request tới auth middleware nếu WAF chặn theo IP/geo/rule. Một số ứng dụng dùng 403 ngay cả khi chưa có credentials; **không được suy “403 nghĩa token chắc chắn đúng”**.

### 3.4. 404 không luôn có nghĩa tài nguyên chưa từng tồn tại

HTTP cho phép server trả 404 để **che giấu** sự tồn tại của một tài nguyên bị cấm truy cập. Ngoài ra CDN, ingress hoặc API gateway có thể 404 vì host/path/method/route không khớp dù service và database vẫn hoạt động. Phân biệt **route-level 404** với **resource-level 404** bằng route match/access log, request ID và dữ liệu lookup tương ứng, không suy từ body “Not Found”.

## 4. Chuẩn bị bằng chứng: đừng thay đổi request khi chưa lưu trạng thái lỗi

Thu tối thiểu những dữ kiện dưới đây từ **đúng một request thất bại**:

1. **Thời điểm** ISO 8601 có timezone và khoảng lỗi, cùng một correlation/request ID nếu hệ thống có.
2. **Nguồn**: client/site, IP public sau NAT (nếu cần và được phép), VPN/proxy, trình duyệt/ứng dụng, user role hoặc tenant ID đã được ẩn danh.
3. **Đích**: hostname, DNS A/AAAA, TCP peer, port, TLS SNI và HTTP Host/`:authority`, HTTP version.
4. **Request metadata**: method, path, query sau khi **loại secret/PII**, `Content-Type`, `Accept`, routing headers quan trọng và kích thước body.
5. **Response**: HTTP status, response headers không nhạy cảm, body error code đã khử dữ liệu nhạy cảm, `WWW-Authenticate` nếu 401, `Age`/cache status nếu có.
6. **Điểm đo**: client trace, edge log, ingress log, gateway log, origin/service log, auth decision, dependency log và mốc thời gian.
7. **Triệu chứng ứng dụng**: login bị lặp, UI báo resource missing, gRPC `UNAUTHENTICATED`/`PERMISSION_DENIED`, timeout hay TLS failure thực sự?
8. **Phạm vi**: tất cả user, một tenant, một region, một host, một route, một token, một HTTP version hay một CDN PoP?

Không ghi nguyên **Bearer token**, cookie phiên, API key, mật khẩu, mTLS private key hoặc query string chứa token vào pcap chia sẻ/log ticket. Có thể giữ **tên header**, token fingerprint đã được xử lý an toàn hoặc claims được chọn/ẩn danh để so chính sách, tùy quy định.

## 5. Hướng kiểm tra theo mã và nguồn phát

| Mã | Nếu từ edge/WAF | Nếu từ ingress/API gateway | Nếu từ app/auth service |
| --- | --- | --- | --- |
| 400 | Request syntax/header không đạt policy, Host bất thường, protocol mismatch | Route/request validation, HTTP/2 pseudo-header, size/encoding | Payload/schema validation, field invalid, business precondition được ánh xạ thành 400 |
| 401 | Edge auth challenge/session chưa hợp lệ nếu triển khai | JWT/OIDC verification, auth subrequest, token missing/expired | Login/session/token verification tại service |
| 403 | WAF rule, bot/geo/IP, abuse policy | IP allowlist, role/scope/route policy, mTLS identity | RBAC/ABAC, tenant ownership, object-level authorization |
| 404 | CDN cache 404, hostname mapping, edge route | Không có virtual host/path/backend route, rewrite sai | Resource không tồn tại, API endpoint/version sai, cố ý che resource |

**Bảng là tập hợp giả thuyết, không phải bảng tra tự động.** Bất kỳ layer nào cũng có thể chuyển tiếp status do upstream tạo hoặc viết lại status khác. Cần bằng chứng **origin/forwarded/generated** của layer tương ứng.

## 6. Phân biệt status phát sinh tại chỗ và status upstream

Hãy xem một request qua ingress:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN/WAF
    participant G as Ingress/Gateway
    participant S as Service
    C->>E: GET /v1/orders/42
    E->>G: Forward + request ID
    G->>S: Forward request
    S-->>G: HTTP 404 JSON (resource missing)
    G-->>E: HTTP 404 upstream_status=404
    E-->>C: HTTP 404, cache bypass
```

Và một kịch bản khác, **cùng status 404**:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN/WAF
    participant G as Ingress/Gateway
    participant S as Service
    C->>E: GET /v1/orders/42
    E->>G: Forward + request ID
    Note over G: Host/path không khớp route
    G-->>E: HTTP 404 do ingress tạo
    E-->>C: HTTP 404
    Note over S: Service không nhận request
```

Trong cả hai trường hợp client thấy **404**. Khác biệt nằm ở log:

- **404 từ origin:** gateway có request ID, target upstream và `upstream_status=404`; service có access log/trace tương ứng và ghi resource lookup không thấy.
- **404 tại gateway:** ingress ghi `route_not_found` hoặc `no_route` theo cách gọi của sản phẩm, không gọi upstream; service có thể **không có log request đó**.
- **404 từ cache:** edge ghi `cache_hit` (hoặc thông tin tương đương), origin có thể không nhận request mới; response có thể kèm `Age` và cache metadata.
- **404 do rewrite:** edge/gateway nhận 404/403 từ backend rồi chuyển đổi; phải xem **cả downstream_status và upstream_status**, không chỉ mã gửi cho client.

**Không có log service chưa đủ chứng minh service không nhận request.** Có thể log sampling, log ingestion lag, route tới instance khác, request bị reject trước middleware access-log, hoặc correlation ID không được propagate. Hãy xác nhận config/log coverage và xem **counter upstream request** tại gateway.

## 7. Những trường response header hữu ích nhưng không phải chứng cứ tuyệt đối

| Header / dấu hiệu | Có thể gợi ý | Giới hạn |
| --- | --- | --- |
| `Server` | Tên sản phẩm ở layer cuối/đầu sinh response | Bị cấu hình, rewrite hoặc spoof; thường không phải origin thực |
| `Via` | Có intermediary/proxy xử lý theo chuẩn HTTP | Không phải proxy nào cũng gửi, có thể bị bỏ |
| `X-Request-ID`, `traceparent` | Khả năng ghép log qua các chặng | Client có thể tự cung cấp ID; cần biết layer nào tạo/chuẩn hóa |
| `X-Cache`, `Age`, `CF-Cache-Status` hoặc tên tương đương | Cache hit/miss/revalidation tùy CDN | Tên header theo nhà cung cấp; không độc lập xác nhận origin |
| `WWW-Authenticate` | Challenge auth của response 401 | Không nói JWT fail tại layer nào nếu không có auth logs |
| `Content-Type` | Dạng body HTML/JSON/problem+json/grpc | Không chứng minh nguồn; edge có thể phát JSON và app có thể phát HTML |
| `Retry-After` | Hướng dẫn thời gian thử lại với status phù hợp | Không có ở mọi 4xx, không định danh layer |
| `Location` | Hướng redirect khi status có redirect | 401/403/404 không tự trở thành redirect chỉ vì app có login UI |
| Header đặc thù gateway/WAF | Rule ID, PoP/edge region, response flags, upstream time | Phải đọc tài liệu nội bộ và log của đúng sản phẩm |

Với HTTP/2 và HTTP/3, response status là pseudo-header `:status` trong protocol framing; `curl`/DevTools thường trình bày dạng mã 400/401/403/404 quen thuộc. Không cố tìm text status line HTTP/1.1 trong pcap HTTP/2/TLS khi dữ liệu đã được mã hóa.

### 7.1. Không coi body “người quen” là chữ ký chắc chắn

Một trang HTML `403 Forbidden` có thể do CDN template, reverse proxy default page hoặc ứng dụng trả HTML. JSON như `{"error":"not_found"}` có thể được gateway chuẩn hóa từ nhiều upstream. **Response body chỉ là dấu hiệu phụ**; cần request ID, route target, rule ID hoặc upstream status để xác định nguồn.

### 7.2. Status cuối cùng có thể khác mã nội bộ

Ví dụ auth service trả 401 cho API gateway, gateway chuyển thành 403 để client không được biết trạng thái token, hoặc backend trả 404 nhưng edge phục vụ 200 từ cache trong một cửa sổ khác. Khi đối chiếu, ghi **status ở mỗi hop** và thời điểm thay đổi; không gán lỗi ứng dụng theo mã chỉ xuất hiện ở client.

## 8. 400 Bad Request: request bị từ chối ở tầng nào?

400 thường cần chia thành **malformed HTTP/protocol** và **application validation**.

### 8.1. 400 tại load balancer/ingress trước khi gọi service

Ví dụ giả định client gửi request qua một proxy với `Host` sai domain dự kiến, header bị trùng/không hợp lệ hoặc URL encoding không đáp ứng policy; ingress trả 400 và không gọi backend.

**Bằng chứng cần đọc:**

- Access/error logs tại ingress ghi 400 cùng connection ID/request ID và **không có upstream target**.
- Proxy/parser log cho biết invalid header, malformed request line, invalid authority hoặc lỗi HTTP/2 framing.
- `curl -v` cho biết HTTP version, Host/`:authority`, method/path và peer; log client phải được **che Authorization/cookie**.
- Nếu yêu cầu tới một route qua TLS, kiểm tra **SNI, Host/`:authority`** có thống nhất với virtual host/certificate và gateway routing hay không.

**Phân biệt đặc biệt:** lỗi TLS handshake/certificate có thể xảy ra **trước HTTP**; khi đó client không nhận HTTP 400 thật. Không chuyển lỗi `SSL certificate problem` thành “HTTP 400” trong báo cáo.

### 8.2. 400 từ ứng dụng do validation

Ví dụ giả định service trả:

```json
{
  "error_code": "INVALID_FIELD",
  "field": "quantity",
  "message": "must be a positive integer",
  "request_id": "req-demo-42"
}
```

Đây là **mẫu minh họa** và không phải schema chuẩn bắt buộc. Nếu service access log có request ID và validation log cho `quantity` không hợp lệ, đồng thời gateway ghi upstream 400, có bằng chứng **app tạo 400**. Không kết luận request framing sai chỉ vì status 400.

### 8.3. Đừng bỏ qua HTTP/2 pseudo-header

HTTP/2 sử dụng các pseudo-header như `:method`, `:scheme`, `:authority` và `:path`. Các proxy có thể từ chối request sai thứ tự/không hợp lệ hoặc chuyển HTTP/2↔HTTP/1.1 không đúng; HTTP/2 stream cũng có thể bị **RST_STREAM** hoặc connection error **mà không hề có response status 400**. Phân biệt hai tình huống bằng client trace và proxy logs.

**Không thử tự tạo request malformed trên hệ thống ngoài phạm vi.** Việc gửi request bất thường để tìm parser discrepancy có thể tác động bảo mật/định tuyến; bài học tập trung vào đọc lỗi đã xảy ra và tái hiện có kiểm soát trong lab.

## 9. 401 Unauthorized: xác thực thất bại tại đâu?

Để chẩn đoán 401, nên phân biệt **credentials thiếu**, **credentials bị từ chối** và **tài khoản đã xác thực nhưng quyền không phù hợp**. Ba tình huống có thể được ánh xạ status khác nhau tùy API, nhưng nguyên nhân vận hành khác hẳn.

| Dấu hiệu | Giả thuyết | Nguồn kiểm chứng |
| --- | --- | --- |
| Request thiếu `Authorization`/session cookie | Client không gửi credential hoặc proxy loại bỏ | Client request metadata (không giá trị secret), gateway auth log |
| Token hết hạn theo thời gian | `exp` không hợp lệ, clock skew hoặc refresh fail | Identity provider/validator reason code, đồng hồ client/gateway |
| Token đúng định dạng nhưng sai issuer/audience | Auth policy không tin token cho API này | Issuer/audience chỉ số đã được phép ghi, validator logs |
| JWT signature/algorithm verification fail | Token bị sai/thay đổi hoặc key rotation mismatch | Auth component logs, key/JWKS refresh logs |
| Cookie phiên không còn hợp lệ | Session expired/revoked, SameSite/domain/path/cookie delivery | Browser DevTools và session store logs, không in cookie |
| `WWW-Authenticate` challenge thay đổi | Có cơ chế xác thực khác hoặc layer auth khác phát response | Header + route/auth logs |
| Chỉ lỗi tại một region | Auth cache/JWKS/time/secret distribution lệch | Gateway/IdP logs theo region, request ID |

Một **401 do edge** có thể xuất hiện trước khi API gateway biết tới request. Nếu edge log ghi `auth_rejected` và origin không có request (đã xác minh coverage), ưu tiên xử lý edge policy/identity integration. Nếu gateway chuyển tiếp request với principal hợp lệ và service trả 401 do session logic riêng, ưu tiên log ứng dụng.

### 9.1. Không tiết lộ token để “so sánh”

Không đặt JWT/Bearer token thật trong command minh họa, ticket, log hoặc file pcap chia sẻ. Để đối chiếu:

- Ghi **có/không có header**, scheme (Bearer, Basic) và nguồn cấp token.
- Ghi mã lý do validator như expired, signature_invalid, audience_mismatch **nếu log được phép**.
- Ẩn claims nhạy cảm; nếu cần correlating token, dùng fingerprint một chiều theo chuẩn nội bộ.
- Chỉ tái hiện bằng **test credential** do hệ thống cấp cho lab, không dùng token production trong tài liệu.

### 9.2. 401 sau redirect đăng nhập

Trình duyệt có thể nhận `302` tới login, rồi login endpoint trả `401`, hoặc SPA hiển thị “session expired” trong khi API trả 403. Ghi đầy đủ **redirect chain, HTTP status từng request, cookie scope, CORS và browser console**. Một UI banner không thay thế response status của request API bị lỗi.

## 10. 403 Forbidden: chính sách của ai đã chặn?

403 thường khó hơn 401 vì nhiều lớp cùng có quyền từ chối:

| Nơi tạo 403 | Dấu hiệu được kiểm chứng tốt hơn | Hướng điều tra |
| --- | --- | --- |
| **WAF/CDN** | WAF action=block, rule ID, edge request ID/PoP/time; không chuyển upstream | Rule match, bot/geo/IP reputation, false positive theo policy |
| **API gateway** | Route/consumer/API key/quota/allowlist decision trong gateway log | Scope, subscription, IP allowlist, usage plan, policy |
| **Identity-aware proxy** | Principal authenticated, device posture, group/policy deny | Policy của IAP, identity, device trust, mTLS |
| **Service authorizer** | Principal/tenant/resource/action, decision=deny trong app audit log | RBAC/ABAC, object-level rights, tenant mismatch |
| **Storage/CDN origin** | Origin trả access denied hoặc được map thành 403 | Bucket/object policy, signed URL, origin access permission |
| **Mạng/host security** | Firewall có thể chặn/RESET traffic; **không nhất thiết trả HTTP 403** | Phải tìm layer HTTP nào sinh status, không đồng nhất ACL drop với 403 |

**Điểm then chốt:** một firewall L3/L4 chặn SYN thường gây timeout/RST/ICMP, **không tự tạo HTTP 403**. Muốn có HTTP status phải có thành phần **hiểu HTTP** (proxy/WAF/L7 gateway hoặc app) thực sự tạo response.

### 10.1. RBAC/ABAC và object-level authorization

Để xác minh 403 từ app, cần biết **principal đã được xác thực**, action (READ/UPDATE), resource ID đã ẩn danh, tenant context và policy revision. Ví dụ:

```text
request_id=req-demo-42
route=GET /v1/orders/{id}
principal_id=actor-demo
tenant=tenant-A
action=order.read
resource_tenant=tenant-B
decision=DENY
downstream_status=403
```

Log này cho bằng chứng từ **service authorizer** nếu nó thực sự thuộc luồng đang điều tra. Không suy từ 403 rằng principal ID đã đúng trong toàn bộ hệ thống; cần kiểm tra nó được xác minh tại đâu và có được propagate an toàn không.

### 10.2. 403 do WAF có thể phụ thuộc đường truy cập

Cùng URL có thể 403 khi qua một CDN PoP, nhưng thành công ở đường nội bộ hoặc theo một IP nguồn khác. Trước khi tắt rule, đối chiếu WAF rule ID, request fingerprint đã khử bí mật, path/headers, method, client address, user agent và thời gian. **Không cố né WAF, thay IP hoặc gửi payload bất thường để vượt chính sách**; việc kiểm tra phải trong quyền và quy trình của đội bảo mật.

## 11. 404 Not Found: không thấy route hay không thấy tài nguyên?

### 11.1. Bốn tầng có thể trả 404

| Tầng | Ví dụ | Bằng chứng phân biệt |
| --- | --- | --- |
| CDN/edge | Hostname chưa cấu hình, negative cache 404, edge rewrite sai | Edge cache status, zone/route mapping, origin hit log |
| Ingress/API gateway | `/api/v2/orders` chưa có route hoặc prefix strip sai | Matched route ID rỗng, upstream_not_selected, ingress 404 |
| Application router | Service nhận request nhưng không có handler cho path/method/version | Access log path, router decision, deploy/version |
| Business resource | Handler chạy nhưng order ID không tồn tại hoặc không thuộc tenant | Handler trace, lookup result và policy (đã ẩn dữ liệu) |

**404 có thể là chính sách bảo mật chủ động.** Một ứng dụng có thể cố ý dùng 404 thay 403 khi không muốn tiết lộ resource tồn tại; không so “user A nhận 404, user B nhận 200” rồi kết luận ngay database thiếu bản ghi. Kiểm tra access control trước khi suy lý do.

### 11.2. URL normalization, path prefix và method

Thực tế nhiều 404 xuất hiện do:

- Gateway định tuyến theo **host/path prefix**, trong khi client dùng hostname hoặc path khác.
- Proxy strip/append prefix hai lần: `/api/v1/orders` thành `/orders` hoặc `/api/api/v1/orders`.
- Trailing slash, URL encoding, case sensitivity và path rewrite làm handler không khớp.
- Client gọi API version đã bỏ hoặc route mới chỉ triển khai ở một region.
- HTTP method khác (POST thay GET) có thể được app trả 404 hoặc 405 tùy router; không mặc định cứ method sai là 404.
- Gọi nhầm **service port/ingress** hoặc DNS trả về edge khác.

Muốn xác định, ghi **raw path mà client gửi** và **path sau rewrite** tại gateway, không sửa URL hàng loạt để thử trúng route. Lưu ý query string có thể mang token hoặc PII và phải được redact trước khi đưa vào ticket.

### 11.3. Cache 404 và negative caching

HTTP cho phép một số response 404 được cache theo chính sách và semantics của hệ thống. Nếu client vẫn nhận 404 sau khi resource đã xuất hiện, xem `Age`, cache key, stale behavior, CDN edge location, conditional request và origin log.

Không tự purge cache toàn CDN để “thử”. Trước hết chứng minh cache hit đang phục vụ response cũ và xác nhận cache key/TTL; mọi invalidation nên theo thủ tục có quyền để tránh ảnh hưởng tải origin.

## 12. Host, HTTP/2 :authority và TLS SNI: ba nơi có thể lệch

Trong HTTPS, client thường thực hiện:

1. DNS trả IP cho hostname.
2. TCP/TLS kết nối tới IP/port; TLS ClientHello chứa **SNI** trong trường hợp không bị che bằng ECH, cho server chọn certificate/virtual host.
3. HTTP/1.1 gửi `Host`; HTTP/2/HTTP/3 thường sử dụng **`:authority`** trong pseudo-header.
4. Proxy/ingress chọn route theo host/path, đôi khi bổ sung ALPN, client identity hoặc header nội bộ.

Nếu **SNI, HTTP authority và ingress route mapping không nhất quán**, có thể xuất hiện certificate failure trước HTTP, HTTP 400 do request/authority không phù hợp, 404 vì không có virtual host, hoặc 403 do policy không cho phép. Không có bảng ánh xạ cứng “SNI sai → luôn 400”.

### 12.1. Cách kiểm tra mà không đổi Host ngẫu nhiên

Khi biết **IP ingress thực sự được phép thử**, `curl --resolve` có thể giữ hostname trong URL (thường giữ SNI và Host/`:authority` theo tên URL) đồng thời định tuyến TCP tới IP đã chọn:

```bash
# Ví dụ giả định: chỉ thay bằng IP ingress có quyền kiểm tra.
# --resolve ép ánh xạ DNS của curl cho host/port, không sửa DNS hệ thống.
curl -v -i --connect-timeout 3 --max-time 12 \
  --resolve api.demo.example:443:198.51.100.20 \
  'https://api.demo.example/v1/orders/demo'
```

**Giới hạn:** nếu client dùng HTTP proxy, DNS/protocol flow có thể được proxy thực hiện nên phép thử không ép backend như mong muốn; đọc `-v`. Không dùng `-k/--insecure` để bỏ xác minh TLS chỉ nhằm xem status: điều đó thay đổi điều kiện bảo mật và có thể che lỗi thực. Nếu endpoint cần client certificate/mTLS hoặc route header đặc thù, phép thử phải được người quản trị thiết kế tương ứng.

### 12.2. Cùng IP không có nghĩa cùng backend

Load balancer/CDN có thể chọn backend khác nhau theo hostname, path, ALPN/HTTP version, cookie, source, region hoặc pool health. So hai phép thử cần giữ **hostname, path, method, auth identity, HTTP version và thời điểm** đủ tương đương; không chỉ ghim cùng IP.

## 13. Dùng curl đo response HTTP và giữ metadata có ích

Mục tiêu là lấy **HTTP status thật, headers, IP peer, thời gian, request ID** và lỗi TLS/TCP nếu có.

### 13.1. Đọc headers và thời gian

```bash
# Dùng một GET an toàn tại endpoint được phép; có thể ghi access log
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip} port=%{remote_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/v1/orders/demo'
```

Trên Windows PowerShell, dùng `curl.exe` và `-o NUL` thay `-o /dev/null`:

```powershell
curl.exe -sS -D - -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} version=%{http_version} ttfb=%{time_starttransfer}s total=%{time_total}s\n' 'https://api.demo.example/v1/orders/demo'
```

- `-D -` in response headers; `-o /dev/null` bỏ body của **phép đo**, không làm server ngừng xử lý GET.
- `http_code` = `000` thường có nghĩa công cụ **chưa nhận HTTP status**; xem curl exit code/stderr để phân biệt DNS, TCP, TLS, timeout và proxy.
- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` là **mốc tích lũy**, không được cộng trực tiếp.
- `curl -I` tạo request **HEAD**, khác GET; endpoint có thể có route/policy/cache khác. Để so lỗi GET, ưu tiên GET, không mặc định HEAD tương đương.
- Nếu dùng `-L`, client có thể đi theo redirect qua nhiều endpoint; ghi từng response trong chuỗi, không chỉ status cuối.

### 13.2. Chỉ định request ID thử nghiệm

Nếu gateway của bạn **được thiết kế** nhận một header correlation từ client, có thể dùng ID test không chứa thông tin cá nhân:

```bash
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -H 'X-Debug-Request: lab-20261208-001' \
  'https://api.demo.example/health'
```

Không mặc định `X-Debug-Request` được gateway tin tưởng hoặc ghi log. **Correlation ID do client tự cung cấp có thể bị giả mạo**; để điều tra chính thức, tốt nhất có ID do gateway tạo và được propagate đúng quy định, hoặc trace ID được hệ thống tracing kiểm soát. Chỉ dùng custom header đã được phê duyệt và chắc chắn không ảnh hưởng route/cache/security policy.

### 13.3. Vì sao `-v` có nguy cơ lộ secret?

`curl -v` có thể in request headers gồm **Authorization, Cookie** hoặc URL có token khi bạn truyền credentials. Trước khi gửi transcript, thay token/cookie bằng dấu ẩn, rút gọn query string và bỏ response body chứa PII. Tránh dùng `--trace`/`--trace-ascii` trên phiên production nhạy cảm nếu không có quyền và cách xử lý log phù hợp.

## 14. Phân tích 400/401/403/404 qua HTTP version và proxy

### 14.1. HTTP/1.1, HTTP/2 và HTTP/3

HTTP semantics của 400/401/403/404 về cơ bản giữ nguyên qua các phiên bản, nhưng cách framing, routing và log có thể khác:

| Phiên bản | Điểm cần xác nhận | Lỗi có thể không có HTTP status |
| --- | --- | --- |
| HTTP/1.1 trên TCP/TLS | Host, request line, header syntax, keepalive, proxy | TCP reset/timeout, TLS handshake failure |
| HTTP/2 trên TCP/TLS | `:method`, `:scheme`, `:authority`, `:path`, stream ID, ALPN `h2` | `RST_STREAM`/GOAWAY/connection error, TLS error |
| HTTP/3 trên QUIC | ALPN `h3`, QUIC session, stream framing, gateway support | QUIC transport/application connection error, UDP block/timeout |

Đừng đánh đồng **HTTP/2 stream reset** với 400; và cũng đừng đọc không thấy HTTP body trong pcap TLS rồi kết luận gateway chưa trả response. HTTP/3 dùng QUIC mã hóa; packet capture thụ động chủ yếu thấy UDP metadata, không đọc status nếu không có endpoint log hoặc decryption được phép.

### 14.2. HTTP/2/gRPC ở ingress

Một ingress có thể nhận HTTP/2 bên ngoài nhưng chuyển HTTP/1.1 sang backend REST, hoặc giữ HTTP/2 cho gRPC. Nếu backend gRPC không nhận đúng HTTP/2/content-type/te/trailers và proxy không hỗ trợ đủ, client có thể nhận **HTTP status do proxy tạo**, **gRPC status do gateway tổng hợp** hoặc lỗi transport mà không có status hợp lệ.

Do đó cần ghi **protocol ở từng hop**: client↔edge, edge↔gateway, gateway↔service; không suy giao thức backend chỉ từ `curl %{http_version}` ở client.

## 15. gRPC: hai không gian status rất dễ bị nhầm

Trong gRPC truyền thống trên HTTP/2, request/response sử dụng HTTP/2 với header như `:method: POST`, `:path: /package.Service/Method`, `content-type: application/grpc` và thường `te: trailers`. Một gRPC response hợp lệ **có thể có HTTP `:status: 200` nhưng RPC thất bại** vì `grpc-status` trong **trailers** khác 0.

### 15.1. Ví dụ RPC thất bại dù HTTP 200

```text
HTTP/2 :status: 200
content-type: application/grpc

(gRPC messages hoặc response body có thể rỗng)

Trailers:
grpc-status: 7
grpc-message: permission denied
```

Giải thích:

- **HTTP 200** ở lớp giao thức HTTP/2 cho biết response được xử lý theo cơ chế gRPC hợp lệ tại chặng đó.
- **grpc-status: 7** nghĩa **PERMISSION_DENIED**, tức RPC thất bại theo semantics gRPC.
- **`grpc-message`** chỉ là thông tin diễn giải tùy chọn, có thể được escape và **không thay thế mã**.
- Trailer có thể không nhìn được trong pcap vì TLS/QUIC bảo vệ dữ liệu; lấy từ gRPC client/server logs hoặc công cụ gRPC có quyền.

**Tuyệt đối không báo “gRPC OK vì HTTP 200”** nếu client RPC vẫn lỗi và trailer `grpc-status` không bằng 0.

### 15.2. Bảng gRPC status cần đối chiếu

| gRPC code | Tên | Phân biệt từ HTTP 4xx |
| ---: | --- | --- |
| **0** | `OK` | RPC thành công; không suy chỉ từ HTTP 200 |
| **3** | `INVALID_ARGUMENT` | Payload/request semantic invalid, gần nghĩa app validation 400 nhưng không có ánh xạ bắt buộc 1–1 |
| **5** | `NOT_FOUND` | Service không tìm thấy thực thể được yêu cầu, gần nghĩa một số 404 |
| **7** | `PERMISSION_DENIED` | Người gọi không có quyền thực hiện hành động; tương tự một số 403 |
| **12** | `UNIMPLEMENTED` | Method/service gRPC không được implement hoặc route method không tương thích |
| **16** | `UNAUTHENTICATED` | Thiếu hoặc không có credentials hợp lệ, tương tự một số 401 |
| **13** | `INTERNAL` | Internal error/protocol mapping; không tự xác nhận “server bug” |
| **14** | `UNAVAILABLE` | Service tạm không khả dụng/transport error, tùy trường hợp |
| **4** | `DEADLINE_EXCEEDED` | Deadline của RPC đã hết; không đồng nghĩa HTTP 408 |

**gRPC statuses là một không gian mã riêng.** Một RPC `NOT_FOUND` thường được biểu diễn bằng `grpc-status: 5` với HTTP/2 `:status: 200`, chứ không nhất thiết trả HTTP 404. Tương tự, gRPC `INVALID_ARGUMENT` có thể vẫn dùng HTTP 200.

## 16. Khi gRPC nhận HTTP 400/401/403/404 trước khi có gRPC response

Điều này xảy ra khi **CDN/ingress/auth gateway** trả HTTP status trực tiếp thay vì response gRPC hợp lệ. Ví dụ proxy trả:

```text
HTTP/2 :status: 401
content-type: text/html
www-authenticate: Bearer ...

(không có grpc-status trailer)
```

Client gRPC có thể báo một lỗi gRPC được **suy từ HTTP status** hoặc lỗi transport/protocol, phụ thuộc thư viện. Không thể khẳng định code trên dây là `grpc-status: 16` chỉ vì HTTP 401.

### 16.1. Ánh xạ fallback HTTP → gRPC khi `grpc-status` không có

Một quy tắc tiêu chuẩn cho gRPC-over-HTTP/2 đưa ra ánh xạ dự phòng **khi không có `grpc-status`**, với những ví dụ:

| HTTP response thiếu `grpc-status` | gRPC status fallback được chuẩn gRPC mô tả | Cách diễn giải điều tra |
| --- | --- | --- |
| **400** | `INTERNAL` (13) | Request/proxy/HTTP framing fail; không phải `INVALID_ARGUMENT` mặc định |
| **401** | `UNAUTHENTICATED` (16) | Có thể edge/auth layer trả HTTP 401 trước gRPC |
| **403** | `PERMISSION_DENIED` (7) | Có thể policy gateway trả 403 trước service |
| **404** | `UNIMPLEMENTED` (12) | Có thể proxy không biết route gRPC, không đồng nghĩa business entity `NOT_FOUND` |
| **200** nhưng thiếu grpc-status | `UNKNOWN` (2) theo fallback | HTTP 200 không đủ xác nhận RPC OK |
| **429 / 502 / 503 / 504** | `UNAVAILABLE` (14) theo mapping dự phòng | Có thể failure do intermediary/upstream, cần log |

Đây là **fallback mapping khi response không có `grpc-status`**, **không phải** công thức chuyển ngược mọi mã gRPC thành HTTP status. Thư viện/proxy có thể biểu diễn thông báo, diagnostics và một số edge case khác nhau; phải kiểm tra **HTTP status raw + trailers + gRPC client error**. Không báo một RPC “NOT_FOUND” chỉ vì gRPC client nhận `UNIMPLEMENTED` phát sinh từ HTTP 404 của ingress.

### 16.2. Trailers-only response

Một gRPC service có thể phản hồi **Trailers-Only**: status gRPC xuất hiện cùng header block cuối mà không có message body. Khi quan sát, phân biệt response chuẩn gRPC có `grpc-status` và content-type thích hợp với một HTTP error page do gateway tạo. Không mặc định “không có DATA frame” là request không đến server.

### 16.3. gRPC-Web khác gRPC truyền thống

Browser gRPC-Web thường sử dụng một proxy gRPC-Web hoặc gateway chuyển giữa format browser-compatible và gRPC backend. Cách đóng gói trailers, HTTP status và lỗi có thể khác; không áp trực tiếp mọi phép đo raw HTTP/2 gRPC cho gRPC-Web. Cần kiểm client protocol, proxy configuration và request ID trên cả **browser→proxy** lẫn **proxy→gRPC service**.

## 17. gRPC path, method và route-level 404

Native gRPC thường dùng path:

```text
:method: POST
:scheme: https
:authority: grpc.demo.example
:path: /demo.orders.v1.OrderService/GetOrder
content-type: application/grpc
te: trailers
```

Đường dẫn gRPC là **định danh service/method**, không phải REST resource path. Nếu proxy/ingress chỉ cấu hình route REST `/v1/orders/{id}`, nó có thể trả HTTP 404 vì không có route tới `/demo.orders.v1.OrderService/GetOrder`. Khi đó gRPC client có thể suy thành `UNIMPLEMENTED` từ HTTP 404 thiếu grpc-status.

Nếu request **đã tới gRPC service** nhưng method chưa được implement, server có thể trả gRPC `UNIMPLEMENTED` (12) trong `grpc-status` với HTTP 200. Hai tình huống phải phân biệt bằng gateway route target, backend access log và trailers.

**Không kết luận “GetOrder resource bị xóa”** khi gRPC `UNIMPLEMENTED`: đó có thể là sai tên fully-qualified service/method, sai package/version, deployment route hoặc backend chưa có method.

## 18. Công cụ gRPC: grpcurl và log có ý nghĩa hơn curl REST

Để kiểm tra gRPC trên một service **được phép truy cập**, dùng công cụ gRPC-aware thay vì cố coi raw HTTP response là kết quả RPC.

```bash
# Chỉ chạy trong lab hoặc endpoint gRPC được phép.
# Server phải bật reflection hoặc bạn phải cung cấp .proto/protoset.
grpcurl -vv grpc.demo.example:443 list

# Ví dụ giả định với gRPC health checking; server cần implement Health service.
grpcurl -vv -d '{"service":"demo.orders.v1.OrderService"}' \
  grpc.demo.example:443 grpc.health.v1.Health/Check
```

Đọc output:

- **gRPC code** (ví dụ `Unauthenticated`, `PermissionDenied`, `NotFound`, `Unimplemented`).
- Metadata response và trailers theo quyền, đặc biệt `grpc-status`/`grpc-message`, request ID.
- Timeouts, connection/TLS/ALPN errors và đích IP/hostname đúng.
- Reflection error có thể chỉ do **server tắt reflection**, không có nghĩa mọi RPC bị lỗi.
- `grpc.health.v1.Health/Check` chỉ hoạt động khi service có implement health checking; nếu không có sẽ báo `UNIMPLEMENTED`, không chứng minh backend down.

Nếu không có reflection, có thể dùng **proto/protoset do đội phát triển cấp** để gọi đúng service/method; không tự dò các phương thức không nằm trong phạm vi được phép. Dùng credentials test được cấp theo quy trình; không in access token thật vào command transcript.

### 18.1. Cần ghép metadata từ cả hai phía

Một gRPC client log nói `PERMISSION_DENIED` chưa đủ xác định nguồn: có thể từ service authorizer qua `grpc-status: 7`, hoặc từ HTTP 403 của proxy bị client mapping. Cần ghi **response HTTP status, content-type, grpc-status thực sự có/không, trailers và request ID** tại gateway/endpoint.

## 19. Chẩn đoán request từ trình duyệt: DevTools, CORS và status nhìn thấy

Trong browser, nên dùng Network tab để tìm **request cụ thể**:

1. Chọn request bị lỗi, ghi **Request URL, method, status code**, remote address nếu browser cho xem, timing và protocol.
2. Xem **Headers**: request Host/authority/Origin, response `WWW-Authenticate`, cache headers, request ID; **không xuất cookie/token nguyên văn**.
3. Tách **preflight OPTIONS** với request thực tế khi có CORS. Một OPTIONS 403/404 tại gateway có thể khiến browser **không gửi request GET/POST dự kiến**.
4. Xem redirect chain: lỗi cuối có thể là 401 của login endpoint, không phải API gốc.
5. Kiểm Service Worker/cache/browser extension nếu status trong UI và network log không khớp.
6. Đối chiếu same-origin/CORS policy với server logs; CORS block trong console có thể làm JavaScript **không đọc được response**, dù network request có thể đã nhận HTTP status.

**Không tự quy mọi CORS error thành HTTP 403.** CORS là cơ chế phía browser về khả năng truy cập response; server có thể trả 200 nhưng thiếu `Access-Control-Allow-Origin`, hoặc preflight có thể thất bại trước khi gửi request thật. Cần xem status của **đúng OPTIONS và actual request**.

## 20. Từ 400/401/403/404 đến DNS, TCP, TLS và HTTP

Không phải lúc nào câu chuyện cũng bắt đầu ở HTTP. Sử dụng bảng phân biệt:

| Triệu chứng | Đã nhận HTTP status thật chưa? | Hướng kiểm tra |
| --- | --- | --- |
| DNS `NXDOMAIN`/`SERVFAIL` | Chưa, nếu không tạo connection | Resolver, DNS policy, A/AAAA, split DNS |
| TCP SYN timeout | Chưa | Route, firewall L3/L4, NAT, load balancer reachability |
| TLS certificate validation error | Chưa có response HTTP của connection đó | SNI, chứng chỉ, chain, client clock, trust store |
| TLS/mTLS handshake bị từ chối | Chưa có response HTTP trong phần lớn trường hợp | Client cert, TLS policy, server error logs |
| HTTP **400** | Có | Request protocol vs app validation, layer phát status |
| HTTP **401** | Có | Challenge và auth logs tại edge/gateway/app |
| HTTP **403** | Có | WAF/IAP/API policy hoặc RBAC/ABAC |
| HTTP **404** | Có | CDN cache, gateway route, app router, resource lookup |
| HTTP/2 stream reset, không có `:status` | Không nhất thiết | H2 framing, ingress/proxy logs, transport |
| gRPC `UNAUTHENTICATED` | Có thể qua `grpc-status` hoặc mapping transport | Xem HTTP status và gRPC trailers riêng |

**Một HTTP 4xx chứng minh request đã đi đủ xa đến thành phần tạo response**, không chứng minh backend cuối cùng có thể truy cập được. Ngược lại, HTTP status có thể đến từ proxy local/forward proxy và không đi tới server đích như client tưởng.

## 21. Quy trình xác định nguồn phản hồi từng bước

```mermaid
flowchart TD
    A["Client báo 400/401/403/404"] --> B{"Đã nhận HTTP status thật?"}
    B -->|Chưa| C["DNS / TCP / TLS / proxy / HTTP2 stream error"]
    B -->|Có| D["Lưu URL, method, status, request ID, peer, timing"]
    D --> E{"Edge/CDN/WAF tạo response hay chuyển tiếp?"}
    E -->|Tại edge| F["Cache / WAF / auth / host mapping log"]
    E -->|Chuyển tiếp| G{"Ingress/gateway có gọi upstream?"}
    G -->|Không| H["Route match / parser / auth gateway"]
    G -->|Có| I["So downstream_status với upstream_status"]
    I --> J{"Service ghi nhận cùng request?"}
    J -->|Có| K["Auth/validation/resource lookup / dependency"]
    J -->|Không rõ| L["Kiểm coverage log, trace propagation, backend khác"]
    K --> M["Chọn giả thuyết và phép thử xác nhận"]
    F --> M
    H --> M
    L --> M
```

### 21.1. Đo theo ranh giới thay vì thu mọi log cùng lúc

Đầu tiên đặt câu hỏi: **“Request đã đi qua ranh giới edge→gateway chưa?”** Nếu có, tiếp tục **gateway→service**. Một cặp log ở hai phía cùng timestamp và request ID giúp khoanh nhanh hơn việc dò toàn bộ cluster.

Tại mỗi ranh giới, ghi:

- **request received** hay **request forwarded**?
- **route/upstream target** được chọn hay không?
- **response generated** hay **response upstream**?
- **downstream status** so với **upstream status** và response flags.
- **principal/tenant/resource policy** nếu mã liên quan 401/403/404.
- **timestamp và request/trace ID** do thành phần tin cậy cấp; chú ý NAT, proxy và clock offset.

### 21.2. Bằng chứng âm tính phải có giới hạn

“Không thấy service log” chỉ có nghĩa **log đã kiểm tra không có bản ghi tương ứng**. Có thể service nhận request qua một replica khác, log bị sampling hoặc request bị reject trước access log. Muốn khẳng định upstream không được gọi, cần thêm **gateway upstream request counter/trace, access log có coverage** hoặc capture ở ranh giới phù hợp.

## 22. Năm tình huống chẩn đoán chi tiết

### Tình huống A — 400 do ingress parser, không phải JSON body

**Dữ liệu giả định:** Client nhận 400 khi gọi `POST /v1/orders`. Ingress log có `downstream_status=400`, `upstream_cluster=-` và reason `invalid_authority`; service không thấy request trong log có coverage đủ. Client trace cho thấy HTTP/2 `:authority` khác hostname cấu hình.

**Kết luận có cơ sở:** ingress đã từ chối request trước khi gọi service vì authority/protocol issue; chưa có bằng chứng body JSON bị validation fail. Cần điều tra client URL/authority, gateway route/host policy và proxy chuyển HTTP/2. Sau sửa có quyền, thử lại request test và xác nhận service nhận request/response đúng.

### Tình huống B — 401 do token hết hạn tại API gateway

**Dữ liệu giả định:** Một nhóm user nhận 401, có `WWW-Authenticate: Bearer ...`; gateway auth log cho `token_expired` đúng request ID. Upstream service không được gọi. Cùng user sau refresh token hợp lệ gọi thành công.

**Kết luận:** xác thực ở gateway từ chối credentials đã hết hạn. Điều tra refresh flow, client clock, token lifetime và gateway validation config; không mở RBAC permission của service vì request chưa tới đó. Không lưu token thật trong ticket.

### Tình huống C — 403 do WAF, không phải RBAC

**Dữ liệu giả định:** URL đọc order trả 403 ở một edge PoP, nhưng service access log không thấy hit; WAF log ghi action=BLOCK, rule ID và client request ID khớp, origin không nhận traffic (được xác minh qua counter/trace).

**Kết luận:** WAF tạo response 403 tại edge theo rule hiện hành; cần đội an ninh xác minh đây là deny đúng thiết kế hay false positive. Không suy user đã xác thực thành công, cũng không tự tắt WAF để có HTTP 200.

### Tình huống D — 404 do gateway thiếu route sau deploy

**Dữ liệu giả định:** `GET /api/v2/orders/42` trả 404; edge chuyển tiếp request, ingress log cho route match rỗng sau một đợt deploy; server v2 vẫn nhận request ở đường nội bộ được phép nhưng không nhận qua ingress.

**Kết luận:** lỗi định tuyến API tại gateway/ingress là giả thuyết được hỗ trợ. Kiểm host/path prefix, rewrite và route revision; theo quy trình rollout/rollback của đội quản trị. Không đổi record order trong database để “sửa 404”.

### Tình huống E — 404 từ app để che tài nguyên không được phép

**Dữ liệu giả định:** User tenant-A truy cập order thuộc tenant-B nhận 404. Gateway đã forward; service log cùng request ID ghi `authorization_hide_existence=true` theo policy, lookup/resource ID đã được ẩn danh. User có quyền trong tenant-B có thể đọc order ở request độc lập.

**Kết luận:** 404 có thể là lựa chọn bảo mật của app, không phải route thiếu hoặc DB mất record. Không đề xuất thay 404 bằng 403 hay mở policy nếu chưa được chủ sở hữu ứng dụng phê duyệt.

## 23. Ba tình huống gRPC dễ chẩn đoán nhầm

### Tình huống F — gRPC `PERMISSION_DENIED` qua HTTP 200

**Dữ liệu giả định:** grpcurl gọi `GetOrder` nhận:

```text
HTTP/2 :status = 200
content-type = application/grpc
grpc-status = 7
grpc-message = permission denied
```

Gateway log ghi upstream HTTP 200; service authorizer ghi decision=DENY cho đúng RPC ID. **Kết luận:** RPC thất bại theo semantics gRPC, source ở service authorizer; dashboard chỉ đếm HTTP non-2xx sẽ bỏ sót lỗi. Cần giám sát **grpc-status** hoặc gRPC server/client metric, không chỉ HTTP status.

### Tình huống G — gRPC client nhận UNIMPLEMENTED từ HTTP 404 ingress

**Dữ liệu giả định:** Ingress trả HTTP 404 với `content-type: text/html`, **không có `grpc-status`**. gRPC client hiển thị `UNIMPLEMENTED` do fallback mapping. Không có backend hit.

**Kết luận:** vấn đề có thể là ingress route `/package.Service/Method`, HTTP/2 backend protocol hoặc route target, **không chắc method service thiếu triển khai**. Phải đọc raw HTTP 404 và gateway match log; không sửa gRPC handler chỉ từ code client.

### Tình huống H — gRPC UNAUTHENTICATED từ auth interceptor, không có HTTP 401

**Dữ liệu giả định:** Server gRPC nhận RPC, auth interceptor phát `grpc-status: 16` trong trailers, HTTP/2 `:status: 200`. API gateway vẫn ghi HTTP 200.

**Kết luận:** service/interceptor đã tạo gRPC `UNAUTHENTICATED`. Điều tra metadata auth, interceptor logs, token validator và propagation trong gRPC. Không quy HTTP 401 tại edge vì **không có HTTP 401** trong luồng này.

## 24. Bảng quyết định nhanh theo nguồn phản hồi

| Quan sát | Cách diễn giải phù hợp | Phép kiểm tiếp |
| --- | --- | --- |
| 400 + gateway `invalid_header` + upstream chưa chọn | HTTP parser/route layer có thể trả 400 | Host/authority, HTTP version, error log |
| 400 + service validation log khớp | App đã xử lý và từ chối payload | Schema/field validation, request sample đã ẩn dữ liệu |
| 401 + `WWW-Authenticate` + edge auth reject | Xác thực ở edge có thể bị từ chối | Auth reason code, IdP/session logs |
| 401 từ service, gateway upstream status 401 | Service hoặc upstream auth có thể là nguồn | Service token/session logs, trace |
| 403 + WAF block rule khớp ID | Edge policy có thể trả 403 | Rule ID, security approval, false positive assessment |
| 403 + principal resource access deny | Service authorizer trả 403 | RBAC/ABAC/tenant/action audit logs |
| 404 + gateway route not found | Gateway chưa forward đúng backend | Host/path/method/rewrite, deployment route table |
| 404 + service resource lookup miss | Business resource không tìm thấy | Lookup context, tenant namespace, app logs |
| 404 + edge cache hit/Age | Có thể nhận negative-cache response | Cache key, TTL, origin hit logs |
| HTTP 200 + `grpc-status: 7` | RPC PERMISSION_DENIED | Interceptor/app auth decision |
| HTTP 404 + không `grpc-status` | gRPC fallback có thể UNIMPLEMENTED | Ingress route/gRPC protocol, raw headers |
| HTTP 403 + không `grpc-status` | gRPC fallback có thể PERMISSION_DENIED | Gateway/WAF vs service logs |
| HTTP status không xuất hiện, TLS error | Chưa tới HTTP layer trong connection đó | DNS, TCP, SNI, cert, mTLS |
| UI báo 403 nhưng OPTIONS 404 | Preflight có thể chặn actual request | Browser Network: OPTIONS vs POST, CORS/gateway logs |

## 25. Phân tích latency và kết hợp với status

HTTP 4xx không đồng nghĩa tất cả lỗi đến “ngay”. Ví dụ:

| Tình huống | Thời gian có thể nổi bật | Ý nghĩa |
| --- | --- | --- |
| WAF trả 403 ngay tại edge | TTFB thấp, upstream không có hit | Không chứng minh app khỏe; chỉ cho thấy edge phát nhanh |
| Gateway hỏi external auth rồi trả 401 | TTFB tăng do auth subrequest | Cần auth service latency và timeout logs |
| 404 do DB lookup miss trong app | Server processing tăng, gateway upstream 404 | Phân biệt lookup/path/business context |
| CDN negative cache 404 | TTFB thấp, `Age` tăng | Origin có thể không được gọi |
| HTTP 400 sau request upload lớn | Có thể chờ đọc body/validation | Xem bytes received, content-length, client upload time |
| gRPC `PERMISSION_DENIED` HTTP 200 | Client RPC latency phản ánh interceptors | Không dựa vào HTTP status cho thành công |

`curl -w` cung cấp **time_namelookup, time_connect, time_appconnect, time_starttransfer, time_total**, nhưng đó là **mốc tích lũy**. Nếu body request lớn hoặc backend/auth lookup chậm, phân tích riêng upload/server time bằng gateway logs và trace; chỉ nhìn TTFB không biết layer nào tạo status.

### 25.1. Đã nhận 4xx không loại trừ vấn đề mạng

Một service có thể trả 401 chính xác, trong khi kết nối có RTT/packet loss cao làm response rất chậm. Ngược lại, request 400 có thể phản ánh proxy biến đổi header khi qua một đường VPN hoặc HTTP version khác. **Phân loại nguồn lỗi ứng dụng/HTTP và chất lượng mạng là hai chiều đánh giá khác nhau.** Khi cần, ghép route, TCP retransmission, TLS handshake và status qua một timeline.

## 26. Bài thực hành theo tình huống

Các bài chỉ sử dụng **lab cô lập** hoặc hệ thống có quyền kiểm tra. Không thử tài khoản người khác, không đoán token/ID tài nguyên, không tạo payload sai chuẩn để dò WAF ngoài phạm vi.

### Bài 1 — Xác định tác giả của 404

Client nhận 404. Gateway log: `status=404 upstream_status=404 upstream_cluster=orders-v1`. Service log: request ID khớp, `resource_not_found`.

**Câu hỏi:** nên kiểm tra route ingress hay resource lookup trước?

**Đáp án:** Có bằng chứng service nhận và trả 404, gateway chuyển mã upstream. Ưu tiên app lookup/tenant/resource ID (đã ẩn danh) hơn route ingress; vẫn kiểm route nếu bằng chứng về cluster không tin cậy.

### Bài 2 — 404 ở ingress chưa đến service

Gateway ghi `route_not_found`, upstream target trống, app không thấy request. Client đang gọi `/api/v3/orders` nhưng gateway chỉ có route `/api/v2/orders`.

**Đáp án:** giả thuyết chính là API version/path không khớp ingress route; xác minh raw path/host, route revision và gateway access log. Không sửa database order.

### Bài 3 — 401 hay 403?

Request A không có Authorization và gateway trả 401; request B có principal xác thực, nhưng policy service ghi `order.read DENY` rồi trả 403.

**Đáp án:** A là thiếu xác thực (authentication); B là từ chối quyền (authorization). Tuy nhiên đây là kết luận dựa trên **log quyết định**, không chỉ số status.

### Bài 4 — WAF trả 403

Edge log ghi `waf_rule_id=demo-rule action=block` đúng request ID, origin không có request hit theo counter.

**Đáp án:** Edge/WAF là nguồn 403; chuyển đội bảo mật xem rule và điều kiện block. Không đề xuất cho phép tất cả request đến origin.

### Bài 5 — 400 từ gateway hay app?

Client nhận 400; ingress log ghi `upstream_status=-` và parser error `invalid_header`. Ở request khác, ingress ghi `upstream_status=400`, service log `INVALID_FIELD`.

**Đáp án:** trường hợp đầu 400 do ingress/parser; trường hợp sau 400 do app validation theo bằng chứng. Cùng status nhưng cách khắc phục khác nhau.

### Bài 6 — HTTP status so với gRPC status

gRPC client nhận HTTP/2 `:status=200`, trailers có `grpc-status=5`.

**Đáp án:** RPC **NOT_FOUND**, dù HTTP 200. Điều tra resource-level gRPC logic hoặc interceptor dựa trên server logs; không ghi là HTTP 404.

### Bài 7 — HTTP 404 chuyển thành gRPC UNIMPLEMENTED

Gateway trả HTTP 404 không có grpc-status; grpcurl báo UNIMPLEMENTED. Backend không có log.

**Đáp án:** fallback mapping từ HTTP 404 có thể dẫn tới UNIMPLEMENTED; ưu tiên route/method path và HTTP/2/gRPC forwarding ở gateway trước khi khẳng định backend thiếu method.

### Bài 8 — CORS preflight

Browser hiển thị API failed; DevTools ghi OPTIONS trả 403, nhưng không thấy POST thực tế gửi đi.

**Đáp án:** preflight bị từ chối ở policy/CORS/route; chưa có bằng chứng backend đã xử lý POST. Kiểm gateway CORS middleware và Origin/method/headers được phép (không mở CORS vô điều kiện).

### Bài 9 — Cache làm 404 kéo dài

Origin giờ trả 200, CDN vẫn trả 404 với cache hit và `Age` tăng.

**Đáp án:** xác minh negative cache key/TTL/caching policy, origin request log và điều kiện khác biệt Host/path; chỉ purge cache khi có quyền và đánh giá tải.

### Bài 10 — Tách lỗi TLS khỏi HTTP 400

Một client curl báo certificate verification failure và `http_code=000`, người phụ trách ghi “HTTP 400”.

**Đáp án:** chưa nhận HTTP 400; lỗi thuộc TLS validation trước khi nhận response HTTP. Xem hostname/SNI, chứng chỉ, chain, trust store và clock, không dùng `-k` để đánh đồng “chạy được” với an toàn.

### Bài 11 — Cùng URL, khác region

Client khu vực A nhận 403, khu vực B nhận 200; edge A có WAF block rule, edge B không có. Application logs tại origin không ghi request A.

**Đáp án:** so WAF config/version/PoP, request metadata, source/IP policy và thời gian. Không kết luận user thiếu role nếu chính sách chặn xảy ra trước origin.

### Bài 12 — Thời gian cao dù status đúng

API trả 401 từ gateway; request ID ghi auth subrequest mất 900 ms, trong khi TCP/TLS đã hoàn tất nhanh.

**Đáp án:** mã 401 có thể phản ánh xác thực bị từ chối, còn 900 ms latency nghi xuất phát từ auth service/dependency. Cần auth trace và timeout logs; phân tách **nguyên nhân status** khỏi **nguyên nhân chậm**.

### Tự kiểm tra nhanh

1. **Có 401 thì token chắc chắn hết hạn?** Không; có thể thiếu, sai issuer/audience, invalid session hoặc edge auth policy.
2. **Có 403 thì user chắc chắn đã xác thực?** Không; WAF có thể chặn trước auth.
3. **Có 404 thì database không có resource?** Không; ingress route, CDN cache, app route và concealment cũng có thể 404.
4. **Có 400 thì request JSON sai?** Không; parser/Host/HTTP framing ở proxy cũng có thể trả 400.
5. **Header `Server` cho biết chính xác origin?** Không; intermediary có thể thay đổi hoặc tự tạo header.
6. **HTTP 200 chứng minh gRPC OK?** Không; cần `grpc-status=0` hoặc kết quả RPC tương đương.
7. **gRPC `UNIMPLEMENTED` luôn nghĩa backend chưa code method?** Không; có thể fallback từ HTTP 404 do ingress.
8. **CORS error nghĩa server chắc chắn trả 403?** Không; có thể 200 thiếu header CORS hoặc OPTIONS bị từ chối.
9. **Có thể xác định nguồn 4xx nếu service không có log?** Chưa chắc; phải kiểm log coverage và trace/gateway upstream counters.
10. **Dùng `curl -I` để tái hiện GET 404 có luôn tương đương?** Không; HEAD có route/cache/policy khác.

## 27. Mẫu biên bản điều tra và bàn giao

```text
Incident ID / timestamp ISO 8601 và timezone:
Ứng dụng, client, region/site/VPN, source IP đã được ẩn phù hợp:
Endpoint: hostname, path đã redact, query an toàn, method:
DNS A/AAAA, TCP peer, TLS SNI, HTTP Host/:authority, HTTP version:
Request Content-Type/Accept, body size, Authorization có/không:
Observed HTTP status, body error code đã redact, headers hữu ích:
WWW-Authenticate / cache Age/status / redirect chain nếu có:
Browser OPTIONS (preflight) và actual request nếu liên quan:
Edge/CDN/WAF: request ID, action, rule, cache hit/miss:
Ingress/API gateway: matched route, upstream target, downstream_status:
Upstream status/flags và response rewrite có/không:
Auth service decision/reason, principal/tenant context đã ẩn:
Origin app log/request ID, validation/authorization/resource lookup:
Nếu gRPC: raw HTTP status, content-type, grpc-status, trailers:
gRPC method path, interceptor result và mapping fallback nếu có:
DNS/TCP/TLS/HTTP timing (mốc tích lũy), curl exit code:
Pcap điểm đo (khi cần), dữ liệu TLS mã hóa và giới hạn phân tích:
Log coverage/tracing sampling, clock offset giữa hệ thống:
Ranh giới cuối cùng xác nhận request đi qua:
Layer thật sự tạo hoặc viết lại status và bằng chứng:
Giả thuyết được xác nhận / giả thuyết còn cần kiểm:
Thay đổi đã được phê duyệt, người thực hiện, rollback:
Đo lại cùng request test, identity/protocol/region và kết quả:
```

### 27.1. Công thức viết kết luận tốt

Thay vì: “API lỗi 403 vì user thiếu quyền”, viết:

> “Client nhận HTTP 403 tại 10:24 ICT cho request ID R. Edge WAF log có action=BLOCK, rule X, cùng thời điểm và source/URI; ingress không ghi upstream request theo counter đã kiểm chứng. Vì vậy 403 được tạo tại WAF trước khi gọi service. Chưa có cơ sở đánh giá RBAC của ứng dụng. Đề nghị đội bảo mật xem rule X theo quy trình.”

Thay vì: “gRPC service lỗi 404”, viết:

> “Client gRPC báo UNIMPLEMENTED; gateway trả HTTP 404 không có grpc-status và route match rỗng cho `/demo.orders.v1.OrderService/GetOrder`. Chưa có bằng chứng gRPC backend được gọi. Cần kiểm gateway route/service mapping trước khi kiểm method implementation.”

## 28. Tiêu chí hoàn thành và kết luận

Một phiên phân tích **400, 401, 403 và 404 theo nguồn phản hồi** được coi là có thể bàn giao khi trả lời đủ:

1. **Status nào thực sự được trả** và **đúng request** nào? Phân biệt HTTP status, redirect, CORS preflight, transport failure và gRPC status.
2. **Layer nào đã sinh response**: CDN/WAF, ingress/gateway, auth middleware, app, dependency hay cache? Dựa trên upstream/downstream status, rule/route/trace nào?
3. **Ý nghĩa nghiệp vụ/chính sách** của lỗi là gì? Với 400 xem parser vs validation; 401 xem authentication; 403 xem policy/authorization; 404 xem route/resource/concealment.
4. **Chứng cứ và giới hạn**: có request ID tại mỗi hop, clock đồng bộ, log coverage, cache behavior, HTTP version và credentials được bảo vệ chưa?
5. **Với gRPC**, đã có raw HTTP status, `grpc-status`/trailers hay chỉ một status được client suy từ HTTP error?
6. **Sau xử lý được phép**, cùng client, hostname, path, method, identity, region và protocol có trả kết quả mong đợi không? Cả status và latency/response content có được xác minh?

Một status HTTP chỉ là **điểm bắt đầu điều tra**, không phải nguyên nhân gốc. Trong **NETWORK_TROUBLESHOOTING**, cách làm đáng tin là lần theo request từ DNS/IP/TCP/TLS đến edge, gateway và ứng dụng, xác định **điểm đầu tiên tạo 400/401/403/404 hoặc grpc-status**, rồi dùng log, trace và phép thử đối chứng để xác nhận nguyên nhân trước khi thay cấu hình.
