# Phân biệt tiến trình còn chạy với chức năng nghiệp vụ đang hoạt động

> **Chương: Kiểm tra sức khỏe.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này phân biệt **process còn sống** với **ứng dụng thực sự sẵn sàng xử lý nghiệp vụ**, thiết kế health check theo từng mục đích và dùng kết quả đó để điều khiển traffic, restart và promotion an toàn.

## 1. Process đang chạy không đồng nghĩa dịch vụ đang khỏe

Một container có thể vẫn tồn tại, PID chính chưa thoát và Kubernetes vẫn hiển thị Pod ở trạng thái Running. Tuy nhiên, ứng dụng bên trong có thể không phục vụ được người dùng:

- Thread pool bị cạn nên request mới nằm chờ.
- Event loop bị block dù process vẫn còn sống.
- Connection pool database hết slot.
- Dependency quan trọng timeout hoặc từ chối kết nối.
- Ứng dụng đã khởi động nhưng chưa tải xong cấu hình hoặc cache bắt buộc.
- Consumer đã mất kết nối broker nhưng process vẫn chạy.
- Request trả HTTP 200 nhưng nghiệp vụ ghi dữ liệu thất bại hoặc dữ liệu sai.

Vì vậy, cần phân biệt ít nhất ba câu hỏi:

1. **Process còn sống không?** Có cần restart instance này không?
2. **Instance có thể nhận thêm công việc không?** Có nên đưa nó vào load balancer hoặc cho phép nhận message mới không?
3. **Nghiệp vụ có đang hoạt động đúng không?** Người dùng có hoàn tất được giao dịch quan trọng với dữ liệu đúng không?

Ba câu hỏi này liên quan nhưng không thể thay thế nhau. Một health endpoint trả HTTP 200 chỉ là tín hiệu kỹ thuật; nó không tự chứng minh toàn bộ nghiệp vụ đang thành công.

## 2. Các lớp sức khỏe cần quan sát

| Lớp | Điều cần xác nhận | Ví dụ kiểm tra | Hành động có thể liên quan |
| --- | --- | --- | --- |
| Process liveness | Process còn tiến triển, không deadlock/hang | Event loop heartbeat, watchdog, local health handler | Restart process nếu thực sự không thể phục hồi |
| Startup | Khởi tạo bắt buộc đã hoàn tất | Load config, initialize runtime, mở listener | Chưa cho nhận traffic; chưa chạy liveness quá sớm |
| Instance readiness | Instance có thể nhận thêm request/công việc | Worker pool, connection pool, local state, critical dependency | Đưa vào hoặc rút khỏi routing/consumer intake |
| Dependency health | Hệ thống phụ thuộc có đáp ứng không | DB, cache, broker, identity, downstream API | Degrade, retry, circuit breaker hoặc readiness tùy mức quan trọng |
| Functional health | Luồng nghiệp vụ trọng yếu có hoàn tất đúng không | Synthetic transaction, kiểm tra invariant, canary transaction | Pause promotion, cảnh báo hoặc rollback |
| Service health/SLO | Người dùng thực tế có nhận chất lượng dịch vụ cam kết không | Availability, error rate, latency, saturation, business success | Quyết định vận hành và release gate |

Không phải mọi lớp đều nên được kiểm tra trong cùng một endpoint. Endpoint liveness nên nhỏ, nhanh và không phụ thuộc mạng; endpoint readiness phản ánh khả năng nhận việc; synthetic check và business metric nên quan sát theo luồng riêng.

## 3. Liveness: process có cần được khởi động lại?

Liveness check trả lời câu hỏi: **instance này có còn tiến triển được không, hay cần restart để thoát khỏi trạng thái bị treo?**

Các tình huống có thể cần liveness failure:

- Deadlock khiến worker thread không còn tiến triển.
- Event loop bị treo lâu hơn ngưỡng cho phép.
- Internal watchdog không nhận heartbeat.
- Process rơi vào trạng thái nội bộ không thể phục hồi an toàn.
- Runtime bị kẹt và không thể xử lý công việc dù listener còn mở.

Liveness không nên chỉ kiểm tra rằng một dependency bên ngoài đang hoạt động. Ví dụ, database tạm thời mất kết nối không có nghĩa mọi application Pod đều cần restart. Restart đồng loạt có thể làm tăng kết nối, mất cache và khiến sự cố database nặng hơn.

