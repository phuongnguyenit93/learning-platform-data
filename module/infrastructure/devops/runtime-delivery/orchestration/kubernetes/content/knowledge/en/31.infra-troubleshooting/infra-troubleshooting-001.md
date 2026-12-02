# Service không có endpoint do selector, readiness hoặc cổng cấu hình sai

## Mục tiêu

Trong Kubernetes, **Service** cung cấp địa chỉ truy cập ổn định cho nhóm Pod, còn **EndpointSlice** mô tả các backend mà Service có thể sử dụng. Khi ứng dụng truy cập Service bị timeout, nhận `Connection refused` hoặc dashboard hiển thị `Endpoints: <none>`, cần xác định rõ lỗi đến từ đâu trước khi thay đổi cấu hình.

Bài học thuộc chương **Chẩn đoán hạ tầng**, gắn với mục tiêu triển khai, giám sát và khắc phục sự cố workload Kubernetes theo nguyên tắc trạng thái mong muốn và vận hành an toàn. Sau bài này, bạn có thể:

- Lần theo **Service → selector → Pod → readiness → EndpointSlice → cổng ứng dụng**.
- Phân biệt Service không chọn được Pod, Pod được chọn nhưng chưa Ready, và Service chọn đúng Pod nhưng gửi tới sai cổng.
- Sử dụng `kubectl get`, `describe`, `jsonpath`, log và kiểm thử kết nối từ trong cluster để kiểm chứng từng giả thuyết.
- Đọc thông tin `ready`, `serving`, `terminating` của EndpointSlice, không chỉ nhìn một cột `ENDPOINTS`.
- Khắc phục tại manifest nguồn/controller phù hợp, xác minh đường đi thực tế và hạn chế thay đổi rủi ro.

## 1. Service, EndpointSlice và Pod liên hệ với nhau như thế nào?

Với Service có `spec.selector`, Kubernetes tìm **Pod cùng namespace** có labels khớp selector, sau đó thành phần quản lý EndpointSlice tạo/cập nhật EndpointSlice của Service. Trạng thái readiness và cấu hình cổng ảnh hưởng tới các endpoint được công bố và việc định tuyến đến chúng.

```mermaid
flowchart LR
    U["Client trong cluster"] --> S["Service: demo-svc<br/>ClusterIP:8080"]
    S --> E["EndpointSlice<br/>địa chỉ, cổng, conditions"]
    E --> P1["Pod A<br/>app=demo, Ready=True"]
    E -. "not ready: không phục vụ traffic thông thường" .-> P2["Pod B<br/>app=demo, Ready=False"]
    P1 --> C1["Container / tiến trình<br/>nghe cổng 80"]
```

Cần phân biệt các thành phần:

| Thành phần | Nhiệm vụ | Trường cần kiểm tra |
| --- | --- | --- |
| Service | Địa chỉ và cổng truy cập ổn định; chọn Pod khi có selector | `spec.selector`, `spec.ports`, `spec.type` |
| Pod | Mang nhãn và trạng thái sẵn sàng của workload | `metadata.labels`, `status.conditions`, `status.containerStatuses` |
| EndpointSlice | Đại diện các endpoint và cổng backend cho Service | `metadata.labels["kubernetes.io/service-name"]`, `endpoints[].addresses`, `endpoints[].conditions`, `ports[]` |
| Container | Chạy ứng dụng và khai báo cổng có tên (nếu dùng) | `spec.containers[].ports`, readiness probe, log |
| Ứng dụng | Thực sự mở socket/lắng nghe và trả lời request | Địa chỉ bind, cổng, HTTP path, log, health check |

**Điểm dễ nhầm:** sai số `targetPort` thường **không làm Pod biến mất khỏi EndpointSlice**. Một Service vẫn có địa chỉ endpoint đã Ready nhưng gửi lưu lượng tới một cổng không có ứng dụng lắng nghe, gây lỗi kết nối. Nếu dùng **targetPort dạng tên** không khớp tên cổng khai báo trên Pod, cơ chế phân giải cổng có thể không tạo ra backend port hợp lệ cho Service. Vì vậy phải kiểm tra **địa chỉ, condition và cổng của EndpointSlice** thay vì gom mọi triệu chứng vào “không có endpoint”.

