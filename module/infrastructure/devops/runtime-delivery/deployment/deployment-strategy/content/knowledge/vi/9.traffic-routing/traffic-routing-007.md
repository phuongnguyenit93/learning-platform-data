# Phối hợp đăng ký backend, kiểm tra sức khỏe và rút khỏi lưu lượng

> **Chương:** Điều phối lưu lượng  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả vòng đời của một backend từ lúc đăng ký vào service discovery/load balancer đến khi được phép nhận traffic.
2. Phân biệt đăng ký backend, health check, readiness, liveness và trạng thái endpoint trong Kubernetes.
3. Giải thích cách phối hợp giữa Kubernetes Service, EndpointSlice, Ingress/gateway và cloud load balancer.
4. Thiết kế quy trình rút backend khỏi lưu lượng có drain kết nối đang tồn tại và graceful shutdown.
5. Xác định thời gian cần thiết cho health check, propagation, deregistration và termination grace period.
6. Phát hiện các lỗi thường gặp như endpoint không được đăng ký, health check sai, backend bị loại quá sớm hoặc request bị cắt khi Pod dừng.
7. Lập trình tự chuyển traffic an toàn cho Rolling Update, Blue-Green và Canary.

## 1. Vòng đời backend trong điều phối lưu lượng

Một backend chỉ nên nhận traffic khi nó đã được đăng ký đúng, có thể phục vụ yêu cầu và được hệ thống định tuyến nhận diện là khỏe mạnh. Khi cần thay thế hoặc dừng backend, hệ thống phải ngừng gửi yêu cầu mới, cho các kết nối đang hoạt động hoàn tất trong giới hạn cho phép, rồi mới tắt tiến trình.

Vòng đời tổng quát:

1. **Register:** backend được khai báo hoặc phát hiện bởi Service Registry, Kubernetes Service/EndpointSlice, ingress controller hay cloud load balancer.
2. **Initialize:** tiến trình khởi động, nạp cấu hình, thiết lập kết nối và làm nóng tài nguyên cần thiết.
3. **Health evaluation:** readiness/health check xác nhận backend đủ điều kiện nhận traffic.
4. **Route:** dataplane đưa request hoặc connection mới đến backend theo chính sách phân phối.
5. **Deregister:** backend được đánh dấu không nhận thêm traffic mới hoặc bị loại khỏi tập backend đủ điều kiện.
6. **Drain:** các request/kết nối đang hoạt động được hoàn tất, chuyển tiếp hoặc đóng theo giao thức.
7. **Shutdown:** tiến trình nhận tín hiệu dừng, giải phóng tài nguyên và kết thúc trước thời hạn grace period.

Sơ đồ trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Unregistered
    Unregistered --> Registered: đăng ký endpoint
    Registered --> Initializing: khởi động
    Initializing --> Healthy: readiness và health đạt
    Healthy --> Serving: router gửi traffic
    Serving --> Draining: deregister / readiness false
    Draining --> Stopped: hết in-flight connection
    Draining --> ForcedStop: hết grace period
    Stopped --> [*]
    ForcedStop --> [*]
    Healthy --> Unhealthy: health check thất bại
    Serving --> Unhealthy: health check thất bại
    Unhealthy --> Healthy: phục hồi và đạt threshold
