# Service mesh policy: Kiểm soát truy cập giữa các workload trong hạ tầng cloud

## 1. Service mesh policy giải quyết vấn đề gì?

Trong kiến trúc microservices, một request thường đi qua nhiều workload: gateway, identity service, order service, payment service, inventory service và database adapter. Mỗi service có thể chạy trên nhiều pod, node hoặc region. Nếu chỉ dựa vào network reachability, một workload có thể gọi được service khác dù nghiệp vụ không cho phép.

**Service mesh policy** là tập quy tắc bảo mật được thực thi trong hoặc quanh lớp giao tiếp giữa các workload, nhằm quyết định workload nào được gọi workload nào, bằng giao thức, cổng, phương thức và ngữ cảnh nào. Mesh thường kết hợp danh tính workload, mã hóa kênh, kiểm soát truy cập L4/L7, telemetry và quản lý policy tập trung.

Ví dụ, hệ thống có:

~~~text
frontend -> orders-api -> payments-api -> ledger-api
                         |
                         +-> fraud-api
~~~

Nghiệp vụ yêu cầu:

- frontend chỉ gọi API công khai của orders-api.
- orders-api được gọi payments-api để tạo charge.
- Chỉ payments-api được gọi ledger-api để ghi bút toán.
- fraud-api chỉ nhận request đánh giá rủi ro từ payments-api.
- Workload ở tenant hoặc namespace khác không được tự động kế thừa quyền chỉ vì cùng cluster.

Nếu tất cả pod trong cluster có thể kết nối TCP tới mọi service, network reachability đang rộng hơn nhu cầu nghiệp vụ. Nếu mesh chỉ mã hóa kết nối nhưng không xác minh danh tính và quyền của nguồn gọi, kết nối mã hóa vẫn có thể là kết nối trái phép.

Bài học thuộc chương **Cloud và infrastructure** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung kết nối phân quyền theo **subject – action – resource – context**, RBAC, ABAC, ACL cấp đối tượng, tenant isolation, thực thi ở server, quản lý policy, kiểm toán và kiểm thử truy cập.

Sau bài học, người học có thể:

1. Phân biệt workload identity, authentication, mTLS và authorization trong service mesh.
2. Viết policy dựa trên source workload, destination workload, port, protocol, method, path và thuộc tính ngữ cảnh.
3. Thiết kế default deny và allowlist theo nguyên tắc least privilege.
4. Phân biệt quyền service-to-service với quyền end user được ủy quyền qua request.
5. Áp dụng policy ở namespace/workload/gateway và tránh selector quá rộng.
6. Triển khai policy theo version, rollout, audit, quan sát và kiểm thử.
7. Xử lý lỗi identity, certificate, sidecar/waypoint, control plane và network partition mà không fail open ngoài chính sách.

## 2. Service mesh trong luồng request

Service mesh cung cấp một lớp hạ tầng quản lý giao tiếp giữa các service. Tùy kiến trúc, chức năng này có thể chạy trong sidecar proxy của từng pod, proxy node-level hoặc waypoint/gateway chuyên trách.

~~~mermaid
flowchart LR
  A[orders-api workload] --> B[Local mesh proxy]
  B --> C[Encrypted mTLS connection]
  C --> D[Destination mesh proxy]
  D --> E[payments-api workload]
  F[Control plane] --> B
  F --> D
  F --> G[Policy distribution and identity]
  B --> H[Telemetry]
  D --> H
~~~

Các thành phần thường gặp:

- **Data plane:** proxy hoặc thành phần xử lý traffic thực tế, thực thi mTLS, routing và policy.
- **Control plane:** cấp/phân phối identity, cấu hình proxy, policy và trạng thái rollout.
- **Workload:** ứng dụng/service đang gửi hoặc nhận request.
- **Service identity:** danh tính gắn với workload, thường dựa trên service account và chứng thư workload.
- **Policy enforcement:** điểm chặn request khi identity, operation hoặc condition không thỏa.
- **Telemetry:** log, metric và trace giúp quan sát quyết định và điều tra.

Service mesh có thể giảm việc mỗi service tự triển khai TLS và policy giao tiếp, nhưng không tự động giải quyết toàn bộ phân quyền nghiệp vụ. Ứng dụng vẫn cần kiểm tra quyền người dùng trên từng object, field và transaction khi mesh policy chỉ xác định workload nào được gọi service.

## 3. Tách workload identity, mTLS và authorization

Ba khái niệm này thường bị gộp nhầm:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Workload identity | Workload nào đang kết nối? | spiffe://cluster.local/ns/orders/sa/orders-api |
| mTLS authentication | Hai đầu có xác minh certificate/identity và thiết lập kênh mã hóa không? | orders-api và payments-api xác minh chứng thư workload |
| Authorization | Workload đã xác thực có được thực hiện operation này trên service đích không? | orders-api được POST /v1/charges tới payments-api |

mTLS cung cấp xác thực hai chiều và bảo vệ kênh truyền trong cấu hình phù hợp. **mTLS thành công không có nghĩa mọi request đều được phép.** Một workload có certificate hợp lệ vẫn có thể gọi nhầm service hoặc gọi operation vượt quyền.

