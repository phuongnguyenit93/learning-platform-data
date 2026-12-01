# Thiết lập khám phá dịch vụ, tên miền và điểm truy cập

## 1. Vì sao service discovery là một năng lực cốt lõi của nền tảng thực thi?

Trong **Internal Developer Platform (IDP)**, developer không chỉ muốn một ứng dụng được deploy thành công. Họ còn cần biết **dịch vụ nằm ở đâu, ai được gọi nó, bằng tên nào, qua giao thức nào, và khi nào một endpoint thực sự sẵn sàng**. Một nền tảng cấp container, VM hoặc managed runtime mà không cung cấp cơ chế khám phá dịch vụ và định tuyến có hợp đồng sẽ đẩy công việc cấu hình DNS, reverse proxy, load balancer, TLS và network policy về từng nhóm ứng dụng.

Ví dụ, nhóm Checkout tạo `orders-api` từ project template chuẩn. Pipeline đã build và triển khai image, các instance đều healthy, nhưng `payment-events-worker` không phân giải được `orders-api`; hoặc hostname `orders.prod.corp.example.com` trỏ vào gateway sai; hoặc TLS certificate không khớp hostname. Từ góc nhìn developer, dịch vụ **chưa thực sự sử dụng được** dù workload đã chạy.

Runtime platform cần cung cấp một **đường tự phục vụ có giới hạn**: từ service identity và yêu cầu exposure, nền tảng cấp endpoint, định cấu hình routing/certificate/policy, xác minh từ đúng vị trí của caller và xuất metadata chính xác vào service catalog.

**Nguyên tắc quan trọng:** service discovery, DNS, điểm truy cập (endpoint), routing và authorization có liên quan nhưng không thay thế nhau. Tìm thấy hostname không có nghĩa người gọi được phép truy cập; DNS resolve thành công không có nghĩa ứng dụng healthy; catalog liệt kê một service không có nghĩa có route đang hoạt động.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **service identity, catalog discovery, runtime discovery, DNS và API endpoint**.
2. Thiết kế tên dịch vụ, namespace, domain, zone và URL theo môi trường, đội sở hữu và vòng đời.
3. Hiểu các cơ chế Service/EndpointSlice/DNS/Gateway, ingress, load balancer, service mesh và khám phá đa cụm.
4. Xây hợp đồng nội bộ/public exposure, TLS, identity, policy và quyền quản lý hostname.
5. Tạo API/manifest tự phục vụ có kiểm tra collision, idempotency, provenance và provider readback.
6. Thiết kế rollout, migration, DNS propagation, decommission và xử lý lỗi phân giải/định tuyến.
7. Đo và kiểm thử hoạt động của điểm truy cập từ góc nhìn developer và consumer.

## 2. Năm khái niệm phải tách rời

| Khái niệm | Câu hỏi được trả lời | Ví dụ | Không bảo đảm |
| --- | --- | --- | --- |
| **Service identity** | Dịch vụ nào, ai sở hữu? | `component:default/orders-api` | Không tự có địa chỉ mạng |
| **Service catalog** | Tìm service, owner, tài liệu, dependency và lifecycle ở đâu? | Entity `orders-api` trong catalog | Metadata không luôn là trạng thái runtime thực |
| **Runtime discovery** | Một workload tìm đích kết nối hiện tại thế nào? | `orders-api.checkout-prod.svc.cluster.local` | Không tự cấp quyền truy cập |
| **DNS** | Tên được phân giải thành bản ghi/đích nào? | `orders.prod.corp.example.com` | Không xác nhận request/app hợp lệ |
| **Endpoint/routing** | Client đi qua giao thức, port, gateway và route nào? | `https://orders.prod.corp.example.com` | Không tự bảo đảm business correctness |

**Service identity nên ổn định** theo vòng đời nghiệp vụ, còn endpoint có thể thay khi chuyển cluster, region, gateway hoặc nhà cung cấp. Dịch vụ có thể có **nhiều endpoint**: private API, partner API, metrics endpoint nội bộ hoặc endpoint ở các vùng khác nhau. Một catalog entity cũng có thể đại diện một sản phẩm gồm nhiều runtime workloads.

### Hình dung từ góc nhìn người gọi

~~~mermaid
flowchart LR
    D[Developer] --> C[Service Catalog: tìm owner và contract]
    A[Consumer application] --> N[DNS / Discovery]
    N --> L[Gateway / Service VIP / LB]
    L --> P[Healthy backend instances]
    I[Identity + Network Policy] -.-> L
    I -.-> P
    C -->|Metadata và endpoint thực| A
    P --> O[Metrics / Traces / Logs]
~~~

Catalog phục vụ **khám phá ngữ nghĩa và quản trị**. DNS và endpoint resolver phục vụ **kết nối lúc runtime**. Nếu cùng một trường URL được lưu trong catalog, cần chỉ rõ nó phản ánh phiên bản cấu hình/observed state nào và được cập nhật bởi cơ chế nào.

## 3. Điều kiện để một endpoint được coi là sẵn sàng

Nền tảng cần phân biệt các mốc sau:

1. **Accepted:** API đã nhận yêu cầu tạo endpoint và cấp operation ID.
2. **Authorized:** caller/owner được quyền yêu cầu hostname, exposure và policy.
3. **Configured:** bản ghi hoặc manifest đã được tạo trong desired state.
4. **Provisioned:** gateway/load balancer và tài nguyên provider đã được cấp.
5. **DNS observed:** truy vấn qua resolver thích hợp trả thông tin phù hợp thiết kế.
6. **TLS verified:** certificate và chuỗi tin cậy đúng hostname, thời hạn và cấu hình của môi trường.
7. **Route verified:** request từ vị trí được phép tới đúng backend/revision và đáp ứng contract test.
8. **Ready for consumers:** owner đã được bàn giao link, authentication requirements, SLO/runbook và trạng thái thực.

Không được coi một response `201 Created` từ DNS API hay object `Ingress` có trong cluster là bằng chứng endpoint đang phục vụ. DNS và load balancer thay đổi bất đồng bộ; certificate có thể chưa được cấp, backend có thể chưa ready và network access có thể bị policy chặn.

### Desired state khác observed state

| Lớp | Desired | Observed cần xác minh |
| --- | --- | --- |
| DNS | Hostname trỏ gateway target được duyệt | Resolver của đúng network thấy record đúng, TTL phù hợp |
| Gateway | Host/path gắn listener và backend | Gateway được programmed/accepted, address khả dụng theo controller |
| TLS | Certificate cho hostname | TLS handshake và hostname validation thành công |
| Backend | Service có ready endpoints | Traffic thật tới đúng workload, smoke test pass |
| Security | Chỉ caller được phép truy cập | Positive/negative access tests đúng từ các vùng mạng |
| Catalog | Endpoint và owner đã đăng ký | Metadata khớp provider, không có link tự suy đoán |

Mục đích của trạng thái `READY` phải được ghi rõ trong **output contract**, thay vì dùng như một badge chung thiếu kiểm chứng.

## 4. Mô hình tên: service, namespace, environment, domain

Một IDP nên đưa ra **quy tắc đặt tên ổn định, dễ hiểu, chống trùng và có khả năng mở rộng**. Nếu mỗi nhóm tự tạo tên DNS, các service có thể đụng nhau hoặc bị gán sang owner khác khi chuyển đội.

### Các lớp tên không nên nhập nhằng

| Định danh | Ví dụ | Vòng đời và phạm vi |
| --- | --- | --- |
| Catalog service ref | `component:default/orders-api` | Identity nghiệp vụ, có owner/relations |
| Workload name | `orders-api` | Định danh triển khai trong một runtime scope |
| Kubernetes namespace | `checkout-prod` | Phạm vi API/policy, không mặc nhiên là trust boundary hoàn chỉnh |
| Kubernetes Service name | `orders-api` | Tên đích nội bộ trong namespace |
| Internal DNS | `orders-api.checkout-prod.svc.cluster.local` | DNS của cluster; suffix phụ thuộc cấu hình |
| Custom private FQDN | `orders.prod.corp.example.com` | Tên riêng trong zone do tổ chức quản lý |
| Public FQDN | `api.example.com` | Tên được phép xuất bản ra Internet |
| Endpoint URL | `https://orders.prod.corp.example.com/v1` | Scheme, host, port/path và contract |
| Resource ID của provider | ID LoadBalancer/Gateway/service thật | Identity hạ tầng để reconcile/audit |

