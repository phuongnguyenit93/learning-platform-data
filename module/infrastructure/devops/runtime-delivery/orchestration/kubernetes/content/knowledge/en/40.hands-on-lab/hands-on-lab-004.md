# Công bố ứng dụng qua Ingress hoặc Gateway được hỗ trợ

Một ứng dụng chạy thành công trong Kubernetes chưa chắc đã được người dùng bên ngoài cluster truy cập được. Pod có thể `Ready=True`, Service có endpoint khỏe, nhưng trình duyệt vẫn nhận `404`, `503`, lỗi TLS hoặc không kết nối được đến địa chỉ công bố. **Ingress** và **Gateway API** giải quyết bài toán định tuyến HTTP(S) từ điểm vào của cluster tới Service, nhưng cả hai đều cần một **controller triển khai thực sự**; chỉ tạo YAML không tự sinh reverse proxy hoặc load balancer.

Bài thực hành tổng hợp này thuộc module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Bạn sẽ triển khai một web workload, xác minh đường kết nối nội bộ trước, **chọn đúng một nhánh**: Ingress nếu cluster có Ingress controller được hỗ trợ; hoặc Gateway + HTTPRoute nếu cluster có Gateway API và Gateway controller được hỗ trợ. Sau đó, bạn kiểm thử Host/path, quan sát trạng thái điều khiển và data plane, xử lý lỗi, cân nhắc TLS, rồi dọn tài nguyên lab an toàn.

> **Ràng buộc của lab:** Không giả định Kubernetes đã cài sẵn Ingress controller, Gateway controller, Gateway API CRDs hay public load balancer. “Được hỗ trợ” có nghĩa là **phiên bản API, IngressClass/GatewayClass và controller triển khai được xác nhận trên cluster thực tế**; không phải lấy tên class hoặc image controller từ một blog rồi áp dụng vào production.

## 1. Kết quả cần đạt và tiêu chí hoàn thành

Sau khi làm xong, bạn sẽ:

- Giải thích luồng request **DNS/client → địa chỉ vào cluster → controller/proxy → host/path route → Service → EndpointSlice → Pod**.
- Phân biệt Service `ClusterIP` với Ingress và Gateway API, đồng thời nhận diện vai trò IngressClass/GatewayClass.
- Đọc được tình trạng backend, Ingress hoặc các condition `Accepted`, `Programmed`, `ResolvedRefs` phù hợp trong Gateway API.
- Tạo Deployment và Service có selector/port khớp nhau; dùng probe để chỉ đưa Pod sẵn sàng vào đường phục vụ.
- Chọn Ingress **hoặc** Gateway theo tính năng thật của cluster; không giả định class tên `nginx` hay `istio` tồn tại.
- Kiểm tra route qua HTTP Host header và, nếu bật HTTPS, kiểm tra certificate/SNI.
- Phân biệt lỗi route, backend, DNS/TLS, controller, load balancer và NetworkPolicy; biết kiểm chứng sau rollout.
- Dọn lab mà không xóa controller, class, DNS hoặc các tài nguyên dùng chung của cluster.

**Định nghĩa “PASS” của bài:**

1. Deployment có 2 Pod `Ready`; Service chọn được backend Ready.
2. Truy cập nội bộ Service qua port-forward nhận HTTP `200` từ nginx.
3. Ingress **hoặc** HTTPRoute được controller chấp nhận và request HTTP với `Host: demo.example.test` đi qua **điểm vào của controller** đến đúng ứng dụng.
4. Thay Host bằng một giá trị không khớp và quan sát request **không đi vào route của bài** (mã HTTP cụ thể phụ thuộc controller và route khác).
5. Có kết quả kiểm tra status/Events và bản ghi cách xác minh; tất cả tài nguyên lab được dọn đúng phạm vi sau khi hoàn tất.

## 2. Kiến trúc và giới hạn công bố

```mermaid
flowchart LR
    CLIENT["curl / trình duyệt"] --> DNS["DNS hoặc địa chỉ vào"]
    DNS --> EDGE["Load balancer / NodePort / proxy"]
    EDGE --> ROUTE["Ingress rule HOẶC Gateway listener + HTTPRoute"]
    ROUTE --> SVC["Service web:80 (ClusterIP)"]
    SVC --> EPS["EndpointSlice: Pod Ready"]
    EPS --> P1["Pod web-echo A:80"]
    EPS --> P2["Pod web-echo B:80"]
    CTRL["Ingress/Gateway controller"] -. "reconcile cấu hình" .-> EDGE
    CTRL -. "đọc route và backend" .-> ROUTE
```

Ba lớp cần tách biệt:

| Lớp | Chức năng | Tín hiệu cần kiểm tra |
| --- | --- | --- |
| **Workload / backend** | Deployment giữ replica; Pod trả HTTP; Service cung cấp địa chỉ nội bộ và chọn Pod. | Pod Ready, rollout thành công, EndpointSlice có endpoint, HTTP 200 qua Service. |
| **Điều khiển route (control plane)** | Ingress/Gateway controller đọc khai báo, kiểm tra class/rule/ref, lập trình proxy và xuất trạng thái. | Controller tồn tại/khỏe; IngressClass hoặc GatewayClass hợp lệ; status và Events. |
| **Điểm vào (data plane)** | Proxy/listener/LB nhận request thật và chuyển tới Service; có thể terminate TLS. | IP/hostname hoặc điểm vào nội bộ có thể truy cập, Host/SNI đúng, request thành công. |

**Đừng nhầm `Service type: LoadBalancer` với Ingress hoặc Gateway.** Một Service LoadBalancer có thể công bố trực tiếp một TCP/UDP Service. Ingress và Gateway cung cấp quy tắc định tuyến HTTP(S), và bản thân controller có thể dùng Service LoadBalancer/NodePort/host networking hoặc hạ tầng cloud để đón traffic. Vì vậy, có route mà chưa có địa chỉ truy cập là hoàn toàn có thể.