Một số ngoại lệ cần nhận biết:

- Service **không có selector** không tự động tạo EndpointSlice từ Pod; endpoint có thể được quản lý thủ công hoặc bởi controller khác.
- Service `type: ExternalName` trả về CNAME DNS cho tên ngoài, không hoạt động như Service chọn Pod thông thường.
- Headless Service (`clusterIP: None`) không có virtual IP ClusterIP nhưng vẫn có thể dùng EndpointSlice để công bố địa chỉ backend.
- EndpointSlice có thể chứa endpoint `ready=false`. Điều đó **không có nghĩa** Service có backend sẵn sàng nhận traffic thông thường.

## 2. Khoanh vùng triệu chứng trước khi sửa

Các thông báo thường được trộn lẫn trong thực tế:

| Triệu chứng | Bằng chứng cần thu thập | Giả thuyết ban đầu |
| --- | --- | --- |
| `kubectl describe service` hiển thị `Endpoints: <none>` | Kiểm tra selector, Pod labels, readiness, EndpointSlice | Không có Pod khớp hoặc không có endpoint được coi là sẵn sàng |
| Không có EndpointSlice nào cho Service | Kiểm tra loại Service, selector và namespace | Không có Pod được chọn, Service không có selector hoặc controller chưa hội tụ |
| EndpointSlice có địa chỉ nhưng `ready=false` | Pod conditions, probe, container state | Pod được chọn nhưng chưa sẵn sàng |
| EndpointSlice có `ready=true` nhưng HTTP lỗi | `Service.port/targetPort`, EndpointSlice ports, socket của ứng dụng | Sai cổng, sai protocol hoặc lỗi ứng dụng/mạng |
| DNS không phân giải tên Service | DNS, namespace/FQDN, Service tồn tại không | Lỗi tên, namespace hoặc CoreDNS |
| Chỉ một số client/Node kết nối lỗi | NetworkPolicy, traffic policy, dataplane | Định tuyến, policy hoặc giới hạn theo Node |

Trước tiên xác nhận context và namespace:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace
kubectl get service -n shop
kubectl get pods -n shop -o wide
```

Trong các ví dụ, `shop` là namespace minh họa; `orders-svc` là Service và `app=orders` là nhãn giả định. Thay bằng tên và selector thực tế của hệ thống.

### Một chuỗi lệnh chẩn đoán tối thiểu

```bash
# 1. Service có tồn tại? selector và ports là gì?
kubectl get service orders-svc -n shop -o yaml
kubectl describe service orders-svc -n shop

# 2. EndpointSlice gắn với Service gồm những gì?
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc -o wide

# 3. Pod nào khớp selector?
kubectl get pods -n shop -l app=orders --show-labels -o wide

# 4. Vì sao Pod chưa Ready?
kubectl describe pod <pod-name> -n shop
```

**Không lấy nhãn `app=orders` làm mặc định.** Hãy kiểm tra `.spec.selector` thực tế từ Service; selector có thể gồm nhiều cặp khóa/giá trị. Trong môi trường có nhiều namespace, Service chọn Pod **trong chính namespace của Service**, không chọn Pod ở namespace khác chỉ vì nhãn giống nhau.

Khi đọc dữ liệu qua `kubectl`, quyền RBAC có thể chỉ cho xem một số resource. Kiểm tra khả năng truy cập khi gặp `Forbidden`:

```bash
kubectl auth can-i get services -n shop
kubectl auth can-i list pods -n shop
kubectl auth can-i list endpointslices.discovery.k8s.io -n shop
```

## 3. Nhánh A — Service selector không khớp nhãn Pod

### 3.1. Xác nhận nhãn hai phía

Ví dụ Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-svc
  namespace: shop
spec:
  selector:
    app: orders-api
    tier: backend
  ports:
    - name: http
      port: 80
      targetPort: http
```

Pod đang chạy có nhãn:

```yaml
metadata:
  labels:
    app: orders
    tier: backend
```

