# Xác thực cho giao diện, API HTTP và API gRPC

Jaeger v2 có thể được truy cập qua giao diện web, API HTTP và các API gRPC được triển khai cùng Query Service hoặc các thành phần liên quan. Mỗi đường truy cập có cách mang thông tin xác thực khác nhau, nhưng đều cần trả lời hai câu hỏi: ai đang gọi và caller được phép làm gì. Một cấu hình an toàn phải bảo vệ cả ba bề mặt, đồng thời giữ riêng xác thực truy vấn trace với xác thực tiếp nhận OTLP.

Jaeger v2 sử dụng mô hình component của OpenTelemetry Collector. Tùy distribution, cách đóng gói và cấu hình server, cơ chế xác thực có thể được cung cấp trực tiếp bởi component hỗ trợ authenticator hoặc bởi ingress/API gateway/reverse proxy đặt trước Jaeger. Không giả định mọi Jaeger UI, HTTP endpoint hay gRPC service đều tự bật OIDC, JWT hoặc RBAC. Hãy xác định đúng component đang nhận kết nối và kiểm tra khả năng của phiên bản triển khai.

## 1. Phân biệt xác thực và phân quyền

**Xác thực (authentication)** xác minh danh tính của người dùng hoặc workload. Ví dụ, identity provider xác nhận người dùng đã đăng nhập; API gateway kiểm tra chữ ký và thời hạn của bearer token; gRPC server xác minh client certificate.

**Phân quyền (authorization)** quyết định danh tính đó được phép thực hiện hành động nào. Ví dụ, một người có thể xem trace của môi trường staging nhưng không được xem production; một service account có thể truy vấn trace nhưng không được thay đổi cấu hình.

Hai bước này phải được thiết kế riêng:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Caller là ai? | OIDC subject, JWT claims, client certificate |
| Authorization | Caller được làm gì? | Role, scope, tenant, environment |
| Auditing | Ai đã truy cập tài nguyên nào? | User/service identity, action, time, result |

Một token hợp lệ chỉ chứng minh caller có danh tính được xác minh. Nó không tự động cho phép đọc mọi trace. Nếu hệ thống chỉ kiểm tra token mà không áp dụng policy, người dùng đã đăng nhập vẫn có thể truy cập dữ liệu vượt quyền.

## 2. Xác định các bề mặt cần bảo vệ

Trong một triển khai Jaeger v2, cần lập danh sách endpoint theo chức năng và network boundary:

~~~text
Browser / User
      |
      v
Ingress / Identity-aware proxy
      |
      +------> Jaeger UI
      |
      +------> Query HTTP API
      |
      +------> Query gRPC API

Application / OpenTelemetry SDK
      |
      v
OTLP Gateway / Collector receiver
      |
      v
Jaeger processing and storage
~~~

Các bề mặt thường gặp:

- **UI:** người dùng mở trang Jaeger, xem trace và tìm kiếm dữ liệu.
- **HTTP API:** browser, script, dashboard hoặc ứng dụng gọi endpoint truy vấn qua HTTP/JSON.
- **gRPC API:** service hoặc client chuyên dụng gọi các RPC được triển khai.
- **OTLP ingest:** SDK hoặc collector gửi telemetry đến receiver.
- **Internal management/health endpoints:** endpoint quản trị, metrics hoặc readiness nếu được expose.

Yêu cầu của bài này tập trung vào UI, HTTP API và gRPC API. Tuy vậy, phải ghi nhận OTLP ingest như một boundary riêng: bảo vệ API truy vấn không đồng nghĩa đã bảo vệ receiver nhận span, và ngược lại.

Không mở tất cả listener ra cùng một network hoặc dùng chung một credential cho mọi mục đích. Chỉ expose endpoint cần thiết cho từng caller.

## 3. Chọn nơi thực hiện authentication

Có thể xác thực ở ứng dụng, gateway hoặc cả hai. Với Jaeger v2, lựa chọn phụ thuộc component cụ thể có hỗ trợ server-side authenticator hay không.