Trong Kubernetes, hậu tố mặc định thường là `cluster.local` nhưng **cluster domain có thể được cấu hình khác**. Tên Service ngắn như `orders-api` được phân giải dựa trên DNS search path của pod, nên việc dựa vào short name dễ gây nhầm khi cross-namespace; sử dụng FQDN hoặc tên có namespace khi cần rõ ràng.

### Nguyên tắc đặt tên

- Phân biệt rõ **dev, staging, production, preview**; tránh tên không có môi trường cho endpoint không phải production.
- Kiểm tra tên theo DNS label/domain rules mà provider sử dụng; không dùng tên hiển thị có dấu, khoảng trắng hoặc ký tự không hợp lệ làm FQDN tự động.
- Dùng catalog identity/owner để resolve resource scope, không để client tự quyết định mọi phần hostname.
- Tránh đưa tên cá nhân hoặc dữ liệu nhạy cảm vào hostname.
- Không tái sử dụng hostname đang có consumer nếu chưa có kế hoạch chuyển chủ và kiểm chứng.
- Tách tên ổn định hướng consumer khỏi đích vật lý biến động (IP/instance/pod).

**Domain không chỉ là một chuỗi.** Nó thuộc zone có owner, quyền cập nhật, certificate policy, lịch sử, quy tắc delegation và xử lý xung đột.

## 5. Phân loại điểm truy cập và ranh giới tin cậy

Một workload có thể cần một hoặc nhiều loại exposure, nhưng không nên được public mặc định chỉ vì mở cổng HTTP.

| Loại endpoint | Consumer | Mặc định đề xuất | Guardrail |
| --- | --- | --- | --- |
| **No inbound** | Worker/cron không nhận request | Không tạo hostname HTTP | Không mở ingress vô lý |
| **Cluster-private** | Pod trong namespace/cluster hợp lệ | Kubernetes Service / mesh identity | NetworkPolicy, workload identity, namespace rules |
| **Org-private** | Client trong mạng tổ chức/VPC/private network | Private DNS + internal gateway/LB | VPN/private connectivity, auth, TLS |
| **Partner** | Đối tác cụ thể | Gateway riêng có kiểm soát | Auth/mTLS/OAuth phù hợp, ACL, quota, approval |
| **Internet-public** | Client ngoài Internet | Chỉ khi có phê duyệt và use case | WAF/gateway, rate limit, auth, abuse monitoring, TLS |
| **Admin/management** | Operator hoặc automation đáng tin | Không ghép với endpoint nghiệp vụ công khai | Admin identity, audit, network isolation |
| **Observability** | Collector/scraper được cấp quyền | Internal path/binding | Không phơi raw metrics hoặc debug ra Internet |

Ví dụ `payment-events-worker` không cần tạo `worker.prod.example.com` chỉ vì nó có cổng metrics. Phân loại phải xuất phát từ **cách người dùng hoặc hệ thống thực sự kết nối**, không từ danh sách cổng mà container mở.

### Internal không tự động là trusted

Một API chạy sau private gateway vẫn có thể bị gọi bởi workload nội bộ bị xâm phạm. Nên kết hợp network reachability với **caller authentication, authorization, mTLS hoặc token validation** tùy mô hình, thay vì coi “nằm trong cùng VPC” là bằng chứng được phép.

## 6. Đường đi của request: DNS chỉ là một bước

Với một API private, request có thể đi theo đường sau:

~~~mermaid
flowchart TD
    A[Consumer app / browser trên mạng được phép] --> B[DNS resolver đúng zone]
    B --> C[Gateway/LB address]
    A -->|HTTPS tới hostname| C
    C --> D[Gateway listener + routing rule]
    D --> E[Service backend / load balancing]
    E --> F[Ready instances]
    X[Certificate + auth + policy] -.-> C
    Y[Network policy + service identity] -.-> E
    Z[Catalog / trace + logs + metrics] -.-> A
    Z -.-> F
~~~

Điểm cần nhớ: **trình phân giải DNS trả record, không chuyển tiếp HTTP request**. Client sử dụng kết quả DNS để mở kết nối. Gateway kiểm tra SNI/Host/path/header/protocol và chọn backend theo cấu hình. Service discovery bên trong cluster có thể tiếp tục phân phối tới một tập endpoint đang ready.

Nếu DNS đúng nhưng gateway thiếu route, client có thể nhận 404 từ gateway. Nếu gateway đúng nhưng backend không ready, có thể nhận lỗi upstream như 503. Nếu certificate sai, TLS handshake có thể thất bại **trước khi gửi HTTP request**. Vì vậy cần kiểm tra từng lớp thay vì chỉ “ping host”.

## 7. DNS record và TTL: những gì nền tảng phải biết

DNS có các record thường gặp:

| Loại | Chức năng | Cạm bẫy |
| --- | --- | --- |
| `A` | Tên → IPv4 | IP có thể đổi khi thay LB/provider |
| `AAAA` | Tên → IPv6 | Client IPv6 cần route/firewall thực sự khả dụng |
| `CNAME` | Alias một tên → tên khác | Thường không dùng tại zone apex theo DNS thông thường; một số provider có ALIAS/ANAME riêng |
| `SRV` | Công bố target/port cho giao thức client hỗ trợ | Phần lớn HTTP client không tự dùng SRV chỉ vì record tồn tại |
| `TXT` | Metadata/chứng minh ownership hoặc DNS challenge | Không chứa secret nhạy cảm tùy tiện |
| `CAA` | Giới hạn CA được phép cấp chứng chỉ cho domain | Có thể khiến cấp certificate thất bại nếu cấu hình sai |
| `NS` | Delegate zone cho nameserver | Lỗi delegation có thể làm mất phân giải cả zone |

Một HTTP URL như `https://orders.prod.corp.example.com` không cần DNS chứa port 443; scheme và URL semantics quyết định cổng mặc định. Với ứng dụng yêu cầu port khác, hợp đồng endpoint phải công bố port, protocol và gateway policy.

### TTL không bảo đảm đổi route đồng loạt

**Time to Live (TTL)** mô tả thời gian cache DNS có thể giữ bản ghi theo quy tắc resolver, nhưng client, local resolver, hệ điều hành, thư viện và proxy có thể cache hoặc duy trì kết nối theo cách khác nhau. TTL ngắn cũng không bảo đảm mọi request chuyển sang đích mới tức thì; TTL dài có thể kéo dài quá trình cutover. Ngoài ra còn có **negative caching** với câu trả lời không tồn tại tên.

Do đó DNS đổi đích không nên là cơ chế rollback/canary chính nếu cần điều khiển traffic tức thì. Với HTTP, một gateway hỗ trợ weighted routing/traffic splitting thường có khả năng quan sát và kiểm soát tốt hơn; khi thay đổi DNS thực sự cần chuẩn bị khoảng coexistence và đo resolver behavior.

### Đừng dùng round-robin DNS như thay thế health-aware routing

Nhiều bản ghi A/AAAA có thể phân phối client giữa các địa chỉ, nhưng DNS không tự hiểu readiness của pod hoặc business SLO. Các cơ chế LB hoặc health-checked DNS routing nếu có là capability riêng của nhà cung cấp; phải được kiểm tra tính nhất quán, failover và SLA thực tế.

## 8. Quản trị zone, quyền tạo hostname và phân quyền theo môi trường

Một zone DNS có thể do platform, network team hoặc một đơn vị chuyên trách sở hữu. Developer cần self-service nhưng không nên có quyền tùy ý sửa toàn bộ zone.

### Quy trình giao quyền

1. Platform đăng ký **approved zones** và đặc tính: public/private, environment, region, DNS provider, certificate issuer được phép.
2. Mỗi hostname request phải gắn service identity, owner, workload, environment và loại exposure.
3. Backend xác thực caller có quyền quản lý service/team và namespace tương ứng.
4. Policy kiểm tra naming convention, data classification, quyền zone và hostname collision.
5. DNS controller/worker dùng credential giới hạn scope để tạo hoặc cập nhật record được ủy quyền.
6. Operation lưu record ID/zone ID, target thực và bằng chứng ownership.
7. Portal/catalog hiển thị hostname đang requested, programmed, verified hay bị chặn.