## 3. Chuẩn bị môi trường và chọn đúng nhánh

### 3.1. Yêu cầu

- Có cluster Kubernetes đang hoạt động, `kubectl` kết nối được đúng context.
- Được phép tạo tài nguyên trong namespace lab; cần quyền tạo namespace **hoặc** người quản trị đã tạo sẵn namespace đó.
- Có khả năng pull image nginx từ registry được cho phép; với môi trường air-gapped, dùng image tương đương đã có sẵn.
- Có tối thiểu đủ CPU/RAM để chạy 2 Pod nginx và, nếu cần, dataplane của controller.
- **Đã có** Ingress controller phù hợp **hoặc** Gateway controller phù hợp. Nếu cả hai không có, dừng trước bước tạo route và làm theo runbook cài đặt được đội nền tảng hỗ trợ.
- Nếu muốn thử từ máy bên ngoài, phải có đường mạng/LB/port-forward đến điểm vào controller; API route tự nó không cấp quyền truy cập mạng.

Trước khi thay đổi:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl version

# Kiểm tra quyền (có thể trả "no"; khi đó nhờ quản trị cấp quyền phù hợp)
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n k8s-publish-lab
kubectl auth can-i create services -n k8s-publish-lab
```

**Cảnh báo:** Tên context không chứng minh đây là cluster test. Kiểm tra đúng môi trường, chính sách thay đổi và quyền sở hữu trước khi chạy lệnh `apply` hoặc `delete`.

### 3.2. Chọn Ingress khi nào, Gateway khi nào?

```bash
# IngressClass là API built-in; class có không đồng nghĩa controller đang khỏe
kubectl get ingressclass
kubectl get ingressclass -o yaml

# Gateway API chỉ có khi CRDs được cài và quyền cho phép truy cập
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclass
kubectl get gatewayclass -o yaml
```

| Điều kiện thấy trên cluster | Lựa chọn |
| --- | --- |
| Có IngressClass với `spec.controller` trỏ tới controller thực sự đang chạy, ingress HTTP(S) được hỗ trợ | Chọn **nhánh A: Ingress**. |
| Có Gateway API `Gateway`/`HTTPRoute` version `v1` và GatewayClass `Accepted=True`, controller hỗ trợ HTTP listener và route đến Service | Chọn **nhánh B: Gateway + HTTPRoute**. |
| Có cả hai | Chọn **một** nhánh cho lab; ưu tiên chuẩn mà đội nền tảng đã công bố và hỗ trợ. |
| Không có class/controller hợp lệ hoặc không có quyền dùng | **Dừng tại đây**; không tự cài controller hoặc CRD cluster-wide trên production. |

**Ingress API** `networking.k8s.io/v1` có sẵn trong Kubernetes hiện đại, nhưng **Ingress controller không phải thành phần được Kubernetes tự cài sẵn**. Gateway API là tập CRD/API được cài riêng và phải có controller triển khai GatewayClass. Việc lệnh `kubectl get gatewayclass` trả lỗi `the server doesn't have a resource type` có thể nghĩa là chưa cài CRD; lỗi `Forbidden` lại là vấn đề RBAC, không phải xác nhận thiếu API.

Khi chọn class, cần biết tên thật và phiên bản controller đang được duy trì. Một controller có thể hỗ trợ Ingress nhưng không hỗ trợ Gateway API hoặc chỉ hỗ trợ tập tính năng Gateway nhất định. Đừng giả định mọi field/filter của Gateway API đều được triển khai trong sản phẩm hiện có.

## 4. Bước chung: tạo namespace, Deployment và Service

Hai nhánh dùng **chung backend**. Chỉ tạo namespace lab riêng do bạn sở hữu:

```bash
kubectl create namespace k8s-publish-lab
kubectl get namespace k8s-publish-lab
```

Nếu namespace đã tồn tại, **không xóa hoặc lấy quyền sở hữu** trước khi kiểm tra nó có phải tài nguyên lab của bạn không. Trong cluster hạn chế quyền, nhờ người quản trị tạo sẵn namespace được phê duyệt.

### 4.1. Manifest `workload.yaml`

Lưu nội dung dưới đây vào tệp `workload.yaml` trên máy thực hành. Tệp này chứa một Deployment với 2 replica và một Service `ClusterIP`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-echo
  namespace: k8s-publish-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-echo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: web-echo
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 500m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: k8s-publish-lab
spec:
  type: ClusterIP
  selector:
    app: web-echo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Giải thích:

- Hai Pod đều có label `app: web-echo` và Service chọn chính label ấy. Label không khớp sẽ dẫn tới Service không có backend.
- Service `port: 80` là cổng **để Ingress/HTTPRoute tham chiếu**; `targetPort: http` dùng tên cổng container `http` tương ứng cổng 80.
- Readiness probe tại `/` giúp Service không dùng Pod chưa sẵn sàng. Ứng dụng thật nên có endpoint readiness riêng, tránh đồng nhất HTTP 200 của trang chủ với khả năng xử lý nghiệp vụ.
- `nginx:stable-alpine` thích hợp để minh họa nhưng là tag có thể thay đổi nội dung. Production nên pin version/digest được quét bảo mật, cấu hình non-root/Pod Security phù hợp và sử dụng image registry do tổ chức kiểm soát.
- `maxUnavailable: 0`/`maxSurge: 1` giúp Deployment rolling update thận trọng hơn, nhưng nếu không đủ tài nguyên cho Pod surge thì rollout có thể chờ.

### 4.2. Áp dụng và kiểm chứng backend **trước** khi công bố

