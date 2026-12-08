# Đối chiếu selector, port, targetPort và EndpointSlice

Một Service tên `orders` trả về địa chỉ ClusterIP bình thường, tên `orders.shop.svc.cluster.local` phân giải được, nhưng yêu cầu HTTP lại timeout hoặc `Connection refused`. Deployment báo `3/3 replicas` và các Pod hiển thị `Running`. Người trực ca muốn restart CoreDNS hoặc mở NetworkPolicy ngay, nhưng vẫn chưa kiểm **Service selector có thật chọn những Pod dự kiến không, `targetPort` có tương ứng cổng ứng dụng đang nghe không, và các EndpointSlice có chứa endpoint đủ điều kiện phục vụ hay không**.

Bài học thuộc chương **Kubernetes** của mô-đun **NETWORK_TROUBLESHOOTING**: rèn năng lực xác định triệu chứng, thu thập bằng chứng DNS/IP/routing/TCP/TLS/HTTP và phân tích log/packet để tìm đúng chặng hỏng thay vì thay cấu hình theo phỏng đoán. Chủ đề trung tâm là **đối chiếu bốn mảnh thông tin**: `Service.spec.selector` → nhãn trên Pod → `Service.spec.ports[].port/targetPort` → `EndpointSlice.ports/endpoints`. Một Service là đối tượng điều phối và mạng ảo, **không phải một process đang lắng nghe HTTP**.

> **Quy ước:** Namespace `shop`, Service `orders`, Pod `orders-api-abc`, Pod IP `10.244.1.21`, ClusterIP `10.96.40.15` và cổng `80`/`8080`/`9080` đều **là giá trị giả định trong phòng lab**; mạng cụ thể tùy cluster. Chỉ dùng lệnh đọc tài nguyên trong namespace được ủy quyền. `kubectl get/describe/logs` và `kubectl exec` có thể lộ địa chỉ nội bộ, metadata hoặc secrets từ log; hạn chế phạm vi và không chia sẻ dữ liệu nhạy cảm. Không `kubectl apply`, `patch`, `edit`, `delete`, restart Deployment hoặc tắt NetworkPolicy chỉ để «thử» khi chưa có phê duyệt.

## 1. Kết quả học tập và bản đồ đường đi

Sau bài này, người học có thể:

1. Đọc đúng Service `selector` và xác định **những Pod thực sự được chọn trong cùng namespace**, phân biệt labels của Pod với labels của Deployment/Service.
2. Đọc `port`, `targetPort`, `name`, `protocol` và `nodePort` (nếu có), phân biệt port mà client gọi với port listener ở backend.
3. Giải thích **numeric targetPort** so với **named targetPort** và cách port name trên container được dùng để resolve thành số cổng thực.
4. Đọc `EndpointSlice`: label `kubernetes.io/service-name`, `addressType`, `ports[]`, `endpoints[].addresses`, `targetRef` và các điều kiện `ready`, `serving`, `terminating`.
5. Giải thích tại sao `Pod Running`, `Pod Ready`, `EndpointSlice ready` và **HTTP application ready** là các tín hiệu liên quan nhưng không đồng nhất.
6. Phân biệt vấn đề **control plane** (selector/controller/endpoint state) với vấn đề **data plane** (Service VIP, proxy/eBPF, CNI, NetworkPolicy, route, host firewall).
7. Khoanh vùng riêng các đường **Pod → Service ClusterIP**, **Pod → Pod IP**, **Ingress → Service**, **NodePort/LoadBalancer → backend** và DNS.
8. Tạo checklist sự cố có bằng chứng và biết khi nào **chưa đủ dữ liệu** để kết luận root cause.

~~~mermaid
flowchart LR
    C["Client Pod\norders.shop.svc.cluster.local:80"] --> D["Cluster DNS\nService name → ClusterIP"]
    D --> V["Service orders\nClusterIP 10.96.40.15:80"]
    V --> P["Service proxy/dataplane\nchọn endpoint"]
    P --> S["EndpointSlice(s)\nport 8080 hoặc 9080\nready/serving/terminating"]
    S --> A["Pod IP 10.244.1.21\nApp listen :8080"]
    S --> B["Pod IP 10.244.2.33\nApp listen :9080"]
~~~

Sơ đồ mô tả **luồng khái niệm**, không có nghĩa một TCP packet thật «đi qua API object EndpointSlice». DNS trả địa chỉ; các thành phần proxy/data plane đọc thông tin Service và EndpointSlice để lập quy tắc chuyển tiếp gói đến Pod backend. Tùy cluster có kube-proxy, giải pháp eBPF hoặc cơ chế khác; luôn xác minh implementation đang triển khai.

### Ba câu hỏi mở đầu

- **Client đang gọi tên/IP/port nào?** `orders:80`, `orders.shop.svc.cluster.local:80`, Pod IP `:8080`, hay host/Ingress port?
- **Service thực sự chọn backend nào?** Xem selector, Pod labels, EndpointSlices và conditions **trong cùng namespace**.
- **Packet sau khi được chọn sẽ tới đâu?** Đọc EndpointSlice address + resolved port; kiểm Pod listener, readiness, NetworkPolicy và đường trả về.

## 2. Phân biệt Service, Pod, EndpointSlice và ứng dụng

| Đối tượng | Ví dụ | Nhiệm vụ | Điều **không** chứng minh |
| --- | --- | --- | --- |
| **Service** | `shop/orders` | Cung cấp endpoint ổn định: DNS/ClusterIP, service ports và cách chọn backend | Process Pod đã listen hoặc request HTTP thành công |
| **Pod** | `orders-api-abc` | Workload có Pod IP, labels, containers, readiness và network namespace | Pod `Running` bảo mọi port đã mở |
| **Selector** | `app=orders,component=api` | Chọn Pod theo **tập labels trong namespace** | Các Pod được chọn đều Ready hoặc đúng phiên bản ứng dụng |
| **Service port** | `port: 80` | Cổng mà client dùng khi gọi Service IP/DNS | Container chắc nghe port 80 |
| **Target port** | `targetPort: http-api` | Cổng backend mà Service cần chuyển tới, được giải tên nếu named | Tên được resolve hoặc process thật đang listen |
| **EndpointSlice** | Một hay nhiều slices cho `shop/orders` | Danh sách nhóm endpoint addresses, ports, conditions và metadata | Dataplane đã cập nhật xong, route/NetworkPolicy cho phép |
| **Container listener** | `0.0.0.0:8080` trong Pod | Socket ứng dụng chấp nhận TCP trên Pod network | TLS/HTTP handler trả kết quả đúng |

Service với `type: ClusterIP` thông thường có IP ảo **không thuộc một process lắng nghe như socket TCP trên từng node**; proxy/dataplane của Kubernetes ánh xạ đích Service tới Pod endpoints. Đọc `ss -lnt` trên một node rồi không thấy ClusterIP port **không đủ** để nói Service bị lỗi.

### Đường logic đầy đủ

~~~text
URL / request từ Client Pod:
  http://orders.shop.svc.cluster.local:80/api/orders

DNS:
  orders.shop.svc.cluster.local → Service ClusterIP 10.96.40.15

Service shop/orders:
  selector: app=orders, component=api
  ports[http]: service port=80, targetPort="http-api", protocol=TCP

Pod được selector chọn:
  orders-api-abc:  app=orders, component=api, PodIP=10.244.1.21
  orders-api-def:  app=orders, component=api, PodIP=10.244.2.33

Named container ports:
  Pod abc: name=http-api, containerPort=8080/TCP
  Pod def: name=http-api, containerPort=9080/TCP

EndpointSlice(s):
  10.244.1.21:8080, conditions ready=true
  10.244.2.33:9080, conditions ready=true

Data plane:
  Service 10.96.40.15:80 → chọn một endpoint phù hợp → PodIP:backendPort
~~~

**Điểm rất quan trọng:** một Service có `targetPort` dạng **tên** có thể ánh xạ đến **các số port backend khác nhau** ở các Pod (ví dụ giai đoạn rollout), miễn là tên trong Pod được khai báo/resolve đúng. EndpointSlices có thể được phân nhóm theo những port đã resolve và không cần mọi endpoint cùng một số port.

## 3. Đọc Service YAML: selector và các cổng

Đây là cấu hình Service **giả định** để luyện đọc; không dùng `kubectl apply` trong bài.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders
    component: api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http-api
~~~

Phần đọc từng field:

| Field | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `metadata.name` | `orders` | Tên Service trong namespace `shop` |
| `metadata.namespace` | `shop` | Scope của object; khác với namespace của client là vấn đề cần xem DNS/FQDN |
| `spec.type` | `ClusterIP` | Service dành cho IP ảo nội bộ cluster theo cơ chế thông thường |
| `spec.selector` | map `app=orders,component=api` | Chọn những **Pod** có đủ cả hai nhãn |
| `spec.ports[].name` | `http` | Tên **Service port**; quan trọng khi có nhiều ports, tham chiếu từ Ingress/HTTPRoute và EndpointSlice |
| `spec.ports[].protocol` | `TCP` | Protocol của port Service; TCP/UDP/SCTP có semantics riêng |
| `spec.ports[].port` | `80` | Cổng mà client gọi trên ClusterIP |
| `spec.ports[].targetPort` | `http-api` | Tên port backend để resolve trên Pod |

**Nếu không khai báo `targetPort`**, Kubernetes mặc định dùng số cổng bằng `port` của Service, theo cấu hình hỗ trợ. Đừng xem `port: 80` tự động chuyển tới app `8080` khi `targetPort` thiếu.

### Lệnh chỉ đọc để đối chiếu

~~~bash
# Chốt namespace và object, tránh get nhầm namespace default:
kubectl -n shop get service orders -o wide
kubectl -n shop describe service orders
kubectl -n shop get service orders -o yaml

# Chỉ trích field cổng và selector trong đầu ra JSON:
kubectl -n shop get service orders -o jsonpath='{.spec.selector}'
kubectl -n shop get service orders -o jsonpath='{.spec.ports}'
kubectl -n shop get service orders -o jsonpath='{.spec.clusterIP}'
~~~

Trên shell khác nhau, cách escape dấu nháy cho JSONPath có thể khác; lệnh trên minh họa cú pháp thường dùng với POSIX shell/PowerShell. Lệnh đọc YAML có thể chứa `annotations`/IPs nội bộ; chỉ chia sẻ các field cần thiết. `kubectl describe service` có thể tóm tắt endpoints, nhưng **không thay thế việc đọc tất cả EndpointSlices** khi debug nhiều nhóm port/address/conditions.

### Không nhầm Service port và container port

Client gọi:

~~~text
orders.shop.svc.cluster.local:80
                |
                v
Service.spec.ports[].port = 80
                |
                v
Service.spec.ports[].targetPort = "http-api"
                |
                v
Pod container port named http-api = 8080 hoặc 9080
~~~

Nếu request thất bại, phải tìm **điểm nối giữa các bước**. Đổi `Service.port` từ 80 thành 8080 khi app nghe 8080 là **không bắt buộc** và có thể làm hỏng clients/Ingress đang gọi :80. Cách sửa hợp lệ (nếu thật sự là sai cấu hình) phải theo hợp đồng API và plan triển khai, không suy đoán.

## 4. Selector: chọn Pod bằng labels, không phải bằng tên Pod

Service `spec.selector` là map label-value: với `app=orders` và `component=api`, Pod phải có **đồng thời cả hai** nhãn phù hợp. Service selector bình thường **không phải regex**, không dùng tên Deployment/Pod làm điều kiện, không tự chọn container có đúng image tag và không có `matchExpressions` phức tạp như một số selector khác của Kubernetes.

~~~bash
# Liệt kê Pod do đúng Service selector sẽ nhắm tới trong shop:
kubectl -n shop get pods -l app=orders,component=api -o wide --show-labels

# Chỉ xem nhãn/phase/readiness của Pod nghi vấn:
kubectl -n shop get pod orders-api-abc --show-labels -o wide
kubectl -n shop describe pod orders-api-abc

