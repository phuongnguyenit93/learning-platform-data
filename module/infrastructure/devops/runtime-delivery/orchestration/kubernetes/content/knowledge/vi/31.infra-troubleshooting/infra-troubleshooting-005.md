# Ingress hoặc Gateway không có địa chỉ hay không định tuyến tới backend

Trong Kubernetes, việc tạo thành công một đối tượng `Ingress` hoặc `Gateway` **không bảo đảm** bên ngoài đã có địa chỉ truy cập, cũng không bảo đảm request sẽ đi đến đúng Pod. Tài nguyên API mô tả *trạng thái mong muốn*; một controller phù hợp phải nhận cấu hình, cấp phát hoặc kết nối hạ tầng truy cập, lập trình data plane và duy trì cấu hình định tuyến. Sau đó, đường đi từ client qua DNS, bộ cân bằng tải, listener, rule, Service và EndpointSlice đến Pod đều phải hợp lệ.

Đây là bài thuộc chương **Chẩn đoán hạ tầng** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là vận dụng nguyên tắc điều phối trạng thái mong muốn để tìm nguyên nhân tại đúng lớp, kiểm tra networking, RBAC, tính sẵn sàng của backend và thực hiện thay đổi vận hành an toàn. Nội dung tập trung vào hai tình huống: **không có địa chỉ truy cập** và **có địa chỉ nhưng không chuyển request đúng backend**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vai trò của `Ingress`, `IngressClass`, ingress controller, `GatewayClass`, `Gateway`, `HTTPRoute` và Service.
- Chẩn đoán vì sao cột `ADDRESS` hoặc `EXTERNAL-IP` trống hay ở trạng thái `<pending>`, nhưng cũng biết khi nào một giá trị trống **không đồng nghĩa** hệ thống không thể truy cập.
- Lần theo một HTTP/HTTPS request từ DNS và listener tới backend Pod để xác định lớp gây lỗi.
- Đọc `status.conditions`, `Events`, log controller, cấu hình Service, EndpointSlice và Pod readiness thay vì phỏng đoán từ mã HTTP.
- Xử lý các lỗi cấu hình thường gặp: sai class, hostname, path, port, listener, `parentRefs`, `allowedRoutes`, `ReferenceGrant` và TLS.
- Kiểm chứng thay đổi sau rollout, giảm rủi ro khi sửa cấu hình vào hệ thống đang phục vụ lưu lượng.

## 2. Mô hình đường đi request: xác định “đứt” ở đâu

```mermaid
flowchart LR
    U["Client"] --> DNS["DNS: hostname -> IP"]
    DNS --> EXT["Load balancer / IP / NodePort"]
    EXT --> DP["Ingress / Gateway data plane"]
    DP --> RULE["Host + listener + path / route"]
    RULE --> SVC["Service: port -> targetPort"]
    SVC --> EPS["EndpointSlice: endpoint ready"]
    EPS --> POD["Pod: IP + port, ứng dụng"]

    IC["Ingress controller"] -. "đọc Ingress, lập trình route" .-> DP
    GC["Gateway controller"] -. "đọc Gateway/HTTPRoute, lập trình route" .-> DP
```

Chuỗi trên là một mô hình chẩn đoán, không phải mọi implementation đều có đúng từng thành phần vật lý. Ví dụ, ingress controller có thể chạy dưới dạng Pod và được phơi bày bằng Service `LoadBalancer`, `NodePort` hoặc một proxy nằm ngoài cluster; một Gateway implementation có thể quản lý proxy riêng hoặc tích hợp hạ tầng cloud. Cần kiểm tra kiến trúc triển khai cụ thể.

Phân biệt hai mặt:

- **Control plane:** API Server lưu đối tượng; controller quan sát, kiểm tra tính hợp lệ, thiết lập cấu hình, cấp phát tài nguyên hoặc cập nhật status. Việc `kubectl apply` báo “created” chỉ cho biết API Server đã chấp nhận đối tượng.
- **Data plane:** proxy/load balancer thực sự nhận kết nối, khớp hostname/path và chuyển request. Một route được chấp nhận về mặt cấu hình vẫn có thể lỗi khi Service không có endpoint hoặc ứng dụng trả lỗi.

Không nên trộn lẫn các địa chỉ:

| Địa chỉ/trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `Ingress.status.loadBalancer.ingress[]` | IP/hostname được controller báo là điểm vào Ingress. | Có thể trống nếu controller không cập nhật status, dù đang truy cập qua địa chỉ/NodePort khác. |
| `Gateway.status.addresses[]` | Địa chỉ được Gateway controller báo là gắn với Gateway. | Phụ thuộc implementation và kiểu cấp phát; không nhất thiết cùng giá trị với một Service `LoadBalancer`. |
| `Service.spec.clusterIP` | IP nội bộ cho Service, chủ yếu dùng trong cluster. | Không phải mặc định là public IP. |
| `Service.status.loadBalancer.ingress[]` / `EXTERNAL-IP` | Địa chỉ load balancer được nền tảng/controller cấp cho Service kiểu `LoadBalancer`. | `<pending>` thường chỉ hạ tầng cấp phát IP chưa hoàn tất hoặc chưa có controller hỗ trợ. |
| `Pod.status.podIP` | Địa chỉ mạng của Pod. | Thường không phải địa chỉ công khai cho người dùng bên ngoài. |
| Bản ghi DNS `A`/`AAAA`/`CNAME` | Tên miền mà client phân giải thành đích. | Phải trỏ về điểm vào thực tế; DNS không tự sinh IP cho Ingress/Gateway. |

