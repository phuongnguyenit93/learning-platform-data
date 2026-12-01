# Phối hợp readiness với warm-up và việc đăng ký backend

## 1. Vì sao readiness phải phối hợp với warm-up và đăng ký backend?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro. Khi triển khai một phiên bản mới, Pod có thể đã được tạo và process đã chạy nhưng ứng dụng vẫn chưa đủ điều kiện nhận request thật. Ứng dụng có thể còn đang nạp cấu hình, tạo connection pool, khởi tạo cache, biên dịch JIT, tải model hoặc đồng bộ dữ liệu ban đầu.

Nếu hệ thống đánh dấu Pod Ready quá sớm, Kubernetes hoặc load balancer có thể gửi traffic vào backend chưa hoàn tất warm-up. Người dùng sẽ gặp latency cao, lỗi timeout, response thiếu dữ liệu hoặc lỗi kết nối. Nếu readiness chỉ chuyển sang Ready sau warm-up nhưng backend registration diễn ra chậm hoặc có cơ chế riêng, cần theo dõi cả hai giai đoạn để biết traffic thực sự đã được phép đi tới backend hay chưa.

**Readiness** cho biết một instance có thể nhận traffic tại thời điểm hiện tại hay không. **Warm-up** chuẩn bị tài nguyên và trạng thái cần thiết để instance xử lý request ổn định. **Backend registration** đưa instance vào danh sách backend của Service, ingress, service mesh hoặc load balancer. Ba việc có quan hệ chặt chẽ nhưng không đồng nghĩa với nhau.

Bài học này tập trung vào cách phối hợp:

- Khởi động process và hoàn thành warm-up.
- Công bố trạng thái readiness đúng thời điểm.
- Đưa Pod vào EndpointSlice hoặc service discovery.
- Đăng ký target với ingress hoặc cloud load balancer.
- Chờ backend đạt trạng thái healthy trước khi tăng traffic.
- Drain và deregister backend khi Pod dừng hoặc cần thay phiên bản.

Sau bài học, người học có thể:

1. Phân biệt startup, liveness và readiness probe.
2. Thiết kế warm-up có giới hạn thời gian và không gây quá tải dependency.
3. Xác định điều kiện để một Pod được xem là sẵn sàng phục vụ.
4. Giải thích luồng từ readiness tới EndpointSlice, service mesh và cloud load balancer.
5. Phát hiện race condition giữa warm-up, readiness và backend registration.
6. Phối hợp readiness với Rolling Update, Blue-Green và Canary.
7. Thiết kế drain, deregistration và termination grace period phù hợp.
8. Theo dõi thời gian warm-up, registration, first request và chất lượng traffic.
9. Thực hành triển khai Kubernetes có startupProbe, readinessProbe và livenessProbe.

## 2. Phân biệt trạng thái process, readiness và backend health

Một process đang chạy chưa chắc đã xử lý request được. Một Pod Ready cũng chưa chắc đã được mọi tầng định tuyến bên ngoài nhận diện ngay lập tức.

Có thể hình dung vòng đời một backend như sau:

| Trạng thái | Ý nghĩa | Có nhận traffic production? |
|---|---|---|
| Created | Pod được tạo, container chưa chạy | Không |
| Starting | Process đang khởi động | Không |
| Warming | Đang nạp cấu hình, cache, pool hoặc dữ liệu | Không |
| Ready | Ứng dụng đáp ứng điều kiện nhận request | Có thể bắt đầu được đưa vào routing |
| Registered | Backend đã được công bố/đăng ký với tầng định tuyến | Chỉ khi health gate của tầng đó cũng đạt |
| Serving | Backend thực sự nhận và xử lý traffic | Có |
| Draining | Ngừng nhận request mới, hoàn tất request đang chạy | Không nhận request mới |
| Terminating | Đang kết thúc process/container | Không |

Trong thực tế, Kubernetes Pod condition Ready, EndpointSlice conditions và target health của cloud load balancer là các trạng thái khác nhau. Chúng có thể hội tụ sau một khoảng thời gian. Không nên suy luận rằng Pod vừa chuyển Ready thì mọi gateway, proxy và load balancer đã lập tức gửi traffic tới nó.

### 2.1. Startup probe

Startup probe kiểm tra ứng dụng đã hoàn tất giai đoạn khởi động ban đầu hay chưa. Khi startup probe chưa thành công, Kubernetes chưa chạy readiness và liveness probe cho container đó.

Startup probe phù hợp với ứng dụng có thời gian khởi động dài hoặc biến động, ví dụ:

- Nạp cấu hình và secret.
- Tạo schema/client nội bộ.
- Nạp model hoặc ruleset.
- Khởi tạo framework và route.
- Mở kết nối bắt buộc tới dependency.
- Thực hiện warm-up ban đầu trước khi process có thể trả lời health endpoint.

Startup probe giúp tránh việc liveness probe giết process hợp lệ chỉ vì ứng dụng cần nhiều thời gian khởi động. Nó không thay thế readiness: sau khi startup thành công, ứng dụng vẫn có thể chưa sẵn sàng nhận traffic.

### 2.2. Readiness probe

Readiness probe kiểm tra ứng dụng có thể phục vụ request mới hay không. Nếu probe thất bại, Pod được đánh dấu NotReady và endpoint tương ứng thường không còn được chọn cho traffic thông thường qua Service.

Readiness có thể phụ thuộc vào:

- Warm-up bắt buộc đã hoàn tất.
- Cấu hình và route đã được nạp.
- Connection pool đã có khả năng phục vụ.
- Cache bắt buộc đã được khởi tạo hoặc có fallback an toàn.
- Ứng dụng không ở trạng thái draining.
- Các dependency tối thiểu cần cho request quan trọng đang khả dụng.

