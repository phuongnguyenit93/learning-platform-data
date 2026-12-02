# API gateway

API gateway là điểm tiếp nhận, kiểm soát và định tuyến request API giữa client với các dịch vụ phía sau. Trong môi trường cloud, gateway thường nằm ở ranh giới Internet, mạng riêng, VPC/VNet, service mesh hoặc giữa các miền ứng dụng. Nó có thể thực hiện TLS termination, xác thực, kiểm tra token, giới hạn lưu lượng, chuyển đổi request/response, định tuyến theo route và ghi nhận telemetry.

Gateway là một thành phần quan trọng của cloud attack surface vì nó tập trung nhiều đường vào hệ thống. Một cấu hình route sai có thể công khai backend vốn chỉ dành cho mạng nội bộ; một chính sách xác thực thiếu audience hoặc scope có thể cho phép token dùng sai API; một request transformation không an toàn có thể làm thay đổi ý nghĩa dữ liệu; và một control plane bị chiếm quyền có thể thay đổi hàng loạt route, policy hoặc upstream.

Không nên xem gateway là lớp bảo vệ duy nhất. Gateway giúp áp dụng chính sách nhất quán ở biên, nhưng backend vẫn cần xác thực và phân quyền phù hợp, kiểm tra dữ liệu, giới hạn tài nguyên và bảo vệ dữ liệu. Request có thể đi qua nhiều gateway, proxy, CDN, WAF và service mesh; mỗi lớp cần có hợp đồng rõ ràng về danh tính, header, TLS, timeout và cách diễn giải request.

Bài học này hướng dẫn cách kiểm kê API gateway trong cloud, phân biệt data plane với control plane, bảo vệ route và upstream, thiết kế xác thực và phân quyền, xử lý JWT/OAuth/mTLS, kiểm soát request normalization và protocol translation, giảm SSRF cùng request smuggling, cấu hình rate limit/WAF/CORS/cache, bảo vệ API nội bộ và multi-tenant, giám sát thay đổi, đồng thời kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của API gateway trong cloud architecture và attack surface.
- Phân biệt data plane, control plane, management endpoint và developer portal.
- Kiểm kê listener, hostname, route, method, upstream, integration và API version.
- Thiết kế route exposure và network path theo nguyên tắc least privilege.
- Xác thực token đúng issuer, audience, signature, thời hạn và key rotation.
- Phân quyền theo scope, role, tenant và resource ở gateway lẫn backend.
- Phân biệt API key với cơ chế xác thực danh tính.
- Cấu hình TLS, mTLS, CORS, WAF, rate limit và quota phù hợp.
- Nhận diện rủi ro request smuggling, path normalization, header spoofing và SSRF.
- Kiểm soát cache, request/response transformation, payload size và timeout.
- Bảo vệ control plane, route deployment, secret và IaC pipeline.
- Kiểm thử gateway và backend integration trong phạm vi được duyệt.

## 1. API gateway trong kiến trúc cloud

API gateway thường cung cấp một điểm truy cập ổn định cho nhiều backend. Client gọi hostname công khai hoặc nội bộ; gateway áp dụng policy rồi chuyển request tới service, function, container, serverless integration hoặc hệ thống bên thứ ba.

Các chức năng thường gặp:

- TLS termination và quản lý chứng thư.
- Route theo hostname, path, method, header hoặc version.
- Xác thực bằng JWT, OAuth/OIDC, API key, mTLS hoặc cơ chế tích hợp identity.
- Kiểm tra quyền ở mức coarse-grained như scope hoặc product subscription.
- Rate limiting, quota, throttling và chống lạm dụng.
- Request/response transformation và protocol translation.
- WAF integration, bot control và DDoS protection.
- Cache, compression và response shaping.
- Logging, metrics, tracing và developer portal.
- Kết nối tới backend qua private network, VPC link, service endpoint hoặc service mesh.

Gateway có thể là dịch vụ cloud được quản lý, reverse proxy tự vận hành, ingress controller hoặc gateway triển khai trong Kubernetes. Dù mô hình nào, cần quản lý cả cấu hình data plane lẫn quyền thay đổi cấu hình ở control plane.

### 1.1. Luồng request tham chiếu

~~~mermaid
flowchart LR
    C[Client / partner] --> DNS[DNS and edge]
    DNS --> W[WAF / DDoS controls]
    W --> G[API gateway data plane]
    G --> A[Authentication and policy]
    A --> R[Route and transform]
    R --> U[Private upstream]
    U --> S[Application service]
    S --> D[(Data and downstream services)]
    CP[Control plane / IaC] --> G
    O[Logs, metrics, traces] <-->|Telemetry| G
    O <-->|Service telemetry| S
~~~

Gateway có thể là reverse proxy hoặc proxy layer được quản lý, nhưng vẫn phải xác định request nào được chấp nhận, danh tính nào được tin, route nào được expose và backend nào có thể được gọi.

### 1.2. Data plane và control plane

| Plane | Thành phần | Rủi ro chính |
|---|---|---|
| Data plane | Listener, route, policy runtime, proxy, upstream connection | Request trái phép, route bypass, resource exhaustion |
| Control plane | API quản trị, console, configuration service, deployment pipeline | Thay đổi route, policy, certificate hoặc secret trái phép |
| Developer portal | API catalog, docs, subscription, key issuance | Lộ API nội bộ, cấp key sai, tài liệu nhạy cảm |
| Observability plane | Logs, metrics, traces, analytics | Lộ token, PII, payload và topology |
| Integration plane | VPC link, private endpoint, service mesh, function integration | Trust boundary sai, quyền workload quá rộng |

Một data plane an toàn vẫn có thể bị vô hiệu hóa nếu attacker chiếm được quyền quản trị control plane. Ngược lại, control plane được bảo vệ tốt nhưng listener công khai route debug hoặc backend bypass vẫn tạo rủi ro.

## 2. Lập inventory cho API gateway

Inventory cần phản ánh cả endpoint mà client gọi và cấu hình phía sau gateway. Chỉ ghi hostname hoặc tên gateway là chưa đủ.