## 3. Ingress và Gateway API: tài nguyên nào chịu trách nhiệm?

### 3.1. Ingress

Ingress API chuẩn hóa định tuyến HTTP/HTTPS dựa trên host và path. Ba phần cần kết nối:

1. `IngressClass` mô tả class do một ingress controller đảm nhiệm, thông qua `spec.controller`.
2. `Ingress.spec.ingressClassName` chọn class cho một Ingress; một cluster có thể đặt default class nhưng **không nên giả định** luôn có.
3. Ingress controller đọc đối tượng phù hợp, lập trình proxy và tùy implementation sẽ cập nhật `status.loadBalancer.ingress`.

Một `Ingress` không tự triển khai proxy hoặc public IP. Một cluster cài Kubernetes “thuần” có thể không có ingress controller. Một class không khớp controller đang chạy khiến cấu hình không được xử lý.

### 3.2. Gateway API

Gateway API chia trách nhiệm rõ hơn:

| Tài nguyên | Vai trò chính | Kiểm tra quan trọng |
| --- | --- | --- |
| `GatewayClass` | Chọn implementation bằng `spec.controllerName`. | `Accepted` condition, controller name, quyền và khả năng triển khai controller. |
| `Gateway` | Yêu cầu điểm vào, địa chỉ và các `listeners` (port, protocol, hostname, TLS). | `status.addresses`, `Accepted`/`Programmed`, conditions theo listener. |
| `HTTPRoute` | Khai báo các quy tắc HTTP khớp host/path và định tuyến đến `backendRefs`. | `parentRefs`, `hostnames`, `matches`, `backendRefs` và `status.parents[].conditions`. |
| `ReferenceGrant` | Cho phép một số tham chiếu tài nguyên **giữa namespace** nếu API yêu cầu. | Có tài nguyên grant ở namespace chứa tài nguyên đích, cho phép nguồn/tham chiếu cần thiết. |

Gateway controller sẽ quyết định cách cấp địa chỉ và vận hành data plane. Không phải implementation nào cũng hỗ trợ mọi filter, kiểu listener, tầng mạng hoặc phương án cấp địa chỉ. Cần kiểm tra version Gateway API, khả năng hỗ trợ và tài liệu controller đang sử dụng.

Các condition được dùng phổ biến:

- `GatewayClass Accepted`: class có được controller công nhận/hỗ trợ hay không.
- `Gateway Accepted`: cấu hình Gateway có được chấp nhận hay không.
- `Gateway Programmed`: controller báo đã lập trình cấu hình Gateway vào hạ tầng/data plane.
- `Listener Accepted` / `ResolvedRefs` / `Programmed`: listener có hợp lệ, tham chiếu giải quyết được và được cấu hình hay không (condition cụ thể có thể khác theo implementation/version).
- `HTTPRoute Accepted`: route có được gắn vào parent/listener phù hợp hay không.
- `HTTPRoute ResolvedRefs`: `backendRefs` hoặc các tham chiếu liên quan có hợp lệ và được phép hay không.

Đọc thêm `reason`, `message`, `observedGeneration`. Nếu `observedGeneration` cũ hơn `metadata.generation`, controller có thể chưa xử lý phiên bản cấu hình mới. Condition `True` **không thay thế** thử request end-to-end.

## 4. Phân loại sự cố trước khi sửa

| Triệu chứng | Vị trí ưu tiên điều tra | Bằng chứng cần lấy |
| --- | --- | --- |
| `kubectl get ingress` có `ADDRESS` trống | IngressClass, ingress controller, cơ chế expose proxy, cập nhật status. | `IngressClass`, `spec.ingressClassName`, controller Deployment/Pod, Service type, Events/log. |
| `kubectl get gateway` không có `ADDRESS` | GatewayClass/controller, `Gateway.status.conditions`, chính sách cấp IP và Service/LB tương ứng. | `Accepted`/`Programmed`/message; listener status; Service và hạ tầng cấp địa chỉ. |
| Service `LoadBalancer` có `EXTERNAL-IP: <pending>` | Cloud provider integration hoặc controller cấp IP (tùy môi trường); quota, IP pool, annotation. | `kubectl describe svc`, Events, cấu hình hệ thống LB; không mặc định trách Ingress/HTTPRoute. |
| Có IP nhưng DNS không đến đúng IP | DNS, TTL, record A/AAAA/CNAME, proxy/CDN, địa chỉ vừa đổi. | `nslookup`/`dig`, kiểm thử ép phân giải với `curl --resolve`. |
| Kết nối timeout/connection refused | Firewall, route, port, listener, Service expose data plane, pod/node/network. | Test TCP/HTTP từ client, listener, LB health, Service `ports`, log proxy. |
| HTTP 404 | Host/path không khớp **hoặc chính backend trả 404**. | Kiểm tra Host/SNI, rule, log proxy và log ứng dụng. |
| HTTP 502/503/504 | Proxy không kết nối được upstream, không có endpoint ready, hoặc backend lỗi/timeout. | EndpointSlice, `targetPort`, readiness, log data plane/backend; mã HTTP **không tự xác định** nguồn lỗi. |
| Gateway có `Programmed=True` nhưng HTTPRoute không hoạt động | Parent/namespace/listener/hostname, route status, backend refs. | `HTTPRoute.status.parents[].conditions` và listener status. |
| HTTPS lỗi xác thực chứng chỉ | Listener TLS, Secret/certificate, hostname/SNI, DNS tới sai điểm vào. | Chuỗi chứng chỉ, SAN, expiry, secret, listener conditions. |