Readiness không nên là một bài kiểm tra sâu gọi đồng bộ tất cả hệ thống bên ngoài mỗi vài giây. Một dependency chập chờn có thể khiến toàn bộ Pod đồng loạt NotReady, làm traffic dồn vào số Pod còn lại và tạo sự cố dây chuyền. Hãy kiểm tra các điều kiện cục bộ nhanh, có timeout ngắn và chỉ kiểm tra dependency thực sự quyết định khả năng phục vụ.

### 2.3. Liveness probe

Liveness probe kiểm tra process có còn hoạt động đúng mức tối thiểu hay không. Nếu thất bại liên tiếp theo ngưỡng cấu hình, kubelet có thể restart container.

Liveness không nên phụ thuộc vào database, cache hoặc API bên ngoài. Nếu database ngừng hoạt động, việc restart mọi Pod vì liveness thất bại có thể làm tình hình tệ hơn và không sửa được nguyên nhân.

Một cách phân chia thường dùng:

- Startup: ứng dụng đã khởi động xong phần bắt buộc chưa?
- Readiness: ứng dụng có thể nhận request mới lúc này không?
- Liveness: process có bị kẹt hoặc không thể tự phục hồi không?

### 2.4. Không dùng chung một endpoint cho mọi probe một cách máy móc

Một endpoint /health tổng quát có thể khiến readiness và liveness có semantics khác nhau nhưng lại trả cùng kết quả. Ví dụ database lỗi làm /health trả 500; nếu liveness dùng endpoint đó, Kubernetes restart Pod liên tục dù process vẫn khỏe.

Nên định nghĩa endpoint hoặc handler riêng, hoặc ít nhất phân tách logic theo loại probe. Tên endpoint không quan trọng bằng hợp đồng rõ ràng và hành vi đúng.

## 3. Warm-up gồm những công việc gì?

Warm-up là các bước chuẩn bị để giảm chi phí hoặc lỗi của những request đầu tiên. Không phải mọi công việc khởi tạo đều cần hoàn thành trước khi Ready. Hãy phân biệt công việc bắt buộc với công việc có thể diễn ra nền sau khi đã bắt đầu phục vụ.

### 3.1. Cấu hình và metadata

Các việc có thể cần trước readiness:

- Đọc cấu hình đã được validate.
- Lấy secret và chứng thư cần thiết.
- Nạp route, feature flag và policy.
- Nạp danh sách tenant hoặc metadata cần thiết.
- Kiểm tra cấu hình release và compatibility.
- Khởi tạo client cho dịch vụ nội bộ.

Nếu cấu hình không hợp lệ hoặc thiếu secret bắt buộc, ứng dụng nên ở NotReady và phát cảnh báo rõ ràng. Không nên báo Ready rồi để request thật phát hiện lỗi cấu hình.

### 3.2. Connection pool

Ứng dụng có thể tạo pool cho database, Redis, broker hoặc HTTP client. Warm-up có thể:

- Tạo một số kết nối ban đầu.
- Kiểm tra authentication và TLS.
- Xác nhận connection có thể thực hiện truy vấn nhẹ.
- Khởi tạo prepared statement hoặc client metadata.
- Xác định pool size và timeout phù hợp.

Không nên mở đồng loạt hàng trăm kết nối từ tất cả Pod mới cùng lúc. Khi Rolling Update hoặc scale-out, một đợt warm-up có thể tạo connection storm lên database. Cần giới hạn pool khởi tạo, stagger Pod hoặc dùng connection proxy.

### 3.3. Cache và dữ liệu tham chiếu

Cache warm-up có thể tải:

- Cấu hình sản phẩm.
- Bảng giá hoặc danh mục.
- Policy và quyền.
- Metadata tenant.
- Lookup table thường dùng.
- Route hoặc mapping cần cho request.

Cần xác định cache nào là bắt buộc. Nếu cache có thể miss và fallback an toàn về database, Pod có thể Ready trước khi toàn bộ cache được làm nóng. Nếu một bảng policy cần thiết cho mọi request chưa có, Pod phải tiếp tục NotReady.

Warm-up cache có thể gây tải đọc lớn. Dùng batch, rate limit, jitter, TTL phù hợp và giới hạn số key nạp. Tránh để tất cả replica cùng tải toàn bộ cache tại cùng thời điểm.

### 3.4. Runtime, JIT và model

Một số runtime cần thời gian biên dịch JIT, load class, tạo thread pool hoặc khởi tạo serializer. Dịch vụ AI hoặc phân tích có thể cần nạp model vào RAM/GPU.

Có thể dùng synthetic request hoặc warm-up route nội bộ để kích hoạt code path phổ biến. Tuy nhiên, synthetic request phải:

- Không tạo side effect nghiệp vụ.
- Dùng dữ liệu test an toàn.
- Không gửi thông báo hoặc thanh toán thật.
- Có timeout và giới hạn tải.
- Không làm tăng metric nghiệp vụ như giao dịch thành công.

Nếu warm-up cần nhiều phút, hãy đo p50/p95/p99 và xác định thời gian tối đa. Không dùng một delay cố định dài thay cho tín hiệu hoàn tất thực tế.

### 3.5. Công việc có thể chạy sau readiness

Một số cache ít dùng, báo cáo nền hoặc dữ liệu không thiết yếu có thể được nạp sau khi Pod đã Ready. Trong trường hợp đó, request phải có fallback và hệ thống cần theo dõi cache hit, miss và latency.

Quy tắc quyết định:

- Nếu thiếu tài nguyên làm request có thể sai hoặc thất bại, giữ NotReady.
- Nếu thiếu tài nguyên chỉ làm request chậm nhưng vẫn có fallback an toàn, có thể phục vụ và tiếp tục warm-up nền.
- Nếu warm-up nền tạo tải đáng kể, giới hạn tốc độ và tránh cạnh tranh với traffic thật.

