# Service mesh authorization — Phân quyền giữa các microservices tại lớp mạng dịch vụ

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền cần xét **principal, action, resource và context**; xác thực danh tính không đồng nghĩa cấp quyền. Các mô hình RBAC/ABAC và quyền cấp đối tượng, tenant vẫn phải được thực thi tại server ngay cả khi ứng dụng có lớp bảo mật hạ tầng.

Bài **Service mesh authorization**, thuộc chương **Microservices**, giúp người học:

1. Phân biệt service mesh **control plane, data plane, workload identity, mTLS, proxy PEP và authorization policy**.
2. Giải thích vì sao **mTLS xác thực service peer nhưng không tự cấp mọi quyền giao tiếp hoặc quyền nghiệp vụ**.
3. Thiết kế chính sách **default deny, least privilege** theo nguồn/đích, namespace, cổng, phương thức, đường dẫn và môi trường; hiểu sự khác nhau giữa **L4 và L7**.
4. Nhận diện giới hạn của **sidecar/ambient mesh, gateway, JWT, external authorization**, đặc biệt với streaming và các đường bypass.
5. Kết hợp mesh policy với **business PEP/PDP** để kiểm tra user, action, resource thật, tenant và delegated context.
6. Thực hành policy-as-code minh họa, TypeScript/SQL, audit, testing, rollout/revocation và tình huống có lời giải.

## 1. Service mesh authorization là gì?

Một ứng dụng bán hàng có thể đi qua:

~~~text
User An
  -> API Gateway
  -> order-service
        -> inventory-service
        -> payment-service
        -> event-broker
~~~

**Service mesh authorization** là khả năng đánh giá và cưỡng chế **workload/service principal được phép kết nối hoặc gọi service/operation nào** tại lớp dữ liệu mạng dịch vụ, thường do proxy hoặc thành phần mesh data plane thực hiện.

Ví dụ:

~~~text
principal = spiffe://prod.example/ns/commerce/sa/orders
action    = HTTP POST
resource  = inventory-service:8080/internal/reservations
context   = production, mTLS peer identity verified

decision  = PERMIT
~~~

Nhưng cùng service gọi:

~~~text
principal = spiffe://prod.example/ns/commerce/sa/orders
action    = HTTP POST
resource  = payments-service:8080/internal/payments/release

decision  = DENY
~~~

**Workload hợp lệ không đồng nghĩa được gọi mọi method.** Danh tính của service và quyền của service là hai câu hỏi khác nhau.

### 1.1. Những gì mesh có thể và không thể bảo vệ

| Câu hỏi | Mesh có thể xử lý? | Giới hạn |
| --- | --- | --- |
| Workload nguồn là ai? | Có khi xác minh peer identity | Phải có trust chain và workload binding |
| Workload A được gọi workload B? | Có | Đúng với policy nguồn–đích |
| Orders được POST /reservations? | Có nếu thực thi L7 | L4 không biết HTTP path |
| JWT có đúng issuer/audience? | Có thể qua tích hợp xác thực | JWT hợp lệ không tự tạo business permission |
| User An có được sửa invoice-81? | Không tự biết | Backend cần object metadata và grants |
| Order-service có được refund thay An? | Không chỉ với route allow | Cần action/user/tenant, SoD và workflow |
| Một response có field bị cấm? | Không tự biết | Backend phải trả field projection đúng |
| Topic broker có cho consume DLQ? | Không tự đủ | Broker ACL và message authorization riêng |
| Đường trực tiếp tới Pod bị chặn? | Phụ thuộc coverage | Kiểm tra tất cả đường traffic thực |
| Ai được chỉnh mesh policy? | Control plane governance | Kubernetes/IAM/GitOps approvals |

**Mesh bảo vệ ranh giới gọi service; application PEP vẫn phải bảo vệ dữ liệu và tác vụ nghiệp vụ.**

### 1.2. Cùng một service nhưng nhiều tenant

Giả sử order-service xử lý tenant **north** và **south**. User An ở north được đọc **order-81**, nhưng không được xem **order-S99** ở south.

Mesh thấy principal **svc:orders:prod** và có thể cho phép nó kết nối database service. Mesh **không tự biết An đang xem order nào** nếu dữ liệu quyền nằm trong database hay business PDP. Route được cho qua chỉ là **một điều kiện cần**, không phải chứng minh quyền trên object thật.

## 2. Control plane, data plane và PEP

~~~mermaid
flowchart TD
    C["Mesh control plane / policy distribution"] -.-> P1["Proxy for order-service"]
    C -.-> P2["Proxy for inventory-service"]
    C -.-> P3["Proxy for payments-service"]
    O["Order application"] --> P1
    P1 -->|"mTLS"| P2
    P2 --> I["Inventory application"]
    P1 -->|"mTLS"| P3
    P3 --> F["Payments application"]
    I -.-> D["Business PDP / resource store"]
    F -.-> D
~~~

- **Control plane:** quản lý/phân phối trust, identity metadata, policy và traffic configuration.
- **Data plane:** proxy/waypoint hoặc node datapath xử lý lưu lượng thật, thực thi các chính sách hỗ trợ.
- **Application:** logic nghiệp vụ, tải resource/tenant và áp dụng quyền object/action.

| Vai trò | Mesh và microservices |
| --- | --- |
| **PEP** | Inbound proxy/waypoint/gateway chặn/cho request qua |
| **PDP** | Engine policy trong proxy hoặc external authorization service |
| **PIP** | Verified peer, workload registry, namespace, token claims, metadata |
| **PAP** | Policy declarations, review, approval, version/rollout |
| **Application PEP/PDP** | Kiểm user, delegated authority, object, tenant, ABAC, deny rules |
| **Audit** | Ghi quyết định, enforcement và outcome khác nhau |

Một hệ thống không cần mỗi thành phần là một microservice riêng; cần rõ **chốt kiểm tra nào thực sự chặn protected operation**.

### 2.1. Policy đã tồn tại nhưng chưa chắc được thực thi

Nếu traffic có thể đi:

~~~text
Caller -> direct Pod IP / alternate port -> application
~~~

mà bỏ qua proxy/waypoint cần thiết, policy mesh không bảo vệ request đó.

Phải kiểm tra:

- Workload/namespace đã thực sự tham gia mesh chưa?
- Tất cả cổng HTTP, gRPC, debug, metrics, admin, TCP và WebSocket có qua PEP dự định không?
- Direct Pod IP, NodePort, hostNetwork, sidecar exclusion hoặc direct ingress có tạo đường bypass không?
- Có thể tới backend từ một workload chưa tham gia mesh không?
- Cluster khác hoặc legacy client có được áp chính sách khác không?
- PEP có nhận đúng policy revision, không còn snapshot cũ ngoài SLA?

**Bật mesh không tự đồng nghĩa mọi đường tới business service đều được authorize.**

## 3. Workload identity và mTLS

mTLS có thể xác thực peer workload và mã hóa transport. Một service identity có thể được biểu diễn theo SPIFFE:

~~~text
spiffe://prod.example/ns/commerce/sa/orders
spiffe://prod.example/ns/inventory/sa/inventory
spiffe://prod.example/ns/finance/sa/payments
~~~

Danh tính có giá trị chỉ khi đến từ **certificate/SVID hoặc authentication evidence đã được xác minh**, không phải vì request có header tự khai chứa chuỗi SPIFFE.

### 3.1. Ba tầng kiểm tra

~~~text
1. Peer authentication:
   Đây có thực sự là orders workload?

2. Mesh authorization:
   Orders có được gọi inventory POST /reservations?

3. Business authorization:
   Action này có được thực hiện với product-81 ở north
   cho user An và order hợp lệ không?
~~~

**mTLS success ≠ authorization PERMIT**. Cùng một CA hoặc trust domain không có nghĩa mọi service có cùng role.

### 3.2. Strict mTLS không thay allowlist

Một deployment có thể từ chối plaintext connections bằng chế độ strict mTLS. Tuy nhiên peer có certificate hợp lệ từ cùng trust domain vẫn có thể thử gọi các method không dành cho mình.

~~~text
Peer identity valid
  + Destination available
  != Allowed to perform payment.release
~~~

Phải cấp **action/service-specific grants**, không dựa riêng vào TLS, private subnet, service DNS hoặc tên namespace.

### 3.3. Trust domain, rotation, workload attestation

Cần kiểm tra:

1. Trust anchors, chain, identity fields, certificate validity và key usage.
2. Issuer/trust bundle và cross-cluster trust domain federation.
3. Workload/service account nào được phép nhận danh tính nào.
4. Certificate và secret rotation, revocation/expiry, policy propagation.
5. Environment production/staging có bị nhầm trust hay không.
6. Ai có quyền deploy một pod sử dụng ServiceAccount có đặc quyền.
7. Những kết nối đã mở khi policy/credential bị thu hồi sẽ được xử lý thế nào.

**Nếu ai cũng có thể triển khai workload lấy identity của payment-service, mTLS không giữ được tính phân biệt giữa services.** Control-plane access và workload attestation cũng là bề mặt authorization.

## 4. Phân biệt policy L4 và L7

### 4.1. L4 — Cho phép kết nối

Một L4 policy có thể nói:

~~~text
source principal: svc:orders:prod
destination: inventory-service
port: 8080
protocol: TCP
decision: PERMIT
~~~

L4 không tự thấy HTTP method/path, gRPC RPC method, payload hoặc object ID. Nó ngăn kết nối sai đích/cổng nhưng **không phân biệt GET /stock và POST /admin/adjust trên cùng cổng**.

### 4.2. L7 — Cho phép request

Nếu proxy thực sự xử lý HTTP/gRPC, policy có thể dùng:

- Peer workload identity, namespace hoặc service account.
- Destination workload/port.
- HTTP method, path/authority và route đã chuẩn hóa.
- Token đã được xác minh và một số claims theo cấu hình.
- Điều kiện khác do gateway/PDP cung cấp.

~~~text
ALLOW from orders to inventory-service
  POST /internal/reservations

DENY from orders to payments-service
  POST /internal/payments/release
~~~

**Cho qua một path không có nghĩa tự cấp quyền trên object trong path/body.** Backend vẫn phải kiểm tra resource thật và tenant.

### 4.3. Khi L7 không áp dụng như kỳ vọng

| Protocol/đường | Điều cần lưu ý |
| --- | --- |
| TCP custom | Mesh có thể chỉ chặn ở L4 |
| TLS end-to-end không được proxy giải mã | Proxy có thể không đọc được URI/method |
| gRPC streaming | Quyền mở stream khác quyền trên từng message |
| WebSocket | Upgrade được allow không tự cho mọi frame về sau |
| HTTP path rewrite/canonicalization | Proxy và backend có thể diễn giải URI khác nhau |
| Database protocol | Quyền kết nối không cho mọi SQL query |
| Broker message traffic | Mesh connection policy không thay topic/consumer group ACL |

**L4 bảo vệ kết nối; L7 bảo vệ request; application PEP bảo vệ hành động nghiệp vụ**.

### 4.4. Long-lived streams và revocation

