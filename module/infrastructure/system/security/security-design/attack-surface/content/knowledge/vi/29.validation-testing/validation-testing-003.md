# Endpoint enumeration review: kiểm kê và xác minh toàn bộ điểm cuối

**Endpoint enumeration** là quá trình xác định các điểm giao tiếp mà người dùng, service, thiết bị hoặc hệ thống bên ngoài có thể truy cập. **Endpoint enumeration review** là hoạt động rà soát có phạm vi để đối chiếu endpoint được khai báo với endpoint đang tồn tại, xác định điểm vào bị bỏ sót, đánh giá exposure, authentication, authorization và bằng chứng vận hành.

Endpoint có thể là API route, web page, hostname, port, listener, webhook, RPC method, cloud service endpoint, management interface, database listener hoặc service discovery address. Một endpoint có thể tồn tại trong source code nhưng không được triển khai; ngược lại, một endpoint có thể xuất hiện do cấu hình gateway, cloud resource, plugin hoặc controller mà không có trong tài liệu ứng dụng.

Kiểm kê đầy đủ giúp phát hiện shadow API, legacy route, debug interface, public listener ngoài dự kiến, direct backend access và endpoint không có owner. Kết quả enumeration cần được xác minh bằng nhiều nguồn evidence, có thời điểm và phạm vi rõ ràng; một lần scan không thể chứng minh toàn bộ endpoint của hệ thống đã được tìm thấy.

## 1. Endpoint enumeration trong quản lý bề mặt tấn công

Endpoint là điểm mà một caller có thể tương tác với hệ thống. Mỗi endpoint tạo ra một ranh giới cần kiểm soát:

- Ai có thể kết nối?
- Caller được xác thực bằng cơ chế nào?
- Có quyền thực hiện action nào?
- Dữ liệu nào có thể được gửi hoặc nhận?
- Endpoint chuyển tiếp đến resource hoặc service nào?
- Có rate limit, logging và monitoring không?
- Endpoint có owner và purpose được phê duyệt không?

Endpoint enumeration tập trung vào việc tìm và xác minh các điểm giao tiếp; attack surface assessment tiếp tục đánh giá rủi ro và đường tác động của từng điểm.

### 1.1. Các loại endpoint

| Nhóm | Ví dụ | Rủi ro cần rà soát |
|---|---|---|
| Web/API | REST, GraphQL, gRPC, RPC | Auth bypass, excessive data exposure |
| Admin | Console, management API, support portal | Privilege escalation, configuration abuse |
| Network | TCP/UDP listener, socket | Public exposure, weak protocol |
| DNS/domain | Hostname, subdomain, CNAME | Dangling record, unexpected routing |
| Cloud | Load balancer, API gateway, private endpoint | Misconfiguration, direct access |
| Container/orchestration | Ingress, Service, NodePort | Cluster exposure, service discovery |
| Integration | Webhook, callback, partner API | Forged request, SSRF, stale secret |
| Operations | Health, metrics, profiling, debug | Information disclosure |
| Data service | Database, cache, search, broker | Unauthorized data access |
| Remote access | SSH, RDP, WinRM, bastion | Management path exposure |

### 1.2. Endpoint không chỉ là URL

Một port listener có thể không có URL; một gRPC service có thể chỉ được mô tả trong protobuf; một webhook callback có thể được cấu hình trong vendor portal; một cloud private endpoint có thể không xuất hiện trong DNS public. Enumeration cần kết hợp protocol, host, port, path, method, service identity và resource.

## 2. Xác định phạm vi enumeration

Trước khi rà soát, ghi rõ mục tiêu, tài sản, môi trường và giới hạn kỹ thuật.

Phạm vi nên xác định:

- Domain, subdomain và hostname được phép.
- Public IP, CIDR, cloud account/project và region.
- Application, API, service và repository.
- Production, staging, development và sandbox.
- Internal network, VPN, partner network và remote access.
- Endpoint do tổ chức quản lý và endpoint bên thứ ba.
- Cửa sổ thời gian và giới hạn tốc độ.
- Tài khoản test và role được phép sử dụng.
- Hành động được phép: discovery, request read-only, auth test hay validation sâu.
- Contact xử lý sự cố và điều kiện dừng.

Không giả định một domain sở hữu đồng nghĩa mọi IP hoặc service cùng provider đều thuộc scope. Xác minh ownership và authorization trước khi chủ động gửi traffic đến tài sản.

### 2.1. Passive và active enumeration

| Phương pháp | Đặc điểm | Giới hạn |
|---|---|---|
| Passive discovery | Thu thập DNS, inventory, source, log và tài liệu có sẵn | Có thể thiếu endpoint không được ghi nhận |
| Active discovery | Gửi request hoặc probe trong phạm vi được duyệt | Có thể tạo tải, trigger alert hoặc side effect |
| Authenticated review | Dùng test account để quan sát route theo role | Phụ thuộc coverage của account |
| Runtime observation | Kiểm tra listener, route và service đang chạy | Phản ánh trạng thái tại thời điểm thu thập |
| Configuration review | Đọc gateway, ingress, firewall và cloud config | Cấu hình có thể khác effective state |

Ưu tiên passive discovery để xây dựng baseline, sau đó dùng active test có kiểm soát để xác minh. Active enumeration phải tuân thủ scope và rate limit của assessment.

### 2.2. Phân loại mức độ tin cậy của kết quả

Mỗi finding cần được gắn trạng thái:

- **Confirmed:** endpoint được xác minh bằng response, listener hoặc runtime config.
- **Configured:** có trong source/config nhưng chưa xác minh runtime.
- **Observed:** có traffic/log nhưng chưa xác định owner hoặc purpose.
- **Candidate:** được suy ra từ DNS, certificate, naming hoặc dependency.
- **Unverified:** evidence thiếu hoặc mâu thuẫn.
- **Retired:** owner xác nhận đã ngừng và có evidence không còn truy cập.

Không trình bày candidate như endpoint đã xác nhận. Ghi rõ thời điểm, nguồn và confidence của từng record.

## 3. Nguồn dữ liệu để phát hiện endpoint

Không có một nguồn duy nhất bao phủ toàn bộ endpoint. Kết hợp các nguồn sau:

| Nguồn | Dữ liệu có thể phát hiện |
|---|---|
| Source repository | Route, controller, port binding, hardcoded URL |
| API specification | Path, method, schema, version, auth requirement |
| API gateway | Route, listener, upstream, policy |
| Reverse proxy/ingress | Host/path rewrite và backend target |
| DNS | Hostname, record, alias, delegation |
| Certificate inventory | SAN, hostname, service identity |
| Cloud asset inventory | LB, public IP, API endpoint, private link |
| Firewall/flow log | Listener, source, destination, traffic |
| Kubernetes | Service, Ingress, Gateway, EndpointSlice |
| Service mesh | Virtual service, route, destination |
| Application log | Request path, method, caller, result |
| Monitoring | Health, metrics, synthetic endpoint |
| CMDB/service catalog | Owner, purpose, dependency |
| CI/CD/IaC | Endpoint được tạo bởi deployment/config |
| Partner/vendor portal | Webhook, callback, integration URL |

### 3.1. Source code và API contract

Tìm route registration, controller, annotation, router mapping, HTTP method, gRPC service definition, GraphQL resolver và webhook handler. Đối chiếu API specification với route thực tế để tìm undocumented endpoint hoặc spec cũ.

Kiểm tra:

- API version và route alias.
- Admin/debug/test route.
- Default route do framework tạo.
- Health/readiness/metrics path.
- File upload/download handler.
- Static content và directory mapping.
- Redirect, callback và error endpoint.
- Method override và content negotiation.
- Plugin hoặc module tự đăng ký route.

Code search chỉ cho biết endpoint có thể được tạo. Cần xác minh build profile, feature flag và runtime registration.

