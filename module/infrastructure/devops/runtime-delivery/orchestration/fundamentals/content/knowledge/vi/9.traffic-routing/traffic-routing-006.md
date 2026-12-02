# Rút bản sao khỏi luồng nhận yêu cầu khi chưa sẵn sàng hoặc đang dừng

## Vì sao cần điều khiển trạng thái nhận lưu lượng?

Một workload có thể có nhiều Pod cùng phục vụ một Service. Khi một Pod vừa khởi động, đang gặp lỗi tạm thời hoặc chuẩn bị kết thúc, hệ thống cần ngừng gửi yêu cầu mới tới Pod đó vào đúng thời điểm. Nếu Pod nhận traffic trước khi ứng dụng sẵn sàng, client có thể gặp lỗi kết nối hoặc lỗi xử lý. Nếu Pod bị dừng trong khi vẫn nhận yêu cầu mới, các request đang chạy có thể bị ngắt giữa chừng.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, việc điều phối workload không dừng ở tạo đủ số replica. Cluster còn phải biết bản sao nào có thể nhận lưu lượng và phối hợp loại bản sao khỏi Service khi nó không còn phục vụ được. Kubernetes sử dụng readiness probe, trạng thái Pod, EndpointSlice và vòng đời kết thúc Pod để thực hiện việc này.

Các khái niệm chính:

- **Readiness probe:** kiểm tra container có sẵn sàng nhận yêu cầu hay không.
- **Pod readiness:** trạng thái sẵn sàng tổng hợp của Pod, có thể bao gồm điều kiện do readiness gate bổ sung.
- **EndpointSlice:** danh sách endpoint mà Service có thể sử dụng, kèm các condition như ready, serving và terminating.
- **Graceful termination:** quy trình cho ứng dụng thời gian ngừng nhận yêu cầu mới và hoàn tất các yêu cầu đang xử lý trước khi tiến trình kết thúc.
- **Connection draining:** quá trình ngừng phân phối kết nối hoặc request mới tới một endpoint, đồng thời cho các kết nối đang tồn tại hoàn tất trong giới hạn cho phép.

Readiness và liveness trả lời hai câu hỏi khác nhau. Readiness quyết định Pod có nên nhận lưu lượng hay không; liveness giúp phát hiện container cần được khởi động lại. Một ứng dụng có thể vẫn sống nhưng tạm thời không sẵn sàng phục vụ.

## 1. Pod Ready và tập endpoint của Service

Một Service thường chọn Pod bằng label selector. EndpointSlice controller theo dõi các Pod khớp selector và tạo hoặc cập nhật EndpointSlice để mô tả các địa chỉ backend. Service dataplane như kube-proxy hoặc giải pháp thay thế sử dụng Service cùng EndpointSlice để chuyển lưu lượng.

Khi Pod đã sẵn sàng, endpoint tương ứng có thể được đánh dấu Ready. Khi Pod chưa sẵn sàng, endpoint không còn được xem là endpoint sẵn sàng cho lưu lượng thông thường. Tùy thời điểm cập nhật và implementation, endpoint có thể vẫn xuất hiện trong EndpointSlice nhưng condition ready là false; điều này khác với việc xóa hẳn endpoint khỏi danh sách.

Luồng khái quát:

~~~mermaid
flowchart TD
    P[Pod được tạo] --> S[Container khởi động]
    S --> R[Readiness probe và readiness gates]
    R --> Q{Pod Ready?}
    Q -- Không --> U[Endpoint chưa sẵn sàng cho Service traffic]
    U --> R
    Q -- Có --> E[EndpointSlice đánh dấu endpoint Ready]
    E --> D[Service dataplane có thể chọn endpoint]
    D --> F{Readiness hoặc vòng đời thay đổi?}
    F -- Chưa --> D
    F -- Có --> U
~~~

Pod Ready không đồng nghĩa ứng dụng chắc chắn xử lý thành công mọi request. Readiness là tín hiệu vận hành do người thiết kế probe và các readiness gate xác định. Probe cần kiểm tra đúng khả năng nhận yêu cầu của ứng dụng, tránh chỉ kiểm tra tiến trình còn tồn tại.