## 4. Thiết kế trạng thái warm-up rõ ràng

Ứng dụng nên quản lý trạng thái khởi tạo bằng một state machine đơn giản thay vì dựa vào thời gian ngủ cố định.

Ví dụ:

~~~text
INIT
  -> CONFIG_LOADING
  -> DEPENDENCY_INITIALIZING
  -> CACHE_WARMING
  -> READY
  -> DRAINING
  -> STOPPED

Bất kỳ bước bắt buộc nào thất bại:
  -> FAILED
~~~

Mỗi bước cần có:

- Điều kiện bắt đầu và kết thúc.
- Timeout.
- Số lần retry và backoff.
- Phân loại lỗi retryable/non-retryable.
- Metric thời gian thực hiện.
- Log có release ID và tên bước.
- Hành vi khi quá thời hạn warm-up.

Không để warm-up retry vô hạn. Nếu cấu hình sai hoặc credential không hợp lệ, retry liên tục chỉ làm tăng tải và che khuất lỗi. Hãy phân biệt lỗi tạm thời với lỗi cần can thiệp.

### 4.1. Readiness chỉ chuyển true khi điều kiện bắt buộc đạt

Endpoint readiness nên trả kết quả dựa trên trạng thái ứng dụng, ví dụ:

~~~text
ready =
  startup_completed
  AND mandatory_config_valid
  AND mandatory_pool_available
  AND required_cache_initialized
  AND NOT draining
  AND NOT fatal_error
~~~

Đây là logic minh họa. Mỗi dịch vụ phải chọn điều kiện dựa trên request path thực tế. Không đưa mọi dependency tùy chọn vào biểu thức readiness.

### 4.2. Readiness phải phản ánh trạng thái hiện tại

Một Pod đã Ready có thể mất khả năng phục vụ sau đó, ví dụ session store không còn truy cập được hoặc pool cạn kiệt. Readiness cần có cách chuyển về false khi ứng dụng không thể nhận request mới an toàn.

Tuy nhiên, readiness không nên flap vì một lỗi ngắn hoặc một request chậm. Cần dùng timeout, failure threshold, hysteresis hoặc circuit breaker để tránh thay đổi endpoint liên tục.

### 4.3. Warm-up idempotent và có thể tiếp tục

Nếu container restart giữa warm-up, ứng dụng cần biết bước nào phải chạy lại. Công việc warm-up nên idempotent hoặc có checkpoint. Không tạo tài nguyên trùng lặp, không chạy migration database không kiểm soát và không thực hiện side effect nghiệp vụ.

Migration database nên được quản lý như một bước release riêng với concurrency control; không coi readiness warm-up là nơi chạy migration nặng từ mọi replica.

## 5. Từ readiness tới backend registration

Khi ứng dụng chuyển Ready, các thành phần điều phối cần cập nhật danh sách backend. Luồng điển hình trên Kubernetes:

~~~mermaid
flowchart TD
    A["Container starts"] --> B["Startup probe succeeds"]
    B --> C["Warm-up continues"]
    C --> D["Readiness probe succeeds"]
    D --> E["Pod Ready condition"]
    E --> F["EndpointSlice updated"]
    F --> G["kube-proxy / CNI / service mesh observes endpoint"]
    G --> H["Ingress or cloud LB registers target"]
    H --> I["Target health check passes"]
    I --> J["Traffic gradually reaches backend"]
~~~

Luồng thực tế có thể khác tùy CNI, ingress controller, service mesh và cloud provider. Một số load balancer đăng ký node rồi route tới NodePort; một số đăng ký trực tiếp Pod IP. Có hệ thống dùng controller riêng để đồng bộ target group. Hãy xác minh đúng datapath của cluster.

### 5.1. EndpointSlice

Kubernetes dùng EndpointSlice để biểu diễn các endpoint của Service. Endpoint được cập nhật dựa trên Pod và Service selector cùng trạng thái liên quan. Readiness thường ảnh hưởng tới điều kiện ready của endpoint, giúp loại Pod chưa sẵn sàng khỏi traffic thông thường.

Các controller và data plane cần thời gian để quan sát thay đổi. Trong khoảng hội tụ, có thể tồn tại một khoảng trễ giữa thời điểm Pod Ready và thời điểm mọi node/proxy đã cập nhật endpoint.

Nếu Service cấu hình publishNotReadyAddresses, hành vi công bố endpoint có thể khác. Không bật tùy chọn này cho traffic production thông thường nếu chưa hiểu tác động.

### 5.2. Ingress và service mesh

Ingress controller hoặc service mesh có thể theo dõi EndpointSlice hoặc nguồn discovery khác để cập nhật upstream. Quá trình này có thể gồm:

- Nhận thay đổi endpoint.
- Cập nhật route/cluster.
- Kiểm tra endpoint.
- Đồng bộ cấu hình tới proxy.
- Giữ hoặc đóng connection pool cũ.

Một Pod đã Ready nhưng proxy chưa cập nhật có thể chưa nhận traffic. Ngược lại, nếu proxy giữ endpoint cũ quá lâu, request có thể còn đi tới Pod đang drain. Cần theo dõi trạng thái endpoint và backend thực tế, không chỉ đọc Pod condition.

### 5.3. Cloud load balancer

Cloud load balancer có thể cần đăng ký target, đợi health check thành công rồi mới gửi traffic. Quá trình có thể gồm:

1. Controller phát hiện Pod/Node mới.
2. Target được đăng ký vào target group.
3. Health check được gửi từ load balancer.
4. Target đạt ngưỡng healthy.
5. Target được đưa vào pool nhận traffic.