Service yêu cầu **đồng thời** `app=orders-api` và `tier=backend`, nhưng Pod mang `app=orders`. Không Pod nào thỏa điều kiện nên Service không có backend được chọn từ Pod này.

Xem selector và labels:

```bash
kubectl get service orders-svc -n shop \
  -o jsonpath='{.spec.selector}{"\n"}'

kubectl get pods -n shop --show-labels

# Với selector ví dụ ở trên
kubectl get pods -n shop -l app=orders-api,tier=backend -o wide
```

Nếu selector không khớp, lệnh lọc Pod trả về danh sách trống, trong khi `kubectl get pods -n shop` vẫn có thể thấy các Pod chạy bình thường.

### 3.2. Kiểm tra chủ sở hữu nhãn trước khi sửa

Labels của Pod được tạo từ `spec.template.metadata.labels` của Deployment/StatefulSet/DaemonSet/Job. Nếu controller tạo Pod, thay đổi trực tiếp Pod có thể không tồn tại lâu dài.

```bash
kubectl get deployments -n shop --show-labels
kubectl get deployment <deployment-name> -n shop -o yaml
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}{"/"}{.name}{"\n"}{end}'
```

Chọn phương án sửa có chủ đích: cập nhật selector Service để trỏ đúng nhóm Pod mong muốn, hoặc sửa Pod template/labels của controller nếu chính nhãn workload bị sai. Luôn xác nhận sửa selector không vô tình đưa Pod của workload khác vào Service.

**Lưu ý:** Service selector không thể chọn Pod xuyên namespace. Nếu ứng dụng cần gọi Service ở namespace khác, dùng tên DNS đầy đủ của Service đích (nếu được cho phép), ví dụ `orders-svc.shop.svc.cluster.local`, thay vì cố tạo selector liên namespace.

## 4. Nhánh B — Pod được chọn nhưng chưa Ready

Sau khi selector khớp, vẫn có thể xảy ra tình huống Pod được công bố trong EndpointSlice với `conditions.ready=false`; Service thông thường không nên đưa traffic tới endpoint chưa sẵn sàng.

### 4.1. Kiểm tra readiness của Pod

```bash
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod <pod-name> -n shop

kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" "}{.reason}{" "}{.message}{"\n"}{end}'
```

Một Pod `Running` **chưa chắc** `Ready=True`. Các condition đáng chú ý gồm `Ready`, `ContainersReady`, `Initialized` và `PodScheduled`. Khi `Ready=False`, hãy kiểm tra reason/message và sự kiện trong `describe pod`.

Các nguyên nhân thường gặp:

| Tình huống | Dấu hiệu | Bước kiểm tra |
| --- | --- | --- |
| Readiness probe dùng sai path/port | Event `Unhealthy`, probe thất bại | `readinessProbe.httpGet` hoặc `tcpSocket`, port ứng dụng |
| Ứng dụng chưa khởi tạo xong | Pod chạy nhưng `Ready=False` trong thời gian đầu | Startup time, dependency, log ứng dụng |
| Container khởi động lại liên tục | `CrashLoopBackOff`, `Restart Count` tăng | `kubectl logs --previous`, `Last State`, exit code |
| Cấu hình hoặc Secret thiếu | `CreateContainerConfigError`, lỗi khởi động | ConfigMap/Secret ref, env/volume, Event |
| Custom readiness gate chưa đạt | `Ready=False` dù container có thể đã sẵn sàng | `spec.readinessGates` và Pod conditions |
| Pod đang terminating | EndpointSlice có thể `terminating=true`, `ready=false` | Deletion timestamp, rollout, `serving` |

Lấy log container cụ thể khi cần:

```bash
kubectl logs <pod-name> -n shop -c app --tail=100 --timestamps=true

# Khi container đã restart và log phiên trước còn được lưu
kubectl logs <pod-name> -n shop -c app \
  --previous --tail=100 --timestamps=true
```

Nếu Pod có sidecar, hãy dùng `-c` để chọn đúng container; log ứng dụng và log proxy có thể phản ánh nguyên nhân khác nhau.