Với mỗi gateway hoặc API product, ghi nhận:

- Asset ID, environment, owner và business criticality.
- Provider, region, account/project/subscription và network zone.
- Public/private listener, hostname, port và protocol.
- API product, stage, version và deployment identifier.
- Route path, HTTP method, hostname matching và route priority.
- Upstream service, function, URL, private link hoặc integration target.
- Authentication mechanism, issuer, audience, scope và key reference.
- Authorization policy, tenant boundary và resource ownership model.
- WAF, rate limit, quota, cache, CORS và transformation policy.
- TLS certificate, cipher policy và mTLS trust configuration.
- Control plane roles, service identities và deployment pipeline.
- Log destination, retention, masking, metrics và alert.
- Last review, exposure change và evidence of testing.

Không đưa secret, private key, bearer token hoặc API key thật vào inventory. Dùng secret reference, key ID và metadata đủ để truy vết.

### 2.1. API discovery và shadow API

API có thể tồn tại ngoài catalog chính thức do deployment cũ, stage thử nghiệm, hostname phụ, route debug, version cũ hoặc gateway khác. Một inventory cần đối chiếu nhiều nguồn:

- Gateway route configuration và deployed stages.
- DNS records và certificate inventory.
- Cloud resource inventory và load balancer listener.
- API specification, OpenAPI document và developer portal.
- WAF logs, access logs và service mesh telemetry.
- Backend route registry và deployment manifest.
- Cloud account/project và network flow records.

Không giả định API không có trong developer portal là không tồn tại. Route không còn được sử dụng cần được xác minh owner và traffic trước khi decommission.

### 2.2. API lifecycle

Mỗi API cần trạng thái rõ ràng: draft, test, active, deprecated, retired. API version cũ có thể vẫn nhận traffic dù client mới đã chuyển phiên bản. Đặt thời hạn sunset, owner và quy trình thu hồi route, DNS, certificate, key, policy và backend permission.

## 3. Phân loại exposure và network path

Gateway có thể công khai Internet, private trong VPC/VNet, chỉ truy cập từ mạng doanh nghiệp hoặc chỉ dùng giữa service. Cấu hình public/private cần phản ánh nhu cầu thực tế.

| Loại exposure | Caller dự kiến | Kiểm soát tham chiếu |
|---|---|---|
| Public API | Browser, mobile app, partner | WAF/DDoS, TLS, auth, rate limit, API authorization |
| Partner API | Đối tác được đăng ký | mTLS/OAuth client identity, quota riêng, contract |
| Internal API | Workload hoặc người dùng trong mạng tổ chức | Private listener, identity-aware access, segmentation |
| Service-to-service | Workload cụ thể | Workload identity, mTLS, least privilege |
| Admin API | Platform/security operator | Management network, strong auth, MFA, privileged role |
| Diagnostic API | Monitoring/SRE | Read-only role, restricted network, minimal output |

Private endpoint không tự xác thực caller. Mạng riêng có thể bị xâm nhập, peering có thể mở rộng phạm vi hoặc một workload nội bộ có thể bị compromise. Dùng identity và authorization cùng network segmentation.

### 3.1. Không expose backend trực tiếp ngoài ý muốn

Nếu client có thể gọi backend origin trực tiếp, policy ở gateway có thể bị bypass. Kiểm tra:

- Backend listener có public IP hoặc public DNS không.
- Security group/firewall chỉ cho gateway hoặc workload được phép truy cập không.
- Service có ingress/NodePort/LoadBalancer ngoài ý muốn không.
- Serverless function có URL invoke công khai không.
- Storage hoặc admin endpoint có đường truy cập độc lập không.
- DNS cũ hoặc hostname origin còn hoạt động không.

Backend nên chỉ chấp nhận kết nối từ gateway hoặc workload được ủy quyền, đồng thời tự xác thực và phân quyền request. Chặn truy cập trực tiếp không thay thế kiểm tra authorization ở backend.

## 4. Route, method và upstream configuration

Route mapping quyết định request đi tới service nào. Lỗi route có thể expose endpoint debug, gửi request tới upstream sai hoặc làm route nhạy cảm kế thừa policy yếu hơn.

### 4.1. Route inventory

Với mỗi route, xác định:

- Hostname và path pattern.
- Method được phép.
- Version và stage.
- Authentication và authorization policy.
- Upstream target và port.
- Request/response transformation.
- Timeout, retry và connection pool.
- Body size, header limit và content type.
- WAF/rate limit/quota.
- Cache policy.
- Owner và deployment source.

### 4.2. Specific route và wildcard route

Wildcard route như catch-all có thể nhận cả path chưa được dự kiến. Nếu route cụ thể không có policy riêng hoặc thứ tự ưu tiên sai, request có thể rơi vào route tổng quát và tới backend không phù hợp.

Nguyên tắc:

- Ưu tiên route cụ thể và rõ ràng.
- Chỉ dùng wildcard khi có yêu cầu được đánh giá.
- Từ chối method không được hỗ trợ.
- Không route path debug/admin qua public listener.
- Rà soát route precedence và fallback.
- Kiểm thử encoded path, trailing slash và path normalization.
- Xóa route cũ cùng integration không còn sử dụng.

### 4.3. Upstream target

Upstream nên lấy từ cấu hình được quản lý, không nhận URL tùy ý từ request. Với dynamic routing, ánh xạ một identifier đã allowlist sang upstream đã đăng ký. Không để header, query parameter hoặc JSON body trực tiếp chọn hostname, port hay scheme.

Điều này giảm SSRF và ngăn gateway trở thành proxy tới metadata endpoint, control plane hoặc mạng nội bộ. Nếu cần multi-region failover, cấu hình tập đích hợp lệ và policy health riêng thay vì cho caller chỉ định target.

## 5. Authentication tại gateway

Gateway có thể xác minh danh tính trước khi chuyển request. Tuy nhiên, xác thực tại gateway chỉ có ý nghĩa khi backend hiểu rõ identity context được chuyển tiếp và không tin header do client tự giả mạo.

