# Thiết kế điều kiện sẵn sàng phản ánh khả năng phục vụ thật

## 1. Readiness phải trả lời đúng câu hỏi vận hành

Một process đang chạy không có nghĩa là nó có thể phục vụ request. Ứng dụng có thể đã mở port nhưng chưa nạp xong cấu hình, chưa kết nối được database, chưa có credential hợp lệ, connection pool đã cạn hoặc đang trong quá trình shutdown. Nếu load balancer vẫn gửi request tới instance đó, người dùng có thể nhận timeout hoặc lỗi 5xx dù Pod được báo Running.

**Readiness (sẵn sàng)** phải trả lời câu hỏi: *instance này có thể nhận thêm công việc mới theo hợp đồng phục vụ đã định nghĩa hay không?*

Điều kiện readiness cần phản ánh khả năng phục vụ thật của luồng request quan trọng, gồm:

- Ứng dụng đã hoàn tất khởi tạo và đang nhận request.
- Cấu hình, secret và phiên bản protocol cần thiết đã được nạp.
- Các dependency bắt buộc cho luồng phục vụ chính có thể được sử dụng.
- Tài nguyên và connection pool còn khả năng nhận thêm công việc.
- Instance không ở trạng thái draining, maintenance hoặc shutdown.
- Request có thể đi qua đường mạng và policy thực tế tới backend.

Readiness không phải phép kiểm tra xem process còn tồn tại hay không. Nó cũng không nên trở thành phép kiểm tra toàn bộ hệ sinh thái mỗi vài giây. Một probe tốt đủ nhẹ, có timeout, phản ánh dependency thiết yếu và không làm tăng sự cố mà nó đang cố phát hiện.

## 2. Phân biệt startup, liveness và readiness

Ba loại probe có mục đích khác nhau:

| Probe | Câu hỏi | Khi thất bại | Ví dụ |
| --- | --- | --- | --- |
| Startup | Ứng dụng đã khởi động xong chưa? | Kubernetes tiếp tục chờ trong giới hạn; hết ngưỡng thì restart container | Migration local, load model, warm cache ban đầu |
| Liveness | Process còn hoạt động và có thể tự phục hồi không? | Restart container sau số lần thất bại cấu hình | Event loop bị treo, deadlock nội bộ |
| Readiness | Instance có thể nhận request/công việc mới không? | Đánh dấu Pod chưa Ready và loại khỏi endpoint phục vụ | Chưa nạp config, đang drain, thiếu dependency bắt buộc |

### 2.1. Startup probe

Startup probe bảo vệ ứng dụng có thời gian khởi động dài. Khi startup probe chưa thành công, Kubernetes chưa chạy liveness và readiness probe của container đó. Nhờ vậy, liveness không restart ứng dụng chỉ vì nó đang load model hoặc khởi tạo cache hợp lệ.

Startup chỉ nên thành công khi quá trình khởi tạo cần thiết đã hoàn tất. Không đánh dấu startup thành công chỉ vì process đã mở port nếu app vẫn chưa thể tiếp nhận request.

### 2.2. Liveness probe

Liveness kiểm tra sức khỏe nội tại của process. Nó nên phát hiện tình trạng app không còn tiến triển và cần restart để tự phục hồi.

Không đưa mọi dependency bên ngoài vào liveness. Nếu database dùng chung bị outage và liveness của mọi Pod đều fail, Kubernetes có thể restart đồng loạt toàn bộ ứng dụng. Khi database hồi phục, các Pod cùng khởi động và tạo thêm connection burst, làm sự cố nặng hơn.

### 2.3. Readiness probe

Readiness kiểm tra instance có thể nhận thêm traffic hay không. Khi readiness fail, Kubernetes đặt điều kiện Ready của Pod thành false; endpoint controller cập nhật EndpointSlice để Service không chọn Pod đó cho traffic mới sau khi thay đổi lan truyền.

Readiness fail không đồng nghĩa container bị restart. Khi instance phục hồi và probe thành công đủ số lần, Pod có thể trở lại Ready.

### 2.4. Quan hệ giữa ba probe