Thời gian này phụ thuộc provider, loại target, interval, timeout, healthy threshold và cấu hình health check. Một target được đăng ký chưa có nghĩa là healthy. Một target healthy ở LB cũng chưa chứng minh mọi route nghiệp vụ đều hoạt động đúng.

### 5.4. Backend registration có thể là một readiness gate bổ sung

Trong một số kiến trúc, Pod Ready là điều kiện để bắt đầu đăng ký backend, nhưng yêu cầu thực tế là chỉ phục vụ sau khi cloud LB hoặc service mesh xác nhận target healthy. Có thể cần custom readiness gate hoặc controller cập nhật condition để Pod chỉ được xem là available sau khi registration hoàn tất.

Readiness gate chỉ có tác dụng nếu một controller thực sự cập nhật condition tương ứng. Kubernetes không tự động biết target đã healthy ở cloud load balancer chỉ từ tên condition tùy chỉnh.

Không nên tạo vòng phụ thuộc: readiness đợi LB đăng ký, trong khi LB chỉ đăng ký Pod Ready. Thiết kế cần xác định rõ sự kiện nào khởi tạo registration và sự kiện nào cho phép traffic.

## 6. Phân biệt Pod Ready, endpoint ready và target healthy

| Trạng thái | Ai xác định? | Điều gì được chứng minh? | Điều gì chưa được chứng minh? |
|---|---|---|---|
| Container running | Kubelet/runtime | Process đã chạy | Ứng dụng có thể phục vụ |
| Startup succeeded | Startup probe | Khởi động ban đầu hoàn tất theo endpoint | Warm-up tùy chọn hoặc backend registration đã xong |
| Pod Ready | Kubelet và các readiness conditions | Pod đáp ứng readiness contract | Mọi proxy/LB đã cập nhật |
| EndpointSlice ready | EndpointSlice controller | Endpoint đủ điều kiện cho routing thông thường | Cloud LB target đã healthy |
| LB target healthy | Load balancer | Health check của LB thành công | Luồng nghiệp vụ end-to-end không lỗi |
| Serving verified | Synthetic/real traffic và telemetry | Backend thực sự xử lý traffic theo tiêu chí | Mọi edge case đã được kiểm chứng |

Một release gate tốt kết hợp các tín hiệu cần thiết. Ví dụ: Pod Ready, EndpointSlice có endpoint, LB target healthy, synthetic request thành công và error rate trong ngưỡng.

## 7. Cấu hình probe trên Kubernetes

Ví dụ Deployment sau tách startup, readiness và liveness. Các endpoint giả định do ứng dụng triển khai.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  minReadySeconds: 15
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: app
          image: registry.example.com/catalog-api@sha256:APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Các con số chỉ là ví dụ. Startup probe ở đây cho phép tối đa khoảng 5 phút theo chu kỳ và failure threshold, cộng thời gian timeout/độ trễ scheduling. Hãy tính budget dựa trên phân phối warm-up thực tế, không sao chép cấu hình mẫu.

### 7.1. Ý nghĩa minReadySeconds

minReadySeconds yêu cầu Pod phải duy trì trạng thái Ready trong một khoảng thời gian trước khi Deployment tính Pod là Available. Nó giúp tránh promote một Pod vừa chạm Ready nhưng nhanh chóng mất readiness.

minReadySeconds không thực hiện warm-up và không đợi cloud load balancer healthy nếu condition đó chưa được tích hợp vào readiness. Nó chỉ dựa trên trạng thái Ready mà controller quan sát.

### 7.2. Ý nghĩa progressDeadlineSeconds

progressDeadlineSeconds xác định khoảng thời gian Deployment chờ rollout tiến triển trước khi báo ProgressDeadlineExceeded. Đây là tín hiệu để operator hoặc automation điều tra; bản thân Deployment không tự rollback ứng dụng chỉ vì deadline này hết.

Hãy đặt deadline đủ lớn cho startup, warm-up, registration và rollout nhưng không quá dài để che một release bị kẹt.

### 7.3. Readiness gate tùy chỉnh

Nếu cần chờ một controller bên ngoài xác nhận điều kiện, có thể khai báo readinessGates:

~~~yaml
spec:
  readinessGates:
    - conditionType: networking.example.com/target-healthy
~~~

Đây là ví dụ tên condition tùy chỉnh. Một controller cần cập nhật condition này khi target registration/health đã đạt. Nếu không có controller, condition sẽ không tự chuyển true và Pod có thể bị giữ NotReady.

Dùng readiness gate khi có integration rõ ràng và cần điều kiện đó để bảo đảm an toàn. Tránh thêm condition chỉ để phản ánh trạng thái không cần thiết hoặc không có owner.

## 8. Phối hợp warm-up với Rolling Update

Rolling Update tạo Pod mới trước hoặc trong khi Pod cũ được giảm theo chiến lược maxSurge/maxUnavailable. Readiness quyết định Pod mới có được tính là sẵn sàng và tham gia Service hay không.

Một trình tự phù hợp:

1. Tạo Pod candidate.
2. Startup probe chờ process hoàn tất khởi động ban đầu.
3. Ứng dụng chạy warm-up bắt buộc.
4. Readiness chuyển true.
5. EndpointSlice và các proxy cập nhật endpoint.
6. Cloud LB hoặc ingress đăng ký và health check target nếu cần.
7. Target nhận traffic.
8. Deployment chờ minReadySeconds và tiếp tục rollout.
9. Pod cũ được drain theo termination flow.

Nếu maxSurge quá thấp, rollout có thể chậm khi warm-up mất nhiều thời gian. Nếu maxSurge quá cao, nhiều Pod mới cùng warm-up có thể tạo tải lớn lên database, Redis hoặc broker. Cần tính capacity cho cả traffic thật và warm-up.

### 8.1. Giữ đủ capacity trong lúc warm-up