```bash
kubectl apply -f workload.yaml
kubectl rollout status deployment/web-echo \
  -n k8s-publish-lab --timeout=180s
kubectl get deployments,pods,services -n k8s-publish-lab -o wide
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web -o yaml
```

Kỳ vọng: Deployment có `READY 2/2`, hai Pod `Running`/Ready, Service `web` có ClusterIP và EndpointSlice chứa địa chỉ Pod với condition `ready: true`. Nếu Pod Pending/ImagePullBackOff/CrashLoopBackOff hoặc probe thất bại, **sửa backend trước**, không triển khai route rồi suy đoán controller lỗi.

**Thử nội bộ bằng port-forward** (terminal số 1):

```bash
kubectl port-forward -n k8s-publish-lab service/web 18080:80
```

Ở terminal số 2:

```bash
curl -i http://127.0.0.1:18080/
```

Kỳ vọng: nhận status HTTP `200` với trang chào mặc định của nginx. Port-forward ở đây chứng minh Service/backend hoạt động qua đường debug, **không chứng minh Ingress hoặc Gateway đã được cấu hình**.

## 5. Nhánh A — Công bố qua Ingress đã có controller hỗ trợ

**Chỉ làm nhánh này nếu IngressClass/controller đã được xác minh ở bước 3.** Nếu chọn Gateway, bỏ qua toàn bộ phần 5 và chuyển sang phần 6.

### 5.1. Xác định class thật

```bash
kubectl get ingressclass
kubectl describe ingressclass INGRESS_CLASS_NAME
```

Thay `INGRESS_CLASS_NAME` bằng tên từ cluster. Trường `spec.controller` cho biết loại controller của class. Ngoài việc có class, hãy xác nhận controller thực tế đang hoạt động bằng các đối tượng do đội nền tảng cung cấp, status/log tương ứng và hướng dẫn vận hành. Một IngressClass tồn tại nhưng controller đã bị gỡ **không tự xử lý traffic**.

### 5.2. Manifest `ingress.yaml`

Giữ nguyên namespace, service và hostname. **Thay placeholder** `REPLACE_WITH_EXISTING_INGRESS_CLASS` bằng tên IngressClass thật:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: web
  namespace: k8s-publish-lab
spec:
  ingressClassName: REPLACE_WITH_EXISTING_INGRESS_CLASS
  rules:
    - host: demo.example.test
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

Các quy tắc quan trọng:

- `ingressClassName` phải trỏ tới class mà controller đã được cấu hình xử lý; không tự chọn `nginx`, `traefik`, `alb` hoặc một tên phổ biến khác.
- `host: demo.example.test` là tên lab dùng cho Host matching. Miền `.test` không được kỳ vọng phân giải từ DNS công cộng; kiểm thử bằng `curl -H 'Host: ...'` hoặc cấu hình hosts/DNS thử nghiệm có kiểm soát.
- `pathType: Prefix` với `path: /` khớp các đường dẫn trong host này theo quy tắc Ingress; một số controller có annotation/rewrite riêng nhưng **lab không phụ thuộc** vào chúng.
- Backend port 80 là **Service port**, không phải trực tiếp Pod `containerPort`. Ingress tham chiếu Service trong cùng namespace.

Áp dụng:

```bash
kubectl apply -f ingress.yaml
kubectl get ingress web -n k8s-publish-lab -o wide
kubectl describe ingress web -n k8s-publish-lab
kubectl get ingress web -n k8s-publish-lab -o yaml
kubectl get events -n k8s-publish-lab --sort-by=.metadata.creationTimestamp
```

**Đừng dùng chỉ một cột `ADDRESS` để quyết định thành bại.** Ingress controller trên môi trường local có thể không ghi `status.loadBalancer.ingress` dù proxy vẫn truy cập được qua NodePort/host port. Ngược lại, có `ADDRESS` cũng không bảo đảm listener/backend đã hoạt động.

### 5.3. Tìm điểm vào thực tế và gửi request qua Ingress

Tùy controller, điểm vào có thể là:

- IP hoặc DNS của một Service `LoadBalancer` (thường trong namespace của controller).
- Địa chỉ node + `NodePort`, nếu đội nền tảng công bố mô hình ấy.
- Host port/localhost trong cluster thử nghiệm (ví dụ kind/minikube), theo hướng dẫn tích hợp của môi trường.
- Một endpoint nội bộ chỉ truy cập được qua VPN/bastion hoặc `kubectl port-forward` đến **Service proxy của controller**, nếu chính sách cho phép.

Khi đã xác định `INGRESS_ENTRY` là IP/hostname **thực sự tới proxy controller**, chạy:

```bash
curl -i -H 'Host: demo.example.test' http://INGRESS_ENTRY/

# Kiểm tra rule / trên cùng host
curl -i -H 'Host: demo.example.test' http://INGRESS_ENTRY/health-check-demo

# Host không khớp: không được vào route của lab
curl -i -H 'Host: unmatched.example.test' http://INGRESS_ENTRY/
```

Trang nginx mặc định thường phản hồi `200` cho cả `/` và một số đường dẫn tuỳ cách phục vụ static content; riêng `/health-check-demo` với cấu hình nginx mặc định có thể trả `404` vì file không tồn tại. **HTTP 404 ở một path không đồng nghĩa Ingress định tuyến sai**: cần so response body và log backend/controller. Để đánh giá định tuyến cơ bản, dùng `/`; để đánh giá path rule, chọn đường dẫn backend thật sự phục vụ.

Nếu endpoint sử dụng cổng khác 80, ghi rõ cổng trong URL. Khi dùng port-forward tới controller Service:

```bash
# Chỉ khi đã biết controller Service có cổng 80 phục vụ HTTP
kubectl port-forward -n CONTROLLER_NAMESPACE \
  service/CONTROLLER_SERVICE 18081:80

# Chạy ở terminal khác
curl -i -H 'Host: demo.example.test' http://127.0.0.1:18081/
```

