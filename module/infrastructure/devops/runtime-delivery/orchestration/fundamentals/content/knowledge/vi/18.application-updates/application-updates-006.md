# Kết hợp điều kiện sẵn sàng với chuyển hướng lưu lượng

Một lần cập nhật ứng dụng an toàn cần bảo đảm phiên bản mới thực sự có thể phục vụ trước khi nhận traffic, đồng thời giảm dần traffic tới phiên bản cũ mà không làm rơi các request đang xử lý. Trong Kubernetes, readiness probe và trạng thái Pod Ready giúp xác định endpoint nào đủ điều kiện nhận traffic thông thường. Deployment điều phối việc tạo và thay thế Pod. Khi cần chuyển traffic theo tỷ lệ, canary hoặc blue-green, Gateway, ingress controller hay service mesh có thể điều khiển trọng số định tuyến.

Các cơ chế này liên quan với nhau nhưng không phải một bộ điều khiển duy nhất. Pod Ready không tự động chứng minh mọi hệ thống định tuyến bên ngoài đã cập nhật; thay đổi weight không bảo đảm backend đã sẵn sàng; xóa Pod cũ không đồng nghĩa mọi kết nối đang mở đã kết thúc. Cần thiết kế rõ điều kiện sẵn sàng, thứ tự chuyển traffic, thời gian quan sát và quy trình drain/rollback.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần kết hợp readiness, Deployment rollout và traffic management để cập nhật workload theo từng bước, xác minh phiên bản mới trước khi tăng traffic và kết thúc phiên bản cũ sau khi đã ngừng nhận yêu cầu mới.

## 1. Phân biệt Pod Ready với việc chuyển hướng traffic

Readiness và traffic shifting trả lời hai câu hỏi khác nhau:

- **Readiness:** Pod có đủ điều kiện nhận request mới hay chưa?
- **Traffic shifting:** Bộ định tuyến sẽ gửi bao nhiêu traffic đến từng backend hoặc phiên bản?

Khi readiness probe thành công, kubelet cập nhật trạng thái container và Pod. EndpointSlice controller quan sát Pod status rồi cập nhật condition của endpoint tương ứng. Service dataplane thường chỉ chọn endpoint sẵn sàng để phục vụ traffic thông thường. Như vậy readiness điều khiển tính đủ điều kiện của backend trong Service.

Traffic shifting theo tỷ lệ là một lớp khác. Gateway, ingress controller hoặc service mesh có thể định tuyến 5% request tới phiên bản canary và 95% tới phiên bản stable. Tỷ lệ này được cấu hình ở tầng định tuyến. Kubernetes Service cơ bản không cung cấp trọng số phần trăm giữa các phiên bản chỉ từ readiness.

~~~mermaid
flowchart TD
    A["Phiên bản mới được tạo"] --> B["Startup và readiness checks"]
    B --> C{"Pod Ready?"}
    C -->|"Chưa"| D["Chưa đưa endpoint vào phục vụ"]
    D --> B
    C -->|"Rồi"| E["EndpointSlice phản ánh endpoint"]
    E --> F["Backend đủ điều kiện nhận traffic"]
    F --> G["Gateway / Ingress / Mesh điều chỉnh weight"]
    G --> H["Theo dõi error, latency và saturation"]
    H --> I{"Metric đạt ngưỡng?"}
    I -->|"Có"| J["Tăng dần traffic phiên bản mới"]
    I -->|"Không"| K["Giữ weight hoặc rollback"]
~~~

Một Pod Ready vẫn có thể chưa phù hợp để nhận traffic nếu ứng dụng chưa warm cache, chưa đăng ký với hệ thống bên ngoài hoặc chưa hoàn tất một bước đồng bộ dữ liệu. Khi đó có thể cần readiness gate hoặc một điều kiện sẵn sàng bổ sung. Ngược lại, nếu readiness quá nghiêm ngặt, mọi Pod có thể bị loại khỏi Service và hệ thống mất endpoint dù tiến trình vẫn hoạt động.

## 2. Readiness probe kiểm soát điều gì?