Nguyên tắc: **vấn đề “thiếu địa chỉ” khác vấn đề “đường định tuyến không đúng”**. Cần giải quyết theo thứ tự đường đi và xác nhận từng bước.

## 5. Thu thập bằng chứng: bộ lệnh đọc hiện trạng

Các tên `demo`, `web`, `web-ing`, `edge` và `web-route` bên dưới là ví dụ; thay bằng tên thật. Bắt đầu bằng các lệnh đọc, không vội sửa manifest hay restart controller.

```bash
# Đối tượng Ingress và class
kubectl get ingress -A -o wide
kubectl get ingressclass
kubectl describe ingress web-ing -n demo
kubectl get ingress web-ing -n demo -o yaml

# Kiểm tra Gateway API đã cài CRD hay chưa
kubectl get crd gateways.gateway.networking.k8s.io
kubectl get crd httproutes.gateway.networking.k8s.io

# Nếu CRD hiện diện, kiểm tra Gateway API
kubectl get gatewayclass
kubectl get gateway -A
kubectl get httproute -A
kubectl describe gateway edge -n demo
kubectl get gateway edge -n demo -o yaml
kubectl describe httproute web-route -n demo
kubectl get httproute web-route -n demo -o yaml

# Đường tới backend
kubectl get service -n demo -o wide
kubectl describe service web -n demo
kubectl get endpointslice -n demo -l kubernetes.io/service-name=web -o yaml
kubectl get pods -n demo -o wide --show-labels
kubectl get events -n demo --sort-by=.metadata.creationTimestamp
```

**Cách đọc kết quả:**

- Lệnh trả `the server doesn't have a resource type "gateway"` hoặc CRD `NotFound`: Gateway API CRD có thể chưa được cài; không có cơ sở kiểm tra Gateway/HTTPRoute cho tới khi xác nhận API khả dụng. **Cài CRD chưa đồng nghĩa đã có Gateway controller.**
- `kubectl get ingress` hiển thị một Ingress nhưng `IngressClass` không tồn tại hoặc controller không tương thích: đối tượng không được xử lý như kỳ vọng.
- `EndpointSlice` không có địa chỉ endpoint ready: theo dõi selector, port, Pod readiness và ứng dụng. Endpoint NotReady đôi khi vẫn tồn tại trong EndpointSlice nhưng có `conditions.ready: false`.
- `Events` là tín hiệu thời điểm xảy ra lỗi; Event cũ có thể bị xóa theo TTL. Không thấy Event không chứng minh không có lỗi.

Khi đã xác định tên controller Pod và namespace thực tế, đọc `kubectl describe pod` và log đúng container:

```bash
kubectl get deployments,pods,services -A
kubectl logs -n CONTROLLER_NS CONTROLLER_POD --all-containers=true --since=30m
kubectl describe pod -n CONTROLLER_NS CONTROLLER_POD
```

Log hữu ích để tìm lỗi thiếu RBAC `Forbidden`, không watch namespace, thiếu quyền cập nhật status, cấu hình class không khớp, lỗi tạo load balancer hoặc không giải quyết được Secret/backend. Tên controller/namespace do bản cài quyết định; không đoán mặc định là `ingress-nginx`, `gateway-system` hay một tên cố định. Với môi trường lớn, hạn chế `--all-containers=true` khi log quá nhiều và chọn đúng container.

## 6. Nhánh A: Ingress không có ADDRESS

### 6.1. Kiểm tra class và controller

```bash
kubectl get ingressclass -o yaml
kubectl get ingress web-ing -n demo -o jsonpath='{.spec.ingressClassName}{"\n"}'
kubectl get ingress web-ing -n demo -o jsonpath='{.status.loadBalancer.ingress}{"\n"}'
```

Đối chiếu `spec.ingressClassName` của Ingress với tên `IngressClass` có thật, sau đó đối chiếu `IngressClass.spec.controller` với controller đang chạy. Nếu Ingress không khai báo class, xác minh cluster có default IngressClass hợp lệ hay controller có cơ chế theo dõi Ingress không class. Hành vi này phụ thuộc cách cài đặt.

Kiểm tra controller có đủ replica và Ready, đang quan sát namespace chứa Ingress không, có quyền đọc Ingress/Service/EndpointSlice/Secret và cập nhật status khi cần không. Nếu controller thiếu hoặc không chạy, sửa đúng tầng cài đặt/triển khai controller trước khi điều chỉnh rule.

### 6.2. Kiểm tra cơ chế cấp địa chỉ

Nếu ingress controller được expose qua một Service:

```bash
kubectl get service -n CONTROLLER_NS -o wide
kubectl describe service CONTROLLER_SERVICE -n CONTROLLER_NS
kubectl get service CONTROLLER_SERVICE -n CONTROLLER_NS -o yaml
```

Quan sát `spec.type`, `spec.ports`, `spec.externalTrafficPolicy`, `status.loadBalancer.ingress` và Events. Một số trường hợp:

1. **Service `LoadBalancer`, `EXTERNAL-IP <pending>`:** cluster chưa cấp được LB. Kiểm tra tích hợp cloud, controller LB ngoài cluster, IP pool, quota hoặc cấu hình controller. Trên môi trường bare metal, tạo Service `LoadBalancer` không tự tạo IP public nếu không có giải pháp cấp LB tương ứng.
2. **Service `NodePort`:** có thể truy cập qua địa chỉ node và NodePort (nếu hạ tầng mạng cho phép) dù Ingress `ADDRESS` trống.
3. **Controller nằm sau LB/proxy quản lý ngoài Kubernetes:** status Ingress có thể không phản ánh đầy đủ địa chỉ truy cập. Kiểm chứng từ cấu hình mạng/LB thực tế trước khi coi cột trống là lỗi.
4. **Có IP nhưng chưa truy cập được:** kiểm tra tuyến mạng, firewall/security group, listener TCP 80/443, LB health check và DNS. Có địa chỉ mới chỉ là một phần.

Kubernetes Service `LoadBalancer` không đồng nghĩa với Ingress. Ingress dùng để điều phối luật HTTP/HTTPS; phương thức công bố data plane ra ngoài có thể do Service, controller hoặc hạ tầng riêng quyết định.

### 6.3. Chẩn đoán controller không cập nhật status

Khi proxy đã nhận request nhưng `Ingress.status.loadBalancer.ingress` vẫn rỗng, khả năng là controller không cấu hình status publishing, thiếu quyền cập nhật `ingresses/status`, sai class hoặc đang gặp lỗi đồng bộ. Tập trung vào Events/log và cấu hình controller; **không tự sửa `status` bằng tay** vì status do controller sở hữu và có thể bị ghi đè.

## 7. Nhánh B: Gateway không có ADDRESS hoặc chưa Programmed

### 7.1. Phân biệt class chưa được chấp nhận với Gateway chưa cấu hình xong

```bash
kubectl get gatewayclass -o yaml
kubectl get gateway edge -n demo -o yaml
kubectl describe gateway edge -n demo
```

Từ `Gateway.spec.gatewayClassName`, tìm `GatewayClass` tương ứng. Kiểm tra `GatewayClass.spec.controllerName` có khớp controller đang vận hành không. Đọc `status.conditions`:

- `Accepted=False` của `GatewayClass`: implementation có thể không nhận class hoặc cấu hình class không hợp lệ.
- `Gateway Accepted=False`: Gateway spec không được chấp nhận; xem `reason/message`.
- `Gateway Accepted=True` nhưng `Programmed=False/Unknown`: class và spec có thể hợp lệ nhưng controller chưa lập trình xong data plane; tìm lỗi cấp địa chỉ, Service/LB, listener hoặc quyền.
- `Programmed=True`: controller báo đã cấu hình Gateway; tiếp tục kiểm tra listener/route/backend và thử request thực tế.

Không suy luận rằng `status.addresses` phải luôn có public IP. `Gateway.spec.addresses` có thể yêu cầu kiểu địa chỉ nhất định nhưng việc cấp phát/áp dụng phụ thuộc implementation và hạ tầng. Đối chiếu với `Gateway.status.addresses`, Service/LB liên quan và phương thức client thực sự kết nối.

### 7.2. Kiểm tra từng listener

Ví dụ listener HTTP yêu cầu `port: 80`, `protocol: HTTP` và có thể giới hạn `hostname`. Với HTTPS, listener thường cần cấu hình TLS và tham chiếu Secret chứa chứng chỉ. Khi listener không được chấp nhận hoặc chưa Programmed, HTTPRoute hợp lệ vẫn không thể nhận lưu lượng qua listener đó.

Đọc từ `Gateway.status.listeners[]`:

- `name` có khớp `sectionName` trong `HTTPRoute.parentRefs`, nếu route khai báo section này?
- `conditions` báo `Accepted`, `ResolvedRefs`, `Programmed` như thế nào?
- `attachedRoutes` có phản ánh số route đang gắn vào listener hay không?
- `hostname`, `port`, `protocol` và `allowedRoutes` có cho phép route mong muốn?

`attachedRoutes` khác 0 không bảo đảm backend khỏe. Ngược lại, HTTPRoute không được attach có thể do namespace, hostname hoặc `sectionName` chưa khớp, không nhất thiết do Service.

## 8. Nhánh C: Có địa chỉ, request không đến backend

Hãy kiểm tra theo thứ tự từ ngoài vào trong, đồng thời lấy log của proxy để xác định mã HTTP do lớp nào phát sinh.

### 8.1. DNS, IP, listener và Host/SNI

```bash
# Chạy từ máy có đường mạng tới điểm vào
nslookup app.example.test

# Test HTTP với hostname thật, nhưng ép tới một IP đã biết
curl -v --resolve app.example.test:80:203.0.113.10 http://app.example.test/

# Test HTTPS: --resolve giữ hostname cho Host và TLS SNI
curl -v --resolve app.example.test:443:203.0.113.10 https://app.example.test/
```

`app.example.test` và `203.0.113.10` là giá trị minh họa (IP thuộc dải dành cho tài liệu), phải thay bằng hostname/IP của hệ thống. Nếu hostname bình thường lỗi nhưng ép đúng IP lại thành công, ưu tiên kiểm tra DNS/CDN/proxy trung gian. Nếu cả hai lỗi, kiểm tra kết nối đến LB/proxy, listener và backend.