| Vị trí | Vai trò | Khi phù hợp |
|---|---|---|
| Identity provider | Đăng nhập và phát token/session | Người dùng UI, OIDC/OAuth2 |
| Ingress/reverse proxy | Chặn request chưa xác thực, xác minh token/cookie | UI và HTTP API |
| API gateway | Authentication, policy, rate limit, audit | Nhiều client HTTP/gRPC |
| Jaeger/Collector component | Xác thực trực tiếp nếu component hỗ trợ | Kết nối nội bộ hoặc deployment cần bảo vệ tại server |
| Service mesh | mTLS và workload identity giữa service | Giao tiếp east-west trong cluster |

Một gateway không nên là lý do để bỏ xác thực ở các listener có thể truy cập trực tiếp. Nếu Query Service có đường mạng bypass gateway, attacker có thể gọi thẳng endpoint. Hãy giới hạn network và xác thực ở đúng boundary.

### Xác minh khả năng của component

Trước khi viết cấu hình, xác định:

1. Jaeger release, image digest và distribution đang chạy.
2. UI, HTTP API và gRPC API được expose bởi component nào.
3. Component có hỗ trợ authentication extension hoặc authenticator hook không.
4. Authenticator đó hỗ trợ protocol nào và gắn vào listener nào.
5. Authorization được thực hiện ở đâu.
6. Có đường truy cập trực tiếp bỏ qua gateway hay không.

OpenTelemetry Collector có hệ sinh thái authentication extensions, nhưng không phải extension nào cũng có trong mọi distribution hoặc áp dụng cho mọi server component. Cấu hình `auth` của một OTLP receiver không tự động bảo vệ Jaeger Query HTTP/gRPC API. Kiểm tra component documentation và schema đúng bản build trước khi triển khai.

## 4. Xác thực cho giao diện web

Jaeger UI chạy trong browser. Một cách triển khai phổ biến là đặt UI phía sau ingress hoặc identity-aware proxy tích hợp với OIDC provider. Người dùng đăng nhập qua provider; proxy xác minh danh tính rồi tạo session hoặc chuyển tiếp identity theo một cơ chế tin cậy.

Luồng khái niệm:

~~~text
Browser
   |
   | HTTPS
   v
Ingress / Auth proxy
   |
   +---- redirect ----> OIDC Identity Provider
   |                         |
   |<---- callback/session --+
   |
   | authenticated request
   v
Jaeger UI / Query Service
~~~

Các lựa chọn triển khai:

- OIDC Authorization Code flow, thường dùng PKCE cho browser-based public client.
- Session cookie do proxy/backend quản lý.
- SSO của tổ chức được tích hợp ở ingress.
- mTLS hoặc VPN bổ sung cho nhóm vận hành, nhưng không thay thế identity và authorization.

Không giả định Jaeger UI tự triển khai trang đăng nhập hoặc quản lý session. Nếu dùng auth proxy, phải cấu hình rõ route UI và các API mà UI gọi; bảo vệ trang HTML mà để API phía sau truy cập công khai vẫn là cấu hình thiếu.

### Cookie và session

Nếu proxy dùng cookie session:

- Bật `Secure` để cookie chỉ đi qua HTTPS.
- Dùng `HttpOnly` để JavaScript không đọc được cookie session.
- Chọn `SameSite` phù hợp với luồng đăng nhập và kiến trúc domain.
- Đặt thời hạn idle/max session và logout.
- Rotate session ID sau đăng nhập hoặc thay đổi quyền.
- Có cơ chế thu hồi session khi user bị khóa hoặc rời tổ chức.

`SameSite` không thay thế CSRF protection. Với thao tác có tác động trạng thái, dùng CSRF token hoặc biện pháp tương đương. UI chỉ đọc trace thường ít thao tác ghi, nhưng vẫn phải bảo vệ session và tránh endpoint quản trị không được phân quyền.

### Header được proxy chuyển tiếp

Một số proxy chuyển user identity đến upstream bằng header như `X-Forwarded-User` hoặc header nội bộ do tổ chức quy định. Chỉ tin các header này khi:

- Upstream không thể bị truy cập trực tiếp từ caller bên ngoài.
- Proxy xóa header do client tự gửi trước khi ghi giá trị đã xác minh.
- Kết nối proxy → upstream được bảo vệ.
- Upstream chỉ tin proxy đã được xác định.
- Header identity có format và mapping ổn định.