Readiness probe được cấu hình trong từng container. Kubelet thực hiện probe theo chu kỳ; khi probe thất bại liên tiếp đủ failureThreshold, container bị đánh dấu chưa sẵn sàng. Với Pod thông thường, điều này làm Pod Ready condition chuyển False nếu không còn thỏa các điều kiện khác.

Ví dụ endpoint HTTP:

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 2
~~~

Cấu hình minh họa này yêu cầu hai lần probe thành công liên tiếp trước khi chuyển về thành công và ba lần thất bại liên tiếp trước khi chuyển sang thất bại. Giá trị thực tế cần dựa trên latency của endpoint và yêu cầu phục hồi.

### 2.1. Readiness cần kiểm tra khả năng phục vụ

Một endpoint readiness tốt nên phản ánh các điều kiện mà ứng dụng cần có để xử lý request mới:

- Khởi tạo bắt buộc đã hoàn tất.
- Listener và worker pool cần thiết đang hoạt động.
- Cấu hình hợp lệ đã được nạp.
- Cache hoặc dữ liệu nền thiết yếu đã sẵn sàng nếu request phụ thuộc vào chúng.
- Dependency bắt buộc có thể truy cập, nếu ứng dụng không có degraded mode.
- Ứng dụng không đang ở chế độ drain hoặc shutdown.

Không nên kiểm tra mọi dependency bằng một truy vấn sâu mỗi vài giây. Probe nặng có thể tạo tải và biến lỗi tạm thời ở một dịch vụ phụ thành việc loại đồng loạt tất cả replica. Nếu dependency chỉ ảnh hưởng một nhóm chức năng, có thể giữ Pod Ready và để ứng dụng trả lỗi có kiểm soát cho chức năng đó, thay vì loại toàn bộ backend.

### 2.2. Readiness không phải liveness

Readiness thất bại không tự restart container. Nó chỉ làm endpoint không còn được xem là sẵn sàng nhận traffic thông thường. Liveness phát hiện tiến trình không thể tiếp tục hoạt động; liveness thất bại đủ ngưỡng mới khiến kubelet restart container.

Nếu database chậm nhưng ứng dụng vẫn sống và có thể phục hồi khi database trở lại, readiness có thể tạm thời False trong khi liveness vẫn thành công. Đưa database vào liveness có thể tạo restart storm khi dependency gặp sự cố.

### 2.3. Startup probe bảo vệ giai đoạn khởi động

Ứng dụng cần warm cache, nạp schema hoặc khởi tạo runtime có thể mất thời gian trước khi readiness thành công. startupProbe cho phép kubelet chờ quá trình startup trong một cửa sổ được cấu hình. Trong thời gian startupProbe chưa thành công, readiness và liveness probe chưa được thực hiện.

Không dùng readiness để thay thế startup budget nếu ứng dụng có giai đoạn khởi tạo dài và dễ bị liveness restart quá sớm. Hãy tách rõ startup hoàn tất, tiến trình còn sống và khả năng nhận traffic.

## 3. Readiness gates cho điều kiện bên ngoài Pod

Readiness probe thường kiểm tra endpoint hoặc tiến trình bên trong container. Một số hệ thống cần điều kiện bổ sung do controller bên ngoài quản lý, ví dụ:

- Load balancer đã đăng ký target và health check đã thành công.
- Service mesh sidecar hoặc proxy đã nhận cấu hình và sẵn sàng chuyển tiếp.
- Cache đã warm đủ mức tối thiểu.
- Một bước đồng bộ hoặc chuẩn bị dữ liệu đã hoàn tất.
- Một hệ thống điều phối bên ngoài đã cấp route hoặc credential cần thiết.

Pod có thể khai báo readinessGates để yêu cầu các Pod condition bổ sung phải có trạng thái True trước khi Pod được xem là Ready.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      readinessGates:
        - conditionType: "mesh.example.com/TrafficAccepted"
      containers:
        - name: api
          image: example/checkout-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Kubernetes không tự tạo hoặc tự cập nhật custom condition này chỉ vì khai báo readinessGates. Một controller hoặc thành phần tích hợp phải cập nhật Pod status condition có type tương ứng. Nếu condition chưa tồn tại hoặc chưa True, Pod vẫn chưa Ready. Vì vậy, readiness gate phải đi kèm controller chịu trách nhiệm cập nhật và xóa condition đúng lúc.

