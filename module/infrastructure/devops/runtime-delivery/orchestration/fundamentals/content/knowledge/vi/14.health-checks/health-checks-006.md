# Loại bản sao chưa sẵn sàng khỏi luồng nhận yêu cầu

Một Pod có thể đang chạy nhưng chưa đủ điều kiện xử lý request. Ứng dụng có thể còn khởi tạo cache, tải mô hình, mở kết nối tới database hoặc đang quá tải. Nếu Service tiếp tục gửi request tới Pod đó, người dùng có thể gặp timeout, lỗi 5xx hoặc dữ liệu không nhất quán.

Kubernetes dùng **readiness** để biểu thị một Pod có thể nhận lưu lượng hay chưa. Khi readiness chuyển sang false, EndpointSlice đánh dấu endpoint tương ứng chưa sẵn sàng và dataplane của Service ngừng chọn endpoint đó cho các kết nối mới theo hành vi thông thường. Pod vẫn có thể tiếp tục chạy và phục hồi; readiness không tự restart container.

## 1. Readiness là điều kiện nhận traffic

Readiness trả lời câu hỏi: **Pod này có thể xử lý loại request mà Service gửi tới ngay lúc này không?**

Một Pod có thể chưa sẵn sàng trong nhiều tình huống:

- Ứng dụng chưa hoàn tất khởi tạo hoặc chưa tải xong dữ liệu cần thiết.
- Pool kết nối tới database hoặc hệ thống phụ thuộc chưa được thiết lập.
- Cache hoặc mô hình cần thiết chưa được nạp.
- Tiến trình đang quá tải và tạm thời không thể nhận thêm request.
- Ứng dụng đang drain để dừng có trật tự.
- Một thành phần bắt buộc trong cùng Pod chưa sẵn sàng.

Readiness cho phép tách trạng thái **đang chạy** khỏi trạng thái **có thể phục vụ**. Một container có thể ở trạng thái `Running` nhưng Pod vẫn có `Ready=False`.

| Trạng thái | Ý nghĩa | Service xử lý endpoint thế nào? |
| --- | --- | --- |
| Container đang chạy, readiness thành công | Tiến trình hoạt động và báo có thể nhận request | Endpoint có thể được chọn để nhận traffic |
| Container đang chạy, readiness thất bại | Tiến trình còn sống nhưng chưa thể phục vụ | Endpoint được đánh dấu chưa sẵn sàng và thông thường bị loại khỏi lựa chọn của Service |
| Container đang khởi tạo với startup probe | Chưa xác nhận hoàn tất startup | Readiness chưa được đánh giá cho tới khi startup probe thành công |
| Container bị liveness probe kết luận không khỏe | Tiến trình được xem là không thể tiếp tục hoạt động bình thường | Kubelet kết thúc container; restart policy quyết định việc khởi động lại |

Readiness không phải cơ chế sửa lỗi. Nó bảo vệ luồng request khỏi một bản sao chưa thể phục vụ và cho ứng dụng thời gian phục hồi. Nếu tất cả Pod đều không sẵn sàng, Service sẽ không có endpoint sẵn sàng để phục vụ request.

## 2. Đường đi từ readiness tới Service

Readiness probe được kubelet thực hiện trên node. Kết quả probe cập nhật trạng thái container; trạng thái các container và readiness gate được tổng hợp thành điều kiện `Ready` của Pod. EndpointSlice controller theo dõi Pod và Service selector, sau đó cập nhật điều kiện endpoint. Dataplane của Service sử dụng endpoint sẵn sàng để chuyển tiếp kết nối.

```mermaid
flowchart TD
    A[Kubelet chạy readiness probe] --> B{Probe thành công?}
    B -->|Có| C[Container Ready]
    B -->|Không| D[Container NotReady]
    C --> E{Tất cả container và readiness gate đạt?}
    D --> F[Pod Ready=False]
    E -->|Có| G[Pod Ready=True]
    E -->|Không| F
    G --> H[EndpointSlice endpoint ready=true]
    F --> I[EndpointSlice endpoint ready=false]
    H --> J[Service dataplane có thể chọn endpoint]
    I --> K[Service dataplane loại endpoint khỏi traffic mới]
```