Nếu attacker có thể tự đặt `X-Forwarded-User`, họ có thể giả mạo danh tính. Không dùng forwarded identity header như bằng chứng xác thực nếu chưa khóa network và header trust boundary.

### CORS và same-origin

CORS kiểm soát browser có được đọc response từ origin khác hay không. CORS không xác thực người dùng, không phân quyền trace và không chặn client ngoài browser. Ưu tiên same-origin routing cho UI và API nếu có thể; nếu cần CORS, chỉ allow origin cụ thể và method/header cần thiết.

Không dùng wildcard origin cùng credentialed cookies. Không coi việc browser báo CORS error là biện pháp bảo mật thay thế authentication.

## 5. Xác thực cho HTTP API

HTTP API thường được gọi bởi UI, script, dashboard hoặc service khác. Với client-to-service, bearer token là lựa chọn phổ biến khi API gateway hoặc server có thể xác minh token. Header thường có dạng:

~~~http
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

Token cần được xác minh bằng cơ chế tin cậy, không chỉ decode payload. Với JWT, server/gateway cần kiểm tra:

- Chữ ký bằng key đáng tin cậy.
- Issuer (`iss`) đúng identity provider.
- Audience (`aud`) đúng API.
- Thời hạn (`exp`) và thời điểm hiệu lực (`nbf`) nếu có.
- Thuật toán ký được cho phép; không chấp nhận thuật toán do attacker tùy ý chọn.
- Scope/role/tenant claims theo policy.
- Key rotation và JWKS refresh.

Nếu dùng opaque token, gateway có thể introspect với authorization server. Cần cân nhắc cache, timeout và hành vi khi identity provider không truy cập được.

### Không truyền token qua URL

Không đặt access token trong query string hoặc path. URL có thể xuất hiện trong access log, proxy log, browser history, referrer hoặc hệ thống analytics. Dùng `Authorization` header qua TLS.

Không log toàn bộ header request. Khi debug, chỉ ghi loại credential, principal đã chuẩn hóa và kết quả xác minh; redact token, cookie và secret.

### API key và Basic authentication

API key có thể phù hợp cho integration đơn giản nếu gateway hỗ trợ rotation, quota và phân quyền riêng cho từng key. Không dùng một key dùng chung cho mọi người hoặc mọi ứng dụng. API key phải được gửi qua TLS và lưu trong secret store.

Basic authentication chỉ mã hóa username/password theo Base64, không tự mã hóa đường truyền. Chỉ cân nhắc khi được bọc trong TLS, có credential riêng, rotation và rate limit. Với người dùng tổ chức, OIDC/SSO thường dễ quản lý vòng đời danh tính hơn.

## 6. Phân quyền HTTP API

Sau khi xác thực, áp dụng policy dựa trên danh tính và phạm vi dữ liệu. Các quyền có thể được phân chia theo:

- Environment: development, staging, production.
- Tenant, project hoặc namespace.
- Nhóm service.
- Vai trò người dùng: viewer, operator, administrator.
- Loại hành động: query trace, tải/export dữ liệu, xem cấu hình hoặc quản trị.

Ví dụ ma trận quyền:

| Vai trò | Dev | Staging | Production | Quản trị |
|---|---:|---:|---:|---:|
| Developer | Đọc | Đọc theo nhóm | Không mặc định | Không |
| On-call engineer | Đọc | Đọc | Đọc theo incident/role | Hạn chế |
| Platform operator | Đọc | Đọc | Đọc/vận hành theo nhiệm vụ | Có theo quyền |
| Auditor | Theo phạm vi | Theo phạm vi | Đọc có kiểm soát | Không mặc định |

Đây là ví dụ policy, không phải role có sẵn của Jaeger. Jaeger UI/API không tự tạo ma trận quyền này nếu deployment chưa cấu hình lớp authorization.

### Tenant isolation

Nếu nhiều tenant dùng chung Query Service hoặc storage, chỉ kiểm tra token ở gateway là chưa đủ. Mọi truy vấn phải được giới hạn theo tenant ở một lớp có thể thực thi đáng tin cậy:

- Gateway thêm tenant context từ identity đã xác minh.
- Query layer áp dụng filter bắt buộc.
- Storage/backend có isolation tương ứng nếu kiến trúc hỗ trợ.
- Không tin tenant ID do client tự gửi mà không đối chiếu identity.
- Kiểm thử truy vấn chéo tenant bằng principal thuộc tenant khác.