**Không chỉ thử `curl http://IP/` để kết luận rule sai:** Ingress/HTTPRoute thường khớp theo `Host`; HTTPS còn dùng SNI để chọn chứng chỉ và có thể chọn listener. Kết nối bằng IP trần có thể tạo 404 hoặc lỗi TLS dù request đúng hostname hoạt động.

Nếu certificate verification thất bại, không dùng `-k` làm giải pháp vận hành. `curl -k` chỉ nên là bước cô lập tạm thời xem kết nối có tới đúng proxy không; sau đó phải sửa chứng chỉ, hostname, chuỗi trust hoặc listener theo nguyên nhân.

### 8.2. Kiểm tra Ingress host, path và backend

```bash
kubectl describe ingress web-ing -n demo
kubectl get ingress web-ing -n demo -o yaml
kubectl get service web -n demo -o yaml
```

So khớp tuần tự:

1. Host client gửi có khớp `spec.rules[].host` không? Nếu có nhiều Ingress chung controller, có xung đột host/path khiến một rule không được chọn?
2. Path có khớp `spec.rules[].http.paths[]` không? `pathType: Prefix` có ngữ nghĩa khớp theo đoạn đường dẫn; `Exact` yêu cầu chính xác; `ImplementationSpecific` tùy controller.
3. `backend.service.name` có đúng Service trong **cùng namespace** với Ingress không?
4. `backend.service.port.name/number` có khớp một `Service.spec.ports[]` không? `port` ở Ingress là **cổng Service**, chưa chắc là cổng container.
5. Có annotation hoặc cấu hình mở rộng của controller (rewrite, redirect, auth, upstream protocol) làm thay đổi request không? Những cơ chế này **không đồng nhất** giữa các ingress controller.

Nếu mọi quy tắc khớp mà trả 404, xác định 404 được proxy phát sinh hay do backend route trong ứng dụng không tồn tại. Log có request ID hoặc header nhận diện proxy có thể giúp truy dấu.

### 8.3. Kiểm tra Gateway listener, HTTPRoute và quyền tham chiếu

```bash
kubectl get gateway edge -n demo -o yaml
kubectl get httproute web-route -n demo -o yaml
kubectl describe httproute web-route -n demo
```

Đối chiếu:

- `HTTPRoute.spec.parentRefs` phải trỏ đúng `Gateway`; nếu parent ở namespace khác, khai báo `namespace` phù hợp.
- Nếu `parentRefs[].sectionName` được đặt, nó phải khớp tên listener cần attach.
- Listener phải cho phép loại route (`HTTPRoute`) và namespace chứa route bằng `allowedRoutes.kinds` / `allowedRoutes.namespaces`. Mặc định hành vi namespace thường giới hạn trong cùng namespace, nên không dựa vào giả định “mọi namespace đều được”.
- `HTTPRoute.spec.hostnames` phải giao nhau với hostname listener (nếu có) và khớp host request. Route có thể bị từ chối attach vì không giao nhau.
- `rules[].matches` gồm path/header/query nếu có; một request không thỏa match sẽ không đi theo backend của rule đó.
- `rules[].backendRefs[].name`, `port` và namespace (nếu có) phải trỏ đến Service hợp lệ. `backendRefs.port` là cổng Service; không phải `containerPort` trừ khi tình cờ bằng nhau.
- Nếu route tham chiếu Service **khác namespace**, cần `ReferenceGrant` do namespace chứa Service cấp cho tham chiếu đó. Không mở rộng grant cho mọi namespace nếu không có nhu cầu.

Kiểm tra `HTTPRoute.status.parents[].conditions` cho **đúng parentRef**. `Accepted=False` thường liên quan việc route không gắn được; `ResolvedRefs=False` thường liên quan tham chiếu backend hoặc grant không hợp lệ. `reason/message` mới là chi tiết cần xử lý. Nếu một HTTPRoute có nhiều parent, không lấy condition của parent khác làm bằng chứng thành công.

### 8.4. Kiểm tra Service, EndpointSlice và Pod readiness

```bash
kubectl get service web -n demo -o yaml
kubectl get pods -n demo --show-labels -o wide
kubectl get endpointslice -n demo -l kubernetes.io/service-name=web -o yaml
kubectl describe pod POD_NAME -n demo
kubectl logs POD_NAME -n demo --tail=100
```

Đặt ba cấu hình cạnh nhau:

| Thành phần | Trường | Cần khớp với |
| --- | --- | --- |
| Ingress/HTTPRoute | `backend service port` / `backendRefs.port` | `Service.spec.ports[].port` hoặc tên cổng Service tương ứng đối với Ingress. |
| Service | `spec.selector` | `Pod.metadata.labels`. |
| Service | `spec.ports[].targetPort` | Cổng thực tế ứng dụng lắng nghe trong Pod; nếu là tên cổng, Pod cần khai báo tên đó đúng. |
| EndpointSlice | `ports[]` và `endpoints[].conditions.ready` | Cổng backend và Pod endpoint có thể nhận traffic. |
| Pod | `status.conditions Ready`, logs | Ứng dụng đã khởi động, listener hoạt động, readiness check đúng. |

Một Service có `ClusterIP` và tên hợp lệ vẫn có thể **không có endpoint ready** vì Deployment chưa tạo Pod, selector lệch label hoặc readiness probe thất bại. Một số implementation cân bằng tải có cách xử lý đặc biệt với terminating/serving endpoint; để chẩn đoán lưu lượng thông thường, bắt đầu từ `conditions.ready`.

