# Chuyển tiếp bearer token, danh tính và giới hạn tin cậy của header

## Mục tiêu

Jaeger tiếp nhận trace qua OpenTelemetry/OTLP và cung cấp Query API/UI để điều tra. Trong môi trường có nhiều ứng dụng, nhóm vận hành và tenant, request thường đi qua ingress, API gateway, service mesh hoặc reverse proxy trước khi tới Jaeger. Các lớp trung gian này có thể xác thực bearer token, xác định danh tính người gọi và thêm header nội bộ. Nếu chuyển tiếp token hoặc tin cậy header sai cách, client có thể giả mạo danh tính, truy cập trace của nhóm khác hoặc làm lộ credential vào telemetry.

Bài học tập trung vào ranh giới tin cậy khi truyền bearer token và identity headers qua các hop:

- Phân biệt credential xác thực với metadata mô tả người dùng/service.
- Xác định thành phần được phép xác thực token và tạo danh tính tin cậy.
- Chuyển tiếp token đúng audience và scope, hoặc loại bỏ token trước khi tới Jaeger.
- Không tin header danh tính do client bên ngoài tự gửi.
- Bảo vệ OTLP ingest và Query API theo các chính sách khác nhau.
- Không đưa bearer token hoặc thông tin xác thực vào span, baggage, log hay trace attributes.
- Thiết kế cách ly tenant và kiểm thử giả mạo header.

Jaeger v2 là backend tracing, không phải identity provider. Không mặc định mọi Jaeger Query endpoint tự xác thực bearer token hoặc áp dụng quyền theo tenant. Khả năng auth phụ thuộc receiver, extension và component có trong bản build; nhiều triển khai đặt xác thực/ủy quyền ở gateway hoặc reverse proxy trước Jaeger. Hãy kiểm tra đúng cấu hình và phiên bản đang chạy.

## Phân biệt bearer token, principal và identity header

Ba khái niệm này có liên quan nhưng không thể thay thế nhau.

| Thành phần | Ý nghĩa | Ví dụ | Có phải bí mật? |
|---|---|---|---|
| Bearer token | Credential mà người sở hữu có thể dùng để chứng minh quyền | `Authorization: Bearer ...` | Có; phải bảo vệ như mật khẩu |
| Principal | Danh tính đã được xác thực bởi một thành phần tin cậy | user `alice`, workload `checkout-api` | Không nhất thiết bí mật, nhưng có thể nhạy cảm |
| Identity header | Metadata do proxy/gateway đặt sau khi xác thực | `X-Authenticated-User: alice` | Có thể nhạy cảm; chỉ tin từ proxy đáng tin |
| Authorization decision | Kết luận principal được phép thực hiện hành động nào trên tài nguyên nào | `traces:read` cho tenant `payments` | Là policy result, không phải credential |

Bearer token thường là JWT hoặc opaque token. Với JWT, gateway phải kiểm tra chữ ký bằng key tin cậy và xác minh các claim như `iss`, `aud`, `exp`, `nbf`, scope/role và tenant theo policy. Chỉ decode payload rồi tin claim là không đủ. Với opaque token, gateway có thể cần introspection tới authorization server.

Principal là kết quả của quá trình xác thực. Ví dụ gateway xác minh token có issuer hợp lệ, audience dành cho OTLP ingest và scope `traces:write`, sau đó xác định principal là workload `checkout-api`. Gateway có thể chuyển principal đó thành metadata nội bộ. Header này chỉ đáng tin nếu upstream không thể tự đặt nó và Jaeger chỉ nhận request từ gateway đã xác thực.

Không đồng nhất `X-Forwarded-User` với token. Header chỉ là chuỗi do bên gửi cung cấp; nó không tự chứng minh người dùng đã được xác thực.

## Ranh giới tin cậy trong kiến trúc Jaeger

Một triển khai có thể có các hop sau:

```mermaid
flowchart LR
    A[Ứng dụng / SDK] -->|OTLP + bearer token| B[Ingress / API Gateway]
    B -->|validate token, authorize| C[OTLP Gateway]
    C -->|OTLP + metadata nội bộ| D[Jaeger Collector]
    D --> E[(Trace storage)]
    F[Người vận hành] -->|HTTPS + session/token| G[Query Gateway]
    G -->|authorize traces:read| H[Jaeger Query / UI]
    H --> E
```

Gateway là ranh giới tin cậy:

1. Request từ mạng không tin cậy đi vào gateway qua TLS.
2. Gateway xác thực token, kiểm tra audience, thời hạn và quyền.
3. Gateway xóa identity headers do client tự gửi.
4. Gateway tạo metadata nội bộ từ principal đã xác thực.
5. Gateway kết nối tới Jaeger qua network path được giới hạn, tốt nhất có TLS/mTLS khi phù hợp.
6. Jaeger không nhận request trực tiếp từ client có thể bỏ qua gateway.

OTLP ingest và Query access là hai luồng bảo mật khác nhau. Ingest cần quyền ghi trace; Query cần quyền đọc và có thể cần giới hạn theo tenant, service hoặc môi trường. Không dùng một bearer token có quyền rộng cho cả hai nếu có thể cấp credential riêng.

### Ranh giới tin cậy theo từng hop

| Hop | Bên gửi được tin cậy ở mức nào? | Kiểm soát cần có |
|---|---|---|
| Ứng dụng → ingress | Chưa tin cậy trước khi xác thực | TLS, token validation, rate limit |
| Ingress → gateway nội bộ | Chỉ tin nếu kết nối và workload identity được xác minh | Network policy, mTLS hoặc service identity |
| Gateway → Jaeger Collector | Tin gateway đã xác thực; vẫn giới hạn endpoint và quyền | Private Service, mTLS khi cần, ingest policy |
| Người dùng → Query gateway | Chưa tin cậy trước khi xác thực | SSO/OIDC, MFA theo policy, authorization |
| Query gateway → Jaeger Query | Tin gateway nếu Jaeger không thể bị truy cập vòng ngoài | Private endpoint, allowlist/network policy |

Một header chỉ có thể được tin trong phạm vi hop đã xác định. Nếu request đi qua proxy khác, cần xác định proxy nào được phép thêm, xóa hoặc ghi đè header đó.

## Quy tắc chuyển tiếp bearer token

### Chỉ chuyển token tới đúng audience

Token được phát hành cho một resource server hoặc audience cụ thể. Token dành cho API nghiệp vụ không tự động phù hợp để gửi tới Jaeger; token dành cho OTLP ingest cũng không nên được dùng để đọc Query API.

Trước khi forward token, xác minh:

- `iss`: issuer nằm trong danh sách tin cậy.
- `aud`: có chứa đúng service/resource nhận token.
- `exp` và `nbf`: token còn hiệu lực theo thời gian.
- `scope`, `roles` hoặc claims quyền: cho phép đúng thao tác cần thực hiện.
- Tenant/environment claim: khớp phạm vi dữ liệu được phép.
- Chữ ký và thuật toán: hợp lệ theo trust configuration, không chấp nhận thuật toán do token tự chọn ngoài policy.

Nếu gateway chỉ cần xác thực client rồi Jaeger không cần token gốc, gateway nên tiêu thụ token tại ranh giới và dùng service identity riêng khi gọi Jaeger. Không forward token của người dùng qua nhiều service chỉ vì việc đó tiện hơn.

### Không chuyển tiếp mù quáng Authorization

Một proxy không nên mặc định forward mọi header `Authorization` tới mọi upstream. Cần xác định upstream có cần token đó không, token có đúng audience không và có nguy cơ bị ghi log hay không.

Hai mẫu thường dùng:

**Mẫu A — gateway xác thực, Jaeger tin gateway:** Gateway validate bearer token, authorize request, loại bỏ `Authorization` gốc và gửi request nội bộ kèm identity metadata đã được gateway tạo. Jaeger endpoint chỉ cho gateway truy cập. Đây là lựa chọn phù hợp khi Jaeger không cần token người dùng.

**Mẫu B — upstream tự xác thực token:** Gateway forward token nguyên vẹn chỉ khi Jaeger receiver hoặc auth middleware phía trước Jaeger được cấu hình để validate token đó, token có đúng audience và có policy rõ. Không dùng mẫu này nếu Jaeger chỉ bỏ qua header Authorization; khi đó token chỉ bị chuyển tiếp mà không được kiểm tra.

Nếu cần đổi user token thành token dành cho Jaeger, dùng token exchange hoặc cấp service token có audience/scope hẹp. Không tự tạo JWT bằng cách copy claim từ header.

### Không chuyển token qua trace context

Các header `traceparent`, `tracestate` và `baggage` thuộc W3C Trace Context/Baggage. Chúng phục vụ liên kết trace và truyền context có kiểm soát; chúng không phải cơ chế xác thực.