# Đọc toàn bộ Service selector và nhãn Pod để so khớp:
kubectl -n shop get svc orders -o jsonpath='{.spec.selector}'
kubectl -n shop get pod orders-api-abc -o jsonpath='{.metadata.labels}'
~~~

### Một selector sai 1 ký tự có thể khiến không có backend

~~~text
Service selector:
  app=orders
  component=api

Pod labels thực:
  app=order
  component=api
  version=v2

Kết quả:
  Service không chọn Pod này (orders ≠ order)
~~~

**Không sửa Pod labels ngay**: cần so `Deployment.spec.template.metadata.labels`, labels do controller quản lý, selectors của workload, Helm/Kustomize và kế hoạch rollout. Việc đổi labels có thể đồng thời làm Service chọn nhầm Pod hoặc khiến workload controller không còn quản lý đúng tập Pod.

### Một selector quá rộng cũng nguy hiểm

~~~text
Service selector:
  app=orders

Pods:
  orders-api-v2    app=orders component=api   Ready=True
  orders-worker    app=orders component=worker Ready=True
~~~

Service có thể chọn **cả worker** nếu chúng ở cùng namespace, dù worker không listen cổng HTTP. Đây là nguyên nhân thường gặp của **lỗi theo tỷ lệ**: có request thành công khi chọn API pod, có request timeout/refused khi chọn worker pod.

Khi debug, không chỉ hỏi «selector trả Pod nào?» mà còn hỏi **«có chọn Pod thừa không?»**. Đừng chỉ tìm endpoints rỗng; tập endpoint có thể **đầy nhưng sai loại backend**.

### Labels của Deployment khác labels của Pod

- `Deployment.metadata.labels` mô tả **Deployment object**; Service **không trực tiếp chọn Deployment**.
- `Deployment.spec.selector` cho controller xác định Pods thuộc Deployment; không phải `Service.spec.selector` dù chúng có thể dùng nhãn giống nhau.
- `Deployment.spec.template.metadata.labels` là nhãn đưa lên **Pods tạo từ template**; đối chiếu với nhãn thực của từng Pod sau admission/mutation.
- Một Pod có `status.phase=Running` vẫn có thể **`Ready=False`** và không đủ điều kiện làm endpoint bình thường.

### Namespace là ranh giới cần chốt

Service selector chọn **Pods trong chính namespace của Service**. `shop/orders` không chọn Pod `default/orders-api` chỉ vì labels trùng. Client ở namespace khác có thể gọi FQDN `orders.shop.svc.cluster.local`, nhưng **điều đó không thay đổi scope selector**.

## 5. port, targetPort, named port và containerPort: ánh xạ từng bước

Đừng đọc mỗi `kubectl get svc` rồi đoán cổng ứng dụng. Cần tách **ba nơi**:

1. **Service port** — `spec.ports[].port` là cổng Service nhận request.
2. **Target port** — `spec.ports[].targetPort` là cổng backend cần dùng, có thể là số hoặc tên.
3. **Listener thực tế** — TCP/UDP socket trong namespace của Pod/process; không tự được tạo chỉ vì Pod YAML ghi `containerPort`.

### 5.1. targetPort dạng số

~~~yaml
# Mô phỏng: Service dành cho ứng dụng nghe TCP 8080
spec:
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

Trong cấu hình này client gọi **`orders:80`**, service traffic tới một backend đủ điều kiện ở **`PodIP:8080`**. Số `targetPort: 8080` **không bắt buộc** phải có `containerPort: 8080` khai báo trong Pod spec để một socket TCP lắng nghe; với dạng số, dataplane chuyển tiếp theo con số đã cấu hình. Tuy nhiên **app vẫn phải thực sự listen port 8080**, và NetworkPolicy/route phải cho phép.

Ví dụ Pod có:

~~~yaml
spec:
  containers:
    - name: api
      image: example/orders-api:v2
      ports:
        - name: http-api
          containerPort: 8080
          protocol: TCP
~~~

Khai báo `containerPort` là metadata cho Kubernetes/khả năng tham chiếu (chẳng hạn named ports), **không tự mở socket và không publish host port**.

### 5.2. targetPort dạng tên

Service:

~~~yaml
spec:
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http-api
~~~

Hai Pod từ hai phiên bản ứng dụng có thể khai báo:

~~~yaml
# Pod phiên bản A:
containers:
  - name: api
    ports:
      - name: http-api
        containerPort: 8080
        protocol: TCP

# Pod phiên bản B (cùng tên port, số khác):
containers:
  - name: api
    ports:
      - name: http-api
        containerPort: 9080
        protocol: TCP
~~~

Đây là **hai đoạn minh họa thuộc hai Pod khác nhau**, không phải một `containers` array của cùng Pod spec. Kubernetes có thể resolve `targetPort: http-api` thành `8080` cho Pod A và `9080` cho Pod B dựa trên named container port phù hợp. Đây là tính năng hữu ích trong rollout, **nhưng chỉ hoạt động đúng khi tên port tồn tại, protocol phù hợp và ứng dụng thật sự nghe tại số port tương ứng**.

| Lỗi cấu hình | Hiện tượng có thể thấy | Phép kiểm đúng |
| --- | --- | --- |
| `targetPort: 8080` nhưng app listen `9090` | Endpoint IP có thể tồn tại nhưng TCP refused/timeout | Service port + Pod socket + EndpointSlice backend port |
| `targetPort: http-api` nhưng Pod chỉ khai báo `name: http` | Không resolve được tên target port cho Pod đó theo cấu hình mong đợi | Pod container `ports[].name` và EndpointSlice `ports[]` |
| Tên `http-api` đúng, số port Pod đổi A→B | Có thể tồn tại nhiều slices với backend port khác nhau | Đọc **tất cả** EndpointSlices của Service |
| Service port 80 và backend 8080 | **Bình thường**, không nhất thiết lỗi mismatch | Client phải gọi đúng `Service:80`, không tự gọi `Service:8080` |
| Service port name `http`, targetPort name `http-api` | **Hai loại tên khác nhau**, có thể khác nhau | `spec.ports[].name` ≠ `spec.ports[].targetPort` |
| Pod khai báo `containerPort: 8080` nhưng app chưa start | Khai báo có, listener có thể chưa có | Readiness/app log, `ss`/probe được phép |

### 5.3. Đọc cấu hình Pod thực tế

~~~bash
# Container ports/name/number từ YAML của một Pod đang chạy:
kubectl -n shop get pod orders-api-abc -o yaml

# Một cách xem nhanh từ Deployment template, nếu biết chính xác tên:
kubectl -n shop get deployment orders-api -o yaml

# Đối chiếu Service ports đầy đủ:
kubectl -n shop get service orders -o jsonpath='{.spec.ports}'
~~~

Trường `containers[].ports` là **khai báo ở Pod spec**, không phải công cụ kiểm port đang listen. Nếu được cấp quyền và image có `ss`:

~~~bash
# Lệnh đọc-only, chạy trong container API có công cụ ss:
kubectl -n shop exec pod/orders-api-abc -c api -- ss -lnt

# Nếu không có ss: dùng application startup logs/metrics, không tự cài package.
kubectl -n shop logs pod/orders-api-abc -c api --since=10m --timestamps
~~~

Nếu Pod có nhiều containers chung network namespace, một sidecar/proxy cũng có thể listen trên PodIP; `ss` có thể hiển thị listeners từ các containers trong cùng namespace nếu có quyền, không mặc định mỗi listener thuộc container API.

### 5.4. Service có nhiều ports

~~~yaml
spec:
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: http-api
      protocol: TCP
    - name: metrics
      port: 9090
      targetPort: metrics
      protocol: TCP
~~~

Khi Service có nhiều ports, **`name` của từng Service port cần là tên duy nhất** theo quy tắc Kubernetes. `metrics` trong `targetPort` có thể được resolve từ Pod container port name `metrics` nhưng không có nghĩa mọi Pod API đều có metrics port. Khi debug, phải chọn **đúng Service port name** và đọc **EndpointSlice.ports[] tương ứng**, không nhầm `http:80` với `metrics:9090`.

### 5.5. Protocol không thể bị bỏ qua

TCP, UDP và (trong môi trường hỗ trợ) SCTP là những giao thức khác nhau; **`port: 53/TCP` không thay thế `53/UDP`**. Một Service có thể có TCP và UDP trên cùng số port tùy cấu hình tên port. EndpointSlice `ports[].protocol` cần được so với `Service.spec.ports[].protocol`; probe `curl` chỉ kiểm TCP/HTTP, không kiểm UDP DNS hay QUIC/HTTP3. `appProtocol` là thông tin giao thức ứng dụng/hint, **không tự tạo listener hay xác thực TLS**.

## 6. EndpointSlice là gì, vì sao không chỉ xem Endpoints cũ?

**EndpointSlice** trong API group `discovery.k8s.io/v1` mô tả một nhóm backend endpoints cho Service theo địa chỉ, port, protocol và conditions. Một Service có thể có **nhiều EndpointSlices** do số lượng endpoints, địa chỉ IPv4/IPv6, port mapping hoặc controller. EndpointSlice giúp cập nhật/distribute backend state hiệu quả hơn so với phụ thuộc vào một danh sách endpoints khổng lồ.

Đối với Service có selector, **EndpointSlice controller** thường theo dõi Service, Pod labels, addresses, readiness và named ports để tạo/quản lý các slices. Với Service **không có selector**, endpoints có thể do operator/controller khác quản lý; không mặc nhiên có Pod tương ứng.

### 6.1. Lệnh đọc đúng namespace và Service label

~~~bash
# Liệt kê EndpointSlices liên kết theo label Service:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o wide

# Đọc YAML của TẤT CẢ slices liên quan, không chỉ slice đầu:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml

# Nếu muốn xem một slice cụ thể đã xác minh:
kubectl -n shop describe endpointslice orders-abcde

# So cấu hình Service:
kubectl -n shop get svc orders -o yaml
~~~

`orders-abcde` là placeholder tên slice trong ví dụ; phải lấy tên thật từ `kubectl get`. Nhãn `kubernetes.io/service-name=orders` là liên kết phổ biến của EndpointSlices tới Service; một Service có thể có **nhiều slice cùng label**, nên **không dùng `head -1`, chỉ số dòng đầu hoặc một slice riêng** làm bằng chứng toàn bộ backends.

### 6.2. YAML rút gọn một EndpointSlice

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-abcde
  namespace: shop
  labels:
    kubernetes.io/service-name: orders
    endpointslice.kubernetes.io/managed-by: endpointslice-controller.k8s.io
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
    appProtocol: http
endpoints:
  - addresses:
      - 10.244.1.21
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: orders-api-abc
    nodeName: worker-1
~~~

Đây là YAML **giản lược minh họa** theo cấu trúc API phổ biến, không phải dump đầy đủ. Label `endpointslice.kubernetes.io/managed-by` cho biết controller/actor được ghi nhận quản lý slice; giá trị controller cụ thể có thể khác nếu operator/custom controller. Không sửa EndpointSlice do controller quản lý bằng tay: controller có thể ghi đè và hành vi data plane có thể dao động.

### 6.3. Từng field cần đối chiếu thế nào?

| Field | Cách đọc | Chưa đủ để kết luận |
| --- | --- | --- |
| `metadata.namespace` | Slice nằm trong namespace của Service liên quan | Có endpoints từ namespace khác để Service selector chọn |
| `labels["kubernetes.io/service-name"]` | Service association theo nhãn | Một mình label nói mọi endpoint hợp lệ |
| `endpointslice.kubernetes.io/managed-by` | Actor/controller quản lý slice | Slice có chắc do controller chuẩn hoặc luôn cập nhật |
| `addressType: IPv4/IPv6` | Họ địa chỉ của endpoint addresses | Service/client có thể dùng được cả hai stack |
| `ports[].name` | **Tên Service port** được phản ánh trong slice | Là tên `targetPort` bên trong Pod |
| `ports[].port` | **Số cổng backend đã resolve** cho endpoints trong slice | Là cổng mà client phải gọi trên Service VIP |
| `ports[].protocol` | Transport protocol cho backend | TCP và UDP tương đương |
| `ports[].appProtocol` | Protocol hint nếu được khai báo | TLS/HTTP thực tế đã sẵn sàng |
| `endpoints[].addresses[]` | IP/address của backend endpoint | Tự bảo đảm địa chỉ reachable hoặc socket listen |
| `endpoints[].targetRef` | Tham chiếu tới đối tượng như Pod nếu có | Endpoint do custom controller luôn có targetRef |
| `endpoints[].nodeName` / `zone` | Node/zone metadata nếu được gắn | Client thật được chọn endpoint đó theo traffic policy |
| `endpoints[].conditions` | Readiness/serving/termination state của endpoint | Ứng dụng trả 200 cho mọi path |