Có thể kiểm tra backend độc lập khỏi định tuyến Ingress/Gateway:

```bash
# Chạy cục bộ từ máy điều hành, nếu API Server/kubelet cho phép
kubectl port-forward -n demo service/web 18080:80

# Trong terminal khác
curl -v http://127.0.0.1:18080/
```

Thử qua `port-forward` thành công chứng minh **một đường kết nối tới backend được chọn** hoạt động; nó không chứng minh DNS, LB, listener, route hay đường mạng thực tế tới Pod đều đúng. Nếu ứng dụng dùng HTTP Host khác, thêm header phù hợp khi thử.

Nếu Service chọn đúng Pod và có endpoint ready nhưng proxy vẫn không kết nối được, kiểm tra NetworkPolicy, chính sách mạng cụ thể, port, TLS giữa proxy và backend, quyền/proxy configuration và log data plane. Không kết luận NetworkPolicy chặn lưu lượng khi chưa có bằng chứng về kết nối/tuyến mạng.

### 8.5. Phân biệt lỗi TLS và lỗi route HTTP

Thất bại TLS xảy ra **trước** khi một HTTP request bình thường được xử lý, ví dụ chứng chỉ sai tên miền, hết hạn, chain không tin cậy, listener chưa cấu hình TLS, hoặc client vào sai SNI. Cần kiểm tra:

- Listener `protocol: HTTPS`, `tls.mode: Terminate` và `certificateRefs` phù hợp (nếu triển khai TLS termination tại Gateway).
- `Ingress.spec.tls[].hosts` và `secretName` phù hợp với host (đối với TLS termination của ingress controller).
- Secret TLS nằm đúng namespace/tham chiếu hợp lệ và chứa chứng chỉ cho hostname; controller có quyền đọc Secret.
- Điểm vào hỗ trợ 443/TCP, cấu hình chuyển tiếp và nơi thực sự kết thúc TLS khớp kiến trúc.

Nếu HTTPS bắt tay thành công nhưng trả HTTP 404/503, quay lại kiểm tra listener/route/backend. Lỗi chứng chỉ và lỗi định tuyến có thể đồng thời tồn tại.

## 9. Ví dụ manifest đúng cấu trúc và cách kiểm tra

Giả sử ứng dụng `web` có Pod mang label `app: web`, lắng nghe HTTP tại cổng `8080`, đồng thời đã được triển khai và Ready trong namespace `demo`. Những manifest sau **chỉ minh họa định tuyến**, không tự tạo ứng dụng, controller, DNS hay load balancer. Cần thay class và hostname đúng với môi trường trước khi áp dụng.

### 9.1. Service backend dùng chung

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Service nhận request ở cổng 80 và chuyển đến cổng 8080 của Pod Ready. Nếu Pod chưa triển khai hoặc không có label `app: web`, Service không có endpoint backend hữu dụng; sửa Ingress/HTTPRoute sẽ không khắc phục được việc này.

### 9.2. Phương án Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web-ing
  namespace: demo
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
                name: web
                port:
                  number: 80
```

**Thay `example-ingress-class`** bằng một IngressClass thực sự được controller quản lý. Trong ví dụ chưa khai báo TLS; nếu cần HTTPS, bổ sung TLS Secret và cấu hình phù hợp controller, đồng thời kiểm chứng hostname/certificate. Tạo Ingress trên cluster không có controller có thể thành công ở API Server mà không tạo đường vào thực tế.

### 9.3. Phương án Gateway API

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: edge
  namespace: demo
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: http
      protocol: HTTP
      port: 80
      hostname: app.example.test
      allowedRoutes:
        namespaces:
          from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: demo
spec:
  parentRefs:
    - name: edge
      sectionName: http
  hostnames:
    - app.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 80
```

**Thay `example-gateway-class`** bằng GatewayClass có `Accepted=True` trong cluster. Bộ manifest cần các CRD Gateway API tương thích, controller hỗ trợ `HTTPRoute` và cơ chế cấp địa chỉ. `allowedRoutes.namespaces.from: Same` cố ý chỉ nhận route cùng namespace; `HTTPRoute` ở namespace khác sẽ không tự động attach. Trong cấu hình này backend Service `web` cũng ở namespace `demo` nên chưa cần `ReferenceGrant`.

Đối với hai phương án trên, thao tác kiểm tra sau khi một phiên bản cấu hình được triển khai:

```bash
kubectl get service web -n demo -o wide
kubectl get endpointslice -n demo -l kubernetes.io/service-name=web
kubectl get ingress web-ing -n demo -o yaml

# Chỉ dành cho phương án Gateway API
kubectl get gateway edge -n demo -o yaml
kubectl get httproute web-route -n demo -o yaml
```

Không cần dùng đồng thời hai phương án trên trong một môi trường thử nghiệm; chọn một đường vào cho từng bài thử để tránh nhầm địa chỉ và nguồn phản hồi. Việc áp dụng YAML phải diễn ra ở cluster thử nghiệm hoặc theo quy trình thay đổi của hệ thống.

## 10. Năm ca điều tra điển hình

### Ca 1: Ingress tồn tại nhưng `ADDRESS` trống

**Quan sát:** `kubectl apply` thành công, `kubectl get ingress` không có ADDRESS; Service backend lại có endpoints ready.