### 3.2. DNS và certificate

DNS giúp tìm hostname; certificate SAN có thể chỉ ra hostname được phục vụ cùng certificate. So sánh DNS record, certificate inventory, load balancer và service catalog.

Không coi certificate SAN là bằng chứng endpoint đang hoạt động. Certificate có thể cũ, wildcard hoặc dùng chung cho nhiều service. Ghi nhận expiry, issuer, owner và binding hiện tại.

### 3.3. Cloud và network inventory

Đối chiếu public IP, listener, target group, API gateway, private endpoint, firewall/security group, route table và network ACL. Tìm resource không có owner, không có service mapping hoặc exposure khác với baseline.

Xác minh đúng account, project, region và subscription. Resource name giống nhau có thể thuộc tenant khác hoặc môi trường test.

### 3.4. Runtime và service discovery

Kiểm tra listener/process, container port, Kubernetes Service, Ingress, EndpointSlice, service mesh route và registry. Runtime discovery có thể phát hiện endpoint được tạo động hoặc không có trong source documentation.

Ghi nhận timestamp và workload identity vì autoscaling, rolling deployment hoặc service discovery có thể làm endpoint thay đổi trong quá trình review.

## 4. Chuẩn hóa endpoint record

Chuẩn hóa giúp so sánh nhiều nguồn và loại bỏ duplicate.

Một endpoint record nên có:

- Stable endpoint ID.
- Scheme/protocol.
- Hostname/FQDN.
- Port và network exposure.
- Path hoặc RPC service/method.
- HTTP method hoặc operation.
- Environment/account/region.
- Service/backend target.
- Authentication và authorization.
- Data classification.
- Owner và business purpose.
- Source evidence và first/last observed.
- Lifecycle state.
- Confidence và review status.

### 4.1. Canonicalization

Chuẩn hóa hostname theo DNS rules; phân biệt path case-sensitive theo framework; giữ nguyên HTTP method; xác định port mặc định theo scheme; xử lý IPv4/IPv6 và wildcard cẩn thận.

Không gộp hai endpoint chỉ vì URL nhìn giống nhau. Ví dụ, path khác trailing slash, case, method hoặc host có thể được route đến handler khác.

### 4.2. Duplicate và alias

Một backend có thể được expose qua nhiều hostname, path rewrite hoặc gateway. Ghi nhận alias nhưng giữ từng external entry point riêng vì exposure và policy có thể khác.

Một hostname có thể trỏ đến nhiều backend theo path hoặc header. Một backend có thể có direct listener bypass gateway. Biểu diễn quan hệ endpoint-to-backend thay vì chỉ một danh sách URL phẳng.

## 5. Phát hiện endpoint ẩn và undocumented

Endpoint ẩn thường xuất hiện từ feature flag, plugin, legacy configuration, framework default hoặc deployment drift.

Các nhóm cần rà soát:

- Route không có trong API specification.
- Endpoint chỉ được gọi bởi internal service.
- Admin/debug route bị expose trong production.
- API version cũ vẫn hoạt động.
- Alternate port hoặc listener phụ.
- Direct backend access bỏ qua gateway.
- Webhook/callback không có owner.
- Test/mock endpoint được đóng gói trong release.
- Health/metrics/profiling endpoint lộ thông tin.
- Cloud resource public ngoài inventory.
- Subdomain hoặc DNS alias không còn owner.
- IPv6 hoặc alternate network path không có trong firewall baseline.

### 5.1. Shadow API

Shadow API là endpoint hoạt động nhưng không nằm trong API catalog hoặc tài liệu chính thức. Có thể phát hiện bằng cách so sánh API gateway log, application route, DNS và source code.

Shadow API cần owner và purpose; nếu không có consumer hợp lệ, chuyển sang lifecycle review. Không tự động xóa khi chưa phân tích dependency.

### 5.2. Zombie endpoint

