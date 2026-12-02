# Phân tách trách nhiệm giữa quản trị nền tảng với nhóm ứng dụng

Khi một ứng dụng Kubernetes cần được truy cập từ bên ngoài cluster, hai nhóm thường phải phối hợp. **Nhóm nền tảng** quản lý hạ tầng ingress, địa chỉ mạng, DNS, TLS, controller, chính sách an ninh và khả năng vận hành. **Nhóm ứng dụng** quản lý Deployment, Service, cổng ứng dụng, đường dẫn HTTP, hostname được cấp và yêu cầu routing. Nếu mọi thay đổi route đều cần sửa cấu hình load balancer thủ công, nền tảng trở thành nút thắt. Ngược lại, nếu mỗi nhóm ứng dụng được tự do mở listener public, tạo chứng chỉ hoặc chiếm bất kỳ hostname nào, rủi ro bảo mật và xung đột cấu hình sẽ tăng.

Trong chương **Ingress và Gateway**, bài học này giải thích cách phân chia quyền sở hữu, trách nhiệm và ranh giới kỹ thuật bằng **Ingress truyền thống** và **Gateway API**. Nội dung thuộc mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: nắm điều phối Kubernetes từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn và nguyên tắc vận hành an toàn**.

**Mục tiêu sau bài học:**

- Phân biệt Ingress object, `IngressClass`, Ingress controller và hạ tầng load balancer; biết ai nên sở hữu từng lớp.
- Hiểu các đối tượng Gateway API: `GatewayClass`, `Gateway`, `HTTPRoute`, `Service` và `ReferenceGrant`.
- Thiết kế ranh giới **platform sở hữu gateway/listener**, **team ứng dụng sở hữu route/backend** với chính sách cho phép gắn route có kiểm soát.
- Giải thích vì sao `allowedRoutes`, hostname matching, RBAC và admission phải được xem xét **cùng nhau** khi chia sẻ gateway giữa nhiều nhóm.
- Chọn mô hình sở hữu TLS, DNS, chứng chỉ, NetworkPolicy, authentication, rate limit, observability và on-call rõ ràng.
- Thực hành đọc trạng thái route, lập manifest hai namespace và kiểm chứng một đường HTTP trong cluster **đã có Gateway API controller**.
- Có ma trận xử lý sự cố và checklist triển khai an toàn để tránh quyền quá rộng, route trùng, cấu hình drift hoặc mất khả năng rollback.

## 1. Bài toán tổ chức: ai sở hữu đường đi của một HTTP request?

Giả sử một công ty có ba nhóm ứng dụng: `shop`, `billing` và `inventory`. Cả ba cần sử dụng một entrypoint HTTP(S) chung do nền tảng vận hành.

```mermaid
flowchart LR
    U["Client / DNS public"] --> L["External Load Balancer"]
    L --> G["Ingress/Gateway data plane"]
    G --> R1["shop route"]
    G --> R2["billing route"]
    G --> R3["inventory route"]
    R1 --> S1["shop Service"]
    R2 --> S2["billing Service"]
    R3 --> S3["inventory Service"]
    S1 --> P1["shop Pods"]
    S2 --> P2["billing Pods"]
    S3 --> P3["inventory Pods"]
```

Một đường truy cập hoạt động cần ít nhất các lớp:

1. **Tên miền** phân giải tới frontend phù hợp.
2. **External Load Balancer / Gateway data plane** chấp nhận kết nối, cổng và giao thức.
3. **Host/path/header routing** chọn backend theo chính sách.
4. **Service/EndpointSlice** trỏ tới các Pod sẵn sàng.
5. **CNI/NetworkPolicy**, socket lắng nghe của ứng dụng và chính sách bảo mật cho phép kết nối.

Một thay đổi ở layer 2 có thể ảnh hưởng **mọi team**; thay đổi ở layer 4 có thể chỉ ảnh hưởng một ứng dụng, trừ khi nó vượt quota hoặc gây tải hệ thống chung. Thiết kế ownership phải phản ánh **blast radius** đó.

### 1.1. Ba cấp sở hữu thường gặp

| Cấp sở hữu | Tài nguyên/quyết định điển hình | Mục đích |
| --- | --- | --- |
| **Nền tảng** | Cluster, CNI, LB, Ingress/Gateway controller, `IngressClass`/`GatewayClass`, public entrypoint, listener, capacity, SLO nền tảng | Bảo đảm hạ tầng chung ổn định và an toàn |
| **Ứng dụng** | Deployment/StatefulSet, Service, readiness, app port, HTTP route cho hostname/path đã được cấp | Triển khai tính năng độc lập trong phạm vi được cho phép |
| **An ninh/tên miền/vận hành chung** | DNS ownership, PKI/cert lifecycle, WAF/auth policy, logging/audit, danh sách hostname, tiêu chuẩn TLS | Đảm bảo trust boundary và quy trình liên phòng ban |

Các vai trò trên là **mô hình khuyến nghị**, không phải quy tắc bắt buộc của Kubernetes. Một tổ chức nhỏ có thể dùng một nhóm kiêm nhiều vai trò; điều quan trọng là ghi rõ trách nhiệm và quyền thay đổi.

### 1.2. Phân biệt control plane và data plane

**Control plane** ở đây bao gồm Kubernetes API, controller và các đối tượng khai báo route. **Data plane** là thành phần thực sự nhận và chuyển tiếp traffic (proxy, load balancer, Envoy, NGINX, HAProxy, eBPF hoặc giải pháp khác). Người dùng tạo một `HTTPRoute` không có nghĩa client ngay lập tức truy cập được: controller phải **chấp nhận, lập trình data plane và công bố địa chỉ** trước.

Một kết quả `kubectl apply` thành công chỉ xác nhận **API đã lưu object hợp lệ**, không bảo đảm listener, DNS, TLS hoặc backend khỏe.

## 2. Phân chia trách nhiệm với Ingress truyền thống

Ingress là Kubernetes resource cho HTTP/HTTPS ingress routing. Tuy nhiên một `Ingress` **không tự tạo proxy hay cân bằng tải**; phải có Ingress controller được cài đặt và một `IngressClass`/cơ chế chọn controller phù hợp.

### 2.1. Các đối tượng chính

| Thành phần | Phạm vi | Chủ sở hữu thường nên là | Vai trò |
| --- | --- | --- | --- |
| Ingress controller | Deployment/DaemonSet hoặc thành phần managed | Nền tảng | Theo dõi Ingress và cấu hình proxy/LB |
| `IngressClass` | Cluster-scoped | Nền tảng | Chọn loại controller và có thể gắn cấu hình lớp |
| `Ingress` | Namespaced | Nhóm ứng dụng, trong guardrails | Host/path → Service backend |
| `Service`, `EndpointSlice`, Pod | Namespaced | Nhóm ứng dụng (EndpointSlice thường do controller tạo) | Cung cấp backend thật |
| LoadBalancer/DNS/cert policies | Cluster/cloud/external | Nền tảng + an ninh | Public entrypoint, domain, TLS, policy |

Một `Ingress` thường yêu cầu `spec.ingressClassName` trỏ tới class được nền tảng phê duyệt. Nếu class tồn tại nhưng **không có controller hoạt động**, Ingress có thể được lưu nhưng traffic không đi tới backend.

### 2.2. Manifest Ingress do nhóm ứng dụng sở hữu

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: shop-web
  namespace: shop
spec:
  ingressClassName: approved-public
  rules:
    - host: shop.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: shop-web
                port:
                  number: 8080
  tls:
    - hosts:
        - shop.example.com
      secretName: shop-web-tls