Ví dụ có 6 replica, mỗi Pod mới cần 90 giây để nạp cache. Nếu tạo nhiều Pod cùng lúc, hệ thống cache có thể bị quá tải. Có thể:

- Giới hạn maxSurge.
- Giới hạn số warm-up đồng thời bằng semaphore hoặc queue.
- Nạp cache theo batch và có rate limit.
- Dùng cache dùng chung đã được prewarm.
- Chia warm-up theo shard hoặc tenant.
- Đo connection pool và database load.

Không giảm maxUnavailable về 0 rồi giả định hệ thống tự đủ capacity. Nếu resource quota hoặc node capacity không đủ để chạy surge Pod, rollout có thể Pending.

### 8.2. Readiness flapping

Nếu readiness chuyển Ready rồi NotReady liên tục do warm-up cache bị eviction hoặc dependency chập chờn, Deployment có thể không tiến triển và traffic dao động.

Cần xác định readiness phản ánh điều kiện bắt buộc nào, đặt ngưỡng và hysteresis phù hợp, đồng thời tránh phụ thuộc vào metric nhiễu. Với cache có thể miss an toàn, không nên làm Pod NotReady chỉ vì hit ratio giảm trong một khoảng ngắn.

## 9. Phối hợp với Blue-Green và Canary

### 9.1. Blue-Green

Trong Blue-Green, pool Green cần hoàn tất warm-up và được xác nhận healthy trước khi chuyển traffic. Một quy trình:

1. Deploy Green song song Blue.
2. Giữ Green NotReady trong khi warm-up bắt buộc.
3. Xác minh Pod Ready và EndpointSlice.
4. Chờ ingress/cloud LB đăng ký target và health check đạt.
5. Chạy synthetic request qua đúng đường routing production.
6. Chuyển một phần hoặc toàn bộ traffic sang Green.
7. Theo dõi error rate, latency và business metric.
8. Giữ Blue trong cửa sổ rollback và drain trước khi dừng.

Nếu đổi selector của Service ngay khi Green mới Ready, cần hiểu việc EndpointSlice và proxy cập nhật có độ trễ. Không nên xóa Blue trước khi xác nhận Green thực sự nhận traffic và có thể phục vụ.

### 9.2. Canary

Canary cần candidate đã warm-up trước khi nhận traffic thử nghiệm. Nếu 1% traffic đầu tiên rơi vào cache lạnh hoặc JIT chưa hoàn tất, metric có thể phản ánh cold start thay vì chất lượng bản phát hành.

Có thể dùng hai pha:

- **Warm-up phase:** candidate chưa nhận traffic user; synthetic traffic nội bộ kích hoạt các code path an toàn.
- **Canary phase:** candidate nhận một tỷ lệ traffic thật có kiểm soát.

Synthetic traffic phải tách khỏi metric business và không tạo side effect. Khi mở canary, cần kiểm tra backend health và warm-up state của từng Pod, không chỉ một Pod đại diện.

### 9.3. Registration theo weight

Một số gateway/LB cho phép target healthy rồi tăng weight dần. Có thể bắt đầu 1%, 5%, 10%, 25%, 50% và 100% theo thời gian quan sát. Tỷ lệ và thời gian là ví dụ; quyết định dựa trên error budget, sample size và rủi ro.

Nếu một target mới chỉ nhận traffic sau khi đạt healthy threshold, hãy bảo đảm health check không chỉ kiểm tra process mà còn phản ánh warm-up bắt buộc.

## 10. Backend registration và slow start

### 10.1. Vì sao cần slow start?

Một Pod vừa Ready có thể chưa có cache nóng, connection pool chưa đạt trạng thái ổn định hoặc runtime vẫn đang tối ưu code path. Nếu load balancer gửi ngay lượng traffic lớn, backend có thể bị quá tải ngay trong phút đầu.

Slow start tăng traffic tới target mới theo thời gian thay vì đưa ngay về tỷ trọng đầy đủ. Nó hữu ích khi target có khả năng phục vụ nhưng cần thời gian tăng tải.

Slow start không thay thế warm-up bắt buộc. Nếu Pod chưa thể xử lý request đúng, phải giữ NotReady; không dùng slow start để gửi một ít request vào backend chưa sẵn sàng.

### 10.2. Health check và slow start

Cần phân biệt:

- Health check: target có đủ điều kiện nhận traffic không?
- Slow start: tăng tải tới target healthy theo lộ trình nào?
- Readiness: ứng dụng có thể nhận request mới không?
- Warm-up: tài nguyên và state nào cần chuẩn bị trước hoặc sau khi Ready?

Một target có thể healthy nhưng vẫn cần slow start. Một target NotReady không nên nhận traffic chỉ vì slow start được bật.

### 10.3. Registration delay và target health

Đo các mốc thời gian:

- T0: container bắt đầu.
- T1: startup probe thành công.
- T2: warm-up bắt buộc hoàn tất.
- T3: readiness thành công.
- T4: endpoint được công bố.
- T5: LB target được đăng ký.
- T6: target healthy.
- T7: request đầu tiên đi qua LB.
- T8: target đạt traffic weight dự kiến.

Khoảng T3–T6 phản ánh độ trễ registration/health. Khoảng T6–T8 phản ánh quá trình mở traffic. Nếu T7 xảy ra trước T2, có thể readiness hoặc registration gate đang sai.

## 11. Ngăn race condition khi Pod khởi động

### 11.1. Readiness chuyển true quá sớm

Nguyên nhân thường gặp:

- Health endpoint chỉ kiểm tra process còn sống.
- Warm-up chạy background nhưng không được đưa vào readiness state.
- Cache được tạo object nhưng chưa nạp dữ liệu.
- Pool được tạo nhưng chưa có connection hoạt động.
- Ứng dụng trả 200 trước khi nạp policy hoặc route.
- Health check của LB chỉ gọi root path trả trang tĩnh.