```

**Register không đồng nghĩa với Healthy.** Một endpoint có thể đã xuất hiện trong registry nhưng chưa sẵn sàng. Tương tự, backend bị deregister khỏi traffic mới không có nghĩa mọi kết nối cũ đã biến mất.

## 2. Đăng ký backend và service discovery

### 2.1. Backend được tìm thấy như thế nào?

Tùy nền tảng, cơ chế đăng ký có thể khác nhau:

| Cơ chế | Cách backend được đăng ký | Thành phần điều phối |
|---|---|---|
| Kubernetes Service | Pod khớp selector được theo dõi qua EndpointSlice | EndpointSlice controller, kube-proxy hoặc dataplane tương đương |
| Ingress / Gateway | Route trỏ tới Service hoặc upstream backend | Ingress/Gateway controller |
| Cloud Load Balancer | Target/IP/instance được đăng ký vào target group/backend pool | Cloud controller, load balancer controller hoặc API provider |
| Service registry riêng | Instance đăng ký địa chỉ, port, metadata và lease/TTL | Registry agent, client hoặc control plane |
| Service mesh | Workload/endpoint được control plane phát hiện và phân phối cấu hình | Mesh control plane và sidecar/ambient dataplane |

Trong Kubernetes, nhóm vận hành thường tạo Service selector trỏ tới label của Pod. EndpointSlice controller cập nhật danh sách endpoint phù hợp. Cloud load balancer có thể được tích hợp thông qua controller để đăng ký node hoặc Pod IP vào backend pool.

### 2.2. Các thuộc tính phải khớp

Khi đăng ký backend, xác minh:

- **Địa chỉ:** IP, DNS, hostname hoặc node/Pod address có thể truy cập từ router.
- **Port:** service port, targetPort, backend port và health check port đúng.
- **Protocol:** HTTP, HTTPS, HTTP/2, gRPC hoặc TCP phù hợp.
- **TLS:** certificate, SNI, trust chain và client certificate nếu cần.
- **Identity/metadata:** service name, namespace, labels, version, region, zone và target group.
- **Network path:** route, firewall/security group, NetworkPolicy và egress/ingress cho phép.
- **Readiness:** backend chỉ được chọn khi thỏa điều kiện phục vụ.
- **Capacity:** backend mới không được nhận traffic lớn hơn khả năng khởi động và xử lý.

Một backend đăng ký sai port hoặc sai protocol có thể xuất hiện trong registry nhưng mọi health check đều thất bại. Một backend có địa chỉ đúng nhưng thiếu quyền truy cập dependency cũng có thể được đăng ký thành công rồi trả lỗi khi nhận request thật.

### 2.3. Kubernetes Service và EndpointSlice

Ví dụ Service chọn Pod có label app=catalog-api:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
  type: ClusterIP
```

Pod cần có label khớp selector. Service cung cấp địa chỉ ổn định cho client; EndpointSlice chứa các địa chỉ backend được controller phát hiện từ Pod phù hợp.

Các trường hợp cần kiểm tra:

- Selector không khớp label khiến Service không có endpoint.
- targetPort không khớp port ứng dụng đang listen.
- Namespace khác nhau làm client tham chiếu sai Service.
- Readiness chưa đạt khiến Pod chưa đủ điều kiện nhận traffic bình thường.
- Pod terminating có trạng thái endpoint riêng trong EndpointSlice; cần quan sát condition thay vì chỉ đếm địa chỉ.

Kiểm tra:

```bash
kubectl get service catalog-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api
kubectl get pods -n production -l app=catalog-api --show-labels
```

Không nên dùng **publishNotReadyAddresses** cho Service phục vụ traffic thông thường nếu mục tiêu là chỉ gửi traffic đến Pod đã sẵn sàng. Một số hệ thống headless/discovery có thể chủ đích cần khám phá cả endpoint chưa Ready; khi đó consumer phải tự xử lý readiness.

### 2.4. Đăng ký backend trong cloud load balancer

Cloud load balancer thường có hai khái niệm cần tách biệt:

- **Target registration:** target IP/instance được thêm vào backend pool hoặc target group.
- **Target health:** load balancer thực hiện probe và quyết định target có được nhận traffic mới hay không.

Một target có thể đã đăng ký nhưng vẫn ở trạng thái initial/unhealthy. Khi controller cập nhật backend pool, cần thời gian để provider áp dụng thay đổi và health check đạt healthy threshold.

Tùy provider và loại load balancer, target có thể là instance, node, Pod IP hoặc endpoint khác. Cần đọc đúng mô hình tích hợp đang dùng; không suy luận rằng Kubernetes readiness luôn đồng bộ tức thời với health status của cloud load balancer.

## 3. Kiểm tra sức khỏe: readiness, liveness và load balancer health

### 3.1. Ba loại probe trong Kubernetes

| Cơ chế | Câu hỏi | Hành động khi thất bại |
|---|---|---|
| startupProbe | Ứng dụng đã khởi động đủ để các probe khác bắt đầu chưa? | Tiếp tục chờ; nếu vượt ngưỡng, container bị restart |
| readinessProbe | Pod có nên nhận traffic qua Service không? | Pod bị đánh dấu NotReady và không được chọn làm endpoint phục vụ thông thường |
| livenessProbe | Tiến trình có còn hoạt động theo cách có thể phục hồi không? | Kubelet restart container khi vượt ngưỡng |

**Readiness điều khiển khả năng nhận traffic; liveness điều khiển restart.** Không dùng liveness để phản ánh mọi sự cố dependency bên ngoài. Nếu database tạm thời lỗi và liveness khiến toàn bộ API restart, hệ thống có thể rơi vào vòng restart hàng loạt.

Startup probe hữu ích với ứng dụng khởi động lâu: trong khi startup chưa thành công, kubelet chưa thực hiện readiness/liveness theo cách thông thường đã cấu hình.