`CONTROLLER_NAMESPACE` và `CONTROLLER_SERVICE` phải lấy từ cài đặt thật; không có một tên chuẩn cho mọi controller. Port-forward tới `service/web` ở phần 4 **bỏ qua Ingress**, vì vậy không dùng kết quả đó làm bằng chứng route đã hoạt động.

## 6. Nhánh B — Công bố qua Gateway API được hỗ trợ

**Chỉ làm nhánh này nếu Gateway API và GatewayClass/controller hỗ trợ đã được xác minh.** Nếu chọn Ingress, bỏ qua toàn bộ phần 6.

### 6.1. Xác minh API và GatewayClass

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gatewayclass
kubectl describe gatewayclass GATEWAY_CLASS_NAME
kubectl get gatewayclass GATEWAY_CLASS_NAME -o yaml
```

Tại mức tối thiểu, cluster phải hỗ trợ `Gateway` và `HTTPRoute` với `gateway.networking.k8s.io/v1`. `GatewayClass.spec.controllerName` chỉ đúng implementation quản lý class. Đọc `GatewayClass.status.conditions` và tìm `Accepted=True`; nếu bị từ chối hoặc không có controller tương ứng, dừng để xử lý trước khi tạo Gateway.

**Lưu ý quyền quản lý:** nhiều tổ chức dùng Gateway **dùng chung** do đội nền tảng sở hữu và chỉ cho nhóm ứng dụng tạo HTTPRoute. Ví dụ dưới đây tạo Gateway riêng trong namespace lab, vì vậy chỉ dùng khi bạn có quyền và GatewayClass cho phép tạo Gateway; nếu tổ chức cung cấp Gateway dùng chung, hãy dùng `parentRefs` đúng tên/namespace/listener được cấp phép và tuân theo `allowedRoutes`/`ReferenceGrant`.

### 6.2. Manifest `gateway.yaml`

**Thay** `REPLACE_WITH_EXISTING_GATEWAY_CLASS` bằng class đang được hỗ trợ. Ví dụ tạo một HTTP listener port 80; tài nguyên Gateway này cùng namespace với HTTPRoute và Service:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: web-gateway
  namespace: k8s-publish-lab
spec:
  gatewayClassName: REPLACE_WITH_EXISTING_GATEWAY_CLASS
  listeners:
    - name: http
      hostname: demo.example.test
      port: 80
      protocol: HTTP
      allowedRoutes:
        namespaces:
          from: Same
```

Giải thích:

- `gatewayClassName` chọn một controller. Một GatewayClass `Accepted=True` không tự cam kết mọi Gateway tạo ra đều có địa chỉ mạng khả dụng.
- `listeners[].hostname` và `protocol/port` xác định listener nhận traffic.
- `allowedRoutes.namespaces.from: Same` cho phép gắn route ở **cùng namespace với Gateway**. Điều này tránh phụ thuộc cross-namespace grant trong lab.
- Listener tồn tại không có nghĩa route đã được attach; cần HTTPRoute và conditions.

### 6.3. Manifest `httproute.yaml`

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: web-route
  namespace: k8s-publish-lab
spec:
  parentRefs:
    - name: web-gateway
      sectionName: http
  hostnames:
    - demo.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 80
          weight: 1
```

`parentRefs.name` là Gateway được gắn; `sectionName: http` trỏ tới listener tên `http`. `hostnames` và listener hostname phải giao nhau. Backend `web` tham chiếu **Service port 80** trong cùng namespace. Không cần `ReferenceGrant` khi tất cả tài nguyên liên quan đều ở cùng namespace và không có tham chiếu cross-namespace.

Đối với backend nằm ở namespace khác, HTTPRoute cần `backendRefs.namespace` cùng `ReferenceGrant` do namespace đích cấp quyền theo Gateway API; không dùng thủ thuật đổi tên Service hay tạo route vượt quyền.

### 6.4. Áp dụng và đọc trạng thái

```bash
kubectl apply -f gateway.yaml
kubectl apply -f httproute.yaml

kubectl get gateway -n k8s-publish-lab -o wide
kubectl describe gateway web-gateway -n k8s-publish-lab
kubectl get gateway web-gateway -n k8s-publish-lab -o yaml

kubectl get httproute -n k8s-publish-lab
kubectl describe httproute web-route -n k8s-publish-lab
kubectl get httproute web-route -n k8s-publish-lab -o yaml
kubectl get events -n k8s-publish-lab --sort-by=.metadata.creationTimestamp
```

Những trường/condition cần đọc:

| Vị trí | Ý nghĩa | Nếu không đạt |
| --- | --- | --- |
| `GatewayClass.status.conditions`: `Accepted` | Controller có chấp nhận class không. | Sai `controllerName`, controller thiếu hoặc class không được hỗ trợ. |
| `Gateway.status.conditions`: `Accepted` | Gateway có được controller chấp nhận không. | Kiểm tra class, cấu hình listener, quyền, resource. |
| `Gateway.status.conditions`: `Programmed` | Controller có lập trình cấu hình mong muốn vào hạ tầng/dataplane theo semantics của implementation không. | Xem controller logs/Events, listener/LB, quota, provisioning. |
| `Gateway.status.listeners[].conditions` | Trạng thái từng listener; có thể chỉ rõ listener lỗi hostname/protocol/TLS. | Đối chiếu condition `reason/message`, không chỉ cột tóm tắt. |
| `Gateway.status.addresses` | Địa chỉ được controller công bố, khi implementation có cung cấp. | Nếu rỗng, tìm cơ chế expose khác hoặc vấn đề cấp địa chỉ. |
| `HTTPRoute.status.parents[].conditions`: `Accepted` | Route có được Gateway/listener chấp nhận không. | `parentRefs`, `allowedRoutes`, hostname, listener, quyền. |
| `HTTPRoute.status.parents[].conditions`: `ResolvedRefs` | Các tham chiếu backend/filter có được giải quyết không. | Service sai tên/cổng, loại tham chiếu không được hỗ trợ, thiếu `ReferenceGrant`. |

Hãy xem `observedGeneration` khi có: nếu status còn ở generation cũ, controller có thể chưa xử lý thay đổi mới. Condition `True` **không bảo đảm** DNS, đường mạng tới LB, firewall hoặc chính ứng dụng đều tốt; cần gửi request thực tế.

### 6.5. Test request qua Gateway

Lấy địa chỉ được công bố từ `Gateway.status.addresses` hoặc endpoint mạng mà đội nền tảng cung cấp. Đặt `GATEWAY_ENTRY` là địa chỉ có thể truy cập thực sự tới Gateway data plane:

```bash
curl -i -H 'Host: demo.example.test' http://GATEWAY_ENTRY/