### 4.2. EndpointSlice cho biết readiness như thế nào?

EndpointSlice được lọc theo label `kubernetes.io/service-name`. Có thể xem đầy đủ:

```bash
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc -o yaml
```

Ví dụ rút gọn:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  labels:
    kubernetes.io/service-name: orders-svc
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.42.1.19
    conditions:
      ready: false
      serving: false
      terminating: false
```

Trong ví dụ, địa chỉ backend **có tồn tại** nhưng Pod chưa sẵn sàng. Đừng coi `addresses` không rỗng là kết nối chắc chắn thành công.

Ý nghĩa thường dùng của các condition EndpointSlice:

- `ready`: endpoint có sẵn sàng nhận traffic thông thường hay không. Giá trị có thể bị ảnh hưởng bởi trạng thái terminating và một số tùy chọn Service.
- `serving`: giúp diễn đạt trạng thái sẵn sàng phục vụ kể cả khi endpoint đang kết thúc; đặc biệt hữu ích khi xét traffic draining.
- `terminating`: endpoint đang thuộc Pod trong quá trình termination hay không.

Trường condition có thể không được ghi đầy đủ trong mọi object/version; giá trị bỏ trống có ngữ nghĩa mặc định theo API. Khi Service bật `spec.publishNotReadyAddresses`, readiness trên EndpointSlice có cách diễn giải đặc biệt và có thể được công bố là ready dù Pod không thỏa readiness probe. Không bật tùy chọn này như cách “chữa nhanh” cho probe lỗi; nó có thể gửi traffic tới ứng dụng thực sự chưa sẵn sàng.

Để xem nhanh endpoint, cổng và điều kiện mà không đọc toàn bộ YAML:

```bash
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc \
  -o jsonpath='{range .items[*]}{"SLICE "}{.metadata.name}{"\n"}{range .ports[*]}{"  port="}{.port}{" name="}{.name}{" protocol="}{.protocol}{"\n"}{end}{range .endpoints[*]}{"  addresses="}{.addresses}{" ready="}{.conditions.ready}{" serving="}{.conditions.serving}{" terminating="}{.conditions.terminating}{"\n"}{end}{end}'
```

Khi một Service có nhiều EndpointSlice, phải xét **tất cả** Slice của nó. Không tự giả định chỉ một EndpointSlice hoặc một endpoint.

## 5. Nhánh C — Sai cổng Service hoặc cổng ứng dụng

Ngay cả khi selector khớp và Pod Ready, request vẫn có thể thất bại nếu cấu hình cổng không trùng với socket ứng dụng đang nghe.

### 5.1. Phân biệt các loại cổng

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-svc
  namespace: shop
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: web
      protocol: TCP
```

Pod được chọn:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-example
  namespace: shop
  labels:
    app: orders-api
spec:
  containers:
    - name: app
      image: nginx:stable-alpine
      ports:
        - name: web
          containerPort: 80
          protocol: TCP
```

| Trường | Ý nghĩa |
| --- | --- |
| `Service.spec.ports[].port` | Cổng client dùng trên địa chỉ Service, ví dụ `orders-svc:80` |
| `Service.spec.ports[].targetPort` | Cổng đích của Pod; có thể là **số** (`8080`) hoặc **tên** (`web`) |
| `Pod.spec.containers[].ports[].name` | Tên cổng để `targetPort` dạng tên phân giải |
| `Pod.spec.containers[].ports[].containerPort` | Khai báo số cổng container; không tự mở socket |
| `Service.spec.ports[].nodePort` | Cổng trên Node cho kiểu Service phù hợp, không thay thế `targetPort` |

Với `targetPort: web`, tên `web` phải được khai báo phù hợp trên Pod được chọn. Với `targetPort: 8080` dạng **số**, Kubernetes không bắt buộc khai báo `containerPort: 8080` trong Pod spec; tuy nhiên **ứng dụng vẫn phải thực sự lắng nghe trên 8080**.

### 5.2. Kiểm tra ba lớp cổng

```bash
# Cổng Service, protocol, targetPort
kubectl get service orders-svc -n shop -o yaml