Một yêu cầu như `orders.prod.corp.example.com` không nên được cấp cho đội Finance chỉ vì họ là developer hợp lệ. **Hostname ownership** có thể liên quan thương hiệu, quyền truy cập sản phẩm, dữ liệu và trust boundary, không đơn thuần là string uniqueness.

### Cơ chế chống chiếm tên

- Có **reservation nguyên tử** theo zone và FQDN; tránh hai operation cùng chọn một host.
- Không chuyển host đã gán sang owner khác chỉ vì repository cũ bị xóa.
- Khi đổi target, kiểm tra resource revision và owner thật, không dựa request field tự khai.
- Khi decommission, xóa các alias trỏ đến endpoint đã giải phóng để tránh **dangling DNS/subdomain takeover**.
- Quản lý TTL, certificate revocation/expiry và external references trong quy trình đổi chủ.
- Audit mọi record change, người yêu cầu, người duyệt và provider result.

## 9. Private DNS, public DNS và split-horizon

Một tên có thể được phân giải khác nhau tùy mạng. **Split-horizon DNS** là cấu hình mà cùng tên hoặc một namespace tên có câu trả lời khác theo phía resolver. Nó hữu ích khi muốn client trong mạng riêng tới private LB, nhưng làm tăng độ khó chẩn đoán.

| Mô hình | Ví dụ | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| Tách FQDN theo phạm vi | `orders.prod.corp.example.com` so với `api.example.com` | Rõ consumer và exposure | Developer cần hiểu tên phù hợp |
| Split-horizon cùng FQDN | `orders.example.com` ra private/public target khác nhau | Client có thể dùng cùng URL | DNS cache, resolver đường đi, TLS và kiểm thử phức tạp |
| Cluster-local DNS | `orders-api.checkout-prod.svc.cluster.local` | Tích hợp Service discovery | Thường chỉ có ý nghĩa trong phạm vi cluster/network tương ứng |
| Multi-zone private DNS | Private zones theo VPC/region | Kiểm soát phạm vi và quyền | Cần DNS forwarding, peering, collision management |

**Không suy “private DNS” đồng nghĩa private network đã kết nối được.** Resolver có thể trả IP nội bộ, nhưng route table, security group, firewall, network policy, identity và TLS vẫn phải phù hợp. Một người dùng ở VPN không đúng DNS resolver có thể nhìn thấy `NXDOMAIN` trong khi pod trong cluster phân giải bình thường.

### Quy tắc chẩn đoán

Khi developer báo “DNS không chạy”, cần hỏi **đã truy vấn từ đâu**: pod trong namespace, bastion trong VPC, workstation VPN hay Internet. Truy vấn từ laptop dùng public resolver không thể chứng minh private zone được cấu hình sai.

## 10. Khám phá dịch vụ trong Kubernetes: Service và EndpointSlice

Trong Kubernetes, **Service** là một đối tượng cung cấp cách truy cập ổn định tới một tập backend. Một Service thường có selector để chọn pod; controller duy trì thông tin endpoint tương ứng. **EndpointSlice** biểu diễn các endpoint được gắn với Service và là phần quan trọng của discovery/routing trong triển khai hiện đại.

### Ví dụ Service nội bộ

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: checkout-prod
  labels:
    app.kubernetes.io/name: orders-api
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Với điều kiện cluster DNS hoạt động và có pod mang đúng label/port, client trong cluster có thể gọi tên như `orders-api.checkout-prod.svc.cluster.local` (thay cluster domain nếu khác). Service `ClusterIP` không tự tạo Internet-facing endpoint.

**Selector không phải chính sách bảo mật.** Pod có label trùng và thuộc cùng namespace có thể được chọn tùy trạng thái; cần quyền kiểm soát deployment/label, NetworkPolicy, service account và readiness. Service object tồn tại cũng không chứng minh có endpoint ready hoặc ứng dụng xử lý request đúng.

### Service discovery và readiness

Readiness probe thường ảnh hưởng việc một pod được xem là sẵn sàng nhận traffic; quá trình phản ánh qua endpoint controller/kube-proxy hoặc dataplane tương ứng có độ trễ. Khi deploy, cần kiểm tra **ready endpoints và traffic** thay vì chỉ `kubectl get service` trả object.

### Headless Service

Với `clusterIP: None`, DNS có thể cung cấp thông tin endpoints trực tiếp thay vì một ClusterIP ảo. Cách này hữu ích cho một số hệ thống stateful/client-side discovery, nhưng client phải xử lý nhiều endpoint, churn và health đúng cách. **Không dùng headless Service làm default cho HTTP API** khi không có nhu cầu cụ thể.

## 11. Khám phá dịch vụ không đồng nghĩa một HTTP gateway

Trong một cluster, Service DNS có thể đủ cho kết nối service-to-service, nhưng external client cần **ingress/routing layer**. Cần phân biệt:

| Thành phần | Vai trò | Không mặc nhiên làm |
| --- | --- | --- |
| Kubernetes Service | Cung cấp endpoint/virtual service cho backend | Không tự xác thực user hoặc cấp public hostname |
| Ingress controller | Định tuyến HTTP(S) theo Ingress rules | Không nhất thiết cung cấp mọi policy API phức tạp |
| Gateway/API gateway | Listener, route, TLS, policy, observability theo capability | Không thay service authorization ở backend |
| Load balancer | Phân phối kết nối tới targets | Không tự hiểu business auth |
| Service mesh | Identity/transport/routing giữa workloads theo cấu hình | Không tự giải quyết catalog ownership hoặc public DNS |
| DNS controller | Đồng bộ record với desired resources | Không bảo đảm certificate và backend healthy |
| Certificate controller | Cấp/gia hạn certificate theo issuer/ownership | Không thay authorization của người gọi |

Một tổ chức có thể dùng một số trong các thành phần trên, không bắt buộc dùng tất cả. Ví dụ managed container runtime có thể tích hợp HTTPS endpoint và routing, trong khi Kubernetes cluster dùng Gateway API hoặc Ingress controller. **Hợp đồng với developer nên tập trung vào exposure, host, protocol, auth và routing semantics**, không ép mọi người biết tên controller cụ thể.

## 12. Ví dụ Gateway API cho HTTP endpoint

Kubernetes Gateway API là mô hình tài nguyên định nghĩa Gateway/Route và các quan hệ gắn listener-backend. Sau đây là **ví dụ HTTPRoute** để minh họa route tới `orders-api`. Điều kiện tiên quyết là cluster đã cài các Gateway API CRD và controller hỗ trợ version/feature tương ứng.

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-api
  namespace: checkout-prod
spec:
  parentRefs:
    - name: internal-gateway
      namespace: platform-gateways
  hostnames:
    - orders.prod.corp.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /v1
      backendRefs:
        - name: orders-api
          port: 80
~~~

**Đoạn này không tự tạo Gateway, listener, DNS record hoặc TLS certificate.** Gateway ở namespace `platform-gateways` phải cho phép route từ namespace `checkout-prod` qua quy tắc `allowedRoutes` và listener phù hợp; controller có thể yêu cầu cấu hình TLS/policy ở resource khác. Việc gắn Route và đọc điều kiện status phải được kiểm chứng trên controller/version cụ thể.

### Cần kiểm tra thực tế

- `Accepted`: route có được Gateway chấp nhận theo quyền namespace và listener?
- `ResolvedRefs`: backend Service/reference có tồn tại và được resolve đúng?
- `Programmed` hoặc điều kiện tương đương của Gateway/controller: dataplane đã nhận cấu hình?
- Hostname và TLS: DNS record/resolver nào trỏ đến Gateway address?
- Authorization: client được phép có identity/credentials gì?
- Readiness: backend còn endpoints ready và smoke request đúng version?

Không có một status condition đơn lẻ bảo đảm end-to-end business SLO. Kết hợp Gateway/controller status, DNS/TLS verification và test request từ network scope thích hợp.

## 13. Ingress là lựa chọn khác, không phải tên gọi đồng nghĩa với DNS

Nếu tổ chức dùng Kubernetes Ingress controller, có thể tạo một Ingress với host và path:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders-api
  namespace: checkout-prod
spec:
  ingressClassName: internal
  tls:
    - hosts:
        - orders.prod.corp.example.com
      secretName: orders-api-tls
  rules:
    - host: orders.prod.corp.example.com
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: orders-api
                port:
                  number: 80
~~~