Nếu stream mở khi policy còn PERMIT, sau đó policy bị thu hồi, proxy có thể không reauthorize từng message tùy giao thức và triển khai. Không hứa revoke tức thì cho bytes tiếp theo nếu hệ thống chỉ kiểm tra lúc thiết lập connection. Với nghiệp vụ nhạy cảm, backend cần per-message authorization hoặc cơ chế cắt stream/reconnect theo consistency contract.

## 5. Kiến trúc sidecar và ambient: kiểm tra PEP ở đâu?

Mesh không phải một kiến trúc duy nhất. Các triển khai có thể dùng **sidecar proxy cạnh application**, proxy tại node, waypoint trung gian hoặc gateway ở service boundary.

### 5.1. Sidecar mode

Một mô hình thường gặp:

~~~text
orders container -> local sidecar proxy
     -> encrypted connection
     -> inventory sidecar proxy -> inventory container
~~~

**Ưu điểm của mô hình:** proxy có thể quan sát inbound/outbound traffic theo cấu hình và áp các rule L4/L7. Nhưng ranh giới phụ thuộc intercept, listener, port exclusions, network setup và quyền của workload.

Cần kiểm tra:

- Sidecar có được inject và ready trước khi application nhận traffic?
- Pod không có sidecar có gọi tới service đang yêu cầu mTLS hay không?
- Application có lắng nghe một cổng không nằm trong intercept?
- Pod đặc quyền, hostNetwork hoặc custom routing có bypass proxy?
- L4/L7 enforcement gắn ở **inbound sidecar đích** hay chỉ outbound proxy nguồn?
- Nếu outbound proxy nguồn bị bỏ qua, inbound destination có chặn được không?

**Chỉ dựa vào outbound policy ở source dễ bị bypass** nếu source bị chiếm quyền, thay route hoặc gọi đích khác. Authorization tại **destination ingress** thường là nơi quan trọng để bảo vệ đích.

### 5.2. Ambient mode: ztunnel và waypoint

Trong mô hình **Istio ambient** (một triển khai cụ thể), có hai khái niệm đáng phân biệt:

- **ztunnel** cung cấp khả năng mạng zero-trust ở **L4** cho workloads đã tham gia ambient.
- **waypoint proxy** bổ sung xử lý **L7** cho traffic/resource đã được cấu hình sử dụng waypoint.

~~~mermaid
flowchart LR
    A["orders workload"] --> Z1["ztunnel L4"]
    Z1 --> Z2["ztunnel L4"]
    Z2 --> W["Waypoint L7 where configured"]
    W --> B["inventory workload"]
~~~

Sơ đồ là mô hình khái niệm, không mô tả mọi hop/tùy chọn định tuyến. Điều cần nhớ:

**Một policy HTTP method/path cần L7 enforcement tương ứng. Nếu traffic chỉ đi qua ztunnel L4, không được giả định phương thức GET/POST và URI path đã được kiểm soát.**

Cần kiểm tra workload/service có thật sự đi qua waypoint, namespace/service attachment và cách policy được ràng buộc với đối tượng áp dụng. Không tự lấy một cấu hình sidecar L7 rồi cho rằng có cùng hiệu lực trong ambient.

### 5.3. Hướng xử lý traffic không đồng nhất

| Hướng | Vấn đề quyền |
| --- | --- |
| Ingress từ ngoài cluster | Gateway xác thực caller và giới hạn route; backend vẫn kiểm business |
| East-west giữa workloads | Peer identity + source→destination authorization |
| Egress ra dịch vụ bên ngoài | Kiểm destination/allowlist; không coi DNS name là bằng chứng bảo mật |
| Cross-cluster / multi-network | Trust domain, identity federation và policy ở hai đầu |
| Service → database | L4/network policy cộng DB role/RLS và nghiệp vụ |
| Service → broker | L4 mesh policy cộng broker topic ACL, group, event provenance |
| External auth service | Cần riêng identity, rate, timeout và failure mode |

### 5.4. Những giả định cần xác minh bằng test

Một team nói: “Chúng tôi có AuthorizationPolicy nên không ai gọi được API trái quyền.” Hỏi lại:

1. Policy nhắm đúng **namespace/workload hoặc Gateway/waypoint** chưa?
2. Source principal có được xác thực bằng mTLS không?
3. Đường thực sự đi qua đúng PEP không?
4. Policy kiểm L4 hay L7?
5. Có allow policy khác tạo PERMIT cho cùng request không?
6. Admin/debug port khác có bypass không?
7. Route gRPC/HTTP/stream được parse đúng không?
8. Lỗi khi external PDP unavailable có fail closed?
9. Direct traffic từ workload không tham gia mesh được xử lý ra sao?
10. API backend có kiểm quyền cấp user/object/tenant không?

## 6. Thiết kế least-privilege mesh policy

Giả sử:

~~~text
namespace commerce:
  orders workload (SA orders)
  gateway workload (SA api-gateway)

namespace inventory:
  inventory workload (SA inventory)

namespace finance:
  payments workload (SA payments)
~~~

Yêu cầu:

- **orders** được gọi **inventory** với action reserve cụ thể.
- **gateway** chỉ được gọi public API của orders, không gọi database/admin endpoints.
- **orders** không được gọi **payments.release**.
- **analytics** không được trực tiếp gọi **finance admin API**.
- **security audit service** có thể được xem audit metadata, không có quyền chuyển tiền.
- Workload của staging không có quyền gọi production.
- Chính sách không tin source namespace từ raw header.

### 6.1. Tách nguồn, đích, action và context

~~~text
Policy P:
  source = verified SPIFFE orders identity
  destination = inventory workload
  operation = POST /internal/reservations
  context = production, correct port/protocol
  effect = ALLOW
~~~

Không dùng chỉ:

~~~text
Allow all sources in commerce namespace
to all workloads in inventory namespace
for all ports and operations.
~~~

nếu chỉ duy nhất orders cần quyền reserve. Namespace-wide grant có thể tiện quản trị nhưng tăng blast radius khi một workload mới được triển khai vào namespace đó.

### 6.2. Default deny và cách xử lý allow rules

Mô hình khuyến nghị:

1. Xác định resource/workloads cần bảo vệ.
2. Thiết lập **default deny** đúng scope.
3. Cấp từng allow rule cho các caller/action thực sự cần.
4. Tách exception được phê duyệt, có expiry và audit.
5. Test request hợp lệ và tất cả đường DENY.
6. Kiểm tra effective policies sau merge, rollout, restart, thay label và mesh upgrade.

**Không xem một rule riêng lẻ là toàn bộ effective authorization**. Có thể tồn tại nhiều policies nhắm cùng workload và các rule được kết hợp theo semantics sản phẩm.

### 6.3. Policy combination và mandatory deny

Trong một số hệ thống như Istio, có những action policy **ALLOW, DENY, CUSTOM** và thứ tự/semantics kết hợp được định nghĩa bởi implementation. Các rule khác nhau có thể đóng góp vào quyết định cuối cùng.

Nguyên tắc ứng dụng cần tuân thủ:

~~~text
An intended DENY must not be bypassed by another broad ALLOW.
No applicable valid grant must not become success.
If attributes required for authorization are unknown,
protected action must not execute.
~~~

Không tự giả định chung rằng mọi policy engine đều dùng deny-overrides, first-match hay permit-overrides. Phải hiểu chính xác semantics của mesh đang vận hành, kể cả selector, targetRefs, namespaces và root scope.

### 6.4. Lưu ý method/path matching

Một allow path chỉ đáng tin nếu proxy và application hiểu cùng một request:

- Path normalization, double slash, encoded slash và dot-segments.
- Prefix matching so với exact path matching.
- HTTP methods/HEAD, case, route rewrite và gRPC paths.
- Host/authority, port và path khi đi qua gateway.
- Request method sau khi chuyển từ HTTP→gRPC hoặc HTTP→TCP.
- WebSockets và streaming messages sau khi thiết lập connection.

**Phải test đường thật với raw HTTP requests**, không suy từ việc UI ẩn một nút.

### 6.5. Health, readiness, metrics và administration

Một default-deny rollout có thể làm health checks, readiness hoặc telemetry ngừng hoạt động. Cách sửa an toàn là **allow các probe và monitoring principals cụ thể**, không mở wildcard tất cả ports.

Tương tự, debug/admin endpoints nên có listener/port/identity riêng hoặc không tiếp xúc mạng sản phẩm. Tránh ghép **/health** và **/admin/delete** vào cùng một broad public access policy.

## 7. Istio AuthorizationPolicy minh họa

Đây là ví dụ cấu hình **theo họ tài nguyên Istio trên Kubernetes** để minh họa scope và review policy. Cần đối chiếu với **phiên bản Istio, cách chọn workload, sidecar/ambient mode, Gateway API targetRefs và security policy hiện hành** trước khi triển khai. Các ví dụ nhắm **sidecar inbound workload**; không tự bảo đảm policy được áp dụng tương tự trong mọi ambient topology.

### 7.1. Chọn workload đích và default deny

Namespace **inventory** có workload label **app: inventory**:

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: inventory-default-deny
  namespace: inventory
spec:
  selector:
    matchLabels:
      app: inventory
  action: ALLOW
  # Không có rules: không allow request nào tới
  # workload được chọn theo semantics AuthorizationPolicy.
~~~

**Không có rules ở ALLOW policy** trong Istio thể hiện không có lời gọi nào được allow bởi policy này. Tuy nhiên phải xét **tất cả ALLOW/CUSTOM/DENY policies khác** cùng áp dụng, không diễn giải riêng policy này như phép phủ định tuyệt đối trước mọi allow khác.

### 7.2. Cho orders gọi đúng method/path

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: inventory-allow-orders-reserve
  namespace: inventory
spec:
  selector:
    matchLabels:
      app: inventory
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/orders"
      to:
        - operation:
            ports:
              - "8080"
            methods:
              - "POST"
            paths:
              - "/internal/reservations"
~~~

Điều này minh họa **mesh PERMIT chỉ đối với caller identity và route đã chỉ định**. Principal string và trust domain **cluster.local** là ví dụ thường gặp, nhưng deployment có thể sử dụng trust domain hoặc chính sách federation khác. Xác minh tên principal thực bằng nguồn identity đáng tin.

**Những điểm cần chú ý:**

- Workload phải có label **app: inventory** thật và endpoint đi qua PEP.
- Principal phải được xác thực bằng mTLS, không phải raw header.
- Exact path/method chỉ là lớp kiểm gọi route. Backend vẫn phải xét tenant, stock object, user context, quantity và business policy.
- Một **ALLOW** khác nhắm workload với quyền rộng có thể mở thêm những request không nằm trong rule này.
- Kết nối đến **port khác** cần được phân loại và test riêng.
- Sidecar and ambient **khác nhau** về khả năng enforcement L7; không áp policy path mà thiếu L7 PEP đúng chỗ.

### 7.3. Explicit deny một action nhạy cảm

Ví dụ policy DENY theo **method/path** trên workload payments:

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-deny-orders-release
  namespace: finance
spec:
  selector:
    matchLabels:
      app: payments
  action: DENY
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/commerce/sa/orders"
      to:
        - operation:
            ports:
              - "8080"
            methods:
              - "POST"
            paths:
              - "/internal/payments/release"