~~~mermaid
flowchart TD
    A[Container starts] --> B[Startup probe]
    B -->|Chưa thành công| C[Tiếp tục chờ trong startup budget]
    C --> B
    B -->|Hết ngưỡng thất bại| X[Restart container]
    B -->|Thành công| D[Liveness và Readiness bắt đầu]
    D --> E{Process còn sống?}
    E -->|Không, lặp đủ ngưỡng| X
    E -->|Có| F{Có thể nhận công việc mới?}
    F -->|Không| G[Pod NotReady, ngừng nhận traffic mới]
    F -->|Có| H[Pod Ready, được chọn làm endpoint]
    G --> F
~~~

## 3. Định nghĩa serving contract trước khi viết probe

Không thể thiết kế readiness tốt nếu chưa xác định ứng dụng cam kết phục vụ những luồng nào. Hãy viết serving contract:

1. Các request hoặc job nào là luồng chính?
2. Dependency nào bắt buộc để hoàn tất các luồng đó?
3. Khi dependency phụ trợ lỗi, ứng dụng có thể phục vụ degraded mode không?
4. Mức concurrency, connection pool và queue capacity tối thiểu để nhận thêm traffic là bao nhiêu?
5. Có thao tác nào đang được drain hoặc không thể nhận công việc mới không?
6. Điều kiện nào khiến instance phải bị loại khỏi traffic, và điều kiện nào chỉ cần trả lỗi có kiểm soát cho một route?

Ví dụ dịch vụ orders:

- Tạo đơn cần database writer và payment adapter.
- Đọc danh sách đơn có thể tiếp tục phục vụ từ database reader.
- Gửi email xác nhận là tác vụ bất đồng bộ; email provider lỗi không nhất thiết làm API tạo đơn ngừng Ready nếu outbox đã ghi bền vững.
- Trang thống kê có thể tạm thời thiếu dữ liệu cache nhưng không ảnh hưởng luồng tạo đơn.

Với serving contract này, readiness của API orders nên tập trung vào khả năng nhận request tạo/đọc đơn theo cam kết chính. Không nên đánh dấu mọi Pod NotReady chỉ vì email provider hoặc cache thống kê tạm thời lỗi nếu ứng dụng có thể hoạt động an toàn ở degraded mode.

## 4. Phân loại dependency theo mức độ thiết yếu

### 4.1. Dependency bắt buộc và tùy chọn

| Loại | Ví dụ | Ảnh hưởng tới readiness |
| --- | --- | --- |
| Critical synchronous dependency | Database writer cho thao tác tạo đơn, service xác thực bắt buộc | Có thể làm NotReady nếu mọi request chính đều không thể hoàn tất |
| Critical local resource | Connection pool, worker thread pool, file descriptor | NotReady hoặc load shedding khi không thể nhận thêm công việc an toàn |
| Degradable dependency | Cache, recommendation, search suggestion | Thường không làm toàn Pod NotReady nếu có fallback hợp lệ |
| Asynchronous dependency | Email provider, notification, analytics | Nếu outbox/queue đã ghi bền vững, API có thể vẫn Ready |
| Optional feature dependency | Dịch vụ báo cáo hoặc tính năng không thiết yếu | Nên xử lý ở route/feature tương ứng thay vì loại toàn instance |

### 4.2. Khi nào dependency outage nên làm readiness fail?

Đặt câu hỏi: nếu request mới tới instance ngay lúc này, instance có thể hoàn thành các luồng phục vụ nằm trong contract không?

- Nếu mọi request quan trọng đều cần database writer và writer không thể truy cập, NotReady có thể phù hợp.
- Nếu chỉ chức năng gợi ý cần recommendation service nhưng API chính có fallback, Pod vẫn có thể Ready.
- Nếu email provider lỗi nhưng email được ghi vào outbox bền vững để gửi sau, API tạo đơn vẫn có thể Ready.
- Nếu token service tạm lỗi nhưng token đã cache còn hiệu lực và policy cho phép, có thể tiếp tục phục vụ trong giới hạn đã định.

Không quyết định theo tên dependency. Quyết định theo khả năng phục vụ và semantics nghiệp vụ.

### 4.3. Tránh dependency cascade