Tương tự, một policy ALLOW không tự tạo ra danh tính đáng tin cậy. Nếu nguồn identity không được xác minh, attacker có thể giả mạo header hoặc claim để khớp policy.

Một request service-to-service nên được diễn giải:

~~~text
subject = verified workload principal
action = HTTP method / RPC method / operation
resource = destination workload + service/route
context = namespace, port, protocol, tenant/delegation, request facts
decision = ALLOW | DENY | ERROR
~~~

## 4. Workload identity và SPIFFE-style principal

Một mô hình identity phổ biến là SPIFFE ID, thường có dạng:

~~~text
spiffe://<trust-domain>/ns/<namespace>/sa/<service-account>
~~~

Ví dụ:

~~~text
spiffe://cluster.local/ns/orders/sa/orders-api
spiffe://cluster.local/ns/payments/sa/payments-api
spiffe://cluster.local/ns/ledger/sa/ledger-writer
~~~

Ý nghĩa:

- **Trust domain:** miền tin cậy phát hành identity.
- **Namespace:** phạm vi tổ chức workload trong cluster.
- **Service account:** danh tính workload cụ thể.
- **Certificate/SVID:** bằng chứng mật mã gắn identity với workload trong hệ thống hỗ trợ SPIFFE.

Không dùng tên pod động làm identity dài hạn nếu service account/workload identity phù hợp hơn. Pod có thể bị thay thế, scale hoặc reschedule; service account là identity ổn định hơn trong phạm vi deployment.

Các nguyên tắc:

1. Mỗi workload có service account riêng theo chức năng.
2. Không dùng một service account quyền cao cho tất cả ứng dụng.
3. Không cho phép workload tự chọn principal tùy ý qua header.
4. Giới hạn trust domain và quan hệ trust giữa cluster/region.
5. Quản lý vòng đời certificate, rotation, expiry và thu hồi.
6. Xác minh danh tính nguồn từ proxy/mesh, không dựa vào chuỗi do ứng dụng client khai.

Nếu orders-api và payments-api dùng chung một service account, policy khó phân biệt hai workload. Nếu một pod bị compromise, phạm vi identity rộng có thể làm tăng blast radius.

## 5. Source, destination, action và context trong mesh policy

Một policy thường mô tả các chiều:

| Chiều | Ví dụ | Nguồn dữ kiện |
| --- | --- | --- |
| Source principal | orders-api workload identity | Certificate/identity đã xác minh |
| Source namespace | orders | Metadata workload do mesh quản lý |
| Destination | payments-api workload | Service/selector/target được cấu hình |
| Port/protocol | TCP 8080, HTTP | Listener/connection metadata |
| Operation | POST /v1/charges | HTTP/RPC attributes nếu proxy có thể quan sát |
| Context | Request principal, JWT claim đã verify, environment | AuthN filter, proxy attributes hoặc ứng dụng |
| Policy scope | Namespace, workload, gateway | Metadata triển khai/policy attachment |

Ví dụ rule:

~~~text
ALLOW if:
  source.principal == orders-api
  AND destination == payments-api
  AND protocol == HTTP
  AND method == POST
  AND path == /v1/charges
  AND destination.port == 8080
~~~

Không phải mọi protocol đều cung cấp mọi thuộc tính. TCP thuần có thể không có HTTP method/path. gRPC thường chạy trên HTTP/2 và có RPC path, nhưng cách biểu diễn operation phụ thuộc proxy và cấu hình. Một condition dùng attribute không tồn tại phải được kiểm tra theo semantics của policy engine; không suy đoán missing attribute là false hoặc true.

## 6. Service-to-service policy không thay thế end-user authorization

Một request có thể có hai danh tính:

1. **Workload identity:** orders-api là service gọi payments-api.
2. **End-user identity:** An là người dùng khởi tạo đơn hàng, được truyền qua một credential hoặc delegation đã xác minh.

Mesh policy có thể cho phép orders-api gọi endpoint charge. Điều đó không tự chứng minh An có quyền thanh toán từ account cụ thể hoặc được phép thao tác trên order cụ thể.

~~~text
Mesh authorization:
  orders-api -> payments-api /v1/charges -> ALLOW

Application authorization:
  user-An -> payment.approve -> payment-41 -> DENY
~~~

Ứng dụng đích cần xác minh end-user context nếu nghiệp vụ yêu cầu:

- JWT phải được verify chữ ký, issuer, audience, expiry và token type.
- Delegation phải xác định service đang hành động thay ai, với scope nào và thời hạn nào.
- Không tin header X-User-Id, X-Tenant-Id, X-Role nếu không được xác thực và bảo vệ trên toàn đường truyền.
- Không dùng service account mạnh để bỏ qua object-level authorization.
- Không để service trung gian tự nâng quyền bằng cách thay claim hoặc tái ký token không đúng quy trình.

**Workload permission và user permission là hai lớp độc lập.** Cả hai có thể phải thỏa trước khi side effect nghiệp vụ được thực hiện.

## 7. Phân biệt mTLS, PeerAuthentication, RequestAuthentication và AuthorizationPolicy