Các thành phần liên quan:

1. **Kubelet:** chạy probe theo cấu hình trong Pod spec và cập nhật trạng thái container.
2. **Pod status:** phản ánh `ContainersReady`, `Ready` và các condition liên quan.
3. **EndpointSlice controller:** xác định các Pod khớp selector của Service và cập nhật endpoint cùng condition.
4. **Service dataplane:** kube-proxy hoặc dataplane thay thế như eBPF cập nhật quy tắc chuyển tiếp tới endpoint phù hợp.
5. **Ingress/Gateway (nếu có):** gửi request tới Service; Service tiếp tục chọn endpoint theo trạng thái hiện hành.

Service không tự gửi HTTP health check tới từng Pod. Service dựa vào endpoint và điều kiện readiness được Kubernetes công bố. CNI cung cấp kết nối mạng Pod; readiness và EndpointSlice quyết định Pod nào được xem là endpoint sẵn sàng cho Service.

### EndpointSlice thể hiện trạng thái endpoint

EndpointSlice có các condition thường gặp:

| Condition | Ý nghĩa |
| --- | --- |
| `ready` | Endpoint có thể nhận traffic thông thường. Đây là trạng thái tiện dụng, thường tương ứng endpoint đang serving và không terminating |
| `serving` | Endpoint có đang phục vụ hay không; hữu ích khi endpoint đang trong quá trình kết thúc |
| `terminating` | Endpoint đang kết thúc vòng đời |

Khi Pod chưa sẵn sàng, `ready` thường là false. Khi Pod bị xóa, endpoint có thể được đánh dấu `terminating=true` và `ready=false`; condition `serving` giúp dataplane hoặc client nhận biết endpoint còn phục vụ trong giai đoạn kết thúc hay không.

Có thể quan sát bằng lệnh:

```bash
kubectl get pods -l app=orders -o wide
kubectl get endpointslices -l kubernetes.io/service-name=orders -o yaml
```

EndpointSlice có thể chứa nhiều endpoint và được chia thành nhiều object khi nhóm backend lớn. Hãy kiểm tra toàn bộ EndpointSlice theo label của Service thay vì chỉ đọc một object.

## 3. Readiness probe

`readinessProbe` nằm trong cấu hình container của Pod spec. Kubelet chạy probe định kỳ để quyết định container có sẵn sàng nhận traffic hay không.

Kubernetes hỗ trợ các kiểu probe phổ biến:

| Kiểu probe | Cách kiểm tra | Khi phù hợp |
| --- | --- | --- |
| HTTP GET | Gửi HTTP request tới path và port của container | Ứng dụng có endpoint health như `/readyz` |
| TCP socket | Thử mở kết nối TCP tới port | Ứng dụng không có HTTP health endpoint nhưng có cổng lắng nghe |
| Exec | Chạy lệnh bên trong container; exit code `0` là thành công | Cần kiểm tra điều kiện nội bộ bằng lệnh nhẹ |
| gRPC | Gọi gRPC Health Checking Protocol | Ứng dụng cung cấp health service tương thích |

### Ví dụ Deployment có readiness probe

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders:1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
              scheme: HTTP
            initialDelaySeconds: 3
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

Endpoint `/readyz` phải được ứng dụng triển khai. Nó nên trả về mã HTTP thành công khi instance có thể phục vụ và mã lỗi khi instance cần tạm ngừng nhận request. Ví dụ dùng `successThreshold: 2` để yêu cầu hai lần kiểm tra thành công liên tiếp trước khi đánh dấu lại sẵn sàng, giúp giảm hiện tượng bật/tắt readiness quá nhanh.

`initialDelaySeconds` trì hoãn lần probe đầu; `periodSeconds` xác định chu kỳ; `timeoutSeconds` giới hạn thời gian chờ; `failureThreshold` là số lần thất bại liên tiếp trước khi chuyển sang không sẵn sàng. `successThreshold` là số lần thành công liên tiếp để phục hồi trạng thái; readiness probe có thể đặt giá trị lớn hơn một.