Nếu backend hoặc Query Service không hỗ trợ tenant-aware authorization, không quảng bá shared endpoint như một hệ thống multi-tenant an toàn chỉ dựa trên việc UI ẩn một số lựa chọn. Có thể cần tách deployment, gateway hoặc storage theo tenant.

## 7. Xác thực cho gRPC API

gRPC thường chạy trên HTTP/2 và trao đổi metadata cùng RPC. Client có thể gửi bearer token trong metadata `authorization`, tương tự HTTP header:

~~~text
authorization: Bearer <ACCESS_TOKEN>
~~~

Server hoặc gateway gRPC phải xác minh credential trước khi thực thi RPC. Không giả định mọi gRPC service trong Jaeger v2 dùng chung auth interceptor hoặc tự động kế thừa auth của HTTP endpoint.

Các cơ chế thường dùng:

- TLS để mã hóa kết nối.
- mTLS để xác minh danh tính client bằng certificate.
- Bearer/JWT metadata để xác thực user hoặc workload.
- gRPC interceptor hoặc gateway plugin để kiểm tra token và policy.
- Workload identity từ service mesh hoặc nền tảng cloud.

### Client credentials và metadata

Ví dụ khái niệm:

~~~go
// Minh họa gắn bearer token vào outgoing gRPC metadata.
token := loadAccessTokenFromSecretStore()
md := metadata.Pairs("authorization", "Bearer "+token)
ctx := metadata.NewOutgoingContext(context.Background(), md)

response, err := queryClient.GetTrace(ctx, request)
if err != nil {
    return err
}
_ = response
~~~

Đây là ví dụ client-side metadata, không phải cấu hình server Jaeger. Tên RPC, request type và client stub phải lấy từ protobuf/API contract được phát hành cùng phiên bản triển khai. Không hardcode token vào source code.

### Xác minh ở phía server

Server-side interceptor hoặc gateway cần:

1. Đọc metadata `authorization`.
2. Từ chối nếu thiếu credential khi endpoint yêu cầu auth.
3. Xác minh chữ ký/issuer/audience/expiry hoặc mTLS identity.
4. Ánh xạ principal vào role, scope và tenant.
5. Kiểm tra quyền đối với RPC và dữ liệu được yêu cầu.
6. Ghi audit event mà không ghi token.
7. Trả status gRPC phù hợp khi xác thực hoặc phân quyền thất bại.

Nếu gRPC được proxy qua gateway, kiểm tra gateway có hỗ trợ HTTP/2 end-to-end, metadata forwarding và status/trailer propagation hay không. Một proxy chỉ hỗ trợ HTTP/1.1 cho upstream có thể làm hỏng native gRPC.

## 8. TLS và mTLS

TLS mã hóa dữ liệu trên đường truyền và xác minh server certificate. mTLS bổ sung xác minh certificate của client, giúp server nhận diện workload mà không chỉ dựa vào token.

| Cơ chế | Xác minh | Bảo vệ chính |
|---|---|---|
| TLS | Client xác minh server | Chống nghe lén và giả mạo server |
| mTLS | Hai phía xác minh certificate | Xác thực workload hai chiều |
| Bearer token | Server xác minh token của caller | Identity và claims ở tầng ứng dụng |
| OIDC session | Proxy/backend xác minh session từ IdP | Đăng nhập người dùng và SSO |

TLS/mTLS không tự quyết định user được xem trace nào. Sau khi xác minh certificate, vẫn cần ánh xạ workload identity vào authorization policy.

### Quản lý certificate

- Dùng CA đáng tin cậy và quy trình cấp certificate có kiểm soát.
- Kiểm tra SAN/hostname và chain validation.
- Đặt thời hạn certificate phù hợp, tự động gia hạn nếu có thể.
- Rotate certificate trước ngày hết hạn.
- Thu hồi certificate khi workload bị xâm nhập hoặc ngừng hoạt động.
- Không tắt certificate verification để xử lý lỗi kết nối.
- Không chia sẻ private key giữa các workload nếu có thể cấp identity riêng.