Trong Istio, các loại cấu hình có trách nhiệm khác nhau. Tên API và chi tiết có thể thay đổi theo phiên bản; luôn kiểm tra schema/version đang triển khai.

| Cơ chế | Vai trò |
| --- | --- |
| PeerAuthentication | Quy định cách workload nhận kết nối mTLS từ peer, ví dụ chế độ STRICT/PERMISSIVE theo scope |
| RequestAuthentication | Xác minh JWT/request authentication theo issuer, key và cấu hình |
| AuthorizationPolicy | Cho phép/từ chối request dựa trên identity, operation và condition |
| DestinationRule | Cấu hình hành vi kết nối tới destination, bao gồm TLS mode trong một số mô hình |
| Kubernetes NetworkPolicy | Kiểm soát reachability mạng ở lớp network, thường theo pod/namespace/IP/port |

Các lớp này bổ sung nhau:

- Bật mTLS không tự tạo allowlist operation.
- Xác thực JWT không tự cấp permission cho mọi endpoint.
- AuthorizationPolicy không thay thế quản lý certificate hoặc xác minh token.
- NetworkPolicy có thể chặn đường mạng nhưng không diễn đạt đầy đủ policy HTTP/RPC theo user.
- TLS origination hoặc cấu hình destination không phải authorization decision.

Để có security posture rõ ràng, mô tả riêng identity, channel security, request authentication, workload authorization, application authorization và network reachability.

## 8. Ví dụ Istio AuthorizationPolicy cho service-to-service

Ví dụ sau là policy minh họa cho workload payments-api trong namespace payments. Chỉ principal orders-api từ namespace orders được gọi POST /v1/charges trên port 8080.

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-allow-orders-create-charge
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/orders/sa/orders-api
      to:
        - operation:
            ports: ["8080"]
            methods: ["POST"]
            paths: ["/v1/charges"]
~~~

Giải thích:

- Policy được đặt trong namespace payments.
- Selector giới hạn workload nhận policy; label phải được kiểm soát và không trùng ngoài ý muốn.
- principals là identity workload đã xác minh, thường yêu cầu mTLS phù hợp.
- ports, methods, paths giới hạn operation được gọi.
- Các request khác không tự được cho phép chỉ vì đến từ một pod trong cluster.

**Đây là ví dụ theo Istio AuthorizationPolicy API;** trước khi áp dụng cần xác minh API version, trust domain, namespace, labels, service port và behavior của phiên bản Istio đang chạy. Nếu traffic là TCP thuần, không dùng HTTP method/path condition như thể proxy có thể quan sát chúng.

Khi một workload có ALLOW policy áp dụng, cần hiểu chính xác semantics kết hợp policy của phiên bản mesh. Trong Istio, các action và thứ tự đánh giá gồm các loại như CUSTOM, DENY, ALLOW và AUDIT; các quy tắc DENY/ALLOW có semantics riêng. Không suy ra rằng một policy ALLOW đơn lẻ luôn cộng quyền theo cách trực giác. Hãy test request được phép, request không match và request bị explicit deny trên phiên bản thật.

## 9. Default deny và allowlist theo workload

Một cách triển khai an toàn là xác định rõ workload nào được gọi workload nào, sau đó cấp quyền theo operation cần thiết.

Ví dụ ma trận:

| Source workload | Destination | Operation | Kết quả |
| --- | --- | --- | --- |
| orders-api | payments-api | POST /v1/charges | ALLOW |
| orders-api | payments-api | GET /v1/admin/keys | DENY |
| frontend | payments-api | POST /v1/charges | DENY |
| payments-api | ledger-api | POST /v1/entries | ALLOW |
| orders-api | ledger-api | POST /v1/entries | DENY |
| fraud-api | payments-api | POST /v1/charges | DENY nếu không có use case |
| workload không có identity được cấp | payments-api | Bất kỳ | DENY |

**Default deny** có nghĩa request chỉ được cho phép khi có rule ALLOW rõ ràng và tất cả điều kiện bắt buộc thỏa. Cần kiểm tra semantics thực tế của engine: một số hệ thống có trạng thái mặc định khác khi chưa có policy ALLOW nào gắn vào workload. Vì vậy, đừng giả định chỉ tạo một policy deny hoặc allow ở namespace là đã tạo baseline cho toàn mesh.

Một baseline policy cần được triển khai và test trên workload mục tiêu; policy selector, root namespace, targetRefs và policy inheritance phải được hiểu rõ. Khi thay đổi scope, xác minh chính xác workload nào bị tác động.

## 10. Scope policy: mesh, namespace, workload và gateway

Policy có thể được gắn ở nhiều phạm vi:

- **Mesh/root scope:** ảnh hưởng rộng tới nhiều namespace hoặc toàn mesh, thường cần quy trình phê duyệt nghiêm ngặt.
- **Namespace scope:** áp dụng trong namespace cụ thể.
- **Workload selector:** giới hạn vào pod/workload có label phù hợp.
- **Gateway/waypoint target:** kiểm soát traffic tại điểm gateway hoặc proxy chuyên trách, tùy mesh và API hỗ trợ.
- **Application scope:** policy chi tiết nghiệp vụ bên trong service.

Rủi ro thường gặp:

1. Selector app: api vô tình match nhiều deployment.
2. Namespace được xem là ranh giới tin cậy nhưng service account dùng chung.
3. Policy root áp dụng rộng hơn người tạo nghĩ.
4. Target reference không được hỗ trợ bởi version mesh đang chạy.
5. Label do pipeline hoặc người không có quyền sửa kiểm soát.
6. Một workload mới được deploy nhưng vô tình kế thừa quyền từ selector chung.

Trong Kubernetes, label/namespace cũng là một phần của trust boundary. Người có quyền tạo pod hoặc thay label có thể ảnh hưởng workload selection; cần RBAC và admission controls bảo vệ những thuộc tính này.

## 11. Ingress, east-west và egress policy

Service mesh thường xử lý ba luồng:

~~~mermaid
flowchart TD
  U[External client] --> I[Ingress gateway]
  I --> A[orders-api]
  A --> B[payments-api]
  B --> C[ledger-api]
  B --> D[External payment provider]
~~~

- **Ingress:** traffic từ bên ngoài đi vào mesh qua gateway. Cần kiểm tra danh tính client, JWT hoặc mTLS theo threat model, route và quyền ứng dụng.
- **East-west:** traffic giữa các workload trong mesh. Cần workload identity, mTLS và allowlist source/destination/operation.
- **Egress:** traffic từ workload ra dịch vụ bên ngoài. Cần giới hạn destination, DNS/host, port, TLS và identity/credential phù hợp.

Một gateway cho phép request vào orders-api không đồng nghĩa mọi workload trong mesh được gọi orders-api. Tương tự, orders-api có quyền gọi payments-api không có nghĩa nó được gọi mọi external host.

Đừng chỉ cấu hình ingress và bỏ qua east-west. Nhiều đường IDOR hoặc service-to-service privilege escalation xuất hiện bên trong cluster vì các service tin rằng traffic nội bộ mặc nhiên đáng tin.

## 12. TCP, HTTP và gRPC: policy phải phù hợp protocol

| Protocol | Thuộc tính có thể kiểm tra | Giới hạn |
| --- | --- | --- |
| TCP | Source identity, destination workload, port, IP/network | Không có HTTP path/method |
| HTTP/1.1 | Method, path, host, headers, source identity | Cần proxy nhận diện protocol đúng |
| HTTP/2 | Headers và operation theo khả năng proxy | Cần hiểu mapping của framework/proxy |
| gRPC | Service/method path, metadata, workload identity | Cần kiểm soát metadata tin cậy và method cụ thể |
| TLS opaque/passthrough | Connection-level attributes | Proxy không đọc nội dung HTTP đã mã hóa đầu-cuối |

Nếu ứng dụng chạy TCP thuần, policy nên dựa trên thuộc tính L4 như identity và port. Không thêm methods POST hoặc paths rồi cho rằng TCP request đã được kiểm soát ở L7.

Với gRPC, một method có thể được biểu diễn qua HTTP/2 path như /package.Service/Method, nhưng phải xác minh proxy thực tế nhìn thấy path đó và policy engine hỗ trợ matcher tương ứng. Metadata do client gửi không tự là identity đã xác thực.

Cần test đúng protocol và mode TLS ở môi trường gần production, không chỉ test YAML syntax.

## 13. Conditions theo request identity và JWT

Workload principal trả lời service nào gọi. Một JWT đã xác minh có thể cung cấp request principal hoặc claims của end user, nếu mesh được cấu hình request authentication đúng.

Ví dụ logic khái quát:

~~~text
ALLOW if:
  workloadPrincipal == orders-api
  AND requestPrincipal is authenticated
  AND request.claims.audience includes payments-api
  AND request.claims.scope includes payment.create
  AND request.claims.tenant == verifiedResourceTenant
~~~

Các điều kiện:

- JWT signature phải được xác minh bằng issuer/key tin cậy.
- Kiểm tra issuer, audience, expiry, not-before và token purpose.
- Chỉ đọc claims sau khi authentication filter đã xác minh.
- Không dùng raw header X-User-Id hoặc X-Role như request principal.
- Không để workload tự thay token claim hoặc audience.
- Nếu end-user authorization phụ thuộc ACL/ownership/trạng thái nghiệp vụ, service vẫn phải gọi application PDP hoặc kiểm tra trong domain layer.

Không phải mọi mesh đều hỗ trợ cùng tập JWT claim attributes hoặc cùng cách viết policy. Ví dụ condition trên là **mô hình logic**, cần chuyển sang schema của engine cụ thể và kiểm thử thực tế.

## 14. Service account và Kubernetes RBAC phải đi cùng nhau

Mesh identity thường được liên kết với Kubernetes ServiceAccount. Nếu nhiều workload dùng default service account, policy khó phân biệt và blast radius tăng.

Nguyên tắc:

1. Mỗi workload quan trọng có service account riêng.
2. Không cấp Kubernetes RBAC quyền đọc secrets hoặc tạo workload nếu service không cần.
3. Giới hạn ai có thể gắn service account nhạy cảm vào pod.
4. Dùng admission policy để ngăn image/namespace không phù hợp sử dụng identity mạnh.
5. Theo dõi service account token và workload certificate rotation.
6. Không coi Kubernetes RBAC và mesh AuthorizationPolicy là cùng một cơ chế.