Các lựa chọn phổ biến:

- OAuth 2.0 access token.
- OpenID Connect token trong luồng phù hợp.
- JWT validation tại gateway.
- Opaque token introspection.
- Mutual TLS client certificate.
- API key cho nhận diện ứng dụng và quota.
- Cloud workload identity hoặc signed request.
- Session cookie qua BFF/reverse proxy.

Chọn cơ chế dựa trên client type, trust boundary, khả năng quản lý key và yêu cầu revoke. Không dùng một API key tĩnh làm bằng chứng người dùng đã đăng nhập hoặc có quyền trên mọi resource.

### 5.1. JWT validation

Khi gateway xác minh JWT, cần kiểm tra tối thiểu:

- Chữ ký theo thuật toán được allowlist.
- Issuer đúng với identity provider dự kiến.
- Audience khớp API hoặc resource server.
- Expiration và not-before hợp lệ.
- Key ID được ánh xạ tới khóa tin cậy của issuer.
- Claim bắt buộc và token type theo profile đã định nghĩa.
- Scope/role cần thiết cho route.
- Tenant/client binding nếu hệ thống yêu cầu.

Không chỉ decode JWT rồi tin claim. Không cho token tự chọn thuật toán hoặc nguồn JWKS tùy ý. Không chấp nhận token không chữ ký. Kiểm tra algorithm confusion và cách thư viện xử lý key type.

### 5.2. JWKS và key rotation

Gateway có thể tải public key từ JWKS endpoint. Cần:

- Cấu hình issuer/JWKS URL từ nguồn tin cậy.
- Cache key có TTL hợp lý.
- Xử lý unknown kid mà không tạo fetch storm.
- Hỗ trợ rotation và giai đoạn overlap theo policy.
- Không cho request header điều khiển JWKS URL.
- Giám sát key fetch failure và signature validation error.
- Có quy trình thu hồi hoặc thay khóa khi compromise.

Khi identity provider thay key, gateway cần cập nhật đủ nhanh nhưng không phụ thuộc mỗi request vào một lần tải key mới.

### 5.3. Opaque token và introspection

Opaque token không chứa claim có thể xác minh cục bộ. Gateway có thể gọi introspection endpoint để biết token còn active và scope nào được cấp. Cần timeout, cache ngắn, circuit breaker và bảo vệ credential của gateway dùng gọi introspection.

Nếu introspection lỗi, xác định rõ fail-closed hay degraded behavior theo rủi ro. Không tự coi token hợp lệ khi không thể xác minh trạng thái, trừ khi kiến trúc có policy được phê duyệt và giới hạn tác động.

### 5.4. API key

API key thường nhận diện client/app hoặc áp quota. Nó có thể bị sao chép và phát lại, vì vậy:

- Không coi API key là user authentication.
- Không nhúng key bí mật vào frontend công khai.
- Giới hạn key theo API product, method, quota và environment.
- Hỗ trợ rotate/revoke và last-used metadata.
- Không ghi key vào log.
- Ưu tiên secret manager và key riêng cho từng integration.
- Kết hợp OAuth hoặc mTLS khi cần danh tính mạnh hơn.

## 6. Authorization và tenant isolation

Authentication trả lời ai đang gọi; authorization trả lời principal đó có quyền thực hiện hành động nào trên resource nào. Gateway có thể kiểm tra scope hoặc product subscription, nhưng nhiều quyết định cần dữ liệu nghiệp vụ chỉ backend mới có.

### 6.1. Phân lớp authorization

- Gateway kiểm tra route, method, audience, coarse-grained scope và client policy.
- Backend kiểm tra quyền trên object, tenant, owner, trạng thái và nghiệp vụ.
- Data layer áp dụng row-level security hoặc access boundary khi phù hợp.
- Background worker xác minh service identity và quyền theo resource.
- Admin API dùng privileged role riêng, có audit và step-up khi cần.

Không xem scope như api.read là đủ để đọc mọi bản ghi. Backend cần xác minh user/tenant có quyền trên đúng object.

### 6.2. Tenant identity

Không tin tenant ID trong query, path, body hoặc custom header chỉ vì request đã qua gateway. Tenant cần được ràng buộc với principal đã xác thực và policy phía server. Nếu gateway tạo identity header, cần loại bỏ header cùng tên do client gửi và chỉ backend private mới chấp nhận header đã được gateway xác thực.

### 6.3. Header identity propagation

Gateway thường chuyển tiếp thông tin user/client qua header. Thiết kế cần:

- Xóa header identity do client tự cung cấp trước khi tạo header nội bộ.
- Dùng tên header nội bộ có contract rõ ràng.
- Ký hoặc bảo vệ context nếu đi qua nhiều trust boundary.
- Giới hạn backend chỉ nhận từ gateway được xác thực.
- Không chuyển toàn bộ token gốc nếu backend chỉ cần principal/scope.
- Xác minh issuer, subject, tenant và audience trước khi phát context.
- Xử lý header trùng lặp và khác biệt chữ hoa/thường nhất quán.

Backend không được tin header X-User hoặc X-Tenant từ bất kỳ nguồn nào có thể gọi trực tiếp. Tốt nhất dùng network identity và token exchange hoặc signed identity context theo kiến trúc.

## 7. TLS, mTLS và certificate lifecycle

TLS bảo vệ confidentiality và integrity trên từng hop. Nếu gateway terminate TLS rồi gọi backend qua HTTP, dữ liệu giữa gateway và backend không được mã hóa trên hop đó.

### 7.1. TLS ở edge và upstream

- Bắt buộc HTTPS cho public API.
- Dùng TLS version và cipher policy được nền tảng hỗ trợ an toàn.
- Tự động gia hạn certificate và theo dõi expiry.
- Xác minh hostname và certificate của upstream.
- Tránh disable certificate validation để khắc phục lỗi kết nối.
- Mã hóa traffic gateway-to-backend qua TLS hoặc private network được đánh giá phù hợp.
- Xác định TLS termination point và nơi plaintext có thể xuất hiện.