Nếu một dịch vụ global bị lỗi và readiness của tất cả service phụ thuộc đều fail, toàn bộ endpoint có thể bị rút khỏi load balancer. Kết quả có thể là 503 diện rộng dù một số request vẫn có thể phục vụ bằng cache, dữ liệu local hoặc degraded mode.

Ngược lại, giữ Ready khi mọi request đều chắc chắn thất bại cũng không hữu ích. Hãy:

- Xác định dependency nào thực sự critical cho traffic chính.
- Cho phép degraded response ở các chức năng có fallback.
- Dùng circuit breaker và timeout để giới hạn tác động.
- Có route-specific error handling nếu chỉ một số endpoint bị ảnh hưởng.
- Đưa trạng thái dependency vào telemetry riêng thay vì chỉ gộp vào một health bit.

Pod readiness thường là trạng thái toàn instance. Nếu một Pod phục vụ nhiều route với dependency khác nhau, không nên giả định một boolean có thể mô tả chính xác mọi route. Có thể giữ readiness theo luồng chính và để từng route xử lý dependency phụ trợ theo chính sách riêng.

## 5. Những điều kiện cần kiểm tra để phản ánh khả năng phục vụ

### 5.1. Khởi tạo và cấu hình

Readiness chỉ thành công sau khi:

- HTTP/gRPC listener đã bind đúng port.
- Cấu hình bắt buộc đã được parse và validate.
- Secret, certificate và identity cần thiết đã sẵn sàng.
- Schema/API version cần thiết được hỗ trợ.
- Các background initializer thiết yếu đã hoàn tất.
- Instance đã đăng ký và có thể nhận request theo traffic path thực tế.

Không đưa giá trị secret vào response health hoặc log probe.

### 5.2. Dependency và connection pool

Kiểm tra khả năng sử dụng dependency cần thiết:

- Connection pool đã khởi tạo và còn connection khả dụng.
- Database endpoint đúng role (writer/reader) và query nhẹ có thể chạy nếu contract yêu cầu.
- Credential chưa hết hạn và quyền cần thiết còn hiệu lực.
- DNS/TLS/network path tới dependency hoạt động.
- Dependency timeout nằm trong budget của request.

Một query SELECT 1 có thể hữu ích nhưng không phải bằng chứng đầy đủ rằng nghiệp vụ sẽ thành công. Nó không kiểm tra quyền trên mọi bảng, lock contention, transaction semantics hoặc capacity. Nếu chạy query mỗi lần probe trên tất cả Pod, probe có thể tạo tải phụ lên database đang suy giảm.

Có thể dùng health monitor bất đồng bộ cập nhật trạng thái gần nhất, với timestamp và ngưỡng stale rõ ràng. Probe chỉ đọc trạng thái đã tổng hợp, không tự gọi hàng loạt dependency mỗi vài giây.

### 5.3. Khả năng nhận thêm tải

Readiness cần cân nhắc instance có thể nhận thêm request không:

- Active request/concurrency đã gần giới hạn an toàn chưa?
- Connection pool còn headroom không?
- Thread/worker pool còn slot?
- CPU throttling, memory pressure hoặc file descriptor có vượt ngưỡng?
- Queue nội bộ có backlog quá lớn?
- Có đang drain hoặc shutdown không?

Không đặt ngưỡng readiness quá nhạy theo CPU tức thời. Một đợt burst ngắn có thể khiến tất cả Pod đồng loạt NotReady, dồn traffic vào số Pod còn lại và tạo cascading failure. Dùng admission control, bounded queue, load shedding, autoscaling và readiness threshold phối hợp với nhau.

### 5.4. Trạng thái drain và maintenance

Khi chuẩn bị dừng Pod hoặc chuyển traffic:

- Đánh dấu instance không nhận request mới.
- Để EndpointSlice/load balancer cập nhật.
- Drain request và connection đang hoạt động theo protocol.
- Hoàn tất hoặc checkpoint background task.
- Chỉ thoát sau khi hết grace period hoặc có chính sách xử lý phần việc còn lại.

Readiness nên fail khi instance đã bước vào drain. Tuy nhiên, readiness false không tự đóng mọi connection hiện có; cần graceful shutdown riêng.

## 6. Thiết kế endpoint health check

### 6.1. Tách endpoint theo mục đích

Ví dụ:

| Endpoint | Dùng cho | Nội dung |
| --- | --- | --- |
| /health/startup | Startup probe | Khởi tạo thiết yếu đã hoàn tất |
| /health/live | Liveness probe | Process còn tiến triển, không bị deadlock |
| /health/ready | Readiness probe và service endpoint | Có thể nhận request mới theo serving contract |
| /health/dependencies | Dashboard/diagnostic nội bộ | Trạng thái chi tiết từng dependency |

Không nhất thiết phải dùng đúng các đường dẫn này; điều quan trọng là semantics tách biệt. Endpoint diagnostics chi tiết có thể cần authentication hoặc chỉ truy cập nội bộ.

### 6.2. Response của readiness

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "status": "ready",
  "release": "orders-2.4.0",
  "acceptingWork": true
}
~~~

Khi chưa thể nhận công việc:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "status": "not_ready",
  "reason": "draining"
}
~~~

Trong thực tế, probe của Kubernetes chủ yếu cần mã HTTP thành công/thất bại. Không đưa stack trace, hostname nội bộ, credential, connection string hoặc chi tiết dễ bị khai thác vào body. Reason code nên ngắn, không nhạy cảm và có thể được ghi vào log/metric nội bộ.

### 6.3. Logic readiness minh họa

~~~text
function isReady():
    if startup_not_complete:
        return false

    if shutdown_or_drain_started:
        return false

    if required_config_invalid:
        return false

    if critical_dependency_status_is_stale_or_unavailable:
        return false

    if cannot_accept_more_work_safely:
        return false

    return true
~~~

Các điều kiện phải xuất phát từ serving contract. Ví dụ, không kiểm tra email provider nếu API có outbox bền vững và email không phải điều kiện hoàn tất request.

### 6.4. Probe phải nhẹ và có giới hạn

- Xử lý endpoint trong thời gian ngắn, có timeout.
- Không thực hiện migration, backfill hoặc thao tác ghi dữ liệu.
- Không gọi nhiều dịch vụ bên ngoài tuần tự trong mỗi probe.
- Không tạo message, gửi email hoặc thay đổi trạng thái nghiệp vụ.
- Không dùng health check như endpoint debug công khai.
- Giới hạn concurrency và log để tránh probe storm.

## 7. Thiết lập ngưỡng probe và chống flapping

### 7.1. Các tham số chính

| Tham số | Ý nghĩa | Cách lựa chọn |
| --- | --- | --- |
| periodSeconds | Khoảng thời gian giữa các lần probe | Đủ nhanh để phát hiện nhưng không tạo tải dư |
| timeoutSeconds | Thời gian tối đa cho một lần probe | Ngắn hơn period; phù hợp với latency của endpoint |
| failureThreshold | Số lần liên tiếp thất bại trước khi chuyển trạng thái | Tăng để tránh loại instance vì một lỗi transient |
| successThreshold | Số lần liên tiếp thành công để phục hồi | Có thể lớn hơn 1 cho readiness để tránh flap |
| initialDelaySeconds | Thời gian chờ trước lần probe đầu | Dùng phù hợp; startupProbe thường tốt hơn delay dài |
| terminationGracePeriodSeconds | Thời gian container được phép dừng | Phải bao phủ drain và đóng kết nối |

Giá trị cụ thể phụ thuộc ứng dụng và SLO. Không sao chép một cấu hình probe giữa các workload có startup time và request latency khác nhau.

### 7.2. Ví dụ Kubernetes Deployment

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders
          image: registry.example.com/orders:v2.4.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Trong ví dụ, startup budget xấp xỉ 150 giây theo chu kỳ và ngưỡng thất bại, chưa tính một số chi tiết thời điểm bắt đầu probe. Khi startup thành công, readiness và liveness mới bắt đầu. Readiness cần hai lần thành công liên tiếp để phục hồi; liveness chỉ restart sau ba lần thất bại liên tiếp.

Các giá trị trên là ví dụ, không phải mặc định khuyến nghị cho mọi ứng dụng. Đặt timeout đủ ngắn để phát hiện treo nhưng đủ dài để không fail do scheduler hoặc network jitter thông thường.