**Điểm mấu chốt:** `EndpointSlice.ports[].name: http` tương ứng tên **Service port** `http`. `EndpointSlice.ports[].port: 8080` là **backend resolved numeric port**. `Service.spec.ports[].targetPort: http-api` là **tên port để tra ở Pod**. Ba giá trị này có thể khác nhau hoàn toàn mà vẫn đúng.

### 6.4. Nhiều slices với backend ports khác nhau trong rollout

~~~text
Service shop/orders:
  name=http, port=80, targetPort=http-api

EndpointSlice orders-old:
  ports: [{name: http, protocol: TCP, port: 8080}]
  endpoints: [{addresses: [10.244.1.21], ready: true}]

EndpointSlice orders-new:
  ports: [{name: http, protocol: TCP, port: 9080}]
  endpoints: [{addresses: [10.244.2.33], ready: true}]
~~~

Đây có thể là hoạt động bình thường nếu Pod cũ khai báo `http-api:8080` và Pod mới khai báo `http-api:9080`. **Không mặc định hai EndpointSlices là duplicate hoặc một trong hai sai**. Khi lỗi chỉ xảy ra ở một phần request, cần ghép **backend Pod IP:port** với ứng dụng thực và log trên từng phiên bản.

## 7. Readiness, serving và terminating: endpoint nào thực sự được chọn?

Một Pod có `status.phase=Running` chỉ nói container process lifecycle đang chạy theo định nghĩa Pod phase; nó **không tương đương** với `Ready=True`. Readiness probes và Pod conditions quyết định khả năng nhận lưu lượng theo cơ chế controller, cùng các ngoại lệ như `publishNotReadyAddresses`.

### Các trạng thái cần đọc cùng lúc

~~~bash
# READY column, IP, NODE; đừng chỉ xem STATUS Running:
kubectl -n shop get pods -l app=orders,component=api -o wide

# Conditions và probe failures cho Pod cụ thể:
kubectl -n shop describe pod orders-api-abc
kubectl -n shop get pod orders-api-abc -o yaml

# Conditions của các endpoints trong tất cả slices:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml

# Service setting có thể ảnh hưởng cách đánh dấu endpoint readiness:
kubectl -n shop get svc orders -o jsonpath='{.spec.publishNotReadyAddresses}'
~~~

| Điều kiện | Ý nghĩa chủ yếu | Cách dùng đúng |
| --- | --- | --- |
| **Pod `Ready=True`** | Các readiness conditions cần thiết cho Pod đã đạt theo điều kiện được định nghĩa | Chưa chắc endpoint ở data plane đã đồng bộ ngay hoặc đúng URL nghiệp vụ |
| **EndpointSlice `ready=true`** | Endpoint được báo là sẵn sàng theo API semantics thông thường | Dataplane/NetworkPolicy/firewall có thể vẫn chặn |
| **`serving=true`** | Endpoint đang có khả năng phục vụ theo điều kiện được báo, hữu ích khi Pod terminating | Không tự chứng minh mọi request thành công |
| **`terminating=true`** | Endpoint đang trong tiến trình kết thúc | Phải xem policy/draining; không giả định vẫn chọn như Pod bình thường |
| **`ready=false`** | Endpoint không được báo là ready cho routing thông thường | Không kết luận app đã chết; có thể probe sai hoặc đang drain |
| **Condition vắng mặt/`null`** | Giá trị chưa được công bố/không rõ theo semantics field | Không tự chuyển thành `false` nếu logic cụ thể không nói vậy |

Thông thường, `ready` mang ý nghĩa gần với **`serving && !terminating`** để bảo đảm tương thích; endpoint đang terminating được đánh dấu `ready=false` trong trường hợp phổ biến, dù `serving` vẫn có thể true trong lúc drain. Tuy nhiên **`publishNotReadyAddresses=true` là ngoại lệ cần kiểm riêng**, và cách proxy/dataplane dùng serving/terminating phụ thuộc tính năng/phiên bản/traffic policy. Không nói một cách tuyệt đối «ready=false không bao giờ được gửi traffic» trên mọi cấu hình.

### 7.1. Vì sao Pod Running nhưng endpoint không Ready?

- Readiness probe trả lỗi vì app chưa khởi động dependency, port/path sai, TCP refused hoặc HTTP status không đạt yêu cầu.
- Pod đang terminate/drain; EndpointSlice cập nhật conditions trước khi container thoát.
- Pod `Ready=False` do readiness gate hoặc container không ready, dù phase vẫn Running.
- Node/Pod conditions bất thường, networking chưa hoàn thành hoặc CNI/sandbox lỗi.
- EndpointSlice controller chưa cập nhật đồng bộ ngay; **control plane có eventual consistency**.

Nếu tất cả endpoints đều `ready=false`, ưu tiên tìm **readiness probe failure, rollout/lifecycle và EndpointSlice conditions** trước khi sửa DNS. DNS Service có thể vẫn trả ClusterIP bình thường **dù không có backend ready**.

### 7.2. Đừng sửa readiness probe chỉ để «thấy endpoint xanh»

Readiness phản ánh điều kiện nhận traffic của ứng dụng; bỏ probe hoặc chuyển nó thành check quá dễ có thể làm traffic tới Pod chưa sẵn sàng. Khi phát hiện probe cấu hình sai, cần so **port thực, path, scheme HTTP/HTTPS, startup timing, dependency policy**, log và yêu cầu nghiệp vụ; triển khai thay đổi qua review/rollback thay vì ép ready trong lúc điều tra.

## 8. Kiểm quan hệ một-một giữa Service, Pod và EndpointSlice

Chẩn đoán hiệu quả là đi theo **chuỗi chứng cứ**, không đoán nguyên nhân từ một snapshot:

~~~text
Service metadata.namespace == "shop"
  └─ Service.spec.selector = {app=orders, component=api}
       └─ Pod metadata.labels phải thỏa selector
            ├─ Pod IP / phase / Ready conditions
            └─ Pod spec.containers[].ports name=http-api, number=8080
                  └─ App thực listen PodIP:8080 (hoặc 0.0.0.0:8080)

Service.spec.ports[name=http]:
  port=80, targetPort=http-api, protocol=TCP
       └─ EndpointSlice label kubernetes.io/service-name=orders
            ├─ ports[name=http, port=8080, protocol=TCP]
            ├─ endpoints[address=PodIP, targetRef=Pod]
            └─ conditions[ready/serving/terminating]
                  └─ Dataplane nhận backend → route / NetworkPolicy / TCP
~~~

| Đối chiếu | PASS có nghĩa | Nếu FAIL thì kiểm gì? |
| --- | --- | --- |
| Service selector ↔ Pod labels | Pod đó thuộc tập mục tiêu theo nhãn | Nhãn sai/thiếu, nhãn Pod từ template, nhầm namespace |
| Pod IP ↔ EndpointSlice addresses | Slice trỏ tới địa chỉ Pod dự kiến | Pod recreate/rollout, endpoint stale, custom controller, dual stack |
| Pod named port ↔ Service targetPort | Tên/number được resolve hợp lý | Tên sai, container port metadata sai, protocol mismatch |
| Service port name ↔ EndpointSlice port name | Đúng cổng Service đã định danh | Có nhiều ports hoặc nhầm slice/Service port |
| Backend port ↔ app listener | Socket thật có thể nhận request trên PodIP:port | App bind loopback, process crash, proxy sidecar, firewall |
| Pod readiness ↔ slice conditions | Endpoint được báo đủ điều kiện theo thiết kế | Probe, termination, publishNotReadyAddresses |
| EndpointSlice ↔ dataplane | Proxy/router đã có backend hợp lệ | kube-proxy/eBPF/CNI, policy, route, propagation delay |

**Đọc đủ cả chiều đúng và chiều sai:** một Service có thể thiếu một Pod đáng lẽ phải chọn, hoặc lại chứa **Pod không đáng chọn** vì selector rộng. Vụ việc `50% request failed` khi rollout thường xuất phát từ tập endpoint hỗn hợp; chỉ nhìn số lượng endpoint không đủ.

## 9. DNS Service trả lời đúng chưa bảo đảm có backend

Tên Service đầy đủ thường có dạng:

~~~text
orders.shop.svc.cluster.local
   |      |   |       |
 Service  NS  svc   cluster DNS domain (có thể tùy cluster)
~~~

`cluster.local` là **giá trị mặc định phổ biến**, không phải một domain bất biến trên mọi cluster. Client Pod trong cùng namespace có thể dùng tên ngắn `orders`; client namespace khác thường dùng `orders.shop` hoặc FQDN phù hợp search domains/resolver config.

### 9.1. Phân biệt phân giải tên và chuyển tiếp packet

~~~text
1. Client query orders.shop.svc.cluster.local
2. DNS trả 10.96.40.15 (ClusterIP) nếu đây là ClusterIP Service phù hợp
3. Client gửi SYN tới 10.96.40.15:80
4. Dataplane chuyển đến một backend EndpointSlice hợp lệ: PodIP:targetPort
5. TCP SYN-ACK hoặc RST / timeout được quan sát
6. TLS/HTTP/gRPC bắt đầu nếu TCP thành công
~~~

Một DNS A/AAAA record cho Service **không phụ thuộc trực tiếp vào việc Service hiện có endpoint ready** trong cách cấu hình ClusterIP thông thường. Do đó có thể đồng thời:

~~~text
DNS orders.shop.svc.cluster.local → 10.96.40.15   (thành công)
EndpointSlices của orders → endpoints=[], hoặc ready=false
TCP connect orders:80 → lỗi theo dataplane/implementation
~~~

**Không restart CoreDNS** chỉ vì TCP connect thất bại sau khi tên đã được phân giải đúng. Kiểm backend readiness và dataplane trước.

### 9.2. Bước thử chỉ đọc từ đúng client namespace

~~~bash
# Xác định ClusterIP và ports:
kubectl -n shop get svc orders -o wide

# Nếu Pod client có công cụ DNS:
kubectl -n shop exec pod/web-abc -- getent hosts orders.shop.svc.cluster.local

# Nếu Pod client có curl:
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://orders.shop.svc.cluster.local:80/health

# DNS config do kubelet/container runtime cung cấp, khi đọc được:
kubectl -n shop exec pod/web-abc -- cat /etc/resolv.conf
~~~

`web-abc` và endpoint `/health` chỉ là mẫu. Một distroless container có thể không có `getent`, `curl` hoặc `cat`; lỗi thiếu binary khác hoàn toàn lỗi mạng. Đừng inject công cụ hoặc tạo privileged debug Pod khi chưa được phép. Nếu có thể, dùng application-side DNS/TCP diagnostics hoặc debug environment được tổ chức phê duyệt.

### 9.3. HTTP error khác kết nối TCP error