~~~

Khi rule **DENY** khớp request, proxy phải chặn theo semantics. Nhưng nếu payload gRPC có cùng nghiệp vụ trong path khác, hoặc endpoint version cũ còn mở, policy này không tự bảo vệ đường đó.

### 7.4. Những giới hạn không thể bỏ qua

- Trong Istio, **DENY rules** với attributes L7 trên traffic **TCP** có thể có semantics thiếu thuộc tính khác HTTP, và vô tình chặn theo phạm vi rộng nếu viết rule không đủ rõ. Giới hạn **ports** và test chính protocol thực.
- Không dùng **request.headers["x-service-name"]** chưa xác thực thay source.principal.
- Không dùng wildcard principal/namespace không review khi security goal là service-specific.
- Không cho admin policy chỉ vì người quản trị có quyền deploy ứng dụng.
- Cần test sau policy rollout vì **label/selector change** có thể làm rule ngừng áp dụng.
- Nếu dùng ambient, phải kiểm tra **waypoint policy attachment** và ztunnel enforcement tương ứng thay vì chuyển nguyên sidecar policy rồi kết luận path đã được chặn.

## 8. Lớp JWT/user authentication trong mesh

Một mesh có thể xác minh JWT bằng gateway/proxy nếu cấu hình request authentication phù hợp, nhưng cần phân biệt:

~~~text
JWT is structurally and cryptographically valid
  != JWT authorizes this service operation
  != user can access document-81 in north
~~~

Một JWT hợp lệ có thể thuộc audience API khác, issuer khác policy hoặc subject không có quyền trên object.

### 8.1. RequestAuthentication và AuthorizationPolicy không giống nhau

Trong hệ sinh thái Istio, **RequestAuthentication** có thể quy định cách xác minh JWT (issuer, JWKS và ngữ cảnh liên quan), còn **AuthorizationPolicy** mới xét quyền theo source/request principal/claims và operation khi các thuộc tính được sử dụng.

Điểm cần hiểu: cấu hình JWT authentication **không mặc nhiên yêu cầu tất cả requests phải gửi token** nếu không có rule authorization/challenge tương ứng. Cần test **thiếu token**, **token sai**, **token đúng nhưng thiếu scope**, **anonymous access** và chính sách buộc xác thực thực tế.

### 8.2. Hai identity vẫn phải giữ rõ

Với API gọi thay user:

~~~text
peer service = spiffe://prod.example/ns/commerce/sa/orders
end-user     = user:an
action       = inventory.reserve
resource     = product-81
tenant       = north
~~~

Mesh có thể xác minh caller peer và, nếu được cấu hình, một user token. Application cần kiểm **service permission và user/delegation permission trên resource thật**. Không lấy **X-User-Id** do caller tự gửi làm user đã xác thực.

### 8.3. Truyền token qua nhiều hop

Tránh gửi nguyên một bearer token dành cho **api-gateway** sang **payment-service** nếu audience/scope không phù hợp. Có thể dùng token exchange hoặc delegated token với:

- Issuer, audience, expiry/nbf, token type và signature đúng.
- Calling service binding và actor identity được chứng minh.
- Scope/action, tenant/object scope hẹp.
- Chính sách revocation, freshness và replay controls.
- Audit không ghi raw token.

**Mesh peer identity và business actor identity phải tách biệt nhưng gắn kết bằng một trust contract.**

## 9. External authorization: khi mesh hỏi PDP ngoài proxy

Một số service mesh/proxy có thể tích hợp **external authorization** như Envoy ext_authz, policy gateway hoặc hệ thống PDP/OPA riêng.

~~~mermaid
sequenceDiagram
    participant C as Caller orders workload
    participant M as Destination mesh PEP
    participant A as External authorization service
    participant S as Inventory application
    participant D as Business PDP / DB
    C->>M: POST /internal/reservations
    M->>M: Verify mTLS peer and request properties
    M->>A: Authz check (trusted caller/action/route)
    A-->>M: ALLOW or DENY or error
    alt Allowed by mesh policy
        M->>S: Forward authorized request
        S->>D: Check delegated user, tenant and stock
        D-->>S: Business PERMIT/DENY
        S-->>C: Actual business result
    else Denied or invalid decision
        M-->>C: Blocked response
    end
~~~

External PDP có thể xét:

- Workload identity, target service, port/method/path.
- Authenticated token claims/audience theo trusted configuration.
- Policy/version, environment, namespace, time constraints.
- Approved source→destination relationships.
- Một phần business context nếu có dữ liệu đáng tin và hiệu năng cho phép.

**External authorization không tự tốt hơn local policy.** Nó bổ sung phụ thuộc mạng, độ trễ, lỗi availability, dữ liệu PIP và nguy cơ một allow response quá rộng.

### 9.1. Failure mode là quyết định bảo mật

Khi auth service timeout:

~~~text
Option unsafe:
  PDP unavailable -> proxy forwards request -> backend runs

Safe default for protected action:
  PDP unavailable -> proxy does not PERMIT
  -> 5xx/permission response according to contract
  -> audit dependency failure
~~~

Một số proxy có cấu hình **failure_mode_allow** hoặc tương đương. Với protected actions, phải tránh cấu hình fail-open chỉ vì muốn giảm ảnh hưởng khi PDP lỗi. Nếu business có ngoại lệ break-glass, nó phải là workflow riêng có approval, actor/scope/expiry và audit; không phải “PDP timeout thì allow”.

### 9.2. External PDP là tài nguyên cũng phải bảo vệ

Auth service cần:

- Identity, mTLS và policy cho **ai được gọi checker**.
- Chỉ tin request metadata từ PEP đã xác thực, không để attacker gọi trực tiếp và tự khai principal.
- Timeout, queue/backpressure, scaling, health, circuit breaker **không làm mở quyền**.
- Data minimization: không gửi raw secrets hay toàn bộ private body trừ khi có chính sách và bảo vệ tương ứng.
- Policy bundle/versioning, cache freshness và audit.
- Phân biệt **DENY**, **NOT_APPLICABLE**, **INDETERMINATE** với dependency error.
- Không cấp phép dựa vào content/header do client giả khi thuộc tính đó cần trust.

### 9.3. Kiểm tra request body và giới hạn của ext_authz

Một proxy/PDP có thể chỉ thấy method, path, selected headers và một phần body được cấu hình chuyển tiếp. Khi authorization phụ thuộc **invoiceId trong JSON body**, full object metadata, workflow state hoặc field-level edit, tốt hơn backend PEP có quyền truy cập business data thực hiện quyết định.

Nếu cấu hình body buffering ở external auth, cần hiểu giới hạn kích thước, streaming, content types, parsing ambiguity, nested JSON, multipart và body mutation. Không coi “PDP đã xem một đoạn body” là đủ cho mọi business action.

### 9.4. Không tin một ALLOW vĩnh viễn

External PDP cache có thể trả PERMIT cũ sau khi grant thay đổi. Cần key hoặc revalidation theo:

~~~text
source workload principal + destination service
+ action/method/path + validated token/delegation context
+ policyVersion + relevant tenant/object context
+ credential state + revocation epoch
~~~

**TTL không tự tạo bảo đảm thu hồi tức thì.** Với payment/role/admin actions cần xác định freshness/consistency SLA và, khi phù hợp, re-check tại business commit.

## 10. Mesh authorization và business/object authorization

Giả sử mesh cho phép **orders** gọi **inventory**:

~~~text
Service peer identity: svc:orders:prod
Mesh action: HTTP POST /internal/reservations
Mesh result: PERMIT
~~~

Request body:

~~~json
{
  "stockItemId": "stock-S91",
  "tenantId": "north",
  "quantity": 2,
  "userId": "usr-an",
  "authorized": true
}
~~~

Stock-S91 thực thuộc tenant **south**. Backend không được tin **tenantId, userId, authorized** do caller tự khai, dù caller là một service đã được mesh xác thực.

**Kiểm tra tiếp ở business PEP:**

1. Service identity đã xác thực có action **inventory.reserve** không?
2. User actor/delegation (nếu cần) có quyền trên order/stock này không?
3. StockItem thực thuộc tenant nào từ database?
4. Resource state, quantity và classification có phù hợp?
5. Có explicit deny, SoD, fraud hold hoặc approval workflow không?
6. Mutation có chống race/TOCTOU và idempotency đúng không?
7. Có audit actor/service/action/resource/outcome không?

### 10.1. Tránh “mesh check một lần, backend trust all”

Sai:

~~~typescript
// SAI: coi request đã qua mesh là được thao tác mọi object.
async function reserve(req: Request) {
  return db.stock.update({
    where: { id: req.body.stockItemId },
    data: { available: { decrement: req.body.quantity } }
  });
}
~~~

Ngay cả khi route chỉ cho orders-service gọi, code vẫn có thể bị lợi dụng để thao tác object của tenant khác qua service có quyền gọi route.

### 10.2. “Service này chỉ gọi nội bộ” không phải lý do bỏ kiểm tra

Một service có thể bị compromise, chứa SSRF, mass assignment, injection, config drift hoặc nhận job/message không tin cậy. Quyền mesh chỉ nói **đường gọi giữa workloads đã được cho phép**, không xác minh toàn bộ intent của user và tác vụ.

Một service được phép gọi payment intent không tự được quyền **release payment**, **đổi beneficiary**, **xóa audit** hoặc **tạo IAM role**. Những action có rủi ro khác nhau cần permission riêng ở application PEP.

### 10.3. Multi-tenant service cần tách actor khỏi workload

Một service **orders-prod** phục vụ cả north/south, nên mesh source principal giống nhau giữa requests của hai tenant. Để tránh BOLA/IDOR:

~~~text
workload service = svc:orders:prod
business actor   = user:an (verified)
action           = order.read
resource         = order-S99 (real tenant south)
trusted tenant   = north (from actor session/delegation)

Result: DENY unless a separate approved cross-tenant grant exists.
~~~

Một HTTP header **X-Tenant-Id: north** do upstream chưa được xác minh không tự chứng minh resource thuộc north. Backend cần **tenant của resource thật** và quyền actor.

### 10.4. Chuyển quyền qua nhiều hops

~~~text
An -> gateway -> orders -> inventory -> payments
~~~

Với mỗi hop:

- Mesh xác minh **calling workload** và cho phép route cụ thể.
- End-user token hoặc delegated context có **issuer, audience, action, tenant, expiry và integrity**.
- Service đích không suy “orders được mesh allow nên An được approve payment”.
- Downstream không chấp nhận user-role header tự khai.
- Không forward một token audience=orders-api sang mọi service mà không token exchange/consent phù hợp.
- Audit giữ được **real actor**, calling workload, effective subject và transaction outcome.

## 11. TypeScript: kết hợp trusted mesh peer và business PDP

Code sau là **mô hình server-side PEP**, không phải implementation cụ thể của Envoy/Istio. Backend phải được chạy sau một **authenticated trusted mesh ingress**, hoặc tự xác minh peer/token. Nó không thể tin một HTTP header **X-Service-Name** đến từ internet.

### 11.1. Kiểu dữ liệu và trusted adapters

