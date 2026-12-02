# Lựa chọn controller được duy trì và lập kế hoạch chuyển đổi theo khả năng tương thích

## Mục tiêu học tập

Kubernetes cung cấp tài nguyên **Ingress** và hệ sinh thái **Gateway API** để mô tả cách đưa lưu lượng HTTP/HTTPS (và một số giao thức khác khi sử dụng Gateway API) tới Service. Nhưng tài nguyên API chỉ là **trạng thái mong muốn**: phải có **controller và dataplane thực sự** diễn giải nó, cấp địa chỉ, cấu hình proxy/load balancer, cập nhật trạng thái và xử lý lưu lượng. Khi controller không còn được duy trì, có lỗ hổng bảo mật hoặc không hỗ trợ phiên bản Kubernetes hiện tại, việc manifest vẫn được API server chấp nhận **không đủ chứng minh hệ thống vận hành an toàn**.

Bài thuộc chương **Ingress và Gateway** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Bài liên kết Pod, Deployment, Service, networking, scheduling, RBAC, autoscaling, TLS và quy trình triển khai/cập nhật/giám sát/khắc phục sự cố theo nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

Mục tiêu sau bài:

1. Phân biệt **Ingress API**, **Ingress controller**, **Gateway API**, **Gateway controller** và proxy/dataplane.
2. Đánh giá một controller theo **vòng đời bảo trì, bản vá bảo mật, hỗ trợ Kubernetes, Gateway API conformance, hệ sinh thái tích hợp và năng lực vận hành**, không chỉ theo độ phổ biến.
3. Nhận biết tình trạng ngừng bảo trì của **dự án cộng đồng Ingress NGINX** và tránh đánh đồng với những sản phẩm NGINX có chủ sở hữu/chu kỳ release khác.
4. Lập kiểm kê Ingress, class, controller flags, annotations, custom CRDs, TLS, DNS, authentication, rate limiting, redirect/rewrite, gRPC và traffic policies trước khi chuyển đổi.
5. Xây dựng **ma trận tương thích từng tính năng**, chỉ rõ mapping đầy đủ, mapping có thay đổi hành vi, cần extension hoặc chưa hỗ trợ.
6. Thiết kế **chạy song song controller**, kiểm thử trên endpoint riêng, chuyển traffic theo từng nhóm dịch vụ, quan sát SLO và rollback có kiểm soát.
7. Đọc được `GatewayClass`, `Gateway`, `HTTPRoute`, `IngressClass`, status conditions/Events và chẩn đoán 404, 503, lỗi TLS, DNS, cấu hình bị bỏ qua.
8. Thực hành chuyển một route cơ bản từ Ingress sang Gateway API **trong namespace lab**, không đụng ingress/DNS/controller đang phục vụ production.

## 1. Phân biệt API, controller và dataplane

### 1.1. Ingress có sẵn không có nghĩa đã có Ingress controller

Một Ingress resource chuẩn khai báo:

- Hostname mà client gọi tới.
- Điều kiện đường dẫn HTTP, ví dụ `/api`.
- Service backend và Service port.
- TLS Secret/hostname và một số hành vi HTTP cơ bản.

**Ingress API `networking.k8s.io/v1` là API ổn định**, nhưng Kubernetes không tự cung cấp một reverse proxy hoạt động chỉ vì bạn tạo Ingress. Cần có một Ingress controller tương thích để quan sát tài nguyên và cấu hình dataplane.

~~~mermaid
flowchart LR
    U["Client ngoài cluster"]
    DNS["DNS / External LB"]
    P["Dataplane do controller quản lý<br/>Envoy / NGINX / HAProxy / cloud LB..."]
    S["Kubernetes Service"]
    A["Pod A"]
    B["Pod B"]
    I["Ingress object<br/>routing + TLS mong muốn"]
    C["Ingress controller<br/>reconcile"]
    U --> DNS --> P --> S
    S --> A
    S --> B
    I -.-> C
    C -.->|"cấu hình"| P
~~~

Ingress là một **hợp đồng API**; controller mới quyết định chi tiết thực thi như TLS termination, health checks, kết nối upstream, xử lý địa chỉ nguồn, cấu hình load balancer, metrics và response khi không có backend.

### 1.2. Gateway API chia trách nhiệm thành nhiều tài nguyên

Gateway API là mô hình hướng vai trò:

| Tài nguyên | Scope | Người quản lý điển hình | Ý nghĩa |
|---|---|---|---|
| `GatewayClass` | Cluster | Platform/cluster admin | Chọn implementation qua `spec.controllerName` và tham số chính sách tương ứng. |
| `Gateway` | Namespace | Platform/network operator hoặc nhóm được ủy quyền | Yêu cầu listener, protocol, port, hostname, TLS, địa chỉ/load balancer. |
| `HTTPRoute` | Namespace | Application team | Quy tắc host/path/header, backend Service, filters và nơi route đính vào. |
| `ReferenceGrant` | Namespace **đích** | Chủ sở hữu tài nguyên đích | Cho phép một số tham chiếu **cross-namespace** như HTTPRoute tới Service/Secret đích theo mô hình quyền. |

~~~mermaid
flowchart TD
    GC["GatewayClass<br/>controllerName"]
    Ctrl["Gateway controller"]
    GW["Gateway<br/>HTTP/HTTPS listeners"]
    R1["HTTPRoute ứng dụng A"]
    R2["HTTPRoute ứng dụng B"]
    Proxy["Dataplane / Load Balancer"]
    SA["Service A"]
    SB["Service B"]
    GC --> Ctrl
    GC --> GW
    Ctrl -.->|"reconcile"| GW
    GW --> R1
    GW --> R2
    Ctrl -.->|"program"| Proxy
    R1 -.-> SA
    R2 -.-> SB
    Proxy --> SA
    Proxy --> SB
~~~

Đây là sơ đồ **quan hệ cấu hình và đường đi ở mức khái niệm**, không phải thứ tự Kubernetes tự gọi HTTPRoute. Dataplane thực tế phụ thuộc implementation; một số controller quản lý proxy trong cluster, số khác điều khiển load balancer cloud/hạ tầng ngoài cluster.

### 1.3. Tên “Ingress”, “NGINX” và “Gateway” không đủ xác định sản phẩm

| Thuật ngữ | Thực chất | Hành động khi kiểm kê |
|---|---|---|
| **Ingress API** | Tài nguyên chuẩn `networking.k8s.io/v1, kind: Ingress` | Xem `IngressClass`, annotations, rules, TLS và controller xử lý. |
| **Ingress NGINX** (`kubernetes/ingress-nginx`) | Dự án controller **cộng đồng** dùng NGINX, đã ngừng bảo trì | Xác minh Pod/image/Helm chart/IngressClass thuộc dự án này; lập kế hoạch rời khỏi. |
| **NGINX Ingress Controller** (`nginx/kubernetes-ingress`) | Một implementation **khác**, do F5/NGINX phát triển | Đánh giá riêng phiên bản, giấy phép, roadmap, hỗ trợ annotation/CRD. |
| **NGINX Gateway Fabric** | Implementation Gateway API riêng | Đánh giá support theo Gateway API version/feature và yêu cầu triển khai riêng. |
| **Gateway API** | Bộ API/CRD chuẩn, không phải một dataplane | Phải cài CRDs và chọn Gateway controller. |
| **Envoy Gateway, Traefik, Cilium, Kong, Istio, cloud controllers...** | Những implementation khác nhau | Kiểm tra từng sản phẩm, phiên bản, conformance và mô hình triển khai; không giả định tương đương. |

**Thông tin vòng đời cần biết, tại thời điểm 29/11/2026:** theo Kubernetes SIG Network và Security Response Committee, dự án cộng đồng **Ingress NGINX đã ngừng bảo trì ngày 24/03/2026**. Những deployment đã cài **không tự ngừng chạy**, image/chart cũ vẫn có thể tồn tại, nhưng **không còn bản cập nhật hoặc vá lỗ hổng bảo mật** từ dự án đó. Điều này **không** có nghĩa Ingress API bị xóa khỏi Kubernetes hoặc mọi controller dùng NGINX đều đã ngừng phát triển.

Nguồn gốc để kiểm tra trạng thái:

- [Kubernetes: Ingress NGINX retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/).
- [Kubernetes: xác nhận ngày nghỉ hưu 24/03/2026](https://kubernetes.io/blog/2026/03/30/kubernetes-v1-36-sneak-peek/).
- [Kubernetes: Ingress API và danh sách ingress controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/).
- [Gateway API: hướng dẫn chuyển từ Ingress](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress/).

**Quy tắc quan trọng:** tên image, repository, Helm chart, class name và controller flags mới đủ giúp xác định implementation. Không chọn một “NGINX khác” chỉ vì chuỗi `nginx` có vẻ quen thuộc.

### 1.4. Ingress API còn tồn tại, nhưng không còn bổ sung tính năng mới

Kubernetes coi Ingress API là **stable nhưng feature-frozen**, khuyến nghị Gateway API cho các yêu cầu mới. “Frozen” **không có nghĩa** mọi Ingress sắp bị xóa hay controller dùng Ingress đều lỗi; thay vào đó, những tính năng nâng cao có thể phụ thuộc vào annotations/CRDs riêng của từng implementation.

Khi thay controller:

- Những trường chuẩn `host`, `path`, `backend.service`, `tls` thường dễ chuyển hơn.
- Rewrite, canary, authentication, custom headers, timeouts, WAF, gRPC tuning, upstream TLS và snippets có thể **khác hoàn toàn giữa controller**.
- Chuyển từ Ingress API sang Gateway API là **thay mô hình tài nguyên**; chuyển từ controller Ingress này sang controller Ingress khác có thể giữ Ingress object nhưng **không giữ semantics của annotations**.

Không có “drop-in replacement 100%” nếu chưa kiểm tra tính năng thật của workload và chính sách bảo mật đi kèm.

## 2. Chọn controller còn được duy trì: tiêu chí và bằng chứng

### 2.1. “Đang chạy” khác “được duy trì”

Một proxy có thể tiếp tục phục vụ request nhiều năm sau khi dự án bị archived. Nhưng điều đó không đủ cho production: CVE mới, Kubernetes API mới, TLS library lỗi thời, image base không được vá và Helm/CRD upgrade không còn người kiểm thử có thể tạo rủi ro.

Nên phân biệt **ba trạng thái**:

1. **Đang chạy:** controller Pod/Deployment có thể Running; proxy có listener và endpoint.
2. **Được hỗ trợ:** nhà cung cấp/cộng đồng công bố release tương thích và có kênh xử lý lỗi cho **phiên bản cụ thể**.
3. **Phù hợp dài hạn:** security response, roadmap, API conformance, CI với Kubernetes, HA/upgrade, quan sát và nguồn lực vận hành phù hợp SLO của tổ chức.

### 2.2. Bảng đánh giá có thể dùng trong hội đồng kỹ thuật

| Nhóm tiêu chí | Bằng chứng phải thu thập | Câu hỏi ra quyết định |
|---|---|---|
| **Lifecycle** | Release notes, lịch phát hành, EOL/deprecation, repository trạng thái archived hay active | Phiên bản sẽ dùng còn được vá trong vòng đời vận hành dự kiến không? |
| **Security** | Security advisories, CVE handling, SLA patch, SBOM/image signing, release provenance | Có ai chịu trách nhiệm vá và hướng dẫn ứng phó CVE không? |
| **Kubernetes support** | Version compatibility matrix, CRD/webhook/cert requirements | Controller có hỗ trợ K8s hiện tại và 1–2 đợt nâng cấp dự kiến không? |
| **Gateway API** | Bundle/CRD version, Standard/Experimental channel, conformance report đúng version/profile | Những tính năng dự định dùng có được implementation **thực sự** hỗ trợ không? |
| **Ingress compatibility** | Ingress API, IngressClass, annotations, CRDs, ConfigMap flags | Có giữ được hành vi của route hiện tại không? Cần viết lại bao nhiêu? |
| **Network dataplane** | L4/L7 protocol, TLS termination/passthrough, source IP, topology, IPv6, HTTP/2/gRPC/WebSocket | Hợp đồng mạng với client/backend có còn giữ được không? |
| **Policy & tenancy** | RBAC, `allowedRoutes`, `ReferenceGrant`, namespace isolation, WAF/auth integrations | App teams có thể thay route mà không vượt ranh giới bảo mật không? |
| **HA, scale & upgrade** | Replica strategy, leader election, drain, graceful reload, LB health, autoscaling | Mỗi lần rollout/nâng cấp có tạo downtime hay race condition không? |
| **Observability** | Metrics, request logs, traces, status conditions/Events, audit | Có đủ dữ liệu định vị lỗi DNS/TLS/route/backend và quan sát SLO không? |
| **Ecosystem & operation** | cert-manager, ExternalDNS, GitOps/Helm, service mesh, vendor support, docs/runbook | Đội vận hành có đủ kỹ năng và khả năng hỗ trợ sự cố 24/7 không? |
| **Cost & lock-in** | License, cloud LBs, CPU/memory, commercial features, CRDs/extensions | Tính năng quan trọng có yêu cầu phí hoặc ràng buộc vendor riêng không? |

**Kết luận đánh giá phải gắn với phiên bản:** “controller X hỗ trợ Gateway API” là quá chung. Cần ghi **controller version + Gateway API bundle/channel + Kubernetes version + supported features + phương thức cài đặt**. Một feature có thể chỉ hoạt động ở version mới, ở một profile cụ thể hoặc sau khi bật option riêng.

### 2.3. Gateway API conformance không có nghĩa mọi tính năng đều như nhau

Gateway API có **conformance profiles** và tập tính năng **Core/Extended**. Tài liệu và báo cáo conformance giúp phân biệt:

- Hành vi chuẩn được kiểm thử, có khả năng portability cao hơn.
- Extended features mà implementation **tuyên bố hỗ trợ và kiểm thử**.
- Những feature chưa có tiêu chuẩn hoặc chỉ được hỗ trợ qua **extension/CRD riêng**.
- Experimental channel có khả năng thay đổi không tương thích; Standard channel nên là mặc định khi cần ổn định.

Thực hành đánh giá:

~~~bash
# Chỉ đọc; cần cluster có Gateway API CRDs và RBAC phù hợp
kubectl get gatewayclasses.gateway.networking.k8s.io

# Một số controller công bố danh sách tính năng tại GatewayClass status
kubectl get gatewayclass TEN_CLASS -o yaml
~~~

Kiểm tra `status.conditions` và `status.supportedFeatures` nếu implementation hỗ trợ. **Có GatewayClass Accepted chưa chứng minh từng HTTPRoute/Filter cụ thể sẽ chạy đúng**; cần xem conformance report cùng test thực tế.

Nguồn tham khảo:

- [Gateway API: danh sách implementations](https://gateway-api.sigs.k8s.io/docs/implementations/list/).
- [Gateway API: conformance & các mức hỗ trợ](https://gateway-api.sigs.k8s.io/docs/conformance/).
- [Gateway API: release channels và tương thích](https://gateway-api.sigs.k8s.io/docs/concepts/versioning/).

### 2.4. Shortlist thay vì tuyên bố “controller tốt nhất”

Những nhóm lựa chọn có thể đưa vào **vòng đánh giá**, không phải danh sách được khẳng định phù hợp mọi cluster:

| Nhóm ứng viên | Khi nào đáng khảo sát? | Cần kiểm chứng riêng |
|---|---|---|
| Controller tích hợp cloud / managed Kubernetes | Muốn tận dụng LB, IAM, chứng chỉ, quan sát và hỗ trợ nhà cung cấp | Phạm vi API, cloud quotas, pricing, source IP, health checks, multi-cluster, portability. |
| Gateway controller dựa trên proxy phổ biến (Envoy Gateway, NGINX Gateway Fabric, Traefik...) | Muốn mô hình Gateway API và khả năng L7 linh hoạt | Conformance đúng version, CRD/policy extension, TLS, resource footprint, migration annotations. |
| CNI-integrated controller (ví dụ Cilium Gateway support) | Đã vận hành CNI liên quan và muốn tích hợp dataplane/observability | Điều kiện CNI/BPF, LB exposure, node networking, Gateway API bundle và feature gaps. |
| Ingress controller còn được duy trì | Cần giảm tốc độ thay đổi API, giữ Ingress object trong giai đoạn chuyển tiếp | Annotation compatibility, support lifecycle, security và kế hoạch tiếp cận Gateway API sau này. |
| Service mesh / API gateway controller | Cần mTLS, auth, traffic policy hoặc cross-service governance phức tạp | Vai trò ingress-vs-mesh, tính năng riêng, độ phức tạp và chi phí vận hành. |

Không chọn chỉ dựa vào “dùng cùng engine NGINX/Envoy” vì **bản dịch cấu hình, release train và tính năng** có thể hoàn toàn khác nhau. Đội platform cần tự xác nhận tình trạng bảo trì tại thời điểm ra quyết định.

## 3. Kiểm kê phạm vi chuyển đổi trước khi chọn đường đi

### 3.1. Kiểm kê lớp hạ tầng, tài nguyên API và traffic thực

Không chỉ đếm số Ingress. Phải kiểm kê **những gì đang xử lý lưu lượng**:

| Nhóm | Dữ liệu cần có | Vì sao quan trọng? |
|---|---|---|
| Cluster/namespace | K8s version, CNI, nodes/zone, service exposure, tenancy | Quyết định tương thích controller và cách expose LB. |
| Controller instances | Namespace, Deployment/DaemonSet, image digest/version, Helm release/chart, flags, RBAC, webhook | Nhận biết controller **thật**, phạm vi watch và rủi ro đổi cấu hình. |
| Class | `IngressClass`, legacy annotation, default class, `GatewayClass` | Tránh hai controller nhận cùng một tài nguyên hoặc bỏ sót route. |
| Ingress/routes | Host, path, pathType, backend, port, TLS, rewrite, canary, timeouts, auth | Khả năng chuyển tương đương hay phải thiết kế lại. |
| CRD/vendor extensions | VirtualServer, Middleware, KongPlugin, filters, snippets, policy objects | Có thể cần mapping thủ công hoặc đổi hành vi. |
| Network & DNS | External IP/LB, public/private DNS, TTL, CDN/WAF, source IP, NAT, allowlist | Chuyển traffic đúng địa chỉ và không làm hỏng IP allowlist. |
| PKI & security | Cert issuer, secrets, TLS policy, cipher/HTTP versions, mTLS, WAF, identity | Tránh mất cert renewal, giảm bảo mật hoặc sai SNI. |
| Observability | Request rate, latency, 4xx/5xx, access logs, traces, health metrics | Thiết lập baseline và gates cho canary/rollback. |
| SLA/owners | Application owner, SLO, peak traffic, RTO/RPO, rollback owner | Chọn thứ tự migration và phân công trách nhiệm. |

**Một Ingress resource không có `ingressClassName`** có thể được default class xử lý hoặc controller cũ quan sát theo flag riêng. Một số controller còn dùng **legacy annotation `kubernetes.io/ingress.class`**. Phải kiểm tra quy tắc thực của từng controller, không suy từ manifest mà chắc chắn biết actor đang phục vụ.

### 3.2. Các lệnh đọc phục vụ inventory

~~~bash
kubectl config current-context
kubectl version

# Danh sách Ingress, IngressClass và Gateway API nếu đã được cài
kubectl get ingress -A
kubectl get ingressclass
kubectl get gatewayclass
kubectl get gateways.gateway.networking.k8s.io -A
kubectl get httproutes.gateway.networking.k8s.io -A

# EndpointSlice và Service ở namespace ứng dụng đã được phép khảo sát
kubectl -n TEN_NAMESPACE get services,endpointslices
kubectl -n TEN_NAMESPACE describe ingress TEN_INGRESS
kubectl -n TEN_NAMESPACE get ingress TEN_INGRESS -o yaml
~~~

Các lệnh Gateway API có thể báo “the server doesn't have a resource type” nếu CRD **chưa được cài**: đó là tín hiệu cần ghi nhận, **không** có nghĩa cluster lỗi. Lệnh `get -A` hoặc xem cấu hình controller có thể yêu cầu quyền cluster-wide; nếu Forbidden, yêu cầu inventory từ platform admin thay vì tự cấp quyền.

Để **nhận diện riêng dự án cộng đồng Ingress NGINX**, có thể thử:

~~~bash
# Selector gợi ý từ Kubernetes; không bảo đảm bắt mọi cài đặt được tùy biến label
kubectl get pods -A -l app.kubernetes.io/name=ingress-nginx
~~~

Nếu không có Pod nào trả về, **chưa thể kết luận chắc chắn không dùng Ingress NGINX**: label, namespace và cách quản lý có thể được tùy chỉnh. Cần kiểm tra manifests/Helm release/image repository và controller owner theo quyền được cấp. Không dùng công cụ này để tự xóa controller.

### 3.3. Khai báo ma trận một route: không chỉ host/path

Ví dụ một Ingress từng có:

~~~yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/rewrite-target: /$2
    nginx.ingress.kubernetes.io/proxy-body-size: "20m"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "120"
~~~

Đây là **trích đoạn mang tính nhận diện** cho Ingress NGINX cộng đồng, **không phải manifest hoàn chỉnh để apply**. Một controller mới có thể:

- Hỗ trợ tương đương bằng HTTPRoute filter chuẩn cho **một số** kiểu rewrite.
- Yêu cầu custom policy/CRD hoặc configmap global cho body size/timeout.
- Không hỗ trợ capture group/rewrite với semantics tương đương.
- Bỏ qua các annotations của controller cũ **mà không báo lỗi ở YAML của Ingress**.

Cho nên việc đổi `ingressClassName` của Ingress sang một class mới và nhận được `kubectl apply success` **không chứng minh route đã giữ nguyên hành vi**.

## 4. Xây ma trận tương thích tính năng — bước không thể bỏ qua

### 4.1. Phân loại kết quả mapping

Với từng route/tính năng hiện tại, cần gán **một** trong bốn trạng thái:

| Trạng thái | Ý nghĩa | Tiêu chí nghiệm thu |
|---|---|---|
| **Tương đương** | Có field chuẩn hoặc tính năng target cho hành vi tương ứng | Test thực chứng minh cùng request → response/policy mong đợi. |
| **Gần tương đương** | Có tính năng nhưng default, thứ tự, code trả về hoặc edge case khác | Chủ ứng dụng chấp nhận chênh lệch bằng văn bản; có test regression. |
| **Cần extension** | Phải dùng CRD, policy hoặc plugin vendor-specific | Có owner, version pin, kiểm thử nâng cấp và kế hoạch thoát lock-in. |
| **Chưa hỗ trợ** | Không tồn tại phương án đạt yêu cầu hoặc không được controller hỗ trợ | **Block migration** của route đó hoặc phải tái thiết kế trước khi chuyển. |

Nên thêm cột **mức độ quan trọng (P0/P1/P2)**, **nguồn tài liệu**, **manifest đích**, **test case**, **người phê duyệt** và **trạng thái kiểm chứng trên staging**. Không điền “tương đương” chỉ vì hai sản phẩm dùng tên tính năng giống nhau.

### 4.2. Ma trận tính năng tham khảo

| Tính năng hiện có | Cách diễn đạt Ingress/legacy | Gateway API hoặc hướng thay thế | Điều cần test |
|---|---|---|---|
| Host-based routing | `spec.rules[].host` | `Gateway.listeners[].hostname`, `HTTPRoute.hostnames` | Host match, wildcard, listener intersection, default route. |
| Path prefix/exact | `pathType: Prefix/Exact` | `HTTPRoute.matches.path.type` và value | Phân đoạn path, slash/trailing slash, chữ hoa, ký tự escape. |
| Header/query matches | Annotation/CRD riêng | HTTPRoute matches với header/query nếu feature được hỗ trợ | Ưu tiên rule, URL encoding, duplicate headers/params. |
| Redirect HTTP→HTTPS | Ingress annotation/global setting | HTTPRoute `RequestRedirect` hoặc redirect ở listener/controller | 301/302/307/308, preserve method/body/query. |
| URL rewrite | `rewrite-target`, regex, snippets | HTTPRoute `URLRewrite` trong phạm vi chuẩn; regex có thể thiếu | Prefix capture, regex, slash, escaping và upstream path. |
| Custom request/response headers | Annotation/snippets | HTTPRoute header modifier filters nếu controller hỗ trợ | Header append/set/remove, duplicate headers, security headers. |
| Weighted canary/split | Canary annotations | `HTTPRoute.backendRefs[].weight` hoặc cơ chế controller | Sticky session, traffic distribution, zero weight, cookie routing. |
| TLS termination | `spec.tls.secretName` | `Gateway.listeners[].tls.certificateRefs` | SNI, SAN, chain, auto-renew, TLS min version/ciphers. |
| TLS passthrough | Controller flag/annotation riêng | Gateway listener/TLSRoute nếu implementation hỗ trợ | SNI routing, cert ở backend, TCP route, client IP. |
| gRPC / HTTP/2 | Annotation, protocol flag | HTTPRoute/GRPCRoute theo implementation và conformance | HTTP/2 end-to-end, streaming, status/trailers, timeouts. |
| WebSocket/SSE | Proxy defaults/annotations | Gateway/dataplane HTTP behavior | Upgrade headers, idle/read timeout, long-lived connections. |
| Request body limit | ConfigMap/annotation | Controller-specific policy hoặc feature được công bố | 413 response, upload streaming, default size thay đổi. |
| Rate limit | Annotation/module/plugin | Implementation policy, Gateway extension, external rate limiter | Burst, key identity, multi-replica consistency, 429. |
| Basic/OIDC/external auth | Annotations/snippets/custom CRD | Policy plugin/service integration, extension; không phải tất cả là field core | 401/403, redirects, headers, token propagation, fail-open/closed. |
| WAF, bot protection | Product/plugin riêng | Vendor integration/edge WAF hoặc API gateway | Chế độ block/detect, false positives, audit, licensing. |
| IP allowlist | Source ranges/annotations | Gateway policy/edge firewall/ACL tương ứng | `X-Forwarded-For`, proxy hops, IPv6, IP thật. |
| Backend mTLS/TLS verify | Custom config | Backend TLS policy/extension khi được hỗ trợ | CA, hostname, client certificate, rotation, upstream trust. |
| Session affinity | Cookie/consistent hash setting | Product implementation policy/extension | 5xx khi pod đổi, cookie semantics, distribution. |
| Retry / timeout | Per-route annotations và controller defaults | HTTPRoute policy/filters/extensions tùy version | Timeout budgets, idempotency, retry sau partial response. |
| Custom error page/default backend | Controller global config | Gateway listener/route catch-all hoặc product policy | 404/503 behavior, host mismatch, route conflict. |
| TCP/UDP và raw TLS | Controller CRDs/ConfigMap | TCPRoute/UDPRoute/TLSRoute theo Gateway API version, channel, support | Route API version, LB expose, protocol support, SNI. |
| PROXY protocol, source IP | LB/controller flags | LB/proxy-specific setting | Client IP, XFF, trusted proxies, abuse prevention. |
| Certificate automation | cert-manager annotations/Ingress-shim | cert-manager Gateway integration hoặc pipeline riêng khi hỗ trợ | Issuer, Secret owner, renewal, HTTP-01/DNS-01 challenge. |

**Cảnh báo phiên bản:** Gateway API phát triển theo release channel. Tài nguyên/field nào thuộc **Standard** hay **Experimental**, và controller nào triển khai nó, cần tra tại đúng phiên bản CRD/controller. Không suy từ tài liệu “Gateway API có tính năng X” rằng mọi GatewayClass trong cluster đều có X.

### 4.3. Thứ tự/độ ưu tiên match có thể thay đổi

Ví dụ các route:

~~~text
Host: shop.example.test
PathPrefix: /api
Exact: /api/health
Fallback: /
~~~

Phải test riêng:

- `/api`, `/api/`, `/api/v1`, `/apix`.
- Trailing slash, URL encoded slash, query string.
- Trùng host/path giữa nhiều route cùng gắn vào Gateway.
- Sự khác biệt giữa `ImplementationSpecific` của Ingress và match chuẩn HTTPRoute.
- Rewrite ở prefix root; redirect có làm rơi query/method không?

Nhiều lỗi migration là **khác behavior ở edge case** chứ không phải resource bị từ chối. Nếu hệ thống cũ dựa trên regex hoặc annotation đặc thù, chuyển sang PathPrefix chuẩn có thể thay đổi route được chọn.

### 4.4. Các snippet raw NGINX cần xử lý riêng

Annotation kiểu `nginx.ingress.kubernetes.io/configuration-snippet`, `server-snippet` hoặc policy tương đương có thể chứa:

- Chèn/xóa request headers.
- Custom rewrite, auth hoặc redirect.
- Proxy timeout/buffer tuning.
- TLS/cipher override.
- Logic Lua/NGINX không có field tương đương trong Gateway API.

Đây thường là các mục **rủi ro cao**: có thể tạo lỗ hổng đa tenant, thứ tự thực thi phụ thuộc NGINX, hoặc chứa logic bảo mật không dễ chuyển. Không chỉ copy chuỗi snippet sang một annotation cùng tên ở controller mới. Thay bằng các field chuẩn hoặc policy có schema/validation khi khả thi; nếu không, phải làm rõ extension và kiểm thử bảo mật.

### 4.5. Khác nhau về mặc định có thể gây lỗi dù manifest giống nhau

Ví dụ khi thay controller:

| Thay đổi mặc định có thể gặp | Ảnh hưởng dễ bị bỏ sót |
|---|---|
| HTTP→HTTPS redirect status 301 vs 308 | POST có thể bị client đổi method hoặc chuyển hướng khác kỳ vọng. |
| Upstream keepalive và idle timeout | WebSocket/SSE/gRPC streaming bị ngắt hoặc latency tăng. |
| Max body size thấp hơn | File upload nhận 413 dù route vẫn Ready. |
| Trust X-Forwarded headers khác | Client IP, auth/audit/rate limiting sai. |
| Default TLS cipher/protocol khác | Client cũ không bắt tay TLS; hoặc baseline bảo mật thay đổi. |
| Regex matching khác | URL đi nhầm backend hoặc 404. |
| Retry on 5xx/timeout khác | Request có side effect bị lặp nếu thiếu idempotency. |
| Health check/upstream readiness khác | Endpoint chưa Ready vẫn nhận traffic hoặc failover chậm. |

Những khác biệt này phải có **hợp đồng kiểm thử**, không phải chỉ so sánh YAML.

## 5. Lựa chọn chiến lược: giữ Ingress API hay chuyển sang Gateway API?

### 5.1. Hai hướng hợp lệ nhưng đánh đổi khác nhau

| Hướng | Khi nên cân nhắc | Việc phải làm |
|---|---|---|
| **A. Giữ Ingress API, đổi sang controller đang được duy trì** | Ưu tiên giảm thay đổi API, nhiều chart/app đang phát Ingress; route đơn giản | Chạy controller mới với IngressClass riêng, map toàn bộ annotations/flags/CRDs, kiểm tra hành vi và lifecycle mới. |
| **B. Chuyển sang Gateway API + Gateway controller** | Muốn chuẩn biểu đạt phong phú hơn, chia quyền platform/app, thiết kế dài hạn mới | Cài CRDs Standard phù hợp, chọn GatewayClass/controller, chuyển Ingress→Gateway/HTTPRoute/policy và kiểm thử feature conformance. |

Không có quy định mọi tổ chức **bắt buộc** chuyển tất cả Ingress resource sang Gateway API ngay lập tức. Nhưng một controller đã **hết bảo trì** cần kế hoạch giảm rủi ro ngay, bằng một trong những hướng có thể vận hành an toàn. Trong khi đó, Gateway API là hướng nên khảo sát nghiêm túc cho hệ thống mới.

### 5.2. Decision record nên ghi rõ

Một **Architecture Decision Record (ADR)** tối thiểu:

~~~text
DECISION ID: EDGE-CTRL-2026-01
Cluster / Kubernetes version: <điền theo môi trường>
Current controller + image/chart versions: <đã kiểm chứng>
Reason for change: security EOL / K8s upgrade / feature need
Candidate A: maintained Ingress controller version ...
Candidate B: Gateway controller version ...
Gateway API CRD bundle/channel: ...
Required features: host/path/TLS/redirect/auth/...
Gap matrix: 4 fully mapped, 2 changed, 1 extension, 1 blocked
Pilot apps: nhóm route ít rủi ro, có owner
SLO/error budget and rollback: <điền thực tế>
Sign-off: platform, security, app owner
Review date: <ngày cụ thể>
~~~

Con số trên chỉ minh họa **cách trình bày**, không phải kết quả đánh giá controller thật. Quyết định phải được cập nhật khi controller/Kubernetes/Gateway API version thay đổi.

### 5.3. Quy tắc chặn ngay trước khi migration

Tạm dừng chuyển một route nếu tồn tại một trong các điều kiện:

- **Không có owner** xác nhận hành vi route quan trọng.
- Tính năng auth/WAF/mTLS hiện tại **không có phương án tương đương được kiểm thử**.
- Chưa xác định cách giữ TLS/SNI, client IP và allowlist.
- Controller target chưa có bản vá bảo mật/upgrade path phù hợp.
- Không biết cách **rollback** từ DNS/LB/route mới về cũ trong khoảng thời gian thực tế.
- Chưa có baseline 4xx/5xx/latency và không biết traffic sau switch thuộc dataplane nào.
- Có hai controller cùng điều khiển một resource/entrypoint không được cô lập rõ, gây race.

Việc chọn controller phải là quyết định **hạ tầng và bảo mật**, không chỉ là thay image trong một Helm values file.

## 6. Chạy song song controller để chuyển đổi không làm gián đoạn traffic

### 6.1. Tách quyền sở hữu rõ ràng

Một phương án thận trọng:

~~~mermaid
flowchart LR
    Client["Client"]
    DNS["DNS / LB cutover<br/>chủ động thay đổi"]
    Old["Controller & dataplane cũ<br/>IngressClass=legacy"]
    New["Controller & dataplane mới<br/>GatewayClass=target"]
    S["Service backend chung"]
    P["Pod ứng dụng"]
    Client --> DNS
    DNS -->|"traffic hiện tại"| Old --> S
    DNS -.->|"traffic canary sau nghiệm thu"| New --> S
    S --> P
~~~

Trong giai đoạn **dual-run**, controller mới được triển khai **có địa chỉ/endpoint độc lập**, không tự chiếm DNS, LB, port hoặc default IngressClass đang phục vụ production. Có thể thử Host header/SNI trực tiếp tới endpoint mới trước khi thay DNS.

Những điểm cần tách:

1. **IngressClass/GatewayClass** khác nhau và có `spec.controller`/`controllerName` đúng controller thực.
2. Selector/watch namespace, controller flags, Service/LoadBalancer IP, node port hoặc listener phải được thiết kế tránh xung đột.
3. Tránh hai controller **đồng thời reconcile cùng một Ingress** (đặc biệt với resources thiếu class/default hoặc dùng legacy annotation).
4. Không cho controller mới **cập nhật DNS công khai** bằng ExternalDNS hoặc cấu hình LB cloud trước thời điểm cutover.
5. Quản lý webhook/CRD/RBAC của hai controller có phạm vi, owner và version rõ ràng.
6. Kiểm tra route target ở **cùng dữ liệu backend** khi phù hợp; nếu backend stateful, test không được gây ghi dữ liệu trùng.

### 6.2. Lưu ý default IngressClass

`IngressClass` là tài nguyên **cluster-scoped**. Tên class phải xác định controller chịu trách nhiệm. Cluster chỉ nên có **một default IngressClass** phù hợp chính sách; nhiều default có thể làm Ingress mới không chỉ class bị admission từ chối. Không đổi annotation `ingressclass.kubernetes.io/is-default-class` chỉ để “thử controller mới”.

Ví dụ **chỉ mang tính biểu diễn**, không tự tạo controller:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: IngressClass
metadata:
  name: target-example
spec:
  controller: example.com/maintained-ingress-controller
~~~

**`example.com/maintained-ingress-controller` không có controller thật** trừ khi một implementation cụ thể sử dụng đúng identifier đó. Trong lab, phải lấy `spec.controller` từ tài liệu/controller đang cài; không tự tạo IngressClass giả rồi kết luận router lỗi.

### 6.3. GatewayClass cũng là tài nguyên cluster-scoped

Gateway controller có thể tự cung cấp một hoặc nhiều `GatewayClass` hoặc yêu cầu admin tạo class theo tài liệu vendor. Không giả định chỉ có CRD `GatewayClass` là đã có controller.

~~~bash
kubectl get gatewayclass
kubectl get gatewayclass TEN_GATEWAY_CLASS -o yaml
kubectl get ingressclass
kubectl get ingressclass TEN_INGRESS_CLASS -o yaml
~~~

Trong status GatewayClass, kiểm tra điều kiện `Accepted`, `observedGeneration` và `supportedFeatures` nếu controller công bố. Đừng tự sửa `status` hay tạo GatewayClass thứ hai cùng `controllerName` để thử trên shared cluster khi chưa review.

### 6.4. Bốn cách cutover và phạm vi kiểm soát

| Kỹ thuật | Lợi ích | Rủi ro/cần kiểm chứng |
|---|---|---|
| **DNS switch** sang LB mới | Dễ tách endpoint, rollback ở DNS nếu hệ thống cho phép | TTL/cache, long-lived connections, CDN/secondary DNS, TLS và IP allowlist. |
| **LB/edge weighted split** trước hai dataplane | Kiểm soát tỷ lệ canary nếu LB hỗ trợ | Sticky session, client IP, health check, SNI, thuật toán weight thực. |
| **Chuyển IngressClass theo từng route** | Hữu ích khi hai Ingress controllers hỗ trợ cùng API | Không giữ nguyên annotations; hai controller có thể tranh status/LB nếu cấu hình class không sạch. |
| **Thay Ingress bằng HTTPRoute gắn Gateway** | Tách route target, phù hợp Gateway API | Cần Gateway/listeners đã Ready; route matching/filter có thể khác, DNS phải trỏ đúng endpoint mới. |

Nếu làm DNS switch, **không suy rằng TTL 30 giây đảm bảo toàn bộ client chuyển trong 30 giây**: resolver cache và connection pool có thể giữ kết nối tới địa chỉ cũ lâu hơn.

### 6.5. Tránh “double exposure” khi dual-run

Khi hai dataplane cùng phục vụ một ứng dụng, một số rủi ro:

- Certificate hoặc WAF/auth policy mới chưa đủ, tạo **đường tắt** qua endpoint thử nghiệm.
- Health check public lộ endpoint quản trị chưa bảo vệ.
- CDN/LB cũ và mới khác nhau về X-Forwarded-For/PROXY protocol, gây sai client IP.
- Client gửi request có side effect tới cả hai endpoints trong test, tạo dữ liệu trùng.
- Cùng host/path được resolve tới cả hai địa chỉ nhưng chưa có quan sát tách traffic.

Endpoint canary cần TLS/auth/firewall tương đương production hoặc bị giới hạn truy cập theo địa chỉ/identity cụ thể; đừng xem “chỉ test” là lý do bỏ bảo mật.

## 7. Kế hoạch migration theo giai đoạn, có cổng kiểm soát

### 7.1. Mô hình sáu giai đoạn

~~~mermaid
flowchart LR
    A["0. Kiểm kê & đánh giá rủi ro"]
    B["1. Chọn target & compatibility matrix"]
    C["2. Staging / contract tests"]
    D["3. Dual-run / shadow validation"]
    E["4. Canary / cutover có quan sát"]
    F["5. Stabilize & decommission"]
    R["Rollback theo gate"]
    A --> B --> C --> D --> E --> F
    C -.->|"Không đạt"| B
    D -.->|"Không đạt"| B
    E -.->|"Vượt error budget"| R
    R --> D
~~~

| Giai đoạn | Hoạt động chính | Gate để chuyển sang giai đoạn sau |
|---|---|---|
| **0. Risk & inventory** | Liệt kê controller, route, TLS, annotations, owners, SLO, EOL/CVE | Không còn route không có owner hoặc không rõ nơi đang phục vụ. |
| **1. Candidate & mapping** | Chọn target có support lifecycle, báo cáo conformance, ma trận tính năng | Không có tính năng P0 ở trạng thái “chưa hỗ trợ”. |
| **2. Staging** | Cài test controller, CRDs được pin, tạo route/Secret thử; contract tests | DNS/TLS/HTTP/security/observability đạt chuẩn cho dữ liệu giả. |
| **3. Dual-run** | Controller cũ và mới tách class/LB; test thực địa chỉ mới | Target Ready, không có route conflict, cert/health/logs xác thực. |
| **4. Cutover** | Chuyển nhóm route nhỏ theo DNS/edge split/class tùy mô hình | SLO/error budget không xấu đi vượt gate đã định; rollback còn khả thi. |
| **5. Stabilize & retire** | Theo dõi qua TTL/cache và traffic chu kỳ, dọn controller cũ sau xác minh | Đã xác nhận không còn traffic/resource phụ thuộc, backup và sign-off. |

Mỗi gate cần người chịu trách nhiệm rõ. **Không bắt đầu bằng việc xóa controller cũ** hoặc thay tất cả `Ingress.spec.ingressClassName` cùng lúc.

### 7.2. Phân loại route theo rủi ro

Một thứ tự thường hợp lý:

1. **Đơn giản:** host + path prefix + backend Service, không TLS đặc biệt, không auth/WAF tùy biến; có thể dùng làm pilot.
2. **TLS phổ thông:** HTTPS, redirect, cert-manager, nhiều host/wildcard; kiểm chứng SNI, cert chain/renewal.
3. **Hành vi L7 nâng cao:** rewrite/regex, custom headers, body size, gRPC, WebSocket, SSE, caching.
4. **Security-critical:** external auth, OIDC, mTLS, WAF, allowlist, audit headers, rate limit.
5. **Stateful/long-lived clients:** connections kéo dài, upload lớn, session affinity, streaming, strict API backward compatibility.

Không xếp thứ tự chỉ theo độ phức tạp YAML. Một route đơn giản nhưng là endpoint thanh toán có SLO rất cao vẫn có thể cần migration window và canary chặt hơn một route có nhiều annotations nhưng ít traffic.

### 7.3. Kiểm thử hợp đồng ở các tầng

| Tầng | Bằng chứng cần thu thập | Mẫu test |
|---|---|---|
| API/admission | Manifest được chấp nhận, đúng GatewayClass/controller | `kubectl apply --dry-run=server`, conditions `Accepted`/`ResolvedRefs` |
| Route matching | Host/path/header/query đúng | Request tới từng route và default 404; kiểm thử trailing slash. |
| Dataplane | Gateway có địa chỉ và được cấu hình | `Programmed`, LB health và request qua endpoint test. |
| Backend | Service/EndpointSlice/Pod Ready | Kiểm tra port, target, app response, circuit path. |
| TLS | SAN/SNI/CA/min TLS version, cert rotation | HTTPS với hostname thật, không dùng `--insecure`. |
| Security | Auth/WAF/rate limit/IP allowlist/mTLS | Test được phép/bị chặn, token sai, request bị giới hạn. |
| Hiệu năng | RPS, p95/p99 latency, 5xx, retries, CPU/memory | Load/stress **trên staging** theo ngân sách được phép. |
| Resilience | Controller Pod restart, proxy rollout, node drain | Mô phỏng ở test cluster, đo connection reset và recovery. |
| Operations | Logs, metrics, dashboards, alert, rollback | On-call tìm đúng controller và pod/backend trong vài bước. |

**Không chỉ test status code 200.** Cần kiểm chứng cả yêu cầu phải trả 301/302/307/308, 401/403, 404/413/429 và lỗi upstream theo hợp đồng ứng dụng.

### 7.4. Khi nào dùng công cụ chuyển đổi tự động?

Dự án [`ingress2gateway`](https://github.com/kubernetes-sigs/ingress2gateway) có thể hỗ trợ chuyển đổi những phần của Ingress/annotations/CRD sang Gateway API theo khả năng provider đã triển khai. Hãy xem nó là **công cụ gợi ý/tạo bản nháp**, không phải bộ biên dịch bảo đảm tương đương:

- Xác nhận **đúng release** và cú pháp CLI theo `--help` của phiên bản được chọn; tên provider/flags có thể thay đổi.
- Kiểm tra annotations và CRDs **không được hỗ trợ**; không âm thầm bỏ qua policy bảo mật.
- So sánh từng HTTPRoute/Gateway được sinh với ma trận chức năng; review bằng người có hiểu biết ứng dụng.
- Test contract trong môi trường lab, thử nhiều host/path/timeout/cert.
- Không cho tool **ghi trực tiếp vào production** chỉ vì kết quả YAML hợp lệ.

Tài liệu Gateway API hướng dẫn cả migration thủ công và tự động nhưng cũng lưu ý công cụ **không tự giải quyết live cutover** hay mọi khác biệt implementation-specific: [Migrating from Ingress](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress/), [Ingress-NGINX migration guide](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress-nginx/).

### 7.5. Cutover bằng DNS cần kiểm soát cache

Ví dụ service `api.example.test` đang có DNS A record tới LB cũ. Nếu đặt TTL thấp trước giờ chuyển, hãy nhớ:

- TTL là **gợi ý thời gian cache DNS**, không thời hạn toàn bộ kết nối chuyển traffic.
- Resolver trung gian, HTTP keepalive, gRPC streaming, CDN và client application cache có thể giữ đường cũ lâu hơn.
- Một giai đoạn có thể tồn tại traffic ở **cả LB cũ và mới**; observability phải phân biệt.
- Nếu backend có session/data state, client đổi proxy có thể mất affinity hoặc chạm vào topology khác.
- Rollback DNS cũng có cùng độ trễ cache; phải giữ controller cũ hoạt động đủ lâu và có runbook khôi phục.

Không hạ TTL ngay trước giờ cutover rồi giả định mọi resolver sẽ cập nhật. Hãy lập kế hoạch TTL từ trước và kiểm chứng với resolver được phép truy vấn, đồng thời xem hệ thống edge/proxy hiện có.

### 7.6. SLO gate, canary và rollback không dựa trên cảm giác

Ghi lại **baseline** của route cũ trước khi thử canary:

- RPS và tỷ lệ thành công theo từng host/path/method.
- HTTP 4xx/5xx và tầng phát sinh lỗi (edge/proxy/backend).
- p50, p95, p99 latency; TCP/TLS handshake failures.
- Retry count, upstream connection errors, open connections và active streams.
- Tỷ lệ cert renewal, failed authentication, rate-limit events, WAF blocks.
- Resource usage, readiness, proxy restart, LB health.

Ví dụ một gate **minh họa, phải thay bằng SLO/error budget thật**:

~~~text
Pilot: chỉ một route không xử lý dữ liệu nhạy cảm
Traffic split: 1% -> 5% -> 25% -> 100% theo thời gian quan sát
Mỗi bước: chủ ứng dụng + platform + security cùng xem dashboard
Rollback khi:
  - 5xx/timeout tăng vượt ngưỡng tổ chức đã định
  - p99 latency vượt giới hạn SLO
  - TLS/Host/auth/WAF regression
  - dữ liệu/audit sai hoặc không thể truy vết luồng
  - rollback endpoint cũ không còn đáng tin cậy
~~~

Các mốc phần trăm **không phải quy định Kubernetes**. Nếu môi trường không hỗ trợ weighted split, đừng cố bịa một tính năng DNS để đạt 1%; có thể dùng nhóm canary riêng, header-based test hoặc switch route theo từng ứng dụng.

## 8. Ví dụ chuyển một Ingress cơ bản sang Gateway API

### 8.1. Backend chung: Deployment và Service

Trong namespace `ingress-gateway-lab`, một Deployment phục vụ HTTP qua Service `demo-web:80`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: ingress-gateway-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: ingress-gateway-lab
spec:
  type: ClusterIP
  selector:
    app: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Đây là workload lab, **không tự được expose ra ngoài**. Service selector lấy Pod theo label và controller quản lý EndpointSlice khi backend đáp ứng.

### 8.2. Phiên bản Ingress API

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-web-old
  namespace: ingress-gateway-lab
spec:
  ingressClassName: example-ingress-class
  rules:
    - host: app.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-web
                port:
                  number: 80
~~~

`example-ingress-class` là **tên placeholder hợp lệ về cú pháp**, **không** bảo đảm một IngressClass/controller như vậy tồn tại. Trước khi triển khai, thay bằng class **đã xác minh thuộc controller thử nghiệm**. Nếu cluster không có Ingress controller, tạo resource này có thể vẫn thành công nhưng sẽ **không có dataplane phục vụ request**.

Host `app.example.test` dùng domain dành cho ví dụ; không đòi thay DNS thật. Không có TLS trong route minh họa vì mục tiêu đầu tiên là kiểm chứng match `host` + `path` + Service backend.

### 8.3. Phiên bản Gateway + HTTPRoute

Trong ví dụ, platform cung cấp **GatewayClass có sẵn** và application team tạo Gateway/HTTPRoute trong namespace lab:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: demo-gateway
  namespace: ingress-gateway-lab
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: http
      hostname: app.example.test
      protocol: HTTP
      port: 80
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-web-new
  namespace: ingress-gateway-lab
spec:
  parentRefs:
    - name: demo-gateway
      sectionName: http
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-web
          port: 80
~~~

**`example-gateway-class` cũng chỉ là placeholder**: phải thay bằng `GatewayClass.metadata.name` thật của controller đích. Gateway API CRDs và controller cần được cài sẵn theo quy trình platform; tạo Gateway/HTTPRoute chỉ có schema hợp lệ **không** bảo đảm Gateway sẽ nhận địa chỉ hoặc được lập trình.

Trong mẫu này:

- `Gateway.gatewayClassName` chọn implementation Gateway controller.
- `listener` cho HTTP port 80 và hostname `app.example.test`.
- `allowedRoutes.namespaces.from: Same` chỉ cho route **cùng namespace với Gateway** gắn listener, giảm nguy cơ route từ namespace không tin cậy chiếm hostname.
- `HTTPRoute.parentRefs` gắn vào đúng Gateway/listener `http`.
- `HTTPRoute.hostnames` và `matches.path` diễn đạt điều kiện route.
- `backendRefs.name` và `port` tham chiếu **Service `demo-web` trong cùng namespace**; ứng dụng không tự được chọn từ Pod label nếu Service sai.

### 8.4. Khác nhau về TLS

Ingress đặt TLS ở Ingress `spec.tls[]`, còn với Gateway API, TLS termination thường được cấu hình trên **Gateway listener**:

~~~yaml
# Đây là trích đoạn minh họa Gateway listener HTTPS, không phải manifest hoàn chỉnh.
listeners:
  - name: https
    hostname: app.example.test
    port: 443
    protocol: HTTPS
    tls:
      mode: Terminate
      certificateRefs:
        - kind: Secret
          name: demo-web-tls
    allowedRoutes:
      namespaces:
        from: Same
~~~

Secret `demo-web-tls` phải chứa chứng chỉ hợp lệ cho `app.example.test`, ở namespace theo quy tắc tham chiếu của Gateway và quyền controller. Không nhúng private key thật vào bài lab. **Không** mặc định tool migrate tự sao chép Secret, tự tạo cert-manager issuer hoặc giữ được HTTP-01/DNS-01 renew flow. Cross-namespace Secret refs nếu dùng phải đáp ứng cơ chế tham chiếu được Gateway API/controller hỗ trợ, có thể cần `ReferenceGrant` ở namespace đích.

### 8.5. Tham chiếu cross-namespace có kiểm soát

Mô hình Gateway API tách platform team và app team, vì vậy cần hiểu hai điều độc lập:

1. **Route ở namespace B đính vào Gateway ở namespace A:** listener `allowedRoutes` của Gateway phải cho phép loại route/namespace phù hợp.
2. **Route ở namespace B tham chiếu Service ở namespace C:** backend ở namespace C thường cần một `ReferenceGrant` do chủ namespace đích cấp để đồng ý tham chiếu.

Ví dụ **chỉ để phân tích**:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-team-b-to-backend
  namespace: backend-team
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: team-b
  to:
    - group: ""
      kind: Service
      name: shared-api
~~~

Trước khi áp dụng, phải xác minh CRD đang cung cấp **`ReferenceGrant` API version nào** (ví dụ `v1beta1` theo bundle hiện tại) và không sử dụng trích đoạn này nếu chưa có chủ namespace `backend-team` phê duyệt. `ReferenceGrant` thuộc **namespace chứa tài nguyên đích**, không phải lời cấp quyền tùy ý từ namespace bên gọi. Đừng tạo grant mở rộng tới mọi Service khi chỉ cần một backend.

Nguồn: [Gateway API security model](https://gateway-api.sigs.k8s.io/docs/concepts/security/).

## 9. Lab an toàn: đánh giá controller và thử route song song

### 9.1. Phạm vi và điều kiện

Lab dùng namespace `ingress-gateway-lab` và chia hai cấp:

- **Cấp A — chỉ đọc và ứng dụng nội bộ:** xác định controller/class hiện có, tạo Deployment + ClusterIP Service nếu có quyền; kiểm thử backend qua `kubectl port-forward`.
- **Cấp B — thử Ingress/Gateway trong lab:** chỉ khi đã có **controller thử nghiệm hoạt động**, Gateway API CRDs phù hợp và có quyền rõ ràng; thay placeholder class bằng giá trị thật trước khi áp dụng.

**Không** cài controller/CRDs cluster-scoped, thay default IngressClass, sửa DNS công khai, tạo LB public, chạm Ingress production hoặc nâng quyền chỉ để hoàn thành bài lab. Nếu môi trường không có controller, vẫn có thể học bằng manifest và các lệnh read-only/dry-run phù hợp.

### Bước 1 — Xác nhận cluster và capability

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# Nếu có quyền đọc cluster-scoped resources
kubectl get ingressclasses
kubectl get gatewayclasses

# Có thể báo không tìm thấy resource type khi Gateway API CRDs chưa được cài
kubectl api-resources --api-group=gateway.networking.k8s.io
~~~

Ghi lại:

~~~text
Cluster context: ...
Kubernetes version: ...
IngressClass được phép dùng: ...
GatewayClass được phép dùng: ...
Gateway API resources / versions: ...
Controller owner/support version: ...
Lab traffic exposure: internal-only / lab LB được duyệt
~~~

Không tự xem `GatewayClass.status.Accepted=True` là đủ: cần biết controller deployment/Service address tồn tại và có quyền phân vùng traffic an toàn.

### Bước 2 — Tạo namespace riêng khi được phép

~~~bash
kubectl create namespace ingress-gateway-lab
kubectl auth can-i create deployments.apps -n ingress-gateway-lab
kubectl auth can-i create services -n ingress-gateway-lab
kubectl auth can-i create ingresses.networking.k8s.io -n ingress-gateway-lab
~~~

Nếu namespace creation bị cấm, dùng một namespace lab được cấp và sửa **mọi manifest/lệnh**. Không dùng namespace chứa workload shared/production để thử route external.

### Bước 3 — Deploy backend nội bộ

Lưu manifest ở **mục 8.1** thành file `backend.yaml`:

~~~bash
kubectl apply --dry-run=server -f backend.yaml
kubectl apply -f backend.yaml
kubectl -n ingress-gateway-lab rollout status deployment/demo-web --timeout=180s
kubectl -n ingress-gateway-lab get pods,services -o wide
kubectl -n ingress-gateway-lab get endpointslices \
  -l kubernetes.io/service-name=demo-web
~~~

Nếu Deployment chưa Ready, xem Pod Events, image pull, resources và readiness probe. **Chưa điều tra Ingress/Gateway khi backend Service còn lỗi.**

### Bước 4 — Kiểm thử backend không dùng controller ngoài

~~~bash
kubectl -n ingress-gateway-lab port-forward service/demo-web \
  18080:80 --address 127.0.0.1
~~~

Từ máy chạy `kubectl`, trong terminal khác:

~~~bash
curl -fsS http://127.0.0.1:18080/
~~~

Nhận trang Nginx mặc định xác minh đường port-forward → Pod backend, **không kiểm chứng ingress/Gateway route**. Dừng port-forward bằng Ctrl+C sau khi thử. Không đổi `--address` thành `0.0.0.0` nếu không có nhu cầu và quyền rõ ràng, vì có thể lộ cổng debug.

### Bước 5 — Kiểm tra manifest Ingress và HTTPRoute ở server

Lưu `Ingress` ở mục 8.2 thành `ingress-preview.yaml` và `Gateway + HTTPRoute` ở mục 8.3 thành `gateway-preview.yaml`. Thay class placeholder bằng **tên class thật đã được platform cho phép** trước mọi thao tác tạo resource.

~~~bash
kubectl apply --dry-run=server -f ingress-preview.yaml

# Chỉ chạy nếu đã có Gateway API CRDs phù hợp
kubectl apply --dry-run=server -f gateway-preview.yaml
~~~

Server dry-run giúp kiểm tra **schema/admission** nhưng **không tạo proxy listener, không xác minh GatewayClass có controller phục vụ, không cấp LB address và không kiểm thử routing**. Nếu API trả “no matches for kind Gateway/HTTPRoute”, dừng và ghi nhận **thiếu Gateway API CRDs**, không tự cài trên shared cluster.

### Bước 6 — Tạo route thật chỉ khi được cấp endpoint lab

Nếu platform đã cung cấp controller test với IngressClass hoặc GatewayClass tách biệt, và việc tạo route **không dẫn tới public LB ngoài kế hoạch**, có thể:

~~~bash
# Chỉ áp dụng đối tượng tương ứng controller lab thực sự được duyệt.
kubectl apply -f ingress-preview.yaml

# Chỉ khi Gateway API CRD + controller lab + chính sách exposure đã được xác minh.
kubectl apply -f gateway-preview.yaml
~~~

**Không bắt buộc áp dụng cả hai** trên một cluster; chỉ làm khi phạm vi thử nghiệm an toàn và đã có class đúng. Trên môi trường không có controller lab, dừng ở dry-run và học mapping bằng YAML.

Quan sát:

~~~bash
kubectl -n ingress-gateway-lab get ingresses
kubectl -n ingress-gateway-lab describe ingress demo-web-old

kubectl -n ingress-gateway-lab get gateways,httproutes
kubectl -n ingress-gateway-lab describe gateway demo-gateway
kubectl -n ingress-gateway-lab describe httproute demo-web-new
~~~

Các lệnh Gateway có thể không khả dụng khi CRD chưa cài hoặc controller không được phép; không suy từ một lệnh thất bại mà backend lỗi.

### Bước 7 — Test route bằng Host header, không sửa DNS công khai

Nếu controller lab có địa chỉ **được phép truy cập** và listener HTTP port 80:

~~~bash
# Thay DIA_CHI_LB_LAB bằng IP thực của endpoint test đã được cho phép.
# Với HTTP, --resolve buộc DNS tại client, giữ Host theo URL.
curl --resolve app.example.test:80:DIA_CHI_LB_LAB \
  http://app.example.test/
~~~

Không chạy nguyên xi placeholder `DIA_CHI_LB_LAB`. Nếu địa chỉ là hostname thay vì IP, có thể dùng `--connect-to` với cú pháp phù hợp, sau khi hiểu LB routing và client TLS policy.

Khi test HTTPS thật, hostname trong URL phải khớp chứng chỉ hợp lệ:

~~~bash
# Chỉ dùng với Gateway HTTPS đã cấu hình chứng chỉ CA-trusted hợp lệ.
curl --resolve app.example.test:443:DIA_CHI_LB_LAB \
  https://app.example.test/
~~~

**Không dùng `curl -k` hoặc `--insecure` để hợp thức hóa lỗi chứng chỉ**. Nếu lab chỉ có listener HTTP, không thử HTTPS. Lưu ý `app.example.test` chỉ là hostname tài liệu: muốn kiểm tra HTTPS hợp lệ cần hạ tầng/PKI test cấp chứng chỉ được client tin cậy cho hostname được phép sử dụng.

### Bước 8 — Đọc conditions và đối chiếu kết quả

~~~bash
kubectl -n ingress-gateway-lab get gateway demo-gateway -o yaml
kubectl -n ingress-gateway-lab get httproute demo-web-new -o yaml
kubectl -n ingress-gateway-lab get events --sort-by=.lastTimestamp
~~~

Trước khi kết luận route đã sẵn sàng, kiểm tra `Gateway.status.conditions`, listener statuses, `HTTPRoute.status.parents[]`, `Accepted`, `ResolvedRefs`, `Programmed` theo semantics/controller cụ thể và `observedGeneration` tương ứng thay đổi mới nhất.

Một Gateway `Accepted=True` không có nghĩa HTTPRoute đã được chấp nhận; một HTTPRoute `Accepted=True` nhưng `ResolvedRefs=False` có thể còn backend ref lỗi. Ngay cả khi conditions đều tốt, vẫn cần **gửi traffic thật** tới endpoint test và kiểm tra kết quả HTTP/TLS.

### Bước 9 — Dọn dẹp đúng tài nguyên do lab sở hữu

~~~bash
kubectl config current-context
kubectl -n ingress-gateway-lab get deployments,services,ingresses

# Chỉ chạy lệnh Gateway API khi CRD có mặt
kubectl -n ingress-gateway-lab get gateways,httproutes
~~~

Chỉ khi `ingress-gateway-lab` do bạn tạo riêng, **không có workload/dữ liệu của người khác**, và không có dependency production:

~~~bash
kubectl delete namespace ingress-gateway-lab
~~~

Không tự xóa **IngressClass, GatewayClass, Gateway API CRDs, Helm release/controller hoặc LB dùng chung**, vì chúng có phạm vi cluster hoặc phục vụ các namespace khác. Nếu platform cung cấp namespace dùng chung, chỉ xóa đúng các objects đã tạo sau khi xác minh ownership.

## 10. Runbook xử lý sự cố khi chuyển controller

### 10.1. Chẩn đoán từ ngoài vào trong

~~~mermaid
flowchart TD
    A["Client báo lỗi"]
    B{"DNS trỏ đúng endpoint mới?"}
    C["Kiểm tra DNS/LB/TTL/cache"]
    D{"TCP/TLS handshake đúng?"}
    E["Kiểm tra listener, firewall,<br/>SNI/cert/CA"]
    F{"Gateway/HTTPRoute<br/>được controller chấp nhận?"}
    G["Xem status conditions,<br/>Events, controller logs"]
    H{"Service có endpoint Ready?"}
    I["Kiểm tra selector,<br/>EndpointSlice, Pod"]
    J{"HTTP behavior đúng?"}
    K["Kiểm tra match/filters,<br/>auth/WAF/rewrite"]
    L["Quan sát SLO và tiếp tục canary"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Không"| G
    F -->|"Có"| H
    H -->|"Không"| I
    H -->|"Có"| J
    J -->|"Không"| K
    J -->|"Có"| L
~~~

Đây là quy trình suy luận; đôi khi lỗi xuất hiện ở nhiều tầng cùng lúc. Một request HTTP 404 có thể do **không match route ở proxy**, **backend trả 404**, hoặc **URLRewrite sai**. Phải gắn request ID/log vào đúng dataplane để phân biệt.

### 10.2. Các conditions Gateway API cần đọc

| Đối tượng/trường | Diễn giải | Cạm bẫy |
|---|---|---|
| `GatewayClass.status.conditions[Accepted]` | Controller có chấp nhận class không? | Class tồn tại không có nghĩa controller đang chạy khỏe. |
| `Gateway.status.conditions[Accepted]` | Gateway spec được chấp nhận về logic hay không | Còn phải có `Programmed` và listener ready theo implementation. |
| `Gateway.status.conditions[Programmed]` | Dataplane đã được program theo status công bố? | Không thay được synthetic request/health test. |
| `Gateway.status.listeners[]` | Địa chỉ listener, attachedRoutes, conditions và trạng thái theo listener | Route gắn nhầm `sectionName` có thể không nhận traffic. |
| `HTTPRoute.status.parents[].conditions[Accepted]` | Route có được parent/controller nhận không | ParentRef nhầm namespace/Gateway/listener vẫn có thể bị reject. |
| `HTTPRoute.status.parents[].conditions[ResolvedRefs]` | Backend/filters/refs có hợp lệ không | Tên Service sai, port sai, cross-namespace không có grant. |
| `observedGeneration` | Controller đã xử lý generation mới nhất chưa? | Condition True từ generation cũ không chứng minh thay đổi gần nhất đã được áp dụng. |
| `HTTPRoute.status.parents[].controllerName` | Controller thực ghi nhận status của route | Cần dùng để xác định ai xử lý khi có nhiều controller. |

Các tên conditions và cách phản ánh chi tiết cần đối chiếu **phiên bản Gateway API/controller**. Nhiều điều kiện là **status bất đồng bộ**: ngay sau `apply` có thể chưa thấy cập nhật. Không sửa `status` thủ công để “ép Ready”.

### 10.3. Lệnh kiểm tra an toàn

~~~bash
# Đọc trạng thái, cần quyền RBAC thích hợp
kubectl get ingressclass
kubectl get gatewayclass
kubectl -n TEN_NAMESPACE get ingress -o wide
kubectl -n TEN_NAMESPACE get gateway,httproute -o wide

kubectl -n TEN_NAMESPACE describe ingress TEN_INGRESS
kubectl -n TEN_NAMESPACE describe gateway TEN_GATEWAY
kubectl -n TEN_NAMESPACE describe httproute TEN_HTTPROUTE

kubectl -n TEN_NAMESPACE get gateway TEN_GATEWAY -o yaml
kubectl -n TEN_NAMESPACE get httproute TEN_HTTPROUTE -o yaml
kubectl -n TEN_NAMESPACE get service,endpointslices
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Với cluster chưa có CRDs Gateway API, `get gateway/httproute` có thể thất bại; đó là thông tin inventory, không phải nguyên nhân Service backend mất endpoint.

Controller logs cần xem từ **namespace/controller thật** đã được xác định, ví dụ:

~~~bash
# Thay đúng namespace, deployment và tên container nếu có
kubectl -n TEN_NAMESPACE_CONTROLLER logs \
  deployment/TEN_CONTROLLER_DEPLOYMENT --tail=100
~~~

Không đoán deployment name `ingress-nginx-controller` cho mọi platform; controller cloud có thể không chạy dưới một Deployment trong cluster.

### 10.4. Bảng lỗi sau migration

| Dấu hiệu | Giả thuyết đáng kiểm tra | Hành động phù hợp |
|---|---|---|
| `no matches for kind "Gateway"` | Gateway API CRDs chưa được cài hoặc apiVersion không có | Dùng inventory CRDs/version; nhờ platform quản trị CRD lifecycle. |
| GatewayClass không `Accepted` | ControllerName không khớp, controller thiếu, cấu hình sai | Kiểm tra class/status/controller logs và docs đúng version. |
| Gateway `Accepted` nhưng chưa `Programmed` | LB/proxy/listener chưa sẵn sàng, quyền cloud/IAM, quota | Xem status listeners/addresses/Events, provider logs. |
| HTTPRoute `Accepted=False` | `parentRefs` hoặc `allowedRoutes` không cho attach, hostname/listener không tương thích | Kiểm tra namespace của Gateway, listener, route kind và conditions. |
| HTTPRoute `ResolvedRefs=False` | Backend name/port sai, cross-namespace ref không được grant, filter sai | Kiểm tra Service/ReferenceGrant/filter và status reason. |
| Client nhận 404 từ proxy mới | Host/path không match, rewrite khác, default route khác | Test Host header + path edge cases và access logs. |
| Client nhận 503 | Không có upstream Ready, Service port sai, proxy chưa lập trình, network policy | EndpointSlice, Pod Ready, route/backend refs và dataplane logs. |
| TLS certificate mismatch | SNI/hostname/cert Secret sai | Kiểm tra SAN, chain, listener certificateRefs, renew và secret scope. |
| HTTP→HTTPS redirect loop | TLS termination ở LB và controller không thống nhất scheme/XFF | Kiểm tra trusted proxy hops, forwarded headers, redirect policy. |
| 413 khi upload | Body size default mới thấp hơn | So sánh limit, upload contract và extension/policy hỗ trợ. |
| gRPC/WebSocket chập chờn | HTTP/2/upgrade/idle timeout, LB closing connection | Test streaming/keepalive/timeouts, health và long-lived connections. |
| 401/403 thay đổi | Auth/WAF/rate-limit policy không được migrate hoặc sai thứ tự | So sánh policy, headers, token scopes, WAF logs; rollback khi bảo mật suy giảm. |
| Sai client IP | `X-Forwarded-For`/PROXY protocol/source NAT/trusted hops khác | Kiểm tra edge chain, LB settings và anti-spoof policy. |
| Route đúng nhưng không truy cập được từ Internet | DNS chưa đổi, LB private, firewall/NAT, cloud health | DNS/LB endpoints/source ranges, không đổ lỗi cho backend ngay. |
| Chỉ một nhóm client lỗi sau cutover | DNS cache, IPv6, SNI/cipher, connection pooling | So sánh resolver/client versions và traffic theo IP đích. |
| Duplicate/side effects trong canary | Hai đường traffic hoặc retry policy mới tạo request lặp | Kiểm tra idempotency, rollout strategy và traffic mirroring; dừng nếu tác động dữ liệu. |

### 10.5. Tách lỗi controller khỏi lỗi backend

Để chẩn đoán, nên có ít nhất ba điểm kiểm:

1. **Backend trực tiếp qua ClusterIP/port-forward trong lab:** xác minh app phục vụ mà không qua ingress.
2. **Proxy/LB mới qua endpoint test có Host/SNI đúng:** xác minh routing, TLS và filters.
3. **Đường client thật qua DNS/CDN:** xác minh toàn bộ edge chain, routing và security.

Nếu điểm 1 tốt nhưng điểm 2 lỗi, trọng tâm là Gateway/Ingress controller, LB, TLS, port, route. Nếu 2 tốt nhưng 3 lỗi, trọng tâm là DNS/CDN/firewall/client-specific. Nếu cả 1 lỗi, sửa backend trước.

## 11. Thiết kế rollback trước khi switch production

### 11.1. Rollback phải được kiểm chứng từ trước

Một kế hoạch rollback khả thi phải mô tả:

- **Ai quyết định rollback?** On-call/incident commander, app owner, security.
- **Những tín hiệu kích hoạt?** TLS failures, auth bypass, lỗi dữ liệu, 5xx, p99 latency, connect errors, không có metrics.
- **Thao tác chính xác?** Chuyển traffic ở LB/DNS/routing layer nào, phiên bản cấu hình nào.
- **Bao lâu đến khi client nhận lại đường cũ?** DNS cache, TTL, active connections và pool.
- **Controller cũ còn khỏe không?** Load balancer, cert/Secret, backend, quota và network rules.
- **Cần rollback những gì ngoài route?** WAF/auth/headers/CDN, cert-manager, ExternalDNS, IP allowlist.
- **Khi nào dọn target?** Sau khi xác minh không còn traffic/connection cũ, không trong lúc incident chưa ổn định.

Trong nhiều trường hợp, rollback tốt nhất chỉ đổi **đường vào** từ LB mới về LB cũ, **không** xóa route/Ingress/CRD trong lúc đang khắc phục sự cố.

### 11.2. Lưu ý rủi ro rollback tới controller đã EOL

Nếu controller cũ là **Ingress NGINX đã ngừng bảo trì**, quay về controller ấy chỉ nên được coi là **biện pháp ứng cứu tạm thời có kiểm soát** sau đánh giá rủi ro, không phải kế hoạch duy trì dài hạn. Rủi ro security không biến mất khi quay lại đường traffic cũ.

Biện pháp giảm thiểu trong giai đoạn chuyển tiếp:

- Hạn chế phạm vi public exposure và các endpoint nhạy cảm.
- Tăng giám sát/anomaly detection và cảnh báo về CVE/attack patterns.
- Giảm thời gian giữ controller cũ sau khi target đã được xác nhận.
- Có phương án thay thế khác nếu rollback về controller EOL bị security policy cấm.

Không dùng việc một bản image/chart cũ còn tải được làm lý do cho rằng nó có bản vá bảo mật.

### 11.3. Một runbook mẫu

~~~text
TRƯỚC CUTOVER
  [ ] Baseline SLO và alerts hoạt động
  [ ] Target Gateway/Ingress endpoint đã qua security + contract tests
  [ ] Controller cũ còn hoạt động và có capacity dự phòng
  [ ] Record DNS/LB config cũ, manifests và revision
  [ ] Xác định ngưỡng, người quyết định và thời gian giám sát

CANARY
  [ ] Bật lưu lượng thí điểm vào target (đúng công cụ của edge)
  [ ] So sánh status codes, latency, cert, auth, logs, traces
  [ ] Kiểm tra traffic ở cả dataplane cũ/mới

KÍCH HOẠT ROLLBACK NẾU GATE KHÔNG ĐẠT
  [ ] Dừng tăng lưu lượng canary
  [ ] Đổi routing/LB/DNS về cấu hình cũ đã lưu
  [ ] Giữ cả controller hoạt động trong cửa sổ TTL/cache
  [ ] Kiểm tra app business transactions, auth và security logs
  [ ] Ghi incident summary + nguyên nhân + test còn thiếu

SAU KHI ỔN ĐỊNH
  [ ] Không còn request tới target bị rollback
  [ ] Chốt fix và tạo test regression tương ứng
  [ ] Chỉ triển khai lại khi security/owner phê duyệt
~~~

Đây là **mẫu runbook**, không phải một script có thể chạy tự động. Lệnh rollback thực tế phụ thuộc DNS provider, LoadBalancer, CDN, Gateway implementation và GitOps workflow; không thể dùng một lệnh `kubectl rollback` chung cho mọi kiến trúc.

## 12. Bảo mật và ranh giới quyền trong hệ thống mới

### 12.1. Tách quyền platform và application

Một cách tổ chức phổ biến:

| Nhóm | Tài nguyên được quản trị | Kiểm soát |
|---|---|---|
| Platform admin | Gateway API CRDs, controller image/Helm, GatewayClass, LB/edge | K8s/CRD compatibility, patching, RBAC, TLS baseline, capacity và vendor support. |
| Network/security | Gateway listener, `allowedRoutes`, auth/WAF, external exposure, cert issuance | Domain ownership, cross-namespace rules, source IP và security guardrails. |
| Application team | HTTPRoute trong namespace được cấp, Service/backend app | Host/path/weights trong phạm vi được phép, owner và test hợp đồng. |
| SRE/on-call | Dashboards, alerts, runbooks, rollback routes | Traffic shift có audit, incident response và metric health. |

Không cho mọi namespace tự attach HTTPRoute vào một public Gateway chỉ vì CRD cho phép. `allowedRoutes` phải được xác định theo **namespace ownership**, và cross-namespace refs cần handshake đúng.

### 12.2. Chính sách `allowedRoutes` và tên hostname

Trong ví dụ mục 8, `allowedRoutes.namespaces.from: Same` là lựa chọn đơn giản cho một lab namespace. Với shared Gateway, platform có thể cho một số namespace gắn route qua namespace selector được quản lý chặt.

**Cảnh báo:** nếu ai cũng được đổi label trên namespace, họ có thể tự đưa namespace của mình vào selector được phép. Nên dùng quy tắc label do platform quản lý (ví dụ tên namespace được Kubernetes gắn) và admission policy kiểm soát quyền đổi label.

Host ownership cũng quan trọng: không để hai nhóm route cùng hostname/path quan trọng mà không có chính sách phân giải xung đột và review.

### 12.3. `ReferenceGrant` không phải quyền dùng chung mọi Secret

Cross-namespace references có thể làm rò rỉ dữ liệu hoặc trao quyền không mong muốn nếu cấp rộng. Chỉ cấp:

- `from` đúng namespace/kind được phép.
- `to` đúng kind/name đích khi có thể.
- Thời hạn/owner và mục đích rõ ràng.
- Audit khi app team muốn dùng Secret/backend ở namespace khác.

Gateway API sử dụng cơ chế chuẩn cho một số cross-namespace references, nhưng controller/vendor extensions có thể có mô hình authorization bổ sung. Không mở quyền rộng chỉ để route hết `ResolvedRefs=False`.

### 12.4. Controller version và CRD migration là thay đổi hạ tầng

Không cài Gateway API CRD manifest mới đè lên bản cũ một cách tùy tiện:

- Kiểm tra bản CRD bundle hiện tại, release channel `Standard`/`Experimental`, storage versions và upgrade notes.
- Kiểm tra controller target hỗ trợ CRD version đó; Standard channel có cam kết tương thích nhưng không phải mọi feature đều được implement.
- Xem conversion webhooks, validating admission, controller CRDs và `GatewayClass` status.
- Có backup manifests và kế hoạch nâng cấp/rollback CRD phù hợp; với thay đổi không tương thích phải xem runbook vendor.
- Chỉ một nhóm platform chịu trách nhiệm vòng đời CRD dùng chung, tránh nhiều Helm chart tự cài CRD cạnh tranh nhau.

Đây là thay đổi **phạm vi cluster**, không nên giao mỗi app tự chạy lệnh cài CRDs trên production.

### 12.5. NetworkPolicy không thay thế ingress auth

NetworkPolicy có thể giới hạn một số traffic theo Pod/namespace/IP/port khi CNI hỗ trợ, nhưng không tự mang lại:

- TLS server identity, mTLS client validation.
- JWT/OIDC verification hay HTTP authorization.
- Host/path routing, rate limit, WAF.
- Phân biệt request malicious cùng một IP được phép.

Ngược lại, Gateway HTTP filters không thay mọi chính sách node/CNI/egress. Nên kết hợp layer network, TLS, HTTP security và RBAC/admission theo threat model.

### 12.6. Secrets và certificate lifecycle

Khi chuyển controller, cần kiểm tra:

- Secret TLS đúng namespace/owner và đường reference.
- Private key không bị in vào log, Git, ticket hoặc command output.
- Issuer/cert-manager/Gateway integrations có hỗ trợ controller mới và renew flow.
- DNS-01/HTTP-01 challenges đi qua đúng endpoint khi cả hai controller chạy song song.
- TLS versions/ciphers/HSTS/default redirect không bị hạ mức.
- CA trust và upstream TLS/mTLS nếu controller mới mở TLS tới Service backend.

Đặc biệt với **HTTP-01 certificate challenge**, nếu DNS/cert-manager còn trỏ vào controller cũ trong lúc route mới được kiểm thử, renewal có thể thất bại hoặc thay đổi theo giờ. Không xóa resource/controller cũ trước khi xác minh chu kỳ cấp mới và renew.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Ingress API bị xóa nên phải xóa mọi Ingress ngay.” | Ingress API stable, feature-frozen; controller cụ thể có thể EOL, cần xác minh. |
| “Ingress NGINX đã EOL nghĩa là mọi NGINX controller EOL.” | Dự án cộng đồng `kubernetes/ingress-nginx` khác các sản phẩm/controller NGINX khác. |
| “Controller đang Running thì vẫn được bảo trì.” | Runtime healthy không chứng minh có security patches hoặc release support. |
| “Gateway API tự có proxy như Kubernetes Service ClusterIP.” | Gateway API mô tả tài nguyên; phải có controller/dataplane triển khai. |
| “Một controller hỗ trợ Gateway API nghĩa là hỗ trợ mọi field/filter.” | Cần version/profile, supportedFeatures, conformance và test target. |
| “Đổi IngressClass là mọi annotation giữ semantics.” | Annotations thường implementation-specific và có thể bị bỏ qua. |
| “Ingress và HTTPRoute path matching luôn giống nhau.” | Cần test pathType, prefix/regex, slash, precedence và filter behavior. |
| “Gateway Accepted=True nghĩa mọi HTTPRoute đã chạy.” | Đọc `Programmed`, listener status, `HTTPRoute.status.parents[]` và test traffic. |
| “`kubectl apply --dry-run=server` chứng minh DNS/LB/TLS hoạt động.” | Nó chỉ giúp validation/admission; dataplane phải được kiểm chứng riêng. |
| “Hai controller cùng xem một Ingress vẫn ổn.” | Có thể gây tranh cấu hình/status và unpredictable behavior; tách class/watch scope. |
| “Chỉ cần đổi DNS là cutover tức thì.” | TTL/cache/long-lived connections khiến traffic hai đường cùng tồn tại. |
| “Migrate TLS Secret xong là cert renewal chắc chắn hoạt động.” | Issuer/challenge/controller integration và routing vẫn cần kiểm thử. |
| “PDB của proxy/ứng dụng bảo đảm không downtime khi rollout.” | PDB có phạm vi bảo vệ nhất định; còn LB, controller, node failure và readiness. |
| “Rollback bằng cách xóa Gateway mới là đủ.” | Client có thể vẫn trỏ tới LB mới; cần chuyển đường vào và xử lý cache. |
| “Conformance Core đồng nghĩa mọi vendor extension đều portable.” | Chỉ hành vi chuẩn được kiểm thử mới có portability tương ứng; extension cần đánh giá riêng. |
| “Cứ cấp ReferenceGrant rộng là sửa được mọi lỗi route.” | Có thể tạo lỗ hổng cross-namespace; phải cấp tối thiểu đúng resource. |
| “Ingress mới được tạo có host/path đúng thì hẳn có controller xử lý.” | Cần class đúng, controller khỏe, LB address và traffic test. |
| “Proxy mới giống engine cũ nên giữ nguyên client IP/ciphers/timeouts.” | Default, config và dataplane có thể khác; cần đo/kiểm chứng. |
| “Nếu 5xx ổn thì security migration cũng ổn.” | Auth, WAF, rate limit, TLS và access logs cần test độc lập. |

## 14. Checklist lựa chọn và chuyển đổi an toàn

- [ ] Biết **controller thực tế** đang chạy: repo/image/chart, version, EOL, owner và phạm vi watch.
- [ ] Đã nhận diện deployment dùng dự án cộng đồng Ingress NGINX đã ngừng bảo trì (nếu có).
- [ ] Có ma trận **Kubernetes version ↔ controller version ↔ CRD/API version ↔ support lifecycle**.
- [ ] Đã kiểm tra Gateway API conformance profile và supportedFeatures theo **phiên bản candidate**.
- [ ] Không mặc định ExternalName, Ingress, Gateway, GatewayClass hay Service object tự tạo dataplane.
- [ ] Đã inventory IngressClass/default/legacy annotations, host/path/TLS và các policy/custom CRDs.
- [ ] Mỗi annotation/snippet quan trọng có mapping, test case, owner và trạng thái tương thích.
- [ ] Các yêu cầu WAF/OIDC/mTLS/auth/allowlist/rate limit không bị mất khi đổi controller.
- [ ] Redirect code, URL rewrite, Host/SNI, client IP, body size, gRPC/WebSocket/SSE và timeout đã kiểm thử.
- [ ] Gateway API CRDs được quản lý bằng Standard channel phù hợp, có kế hoạch version upgrade.
- [ ] Class/controller mới có LB/endpoint riêng, không sửa default class hoặc DNS public ngoài kế hoạch.
- [ ] Gateway `allowedRoutes`, cross-namespace `ReferenceGrant` và RBAC/admission theo quyền tối thiểu.
- [ ] Backend Service/EndpointSlice/Pod readiness đã khỏe trước khi test ingress.
- [ ] Có test trên endpoint mới **không dùng `--insecure`**, phân biệt DNS/TCP/TLS/HTTP/backend.
- [ ] Có baseline dashboard về request rate, latency, 4xx/5xx, auth failures, TLS errors, proxy resources.
- [ ] Có canary/traffic shift và gate rollback rõ, không chỉ deploy tài nguyên API xong là hoàn thành.
- [ ] Đã tính DNS TTL, connection pool, long-lived streams, nguồn IP và allowlist cho hai đường.
- [ ] cert-manager/ExternalDNS/CDN/WAF và certificate renewal được kiểm chứng trong dual-run.
- [ ] Controller cũ chỉ được gỡ khi chứng minh không còn route, traffic, cert flow và dependency.
- [ ] Có người trực migration window và runbook sự cố theo từng thành phần.

## 15. Câu hỏi tự kiểm tra

1. Ingress API ổn định khác với một Ingress controller còn được bảo trì ở điểm nào?
2. Vì sao việc dự án cộng đồng Ingress NGINX ngừng bảo trì **không có nghĩa** mọi NGINX ingress controller đều đã EOL?
3. `IngressClass.spec.controller` và `GatewayClass.spec.controllerName` giúp chọn implementation như thế nào?
4. Một GatewayClass báo `Accepted=True` có đủ để biết HTTPRoute cụ thể đang nhận traffic thật không?
5. Thế nào là Gateway API conformance Core/Extended và vì sao cần đọc report của **đúng phiên bản**?
6. Vì sao annotation rewrite/timeout/auth không tự chuyển tương đương khi đổi `ingressClassName`?
7. Lập bảng compatibility matrix nên phân biệt “tương đương”, “gần tương đương”, “cần extension” và “chưa hỗ trợ” ra sao?
8. Ingress path `ImplementationSpecific` có thể gây lỗi gì khi chuyển thành HTTPRoute PathPrefix?
9. Khi chuyển từ HTTP→HTTPS redirect 308 sang 301, vì sao cần test POST/PUT clients?
10. `Gateway.listeners[].allowedRoutes` khác `ReferenceGrant` trong việc phân quyền cross-namespace thế nào?
11. Vì sao hai controller cùng reconcile một Ingress hoặc cùng điều khiển DNS/LB có thể gây sự cố?
12. `kubectl apply --dry-run=server` kiểm chứng điều gì và **không** kiểm chứng điều gì về Gateway routing?
13. Nếu `HTTPRoute.status.parents[].ResolvedRefs=False`, cần kiểm tra những resource nào?
14. Vì sao cần test bằng Host/SNI trỏ tới endpoint canary mà không sửa DNS production ngay?
15. Migration thành công với HTTP 200 nhưng upload lớn lỗi 413: có thể do loại khác biệt nào?
16. Khi client nhận TLS certificate mismatch sau cutover, bạn điều tra SNI, Secret và DNS theo thứ tự nào?
17. Tại sao DNS TTL thấp không bảo đảm mọi client chuyển qua endpoint mới cùng lúc?
18. Khi nào giữ Ingress API nhưng đổi sang controller được duy trì có thể thực tế hơn chuyển ngay sang Gateway API?
19. Tại sao `ingress2gateway` chỉ nên được coi là công cụ tạo bản nháp/mapping, không là bằng chứng tương thích hoàn toàn?
20. Một controller mới hỗ trợ host/path tốt nhưng chưa hỗ trợ external auth bắt buộc. Route đó có nên cutover không?
21. Các tín hiệu nào phải có để rollback trước khi tăng canary traffic?
22. Vì sao rollback về một controller EOL là rủi ro bảo mật dù hệ thống cũ từng chạy ổn?
23. Sau khi chuyển route, vì sao chưa nên xóa controller cũ trước khi kiểm tra cert renewal, ExternalDNS, TTL/cache và active streams?

## 16. Nguồn tham khảo và nguyên tắc kiểm chứng theo phiên bản

Các tài liệu chính thức/được chủ dự án công bố, dùng để xác minh thông tin đã đề cập trong bài:

1. [Kubernetes — Ingress API và trạng thái feature-frozen](https://kubernetes.io/docs/concepts/services-networking/ingress/).
2. [Kubernetes — Ingress Controllers](https://kubernetes.io/docs/concepts/services-networking/ingress-controllers/).
3. [Kubernetes — Thông báo Ingress NGINX retirement (11/11/2025)](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/).
4. [Kubernetes — Xác nhận Ingress NGINX đã nghỉ hưu 24/03/2026](https://kubernetes.io/blog/2026/03/30/kubernetes-v1-36-sneak-peek/).
5. [Gateway API — API Overview](https://gateway-api.sigs.k8s.io/docs/concepts/api-overview/).
6. [Gateway API — Versioning và release channels](https://gateway-api.sigs.k8s.io/docs/concepts/versioning/).
7. [Gateway API — Conformance và danh sách implementations](https://gateway-api.sigs.k8s.io/docs/conformance/).
8. [Gateway API — Migration từ Ingress](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress/).
9. [Gateway API — Hướng dẫn riêng cho người dùng Ingress-NGINX](https://gateway-api.sigs.k8s.io/guides/getting-started/migrating-from-ingress-nginx/).
10. [Gateway API — Security, allowedRoutes và ReferenceGrant](https://gateway-api.sigs.k8s.io/docs/concepts/security/).
11. [Ingress2gateway — phạm vi và giới hạn công cụ](https://github.com/kubernetes-sigs/ingress2gateway).

**Tại thời điểm biên soạn 29/11/2026**, tình trạng bảo trì nêu trên về dự án cộng đồng Ingress NGINX được xác nhận theo thông báo Kubernetes; mọi tuyên bố về controller **khác** cần được kiểm tra lại bằng release notes, security advisories, ma trận hỗ trợ và conformance của phiên bản đang dùng. Các ví dụ class/controller trong bài là placeholder có cú pháp hợp lệ, **không phải** khuyến nghị cài một implementation cụ thể hoặc một tập lệnh migration chạy ngay trên production.

**Ghi nhớ:** quyết định chuyển đổi không bắt đầu bằng “đổi IngressClass hay cài Gateway API”, mà bằng **xác định controller còn được duy trì, kiểm kê hành vi hiện tại và chứng minh tính tương thích**. Dùng ma trận tính năng, conformance đúng version, chạy song song class/LB, test Host/TLS/auth/backend, canary theo SLO và rollback đã diễn tập. Chỉ ngừng controller cũ khi đã đối soát đầy đủ traffic, certificate renewal, bảo mật và các phụ thuộc còn lại.