Không đặt bearer token, session cookie, API key, password hoặc raw Authorization header vào:

- Baggage.
- Span attributes hoặc resource attributes.
- Span event/log fields.
- Trace name hoặc operation name.
- Error message, exception stack hoặc status description.
- Query string được ghi vào span.

Trace có thể được gửi tới nhiều collector, backend, archive hoặc người dùng có quyền Query. Đưa token vào span biến credential ngắn hạn thành dữ liệu telemetry có thể được lưu trữ, index, export và xem lại lâu dài.

## Header danh tính và nguy cơ giả mạo

Các hệ thống proxy thường dùng header như:

- `X-Forwarded-User`
- `X-Authenticated-User`
- `X-Forwarded-Email`
- `X-Forwarded-Groups`
- `X-Forwarded-For`
- `X-Forwarded-Proto`
- `X-Request-ID`

Tên header không tạo ra độ tin cậy. Client có thể gửi cùng tên header từ Internet. Nếu proxy giữ nguyên giá trị đầu vào và Jaeger/backend tin giá trị đó, người gọi có thể giả danh user khác hoặc ghi dấu vết sai trong audit log.

### Strip rồi set lại

Quy tắc cơ bản tại ranh giới xác thực:

1. Xóa tất cả identity headers do client cung cấp thuộc namespace được bảo vệ.
2. Xác thực token hoặc session bằng issuer/key/service tin cậy.
3. Tạo principal từ kết quả xác thực, không từ giá trị header chưa xác minh.
4. Ghi đè bằng header canonical do gateway quản lý.
5. Chỉ cho phép upstream nhận các header đó từ gateway đã xác thực.

Ví dụ pseudoconfiguration của reverse proxy:

```nginx
location / {
    # Pseudocode: auth_request represents an authentication subrequest
    auth_request /_auth;

    # Never preserve identity headers supplied by the external client.
    proxy_set_header X-Forwarded-User $auth_user;
    proxy_set_header X-Authenticated-User $auth_user;
    proxy_set_header X-Forwarded-Groups $auth_groups;

    # The gateway consumes the original credential in this pattern.
    proxy_set_header Authorization "";

    proxy_pass http://jaeger-query;
}
```

Đây là pseudoconfiguration để minh họa thứ tự tin cậy; `$auth_user` và `$auth_groups` phải được tạo từ auth subrequest/module đáng tin và cần khai báo theo cấu hình NGINX thực tế. Không sao chép nguyên đoạn này như file cấu hình hoàn chỉnh nếu chưa triển khai endpoint xác thực.

Nếu dùng `X-Forwarded-For`, xử lý chuỗi proxy theo danh sách trusted proxies. Không lấy tùy tiện giá trị đầu tiên/cuối cùng từ header do client gửi. Địa chỉ IP trong header không thay thế danh tính đã xác thực.

### Không cho client gọi thẳng upstream

Ngay cả khi gateway strip/set header đúng, thiết kế vẫn không an toàn nếu client có thể gọi thẳng Jaeger Query Service. Cần:

- Đặt Jaeger Collector và Query trên private network.
- Không expose NodePort/LoadBalancer công khai nếu không có lớp auth tương ứng.
- Dùng NetworkPolicy hoặc firewall để chỉ gateway/agent được phép kết nối.
- Dùng mTLS/workload identity giữa proxy và Jaeger khi threat model yêu cầu.
- Giới hạn quyền Kubernetes RBAC đối với Service, Endpoint và ConfigMap chứa endpoint nội bộ.

Header danh tính chỉ đáng tin khi kết hợp với xác thực nguồn gửi và network isolation.

## Bảo vệ OTLP ingest

OTLP có thể dùng gRPC hoặc HTTP. Bearer token thường được gửi qua HTTP Authorization header hoặc gRPC metadata tương ứng. Receiver phải xác thực trước khi nhận dữ liệu từ nguồn không tin cậy.

### Xác thực ở gateway

Mô hình phổ biến là ingress/gateway xác thực token rồi chuyển OTLP tới Jaeger Collector trên mạng riêng. Gateway cần kiểm tra:

- Client có quyền `traces:write` hoặc quyền ingest tương ứng.
- Token dành cho endpoint ingest, không phải Query.
- Service/tenant được phép gửi vào namespace hoặc tenant đó.
- Kích thước request, số span, tốc độ gửi và concurrency nằm trong giới hạn.
- Identity header đầu vào đã được strip và thay bằng metadata tin cậy nếu cần.