# Cổng container được khai báo trong Pod
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\n"}{range .ports[*]}{"  "}{.name}{":"}{.containerPort}{"/"}{.protocol}{"\n"}{end}{end}'

# Cổng backend thực tế EndpointSlice công bố
kubectl get endpointslices -n shop \
  -l kubernetes.io/service-name=orders-svc -o yaml
```

Khi `targetPort` là tên bị gõ sai, EndpointSlice controller có thể không giải được backend port tương ứng từ Pod; cần xem trường `ports` của EndpointSlice và tình trạng endpoint thực tế. Khi `targetPort` là số sai, EndpointSlice vẫn có thể có địa chỉ `ready=true` và cổng sai; kết nối sẽ không thành công nếu ứng dụng không lắng nghe ở đó.

Kiểm chứng ứng dụng bằng log hoặc kiểm thử trực tiếp tới Pod trong phạm vi được phép, rồi so sánh với truy cập qua Service. Lưu ý lỗi kết nối còn có thể do HTTP/HTTPS dùng sai protocol, ứng dụng chỉ bind `127.0.0.1` bên trong container, NetworkPolicy, sidecar proxy hoặc dataplane; không quy tất cả về `targetPort` nếu bằng chứng chưa đủ.

**Ví dụ phân biệt:**

| Dữ liệu quan sát | Ý nghĩa |
| --- | --- |
| Service `port: 80`, `targetPort: 8081`; Pod Ready, tiến trình nghe `8080` | Endpoint có thể vẫn ready; kết nối `service:80` sẽ được gửi tới `pod:8081` và lỗi |
| Service `targetPort: http`; Pod chỉ khai báo cổng tên `web` | Không khớp tên; phân giải named targetPort có vấn đề |
| Service `port: 8080`, `targetPort: web`; Pod khai báo `web:80` và nginx nghe `80` | Cấu hình hợp lệ: client dùng Service port `8080` để đến Pod port `80` |

## 6. Quy trình điều tra từng bước

```mermaid
flowchart TD
    A["Service trả lỗi / báo không có endpoint"] --> B["Xác nhận context, namespace,<br/>Service type, selector, ports"]
    B --> C{"Service có selector?"}
    C -- "Không" --> C0["Kiểm tra ExternalName hoặc<br/>EndpointSlice do hệ thống khác quản lý"]
    C -- "Có" --> D{"Có Pod khớp<br/>tất cả nhãn?"}
    D -- "Không" --> E["Sửa selector / Pod template<br/>đúng workload"]
    D -- "Có" --> F{"Pod Ready<br/>và không terminating?"}
    F -- "Không" --> G["Kiểm tra conditions,<br/>probes, Events, logs"]
    F -- "Có" --> H["Kiểm tra EndpointSlice<br/>addresses / ports / conditions"]
    H --> I{"Port đích và protocol<br/>khớp ứng dụng?"}
    I -- "Không" --> J["Sửa targetPort, tên cổng<br/>hoặc cấu hình ứng dụng"]
    I -- "Có" --> K["Kiểm tra DNS, test nội cluster,<br/>NetworkPolicy, dataplane"]
    E --> V["Quan sát hội tụ rồi test lại"]
    G --> V
    J --> V
    K --> V