### 3.2. Readiness phải phản ánh khả năng phục vụ thật

Endpoint readiness nên xác nhận các điều kiện cần để phục vụ request:

- Cấu hình đã nạp đầy đủ và hợp lệ.
- Listener đã mở đúng port.
- Các dependency bắt buộc đã kết nối hoặc có thể được truy cập.
- Migration/configuration tương thích với phiên bản đang chạy.
- Cache hoặc model cần thiết đã warm-up nếu request phụ thuộc chúng.
- Ứng dụng không ở chế độ draining.
- Backend còn đủ năng lực phục vụ theo policy.

Không nhất thiết readiness phải gọi sâu mọi dependency ở mỗi lần probe. Probe quá sâu và quá thường xuyên có thể làm tăng tải hoặc khiến lỗi dependency lan thành việc loại đồng loạt mọi Pod. Chọn tín hiệu đủ tin cậy, nhẹ và phản ánh đúng khả năng nhận request.

### 3.3. Health check của load balancer là một lớp riêng

Load balancer có thể thực hiện health check độc lập với Kubernetes readiness:

- Probe theo HTTP path, HTTPS, TCP connect hoặc giao thức riêng.
- Kiểm tra theo interval, timeout và healthy/unhealthy threshold.
- Đánh dấu target healthy/unhealthy sau một số lần liên tiếp.
- Ngừng gửi kết nối mới đến target unhealthy.
- Tự kiểm tra lại và đưa target trở lại pool khi target đạt healthy threshold.

Do có interval, threshold và propagation, thời điểm load balancer nhận biết target thay đổi có thể trễ so với Pod condition. Cần xác định cả hai lớp health khi Kubernetes Service đứng sau cloud load balancer.

### 3.4. Thiết kế endpoint health check

Có thể tách:

- /health/live: tiến trình không bị deadlock hoặc trạng thái không thể phục hồi.
- /health/ready: ứng dụng đã sẵn sàng nhận traffic.
- /health/startup: hoàn tất khởi tạo ban đầu.
- /health/traffic: endpoint riêng cho load balancer nếu cần một hợp đồng kiểm tra khác.

Không để endpoint health trả thông tin nhạy cảm hoặc chi tiết cấu hình. Health check nên trả kết quả đơn giản, không tiết lộ secret, connection string hoặc stack trace.

## 4. Đưa backend mới vào phục vụ an toàn

### 4.1. Trình tự đăng ký và mở traffic

Một trình tự an toàn thường là:

1. Tạo backend/Pod mới với version và cấu hình đã xác định.
2. Xác minh backend được đăng ký đúng Service/target group.
3. Chờ startup hoàn tất và readiness đạt.
4. Xác minh load balancer/gateway nhìn thấy target healthy nếu có lớp health riêng.
5. Chạy smoke test qua đúng đường truy cập dự kiến.
6. Chỉ sau đó mới mở traffic hoặc tăng traffic weight.
7. Theo dõi metrics theo version và xác nhận capacity.

Sơ đồ:

```mermaid
sequenceDiagram
    participant C as Controller
    participant B as Backend mới
    participant R as Registry / EndpointSlice
    participant L as Load Balancer
    participant M as Metrics
    C->>B: Tạo Pod / instance
    B->>B: Khởi động và warm-up
    C->>R: Đăng ký backend
    R-->>L: Cập nhật endpoint/target
    L->>B: Health check
    B-->>L: Healthy response
    L->>B: Traffic mới
    B-->>M: Request metrics
    M-->>C: Kết quả quan sát
```

Trong Kubernetes, EndpointSlice có thể được cập nhật tự động theo Pod và readiness. Với cloud load balancer, controller/provider có thể thực hiện target registration và health check theo cơ chế riêng. Không mở traffic chỉ dựa vào việc Pod object đã tồn tại.

### 4.2. Warm-up và capacity

Một Pod mới có thể trả health check thành công nhưng vẫn chưa sẵn sàng nhận tải cao vì:

- Cache rỗng.
- JIT compilation hoặc model loading chưa hoàn tất.
- Connection pool chưa được tạo đủ.
- DNS/TLS connection chưa ổn định.
- Index hoặc dữ liệu cục bộ chưa sẵn sàng.
- Autoscaler chưa mở rộng node hoặc dependency.

Có thể giữ readiness false trong giai đoạn warm-up hoặc dùng cơ chế traffic ramp để tăng tải từ từ. Nếu đưa toàn bộ traffic vào ngay sau khi health check lần đầu thành công, backend mới có thể bị quá tải trước khi ổn định.