## 2. Readiness probe: chỉ nhận traffic khi đã sẵn sàng

Readiness probe được khai báo trong từng container. Kubelet thực hiện probe theo chu kỳ và cập nhật trạng thái container/Pod. Khi readiness probe thất bại liên tiếp vượt ngưỡng cấu hình, container được đánh dấu chưa sẵn sàng; Pod có thể chuyển Ready=false và các endpoint của Pod không còn được chọn làm backend sẵn sàng cho Service thông thường.

Các loại probe thường dùng:

| Loại probe | Cách kiểm tra | Ví dụ phù hợp |
|---|---|---|
| HTTP | Gửi HTTP request tới path và port của container | API có endpoint /ready trả mã thành công khi có thể nhận request |
| TCP | Thử mở kết nối TCP tới port | Dịch vụ chỉ cần xác nhận socket đã lắng nghe |
| Exec | Chạy lệnh trong container và xét exit code | Ứng dụng có công cụ nội bộ để kiểm tra trạng thái |
| gRPC | Gọi gRPC Health Checking Protocol | Dịch vụ hỗ trợ chuẩn health checking của gRPC |

Readiness probe có thể kiểm tra việc ứng dụng đã nạp cấu hình, hoàn tất khởi tạo, mở listener và có thể phục vụ request. Nếu một dependency bắt buộc khiến mọi request đều thất bại, readiness có thể tính đến dependency đó. Tuy nhiên, không nên biến readiness thành một phép kiểm tra quá rộng với nhiều dịch vụ ngoài cluster: sự cố của một dependency không thiết yếu có thể khiến toàn bộ replica bị rút khỏi traffic cùng lúc.

### Ví dụ HTTP readiness probe

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: app
          image: example/catalog:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
              scheme: HTTP
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
~~~

Trong ví dụ, ứng dụng cần cung cấp endpoint /health/ready. Endpoint nên trả kết quả thành công khi instance thực sự có thể nhận yêu cầu. Nếu ứng dụng đang nạp dữ liệu hoặc đang ở chế độ drain, endpoint có thể trả trạng thái không thành công để Pod không được chọn cho traffic mới.

Các tham số quan trọng:

- **initialDelaySeconds:** thời gian chờ trước khi bắt đầu probe sau khi container khởi động.
- **periodSeconds:** khoảng thời gian giữa các lần probe.
- **timeoutSeconds:** thời gian tối đa cho một lần probe.
- **failureThreshold:** số lần thất bại liên tiếp trước khi probe được coi là thất bại.
- **successThreshold:** số lần thành công liên tiếp cần có để chuyển lại trạng thái thành công. Với readiness, giá trị này có thể lớn hơn hoặc bằng 1.

Readiness probe nên đủ nhanh để phát hiện instance mất khả năng phục vụ, nhưng không quá nhạy với dao động ngắn. Timeout quá thấp hoặc endpoint health check thực hiện truy vấn nặng có thể làm Pod bị đánh dấu NotReady dù ứng dụng vẫn xử lý request bình thường.

## 3. Phân biệt startup, readiness và liveness

Ba probe có mục tiêu riêng:

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| startupProbe | Ứng dụng đã hoàn tất khởi động chưa? | Kubelet tiếp tục thử đến ngưỡng; vượt ngưỡng thì container bị khởi động lại |
| readinessProbe | Container có thể nhận traffic không? | Container/Pod bị đánh dấu chưa sẵn sàng; không khởi động lại chỉ vì readiness thất bại |
| livenessProbe | Container có còn hoạt động đúng hay cần khởi động lại? | Kubelet khởi động lại container khi thất bại liên tiếp vượt ngưỡng |

Startup probe hữu ích cho ứng dụng khởi động chậm. Khi đã khai báo startupProbe, kubelet chưa chạy liveness và readiness probe cho đến khi startup probe thành công. Điều này tránh việc liveness probe kết luận nhầm rằng ứng dụng khởi động chậm là bị treo.

Ví dụ:

~~~yaml
containers:
  - name: app
    image: example/app:v1
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~

Readiness thất bại không đồng nghĩa container phải restart. Ví dụ, ứng dụng đang tạm dừng nhận việc để hoàn tất cập nhật nội bộ có thể vẫn sống và không cần khởi động lại. Nếu dùng liveness để kiểm tra một dependency bên ngoài, sự cố dependency có thể làm nhiều container restart liên tục và khiến tình hình xấu hơn.

## 4. Readiness gate và điều kiện sẵn sàng của Pod

Pod readiness không chỉ phụ thuộc readiness probe của container. Pod còn có thể khai báo **readinessGates** để bổ sung điều kiện do một controller hoặc thành phần bên ngoài cập nhật thông qua Pod condition.

Ví dụ, một hệ thống có thể chỉ đánh dấu Pod Ready sau khi:

- Container đã vượt qua readiness probe.
- Một sidecar proxy đã cấu hình xong.
- Một controller đã hoàn tất đăng ký endpoint với hệ thống mạng hoặc load balancer.
- Một quy trình chuẩn bị dữ liệu ngoài container đã hoàn tất.

Readiness gate khai báo condition type mà Pod cần có ở trạng thái True:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-gate
spec:
  readinessGates:
    - conditionType: networking.example.com/ready
  containers:
    - name: app
      image: example/app:v1
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
~~~

Trong ví dụ, condition networking.example.com/ready phải được một controller có trách nhiệm cập nhật trên Pod status. Nếu condition chưa tồn tại hoặc chưa ở trạng thái True, Pod không được xem là Ready dù container đã vượt qua readiness probe.

Readiness gate cần được thiết kế cùng controller cập nhật condition. Nếu controller không chạy hoặc không thể cập nhật trạng thái, Pod có thể ở NotReady vô thời hạn. Cần có quan sát, timeout và quy trình xử lý khi condition bên ngoài không được cập nhật.

## 5. EndpointSlice biểu diễn endpoint chưa sẵn sàng và đang kết thúc

EndpointSlice là API mô tả nhóm endpoint của Service. Mỗi endpoint có thể mang các condition giúp dataplane và controller hiểu trạng thái phục vụ.

Ba condition quan trọng:

| Condition | Ý nghĩa |
|---|---|
| ready | Endpoint có thể nhận traffic thông thường |
| serving | Endpoint hiện còn phục vụ, xét độc lập với việc endpoint có đang kết thúc hay không |
| terminating | Pod/endpoint đang trong quá trình kết thúc |

Về nguyên tắc, endpoint đang terminating không được coi là Ready cho traffic thông thường. Condition serving có thể vẫn là true trong một phần quá trình kết thúc nếu ứng dụng còn đang phục vụ các kết nối hiện có. Điều này cho phép một số dataplane hiểu rằng endpoint đang dừng nhưng vẫn còn khả năng phục vụ trong giai đoạn drain.

Các phiên bản Kubernetes và implementation dataplane có thể có khác biệt về cách sử dụng condition. kube-proxy có thể dùng serving/terminating endpoint như lựa chọn dự phòng trong tình huống không còn endpoint non-terminating phù hợp. Vì vậy, không nên diễn giải ready=false thành bảo đảm mọi gói tin mới lập tức ngừng tới endpoint trên toàn cluster.

### publishNotReadyAddresses

Service có trường publishNotReadyAddresses có thể công bố endpoint chưa Ready cho mục đích khám phá. Cơ chế này thường hữu ích với headless Service và StatefulSet khi các thành viên cần tìm thấy nhau trong giai đoạn khởi tạo, ngay cả khi chưa sẵn sàng nhận traffic ứng dụng.

Đây là ngoại lệ cần hiểu rõ. Không nên bật publishNotReadyAddresses cho Service cân bằng tải thông thường nếu mục tiêu là loại Pod chưa sẵn sàng khỏi luồng yêu cầu. Với Service này, việc công bố endpoint chưa Ready có thể làm client khám phá và kết nối tới Pod đang khởi tạo.

Có thể kiểm tra EndpointSlice:

~~~bash
kubectl get endpointslices -n <namespace>
kubectl describe endpointslice <endpoint-slice-name> -n <namespace>
kubectl get endpointslices -n <namespace> -o yaml
~~~

Khi kiểm tra, đối chiếu label service-name, địa chỉ endpoint, port và các condition ready/serving/terminating. Nếu Service không có selector, endpoint có thể được quản lý thủ công hoặc bởi một controller khác; không nên giả định EndpointSlice luôn do selector của Service tạo ra.

## 6. Pod bị xóa: từ Terminating đến container dừng

Khi người vận hành xóa Pod hoặc controller thay thế Pod, API server ghi nhận yêu cầu xóa và Pod chuyển sang trạng thái kết thúc. Pod thường có deletionTimestamp và xuất hiện trạng thái Terminating trong các công cụ quan sát.

Quy trình kết thúc khái quát:

1. API server ghi nhận deletionTimestamp và thời gian grace period.
2. EndpointSlice controller quan sát Pod đang kết thúc và cập nhật trạng thái endpoint; endpoint không còn là Ready thông thường.
3. Kubelet trên node bắt đầu quy trình kết thúc container.
4. Nếu có lifecycle hook preStop, kubelet thực hiện hook trước khi gửi tín hiệu kết thúc tiến trình.
5. Kubelet yêu cầu runtime gửi SIGTERM tới tiến trình container.
6. Ứng dụng có thời gian xử lý shutdown và hoàn tất request đang chạy.
7. Khi grace period hết, tiến trình còn tồn tại có thể bị kết thúc bằng SIGKILL; runtime dọn dẹp container và Pod.

~~~mermaid
sequenceDiagram
    participant API as API server
    participant ES as EndpointSlice controller
    participant K as Kubelet
    participant APP as Ứng dụng trong Pod
    participant DP as Service dataplane
    API->>API: Ghi deletionTimestamp và grace period
    API-->>ES: Pod đang kết thúc
    ES->>ES: Cập nhật endpoint conditions
    ES-->>DP: Endpoint không còn Ready thông thường
    API-->>K: Pod cần kết thúc
    K->>APP: Chạy preStop nếu có
    K->>APP: Gửi SIGTERM sau preStop
    APP->>APP: Ngừng nhận request mới, drain request đang chạy
    APP-->>K: Tiến trình kết thúc
    K->>K: Runtime dọn dẹp container
~~~

Các bước cập nhật EndpointSlice và dừng tiến trình diễn ra bất đồng bộ. Việc endpoint được đánh dấu terminating và kubelet bắt đầu hook không tạo ra một ranh giới đồng bộ tuyệt đối trên mọi node, proxy hay load balancer. Ứng dụng cần chịu được một khoảng ngắn trong đó request mới vẫn có thể tới endpoint đang drain.

## 7. Grace period và lifecycle hook preStop

Trường terminationGracePeriodSeconds trong Pod specification quy định khoảng thời gian tối đa để Pod kết thúc một cách có trật tự. Giá trị mặc định thường là 30 giây nếu không khai báo khác.

Kubelet thực hiện preStop hook nếu có trước khi gửi tín hiệu kết thúc cho tiến trình container. Thời gian chạy hook được tính trong termination grace period. Nếu hook và quá trình shutdown của ứng dụng kéo dài quá thời gian này, container có thể bị buộc dừng.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: example/api:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
                scheme: HTTP
~~~

Ví dụ giả định ứng dụng triển khai endpoint /internal/drain. Khi được gọi, endpoint này cần chuyển instance sang chế độ drain: readiness endpoint bắt đầu trả trạng thái chưa sẵn sàng, ứng dụng ngừng nhận công việc mới theo chính sách của nó, rồi chờ các request đang xử lý hoàn tất hoặc tới giới hạn đã định. Hook cần hoàn tất trước khi kubelet gửi SIGTERM.