Khắc phục bằng cách định nghĩa ready contract theo khả năng phục vụ thực tế và test endpoint trước khi đưa Pod vào Service.

### 11.2. Backend đăng ký trước khi ứng dụng sẵn sàng

Có thể xảy ra khi cloud controller đăng ký Node hoặc Pod theo sự kiện khác với Pod Ready, hoặc một custom target registration script chạy quá sớm.

Cần xác minh controller chỉ đưa target vào pool traffic sau khi readiness/health gate đạt. Nếu không, dùng cơ chế deregister/disable target cho tới khi warm-up xong.

### 11.3. Load balancer health check quá dễ

Một endpoint trả 200 chỉ vì HTTP server đã bind port không chứng minh route nghiệp vụ hoạt động. Health check nên kiểm tra một tập điều kiện nhỏ, nhanh và có ý nghĩa.

Không nên làm health endpoint thực hiện truy vấn nặng hoặc gọi nhiều dependency mỗi lần. Có thể ứng dụng cập nhật readiness state nội bộ dựa trên warm-up/health monitor, rồi endpoint chỉ đọc trạng thái đó.

### 11.4. Pod Ready nhưng LB chưa cập nhật

Đây thường là độ trễ hội tụ. Không nên coi là lỗi ngay lập tức nếu nằm trong budget. Tuy nhiên, nếu vượt ngưỡng, cần điều tra controller, quota target group, API throttling, health check path, security group, network policy hoặc registration failure.

### 11.5. Registration thành công nhưng traffic không tới

Kiểm tra:

- Service selector và EndpointSlice.
- Ingress route và upstream configuration.
- Target group/target health.
- Security group, firewall và network policy.
- DNS, node port hoặc Pod IP mode.
- Weight/priority của backend.
- Connection pool của proxy.
- Đường đi thực tế từ client tới Pod.

Không kết luận registration đúng chỉ vì control plane hiển thị target đã được thêm.

## 12. Drain và deregistration khi Pod dừng

Readiness không chỉ dùng khi khởi động. Khi Pod cần dừng, ứng dụng phải ngừng nhận request mới trước khi process kết thúc.

Một quy trình thường dùng:

1. Chuyển ứng dụng sang trạng thái draining để readiness trả false.
2. Kubernetes cập nhật Pod/EndpointSlice; endpoint được đánh dấu không còn ready cho traffic mới.
3. Proxy, ingress và cloud LB quan sát thay đổi và ngừng gửi request mới.
4. Backend chờ propagation/deregistration.
5. Request đang chạy và stream được hoàn tất hoặc đóng có kiểm soát.
6. Ứng dụng flush state cần thiết và nhận SIGTERM.
7. Process kết thúc trước khi termination grace period hết.

Khi Pod bị xóa, EndpointSlice có thể đánh dấu endpoint terminating và ready false. Tuy nhiên, kết nối đã mở vẫn có thể tồn tại; readiness không tự đóng WebSocket, HTTP/2 hoặc TCP connection.

### 12.1. preStop và SIGTERM

preStop hook có thể gọi một lệnh hoặc endpoint nội bộ để bật chế độ drain, sau đó chờ một khoảng thời gian propagation. Hook này chạy trước khi container nhận tín hiệu dừng và thời gian hook được tính vào termination grace period.

Ví dụ manifest rút gọn:

~~~yaml
spec:
  terminationGracePeriodSeconds: 90
  containers:
    - name: app
      lifecycle:
        preStop:
          exec:
            command:
              - /app/bin/drain-hook
~~~

drain-hook là chương trình do ứng dụng cung cấp, cần idempotent và có timeout. Nó có thể yêu cầu app chuyển readiness false, dừng nhận request mới và chờ trạng thái drain. Không nên giả định một câu lệnh sleep cố định bảo đảm mọi load balancer đã deregister target.

### 12.2. Tính termination grace period

Có thể ước lượng budget:

~~~text
terminationGracePeriodSeconds >=
  readiness_and_endpoint_propagation
  + load_balancer_deregistration
  + in_flight_request_drain
  + stream_close_or_reconnect
  + application_shutdown
  + safety_margin
~~~

Các khoảng thời gian có thể chồng lấp tùy nền tảng. Cần đo thực tế và xác nhận hook không chiếm hết grace period trước khi ứng dụng kịp xử lý SIGTERM.

Nếu LB deregistration delay dài hơn termination grace period, Pod có thể bị kill khi LB vẫn gửi request. Nếu grace period quá dài, rollout hoặc node drain có thể bị chậm. Cần phối hợp timeout của ứng dụng, proxy và cloud LB.

### 12.3. PodDisruptionBudget

PodDisruptionBudget giúp giới hạn số Pod có thể bị gián đoạn bởi một số voluntary disruption như drain node. Nó không thay thế readiness, không đảm bảo warm-up thành công và không thay thế chiến lược maxUnavailable của Deployment. Cần hiểu loại disruption nào tôn trọng PDB và cấu hình phù hợp với capacity thực tế.

## 13. Đặt timeout và ngưỡng probe

### 13.1. Startup budget

Đo thời gian từ container start đến khi warm-up bắt buộc hoàn tất qua nhiều lần deploy và nhiều điều kiện tải. Dùng phân vị cao như p95/p99 cộng safety margin để chọn startup budget.

Một cách ước lượng:

~~~text
startup_budget =
  process_startup_p99
  + mandatory_warmup_p99
  + scheduling_and_dependency_margin
~~~

Nếu warm-up có thể kéo dài do cache lớn, hãy tách thành bước theo batch và theo dõi progress thay vì chỉ tăng failureThreshold vô hạn.

### 13.2. Readiness interval