Zombie endpoint là route hoặc listener còn tồn tại sau khi service/feature đã được thay thế. Có thể còn backend, credential hoặc certificate cũ.

Kiểm tra traffic theo cửa sổ phù hợp, consumer theo lịch, contract đối tác và recovery workflow. Sau khi xác nhận, deprecate/disable theo quy trình change management.

### 5.3. Debug và diagnostic endpoint

Endpoint debug có thể lộ environment, stack trace, metrics, profiling data, configuration hoặc secret. Xác minh exposure và caller; kiểm tra production build, feature flag và network rule. Endpoint không cần thiết cần được loại khỏi release hoặc giới hạn trong management plane.

## 6. Enumeration API theo route, method và version

API enumeration cần lập ma trận route-method-version và đối chiếu với role, data và backend.

| Thành phần | Nội dung cần kiểm tra |
|---|---|
| Host | Public/private hostname và alias |
| Path | Path, parameter, version và rewrite |
| Method | GET, POST, PUT, PATCH, DELETE, OPTIONS |
| Auth | Anonymous, session, token, mTLS |
| Role | Viewer, user, operator, admin |
| Request | Header, query, body, content type |
| Response | Schema, data classification, error detail |
| Backend | Service, queue, database hoặc external API |
| Controls | Authorization, rate limit, audit, validation |

Không suy luận endpoint chỉ từ tên path. Kiểm tra API specification, gateway route và runtime response trong scope.

### 6.1. HTTP method và method override

Một path có thể hỗ trợ nhiều method; method override qua header hoặc query có thể tạo hành vi khác với method hiển thị ở edge. Kiểm tra proxy/backend consistency, allowed method và authorization theo operation.

### 6.2. API version

Ghi nhận version theo path, header, media type hoặc hostname. Xác định deprecated/sunset version và consumer. Version cũ có thể giữ authentication hoặc validation khác.

### 6.3. GraphQL

GraphQL thường có một endpoint nhưng nhiều query, mutation và resolver. Enumeration cần xét schema, resolver, field-level authorization, introspection policy, depth/complexity và batching. Một endpoint duy nhất không có nghĩa chỉ có một capability.

### 6.4. gRPC và RPC

Ghi service, method, reflection exposure, authentication metadata và network listener. Kiểm tra service definition và runtime registration. Không bỏ qua RPC chỉ vì không phải HTTP route thông thường.

## 7. Enumeration theo authentication và authorization

Endpoint list cần gắn với caller và quyền. Cùng endpoint có thể cho kết quả khác nhau theo role, tenant, scope hoặc authentication strength.

Kiểm tra:

- Anonymous access.
- Authenticated user access.
- Tenant-scoped access.
- Admin/operator access.
- Service-to-service identity.
- Vendor/support identity.
- Expired/revoked token.
- Missing/invalid audience hoặc scope.
- Alternate authentication path.
- Direct backend request.

Dùng test account có quyền xác định. Không dùng account thật của người dùng hoặc credential không thuộc scope.

### 7.1. Endpoint công khai có chủ đích

Public endpoint vẫn cần owner, purpose, data classification, abuse control, rate limit, logging và version policy. Public không đồng nghĩa anonymous hoặc không cần authorization.

### 7.2. Endpoint nội bộ

Internal endpoint cần xác thực workload hoặc caller, giới hạn network path và authorization. Không coi private IP là bằng chứng trust. Workload bị compromise có thể truy cập các endpoint nội bộ nếu policy quá rộng.

### 7.3. Endpoint quản trị

Admin endpoint cần được tách khỏi business endpoint khi phù hợp; yêu cầu privileged identity, MFA, access broker, role riêng và audit. Kiểm tra có direct public exposure hoặc legacy route bypass hay không.

## 8. Phân tích network exposure và reachability

Endpoint enumeration phải xác định nguồn nào có thể kết nối, không chỉ endpoint đang listen.

Các lớp cần đối chiếu:

- Internet/public network.
- Corporate user network.
- VPN/ZTNA.
- Partner/vendor network.
- Cloud VPC/VNet peering.
- Management subnet.
- Workload-to-workload network.
- IPv4/IPv6.
- Private link/service endpoint.
- Local socket hoặc host-only listener.

### 8.1. Firewall và security group

Đối chiếu listener với inbound/outbound rule, source CIDR, port range và protocol. Tìm rule rộng, stale allowlist hoặc direct route ngoài gateway. Ghi owner và purpose của rule.

### 8.2. Load balancer và proxy chain

Một endpoint có thể đi qua CDN, WAF, load balancer, ingress, reverse proxy và backend. Xác định từng hop, nơi TLS terminate, nơi identity được thêm và policy được enforce.

Kiểm tra backend có thể truy cập trực tiếp hay không. Nếu backend public, gateway control có thể bị bypass.

### 8.3. DNS và routing

Resolve hostname trong môi trường phù hợp; ghi CNAME chain, A/AAAA và TTL. Kiểm tra split-horizon DNS, wildcard record, private resolver và stale record.

Không kết luận endpoint unreachable chỉ vì DNS public không resolve; có thể còn private DNS hoặc alternate hostname.

## 9. Enumeration webhook và integration endpoint

Webhook receiver và callback thường bị bỏ sót vì được cấu hình ở bên ngoài source repository.

Kiểm kê:

- Provider/partner và owner.
- Callback URL và method.
- Signing secret hoặc certificate.
- Allowed source và retry policy.
- Event type và payload classification.
- Tenant binding.
- Timeout, rate limit và replay protection.
- Endpoint lifecycle và consumer migration.

Kiểm tra signature validation, timestamp/replay window, idempotency và destination allowlist. Không để webhook endpoint tin payload tenant/actor do sender tự khai báo mà không xác minh.

## 10. Endpoint cho file, data và protocol

File transfer, database, message broker và storage endpoint cần được đưa vào inventory như API.

Ví dụ:

- SFTP/FTPS và managed file transfer.
- Object storage bucket endpoint.
- Database listener và admin port.
- Redis/cache/search endpoint.
- Kafka/RabbitMQ/MQTT broker listener.
- SMTP/IMAP relay.
- NFS/SMB share.
- Remote management protocol.

Ghi authentication, encryption, network exposure, data classification, client identity và audit. Endpoint data service có thể không có web UI nhưng vẫn là điểm truy cập dữ liệu trực tiếp.

## 11. Phát hiện sai lệch giữa expected và observed

Một trong những mục tiêu chính của review là tìm chênh lệch giữa inventory dự kiến và endpoint thực tế.

Các loại drift:

- Observed endpoint không có trong inventory.
- Configured endpoint không hoạt động hoặc đã retire.
- Endpoint có exposure rộng hơn dự kiến.
- Route có backend khác với catalog.
- API method/version mới không có approval.
- Certificate/DNS không khớp owner.
- Runtime listener không có source/config reference.
- IaC không quản lý resource đang tồn tại.
- Endpoint đã retired nhưng xuất hiện lại.

Mỗi drift cần phân loại: expected change, temporary, unknown, unauthorized hoặc stale. Ghi evidence, owner và action cần thiết.

### 11.1. Baseline

Baseline cần version, owner, environment và thời điểm. Không dùng một snapshot cũ làm nguồn chân lý nếu hệ thống thay đổi thường xuyên. Cập nhật baseline qua change management và continuous discovery.

### 11.2. Unknown endpoint

Endpoint chưa xác định owner cần được ưu tiên xác minh theo exposure và risk. Thu thập DNS, flow, certificate, process, route và deployment evidence. Nếu có dấu hiệu nguy hiểm, áp dụng containment theo incident process trong phạm vi quyền hạn.

## 12. Endpoint inventory và graph

Danh sách phẳng hữu ích cho thống kê nhưng không mô tả được quan hệ giữa hostname, route, gateway, backend và resource.

Một endpoint graph có thể chứa:

- Hostname node.
- Listener/port node.
- Gateway/route node.
- Service/backend node.
- Identity/policy node.
- Data/resource node.
- Consumer node.

Edge mô tả resolves-to, forwards-to, authenticates-with, authorizes-against, consumes hoặc exposes.

~~~mermaid
flowchart LR
    C[Client or partner] --> H[Hostname and DNS]
    H --> W[WAF or CDN]
    W --> G[API gateway or ingress]
    G --> R[Route and method]
    R --> S[Backend service]
    S --> D[Database or downstream]
    I[Identity and policy] --> G
    I --> S
    M[Monitoring and audit] --- W
    M --- G
    M --- S
~~~

Graph giúp phát hiện direct backend access, shared listener, gateway bypass và dependency không được ghi nhận.

## 13. Phân loại và ưu tiên endpoint finding

| Finding | Impact tiềm tàng | Ưu tiên gợi ý |
|---|---|---|
| Public admin/debug endpoint | Privilege abuse, information disclosure | Rất cao |
| Anonymous API trả dữ liệu nhạy cảm | Data disclosure | Rất cao |
| Direct backend bypass gateway | Bypass WAF/auth/rate limit | Cao |
| Unknown public listener | Unknown service exposure | Cao |
| Legacy API thiếu security control | Abuse hoặc authorization bypass | Cao |
| Dangling DNS/resource | Hostname takeover | Cao |
| Internal endpoint không auth | Lateral movement | Cao |
| Metrics/health lộ metadata | Information disclosure | Trung bình đến cao |
| Stale endpoint có owner rõ | Maintenance và attack surface | Theo impact |
| Candidate chưa xác minh | Chưa rõ | Điều tra thêm |

Không chỉ xếp hạng theo số lượng endpoint. Một endpoint admin duy nhất có thể quan trọng hơn hàng trăm public read-only route.

## 14. Bằng chứng và chất lượng enumeration

Một finding tốt phải cho phép reviewer khác tái xác minh.

Evidence nên ghi:

- Scope và thời gian thu thập.
- Source system/tool category.
- Endpoint canonical form.
- Protocol, host, port, path và method.
- Request/response metadata đã loại secret.
- Authentication state và test role.
- Exposure và network path.
- Backend/resource mapping.
- Owner và purpose nếu biết.
- Confidence và limitation.
- Evidence reference và reviewer.

Không lưu password, token, private key, session cookie hoặc raw sensitive payload trong report. Mask identifier và áp dụng access control cho evidence.

### 14.1. Reproducibility

Ghi phiên bản tool, config, DNS resolver, vantage point, account role và timestamp. Kết quả enumeration từ một network vantage có thể khác kết quả từ Internet hoặc private network.

### 14.2. False positive và false negative

False positive có thể đến từ DNS cache, transient service, shared hosting hoặc scanner artifact. False negative có thể do auth requirement, rate limit, geo restriction, split DNS, dynamic route hoặc scan window không phù hợp.

Review kết quả bằng nhiều nguồn; không tự động tạo change destructive từ scan output đơn lẻ.

## 15. Quy trình Endpoint enumeration review

1. **Scope:** xác định domain, account, environment, CIDR và giới hạn.
2. **Collect:** lấy source, API spec, DNS, cloud, network và telemetry.
3. **Normalize:** chuẩn hóa endpoint record và loại duplicate.
4. **Correlate:** nối hostname, listener, route, backend, identity và owner.
5. **Validate:** xác minh endpoint bằng evidence runtime hoặc request được duyệt.
6. **Classify:** public/private/admin/data/operational và lifecycle.
7. **Compare:** đối chiếu expected baseline với observed state.
8. **Assess:** phân tích authentication, authorization, data và attack path.
9. **Assign:** gán owner và risk priority.
10. **Remediate:** tạo action cho exposure, auth, route hoặc lifecycle.
11. **Verify:** kiểm tra thay đổi và không có bypass.
12. **Refresh:** cập nhật inventory và lịch review.