Nếu không khai báo readiness probe, container được xem là sẵn sàng khi nó đang chạy và không có điều kiện readiness khác ngăn Pod. Với ứng dụng có giai đoạn khởi tạo hoặc phụ thuộc bên ngoài, mặc định này có thể khiến traffic tới quá sớm.

### Chọn nội dung endpoint readiness

Endpoint readiness nên kiểm tra các điều kiện thật sự quyết định khả năng xử lý request, ví dụ:

- Server HTTP đã bind port và hoàn tất khởi tạo.
- Các route và thành phần cốt lõi đã được đăng ký.
- Cache hoặc dữ liệu bắt buộc đã sẵn sàng.
- Dependency bắt buộc có thể truy cập nếu request không thể xử lý khi dependency đó mất.
- Hàng đợi nội bộ hoặc giới hạn concurrency còn khả năng nhận thêm công việc.

Không nên biến readiness thành một bài kiểm tra tích hợp quá sâu gọi nhiều dịch vụ mỗi vài giây. Nếu mọi Pod kiểm tra cùng một dependency đang gặp sự cố, tất cả có thể cùng chuyển NotReady, làm dịch vụ mất toàn bộ endpoint dù một phần request vẫn có thể xử lý. Hãy phân biệt dependency bắt buộc với dependency tùy chọn và tránh tạo tải kiểm tra lớn lên hệ thống phụ thuộc.

Readiness endpoint nên nhẹ, có thời gian phản hồi ổn định và không yêu cầu thông tin xác thực từ client bên ngoài. Không trả chi tiết nội bộ, password, token hoặc thông tin hạ tầng trong body health response.

## 4. Phân biệt readiness, liveness và startup probe

Ba probe có mục đích khác nhau. Dùng sai probe có thể biến một lỗi dependency tạm thời thành vòng lặp restart hoặc khiến Pod nhận request trước khi sẵn sàng.

| Probe | Câu hỏi | Khi thất bại | Ảnh hưởng tới traffic |
| --- | --- | --- | --- |
| Readiness | Instance có thể nhận request không? | Container chuyển NotReady; Pod có thể chuyển Ready=False | Endpoint bị loại khỏi lựa chọn thông thường của Service |
| Liveness | Tiến trình còn hoạt động đúng và có thể tự phục hồi không? | Kubelet kết thúc container; restart policy quyết định khởi động lại | Container có thể ngừng phục vụ trong lúc restart |
| Startup | Ứng dụng đã hoàn tất giai đoạn khởi động chưa? | Kubelet kết thúc container nếu vượt ngưỡng thất bại | Readiness/liveness chưa chạy cho tới khi startup probe thành công |

Một cấu hình có thể dùng cả ba:

```yaml
containers:
  - name: api
    image: example.com/commerce/orders:1.0
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /startupz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
      successThreshold: 2
    livenessProbe:
      httpGet:
        path: /livez
        port: http
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
```

Startup probe cho ứng dụng tối đa khoảng 150 giây theo lịch kiểm tra trong ví dụ trước khi bị coi là khởi động thất bại; thời gian thực tế còn phụ thuộc thời điểm chạy probe và timeout. Trong thời gian startup chưa thành công, kubelet chưa chạy readiness và liveness probe. Khi startup thành công, hai probe còn lại bắt đầu hoạt động theo cấu hình.

Liveness nên kiểm tra trạng thái nội bộ mà nếu thất bại thì restart có khả năng khôi phục tiến trình, chẳng hạn event loop bị treo hoặc deadlock. Nếu liveness phụ thuộc trực tiếp vào database hoặc API bên ngoài, một sự cố dependency có thể khiến tất cả Pod restart liên tục, làm tăng tải và kéo dài sự cố.

### Readiness không restart container

Nếu `/readyz` trả lỗi nhưng `/livez` vẫn thành công, kubelet đánh dấu container NotReady nhưng giữ tiến trình chạy. Khi dependency hồi phục và readiness probe thành công đủ số lần, Pod có thể trở lại Ready và endpoint được đưa lại vào Service.