### 4.3. Health check không phải smoke test

Health check thường chỉ xác nhận một tập điều kiện kỹ thuật nhỏ. Smoke test cần đi qua đường truy cập thực tế và kiểm tra một vài hành trình nghiệp vụ tối thiểu:

- DNS/route tới đúng service.
- TLS và authentication hoạt động.
- Request đọc/ghi thử được kiểm soát.
- Response schema đúng.
- Dependency quan trọng truy cập được.
- Phiên bản mới được nhận diện trong log/trace/metrics.

Smoke test ghi dữ liệu phải dùng tài khoản/dataset an toàn hoặc có cơ chế dọn/đối soát; không tạo tác dụng phụ thật ngoài kế hoạch.

## 5. Rút backend khỏi lưu lượng: deregistration và connection draining

### 5.1. Vì sao không thể chỉ xóa Pod?

Nếu xóa Pod ngay khi nó còn nhận request, có thể xảy ra:

- Request đang xử lý bị reset hoặc timeout.
- WebSocket/gRPC stream bị ngắt đột ngột.
- Transaction đang thực hiện bị bỏ dở.
- Client retry làm phát sinh xử lý trùng.
- Worker mất message đang xử lý hoặc ACK sai thời điểm.
- Load balancer tiếp tục gửi traffic trong khoảng propagation.
- Connection pool phía client còn giữ kết nối tới backend đã dừng.

Do đó cần phân biệt **ngừng nhận request mới** với **hoàn tất request/kết nối hiện tại**.

### 5.2. Deregistration

Deregistration là thao tác đánh dấu hoặc loại backend khỏi tập target được chọn cho traffic mới. Có thể diễn ra qua:

- Pod chuyển NotReady, khiến endpoint không còn đủ điều kiện phục vụ thông thường.
- EndpointSlice đánh dấu endpoint terminating/không Ready.
- Ingress/gateway cập nhật upstream.
- Cloud load balancer deregister target khỏi backend pool.
- Service registry nhận lệnh unregister hoặc lease hết hạn.

Deregistration có thể mất thời gian lan tới mọi proxy, node và load balancer. Vì vậy ứng dụng cần có khả năng xử lý một khoảng thời gian ngắn mà traffic mới vẫn đến trong lúc trạng thái đang được cập nhật.

### 5.3. Connection draining

Connection draining là giai đoạn backend không nhận thêm kết nối/request mới nhưng cho kết nối đang hoạt động hoàn tất trong một thời hạn.

Hành vi tùy giao thức:

- **HTTP/1.1 keep-alive:** ngừng nhận request mới trên connection hoặc đóng connection có kiểm soát sau khi response hoàn tất.
- **HTTP/2/gRPC:** gửi tín hiệu graceful shutdown/GOAWAY để client ngừng tạo stream mới trên connection cũ và mở connection mới tới backend khác.
- **WebSocket:** cần thông báo reconnect hoặc đóng có mã/lý do phù hợp; stream có thể kéo dài lâu.
- **TCP:** load balancer có thể giữ connection hiện tại trong deregistration delay, tùy loại LB và cấu hình.
- **Worker/queue:** ngừng nhận job mới, hoàn tất hoặc checkpoint job đang chạy, rồi ACK đúng thời điểm.

Không phải load balancer nào cũng có cùng semantics. Cần xác minh provider giữ connection hiện tại bao lâu, có reset connection khi hết delay không và có tiếp tục gửi request trên keep-alive connection không.

### 5.4. Graceful shutdown

Ứng dụng nên xử lý SIGTERM theo trình tự:

1. Chuyển trạng thái nội bộ sang draining.
2. Readiness trả false để ngừng nhận traffic mới qua Kubernetes Service.
3. Từ chối hoặc chuyển hướng request mới nếu chúng vẫn tới trong khoảng propagation.
4. Ngừng nhận connection/stream mới và thông báo cho client theo giao thức.
5. Chờ request đang chạy hoàn tất hoặc hủy theo timeout nghiệp vụ.
6. Flush log/metric và giải phóng connection pool.
7. Thoát trước khi termination grace period hết hạn.

Nếu tiến trình bỏ qua SIGTERM, kubelet có thể gửi SIGKILL khi hết grace period và request đang chạy bị cắt. Graceful shutdown cần được kiểm thử với request dài nhất và tình huống dependency chậm.

## 6. Phối hợp readiness, deregistration và shutdown trên Kubernetes

### 6.1. Trình tự khi Pod bị terminate