## 16. Kiểm thử endpoint enumeration có phạm vi

Kiểm thử cần được phê duyệt và dùng test identity. Xác định rõ discovery passive/active, rate, target và stop condition.

Các bước xác minh:

1. Đối chiếu API spec với route registry.
2. So sánh DNS, certificate và cloud hostname inventory.
3. Kiểm tra listener và network exposure từ vantage được phép.
4. Xác minh route/method/version bằng request phù hợp.
5. Dùng role test để kiểm tra auth và authorization.
6. Kiểm tra public/private path và direct backend route.
7. Xác minh admin/debug/metrics/health endpoint.
8. Kiểm tra webhook, callback và integration inventory.
9. Đối chiếu endpoint với owner, CMDB và change record.
10. Xác minh unknown endpoint bằng runtime evidence.
11. Kiểm tra IPv4/IPv6 và split-horizon DNS khi nằm trong scope.
12. Xác minh rate limit và audit không bị bypass.
13. Ghi nhận false positive/negative và coverage limitation.
14. Cập nhật baseline và theo dõi drift.

Không scan ngoài scope hoặc tạo tải ảnh hưởng production. Dùng request nhẹ, giới hạn tốc độ và change window được duyệt.

### 16.1. Authenticated enumeration

Một test account có thể chỉ thấy endpoint theo role. Dùng nhiều role test đã được phê duyệt để so sánh route visibility và authorization. Không suy ra endpoint không tồn tại chỉ vì một role không truy cập được.

### 16.2. Direct access validation

Nếu endpoint đi qua gateway, kiểm tra backend exposure bằng config và test path được phép. Mục tiêu là xác minh backend không thể bị gọi trực tiếp để bỏ qua control của edge.

## 17. Detection và continuous enumeration

Endpoint surface thay đổi khi deploy, autoscale, thêm partner, tạo cloud resource hoặc thay DNS. Enumeration cần được lặp lại và so sánh theo thời gian.

Tín hiệu cần theo dõi:

- Hostname hoặc certificate mới.
- Public IP/listener mới.
- API route/method/version mới.
- Gateway upstream hoặc ingress rule thay đổi.
- Service discovery entry mới.
- Cloud resource public ngoài change record.
- Endpoint không có owner.
- Legacy endpoint nhận traffic trở lại.
- Direct backend traffic ngoài baseline.
- Debug/admin endpoint xuất hiện trong production.
- DNS record trỏ đến resource không còn tồn tại.

Tạo alert theo exposure và criticality. Endpoint mới có owner và change record hợp lệ có thể là expected change; endpoint mới không owner hoặc public ngoài baseline cần review nhanh.

## 18. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động |
|---|---|---|
| Shadow API | Không nằm trong catalog và thiếu review | Bypass security policy chuẩn |
| Debug endpoint | Public exposure | Lộ config, stack trace hoặc secret |
| Direct backend | Gateway bypass | Bỏ qua WAF/auth/rate limit |
| Legacy API version | Security control cũ | Authorization hoặc validation bypass |
| Internal listener | Không auth, network rộng | Lateral movement |
| Dangling hostname | Resource binding đã mất | Subdomain takeover |
| Webhook callback | Signature/replay yếu | Forged event hoặc abuse |
| Metrics endpoint | Không hạn chế caller | Lộ topology và metadata |
| Cloud private endpoint | Policy/peering quá rộng | Cross-account access |
| Alternate IPv6 path | Firewall baseline chỉ xét IPv4 | Exposure ngoài dự kiến |

## 19. Ví dụ endpoint inventory

Ví dụ YAML sau mô tả một API endpoint đã được xác minh. Các giá trị chỉ minh họa.