```

Trình tự thực hành:

1. **Định danh:** ghi Service, namespace, cluster context, địa chỉ/cổng mà client dùng, thời điểm lỗi.
2. **Kiểm tra selector:** liệt kê Pod đúng selector; so sánh nhãn trên Pod/controller.
3. **Kiểm tra readiness:** nếu có Pod khớp, xem `Ready`, Events, probes, container state và log.
4. **Kiểm tra EndpointSlice:** tìm theo `kubernetes.io/service-name`; xem địa chỉ, `ready`/`serving`/`terminating` và `ports`.
5. **Kiểm tra cổng:** đối chiếu `port`, `targetPort`, tên container port, protocol và cổng ứng dụng đang nghe.
6. **Kiểm tra kết nối:** so sánh gọi trực tiếp Pod (khi phù hợp) với gọi Service; từ đó khoanh vùng ứng dụng, Service/dataplane và DNS.
7. **Sửa tại nguồn:** cập nhật manifest/controller hoặc nguồn cấu hình được tổ chức quản lý; chờ controller cập nhật EndpointSlice.
8. **Xác minh:** Pod Ready, EndpointSlice có backend phù hợp và request từ client thành công; theo dõi sau khi sửa.

Khi điều tra trên production, ưu tiên các lệnh đọc; ghi lại kết quả trước thay đổi. Không dùng `publishNotReadyAddresses` hay mở toàn bộ NetworkPolicy chỉ để làm triệu chứng biến mất.

## 7. Bài thực hành: tái hiện cả ba tình huống

Lab tạo Deployment Nginx và hai Service trong namespace `service-debug-lab`. Nó tái hiện **selector sai**, **Pod chưa Ready** và **targetPort sai** theo các bước có thể kiểm tra độc lập. Chỉ chạy trên cluster học tập được phép tạo tài nguyên.

### 7.1. Tạo tài nguyên

```bash
kubectl create namespace service-debug-lab
```

Lưu nội dung sau thành `service-debug-lab.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: service-debug-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-web
  template:
    metadata:
      labels:
        app: demo-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          env:
            - name: READY
              value: "no"
          readinessProbe:
            exec:
              command:
                - /bin/sh
                - -c
                - 'test "$READY" = "yes"'
            initialDelaySeconds: 2
            periodSeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-svc
  namespace: service-debug-lab
spec:
  selector:
    app: does-not-match
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Service
metadata:
  name: demo-svc-bad-port
  namespace: service-debug-lab
spec:
  selector:
    app: demo-web
  ports:
    - name: http
      port: 8080
      targetPort: 8081
      protocol: TCP
```

`demo-svc` ban đầu có selector sai, trong khi `demo-svc-bad-port` chọn đúng Pod nhưng cấu hình cổng đích sai. Biến `READY=no` khiến readiness probe thất bại, dù tiến trình Nginx đang chạy.

```bash
kubectl apply -f service-debug-lab.yaml

kubectl get deployment -n service-debug-lab
kubectl get pods -n service-debug-lab --show-labels
kubectl get service -n service-debug-lab
```

### 7.2. Tình huống 1 — Không có Pod nào khớp selector

```bash
kubectl describe service demo-svc -n service-debug-lab

kubectl get pods -n service-debug-lab \
  -l app=does-not-match

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Dự kiến: bộ lọc `app=does-not-match` không trả về Pod, và `demo-svc` không có backend được chọn. Sửa **chỉ trong namespace lab**:

```bash
kubectl set selector service/demo-svc \
  -n service-debug-lab app=demo-web
```

Sau khi sửa, Service bắt đầu chọn Pod `demo-web`. Tuy nhiên, Pod vẫn chưa Ready nên không nên kết luận traffic đã phục hồi. Trong hệ thống quản lý khai báo như GitOps, cần đồng bộ sửa đổi này về manifest nguồn; nếu áp dụng lại file lab nguyên bản, selector sai có thể được đưa trở lại.

### 7.3. Tình huống 2 — Selector đúng nhưng readiness sai

```bash
kubectl get pods -n service-debug-lab \
  -l app=demo-web -o wide

kubectl describe deployment demo-web -n service-debug-lab

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Dự kiến: Pod có nhãn khớp, container Nginx chạy, nhưng Pod `Ready=False` vì readiness probe kiểm tra biến `READY`. EndpointSlice có thể chứa địa chỉ Pod với `ready=false`; một số giao diện hiển thị danh sách backend sẵn sàng là rỗng.

Sửa nguyên nhân tại **Deployment template**:

```bash
kubectl set env deployment/demo-web \
  -n service-debug-lab READY=yes

kubectl rollout status deployment/demo-web \
  -n service-debug-lab --timeout=180s