Kubernetes RBAC kiểm soát quyền gọi Kubernetes API (ví dụ đọc Secret, tạo Pod, thay đổi Deployment). Mesh policy kiểm soát traffic giữa workload. Một service có thể không có quyền đọc Secret trong Kubernetes nhưng vẫn được gọi API nghiệp vụ; ngược lại, workload có quyền đọc Secret không mặc nhiên được gọi mọi service.

Cần review cả hai mặt để giảm privilege escalation qua control plane và data plane.

## 15. NetworkPolicy và service mesh policy bổ sung nhau

NetworkPolicy thường kiểm soát kết nối mạng theo pod selector, namespace selector, IP block và port (tùy CNI). Service mesh policy có thể kiểm soát danh tính workload và thuộc tính L7.

| Kiểm soát | Câu hỏi phù hợp |
| --- | --- |
| Kubernetes NetworkPolicy | Pod/namespace nào có thể thiết lập kết nối tới pod/port nào? |
| Mesh authorization | Workload principal nào được gọi operation nào trên destination? |
| Application authorization | User được làm gì trên object/field/transaction cụ thể? |
| Cloud IAM | Workload/identity được dùng cloud API, bucket, queue hoặc KMS nào? |

Ví dụ, NetworkPolicy chỉ cho namespace orders kết nối port 8080 của payments; mesh policy tiếp tục chỉ cho principal orders-api gọi POST /v1/charges; application policy kiểm tra An có quyền trên payment/account cụ thể không.

Đây là defense in depth. Nhưng nếu NetworkPolicy mở rộng hoặc mesh policy sai, lớp còn lại không tự động chứng minh mọi request an toàn. Cần test policy composition và đường traffic thực tế.

## 16. Multi-tenant: namespace không tự động là tenant

Một namespace Kubernetes có thể chứa workload phục vụ nhiều tenant, hoặc một tenant có thể trải qua nhiều namespace. Không mặc định namespace tương đương tenant trong mô hình nghiệp vụ.

Phải xác định rõ:

- Workload identity đại diện service nào và thuộc trust boundary nào.
- Tenant context được xác minh từ token/membership/resource hay chỉ là header.
- Một service multi-tenant có được phép xử lý mọi tenant hay chỉ tenant được ủy quyền theo request.
- Data access layer có áp dụng tenant scope và object-level authorization.
- Egress/service-to-service call có truyền delegation/context được bảo vệ không.
- Policy có thể giới hạn workload theo namespace nhưng application vẫn phải phân quyền user/object trong tenant.

Ví dụ orders-api có quyền gọi payments-api không đồng nghĩa user của Acme có quyền truy cập payment của Beta. Service đích phải xác minh tenant/resource trong dữ kiện đáng tin cậy và kiểm tra application authorization.

Không đưa tenant ID từ client vào mesh principal như thể nó là identity workload. Tenant là thuộc tính nghiệp vụ, workload principal là danh tính service; hai khái niệm có thể liên hệ nhưng không thay thế nhau.

## 17. Sidecar, ambient và nơi enforcement xảy ra

Trong mô hình sidecar, proxy thường nằm cạnh workload và xử lý traffic đi/đến. Trong ambient mesh, một số chức năng L4 có thể được xử lý ở node-level proxy, còn policy L7 có thể cần waypoint hoặc điểm thực thi phù hợp. Khả năng chính xác phụ thuộc mesh, version, mode và loại traffic.

Các câu hỏi cần trả lời khi thiết kế:

- Traffic nào thực sự đi qua proxy?
- Có workload nào bypass mesh hoặc chạy không có sidecar/waypoint?
- Inbound và outbound đều được xử lý hay chỉ một chiều?
- Policy L7 có điểm thực thi cho workload đích không?
- mTLS identity có được giữ qua gateway/bridge hay bị terminate?
- Health checks, readiness probes và control-plane traffic có được xử lý riêng?
- Có đường hostNetwork, privileged pod hoặc node-local traffic bỏ qua enforcement không?

Một policy tồn tại trong control plane nhưng traffic không đi qua điểm enforcement thì không bảo vệ được request. Phải kiểm chứng bằng traffic thực tế và telemetry, không chỉ đọc YAML.

## 18. Policy evaluation và thứ tự kết hợp

Nhiều mesh có nhiều loại policy hoặc action. Ví dụ trong Istio có các action như CUSTOM, DENY, ALLOW và AUDIT; semantics và thứ tự đánh giá là một phần contract của phiên bản đang chạy.

Các nguyên tắc chung:

- Explicit DENY phải có ý nghĩa và phạm vi rõ.
- ALLOW policy phải được hiểu theo semantics của engine; không mặc định tất cả rule cộng quyền theo OR nếu chưa kiểm tra.
- CUSTOM/external authorization có thể gọi dịch vụ bên ngoài; cần timeout, fail behavior và observability.
- AUDIT có thể ghi nhận policy match mà không thay đổi quyết định, tùy engine.
- Rule không match, attribute thiếu, proxy không có L7 metadata và lỗi external authz phải có kết quả được định nghĩa.