# Host không khớp: không được vào rule của lab
curl -i -H 'Host: unmatched.example.test' http://GATEWAY_ENTRY/
```

Nếu `GATEWAY_ENTRY` là LB DNS, vẫn có thể dùng hostname đó trong URL và ghi đè Host header khi kiểm thử HTTP. Nếu Gateway dùng port khác 80 tại điểm vào do infrastructure map, điều chỉnh URL tương ứng. Nếu đang thử qua một Gateway dùng chung, có thể có route khác nhận Host không khớp; tiêu chí không phải mã lỗi cố định mà là **không trả response của `web-route`**.

Nếu Gateway `Programmed=True` nhưng không có địa chỉ hoặc request timeout, kiểm tra hướng dẫn controller về cách expose listener; không tự tạo Service `LoadBalancer` ngẫu nhiên trỏ tới selector không được xác nhận. Mỗi Gateway implementation có cơ chế dataplane riêng.

## 7. DNS, Host và TLS: ba khái niệm không được nhập làm một

Lab dùng `demo.example.test` để phân biệt **DNS resolution** với **HTTP Host matching**. Khi gửi:

```bash
curl -i -H 'Host: demo.example.test' http://INGRESS_ENTRY/
```

Thì:

1. TCP kết nối đến `INGRESS_ENTRY`, **không** hỏi DNS cho `demo.example.test`.
2. HTTP request mang Host header `demo.example.test`.
3. Ingress hoặc Gateway chọn rule/listener/route theo hostname, path và các điều kiện khác.
4. Controller/proxy chuyển request đến Service `web:80`; Service chọn endpoint Ready.

Nếu bạn muốn dùng URL `http://demo.example.test/` trực tiếp, cần DNS hoặc hosts entry phù hợp, có đường kết nối tới điểm vào, và hạ tầng chấp nhận domain ấy. Miền `.test` dành cho thử nghiệm; không đề nghị mở public DNS production trỏ vào tên này.

### 7.1. HTTPS và nơi terminate TLS

Khi bật HTTPS, **TLS certificate** cần chứa hostname mà client thực sự sử dụng. Client thường gửi **SNI** trong TLS handshake, sau đó mới gửi HTTP Host header. Vì vậy, chỉ dùng `curl -H 'Host: ...'` tới một endpoint HTTPS có chứng chỉ của tên khác có thể thất bại **trước khi** route được kiểm tra.

Tạo Secret TLS **chỉ khi** có certificate/key lab hợp lệ với hostname và được phép sử dụng:

```bash
kubectl create secret tls web-tls \
  -n k8s-publish-lab \
  --cert=/path/to/demo.example.test.crt \
  --key=/path/to/demo.example.test.key
```

Đường dẫn file là placeholder. Không commit private key vào Git hoặc log; trong production, ưu tiên công cụ cấp/luân chuyển chứng chỉ được đội nền tảng quản trị.

### 7.2. Bổ sung TLS cho nhánh Ingress

Trong cùng Ingress `web` của nhánh A, bổ sung vào `spec`:

```yaml
tls:
  - hosts:
      - demo.example.test
    secretName: web-tls
```

Đây là **đoạn chèn**, không phải một manifest độc lập. Giữ nguyên `rules`, `ingressClassName`, namespace; cập nhật bằng GitOps/`kubectl apply -f ingress.yaml` theo quy trình. Hầu hết Ingress controller hỗ trợ cấu hình TLS tương ứng nhưng chi tiết cổng, redirect HTTP→HTTPS và loại LB phải kiểm tra trong tài liệu implementation.

### 7.3. Bổ sung TLS cho nhánh Gateway

Trong `spec.listeners` của `Gateway/web-gateway`, có thể thêm một listener bên cạnh listener HTTP:

```yaml
- name: https
  hostname: demo.example.test
  port: 443
  protocol: HTTPS
  tls:
    mode: Terminate
    certificateRefs:
      - kind: Secret
        name: web-tls
  allowedRoutes:
    namespaces:
      from: Same
```

Đoạn trên là **một item trong danh sách listeners**, không phải YAML Gateway hoàn chỉnh. Để `HTTPRoute/web-route` gắn vào listener `https`, cần thay `parentRefs[].sectionName` từ `http` thành `https` nếu chỉ phục vụ HTTPS; hoặc cấu hình route tham chiếu những listener thích hợp theo policy nếu muốn giữ cả HTTP lẫn HTTPS. Cần xem `Gateway.status.listeners[].conditions` và `HTTPRoute.status.parents[]` sau thay đổi. Không mặc định controller tự chuyển hướng HTTP sang HTTPS; redirect là policy/filter riêng và phụ thuộc hỗ trợ.

### 7.4. Kiểm tra HTTPS đúng SNI và certificate