Probe quá dày tạo request kiểm tra không cần thiết. Probe quá thưa làm chậm phát hiện Pod đã sẵn sàng hoặc đã mất readiness. Chọn period, timeout và failure threshold theo tốc độ thay đổi của ứng dụng và mức độ nhạy cảm của traffic.

Readiness handler nên nhanh, không block trên tác vụ warm-up đang chạy. Nó chỉ đọc trạng thái đã được cập nhật bởi quá trình khởi tạo.

### 13.3. Liveness threshold

Liveness nên cho process đủ thời gian tự phục hồi với lỗi tạm thời. Nếu timeout quá thấp, một lúc CPU bị throttling có thể khiến tất cả Pod restart cùng lúc. Tránh đặt liveness timeout nhỏ hơn độ trễ bình thường của endpoint health trong điều kiện tải cao.

### 13.4. Health check ở nhiều tầng

Có thể có các health check riêng:

- Kubernetes readiness.
- Ingress upstream health.
- Cloud load balancer target health.
- Service mesh outlier detection.
- Synthetic transaction từ bên ngoài.
- Business-level monitor.

Mỗi tầng có mục tiêu và ngưỡng riêng. Không nên để các tầng mâu thuẫn, ví dụ Kubernetes coi Pod Ready nhưng LB liên tục đánh unhealthy vì health path khác.

## 14. Observability: đo warm-up và registration end-to-end

Cần đo thời gian và tỷ lệ thành công cho từng giai đoạn, không chỉ đếm Pod Ready.

| Nhóm | Metric | Mục đích |
|---|---|---|
| Startup | Process startup duration | Phát hiện khởi động chậm |
| Warm-up | Warm-up duration theo bước | Tìm cache/pool/model khởi tạo chậm |
| Readiness | Probe success/failure, transition count | Phát hiện readiness quá sớm hoặc flapping |
| Endpoint | Thời gian từ Pod Ready tới EndpointSlice update | Đo propagation trong cluster |
| Registration | Target registration latency/failure | Phát hiện controller/LB chậm hoặc lỗi |
| LB health | Time to healthy, unhealthy count | Biết target có vượt health check không |
| Traffic | Time to first request, request rate per target | Xác minh traffic thực sự tới backend |
| Quality | 5xx, timeout, p95/p99 latency | Phát hiện cold-start regression |
| Capacity | CPU, memory, pool saturation, cache hit | Đánh giá tác động warm-up |
| Drain | Deregistration duration, active requests at exit | Phát hiện Pod kết thúc quá sớm |

### 14.1. Correlation và release metadata

Log và metric nên có:

- Release ID hoặc image digest.
- Pod name/UID và node/zone.
- Warm-up step.
- Thời điểm readiness transition.
- Endpoint/target identity.
- Backend track: stable/candidate.
- Kết quả health check.
- Drain start/end.

Không đưa user ID, session ID hoặc token thô làm metric label vì cardinality và privacy. Dùng các dimension có giới hạn như release, namespace, zone, service và target state.

### 14.2. Alert và rollout gate

Ví dụ điều kiện giữ rollout:

- Warm-up p95 vượt budget đã đặt.
- Pod Ready nhưng chưa có EndpointSlice trong thời gian cho phép.
- Target registration failure tăng.
- LB healthy nhưng synthetic request thất bại.
- Error rate hoặc p95 latency tăng sau first traffic.
- Readiness flapping vượt ngưỡng.
- Pod bị kill trước khi drain hoàn tất.

Khi telemetry của registration bị thiếu, không nên tự động promote chỉ dựa vào Pod Ready. Trạng thái thiếu bằng chứng cần được điều tra hoặc giữ rollout.

## 15. Bài thực hành: warm-up và đăng ký backend có kiểm soát

### Mục tiêu

Triển khai một dịch vụ catalog trên Kubernetes với startup, readiness và liveness probe riêng. Mô phỏng warm-up cache và connection pool, quan sát EndpointSlice, sau đó đưa candidate qua gateway hoặc load balancer thử nghiệm.

### Chuẩn bị

- Một Kubernetes cluster thử nghiệm.
- Namespace dành cho bài lab.
- Deployment stable và candidate.
- Service trỏ tới Pod theo label.
- Ứng dụng có các endpoint /startupz, /readyz, /livez và endpoint drain nội bộ.
- Một bước warm-up có thời gian quan sát được.
- Dashboard hoặc lệnh xem Pod, EndpointSlice và target health.
- Gateway/ingress hoặc cloud LB nếu môi trường hỗ trợ.

### Kịch bản A — Readiness quá sớm

1. Deploy ứng dụng có readiness chỉ kiểm tra HTTP server đã bind port.
2. Cố ý làm cache warm-up mất 30 giây.
3. Gửi traffic ngay sau Pod Ready.
4. Ghi nhận cache miss, latency và lỗi trong khoảng warm-up.
5. Thay readiness để chỉ trả true khi điều kiện bắt buộc hoàn tất.
6. Lặp lại và so sánh first-request latency.

### Kịch bản B — Registration chậm

1. Deploy candidate với readiness đúng.
2. Theo dõi thời điểm Pod Ready và EndpointSlice có endpoint.
3. Theo dõi thời điểm ingress/LB đăng ký target.
4. Ghi thời điểm target healthy và request đầu tiên tới candidate.
5. So sánh các khoảng thời gian với budget.
6. Nếu target không healthy, kiểm tra health path, network và controller events.

### Kịch bản C — Warm-up gây quá tải dependency

1. Scale candidate lên nhiều replica.
2. Cho mọi Pod đồng thời nạp cache và mở connection pool.
3. Theo dõi database connection, Redis load và warm-up duration.
4. Giới hạn warm-up concurrency và thêm jitter.
5. Lặp lại để so sánh tải đỉnh và thời gian toàn rollout.
6. Chọn maxSurge và warm-up limit phù hợp.