Không thêm readiness gate nếu không có controller quản lý. Pod có thể bị giữ NotReady vô thời hạn và Deployment rollout bị kẹt.

## 4. EndpointSlice kết nối readiness với Service

Service chọn Pod theo selector. EndpointSlice controller duy trì danh sách endpoint tương ứng và các condition như ready, serving, terminating.

Khi readiness thất bại, Pod Ready condition trở thành False và endpoint thường có ready=False. Dataplane của cluster dùng EndpointSlice để cập nhật backend phục vụ traffic. Quá trình cập nhật qua API server, controller, kube-proxy hoặc dataplane thay thế và các thành phần mạng có độ trễ lan truyền nhất định.

Điều cần nhớ:

- DNS của ClusterIP Service vẫn có thể phân giải thành công dù không còn endpoint Ready.
- Pod phase Running không đồng nghĩa endpoint đang Ready.
- EndpointSlice có thể giữ thông tin endpoint đang terminating với các condition tương ứng.
- Traffic routing bên ngoài cluster có thể cần thêm thời gian để quan sát thay đổi endpoint.
- Kết nối TCP/HTTP đang mở có thể tiếp tục tồn tại ngay cả khi endpoint không còn nhận kết nối mới.

Kiểm tra Service và EndpointSlice:

~~~bash
kubectl get service checkout-api -n production
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=checkout-api -o yaml
kubectl get pods -n production -l app=checkout-api -o wide
~~~

Khi debug, so sánh Pod Ready condition với EndpointSlice ready/serving/terminating. Nếu Pod Ready nhưng backend chưa xuất hiện trong hệ thống định tuyến bên ngoài, kiểm tra controller, ingress/Gateway hoặc service mesh đang đồng bộ endpoint.

## 5. Deployment rollout kết hợp với readiness

Deployment rolling update tạo Pod phiên bản mới theo Pod template. Readiness quyết định Pod mới có được xem là sẵn sàng để phục vụ hay không. Deployment dùng trạng thái availability để điều phối việc thay thế Pod cũ.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 4
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        version: v3
    spec:
      containers:
        - name: api
          image: example/checkout-api:3.2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Trong ví dụ:

- replicas: bốn Pod mong muốn.
- maxSurge: 1 cho phép có thêm tối đa một Pod vượt số replica mong muốn trong rollout.
- maxUnavailable: 0 yêu cầu Deployment không chủ động giảm số Pod available dưới mức mong muốn do chiến lược rollout.
- minReadySeconds: Pod phải giữ trạng thái Ready liên tục ít nhất 15 giây trước khi được tính là Available.
- progressDeadlineSeconds: Deployment được đánh dấu tiến triển thất bại nếu không có tiến triển trong thời gian quy định.

minReadySeconds không thay thế readiness probe. Probe xác định Pod Ready tại thời điểm kiểm tra; minReadySeconds yêu cầu trạng thái Ready được duy trì liên tục thêm một khoảng thời gian trước khi Deployment coi Pod là Available.

Readiness không kiểm tra chất lượng traffic theo phần trăm. Nó chỉ xác định endpoint đủ điều kiện nhận traffic. Nếu cần chuyển traffic 5%, 25%, 50% rồi 100%, cần thêm bộ điều khiển định tuyến có hỗ trợ weight.

## 6. Chuyển traffic bằng canary

Canary triển khai phiên bản mới bên cạnh phiên bản stable, sau đó chuyển một phần traffic đến canary để đánh giá. Quy trình phổ biến:

1. Tạo backend canary với label và Service riêng.
2. Chờ Pod canary hoàn tất startup và readiness.
3. Xác minh endpoint của Service canary có backend Ready.
4. Đặt một tỷ lệ traffic nhỏ đến canary.
5. Theo dõi lỗi, latency, saturation và chỉ số nghiệp vụ.
6. Tăng dần weight nếu kết quả đạt ngưỡng.
7. Chuyển toàn bộ traffic hoặc rollback về stable.