~~~yaml
endpoint:
  id: ep-customer-profile-v2
  hostname: api.example.internal
  protocol: https
  port: 443
  path: /v2/customer/profile
  methods:
    - GET
    - PATCH
  environment: production
  exposure: private
  owner_team: customer-platform
  service: customer-api
  backend: customer-profile-service

  authentication:
    type: oauth2
    audience: customer-api
    mfa_required_for_admin: true

  authorization:
    policy: customer-self-or-support-role
    tenant_scope: required

  data:
    classification: confidential
    fields:
      - profile-reference
      - display-preferences

  controls:
    rate_limit: customer-api-standard
    audit: access-and-mutation
    monitoring: required

  lifecycle:
    state: active
    last_review: "2026-11-28"
    next_review: "2027-02-28"

  evidence:
    api_spec: approved-openapi-revision
    gateway_route: route-customer-profile-v2
    runtime_observed: true
~~~

Inventory cần được đối chiếu với effective config và runtime. Không coi YAML hoặc API specification là bằng chứng endpoint đã được triển khai đúng.

## 20. Ví dụ endpoint enumeration finding

~~~yaml
finding:
  id: enum-unknown-admin-route
  endpoint:
    hostname: admin.example.internal
    path: /internal/debug
    protocol: https
    exposure: public
  discovery:
    source: gateway-and-runtime-correlation
    observed_at: "2026-11-28T10:00:00Z"
    confidence: confirmed
  ownership:
    owner: unknown
    purpose: undocumented
  assessment:
    authentication: not_verified
    authorization: not_verified
    data_classification: unknown
    priority: high
  actions:
    - assign_temporary_owner
    - verify_business_dependency
    - restrict_exposure_pending_review
  evidence:
    references:
      - gateway-route-record
      - runtime-observation
~~~

Finding là bản ghi cần điều tra. Nếu endpoint có exposure đáng lo, containment phải theo incident/change process và có owner chịu trách nhiệm.

## 21. Checklist Endpoint enumeration review

- [ ] Scope và authorization của assessment được ghi rõ.
- [ ] Đã thu thập source, API spec, DNS, cloud, network và runtime data.
- [ ] Endpoint record có hostname/path/method/port/protocol chuẩn hóa.
- [ ] Đã phân loại public/private/admin/data/operational.
- [ ] Đã đối chiếu expected baseline với observed endpoint.
- [ ] Đã tìm shadow API, legacy route và debug endpoint.
- [ ] Đã kiểm tra IPv4/IPv6, split DNS và alternate path trong scope.
- [ ] Đã liên kết gateway, proxy, backend và service identity.
- [ ] Đã xác minh authentication và authorization bằng test role.
- [ ] Đã kiểm tra direct backend access và gateway bypass.
- [ ] Đã kiểm kê webhook, callback và partner integration.
- [ ] Đã xác minh owner, purpose và lifecycle.
- [ ] Finding có confidence, timestamp và evidence reference.
- [ ] False positive/negative và coverage limitation được ghi nhận.
- [ ] Risk được xếp theo exposure, privilege và data impact.
- [ ] Có owner và action cho unknown endpoint.
- [ ] Có quy trình cập nhật inventory sau remediation.
- [ ] Continuous discovery phát hiện endpoint drift.
- [ ] Không có secret hoặc sensitive payload trong evidence.
- [ ] Review có thể được tái lập từ thông tin đã lưu.

## Kết luận

Endpoint enumeration review giúp tổ chức biết chính xác những điểm giao tiếp đang được triển khai, ai có thể truy cập và chúng dẫn đến tài nguyên nào. Kết quả đáng tin cậy cần kết hợp source/API contract, DNS/certificate, cloud/network config, runtime telemetry và owner evidence; chuẩn hóa endpoint record; xác minh authentication, authorization và direct path; sau đó đối chiếu với baseline để tìm shadow, legacy và unexpected endpoint. Một lần scan đơn lẻ không thể chứng minh coverage hoàn chỉnh. Khi enumeration có scope, confidence, evidence và được thực hiện liên tục, tổ chức có thể phát hiện endpoint mới hoặc bị bỏ quên trước khi chúng trở thành đường vào khó kiểm soát.