### 7.3. Readiness và Service Endpoint

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: prod
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Service chọn Pod theo label; EndpointSlice controller cập nhật endpoint dựa trên trạng thái Ready. Cần xác minh selector, Pod label và port khớp. Readiness probe thành công nhưng Service selector sai vẫn có thể khiến request không tới được Pod.

### 7.4. Các điều kiện readiness bổ sung

Kubernetes hỗ trợ Pod readiness gates để đưa thêm condition do controller bên ngoài cập nhật vào trạng thái Ready của Pod. Cách này có thể dùng khi cần đợi một điều kiện hạ tầng hoặc load balancer cụ thể.

Không thêm readiness gate chỉ để có thêm bước kiểm tra. Phải có controller chịu trách nhiệm cập nhật condition và xử lý khi controller không hoạt động; nếu không, Pod có thể bị giữ NotReady vô thời hạn.

## 8. Readiness trong Deployment strategy

### 8.1. Recreate

Recreate dừng Pod cũ trước khi tạo Pod mới. Readiness giúp xác nhận Pod mới đã có thể phục vụ trước khi hệ thống coi rollout hoàn tất, nhưng không loại bỏ downtime trong khoảng không có Pod sẵn sàng.

Cần:

- Startup probe phù hợp thời gian khởi động.
- Readiness phản ánh dependency và cấu hình thiết yếu.
- Smoke test qua Service sau khi Pod Ready.
- Có rollback plan nếu Pod mới không đạt readiness.

### 8.2. Rolling Update

Trong Rolling Update, readiness là một trong các điều kiện để Deployment controller tiếp tục thay Pod. Nếu Pod mới chưa Ready, rollout có thể dừng và giữ Pod cũ phục vụ.

Đặt maxSurge/maxUnavailable phù hợp capacity. Nếu readiness quá dễ, Pod chưa phục vụ được vẫn nhận traffic; nếu quá nghiêm, tất cả Pod mới có thể bị giữ NotReady và rollout không tiến triển.

### 8.3. Blue-Green

Green cần đạt readiness và synthetic test qua route nội bộ trước khi chuyển traffic. Readiness của Pod không chứng minh global load balancer, certificate, DNS, WAF hoặc route public đã đúng. Cần kiểm tra toàn bộ đường đi của request trước cutover.

### 8.4. Canary

Readiness chỉ xác nhận candidate có thể nhận request. Nó không chứng minh candidate có chất lượng tương đương Stable. Canary cần thêm metrics so sánh error rate, latency, saturation và business KPI theo version/cohort.

Một candidate có thể Ready nhưng trả kết quả nghiệp vụ sai. Vì vậy, readiness là điều kiện đầu vào của Canary, không phải điều kiện promotion duy nhất.

## 9. Readiness và load balancer bên ngoài

### 9.1. Nhiều lớp health check

Đường request có thể qua:

~~~mermaid
flowchart LR
    C[Client] --> DNS[DNS]
    DNS --> G[Global / Cloud Load Balancer]
    G --> I[Ingress / Gateway]
    I --> S[Kubernetes Service]
    S --> P[Pod readiness]
    P --> A[Application]
    A --> D[Critical dependency]
~~~

Mỗi lớp có health check và thời gian propagation riêng. Cloud load balancer có thể kiểm tra node/target hoặc health endpoint khác với Kubernetes readiness. Một Pod Ready không đảm bảo target đã được đăng ký hoặc public route đã cập nhật.

### 9.2. Đo thời gian loại endpoint

Khi readiness fail:

1. Kubelet phát hiện probe thất bại đủ ngưỡng.
2. Pod condition chuyển NotReady.
3. EndpointSlice được cập nhật.
4. kube-proxy, service mesh hoặc ingress cập nhật cấu hình.
5. Cloud load balancer có thể cần thêm chu kỳ health check/deregistration.
6. Request mới dần ngừng tới endpoint; connection đang mở có thể vẫn tồn tại.

Đo thời gian từ lúc ứng dụng bắt đầu drain đến khi không còn request mới. Không giả định việc đặt readiness false có hiệu lực tức thì ở mọi lớp.

### 9.3. Readiness và graceful shutdown

Khi terminate Pod, cần phối hợp:

- Ứng dụng chuyển sang trạng thái draining và readiness trả fail.
- Kubernetes cập nhật EndpointSlice.
- Ingress/LB ngừng gửi request mới sau propagation.
- Ứng dụng tiếp tục hoàn tất request đang chạy trong grace period.
- Đóng connection theo protocol và thoát trước khi bị SIGKILL.

Readiness không tự xử lý HTTP keep-alive, HTTP/2, gRPC stream, WebSocket hoặc background task. Cần drain semantics riêng cho từng loại kết nối.

## 10. Overload, degraded mode và load shedding

### 10.1. Khi nào instance không còn khả năng nhận thêm request?

Một số tín hiệu:

- Connection pool đã hết slot và không thể chờ trong timeout budget.
- Bounded worker/thread pool đã đầy.
- Internal queue vượt ngưỡng an toàn.
- Active request vượt concurrency limit.
- CPU throttling hoặc memory pressure kéo dài làm latency vượt SLO.
- Dependency timeout tăng khiến request mới không thể hoàn tất.

Không dùng một metric duy nhất để quyết định readiness. CPU cao có thể chỉ là tải bình thường; queue depth cao có thể được xử lý nhanh; connection pool đầy có thể do query bị kẹt. Phải hiểu bottleneck và thời gian duy trì trước khi loại instance.

### 10.2. Tránh cascading failure

Nếu tất cả Pod cùng đánh readiness fail khi tải tăng, traffic sẽ dồn vào số Pod còn lại. Những Pod này có thể quá tải và cũng fail, khiến toàn bộ Service không còn endpoint.

Kết hợp:

- Admission control và giới hạn concurrency.
- Load shedding có ưu tiên nghiệp vụ.
- Autoscaling dựa trên metric phù hợp.
- Circuit breaker và timeout budget.
- Giới hạn queue và backpressure.
- Readiness threshold có hysteresis.

Trong nhiều trường hợp, giữ Pod Ready nhưng từ chối có kiểm soát một phần request bằng 429/503 theo route tốt hơn là loại toàn Pod khỏi mọi traffic. Chọn theo serving contract và khả năng phục vụ degraded mode.

### 10.3. Degraded mode

Ví dụ khi recommendation service lỗi:

- API vẫn phục vụ trang sản phẩm với danh sách mặc định.
- Route recommendation trả lỗi riêng hoặc nội dung dự phòng.
- Pod vẫn Ready vì luồng chính không phụ thuộc recommendation.

Khi database writer lỗi và mọi thao tác tạo đơn cần writer:

- Nếu không có khả năng ghi bền vững thay thế, Pod có thể NotReady cho luồng đó.
- Nếu hệ thống có durable queue và semantics chấp nhận xử lý sau, có thể nhận request vào queue theo giới hạn đã định.
- Không nhận request rồi trả thành công nếu chưa lưu bền vững ở bất kỳ đâu.

## 11. Observability và xác minh readiness

### 11.1. Metrics cần có

Theo dõi:

- Số Pod Ready/NotReady theo version, region và zone.
- Readiness probe success/failure và reason code.
- Thời gian từ startup đến Ready.
- Thời gian từ drain signal đến endpoint removal.
- EndpointSlice/target count và tỷ lệ request theo backend.
- Request success, 5xx, timeout và p95/p99 latency.
- Connection pool usage, active request, queue depth và resource saturation.
- Dependency status/latency riêng biệt.
- Rollout duration, unavailable replica và số lần restart.

Không chỉ nhìn tỷ lệ Ready. Một cụm có 100% Pod Ready vẫn có thể trả lỗi nghiệp vụ; một cụm có một số Pod NotReady có thể vẫn phục vụ tốt nếu capacity còn đủ.

### 11.2. Log reason có cấu trúc

Khi readiness đổi trạng thái, ghi:

- Service, Pod, version, release ID và region.
- Trạng thái trước/sau và reason code.
- Dependency hoặc resource liên quan.
- Thời điểm bắt đầu lỗi và thời điểm phục hồi.
- Probe duration và trạng thái dependency monitor.

Không ghi credential, token, connection string hoặc payload nhạy cảm. Tách log ứng dụng khỏi response health public.

### 11.3. Synthetic test qua đường phục vụ thật

Health endpoint kiểm tra instance. Synthetic test kiểm tra đường request thực:

1. Resolve hostname theo DNS production hoặc test endpoint được phê duyệt.
2. Thiết lập TLS và xác thực.
3. Gửi request an toàn qua load balancer/gateway.
4. Xác nhận response từ đúng service/version.
5. Kiểm tra một thao tác đọc hoặc giao dịch synthetic có thể đối soát.
6. Xác nhận route, authorization và dependency quan trọng hoạt động.

Không dùng synthetic test có side effect không thể đảo. Không thay health probe bằng một giao dịch nghiệp vụ nặng chạy liên tục.

## 12. Failure scenarios cần kiểm thử

| Tình huống | Kết quả readiness mong đợi | Điều cần quan sát |
| --- | --- | --- |
| App đang startup chậm | NotReady cho tới khi khởi tạo xong; chưa liveness restart | Startup duration và restart count |
| Process deadlock | Liveness fail đủ ngưỡng và restart | Thời gian phát hiện, phục hồi |
| Database critical không truy cập được | NotReady nếu luồng chính không thể phục vụ | Readiness reason, dependency latency, endpoint count |
| Cache tùy chọn lỗi | Vẫn Ready nếu có fallback hợp lệ | Cache error và degraded response |
| Email provider lỗi, outbox hoạt động | API vẫn Ready nếu ghi outbox bền vững | Outbox backlog và email delivery lag |
| Connection pool đầy ngắn hạn | Không flap tức thì; load shed/backpressure | Pool wait, active requests, latency |
| Pod nhận SIGTERM | Readiness fail, ngừng nhận việc mới và drain | Endpoint removal và in-flight duration |
| Health endpoint bị treo | Probe timeout và trạng thái theo policy | Probe latency và process state |
| LB chưa cập nhật target | Pod có thể Ready nhưng public synthetic test fail | Target health và propagation delay |
| Một dependency global outage | Chỉ loại Pod nếu serving contract thực sự không thể đáp ứng | Degraded mode, blast radius và endpoint count |

### 12.1. Kiểm thử readiness flapping

Tạo dependency chập chờn hoặc tăng tải trong môi trường lab. Xác minh:

- Một lỗi transient không khiến Pod liên tục vào/ra endpoint.
- failureThreshold và successThreshold tạo hysteresis hợp lý.
- Load balancer không liên tục deregister/register target.
- Autoscaler và readiness không tạo vòng phản hồi làm giảm capacity.
- Khi dependency ổn định, Pod trở lại Ready trong thời gian dự kiến.

## 13. Runbook khi Pod Ready nhưng request vẫn lỗi

### Bước 1 – Xác định lớp lỗi

1. Kiểm tra Pod condition, startup/readiness/liveness events.
2. Kiểm tra Service selector và EndpointSlice.
3. Kiểm tra ingress/gateway route, target health và certificate.
4. Gửi synthetic request qua đúng hostname và network path.
5. So sánh lỗi theo version, region và backend.

### Bước 2 – Kiểm tra serving contract

1. Xác định request nào đang lỗi và dependency nào cần cho request đó.
2. Kiểm tra connection pool, concurrency, internal queue và timeout.
3. Xác định dependency nào critical, dependency nào có fallback.
4. Xem readiness có đang báo Ready sai hoặc NotReady quá mức không.

### Bước 3 – Ổn định

1. Dừng promotion nếu candidate gây lỗi.
2. Giảm traffic hoặc rollback route nếu cần.
3. Dùng load shedding/circuit breaker để bảo vệ dependency.
4. Không restart đồng loạt Pod nếu liveness không chứng minh process bị kẹt.
5. Khôi phục dependency hoặc bật degraded mode đã thiết kế.

### Bước 4 – Xác minh

1. Kiểm tra endpoint count và target health.
2. Gửi synthetic request qua public path.
3. Theo dõi error rate, latency và business KPI.
4. Xác nhận readiness phản ánh đúng khả năng nhận thêm request.
5. Ghi nguyên nhân và cập nhật probe/test nếu cần.

## 14. Bài thực hành: thiết kế readiness cho dịch vụ orders

**Bối cảnh:** orders API chạy trên Kubernetes. Luồng tạo đơn cần database writer; đọc lịch sử có thể dùng reader; email gửi qua outbox; recommendation là chức năng tùy chọn. Pod mới khởi động chậm do warm cache.