Nếu liveness thất bại vượt `failureThreshold`, kubelet kết thúc container. Với Deployment, StatefulSet và DaemonSet, Pod template dùng `restartPolicy: Always`, nên kubelet sẽ khởi động lại container trong cùng Pod. Pod UID có thể không đổi trong lần container restart này.

## 5. Cách thiết lập ngưỡng và thời gian probe

Các tham số cần được chọn theo thời gian khởi tạo và đặc tính ứng dụng:

| Trường | Ý nghĩa | Cách cân nhắc |
| --- | --- | --- |
| `initialDelaySeconds` | Chờ trước khi chạy probe lần đầu | Dùng khi không có startup probe và ứng dụng cần thời gian khởi động; tránh đặt quá dài nếu readiness cần phát hiện lỗi sớm |
| `periodSeconds` | Khoảng thời gian giữa các lần probe | Chu kỳ ngắn phát hiện nhanh hơn nhưng tạo thêm request/command |
| `timeoutSeconds` | Thời gian tối đa cho một lần probe | Phải lớn hơn độ trễ bình thường của endpoint nhưng đủ ngắn để phát hiện treo |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi probe thất bại | Tăng ngưỡng để giảm false positive do jitter; đổi lại phát hiện chậm hơn |
| `successThreshold` | Số lần thành công liên tiếp để khôi phục | Readiness có thể dùng để tránh endpoint dao động; liveness/startup yêu cầu giá trị 1 |
| `terminationGracePeriodSeconds` | Thời gian kết thúc container khi probe liveness/startup thất bại hoặc Pod bị dừng, tùy cấu hình | Cho ứng dụng cơ hội đóng kết nối và hoàn tất tác vụ |

Mặc định thường gặp của probe là `periodSeconds: 10`, `timeoutSeconds: 1`, `failureThreshold: 3`, `successThreshold: 1` và `initialDelaySeconds: 0`. Hãy khai báo rõ giá trị phù hợp thay vì dựa vào mặc định cho mọi ứng dụng.

Probe quá nhạy có thể đánh dấu Pod NotReady do một lần chậm ngắn; probe quá lỏng có thể tiếp tục gửi traffic tới instance đã hỏng. Nên đo latency của health endpoint dưới tải, thử khi dependency chậm và kiểm tra hành vi khi node bận.

## 6. Pod Ready, readiness gates và Deployment availability

Pod có các condition riêng. `ContainersReady` cho biết các container trong Pod đã sẵn sàng; `Ready` phản ánh Pod có đủ điều kiện được xem là sẵn sàng hay không. Pod Ready thường yêu cầu các container sẵn sàng và mọi condition trong `readinessGates` đều true.

### Readiness gates

`readinessGates` cho phép thêm condition do controller bên ngoài quản lý. Ví dụ, một hệ thống cần đợi sidecar proxy được cấu hình hoặc cần xác nhận đăng ký vào hệ thống discovery ngoài cluster có thể dùng custom condition.

```yaml
spec:
  readinessGates:
    - conditionType: "network.example.com/ready"
  containers:
    - name: app
      image: example.com/apps/app:1.0
      readinessProbe:
        httpGet:
          path: /readyz
          port: 8080
```

Controller chịu trách nhiệm cập nhật condition `network.example.com/ready` trên Pod status. Nếu condition chưa được đặt thành true, Pod vẫn không Ready ngay cả khi readiness probe của container thành công. Không khai báo readiness gate nếu không có controller hoặc thành phần sẽ cập nhật condition đó.

### minReadySeconds khác với readiness probe

Deployment có `minReadySeconds` để yêu cầu Pod duy trì trạng thái Ready liên tục trong một khoảng thời gian trước khi được tính là Available. Trường này ảnh hưởng đánh giá tiến độ rollout và availability của Deployment; nó không thay thế readiness probe và không trực tiếp trì hoãn việc endpoint được đánh dấu ready.

Nếu Pod Ready ngay sau một lần probe thành công nhưng ứng dụng thường lỗi lại sau vài giây, `minReadySeconds` có thể giúp Deployment không đánh dấu replica là Available quá sớm. Tuy nhiên, Service vẫn dựa trên readiness/EndpointSlice để lựa chọn endpoint.

## 7. Service và EndpointSlice loại Pod chưa sẵn sàng