```

Đây là **manifest minh họa**, không được áp dụng nếu `approved-public` hoặc `shop-web` chưa được nền tảng/ứng dụng tạo phù hợp. Với Ingress, backend `service.name` thường phải là Service trong **cùng namespace** với Ingress; `shop-web-tls` là TLS Secret tương ứng trong namespace của Ingress theo cơ chế Ingress thông thường. TLS termination thực tế phụ thuộc controller và hạ tầng được triển khai.

**Ranh giới nên có:** platform tạo và vận hành class/controller; nhóm ứng dụng cập nhật path/backend dưới những hostname được cấp; nền tảng/an ninh kiểm soát việc ai được claim hostname, ingress class nào được phép dùng và TLS policy nào bắt buộc.

### 2.3. Điểm bất tiện của mô hình Ingress trong multi-tenant

Với Ingress truyền thống, nhiều cấu hình mở rộng được thể hiện bằng **annotations riêng của controller**. Ví dụ rewrite, timeout, auth, canary, rate limit hoặc WAF không có semantics thống nhất giữa mọi controller.

Hệ quả:

- Người dùng khó biết annotation nào là **quyền nền tảng** và annotation nào là **quyền ứng dụng**.
- Một annotation proxy nguy hiểm có thể ảnh hưởng nhiều route nếu controller cho phép.
- Hostname/path có thể bị hai team khai báo trùng; **API Kubernetes không bảo đảm một cơ chế phân xử host/path dùng chung độc lập với controller**.
- Khi chuyển Ingress controller, những extension không chuẩn có thể phải được thiết kế lại.

Gateway API được thiết kế với nhiều resource và vai trò tách biệt rõ hơn để giải quyết bài toán ủy quyền cấu hình trong cluster dùng chung.

## 3. Gateway API: tách cơ sở hạ tầng khỏi quy tắc routing

Gateway API cung cấp mô hình resource phong phú hơn. Với HTTP routing, chuỗi điển hình:

```text
GatewayClass (cluster-scoped, nền tảng)
      │
      ▼
Gateway (namespaced, nền tảng)
      ├── listener HTTP/HTTPS, hostname, TLS, allowedRoutes
      │
      ▼
HTTPRoute (namespaced, ứng dụng)
      ├── parentRefs → Gateway/listener được phép
      ├── hostnames, matches, filters, backendRefs
      │
      ▼
Service → EndpointSlice → Pod
```

### 3.1. `GatewayClass`: chọn loại hạ tầng và controller

`GatewayClass` là resource **cấp cluster**, do nền tảng quản lý. Nó chỉ ra `spec.controllerName` là controller nào triển khai các Gateway thuộc class này; một số implementation còn có `parametersRef` để nạp cấu hình đặc thù.

```yaml
# Ví dụ cấu trúc; tên controller chỉ là placeholder,
# KHÔNG apply như một GatewayClass có thật.
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: approved-gateway
spec:
  controllerName: networking.example.com/gateway-controller
```

Nhóm ứng dụng **không cần tạo GatewayClass** để publish một HTTPRoute. GatewayClass phụ thuộc CRD, controller và chính sách nhà cung cấp; chỉ lưu YAML class không cài đặt data plane.

### 3.2. `Gateway`: điểm vào và listener do nền tảng quản lý

`Gateway` là resource **có namespace**, xác định `gatewayClassName` và listener (port, protocol, hostname, TLS, rule về Route được attach).

```yaml
# Ví dụ minh họa; yêu cầu GatewayClass/Secret được phê duyệt.
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-edge
  namespace: edge-system
spec:
  gatewayClassName: approved-gateway
  listeners:
    - name: https
      port: 443
      protocol: HTTPS
      hostname: shop.example.com
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: shop-cert
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels:
              networking.example.com/edge-access: "approved"
        kinds:
          - kind: HTTPRoute
```

**Nền tảng chịu trách nhiệm** về điểm vào HTTPS, cổng 443, TLS Secret `shop-cert` trong namespace `edge-system` (trừ khi có ủy quyền tham chiếu khác namespace phù hợp), selector namespace nào được attach và vận hành controller. `hostname: shop.example.com` giới hạn hostname được listener chấp nhận theo quy tắc Gateway API.

### 3.3. `HTTPRoute`: luật routing do ứng dụng đề xuất

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: shop-web
  namespace: shop
spec:
  parentRefs:
    - name: public-edge
      namespace: edge-system
      sectionName: https
  hostnames:
    - shop.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: shop-web
          port: 8080
```

Ứng dụng sở hữu **host/path/backend** trong phạm vi được phân quyền. Route không tự tạo listener hay TLS certificate. `parentRefs` cho biết HTTPRoute muốn attach vào Gateway nào; **Gateway có quyền chấp nhận hoặc từ chối** thông qua listener `allowedRoutes` và những điều kiện phù hợp khác.

### 3.4. Hai chiều ủy quyền là trọng tâm

- **Từ phía platform:** Gateway xác định Route loại nào/namespace nào được attach qua `allowedRoutes` và cấu hình listener.
- **Từ phía app:** HTTPRoute chọn Gateway và listener muốn sử dụng qua `parentRefs`, rồi định nghĩa các match/filter/backend trong phạm vi được phép.

Điều này khác việc cho mọi team sửa trực tiếp cùng một file cấu hình proxy. Tuy nhiên **Gateway API không thay RBAC, admission hoặc cơ chế cấp phát tên miền**. Các lớp này vẫn cần khi dùng Gateway chung cho nhiều tenant.

## 4. Ma trận quyền sở hữu chi tiết

Một mô hình RACI (Responsible, Accountable, Consulted, Informed) có thể dùng làm hợp đồng vận hành. Bảng dưới đây ghi **người thực thi/đầu mối chính**; tổ chức có thể thay đổi nhưng phải ghi rõ.

| Hạng mục | Nền tảng | Ứng dụng | An ninh/DNS/SRE |
| --- | --- | --- | --- |
| Cài đặt/nâng cấp Ingress/Gateway controller | **Chịu trách nhiệm chính** | Được thông báo về breaking changes | Phối hợp kiểm thử/security |
| `IngressClass` hoặc `GatewayClass` | **Sở hữu** | Chọn lớp đã được công bố | Kiểm tra policy |
| Gateway listener, port, protocol, public/private entrypoint | **Sở hữu** | Yêu cầu capability qua quy trình | Phối hợp kiểm soát exposure |
| Ingress/HTTPRoute của ứng dụng | Quy định guardrails và hỗ trợ | **Sở hữu** nội dung route/backend | Kiểm tra hostname/auth/rate policy |
| Deployment, Service, port, readiness, endpoint health | Cung cấp cluster/networking | **Sở hữu** | SRE hỗ trợ khi sự cố liên quan nhiều hệ thống |
| TLS Secret trên Gateway, certificate rotation | Thực thi và vận hành | Cung cấp yêu cầu domain hoặc mTLS backend | **Quy định** PKI, vòng đời, chính sách |
| DNS public, domain/subdomain reservation | Tích hợp LB/Gateway address | Yêu cầu bản ghi/hostname | **Sở hữu** quyền cấp tên và DNS |
| WAF, TLS version, global auth hoặc global rate limit | Triển khai theo sản phẩm | Khai báo yêu cầu của API | **Quy định chính sách**, review ngoại lệ |
| Route timeout/retry/header transform theo app | Định nghĩa khả năng, giới hạn | Quyết định trong policy được phép | Quan sát side effect và bảo mật |
| NetworkPolicy và egress/ingress tới backend | CNI/chính sách nền | Chỉ rõ luồng ứng dụng cần | Định nghĩa baseline và audit |
| Monitoring data plane, LB, controller | **Sở hữu** | Theo dõi mã lỗi của route ứng dụng | Tích hợp cảnh báo/SLO |
| Monitoring app, errors, readiness, latency nghiệp vụ | Cung cấp nền tảng telemetry | **Sở hữu** dashboard/SLO ứng dụng | SRE phối hợp incident |
| Incident giữa gateway và app | **Chịu trách nhiệm** nếu lỗi chung | **Chịu trách nhiệm** nếu lỗi backend | Điều phối nếu liên quan an ninh, DNS |
| Retention/cleanup route và chứng chỉ | Kiểm tra owner và lifecycle | Xóa route khi ngừng ứng dụng | Kiểm soát DNS/cert stale |