Khi Pod bị xóa, Kubernetes bắt đầu quá trình termination. EndpointSlice controller cập nhật trạng thái endpoint; endpoint đang terminate được thể hiện bằng các condition liên quan như ready, serving và terminating. Chi tiết cách dataplane xử lý endpoint terminating có thể phụ thuộc phiên bản Kubernetes và proxy implementation.

Các nguyên tắc cần giữ:

- Endpoint terminating không nên được xem như backend bình thường cho traffic mới.
- ready và serving có ý nghĩa khác nhau khi endpoint đang kết thúc.
- Việc cập nhật EndpointSlice và lan truyền tới dataplane không tức thời.
- Kết nối đã thiết lập có thể vẫn tồn tại sau khi endpoint không còn được chọn cho kết nối mới.
- Ứng dụng phải drain trong khoảng thời gian được cấp.

Kiểm tra EndpointSlice trong lúc rollout/termination thay vì chỉ xem Pod list.

### 6.2. Ví dụ Deployment có readiness và graceful termination

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "wget -qO- http://127.0.0.1:8080/internal/drain || true; sleep 5"
```

Manifest trên là ví dụ minh họa. Endpoint /internal/drain phải được ứng dụng triển khai để chuyển sang trạng thái không Ready và bắt đầu từ chối công việc mới. Image phải có shell và wget; nếu không, thay bằng handler/công cụ phù hợp với image thực tế.

preStop chạy trước khi kubelet gửi SIGTERM cho container. Thời gian thực thi preStop được tính trong terminationGracePeriodSeconds. Vì vậy, với grace period 60 giây và preStop chờ 5 giây, ứng dụng còn ít hơn 55 giây để xử lý phần shutdown sau đó; cần dành thêm buffer cho scheduling và các bước kết thúc.

### 6.3. Vì sao có thời gian chờ trong preStop?

Khi Pod bắt đầu termination, thông tin endpoint phải lan truyền qua EndpointSlice controller, kube-proxy hoặc dataplane, ingress/gateway và có thể cả cloud load balancer. Một khoảng chờ ngắn sau khi đánh dấu draining có thể giúp các lớp định tuyến ngừng gửi traffic mới trước khi tiến trình đóng listener.

Tuy nhiên:

- Không dùng một con số sleep cố định như bảo đảm propagation đã hoàn tất.
- Thời gian propagation khác nhau theo cluster, topology và cloud provider.
- Ứng dụng phải tiếp tục xử lý request đến muộn trong giai đoạn drain.
- Đo thời gian thực tế và cấu hình buffer dựa trên quan sát.
- Nếu hệ thống cần đảm bảo mạnh hơn, dùng tín hiệu/acknowledgement từ traffic manager hoặc orchestrator thay vì chỉ sleep.

### 6.4. Readiness false chủ động trước khi xóa Pod

Một số ứng dụng có thể chủ động chuyển readiness sang false trước khi nhận lệnh terminate, ví dụ khi rollout controller hoặc operator chuẩn bị rút node. Cách này hữu ích khi cần drain theo runbook riêng, nhưng phải đảm bảo:

- Có cơ chế đưa readiness về true nếu thao tác bị hủy.
- Không đánh dấu NotReady quá sớm làm giảm capacity trước khi backend thay thế sẵn sàng.
- Có người theo dõi số endpoint healthy còn lại.
- Trạng thái draining được quan sát và có timeout.
- Không để Pod NotReady vô thời hạn nếu không có quy trình phục hồi.

## 7. Phối hợp với cloud load balancer và ingress

### 7.1. Hai lớp health có thể cùng tồn tại

Một luồng điển hình:

Client → Cloud Load Balancer → Ingress/Gateway → Kubernetes Service → Pod

Mỗi lớp có thể có health check và cơ chế đăng ký riêng:

- Cloud LB kiểm tra ingress node/Pod/target.
- Ingress controller kiểm tra hoặc theo dõi upstream Service endpoints.
- Kubernetes Service chọn EndpointSlice endpoint đủ điều kiện.
- Ứng dụng thực hiện readiness/liveness riêng.

Một tầng có thể healthy trong khi tầng sau không phục vụ được. Ví dụ cloud LB thấy ingress Pod healthy, nhưng ingress không có endpoint healthy cho Service. Vì vậy phải quan sát từ ngoài vào trong và kiểm tra từng hop.

### 7.2. Deregistration delay và timeout

Cloud LB thường có cấu hình deregistration delay/connection draining. Cần chọn theo:

- Thời gian request bình thường và request dài nhất.
- Thời gian stream/gRPC/WebSocket có thể tồn tại.
- Thời gian xử lý transaction và timeout client.
- Thời gian ứng dụng drain sau khi ngừng nhận request mới.
- Termination grace period của Pod/instance.
- Thời gian propagation của target health và route.

Nếu delay quá ngắn, request dài có thể bị reset. Nếu quá dài, target cũ giữ tài nguyên và rollout chậm. Một số provider có thể kết thúc connection sau khi hết delay; một số có hành vi khác theo loại load balancer. Phải kiểm tra đúng tài liệu và cấu hình thực tế của provider.

### 7.3. Tránh hai lớp drain xung đột

Ví dụ cloud LB giữ connection 60 giây, nhưng Pod termination grace period chỉ 30 giây. Kubelet có thể buộc dừng tiến trình trước khi LB hết thời gian drain. Ngược lại, Pod có thể còn sống 120 giây nhưng LB chỉ giữ connection 10 giây, làm client bị reset sớm.

Hãy thiết kế các mốc theo thứ tự và cùng một ngân sách thời gian:

- Bắt đầu deregistration.
- Ngừng route request/connection mới.
- Chờ propagation và health state cập nhật.
- Drain in-flight request.
- Đóng listener và connection.
- Kết thúc tiến trình trước grace deadline.

Không giả định chỉ một tham số timeout có thể điều khiển toàn bộ chuỗi.

## 8. Ví dụ quan sát đăng ký và rút backend

### 8.1. Kiểm tra endpoint trước rollout

```bash
kubectl get svc catalog-api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api -o yaml
kubectl get pods -n production -l app=catalog-api -o wide
```

Xác nhận:

- Selector của Service khớp label Pod.
- EndpointSlice có đúng địa chỉ/port.
- Endpoint mới có condition Ready phù hợp.
- Số endpoint đủ capacity trước khi giảm backend cũ.
- Không có Pod Ready nhưng ứng dụng thực tế lỗi khi smoke test.

### 8.2. Theo dõi health và sự kiện

```bash
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api -w
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