preStop không tự động làm cho mọi load balancer bên ngoài ngừng gửi traffic ngay lập tức. EndpointSlice controller, kube-proxy, ingress controller và load balancer bên ngoài có thể cập nhật ở các thời điểm khác nhau. Nếu cần một khoảng thời gian để propagation, endpoint drain của ứng dụng có thể chờ theo cấu hình đã kiểm thử. Thời gian chờ đó phải nằm trong grace period.

Không nên dùng preStop chỉ để sleep một khoảng tùy ý mà không có cơ chế drain của ứng dụng. Sleep có thể tạo thời gian cho cấu hình endpoint lan truyền, nhưng không bảo đảm kết nối đang tồn tại được hoàn tất hoặc ứng dụng ngừng nhận request mới đúng cách.

## 8. Ứng dụng phải xử lý SIGTERM và request đang chạy

Kubernetes có thể báo hiệu kết thúc Pod, nhưng ứng dụng phải thực hiện phần lớn công việc graceful shutdown:

- Ngừng nhận kết nối mới hoặc từ chối request mới theo giao thức và chính sách của ứng dụng.
- Cho phép request đang chạy hoàn tất trong giới hạn thời gian.
- Dừng nhận message mới từ queue hoặc consumer group nếu workload xử lý nền.
- Flush dữ liệu, log hoặc trạng thái cần thiết.
- Đóng connection pool và các tài nguyên ngoài.
- Kết thúc tiến trình trước khi grace period hết.

Đối với HTTP server, cách triển khai thường là khi nhận SIGTERM, chuyển server sang chế độ draining, đóng listener để không nhận kết nối mới, nhưng giữ các request đang xử lý cho tới khi hoàn tất hoặc timeout. Đối với worker queue, ứng dụng có thể ngừng poll message mới, hoàn tất message hiện tại rồi ack hoặc trả message về queue theo semantics của hệ thống.

Nếu ứng dụng không xử lý SIGTERM, tiến trình có thể kết thúc ngay hoặc tiếp tục chạy cho tới khi bị SIGKILL. Cần kiểm tra hành vi của runtime, entrypoint và PID 1 trong container; shell wrapper không chuyển tiếp tín hiệu đúng cách có thể khiến tiến trình ứng dụng không nhận được SIGTERM.

### Thứ tự phối hợp khi dừng

Một quy trình drain thường có các bước:

1. Đánh dấu instance không còn sẵn sàng nhận traffic mới.
2. Chờ cập nhật EndpointSlice và các dataplane liên quan lan truyền trong giới hạn được thiết kế.
3. Ngừng nhận kết nối/request mới tại ứng dụng.
4. Chờ request đang chạy hoàn tất hoặc hết timeout drain.
5. Đóng các dependency và kết thúc tiến trình.

Trong Kubernetes, bước cập nhật endpoint và bắt đầu termination có thể diễn ra đồng thời, không phải một chuỗi đồng bộ hoàn toàn. Vì vậy, ứng dụng vẫn cần có khả năng xử lý một ít request tới trong giai đoạn chuyển tiếp. Readiness và endpoint removal giảm khả năng nhận traffic mới; graceful shutdown bảo vệ những request đã bắt đầu.

## 9. Rolling update và thay thế replica

Deployment thực hiện rollout khi Pod template thay đổi. Với chiến lược RollingUpdate, controller tạo replica mới và giảm replica cũ theo các tham số maxSurge và maxUnavailable.

- **maxSurge:** số Pod vượt quá desired replicas có thể được tạo thêm trong rollout.
- **maxUnavailable:** số Pod tối đa có thể không sẵn sàng trong quá trình rollout.

Readiness ảnh hưởng trực tiếp đến rollout. Pod mới chưa Ready chưa được tính là replica sẵn sàng; Deployment controller có thể chờ Pod mới vượt qua readiness trước khi tiếp tục giảm các Pod cũ, tùy chiến lược và trạng thái rollout. minReadySeconds có thể yêu cầu Pod duy trì Ready trong một khoảng thời gian trước khi được xem là available.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 4
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:v2
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
~~~

Với maxUnavailable bằng 0, controller cố gắng duy trì số replica available trong rollout bằng cách tạo thêm Pod mới trước khi giảm Pod cũ. Nếu Pod mới không bao giờ Ready, rollout có thể dừng tiến triển. Khi đó cần xem readiness probe, Pod events, image, cấu hình ứng dụng và tài nguyên node.