Nếu endpoint là IP `192.0.2.10` (địa chỉ ví dụ thuộc dải tài liệu, không phải IP thực), công cụ `curl --resolve` giúp giữ hostname trong URL/SNI trong khi chỉ định IP:

```bash
# Thay 192.0.2.10 bằng IP điểm vào thật và dùng CA hợp lệ
curl -i --resolve demo.example.test:443:192.0.2.10 \
  https://demo.example.test/
```

Nếu điểm vào là DNS LB riêng, `--connect-to` có thể chuyển đích TCP mà vẫn giữ Host/SNI:

```bash
curl -i \
  --connect-to demo.example.test:443:LB_REAL_DNS_NAME:443 \
  https://demo.example.test/
```

Certificate tự ký cần CA được tin cậy ở client lab hoặc tùy chọn xác minh riêng của môi trường. Không dùng `-k` như một tiêu chí PASS trong production: nó bỏ qua xác minh chứng chỉ, che lỗi CA/SAN/chain và không chứng minh HTTPS được triển khai an toàn.

## 8. Bảng chẩn đoán khi route không hoạt động

### 8.1. Chẩn đoán theo lớp thay vì thử sửa đồng loạt

| Hiện tượng | Lớp nghi vấn | Bằng chứng/kiểm tra | Cách xử lý đúng hướng |
| --- | --- | --- | --- |
| Pod `Pending`, Deployment `0/2 Ready` | Scheduling/workload | `describe pod`, `FailedScheduling`, image pull/CPU/memory | Giải quyết node capacity, image, probes; chưa cần đụng route. |
| Service `web` không có EndpointSlice Ready | Service/Pod labels/readiness | `kubectl get endpointslice`, selectors, Pod Ready | Sửa selector/port hoặc readiness. |
| Service port-forward trả lỗi | Backend Service/Pod | `kubectl describe svc web`, Pod logs, EndpointSlice | Sửa backend trước khi kiểm tra edge. |
| Ingress không được xử lý, `ADDRESS` rỗng | IngressClass/controller/exposure | IngressClass `spec.controller`, controller health, Events/LB | Chọn đúng class và cơ chế điểm vào, không tự cài nhầm controller. |
| GatewayClass `Accepted=False` | Gateway controller/class | Condition `reason/message`, controller docs | Xác minh class được hỗ trợ, controller và quyền. |
| Gateway `Programmed=False` hoặc không có địa chỉ | Controller/dataplane/provisioning | Gateway/listener conditions, controller logs, LB/quota | Sửa provisioning/controller; chưa kết luận backend sai. |
| HTTPRoute `Accepted=False` | Route attachment/listener | `parentRefs`, `allowedRoutes`, hostname, namespace | Sửa listener hoặc route policy. |
| HTTPRoute `ResolvedRefs=False` | Service/backend/reference | `backendRefs.name/port`, Service tồn tại, ReferenceGrant | Sửa Service port hoặc quyền tham chiếu cross-namespace. |
| Kết nối TCP timeout/refused | Network/LB/listener/firewall | IP/DNS, port, health check, SG/firewall/VPN | Kiểm tra điểm vào và đường mạng; HTTP route chưa được xét. |
| HTTP `404` hoặc trang mặc định khác | Host/path mismatch hoặc backend trả 404 | Host header, path, response body, controller/backend logs | So rule với request và phân biệt 404 do proxy hay ứng dụng. |
| HTTP `502/503/504` | Backend/proxy/timeout, tùy controller | Service endpoints, Pod Ready, logs proxy, network policy | Kiểm tra upstream/connectivity và timeout, không tự kết luận từ mã lỗi. |
| HTTPS lỗi certificate/SNI | TLS listener, Secret, hostname, CA | Certificate SAN/chain, listener conditions, `curl --resolve` | Dùng đúng chứng chỉ và xác thực; không chỉ sửa Host header. |
| Route thành công từ trong cluster nhưng thất bại từ Internet | Firewall/DNS/public reachability | Đường mạng, LB type, DNS, policy ingress, NAT | Kiểm tra exposure được phê duyệt, không mở cổng tùy ý. |

### 8.2. Bộ lệnh điều tra chung

```bash
# Workload và backend
kubectl get pods -n k8s-publish-lab -o wide
kubectl describe deployment web-echo -n k8s-publish-lab
kubectl get service web -n k8s-publish-lab -o yaml
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl logs deployment/web-echo -n k8s-publish-lab --tail=100
kubectl get events -n k8s-publish-lab --sort-by=.metadata.creationTimestamp

# Nhánh Ingress
kubectl describe ingress web -n k8s-publish-lab
kubectl get ingressclass

# Nhánh Gateway, chỉ khi API/resource có thật
kubectl describe gateway web-gateway -n k8s-publish-lab
kubectl describe httproute web-route -n k8s-publish-lab
kubectl get gatewayclass
```

Khi Gateway API chưa cài, các lệnh `kubectl describe gateway/httproute` báo không có loại resource là điều dễ hiểu; chỉ chạy phần nhánh bạn chọn. Để đọc controller logs, trước tiên xác định chính xác Deployment/DaemonSet/namespace của implementation; **không có một tên hoặc selector log áp dụng cho mọi Ingress/Gateway controller**.

### 8.3. Một quy trình khoanh vùng trong 5 câu hỏi

1. **Pod có khỏe?** Nếu không, kiểm tra image, readiness, CPU/RAM và logs.
2. **Service có backend?** Nếu không, xem selector, `targetPort` và EndpointSlice.
3. **Controller có chấp nhận cấu hình?** IngressClass/controller hoặc GatewayClass/Gateway/HTTPRoute conditions.
4. **Điểm vào có thật sự nhận TCP/HTTP(S)?** Xem địa chỉ, cổng, LB, firewall, DNS, TLS/SNI.
5. **Request có khớp Host/path và đi tới đúng backend?** Gửi curl có Host hợp lệ, so status/body/log và quan sát traffic.