Khi Pod bị terminate, quan sát condition endpoint và số endpoint còn phục vụ. Dùng dashboard load balancer/gateway để kiểm tra target health và tỷ lệ request theo backend.

### 8.3. Kiểm tra log shutdown

Ứng dụng nên log các mốc có thể đối chiếu:

- Nhận SIGTERM hoặc bắt đầu preStop/drain.
- Readiness chuyển false.
- Ngừng nhận request mới.
- Số in-flight request tại thời điểm drain.
- Request/stream cuối cùng hoàn tất.
- Connection pool đóng.
- Process exit code và thời điểm thoát.

Log cần có Pod name, release version và trace/request ID khi phù hợp; tránh ghi dữ liệu cá nhân hoặc secret.

## 9. Phối hợp backend lifecycle với bốn chiến lược deployment

| Chiến lược | Đăng ký backend mới | Kiểm tra health | Rút backend cũ |
|---|---|---|---|
| **Recreate** | Đăng ký sau khi bản mới khởi động | Chờ readiness và smoke test | Rút/dừng bản cũ trước khi tạo bản mới; downtime có thể xảy ra |
| **Rolling Update** | Pod mới được thêm dần vào EndpointSlice khi Ready | Kiểm tra từng lô và giữ đủ Available replicas | Pod cũ chuyển terminating, ngừng nhận traffic mới và drain |
| **Blue-Green** | Green được đăng ký và kiểm tra trước khi mở route | Smoke test green qua đường truy cập tương đương | Chuyển route sang green, drain blue rồi mới dừng blue |
| **Canary** | Canary backend được đăng ký riêng | Health check và metrics theo version/cohort | Giảm weight canary về 0, drain canary nếu lỗi hoặc sau khi promotion ổn định |

Các điểm cần chú ý:

- Recreate thường đơn giản về coexistence nhưng có thể tạo khoảng trống backend.
- Rolling cần capacity và readiness để backend mới khỏe trước khi backend cũ bị rút.
- Blue-Green cần hai tập backend có thể chạy song song và route switch rõ ràng.
- Canary cần traffic routing phân biệt candidate và stable; chỉ đăng ký backend chưa có nghĩa candidate nhận đúng tỷ lệ traffic.

## 10. Tình huống thực hành: thay backend API mà không cắt request

### Bối cảnh

Một API có 4 Pod v1 sau Service và ingress. Nhóm phát hành v2 bằng Rolling Update. Một số request kéo dài đến 25 giây; client dùng HTTP keep-alive. Pod có terminationGracePeriodSeconds là 30.

### Phân tích trước khi rollout