~~~typescript
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type VerifiedPeer = {
  workloadPrincipalId: string;
  trustDomain: string;
  environment: "prod" | "staging";
  authenticated: boolean;
};

type VerifiedUserDelegation = {
  actorUserId: string;
  callerWorkloadPrincipalId: string;
  action: "inventory.reserve";
  tenantId: string;
  expiresAtMs: number;
  delegationId: string;
};

type StockMetadata = {
  id: string;
  tenantId: string;
  productId: string;
  version: number;
  active: boolean;
  availableUnits: number;
};

type ReservationOutcome =
  | { state: "committed"; reservationId: string }
  | { state: "conflict" };

interface TrustedMeshPeerContext {
  // Chỉ đọc identity từ verified proxy connection metadata,
  // hoặc một cơ chế chứng minh caller được thiết kế đúng.
  getAuthenticatedPeer(): Promise<VerifiedPeer | null>;
}

interface TrustedDelegationVerifier {
  // Verify issuer, signature/introspection, audience, expiry,
  // caller binding, action và tenant scope.
  verifyForInventory(
    delegationToken: string,
    peer: VerifiedPeer
  ): Promise<VerifiedUserDelegation | null>;
}

interface TrustedStockStore {
  loadStock(id: string): Promise<StockMetadata | null>;

  reserveConditional(args: {
    id: string;
    tenantId: string;
    expectedVersion: number;
    quantity: number;
    initiatedByUserId: string;
    callerWorkloadId: string;
    delegationId: string;
  }): Promise<ReservationOutcome>;
}

interface TrustedAuthorization {
  checkService(
    peer: VerifiedPeer,
    action: "inventory.reserve",
    stock: StockMetadata
  ): Promise<Decision>;

  checkDelegatedUser(
    delegated: VerifiedUserDelegation,
    action: "inventory.reserve",
    stock: StockMetadata
  ): Promise<Decision>;
}

type ReserveResponse =
  | { status: "committed"; id: string }
  | { status: "unauthenticated" }
  | { status: "forbidden" }
  | { status: "conflict" }
  | { status: "unavailable" };
~~~

Chữ **Verified/Trusted** trong TypeScript chỉ diễn tả hợp đồng giữa components. **Nó không chứng minh metadata runtime đã xác thực**. Adapter phải thực hiện xác minh thực sự và không lấy identity từ raw client headers.

### 11.2. PEP backend