~~~mermaid
flowchart TD
    A["Deploy canary"] --> B["Chờ Pod Ready và backend healthy"]
    B --> C["Route 5% đến canary"]
    C --> D["Đo error rate, latency, saturation"]
    D --> E{"Đạt tiêu chí?"}
    E -->|"Có"| F["Tăng weight 25% → 50% → 100%"]
    E -->|"Không"| G["Đưa weight về 0%"]
    G --> H["Giữ stable và điều tra"]
    F --> I["Xác nhận phiên bản mới ổn định"]
    I --> J["Kết thúc backend cũ theo kế hoạch"]
~~~

### 6.1. Tách Service stable và canary

Dùng label rõ ràng để hai Service không vô tình chọn cùng toàn bộ Pod:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-stable
  namespace: production
spec:
  selector:
    app: checkout-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-canary
  namespace: production
spec:
  selector:
    app: checkout-api
    track: canary
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Pod stable và canary cần có label track tương ứng. Mỗi Service có EndpointSlice riêng, và chỉ endpoint Ready mới đủ điều kiện phục vụ traffic thông thường. Trước khi tăng weight, kiểm tra Service canary có endpoint Ready và backend có thể trả request thử nghiệm.

### 6.2. Ví dụ weight với Gateway API

Gateway API HTTPRoute có thể phân phối traffic giữa hai Service theo weight nếu Gateway implementation hỗ trợ tính năng tương ứng:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - shop.example.com
  rules:
    - backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
~~~

Trong ví dụ, tỷ lệ weight là 95:5. Đây là tỷ lệ định tuyến mục tiêu, không phải cam kết chính xác từng nhóm năm hoặc một trăm request. Phân phối thực tế phụ thuộc implementation, thuật toán cân bằng, connection reuse và lưu lượng đến.

Không phải mọi Ingress controller đều hỗ trợ trọng số theo cùng cách. Ingress API cơ bản không định nghĩa một trường weight chuẩn dùng chung cho mọi controller; nhiều giải pháp dùng annotation hoặc CRD riêng. Hãy kiểm tra API và tài liệu của controller đang chạy trước khi áp dụng cấu hình.

### 6.3. Tiêu chí tăng hoặc dừng canary

Không tăng traffic chỉ vì Pod Ready. Cần quan sát ít nhất:

- Tỷ lệ HTTP 5xx hoặc lỗi nghiệp vụ.
- P95/P99 latency của canary so với stable.
- CPU, memory, throttling và số request đồng thời.
- Connection pool wait và lỗi dependency.
- Restart count, readiness flapping và số endpoint.
- Tỷ lệ giao dịch thành công hoặc metric nghiệp vụ quan trọng.

Nếu canary có traffic quá ít, một vài lỗi có thể làm tỷ lệ phần trăm dao động mạnh. Cần đủ sample size và cửa sổ quan sát trước khi quyết định. Nếu lỗi nghiêm trọng xuất hiện, đưa weight về 0 hoặc rollback ngay theo runbook.

## 7. Blue-green: chuẩn bị backend rồi chuyển route

Blue-green duy trì hai môi trường:

- **Blue:** phiên bản đang phục vụ traffic.
- **Green:** phiên bản mới được triển khai và kiểm tra trước khi nhận traffic.

Khi green đạt readiness và các kiểm tra ngoài luồng thành công, bộ định tuyến chuyển traffic từ blue sang green. Có thể chuyển toàn bộ trong một lần hoặc dùng bước trung gian tùy hệ thống routing.

Quy trình:

1. Triển khai green với Service riêng.
2. Chờ Pod Ready, EndpointSlice có backend và kiểm tra smoke test.
3. Kiểm tra tương thích schema, config, Secret và dependency.
4. Chuyển route hoặc selector sang green.
5. Theo dõi lỗi và latency.
6. Giữ blue trong một khoảng thời gian rollback đã định.
7. Chỉ xóa blue khi không còn traffic và kết nối cần drain.

Blue-green giúp rollback nhanh bằng cách chuyển route lại blue, nhưng chỉ an toàn nếu phiên bản cũ và mới tương thích với schema dữ liệu trong giai đoạn chuyển tiếp. Nếu migration phá vỡ backward compatibility, quay lại phiên bản cũ có thể không còn an toàn.

## 8. Chuyển traffic cần tính đến kết nối đang mở