### 3.1. Liveness nên kiểm tra gì?

- Process chính chưa thoát.
- Event loop hoặc worker scheduler vẫn tiến triển.
- Internal watchdog/heartbeat còn mới.
- Không ở trạng thái fatal hoặc deadlocked.
- Handler health có thể phản hồi trong thời gian ngắn.

### 3.2. Liveness không nên kiểm tra gì?

- Một truy vấn database qua mạng ở mỗi lần probe.
- Tất cả downstream API đều trả lời.
- Một giao dịch nghiệp vụ đầy đủ.
- Một phép kiểm tra chậm hoặc phụ thuộc nhiều hệ thống khác.
- Chỉ một biến boolean luôn được đặt true khi process khởi động.

Nếu liveness phụ thuộc database, một đợt database outage có thể làm mọi Pod fail liveness rồi restart liên tục. Khi database phục hồi, hàng loạt Pod cùng khởi động, tạo connection storm và khiến recovery chậm hơn.

### 3.3. Ví dụ liveness endpoint

Ứng dụng có thể duy trì heartbeat nội bộ:

~~~typescript
let lastProgressAt = Date.now();

function onMainLoopProgress() {
  lastProgressAt = Date.now();
}

function isLive() {
  const heartbeatAgeMs = Date.now() - lastProgressAt;
  return heartbeatAgeMs < 15_000 && !fatalStateDetected();
}

app.get("/livez", (_request, response) => {
  if (!isLive()) {
    return response.status(503).json({ status: "not_live" });
  }
  return response.status(200).json({ status: "live" });
});
~~~

Đây là pseudocode. Heartbeat phải được cập nhật bởi thành phần thực sự cần tiến triển; nếu chỉ cập nhật từ một timer độc lập trong khi worker chính đã treo, check sẽ tạo false healthy. Với ứng dụng nhiều thread, cần theo dõi đúng thread pool hoặc luồng công việc quan trọng.

## 4. Readiness: instance có thể nhận thêm traffic không?

Readiness check trả lời câu hỏi: **instance này đã sẵn sàng và còn đủ khả năng nhận thêm công việc mới không?**

Một process có thể live nhưng chưa ready:

- Đang tải cấu hình và secret.
- Đang warm cache hoặc nạp model.
- Chưa kết nối được dependency bắt buộc.
- Chưa hoàn tất database migration/initialization cần thiết.
- Đang drain để chuẩn bị shutdown.
- Đã chạm giới hạn concurrency và cần tạm ngừng nhận thêm request.

Khi readiness thất bại trong Kubernetes, Pod thường bị loại khỏi endpoint backend của Service sau khi thay đổi endpoint được controller và dataplane áp dụng. Việc này không đồng nghĩa process bị restart.

### 4.1. Readiness không phải kiểm tra toàn bộ sản phẩm

Readiness nên phản ánh khả năng của **instance cụ thể** nhận thêm công việc. Một dependency không quan trọng với mọi route không nhất thiết làm toàn Pod unready.

Ví dụ, một API có hai nhóm chức năng:

- Tạo đơn hàng cần database và payment authorization.
- Hiển thị danh mục có thể dùng cache hoặc dữ liệu đã lưu.

Nếu recommendation service bị lỗi nhưng luồng tạo đơn vẫn hoạt động, có thể giữ Pod ready và trả kết quả degraded cho phần gợi ý. Nếu database ghi đơn hàng không thể truy cập, instance có thể không ready cho traffic yêu cầu ghi; tùy kiến trúc, có thể cần route/endpoint riêng cho read-only thay vì đánh dấu toàn bộ service unready.

Readiness toàn Pod là tín hiệu tương đối thô. Với hệ thống có route khác nhau, cần kết hợp gateway policy, per-route health, circuit breaker và response degradation.

### 4.2. Readiness khi shutdown

Khi Pod nhận SIGTERM:

1. Ứng dụng chuyển trạng thái sang DRAINING.
2. Readiness trả false để ngừng nhận công việc mới.
3. Router/load balancer cần thời gian cập nhật.
4. Ứng dụng hoàn tất request/stream đang chạy trong deadline.
5. Đóng listener và connection pool rồi thoát.