### Kịch bản D — Drain và deregistration

1. Mở request dài hoặc WebSocket tới một Pod.
2. Bắt đầu xóa Pod hoặc rollout.
3. Theo dõi readiness false, EndpointSlice update và LB deregistration.
4. Xác minh request mới không tới Pod draining.
5. Xác minh request/stream hiện tại hoàn tất hoặc reconnect.
6. Kiểm tra process kết thúc trước termination grace period.
7. Lặp lại với grace period quá ngắn để quan sát lỗi có thể xảy ra.

### Bảng ghi kết quả

| Giai đoạn | Timestamp | Duration | Thành công? | Metric/bằng chứng |
|---|---|---:|---|---|
| Container start |  |  |  |  |
| Startup probe success |  |  |  |  |
| Warm-up complete |  |  |  |  |
| Readiness true |  |  |  |  |
| EndpointSlice updated |  |  |  |  |
| LB target registered |  |  |  |  |
| LB target healthy |  |  |  |  |
| First request |  |  |  |  |
| Drain start |  |  |  |  |
| Deregistration complete |  |  |  |  |
| Process exit |  |  |  |  |

### Câu hỏi phân tích

- Vì sao process đã chạy không có nghĩa Pod đã Ready?
- Startup probe và readiness probe có vai trò khác nhau ra sao?
- Nếu warm-up tiếp tục sau khi startup probe thành công, readiness cần hoạt động thế nào?
- Vì sao readiness không nên gọi tất cả dependency bên ngoài ở mỗi lần probe?
- EndpointSlice Ready có bảo đảm cloud LB target đã healthy không?
- Làm thế nào phát hiện Pod Ready nhưng chưa nhận traffic?
- Khi nào nên dùng custom readiness gate?
- Vì sao slow start không thể thay thế warm-up bắt buộc?
- Làm thế nào để warm-up không tạo connection storm?
- Vì sao readiness false không tự đóng WebSocket hoặc HTTP/2 connection?

### Tiêu chí hoàn thành

- Có ba probe với semantics riêng và endpoint đúng.
- Pod chỉ Ready sau warm-up bắt buộc.
- Có bằng chứng EndpointSlice được cập nhật.
- Nếu có LB, xác minh target registration và healthy state.
- Đo được time-to-ready và time-to-first-request.
- Warm-up có timeout, retry/backoff và giới hạn concurrency.
- Rolling Update không làm mất capacity vượt ngưỡng.
- Drain/deregistration hoàn tất trước khi process bị kill.
- Có dashboard/log đủ để xác định chậm ở warm-up, readiness hay registration.

## 16. Checklist trước khi mở traffic tới backend mới

- [ ] Startup, readiness và liveness có semantics riêng.
- [ ] Startup probe đủ budget cho process startup và warm-up bắt buộc.
- [ ] Readiness chỉ true khi ứng dụng có thể phục vụ request an toàn.
- [ ] Readiness handler nhanh, có timeout và không gọi dependency nặng liên tục.
- [ ] Liveness không phụ thuộc database hoặc dịch vụ bên ngoài.
- [ ] Warm-up có danh sách bước, timeout, retry và trạng thái quan sát được.
- [ ] Warm-up không tạo side effect nghiệp vụ.
- [ ] Warm-up concurrency được giới hạn để tránh connection/cache storm.
- [ ] Cache có fallback an toàn hoặc được xem là điều kiện bắt buộc rõ ràng.
- [ ] Pod Ready được đối chiếu với EndpointSlice.
- [ ] Ingress/service mesh/cloud LB registration được xác minh.
- [ ] Target healthy trước khi tăng traffic theo policy.
- [ ] Synthetic request không tạo giao dịch thật và được tách khỏi business metric.
- [ ] minReadySeconds và progressDeadlineSeconds phù hợp với warm-up/rollout.
- [ ] maxSurge/maxUnavailable không làm thiếu capacity hoặc quá tải dependency.
- [ ] Có kế hoạch slow start nếu target cần tăng tải dần.
- [ ] Readiness chuyển false khi bắt đầu drain.
- [ ] Deregistration, request draining và termination grace period đã được tính.
- [ ] WebSocket/gRPC có chiến lược reconnect hoặc graceful shutdown.
- [ ] Có metric cho warm-up duration, registration latency, target health và first request.
- [ ] Có rollback/pause gate khi registration hoặc health check không đạt.

## 17. Tự đánh giá

Người học hoàn thành bài khi có thể giải thích đầy đủ đường đi từ container startup tới request đầu tiên qua backend. Người học cần phân biệt process running, startup complete, Pod Ready, EndpointSlice ready, target healthy và serving verified. Người học cũng phải xác định warm-up nào bắt buộc, warm-up nào có thể chạy nền, và cách đo độ trễ registration.

**Sai lầm cần tránh:** trả readiness thành công ngay khi port mở; dùng liveness để kiểm tra database; cho rằng Pod Ready đồng nghĩa load balancer đã gửi traffic; dùng sleep cố định thay cho warm-up state; bật slow start cho backend chưa đủ điều kiện; chạy warm-up đồng loạt gây quá tải; và xóa Pod khi LB hoặc connection vẫn còn gửi request.

Kết quả cuối cùng là một quy trình khởi động và đăng ký backend có thể quan sát: ứng dụng warm-up theo điều kiện, readiness phản ánh khả năng phục vụ, các tầng định tuyến xác nhận target healthy rồi mới mở traffic; khi dừng, backend được đánh dấu draining, deregister và hoàn tất kết nối trước khi process kết thúc. Nhờ vậy, rollout giảm lỗi cold-start và tránh đưa traffic vào backend chưa sẵn sàng.