kubectl get pods -n service-debug-lab -l app=demo-web

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc -o yaml
```

Khi Deployment mới đạt readiness, EndpointSlice của `demo-svc` sẽ phản ánh endpoint sẵn sàng (đợi controller hội tụ nếu vừa cập nhật). Nginx nghe cổng 80, và Service `demo-svc` chuyển từ port 8080 tới named targetPort `http`, tức container port 80.

### 7.4. Tình huống 3 — Endpoint ready nhưng Service trỏ sai targetPort

Sau khi Pod Ready, xem Service thứ hai:

```bash
kubectl get service demo-svc-bad-port \
  -n service-debug-lab -o yaml

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc-bad-port -o yaml
```

Dự kiến: Service `demo-svc-bad-port` có selector đúng và endpoint Ready, nhưng `targetPort: 8081` trong khi Nginx đang nghe cổng `80`. EndpointSlice có thể hiển thị port `8081`. Đây là ví dụ cho thấy **endpoint không trống chưa chắc kết nối được**.

Kiểm tra từ Pod client tạm trong cùng namespace, dùng BusyBox có `wget`:

```bash
# Đường đi đúng: Service 8080 -> Pod 80
kubectl run netcheck-ok -n service-debug-lab \
  --rm -i --restart=Never --image=busybox:1.36 -- \
  wget -qO- -T 5 http://demo-svc:8080/

# Đường đi sai: Service 8080 -> Pod 8081
# Lệnh này được kỳ vọng báo lỗi kết nối
kubectl run netcheck-bad -n service-debug-lab \
  --rm -i --restart=Never --image=busybox:1.36 -- \
  wget -qO- -T 5 http://demo-svc-bad-port:8080/
```

Nếu cơ chế DNS của cluster khác thường hoặc lệnh cần tải image chưa sẵn, hãy kiểm tra Pod client và Event trước khi kết luận lỗi nằm ở Service. Không nên dùng sự thất bại của Pod chẩn đoán chưa chạy để suy ra lỗi cổng.

Để sửa Service sai, cập nhật manifest khai báo của `demo-svc-bad-port` thành:

```yaml
spec:
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Ví dụ trong lab có thể chỉnh trực tiếp Service bằng:

```bash
kubectl edit service demo-svc-bad-port -n service-debug-lab
```

Thay duy nhất `targetPort: 8081` thành `targetPort: http`, lưu rồi kiểm tra EndpointSlice và chạy lại client test. Trong môi trường dùng GitOps/Helm, sửa **nguồn cấu hình được quản lý** để tránh bị hệ thống reconcile trả về giá trị sai.

### 7.5. Kiểm chứng và dọn dẹp

```bash
kubectl get pods -n service-debug-lab -o wide
kubectl get service -n service-debug-lab

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc

kubectl get endpointslices -n service-debug-lab \
  -l kubernetes.io/service-name=demo-svc-bad-port
```

Kết quả mong muốn sau sửa: Service chọn đúng Pod, Pod Ready và cả hai Service có backend port hợp lệ. Kiểm thử HTTP từ Pod client cần thành công.

Dọn dẹp các tài nguyên lab đã tạo:

```bash
kubectl delete deployment demo-web -n service-debug-lab
kubectl delete service demo-svc demo-svc-bad-port -n service-debug-lab
kubectl delete namespace service-debug-lab
```

Chỉ xóa namespace khi chính bạn đã tạo namespace đó cho bài lab và nó không chứa tài nguyên cần giữ.

## 8. Chẩn đoán thêm khi endpoint có vẻ đúng nhưng ứng dụng vẫn lỗi

Nếu selector khớp, Pod `Ready=True` và EndpointSlice có cổng hợp lệ, kiểm tra theo từng lớp để giảm phạm vi giả thuyết:

| Quan sát | Hướng điều tra |
| --- | --- |
| Tên Service không phân giải | Kiểm tra namespace, tên FQDN và CoreDNS; `<svc>.<ns>.svc.cluster.local` |
| Client phân giải được IP nhưng timeout | NetworkPolicy, CNI, kube-proxy/dataplane, route, firewall, app bind address |
| Client nhận `Connection refused` | Kiểm tra socket ứng dụng, port/protocol, tiến trình lắng nghe, sidecar |
| HTTP `404` hoặc `503` | App route, reverse proxy, Ingress/Gateway, endpoint health, upstream |
| Chỉ traffic từ bên ngoài cluster lỗi | Ingress/Gateway/LoadBalancer/NodePort, TLS, route ngoài cluster |
| Chỉ một Node gặp lỗi | Local traffic policy, node dataplane, CNI, phân bố endpoint |
| Giao diện `Endpoints` rỗng nhưng EndpointSlice có dữ liệu | Xem readiness, cách UI tổng hợp dữ liệu và trạng thái controller; ưu tiên EndpointSlice API |