Gateway nên từ chối request thiếu token hoặc token hết hạn bằng mã lỗi xác thực phù hợp. Không trả chi tiết nội bộ về issuer keys, policy hoặc backend topology cho client.

### Xác thực trong OpenTelemetry Collector receiver

OpenTelemetry Collector có thể dùng auth extension như Bearer Token Authenticator nếu bản build chứa component đó. Mẫu cấu hình khái niệm:

```yaml
extensions:
  bearertokenauth:
    scheme: "Bearer"
    token: "${env:OTLP_INGEST_TOKEN}"

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: bearertokenauth
      http:
        endpoint: 0.0.0.0:4318
        auth:
          authenticator: bearertokenauth

service:
  extensions: [bearertokenauth]
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [jaeger_storage_exporter]
```

Đây là ví dụ theo mô hình OpenTelemetry Collector. Trước khi dùng trong Jaeger v2, xác minh binary Jaeger đang chạy có đóng gói `bearertokenauth` extension và phiên bản component hỗ trợ đúng cấu trúc cấu hình. Nếu không có, đặt auth ở gateway/Collector riêng đứng trước Jaeger. Không giả định mọi component Contrib đều được tích hợp trong mọi Jaeger distribution.

Không hardcode token production vào ConfigMap hoặc file cấu hình được commit. Dùng Secret/secret manager và cơ chế mount/rotation của nền tảng. Biến môi trường có thể xuất hiện trong process metadata hoặc diagnostic output; cân nhắc mount secret file nếu component hỗ trợ.

### TLS là bắt buộc cho bearer token qua mạng

Bearer token có thể bị sử dụng bởi bất kỳ ai lấy được nó. Gửi token qua HTTP không mã hóa làm credential có thể bị nghe lén. Dùng HTTPS/TLS cho OTLP HTTP và TLS cho OTLP gRPC. Trong môi trường service-to-service, cân nhắc mTLS để xác thực workload ở cả hai phía.

TLS bảo vệ kênh truyền, nhưng không thay thế kiểm tra issuer, audience, expiry và scope. Một token hợp lệ nhưng có quyền sai vẫn phải bị từ chối.

## Bảo vệ Query API và UI

Query API có khả năng đọc trace đã lưu, bao gồm service names, operation, attributes, events và dữ liệu nghiệp vụ có thể nhạy cảm. Quyền đọc thường có mức độ rủi ro khác quyền ingest.

Thiết kế Query access nên tách:

- **User authentication:** xác thực người vận hành qua SSO/OIDC hoặc identity provider của tổ chức.
- **Authorization:** kiểm tra user/group/role có quyền xem Jaeger, tenant, service hoặc môi trường nào.
- **Gateway enforcement:** kiểm tra mọi request tới `/api/*` và UI routes, không chỉ trang chủ.
- **Network restriction:** Query Service chỉ nhận traffic từ gateway và workload quản trị được phép.
- **Audit:** ghi principal, action, resource scope, timestamp và kết quả policy; không ghi token.

Ẩn nút hoặc menu trong UI không phải authorization. Người dùng có thể gọi Query API trực tiếp nếu endpoint không được bảo vệ. Tương tự, giới hạn Search trong UI không ngăn client tự gọi API với query parameters khác.

Nếu Query API không có auth middleware phù hợp, reverse proxy cần bảo vệ cả UI và API routes. Kiểm tra các endpoint như `/api/services`, `/api/traces`, `/api/operations` và các endpoint phụ trợ. Không chỉ bảo vệ `/` rồi để `/api` public.

## Danh tính tenant và cách ly dữ liệu

Header `X-Tenant-ID` hoặc claim tenant trong JWT chỉ là thông tin định tuyến/authorization input. Nó không tự tạo cách ly trong Jaeger storage. Nếu một Jaeger Query có thể đọc toàn bộ index, một header tenant không được kiểm tra ở gateway không thể ngăn người dùng truy vấn dữ liệu tenant khác.

Các mẫu cách ly:

| Mẫu | Cách thực hiện | Mức cách ly và giới hạn |
|---|---|---|
| Một Jaeger, gateway filter | Gateway xác thực tenant và giới hạn query theo tenant/service | Cần bảo đảm mọi API/query path đều bị lọc; tránh bypass |
| Storage/index tách tenant | Mỗi tenant có index hoặc backend riêng, Query được định tuyến theo tenant | Giảm phạm vi lộ dữ liệu; cần quản lý mapping, retention và capacity |
| Jaeger deployment riêng | Mỗi trust domain/tenant có Query, Collector và storage riêng | Ranh giới mạnh hơn nhưng tăng chi phí vận hành |
| Multi-tenant backend có authorization native | Storage/API enforce tenant context ở tầng dữ liệu | Chỉ dùng nếu backend thực sự enforce, không chỉ nhận header |

Với gateway filtering, phải parse query và enforce tenant scope ở mọi endpoint, kể cả Trace ID lookup và dependency APIs. Nếu chỉ thêm `X-Tenant-ID` rồi forward nguyên query, người dùng có thể đổi Trace ID hoặc service filter để truy cập dữ liệu khác.

Không dùng `service.name` do client tự khai báo làm bằng chứng danh tính. Client có thể gửi span với tên service bất kỳ. Gateway có thể gắn identity từ workload certificate/token vào metadata riêng và áp dụng policy cho phép service name thuộc workload đó.

## Phân biệt header bảo mật với W3C Trace Context

| Header/context | Vai trò | Có chứng minh danh tính không? |
|---|---|---|
| `Authorization: Bearer ...` | Credential xác thực | Có thể, sau khi token được validate |
| `traceparent` | Trace ID, parent span ID và sampling flags | Không |
| `tracestate` | Vendor-specific tracing state | Không |
| `baggage` | Context metadata được propagate có kiểm soát | Không |
| `X-Forwarded-User` | Identity metadata do proxy khai báo | Chỉ tin nếu proxy đã xác thực và upstream giới hạn nguồn |
| `X-Forwarded-For` | Chuỗi địa chỉ IP qua proxy | Không; chỉ là network metadata |
| `X-Request-ID` | Correlation ID của request | Không |

`traceparent` có thể bị client tạo tùy ý. Không dùng Trace ID, sampling flag, baggage hay service name để quyết định quyền. Nếu cần gắn principal vào trace để phục vụ audit, chỉ ghi một identifier đã được phép và đã được giảm thiểu dữ liệu; không ghi token hoặc claims nhạy cảm đầy đủ.

## Header forwarding và các lỗi proxy thường gặp

### Header bị ghi đè hoặc lặp

HTTP header names không phân biệt hoa/thường. Các proxy có thể hợp nhất header trùng tên hoặc chọn một giá trị theo implementation. Với `Authorization`, nhiều giá trị cùng lúc cần bị từ chối thay vì đoán giá trị nào đúng. Với identity header, gateway nên xóa tất cả giá trị đầu vào và set đúng một giá trị chuẩn.

### HTTP và gRPC metadata

OTLP/gRPC chạy trên HTTP/2. Metadata như `authorization` được truyền trong header block của HTTP/2; tên metadata thường được chuẩn hóa chữ thường. Proxy cần hỗ trợ gRPC pass-through hoặc terminate/re-originate gRPC đúng cách. Cấu hình proxy chỉ hỗ trợ HTTP/1.1 có thể làm hỏng OTLP/gRPC hoặc làm mất metadata.

### Không nhầm hop-by-hop headers

Các header hop-by-hop như `Connection`, `Keep-Alive`, `Transfer-Encoding`, `Upgrade` và `Proxy-Authorization` được xử lý theo từng kết nối và không nên được chuyển tiếp như end-to-end metadata. `Authorization` không phải hop-by-hop header mặc định; quyết định forward hay strip phải dựa trên policy credential, không dựa vào danh sách hop-by-hop.

### Header forwarding không thay thế CORS hoặc auth

CORS kiểm soát việc trình duyệt có được phép đọc response cross-origin hay không; nó không xác thực client và không bảo vệ Query API khỏi curl hoặc service khác. Authentication/authorization phải được thực thi ở gateway hoặc service, độc lập với CORS.

## Quản lý vòng đời token và bí mật

Bearer token cần được quản lý như secret:

- Ưu tiên token ngắn hạn, audience hẹp và scope tối thiểu.
- Tự động refresh/rotate trước khi token hết hạn.
- Dùng secret manager hoặc Kubernetes Secret với RBAC và encryption at rest phù hợp.
- Không đưa token vào Git, image layer, command line, ConfigMap hoặc trace attributes.
- Không in request headers trong access log/debug log.
- Redact `Authorization`, `Cookie`, `Set-Cookie` và các header credential khác trong proxy/collector logs.
- Có quy trình revoke khi lộ token và kiểm tra cache/JWKS rotation.
- Dùng service account/workload identity thay vì chia sẻ một token tĩnh cho nhiều ứng dụng.