Private network không thay thế TLS nếu threat model yêu cầu bảo vệ dữ liệu trong transit.

### 7.2. Mutual TLS

mTLS có thể xác thực workload hoặc partner ở tầng kết nối. Cần quản lý:

- Trust store và CA.
- Subject/SAN mapping tới client identity.
- Certificate expiry và rotation.
- Revocation và xử lý certificate bị compromise.
- Phân quyền theo identity đã xác minh.
- TLS termination ở gateway, service mesh và backend.
- Không tin certificate subject tự khai báo nếu chain không hợp lệ.

mTLS xác thực peer ở kết nối; backend vẫn cần authorization trên route và resource.

## 8. Request normalization và protocol consistency

Gateway, WAF và backend có thể diễn giải request khác nhau. Sự khác biệt về path, header, body framing hoặc encoding có thể tạo policy bypass.

### 8.1. Path normalization

Rủi ro có thể phát sinh khi các lớp xử lý khác nhau đối với:

- Percent-encoding và double encoding.
- Dot segment như dấu chấm và dấu chấm kép.
- Encoded slash hoặc backslash.
- Duplicate slash và trailing slash.
- Unicode normalization.
- Path case sensitivity.
- Semicolon/path parameter.
- Query parameter trùng tên hoặc thứ tự khác nhau.

Gateway và backend cần thống nhất canonicalization. Authorization phải được áp dụng lên cùng resource mà backend thực sự xử lý. Không để WAF kiểm tra một path nhưng router backend diễn giải thành path khác.

### 8.2. HTTP request smuggling và parser disagreement

Request smuggling có thể xuất hiện khi proxy phía trước và server phía sau không thống nhất cách xác định ranh giới request, đặc biệt với Content-Length, Transfer-Encoding, duplicate header hoặc protocol translation.

Biện pháp:

- Dùng gateway/proxy được cập nhật và có xử lý request framing đã được kiểm chứng.
- Loại bỏ hoặc chuẩn hóa header framing mâu thuẫn.
- Từ chối request có framing ambiguity.
- Không chuyển nguyên trạng header hop-by-hop.
- Kiểm tra hành vi HTTP/1.1, HTTP/2 và HTTP/3 ở từng hop.
- Cấu hình connection reuse và upstream protocol theo khuyến nghị nhà cung cấp.
- Kiểm thử trên môi trường được phép với proxy chain thực tế.

Không giả định HTTP/2 ở client side đồng nghĩa backend cũng dùng HTTP/2. Gateway có thể downgrade hoặc translate protocol; cần đánh giá toàn bộ chuỗi.

### 8.3. Duplicate và hop-by-hop headers

Header trùng có thể được proxy, WAF và backend chọn giá trị khác nhau. Đặc biệt cần kiểm tra Host, Content-Length, Transfer-Encoding, Authorization, Forwarded, X-Forwarded-For và header identity.

Gateway cần có quy tắc chuẩn hóa hoặc từ chối duplicate header nhạy cảm. Xóa hop-by-hop header theo protocol và chỉ tin forwarded header từ proxy đã xác thực.

## 9. SSRF và dynamic upstream routing

Một gateway hoặc API aggregation layer có thể fetch URL hoặc gọi upstream thay mặt client. Nếu đích được điều khiển bởi caller, gateway có thể trở thành SSRF proxy.

Nguồn rủi ro:

- URL trong query/body/header.
- Callback URL hoặc webhook destination.
- Dynamic service discovery không giới hạn.
- Header Host hoặc authority được chuyển tiếp sai.
- Request transformation chọn upstream theo dữ liệu không tin cậy.
- Plugin hoặc custom authorizer gọi URL do request điều khiển.
- Redirect từ upstream tới địa chỉ nội bộ.

Biện pháp:

- Upstream host/port/scheme lấy từ registry hoặc cấu hình allowlist.
- Không cho caller đặt backend URL.
- Chặn loopback, link-local, metadata endpoint và private ranges không được phép trong tính năng fetch URL.
- Xác minh DNS resolution và xử lý DNS rebinding theo kiến trúc.
- Kiểm tra redirect và giới hạn số lần follow.
- Egress firewall chỉ cho phép gateway gọi đích cần thiết.
- Không gửi credential tới host không tin cậy.
- Tách quyền plugin/integration và giới hạn outbound network.

Nếu sản phẩm có chức năng proxy URL do khách hàng đăng ký, cần quy trình onboarding và xác minh ownership endpoint, allowlist, egress isolation và kiểm tra lại khi DNS hoặc certificate thay đổi.

## 10. WAF, DDoS và abuse protection

WAF giúp phát hiện hoặc chặn một số mẫu request độc hại tại edge, nhưng không thay thế authorization, validation hoặc bảo vệ backend.

### 10.1. WAF policy

- Bật managed rule set phù hợp với loại API.
- Chọn detection/block mode qua quy trình kiểm thử.
- Tune false positive bằng exception hẹp theo route và rule.
- Không tắt toàn bộ rule set để sửa một lỗi.
- Rà soát body inspection size và content type.
- Bảo vệ API upload và endpoint có payload lớn riêng.
- Theo dõi rule version và thay đổi policy.
- Kiểm tra WAF có inspect request sau khi normalize hay không.

### 10.2. DDoS và rate limiting

Rate limiting nên áp dụng nhiều chiều:

- IP/network source.
- Authenticated principal hoặc client ID.
- API key/product.
- Tenant.
- Route và method.
- Concurrent requests.
- Request cost hoặc payload size.
- Burst và sustained rate.

Không chỉ giới hạn theo IP vì nhiều người dùng có thể chia sẻ NAT hoặc attacker phân tán nhiều nguồn. Với API public, kết hợp edge DDoS controls, gateway quota, backend concurrency limit và queueing phù hợp.

### 10.3. Distributed rate limit