~~~typescript
async function reserveStockFromAuthorizedService(
  requestedStockId: string,
  requestedQuantity: unknown,
  delegationToken: string,
  peerSource: TrustedMeshPeerContext,
  verifyDelegation: TrustedDelegationVerifier,
  stockStore: TrustedStockStore,
  pdp: TrustedAuthorization,
  nowMs: () => number
): Promise<ReserveResponse> {
  if (
    typeof requestedQuantity !== "number" ||
    !Number.isInteger(requestedQuantity) ||
    requestedQuantity < 1 ||
    requestedQuantity > 100
  ) {
    return { status: "forbidden" }; // Simplified validation mapping.
  }

  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedStockId)) {
    return { status: "forbidden" };
  }

  const peer = await peerSource.getAuthenticatedPeer();
  if (!peer?.authenticated || peer.environment !== "prod") {
    return { status: "unauthenticated" };
  }

  const delegated = await verifyDelegation.verifyForInventory(
    delegationToken, peer
  );
  if (!delegated) return { status: "forbidden" };

  if (
    delegated.callerWorkloadPrincipalId !== peer.workloadPrincipalId ||
    delegated.action !== "inventory.reserve" ||
    nowMs() >= delegated.expiresAtMs
  ) {
    return { status: "forbidden" };
  }

  const stock = await stockStore.loadStock(requestedStockId);
  if (!stock?.active || stock.tenantId !== delegated.tenantId) {
    return { status: "forbidden" };
  }

  const servicePermission = await pdp.checkService(
    peer, "inventory.reserve", stock
  );
  if (servicePermission === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (servicePermission !== "PERMIT") {
    return { status: "forbidden" };
  }

  const actorPermission = await pdp.checkDelegatedUser(
    delegated, "inventory.reserve", stock
  );
  if (actorPermission === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (actorPermission !== "PERMIT") {
    return { status: "forbidden" };
  }

  const result = await stockStore.reserveConditional({
    id: stock.id,
    tenantId: stock.tenantId,
    expectedVersion: stock.version,
    quantity: requestedQuantity,
    initiatedByUserId: delegated.actorUserId,
    callerWorkloadId: peer.workloadPrincipalId,
    delegationId: delegated.delegationId
  });

  if (result.state !== "committed") {
    return { status: "conflict" };
  }

  return { status: "committed", id: result.reservationId };
}
~~~

### 11.3. Đọc đúng ý nghĩa của ví dụ

- **Mesh PEP** phải chặn route trước khi backend nhận request không hợp lệ.
- **Backend** còn kiểm peer/delegation và **cả hai** service + user permissions trên resource thật.
- Stock tenant đến từ database, không phải client body.
- Decision **DENY, NOT_APPLICABLE hoặc INDETERMINATE** không dẫn tới mutation.
- **reserveConditional** phải enforce ID + tenant + expectedVersion + quantity trong transaction.
- Một user có grant không thể thay thế service grant; service có grant không thể thay thế user grant.
- Không xuất raw stock object hoặc PIP metadata cho caller ngoài quyền.

### 11.4. Các giới hạn để hoàn thiện trong production

1. **Mesh metadata provenance:** adapter phải chứng minh caller không thể tự tạo peer identity bằng request header. Nếu proxy gửi signed/trusted context, chặn đường backend bypass.
2. **Delegation verifier:** phải verify signature hoặc introspection, issuer, audience=inventory-api, expiry/nbf, token type, caller binding, allowed actions và tenant. Code này chỉ gọi interface.
3. **Protected operation:** handler chỉ hỗ trợ luồng có user delegation. Scheduled job không có user cần **system-purpose policy và endpoint khác**, không bịa user.
4. **Validation:** Quantity cần có schema, quota, object state và price/order constraints đầy đủ. Ví dụ trả forbidden cho malformed input là đơn giản hóa, API production có thể trả 400.
5. **Audit:** Phải ghi verified peer, delegated user, action, stock tenant, decision, enforcement và committed/conflict outcome. Code chưa tích hợp audit adapter để tập trung minh họa phép kiểm.
6. **Error handling:** Store/PDP/identity exceptions phải được xử lý bởi global handler fail closed; không catch rồi return success.
7. **Token/policy freshness:** Principal active, token revoke, group membership và grant revision không tự phản ánh qua peer.identity string.
8. **TOCTOU:** Stock.version chống một phần write race, không tự xử lý grant thu hồi ở nguồn policy ngoài database.
9. **Idempotency:** Retry có thể lặp reserve nếu lần đầu đã commit nhưng response mất. Cần idempotency key phù hợp.
10. **Role separation:** Service identity không được tự có quyền adjustment/delete hoặc IAM grant chỉ vì nó đã được gọi reserve.
11. **Field-level permission:** Nếu trả dữ liệu, phải dùng projection có allowlist fields.
12. **Policy combining:** Khi có explicit deny/ABAC/SoD, PDP phải thực thi đúng, không chỉ dùng một lookup service role.
13. **Cross-tenant sharing:** Nếu hệ thống có grant chia sẻ hợp lệ, tránh hard-code tenant equality làm quy tắc duy nhất; phải dựa trên policy có thẩm quyền.
14. **Mesh coverage:** Một handler đúng không chứng minh proxy route đã được bảo vệ; test cả hai lớp.

## 12. SQL: scope dữ liệu không được thay bằng quyền kết nối mesh

Một inventory service có thể nhận kết nối từ workload đã mesh-authorized, nhưng câu query:

~~~sql
-- SAI nếu đứng một mình.
SELECT *
FROM stock_items
WHERE id = $1;
~~~

không bảo vệ tenant/object.

### 12.1. Schema minh họa

~~~text
stock_items(id, tenant_id, product_id, version, available_units, active)
service_grants(service_id, tenant_id, action, active, expires_at)
user_memberships(user_id, tenant_id, active)
user_stock_grants(user_id, stock_item_id, action, active)
~~~

### 12.2. Query ràng buộc service grant trên stock tenant thật

~~~sql
-- $1 = verified mesh service identity
-- $2 = stock ID client yêu cầu
-- $3 = verified delegated tenant ID
SELECT s.id, s.tenant_id, s.version, s.available_units
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND s.active = TRUE
  AND EXISTS (
    SELECT 1
    FROM service_grants AS g
    WHERE g.service_id = $1
      AND g.tenant_id = s.tenant_id
      AND g.action = 'inventory.reserve'
      AND g.active = TRUE
      AND (
        g.expires_at IS NULL
        OR g.expires_at > CURRENT_TIMESTAMP
      )
  );
~~~

**Không có row** có thể nghĩa là không tồn tại, ngoài tenant hoặc không có grant; nếu policy che giấu existence, API có thể trả cùng 404 public. Nhưng DB timeout/error không được biến thành “resource không tồn tại” hay ALLOW.

### 12.3. Kiểm tra delegated user grant (mô hình giản lược)

~~~sql
-- $1 = verified user ID, $2 = stock ID, $3 = verified tenant ID.
SELECT 1
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND EXISTS (
    SELECT 1
    FROM user_memberships AS m
    WHERE m.user_id = $1
      AND m.tenant_id = s.tenant_id
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1
    FROM user_stock_grants AS g
    WHERE g.user_id = $1
      AND g.stock_item_id = s.id
      AND g.action = 'inventory.reserve'
      AND g.active = TRUE
  );
~~~

Hai SQL queries chỉ minh họa direct grants; chưa diễn tả role hierarchy, ABAC, ReBAC, explicit DENY, fraud, approval, delegation integrity hoặc consistency. Không dùng như PDP hoàn chỉnh.

### 12.4. Conditional UPDATE và commit outcome

~~~sql
-- $1 = stock ID, $2 = verified tenant, $3 = expected version,
-- $4 = validated positive integer quantity.
-- PEP/PDP đã cấp PERMIT; transaction cần đúng consistency model.
UPDATE stock_items AS s
SET available_units = s.available_units - $4,
    version = s.version + 1
WHERE s.id = $1
  AND s.tenant_id = $2
  AND s.active = TRUE
  AND s.version = $3
  AND s.available_units >= $4
RETURNING s.id, s.version, s.available_units;
~~~

Cần đúng **một row** được cập nhật và transaction commit mới báo thành công. Resource version không tự chặn user/service grant bị revoke giữa PDP check và commit nếu grants ở datastore khác; cần policy freshness và cơ chế đồng bộ phù hợp.

### 12.5. RLS là defense in depth

PostgreSQL RLS có thể giới hạn row theo application context đáng tin; nó **không tự biết** user/workload nếu mọi calls dùng chung DB root hoặc context tenant do client tùy ý đặt.

Tách database roles theo service và bảo vệ session tenant context, table owner/bypass-RLS roles và transaction boundaries. **Mesh cho phép kết nối DB không bao gồm quyền SELECT/UPDATE mọi bảng hoặc row**.

## 13. Những đường bypass service mesh authorization thường bị bỏ sót

Một policy chỉ an toàn nếu toàn bộ protected traffic qua đúng enforcement point. Các rủi ro được chia thành **coverage, identity, policy matching và backend business bypass**.

### 13.1. Workload chưa tham gia mesh

Ví dụ:

~~~text
orders-with-sidecar -> inventory-with-sidecar: DENY khi trái rule
legacy-worker-no-sidecar -> inventory: ??? 
~~~

Nếu inventory cho phép plaintext traffic hoặc có cổng bypass, legacy-worker có thể đi vào ứng dụng mà không có mesh authz intended.

Cần kiểm tra:

- Mesh enrollment/injection hoặc ambient enrollment theo namespace/workload.
- Inbound mTLS mode và sự khác nhau giữa legacy/modern clients.
- Đường direct Pod IP, service address, NodePort, LoadBalancer, port-forward và debug listener.
- Trường hợp workload mới deployment chưa có proxy nhưng đã ready.
- Endpoint quản trị có bị expose bằng network path khác không.
- Pod hostNetwork/privileged, custom CNI, iptables redirection exclusions và sidecar bypass theo topology.

**Không kết luận “sidecar luôn bảo vệ port đó” mà không có kiểm thử từ một client thực sự không được phép.**

### 13.2. Chỉ đặt policy ở nguồn

Giả sử orders sidecar có outbound DENY payments, nhưng payments inbound không có policy. Nếu orders workload bị compromise hoặc traffic source không đi qua sidecar, attacker có thể thử gọi payments trực tiếp.

Phải bảo vệ **destination PEP** và, khi cần, network boundaries; outbound restrictions là lớp giảm rủi ro, không thay authorization tại destination.

### 13.3. Label/selector drift

Policy nhắm:

~~~yaml
selector:
  matchLabels:
    app: payments
~~~

Nếu rollout đổi Deployment label thành **app: billing-payments** mà policy chưa đổi, PEP có thể không còn chọn đúng workload. Ngược lại, một Pod khác vô tình mang cùng label có thể chịu policy không dự kiến.

Cần review **selector, targetRef, namespace, revision, workload inventory** và test sau deploy. Policy đã apply trong Kubernetes không chứng minh nó nhắm đúng endpoints.

### 13.4. Port exclusion và alternate protocol

Nếu traffic TCP tới 8080 được kiểm, nhưng admin port 9090 bị exclude hoặc service xuất raw gRPC trên 7000, attacker có thể bypass route allowlist.

Dùng inventory tất cả listeners/ports/protocols, từ source không được phép gọi từng điểm; kiểm HTTP/1.1, HTTP/2, gRPC, WebSocket, health và metrics.

### 13.5. HTTP parsing ambiguity

Proxy và backend có thể khác nhau trong cách xử lý:

- URL encoding, encoded slash/double encoding, dot segments.
- Uppercase/lowercase, trailing slash, duplicated slash.
- Rewrite/redirect và reverse proxy prefix stripping.
- HTTP method override headers.
- Host/authority, Content-Type gRPC, HTTP CONNECT hoặc upgrade.
- Raw path so với normalized path.

Ví dụ một policy chỉ chặn:

~~~text
POST /admin/payments/release
~~~

nhưng backend còn route khác, redirect hoặc encoded path tương đương thì cần kiểm. **Mesh và application phải có canonical action mapping nhất quán**; không dựa vào chuỗi path duy nhất như bảo đảm mọi business routes đã được bảo vệ.

### 13.6. JWT không đúng audience và header spoofing

Một microservice gửi:

~~~http
X-User-Id: finance-admin
X-Tenant-Id: south
X-Role: admin
~~~

là untrusted input trừ khi các claims đến từ một tầng đáng tin, được bảo vệ khỏi giả mạo và chính sách cho phép sử dụng.

Token có chữ ký hợp lệ nhưng audience **analytics-api** không được mặc định chấp nhận tại **payments-api**. Identity provider, gateway và mesh config phải phối hợp mà không tin một header chứa principal như token thật.

### 13.7. Egress unrestricted và exfiltration

Mesh service-to-service policy có thể giới hạn traffic nội bộ nhưng service bị compromise vẫn gửi dữ liệu đã đọc tới Internet nếu egress không được kiểm soát.

Cần egress network policy, allowlist destination, authentication tới external services, DLP/data minimization khi phù hợp và audit. Tuy nhiên egress DENY không thay quyền đọc dữ liệu ở nguồn; defense in depth cần cả hai.

### 13.8. Compromised but authorized workload

Nếu orders-service đã được allow gọi inventory.reserve, một attacker chiếm orders-service có thể gửi request reserve hàng loạt dưới identity hợp lệ. Mesh đúng vẫn cho route đó qua.

Backend cần:

- User/delegation checks hoặc system-purpose workflow verification.
- Object/tenant/quantity authorization.
- Rate limit, quota và anomaly detection.
- Transactional state changes/idempotency.
- Audit event provenance.
- Action-specific permissions, thay vì mở một root API.

**Service mesh không thể loại bỏ mọi rủi ro của một principal đã được cấp permission.**

### 13.9. Một bảng phân loại bypass

| Đường | Bảo vệ cần có |
| --- | --- |
| Pod chưa tham gia mesh | Enrollment + inbound PEP/network isolation |
| Direct IP/alternate port | Destination inbound enforcement trên mọi protected listener |
| Source-side proxy bypass | Destination policy, không chỉ outbound deny |
| HostNetwork/privileged workload | Runtime/Kubernetes hardening và network architecture |
| Label drift | Policy target inventory và deploy regression test |
| L7 path rewrite | Canonical mapping và raw request tests |
| Opaque TCP traffic | L4 policy + application protocol authorization |
| JWT audience sai | Verified issuer/audience/type/expiry tại đúng đích |
| User role header spoofing | Verified identity/delegation trust boundary |
| External PDP outage | Fail closed và operational safeguards |
| Compromised allowed service | Object/business PEP, quota và audit |
| Cross-tenant object ID | Resource metadata trusted, tenant/object grants |
| Broker/database direct access | Broker ACL/DB roles/RLS, không chỉ mesh |
| Uncontrolled egress | Egress allowlists/network policy + data controls |

## 14. Ingress, egress và policy ở nhiều lớp

### 14.1. Ingress gateway và protected workload

Một API công khai đi qua:

~~~text
Internet user
  -> edge API Gateway / ingress
  -> orders-service
  -> inventory-service
~~~

Gateway có thể verify user token và coarse route, nhưng backend vẫn cần **resource-level authorization**. Đừng nghĩ “gateway đã authorize An” thì mọi downstream action thuộc tenant khác cũng hợp lệ.

Khi gateway chuyển user context, phải:

- Remove client-controlled identity headers.
- Xác thực gateway→backend bằng trusted identity.
- Dùng audience-bound delegated token hoặc signed trusted context theo thiết kế.
- Kiểm tra user/session/action tại downstream khi cần.
- Chặn đường bypass gateway vào backend.
- Ghi trace cả user actor và workload caller.

### 14.2. Egress gateway và external services

Khi payment-service gọi payment provider ngoài cluster:

- Có đúng service nào được dùng egress route đó?
- Certificate/trust external endpoint được xác minh?
- Destination domain/IP/DNS routing có thể bị attacker thay đổi không?
- External credentials có thuộc đúng tenant/account không?
- Action nghiệp vụ như **refund/charge** có permission và approval không?
- Payload có lộ PII/secret ngoài mục đích không?

Mesh egress policy có thể giới hạn kết nối nhưng không tự biết người dùng có quyền refund.

### 14.3. Cross-cluster trust và federation

Một identity trong cluster A được xác thực không có nghĩa được gọi mọi workloads trong cluster B. Cần thiết kế:

- Trust domain/federation và namespace/service account mapping.
- Workload identity issuance/attestation của hai control planes.
- mTLS/certificate trust roots và expiry.
- ALLOW/DENY theo source/destination trong cluster đích.
- Tenant/environment/data residency constraints.
- Policy propagation, emergency revoke và audit cross-cluster.
- Negative tests từ unauthorised clusters.

Không mặc định **mọi workload cùng tên serviceaccount** ở hai clusters là một principal có thể hoán đổi.

### 14.4. Databases, secrets, object storage và broker

Một service mesh có thể bảo vệ connection tới PostgreSQL, object storage gateway hay message broker. Nhưng:

- Database role/SQL/RLS quyết định quyền bảng/row.
- Object storage IAM/bucket policy quyết định quyền từng key/object.
- Broker topic, group và stream ACL quyết định quyền message.
- Secrets manager/KMS quyết định ai được lấy secret/decrypt.
- Business service quyết định user được thao tác resource nào.

**Không dùng mesh L4 PERMIT như một “master permission” phủ lên mọi tầng phía sau.**

## 15. Rollout chính sách, change management và revocation

### 15.1. Trình tự triển khai default deny có kiểm soát

Chuyển từ allow-all sang default-deny có thể làm gián đoạn service nếu chưa hiểu dependency graph. Một trình tự:

1. **Inventory:** liệt kê workloads, ports, protocols, namespace, callers, service accounts, route và sidecar/ambient enrollment.
2. **Observe:** thu thập flow logs/telemetry phù hợp để biết traffic đang dùng; không coi mọi flow đang xuất hiện là hợp pháp.
3. **Classify:** phân biệt production flows, health, monitoring, debugging, legacy exceptions và unauthorized attempts.
4. **Define policy:** source identities, destinations, methods/path, scope, trust, action, obligations.
5. **Review:** security, service owners, data owners/tenants và control-plane permissions.
6. **Validate config:** schema, target selector, semantic combining, proxy coverage và L4/L7 capability.
7. **Staged rollout:** test environment/canary/limited workloads với rollout/rollback plan.
8. **Negative tests:** chứng minh wrong source, wrong method, cross-tenant, direct port, non-mesh workload bị chặn.
9. **Observe after rollout:** DENY rates, false positives, error budgets, request traces, PDP latency.
10. **Tighten:** thu hẹp exceptions có expiry; phát hành policy version và kiểm tra drift.

Không dùng việc nhận thấy **traffic đang tồn tại** làm bằng chứng nên PERMIT; có thể đó là đường gọi trái quyền đã tồn tại.

### 15.2. Policy-as-code và quyền sửa policy

Một mesh policy được lưu trong repository chỉ an toàn nếu:

- Review và approval bắt buộc cho thay đổi grants.
- CI validate schema, selectors, target, normalization, wildcard và effective rights.
- Deploy credential không mở quyền đọc/secrets ngoài scope.
- GitOps/controller reconciles desired/actual policies và báo drift.
- Không cho service owner tự tạo AuthorizationPolicy cho namespace finance nếu không có approval phù hợp.
- Rollback không tự mở lại wildcard policy cũ nguy hiểm.
- Security team biết policy version nào được proxy nhận.

**Kubernetes RBAC, admission controls và CI/CD identity** là các boundary rất quan trọng vì actor được sửa mesh policy có thể thay đổi ai được gọi dịch vụ nhạy cảm.

### 15.3. Revocation không đồng nghĩa cắt mọi session tức thì

Một diễn tiến:

~~~text
t0  orders-service được POST inventory/reservations.
t1  Policy reviewer revoke rule.
t2  Control plane gửi policy mới cho proxies.
t3  Một proxy còn snapshot cũ hoặc long-lived stream.
t4  Request/stream mới phản ánh policy mới theo SLA.
~~~

Cần định nghĩa và đo **policy propagation lag**, credential expiry, cache TTL, active connections và khi nào re-evaluation diễn ra.

Nếu phải ngăn lập tức một hành động rủi ro cao, có thể cần defense-in-depth tại backend PEP, remove privilege ở business PDP, ngắt sessions/streams, deny network tạm thời hoặc revoke identity theo runbook. Không tự hứa những tính năng cụ thể nếu mesh/triển khai không hỗ trợ.

### 15.4. Chính sách thay đổi trong lúc mutation đang chạy

~~~text
t0 Mesh PERMIT orders -> inventory POST reserve.
t1 Backend PEP kiểm quyền user/stock và PERMIT.
t2 User mất quyền hoặc stock chuyển tenant.
t3 Database UPDATE theo stock ID.
~~~

Mesh không thể bảo đảm atomicity giữa business PDP và database mutation. Backend phải có **conditional transaction ID + tenant + version**, hoặc quy trình nhất quán mạnh hơn khi grant changes ở nguồn khác cần có hiệu lực ngay.

**TOCTOU ở business data vẫn tồn tại dù traffic được mTLS và mesh authorize hoàn hảo.**

### 15.5. Availability và chính sách fail closed

Khi control plane không sẵn sàng, proxies có thể tiếp tục dùng policy snapshot trước đó tùy triển khai. Điều này khác external authorization service outage, nơi policy request có thể thiếu quyết định.

Cần định nghĩa:

- Proxy có áp last-known-good policy không, cache lâu bao nhiêu?
- Cách xử lý principal/credential mới chưa được PEP xác minh?
- Khi critical deny vừa được phát, proxy không nhận update thì làm gì?
- Monitoring policy lag và emergency revocation runbook.
- Dependency outage có biến thành ALLOW không?
- Những action nhạy cảm có backend online authorization riêng không?

**Fail closed** nghĩa là không cấp quyền khi thiếu chứng cứ PERMIT cần thiết; nhưng nên thiết kế operational safeguards để outage không buộc team tắt authorization toàn cluster.

## 16. Audit và metrics: phải phân biệt mesh PERMIT với business outcome

Một log chỉ ghi “mTLS success” hoặc “HTTP 200” không chứng minh request đã được phân quyền đúng.

Cần phân biệt:

| Giai đoạn | Câu hỏi |
| --- | --- |
| **Workload authentication** | Peer nào đã được xác minh, bằng trust domain/certificate nào? |
| **Mesh decision** | Rule/version nào cho qua hoặc chặn request đến đích? |
| **Mesh enforcement** | Proxy thực tế forward hay block request? |
| **Business authorization** | User/service có quyền action trên object/tenant thật không? |
| **Execution outcome** | DB transaction đã commit, rollback hay conflict? |
| **Revocation state** | Policy/credential/grants version nào có hiệu lực khi quyết định? |

### 16.1. Event audit ví dụ: mesh cho qua nhưng user bị DENY

~~~json
{
  "eventId": "audit-mesh-771",
  "requestId": "req-201",
  "timestamp": "2026-11-28T10:30:00Z",
  "sourceWorkloadPrincipal": "spiffe://prod.example/ns/commerce/sa/orders",
  "destinationWorkload": "inventory-service",
  "transport": "mTLS",
  "method": "POST",
  "route": "/internal/reservations",
  "meshPolicyVersion": "mesh-policy-v9",
  "meshDecision": "PERMIT",
  "meshEnforcementOutcome": "forwarded",
  "businessActorReference": "user:an",
  "businessAction": "inventory.reserve",
  "resourceType": "stock",
  "resourceReference": "stock-S91",
  "resourceTenantId": "south",
  "businessPolicyVersion": "inventory-v12",
  "businessDecision": "DENY",
  "businessReasonCode": "TENANT_SCOPE_MISMATCH",
  "executionOutcome": "not_started"
}
~~~

**PERMIT ở mesh và DENY ở business không mâu thuẫn**. Proxy chỉ cho gọi route; backend dùng metadata object thật để chặn. Audit phải giúp nhận ra hai quyết định riêng biệt.

### 16.2. Audit ví dụ: mesh chặn workload khác

~~~json
{
  "eventId": "audit-mesh-772",
  "requestId": "req-202",
  "sourceWorkloadPrincipal": "spiffe://prod.example/ns/analytics/sa/analytics",
  "destinationWorkload": "payments-service",
  "method": "POST",
  "route": "/internal/payments/release",
  "meshPolicyVersion": "mesh-policy-v9",
  "meshDecision": "DENY",
  "meshEnforcementOutcome": "blocked",
  "businessDecision": "not_evaluated",
  "executionOutcome": "not_started"
}
~~~

Nếu audit ghi DENY nhưng payments database vẫn có mutation, có thể **PEP bị bypass**, audit sai hoặc đường khác đã tạo side effect; cần điều tra correlation.

### 16.3. Audit cần tối thiểu gì?

- Request/trace ID được server sinh hoặc validate.
- Authenticated source principal, target service/namespace, action/route/port.
- Trust domain, token audience khi an toàn và hữu ích; **không log raw token**.
- Policy ID/version, decision, enforcement và internal reason code.
- Business actor/delegation khi có, tenant/resource type/reference được bảo vệ.
- Execution outcome như committed, blocked, rolled_back, conflict hoặc unknown.
- Thời gian policy issuance/revocation nếu điều tra stale grants.
- Sự kiện quản trị policy: ai tạo/sửa/xóa allow/deny và ai phê duyệt.

Không log private key, JWT raw, bearer token, toàn bộ headers/payload nhạy cảm, PII hoặc DB rows ngoài mục đích. **Audit metadata cũng cần phân quyền**; người đọc log của namespace commerce không mặc định được thấy secrets hoặc tenant payments.

### 16.4. Metrics có giá trị

| Metric hoặc tín hiệu | Mục đích |
| --- | --- |
| **mesh_authn_failure_total** | TLS/identity verification thất bại |
| **mesh_authz_denied_total** | Request bị mesh chặn |
| **mesh_authz_allow_total** | Đếm hoạt động được policy cho đi tiếp |
| **mesh_policy_unmatched_total** | Lưu lượng không có grant phù hợp |
| **mesh_policy_distribution_lag_seconds** | Độ trễ đến proxy/waypoint |
| **mesh_proxy_policy_version_mismatch_total** | PEP chưa nhận expected revision |
| **mesh_external_authz_unavailable_total** | ext_authz PDP lỗi |
| **mesh_external_authz_fail_open_total** | Phát hiện cấu hình/đường fail-open ngoài policy |
| **mesh_non_enrolled_workload_total** | Workload không được bảo vệ như dự định |
| **mesh_direct_path_bypass_detected_total** | Direct/alternate port không đi qua PEP |
| **mesh_cross_namespace_denied_total** | Chặn nguồn namespace ngoài phạm vi |
| **mesh_wrong_audience_denied_total** | Token dành cho service khác |
| **mesh_l7_method_denied_total** | Route/method bị chặn |
| **mesh_stream_revocation_lag_seconds** | Thời gian còn traffic trên stream cũ |
| **business_authz_after_mesh_denied_total** | Mesh PERMIT nhưng business PDP DENY |
| **authz_enforcement_mismatch_total** | DENY mà protected action vẫn thành công |
| **mesh_policy_change_without_approval_total** | Policy change ngoài quy trình |

Tên metrics chỉ mang tính thiết kế, không khẳng định sản phẩm mesh đã xuất đúng các series đó. Có thể xây metrics từ audit/telemetry với cardinality được kiểm soát. Tránh đưa raw user ID, resource ID hoặc token vào nhãn.

### 16.5. Monitoring không sửa được thiếu enforcement

Một dashboard cho biết traffic orders→payments xuất hiện không đồng nghĩa gọi đó hợp lệ. Một policy điều kiện **ALLOW từ mọi service** vẫn có thể tạo zero denied events nhưng rất nguy hiểm. **Negative tests và effective rights review** phải kiểm tra policy lẫn thực thi.

## 17. Ma trận kiểm thử service mesh authorization

**Dữ liệu kiểm thử:**

- Cluster **prod** và **staging**.
- Namespaces **commerce, inventory, finance, analytics**.
- Workloads **orders, inventory, payments, analytics, api-gateway**.
- Source principal hợp lệ của orders có mTLS identity, nhưng không có payment.release.
- User **An** thuộc tenant north, có quyền reserve stock-N81; stock-S91 thuộc south.
- Có sidecar mode tại một môi trường; ambient với ztunnel/waypoint tại môi trường thử nghiệm tương ứng.
- Inventory endpoint **POST /internal/reservations**, payment endpoint **POST /internal/payments/release**, health/metrics và một admin/debug port riêng.
- Có external PDP, JWT, database, service mesh policy control plane, audit và caches.

### 17.1. Peer identity và L4

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Orders peer có certificate hợp lệ và correct workload identity | Authenticate được, chưa tự PERMIT |
| Thiếu peer certificate khi strict mTLS bắt buộc | Chặn kết nối |
| Certificate hết hạn | Chặn |
| Certificate issuer/trust bundle không hợp lệ | Chặn |
| Certificate thuộc staging gọi prod | Không được quyền theo env/trust policy |
| Certificate cùng CA nhưng là service analytics | Không hưởng grant của orders |
| Caller tự gắn X-Service-Name=orders | Không tạo authenticated principal |
| Caller tự gắn X-SPIFFE-ID của orders | Không thay certificate/SVID |
| Workload không có sidecar/ambient enrollment gọi inventory | Chặn hoặc không tới được protected listener |
| Caller gọi direct Pod IP thay vì Service DNS | Không bypass destination PEP |
| Caller gọi NodePort/alternate listener | Không bypass authorized path |
| HostNetwork hoặc privileged pod thử đường bypass | Negative test/architecture review phát hiện |
| Sidecar source policy chặn, nhưng destination inbound thiếu policy | Test phát hiện phụ thuộc outbound guard |
| Inventory yêu cầu mesh, caller gửi plaintext | Chặn |
| Orders được connect inventory:8080 nhưng thử inventory:9090 admin | Chặn nếu không được cấp |
| Analytics cố gọi payments service | DENY |
| Traffic từ namespace mới tạo không có grant | DENY by default |
| DNS alias hoặc service name khác trỏ cùng Pod | Không bypass identity/destination policy |

### 17.2. L7: method, path, gRPC và routing

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Orders POST /internal/reservations | Mesh có thể PERMIT nếu policy khớp |
| Orders GET /internal/reservations nhưng policy chỉ POST | DENY |
| Orders POST /internal/admin/adjust | DENY |
| Orders POST /internal/payments/release | DENY |
| Orders gọi payment API bằng legacy route /v1/release | Cũng bị chặn theo action policy/backend guard |
| Orders đổi URL encoded slash/double slash | Không bypass route policy |
| Orders gửi extra slash hoặc dot-segments | Không bypass normalization |
| Orders gửi X-HTTP-Method-Override để đổi action | Không bypass business action mapping |
| Orders gọi gRPC method khác trên cùng port | DENY nếu không được cấp |
| gRPC stream đã mở rồi bị revoke | Kiểm per-stream/per-message policy và revoke SLA |
| WebSocket upgrade được phép nhưng frame thực hiện admin action | Backend per-message authorization vẫn chặn |
| TCP opaque traffic qua L4, team kỳ vọng L7 deny | Test phát hiện không có L7 PEP |
| Path rewrite ở ingress làm proxy/backend nhìn URI khác | Test semantics khớp nhau |
| Host/authority bị client thay đổi | Không tạo quyền tới backend nhạy cảm |
| Chỉ cho GET /healthz từ monitoring identity | Probe khác không tự được phép |
| Metrics endpoint chứa thông tin nhạy cảm | Không bị mở rộng thành public wildcard |
| Policy ALLOW khác cấp toàn bộ methods | Effective policy test phát hiện broad allow |

### 17.3. Sidecar/ambient coverage và policy targeting

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Sidecar chưa ready, application đã nhận request | Không mở protected traffic trước PEP |
| Namespace không được enroll/inject | Coverage test phát hiện |
| Pod dùng port exclusion không kiểm route | Negative test phát hiện |
| Workload label đổi sau rollout | Policy target review và test không mất bảo vệ |
| AuthorizationPolicy nhắm namespace sai | Negative test phát hiện |
| targetRefs/selector áp vào sai Gateway/waypoint | Test phát hiện scope sai |
| Ambient chỉ ztunnel L4, cấu hình deny POST dựa trên path | Không tuyên bố L7 đã được enforce |
| Ambient service được attach waypoint đúng và L7 policy hoạt động | Unauthorized method bị DENY |
| Workload ambient đi đường không qua waypoint cần thiết | Coverage test phát hiện |
| Policy rollout mới nhưng proxy có stale version | Đo propagation/alert |
| Sidecar config update lỗi | Policy failure xử lý theo SLA; không fail-open |
| Old proxy sau canary vẫn còn wildcard ALLOW | Drift/test phát hiện |
| Direct backend bypass gateway | Không tiếp cận protected route |
| Traffic cross-cluster không dùng đúng trust/federation | Reject |
| Một caller cùng ServiceAccount name ở cluster không tin cậy | Không tự được cấp quyền |

### 17.4. JWT, external PDP và delegation

| Tình huống | Kết quả mong đợi |
| --- | --- |
| JWT đúng signature nhưng sai audience | Reject khi API yêu cầu audience này |
| JWT đúng issuer nhưng đã hết hạn | Reject |
| Request thiếu JWT nhưng policy yêu cầu authenticated user | Reject |
| JWT invalid nhưng proxy xác thực peer mTLS | Không bypass user token obligation |
| mTLS peer hợp lệ nhưng caller workload không có action | DENY |
| Caller đổi userId trong body/header | Không thay delegated identity |
| Token chỉ dành inventory-api dùng ở payments-api | Reject |
| Delegation thuộc orders nhưng dùng bởi analytics workload | Reject caller binding |
| Delegation cho north dùng với stock south | Business DENY |
| User An bị revoke action nhưng token vẫn có claim cũ | Không dùng PERMIT quá freshness SLA |
| ext_authz trả DENY | PEP chặn |
| ext_authz trả INDETERMINATE/error | PEP không PERMIT |
| ext_authz timeout | Fail closed protected request |
| ext_authz failure_mode_allow được bật nhầm | Security test phát hiện |
| External PDP thấy body bị cắt và không biết resource | Không cho PERMIT suy đoán |
| Caller giả request metadata khi gọi ext_authz trực tiếp | Auth service không tin nguồn giả |
| Mesh có allow orders→inventory nhưng PDP business deny An | Backend không reserve |
| Mesh deny nhưng backend tạo mutation | Test phát hiện đường bypass hoặc sai audit |

### 17.5. Multi-tenant, field-level và protected data

| Tình huống | Kết quả mong đợi |
| --- | --- |
| An reserve stock-N81 khi service và user đều PERMIT | Có thể commit nếu inventory state hợp lệ |
| An reserve stock-S91 dù mesh route được PERMIT | DENY |
| Caller gửi tenantId=north cho stock south | Server dùng tenant thật, DENY |
| User thiếu grant nhưng service có inventory.reserve | Business DENY |
| User có grant nhưng service analytics gọi inventory.reserve | Service DENY |
| API trả private supplier field trong stock summary | Field projection chặn |
| GET resource của tenant khác bằng UUID đã biết | DENY/404 theo disclosure policy |
| Tenant membership bị revoke trong khi PDP cache vẫn ALLOW | Không vượt revocation SLA |
| Stock đổi tenant giữa read và UPDATE | Conditional update bảo vệ tenant/version |
| Stock version thay đổi trong concurrent reservation | Conflict/retry an toàn, không negative stock |
| Role/group grant không có rule match | NOT_APPLICABLE → không PERMIT |
| Policy resource classification không xác định | Fail closed |
| Service read token dùng với write action | DENY |
| Direct database connection đã mesh-allowed nhưng SQL role không được update | DB vẫn DENY |
| Object storage route được mesh-allowed nhưng bucket object ngoài tenant | IAM/backend DENY |
| Broker được mesh-allowed nhưng topic không có Read ACL | Broker DENY |

### 17.6. Lỗi, audit và control plane

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Control plane mất kết nối khi proxy còn policy cũ | Hành vi theo consistency contract, cảnh báo lag |
| External auth service outage | Không mở quyền protected |
| Policy update chưa được phê duyệt | Không được áp vào production |
| Service account được gán sai vì deployment permission rộng | Admission/RBAC review phát hiện |
| Attack workload sửa AuthorizationPolicy của finance | Control-plane DENY |
| Operator vô tình thêm global ALLOW | Effective access test phát hiện |
| DENY ở mesh nhưng DB payment vẫn committed | Enforcement mismatch cần điều tra |
| Mesh PERMIT, business DENY | Audit phân biệt hai decisions |
| Mesh PERMIT, business PERMIT nhưng DB conflict | Audit outcome conflict, không committed |
| Private JWT hoặc token xuất hiện trong access logs | Test phát hiện secret leak |
| Public error chứa owner/tenant thật của denied resource | Sanitized response |
| Metrics có raw principal/token làm labels | Sửa cardinality và privacy |
| Cloud egress không giới hạn sau compromise | Egress/data controls test phát hiện |
| Long-lived streaming sau revoke còn hoạt động quá SLA | Monitoring và policy fix |
| CI deploy policy có label nhắm sai workload | Canary/negative test phát hiện |
| Gateway ẩn route admin trong UI nhưng curl gọi trực tiếp vẫn cho phép | Integration test phát hiện |
| 503 retry tạo double reservation/payment | Idempotency bảo vệ |
| Browser/caller gửi forged requestId | Không dùng nó làm authority hay log injection |

### 17.7. Bất biến cần chứng minh

~~~text
For every protected service request:
  source identity must be authenticated;
  destination PEP must be on the actual network path;
  mesh policy must explicitly PERMIT requested operation;
  required token/delegation claims must be verified;
  unknown/denied policy must not execute;
  backend must independently enforce applicable object/tenant rules;
  protected data and side effects occur only after all mandatory checks.

For a business mutation:
  denial => no protected side effect;
  permit => transaction still must satisfy business state,
            tenant, version and idempotency guarantees.
~~~

**Một negative test tốt dùng chính xác resource ID hợp lệ của tenant khác và một service identity hợp lệ nhưng thiếu action.** Test chỉ dùng ID ngẫu nhiên không tồn tại hoặc token sai chữ ký chỉ chứng minh validation/authentication, chưa chứng minh object-level authorization.

### 17.8. Kiểm thử thay một biến

Giữ request:

~~~text
source = spiffe://prod.example/ns/commerce/sa/orders
destination = inventory-service
method = POST
path = /internal/reservations
user = An
tenant = north
stock = stock-N81
~~~

Thay lần lượt:

1. **Source** thành analytics workload → mesh DENY.
2. **Destination** thành payments-service → mesh DENY.
3. **Method** thành DELETE hoặc GET ngoài grant → mesh DENY.
4. **Path** thành /internal/admin/adjust → mesh DENY.
5. **User** thành người không có grant → business DENY.
6. **Tenant/resource** thành stock-S91 ở south → business DENY.
7. **Token audience** sang payments-api → authentication/delegation reject.
8. **Environment** sang staging → trust/policy reject.
9. **Mesh PEP coverage** bỏ waypoint/sidecar → test phát hiện bypass; không được thành công.
10. **Policy outage** hoặc DENY → không mutation.
11. **Resource version** đổi trước commit → conflict, không over-reserve.

## 18. Bài tập tình huống: mTLS đúng nhưng dữ liệu tenant vẫn bị sửa sai

**Bối cảnh:** Một công ty SaaS vận hành microservices trên Kubernetes với tenant **atlas** và **nova**.

Hệ thống có:

- **api-gateway** xác thực user.
- **orders-service** xử lý checkout.
- **inventory-service** quản lý kho.
- **payments-service** duyệt/release thanh toán.
- **analytics-service** tổng hợp số liệu.
- **authz-service** làm PDP bổ sung cho một số actions.
- Mesh ở production dùng sidecar proxy và mTLS; một cụm thử nghiệm chuyển sang ambient với ztunnel/waypoint.
- JWT end-user đến gateway; service-to-service có workload identity mTLS.

Các sự kiện và cấu hình:

1. **orders-service** có SPIFFE identity hợp lệ và đã được mesh cho gọi inventory-service.
2. Chính sách inventory đang allow tất cả HTTP methods và paths từ **mọi service trong namespace commerce**, dù chỉ cần **POST /internal/reservations** từ orders.
3. **payments-service** có endpoint **POST /internal/payments/release**. Team đã ẩn nút Release ở UI nhưng chưa có backend business action guard đầy đủ.
4. Một policy chỉ đặt ở **outbound sidecar của orders-service** chặn gọi payment release, còn inbound payments-service cho nhiều nguồn qua.
5. Một batch worker không có sidecar vẫn kết nối được cổng debug của payments-service.
6. Gateway chuyển **X-User-Id** và **X-Tenant-Id** vào backend mà không strip các header client tự gửi.
7. User An ở tenant atlas được đặt hàng nhưng không có quyền release payment và không có quyền sửa stock của nova.
8. Một API inventory nhận **stockItemId** và **tenantId** từ body; backend chỉ kiểm mesh principal của caller, rồi UPDATE stock theo ID.
9. Stock-S91 thực thuộc nova; An biết ID đó từ một notification bị lộ.
10. Một pod analytics có thể truy cập cổng inventory khác qua direct Pod IP.
11. PDP ngoài proxy thỉnh thoảng timeout, và proxy đang được cấu hình **fail open** để tránh gián đoạn.
12. Team triển khai một AuthorizationPolicy exact path trên cluster ambient nhưng chưa cấu hình waypoint đúng cho workload cần L7.
13. AuthorizationPolicy chọn workload theo label **app: inventory**; bản deployment mới đổi sang **app: warehouse**.
14. Policy được revoke nhưng một số proxies dùng snapshot cũ trong một khoảng thời gian.
15. Audit chỉ ghi **mTLS authenticated** và **HTTP 200**, không ghi principal, method/path, mesh decision, user actor hoặc database outcome.

### 18.1. Câu hỏi

1. Vì sao **mTLS authenticated** không có nghĩa request được phép release payment?
2. Rule allow mọi service trong namespace commerce có vấn đề gì so với principal-specific allow?
3. Cần thiết kế rule tối thiểu nào cho orders gọi inventory.reserve?
4. Tại sao chỉ có outbound DENY ở orders không bảo vệ đầy đủ payments-service?
5. Làm sao batch worker không có sidecar có thể gây bypass và cần kiểm gì?
6. Header X-User-Id/X-Tenant-Id phải được xử lý ra sao?
7. An biết đúng stock-S91 thuộc nova có được sửa nó nếu orders-service đã được mesh allow?
8. Phân biệt vai trò của mesh PEP và inventory application PEP ở tình huống này.
9. Vì sao cổng debug/alternate port quan trọng?
10. Ext_authz timeout dẫn đến fail-open có thể tạo nguy cơ gì?
11. Với ambient chỉ có ztunnel L4, policy dựa trên HTTP path có được coi là thực thi không?
12. Thay label app: inventory sang app: warehouse ảnh hưởng thế nào tới selector?
13. Có thể hứa policy revoke tức thì cho mọi proxy và streaming connection không?
14. Quyền trên JWT user phải được kiểm thế nào ở downstream? Có thể tin userId do gateway tự khai không?
15. Nếu gateway đưa user token dành cho orders-api sang payments-api, cần xác minh gì?
16. Nếu mesh ALLOW và business PDP DENY, API/backend phải làm gì?
17. Nếu business PDP PERMIT nhưng resource tenant đổi trước database commit thì sao?
18. Nếu payments-service đã bắt đầu stream dữ liệu trước khi check quyền, một HTTP 403 gửi sau đó có bảo vệ đủ không?
19. Audit cần ghi những gì để phân biệt **mesh PERMIT** với **business PERMIT** và commit?
20. Những negative tests nào ưu tiên để chứng minh sau khi sửa, request trái quyền bị chặn ở đúng lớp?

### 18.2. Gợi ý lời giải

1. **mTLS chứng minh peer identity**, không cấp business permission. Release payment còn cần service action grant, actor/user authority, payment object scope, SoD/approval và workflow state.
2. Namespace-wide ALLOW làm mọi workload hiện tại và mới trong namespace có thể dùng route; khi một workload bị compromise, blast radius lớn hơn.
3. Chỉ allow **authenticated orders principal → inventory-service:8080 POST /internal/reservations** ở đúng L7 PEP, cộng business PEP kiểm stock/tenant/user.
4. Workload khác hoặc direct path có thể không đi qua outbound policy của orders; destination inbound PEP phải bảo vệ chính payments-service.
5. Strict mTLS/inbound enforcement, mesh enrollment, network isolation và direct-port test; không được cho legacy workload đi vòng ranh giới.
6. Loại bỏ client-supplied headers, xác minh gateway peer, sử dụng signed/verified delegated context đúng audience; không tự coi header là quyền.
7. **Không.** Stock-S91 thuộc nova; mesh allow route không chứng minh An được update stock nova. Backend phải DENY.
8. Mesh PEP xét **orders→inventory route**; application PEP xét **service action, user actor, stock object và tenant thật**, plus state/transaction.
9. Debug port có thể không có path L7 policy như cổng chính; phải inventory tất cả listeners và test direct IP/alternate port.
10. Proxy có thể forward protected requests khi PDP không thể xác minh; phải fail closed hoặc dùng workflow exception được phê duyệt riêng.
11. **Không.** Cần L7 waypoint/attachment có hiệu lực; ztunnel L4 không tự đánh giá HTTP method/path.
12. Policy có thể không còn chọn workload mới. Cần kiểm effective targets trong rollout/canary và negative tests sau thay labels.
13. Không tự hứa. Cần xác định propagation/cache/active session SLA, emergency revoke runbook và backend defense-in-depth.
14. JWT user cần được verify issuer/audience/expiry, đúng actor/delegation và business grants; header tự khai không đủ.
15. Payments-api phải từ chối token sai audience dù cùng issuer; có thể cần token exchange có scope hẹp.
16. Không thực hiện business action, trả lỗi an toàn (403/404 hoặc lỗi theo API contract) và audit hai quyết định tách biệt.
17. Conditional update/transaction theo **ID + tenant + version**, cộng cơ chế authz freshness phù hợp khi grants thay đổi.
18. **Không.** Bytes đã gửi không thể lấy lại bằng status lỗi. Authorization và field projection phải diễn ra trước protected stream.
19. Source service principal, target, method/path, policy version, mesh decision/enforcement, user actor/delegation, resource tenant, business decision và DB outcome.
20. Thử **unapproved peer**, khác namespace, direct Pod IP, no-sidecar, debug port, method/path khác, wrong audience, forged identity header, ext_authz outage, missing waypoint, selector drift, known cross-tenant stock ID, revoke race và business side effect thực.

## 19. Checklist triển khai service mesh authorization

### 19.1. Danh tính và ranh giới trust

- [ ] Workloads có service identity rõ, không dựa vào IP/DNS/header tự khai.
- [ ] mTLS/trust domain/certificate validation được cấu hình đúng cho protected traffic.
- [ ] ServiceAccount, workload attestation và quyền deploy được bảo vệ.
- [ ] Identity của staging không tự được chấp nhận như production.
- [ ] Namespace/service account/certificate identities được ánh xạ tới policy có thẩm quyền.
- [ ] Token/JWT kiểm issuer, audience, expiry, token type, signature hoặc introspection.
- [ ] Không coi peer authentication là business authorization.
- [ ] Không forward token audience của service A sang service B không có cơ chế ủy quyền phù hợp.
- [ ] Caller identity và user/delegated actor được giữ riêng trong context và audit.
- [ ] Gateway strip client-supplied identity headers và chặn backend bypass.

### 19.2. Mesh PEP coverage và policy

- [ ] Inventory mọi workloads, namespaces, routes, ports, protocols, admin/debug listeners.
- [ ] Destination inbound PEP thật sự nằm trên mọi protected path.
- [ ] Mesh enrollment/sidecar injection hoặc ambient enrollment đã được xác nhận.
- [ ] Chặn direct Pod IP/alternate port, non-mesh client và cross-cluster paths không hợp lệ.
- [ ] Policy tách **L4 connection** và **L7 method/path** rõ ràng.
- [ ] Với ambient, HTTP policy gắn đúng waypoint và thực sự có L7 enforcement.
- [ ] Policy nhắm đúng workload selector/targetRef/Gateway/namespace đang chạy.
- [ ] Có default deny áp đúng scope và allow rules least privilege.
- [ ] Không cấp blanket ALLOW mọi namespace/service/method nếu không cần.
- [ ] Kiểm effective combining ALLOW/DENY/CUSTOM và exceptions trong sản phẩm cụ thể.
- [ ] Gắn explicit DENY cho action nguy hiểm khi policy cần.
- [ ] HTTP canonicalization/path rewrite/port/protocol được test bằng request thật.
- [ ] gRPC, WebSocket, TCP opaque và long-lived streams có threat model riêng.
- [ ] Health/metrics không được mở rộng thành debug/admin public access.
- [ ] Egress và ingress policy cùng bảo vệ destination, không chỉ outbound deny nguồn.

### 19.3. Business authorization và data protection

- [ ] Backend PEP kiểm user/service action trên resource thật và tenant đúng.
- [ ] RBAC/ABAC/ACL/ReBAC và mandatory DENY được áp theo business semantics.
- [ ] Delegation có issuer/audience/action/tenant/resource/caller binding.
- [ ] Chống confused deputy: service có route grant không thể thay user grant.
- [ ] Không lấy ownerId/tenantId/authorized=true từ client làm nguồn quyết định.
- [ ] Data field projection chặn private/sensitive attributes ngoài quyền.
- [ ] Mutation có conditional transaction, version/idempotency và authorization freshness.
- [ ] Database, broker, object storage, KMS và secrets access có permission layer riêng.
- [ ] Batch/async jobs và streams không vượt grant lúc chạy hoặc delegated scope hợp lệ.
- [ ] Default deny/fail closed khi policy unknown hoặc PIP/PDP không thể đánh giá.

### 19.4. Vận hành, audit và kiểm thử

- [ ] Policies được review/approve như security code; control-plane IAM/RBAC không cấp quyền quá rộng.
- [ ] Rollout theo canary/staging và có rollback plan không mở lại wildcard dangerous grants.
- [ ] So sánh desired policy với effective proxy configuration, workloads và mesh enrollment.
- [ ] Có version/propagation metrics và emergency revoke runbook theo SLA thật.
- [ ] External PDP timeout/error không được trở thành PERMIT protected action.
- [ ] Không log raw JWT/private keys/headers chứa secret; audit có quyền truy cập hạn chế.
- [ ] Audit ghi source/destination/action/route, mesh policy, decision và enforcement.
- [ ] Audit business tách user actor, tenant/resource, business decision và transaction outcome.
- [ ] Negative tests dùng workload credential thật để kiểm unauthorized source, method, path, port.
- [ ] Negative tests kiểm known cross-tenant object ID, delegated token wrong audience và policy outage.
- [ ] Test direct IP, alternate port, non-mesh workload, waypoint absence và selector drift.
- [ ] Thử revoke giữa session/stream và giữa PDP check/DB commit.
- [ ] Test DENY dẫn đến **không có protected data hoặc business side effect**, không chỉ trả HTTP 403.
- [ ] Theo dõi unusual calls, overbroad ALLOW, policy drift và authz enforcement mismatch.
- [ ] Đánh giá periodic privilege creep trên service-to-service grants và policy exceptions.

## Ghi nhớ

**Service mesh authorization bảo vệ ai được gọi service nào qua kết nối hoặc request, nhưng không tự quyết định ai được thao tác dữ liệu nghiệp vụ nào.** mTLS/SPIFFE giúp chứng minh **workload identity**; mesh policy và PEP ở L4/L7 giới hạn **service-to-service access**; còn **application authorization** phải kiểm principal người dùng hoặc delegated actor, action, resource thật, tenant, ABAC và các deny rules trước khi trả dữ liệu hay commit mutation.

Để đạt **least privilege và fail closed**, cần default-deny policy có coverage thực, target đúng proxy/waypoint, ngăn network bypass, xử lý ext_authz outage, kiểm effective policy sau rollout, quản lý revocation/streams/cache theo SLA và kiểm thử trực tiếp các trường hợp trái quyền. **Mesh PERMIT không phải business PERMIT**; chỉ khi tất cả những chốt kiểm tra bắt buộc đều PERMIT và trạng thái giao dịch hợp lệ, microservice mới được thực hiện protected action.