Readiness và weight routing chủ yếu ảnh hưởng việc chọn backend cho traffic mới. Các kết nối hiện hữu có thể vẫn gắn với Pod cũ:

- HTTP keep-alive có thể tái sử dụng TCP connection.
- HTTP/2 multiplex nhiều request trên một connection.
- WebSocket hoặc gRPC streaming có thể sống lâu.
- Client connection pool có thể giữ socket tới backend cũ.
- Load balancer hoặc proxy có thể cache endpoint trong một khoảng thời gian.

Vì vậy, giảm weight về 0 không nhất thiết làm mọi request đang chạy trên phiên bản cũ kết thúc ngay. Cần có chiến lược connection draining và thời gian chờ phù hợp.

### 8.1. Graceful termination

Khi Pod bị xóa, control plane và kubelet bắt đầu xử lý termination gần như đồng thời. EndpointSlice controller cập nhật endpoint với condition terminating; endpoint terminating thường có ready=False, trong khi serving có thể vẫn phản ánh ứng dụng còn phục vụ hay không. Cùng lúc đó, kubelet chạy lifecycle hook nếu có; sau khi hook hoàn tất, kubelet gửi tín hiệu kết thúc tiến trình và chờ trong terminationGracePeriodSeconds trước khi cưỡng bức kết thúc container. Việc cập nhật EndpointSlice và lan truyền thay đổi đến proxy/load balancer là bất đồng bộ, nên không có bảo đảm mọi bộ định tuyến đã ngừng gửi kết nối mới trước khi preStop bắt đầu.

Ứng dụng nên:

1. Nhận tín hiệu SIGTERM hoặc yêu cầu drain.
2. Ngừng nhận request/connection mới.
3. Hoàn tất request đang xử lý hoặc checkpoint công việc.
4. Đóng connection và flush dữ liệu cần thiết.
5. Thoát trước khi hết termination grace period.

Ví dụ cấu hình:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      image: example/checkout-api:3.2.0
      lifecycle:
        preStop:
          httpGet:
            path: /drain
            port: 8080
~~~

Endpoint /drain là logic do ứng dụng triển khai để ngừng nhận request mới hoặc báo cho server bắt đầu shutdown. Hook preStop không tự tạo cơ chế drain; nếu ứng dụng không hỗ trợ endpoint này, hook sẽ không đạt mục tiêu. Thời gian hook chạy cũng nằm trong termination grace period, nên cần tính đủ thời gian cho hook và xử lý request đang mở.

### 8.2. Không dựa vào một khoảng sleep cố định cho mọi hệ thống

Một số triển khai dùng preStop sleep để chờ EndpointSlice và load balancer cập nhật. Đây có thể là biện pháp đệm tạm thời, nhưng thời gian lan truyền không cố định và sleep không xác nhận traffic đã ngừng. Tốt hơn là tích hợp trạng thái drain với proxy/load balancer, theo dõi endpoint removal và đặt grace period dựa trên thời gian request dài nhất được hỗ trợ.

Với request dài hoặc stream, cần xác định giới hạn thời gian tối đa. Nếu request có thể chạy lâu hơn termination grace period, hệ thống cần cơ chế tiếp tục công việc, retry hoặc chuyển trạng thái để tránh mất tác vụ.

## 9. Readiness gates, load balancer và service mesh

Một số nền tảng có controller quản lý target registration hoặc proxy configuration. Trong những trường hợp đó, readiness gate có thể ngăn Pod được coi là Ready cho đến khi controller xác nhận điều kiện bên ngoài.

Ví dụ tình huống:

- Cloud load balancer cần đăng ký IP/port của Pod và đợi health check.
- Service mesh cần sidecar proxy nhận certificate và route configuration.
- Một controller cần xác nhận Pod đã được thêm vào một pool.
- Ứng dụng chỉ sẵn sàng sau khi cache warmup hoàn tất.

Cần xác định rõ bên nào cập nhật condition, điều kiện nào được kiểm tra, timeout bao lâu và điều gì xảy ra khi controller mất kết nối. Nếu controller ngừng hoạt động, readiness gate có thể giữ mọi Pod mới NotReady và rollout bị chặn.