## 10. PodDisruptionBudget không thay thế readiness hoặc drain

PodDisruptionBudget (PDB) đặt giới hạn số Pod có thể unavailable trong một số voluntary disruptions, chẳng hạn thao tác drain node. PDB giúp bảo vệ mức sẵn sàng của workload trong các hoạt động bảo trì có kiểm soát.

PDB không:

- Kiểm tra ứng dụng có sẵn sàng nhận request hay không.
- Thay thế readiness probe.
- Điều khiển trực tiếp endpoint Service.
- Bảo đảm không có gián đoạn khi node hoặc ứng dụng gặp lỗi đột ngột.
- Thay thế việc ứng dụng xử lý SIGTERM và drain request.

Readiness tập trung vào việc Pod có nhận traffic hay không. PDB tập trung vào ngân sách gián đoạn tự nguyện khi eviction. Hai cơ chế có thể bổ trợ nhau nhưng giải quyết hai vấn đề khác nhau.

## 11. Kiểm tra trạng thái readiness và quá trình drain

Khi một Pod không nhận traffic hoặc vẫn nhận traffic trong lúc dừng, cần kiểm tra từ Pod condition tới EndpointSlice và ứng dụng.

~~~bash
# Xem trạng thái Pod, node và IP
kubectl get pods -n <namespace> -o wide

# Xem probe, condition, event và lifecycle của Pod
kubectl describe pod <pod-name> -n <namespace>

# Xem Service selector và port
kubectl describe service <service-name> -n <namespace>

# Kiểm tra endpoint conditions
kubectl get endpointslices -n <namespace> -o yaml

# Theo dõi rollout
kubectl rollout status deployment/<deployment-name> -n <namespace>

# Xem log ứng dụng trong giai đoạn shutdown
kubectl logs <pod-name> -n <namespace> --since=10m
~~~

Một số dấu hiệu thường gặp:

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod Running nhưng Ready=false | Readiness probe thất bại hoặc readiness gate chưa True | Probe path/port, log ứng dụng, Pod conditions và controller cập nhật gate |
| Pod mới không được thêm vào Service endpoint Ready | Label selector không khớp hoặc Pod chưa Ready | Service selector, Pod labels và EndpointSlice conditions |
| Pod Terminating lâu | preStop hook chưa hoàn tất, ứng dụng chưa thoát hoặc volume/network cleanup chậm | Pod events, hook, termination grace period và kubelet/runtime logs |
| Request mới vẫn tới Pod đang Terminating | Propagation chưa hoàn tất, client giữ connection, dataplane/LB có semantics riêng | EndpointSlice conditions, connection reuse, ingress/LB health check và app drain |
| Request đang chạy bị ngắt khi rollout | Grace period quá ngắn hoặc app không drain đúng | SIGTERM handling, timeout request, preStop và terminationGracePeriodSeconds |
| Rollout đứng vì Pod mới chưa Available | Readiness probe không thành công hoặc minReadySeconds chưa đạt | Deployment conditions, ReplicaSet, Pod events và readiness |
| Tất cả replica cùng NotReady | Probe phụ thuộc chung vào một dependency hoặc cấu hình probe sai | Kiểm tra endpoint health, dependency và ngưỡng probe; khôi phục theo thứ tự an toàn |

Không nên xử lý bằng cách xóa readiness probe chỉ để Pod chuyển Ready. Điều đó có thể đưa một instance chưa thể phục vụ trở lại Service. Hãy sửa điều kiện health check hoặc lỗi ứng dụng khiến probe thất bại.

## 12. Thiết kế readiness và graceful shutdown có chủ đích

Một cấu hình tốt cần cân bằng tốc độ phát hiện lỗi, thời gian propagation và thời gian hoàn tất request.

### Readiness endpoint nên kiểm tra điều gì?