**Điều kiện tiên quyết:** có IngressClass/controller đúng, certificate Secret hiện hữu/được cấp hợp lệ, DNS trỏ tới entrypoint của controller và policy cho phép exposure. `tls.secretName` chỉ nói nơi controller lấy certificate; **không tự tạo certificate** nếu chưa có cơ chế cấp phát.

Không nên sinh cả HTTPRoute và Ingress cho cùng hostname mặc định nếu chưa có ownership/routing policy rõ. Hai controller cùng quản một route hoặc hai đường cùng public có thể gây bất nhất, chiếm hostname hoặc tạo lỗ hổng bảo mật.

### Khi nào cần gateway chuyên biệt?

Public API thường cần rate limit, authn/authz, token validation, request limits, WAF, DDoS protection, caching hoặc traffic splitting. Một số controller cung cấp qua policy/extension. IDP nên xuất một `exposureProfile` được hỗ trợ thay vì cho user tự chèn annotation bất kỳ để bật tính năng đặc quyền.

## 14. TLS: tên miền, certificate và đường tin cậy

Với HTTP API, HTTPS là hợp đồng phổ biến. Nền tảng cần giải quyết **certificate issuance/renewal, hostname matching, trust chain, rotation và TLS termination point**.

### Những quyết định bắt buộc

| Quyết định | Những gì phải rõ |
| --- | --- |
| Certificate ownership | Platform, đội bảo mật hay service owner phát hành? |
| Issuer | CA nội bộ, public CA hoặc managed certificate service nào được phép? |
| Domain validation | Ai kiểm soát zone và bằng chứng chứng minh quyền cấp? |
| Termination | TLS kết thúc ở gateway/LB hay đi end-to-end tới backend? |
| Backend transport | HTTP nội bộ, HTTPS, mTLS hoặc protocol khác? |
| Key management | Private key được lưu, rotate, cấp quyền và audit ra sao? |
| Renewal | Tự gia hạn, cảnh báo trước expiry, kiểm tra challenge/DNS? |
| Revocation/incident | Khi key lộ hoặc ownership đổi, thay thế và giảm ảnh hưởng thế nào? |

**DNS resolve đúng không chứng minh TLS đúng.** Client xác minh certificate hợp lệ cho hostname theo trust store của nó. Một certificate hết hạn, không có hostname trong Subject Alternative Name hoặc chuỗi CA không được tin có thể khiến kết nối thất bại ngay cả khi gateway và backend hoạt động.

### Không nhầm TLS với quyền ứng dụng

HTTPS mã hóa và xác thực endpoint máy chủ (theo cơ chế trust phù hợp), nhưng không tự chứng minh **client có quyền xem đơn hàng**. API vẫn cần xác thực caller và authorization ở lớp thích hợp. mTLS có thể chứng minh danh tính workload/client certificate trong mô hình đã triển khai, nhưng policy phải map identity tới quyền nghiệp vụ.

### Quản lý wildcard certificate

Wildcard certificate có thể giảm công việc cấp phát cho nhiều subdomain, nhưng quyền sử dụng private key trên diện rộng làm tăng blast radius. Nếu dùng, cần ranh giới issuer/secret access và giới hạn delegation rõ; không chia sẻ private key cho mọi team để tự phát hành endpoint.

## 15. Tự động hóa DNS và certificate nhưng vẫn bảo vệ quyền quản trị

Một IDP có thể tích hợp **DNS controller** (ví dụ hệ sinh thái ExternalDNS trên Kubernetes) và **certificate controller** (ví dụ cert-manager) hoặc các dịch vụ tương đương. Các hệ thống này có khả năng và cấu hình phụ thuộc phiên bản/provider. Việc đề cập chúng là **mẫu kiến trúc**, không khẳng định một template YAML cụ thể sẽ hoạt động trên mọi cluster.

### Luồng tự động hóa lý tưởng

~~~mermaid
sequenceDiagram
    participant U as Developer / Portal
    participant A as IDP API
    participant P as Policy + Hostname Registry
    participant G as Gateway / Runtime Controller
    participant N as DNS Provider
    participant T as Certificate Issuer
    participant V as Verifier
    U->>A: Request internal HTTPS endpoint
    A->>P: Owner, zone, collision, exposure authorization
    P-->>A: Reserved host + approved profile
    A->>G: Route + TLS desired state
    G-->>A: Gateway address/status
    A->>N: Ensure DNS record with scoped identity
    A->>T: Request certificate per issuer policy
    N-->>V: DNS observed via appropriate resolver
    T-->>V: Certificate issued/attached
    V->>G: HTTPS request + backend contract test
    V-->>A: Verified or partial/blocking reason
    A-->>U: Status + actual endpoint URL
~~~

Tùy controller, việc tạo route, certificate và DNS có thể diễn ra đồng thời và phụ thuộc vào nhau; thứ tự phải theo **provider-specific prerequisites**. Ví dụ ACME DNS challenge có thể cần đặt TXT record tạm để xác minh quyền domain trước khi certificate được cấp. Không thiết kế orchestrator cứng nhắc đến mức tạo deadlock.

### Nguyên tắc bảo mật controller

- DNS controller chỉ có quyền sửa các zone/record scope được giao, không dùng admin credential toàn bộ domain.
- Certificate controller chỉ được dùng issuers và secret namespaces đã duyệt.
- Không cho untrusted manifest chỉ định arbitrary host có thể dẫn đến cấp certificate cho domain đội khác.
- Mọi record, certificate, owner và resource ID được lưu trong operation/audit inventory.
- Có cơ chế revoke, rotation, rate limiting và ngăn controller tạo vô hạn records.
- Khi ghi record thất bại, không báo endpoint READY chỉ vì HTTPRoute đã được tạo.

## 16. Authorization: DNS không phải bằng chứng được phép truy cập

Một thiết kế an toàn phải tách các quyết định:

1. **Ai được xin hostname?** Được xác minh bằng SSO/workload owner và policy zone.
2. **Ai được tạo route trên gateway?** Phụ thuộc Kubernetes RBAC/controller policies hoặc provider IAM.
3. **Ai có thể mở kết nối mạng?** Phụ thuộc VPN/VPC/firewall/NetworkPolicy/security groups.
4. **Client nào được gateway chấp nhận?** Phụ thuộc mTLS/OIDC/API key/identity policy theo trường hợp.
5. **Client nào được xem/sửa dữ liệu?** Do application/service authorization quyết định.
6. **Ai được thay endpoint hoặc certificate?** Cần quyền cập nhật resource/approval riêng.

Một workload internal đã dùng TLS và private network vẫn cần authorization cho API chứa dữ liệu nhạy cảm; ngược lại, endpoint public có thể công khai một số thông tin được phép nhưng vẫn phải bảo vệ các thao tác ghi.