Nếu ingress kết thúc TLS, chặng ingress → Query Service vẫn cần được bảo vệ bằng network policy, mTLS hoặc một cơ chế transport tin cậy. TLS ở edge không tự mã hóa mọi chặng nội bộ.

## 9. Gắn authentication với Jaeger v2 và OpenTelemetry Collector

Jaeger v2 dùng component configuration của OpenTelemetry Collector. Một số receiver hỗ trợ trường `auth` để chọn authenticator extension; nhưng cấu hình đó áp dụng cho receiver cụ thể. Ví dụ, bảo vệ OTLP gRPC receiver không tự động bảo vệ Jaeger Query HTTP hoặc gRPC server.

Ví dụ khái niệm cho một receiver hỗ trợ authenticator:

~~~yaml
extensions:
  oidc/ingest:
    issuer_url: https://identity.example.internal/
    audience: otel-ingest

receivers:
  otlp:
    protocols:
      grpc:
        auth:
          authenticator: oidc/ingest

service:
  extensions: [oidc/ingest]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Đây là ví dụ minh họa mô hình authenticator extension ở receiver, không phải cấu hình dùng chung cho Query Service. Cần xác minh tên extension, field, package, khả năng OIDC và schema của distribution đang dùng. Không sao chép cấu hình này vào query listener nếu component không hỗ trợ hook tương ứng.

Đối với UI và Query API, nếu Query Service không có authentication mechanism phù hợp, đặt ingress/API gateway có identity validation trước listener và khóa đường truy cập trực tiếp. Nếu component có server authenticator, vẫn cần kiểm tra authorization và behavior khi auth service unavailable.

## 10. Không nhầm xác thực ingest với xác thực query

Đây là lỗi thiết kế thường gặp:

| Luồng | Caller | Quyền cần có |
|---|---|---|
| OTLP ingest | SDK, application, upstream collector | Gửi telemetry vào đúng receiver/tenant |
| UI | Người dùng | Đăng nhập và xem trace theo phạm vi |
| HTTP query | Dashboard, script, application | Truy vấn trace theo quyền |
| gRPC query | Service/client gRPC | Gọi RPC và đọc dữ liệu theo quyền |
| Storage access | Jaeger component | Đọc/ghi backend theo service identity |

Một API key dùng để gửi OTLP không nên tự động cho phép đọc trace qua Query API. Một user session của UI không nên được tái sử dụng làm credential của collector. Dùng audience, scope và service identity riêng cho từng luồng.

## 11. Bảo vệ HTTP và gRPC bằng gateway

Gateway là lựa chọn thực tế khi Query Service không cung cấp authentication trực tiếp phù hợp hoặc cần policy thống nhất cho nhiều API. Gateway có thể xác minh OIDC/JWT, giới hạn rate, ghi audit và chuyển tiếp request đến Query Service.

Với HTTP:

- Chỉ route các path cần thiết.
- Bắt buộc HTTPS.
- Xác minh token và audience.
- Loại bỏ header identity do client tự gửi.
- Chuyển identity đã xác minh bằng kênh tin cậy.
- Giới hạn request size, timeout và rate.

Với gRPC:

- Bật HTTP/2 và hỗ trợ gRPC native.
- Xác minh metadata hoặc client certificate.
- Giữ nguyên gRPC status/trailers.
- Không biến lỗi auth thành HTTP 200 hoặc response rỗng.
- Áp dụng policy theo service/method nếu gateway hỗ trợ.

Gateway cần có health monitoring và HA phù hợp. Nếu gateway là điểm duy nhất thực thi auth mà có thể bị bypass, toàn bộ mô hình bảo mật mất hiệu lực.

## 12. Kubernetes: network và workload identity

Trong Kubernetes, tách các service theo vai trò và chỉ cho phép network path cần thiết:

~~~text
Namespace observability

Browser/User
    |
    v
Ingress / Auth proxy
    |
    +------> Jaeger UI / Query

Dashboard / Internal client
    |
    v
API Gateway / gRPC Gateway
    |
    v
Jaeger Query Service

Application Pods
    |
    v
OTLP Gateway / Collector
    |
    v
Jaeger processing / storage
~~~

Các biện pháp:

- Không expose Query Service ra public network nếu gateway là lớp bảo vệ.
- Dùng Service nội bộ và NetworkPolicy để chỉ gateway được kết nối query listener.
- Dùng Kubernetes ServiceAccount riêng cho workload.
- Dùng workload identity hoặc mTLS cho giao tiếp service-to-service khi nền tảng hỗ trợ.
- Lưu token/private key trong Secret hoặc secret manager, không đưa vào ConfigMap.
- Giới hạn quyền đọc Secret theo namespace và ServiceAccount.
- Tắt automount service account token nếu workload không cần.
- Dùng read-only filesystem và quyền file tối thiểu cho certificate.
- Tách namespace/environment khi cần failure và trust boundary riêng.

NetworkPolicy là lớp giảm bề mặt truy cập, không thay thế authentication. Pod có thể bị xâm nhập hoặc network rule có thể thay đổi; service vẫn nên xác minh identity khi yêu cầu bảo mật cao.

### Readiness và health endpoint

Nếu expose health endpoint không cần authentication cho probe nội bộ, giới hạn nó bằng network policy hoặc bind vào interface phù hợp. Không để health endpoint tiết lộ config, version chi tiết, environment variables hoặc trạng thái nhạy cảm ra public network.

## 13. Quản lý credential và vòng đời danh tính

Credential phải có owner, scope, thời hạn và quy trình thu hồi:

- Tạo user/service identity riêng cho từng ứng dụng.
- Không chia sẻ tài khoản quản trị giữa nhóm.
- Ưu tiên token ngắn hạn hoặc workload identity.
- Chỉ cấp scope cần thiết.
- Đặt expiry và rotation schedule.
- Thu hồi credential khi user/workload rời hệ thống.
- Theo dõi token/certificate sắp hết hạn.
- Có runbook khi identity provider hoặc JWKS endpoint không khả dụng.

### Rotation không gián đoạn

Một quy trình rotation token/certificate có thể thực hiện:

1. Tạo credential mới với cùng hoặc quyền hẹp hơn.
2. Cập nhật secret store.
3. Triển khai client dùng credential mới.
4. Xác nhận request thành công bằng identity mới.
5. Theo dõi lỗi auth và traffic.
6. Thu hồi credential cũ sau khoảng overlap được kiểm soát.

Không thu hồi credential cũ trước khi xác nhận client đã chuyển, trừ trường hợp credential bị lộ cần chặn khẩn cấp. Tránh để hai credential có quyền quá rộng cùng tồn tại lâu.

## 14. Audit và log xác thực

Audit log giúp trả lời ai đã truy vấn trace, lúc nào, qua API nào và kết quả ra sao. Một event hữu ích có thể chứa:

- Principal/user hoặc workload ID đã chuẩn hóa.
- Client/application ID.
- Endpoint hoặc gRPC service/method.
- Tenant/environment scope.
- Timestamp và request/correlation ID.
- Kết quả authentication và authorization.
- HTTP/gRPC status.
- Số lượng kết quả hoặc trace ID nếu chính sách cho phép.

Không ghi access token, refresh token, session cookie, password, private key hoặc toàn bộ trace payload vào audit log. Trace ID cũng có thể là metadata nhạy cảm; áp dụng chính sách retention và quyền đọc log phù hợp.

Phân biệt auth failure với authorization denial. Nhiều lỗi 401 có thể là token hết hạn hoặc client clock sai; nhiều lỗi 403 có thể là role mapping sai hoặc client đang truy cập nhầm tenant.

## 15. Xử lý khi identity provider hoặc gateway gặp sự cố

Không có một fallback phù hợp cho mọi deployment. Nếu identity provider không truy cập được, lựa chọn phổ biến là fail closed cho truy cập mới; session đã xác minh có thể tiếp tục trong thời hạn còn hiệu lực nếu policy cho phép.

Các điểm cần quyết định:

- JWT có thể được xác minh offline bằng public key đã cache trong bao lâu?
- JWKS refresh lỗi thì dùng key cache đến thời điểm nào?
- Opaque token introspection lỗi thì request bị từ chối hay dùng cache?
- Session hiện tại còn hiệu lực bao lâu?
- Có break-glass account không và ai phê duyệt?
- Gateway có HA và circuit breaker không?
- Có cảnh báo khi auth dependency không khả dụng không?