| Kết quả quan sát | Tầng đã biết | Hướng điều tra |
| --- | --- | --- |
| `NXDOMAIN`/không resolve | Name resolution | Namespace/FQDN, Service tồn tại, CoreDNS/resolver, search path |
| DNS ra đúng ClusterIP, TCP refused | DNS đã trả IP, TCP không establish | Backend port/listener, no endpoints/data plane reject, TCP RST |
| DNS ra đúng ClusterIP, TCP timeout | DNS có thể đúng; SYN/SYN-ACK không hoàn tất | Ready endpoints, routing, NetworkPolicy, proxy, return path |
| TCP established, TLS cert name mismatch | Transport thành công, lỗi TLS identity | SNI, certificate SAN, CA, hostname URL/ingress |
| TLS thành công, HTTP `404` | Có HTTP response từ một thành phần | URL/virtual host/route, app/proxy logs |
| HTTP `503` | Có response lỗi từ L7 component | App readiness, proxy/Ingress upstream, no healthy targets |
| gRPC `UNAVAILABLE` | RPC bị lỗi theo gRPC | Transport, proxy/backend, request logs, deadline/retry context |

Các kết quả này không chỉ ra **địa điểm duy nhất** phát lỗi: TCP RST có thể do endpoint/proxy/firewall, HTTP 503 có thể do Ingress hoặc app. Cần packet/log để xác định **ai thực sự tạo response/reset**.

## 10. Service types và ba loại port trên đường ngoài cluster

| Service type | Đường được dùng điển hình | Điều cần đọc |
| --- | --- | --- |
| **ClusterIP** | Client trong cluster → ClusterIP:`port` → endpoint PodIP:`targetPort` | `spec.clusterIP`, `ports[]`, EndpointSlices |
| **NodePort** | Client tới NodeIP:`nodePort` → Service backend | `nodePort`, node address, firewall, trafficPolicy, endpoints |
| **LoadBalancer** | Client tới địa chỉ LB → ingress/node/dataplane → Service/backend | `status.loadBalancer.ingress`, `type`, externalTrafficPolicy, cloud/provider controller |
| **ExternalName** | DNS CNAME tới external name; không proxy qua ClusterIP theo kiểu thông thường | `spec.externalName`, DNS target/TLS hostname, không đòi Pod selector |

### 10.1. Service có cả port, targetPort và nodePort

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-public
  namespace: shop
spec:
  type: NodePort
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: http-api
      nodePort: 30080
      protocol: TCP
~~~

~~~text
Trong cluster:
  Client Pod → orders-public.shop.svc:80 → PodIP:8080/9080

Từ ngoài (tùy khả năng route/policy tới Node):
  Client → NodeIP:30080 → PodIP:8080/9080
~~~

**`nodePort` không phải `targetPort`.** Không nên dùng `NodeIP:8080` vì backend nghe 8080 trừ khi có port host khác được cấu hình. Ngược lại, `NodeIP:30080` không bảo đảm reachable nếu host firewall, cloud security group, network routing hay traffic policy không cho phép.

### 10.2. LoadBalancer và externalTrafficPolicy

Với `type: LoadBalancer`, Kubernetes/cloud/provider implementation có thể tạo bộ cân bằng tải ngoài. `kubectl get svc` hiển thị `EXTERNAL-IP` hoặc `status.loadBalancer.ingress`, nhưng đó là **trạng thái control plane**, chưa chứng minh target health, security group hoặc TCP return path. Khi `externalTrafficPolicy: Local` được áp dụng, node nhận lưu lượng thường chỉ chọn endpoints **local**; một node không có local eligible backend có thể không phục vụ traffic đó theo cơ chế health/routing của platform.

### 10.3. Ingress thường tham chiếu **Service port**, không phải targetPort

Ví dụ Ingress backend rút gọn:

~~~yaml
backend:
  service:
    name: orders
    port:
      name: http
~~~

Hoặc:

~~~yaml
backend:
  service:
    name: orders
    port:
      number: 80
~~~

Ở đây `name: http` tham chiếu **Service.spec.ports[].name**, còn `number: 80` tham chiếu **Service.spec.ports[].port**. Chúng **không** phải `targetPort: http-api` và **không** dùng số container port `8080` nếu Service port là 80. Với Gateway API HTTPRoute/backendRefs, trường port thường là **port của Service backend**; kiểm đúng API schema/controller đang triển khai.

Nếu client gọi qua Ingress/HTTPRoute, có thêm những chặng **hostname/Host header, TLS termination, routing rule, upstream connection, mTLS**. Service port đúng không bảo đảm Ingress path/virtual host đã đúng.

## 11. Headless, ExternalName và Service không có selector

Không phải mọi Service đều có cơ chế «DNS tên → VIP → kube-proxy chọn Pod» như ClusterIP bình thường.

### 11.1. Headless Service

Một Service có `spec.clusterIP: None` là **headless**:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-peers
  namespace: shop
spec:
  clusterIP: None
  selector:
    app: orders
    component: api
  ports:
    - name: http
      port: 80
      targetPort: http-api
~~~

DNS với headless Service thường cung cấp **địa chỉ endpoint backend** theo điều kiện DNS/readiness và cấu hình phù hợp, chứ không cấp một VIP ClusterIP trung gian. Điều này ảnh hưởng cách client phân phối tải: client/library DNS lựa chọn endpoint, và TTL/cache/địa chỉ stale có thể quan trọng hơn.

**Không dùng lệnh kiểm ClusterIP ảo để kết luận headless Service hỏng**, vì `clusterIP: None` là đúng thiết kế. Đọc EndpointSlices, DNS answers và client connection destination thực. Với StatefulSet, các tên ổn định của Pod có thể liên quan headless Service và subdomain/hostname, nhưng cần kiểm cả hai đối tượng và Pod readiness.

### 11.2. ExternalName Service

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: external-orders
  namespace: shop
spec:
  type: ExternalName
  externalName: orders.example.test
~~~

Với `ExternalName`, DNS thường trả **CNAME** trỏ tới tên ngoài; Service **không proxy packet tới một ClusterIP/EndpointSlice theo mô hình selector của Service bình thường**. Khi client gọi `https://external-orders.shop.svc`, **TLS hostname kiểm tra theo tên mà client dùng**, nên chứng chỉ của `orders.example.test` có thể không khớp alias Service. Đây là **TLS identity mismatch**, không nhất thiết là DNS hỏng.

### 11.3. Service không có selector

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: external-db
  namespace: shop
spec:
  ports:
    - name: tcp-db
      protocol: TCP
      port: 5432
      targetPort: 5432
  # Không có spec.selector
~~~

Với Service **không có selector**, EndpointSlice controller mặc định **không tự tìm Pod bằng labels**. Nếu muốn Service trỏ tới backend được quản lý bên ngoài, cần EndpointSlices do controller/operator hoặc cấu hình được phê duyệt tạo và gắn label `kubernetes.io/service-name=external-db`, cùng địa chỉ/port hợp lệ. Một Service có `selector` rỗng/vắng mặt **không tương đương** một Service selector «chọn tất cả Pod».

**Cảnh báo:** Service selectorless có thể có endpoints không tham chiếu một Pod, nên `targetRef` có thể vắng và việc tìm Pod labels không trả đối tượng nào. Tránh tự tạo EndpointSlices tùy ý hoặc sửa trực tiếp controller-managed slices trong lúc troubleshooting; chúng nằm trong điều phối và có tác động tới đường data.

### Bảng phân biệt

| Trường hợp | `clusterIP` | EndpointSlice/selector | DNS/đường đi cần kiểm |
| --- | --- | --- | --- |
| ClusterIP + selector | Có VIP thông thường | Controller tạo slices từ các Pod được chọn | DNS VIP → dataplane → backend |
| Headless + selector | `None` | Controller có thể tạo slices từ các Pod | DNS endpoint addresses → client chọn Pod |
| ExternalName | Không theo mô hình VIP thông thường | Không tự chọn Pod bằng selector | CNAME/external DNS, TLS hostname |
| Selectorless Service | Tùy Service config | EndpointSlices phải có nguồn quản lý phù hợp nếu dùng endpoints | Kiểm endpoint addresses/ports và controller ownership |

## 12. Traffic policy, locality và lý do slice có backend nhưng node vẫn không chọn

Một EndpointSlice có endpoint `ready=true` **chưa bảo đảm mọi node/client được phép hoặc sẽ chuyển traffic tới endpoint đó**. Các chính sách Service và triển khai dataplane có thể hạn chế phạm vi backend eligible theo node, zone, family hoặc traffic class.

| Cấu hình/hiện tượng | Ảnh hưởng có thể có | Kiểm gì |
| --- | --- | --- |
| `internalTrafficPolicy: Cluster` (phổ biến) | Traffic nội bộ có thể hướng tới endpoints trong cluster theo policy | Endpoints ready, routing/CNI và Service proxy |
| `internalTrafficPolicy: Local` | Client trên node có thể chỉ được phục vụ từ **endpoint local eligible** | Node của client, nodeName của endpoints, policy/version |
| `externalTrafficPolicy: Local` | Lưu lượng ngoài vào node thường chỉ chọn local endpoints | LB/NodePort target node, local backend count/health |
| `trafficDistribution`/topology hints (khi hỗ trợ) | Có thể ưu tiên topology/zone theo implementation/phiên bản | EndpointSlice hints, node labels, proxy behavior |
| `sessionAffinity: ClientIP` | Client có thể bám backend trong một khoảng | Backend thực, affinity timeout, session/connection reuse |
| Dual-stack service | Endpoint IPv4/IPv6 chia theo `addressType` | `ipFamilies`, `clusterIPs`, client IPv4/IPv6 capability |
| Pod/endpoint terminating | Routing/draining tuân theo conditions/policy | `ready/serving/terminating` và lifecycle timestamps |

### Ví dụ `internalTrafficPolicy: Local`

~~~text
Pod client nằm tại worker-3
Service orders:
  internalTrafficPolicy: Local
EndpointSlice:
  10.244.1.21:8080  nodeName=worker-1  ready=true
  10.244.2.33:9080  nodeName=worker-2  ready=true
worker-3:
  Không có endpoint ready của orders trên node này
~~~

Trong mô hình áp dụng đúng policy, client ở worker-3 **có thể không có backend nội bộ eligible**, dù danh sách EndpointSlices toàn Service không rỗng và từ node khác request thành công. Bước điều tra phải đối chiếu **client node và endpoint nodeName**, không chỉ đếm endpoints toàn cluster.

### Đọc node và policy chỉ bằng lệnh quan sát

~~~bash
kubectl -n shop get pod web-abc -o wide
kubectl -n shop get pods -l app=orders,component=api -o wide
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

`nodeName` trong slice có thể vắng với endpoint không phải Pod; `zone`/hints không phải lúc nào cũng có. Khi policy/trafficDistribution feature chưa được support, không áp một kết luận cho mọi cluster. **Đừng sửa TrafficPolicy để buộc traffic đi toàn cluster** khi chưa đánh giá latency, bảo toàn source IP, topology costs và security.

## 13. NetworkPolicy, CNI và Service dataplane: khi metadata đúng nhưng TCP vẫn timeout

Giả sử selector đã khớp, EndpointSlice có `10.244.1.21:8080` với `ready=true`, Pod API thực sự listen trên `0.0.0.0:8080`, nhưng request từ client vẫn timeout. Lúc này cần chuyển từ kiểm **đối tượng Kubernetes** sang kiểm **packet/data plane**.

### 13.1. Các điểm packet có thể bị chặn

~~~mermaid
flowchart LR
    C["Client Pod\nroute/source & egress policy"] --> N["CNI / veth / node datapath"]
    N --> VIP["Service ClusterIP:port\nproxy/eBPF selection"]
    VIP --> P["PodIP:targetPort\nNetworkPolicy ingress"]
    P --> S["Socket/app listener\nTCP/TLS/HTTP"]
    S -. "ACK / response return path" .-> C
~~~

Packet có thể bị policy, routing, conntrack, MTU, node firewall, sidecar/service mesh hoặc ứng dụng chặn; không có một cơ chế duy nhất đúng trên mọi CNI. Trong cluster dùng eBPF thay kube-proxy, không nên bắt buộc nhìn thấy iptables rule kiểu cũ; trong cluster dùng kube-proxy có thể có mode và backend khác nhau.

### 13.2. NetworkPolicy chọn Pod theo nhãn nhưng khác Service selector