Service chọn Pod bằng selector. EndpointSlice controller theo dõi các Pod đó và công bố endpoint cùng trạng thái. Khi Pod Ready=False, endpoint thường được đánh dấu `ready: false`.

Ví dụ Service trỏ tới ba replica:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Giả sử ba Pod `orders-a`, `orders-b`, `orders-c` cùng khớp selector. Nếu readiness của `orders-b` thất bại:

| Pod | Pod Ready | EndpointSlice ready | Service chọn cho kết nối mới? |
| --- | --- | --- | --- |
| `orders-a` | True | True | Có |
| `orders-b` | False | False | Không theo hành vi thông thường |
| `orders-c` | True | True | Có |

Khi readiness của `orders-b` phục hồi, EndpointSlice được cập nhật và dataplane có thể đưa endpoint trở lại tập backend. Việc cập nhật có độ trễ do kubelet, API server, EndpointSlice controller và dataplane cần đồng bộ trạng thái.

### publishNotReadyAddresses

Service có `publishNotReadyAddresses: true` yêu cầu công bố endpoint kể cả khi Pod chưa Ready. Cấu hình này có thể hữu ích cho discovery các thành viên StatefulSet cần nhìn thấy nhau trong lúc khởi tạo. Nó thay đổi ngữ nghĩa readiness thông thường của endpoint; không bật cho Service phục vụ request người dùng nếu không hiểu rõ tác động.

### Truy cập trực tiếp Pod IP

Readiness loại endpoint khỏi luồng Service thông thường. Nếu client gọi thẳng Pod IP, dùng host networking hoặc một cơ chế discovery khác không dựa vào EndpointSlice readiness, request vẫn có thể tới Pod NotReady. Vì vậy, ứng dụng nên dùng Service/Gateway hoặc cơ chế discovery có xử lý trạng thái sẵn sàng, trừ khi có lý do rõ ràng để truy cập Pod trực tiếp.

## 8. Readiness trong rollout

Khi Deployment cập nhật Pod template, controller tạo ReplicaSet mới và thay thế replica theo `strategy`. Readiness giúp Deployment biết Pod mới đã có thể phục vụ hay chưa.