**Giả thuyết cần kiểm chứng:** IngressClass sai/không tồn tại, không có ingress controller, controller chưa Ready, controller không có quyền cập nhật status, hoặc data plane phơi bày qua NodePort/LB ngoài Kubernetes và không publish địa chỉ Ingress.

**Thao tác:** Kiểm tra `ingressClassName` → `IngressClass.spec.controller` → controller Pod/log → Service/controller LB → địa chỉ proxy thật. Nếu chỉ status trống nhưng proxy đang phục vụ đúng host, khắc phục cơ chế publish status theo yêu cầu vận hành thay vì khẳng định backend hỏng.

### Ca 2: Gateway `Accepted=True` nhưng không có địa chỉ hoạt động

**Quan sát:** GatewayClass `Accepted=True`, Gateway tồn tại, Gateway `Programmed=False` và không có `status.addresses`.

**Giả thuyết:** Controller nhận Gateway nhưng chưa cấp xong data plane/LB, sai địa chỉ yêu cầu, thiếu tài nguyên hoặc lỗi quyền cloud/controller.

**Thao tác:** Đọc condition `reason/message`, listener status, log Gateway controller, Service/LB có liên quan. Xác nhận quyền thực tế của controller; khi sửa cần cấp quyền tối thiểu và đúng đối tượng, tránh mở rộng toàn cluster không cần thiết.

**Kiểm chứng:** Condition phản ánh phiên bản cấu hình mới, data plane sẵn sàng, có điểm vào phù hợp với kiến trúc và request được phục vụ.

### Ca 3: Gateway có địa chỉ nhưng HTTPRoute bị từ chối

**Quan sát:** Client tới đúng IP, listener hoạt động, nhưng route không được áp dụng; `HTTPRoute Accepted=False` đối với parent mong muốn.

**Giả thuyết:** `parentRefs` trỏ sai namespace/Gateway, `sectionName` không trùng listener, listener chỉ cho phép route cùng namespace, `hostnames` không giao nhau hoặc kind route không được phép.

**Thao tác:** Đối chiếu parentRefs, Gateway listeners/allowedRoutes và HTTPRoute hostnames, đọc condition reason/message. Khi muốn route từ namespace khác attach, cấu hình `allowedRoutes.namespaces` có kiểm soát theo nhu cầu tổ chức; **không nhầm `ReferenceGrant` với `allowedRoutes`**: allowedRoutes kiểm soát route được gắn vào listener, ReferenceGrant kiểm soát một số tham chiếu tài nguyên xuyên namespace.

### Ca 4: Route đã được chấp nhận nhưng proxy trả 503

**Quan sát:** `Accepted=True`, host/path khớp; EndpointSlice cho Service không có endpoint ready.

**Giả thuyết:** Service selector sai, Pod chưa Ready, Deployment đang lỗi hoặc tên/cổng Service không khớp backendRef.

**Thao tác:** So `backendRefs.port` với `Service.spec.ports[].port`, `Service.spec.selector` với Pod labels, readiness và log. Với Ingress, thực hiện cùng kiểm tra ở `backend.service`. Điều tra ứng dụng hoặc rollout nếu Pods NotReady; không chỉnh DNS để chữa lỗi này.

### Ca 5: HTTP chạy nhưng HTTPS cảnh báo chứng chỉ hoặc trả sai site

**Quan sát:** `curl http://app.example.test` có phản hồi, HTTPS lỗi tên chứng chỉ hoặc request theo IP trả 404.

**Giả thuyết:** DNS/SNI/Host không đi tới cùng listener, cert không có hostname cần thiết, ingress TLS Secret sai hoặc có nhiều host chung điểm vào.

**Thao tác:** Thử lại bằng hostname thật, dùng `curl --resolve` để cô lập DNS, kiểm tra chứng chỉ cùng SNI và cấu hình TLS listener/Ingress. Xác định nơi TLS kết thúc trước khi đổi Secret hoặc rewrite rule.

## 11. Quy trình sửa và kiểm chứng an toàn

1. **Ghi nhận trạng thái trước khi đổi:** tên/namespace/controller, IP và DNS đang sử dụng, `generation`, conditions, số backend Ready, request mẫu và timestamp. Đối chiếu với thay đổi cấu hình gần đây.
2. **Chọn đúng lớp để sửa:** class/controller và cấp LB nếu thiếu địa chỉ; listener/host/path/parentRefs/ReferenceGrant nếu route không attach; selector/port/readiness nếu backend không có endpoint; DNS/firewall nếu network không tới được data plane.
3. **Áp dụng thay đổi tối thiểu:** thay đúng trường gây lỗi, dùng quy trình GitOps/manifest của hệ thống; tránh sửa đồng thời quá nhiều lớp khiến khó xác định nguyên nhân.
4. **Theo dõi reconciliation:** controller events/log, conditions và `observedGeneration`; với Ingress theo dõi controller hoạt động và status được publish khi triển khai có hỗ trợ.
5. **Kiểm tra cả từ ngoài và phía trong:** DNS, TCP/TLS, HTTP với đúng Host/SNI/path; EndpointSlice ready, log proxy/backend và một request nghiệp vụ đại diện.
6. **Theo dõi ổn định sau sửa:** tỷ lệ 4xx/5xx do proxy và ứng dụng, latency, LB health, route attachment, backend Ready, Pod restart và lịch sử config. Có phương án quay lại manifest trước nếu gây suy giảm dịch vụ.