Không đồng nhất readiness gate với traffic weight. Readiness gate quyết định Pod Ready condition; Gateway/mesh vẫn cần cấu hình routing policy để chuyển tỷ lệ traffic.

## 10. Trình tự triển khai an toàn

Một rollout có traffic shifting nên có các giai đoạn rõ ràng:

| Giai đoạn | Điều kiện tiếp tục | Hành động nếu không đạt |
|---|---|---|
| Chuẩn bị | Image, config, Secret và schema tương thích. | Dừng triển khai, sửa artifact hoặc migration. |
| Tạo backend mới | Pod được schedule và startup hoàn tất. | Kiểm tra image, resource, node và startup probe. |
| Xác nhận readiness | Pod Ready và EndpointSlice có endpoint phù hợp. | Kiểm tra readiness probe, gate và dependency. |
| Smoke test | Request kiểm tra thành công qua đường truy cập dự kiến. | Giữ traffic weight bằng 0, điều tra backend. |
| Canary nhỏ | Error/latency nằm trong ngưỡng. | Đưa weight về 0 và rollback. |
| Mở rộng traffic | Các cửa sổ quan sát liên tiếp đạt tiêu chí. | Giữ weight hoặc quay về stable. |
| Kết thúc phiên bản cũ | Không còn traffic mới, connection được drain. | Chờ thêm hoặc xử lý connection còn tồn tại. |
| Hoàn tất | Phiên bản mới ổn định, metric bình thường. | Duy trì phương án rollback trong thời gian quy định. |

Cần quy định ai hoặc controller nào quyết định tăng weight. Với progressive delivery, có thể dùng Argo Rollouts, Flagger hoặc tính năng của service mesh/Gateway controller. Dù dùng công cụ nào, tiêu chí metric và rollback phải được xác định trước khi triển khai.

## 11. Kiểm tra trong Kubernetes

Các lệnh dưới đây giúp xác minh trạng thái Pod, Deployment, Service và EndpointSlice:

~~~bash
# Xem rollout và số replica
kubectl rollout status deployment/checkout-api -n production
kubectl get deployment checkout-api -n production

# Theo dõi Pod và readiness
kubectl get pods -n production -l app=checkout-api -w

# Xem chi tiết probe, conditions và events
kubectl describe pod <pod-name> -n production

# Xem backend của stable và canary
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=checkout-stable -o wide
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=checkout-canary -o wide

# Xem cấu hình route
kubectl get httproute checkout -n production -o yaml

# Xem events gần nhất
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Khi kiểm tra kết quả:

- Xác nhận Pod mới Ready, không chỉ Running.
- Xác nhận EndpointSlice của Service canary có endpoint Ready/serving phù hợp.
- Kiểm tra HTTPRoute hoặc cấu hình controller đã nhận weight mới.
- Gửi smoke test qua hostname và đường routing thực tế, không chỉ gọi Pod IP.
- Đối chiếu access log hoặc metric để xác nhận request thực sự đến đúng phiên bản.
- Khi giảm traffic phiên bản cũ, theo dõi connection còn mở và trạng thái termination.

Đếm Pod không đủ chứng minh traffic đã chuyển. Cần quan sát cả trạng thái control plane (route config, EndpointSlice) và dữ liệu traffic thực tế (access log, request counter, version label).

## 12. Các lỗi thường gặp khi kết hợp readiness và traffic shifting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Pod Ready nhưng canary không nhận traffic | Route chưa cập nhật, Service selector sai hoặc Gateway chưa reconcile. | Kiểm tra HTTPRoute, controller status và EndpointSlice. |
| Weight đã tăng nhưng canary trả 503 | Backend chưa có endpoint Ready hoặc proxy chưa nhận cấu hình. | Giữ/dừng weight, kiểm tra service endpoints và controller. |
| Pod liên tục Ready/NotReady | Probe quá nhạy hoặc dependency dao động. | Đo latency probe, điều chỉnh threshold và readiness semantics. |
| Rollout không tiến triển | Pod mới không Ready, readiness gate chưa True hoặc thiếu capacity. | Kiểm tra Pod conditions, events và controller cập nhật gate. |
| Phiên bản cũ vẫn nhận request sau khi weight về 0 | Kết nối keep-alive, HTTP/2, stream hoặc proxy cache. | Drain connection, đặt timeout và theo dõi traffic thực tế. |
| Traffic dồn vào ít Pod | Một số endpoint NotReady hoặc session affinity/connection reuse làm lệch phân phối. | Kiểm tra endpoint count, connection distribution và routing policy. |
| Rollback nhưng ứng dụng lỗi | Schema hoặc dữ liệu không tương thích ngược. | Dùng migration tương thích nhiều phiên bản và quy trình rollback dữ liệu. |
| Pod bị kill trước khi xử lý xong request | Grace period quá ngắn hoặc app không xử lý SIGTERM/drain. | Tăng grace period hợp lý, triển khai graceful shutdown và kiểm tra request duration. |