Ví dụ chiến lược rolling update:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 4
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.com/commerce/orders:2.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
```

Deployment có thể tạo thêm tối đa một Pod vượt số replica mong muốn (`maxSurge: 1`) và cho phép tối đa một replica không khả dụng trong quá trình cập nhật (`maxUnavailable: 1`). Pod mới chưa Ready không được tính là replica khả dụng; controller sẽ chờ readiness trước khi tiếp tục thay thế theo chiến lược.

Nếu readiness endpoint cấu hình sai hoặc ứng dụng không bao giờ báo sẵn sàng, rollout có thể dừng tiến triển. `progressDeadlineSeconds` có thể xác định thời gian Deployment chờ tiến độ trước khi báo condition `ProgressDeadlineExceeded`; nó không tự rollback phiên bản.

Readiness giúp bảo vệ traffic trong rollout, còn `maxSurge`, `maxUnavailable`, `minReadySeconds` và `progressDeadlineSeconds` điều khiển cách Deployment tiến hành và đánh giá cập nhật.

## 9. Ngừng nhận traffic và graceful shutdown

Khi Pod bị xóa hoặc thay thế, Kubernetes bắt đầu quá trình termination. EndpointSlice cập nhật trạng thái endpoint để Service ngừng chọn Pod đang kết thúc cho traffic mới. Kubelet chạy `preStop` hook nếu có, gửi `SIGTERM` và chờ trong `terminationGracePeriodSeconds`; sau thời hạn, tiến trình còn chạy có thể bị kết thúc cưỡng bức.

Ứng dụng cần phối hợp readiness và shutdown:

1. Khi nhận tín hiệu bắt đầu drain, ứng dụng chuyển trạng thái readiness sang false để không nhận thêm request mới.
2. EndpointSlice và dataplane cần thời gian cập nhật; ứng dụng có thể tiếp tục hoàn tất các request đang xử lý.
3. Ứng dụng ngừng nhận kết nối mới, đóng listener hoặc báo trạng thái draining theo thiết kế.
4. Khi nhận `SIGTERM`, ứng dụng đóng connection pool, flush dữ liệu và kết thúc tác vụ đang chạy trong giới hạn grace period.
5. Nếu quá thời hạn, kubelet có thể gửi `SIGKILL`.

`preStop` hook chạy trong thời gian grace period và không làm thời hạn này tự tăng thêm. Nếu hook dùng để yêu cầu ứng dụng drain, cần tính thời gian hook, propagation của endpoint và thời gian hoàn tất request trong cùng ngân sách termination.

Readiness không đóng các kết nối TCP đang tồn tại. Nó chủ yếu ảnh hưởng việc chọn endpoint cho kết nối mới. HTTP keep-alive, WebSocket, gRPC stream hoặc kết nối dài có thể tiếp tục tồn tại; ứng dụng hoặc proxy cần chính sách drain phù hợp để kết thúc chúng có trật tự.

Không nên thêm một khoảng `sleep` cố định vào mọi Pod như cách duy nhất để drain. Thời gian lan truyền endpoint khác nhau theo cluster và dataplane. Hãy đo thực tế, dùng tín hiệu readiness/shutdown của ứng dụng và đặt grace period phù hợp.

## 10. Readiness, autoscaling và khả năng phục vụ

Readiness và autoscaling có liên quan nhưng không thay thế nhau:

- Readiness loại Pod không thể nhận request khỏi tập endpoint.
- Horizontal Pod Autoscaler (HPA) điều chỉnh số replica dựa trên metric và chính sách scale.
- Scheduler tìm node phù hợp cho Pod mới.
- Cluster Autoscaler hoặc cơ chế cấp node có thể bổ sung năng lực khi cluster thiếu chỗ, nếu được cài và cấu hình.

Nếu một dependency chung bị lỗi khiến tất cả Pod NotReady, HPA tăng replica có thể không giải quyết được nguyên nhân và còn tạo thêm kết nối tới dependency đang quá tải. Cần xác định metric phản ánh tải thật và giới hạn retry để tránh khuếch đại sự cố.

Readiness cũng có thể ảnh hưởng metric trung bình của HPA khi metric được tính trên các Pod đang có dữ liệu. Hãy kiểm tra metric adapter, trạng thái Pod và cách HPA xử lý metric thiếu trước khi kết luận rằng NotReady sẽ tự kích hoạt scale up.

## 11. Những sai lầm thường gặp khi viết readiness check

- **Dùng cùng một endpoint cho readiness và liveness:** nếu endpoint kiểm tra dependency bên ngoài, một sự cố dependency có thể làm container bị restart hàng loạt. Hãy tách tiêu chí phục vụ và tiêu chí tiến trình còn sống.
- **Readiness luôn trả 200 ngay khi process mở port:** Pod có thể nhận traffic trước khi khởi tạo xong dữ liệu hoặc dependency bắt buộc.
- **Readiness kiểm tra quá nhiều dịch vụ:** probe có thể tạo tải kiểm tra và làm mọi replica cùng NotReady khi một hệ thống dùng chung gặp sự cố.
- **Probe chạy quá thường xuyên hoặc timeout quá ngắn:** node bận hoặc độ trễ mạng nhỏ có thể gây flapping.
- **Không kiểm tra mọi container trong Pod:** sidecar chưa sẵn sàng có thể làm Pod chưa Ready dù container ứng dụng chính đã khỏe.
- **Dùng `exec` probe quá nặng:** lệnh tạo process hoặc quét filesystem liên tục có thể tiêu tốn CPU và làm node quá tải.
- **Quên Service selector:** Pod Ready nhưng không khớp selector thì không trở thành endpoint của Service.
- **Bật `publishNotReadyAddresses` cho Service người dùng:** có thể công bố Pod chưa sẵn sàng và làm mất tác dụng loại endpoint thông thường.
- **Cho rằng readiness chấm dứt kết nối đang mở:** kết nối hiện hữu có thể tiếp tục; cần graceful shutdown hoặc connection draining.
- **Cho rằng `minReadySeconds` thay thế readiness probe:** trường này chỉ điều chỉnh cách Deployment tính Available, không kiểm tra sức khỏe container.

## 12. Chẩn đoán khi Pod chưa sẵn sàng hoặc vẫn nhận traffic

Khi một Pod NotReady nhưng request vẫn tới đó, hoặc Pod Ready nhưng không nhận traffic, hãy lần theo trạng thái từ probe tới EndpointSlice và dataplane.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Pod `Running` nhưng `0/1 Ready` | Readiness probe thất bại, container chưa ready hoặc readiness gate chưa true | `kubectl describe pod`; kiểm tra probe, `ContainersReady`, `Ready` và custom conditions |
| Pod Ready=False nhưng probe không báo lỗi | Readiness gate hoặc container khác trong Pod chưa sẵn sàng | Kiểm tra toàn bộ container status và `spec.readinessGates` |
| Pod NotReady vẫn nhận request qua Service | Client gọi Pod IP trực tiếp, `publishNotReadyAddresses`, endpoint/dataplane chưa đồng bộ hoặc client dùng kết nối cũ | Kiểm tra EndpointSlice conditions, Service spec, route và connection reuse |
| Pod Ready nhưng Service không có endpoint | Label không khớp selector, sai namespace hoặc EndpointSlice chưa được cập nhật | `kubectl describe service`; kiểm tra Pod labels và EndpointSlice |
| EndpointSlice ready=false dù Pod có vẻ khỏe | Pod condition chưa true, sidecar chưa ready hoặc readiness gate thiếu | `kubectl get pod -o yaml`; xem `conditions` và container statuses |
| Rollout dừng ở phiên bản mới | Pod mới không Ready, image/config lỗi hoặc probe endpoint sai | `kubectl rollout status`; `kubectl describe deployment`; xem Pod events/logs |
| Pod liên tục chuyển Ready/NotReady | Probe flapping, timeout quá ngắn, ứng dụng quá tải hoặc dependency chập chờn | Kiểm tra probe events, latency endpoint, resource pressure và log ứng dụng |
| Pod bị restart khi chỉ dependency ngoài bị lỗi | Liveness probe kiểm tra dependency không phù hợp | Tách readiness khỏi liveness và kiểm tra nguyên nhân restart |
| Pod bị kết thúc trước khi hoàn tất request | Grace period quá ngắn, shutdown handler không drain hoặc `preStop` mất nhiều thời gian | Kiểm tra termination events, SIGTERM handling và thời gian xử lý request |

Các lệnh thường dùng:

```bash
# Xem trạng thái readiness và restart count
kubectl get pods -l app=orders -o wide