**Đặc biệt với DENY rule dùng HTTP attributes:** trên một số engine/mode, attribute L7 không tồn tại đối với TCP có thể có semantics gây bất ngờ, ví dụ request TCP bị coi là match điều kiện thiếu. Cần đọc tài liệu đúng phiên bản và test HTTP lẫn TCP trước khi áp dụng DENY policy dùng method/path.

Không viết policy production dựa trên giả định rằng mọi engine dùng cùng một combining algorithm. Lập test cho:
- Chỉ có ALLOW policy.
- Explicit DENY cùng ALLOW.
- Không rule nào match.
- CUSTOM service timeout.
- HTTP và TCP cùng destination.
- Thiếu source principal hoặc JWT claim.
- AUDIT match và không match.

## 19. External authorization service và fail behavior

Một số mesh cho phép gọi external authorization service để ra quyết định động. Điều này hữu ích khi policy cần tra cứu membership, ACL hoặc domain data mà proxy không có sẵn.

Luồng:

~~~mermaid
sequenceDiagram
  participant C as Source workload
  participant P as Source/Destination proxy
  participant E as External authz service
  participant A as Destination app
  C->>P: Request + workload identity
  P->>E: Check identity, operation, attributes
  E-->>P: ALLOW / DENY / ERROR
  alt ALLOW
    P->>A: Forward request
    A-->>C: Response
  else DENY or ERROR
    P-->>C: Reject request
  end
~~~

Cần xác định:

- Timeout ngắn phù hợp latency budget.
- Hành vi khi authz service lỗi: với protected action, thường fail closed.
- Retry có giới hạn, tránh khuếch đại sự cố.
- Cache decision và revision/invalidation nếu external service hỗ trợ.
- Authentication giữa proxy và authz service.
- Input tối thiểu, không gửi secret hoặc toàn bộ body nếu không cần.
- Audit request ID, policy version, decision source và latency.
- Tránh vòng lặp: authz service lại gọi destination qua chính policy đang chờ quyết định.

Không cấu hình fail-open chỉ để giữ availability nếu nó cho phép workload chưa được xác minh gọi action nhạy cảm. Nếu có degraded mode, phải giới hạn action, thời gian và scope theo chính sách được phê duyệt.

## 20. Ingress gateway và identity propagation

Gateway có thể kết thúc TLS hoặc mTLS từ client rồi thiết lập kết nối mới tới workload trong mesh. Khi đó, destination có thể thấy principal của gateway thay vì principal ban đầu của client.

Cần phân biệt:

- **Gateway workload identity:** service gateway đang gọi backend.
- **Original client identity:** người dùng hoặc workload bên ngoài đã kết nối tới gateway.
- **Delegated identity:** danh tính end user được gateway xác minh và truyền tiếp dưới dạng token/context được bảo vệ.

Không mặc định rằng source principal ở backend chính là end user. Nếu cần user-level policy, xác minh JWT hoặc delegation token ở điểm tin cậy và bảo đảm backend biết token được phát hành cho audience phù hợp.

Không tin X-Forwarded-User, X-Authenticated-User, X-Tenant-Id nếu client bên ngoài có thể tự gửi và gateway không xóa/ghi đè bằng giá trị đã xác minh. Gateway cần chuẩn hóa header, bảo vệ đường nội bộ và giới hạn service nào được phép forward context.

## 21. Egress policy và quyền gọi cloud/external services

Workload có thể bị compromise rồi dùng network egress để lấy dữ liệu hoặc gọi API bên ngoài. Egress policy nên xác định workload nào được đi đâu, qua gateway nào, dùng protocol/port nào.

Ví dụ:

~~~text
orders-api:
  allow -> payments-api.svc.cluster.local:8080
  allow -> inventory-api.svc.cluster.local:8080
  deny  -> arbitrary internet destinations

payments-api:
  allow -> approved-payment-provider.example:443
  allow -> ledger-api.svc.cluster.local:8080
  deny  -> all other destinations by default
~~~

Đây là mô tả policy mong muốn, không phải cú pháp áp dụng cho mọi mesh. DNS resolution, SNI/hostname, IP changes, proxy mode và external service registry cần được xử lý đúng.

Mesh egress không thay thế Cloud IAM. Nếu payments-api được phép kết nối cloud storage, Cloud IAM vẫn phải giới hạn bucket/action/KMS; một network allow tới endpoint storage không cấp quyền đọc mọi bucket.

## 22. Quản lý policy as code và rollout

Policy mesh là code cấu hình bảo mật, cần lifecycle tương tự policy ứng dụng:

1. Định nghĩa owner, scope, workload labels, action và mục tiêu.
2. Validate schema/API version, selector, principal, port, path và attribute.
3. Chạy static lint: wildcard, namespace scope quá rộng, rule không thể match, allow quá rộng.
4. Chạy test trong cluster test với identity thật và traffic thật.
5. Review thay đổi quyền, nhất là thêm source principal hoặc mở port/path.
6. Approve digest/version và publish theo môi trường.
7. Canary hoặc rollout từng namespace/workload.
8. Quan sát deny/error/latency và xác nhận đúng workload đã nhận policy.
9. Có rollback và lưu lịch sử quyết định.
10. Audit actor, change ID, policy version và activation time.