Liveness thường tiếp tục trả healthy trong quá trình drain có kiểm soát. Không nên làm liveness fail chỉ để yêu cầu Kubernetes dừng traffic; readiness là tín hiệu đúng cho mục đích đó.

## 5. Startup: ứng dụng đã khởi tạo xong chưa?

Startup check bảo vệ ứng dụng có thời gian khởi động dài. Trong Kubernetes, khi đã cấu hình startupProbe, liveness và readiness probe chưa được chạy cho tới khi startup probe thành công.

Startup có thể gồm:

- Đọc và xác thực cấu hình.
- Khởi tạo runtime, dependency injection và plugin.
- Nạp model hoặc dữ liệu tham chiếu.
- Tạo connection pool.
- Khôi phục checkpoint.
- Hoàn tất bước migration/initialization được thiết kế cho startup.
- Mở listener và chuyển sang trạng thái có thể kiểm tra readiness.

Startup không nên chạy các migration phá hủy hoặc tác vụ kéo dài không kiểm soát trong mỗi lần restart. Những thao tác đó nên là job/release step riêng có lock, checkpoint và observability.

### 5.1. Phân biệt ba probe trong Kubernetes

| Probe | Câu hỏi | Khi thất bại | Khi nào dùng |
| --- | --- | --- | --- |
| startupProbe | Ứng dụng đã khởi động xong chưa? | Container bị restart sau khi vượt ngưỡng thất bại | Startup chậm hoặc không ổn định về thời gian |
| livenessProbe | Process còn tiến triển không? | Container bị restart sau khi vượt ngưỡng thất bại | Phát hiện hang/deadlock/fatal state |
| readinessProbe | Pod có nên nhận traffic mới không? | Pod bị đánh dấu not ready và không được chọn làm endpoint Service thông thường | Warm-up, drain, dependency/instance capacity |

Readiness failure không tự restart container. Liveness/startup failure có thể khiến kubelet restart container. Phân biệt hành vi này là điều thiết yếu khi thiết kế probe.

## 6. Dependency health và functional health

Dependency health kiểm tra hệ thống mà ứng dụng cần sử dụng; functional health xác nhận một luồng nghiệp vụ có thực sự hoàn tất đúng.

### 6.1. Dependency health

Ví dụ dependency:

| Dependency | Kiểm tra có thể dùng | Câu hỏi cần trả lời |
| --- | --- | --- |
| Database | Connection acquisition, query nhẹ hoặc pool status | Có thể đọc/ghi theo nhu cầu route không? |
| Redis/cache | Ping, latency, thao tác read/write kiểm soát | Cache chỉ chậm hay là nguồn state bắt buộc? |
| Message broker | Connection, subscription, publish/consume test riêng | Producer/consumer có nhận việc được không? |
| Identity provider | Token introspection hoặc JWKS/cache status | Có xác thực request mới được không? |
| Payment provider | Synthetic/sandbox transaction hoặc telemetry giao dịch thật | Thanh toán thực có hoàn tất không? |
| Object storage | Kiểm tra quyền truy cập bucket/prefix cần dùng | Có thể đọc/ghi artifact cần thiết không? |

Một ping TCP thành công chỉ chứng minh kết nối ở mức mạng. Nó không chứng minh quyền truy cập đúng, query thành công, latency đạt hoặc thao tác nghiệp vụ hoàn tất.

### 6.2. Functional health

Functional health kiểm tra hành vi mà người dùng quan tâm:

- Đăng nhập và xác thực thành công.
- Tạo đơn hàng và đọc lại trạng thái đúng.
- Thanh toán được ghi nhận một lần.
- Gửi message và consumer xử lý theo thời hạn.
- Tải file đã upload về đúng nội dung.
- Dữ liệu đọc sau khi ghi đáp ứng consistency cần thiết.

Functional check có thể là synthetic transaction chạy định kỳ bằng tài khoản và dữ liệu kiểm thử riêng. Không nên tạo giao dịch tiền thật, gửi email khách hàng thật hoặc sửa dữ liệu production không thể hoàn tác chỉ để có một health check.

### 6.3. Business metric không nên biến thành liveness probe