**Service selector** xác định **backend Pod candidates** cho Service; **NetworkPolicy** xác định **đường ingress/egress nào được cho phép** theo policy và plugin implementation. Một Pod có thể thuộc Service selector **và đồng thời bị ingress policy chặn từ namespace client**. Không dùng kết quả `kubectl get pods -l...` để chứng minh policy allow.

~~~bash
# Đọc policies trong namespace liên quan, nếu RBAC cho phép:
kubectl -n shop get networkpolicies
kubectl -n shop get networkpolicies -o yaml

# Đọc nhãn Pod và namespace (policy selectors có thể dựa trên cả hai):
kubectl -n shop get pods -l app=orders,component=api --show-labels -o wide
kubectl get namespace shop --show-labels

# Kiểm client Pod/namespace tương tự ở nơi nó thực sự tồn tại:
kubectl -n shop get pod web-abc --show-labels -o wide
~~~

**NetworkPolicy chỉ có tác dụng khi CNI/network plugin triển khai hỗ trợ policy semantics tương ứng.** Không mặc định có policy object nghĩa là traffic chắc chắn được enforce, hoặc không có policy object nghĩa là không có host firewall/CNI-specific policy. Các giải pháp có thể có policy extensions không nằm trong API `networking.k8s.io/v1`.

### 13.3. Ingress và egress có thể chặn ở hai phía

Một TCP request từ client Pod tới `orders:80` có thể chịu **egress policy của client**, **ingress policy của API Pod** và cả quy tắc/firewall giữa nodes. Khi kiểm:

1. Xác định Pod client và Pod server cùng **namespace/labels tại thời điểm lỗi**.
2. Đọc policy selectors, port/protocol, namespaceSelector/podSelector, ipBlock nếu có.
3. Đối chiếu **backend targetPort 8080/9080**, không chỉ Service port 80; cách áp policy với pre/post-NAT traffic có thể khác theo CNI/triển khai.
4. Nếu có policy log/drop metric, tìm **tuple và thời điểm** trùng với packet không được chấp nhận.
5. Không tắt policy toàn namespace để thử nếu chưa có phê duyệt, vì có thể phá isolation.

Khi có nghi vấn mapping giữa Service VIP và PodIP, phép thử **trực tiếp PodIP:targetPort** (chỉ khi được phép và có công cụ) có thể giúp tách Service dataplane khỏi Pod reachability. Tuy nhiên **kết quả direct PodIP khác Service VIP không tự chứng minh kube-proxy lỗi**: routing policy, source address, mesh interception và NetworkPolicy có thể khác giữa hai đường.

## 14. Dual-stack, service IP families và EndpointSlice addressType

Trong cluster dual-stack, Service có thể có IPv4 và IPv6 ClusterIPs, còn các EndpointSlices có thể mang **`addressType: IPv4`** hoặc **`addressType: IPv6`**. Không mong một EndpointSlice chứa lẫn địa chỉ của hai họ IP vào cùng `addressType`; cần xem **tất cả slices thuộc Service**.

### 14.1. Các field Service cần đọc

~~~bash
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilies}'
kubectl -n shop get svc orders -o jsonpath='{.spec.ipFamilyPolicy}'
kubectl -n shop get svc orders -o jsonpath='{.spec.clusterIPs}'
kubectl -n shop get svc orders -o yaml

# Các EndpointSlices của cùng Service:
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

| Trường | Điều cần xác minh |
| --- | --- |
| `spec.ipFamilies` | Họ IPv4/IPv6 được cấp cho Service theo khả năng cluster |
| `spec.ipFamilyPolicy` | `SingleStack`, `PreferDualStack`, `RequireDualStack` theo semantics phiên bản |
| `spec.clusterIPs` | Danh sách Service IPs theo họ, không nhất thiết chỉ một giá trị |
| `EndpointSlice.addressType` | Họ địa chỉ backend trong slice |
| `Pod.status.podIPs` | IPv4/IPv6 thực mà Pod được cấp, nếu cluster/pod có |
| `Client DNS A/AAAA` | Client nhận IP nào và có route/hỗ trợ họ đó không |

**Cẩn trọng:** Dual-stack Service không tự bảo đảm mọi Pod backend đều có cùng hai họ IP hoặc mọi node route IPv6 tốt. Nếu DNS trả AAAA và client ưu tiên IPv6, cần xem **IPv6 path/return path/NetworkPolicy/ICMPv6 PMTU**, không mặc định TCP IPv4 thành công chứng minh IPv6 ổn.

### 14.2. Một ví dụ khác biệt giữa hai họ IP

~~~text
Service orders:
  clusterIPs: [10.96.40.15, fd00:10:96::40]

EndpointSlice IPv4:
  10.244.1.21:8080 ready=true

EndpointSlice IPv6:
  fd00:10:244:1::21:8080 ready=false

Client:
  A record  -> 10.96.40.15
  AAAA      -> fd00:10:96::40
~~~

Nếu client chọn IPv6 và API timeout, không nói DNS luôn hỏng hoặc ứng dụng hoàn toàn chết; hãy đối chiếu **họ địa chỉ thực được kết nối**, endpoint readiness theo family, Service dataplane IPv6, IPv6 CNI/network route và Pod IP/listener. Các IP trong ví dụ là minh họa cấu trúc cluster riêng, không phải chỉ dẫn cấu hình thực.

### 14.3. Khi Service selector đúng nhưng EndpointSlice address không thuộc Pod

Kiểm Pod đã bị recreate chưa, `Pod.status.podIP/podIPs` còn đúng không, slice do controller nào tạo và **snapshot thời điểm**. Với selectorless Service, endpoint có thể là địa chỉ external backend, không có Pod targetRef. Trong những lần rollout, controller cập nhật không tức thời; một khác biệt rất ngắn có thể phản ánh **eventual consistency**, cần xem thời gian và độ kéo dài thay vì gán ngay root cause.

## 15. Bộ lệnh kiểm tra chỉ đọc theo một thứ tự có thể lặp lại

Các lệnh dưới đây giả định Service `shop/orders`, client Pod `web-abc` và backend Pod `orders-api-abc` có tồn tại, RBAC cho phép đọc. **Không chạy nguyên văn trong production khi chưa xác nhận namespace/tên/purpose.** Các lệnh `kubectl get/describe` là read-only ở mức tài nguyên; `exec` chạy công cụ bên trong container nên chỉ dùng lệnh quan sát được phép.

### Bước A — Khóa đúng cluster, context, namespace, service

~~~bash
# Chỉ đọc kubeconfig context hiện tại; không đổi cluster:
kubectl config current-context

# Xem server/version nếu RBAC cho phép:
kubectl version

# Chốt Service trong namespace đúng:
kubectl -n shop get svc orders -o wide
kubectl -n shop get svc orders -o yaml
~~~

Một lỗi thường gặp là đọc **đúng tên `orders` nhưng nhầm cluster hoặc namespace**, nhất là staging/prod. Không thực hiện `kubectl config use-context` để chuyển môi trường nếu chưa được yêu cầu; kiểm context của phiên đang sử dụng và lưu vào biên bản.

### Bước B — Đối chiếu Service selector với Pod thực

~~~bash
kubectl -n shop get svc orders -o jsonpath='{.spec.selector}'
kubectl -n shop get pods -l app=orders,component=api -o wide --show-labels
kubectl -n shop get deployments -o wide
kubectl -n shop get pod orders-api-abc -o yaml
~~~

**Đếm đúng số Pod được chọn không đủ**; kiểm từng Pod có đúng vai trò, version, hostname/node, PodIP và readiness không. Nếu không khớp Deployment template labels, đọc rollout/events chứ chưa sửa.

### Bước C — Ghép Service port, targetPort, Pod declared ports

~~~bash
kubectl -n shop get svc orders -o jsonpath='{.spec.ports}'
kubectl -n shop get pod orders-api-abc -o jsonpath='{.spec.containers[*].ports}'

# Nếu server Pod có nhiều container, xem đủ khai báo của từng container:
kubectl -n shop get pod orders-api-abc -o yaml
~~~

Ghi **Service port name, port number, protocol, targetPort**; tìm Pod named port **đúng tên và protocol**. Nếu `targetPort` dạng số, kiểm app thực listen số port đó; khai báo `containerPort` không thay thế probe socket.

### Bước D — Đọc tất cả EndpointSlices và conditions

~~~bash
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o wide

kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

**Lưu ý:** `kubectl get endpoints` (API Endpoints cũ) có thể bị giới hạn/truncated với Service rất lớn và không thể hiện đầy đủ các semantics mới của EndpointSlice; ưu tiên EndpointSlices cho cuộc điều tra này. `kubectl describe service` hữu ích để định hướng nhưng **không thay thế** YAML EndpointSlices khi nhiều groups/conditions/port mappings khác nhau.

### Bước E — Kiểm readiness, logs và vòng đời backend

~~~bash
kubectl -n shop get pod orders-api-abc -o wide
kubectl -n shop describe pod orders-api-abc
kubectl -n shop logs pod/orders-api-abc -c api --since=10m --timestamps

# Sự kiện namespace: retention và RBAC có thể giới hạn:
kubectl -n shop get events --sort-by=.metadata.creationTimestamp
~~~

`kubectl describe` thường in probe failures, Pod conditions, IP và scheduler/node events. Nếu readiness thất bại, đối chiếu **đúng probe path/port/scheme, startup time và log ứng dụng**; không mặc định Pod Running đồng nghĩa Ready.

### Bước F — Khi đủ quyền và công cụ, kiểm data plane thật

~~~bash
# Từ client Pod: DNS Service rồi kết nối TCP/HTTP có timeout giới hạn:
kubectl -n shop exec pod/web-abc -- getent hosts orders.shop.svc.cluster.local
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health

# Backend listener (nếu image có ss):
kubectl -n shop exec pod/orders-api-abc -c api -- ss -lnt

# Nếu một trong các container có iproute2:
kubectl -n shop exec pod/web-abc -- ip route get 10.244.1.21
~~~

Với `curl`, HTTP `404` hay `503` là kết quả ứng dụng/proxy, **không phải bằng chứng rằng packet không đi qua Service**. Khi muốn kiểm TLS, sử dụng hostname URL và xác minh cert/SNI; không bỏ verify để ép test thành công.

### Bước G — Chỉ nếu còn nghi CNI/kube-proxy/eBPF/NetworkPolicy

~~~bash
kubectl -n shop get networkpolicies -o yaml
kubectl -n shop get pods -o wide --show-labels
kubectl get nodes -o wide
kubectl -n shop get svc orders -o yaml
kubectl -n shop get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=orders -o yaml
~~~

Sau các bước này, có thể cần **node-level logs, CNI metrics, packet captures gần Pod và proxy** để tìm chặng, nhưng quyền và cách lấy tùy cluster. Không chạy privileged debug DaemonSet hoặc sửa iptables/eBPF tables trên node khi chỉ được giao đọc đối tượng Service.

### Một lệnh lỗi cũng là dữ kiện — đừng diễn giải sai

| Lỗi khi quan sát | Giải nghĩa hợp lý |
| --- | --- |
| `Error from server (Forbidden)` | RBAC không cho phép action; **không** chứng minh resource vắng mặt |
| `NotFound` với namespace sai | Có thể object ở namespace khác; kiểm context/name |
| `Unable to connect to the server` | Vấn đề truy cập Kubernetes API/credentials/network tới API server; chưa nói Service data plane hỏng |
| `exec: "ss": executable file not found` | Image thiếu `ss`; **không** có nghĩa listener không tồn tại |
| Không thấy EndpointSlice trong lệnh có label typo | Có thể lọc sai label, Service không có backend hoặc RBAC/namespace khác |
| Pod logs rỗng | App không emit log ở channel/khung thời gian này; không chứng minh app xử lý thành công |

## 16. Mười ca chẩn đoán selector, port và EndpointSlice

### Ca A — Service tồn tại, DNS đúng nhưng selector chọn 0 Pod