### 4.1. Ranh giới ownership không phải “nền tảng làm hết”

Nền tảng nên cung cấp một **hợp đồng tự phục vụ** để ứng dụng có thể đổi backend, thêm path đã được cấp hoặc chuyển traffic theo khả năng controller mà không yêu cầu sửa load balancer thủ công mỗi lần.

Ứng dụng vẫn chịu trách nhiệm về:

- Cấu hình `Service` chọn đúng Pod/port và có EndpointSlice Ready.
- Backward compatibility khi đổi route giữa các phiên bản API.
- Resource requests/limits và autoscaling để đáp ứng traffic mới.
- SLO, tracing, idempotency, xử lý timeout và retry hợp lý.
- Không tự mở route tới Service nhạy cảm ngoài phạm vi ứng dụng.

### 4.2. Ai được quyền phê duyệt ngoại lệ?

Các thay đổi như **listener public mới, wildcard hostname, cross-namespace backend, auth bypass, rate-limit bypass, client-IP trust, TLS certificate cross-namespace** có blast radius lớn. Chúng nên cần phê duyệt nền tảng/an ninh qua review và audit thay vì cho phép mặc định bằng annotation hoặc quyền patch rộng.

## 5. Hợp đồng nền tảng công bố cho nhóm ứng dụng

Để giảm xung đột, nền tảng nên phát hành một tài liệu/hợp đồng cụ thể:

| Thành phần hợp đồng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Gateway reference | `edge-system/public-edge` | Địa chỉ parent mà app được attach |
| Listener được cấp | `https` trên cổng 443 | App không tự tạo cổng public |
| Hostname được dùng | `shop.example.com` hoặc prefix được cấp | Không chiếm host của team khác |
| HTTPRoute API version | `gateway.networking.k8s.io/v1` nếu CRD hỗ trợ | Giảm rủi ro version/schema sai |
| Supported features | PathPrefix, RequestHeaderModifier, weighted backendRefs nếu controller hỗ trợ | Không dùng filter chưa được implement |
| Backend policy | Service cùng namespace, port được công bố; cross-namespace phải xin phép | Giới hạn traffic trái quyền |
| TLS & certificates | TLS termination tại Gateway, chứng chỉ do nền tảng quản lý | Tránh mỗi team tự sao chép private key |
| DNS & rollout | DNS do team DNS quản lý, propagation/TTL/runbook | Giúp phân biệt API apply và traffic thực |
| Security baseline | Authentication, WAF, rate limits, NetworkPolicy và audit | Những lớp bắt buộc không thể bypass |
| SLO và giới hạn | Kết nối/s, HTTP timeouts, route quota, số listener | Bảo vệ shared infrastructure |
| Hỗ trợ sự cố | Dashboard, log labels, kênh escalation, RACI | Giảm thời gian khoanh vùng |

**Hợp đồng phải dựa trên capability controller thực tế.** Không phải mọi Gateway API implementation đều hỗ trợ mọi filter, policy extension, HTTP/2, gRPC, mTLS hoặc Gateway Listener mode. Trường trong CRD được API server chấp nhận chưa chắc data plane đã lập trình tính năng đúng như mong đợi.

## 6. `allowedRoutes`: quyền attach Route vào Gateway

Một Gateway listener có thể chấp nhận Route theo namespace:

- `from: Same`: Route cùng namespace với Gateway.
- `from: All`: Route từ tất cả namespace, trong phạm vi loại Route phù hợp.
- `from: Selector`: chỉ Route trong namespace có label khớp selector.

Ví dụ dành cho gateway dùng chung:

```yaml
listeners:
  - name: https
    protocol: HTTPS
    port: 443
    allowedRoutes:
      namespaces:
        from: Selector
        selector:
          matchLabels:
            networking.example.com/edge-access: "approved"
      kinds:
        - kind: HTTPRoute
```

Đây là **mảnh `Gateway.spec`**, chưa phải manifest độc lập. Nếu nền tảng dùng `Selector`, hãy ghi rõ:

1. **Ai có quyền gắn/sửa nhãn namespace?** Một team có quyền tự thêm nhãn `edge-access=approved` vào namespace của mình có thể tự cho phép attach nếu không có policy khác.
2. Namespace label phải được cấp qua quy trình **platform-controlled** hoặc admission.
3. `allowedRoutes` giới hạn **namespace/kind của Route được attach**, không tự kiểm soát tất cả hostname và backend mà Route muốn khai báo.
4. Khi thay label hoặc policy, cần kiểm tra lại `HTTPRoute.status.parents[]` và tình trạng lập trình data plane.

### 6.1. Hostname không được chiếm tùy ý

Listener có thể khai báo `hostname: shop.example.com` hoặc wildcard phù hợp. Một HTTPRoute chỉ có hiệu lực khi hostname của Route và listener có phần giao nhau theo quy tắc Gateway API.

**Điểm bảo mật:** `allowedRoutes: from: All` cộng listener wildcard rộng có thể cho rất nhiều team yêu cầu cùng host. Cần một registry/validation policy để **bảo vệ quyền sở hữu hostname** và xử lý route conflict. Cách chọn Route khi có match trùng tuân theo quy tắc ưu tiên Gateway API và implementation phù hợp, nhưng không nên dựa vào việc “team nào apply trước sẽ thắng” làm cơ chế phân quyền.

### 6.2. Listener theo nhóm để giảm blast radius

Một gateway có thể có nhiều listener được giới hạn hostname/namespace khác nhau:

```text
Gateway shared-edge
  listener shop-https:
    hostname shop.example.com
    allowedRoutes: namespace selector team=shop

  listener billing-https:
    hostname billing.example.com
    allowedRoutes: namespace selector team=billing
```

Đây là mô hình tư duy, không phải YAML đầy đủ. Việc mỗi team có listener riêng hoặc dùng chung listener wildcard cần cân nhắc quy mô, TLS, số host, giới hạn controller và yêu cầu tách lỗi.

## 7. `ReferenceGrant`: ủy quyền tham chiếu tài nguyên khác namespace

Hai loại quyền dễ bị nhầm:

1. **Route ở namespace A muốn attach Gateway ở namespace B:** xét **`parentRefs` + Gateway `allowedRoutes`**. Không dùng `ReferenceGrant` thay cho `allowedRoutes` trong trường hợp thông thường này.
2. **HTTPRoute ở namespace A muốn đặt `backendRefs` trỏ tới Service ở namespace B:** cần **`ReferenceGrant` ở namespace B** cho phép kiểu tham chiếu tương ứng (và controller phải hỗ trợ).

### 7.1. Ví dụ Route dùng backend cross-namespace

Giả sử `shop` muốn gửi traffic tới `Service/catalog-api` thuộc namespace `catalog`. Phía HTTPRoute:

```yaml
# Mảnh HTTPRoute.spec.rules, chưa phải manifest độc lập
rules:
  - matches:
      - path:
          type: PathPrefix
          value: /catalog
    backendRefs:
      - name: catalog-api
        namespace: catalog
        port: 8080
```

**Một HTTPRoute ở namespace `shop` không tự có quyền sử dụng Service khác namespace chỉ vì có trường `backendRefs.namespace`.** Chủ sở hữu namespace `catalog` phải chấp nhận.

### 7.2. ReferenceGrant do bên sở hữu backend cấp

```yaml
apiVersion: gateway.networking.k8s.io/v1beta1
kind: ReferenceGrant
metadata:
  name: allow-shop-to-catalog
  namespace: catalog
spec:
  from:
    - group: gateway.networking.k8s.io
      kind: HTTPRoute
      namespace: shop
  to:
    - group: ""
      kind: Service
      name: catalog-api
```