Ví dụ manifest GitOps nên có owner và mô tả mục đích trong annotation/metadata theo convention nội bộ. Không để nhiều nhóm chỉnh cùng policy namespace mà không có ownership.

**Policy applied** trong Kubernetes API không luôn có nghĩa proxy đã nhận cấu hình và bắt đầu enforce. Cần kiểm tra trạng thái control plane/proxy sync và chạy smoke test trên data plane.

## 23. Quan sát: log, metric và trace

Để điều tra service mesh authorization, cần phân biệt:

- Connection không thiết lập được do TLS/certificate.
- Authentication thất bại do identity/JWT.
- Authorization DENY do policy.
- External authz timeout/error.
- Request được ALLOW nhưng application từ chối vì user/object policy.
- NetworkPolicy hoặc routing chặn trước khi request đến proxy.

Các metric hữu ích:

~~~text
mesh_authorization_requests_total{destination="payments", decision="deny"}
mesh_authorization_check_duration_seconds
mesh_policy_active_version{namespace="payments"}
mesh_policy_sync_status{proxy="payments-1"}
mesh_mtls_handshake_failures_total
mesh_external_authz_errors_total
~~~

Tên metric minh họa. Tránh đưa user ID, token, full URL query hoặc resource ID có cardinality cao vào metric label.

Audit event nên chứa request/trace ID, source principal đã xác minh, destination workload, action/operation, policy version, decision và reason code an toàn. Không log token thô, private key, certificate private material hoặc body nhạy cảm.

Telemetry cần được bảo vệ: log tập trung có thể trở thành đường rò rỉ tenant hoặc identity nếu ai cũng có thể truy cập. Áp dụng quyền đọc log, retention, masking và audit riêng.

## 24. Kiểm thử service mesh policy

Một bộ test cần có nhiều workload identity:

~~~text
Namespaces:
  orders
  payments
  ledger
  untrusted

Service accounts:
  orders-api
  payments-api
  ledger-writer
  default

Policies:
  orders-api -> payments-api POST /v1/charges ALLOW
  payments-api -> ledger-api POST /v1/entries ALLOW
  all other paths default deny under the selected policy model
~~~

Ma trận kiểm thử:

| Source | Destination/operation | Kỳ vọng |
| --- | --- | --- |
| orders-api | payments-api:8080 POST /v1/charges | ALLOW |
| orders-api | payments-api:8080 GET /v1/admin/keys | DENY |
| frontend | payments-api:8080 POST /v1/charges | DENY |
| payments-api | ledger-api:8080 POST /v1/entries | ALLOW |
| orders-api | ledger-api:8080 POST /v1/entries | DENY |
| default service account | payments-api | DENY |
| Workload không có mTLS identity hợp lệ | Protected service | Authentication failure |
| Principal từ namespace sai | payments-api | DENY |
| Principal đúng, port sai | payments-api | DENY |
| Principal đúng, method sai | Charge endpoint | DENY |
| Principal đúng, path sai | Admin endpoint | DENY |
| JWT hết hạn hoặc sai audience | Endpoint yêu cầu JWT | Authentication failure |
| Workload đúng nhưng end-user thiếu permission | Payment object cụ thể | Application DENY |
| Source header giả mạo | Backend tin workload principal | Không đổi principal đã xác minh |
| Policy selector match workload ngoài dự kiến | Deploy/test labels | Lint/test phát hiện scope quá rộng |
| Policy mới chưa sync đến proxy | Action có minimum version | Không dùng policy cũ vượt contract |
| External authz timeout | Protected action | Fail closed theo policy |
| TCP request đi qua rule HTTP-specific | Destination có TCP traffic | Kết quả theo semantics engine đã xác minh |
| Ingress gateway forward user context | Backend | Chỉ tin identity/token đã xác minh |
| Egress tới host không allowlist | External destination | DENY |
| Workload trong namespace khác cùng label | Destination selector | Không bị áp policy ngoài ý muốn |
| Proxy bị bypass/traffic không đi qua mesh | Protected route | Test phát hiện đường bypass |

### Bất biến cần kiểm tra

~~~text
assert mTLS_identity_is_verified_before_principal_based_allow
assert workload_identity_does_not_imply_end_user_permission
assert only_declared_source_destination_operation_is_allowed
assert namespace_or_tenant_mismatch_never_bypasses_required_guard
assert unknown_or_missing_required_identity_does_not_become_allow
assert external_authz_error_fails_closed_for_protected_actions
assert policy_scope_matches_only_intended_workloads
assert policy_rollout_state_is_observable_and_versioned
assert application_object_authorization_still_runs_after_mesh_allow
~~~

Test qua traffic thật trong cluster test hoặc integration environment. Validate YAML/schema là cần nhưng không chứng minh proxy đã enforce đúng, mTLS đã bật hoặc request không có đường bypass.

## 25. Kiểm thử lỗi và sự cố vận hành

Service mesh policy cần được kiểm tra cả lúc hệ thống không ở trạng thái lý tưởng:

- Certificate hết hạn, rotation chậm hoặc trust bundle không đồng nhất.
- Control plane tạm thời mất kết nối.
- Một proxy chưa nhận policy mới.
- External authz service timeout hoặc trả lỗi sai schema.
- Workload restart và nhận service account/identity khác.
- Sidecar/waypoint không được inject hoặc traffic bypass.
- Label/namespace thay đổi khiến selector match khác dự kiến.
- Region partition hoặc multi-cluster trust bị cấu hình sai.
- Request HTTP/2/gRPC bị phân loại nhầm protocol.
- Policy DENY có condition dùng thuộc tính không tồn tại ở L4.
- Gateway terminate mTLS nhưng backend vẫn tin header identity do client cung cấp.

Mỗi tình huống cần có expected behavior, phạm vi action bị ảnh hưởng, alert, runbook và audit. Không dùng PERMISSIVE, fail-open hoặc wildcard allow làm giải pháp lâu dài cho sự cố certificate/policy nếu nó làm mất bảo đảm security.

## 26. Các nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| “Có mTLS là service đã được phép” | mTLS xác minh identity/kênh; authorization vẫn cần policy |
| “Cùng cluster là trusted” | Workload nội bộ cũng có thể bị compromise hoặc cấu hình sai |
| “Namespace chính là tenant” | Namespace là scope hạ tầng; tenant là quan hệ nghiệp vụ |
| “Service account default là đủ” | Identity dùng chung làm mất khả năng least privilege |
| “Gateway đã auth nên backend không cần policy” | Backend cần xác minh delegation và quyền trên object |
| “UUID hoặc service DNS khó đoán là an toàn” | Biết địa chỉ không phải điều kiện cấp quyền; cần policy |
| “NetworkPolicy thay mesh authorization” | Network reachability và L7/workload identity là lớp khác nhau |
| “Mesh ALLOW nghĩa user có quyền” | Application vẫn phải kiểm tra object, field, tenant và transaction |
| “Policy apply thành công là proxy đã enforce” | Cần xác minh sync/activation ở data plane |
| “External authz lỗi thì cứ allow để giữ availability” | Protected actions thường phải fail closed |
| “Một rule HTTP áp dụng y hệt cho TCP” | Protocol attributes và missing-attribute semantics khác nhau |

## 27. Bài tập thực hành: bảo vệ payments service

Một SaaS chạy Kubernetes với các workload:

~~~text
namespace orders:
  serviceAccount orders-api

namespace payments:
  serviceAccount payments-api

namespace ledger:
  serviceAccount ledger-writer

namespace fraud:
  serviceAccount fraud-scorer
~~~

Yêu cầu:

1. Thiết kế workload identity riêng cho từng service, trust domain và mTLS mode phù hợp.
2. Viết policy chỉ cho orders-api gọi POST /v1/charges ở payments-api.
3. Chỉ cho payments-api gọi POST /v1/entries trên ledger-api.
4. Xác định policy cho fraud-scorer chỉ nhận request đánh giá rủi ro từ payments-api.
5. Phân biệt source principal với JWT/end-user principal được ủy quyền; không tin raw user/tenant headers.
6. Định nghĩa default deny và xác minh semantics ALLOW/DENY/CUSTOM/AUDIT theo phiên bản mesh.
7. Kết hợp NetworkPolicy, Kubernetes RBAC, Cloud IAM và application authorization.
8. Thử request đúng identity nhưng sai port, method, path, tenant, ACL hoặc end-user permission.
9. Mô phỏng certificate expiry, proxy chưa sync policy, external authz timeout và traffic bypass.
10. Bổ sung audit, metric, rollout/canary, version và rollback.

### Checklist trước khi đưa policy vào production

- Mỗi workload nhạy cảm có service account/identity riêng không?
- mTLS và authorization được cấu hình, kiểm tra độc lập không?
- Source principal đến từ certificate/identity đã xác minh hay header do client gửi?
- Policy giới hạn destination, port, protocol, method và path đúng nhu cầu?
- Scope selector/namespace/targetRefs có match chính xác workload dự kiến?
- Default deny và semantics kết hợp rule đã được test trên đúng mesh version?
- HTTP, gRPC, TCP và missing attributes có hành vi được hiểu rõ?
- Ingress, east-west, egress, worker và internal route đều được xem xét?
- Tenant context và end-user delegation được xác minh ở application layer?
- Kubernetes RBAC, NetworkPolicy và Cloud IAM có least privilege?
- Control plane/proxy sync, certificate rotation và external authz errors có alert?
- Policy change có owner, review, version, rollout, audit và rollback?
- Integration test chứng minh không có workload trái phép hoặc đường bypass?

**Ghi nhớ:** **Service mesh policy kiểm soát workload nào được giao tiếp với workload nào và bằng operation nào.** Workload identity và mTLS xác minh nguồn/kênh; authorization policy giới hạn source, destination, port, method, path và context; ứng dụng vẫn kiểm tra quyền của end user trên object, field và transaction. Một thiết kế an toàn cần identity riêng, allowlist/default deny, tenant boundary, policy rollout có kiểm soát, fail closed cho action được bảo vệ, telemetry và kiểm thử traffic thực tế.