### Ví dụ ranh giới mạng bằng NetworkPolicy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-from-gateway
  namespace: checkout-prod
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  policyTypes: [Ingress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example/network-zone: internal-gateway
          podSelector:
            matchLabels:
              app.kubernetes.io/component: gateway
      ports:
        - protocol: TCP
          port: 8080
~~~

Đây là ví dụ **ingress isolation trong Kubernetes**, không thực thi nếu CNI/provider không hỗ trợ NetworkPolicy hoặc labels không khớp. Một phần tử chứa cả namespaceSelector và podSelector yêu cầu pod phù hợp **trong namespace phù hợp**; tách thành hai phần tử sẽ mở rộng điều kiện theo dạng OR. Rule không kiểm soát egress; cần chính sách egress riêng nếu contract yêu cầu.

### Cần test phủ định

Request từ client **không có quyền** phải bị chặn; không đủ chỉ kiểm tra client đúng quyền kết nối thành công. Test phải có cả đường khác gateway, IP trực tiếp nếu reachable, HTTP host header không hợp lệ và namespace khác để phát hiện bypass.

## 17. Service discovery cho workload không phải HTTP API

Không phải mọi workload đều cần hostname/HTTP endpoint. Nếu IDP chỉ có nút “Create URL” cho mọi template, worker và batch job dễ bị public sai mục đích.

### Background worker

`payment-events-worker` cần tìm **queue/broker binding**, không nhất thiết cần inbound HTTP endpoint. Runtime có thể cấp `bindingRef=checkout-payment-events` được resolve thành broker endpoint, protocol, identity, topic/queue và retry semantics. Địa chỉ broker có thể là DNS, nhưng quyền tiêu thụ message do broker/IAM quyết định.

### Scheduled job

`daily-reconciliation` cần **schedule ID, trigger, job run history, output location** và dependency bindings. Nếu job không expose HTTP, catalog nên hiển thị next run, last successful period và logs; không tạo URL giả chỉ để điền một field endpoint bắt buộc.

### Stateful dependencies

Database/cache/queue thường có hostname nội bộ hoặc managed connection endpoint; chúng phải có owner, credential references, encryption và access policy. Không lưu plaintext password vào service catalog hoặc YAML sinh từ template.

| Workload | Trường khám phá phù hợp | Điều kiện sẵn sàng |
| --- | --- | --- |
| HTTP API | HTTPS URL, auth profile, contract docs | DNS/TLS/route/ready backend được kiểm chứng |
| gRPC service | Authority, scheme/TLS, port, health/reflection policy | Protocol handshake, status và identity đúng |
| Queue worker | Queue binding, consumer group, broker service ref | Consumer có quyền và kết nối đúng broker |
| Scheduled job | Schedule ref, execution profile, run history link | Schedule programmed; từng run có status riêng |
| Database dependency | Managed endpoint/connection binding, TLS policy | Connectivity và authentication được kiểm chứng |
| VM app | Private host/LB route, service port, health | VM/process/LB route và policy đều đạt |

## 18. Discovery và load balancing khi nhiều instance thay đổi liên tục

Các instance/pod có thể được tạo/xóa vì autoscale, rolling update hoặc node failure. Client không nên phải cập nhật IP bằng tay khi một pod thay thế.

### Các mô hình

- **Server-side load balancing:** client gọi một Service VIP/gateway/LB, dataplane chọn backend đang khả dụng.
- **Client-side discovery/load balancing:** client nhận danh sách endpoints từ DNS/registry và tự chọn; phải xử lý cache, health và re-resolution.
- **Service mesh / proxy:** sidecar hoặc ambient/dataplane cung cấp routing/identity theo cấu hình cụ thể; discovery có thể do control plane đưa tới proxy.
- **Managed service endpoint:** provider công bố hostname ổn định, che giấu instance bên dưới theo hợp đồng.

### Các trường hợp cần thử

| Tình huống | Rủi ro | Cách kiểm chứng |
| --- | --- | --- |
| Pod bị thay và IP cũ biến mất | Client pin IP hoặc connection lâu không refresh | Tạo rollout, quan sát retry/re-resolution |
| Tất cả backend không ready | Gateway 503, request timeout | Alert và error behavior, không route tới pod sai |
| Gateway backend cache chậm | Traffic tới instance đã terminate | Drain test và endpoint propagation |
| Client DNS cache lâu | Tiếp tục gọi LB đã đổi | Test resolver/client behavior, coexistence |
| Long-lived HTTP/gRPC stream | Đứt kết nối khi scale down | Graceful drain và reconnect contract |
| Multi-zone failure | DNS còn đúng nhưng target bị mất | Health-aware LB/failover theo provider SLO |

Một Service name ổn định chỉ giải quyết phần **địa chỉ logic**, không đảm bảo kết nối không đứt hoặc request tự retry an toàn. Client phải có timeout, retry/backoff và idempotency đúng semantics nghiệp vụ.

## 19. Kết nối đa cluster, đa region và cross-platform

Khi IDP phát triển từ một cluster sang nhiều cluster, hoặc dùng cả VM và managed services, service discovery trở nên phức tạp hơn. Một tên `orders-api.checkout-prod.svc.cluster.local` **không mặc nhiên có nghĩa trong cluster khác**.

### Các câu hỏi kiến trúc

1. Client có cần gọi service **cùng cluster**, **khác cluster**, **khác VPC** hay **khác region**?
2. Tên ổn định có phải tồn tại xuyên region không; có một hay nhiều active endpoints?
3. DNS resolution do private zone/forwarder nào chịu trách nhiệm?
4. Traffic routing theo latency, residency, availability hay explicit failover?
5. Thời gian failover và consistency mục tiêu là bao nhiêu; có stateful dependency không?
6. TLS identity/certificate có được tin trên mọi runtime không?
7. Service owner và incident routing được thống nhất qua catalog thế nào?

### Một mô hình identity ổn định, endpoints theo vùng

~~~text
Catalog identity: component:default/orders-api
Consumer contract: HTTPS /v1, identity + data classification

Internal region A: orders.region-a.corp.example.com
Internal region B: orders.region-b.corp.example.com
Global alias (nếu được hỗ trợ): orders.prod.corp.example.com

Routing policy:
  - Chỉ region cho phép theo data residency
  - Health-aware steering khi provider đáp ứng
  - Không tự chuyển vùng nếu dữ liệu/tuân thủ cấm
  - Client timeout/retry và idempotency phù hợp
~~~

Không nên hứa “failover tự động không mất dữ liệu” chỉ vì DNS có health checks. Với dữ liệu có trạng thái, multi-region còn liên quan replication, consistency, RPO/RTO và kiến trúc ứng dụng. Nền tảng phải xác minh yêu cầu data locality và quyền trước khi mở cross-region route.

### Multi-cluster discovery không đồng nghĩa mesh bắt buộc

Một tổ chức có thể dùng private DNS và gateway nội bộ, một số khác dùng mesh hoặc managed service discovery. Lựa chọn phụ thuộc scale, topology, trust model và khả năng vận hành. IDP nên **ẩn phần không cần thiết** nhưng hiển thị giới hạn và điều kiện hỗ trợ.

## 20. Nâng cấp, canary và thay backend mà không đổi identity

Một lợi ích của hostname ổn định là có thể đổi backend/revision mà consumer vẫn dùng cùng URL. Nhưng việc chuyển đổi phải quản lý ở tầng route, TLS, policy và contract API.

### Rollout theo lớp

1. Build image mới và kiểm tra contract với consumer.
2. Deploy bản mới cạnh bản cũ, chờ readiness và quyền đúng.
3. Nếu gateway/controller hỗ trợ, chuyển một phần traffic theo weight/header/route được phê duyệt.
4. So sánh error rate, latency, traffic saturation và business metrics.
5. Tăng traffic theo guardrail; có khả năng rollback route nhanh nếu có sự cố.
6. Sau khi các kết nối cũ được drain, dọn backend cũ theo ownership.
7. Cập nhật catalog observed revision và release notes.

**Không nhất thiết phải đổi DNS** khi chỉ cập nhật image hoặc tỷ lệ traffic trên cùng gateway. DNS thay đổi có độ trễ cache, khó xem như công tắc canary chính xác.

### Khi phải đổi domain hoặc hostname

Ví dụ từ `api.old.example.com` sang `orders.api.example.com`: cần công bố thời hạn hỗ trợ, dual-homing route/certificate, redirect nếu phù hợp giao thức, kế hoạch cập nhật clients và đo usage của tên cũ. Redirect HTTP không tự giúp mọi gRPC client, webhook signer hoặc app pin certificate; cần compatibility tests.

### Version API không nhất thiết nằm trong DNS

Có thể version qua path `/v1`, header/content negotiation hoặc subdomain theo contract. Nên chọn một chiến lược nhất quán với caching, auth, client SDK và lifecycle. Không dùng một DNS name mới cho mỗi deploy revision nếu consumer cần endpoint ổn định, trừ khi đó là cơ chế preview/ephemeral environment được định nghĩa.

## 21. Vòng đời của endpoint: từ yêu cầu tới decommission

Endpoint là một resource có vòng đời, owner và side effects. Đặc biệt **hostname public/private có thể là tài sản dùng lâu dài**, không nên bị xóa tùy tiện khi workflow tạo project gặp lỗi.

### State machine tham khảo

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> AUTHORIZED
    REQUESTED --> BLOCKED
    AUTHORIZED --> RESERVED
    RESERVED --> CONFIGURING
    CONFIGURING --> VERIFYING
    VERIFYING --> READY
    VERIFYING --> PARTIAL_FAILURE
    PARTIAL_FAILURE --> CONFIGURING: Reconcile/retry
    READY --> UPDATING
    UPDATING --> VERIFYING
    READY --> DECOMMISSION_REQUESTED
    DECOMMISSION_REQUESTED --> DRAINING
    DRAINING --> REMOVING
    REMOVING --> RETIRED
    BLOCKED --> [*]
    RETIRED --> [*]
~~~

Một `READY` có thể tiếp tục phục vụ trong khi cấu hình mới ở `UPDATING`; không nên báo endpoint không còn tồn tại vì có một bản update đang chờ. State model thực cần phân biệt active revision và pending revision.

### Cancellation khác decommission

Nếu developer hủy project creation trước handoff, IDP có thể thu hồi hostname reservation và tài nguyên tạm **nếu chứng minh chúng chưa được consumer dùng/đội khác tiếp quản**. Nếu endpoint đã phục vụ production, việc xóa phải qua decommission có owner, thông báo consumer, cutover, certificate/DNS cleanup và audit.

**Xóa Kubernetes Service mà giữ lại public DNS alias tới LoadBalancer hoặc dịch vụ thuê ngoài đã bị giải phóng có thể tạo dangling DNS risk.** Cần inventory và cleanup có điều kiện theo dependency graph, không chỉ xóa object ở tầng đầu tiên.

## 22. Tạo endpoint tự phục vụ: intent schema và policy

Thay vì cho developer nhập arbitrary resource YAML, IDP có thể cung cấp một hợp đồng khai báo **điểm truy cập mong muốn**.

~~~yaml
# Schema nội bộ minh họa; không phải CRD/Backstage API có sẵn
apiVersion: idp.example/v1
kind: ServiceEndpointIntent
metadata:
  serviceRef: component:default/orders-api
  ownerRef: group:default/team-checkout
spec:
  environment: production
  workloadRef: runtime:checkout-prod/orders-api
  exposure:
    profileRef: org-private-http@2.1.0
    hostnameRequest: orders.prod.corp.example.com
    protocol: HTTPS
    port: 443
    route:
      pathPrefix: /v1
  backend:
    servicePort: 80
    readinessRequired: true
  security:
    tlsProfileRef: platform-managed-internal-ca
    authenticationProfileRef: internal-workload-identity
  observability:
    profileRef: standard-http-gateway
~~~

Đây là ví dụ về **intent**, không phải định nghĩa duy nhất cho mọi tổ chức. Việc user nhập `ownerRef`, `hostnameRequest` và `authenticationProfileRef` không tự mang quyền; backend phải resolve và xác thực từng reference.

### Những field không nên để caller tùy ý truyền

- DNS provider credentials và raw zone admin role.
- TLS private key hoặc certificate authority admin secret.
- Gateway class/listener đặc quyền ngoài profile được phép.
- Public IP/load balancer resource IDs do caller tự chọn ngoài ownership.
- Wildcard hostname hoặc host của service khác.
- Bypass authentication, rate limit, security logs hoặc data policy.
- Arbitrary gateway annotations/snippets/shell action chưa được review.

Các yêu cầu khác thường, ví dụ domain của đối tác hoặc mTLS custom, có thể đi theo **approval path** hoặc capability riêng có chủ sở hữu/điều kiện hỗ trợ.

## 23. Quy trình API: validate, reserve, provision, verify, publish

Một API tự phục vụ hiệu quả phải trả trạng thái rõ thay vì chặn HTTP request tới khi mọi provider hoàn tất.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant A as IDP API
    participant I as Identity/Policy
    participant H as Hostname Registry
    participant P as Provisioner
    participant R as DNS/Gateway/TLS Providers
    participant V as Endpoint Verifier
    participant C as Service Catalog
    D->>A: Request endpoint + idempotency key
    A->>I: Verify caller, owner, zone, exposure
    I-->>A: Decision + policy version
    A->>H: Reserve FQDN atomically
    H-->>A: Reservation + ownership token
    A->>P: Create operation plan
    P->>R: Ensure route, DNS, certificate
    R-->>P: Resource IDs + desired/observed status
    P->>V: Verify DNS, TLS, route, authorization
    V-->>P: Evidence PASS/FAIL
    P->>C: Publish verified endpoint metadata
    P-->>A: Final/partial operation status
    A-->>D: Endpoint URL + evidence or remediation
~~~

### Hợp đồng backend cần có

| Điều kiện | Hành vi |
| --- | --- |
| Caller không được quyền hostname | Deny trước side effect |
| Hostname đang do service khác sở hữu | Conflict, không ghi đè |
| Provider tạo LB nhưng DNS API timeout | Giữ resource ID, reconcile, không tạo LB thứ hai |
| Certificate chưa sẵn sàng | Giữ trạng thái verifying, không công bố HTTPS READY |
| Backend chưa ready | Không đánh dấu route verified, có reason code rõ |
| Cùng request retry | Trả cùng operation/result theo idempotency key |
| Client dùng cùng idempotency key cho payload khác | Conflict |
| Cancel khi provision | Dừng bước mới, đánh giá tài nguyên chưa handoff |
| Endpoint đã được consumer sử dụng | Decommission thay vì cleanup vô điều kiện |

### Preview hữu ích

Trước Apply, nên hiển thị FQDN, zone/visibility, owner, gateway profile, TLS issuer, target dự kiến, auth policy, rate limits, tài nguyên sẽ tạo và ảnh hưởng chi phí. Preview phải phân biệt **giá trị ước tính** với thông tin đã được provider cấp phát.

## 24. Output contract và tích hợp service catalog

Service catalog là điểm tìm hiểu dịch vụ và owner, vì vậy endpoint phải xuất hiện ở đây theo trạng thái thực. Không nên lưu URL giả được dựng từ tên service rồi tuyên bố có thể gọi.

### Output mẫu

~~~json
{
  "operationId": "op-endpoint-8127",
  "serviceRef": "component:default/orders-api",
  "environment": "production",
  "endpoint": {
    "url": "https://orders.prod.corp.example.com/v1",
    "hostname": "orders.prod.corp.example.com",
    "exposure": "org-private",
    "protocol": "HTTPS",
    "authenticationProfile": "internal-workload-identity"
  },
  "runtime": {
    "gatewayRef": "gateway:platform-gateways/internal-gateway",
    "backendRef": "service:checkout-prod/orders-api",
    "observedRevision": "runtime-rev-142"
  },
  "verification": {
    "dns": "PASS",
    "tls": "PASS",
    "route": "PASS",
    "authorizedConsumerTest": "PASS",
    "unauthorizedConsumerTest": "PASS"
  },
  "status": "READY"
}
~~~

Đây là **JSON minh họa, không phải dữ liệu thực**; mọi `PASS` chỉ được lưu khi đã có bằng chứng. Một hệ thống thực nên gắn timestamp, profile/policy version, resolver/network vantage và test evidence references; không lưu credential hoặc token trong output.

### Thông tin catalog nên có

- **Service identity và owner**; tài liệu API/consumer contract.
- Endpoint **theo môi trường**, protocol, exposure type và trạng thái.
- Auth requirements và vị trí lấy credential/binding có quyền, **không chứa bí mật**.
- Gateway/DNS provider resource IDs hoặc link chỉ những người có quyền xem.
- Source/desired/observed revisions và thời điểm kiểm chứng cuối.
- Logs/metrics/traces, SLO, incident runbook và đường hỗ trợ.
- Lifecycle: planned, ready, deprecated, retiring, unavailable.

Một service có thể có nhiều endpoints; catalog cần tránh một field `url` duy nhất không có environment dẫn tới việc developer vô tình gọi production từ dev.

## 25. Lỗi thường gặp và cách chẩn đoán theo lớp

Đừng bắt đầu bằng việc xóa/restart workload mỗi khi client báo không gọi được hostname. Hãy đi từ client tới backend theo một đường kiểm tra có thứ tự.

| Triệu chứng | Lớp nghi ngờ | Kiểm tra phù hợp |
| --- | --- | --- |
| `NXDOMAIN` | Zone/delegation/tên/negative cache | Resolver từ đúng mạng, record owner, authoritative zone |
| Resolve ra target cũ | TTL/cache hoặc record chưa reconcile | So authoritative và recursive resolver, connection pooling |
| Timeout khi kết nối | Network, firewall, LB address, route | Reachability từ nguồn, security group, egress |
| TLS hostname mismatch | Certificate/SNI/route host | SAN, SNI, gateway listener và certificate profile |
| TLS expired/not trusted | Issuer/renewal/trust | Certificate chain, trust store, automation events |
| HTTP 404 ở gateway | Host/path route chưa khớp | Host header, path match, route status |
| HTTP 401/403 | Authentication/authorization | Identity, token audience, policy, backend auth |
| HTTP 502/503 | Gateway/backends/not ready | Upstream addresses, ready endpoints, app logs |
| HTTP 504/timeout | Upstream latency, deadlines, network | Traces, gateway timeouts, dependency saturation |
| DNS đúng nhưng client ở VPC khác thất bại | Private routing hoặc zone association | Resolver/route tables/peering/IAM |
| Chỉ lỗi khi rolling update | Drain, endpoint propagation, connection reuse | Readiness timing, in-flight requests, LB health |
| Sau decommission domain trỏ sai | Dangling record/certificate/alias | DNS inventory, ownership, target lifecycle |

Lỗi 5xx có thể xuất phát nhiều tầng; cần correlation ID, gateway logs, upstream metrics và provider state thay vì gán nguyên nhân chỉ bằng status code.

### Kiểm tra DNS từ đúng vị trí

Ví dụ các lệnh **chỉ minh họa cho môi trường mà operator có quyền sử dụng**:

~~~bash
# Truy vấn resolver mặc định của máy đang chạy.
nslookup orders.prod.corp.example.com

# Trên hệ thống có dig: kiểm tra record và TTL trả về.
dig orders.prod.corp.example.com A
dig orders.prod.corp.example.com AAAA
dig orders.prod.corp.example.com CNAME

# Kiểm tra HTTPS ở đúng đường truy cập và hostname.
curl -v --connect-timeout 5 https://orders.prod.corp.example.com/v1/health
~~~

Nếu hostname thuộc private zone, chạy từ đúng pod/VPC/VPN. `curl` tới endpoint có auth có thể trả 401 đúng chính sách; điều này chứng minh một số lớp routing/TLS đã hoạt động chứ không có nghĩa ứng dụng đã trả success nghiệp vụ.

**Không dùng `-k`/`--insecure` làm giải pháp “sửa” TLS trong production.** Nó bỏ xác minh certificate phía client và che mất lỗi tin cậy quan trọng.

## 26. Kiểm thử trước khi phát hành golden path

Một template sinh Service/HTTPRoute và cấu hình DNS phải có **tests ở nhiều tầng**. Không đủ chỉ parse YAML và kiểm tra manifest có trường `host`.

### Ma trận kiểm thử

| Kiểm thử | Điều cần chứng minh |
| --- | --- |
| Naming schema | Hostname hợp lệ, environment rõ, zone đúng |
| Collision/ownership | Không cấp host đã thuộc service khác |
| Authorization | Caller/team khác không chiếm hostname |
| Supported exposure | Worker không có public ingress khi profile không hỗ trợ |
| Service selector | Backend đúng label, port và namespace |
| Gateway route | Host/path match đúng listener và backend |
| TLS | Certificate đúng hostname, issuer/trust, renewal được theo dõi |
| DNS | Record có thể resolve từ resolver thuộc phạm vi cần phục vụ |
| Negative access | Client không được phép bị chặn dù biết FQDN |
| Egress | Consumer ở mạng hợp lệ có route/identity đúng |
| Health | Chỉ backend ready nhận traffic theo semantics của provider |
| Rollout | Không mất traffic ngoài hợp đồng khi instance thay đổi |
| DNS cutover | Cache/TTL và tồn tại song song được quản lý |
| Cross-region policy | Không vô tình route dữ liệu sang region không được phép |
| Partial failure | DNS/TLS/gateway lỗi không tạo duplicate và không báo READY |
| Decommission | Không có dangling DNS/alias hoặc certificate exposure chưa xử lý |

### BDD: tự cấp endpoint nội bộ

~~~text
Given: orders-api thuộc team-checkout và đã có backend ở checkout-prod
And:   requester được phép chọn org-private-http profile
And:   hostname orders.prod.corp.example.com chưa thuộc service khác
When:  developer yêu cầu cấp endpoint HTTPS
Then:  hostname được reserve theo đúng zone và owner
And:   route/gateway/TLS resource được tạo trong scope cho phép
And:   DNS từ resolver nội bộ trỏ đúng target
And:   request có identity hợp lệ tới đúng backend
And:   request từ nguồn không được phép bị chặn
And:   catalog chỉ công bố READY sau khi các kiểm chứng bắt buộc PASS
~~~

### BDD: chặn chiếm hostname

~~~text
Given: orders.prod.corp.example.com đang thuộc component:default/orders-api
And:   service thuộc team-checkout
When:  developer không có quyền từ team khác yêu cầu gắn hostname đó
Then:  API từ chối trước khi sửa DNS hoặc Gateway
And:   original hostname ownership và target không đổi
And:   audit ghi rule ID và denied operation
~~~

### BDD: thay backend có kết nối đang hoạt động

~~~text
Given: orders-api có revision R1 đang phục vụ request
And:   HTTP/gRPC clients dùng hostname ổn định
When:  platform rollout revision R2
Then:  DNS hostname vẫn giữ contract đã công bố
And:   traffic chỉ tới backend ready theo routing policy
And:   in-flight/long-lived connection tuân theo drain deadline
And:   nếu SLI xấu thì có đường rollback/roll-forward rõ
~~~

Các bài end-to-end cần chạy trong sandbox/tenant giới hạn, với zone test, certificate issuer và credentials không có quyền production ngoài phạm vi. Đừng thử chiếm một hostname đang chạy thật để chứng minh policy chặn.

## 27. Trường hợp thực hành: triển khai `orders-api` trong IDP

**Bối cảnh:** đội Checkout đã triển khai HTTP API `orders-api`, worker `payment-events-worker` và job `daily-reconciliation`. Platform cung cấp một cổng tự phục vụ, catalog và runtime profile. Mong muốn là cho các consumer nội bộ gọi API qua HTTPS mà không cần tìm IP pod.

### Bước 1 — Đăng ký identity và owner

Catalog xác nhận `component:default/orders-api` thuộc `group:default/team-checkout`. Runtime có backend `service:checkout-prod/orders-api` với port 80 chuyển tới container port 8080. Owner không được suy từ tên DNS.

### Bước 2 — Chọn exposure đúng nhu cầu

Developer chọn `org-private-http@2.1.0`. API kiểm tra developer thuộc đội có quyền, exposure phù hợp data classification, profile hỗ trợ production và zone `prod.corp.example.com` được quản lý.

### Bước 3 — Reserve hostname và sinh plan

Nền tảng kiểm tra `orders.prod.corp.example.com` chưa có owner khác, tạo reservation nguyên tử và preview: private DNS record, internal gateway route, certificate nội bộ, authentication profile, network rules và tài nguyên dự kiến. Không yêu cầu developer có quyền DNS admin.

### Bước 4 — Cấu hình route và certificate

Provisioner cấp route qua Gateway/Ingress hoặc managed runtime tương ứng. TLS certificate được cấp theo issuer đã duyệt, secret/keys có access control. Gateway gắn hostname/path vào backend đã chọn, không cho developer chỉ định arbitrary backend khác.

### Bước 5 — Đồng bộ DNS

DNS controller tạo record trỏ tới gateway/LB address thực tế. Backend ghi provider record ID và target, rồi thử phân giải qua các resolver nội bộ có ý nghĩa. Nếu resolver ngoài Internet không thấy private name, đó có thể là hành vi **đúng**.

### Bước 6 — Kiểm chứng end-to-end

Verifier thực hiện DNS lookup, TLS handshake/hostname check, request từ caller có quyền, request phủ định từ caller không có quyền, smoke test backend và quan sát metrics. Không công bố READY khi certificate còn pending.

### Bước 7 — Xuất endpoint ra catalog

Catalog hiển thị `https://orders.prod.corp.example.com/v1` ở môi trường production, protocol, owner, authentication requirements, links tới docs, dashboard và observed revision. Worker có queue binding riêng; job có schedule/run history riêng, không được cấp hostname public không cần thiết.

### Bước 8 — Vận hành và decommission

Nếu API chuyển cluster, hostname có thể giữ ổn định nhưng route và backend target được cập nhật có kiểm chứng. Nếu service hết sử dụng, owner mở decommission, thông báo consumers, ngừng traffic, xử lý DNS/cert/route và xác minh không còn dangling reference. Không để xóa hạ tầng trước rồi bỏ sót public alias.

## 28. Chỉ số vận hành và trải nghiệm developer

Đội nền tảng nên đo **khả năng tự phục vụ và độ tin cậy thật của kết nối**, không chỉ đếm DNS records đã tạo.

| Chỉ số | Cách đo | Câu hỏi sản phẩm |
| --- | --- | --- |
| Time to first verified endpoint | Từ request hợp lệ tới DNS/TLS/route checks PASS | Developer có thể gọi API nhanh không? |
| Endpoint provisioning success rate | READY/requests theo profile/provider | Golden path có ổn định? |
| DNS propagation/verification delay | Theo zone, resolver vantage và operation | Điểm nghẽn nằm ở đâu? |
| TLS issuance/renewal failure | Theo issuer/profile, sắp expiry | Certificate automation có đáng tin? |
| Gateway route rejection rate | Host/path/parentRef/policy errors | Schema hoặc controller có gây lỗi? |
| Authentication denial by reason | Deny theo rule, exposure | User có hiểu cách lấy quyền không? |
| Backend 5xx/latency at gateway | Theo service/profile và SLO | Có route nhầm hoặc quá tải? |
| DNS target drift | Desired record khác provider observed | Reconciler có hoạt động? |
| Dangling DNS age/count | Record không còn endpoint/owner hợp lệ | Có rủi ro chiếm tên/cleanup thiếu? |
| Cross-network verification coverage | Số scope/VPC được test | Có đang bỏ sót private DNS view? |
| Endpoint change incident rate | Lỗi sau cutover/route rollout | Migration policy cần cải thiện? |
| Support requests per endpoint | Ticket / successful endpoints | Developer có tự chẩn đoán được? |

Metric labels nên dùng các giá trị có cardinality kiểm soát như profile ID, environment, provider, reason code. **Không đưa full hostname tùy ý, user email, request ID, token hoặc payload nghiệp vụ vào metric labels** khi chúng tạo cardinality cao hoặc rò rỉ dữ liệu; chi tiết có thể nằm trong audit/log có quyền truy cập và retention đúng.

### Phản hồi cho developer

Thông báo tốt cần nói rõ: “Domain chưa có record ở private zone”, “Certificate chờ xác minh DNS challenge”, “Gateway route chưa được listener chấp nhận”, “Caller không có quyền dùng endpoint” hoặc “Backend chưa ready”. Một thông báo chung “Service unavailable” làm developer phải nhờ platform điều tra mọi lỗi nhỏ.

## 29. Các phản mẫu dễ gặp

| Phản mẫu | Vì sao nguy hiểm | Thiết kế thay thế |
| --- | --- | --- |
| Coi catalog URL là bằng chứng endpoint đang chạy | Metadata có thể stale hoặc do user tự khai | Provider readback + verifiedAt |
| Hard-code pod IP vào ứng dụng | IP thay đổi khi rollout/scale | Service identity và discovery |
| Cho developer sửa mọi DNS zone | Dễ chiếm tên/ảnh hưởng đội khác | Scoped zone/hostname authorization |
| Tạo public LB chỉ vì container mở HTTP | Phơi dữ liệu và tăng attack surface | Private/no ingress mặc định |
| “DNS hoạt động thì API an toàn” | DNS không xác thực caller | Identity, network policy, authz |
| Chỉ tạo Ingress mà không kiểm tra TLS/DNS | Route chưa sử dụng được | End-to-end verification |
| CNAME ở zone apex không xét DNS rules | Có thể không hợp lệ với DNS chuẩn | A/AAAA hoặc ALIAS/ANAME do provider hỗ trợ |
| TTL thấp nghĩa là cutover tức thì | Client cache/kết nối cũ vẫn tồn tại | Coexistence và controlled gateway routing |
| Có TLS thì không cần API auth | TLS không tự cấp quyền nghiệp vụ | Authn/authz phù hợp |
| Một hostname chung cho dev và production | Dễ gọi sai môi trường, lẫn dữ liệu | Naming/environment contract |
| Copy wildcard certificate vào mọi repo | Lộ private key ảnh hưởng diện rộng | Central certificate management |
| Không phân biệt 404 gateway với backend 404 | Điều tra sai thành phần | Correlation, route/upstream logs |
| Multi-cluster dùng lại `cluster.local` tùy tiện | Không có namespace discovery toàn cục | Explicit cross-cluster routing |
| Worker/cron bắt buộc có HTTP endpoint | Mở ingress không cần thiết | Queue/schedule discovery contract |
| Xóa Service nhưng giữ CNAME trỏ endpoint cũ | Dangling DNS và takeover risk | Dependency-aware decommission |
| Ghi READY khi DNS provider trả 200 | Chưa có TLS/route/consumer test | Observed state + smoke/access tests |

## 30. Checklist triển khai điểm truy cập an toàn, tự phục vụ

### Tên và quyền

- [ ] Có quy ước tên workload, namespace, environment, FQDN và service identity ổn định.
- [ ] Zone được phân loại public/private, owner và DNS provider được quản lý.
- [ ] Hostname request có reservation nguyên tử và kiểm tra ownership/collision.
- [ ] Caller/owner authorization không dựa duy nhất vào tên hoặc input client.
- [ ] Các record, gateway targets và certificate có provider IDs/ownership evidence.

### Discovery, routing và bảo mật

- [ ] Phân biệt service catalog discovery với runtime DNS và endpoint routing.
- [ ] Workload không cần inbound không bị tạo public URL.
- [ ] Service/backend selector, ports, ready endpoints và network scope được kiểm tra.
- [ ] Gateway/Ingress route có listener, hostname, path, backend và controller status đúng.
- [ ] DNS record được xác minh từ resolver phù hợp private/public zone; có kế hoạch TTL/caching.
- [ ] TLS certificate đúng hostname, issuer/trust, renewal và secret access.
- [ ] Authn/authz, rate limits, network policy và negative access tests phù hợp exposure.
- [ ] Multi-region/multi-cluster chỉ được dùng khi đã xác minh topology và data policy.

### Vòng đời và vận hành

- [ ] Self-service API có validate, plan, idempotency, operation status, provider readback.
- [ ] Catalog hiển thị endpoint theo môi trường, owner, auth contract và observed revision.
- [ ] Provisioning error có reason code rõ cho DNS, certificate, gateway hoặc backend.
- [ ] Canary/rollout không dựa sai vào DNS TTL để điều khiển traffic tức thì.
- [ ] Decommission kiểm tra consumers, route, certificate và dangling DNS theo ownership.
- [ ] Có test cả nguồn được phép và không được phép, thử timeout/partial failure và cache cũ.
- [ ] Theo dõi provisioning latency, TLS renewal, DNS drift, gateway errors và DX feedback.
- [ ] Có runbook và escalation route cho DNS/network/platform/application team.

### Câu hỏi tự luyện

1. Vì sao service đã ở trạng thái `Running` nhưng vẫn chưa đủ điều kiện để portal công bố endpoint `READY`?
2. Khác nhau thế nào giữa catalog entity `orders-api` và FQDN nội bộ của Kubernetes Service?
3. Vì sao một DNS record A đúng không chứng minh kết nối HTTPS và authentication đang hoạt động?
4. Khi `orders.prod.corp.example.com` chỉ tồn tại ở private zone, dùng public resolver thấy `NXDOMAIN` có nhất thiết là lỗi không?
5. Nếu route HTTPRoute không được Gateway chấp nhận, cần xem những điều kiện và quyền nào?
6. Khi đổi gateway target, tại sao TTL thấp không bảo đảm mọi client chuyển ngay?
7. Có nên cấp hostname public cho một queue worker chỉ để scraper lấy metrics?
8. Khi decommission API, điều gì xảy ra nếu giữ lại CNAME trỏ vào một target đã bị giải phóng?
9. Nếu public API có TLS hợp lệ nhưng caller không có quyền đọc tài nguyên, tầng nào phải chặn?
10. Tại sao multi-region DNS failover chưa đủ chứng minh business RPO/RTO?

**Kết luận:** thiết lập khám phá dịch vụ, tên miền và điểm truy cập là quá trình thiết kế **hợp đồng kết nối** của nền tảng thực thi, không chỉ một thao tác tạo DNS record. Internal Developer Platform cần duy trì identity/owner ổn định trong service catalog, cung cấp discovery và routing theo runtime, cấp hostname/TLS với quyền tối thiểu, xác minh khả năng truy cập từ đúng mạng và quản lý đầy đủ vòng đời từ tạo mới đến decommission. Khi các bước được gói vào project template, self-service API, policy và observability, developer có thể kết nối các dịch vụ qua golden paths mà không phải tự vận hành DNS/Gateway hoặc đánh đổi an toàn của môi trường dùng chung.