`ReferenceGrant` phải nằm **trong namespace của tài nguyên được tham chiếu** (`catalog`), không nằm trong namespace Route để app tự cấp phép cho chính mình. Nó thể hiện nguyên tắc: **bên sở hữu tài nguyên được tham chiếu có quyền cho phép tham chiếu xuyên namespace**.

Một số version Gateway API cung cấp `ReferenceGrant` dưới `v1beta1`; cần kiểm tra CRD được cài trong cluster trước khi dùng manifest mẫu. `ReferenceGrant` không thay NetworkPolicy, auth ứng dụng hoặc quyền dữ liệu. Nó cũng không khẳng định mọi kiểu cross-namespace reference đều được implementation hỗ trợ.

### 7.3. Cross-namespace TLS Secret

Nếu một Gateway listener cần tham chiếu `Secret` TLS nằm **ngoài namespace của Gateway**, cần tuân thủ cơ chế ReferenceGrant/namespace và support level tương ứng. Mô hình dễ quản trị hơn trong nhiều tổ chức là **certificate và Secret TLS thuộc namespace Gateway của nền tảng**, được controller/cert manager chuyên trách cập nhật.

Đừng copy private key TLS sang nhiều namespace chỉ để giải quyết quyền truy cập; làm vậy tăng số nơi lưu trữ credential và độ phức tạp khi revoke/rotate.

## 8. TLS, DNS và chứng chỉ: sở hữu chung nhưng trách nhiệm rõ

Đường đi HTTPS gồm nhiều phần:

```text
Client
  ├── DNS A/AAAA: tên host → địa chỉ frontend
  ├── TCP 443 / TLS SNI & certificate validation
  ↓
External LB / Gateway listener
  ├── TLS termination hoặc pass-through theo thiết kế
  ├── chọn route bằng hostname/path/header
  ↓
Backend Service → EndpointSlice → Pod
```

### 8.1. Ai tạo và rotate chứng chỉ?

Một mô hình khuyến nghị:

- **Nền tảng/PKI:** cấp wildcard/hostname certificate, kiểm soát Secret TLS trên namespace Gateway, định nghĩa TLS versions/cipher suites được phép, rotate và alert sắp hết hạn.
- **Ứng dụng:** đăng ký hostname, kiểm tra redirect/URL/cookie/CORS và tính tương thích khi TLS termination xảy ra tại Gateway.
- **SRE/an ninh:** audit DNS ownership, kiểm tra certificates và theo dõi lỗi TLS handshake, misissuance, SNI mismatch.

TLS Secret kiểu `kubernetes.io/tls` thường chứa `tls.crt` và `tls.key`. Cấp quyền đọc Secret này rộng cho mọi developer chỉ vì họ cần sửa HTTPRoute là **không hợp lý**.

### 8.2. DNS và Gateway address do ai quản lý?

`Gateway.status.addresses` hoặc trạng thái controller/LB có thể công bố địa chỉ để DNS trỏ đến. Tuy nhiên:

- Gateway object có thể chưa được lập trình xong, hoặc chưa có địa chỉ ngoài.
- Một địa chỉ có thể là **private** trong VPC chứ không truy cập Internet được.
- A/AAAA records, TTL và thời gian propagation phải do đơn vị DNS quản lý.
- ExternalDNS hoặc automation tương đương **không có sẵn mặc định**; nếu cài đặt, quyền và nguồn sự thật phải được kiểm soát.
- Không tự công bố AAAA nếu listener/capability IPv6 frontend chưa được kiểm chứng.

Ứng dụng có thể **yêu cầu** tạo hostname, nhưng không nên tùy ý ghi đè DNS của tenant khác.

### 8.3. TLS termination và backend TLS

TLS ở frontend có thể được terminate tại Gateway rồi kết nối backend bằng HTTP hoặc HTTPS theo kiến trúc. Nếu cần end-to-end encryption, mTLS hoặc xác minh certificate của backend, phải chọn policy/implementation có hỗ trợ và quản lý trust roots/identity đúng cách.

**HTTPS ở bên ngoài không tự bảo đảm traffic từ Gateway tới Pod được mã hóa.** Ngược lại, đẩy yêu cầu mTLS vào một annotation/controller extension không có trong capability contract có thể bị bỏ qua hoặc bị từ chối.

## 9. RBAC, namespace và admission: ba hàng rào khác nhau

### 9.1. RBAC giới hạn resource được thay đổi

Một nguyên tắc cơ bản:

- Ứng dụng có thể `get/list/watch/patch/create` HTTPRoute **trong namespace của mình** nếu quy trình triển khai cần.
- Nền tảng giữ quyền quản lý `GatewayClass`, `Gateway` và listener; không cấp app `patch gateways` ở namespace edge-system.
- Không cấp app quyền sửa Secret TLS của gateway hoặc label namespace được dùng làm cơ chế phê duyệt attach.
- Chỉ cấp quyền `ReferenceGrant` cho nhóm kiểm soát namespace backend, không mở rộng tự do cho mọi team.

Ví dụ Role dành cho **pipeline ứng dụng** chỉ quản lý HTTPRoute, không chứa quyền Gateway:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: route-publisher
  namespace: shop