Nếu gateway có nhiều instance/region, rate limit local có thể bị nhân theo số instance. Cần hiểu semantics của provider: quota có global, per-region, per-key hay eventual consistency. Đặt backend protection độc lập cho thao tác tốn tài nguyên hoặc có tác động tài chính.

## 11. CORS và browser access

CORS quyết định browser JavaScript từ origin nào có thể đọc response cross-origin. CORS không phải authentication và không ngăn client ngoài browser gọi API.

Nguyên tắc:

- Allowlist origin cụ thể.
- Không phản chiếu Origin tùy ý.
- Không kết hợp wildcard origin với credentialed response.
- Chỉ cho phép method và header cần thiết.
- Kiểm soát preflight và cache duration.
- Xác định rõ cookie credential và CSRF protection.
- Không dùng CORS để thay thế authorization.
- Kiểm tra origin theo môi trường và API version.

Nếu API chỉ dành cho server-to-server, không cần bật CORS rộng. Nếu dùng cookie cross-site, cần đánh giá SameSite, CSRF token và Origin validation.

## 12. Cache và dữ liệu nhạy cảm

Gateway cache có thể cải thiện hiệu năng nhưng dễ làm lộ dữ liệu nếu cache key không bao gồm ngữ cảnh cần thiết hoặc response riêng tư bị dùng chung.

Trước khi bật cache, xác định:

- Response có phụ thuộc user, tenant, role hoặc entitlement không.
- Cache key bao gồm path, query, header nào.
- Authorization có được kiểm tra trước cache lookup không.
- Cache có tách private/public response không.
- Vary và query normalization được xử lý thế nào.
- Invalidation khi dữ liệu hoặc quyền thay đổi.
- TTL và stale response policy.
- Cache ở gateway, CDN, browser và backend.

Không cache response chứa dữ liệu riêng tư hoặc token nếu chưa có thiết kế phân vùng và invalidation rõ ràng. Với endpoint authenticated, mặc định không cache cho đến khi chứng minh cache key và authorization behavior an toàn.

## 13. Request/response transformation

Gateway có thể thêm, xóa hoặc đổi header, query, body và status. Transformation là code hoặc policy thực thi trên mọi request đi qua route, nên cần review như logic ứng dụng.

Rủi ro:

- Xóa header xác thực hoặc thêm header identity sai.
- Chuyển đổi body làm mất field security-critical.
- Thay đổi content-type hoặc encoding.
- Đưa dữ liệu không tin cậy vào template hoặc expression.
- Log hoặc forward token.
- Chọn upstream động.
- Chuyển lỗi backend thành response thành công.
- Làm sai CORS hoặc cache header.
- Thay đổi path sau khi authorization đã được kiểm tra.

Chỉ dùng transformation cần thiết, giữ cấu hình đơn giản và versioned. Mỗi thay đổi cần test request/response contract, security policy và behavior với malformed input.

## 14. Payload size, timeout và connection management

Gateway là nơi phù hợp để áp dụng giới hạn tài nguyên sớm, nhưng các giới hạn cần khớp với backend và client contract.

Kiểm soát gồm:

- Maximum request body và header size.
- Maximum URL/path/query length.
- Allowed content type và encoding.
- Upload limit và streaming policy.
- Connection timeout, upstream timeout và total request deadline.
- Idle timeout và keep-alive.
- Retry policy và retryable method/status.
- Maximum concurrent connection/request.
- Compression và decompression limits.
- WebSocket/gRPC message size và idle policy.

Retry có thể nhân side effect nếu backend đã xử lý request nhưng gateway mất response. Chỉ retry thao tác idempotent hoặc có idempotency key và semantics rõ ràng. Không tự động retry mọi POST hoặc request thanh toán.

## 15. API versioning, deprecation và shadow routes

Version cũ có thể chứa policy yếu hơn hoặc backend đã ngừng được bảo trì. Gateway inventory cần liên kết version với owner, backend release và sunset date.

Cần:

- Versioning contract rõ ràng.
- Không để route legacy vô tình kế thừa auth policy yếu.
- Kiểm tra version theo header, path hoặc media type nhất quán.
- Theo dõi traffic theo version.
- Công bố deprecation và sunset.
- Thu hồi hostname, route, key và certificate cũ.
- Xóa API specification hoặc documentation không còn hợp lệ.
- Kiểm tra shadow API và route không được catalog.

Không giữ route chỉ vì chưa thấy traffic trong một khoảng ngắn. Đối chiếu owner, batch job, partner contract và lịch sử sử dụng trước khi decommission.

## 16. Developer portal và API specification

Developer portal có thể công khai API catalog, schema, example, subscription và API key issuance. Một cấu hình portal sai có thể tiết lộ endpoint nội bộ hoặc tài liệu chứa sample secret.

Kiểm soát:

- Phân loại API catalog public, partner và internal.
- Kiểm soát role truy cập portal.
- Không publish OpenAPI document chứa server URL, internal hostname hoặc secret.
- Không dùng example credential thật.
- Review API specification trước khi import/deploy.
- Kiểm tra policy được sinh ra từ import.
- Bảo vệ subscription, key issuance và app registration.
- Rà soát API version đã deprecated.
- Audit thay đổi catalog và product access.

OpenAPI mô tả contract, không tự bảo đảm implementation thực thi đúng security scheme. Kiểm tra route thực tế và backend behavior, không chỉ dựa trên file spec.

## 17. Control plane và cấu hình gateway

Control plane thường cho phép tạo gateway, listener, route, policy, certificate, integration, plugin và access role. Đây là tài sản có mức ảnh hưởng cao vì một thay đổi có thể mở rộng exposure trên nhiều API.

### 17.1. Identity và privileged access

- Dùng SSO và MFA cho quản trị viên.
- Tách role read-only, deploy, security policy và owner.
- Giới hạn quyền tạo/sửa public listener.
- Dùng just-in-time privilege khi nền tảng hỗ trợ.
- Không dùng access key dài hạn của cá nhân trong pipeline.
- Tách production và non-production account/project.
- Audit console, API admin và role assignment.
- Thu hồi quyền khi nhân sự hoặc workload thay đổi.