Không chỉnh cùng lúc ingressClassName, Service port, DNS, TLS và readinessProbe. Mỗi thay đổi chỉ nên xuất phát từ một bằng chứng, rồi kiểm thử lại đường đi.

## 9. Triển khai an toàn hơn khi đưa lên production

Lab chỉ chứng minh đường công bố HTTP(S) hoạt động. Để công bố ứng dụng thật, còn cần:

- **Chọn controller được bảo trì và hỗ trợ** bởi nền tảng, xác minh bản phát hành Kubernetes/Gateway API tương thích. Không dựa vào tên công nghệ cũ hoặc ví dụ trực tuyến chưa được kiểm chứng.
- **TLS mặc định cho traffic nhạy cảm:** chứng chỉ hợp lệ, tự động gia hạn/rotation, policy mã hóa, quản lý Secret, kiểm tra redirect theo nhu cầu; bảo vệ kết nối từ proxy đến backend theo mức đe dọa của hệ thống.
- **Giới hạn phạm vi công bố:** public/internal load balancer, firewall, authentication/authorization, rate limiting/WAF khi cần; nhiều tính năng là **policy/vendor-specific**, không thuộc Ingress hoặc Gateway API core mặc định.
- **Least privilege:** namespace-scoped quyền tạo HTTPRoute/Ingress; GatewayClass, shared Gateway, controller, cluster-level CRDs và Secret quan trọng do đội nền tảng quản lý.
- **NetworkPolicy và egress:** bảo đảm data plane có đường tới backend nếu cluster dùng CNI thực thi NetworkPolicy; đồng thời không mở mọi ingress/egress chỉ để chữa `503`.
- **Độ sẵn sàng backend:** nhiều replica, readiness đúng, PodDisruptionBudget phù hợp, topology spread, resource requests/limits và graceful termination khi rollout/drain.
- **Kiểm soát thay đổi:** GitOps/IaC, staging, canary/rollout, `observedGeneration`, health và smoke test sau thay đổi; không chỉnh tay các route trong production khi pipeline sẽ ghi đè.
- **Quan sát:** status từ controller, request count, latency, `4xx/5xx`, upstream health, TLS expiration, LB availability, log/audit và tracing; xác định SLO và alert.

Không xem `kubectl apply` thành công là kết luận “đã công bố”. API Server chỉ nhận khai báo; controller còn phải reconcile, dataplane phải reachable, backend phải Ready và người dùng phải gửi request theo đúng hostname/protocol.

## 10. Bài tập kiểm tra năng lực

### Bài A: Service đã chạy nhưng Ingress trả 404

Bạn chạy `kubectl port-forward svc/web 18080:80` và nhận HTTP 200. Ingress đã được tạo với `host: demo.example.test`. Khi gửi `curl http://INGRESS_ENTRY/`, proxy trả 404; khi gửi `curl -H 'Host: demo.example.test' http://INGRESS_ENTRY/` thì nhận trang nginx.

**Câu hỏi:** Vấn đề nằm ở Pod, Service hay Host matching? Tại sao port-forward Service không đủ để chứng minh route?

**Đáp án:** Pod/Service đang hoạt động. Request đầu dùng Host khác `demo.example.test` nên không khớp rule; request thứ hai dùng Host đúng. Port-forward trực tiếp `svc/web` bỏ qua proxy/Ingress, nên chỉ kiểm tra backend nội bộ.

### Bài B: HTTPRoute bị từ chối vì namespace

Một Gateway nằm ở namespace `infra`, listener đặt `allowedRoutes.namespaces.from: Same`. Nhóm ứng dụng tạo HTTPRoute trong namespace `shop` với `parentRefs.namespace: infra`; `Accepted=False`.

**Câu hỏi:** Vì sao và hướng xử lý phù hợp?

**Đáp án:** Listener chỉ chấp nhận route cùng namespace với Gateway. Đội sở hữu Gateway phải cấu hình `allowedRoutes` theo chính sách chọn namespace phù hợp nếu muốn cho phép route cross-namespace. `ReferenceGrant` chủ yếu áp dụng cho **tham chiếu tài nguyên cross-namespace**, chẳng hạn HTTPRoute ở `shop` trỏ tới backend Service ở namespace khác, không phải cách thay thế `allowedRoutes` để attach route vào Gateway.

### Bài C: Gateway Accepted, HTTPRoute ResolvedRefs=False

Gateway `Programmed=True` và listener port 80, HTTPRoute `Accepted=True` nhưng `ResolvedRefs=False`. Manifest HTTPRoute ghi `backendRefs: name: web, port: 8080`; Service `web` khai báo `port: 80, targetPort: 8080`.

**Câu hỏi:** Sai ở đâu?

**Đáp án:** HTTPRoute backendRefs `port` phải tham chiếu **Service port 80**, không phải `targetPort 8080`. Sửa thành 80; sau đó kiểm tra ResolvedRefs, EndpointSlice và curl thật.

### Bài D: Gateway có địa chỉ nhưng curl timeout

Status Gateway có `addresses`, Gateway/HTTPRoute conditions đều tốt, Pod Ready, Service port-forward 200. Nhưng laptop không kết nối được `http://GATEWAY_ENTRY/`.

**Câu hỏi:** Có thể kết luận backend hỏng không? Cần điều tra gì?

**Đáp án:** Chưa. Cần xem địa chỉ ấy là private hay public, network/VPN route, firewall/security group, LB health, listener cổng 80, NAT và cách controller expose Gateway. Điều kiện Programmed cho biết controller đã xử lý cấu hình nhưng không chứng minh laptop có đường mạng đến dataplane.