rules:
  - apiGroups: ["gateway.networking.k8s.io"]
    resources: ["httproutes"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
```

Role này **chỉ là một phần RBAC**, cần `RoleBinding` đến danh tính CI phù hợp để sử dụng. Quyền `create/update/patch HTTPRoute` có thể cho phép thay hostnames/parentRefs/backendRefs trong namespace; để giới hạn **tên host cụ thể hoặc từng field**, phải kết hợp admission/pipeline review.

### 9.2. Admission kiểm soát nội dung route

RBAC chuẩn không nói “principal này chỉ được tạo HTTPRoute cho host `shop.example.com`” bằng cách so một field sâu trong object. Có thể dùng:

- `ValidatingAdmissionPolicy` trên cluster/kind/resource được hỗ trợ, hoặc admission webhook.
- Một policy engine được tổ chức triển khai như Kyverno/OPA Gatekeeper.
- GitOps/CI approval, signed commits và môi trường review trước khi đồng bộ.

Những điều nên kiểm tra:

1. Namespace/app được cấp hostname nào?
2. `parentRefs` chỉ được trỏ Gateway/listener nào?
3. `backendRefs` có trỏ Service được phép, port cho phép và không vượt namespace/ReferenceGrant không?
4. Filters/rewrite/headers có thể tạo open redirect, auth bypass hoặc giả mạo header định danh không?
5. Route có thể chiếm wildcard/host đang do đội khác sở hữu không?
6. Việc thêm namespace label có giúp vượt chính sách `allowedRoutes` không?

### 9.3. NetworkPolicy và Pod Security không thay Gateway policy

NetworkPolicy kiểm soát lưu lượng tới Pod nếu CNI hỗ trợ; Pod Security Admission giới hạn các hành vi runtime/host của Pod. **Cả hai không tự định nghĩa quyền claim hostname, route path hay attach Gateway**.

Đồng thời, Gateway `allowedRoutes` không thay NetworkPolicy: Route có thể được chấp nhận nhưng dataplane **không thể kết nối backend** vì ingress policy default-deny.

### 9.4. Phân tách namespace là cần nhưng chưa đủ

Ví dụ:

```text
edge-system       → Gateway, controller-related policy, TLS Secrets
shop              → Deployment, Service, HTTPRoute
billing           → Deployment, Service, HTTPRoute
inventory         → Deployment, Service, HTTPRoute
```

Nếu người dùng được tự tạo/sửa namespace labels dùng cho `allowedRoutes`, hoặc mọi team đều có quyền sửa Gateway, cấu trúc namespace trên **chưa hình thành trust boundary đúng**. Namespace isolation chỉ có hiệu quả khi đi cùng RBAC, admission, ownership và network policy phù hợp.

## 10. Quy trình GitOps/CI: platform release khác application release

Một ưu điểm của việc tách resource là **hai vòng đời có thể tiến hành độc lập**.

### 10.1. Vòng đời nền tảng

```text
Chọn controller/class/version
   ↓
Kiểm thử GatewayClass & data plane
   ↓
Tạo Gateway, listeners, TLS, allowedRoutes
   ↓
Xác minh Programmed/addresses/health/cert/DNS
   ↓
Mở quyền attach có kiểm soát
   ↓
Theo dõi SLO, capacity, security và nâng cấp controller
```

Một đợt upgrade controller/LB nên có kế hoạch rollback riêng. Không để nhóm ứng dụng tự chỉnh `GatewayClass` khi rollout ứng dụng vì thay đổi có thể ảnh hưởng mọi tenant.

### 10.2. Vòng đời ứng dụng

```text
Build image, test Deployment/Service
   ↓
Review hostname/path/backend/HTTPRoute
   ↓
Apply Deployment/Service vào namespace app
   ↓
Kiểm tra Pod Ready, EndpointSlice và Service port
   ↓
Apply HTTPRoute, chờ controller Accepted/ResolvedRefs
   ↓
Đo traffic, TLS, errors, latency, retry, tracing
   ↓
Promote / rollback route và version ứng dụng
```

**Ứng dụng có thể rollback HTTPRoute mà không rollback Gateway** nếu nền tảng chung vẫn khỏe. Tuy nhiên nếu backend đã thay schema/dữ liệu, rollback routing không khôi phục database; cần phối hợp release/rollforward.

### 10.3. Quy tắc tránh cấu hình drift

- Nền tảng có repository/ownership của GatewayClass, Gateway, policies, DNS/cert automation.
- Team ứng dụng có repository/ownership của Deployment, Service và HTTPRoute hoặc Ingress được duyệt.
- GitOps controller có quyền theo **namespace và resource** tương ứng; không mặc định cấp tất cả quyền cluster-admin cho pipeline.
- Thay đổi bằng `kubectl edit` trên production có thể bị GitOps **reconcile trở lại**; ưu tiên sửa nguồn sự thật.
- Giữ release ID, image digest, route generation, GatewayClass/controller version trong sự kiện triển khai và dashboard.

### 10.4. Hợp đồng thay đổi không tương thích

Trước khi nền tảng đổi listener/hostname, cert policy hoặc data plane version, phải:

1. Kiểm kê Route đang attach listener và các khả năng đang được sử dụng.
2. Thông báo nhóm ứng dụng về deprecation, maintenance window và thay đổi hành vi.
3. Triển khai canary Gateway/Ingress class hoặc pool thử nghiệm nếu nền tảng hỗ trợ.
4. Đo lỗi theo host/path, protocol (HTTP/2, gRPC), TLS và backend.
5. Có đường rollback về controller/config được hỗ trợ.

**Không xóa một Gateway dùng chung để “làm mới route”** khi chưa hiểu ảnh hưởng đa tenant.

## 11. Thực hành theo hai vai trò: Gateway và HTTPRoute ở hai namespace

Mục tiêu lab:

1. **Nền tảng** sở hữu Namespace label cho phép attach, Gateway và listener.
2. **Ứng dụng** sở hữu Deployment, Service và HTTPRoute.
3. Quan sát `Gateway.status`, `HTTPRoute.status.parents`, EndpointSlice, Pod readiness và kiểm tra HTTP có Host header.
4. Phân tích vì sao route có thể bị từ chối mà không cần sửa ứng dụng hay quyền nền tảng vô hạn.

**Điều kiện bắt buộc:** cluster **thử nghiệm** đã cài Gateway API CRDs và có Gateway controller + `GatewayClass` thực tế được phê duyệt; người vận hành được quyền tạo Gateway, app được quyền tạo Deployment/Service/HTTPRoute. Không tự cài CRD, thay controller, đổi DNS hoặc mở LB public chỉ để chạy bài. **Tạo Gateway có thể khiến cloud controller provision LoadBalancer và phát sinh chi phí/địa chỉ công khai**: chỉ apply phần platform khi đây là sandbox được phê duyệt; nếu không, dùng manifest để học và các lệnh read-only trên tài nguyên có sẵn.

### 11.1. Kiểm tra capability trước

```bash
kubectl config current-context
kubectl cluster-info
kubectl api-resources | grep -E 'gatewayclasses|gateways|httproutes'
kubectl get gatewayclasses

# Chỉ đọc nếu có quyền; không assume Gateway API được cài sẵn
kubectl get gateways -A
kubectl get httproutes -A
```

Nếu shell là PowerShell, dùng `Select-String` thay `grep`. Nếu `GatewayClass` không tồn tại, bỏ qua bước apply; có thể đọc mô hình hoặc dùng Ingress lab thay thế trên controller sẵn có. **API có CRD không chứng minh Gateway controller đã hoạt động**; cần đọc điều kiện class và tài liệu triển khai thực tế.

### 11.2. Phần nền tảng: namespace label và Gateway

Sau khi có quyền và xác nhận **GatewayClass hiện hữu**, lưu một bản manifest `platform-edge-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: edge-platform-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: edge-app-lab
  labels:
    networking.example.com/gateway-access: "shared-demo"
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: shared-demo
  namespace: edge-platform-lab
spec:
  gatewayClassName: REPLACE_WITH_APPROVED_GATEWAYCLASS
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: demo.example.test
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels:
              networking.example.com/gateway-access: "shared-demo"
        kinds:
          - kind: HTTPRoute
```

**Trước khi dùng**, thay `REPLACE_WITH_APPROVED_GATEWAYCLASS` bằng tên class **có thật** của sandbox. `demo.example.test` là hostname tài liệu/thử nghiệm, **không phải một domain DNS public có thật**. Listener HTTP cổng 80 chỉ để kiểm chứng routing trong môi trường cách ly; production cần HTTPS/TLS và policy công bố ra ngoài.

Ý nghĩa phân quyền:

- Chỉ platform tạo/sửa `Gateway` và nhãn `networking.example.com/gateway-access` trên namespace ứng dụng.
- Ứng dụng không được tự sửa namespace labels để qua mặt `allowedRoutes`.
- HTTPRoute ở `edge-app-lab` có thể xin attach `shared-demo/http` nếu controller và các điều kiện khác chấp nhận.
- Gateway có hostname cụ thể `demo.example.test`, tránh mở listener wildcard không kiểm soát trong lab.

**Chỉ platform operator đã được phê duyệt mới làm bước ghi này**:

```bash
# Sau khi thay đúng GatewayClass, kiểm tra admission/schema
kubectl apply --dry-run=server -f platform-edge-lab.yaml

# Chỉ chạy trong sandbox được duyệt; có thể tạo LB/chi phí
kubectl apply -f platform-edge-lab.yaml

kubectl -n edge-platform-lab get gateway shared-demo -o yaml
kubectl get namespace edge-app-lab --show-labels
```

Nếu `dry-run` báo invalid class hoặc CRD/schema, đừng sửa cluster production để theo bài. Nếu namespace tên trùng đã tồn tại, **không áp dụng manifest có thể thay label** của một namespace do người khác sở hữu; đổi tên namespace lab và cập nhật đồng bộ references.

### 11.3. Phần ứng dụng: Deployment, Service và HTTPRoute

Lưu `app-route-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-app
  namespace: edge-app-lab
  labels:
    app: demo-app
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-app
  template:
    metadata:
      labels:
        app: demo-app
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: demo-app
  namespace: edge-app-lab
spec:
  type: ClusterIP
  selector:
    app: demo-app
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: demo-route
  namespace: edge-app-lab
spec:
  parentRefs:
    - name: shared-demo
      namespace: edge-platform-lab
      sectionName: http
  hostnames:
    - demo.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: demo-app
          port: 80
```

Service và Route **cùng namespace**, nên ví dụ này **không cần ReferenceGrant cho backend**. Route được phép attach Gateway khác namespace nhờ `allowedRoutes` phù hợp của Gateway, không phải vì Service dùng `ClusterIP`.

Áp dụng bởi danh tính app được cấp quyền:

```bash
kubectl -n edge-app-lab apply --dry-run=server -f app-route-lab.yaml
kubectl -n edge-app-lab apply -f app-route-lab.yaml

kubectl -n edge-app-lab rollout status deployment/demo-app --timeout=180s
kubectl -n edge-app-lab get deployments,services,pods,httproutes
kubectl -n edge-app-lab get endpointslices \
  -l kubernetes.io/service-name=demo-app
```

Nếu sandbox áp dụng Pod Security Restricted, image `nginx:stable-alpine` có thể cần chạy root để bind cổng 80; thay bằng image unprivileged/port được duyệt theo chính sách thay vì vô hiệu hóa admission. Không áp dụng manifest ở namespace production.

### 11.4. Xác minh trạng thái chấp nhận và lập trình route

```bash
kubectl -n edge-platform-lab get gateway shared-demo -o yaml
kubectl -n edge-app-lab get httproute demo-route -o yaml
kubectl -n edge-app-lab describe httproute demo-route
kubectl -n edge-app-lab get pods -l app=demo-app -o wide
kubectl -n edge-app-lab get endpointslices \
  -l kubernetes.io/service-name=demo-app -o yaml
```

Cần kiểm tra:

| Đối tượng | Trạng thái cần đọc | Cách diễn giải |
| --- | --- | --- |
| GatewayClass | `status.conditions`, đặc biệt dấu hiệu `Accepted` nếu có | Controller có nhận class hợp lệ không? |
| Gateway | `status.conditions` / `status.listeners[]` / `status.addresses` | Listener có được lập trình, có address không? |
| HTTPRoute | `status.parents[].conditions` | Route có `Accepted=True` và `ResolvedRefs=True` theo parent phù hợp không? |
| Service | `spec.ports`, `spec.selector` | Backend name, port và label có đúng không? |
| EndpointSlice | `endpoints[].conditions.ready` và addresses | Có Pod endpoint Ready cho backend không? |
| Pod | Ready, Events, container logs | App có chạy và lắng nghe trên port đó không? |

**`Accepted=True` không đồng nghĩa HTTP end-to-end đã thành công**. Còn phải kiểm tra data plane address, DNS/Host, TLS, network policy và ứng dụng. Các condition cụ thể, tên reason hoặc độ chi tiết phụ thuộc version/controller; tránh phán đoán từ một trường `status` đơn lẻ.

### 11.5. Gửi request HTTP có Host header trong sandbox

Khi Gateway đã có **địa chỉ truy cập từ vị trí test** (theo `status.addresses`/cloud LB), có thể thử:

```bash
# Thay GATEWAY_ADDRESS bằng địa chỉ IPv4 hoặc DNS thực có thể truy cập.
# Không chạy lệnh này tới Internet public nếu sandbox chưa được duyệt.
curl -i -H 'Host: demo.example.test' http://GATEWAY_ADDRESS/
```

`Host` phải khớp hostname của listener và HTTPRoute. Trường hợp địa chỉ Gateway là IPv6 literal, URL phải đặt IPv6 trong `[ ]`. Nếu Gateway chưa có address, controller chưa Programmed hoặc load balancer chưa provision, **không cố gắng suy đoán IP**.

Một HTTP 200 từ NGINX chứng minh đường request đã tới một backend trong điều kiện test; **không chứng minh TLS, DNS public, WAF hay IPv6** vì lab chỉ dùng HTTP và Host header để kiểm thử routing logic.

### 11.6. Phân tích một route không được chấp nhận

Không cần thử chiếm hostname của team khác. Hãy **mô phỏng bằng suy luận**:

| Thay đổi giả định | Kỳ vọng | Ai xử lý? |
| --- | --- | --- |
| Bỏ label cho phép trên namespace app | Route có thể không được attach vì `allowedRoutes` | Nền tảng xác minh quyền namespace |
| `parentRefs.sectionName` sai | Route không khớp listener mong muốn | Ứng dụng sửa route hoặc hỏi platform |
| `hostnames` không khớp listener | Route không thể có match hiệu lực trên listener đó | App chọn hostname được cấp; platform kiểm tra listener |
| `backendRefs.name` sai | Reference không resolve, backend không nhận request | Ứng dụng sửa Service name/port |
| Backend Service có EndpointSlice trống | Route có thể vẫn Accepted nhưng request không có backend khỏe | Ứng dụng kiểm tra selector/readiness |
| Không có Gateway controller | CRD có thể lưu resource nhưng data plane không xử lý | Nền tảng cài/vận hành controller |

Không nên tạo những thay đổi gây gián đoạn trên Gateway dùng chung chỉ để thử status lỗi. Dùng cluster test hoặc policy tests trong CI.

### 11.7. Dọn dẹp đúng quyền sở hữu

**Ứng dụng** chỉ xóa tài nguyên của mình:

```bash
kubectl -n edge-app-lab delete -f app-route-lab.yaml
```

**Nền tảng**, sau khi chắc chắn Gateway/namespace chỉ phục vụ lab và không còn tài nguyên của người khác, mới cân nhắc:

```bash
kubectl delete -f platform-edge-lab.yaml
```

Việc xóa Gateway có thể giải phóng LB/address và ảnh hưởng chi phí/đường traffic. Nếu dùng tài nguyên đã có của platform để thực hành, **không xóa Gateway/namespace đó**; chỉ dọn những resource app do bạn tạo và được phép sở hữu.

## 12. Nếu chỉ có Ingress controller: hợp đồng quyền tương đương

Không phải cluster nào cũng cài Gateway API. Khi chỉ có Ingress, vẫn có thể phân tách trách nhiệm tốt bằng:

- Platform sở hữu `IngressClass`, Ingress controller, LB, public DNS, TLS baseline.
- App tạo `Ingress` trong namespace của mình và tham chiếu class được duyệt.
- Admission/GitOps kiểm tra `spec.rules[].host`, `spec.tls[].hosts`, `spec.ingressClassName` và annotations nhạy cảm.
- DNS/cert management do nền tảng/an ninh điều phối với app.
- Backend Service và Pod readiness do app chịu trách nhiệm.

### 12.1. Mẫu Ingress chỉ dành cho lớp ứng dụng

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: demo-ingress
  namespace: edge-app-lab
spec:
  ingressClassName: APPROVED_INGRESS_CLASS
  rules:
    - host: demo.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: demo-app
                port:
                  number: 80
```

Phải thay `APPROVED_INGRESS_CLASS` bằng class có thật và bảo đảm `demo-app` Service tồn tại; **không apply đồng thời Ingress và HTTPRoute vào một entrypoint public mà chưa thiết kế thứ tự routing**, tránh hai controller cùng công bố hostname không chủ đích.

### 12.2. Vì sao cần xem annotations rất kỹ?

Một số controller hỗ trợ rewrite, auth, upstream TLS, rate limit hoặc custom snippets qua annotations. Quyền cho app sửa `metadata.annotations` không tự giới hạn nội dung extension. Platform nên:

1. Công bố danh sách annotations được hỗ trợ.
2. Chặn custom config/snippet nguy hiểm theo khả năng sản phẩm.
3. Kiểm thử annotation behavior trong CI/admission.
4. Có quy trình khi controller nâng cấp làm annotation đổi ý nghĩa.

**Ingress là API ổn định nhưng không có đầy đủ semantic đa vai trò như Gateway API.** Tránh gán mọi trách nhiệm bảo mật cho một annotation không được kiểm soát.

## 13. Quan sát, SLO và khắc phục sự cố giữa hai nhóm

Một request thất bại có thể xuất phát từ nhiều lớp. Cần tách **nơi quan sát sự cố** và **người có quyền sửa**.

### 13.1. Các loại lỗi thường gặp

| Triệu chứng | Nơi khoanh vùng trước | Người xử lý chính |
| --- | --- | --- |
| HTTPRoute không có `Accepted=True` | ParentRef, `allowedRoutes`, hostname listener, policy | App + platform theo nguồn cấu hình |
| `ResolvedRefs=False` | BackendRefs, Service namespace/name/port, ReferenceGrant | App hoặc chủ sở hữu backend |
| Gateway `Programmed=False` hoặc không có address | Controller, class, listener, LB/cloud quota | Platform |
| DNS không trỏ Gateway | DNS zone/ExternalDNS, TTL, Gateway address | DNS/platform |
| TLS handshake/certificate expired | SNI, TLS Secret, PKI, cert controller | Platform/an ninh |
| HTTP 404 từ entrypoint | Host/path không match, route conflict, backend trả 404 | App và platform phân biệt nguồn 404 |
| HTTP 503/502 từ proxy | Backend endpoints trống, Service port, app lỗi hoặc network policy | App; platform nếu lỗi data plane |
| HTTP 504 hoặc timeout | Gateway timeout, app latency, network, downstream dependency | Điều tra cả hai phía |
| Route Accepted nhưng request không tới Pod | Data plane, LB, CNI/NetworkPolicy hoặc sai backend | Platform + app |
| Một app mới gây nhiều 429 | Rate policy, app concurrency, quota hoặc lỗi retry | App với guardrails platform |
| Mọi hostname cùng lỗi | Shared LB, Gateway controller, DNS, certificate wildcard | Platform/SRE incident chung |

**HTTP status một mình không xác định nguồn gốc.** Một 404 có thể do Gateway không match route hoặc do ứng dụng trả 404. Dùng request ID/tracing, access log ở proxy và app logs để xác định request đã đi qua những lớp nào.

### 13.2. Bộ lệnh chỉ đọc

```bash
# Gateway API nếu cluster có CRDs/được cấp quyền
kubectl get gatewayclasses
kubectl -n edge-platform-lab get gateway shared-demo -o yaml
kubectl -n edge-app-lab get httproute demo-route -o yaml
kubectl -n edge-app-lab describe httproute demo-route

# Backend do ứng dụng quản lý
kubectl -n edge-app-lab get deployments,services,pods -o wide
kubectl -n edge-app-lab get endpointslices \
  -l kubernetes.io/service-name=demo-app -o yaml
kubectl -n edge-app-lab get events \
  --sort-by=.metadata.creationTimestamp

# Kiểm tra quyền theo danh tính hiện tại
kubectl auth can-i get httproutes.gateway.networking.k8s.io -n edge-app-lab
kubectl auth can-i patch gateways.gateway.networking.k8s.io -n edge-platform-lab
```

`kubectl auth can-i` chỉ mô tả permission cho yêu cầu API; **không chứng minh một Route cụ thể được Gateway listener chấp nhận**. Nếu kết quả `no` với quyền sửa Gateway của app, đó thường là guardrail mong muốn, không phải lỗi.

### 13.3. SLO và dashboard nên tách lớp

**Nền tảng** theo dõi health data plane, TLS failures, certificate expiry, Gateway/Ingress controller reconcile errors, LB health, latency tại entrypoint, saturation và số route lỗi.

**Ứng dụng** theo dõi p95/p99 latency, error rate theo host/path, readiness, app-side timeout, queue length, rate limit hit, request volume và downstream dependencies. **SRE/an ninh** cần dashboard chung để phân biệt outage shared gateway với regression một backend.

Giữ log/traces có **hostname, route ID, namespace, Service backend, request ID** theo mức phù hợp. Tránh log bearer token, cookie nhạy cảm hoặc private key khi debug TLS.

## 14. Runbook phối hợp sự cố: không sửa sai tầng

Một quy trình ứng phó tốt có thể theo thứ tự:

1. **Xác nhận phạm vi:** một host/path hay mọi host cùng Gateway? Chỉ IPv6 hay cả IPv4? Chỉ phiên bản ứng dụng mới hay toàn bộ tenant?
2. **Xác nhận frontend:** DNS, LB address, TLS/SNI, HTTP listener có hoạt động không?
3. **Kiểm tra trạng thái khai báo:** GatewayClass/Gateway/HTTPRoute hoặc Ingress/IngressClass đã được controller nhận chưa?
4. **Kiểm tra backend:** Service selector, EndpointSlice Ready, Pod Ready, port, NetworkPolicy, logs.
5. **Đối chiếu thay đổi gần đây:** app release, route update, namespace labels, cert rotation, controller upgrade, CNI/LB thay đổi.
6. **Giảm tác động:** rollback Route hoặc app nếu sự cố chỉ một tenant; platform rollback controller/config khi outage dùng chung và có runbook.
7. **Bảo toàn bằng chứng:** status conditions, generation/observedGeneration, logs, metrics, sự kiện GitOps và cloud LB.
8. **Khôi phục và xác nhận:** test host/path, cả HTTP status lẫn dữ liệu nghiệp vụ, latency, TLS, auth, rate policy; xác nhận hết 5xx.

### 14.1. Hai kịch bản cụ thể

**Kịch bản A — Sau khi app đổi HTTPRoute, chỉ `shop.example.com` bị 404.** App kiểm tra host/path/match, trạng thái `Accepted`/`ResolvedRefs`, backend Service. Platform xác nhận listener `shop.example.com` vẫn hoạt động và không có route conflict. Nếu controller chung vẫn khỏe, ưu tiên rollback Route/app trong phạm vi team, **không restart toàn bộ Gateway controller**.

**Kịch bản B — Mọi host HTTPS cùng lỗi certificate.** Đây là nghi vấn **shared TLS/cert pipeline**; platform/an ninh kiểm tra Certificate, Secret, SNI, ingress data plane và thời hạn chứng chỉ. Việc mỗi app tự tạo certificate và sửa Route riêng có thể làm tình hình khó kiểm soát hơn.

### 14.2. Escalation contract rõ ràng

Một ticket nên có: namespace, resource name/kind, hostname, path, Gateway/Ingress class, thời điểm lỗi UTC, request ID, route condition, thông tin Pod/Service/EndpointSlice, kết quả test từ ngoài/trong cluster, và thay đổi gần nhất. Không cần gửi nguyên Secret TLS hoặc toàn bộ environment của Pod.

## 15. Chuyển từ Ingress sang Gateway API mà không mất quyền sở hữu

Mục tiêu của migration **không chỉ đổi YAML Ingress thành HTTPRoute**. Cần bảo toàn hợp đồng và SLO của người dùng.

### 15.1. Kiểm kê trước migration

- IngressClass nào đang phục vụ host nào?
- Những annotation nào đang dùng cho rewrite, timeout, auth, canary, rate limit, headers, WAF?
- TLS termination và Secret hiện ở namespace nào? Có wildcard/renewal pipeline không?
- DNS trỏ tới LB gì, có IPv4/IPv6 và TTL bao nhiêu?
- Những namespace/team nào có thể tạo hoặc sửa Ingress? Có host conflict hiện tại không?
- Backend Service, pathType semantics, regex, gRPC, WebSocket và streaming requirements là gì?

Không mặc định mọi Ingress annotation có bản dịch 1:1 sang Gateway API filter chuẩn. Một số tính năng phải dùng policy extension của controller, route kind khác hoặc thiết kế proxy.

### 15.2. Quy trình migration

```text
Inventory Ingress, annotations, DNS, cert & routes
         ↓
Platform dựng GatewayClass/Gateway thử nghiệm
         ↓
Định nghĩa hợp đồng: listeners, hostnames, allowedRoutes, TLS
         ↓
App tạo HTTPRoute với backend Service hiện có
         ↓
Kiểm thử Accepted/ResolvedRefs + HTTP/TLS/auth/policy
         ↓
Canary traffic / DNS cutover theo runbook được duyệt
         ↓
Theo dõi error budget, rollback nếu sai
         ↓
Dọn Ingress/LB/cert cũ sau cửa sổ rollback
```

**Không để hai controller tranh cùng hostname** và giả định thứ tự xử lý sẽ ổn định. Dùng môi trường thử nghiệm, host kiểm thử, chiến lược traffic cutover hoặc DNS cụ thể đã được phê duyệt.

### 15.3. Rollback gồm cả hạ tầng và ứng dụng

Ứng dụng có thể khôi phục Route cũ, nhưng nếu DNS đã chuyển tới Gateway khác, hoặc TLS Secret/Ingress controller cũ bị dọn, chỉ rollback HTTPRoute là chưa đủ. Runbook phải ghi **ai khôi phục DNS/LB/listener** và **ai kiểm tra backend**; tránh xóa controller/Ingress trước khi hết cửa sổ rollback.

## 16. Checklist thiết kế ownership và bài tập tự kiểm tra

### 16.1. Checklist trước khi cho team tự phục vụ route

1. **Tách quyền resource:** platform quản lý GatewayClass/Gateway/IngressClass/controller, app quản lý Route/Ingress/Service trong namespace.
2. **Công bố endpoint contract:** gateway/listener/class, hostname được cấp, backend service port, TLS/DNS/route features.
3. **Kiểm soát `allowedRoutes`:** chỉ namespace phù hợp được attach; quyền sửa namespace labels do platform/admission kiểm soát.
4. **Giới hạn hostname:** không dựa đơn độc vào allowedRoutes để ngăn host hijacking hoặc route conflict.
5. **Rõ `ReferenceGrant`:** backend cross-namespace được chủ sở hữu backend cấp phép; attach Gateway cross-namespace dùng `allowedRoutes`.
6. **Phân chia TLS và Secret:** PKI/cert rotation/ACL thuộc nền tảng hoặc bộ phận an ninh; không cấp app quyền đọc private key chung.
7. **Kiểm thử bảo mật routing:** auth/WAF/rate/rewrite/header policies theo implementation, chặn bypass và cross-tenant access.
8. **Xác nhận backend:** Service selectors, EndpointSlice readiness, CNI/NetworkPolicy và ứng dụng listen đúng port.
9. **Giám sát hai phía:** Accepted/ResolvedRefs/Programmed, LB/DNS/TLS và app latency/errors.
10. **Có audit và GitOps:** resource owner, approval, release ID, immutable image digest, drift detection và rollback.
11. **Kiểm thử hết đường request:** Host/SNI, TLS, HTTP status, body, auth, latency, IPv4/IPv6 khi cần.
12. **Định nghĩa khả năng scale:** gateway capacity, route quota, autoscaling backend và giảm noisy neighbor.
13. **Có incident RACI:** ai sửa Gateway, ai sửa HTTPRoute, ai phụ trách DNS/cert và ai điều phối shared outage.
14. **Giữ môi trường test riêng:** không thay Gateway public hoặc xóa namespace của người khác để thực hành.
15. **Review thay đổi controller/CRD:** feature support, release notes, điều kiện và compatibility với routes đang tồn tại.

### 16.2. Câu hỏi tự kiểm tra

1. `IngressClass` và `Ingress` khác nhau ở phạm vi và trách nhiệm? Vì sao tạo Ingress chưa chắc public URL hoạt động?
2. Trong Gateway API, `GatewayClass`, `Gateway` và `HTTPRoute` thường thuộc nhóm nào?
3. Vì sao một nhóm app chỉ được phép sửa HTTPRoute mà không được sửa Gateway listener?
4. `parentRefs` và `allowedRoutes` kiểm soát hai phía nào của việc attach Route?
5. Một Gateway cho `from: All`. Điều này có tự bảo đảm mỗi team chỉ dùng hostname của họ không?
6. Vì sao nhãn namespace trong `allowedRoutes.from: Selector` phải được quản lý như một quyền nhạy cảm?
7. HTTPRoute ở `shop` trỏ Service cùng namespace có cần ReferenceGrant không? Trỏ Service ở `catalog` thì sao?
8. ReferenceGrant cho backend Service khác namespace phải được tạo ở namespace nào?
9. `Accepted=True` và `ResolvedRefs=True` có bảo đảm HTTP 200 từ Internet không? Cần xác minh gì nữa?
10. TLS Secret của Gateway public nên do ai quản lý và tại sao không cấp quyền đọc nó cho mọi developer?
11. HTTPRoute được tạo nhưng `Gateway.status.addresses` rỗng, ai nên điều tra trước?
12. Khi Gateway Route Accepted nhưng Service EndpointSlice không có endpoint Ready, vấn đề thường thuộc team nào?
13. Vì sao NetworkPolicy default-deny có thể làm route hợp lệ vẫn trả 503/timeout?
14. Ingress annotations có portable giữa mọi controller không? Điều gì cần kiểm kê khi migration sang Gateway API?
15. Khi một hostname bị 404 sau cập nhật route, vì sao không nên restart toàn bộ Gateway controller ngay?
16. Khi mọi host cùng lỗi HTTPS, ai là đầu mối xử lý đầu tiên và cần thu thập những dữ liệu nào?
17. Vì sao thay DNS hoặc xóa Ingress cũ quá sớm khiến rollback migration khó khăn?
18. RBAC có thể giới hạn trực tiếp `HTTPRoute.spec.hostnames` theo từng tên không? Cần lớp kiểm soát nào?

**Gợi ý trả lời:** (1) Class chọn controller và cấp cluster, Ingress là luật route có namespace; còn cần controller/LB/DNS/TLS/backend. (2) GatewayClass/Gateway thuộc nền tảng, HTTPRoute thuộc app theo hợp đồng. (3) Listener có blast radius nhiều tenant. (4) Route đề nghị parent, Gateway quyết định route kind/namespace được attach. (5) Không; cần hostname policy/ownership. (6) Team có thể tự cấp quyền attach bằng việc sửa label. (7) Cùng namespace không; cross-namespace cần grant ở bên backend. (8) Ở namespace `catalog`. (9) Không; cần Gateway Programmed/address, DNS, TLS, dataplane, policy, backend readiness. (10) Platform/PKI; tránh lộ private key. (11) Platform/controller/LB. (12) Ứng dụng/Service/Pod, có thể phối hợp CNI. (13) Traffic từ gateway Pod đến backend Pod có thể bị chặn. (14) Không; kiểm kê extension và thay bằng filter/policy hỗ trợ. (15) Nên khoanh vùng host/path/Route trước, tránh gián đoạn tất cả tenant. (16) Platform/an ninh, thu cert expiry/SNI/Gateway/controller/logs. (17) Rollback Route không tự khôi phục DNS/LB/cert. (18) RBAC chuẩn không ràng buộc theo field như vậy; dùng validating admission/GitOps review.

**Ghi nhớ:** **Phân tách trách nhiệm không đơn thuần là chia tài nguyên theo namespace; đó là hợp đồng ủy quyền có thể kiểm chứng.** Với Ingress, nền tảng sở hữu class/controller/LB và app sở hữu Ingress theo guardrails. Với Gateway API, nền tảng quản lý **GatewayClass/Gateway/listener/TLS**, ứng dụng quản lý **HTTPRoute/Service/Pod**, còn `allowedRoutes`, hostname policy, `ReferenceGrant`, RBAC, admission và GitOps quy định ranh giới giữa hai phía. Khi có sự cố, hãy đi theo chuỗi **DNS/TLS → Gateway/Ingress listener và Route status → Service/EndpointSlice → Pod/NetworkPolicy → ứng dụng**, rồi chuyển đúng đầu mối sửa đúng tầng.