- Readiness probe hiện tại trả success ngay khi HTTP listener mở, dù cache chưa warm.
- preStop chưa chuyển app sang draining.
- 30 giây grace period chỉ nhỉnh hơn thời gian request dài nhất, chưa có buffer cho propagation và shutdown.
- Ingress và cloud LB có timeout/connection draining khác nhau.
- Nhóm chưa có dashboard in-flight request theo version.

### Kế hoạch khắc phục

1. Chỉnh readiness để chỉ thành công khi ứng dụng thực sự có thể phục vụ.
2. Thêm drain handler để readiness trả false và ngừng nhận công việc mới.
3. Xác minh EndpointSlice và ingress ngừng chọn backend cho request mới.
4. Cấu hình preStop/termination grace period có đủ ngân sách cho propagation, request dài và shutdown.
5. Ứng dụng xử lý SIGTERM, hoàn tất request đang chạy và đóng keep-alive/gRPC stream theo giao thức.
6. Đối chiếu cloud LB deregistration delay với grace period và timeout của client.
7. Thử nghiệm dưới tải với request ngắn, request dài, stream và tình huống client retry.
8. Theo dõi reset, timeout, 5xx, in-flight count và số backend healthy khi rollout.

### Quyết định vận hành

Không giảm Pod v1 nếu số backend v2 chưa đủ Ready/Available theo policy. Nếu drain vượt thời gian dự kiến, giữ rollout hoặc điều chỉnh kế hoạch theo runbook; không rút backend tiếp theo chỉ vì controller đã tạo Pod mới.

## 11. Các lỗi thường gặp và cách phòng tránh

1. **Backend đăng ký nhưng sai port/protocol.** Target có trong registry nhưng health check thất bại; đối chiếu Service port, targetPort, listener và protocol.
2. **Selector Service không khớp Pod label.** EndpointSlice trống; kiểm tra selector, namespace và labels.
3. **Readiness thành công quá sớm.** Pod nhận traffic khi cache/config/dependency chưa sẵn sàng; kiểm tra readiness contract và warm-up.
4. **Dùng liveness thay readiness.** Một lỗi dependency có thể restart hàng loạt; phân biệt traffic eligibility và process recovery.
5. **Chỉ kiểm tra Kubernetes readiness.** Cloud LB hoặc ingress có health check riêng và propagation riêng; quan sát từng tầng.
6. **Xóa Pod trước khi deregister.** Request mới vẫn có thể tới backend hoặc connection đang chạy bị cắt; phối hợp route removal và drain.
7. **Giả định endpoint biến mất tức thời.** EndpointSlice, proxy và LB cần thời gian cập nhật; ứng dụng phải chịu được request đến muộn.
8. **Drain timeout ngắn hơn request dài.** Request bị reset khi backend dừng; đo thời gian xử lý và đặt grace budget.
9. **preStop sleep dài hơn grace period.** Ứng dụng không còn đủ thời gian nhận SIGTERM và hoàn tất request; nhớ grace timer bao gồm thời gian preStop.
10. **Chỉ chờ load balancer báo unhealthy.** Health check có interval/threshold và có thể không chủ động drain connection; cần hiểu semantics của provider.
11. **Không xử lý HTTP/2, gRPC hoặc WebSocket.** Connection dài có thể sống sau khi route đổi; triển khai GOAWAY/reconnect/drain phù hợp.
12. **Worker ACK trước khi xử lý bền vững.** Rút worker có thể làm mất job; ngừng nhận việc mới, checkpoint và ACK đúng thời điểm.
13. **Rút backend cũ khi backend mới chưa đủ capacity.** Số endpoint healthy giảm và phần còn lại quá tải; theo dõi capacity toàn pool.
14. **Không kiểm thử đường shutdown.** Graceful shutdown chỉ tồn tại trên giấy; diễn tập Pod deletion trong tải thực tế có kiểm soát.

## 12. Checklist trước, trong và sau khi rút backend

| Giai đoạn | Việc kiểm tra | Bằng chứng đạt |
|---|---|---|
| Trước register | Address, port, protocol, TLS, labels, selector, network, identity | Backend được phát hiện đúng |
| Sau register | EndpointSlice/target group có target | Đúng địa chỉ và port |
| Trước route | Startup, readiness, health check, warm-up, capacity | Target healthy và smoke test đạt |
| Khi route | Traffic share, error, latency, saturation, business metrics | Traffic đến đúng version và không vượt guardrail |
| Khi deregister | Readiness false, endpoint/target chuyển trạng thái | Không còn nhận kết nối mới theo policy |
| Khi drain | In-flight requests, streams, worker jobs, client retries | Request hoàn tất hoặc được chuyển giao an toàn |
| Khi shutdown | SIGTERM, preStop, grace period, process exit | Không bị SIGKILL ngoài kế hoạch |
| Sau shutdown | Endpoint đã rút, không còn traffic, dữ liệu nhất quán | Không có reset/error tăng bất thường |