### Phần A – Xây serving contract

1. Liệt kê các endpoint và dependency cần cho từng luồng.
2. Phân loại database writer, reader, outbox, email và recommendation.
3. Xác định degraded mode khi email hoặc recommendation lỗi.
4. Định nghĩa khi nào Pod không thể nhận thêm request an toàn.

**Kết quả cần ghi:** dependency criticality matrix và readiness contract.

### Phần B – Thiết kế ba probe

1. Tạo startup endpoint phản ánh hoàn tất warm-up.
2. Tạo liveness endpoint kiểm tra process progress.
3. Tạo readiness endpoint kiểm tra config, drain state, dependency critical và capacity.
4. Đặt timeout, period, failureThreshold và successThreshold.
5. Đảm bảo probe không tạo side effect hoặc query nặng.

**Kết quả cần ghi:** probe design và manifest.

### Phần C – Diễn tập lỗi

1. Tăng startup time và xác nhận startupProbe không gây restart sớm.
2. Giả lập process deadlock và xác nhận liveness restart.
3. Ngắt database writer và xác nhận readiness theo serving contract.
4. Ngắt email/recommendation và xác nhận degraded mode vẫn phục vụ nếu phù hợp.
5. Làm connection pool bão hòa và kiểm tra overload behavior.

**Kết quả cần ghi:** event timeline, Pod conditions, endpoint count và synthetic result.

### Phần D – Rollout và drain

1. Thực hiện Rolling Update với readiness đúng.
2. Gửi SIGTERM khi Pod đang có request dài.
3. Xác nhận readiness fail trước khi Pod thoát và request đang chạy được drain.
4. Kiểm tra load balancer/Ingress propagation.
5. Mô phỏng candidate Ready nhưng trả business error để chứng minh cần Canary metrics ngoài readiness.

**Tiêu chí hoàn thành:** người học giải thích được sự khác nhau giữa startup, liveness và readiness; thiết kế điều kiện readiness dựa trên serving contract; phân loại dependency; tránh probe flapping/cascade; và chứng minh được request thực đi qua đúng endpoint khi rollout/drain.

## 15. Checklist thiết kế readiness

### Serving contract

- [ ] Đã xác định luồng request/job chính và dependency bắt buộc.
- [ ] Dependency tùy chọn có degraded mode hoặc fallback rõ ràng.
- [ ] Readiness phản ánh khả năng nhận thêm công việc, không chỉ process tồn tại.
- [ ] Có tiêu chí capacity/overload và drain state.

### Probe

- [ ] Startup, liveness và readiness có semantics riêng.
- [ ] Liveness không fail chỉ vì dependency dùng chung tạm outage.
- [ ] Readiness không gọi hàng loạt dependency hoặc query nặng mỗi lần.
- [ ] Probe có timeout, threshold và hysteresis phù hợp.
- [ ] Response không lộ secret hoặc chi tiết nội bộ nhạy cảm.

### Kubernetes và traffic path

- [ ] StartupProbe bảo vệ ứng dụng khởi động lâu.
- [ ] Readiness selector/port khớp Service và Pod labels.
- [ ] EndpointSlice và load balancer propagation đã được đo.
- [ ] Readiness kết hợp graceful shutdown/drain.
- [ ] Canary có metrics nghiệp vụ ngoài readiness.

### Observability và kiểm thử

- [ ] Có metric Pod Ready/NotReady theo version/region.
- [ ] Có reason code và timeline cho readiness transition.
- [ ] Có synthetic test qua traffic path thật.
- [ ] Đã test dependency outage, overload, flapping, SIGTERM và LB delay.
- [ ] Có runbook khi Pod Ready nhưng request vẫn lỗi.

**Ghi nhớ:** readiness tốt phản ánh khả năng nhận thêm request theo serving contract. Nó cần xét cấu hình, dependency thiết yếu, capacity và drain state; phải tách biệt với startup và liveness; và cần được kiểm chứng qua Service, gateway và load balancer thực tế. Readiness là điều kiện để định tuyến, còn quyết định promotion vẫn cần metrics kỹ thuật và nghiệp vụ của bản phát hành.