# Xem probe failure, condition và sự kiện
kubectl describe pod <pod-name>

# Xem Pod condition chi tiết
kubectl get pod <pod-name> -o jsonpath='{.status.conditions}'

# Kiểm tra Service selector và endpoint
kubectl describe service orders
kubectl get endpointslices -l kubernetes.io/service-name=orders -o yaml

# Kiểm tra rollout
kubectl rollout status deployment/orders
kubectl describe deployment orders

# Xem log ứng dụng và container trước đó nếu có restart
kubectl logs <pod-name> -c api
kubectl logs <pod-name> -c api --previous
```

Nếu endpoint bị đánh dấu NotReady nhưng client vẫn nhận traffic, kiểm tra client có gọi qua Service hay Pod IP, Service có `publishNotReadyAddresses` không, và dataplane đã nhận EndpointSlice update chưa. Cũng cần phân biệt request mới với kết nối đã được thiết lập trước khi readiness chuyển false.

## 13. Những nhầm lẫn thường gặp

- **Pod Running nghĩa là có thể nhận traffic:** không đúng. Pod có thể Running nhưng Ready=False.
- **Readiness thất bại sẽ restart container:** không đúng. Readiness loại endpoint khỏi traffic; liveness hoặc startup probe mới có thể khiến kubelet kết thúc container.
- **Service tự kiểm tra HTTP health của Pod:** không đúng. Kubelet chạy probe, Pod condition và EndpointSlice truyền trạng thái tới dataplane.
- **Pod Ready=True luôn có nghĩa mọi dependency đều khỏe:** không đúng. Điều đó phụ thuộc logic readiness do ứng dụng và readiness gates định nghĩa.
- **Readiness ngăn mọi kết nối tới Pod:** không đúng. Nó ảnh hưởng lựa chọn endpoint của Service; truy cập trực tiếp Pod IP hoặc kết nối đang mở có thể vẫn hoạt động.
- **Readiness chuyển false sẽ lập tức cập nhật mọi node:** không đúng. Trạng thái cần được truyền qua API, EndpointSlice controller và dataplane; có độ trễ lan truyền.
- **Liveness nên kiểm tra database để biết ứng dụng có phục vụ được không:** thường không phù hợp. Dependency lỗi có thể khiến toàn bộ container restart và làm sự cố nặng hơn.
- **`minReadySeconds` là thời gian chờ trước khi Service gửi traffic:** không đúng. Nó ảnh hưởng Deployment availability, không thay thế endpoint readiness.
- **`publishNotReadyAddresses` chỉ là tùy chọn DNS vô hại:** không đúng. Nó thay đổi cách công bố endpoint chưa sẵn sàng và cần dùng đúng mục đích discovery.

## Tự kiểm tra

**Tình huống 1:** Một Pod ở trạng thái `Running` nhưng `0/1 Ready`. Readiness probe `/readyz` trả HTTP 503 vì ứng dụng chưa tải xong cache. Pod có bị restart không? Service xử lý endpoint đó thế nào?

**Tình huống 2:** Một API không truy cập được database trong 30 giây. Nếu readiness và liveness cùng kiểm tra database, điều gì có thể xảy ra? Nên tách hai endpoint ra sao?

**Tình huống 3:** EndpointSlice cho Service `orders` có một endpoint `ready=false`, nhưng một client vẫn nhận response từ Pod đó. Hãy nêu các khả năng cần kiểm tra.

**Tình huống 4:** Deployment cập nhật phiên bản mới nhưng rollout không tiến triển vì Pod mới không Ready. Những trường và trạng thái nào giúp chẩn đoán?

**Tình huống 5:** Khi Pod bị xóa, ứng dụng cần hoàn tất request đang mở trước khi dừng. Vì sao readiness đơn lẻ chưa đủ và cần phối hợp cơ chế nào?

Gợi ý trả lời:

1. Pod không bị restart chỉ vì readiness thất bại. Pod Ready=False và endpoint thường được đánh dấu ready=false nên Service ngừng chọn endpoint cho kết nối mới; container vẫn chạy để hoàn tất khởi tạo.
2. Readiness thất bại sẽ loại Pod khỏi traffic; liveness cũng thất bại có thể khiến kubelet restart container hàng loạt dù nguyên nhân là database. Readiness nên kiểm tra khả năng nhận request; liveness nên kiểm tra tiến trình nội bộ có thể tự phục hồi.
3. Client có thể gọi Pod IP trực tiếp, Service bật `publishNotReadyAddresses`, dataplane chưa nhận thay đổi EndpointSlice hoặc client đang dùng kết nối TCP/HTTP đã mở trước đó. Kiểm tra Service, EndpointSlice, dataplane và đường đi request.
4. Kiểm tra `kubectl describe deployment`, ReplicaSet mới, Pod events, readiness probe path/port, `failureThreshold`, `timeoutSeconds`, container logs, `minReadySeconds`, `maxSurge`, `maxUnavailable` và `progressDeadlineSeconds`.
5. Readiness chỉ ngăn chọn endpoint cho kết nối mới; nó không đóng kết nối hiện có. Ứng dụng cần chuyển sang draining, xử lý `SIGTERM`, dùng `preStop` khi phù hợp và đặt `terminationGracePeriodSeconds` đủ cho request hoàn tất.

Readiness là tín hiệu để Kubernetes đưa bản sao có thể phục vụ vào Service và tạm loại bản sao chưa thể phục vụ. Muốn hành vi ổn định, cần thiết kế health endpoint đúng mục đích, phân biệt readiness với liveness/startup, quan sát EndpointSlice và phối hợp graceful shutdown để không làm gián đoạn request đang xử lý.