Tỷ lệ thanh toán thành công giảm có thể do payment provider, ngân hàng hoặc hành vi người dùng, không nhất thiết do process cần restart. Đây là tín hiệu service/business health và release gate. Nó nên tạo alert, pause promotion hoặc kích hoạt degraded mode theo runbook, thay vì restart tất cả Pod.

## 7. Thiết kế endpoint health rõ mục đích

Một ứng dụng có thể cung cấp nhiều endpoint:

| Endpoint minh họa | Ý nghĩa | Nội dung |
| --- | --- | --- |
| /startupz | Khởi tạo hoàn tất | Config/runtime/listener đã sẵn sàng cho bước tiếp theo |
| /livez | Process còn tiến triển | Watchdog, event loop hoặc worker heartbeat |
| /readyz | Instance có thể nhận request | Không drain, pool còn khả năng, dependency thiết yếu phù hợp |
| /health/dependencies | Trạng thái phụ thuộc | DB/cache/broker/provider và latency |
| /health/business | Kết quả synthetic/business | Giao dịch thử, success rate và invariant |
| /metrics | Số liệu quan sát | Counter, histogram, gauge theo service/version |

Các endpoint health cần:

- Phản hồi nhanh, giới hạn timeout.
- Không trả secret, connection string hoặc dữ liệu cá nhân.
- Có authentication/network policy phù hợp nếu endpoint lộ thông tin nội bộ.
- Không tạo tải lớn lên dependency mỗi lần probe.
- Có semantics và status code ổn định.
- Gắn version/config revision để điều tra.

Không nhất thiết public tất cả endpoint qua Internet. Liveness/readiness thường chỉ cần kubelet hoặc hệ thống nội bộ truy cập.

## 8. Cấu hình Kubernetes cho startup, liveness và readiness

Ví dụ Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/team/orders-api:3.2.0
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
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
~~~

Giải thích:

- Startup probe cho tối đa khoảng 150 giây kiểm tra thất bại liên tiếp trước khi container bị restart (30 lần × 5 giây, chưa tính thời gian xử lý probe).
- Trong lúc startup probe chưa thành công, liveness/readiness chưa được chạy.
- Liveness có ba lần thất bại liên tiếp, mỗi chu kỳ 10 giây, trước khi kubelet restart container.
- Readiness có hai lần thất bại liên tiếp để đánh dấu Pod not ready; nó không restart container.
- minReadySeconds yêu cầu Pod phải duy trì Ready trong khoảng thời gian cấu hình trước khi Deployment tính là available.
- progressDeadlineSeconds giúp Deployment báo rollout không tiến triển trong thời gian cho phép; nó không tự rollback.

Các giá trị trên chỉ là ví dụ. Cần hiệu chỉnh theo thời gian startup, latency của endpoint, tải thực tế và mục tiêu phục hồi. Timeout quá ngắn có thể tạo false failure; timeout quá dài làm phát hiện lỗi chậm.

### 8.1. Các kiểu probe

Kubernetes hỗ trợ các handler thường dùng:

- HTTP GET: gọi endpoint health.
- TCP socket: kiểm tra có thể mở kết nối tới port.
- Exec: chạy lệnh trong container và dựa vào exit code.
- gRPC health probe: gọi health checking protocol nếu ứng dụng hỗ trợ và phiên bản Kubernetes phù hợp.

TCP connect thành công không có nghĩa handler hoặc nghiệp vụ hoạt động. Exec probe có thể tốn CPU và phụ thuộc binary trong image. HTTP endpoint thường dễ quan sát nhưng cần tránh handler bị block cùng event loop mà nó đang kiểm tra.

## 9. Readiness và dependency: tránh đánh dấu toàn bộ hệ thống unhealthy

Một câu hỏi khó là có nên đưa database hoặc dependency vào readiness không. Câu trả lời phụ thuộc vai trò của dependency với traffic mà instance nhận.

### 9.1. Dependency bắt buộc

Nếu service không thể xử lý bất kỳ request hợp lệ nào khi database mất kết nối, readiness có thể trả false để ngừng đưa traffic mới tới instance đó. Nhưng nếu database là shared dependency đang outage toàn cục, mọi Pod cùng not ready sẽ khiến Service không còn endpoint. Điều này có thể đúng với mục tiêu từ chối traffic, nhưng cũng có thể khiến gateway không còn nơi trả degraded response hoặc health route.

Hãy xác định rõ:

- Có route nào vẫn phục vụ được khi dependency lỗi không?
- Có replica/dependency khác có thể phục vụ không?
- Có cần trả lỗi nghiệp vụ có kiểm soát thay vì rút toàn bộ Pod khỏi Service?
- Có cơ chế circuit breaker/load shedding riêng không?

### 9.2. Dependency tùy chọn

Nếu recommendation, analytics hoặc một dịch vụ phụ trợ không cần cho luồng chính, không nên làm toàn Pod not ready chỉ vì dependency đó lỗi. Dùng timeout, fallback, circuit breaker và degraded response cho chức năng phụ.

### 9.3. Không kiểm tra sâu ở mọi probe

Nếu mỗi readiness probe thực hiện query nặng, nhiều Pod có thể đồng loạt gọi database theo chu kỳ. Điều này vừa tạo tải, vừa làm health check trở thành một phần của sự cố.

Có thể dùng:

- Trạng thái connection pool đã được cập nhật bất đồng bộ.
- Kiểm tra nhanh tới dependency thật sự bắt buộc.
- Cache trạng thái dependency trong một khoảng rất ngắn.
- Synthetic transaction ở một lịch riêng, không chạy theo mỗi probe.

## 10. False positive, false negative và probe flapping

Health check cũng có thể sai.

- **False positive:** báo unhealthy dù instance vẫn phục vụ được; ví dụ một lần timeout ngắn khiến Pod bị rút khỏi traffic.
- **False negative:** báo healthy dù nghiệp vụ đã hỏng; ví dụ endpoint /livez trả 200 nhưng thread pool xử lý request đã cạn.
- **Flapping:** trạng thái liên tục đổi healthy/unhealthy do ngưỡng quá nhạy hoặc dependency chập chờn.

### 10.1. Giảm false positive

- Đặt timeout phù hợp với latency của health handler.
- Dùng failureThreshold để chịu được lỗi thoáng qua.
- Tránh probe phụ thuộc vào dịch vụ không thiết yếu.
- Tách startup khỏi liveness để không restart ứng dụng khởi động chậm.
- Theo dõi probe failure theo version, node và region.

### 10.2. Giảm false negative

- Liveness theo dõi tiến triển thực, không chỉ PID.
- Readiness kiểm tra khả năng nhận request, không chỉ listener mở.
- Synthetic check kiểm tra đường nghiệp vụ từ góc nhìn client.
- Business metric kiểm tra kết quả và invariant.
- Theo dõi saturation: queue depth, thread pool, connection pool, CPU throttling và memory pressure.

### 10.3. Hysteresis và thời gian ổn định

Dùng failure/success threshold, thời gian chờ và cooldown hợp lý để tránh một lần dao động ngắn làm thay đổi trạng thái liên tục. Tuy nhiên, không trì hoãn quá lâu với lỗi nghiêm trọng. Quy tắc hard stop cho data integrity/security phải tách khỏi ngưỡng sức khỏe thông thường.

## 11. Health check trong Rolling Update, Blue-Green và Canary

Health check là đầu vào cho deployment controller và release gate, nhưng mỗi chiến lược sử dụng tín hiệu theo cách khác nhau.

| Chiến lược | Health check dùng để làm gì? | Lỗi thường gặp |
| --- | --- | --- |
| Recreate | Xác nhận bản mới startup/ready sau khi bản cũ dừng | Chỉ kiểm tra process Running rồi mở traffic quá sớm |
| Rolling Update | Chỉ đưa Pod mới vào endpoint khi readiness đạt; theo dõi rollout progress | Readiness quá nông khiến Pod lỗi vẫn nhận traffic |
| Blue-Green | Kiểm tra Green bằng smoke/synthetic trước cutover; theo dõi sau chuyển traffic | Chỉ kiểm tra Green có trả 200 mà không kiểm tra nghiệp vụ |
| Canary | So sánh health/SLI theo version và cohort ở mỗi bước tăng traffic | Metric tổng che lỗi Canary hoặc sample chưa đủ |

### 11.1. Recreate

Sau khi triển khai phiên bản mới, chờ startup probe thành công, readiness đạt và synthetic transaction xác nhận luồng cốt lõi. Không coi container đã chạy là điều kiện đủ để đưa traffic trở lại.

### 11.2. Rolling Update