### Bài E: Bật HTTPS nhưng chỉ thay Host header

Bạn gọi `curl -H 'Host: demo.example.test' https://LB_HOSTNAME/` và gặp certificate mismatch.

**Câu hỏi:** Vì sao request có thể lỗi trước khi HTTPRoute/Ingress được xét? Kiểm thử đúng cách thế nào?

**Đáp án:** TLS handshake dùng hostname trong URL để chọn SNI và xác minh certificate; sửa HTTP Host header không đổi TLS SNI. Dùng URL `https://demo.example.test/` kết hợp DNS hợp lệ, `--resolve` tới IP thật hoặc `--connect-to` tới LB DNS, đồng thời kiểm tra chứng chỉ hợp lệ cho hostname và CA được tin cậy.

### Bài F: Chỉ có Ingress object nhưng cluster chưa có controller

Một cluster mới trả về object Ingress và IngressClass, nhưng không có proxy/controller hoạt động, chưa cấp endpoint nào. Nhóm muốn “sửa bằng cách đổi Service thành LoadBalancer rồi vẫn dùng Ingress”.

**Câu hỏi:** Thao tác đó có tự kích hoạt Ingress rule không?

**Đáp án:** Không. Service LoadBalancer của ứng dụng có thể mở một đường công bố riêng tới Service, nhưng **không thực thi Ingress host/path rules**. Cần controller Ingress phù hợp được đội nền tảng hỗ trợ và có điểm vào đúng của controller; hoặc chuyển sang Gateway API khi nền tảng có controller triển khai.

## 11. Dọn lab đúng phạm vi

Trước khi dọn, ghi lại kết quả kiểm tra, tên class đã sử dụng và minh chứng status/curl. Sau đó **chỉ xóa tài nguyên thuộc namespace lab của bạn**, tránh xóa IngressClass/GatewayClass hoặc controller dùng chung.

Nếu đã chọn nhánh A:

```bash
kubectl delete -f ingress.yaml
kubectl delete -f workload.yaml
```

Nếu đã chọn nhánh B:

```bash
kubectl delete -f httproute.yaml
kubectl delete -f gateway.yaml
kubectl delete -f workload.yaml
```

Nếu bạn tạo `web-tls` cho lab, xóa Secret ấy theo quyền và quy trình của namespace:

```bash
kubectl delete secret web-tls -n k8s-publish-lab
```

Sau khi xác nhận **namespace thực sự do lab sở hữu, không còn tài nguyên của người khác**, có thể xóa namespace:

```bash
kubectl get all -n k8s-publish-lab
kubectl get ingress,gateway,httproute -n k8s-publish-lab

# Chỉ chạy khi namespace này được tạo riêng cho lab và đã kiểm tra phạm vi!
kubectl delete namespace k8s-publish-lab
```

Lệnh `kubectl get ingress,gateway,httproute` chỉ dùng đầy đủ khi cluster có Gateway API; nếu không có, hãy kiểm tra Ingress riêng. `kubectl get all` cũng **không liệt kê mọi loại resource**, nên không thể là bằng chứng duy nhất để xóa namespace. Xóa namespace có thể xóa Secret, ConfigMap, PVC và tài nguyên khác bên trong; không dùng nó như cách cleanup chung trên namespace chia sẻ.

## 12. Checklist nghiệm thu bài thực hành

- [ ] Đã xác nhận đúng cluster/context, quyền thao tác và namespace lab riêng.
- [ ] Đã xác nhận controller/class thực sự hỗ trợ **Ingress hoặc Gateway**, không đoán tên class.
- [ ] Đã triển khai Deployment `web-echo` đủ 2 Pod Ready và Service `web:80`.
- [ ] Đã quan sát EndpointSlice có backend Ready; Service port-forward nhận HTTP 200.
- [ ] Đã áp dụng **một** nhánh công bố phù hợp: Ingress hoặc Gateway + HTTPRoute.
- [ ] Đã đọc Ingress status/Events hoặc GatewayClass, Gateway, HTTPRoute conditions.
- [ ] Đã xác nhận điểm vào data plane thực tế, không suy diễn từ mỗi trường `ADDRESS`.
- [ ] Đã gọi HTTP với `Host: demo.example.test` qua **controller**, nhận response đúng ứng dụng.
- [ ] Đã thử Host không khớp và xác nhận không đi vào route của lab.
- [ ] Nếu thử HTTPS, đã kiểm tra Secret/cert/SNI, listener/route và không dùng `-k` làm bằng chứng production.
- [ ] Đã ghi kết quả, cách khắc phục lỗi và khác biệt giữa Service port-forward với đường public route.
- [ ] Đã dọn đúng tài nguyên lab và không xóa IngressClass, GatewayClass, CRD hay controller dùng chung.

## 13. Tài liệu đọc thêm

- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): Ingress resource, rules, IngressClass và controller.
- [Kubernetes — Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/): kiến trúc Gateway API và các loại tài nguyên cơ bản.
- [Gateway API — User Guides](https://gateway-api.sigs.k8s.io/guides/): GatewayClass, Gateway, HTTPRoute, listener, condition và cross-namespace routing.
- [Kubernetes — Services, Load Balancing and Networking](https://kubernetes.io/docs/concepts/services-networking/): Service, DNS, networking và đường đi tới Pod.

**Ghi nhớ:** Một ứng dụng chỉ được công bố thành công khi **backend khỏe + cấu hình route được controller hỗ trợ và chấp nhận + dataplane thật sự reachable + Host/path/TLS khớp request**. Ingress và Gateway API là hai cách mô tả định tuyến, không phải hai thành phần proxy tự có trong mọi cluster. Luôn xác minh class/controller trước khi tạo route, kiểm tra từng lớp khi có lỗi và dọn tài nguyên theo đúng phạm vi sở hữu.