### 17.2. IaC và deployment pipeline

Quản lý gateway bằng Infrastructure as Code giúp review, version và rollback. Tuy nhiên, pipeline có quyền quá rộng có thể triển khai route công khai hoặc policy yếu.

Cần:

- Review thay đổi route, auth, network và upstream.
- Scan cấu hình cho public exposure, wildcard route và insecure TLS.
- Dùng pipeline identity có scope theo environment.
- Bảo vệ state file và secret reference.
- Yêu cầu approval cho thay đổi production nhạy cảm.
- Dùng drift detection.
- Có rollback và kiểm tra sau deploy.
- Ghi deployment ID liên kết với route/config version.

Không để pipeline nhận config tùy ý từ pull request không tin cậy rồi thực thi với quyền production.

### 17.3. Secret và certificate

Gateway có thể giữ API key, OAuth client secret, private key, backend credential và certificate. Dùng secret manager/KMS/HSM phù hợp, hạn chế quyền đọc, xoay vòng và audit. Tránh đưa secret vào plain-text config, environment dump hoặc access log.

## 18. Logging, metrics và tracing

Gateway nhìn thấy request ở biên nên có khả năng tạo telemetry có giá trị. Tuy nhiên, log toàn bộ request có thể làm lộ token, cookie, PII hoặc nội dung nghiệp vụ.

Nên ghi:

- Timestamp, request ID và trace ID.
- Gateway, environment, route và API version.
- Method, status code và latency.
- Upstream service reference.
- Caller identity dạng an toàn, client ID hoặc principal reference.
- Authorization decision và policy version.
- Rate-limit/WAF decision.
- Payload size và retry count.
- TLS/mTLS outcome ở mức cần thiết.
- Correlation ID và deployment/config version.

Không ghi mặc định:

- Authorization header, bearer token, API key hoặc cookie.
- Password, client secret, private key.
- Body đầy đủ chứa dữ liệu cá nhân hoặc bí mật.
- Signed URL và callback credential.
- Header identity nhạy cảm.
- Query parameter có thể chứa token.

Dùng masking, sampling, access control và retention. Log cần có cấu trúc để chống log injection; giá trị do client gửi cần được giới hạn độ dài và chuẩn hóa ký tự điều khiển.

## 19. Cloud-specific integrations

Mỗi cloud provider có tên sản phẩm và semantics riêng. Dù dùng dịch vụ quản lý hay gateway tự vận hành, cần rà soát các điểm sau:

- API Gateway service và stage/deployment.
- Application Load Balancer hoặc network load balancer.
- WAF association và DDoS protection.
- PrivateLink/VPC Link/private integration.
- Serverless function invocation permission.
- IAM role của gateway và integration.
- Resource policy, endpoint policy và security group.
- Cloud DNS, custom domain và certificate manager.
- Cloud logging, metrics và audit trail.
- Cross-account/project integration.

Không cấp quyền invoke function hoặc truy cập backend rộng chỉ vì gateway cần gọi một integration. Gắn resource permission với đúng gateway identity, stage hoặc resource ARN theo mô hình provider. Kiểm tra policy cross-account và private endpoint.

## 20. WebSocket, gRPC và API dạng khác

Không phải mọi API đều là HTTP request/response đơn giản. WebSocket, gRPC, GraphQL và streaming endpoint có semantics riêng.

### 20.1. WebSocket

- Xác thực ở handshake và kiểm tra origin nếu browser client.
- Xác minh authorization cho từng channel/action, không chỉ lúc kết nối.
- Giới hạn connection count, message size và idle time.
- Có cơ chế revoke session và đóng connection khi quyền thay đổi.
- Không tin message type hoặc tenant field do client gửi.
- Kiểm soát ping/pong và reconnect storm.

### 20.2. gRPC

- Dùng TLS/mTLS và xác thực metadata.
- Kiểm tra service/method authorization.
- Giới hạn message size, deadline và concurrent streams.
- Xác minh HTTP/2 behavior qua proxy chain.
- Không log metadata chứa token.
- Kiểm tra reflection endpoint và chỉ expose khi cần.

### 20.3. GraphQL

- Giới hạn query depth, complexity, aliases và batch size.
- Kiểm tra authorization ở resolver/resource.
- Tắt introspection public nếu policy yêu cầu, nhưng không xem đó là kiểm soát authorization.
- Giới hạn persisted query hoặc operation allowlist khi phù hợp.
- Bảo vệ field-level access và tránh resolver tạo N+1 hoặc fan-out không giới hạn.

## 21. Kiểm thử API gateway trong phạm vi được duyệt

Kiểm thử sử dụng API, hostname, client identity, token và dữ liệu thử nghiệm được cấp. Không fuzz hoặc gửi tải tới API production, partner hoặc tenant khác khi chưa có phạm vi riêng.

### 21.1. Inventory và route exposure

- Liệt kê hostname, listener, route, method, stage và backend.
- Kiểm tra route wildcard và fallback.
- Xác minh route debug/admin không public.
- Kiểm tra backend origin không thể bypass gateway.
- Đối chiếu API catalog với traffic và cloud inventory.
- Kiểm tra API version cũ và route không còn owner.

### 21.2. Authentication và authorization

- Token sai signature, issuer, audience hoặc thời hạn phải bị từ chối.
- Kiểm tra unknown kid và key rotation behavior.
- Token hợp lệ nhưng thiếu scope phải bị từ chối.
- API key không được cấp quyền người dùng ngoài contract.
- mTLS certificate sai hoặc hết hạn phải bị từ chối.
- Thay tenant/resource ID không được truy cập dữ liệu ngoài quyền.
- Header identity do client gửi không được backend tin.
- Backend phải từ chối request trực tiếp ngoài gateway trust boundary.

### 21.3. Request parsing và transformation