Readiness là điều kiện quan trọng để Pod mới được đưa vào endpoint. Cần thêm minReadySeconds và rollout monitoring để tránh Pod vừa trả Ready trong một khoảnh khắc đã được tính là ổn định. Deployment progress deadline chỉ báo rollout không tiến triển; pipeline cần quyết định pause/rollback theo policy.

### 11.3. Blue-Green

Green có thể được kiểm tra qua internal route hoặc test endpoint trước khi chuyển traffic. Sau cutover, tiếp tục theo dõi Green và giữ Blue đủ khả năng phục hồi. Nếu Green trả health 200 nhưng tạo dữ liệu sai, health endpoint đơn giản sẽ không phát hiện; cần synthetic/business validation.

### 11.4. Canary

Metric phải tách theo release version, cohort và region. Một Canary nhận 1% traffic có thể có error rate 100% mà global error rate chỉ tăng nhẹ. Không dùng health tổng của service để kết luận Canary tốt.

Promotion gate cần kết hợp:

- Startup/readiness.
- Error rate và latency theo version.
- Saturation/resource.
- Dependency health.
- Business success/invariant.
- Sample size và observation window.

## 12. Health check cho queue consumer và worker

Với consumer, process còn sống không có nghĩa nó đang xử lý được message. Có thể kiểm tra:

- Process/worker heartbeat.
- Kết nối broker và subscription/group membership.
- Thời điểm poll/receive gần nhất khi queue đang có việc.
- Số message in-flight và thời gian xử lý.
- Ack/commit rate.
- Queue lag hoặc oldest message age.
- Retry, redelivery và DLQ.
- Khả năng ghi kết quả bền vững vào hệ thống đích.

Không nên coi “không có message mới” là unhealthy nếu queue đang rỗng. Health logic cần biết có backlog hay không và thời gian dự kiến xử lý.

### 12.1. Liveness và readiness cho worker

- Liveness: worker loop còn tiến triển, không deadlock.
- Readiness: broker client đã kết nối và worker có thể nhận thêm message.
- Draining: worker ngừng poll, xử lý in-flight và chuẩn bị thoát.
- Functional health: message được xử lý/ack đúng, lag và lỗi nằm trong ngưỡng.

Readiness false không tự pause broker consumer. Ứng dụng phải chủ động pause/cancel subscription hoặc dừng poll. Nếu liveness false trong khi worker đang drain bình thường, kubelet có thể restart process giữa lúc message đang xử lý.

## 13. Health check không thay thế SLI/SLO

Health endpoint thường là một phép kiểm tra tức thời trên một instance. SLI/SLO đo chất lượng dịch vụ theo thời gian và từ góc nhìn người dùng.

Ví dụ:

| Tín hiệu | Phạm vi | Có thể trả lời |
| --- | --- | --- |
| /livez | Một process | Process có đang tiến triển? |
| /readyz | Một instance | Có nên gửi công việc mới tới instance này? |
| Synthetic login | Một luồng kiểm thử | Luồng đăng nhập có hoạt động từ đầu đến cuối? |
| Request success rate | Toàn service hoặc theo region/version | Người dùng có nhận phản hồi thành công? |
| p95/p99 latency | Service/route/cohort | Người dùng có phải chờ quá lâu? |
| Business completion rate | Quy trình nghiệp vụ | Giao dịch có hoàn tất đúng? |
| Data integrity invariant | Dữ liệu | Kết quả có đúng và nhất quán? |

Một service có tất cả Pod Ready nhưng tỷ lệ thanh toán thành công giảm mạnh vẫn là sự cố nghiệp vụ. Ngược lại, một synthetic test lỗi do tài khoản kiểm thử hết hạn không nhất thiết có nghĩa toàn service cần restart.

## 14. Ví dụ thiết kế health policy

Một dịch vụ đặt hàng có:

- API đọc danh mục có thể dùng cache.
- API tạo đơn cần database.
- Recommendation service là tùy chọn.
- Payment provider là dependency ngoài, có circuit breaker.

Policy minh họa:

| Tín hiệu | Kết quả | Hành động |
| --- | --- | --- |
| Event loop heartbeat quá hạn | Liveness fail | Restart Pod |
| App chưa load xong config | Startup chưa đạt | Chưa nhận traffic |
| Pod đang drain | Readiness fail | Rút khỏi routing, không restart |
| Database pool cạn trên một Pod | Readiness có thể fail nếu không phục vụ được route cốt lõi | Rút instance đó, cảnh báo pool |
| Recommendation provider lỗi | Degraded, Pod vẫn có thể ready | Bỏ gợi ý, giữ luồng đặt hàng |
| Payment provider lỗi diện rộng | Business/dependency alert, circuit breaker | Từ chối có kiểm soát hoặc chuyển phương án dự phòng |
| Payment success rate giảm vượt hard threshold | Functional/business gate fail | Pause/rollback release theo phạm vi |

Policy cần xác định route nào được phục vụ trong chế độ degraded. Nếu mọi request đều cần database, database unavailable có thể làm readiness false toàn bộ; khi đó phải thiết kế gateway response, maintenance mode và incident routing có chủ đích.

## 15. Quan sát và cảnh báo

Dashboard health nên hiển thị theo service, version, Pod, region và dependency:

- Pod Ready/NotReady, restart count, reason và probe failure.
- Startup duration và time-to-ready.
- Liveness failure và restart loop.
- Request rate, error rate, latency theo route/version.
- Thread/event loop utilization và worker pool saturation.
- Database connection pool, query latency và error.
- Cache hit/miss, eviction và latency.
- Broker connectivity, queue lag, in-flight, ack/commit và DLQ.
- Synthetic transaction success và business completion rate.
- Release ID, image digest, config revision và rollout state.

Alert nên gắn với tác động và hành động. Một Pod restart đơn lẻ có thể chỉ là sự kiện; nhiều Pod cùng restart sau khi release mới lên là tín hiệu cần dừng rollout. Một dependency chập chờn có thể cần cảnh báo/circuit breaker thay vì restart ứng dụng.

Không đưa user ID, session ID hoặc token vào metric label có cardinality cao. Dùng correlation ID đã được kiểm soát trong trace/log, mask dữ liệu nhạy cảm và giới hạn retention.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng cùng một endpoint cho liveness và readiness | Restart và traffic removal bị lẫn mục đích | Tách endpoint và semantics |
| Liveness gọi database | DB outage làm mọi Pod restart | Liveness chỉ kiểm tra tiến triển nội bộ |
| Chỉ kiểm tra PID/process | Process sống nhưng event loop/worker đã treo | Heartbeat/watchdog và functional telemetry |
| Readiness chỉ trả 200 sau khi listener mở | Pod chưa warm hoặc thiếu dependency vẫn nhận traffic | Kiểm tra điều kiện nhận việc thực tế |
| Readiness phụ thuộc mọi downstream | Một dịch vụ phụ lỗi làm toàn API rút khỏi traffic | Phân biệt critical và optional dependency |
| Probe timeout quá ngắn | False failure, flapping, restart loop | Đo latency và hiệu chỉnh timeout/threshold |
| Không có startupProbe | Ứng dụng khởi động lâu bị liveness restart | Dùng startup probe với budget phù hợp |
| Dùng health endpoint thay SLO | Không phát hiện giao dịch sai hoặc lỗi chỉ ở một cohort | Thêm synthetic, business metric và SLI |
| Dùng health tổng cho Canary | Lỗi Canary bị metric Stable che | Tách metric theo version/cohort |
| Dùng readiness để dừng queue consumer | Broker vẫn giao message | Ứng dụng pause/cancel polling và drain |
| Rollout chỉ dựa trên Pod Ready | Release có thể phục vụ nhưng nghiệp vụ sai | Release gate gồm health, business và data |

## 17. Bài thực hành: process vẫn sống nhưng checkout không hoạt động

### Bối cảnh

Một dịch vụ checkout chạy 6 Pod trên Kubernetes. Sau khi rollout phiên bản 5.4:

- Tất cả Pod đều Running.
- /livez trả HTTP 200.
- /readyz cũng trả HTTP 200.
- CPU trung bình chỉ 35%, memory ổn định.
- Tỷ lệ HTTP 5xx chỉ tăng nhẹ.
- Tỷ lệ checkout hoàn tất giảm từ 98% xuống 61%.
- Database connection pool trên một số Pod đạt 100%.
- Recommendation service cũng timeout, nhưng đây là chức năng tùy chọn.