Nếu phải forward token, chỉ giữ token trong memory trong thời gian cần thiết và không sao chép sang baggage/span. Khi token exchange, token mới phải có audience dành cho downstream và quyền hẹp hơn hoặc bằng policy cần thiết.

## Ví dụ thiết kế: tách quyền ingest và query

```mermaid
flowchart TB
    subgraph WritePath[Đường ingest]
      A[Workload] --> B[OTLP Ingress]
      B --> C[Validate aud=jaeger-ingest, scope=traces:write]
      C --> D[Jaeger Collector]
    end
    subgraph ReadPath[Đường query]
      E[Operator] --> F[SSO / Query Gateway]
      F --> G[Authorize traces:read + tenant scope]
      G --> H[Jaeger Query]
    end
    D --> I[(Trace storage)]
    H --> I
```

Đường ingest chỉ cho workload có quyền ghi trace. Đường query chỉ cho người vận hành hoặc service account có quyền đọc. Nếu mọi người dùng cùng một Jaeger Query backend, gateway phải enforce tenant scope trước khi request tới Query hoặc storage phải tự enforce isolation.

Gateway không nên chuyển user bearer token từ đường Query sang Collector hoặc ngược lại. Hai audience/scope riêng giúp giảm tác động nếu credential bị lộ.

## Kiểm thử giới hạn tin cậy

Thực hiện các kiểm thử trong staging:

1. Gửi request không có token tới OTLP ingress; xác nhận bị từ chối.
2. Gửi token hết hạn hoặc sai issuer; xác nhận gateway từ chối.
3. Gửi token có audience Query tới OTLP endpoint; xác nhận sai audience bị từ chối.
4. Gửi token chỉ có `traces:read` tới ingest; xác nhận không được ghi.
5. Gửi header giả `X-Forwarded-User: admin` từ client; xác nhận gateway strip và thay bằng principal đã xác thực.
6. Gọi trực tiếp Jaeger Service từ network không được phép; xác nhận kết nối bị chặn.
7. Gọi Query API không có session/token; xác nhận cả UI và `/api/*` đều được bảo vệ.
8. Thử truy vấn Trace ID của tenant khác; xác nhận authorization/filter từ chối.
9. Kiểm tra access logs, Collector logs và trace data không chứa bearer token.
10. Rotate/revoke token và xác nhận credential cũ không còn được chấp nhận.

Kiểm thử cả HTTP OTLP và gRPC OTLP nếu cả hai protocol được mở. Với gRPC, xác nhận proxy giữ metadata và status code đúng. Kiểm thử qua đường public ingress và private service path để phát hiện bypass.

## Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| OTLP trả 401 | Token thiếu, hết hạn, sai chữ ký hoặc issuer | Kiểm tra auth gateway logs và issuer/JWKS |
| OTLP trả 403 | Token hợp lệ nhưng thiếu scope/audience/tenant permission | Kiểm tra authorization decision và claims đã validate |
| Gateway nhận token nhưng Jaeger không thấy auth context | Gateway đã strip token nhưng chưa set identity metadata hoặc middleware không nhận | Kiểm tra upstream headers và trusted proxy config |
| Header `X-Forwarded-User` bị giả mạo | Gateway giữ header client gửi thay vì strip/set | Gửi spoof test và kiểm tra upstream request |
| Query UI hoạt động nhưng `/api/traces` public | Chỉ bảo vệ route UI, bỏ sót API path | Kiểm tra toàn bộ route matcher và gọi API trực tiếp |
| Người dùng xem được trace tenant khác | Tenant header không được enforce ở query/storage | Kiểm tra policy cho Search, Trace ID lookup và dependencies |
| OTLP/gRPC lỗi nhưng OTLP/HTTP hoạt động | Proxy không forward HTTP/2 hoặc metadata đúng cách | Kiểm tra gRPC mode, ALPN, TLS và authorization metadata |
| Token xuất hiện trong log | Header logging chưa redact hoặc debug middleware dump request | Tắt header dump, cấu hình redaction và xử lý log đã lưu |
| Trace chứa token/baggage nhạy cảm | Instrumentation copy Authorization vào span/baggage | Sửa instrumentation/collector transform và áp dụng redaction |
| Token hợp lệ nhưng bị từ chối sau rotation | JWKS cache hoặc clock skew | Kiểm tra key rotation, cache TTL và đồng bộ thời gian |
| Header bị nhân đôi | Nhiều proxy append cùng identity header | Chuẩn hóa tại một trust boundary và reject duplicate values |
| Direct Jaeger endpoint bypass gateway | Service/NodePort/LoadBalancer public hoặc NetworkPolicy thiếu | Kiểm tra Service type, ingress, firewall và network policy |