- Kiểm tra path encoding, dot segment, duplicate slash và trailing slash.
- Kiểm tra duplicate Host, Authorization và framing header theo test harness được phê duyệt.
- Xác minh request smuggling protection trên proxy chain.
- Kiểm tra content-type, body size và header size.
- Xác minh transformation không bỏ mất auth/tenant field.
- Kiểm tra redirect và dynamic upstream không tạo SSRF.
- Xác minh response header và CORS policy đúng contract.

### 21.4. Abuse protection và cache

- Kiểm tra rate limit theo IP, principal, tenant và route.
- Xác minh quota phân tán theo semantics provider.
- Kiểm tra concurrent request và backend timeout.
- Kiểm tra retry không lặp side effect.
- Xác minh cache không trả response user A cho user B.
- Kiểm tra WAF rule và exception theo route.
- Kiểm tra request body lớn, compression và streaming limit.

### 21.5. Control plane và observability

- Xác minh role không được phép không thể sửa route hoặc policy.
- Kiểm tra pipeline chỉ deploy đúng environment.
- Xác minh thay đổi production có approval và audit.
- Kiểm tra secret không xuất hiện trong config export hoặc log.
- Xác minh diagnostic và management API không public.
- Kiểm tra deployment rollback và drift detection.
- Xác minh log không chứa token, cookie hoặc payload nhạy cảm.

### 21.6. Điều kiện dừng

Dừng kiểm thử nếu request tới backend, API, tenant hoặc hostname ngoài scope; phát hiện dữ liệu thật; tạo side effect nghiệp vụ; gây tăng tải hoặc lỗi đáng kể; hoặc làm thay đổi cấu hình production ngoài kế hoạch. Lưu request ID, route, environment, thời điểm và kết quả; không lưu token hoặc secret. Báo đầu mối theo Rules of Engagement.

## 22. Ví dụ: public API gateway cho ứng dụng đặt hàng

Một ứng dụng mobile gọi API gateway public. Gateway xác thực access token từ identity provider, giới hạn lưu lượng theo client và route, rồi chuyển request tới order service qua private integration. Order service kiểm tra quyền trên từng order và lưu dữ liệu.

| Thành phần | Thiết kế | Kiểm soát |
|---|---|---|
| Public listener | HTTPS custom domain | TLS certificate, WAF và DDoS protection |
| Authentication | OAuth access token | Issuer, audience, signature, expiry và key rotation |
| Gateway authorization | Scope orders.read/orders.write | Method và route policy |
| Client quota | Per-client và per-route | Burst, sustained rate và concurrency |
| Upstream | Private integration tới order service | Backend không public, gateway identity riêng |
| Backend authorization | Principal + tenant + order owner | Kiểm tra object-level permission |
| Header propagation | Gateway tạo identity context | Xóa header giả mạo từ client, backend chỉ tin gateway |
| Cache | Không cache response cá nhân mặc định | Private data isolation |
| Logging | Request ID, route, status, latency | Mask token, cookie và PII |
| Control plane | IaC pipeline | Review, approval, least-privilege role và drift detection |

Luồng xử lý:

1. Client kết nối qua HTTPS và gửi access token.
2. WAF và edge protection kiểm tra request ở lớp perimeter.
3. Gateway xác minh token và áp route/method policy.
4. Gateway xóa các header identity do client tự gửi và tạo context đã xác minh.
5. Gateway chuyển request qua private integration tới order service.
6. Order service xác minh context và kiểm tra quyền trên order cùng tenant.
7. Service thực hiện thao tác idempotent phù hợp và trả response.
8. Gateway ghi telemetry đã masking và trả kết quả cho client.

Nếu gateway policy bị lỗi hoặc token thiếu scope, request phải bị từ chối trước khi tới backend. Nếu backend được gọi trực tiếp từ mạng khác, backend vẫn phải xác thực caller và authorization độc lập.

## 23. Mẫu hồ sơ kiểm soát API gateway

YAML sau minh họa một API gateway public với private upstream. Các giá trị cần thay bằng cấu hình và policy đã được xác minh.