**Triệu chứng giả định:** Client `web` gọi `orders.shop.svc:80` timeout. Service có ClusterIP, DNS trả đúng `10.96.40.15`. `kubectl -n shop get pods` vẫn hiện ba Pod của orders API đang Running.

**Bằng chứng:**

~~~text
Service.spec.selector:
  app=orders
  component=api

Pod labels:
  app=order
  component=api

kubectl -n shop get pods -l app=orders,component=api:
  No resources found in shop namespace.

EndpointSlices liên quan:
  Không có endpoint của các Pod này.
~~~

**Khoanh vùng:** `app=orders` khác `app=order`. Service selector **không chọn được Pod kỳ vọng**; DNS ClusterIP tồn tại không loại trừ việc này. Cần kiểm Deployment template labels và rollout. Nếu người trực ca chỉ đổi selector sang `app=order` mà nhãn đó cũng thuộc các workload khác, Service có thể nhận backend sai.

**Cách xác minh sau khắc phục được phê duyệt:** selector thật chọn đúng Pod, EndpointSlices có địa chỉ/port ready, rồi TCP/HTTP request thành công qua tên Service. **Không chỉ kiểm `kubectl get svc`**.

### Ca B — Selector quá rộng, một nửa request bị refused

**Triệu chứng:** Khoảng một phần request tới `orders:80` thành công, phần khác `Connection refused`. Đọc Service thấy `selector: {app: orders}`. Trong namespace có `orders-api` và `orders-batch-worker`, cả hai cùng nhãn `app=orders`.

~~~text
EndpointSlice:
  10.244.1.21:8080 -> API Pod, listener TCP/8080 hợp lệ
  10.244.2.44:8080 -> Worker Pod, KHÔNG có listener TCP/8080
~~~

**Khoanh vùng:** Đầu ra có endpoints **không rỗng** nhưng chứa **Pod không thuộc vai trò API**. Nếu worker Ready theo probe riêng, nó vẫn có thể được Service chọn với selector quá rộng. EndpointSlice ready chỉ phản ánh readiness theo định nghĩa Pod, không bảo đảm listener Service đúng trên worker.

**Kiểm tiếp:** so `Service.spec.selector`, Pod labels, ứng dụng thực listen và destination Pod IP trong request logs/capture. Không chỉ tăng replicas hoặc restart CoreDNS.

### Ca C — Service port 80 nhưng targetPort không khai báo, app listen 8080

**Triệu chứng:** Client gọi `orders:80` bị refused. Pod API Ready=True và `ss` cho listener `0.0.0.0:8080`.

~~~yaml
# Trích cấu hình sai theo yêu cầu ứng dụng ví dụ:
ports:
  - name: http
    port: 80
    protocol: TCP
    # targetPort không khai báo
~~~

**Giải thích:** Khi `targetPort` vắng mặt, numeric target mặc định theo `port`, tức 80; app chỉ listen 8080. EndpointSlice/backend mapping cần được đọc để xác minh điều này trên cluster cụ thể.

**Không sửa bằng cách yêu cầu toàn bộ clients đổi URL sang `:8080`** nếu hợp đồng Service là `:80`. Giải pháp cấu hình cần đúng backend targetPort và được triển khai theo change control.

### Ca D — targetPort dạng tên sai hoặc thay tên port trong rollout

**Triệu chứng:** Trong phiên bản cũ, Pod có `ports[].name=http-api`; bản mới đổi thành `name=web-http` nhưng Service vẫn `targetPort: http-api`. Pod mới Ready=True theo một readiness probe khác, song EndpointSlice không có mapping đúng của Pod mới cho Service port `http`.

**Giải thích:** Kubernetes resolve **named targetPort** dựa trên Pod container named port. Tên Service port `http` không tự thay thế `targetPort: http-api`. Khi tên không khớp, không có căn cứ để nói data plane phải chuyển traffic tới số 9080 mới theo mong muốn của ứng dụng.

**Kiểm tiếp:** so Service targetPort với tất cả container `ports[].name`, Pod IP, EndpointSlice port groups, rollout revision và actual listener. Không ép Pod Ready=False chỉ để che sai port mapping; sửa đúng contract tên port.

### Ca E — Rollout có hai số cổng backend, tất cả đều đúng

**Triệu chứng:** Người trực ca thấy EndpointSlice `orders-old` dùng `port: 8080`, còn `orders-new` dùng `port: 9080` và nghĩ controller đã tạo port mapping sai.

**Bằng chứng:**

~~~text
Service:
  name=http, port=80, targetPort=http-api

Pod cũ:
  name=http-api, containerPort=8080, app listens 8080

Pod mới:
  name=http-api, containerPort=9080, app listens 9080

EndpointSlices:
  slice-old: ports[http]=8080, endpoints=[old PodIP]
  slice-new: ports[http]=9080, endpoints=[new PodIP]
~~~

**Giải thích:** Đây là một cách **hợp lệ** để named targetPort hỗ trợ rollout chuyển số port backend. Chỉ gọi mismatch nếu `port` của slice không khớp **named port/actual listener của endpoint liên quan**, hoặc traffic tới backend sai.

**Kiểm tiếp:** đối chiếu từng Pod IP/targetRef/port và health; nếu lỗi chỉ ở Pod mới, xem logs/NetworkPolicy/TLS readiness của phiên bản mới.

### Ca F — Pod Running nhưng Ready=False, Service không có endpoint ready

**Triệu chứng:** Service DNS bình thường; Deployment có container process chạy, nhưng ứng dụng đang migrate database. Readiness probe HTTP `/ready` trả 503. EndpointSlices có addresses với `conditions.ready=false` hoặc chưa có ready endpoints.

**Giải thích:** Pod `Running` **không phải** `Ready=True`. Khi app chưa đạt điều kiện readiness, controller/dataplane thường không đưa endpoint đó vào phân phối traffic bình thường. DNS Service vẫn có thể trả ClusterIP; TCP timeout/refused behavior tùy dataplane.

**Kiểm tiếp:** `kubectl describe pod` probe events, app startup/migration logs, `Pod Ready` và slice conditions; kiểm liệu `publishNotReadyAddresses` có được đặt không. **Không tắt readiness probe** để tăng số endpoint xanh khi dependency chưa khỏe.

### Ca G — Endpoint terminating đang drain, đọc sai ready/serving

**Triệu chứng:** Khi rolling update, một endpoint có:

~~~yaml
conditions:
  ready: false
  serving: true
  terminating: true
~~~

**Giải thích:** Pod đang terminate nhưng có thể còn phục vụ các phiên/requests cần drain. `ready=false` và `serving=true` không mâu thuẫn; chúng mô tả những khía cạnh khác nhau của tình trạng endpoint trong rollout. Hành vi gửi traffic mới tới endpoint đang drain phụ thuộc proxy/traffic policy/phiên bản và khả năng còn endpoints khác.

**Kiểm tiếp:** Pod deletionTimestamp, terminationGracePeriod, preStop/readiness logic, app drain logs, số connections đang có, `publishNotReadyAddresses` và controller/proxy behavior. **Không xem serving=true là bằng chứng mọi node sẽ chọn endpoint đó cho kết nối mới.**

### Ca H — Endpoint global có Ready nhưng client node không có endpoint local

**Triệu chứng:** Pod client trên `worker-3` gọi ClusterIP timeout; Pod client tương đương trên `worker-1` kết nối tốt. Service có `internalTrafficPolicy: Local`. Mọi endpoint ready nằm trên `worker-1` và `worker-2`, không có trên worker-3.

**Giải thích:** Với Local traffic policy, **node-local eligibility** quan trọng; chỉ đếm ready endpoints toàn cluster không đủ. Vấn đề chưa chắc là CNI route hỏng hay selector sai, vì backend vẫn được các node có local endpoint phục vụ.

**Kiểm tiếp:** `kubectl get pod -o wide` để biết node client/backend, EndpointSlice `nodeName`, Service traffic policy và định hướng scheduler. Đừng tự đổi policy sang Cluster hoặc scale pods khi chưa biết mục tiêu source-IP preservation, latency và tính sẵn sàng.

### Ca I — Ingress trỏ nhầm container targetPort thay vì Service port

**Triệu chứng:** Truy cập Service nội bộ `orders:80` thành công, nhưng Ingress route tới orders báo upstream unavailable. Ingress backend cấu hình `port.number: 8080` trong khi Service chỉ khai báo `port: 80`, `targetPort: 8080`.

**Giải thích:** Ingress backend tham chiếu **Service port**. Controller thường không tìm được Service port 8080 theo cấu hình này. Backend Pod listener 8080 không làm cho Service xuất hiện một port 8080. Với controller/gateway cụ thể, lỗi có thể biểu hiện dưới dạng 404/503 hoặc cấu hình không accepted.

**Kiểm tiếp:** đọc Ingress `backend.service.port`, Service `spec.ports[]`, Ingress controller route/validation logs và `kubectl describe ingress`; không đổi `targetPort` để chữa lỗi ingress reference.

### Ca J — Tất cả selectors/ports/slices đúng nhưng NetworkPolicy chặn

**Triệu chứng:** Từ Pod trong namespace `shop` kết nối tới `orders:80` tốt; từ Pod namespace `reports` DNS phân giải và TCP SYN gửi đi nhưng không có SYN-ACK. Service selector đúng, EndpointSlices ready trỏ đúng listener 8080.

**Khả năng:** NetworkPolicy ingress của orders chỉ allow một nhóm namespace/Pod, hoặc egress policy của reports không cho traffic, CNI policy extension hoặc firewall bên ngoài. **Không chứng minh chính xác policy nào chỉ từ timeout**.

**Kiểm tiếp:** client và server namespace labels, NetworkPolicy selectors/ports/protocol, CNI enforcement logs, capture tại client/server và return path. Một policy `port: 80` không nhất thiết có ý nghĩa đúng nếu phần enforcement cần xét destination backend `8080` sau Service mapping; phải theo semantics CNI và packet path thay vì đoán.

### So sánh các ca bằng chứng nhanh

| Ca | Selector/Pod | EndpointSlice | Tầng nên điều tra trước |
| --- | --- | --- | --- |
| A | Không chọn Pod đúng | Thiếu endpoint | Selector và Pod labels |
| B | Chọn **thừa** Pod worker | Có endpoints sai vai trò | Selector quá rộng, backend listener |
| C | Chọn Pod đúng | Backend port ≈ Service 80 thay vì app 8080 | Numeric `targetPort` và listen |
| D | Pod đổi named port | Mapping Pod mới sai/thiếu | Named targetPort resolution |
| E | Rollout hai số port | Nhiều slices **có thể hợp lệ** | Đối chiếu mỗi endpoint với own Pod port |
| F | Pod Running nhưng NotReady | Không có endpoint đủ điều kiện | Readiness/Pod lifecycle |
| G | Pod terminating | `serving=true, ready=false` | Draining và policy |
| H | Ready endpoints ở node khác | Global endpoints đủ | `internalTrafficPolicy: Local` |
| I | Endpoint có thể khỏe | Slices bình thường | Ingress → **Service port** |
| J | Backend đầy đủ | Ready, port đúng | NetworkPolicy/CNI/return path |

## 17. Cây quyết định và các phép thử đối chứng

~~~mermaid
flowchart TD
    A["Client không gọi được orders:80"] --> B["Đúng cluster, namespace, Service và port?"]
    B --> C{"DNS/Service IP đúng?"}
    C -- "Không" --> D["Service existence/name,\nclient DNS/SearchDomains"]
    C -- "Có" --> E["So selector với Pod labels cùng namespace"]
    E --> F{"Có đúng tập Pod mục tiêu?"}
    F -- "Không / chọn thừa" --> G["Labels, template, rollout,\nService selector"]
    F -- "Có" --> H["Đọc tất cả EndpointSlices\naddresses, ports, conditions"]
    H --> I{"Có endpoint đủ điều kiện và port đúng?"}
    I -- "Không" --> J["Named/numeric targetPort,\nreadiness, termination, family"]
    I -- "Có" --> K["So client node/traffic policy,\nNetworkPolicy, direct PodIP"]
    K --> L{"TCP tới PodIP:targetPort hoạt động?"}
    L -- "Không" --> M["Listener, CNI, policy,\nroute, packet capture"]
    L -- "Có" --> N["Service VIP dataplane,\nproxy/eBPF, affinity, policy"]
    N --> O["TLS/HTTP/gRPC, Ingress,\nbackend logs và tracing"]
    D --> P["Ghi điều đã biết,\nkiểm phản chứng và giới hạn"]
    G --> P
    J --> P
    M --> P
    O --> P