- Ứng dụng đã hoàn tất khởi tạo và mở listener.
- Cấu hình thiết yếu đã được nạp.
- Instance không ở trạng thái drain hoặc shutdown.
- Những dependency thực sự bắt buộc để xử lý request đang hoạt động.
- Queue consumer hoặc worker đã sẵn sàng nhận việc mới nếu workload là xử lý nền.

Không nên đưa mọi dependency tùy chọn vào readiness. Nếu một dịch vụ thống kê hoặc một API không thiết yếu gặp lỗi, toàn bộ replica có thể bị đánh dấu NotReady dù phần lớn chức năng chính vẫn hoạt động.

### Thời gian phải được tính cùng nhau

Thời gian terminationGracePeriodSeconds cần đủ cho:

- preStop hook.
- Thời gian để endpoint và dataplane cập nhật.
- Thời gian ngừng nhận request mới.
- Thời gian drain các request đang chạy.
- Đóng kết nối và tài nguyên.

Các hoạt động này có thể chồng lấn một phần. Khi thiết kế, cần đo thời gian thực tế dưới tải và đặt giới hạn hợp lý. Nếu grace period quá ngắn, kubelet có thể buộc dừng tiến trình trước khi request hoàn tất. Nếu quá dài, node có thể giữ tài nguyên cho Pod kết thúc lâu hơn cần thiết.

### Tránh rút hết replica cùng lúc

Readiness probe quá nhạy, dependency chung bị lỗi hoặc một thay đổi cấu hình có thể khiến nhiều Pod cùng NotReady. Khi không còn endpoint Ready, Service không có backend thông thường để phục vụ. Cần kết hợp:

- Rollout với maxUnavailable phù hợp.
- Readiness probe có timeout và failure threshold hợp lý.
- PodDisruptionBudget cho voluntary disruption.
- Phân bố replica theo node/zone để giảm miền lỗi chung.
- Giám sát số endpoint Ready và tỷ lệ request lỗi.
- Cơ chế rollback khi rollout không đạt tiến độ.

PDB không ngăn lỗi đồng thời do ứng dụng hoặc node failure; nó chỉ kiểm soát các eviction tự nguyện trong phạm vi API disruption.

## 13. Tự kiểm tra mức độ hiểu

1. Readiness probe thất bại có khiến container tự khởi động lại không? **Không.** Nó đánh dấu container/Pod chưa sẵn sàng và ảnh hưởng việc chọn endpoint; liveness probe mới điều khiển restart khi thất bại.
2. Pod Running nhưng Ready=false có thể nhận traffic Service thông thường không? **Pod không được xem là endpoint Ready thông thường; cần kiểm tra EndpointSlice và các ngoại lệ như publishNotReadyAddresses.**
3. EndpointSlice có thể giữ endpoint đang kết thúc không? **Có.** Endpoint có thể mang terminating=true và serving phản ánh khả năng phục vụ trong giai đoạn kết thúc; ready không còn thể hiện endpoint sẵn sàng thông thường.
4. preStop có chạy sau SIGTERM không? **Không.** Kubelet chạy preStop trước khi gửi tín hiệu kết thúc cho tiến trình container.
5. Vì sao request mới đôi khi vẫn tới Pod đang Terminating? **Cập nhật endpoint và dataplane diễn ra bất đồng bộ; client có thể giữ kết nối hoặc load balancer có chu kỳ cập nhật riêng.**
6. PDB có thay thế graceful shutdown không? **Không.** PDB bảo vệ ngân sách disruption tự nguyện; ứng dụng vẫn phải xử lý SIGTERM và drain request.

Khi Pod chưa sẵn sàng, readiness probe và readiness gate giúp đánh dấu nó không nên nhận traffic. Khi Pod bị xóa, EndpointSlice cập nhật condition và kubelet phối hợp preStop, SIGTERM cùng grace period để ứng dụng kết thúc có trật tự. Endpoint removal không diễn ra tức thời trên mọi dataplane, vì vậy ứng dụng cần tự quản lý kết nối mới và request đang chạy. Kết hợp đúng readiness, rollout, PDB và graceful shutdown giúp giảm lỗi trong lúc khởi động, thay thế và bảo trì workload.