Có thể so sánh truy cập trực tiếp tới Pod và qua Service bằng `kubectl port-forward` khi được cấp quyền, nhưng nhớ rằng **port-forward có thể bỏ qua một phần đường đi mạng Service thông thường**:

```bash
# Chạy ở terminal riêng, thay tên Pod và port thực tế
kubectl port-forward -n shop pod/<pod-name> 18080:80
```

Truy cập `http://127.0.0.1:18080/` từ máy chạy lệnh để kiểm tra app. Nếu port-forward thành công nhưng Service lỗi, tập trung vào Service/EndpointSlice, DNS, NetworkPolicy và dataplane. Kết quả này không tự chứng minh chính xác thành phần nào hỏng.

### Một số điểm vận hành dễ bỏ qua

- Một Service có thể có **nhiều EndpointSlice**, đặc biệt khi có nhiều Pod, nhiều cổng hoặc nhiều họ địa chỉ. Không dựa vào một Slice duy nhất.
- Các Event có thể bị gộp hoặc hết hạn; không thấy Event cảnh báo không có nghĩa toàn bộ cấu hình đúng.
- Probe sai và ứng dụng thực sự lỗi đều có thể dẫn đến `Ready=False`. Kiểm tra health endpoint/port, dependency và log trước khi nới lỏng probe.
- Cần phân biệt `Ready` trong Pod với `ready` trong EndpointSlice, nhất là với endpoint đang terminating và Service có `publishNotReadyAddresses`.
- Với `externalTrafficPolicy: Local` hoặc `internalTrafficPolicy: Local`, khả năng phục vụ traffic có thể phụ thuộc endpoint sẵn sàng **trên từng Node**, dù Service vẫn có endpoint sẵn sàng ở nơi khác.
- Trước khi thay đổi selector, so sánh nhãn của **tất cả** Pod trong namespace, tránh đưa nhầm workload vào tuyến traffic production.

## 9. Bảng kiểm và tóm lược lệnh

| Câu hỏi | Lệnh |
| --- | --- |
| Service chọn Pod nào? | `kubectl get svc <svc> -n <ns> -o yaml` |
| Pod nào khớp nhãn? | `kubectl get pods -n <ns> -l key=value --show-labels` |
| Pod vì sao không Ready? | `kubectl describe pod <pod> -n <ns>` |
| EndpointSlice có địa chỉ, condition, port nào? | `kubectl get endpointslices -n <ns> -l kubernetes.io/service-name=<svc> -o yaml` |
| Container báo lỗi gì? | `kubectl logs <pod> -n <ns> -c <container> --tail=100` |
| Có lỗi ở phiên container trước? | `kubectl logs <pod> -n <ns> -c <container> --previous` |
| Controller đã hội tụ chưa? | `kubectl rollout status deployment/<name> -n <ns>` |
| Kiểm tra lỗi mạng mà app vẫn Ready? | Thử request nội cluster; đối chiếu Service, DNS, NetworkPolicy và dataplane |

Trong điều tra thực tế, kết luận cần mô tả **bằng chứng cụ thể**: “Service selector không khớp bất kỳ Pod nào”, “Pod được chọn nhưng `Ready=False` do readiness probe HTTP trả 503”, hoặc “EndpointSlice ready nhưng Service `targetPort` trỏ tới 8081 trong khi ứng dụng nghe 80”. Cách ghi nguyên nhân chính xác giúp sửa đúng cấu hình và xác minh được hiệu quả.

### Tài liệu Kubernetes chính thức

- [Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Pod lifecycle và conditions](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