~~~

**Thứ tự có thể rẽ nhánh tùy triệu chứng.** Nếu client báo lỗi certificate hostname, không cần giả định selector sai khi TCP/TLS đã tới endpoint; nếu Pod namespace khác không có quyền network do NetworkPolicy, đừng sửa Pod labels dù selector đúng.

### 17.1. Phép thử A/B: Service VIP so với PodIP

Trong môi trường có quyền và container client có công cụ:

~~~bash
# A — Gọi đúng Service port (80):
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://orders.shop.svc:80/health

# B — Gọi một PodIP và targetPort tương ứng (8080):
kubectl -n shop exec pod/web-abc -- \
  curl -v --connect-timeout 3 --max-time 10 http://10.244.1.21:8080/health
~~~

Nếu B thành công nhưng A thất bại, **có dấu hiệu khác biệt giữa đường tới Service VIP và đường trực tiếp PodIP**. Tuy nhiên kết luận «kube-proxy hỏng» còn sớm: Service có thể chọn endpoint **khác** Pod đang thử, `internalTrafficPolicy: Local`, session affinity, address family hoặc ingress/egress policy khác. Cần xem backend được chọn thật và CNI implementation.

Nếu A thành công nhưng B thất bại, có thể Service được proxy/mesh xử lý theo đường khác, direct PodIP bị policy chặn, hoặc B đang gọi Pod IP cũ; **không coi hai đường là hoàn toàn tương đương**.

### 17.2. Port-forward không phải phép kiểm end-to-end Service

~~~bash
# Trong một lab được phép, đây là ví dụ cách port-forward qua API server:
# kubectl -n shop port-forward service/orders 18080:80
~~~

Với `kubectl port-forward service/orders`, công cụ thông thường **chọn một Pod đích và mở đường truyền qua Kubernetes API/kubelet**, không đi theo **cùng đường ClusterIP Service VIP → dataplane → backend** như request thực từ client Pod. Port-forward thành công có thể chứng minh một Pod/port hoạt động ở đường debug, nhưng **không chứng minh DNS, kube-proxy/eBPF, NetworkPolicy, pod-to-pod route hoặc load balancing** của Service đều tốt.

Trong bài này ta **không chạy port-forward trên cluster thật** trừ khi được phê duyệt, vì đó là hành động mở một đường truy cập cục bộ và có thể bypass network path cần điều tra. Cũng không dùng port-forward success làm lý do bỏ qua EndpointSlices.

### 17.3. Các mốc timestamp cần ghép

| Sự kiện | Điểm quan sát | Để chứng minh điều gì? |
| --- | --- | --- |
| Client bắt đầu DNS lookup | Client resolver/app log | Tên nào được hỏi, namespace/FQDN/search path |
| Client nhận ClusterIP | Client DNS response | Chỉ chứng minh name resolution đã có IP |
| Client gửi SYN tới Service IP:port | Client Pod pcap | Yêu cầu TCP thực rời client theo đích ảo |
| Proxy/dataplane chọn PodIP:targetPort | Node/CNI telemetry, conntrack/eBPF nếu có quyền | Backend nào thực được dùng |
| Server Pod nhận SYN | Server Pod/namespace pcap | Packet tới chặng nhận, trước socket |
| Server trả SYN-ACK/RST | Server pcap | Hành vi TCP theo tình trạng listener/policy |
| TLS ClientHello/alert | Client/server logs, pcap metadata | TLS handshake/identity/protocol stage |
| HTTP/gRPC request ID | App/proxy trace | Ghép request chính xác, không chỉ TCP connection |
| Pod readiness/EndpointSlice update | Kubernetes API watch/events (nếu có) | Control plane đã thay endpoint state lúc nào |

Nếu hai pcap từ hai node có đồng hồ không đồng bộ, **không tính độ trễ một chiều bằng cách trừ raw timestamps**. Dùng clock sync offset hoặc các packet anchors theo phương pháp đáng tin cậy và nêu sai số. Đừng lấy một snapshot EndpointSlice lúc 10:05 để quy cho request lỗi lúc 10:00 nếu rollout đã thay endpoints trong khoảng đó.

### 17.4. Phân loại độ chắc chắn của nhận định

| Mức | Ví dụ cách viết |
| --- | --- |
| **Quan sát chắc chắn** | «Tại 10:00, Service selector là `app=orders,component=api`; chỉ tìm thấy một Pod mang đủ hai nhãn trong namespace shop». |
| **Quan sát có giới hạn** | «Không thấy SYN tại receiver trong pcap 30 giây; chưa kiểm capture drops và đường thay thế». |
| **Giả thuyết có căn cứ** | «EndpointSlice chứa Pod worker không listen port 8080, phù hợp với lỗi refused ngẫu nhiên». |
| **Kết luận đã đối chứng** | «Sau khi cấu hình selector được triển khai đúng, slice chỉ còn API pods, các yêu cầu tới Service:80 thành công trong cùng phép thử và lỗi refused không tái hiện». |

Đừng chuyển «không quan sát thấy» thành «không tồn tại» khi RBAC, capture filter, API server watch cache, offload hoặc vòng đời Pod làm dữ liệu không đầy đủ.

## 18. Bài tập tự đánh giá và đáp án

| Câu hỏi hoặc dữ kiện | Trả lời có căn cứ |
| --- | --- |
| Service selector có `app=orders,component=api`; Pod có `app=orders` nhưng thiếu `component` | **Không được selector chọn**, vì phải khớp cả hai labels |
| `Deployment.metadata.labels` có `component=api`, Pod template không có | Service có tự chọn theo Deployment label? **Không** |
| Pod nằm namespace `default`, Service namespace `shop`, labels giống nhau | Service selector `shop` có chọn Pod `default`? **Không** |
| Pod `Running` nhưng `Ready=False` | Có đảm bảo endpoint đủ điều kiện? **Không** |
| `Service.port=80`, `targetPort=8080` | Client gọi Service **:80**, backend **PodIP:8080** |
| `targetPort` không khai báo | Số backend target mặc định theo **Service port** trong trường hợp thông thường |
| `targetPort=http-api`, Pod named port `web-api` | Tên không khớp; kiểm EndpointSlice resolved port và Pod spec |
| Named port `http-api` là 8080 ở Pod cũ, 9080 ở Pod mới | **Có thể hợp lệ**, cần đọc các EndpointSlices/Pod listeners |
| Service port name `http` khác targetPort name `http-api` | **Bình thường**, chúng phục vụ hai vai trò |
| EndpointSlice `ports[].name=http, port=8080` | `http` là **Service port name**; `8080` là **backend port** |
| Pod khai báo `containerPort=8080` | Ứng dụng chắc listen port đó? **Không** |
| Service có nhiều ports nhưng không đặt tên riêng cho từng port | Cần kiểm yêu cầu **name duy nhất** của Service ports |
| Endpoints ở hai EndpointSlices, cùng label Service | Có thể là một Service có nhiều slices; phải đọc **tất cả** |
| EndpointSlice có `ready=true` | TCP chắc sẽ thành công? **Không**; còn socket/policy/route/dataplane |
| Endpoint có `ready=false,serving=true,terminating=true` | Có thể đang drain, **không mâu thuẫn** |
| `publishNotReadyAddresses=true` | Cần kiểm ngoại lệ readiness; không áp cách hiểu mặc định máy móc |
| ClusterIP Service DNS có A record nhưng không có ready endpoints | DNS vẫn có thể thành công; TCP không nhất thiết có backend |
| Headless Service có `clusterIP: None` | Không có VIP thông thường; DNS có thể trả endpoint addresses |
| ExternalName Service có `externalName` | Thường dùng DNS CNAME, không có Pod selector mặc định |
| Selectorless Service không có Pod được chọn | Có thể dùng EndpointSlices được quản lý thủ công/operator |
| NodePort có `port=80,targetPort=8080,nodePort=30080` | NodeIP:**30080** khác ServiceIP:**80** và PodIP:**8080** |
| Ingress backend port `8080`, Service chỉ có `port=80` | Ingress port reference có thể **sai**, vì 8080 chỉ là targetPort |
| `internalTrafficPolicy=Local`, node client không có local endpoint | Có thể không có backend eligible trên node đó |
| EndpointSlice `addressType=IPv6` | Không trộn IPv4 addresses vào cùng addressType |
| Một IPv4 endpoint Ready và IPv6 endpoint NotReady | IPv4 thành công không chứng minh IPv6 đã sẵn sàng |
| NetworkPolicy chặn ingress vào Pod Ready | Endpoint vẫn có thể ready; connectivity vẫn lỗi |
| `kubectl port-forward svc/orders` thành công | Không chứng minh Service VIP/kube-proxy/CNI path của client Pod |
| `kubectl get endpoints` không hiện đủ endpoints của Service lớn | Ưu tiên EndpointSlices; endpoints legacy có thể bị giới hạn dữ liệu |
| `kubectl get endpointslices` bị Forbidden | **RBAC**, không chứng minh không có slices |
| Pod app trả HTTP 503 nhưng TCP kết nối tốt | Đã tới một L7 component; chưa chắc là CNI/Service selector |

### Bài A — Tìm đúng Pod được chọn

**Đề:** Service `orders` namespace `shop` có selector `app=orders,role=api`. Bảng Pod:

| Pod | Namespace | Labels | Ready |
| --- | --- | --- | --- |
| `api-1` | shop | `app=orders,role=api` | True |
| `api-2` | shop | `app=orders,role=api,version=v2` | False |
| `worker-1` | shop | `app=orders,role=worker` | True |
| `api-3` | default | `app=orders,role=api` | True |

**Câu hỏi:** Service selector chọn những Pod nào? Endpoint nào có thể đủ điều kiện ready thông thường?

**Đáp án:** Selector chọn **`api-1` và `api-2`** vì cùng namespace và đủ labels; không chọn `worker-1` (role khác) hoặc `api-3` (namespace khác). Trong điều kiện thông thường, **`api-1`** có thể làm ready endpoint; `api-2` không Ready nên không được coi là backend ready bình thường. Còn phải đọc EndpointSlices và ngoại lệ `publishNotReadyAddresses` để xác nhận state hiện hành.

### Bài B — Tính đúng ba cổng khác nhau

**Đề:** Service `type: NodePort` có:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: http-api
    nodePort: 30080
    protocol: TCP
~~~

Pod `api-1` khai báo `name: http-api, containerPort: 8080` và app listen `0.0.0.0:8080`. Hãy ghi ba cặp IP:port tương ứng khi client dùng ClusterIP, NodePort và backend.

**Đáp án:** Client nội cluster gọi **Service ClusterIP:80**; client theo đường NodePort được cấu hình gọi **NodeIP:30080** khi policy/routing cho phép; backend nhận tại **PodIP:8080**. `http-api` là tên để resolve target port, không phải hostname hoặc service port.

### Bài C — Named port đổi trong rollout

**Đề:** Service `targetPort: web`, `port: 80`, `name: http`. Pod A khai báo port name `web` = 8080, Pod B khai báo `web` = 9080. Có thể tìm thấy `ports[].port: 8080` và `ports[].port: 9080` trong các EndpointSlices cùng Service không?

**Đáp án:** **Có thể**, vì named targetPort được resolve theo từng Pod. Để xác minh thật phải ghép `EndpointSlice.endpoints[].targetRef/addresses` với từng Pod IP, kiểm `ports[].name=http` là **Service port name** và app listen đúng cổng. Một khác biệt về số port không đủ kết luận lỗi.

### Bài D — Phân biệt no backend với policy drop