~~~yaml
api_gateway:
  id: orders-public-api
  environment: production
  owner: api-platform-team
  exposure:
    listener: public_https
    hostname: api.example.com
    tls_required: true
    backend_direct_public_access: forbidden
  routes:
    - id: orders-read
      path: /v1/orders/*
      methods:
        - GET
      upstream: private-order-service
      authentication: oauth_access_token
      required_scope:
        - orders.read
      cache: disabled_for_private_data
    - id: orders-write
      path: /v1/orders
      methods:
        - POST
      upstream: private-order-service
      authentication: oauth_access_token
      required_scope:
        - orders.write
      idempotency: required
  token_validation:
    issuer: configured_identity_provider
    audience: orders-api
    signature: required
    algorithms: allowlist
    expiry: required
    jwks_source: trusted_configuration
  authorization:
    tenant_from_verified_identity: true
    object_level_check_in_backend: required
    client_identity_header: gateway_generated_only
  network:
    upstream_private: true
    egress_allowlist: required
    caller_supplied_upstream: forbidden
  protections:
    waf: enabled
    ddos_protection: enabled
    rate_limit: policy_defined
    request_size_limit: policy_defined
    upstream_timeout: policy_defined
    retry_non_idempotent: forbidden
    cors_origins: explicit_allowlist
  control_plane:
    sso_mfa: required
    privileged_roles: least_privilege
    production_change_approval: required
    configuration_as_code: required
    drift_detection: enabled
  observability:
    request_id: required
    log_authorization_header: false
    log_cookie: false
    log_full_body: false
    record_route_and_policy_version: true
  review:
    last_verified: "2026-11-28"
    test_suite: api-gateway-security
~~~

Các trường policy_defined cần được xác định theo SLO, throughput, business criticality và semantics của provider. Ví dụ không thay thế cho việc kiểm tra cấu hình thực tế, quyền IAM và đường kết nối backend.

## 24. Chỉ số giám sát

Gateway telemetry cần hỗ trợ phát hiện lạm dụng, cấu hình sai và thay đổi exposure.

| Chỉ số | Điều cần quan sát |
|---|---|
| Request volume by route | Lưu lượng theo hostname, route, method và client |
| Authentication failure rate | Token sai, issuer/audience không hợp lệ, introspection failure |
| Authorization denial rate | Request thiếu scope hoặc không có quyền trên resource |
| Rate-limit events | Số request bị throttling theo principal/tenant/route |
| WAF block/challenge rate | Mẫu request bị phát hiện và thay đổi bất thường |
| Upstream latency/error | Độ trễ và lỗi theo backend |
| 4xx/5xx distribution | Tỷ lệ lỗi theo route và version |
| Unknown route attempts | Request tới path hoặc method không được đăng ký |
| Public backend exposure | Backend listener hoặc origin có thể truy cập trực tiếp |
| Certificate expiry/rotation | Chứng thư sắp hết hạn hoặc rotation thất bại |
| Config drift | Khác biệt giữa cấu hình triển khai và trạng thái thực tế |
| Admin changes | Thay đổi route, policy, secret, certificate và role |
| Sensitive logging findings | Token, cookie, PII hoặc body xuất hiện trong log |
| API version traffic | Traffic còn dùng version deprecated |

Xây dựng baseline theo route, client, tenant, region và thời gian. Một đợt release hoặc partner onboarding có thể làm thay đổi traffic; đối chiếu change record trước khi kết luận có tấn công.

## 25. Sai lầm thường gặp

**Tin gateway là lớp authorization duy nhất.** Backend có thể bị gọi trực tiếp hoặc request đi qua đường khác. Giữ authorization ở backend và bảo vệ origin.

**Chỉ decode JWT mà không xác minh chữ ký.** Claim có thể bị giả mạo. Kiểm tra issuer, audience, thời hạn, thuật toán và key.

**Dùng API key như danh tính người dùng.** Key thường nhận diện ứng dụng và quota, không chứng minh user có quyền trên resource.

**Tin header identity do client gửi.** Header có thể bị giả mạo. Xóa header đầu vào, tạo context đã xác minh và khóa đường gọi backend.

**Cho caller chọn upstream URL.** Gateway có thể trở thành SSRF proxy. Dùng upstream registry/allowlist và egress control.

**Dùng wildcard route quá rộng.** Route mới hoặc debug endpoint có thể bị expose ngoài ý muốn. Review route precedence và method allowlist.

**Chỉ dùng private network để xác thực.** Workload nội bộ có thể bị compromise. Kết hợp network segmentation với workload identity và authorization.

**Bỏ qua path normalization và duplicate header.** Gateway/WAF/backend có thể diễn giải request khác nhau. Chuẩn hóa hoặc từ chối request mơ hồ.

**Bật cache cho mọi GET.** GET có thể trả dữ liệu theo user hoặc tenant. Xác minh cache key, authorization order và invalidation.

**Dùng CORS như authentication.** CORS chỉ điều khiển browser response access. API vẫn cần authentication và authorization.

**Retry mọi request.** Retry POST hoặc thao tác không idempotent có thể tạo side effect trùng. Xác định retry semantics và idempotency.

**Expose diagnostic hoặc management API.** Endpoint có thể tiết lộ topology hoặc cho phép thay đổi cấu hình. Tách listener và giới hạn identity.

**Bảo vệ data plane nhưng bỏ quên control plane.** Quyền deploy có thể mở public route hoặc đổi auth policy. Bảo vệ IAM, pipeline, IaC và audit.

**Chỉ dựa vào OpenAPI spec.** Spec có thể không phản ánh route thật hoặc policy runtime. Đối chiếu deployed configuration và backend behavior.

## 26. Quy trình rà soát API gateway

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê gateway, listener, hostname, stage, API product, version và owner.
2. Thu thập route, method, upstream, integration, transformation và deployment version.
3. Phân loại public, partner, internal, service-to-service, admin và diagnostic exposure.
4. Kiểm tra backend origin, private integration, DNS và đường bypass gateway.
5. Rà soát JWT/OAuth/API key/mTLS, issuer, audience, scope, key rotation và revoke.
6. Xác minh tenant identity, header propagation và object-level authorization ở backend.
7. Kiểm tra route wildcard, path normalization, duplicate header, request framing và protocol translation.
8. Rà soát upstream allowlist, redirect, SSRF, egress policy và TLS validation.
9. Kiểm tra WAF, DDoS, rate limit, quota, CORS, cache, payload size, timeout và retry.
10. Rà soát control plane IAM, developer portal, secret, certificate, IaC pipeline và drift detection.
11. Kiểm tra logging, masking, metrics, tracing, API version và shadow route.
12. Thực hiện kiểm thử bằng client, token và backend thử nghiệm trong scope được duyệt.
13. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
14. Cập nhật attack surface inventory sau mỗi thay đổi route, exposure, identity hoặc upstream.

Mỗi gateway cần có owner, network exposure, listener, route inventory, upstream map, identity policy, authorization contract, control plane role, certificate/secret reference, WAF/rate policy, logging policy và evidence kiểm thử. Khi những thông tin này được duy trì, tổ chức có thể xác định API nào đang mở, ai có thể gọi, request được định tuyến tới đâu và ai có quyền thay đổi chính sách bảo vệ.

## Kết luận

API gateway là điểm kiểm soát tập trung trong cloud nhưng cũng là một tài sản có mức ảnh hưởng cao. Bảo vệ gateway cần quản lý đồng thời data plane và control plane: kiểm kê route và upstream; giới hạn public exposure; xác minh token và client identity; phân quyền theo route, tenant và resource; bảo vệ TLS/mTLS; chuẩn hóa request; ngăn SSRF và parser disagreement; áp dụng WAF, rate limit, quota và cache policy phù hợp; đồng thời bảo vệ pipeline, secret và cấu hình quản trị. Backend vẫn phải kiểm tra quyền trên từng resource và không tin header có thể bị giả mạo. Khi gateway inventory được đối chiếu với cloud network, API catalog, IAM và telemetry, tổ chức có thể giảm route bypass, lộ backend, lạm dụng API và thay đổi cấu hình trái phép.