## 13. Mẫu runbook backend lifecycle

Có thể dùng mẫu sau trong release/change record:

```text
Service:
Namespace / cluster:
Release ID:
Stable version:
Candidate version:
Backend registration mechanism:
Traffic router / load balancer:
Health check path / protocol:
Readiness condition:
Target health threshold:
Deregistration delay:
Maximum request / stream duration:
terminationGracePeriodSeconds:
preStop action:
SIGTERM handling:
Drain completion signal:
On-call owner:

REGISTER:
  Expected endpoint/target:
  Port / protocol:
  Identity / network checks:

HEALTH:
  Startup complete:
  Readiness:
  Load balancer healthy:
  Smoke test:
  Capacity:

ROUTE:
  Initial traffic weight:
  Cohort / routing rule:
  Metrics / guardrails:

DEREGISTER:
  Stop new traffic:
  Propagation check:
  Connection drain:
  In-flight request/job count:

SHUTDOWN:
  SIGTERM:
  Grace period:
  Exit status:

Rollback / route restore:
Data and side-effect reconciliation:
Evidence / dashboard:
Decision / approver:
```

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Backend đã được đăng ký vào target group. Có thể lập tức gửi traffic production không?

*Gợi ý trả lời:* Không. Cần chờ initialize, readiness và load balancer health đạt, kiểm tra route/capacity và smoke test theo đường truy cập dự kiến.

**Câu 2.** Readiness probe thất bại thì liveness có cần restart container không?

*Gợi ý trả lời:* Không mặc định. Readiness loại Pod khỏi traffic thông thường; liveness chỉ restart khi tiến trình không thể phục hồi theo điều kiện đã thiết kế.

**Câu 3.** Vì sao Pod đã NotReady nhưng vẫn có thể có request đang chạy?

*Gợi ý trả lời:* Readiness chủ yếu ngăn lựa chọn endpoint cho traffic mới sau khi thay đổi lan truyền. Kết nối đã thiết lập và request in-flight có thể vẫn tồn tại; cần connection draining.

**Câu 4.** terminationGracePeriodSeconds có bao gồm thời gian chạy preStop không?

*Gợi ý trả lời:* Có. Grace countdown bắt đầu trước khi preStop chạy. Phải dành đủ thời gian cho preStop, drain, xử lý SIGTERM và thoát trước deadline.

**Câu 5.** Cloud load balancer báo target unhealthy. Điều đó có chứng minh mọi connection tới target đã đóng không?

*Gợi ý trả lời:* Không. Health status và connection draining là hai hành vi khác nhau; cần kiểm tra semantics của load balancer, deregistration delay và connection hiện tại.

**Câu 6.** Vì sao không nên chỉ dùng sleep cố định trong preStop để bảo đảm không còn traffic?

*Gợi ý trả lời:* Thời gian propagation khác nhau và không có acknowledgement rằng mọi proxy đã cập nhật. Sleep chỉ tạo buffer; cần readiness/drain logic, đo thời gian thực tế và xử lý request đến muộn.

**Câu 7.** Khi Rolling Update, có thể giảm backend cũ trước khi backend mới healthy không?

*Gợi ý trả lời:* Không nên. Phải bảo đảm đủ backend mới Ready/Available và đủ capacity trước khi rút backend cũ theo rollout policy.

## Kết luận

Điều phối backend an toàn cần phối hợp toàn bộ chuỗi **đăng ký → khởi tạo → health check → định tuyến → deregistration → connection draining → shutdown**. Kubernetes readiness, EndpointSlice, ingress và cloud load balancer có thể cập nhật ở các lớp và thời điểm khác nhau; một trạng thái healthy ở lớp ngoài không chứng minh mọi dependency phía sau đều sẵn sàng.

Khi thêm backend, chỉ mở traffic sau khi target được nhận diện, healthy và đủ capacity. Khi rút backend, ngừng traffic mới, chờ propagation, drain request/kết nối đang chạy và để ứng dụng hoàn tất graceful shutdown trong grace period. Hãy đo thời gian thực tế, kiểm thử các giao thức/kết nối dài và đối soát tác dụng phụ để Rolling Update, Blue-Green và Canary không làm gián đoạn nghiệp vụ.