**Đề:** DNS trả ClusterIP; Service selector chọn đúng Pod, EndpointSlice có `ready=true` và backend `10.244.1.21:8080`. Pod app listen `0.0.0.0:8080`. Request từ namespace `reports` timeout, từ `shop` thành công. Có thể khẳng định selector sai không?

**Đáp án:** **Không**. Các bằng chứng hiện tại không ủng hộ selector mismatch. Ưu tiên kiểm NetworkPolicy ingress/egress giữa namespaces, CNI enforcement, source IP, route/return path và packet capture từ hai clients; kiểm node/trafficPolicy nếu khác node. Timeout không tự chỉ ra policy nào drop.

### Bài E — Headless và IP ảo

**Đề:** Service `orders-peers` khai báo `clusterIP: None` và có hai Ready endpoints. Client thấy DNS trả hai Pod IP, không có VIP. Kỹ sư đề nghị restart kube-proxy vì Service «thiếu ClusterIP».

**Đáp án:** `clusterIP: None` là **định nghĩa headless Service**, không phải trường bị mất. DNS thường trả các endpoint addresses theo cấu hình, và client/library chọn địa chỉ để kết nối. Cần kiểm endpoint readiness, port, DNS TTL/cache và client routing, không mặc định lỗi kube-proxy.

### Bài F — Node Local traffic policy

**Đề:** `orders` có `internalTrafficPolicy: Local`. EndpointSlice chứa hai Ready endpoints trên worker-1 và worker-2; client chạy trên worker-3 và không kết nối được. Selector/ports đều đúng.

**Đáp án:** Trên worker-3 có thể **không có endpoint local eligible** theo Local policy. Kiểm Pod nodeName, Service policy, actual routing/proxy và deployment placement; traffic từ worker-1/worker-2 thành công không phủ nhận lỗi tại worker-3. Không tự đổi traffic policy khi chưa xét mục tiêu topology.

### Bài G — Port-forward đánh lừa kết luận

**Đề:** `kubectl port-forward service/orders 18080:80` cho phép kiểm một Pod và `curl localhost:18080` trả 200. Trong cluster, Pod client gọi Service ClusterIP:80 vẫn timeout. Từ kết quả port-forward, có thể khẳng định Kubernetes Service data plane đã khỏe không?

**Đáp án:** **Không**. Port-forward sử dụng đường debug qua Kubernetes API/kubelet tới một Pod được chọn, không nhất thiết qua VIP/Service proxy/NetworkPolicy path của client thực. Cần kiểm selector/EndpointSlices, Service VIP dataplane, CNI/policies và packet từ đúng client namespace.

### Bài H — Đọc conditions khi terminating

**Đề:** Một endpoint ghi `ready=false,serving=true,terminating=true`; một endpoint khác `ready=true,serving=true,terminating=false`. Người học chỉ nhìn `serving=true` của cả hai và kết luận mọi proxy sẽ cân bằng tải 50/50.

**Đáp án:** Không có cơ sở. Ready/serving/terminating cùng nhau phản ánh quá trình draining; proxy còn xét traffic policy, availability, version và route. Endpoint terminating không nhất thiết được chọn cho traffic mới như endpoint active. Cần xem **hành vi dataplane thực**, số connections và rollout timing.

## 19. Mẫu biên bản điều tra Service/EndpointSlice có thể kiểm toán

Một bản báo cáo tốt phải cho phép người tiếp nhận biết **đã quan sát lúc nào, từ cluster/namespace nào và kết luận phụ thuộc vào điều kiện gì**. Kubernetes là hệ thống động: rollout, autoscaling, rescheduling và EndpointSlice controller có thể đổi backend nhanh hơn chu kỳ bạn chụp YAML.

### 19.1. Mẫu ghi chép

~~~text
Mã incident, người điều tra, thời gian và múi giờ:
Triệu chứng nguyên văn (DNS/connection refused/timeout/TLS/HTTP/gRPC):
Client: cluster/context, namespace, Pod name+UID, node, PodIP:
URL/FQDN/IP/port/protocol client thực gọi; HTTP Host/SNI nếu có:
Service: namespace/name, UID, type, ClusterIP/ClusterIPs, ipFamilies:
Service selector nguyên văn; Pod labels từng backend được chọn:
Pod được chọn thiếu/thừa hay đúng tập? Namespace có đúng không?
Service ports: name, protocol, port, targetPort, nodePort (nếu có):
Pod declared ports: container, name, containerPort, protocol:
Actual listener: PodIP/0.0.0.0/127.0.0.1, port, protocol:
EndpointSlice list: tất cả names, service-name label, managed-by:
Mỗi slice: addressType, ports(name/port/protocol), addresses, targetRef:
Mỗi endpoint: Pod UID/IP, nodeName, zone, ready/serving/terminating:
Pod phase, Ready condition, readiness probe/lifecycle events:
Service publishNotReadyAddresses, sessionAffinity, traffic policies:
Node locality, topology hints, address family IPv4/IPv6 liên quan:
Ingress/HTTPRoute/NodePort/LoadBalancer backend Service port reference:
NetworkPolicy ingress/egress, CNI/plugin/dataplane nếu biết:
DNS query/answer nhìn từ đúng client namespace:
TCP SYN/SYN-ACK/RST/ACK hoặc UDP/QUIC packet evidence:
TLS ClientHello/SNI/cert SAN/CA và HTTP/gRPC request log khi liên quan:
Thời gian snapshot từng object, rollout/recreate/EndpointSlice changes:
Nguyên nhân được chứng minh (trích field/log/packet và timestamp):
Những giả thuyết chưa loại trừ, dữ liệu thiếu/RBAC/capture limitations:
Phép kiểm tiếp theo được phép, rủi ro và owner:
Thay đổi đã được phê duyệt, rollback và mốc triển khai:
Sau sửa: selector target Pod, EndpointSlice readiness, DNS/TCP/TLS/HTTP:
Mức độ lỗi/p95/p99 trước-sau với cùng nguồn client/khối lượng tải:
~~~

### 19.2. Bảng đối chiếu tối thiểu một endpoint

| Điểm đối chiếu | Dữ liệu giả định | Nguồn bằng chứng |
| --- | --- | --- |
| Service identity | `shop/orders`, UID `S1` | `kubectl get svc orders -o yaml` |
| Service selector | `app=orders,component=api` | `Service.spec.selector` |
| Service port | `name=http, port=80, targetPort=http-api, TCP` | `Service.spec.ports[]` |
| Pod được chọn | `orders-api-abc`, labels khớp, PodIP `10.244.1.21` | Pod metadata/status |
| Named port | `http-api → 8080/TCP` | Pod `spec.containers[].ports[]` |
| EndpointSlice | `orders-abcde`, `addressType=IPv4` | Slice YAML, đúng label Service |
| Slice port | `name=http, port=8080, protocol=TCP` | Slice `ports[]` |
| Endpoint | `10.244.1.21`, `targetRef=Pod/orders-api-abc` | Slice `endpoints[]` |
| Conditions | `ready=true,serving=true,terminating=false` | Slice `endpoints[].conditions` |
| Listener | `0.0.0.0:8080 LISTEN` | `ss`/app metrics trong đúng Pod namespace |
| Client DNS | `orders.shop.svc → 10.96.40.15` | DNS query từ client Pod |
| TCP/HTTP probe | TCP established; HTTP status tùy app | Client trace và backend log |

**Dữ liệu này chứng minh chuỗi mapping hợp lý**, chứ không đủ tự khẳng định mỗi request đều thành công. Cần xem NetworkPolicy, traffic locality, phiên bản dataplane, TCP return path và application outcome trong khoảng lỗi thực.

### 19.3. Mẫu timeline khi rollout gây lỗi không liên tục

| Thời điểm (giả định) | Sự kiện | Dữ liệu nên ghi |
| --- | --- | --- |
| **10:00:00** | Deployment v2 bắt đầu rollout | revision/image, new Pod labels |
| **10:00:10** | Pod mới có IP và `Running` | Pod UID/IP, Ready=False, named ports |
| **10:00:15** | Readiness chuyển True | Probe/log và thời điểm Pod Ready |
| **10:00:16** | EndpointSlice thêm Pod mới | slice name, ready, port resolved |
| **10:00:18** | Client ghi request timeout | URL, source Pod/node, request ID, TCP SYN, backend thực |
| **10:00:25** | Một Pod cũ terminating | `ready=false,serving=true,terminating=true`, drain logs |
| **10:00:40** | Lỗi hết xuất hiện | Đối chiếu p95/p99, retries, tất cả slices |

Nếu client và node control-plane có đồng hồ lệch nhau, phải ghi time zone, clock status hoặc giới hạn khả năng tính chênh. **Không quy root cause từ việc Pod Ready lúc 10:00:15 và request lỗi lúc 10:00:18** nếu chưa biết packet thực tới backend nào và dataplane đã cập nhật vào lúc đó chưa.

### 19.4. Những điều cần xác nhận trước khi báo hoàn tất

1. Service selector chọn đúng **tập Pod theo thiết kế**, không thừa worker/test Pod và không thiếu Pod hợp lệ.
2. `Service.port`/`targetPort` và named container ports tương ứng đúng với từng **EndpointSlice port group**.
3. Endpoint addresses, targetRefs, family và ready/serving/terminating phù hợp Pod lifecycle trong cửa sổ cần xử lý.
4. Node locality/traffic policies, NetworkPolicy và CNI datatplane không còn chặn đường request thực.
5. DNS Service, TCP handshake, TLS hostname/CA nếu có, HTTP/gRPC status và request logs được kiểm **từ cùng nguồn client đã gặp lỗi**.
6. Sau thay đổi, lỗi đã giảm/hết trên **tất cả backend versions/port groups**, không chỉ một Pod được port-forward.
7. Biên bản nêu rõ những phần chưa đo hoặc không có quyền xem; không gọi «PASS end-to-end» nếu mới kiểm control-plane YAML.

## 20. Ghi nhớ

**Đọc Service không dừng ở ClusterIP và selector.** Đầu tiên phải xác định `spec.selector` có chọn đúng **Pod labels trong cùng namespace** hay không; sau đó so **`Service.spec.ports[].name/port/targetPort/protocol`** với **Pod container named ports và listener thực tế**. `port: 80` là cổng client gọi trên Service; `targetPort` xác định cổng ở backend, có thể dạng số hoặc tên. Một Pod `Running` hay một khai báo `containerPort` **không tự bảo đảm TCP/HTTP sẵn sàng**.

**EndpointSlice là mắt xích để chứng minh backend nào được Service controller công bố.** Một Service có thể có **nhiều slices** do port groups/rollout/họ IP. `EndpointSlice.ports[].name` thường khớp **Service port name**, còn `EndpointSlice.ports[].port` là **số cổng backend đã resolve**. `endpoints[].addresses/targetRef` và `ready/serving/terminating` phải được đọc **cùng Pod UID/IP, readiness và lifecycle**; không suy chỉ từ một slice hoặc một số endpoint toàn cluster.

**DNS trả ClusterIP không chứng minh có backend ready; EndpointSlice ready không chứng minh packet được phép đi qua.** Headless/ExternalName/selectorless Service có semantics khác ClusterIP thông thường; NodePort và Ingress tham chiếu các cổng khác backend targetPort; `internalTrafficPolicy: Local`, dual-stack, CNI/NetworkPolicy, TLS và sidecar có thể khiến hai clients cùng gọi một tên nhưng nhận kết quả khác nhau.

Quy trình đáng tin cậy là **xác nhận cluster/namespace/client URL → Service selector → Pod labels/readiness → Service port/name/targetPort → toàn bộ EndpointSlices/conditions → listener thật và route/policy theo node → packet TCP/UDP → TLS/HTTP/gRPC logs → phản chứng và kiểm sau xử lý**. Chỉ sửa selector, targetPort, readiness probe, traffic policy hoặc NetworkPolicy khi đã chứng minh điểm sai và có phương án thay đổi được phê duyệt; **không thay cấu hình mạng theo phỏng đoán**.