### Nhiệm vụ

1. Giải thích vì sao Running và /livez 200 chưa chứng minh checkout hoạt động.
2. Xác định có nên đưa database check vào readiness hay liveness.
3. Phân biệt lỗi database pool với lỗi recommendation service.
4. Đề xuất synthetic/business check và metric theo version.
5. Quyết định Continue, Pause hay Rollback Canary.
6. Nêu cách kiểm tra sau khi rút traffic về phiên bản ổn định.

### Gợi ý lời giải

Process còn chạy và endpoint liveness phản hồi chỉ cho thấy process chưa bị treo theo tiêu chí đã định. Checkout giảm mạnh là tín hiệu functional health thất bại. Database pool cạn có thể khiến instance không thể nhận request tạo đơn; readiness nên phản ánh khả năng phục vụ route cốt lõi, nhưng liveness không nên fail chỉ vì database timeout. Recommendation là tùy chọn nên dùng degraded response/circuit breaker, không cần rút toàn Pod khỏi traffic.

Với mức giảm checkout từ 98% xuống 61%, cần Pause promotion ngay và điều tra theo release version, route, region, database pool và request sample. Nếu lỗi tương quan với v5.4 hoặc tiếp tục vượt hard guardrail, Rollback/disable feature theo release policy. Sau khi chuyển traffic, xác minh checkout success, duplicate/order invariant, database pool, latency và queue/event downstream đã phục hồi. Không chỉ nhìn Pod Ready để kết luận rollback thành công.

## 18. Checklist thiết kế health check và release gate

### Process và startup

- [ ] Liveness kiểm tra tiến triển nội bộ, không phụ thuộc dependency ngoài không cần thiết.
- [ ] Có watchdog/heartbeat phát hiện event loop hoặc worker bị treo.
- [ ] Startup probe có đủ thời gian cho khởi tạo hợp lệ.
- [ ] Liveness không chạy trước khi startup thành công nếu startupProbe được cấu hình.

### Readiness và dependency

- [ ] Readiness phản ánh khả năng nhận thêm request/công việc.
- [ ] Dependency được phân loại critical hoặc optional theo route.
- [ ] Có degraded mode/circuit breaker cho dependency tùy chọn.
- [ ] Readiness false không bị nhầm là liveness failure.
- [ ] Queue consumer tự pause/cancel intake khi drain; không dựa riêng vào Pod readiness.

### Functional health và SLO

- [ ] Có synthetic test an toàn cho luồng nghiệp vụ cốt lõi.
- [ ] Có business metric và data invariant.
- [ ] Metric được tách theo version, region, route và cohort.
- [ ] Có sample size/observation window trước promotion.
- [ ] Alert phân biệt process failure, dependency failure và business failure.

### Kubernetes và rollout

- [ ] startupProbe, livenessProbe và readinessProbe có semantics riêng.
- [ ] timeout, period, failureThreshold và successThreshold phù hợp.
- [ ] minReadySeconds/progressDeadline được cấu hình theo mục tiêu rollout.
- [ ] Graceful shutdown, drain và termination grace period được kiểm thử.
- [ ] Pipeline dừng promotion khi gate fail; progress deadline không bị coi là auto-rollback.
- [ ] Rollback được xác minh bằng business outcome và dữ liệu, không chỉ Pod status.

## Ghi nhớ

**Process còn sống, instance sẵn sàng nhận việc và nghiệp vụ hoạt động đúng là ba mức kiểm tra khác nhau.** Liveness dùng để quyết định restart; readiness dùng để quyết định có nên đưa công việc mới tới instance; startup bảo vệ giai đoạn khởi tạo; functional health và SLI/SLO cho biết người dùng có thực sự hoàn tất nghiệp vụ với chất lượng yêu cầu hay không.

Không dùng một health endpoint để trả lời mọi câu hỏi. Liveness nên kiểm tra tiến triển nội bộ; readiness nên phản ánh khả năng phục vụ; dependency và synthetic check cần có phạm vi, tần suất và hành động riêng. Khi triển khai Rolling Update, Blue-Green hoặc Canary, hãy kết hợp probe với metric theo version, business invariant và release gate. Pod Running/Ready là điều kiện kỹ thuật cần thiết, không phải bằng chứng cuối cùng rằng bản phát hành thành công.