Không tự động bypass authentication khi IdP hoặc gateway lỗi. Break-glass phải có thời hạn, người chịu trách nhiệm, audit và quy trình thu hồi sau sự cố.

## 16. Troubleshooting HTTP authentication

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| 401 ngay sau đăng nhập | Token hết hạn, issuer/audience sai hoặc cookie không được gửi | Kiểm tra claims đã redact và cookie attributes |
| 403 với một số trace | Role/scope/tenant policy không cho phép | Kiểm tra principal mapping và policy decision |
| UI mở được nhưng API trả 401 | UI route được proxy bảo vệ, API route bị bỏ sót hoặc token không được chuyển | Kiểm tra network request của browser và gateway route |
| 404 từ gateway | Path rewrite hoặc API route không được publish | So sánh public path với upstream path |
| CORS error | Origin/header/method không nằm trong allowlist | Kiểm tra preflight và CORS policy |
| JWT hợp lệ nhưng bị từ chối | JWKS cache, clock skew, algorithm hoặc claim mapping | Kiểm tra issuer, aud, exp, nbf và key ID |
| Basic/API key thất bại | Secret sai, rotation chưa đồng bộ hoặc header bị strip | Kiểm tra secret version và proxy header rules |

Không ghi token thật vào ticket hoặc log để debug. Dùng token test có thời hạn ngắn và claims đã redact.

## 17. Troubleshooting gRPC authentication

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `UNAUTHENTICATED` | Metadata thiếu/sai hoặc token hết hạn | Kiểm tra client interceptor và token claims |
| `PERMISSION_DENIED` | Principal hợp lệ nhưng không đủ quyền | Kiểm tra role/scope/tenant |
| TLS handshake failure | CA, SAN, expiry hoặc trust chain sai | Kiểm tra certificate chain và hostname |
| gRPC qua gateway lỗi protocol | HTTP/2 hoặc trailer không được proxy đúng | Xác minh upstream protocol và gRPC support |
| HTTP hoạt động nhưng gRPC không | Chỉ route HTTP đã được bảo vệ/cấu hình | Kiểm tra listener và gateway gRPC riêng |
| Metadata bị mất | Proxy/interceptor không forward metadata | Kiểm tra header allowlist và interceptor chain |
| Token refresh gây lỗi ngắt quãng | Cache hoặc concurrency trong client interceptor | Kiểm tra refresh synchronization và expiry |

Ghi nhận gRPC status code và method, nhưng không ghi metadata nhạy cảm. Khi dùng mTLS, xác minh client certificate được gửi đến đúng listener và server trust đúng CA.

## 18. Kiểm thử authentication và authorization

Trước production, kiểm thử cả trường hợp hợp lệ lẫn bị từ chối:

1. Người dùng hợp lệ đăng nhập UI và xem trace được phép.
2. Người dùng chưa đăng nhập bị chặn ở UI và mọi API được UI gọi.
3. Token hết hạn bị từ chối.
4. Token sai issuer hoặc audience bị từ chối.
5. Token hợp lệ nhưng thiếu scope bị từ chối.
6. User tenant A không thể truy vấn trace tenant B.
7. HTTP client có credential hợp lệ gọi đúng operation.
8. HTTP client thiếu/sai credential nhận lỗi theo contract.
9. gRPC client có metadata hợp lệ gọi được RPC được cấp.
10. gRPC client thiếu token hoặc certificate không hợp lệ bị từ chối.
11. Caller không có quyền nhận `PERMISSION_DENIED` hoặc HTTP 403 theo gateway contract.
12. Đường truy cập trực tiếp đến Query Service không bypass gateway.
13. Credential rotation không làm gián đoạn client đã cập nhật.
14. Audit log không chứa token/cookie/secret.

Test nên dùng trace fixture tổng hợp và identity test riêng. Không thử truy cập dữ liệu production vượt quyền bằng tài khoản người dùng thật.