Không nên “chữa cháy” bằng cách đổi `Service.type` sang `LoadBalancer` tùy tiện, mở toàn bộ firewall, xóa TLS, nới mọi namespace trong `allowedRoutes` hay tạo `ReferenceGrant` quá rộng chỉ để làm condition xanh. Những cách này có thể mở thêm đường truy cập ngoài ý muốn và làm khó truy vết nguyên nhân.

## 12. Bài thực hành tự đánh giá

**Bối cảnh:** Ứng dụng `catalog-api` chạy ở namespace `catalog`; Service `catalog` có `port: 80` và `targetPort: 8080`. Gateway tên `edge` nằm ở namespace `platform`, listener `http` trên cổng 80, `hostname: catalog.example.test` và `allowedRoutes.namespaces.from: Same`. Nhóm ứng dụng tạo HTTPRoute `catalog-route` ở namespace `catalog` với:

- `parentRefs: name=edge, namespace=platform, sectionName=http`;
- `hostnames: ["catalog.example.test"]`;
- `backendRefs: name=catalog, port=80`.

Lúc này HTTPRoute có `Accepted=False`. Đồng thời một môi trường khác chạy Ingress `catalog-ing` với `ADDRESS` trống, nhưng chưa xác định ingress controller nào xử lý.

**Yêu cầu:**

1. Với Gateway, chỉ ra thành phần nào đang chặn HTTPRoute attach. Nêu một phương án thay đổi cấu hình có giới hạn để cho phép namespace `catalog` dùng listener, và cách xác minh route đã `Accepted=True`.
2. Giải thích vì sao thay `HTTPRoute.backendRefs.port` từ 80 thành 8080 không giải quyết lỗi `Accepted=False`, và vì sao cổng 80 mới là cổng backendRef đúng trong ví dụ này.
3. Nếu condition trở thành `Accepted=True` và `ResolvedRefs=True` nhưng HTTP trả 503, hãy liệt kê bằng chứng cần kiểm tra ở Service, EndpointSlice, Pods và proxy logs.
4. Với Ingress `ADDRESS` trống, đề xuất ba kiểm tra để phân biệt “không có controller/LB” với “controller không publish status” mà vẫn phục vụ được request.
5. Viết một phép thử cô lập DNS bằng `curl --resolve` và giải thích vì sao cần giữ đúng Host/SNI khi kiểm tra HTTPS.

**Đáp án định hướng:**

- Listener đang chỉ nhận route **cùng namespace** với Gateway (`platform`), nên HTTPRoute từ `catalog` không được attach. Cần đổi chính sách namespace của listener theo phạm vi được phép (ví dụ chọn namespace qua label) hoặc đặt route cùng namespace trong điều kiện cho phép và phù hợp ownership. Kiểm tra `HTTPRoute.status.parents[].conditions` cho đúng Gateway và `observedGeneration`.
- `backendRefs.port` trỏ **cổng Service 80**, không phải `targetPort 8080` của container. Sai backend port thường ảnh hưởng giải quyết tham chiếu/định tuyến, không giải quyết được chính sách attach.
- Khi route đã nhận, 503 có thể đến từ proxy/backend; kiểm tra selector, endpoint ready, Pod readiness/log, Service port/targetPort, đường mạng và log data plane trước khi kết luận.
- Ingress cần xác minh IngressClass/controller, Service/LB và cơ chế publish status; một Ingress ADDRESS trống có thể vẫn được truy cập qua IP/NodePort thực tế.
- `curl --resolve catalog.example.test:443:IP_THUC_TE https://catalog.example.test/` ép kết nối tới IP nhưng giữ đúng host và SNI; thay `IP_THUC_TE` bằng địa chỉ có thể truy cập.

## 13. Checklist hiện trường

- [ ] Xác định sự cố thuộc lớp **địa chỉ**, **DNS/kết nối**, **listener/route** hay **backend**.
- [ ] Ingress: xác minh `IngressClass`, ingress controller đang chạy, status và cách expose proxy.
- [ ] Gateway API: xác minh CRD, `GatewayClass Accepted`, `Gateway Accepted/Programmed`, listener conditions.
- [ ] HTTPRoute: xác minh đúng `parentRefs`, `sectionName`, hostname, match, `allowedRoutes` và `ResolvedRefs`.
- [ ] Tham chiếu xuyên namespace: xem `ReferenceGrant` ở namespace đích và quyền được cấp cụ thể.
- [ ] Đường ngoài: xác minh LB/IP, DNS, TCP 80/443, firewall, SNI/Host và chứng chỉ TLS.
- [ ] Đường trong: Service selector, `port/targetPort`, EndpointSlice ready, Pod readiness và listener của ứng dụng.
- [ ] Dựa vào Events, log controller/proxy/backend và condition reason/message để xác nhận nguyên nhân.
- [ ] Sau sửa, kiểm chứng request thực tế qua đúng hostname/path, trạng thái controller, backend Ready và lỗi/độ trễ ổn định.

**Ghi nhớ:** `Ingress` và `Gateway` là ý định định tuyến; controller và hạ tầng mạng biến ý định đó thành đường đi hoạt động. Khi không có ADDRESS, hãy kiểm tra **class → controller → cấp địa chỉ/status**. Khi có địa chỉ nhưng không đến backend, hãy lần theo **DNS → listener → host/path/route → Service → EndpointSlice → Pod** và dùng bằng chứng tại từng lớp để quyết định cách sửa.