Quy trình khoanh vùng:

1. Xác định request đi qua proxy/gateway nào và endpoint cuối là OTLP hay Query.
2. Kiểm tra TLS, token issuer, audience, expiry và scope tại thành phần xác thực.
3. Xem header sau khi gateway đã strip/set, không chỉ header client gửi.
4. Kiểm tra gRPC metadata nếu request dùng OTLP/gRPC.
5. Xác nhận Jaeger endpoint không thể bị gọi vòng ngoài gateway.
6. Kiểm tra authorization theo tenant ở mọi API path.
7. Tìm token trong log/trace bằng quy trình bảo mật; redact hoặc xử lý dữ liệu đã lộ theo policy.

## Checklist triển khai

- [ ] Đã xác định thành phần xác thực bearer token và thành phần thực thi authorization.
- [ ] Token được validate chữ ký/issuer, audience, expiry, scope và tenant claim.
- [ ] Ingest và Query dùng audience/scope riêng.
- [ ] Gateway chỉ forward token khi downstream thật sự cần và token đúng audience.
- [ ] Nếu gateway tiêu thụ token, `Authorization` gốc được strip trước khi gọi Jaeger.
- [ ] Identity headers đầu vào được strip rồi set lại từ principal đã xác thực.
- [ ] Jaeger chỉ nhận identity headers từ proxy/workload đáng tin qua network path được bảo vệ.
- [ ] Không có đường gọi trực tiếp Jaeger bypass gateway.
- [ ] OTLP HTTP/gRPC được bảo vệ bằng TLS; dùng mTLS khi threat model yêu cầu.
- [ ] Query UI và mọi `/api/*` route đều được xác thực/ủy quyền.
- [ ] Tenant scope được enforce ở gateway hoặc storage, không chỉ truyền qua header.
- [ ] `traceparent`, `tracestate` và `baggage` không được dùng làm identity/auth.
- [ ] Không ghi bearer token, cookie hoặc credential vào span, baggage hay logs.
- [ ] Token được lưu trong secret manager/Secret, có rotation và revoke.
- [ ] Có test spoof header, wrong audience, expired token và direct endpoint bypass.
- [ ] Có audit log principal/action/scope nhưng không chứa credential.

## Nguyên tắc ghi nhớ

Bearer token là credential; principal là danh tính sau xác thực; identity header chỉ là metadata và chỉ đáng tin khi được một proxy đã xác thực tạo ra. Tại trust boundary, strip header danh tính do client gửi, validate token rồi set lại header canonical. Chỉ forward token tới đúng audience khi downstream thực sự cần. Bảo vệ OTLP ingest và Query API bằng quyền riêng; không coi `traceparent`, baggage hoặc `X-Forwarded-User` là bằng chứng xác thực. Jaeger cần được đặt sau gateway/private network nếu auth được thực thi bên ngoài, và mọi API path phải chịu cùng chính sách truy cập.

## Tài liệu tham khảo

- [Jaeger v2 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — mô hình triển khai và vị trí đặt gateway/auth trong kiến trúc.
- [OpenTelemetry Collector Authentication](https://opentelemetry.io/docs/collector/configuration/#authentication) — auth extensions và cách gắn authenticator vào receiver/exporter.
- [OpenTelemetry Collector Bearer Token Authenticator](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/bearertokenauthextension) — bearer token authentication extension và cấu hình.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent` và `tracestate` không phải danh tính xác thực.
- [W3C Baggage](https://www.w3.org/TR/baggage/) — truyền metadata context và các cân nhắc về dữ liệu nhạy cảm.
- [RFC 6750: OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — bearer token, TLS và nguy cơ lộ credential.
- [RFC 8725: JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725) — xác minh JWT, issuer/audience và các rủi ro validation.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — header fields, forwarding và HTTP semantics.