## 19. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Chỉ bảo vệ trang UI | API vẫn có thể bị gọi trực tiếp | Bảo vệ mọi route UI sử dụng |
| Coi CORS là authentication | Client ngoài browser vẫn gọi được API | Xác thực ở gateway/server |
| Dùng một token cho ingest và query | Credential gửi telemetry có thể đọc trace | Audience/scope/service identity riêng |
| Decode JWT nhưng không verify signature | Chấp nhận token giả | Verify key, issuer, audience và thời hạn |
| Tin forwarded user header từ mọi nguồn | Caller có thể giả mạo identity | Chỉ tin proxy và strip header đầu vào |
| Expose Query Service ngoài gateway | Bypass lớp authentication | NetworkPolicy và bind/listener riêng |
| Chỉ dùng mTLS mà không authorization | Workload xác thực được nhưng có thể đọc quá quyền | Map identity vào policy |
| Chia sẻ API key giữa nhiều client | Khó audit và thu hồi riêng | Key/service identity riêng |
| Log toàn bộ request headers | Rò token và session | Redact credential |
| Bỏ qua gRPC vì HTTP đã được bảo vệ | RPC endpoint vẫn mở | Kiểm kê và kiểm thử từng protocol |
| Bypass auth khi IdP lỗi | Mất trust boundary trong outage | Fail closed và break-glass có kiểm soát |

## 20. Checklist triển khai

Trước khi đưa Jaeger v2 vào production, xác nhận:

- Đã liệt kê UI, HTTP API, gRPC API, OTLP ingest và management endpoints.
- Đã ghi rõ component nào nhận từng protocol.
- Đã phân biệt authentication với authorization.
- UI có SSO/session flow và logout phù hợp.
- HTTP API xác minh token/credential tại gateway hoặc server.
- gRPC API xác minh metadata hoặc client certificate.
- TLS được bật cho mọi kết nối qua network không tin cậy.
- mTLS/workload identity được dùng ở các chặng nội bộ cần xác thực hai chiều.
- Token có issuer, audience, expiry, scope và key rotation rõ ràng.
- Authorization policy có role/tenant/environment boundary.
- Không tin tenant hoặc forwarded identity do client tự cung cấp.
- Query listener không thể bypass gateway nếu gateway là auth boundary.
- OTLP ingest credential tách khỏi query credential.
- Kubernetes ServiceAccount, Secret và NetworkPolicy có quyền tối thiểu.
- Audit log ghi principal/action/result nhưng không chứa secret.
- Có test 401/403/UNAUTHENTICATED/PERMISSION_DENIED.
- Credential rotation, IdP outage và break-glass đã có runbook.
- Jaeger distribution/component versions đã được kiểm tra về khả năng auth thực tế.

## 21. Nguyên tắc cần nhớ

- UI, HTTP API và gRPC API là các bề mặt riêng; phải xác thực từng đường truy cập.
- Xác thực cho biết caller là ai; phân quyền quyết định caller được xem hoặc làm gì.
- Không giả định mọi Jaeger v2 Query Service hoặc UI tự cung cấp OIDC/JWT/RBAC.
- Authenticator extension của OTLP receiver chỉ bảo vệ receiver đó, không tự bảo vệ query endpoints.
- UI có thể được bảo vệ bằng OIDC-aware ingress/proxy; cần bảo vệ cả API mà UI gọi.
- HTTP API thường mang bearer token trong `Authorization` header qua TLS.
- JWT phải được xác minh chữ ký, issuer, audience, expiry và claims; decode payload không đủ.
- gRPC có thể dùng bearer token trong metadata hoặc mTLS; gateway phải hỗ trợ HTTP/2 và gRPC trailers.
- TLS/mTLS bảo vệ transport và identity, nhưng không thay thế authorization.
- Tách credential ingest, query và storage; cấp quyền tối thiểu cho từng workload.
- Khóa đường truy cập trực tiếp nếu gateway là nơi thực thi auth.
- Quản lý session, token, certificate, rotation, audit và outage như một phần của vận hành.

Một triển khai Jaeger v2 an toàn phải bảo vệ đồng thời giao diện web, API HTTP và API gRPC. Hãy xác định listener và component thực tế, chọn nơi xác thực phù hợp với khả năng của distribution, rồi áp dụng authorization theo user, workload, tenant và environment. Khi từng protocol được kiểm thử độc lập, credential được tách theo mục đích và đường truy cập bypass bị khóa, nhóm vận hành có thể cho phép truy vấn trace mà vẫn kiểm soát được ai xem dữ liệu nào.