## 13. Những hiểu lầm thường gặp

- **“Pod Ready nghĩa là traffic đã đến Pod.”** Ready chỉ cho biết endpoint đủ điều kiện; routing controller và dataplane còn phải cập nhật.
- **“Service tự chia traffic 5%/95%.”** Service cơ bản không định nghĩa weighted routing giữa phiên bản; cần Gateway, ingress controller hoặc service mesh hỗ trợ.
- **“Readiness probe thành công là đủ để canary an toàn.”** Cần smoke test và metric thực tế trước khi tăng weight.
- **“Giảm weight về 0 sẽ đóng mọi kết nối tới phiên bản cũ.”** Connection hiện hữu có thể tiếp tục tồn tại.
- **“minReadySeconds là thời gian probe.”** Đây là khoảng Pod phải giữ Ready liên tục trước khi Deployment coi là Available.
- **“Readiness gate tự được Kubernetes cập nhật.”** Một controller hoặc thành phần tích hợp phải cập nhật custom Pod condition.
- **“PDB điều khiển rolling update.”** Deployment dùng maxSurge/maxUnavailable cho rollout; PDB chủ yếu điều tiết eviction tự nguyện qua Eviction API.
- **“preStop tự drain connection.”** Hook chỉ chạy hành động được cấu hình; ứng dụng/proxy phải triển khai logic drain.
- **“Rollback luôn an toàn.”** Migration schema và dữ liệu phải tương thích với cả phiên bản cũ và mới trong thời gian chuyển tiếp.
- **“Weight 5 nghĩa chính xác 5 trong mỗi 100 request.”** Weight là tỷ lệ mục tiêu; connection reuse, thuật toán proxy và mẫu traffic khiến phân phối thực tế có thể khác.

## 14. Câu hỏi tự kiểm tra

1. Readiness probe điều khiển điều kiện nào và khác traffic weight ra sao?
2. Vì sao Pod Ready chưa chứng minh Gateway hoặc load balancer đã chuyển traffic tới Pod?
3. EndpointSlice liên kết Pod readiness với Service như thế nào?
4. Readiness gate dùng khi nào và thành phần nào phải cập nhật custom Pod condition?
5. minReadySeconds khác readinessProbe ở điểm nào?
6. Deployment maxSurge và maxUnavailable phối hợp với readiness như thế nào trong rolling update?
7. Canary cần kiểm tra những metric nào trước khi tăng traffic weight?
8. Vì sao HTTP keep-alive hoặc gRPC stream có thể tiếp tục tới phiên bản cũ sau khi weight về 0?
9. preStop, SIGTERM và terminationGracePeriodSeconds phối hợp ra sao để drain request?
10. Vì sao rollback cần xem xét tính tương thích schema và dữ liệu?

Kết hợp điều kiện sẵn sàng với chuyển hướng lưu lượng đòi hỏi kiểm soát cả backend lẫn bộ định tuyến. Readiness probe và readiness gates xác nhận Pod đủ điều kiện phục vụ; EndpointSlice và dataplane cập nhật danh sách endpoint; Deployment quản lý thay thế Pod; Gateway, ingress hoặc service mesh điều chỉnh tỷ lệ traffic; graceful shutdown giúp phiên bản cũ kết thúc mà không làm rơi request đang xử lý. Khi từng bước có điều kiện kiểm chứng và tiêu chí rollback rõ ràng, việc cập nhật ứng dụng có thể diễn ra từ từ, quan sát được và phục hồi có kiểm soát.

