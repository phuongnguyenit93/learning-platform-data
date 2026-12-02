# Phân biệt startup, readiness, liveness và smoke test sau triển khai

> **Chương:** Kiểm tra sức khỏe  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** phân biệt các tín hiệu kiểm tra vòng đời ứng dụng; cấu hình startup, readiness và liveness probe trên Kubernetes; thiết kế smoke test sau deploy qua đường truy cập thực tế; dùng kết quả health check làm điều kiện rollout, promotion và rollback.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt mục đích của startup probe, readiness probe, liveness probe và smoke test.
2. Chọn endpoint và điều kiện kiểm tra phù hợp với từng probe.
3. Tính ngân sách thời gian khởi động và cấu hình period, timeout, failure threshold hợp lý.
4. Tránh restart storm, traffic gửi vào Pod chưa sẵn sàng và rollout bị treo do probe sai.
5. Thiết kế kiểm tra dependency mà không làm một sự cố dùng chung khiến toàn bộ workload bị restart.
6. Thực hiện smoke test sau deploy qua Ingress/Gateway với dữ liệu thử nghiệm an toàn.
7. Kết hợp health check với Rolling Update, Canary, Blue-Green và quyết định rollback.

## 2. Bốn loại kiểm tra trả lời bốn câu hỏi khác nhau

Một ứng dụng vừa được deploy có thể đang ở nhiều trạng thái: process đã chạy nhưng còn warm-up; process hoạt động nhưng chưa thể nhận request; process nhận traffic được nhưng có lỗi nội bộ cần restart; hoặc Pod đã Ready nhưng đường truy cập từ người dùng vẫn bị lỗi ở Gateway, DNS hay dependency.

Không nên dùng một endpoint duy nhất cho mọi mục đích. Mỗi loại kiểm tra có tác động vận hành khác nhau.

| Cơ chế | Câu hỏi cần trả lời | Hành động khi thất bại |
|---|---|---|
| **Startup probe** | Ứng dụng đã hoàn tất khởi tạo và có thể bắt đầu được giám sát bình thường chưa? | Container bị restart nếu startup không thành công trong ngân sách cho phép |
| **Readiness probe** | Pod có thể nhận thêm request ngay lúc này không? | Pod bị đánh dấu NotReady và không được chọn làm endpoint phục vụ thông thường |
| **Liveness probe** | Process còn sống và có khả năng tự tiếp tục hoạt động không? | Container bị restart sau số lần kiểm tra thất bại được cấu hình |
| **Smoke test** | Bản phát hành có hoạt động đúng qua đường truy cập và luồng nghiệp vụ quan trọng không? | Pipeline giữ promotion, dừng rollout hoặc yêu cầu rollback/điều tra |

Có thể nhớ bằng bốn câu ngắn:

- Startup: **đã khởi động xong chưa?**
- Readiness: **có nhận traffic được ngay bây giờ không?**
- Liveness: **có cần restart process không?**
- Smoke test: **người dùng có thực hiện được luồng quan trọng sau deploy không?**

Startup, readiness và liveness là các probe được kubelet thực hiện định kỳ trên container. Smoke test thường do pipeline, test runner hoặc hệ thống synthetic monitoring chạy sau khi workload được triển khai. Smoke test không thay thế probe, và probe cũng không chứng minh toàn bộ nghiệp vụ hoạt động đúng.

## 3. Vòng đời Pod và cách probe ảnh hưởng đến traffic

Một vòng đời triển khai điển hình:

```text
Pod được tạo
    |
    v
Container bắt đầu chạy
    |
    v
Startup probe kiểm tra khởi tạo
    |
    +---- thất bại quá ngưỡng ----> Restart container
    |
    v
Startup thành công
    |
    +---- Readiness probe --------> Pod Ready / NotReady
    |
    +---- Liveness probe ---------> Giữ process / Restart container
    |
    v
Pod Ready và được đưa vào Service endpoints
    |
    v
Smoke test qua Gateway/Ingress
    |
    +---- PASS -------------------> Có thể tiếp tục promotion
    |
    +---- FAIL/INCONCLUSIVE ------> Giữ rollout, điều tra hoặc rollback
```

Khi có startup probe, Kubernetes chưa chạy liveness và readiness probe cho tới khi startup probe thành công. Điều này cho ứng dụng thời gian khởi tạo dài mà không bị liveness probe restart quá sớm.

Readiness và liveness tiếp tục chạy song song sau khi startup thành công. Readiness thất bại không tự restart container. Liveness thất bại đủ số lần liên tiếp sẽ khiến kubelet restart container. Startup probe thất bại đủ số lần cũng khiến container bị restart.

Khi readiness chuyển sang false, Pod không còn được coi là endpoint Ready cho Service thông thường. Điều này giúp ngừng gửi request mới tới Pod đang khởi động hoặc quá tải, nhưng không tự giải quyết request đang chạy, connection hiện có hay traffic đi ngoài Service đó.

## 4. Startup probe: xác nhận quá trình khởi tạo hoàn tất

Startup probe dành cho ứng dụng có thời gian khởi động dài hoặc cần hoàn thành các bước initialization trước khi nhận traffic, ví dụ:

- Nạp cấu hình và secret.
- Khởi tạo runtime, framework hoặc dependency injection container.
- Load model, cache cục bộ hoặc dữ liệu tham chiếu.
- Mở connection pool.
- Khởi tạo module/plugin.
- Kiểm tra schema version và chuẩn bị tài nguyên nội bộ.
- Warm-up JIT hoặc compile template.

Startup probe không nên chờ toàn bộ dữ liệu production được cache nếu ứng dụng có thể phục vụ an toàn trước khi warm-up hoàn tất. Endpoint nên phản ánh điều kiện bắt buộc để process bắt đầu phục vụ.

### 4.1. Ngân sách thời gian khởi động

Khi startup probe được cấu hình, ngân sách thất bại gần đúng:

```text
startup_budget ≈ failureThreshold × periodSeconds
```

Ví dụ `failureThreshold: 30` và `periodSeconds: 5` cho phép khoảng 150 giây kiểm tra thất bại trước khi kubelet restart container. Đây là cách ước tính; thời gian thực tế còn phụ thuộc initial delay, timeout, thời điểm probe được gọi và lịch thực thi.

Không đặt ngân sách vừa khít với thời gian khởi động trung bình. Hãy đo p95/p99 startup trong điều kiện tải, cold start, node chậm và cache rỗng; sau đó cộng headroom hợp lý.

### 4.2. Ví dụ startup endpoint

Một endpoint startup có thể trả HTTP 200 khi các bước bắt buộc đã hoàn tất và ứng dụng có thể chuyển sang giai đoạn health check bình thường:

```javascript
let initialized = false;

async function initializeApplication() {
  await loadRequiredConfiguration();
  await initializeRuntime();
  await connectRequiredLocalResources();
  initialized = true;
}

app.get("/health/startup", (req, res) => {
  if (!initialized) {
    return res.status(503).json({ status: "starting" });
  }

  return res.status(200).json({ status: "started" });
});
```

Đây là pseudocode minh họa. `initialized` phải được cập nhật sau khi các bước bắt buộc hoàn tất và có xử lý lỗi khởi tạo. Không trả 200 ngay khi HTTP server vừa mở port nếu ứng dụng chưa thể xử lý request.

### 4.3. Khi startup thất bại

Nếu startup probe không thành công trong ngân sách:

- Container bị restart theo chính sách của Pod.
- Kiểm tra log khởi động, exit code và Pod events.
- Kiểm tra secret/config, image, quyền, dependency và resource limit.
- Xác định startup chậm thật hay initialization bị treo.
- Tăng budget chỉ khi có bằng chứng thời gian khởi động hợp lệ; không che giấu deadlock bằng threshold quá lớn.

## 5. Readiness probe: quyết định Pod có nhận traffic hay không

Readiness probe trả lời liệu container có thể phục vụ request mới ở thời điểm hiện tại. Đây là tín hiệu trực tiếp để Service và các thành phần routing biết endpoint có sẵn sàng hay không.

Các lý do hợp lệ khiến Pod NotReady:

- Ứng dụng chưa hoàn tất warm-up cần thiết.
- Connection pool tới dependency bắt buộc chưa được thiết lập.
- API chưa nạp xong cấu hình cần cho request.
- Ứng dụng đang quá tải và chủ động ngừng nhận request mới.
- Một dependency quan trọng cho luồng request này không khả dụng và ứng dụng không có fallback.
- Ứng dụng đang drain để shutdown hoặc rời khỏi routing.

### 5.1. Readiness không có nghĩa mọi dependency đều phải khỏe

Cần phân loại dependency:

- **Bắt buộc để phục vụ request:** nếu không có, request không thể hoàn thành đúng.
- **Có fallback/degraded mode:** ứng dụng vẫn phục vụ một phần chức năng.
- **Không liên quan tới request hiện tại:** không nên làm Pod NotReady chỉ vì dependency này lỗi.

Ví dụ, nếu một service có thể trả dữ liệu từ cache khi reporting service tạm thời lỗi, readiness không nhất thiết phải fail chỉ vì reporting service không phản hồi. Ngược lại, nếu checkout không thể xác nhận tồn kho và không có fallback an toàn, readiness có thể phản ánh trạng thái không thể nhận request checkout mới.

Cẩn thận khi readiness kiểm tra một database dùng chung. Nếu database gặp sự cố, tất cả Pod có thể cùng NotReady. Điều đó ngừng gửi traffic tới các Pod nhưng không khôi phục database; đồng thời có thể làm mất khả năng phục vụ những request có thể dùng fallback. Thiết kế readiness theo khả năng phục vụ thực tế và có chiến lược degraded mode.

### 5.2. Readiness endpoint phải nhẹ

Không nên chạy truy vấn phức tạp, gọi nhiều API bên ngoài hoặc tạo giao dịch thật mỗi vài giây trong readiness endpoint. Probe được gọi liên tục trên từng Pod; nếu mỗi lần kiểm tra lại tạo tải lớn, health check có thể làm hệ thống quá tải hơn.

Một endpoint thường chỉ đọc trạng thái nội bộ đã được cập nhật bởi background health monitor hoặc kiểm tra một dependency rất nhẹ. Nếu cần kiểm tra sâu nhiều dependency, thực hiện bằng synthetic test/monitoring có chu kỳ riêng.

### 5.3. Readiness và traffic đang tồn tại

Khi Pod chuyển NotReady:

- Endpoint Ready thường bị loại khỏi tập endpoint phục vụ Service.
- Request mới qua Service không nên được gửi tới endpoint đó.
- Connection keep-alive, request đang chạy hoặc traffic tới Pod qua đường khác có thể vẫn tồn tại.
- Với shutdown, cần phối hợp readiness false, ngừng nhận request, drain connection và thời gian termination grace.

Readiness không phải cơ chế chấm dứt ngay mọi connection. Ứng dụng vẫn cần xử lý graceful shutdown.

## 6. Liveness probe: xác định khi nào cần restart

Liveness probe trả lời liệu process còn có thể tiếp tục hoạt động hay đã rơi vào trạng thái cần restart. Nó phù hợp để phát hiện các trạng thái treo hoặc deadlock mà process không tự phục hồi.

Ví dụ:

- Event loop bị block và không phản hồi endpoint health.
- Worker thread pool bị deadlock.
- Internal state machine bị kẹt vĩnh viễn.
- Process vẫn tồn tại nhưng không còn xử lý request.
- Một tài nguyên nội bộ thiết yếu bị hỏng và ứng dụng không thể tự phục hồi.

### 6.1. Không đưa mọi dependency vào liveness

Đây là lỗi cấu hình phổ biến. Nếu liveness gọi database, cache, payment hoặc API bên ngoài, một sự cố dependency dùng chung có thể khiến mọi Pod fail liveness và restart liên tục.

Ví dụ database tạm mất kết nối:

1. Liveness của tất cả Pod gọi database và thất bại.
2. Kubelet restart các container.
3. Các Pod cùng khởi động lại và tạo connection burst.
4. Database vừa phục hồi lại nhận thêm tải khởi tạo.
5. Ứng dụng có thể tiếp tục restart dù process vẫn có khả năng phục hồi bằng retry.

Liveness nên kiểm tra khả năng sống của process và các thành phần nội bộ thiết yếu. Dependency health thường thuộc readiness, degraded-mode logic hoặc external monitoring. Chỉ đưa dependency vào liveness nếu thiết kế chứng minh restart container thực sự có thể khắc phục trạng thái đó.

### 6.2. Liveness không nên phụ thuộc vào request nghiệp vụ

Không dùng liveness endpoint thực hiện query nặng, gọi payment, gửi notification hoặc kiểm tra mọi API. Một request nghiệp vụ chậm không chứng minh process bị treo.

Endpoint liveness nên trả lời nhanh và độc lập nhất có thể. Nếu ứng dụng có background deadlock, có thể dùng watchdog nội bộ cập nhật heartbeat; liveness chỉ kiểm tra heartbeat có còn tiến triển trong ngưỡng hay không.

### 6.3. Failure threshold và restart

Ví dụ `periodSeconds: 10`, `timeoutSeconds: 2`, `failureThreshold: 3` cho phép ba lần kiểm tra liên tiếp thất bại trước khi restart. Đây không phải SLA chính xác là 30 giây vì thời điểm probe, timeout và scheduling có thể làm thời gian thực tế khác.

Chọn threshold để tránh restart vì một spike ngắn, nhưng đủ nhanh để xử lý process thực sự treo. Liveness quá nhạy có thể tạo restart loop; quá lỏng có thể giữ process hỏng quá lâu.

## 7. Các kiểu probe Kubernetes

Kubernetes hỗ trợ nhiều cách kiểm tra:

| Kiểu | Cách hoạt động | Phù hợp |
|---|---|---|
| HTTP GET | Gọi path trên container port; status code thành công trong dải được Kubernetes chấp nhận | Ứng dụng HTTP/REST |
| TCP Socket | Thử mở kết nối TCP tới port | Service chỉ cần xác nhận port đang listen |
| Exec | Chạy command trong container và đánh giá exit code | Kiểm tra local state không có HTTP endpoint |
| gRPC | Gọi gRPC Health Checking Protocol | Ứng dụng triển khai gRPC health service |

HTTP probe mặc định coi status code từ 200 đến 399 là thành công. Cần tránh endpoint redirect sang login hoặc trang khác không phản ánh health thực. HTTP probe chạy từ kubelet tới Pod IP; không cần expose endpoint health ra public Ingress.

TCP probe chỉ xác nhận có thể mở kết nối tới port, không chứng minh ứng dụng đã xử lý request đúng. Exec probe có thể tiêu thụ tài nguyên và phụ thuộc binary trong image; tránh chạy shell script nặng ở chu kỳ ngắn. gRPC probe cần ứng dụng thực sự triển khai health service tương thích.

### 7.1. Chọn probe type theo tín hiệu

- HTTP phù hợp khi ứng dụng có endpoint health rõ ràng.
- TCP hữu ích cho service không có HTTP health endpoint, nhưng tín hiệu rất nông.
- Exec dùng khi cần kiểm tra trạng thái local mà không mở endpoint.
- gRPC phù hợp với service gRPC có health protocol.

Không chọn TCP chỉ vì dễ cấu hình nếu port vẫn mở trong lúc ứng dụng chưa thể phục vụ. Startup/readiness endpoint chuyên biệt thường diễn đạt ý nghĩa rõ hơn.

## 8. Cấu hình ba probe trong Kubernetes

Ví dụ Deployment dưới đây minh họa một HTTP API có startup chậm, readiness kiểm tra khả năng phục vụ và liveness kiểm tra process:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 3
  minReadySeconds: 10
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
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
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
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Các con số chỉ là ví dụ. Với startup probe có `failureThreshold: 30` và `periodSeconds: 5`, ngân sách startup xấp xỉ 150 giây. Readiness được kiểm tra thường xuyên hơn để đưa Pod vào/ra Service nhanh. Liveness có chu kỳ dài hơn để tránh restart vì một lỗi thoáng qua.

`minReadySeconds` yêu cầu Pod phải duy trì Ready liên tục trong khoảng thời gian cấu hình trước khi Deployment xem replica là Available. `progressDeadlineSeconds` giới hạn thời gian Deployment được phép không tiến triển; nó giúp báo rollout stalled nhưng không tự sửa nguyên nhân. Các trường này không thay thế probe.

### 8.1. Endpoint mẫu

Có thể tách ba endpoint để tránh một phép kiểm tra mang nhiều ý nghĩa:

```text
GET /health/startup
  200: initialization bắt buộc hoàn tất
  503: vẫn đang khởi tạo

GET /health/ready
  200: có thể nhận request mới
  503: tạm thời không nhận request mới

GET /health/live
  200: process còn hoạt động và không bị kẹt
  503: process ở trạng thái cần restart
```

Không nhất thiết dùng chính xác status 503 cho mọi framework, nhưng endpoint phải trả kết quả thành công/thất bại rõ ràng cho kubelet. Tránh đưa thông tin secret, connection string hoặc stack trace vào response.

### 8.2. Bảo vệ endpoint health

- Không yêu cầu đăng nhập tương tác hoặc redirect tới trang login.
- Không trả dữ liệu nhạy cảm.
- Chỉ expose trong network path cần thiết.
- Nếu dùng HTTP headers/token, bảo đảm kubelet có thể gửi đúng header và không làm lộ credential.
- Giới hạn quyền truy cập từ bên ngoài.
- Không cho client công khai tự gọi endpoint liveness để gây hiểu nhầm hoặc kích hoạt hành vi vận hành.

## 9. Tính thời gian và ngưỡng probe

Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| initialDelaySeconds | Thời gian chờ trước lần probe đầu tiên; với startup probe cần cân nhắc riêng |
| periodSeconds | Khoảng thời gian giữa các lần probe |
| timeoutSeconds | Thời gian tối đa chờ một lần kiểm tra |
| failureThreshold | Số lần thất bại liên tiếp trước khi áp dụng hành động |
| successThreshold | Số lần thành công liên tiếp cần thiết để chuyển sang trạng thái thành công; readiness có thể dùng giá trị lớn hơn 1 |
| terminationGracePeriodSeconds | Thời gian Pod/container được phép shutdown graceful trước khi bị kill |

### 9.1. Tránh timeout quá thấp

Nếu endpoint health cần 300 ms ở p99 nhưng timeout chỉ 100 ms, Pod có thể chập chờn NotReady hoặc restart. Probe endpoint nên nhẹ, nhưng timeout vẫn cần bao phủ độ trễ thực tế trên node có tải.

### 9.2. Tránh period quá dày

Nếu có hàng trăm Pod và probe chạy mỗi giây, health endpoint có thể tạo tải đáng kể. Chọn chu kỳ phù hợp với thời gian cần phát hiện lỗi và quy mô fleet. Với readiness cần phản ứng nhanh hơn liveness trong nhiều hệ thống, nhưng không nhất thiết phải kiểm tra mỗi giây.

### 9.3. Tránh failure threshold quá thấp

Một lần timeout có thể do CPU throttling, network jitter hoặc node pressure. Threshold cho phép phân biệt lỗi ngắn với trạng thái kéo dài. Với lỗi nghiêm trọng cần dừng traffic ngay, readiness có thể nhạy hơn; liveness nên thận trọng vì hành động restart có chi phí cao.

### 9.4. Ngân sách startup và liveness

Nếu không có startup probe, initial delay và liveness threshold phải đủ dài cho thời gian khởi động xấu nhất. Startup probe tách rõ giai đoạn initialization và tránh phải đặt liveness delay quá dài cho mọi giai đoạn hoạt động.

## 10. Readiness trong quá trình shutdown và rollout

Khi Pod bị xóa trong Rolling Update hoặc scale down, Kubernetes gửi tín hiệu termination. Ứng dụng nên có quy trình graceful shutdown:

1. Nhận SIGTERM.
2. Chuyển readiness sang false hoặc bắt đầu shutdown state để ngừng nhận traffic mới.
3. Ngừng nhận job/message mới.
4. Chờ request đang chạy và connection drain trong giới hạn.
5. Commit hoặc checkpoint công việc an toàn.
6. Đóng connection, flush telemetry và thoát.
7. Nếu vượt termination grace period, container có thể bị kill.

`preStop` hook có thể được dùng để phối hợp drain, nhưng hook tiêu tốn thời gian trong termination grace period. Không đặt sleep tùy tiện nếu không gắn với cơ chế routing/drain thực tế.

Readiness false không bảo đảm mọi load balancer bên ngoài đã ngừng gửi request ngay lập tức. Với Ingress, service mesh hoặc cloud load balancer, cần hiểu thời gian propagation, endpoint removal, connection draining và keep-alive.

### 10.1. maxUnavailable và maxSurge không thay readiness

- `maxSurge` cho phép tạo thêm Pod trong lúc rollout.
- `maxUnavailable` giới hạn số replica không Available theo chiến lược Deployment.
- Readiness xác định Pod có được xem là sẵn sàng hay không.
- `minReadySeconds` giúp tránh đánh dấu Available ngay sau một lần Ready ngắn.
- `progressDeadlineSeconds` báo rollout không tiến triển trong thời gian cho phép.

Nếu readiness endpoint luôn trả 200 quá sớm, Deployment có thể loại Pod cũ trước khi Pod mới thực sự phục vụ đúng. Nếu readiness quá nghiêm, không Pod nào Ready và rollout có thể bị chặn.

## 11. Smoke test sau triển khai

Smoke test là tập kiểm tra nhỏ, nhanh và có giá trị cao để xác nhận release vừa deploy hoạt động qua đường truy cập thực tế. Smoke test thường chạy sau khi Pod Ready và trước khi promotion sang traffic lớn hơn.

Một smoke test tốt kiểm tra một số luồng quan trọng nhất:

- DNS/Gateway/Ingress tới đúng service.
- TLS/certificate và routing hoạt động.
- Authentication và authorization cơ bản.
- API health/version trả về release mong đợi.
- Một luồng đọc quan trọng.
- Một luồng ghi thử nghiệm an toàn nếu cần xác minh end-to-end.
- Kết nối dependency quan trọng.
- Event/queue được phát và xử lý đúng nếu thay đổi liên quan.

Smoke test không phải full regression test. Nó không cần kiểm tra mọi edge case; mục tiêu là phát hiện nhanh lỗi cấu hình, route, dependency và luồng cốt lõi sau deploy.

### 11.1. Chạy smoke test qua đường người dùng

Không chỉ gọi Pod IP hoặc ClusterIP. Một bài test qua đường thực tế nên đi qua:

```text
Test runner / CI
       |
       v
Public or internal DNS
       |
       v
TLS / WAF / Global LB
       |
       v
Ingress / Gateway / Service Mesh
       |
       v
Kubernetes Service
       |
       v
Pod version vừa triển khai
       |
       v
Critical dependency / datastore
```

Nếu chỉ gọi trực tiếp Pod, test có thể bỏ qua lỗi DNS, certificate, route, auth, WAF hoặc load balancer. Có thể chạy cả smoke test nội bộ lẫn external synthetic test, nhưng phải biết mỗi test bao phủ phần nào.

### 11.2. Dùng dữ liệu thử nghiệm an toàn

Smoke test ghi dữ liệu cần có quy ước rõ:

- Dùng tenant/test account riêng.
- Dùng resource ID có tiền tố hoặc namespace test.
- Dùng idempotency key ổn định để chạy lại không tạo bản ghi trùng.
- Không charge payment thật, gửi email/SMS/push thật hoặc gọi webhook đối tác thật.
- Có cleanup/TTL hoặc quy trình reset dữ liệu.
- Không dùng dữ liệu cá nhân thật nếu không cần.
- Kiểm tra side effect qua sink/sandbox.

Nếu chỉ cần xác nhận API đọc, không tạo giao dịch ghi thật. Nếu cần kiểm tra write path, dùng test resource và dependency sandbox.

### 11.3. Smoke test phải xác định release đích

Có thể expose endpoint version/build metadata chỉ trong network nội bộ hoặc header response đã kiểm soát để test runner xác nhận request tới đúng release. Tránh public thông tin chi tiết về commit, secret hoặc topology.

Trong Canary/Blue-Green, test runner cần biết đang kiểm tra track nào. Nếu route ngẫu nhiên qua Stable và Canary, một smoke test thành công có thể chỉ đi tới Stable. Dùng route/host/header nội bộ đã bảo vệ hoặc kiểm tra metric/trace để chứng minh test thực sự chạm phiên bản mới.

### 11.4. Ví dụ smoke test bằng curl

```bash
set -euo pipefail

BASE_URL="https://checkout.example.internal"
TEST_TOKEN="$SMOKE_TEST_TOKEN"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $TEST_TOKEN" \
  "$BASE_URL/health/ready"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $TEST_TOKEN" \
  "$BASE_URL/api/version"

curl --fail --silent --show-error \
  -H "Authorization: Bearer $TEST_TOKEN" \
  "$BASE_URL/api/test-catalog"
```

Ví dụ chỉ kiểm tra readiness, version và một API đọc. Token phải lấy từ secret manager/CI secret, không ghi vào repository hoặc log. Endpoint và cách xác thực cần điều chỉnh theo hệ thống.

Một smoke test ghi có thể gửi request tới endpoint sandbox với idempotency key cố định, sau đó đọc lại trạng thái và dọn dữ liệu thử nghiệm. Không thực hiện giao dịch tiền thật chỉ để chứng minh write path hoạt động.

## 12. Smoke test khác probe ở đâu?

| Tiêu chí | Probe | Smoke test |
|---|---|---|
| Người chạy | Kubelet/container platform | CI/CD, test runner, synthetic monitor |
| Tần suất | Liên tục theo chu kỳ | Theo deploy, promotion hoặc lịch synthetic |
| Phạm vi | Trạng thái container/Pod | Đường truy cập và luồng nghiệp vụ |
| Tác động | Readiness ảnh hưởng routing; liveness/startup có thể restart | Thường ảnh hưởng quyết định pipeline/promotion |
| Dependency | Thường kiểm tra ngắn, có chọn lọc | Có thể đi qua nhiều dependency |
| Dữ liệu | Nên không tạo side effect | Có thể dùng test data được cô lập |
| Mục tiêu | Giữ workload ở trạng thái phục vụ phù hợp | Xác minh bản phát hành hoạt động đúng |

Không đặt toàn bộ smoke test vào readiness endpoint. Nếu readiness gọi payment sandbox, gửi message hoặc chạy nhiều query, mỗi Pod có thể tạo side effect lặp và probe có thể làm quá tải dependency.

## 13. Dùng health check làm promotion gate

Trong progressive delivery, health check cung cấp bằng chứng về trạng thái Pod; smoke test cung cấp bằng chứng về đường truy cập và nghiệp vụ. Promotion cần kết hợp cả hai.

### 13.1. Gate tối thiểu sau deploy

Một pipeline có thể yêu cầu:

1. Deployment/ReplicaSet đã tạo đúng image digest.
2. Tất cả replica mục tiêu đạt Ready/Available.
3. Pod không restart bất thường.
4. Readiness ổn định qua `minReadySeconds`.
5. Smoke test qua Gateway đạt.
6. Error rate và latency không vượt ngưỡng.
7. Dependency và business metric quan trọng không regression.
8. Đã có phương án rollback về version trước.

### 13.2. Ba kết quả đánh giá

- **PASS:** probe ổn định, smoke test thành công, metric đủ mẫu và không vi phạm hard gate; có thể promotion theo policy.
- **FAIL:** probe liên tục thất bại, smoke test xác nhận lỗi hoặc có regression nghiêm trọng; dừng promotion và rollback/điều tra.
- **INCONCLUSIVE:** chưa đủ mẫu, test runner không truy cập được, metric chưa cập nhật hoặc route chưa chứng minh được đang chạm phiên bản mới; giữ rollout và thu thập thêm bằng chứng.

Không coi smoke test timeout do CI runner mất kết nối là bằng chứng chắc chắn ứng dụng lỗi. Cần phân biệt lỗi test infrastructure với lỗi service. Tuy nhiên, kết quả INCONCLUSIVE cũng không phải lý do để tự động promotion.

### 13.3. Rollout status và smoke test là hai kiểm tra khác nhau

Các lệnh:

```bash
kubectl rollout status deployment/checkout-api -n production --timeout=10m
kubectl get pods -n production -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n production
```

có thể cho biết Deployment đã tiến triển và Pod đạt trạng thái mong đợi. Chúng không chứng minh endpoint public, auth, business workflow hoặc dependency end-to-end hoạt động. Smoke test phải được chạy riêng sau khi workload Ready.

## 14. Health check theo chiến lược triển khai

### 14.1. Recreate

Với Recreate, phiên bản cũ bị dừng trước khi phiên bản mới được tạo. Readiness giúp xác định khi nào phiên bản mới có thể nhận traffic. Startup probe bảo vệ ứng dụng khởi động chậm. Smoke test cần hoàn tất trước khi thông báo dịch vụ đã phục hồi.

Vì có khoảng gián đoạn, cần chuẩn bị maintenance/degraded response và kiểm tra dependency/dữ liệu trước khi dừng phiên bản cũ.

### 14.2. Rolling Update

Trong Rolling Update, readiness là điều kiện quan trọng để Deployment đánh dấu replica mới Available và tiếp tục thay replica cũ. Readiness quá lỏng có thể làm traffic vào Pod lỗi; quá nghiêm có thể khiến rollout không tiến triển.

Liveness không nên restart Pod chỉ vì dependency chung đang chậm. `maxUnavailable`, `maxSurge`, `minReadySeconds` và probe phải được thiết kế cùng nhau.

### 14.3. Blue-Green

Blue và Green có thể cùng tồn tại. Trước cutover:

- Xác nhận Green startup thành công và Ready.
- Chạy smoke test trực tiếp tới Green qua route test được bảo vệ.
- Kiểm tra contract/schema tương thích với dữ liệu dùng chung.
- Chuyển traffic sau khi có approval/gate.
- Tiếp tục quan sát sau cutover và giữ khả năng route về Blue.

Pod Green Ready không tự chứng minh Global LB/DNS đã chuyển đúng hoặc toàn bộ request đi tới Green.

### 14.4. Canary

Canary cần readiness của cả Stable và Canary, smoke test nhắm đúng Canary và metric phân biệt hai track. Không dùng tổng error rate toàn hệ thống nếu Stable chiếm phần lớn traffic vì nó có thể che regression ở Canary.

Sau mỗi bước tăng traffic, chạy hoặc xác nhận smoke/synthetic test phù hợp, chờ đủ mẫu và đánh giá error rate, latency, business metric. Khi FAIL, giảm weight/abort theo cơ chế controller và kiểm tra side effect đã phát sinh.

## 15. Các lỗi cấu hình phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng cùng endpoint cho startup/readiness/liveness nhưng semantics khác nhau | Khởi động chậm bị restart hoặc dependency lỗi làm restart storm | Tách endpoint theo mục đích |
| Liveness gọi database/payment/API bên ngoài | Sự cố dependency làm mọi Pod restart | Liveness chỉ kiểm tra process; dependency chọn lọc ở readiness/monitoring |
| Readiness luôn trả 200 | Pod lỗi vẫn nhận traffic và rollout tiếp tục | Kiểm tra khả năng phục vụ thực tế |
| Readiness quá sâu và gọi nhiều dependency | Probe tự tạo tải và làm Pod NotReady hàng loạt | Dùng trạng thái cache/health monitor nhẹ |
| Startup threshold quá thấp | Ứng dụng khởi động chậm bị restart lặp | Đo p95/p99 startup và tăng budget hợp lý |
| Timeout quá ngắn | Probe flapping dưới tải | Đo latency endpoint và chọn timeout phù hợp |
| Smoke test chỉ gọi Pod IP | Bỏ sót lỗi DNS/TLS/Gateway/auth | Test qua đường người dùng |
| Smoke test route ngẫu nhiên | Có thể chỉ chạm Stable, không kiểm tra Canary | Route test có kiểm soát tới track cần xác minh |
| Smoke test tạo giao dịch thật | Charge/gửi thông báo hoặc tạo dữ liệu trùng | Dùng tenant và dependency sandbox |
| Xem rollout status là đủ | Pod Ready nhưng nghiệp vụ vẫn lỗi | Chạy smoke test và theo dõi business metric |
| Không phối hợp shutdown/readiness | Request bị ngắt khi Pod terminate | Drain, SIGTERM và grace period |

## 16. Runbook: Pod mới Ready nhưng smoke test thất bại

**Bối cảnh:** Deployment checkout-api v2 đã có đủ replica Ready. Tuy nhiên, smoke test qua Gateway trả HTTP 503 ở endpoint tạo đơn thử nghiệm.

### Bước 1 — Giữ rollout

- Dừng promotion hoặc traffic increase.
- Không xóa Pod/Deployment trước khi thu thập bằng chứng.
- Ghi release ID, image digest, config version và thời điểm.

### Bước 2 — Xác định phạm vi

- Test runner có gọi đúng host, path và credential không?
- Request có tới Gateway/Ingress đúng không?
- Trace cho biết request chạm v1 hay v2?
- 503 đến từ Gateway, Service hay application?
- Chỉ endpoint ghi lỗi hay toàn bộ API lỗi?

### Bước 3 — Đối chiếu probe và endpoint

- `kubectl describe pod` xem probe result và events.
- Kiểm tra `/health/ready` có quá nông hoặc trả 200 sai không.
- Kiểm tra readiness có xác nhận dependency cần cho create-order không.
- Kiểm tra EndpointSlice có endpoint đúng và Ready.
- Kiểm tra application log/trace và downstream error.

### Bước 4 — Chọn hành động

- Nếu lỗi config/secret/route: sửa cấu hình theo quy trình và chạy lại smoke test.
- Nếu startup hoặc readiness sai: sửa endpoint/probe, không tăng threshold mù quáng.
- Nếu v2 có regression: abort Canary hoặc route về Stable/Blue.
- Nếu smoke test runner lỗi: khắc phục test infrastructure rồi chạy lại; giữ trạng thái INCONCLUSIVE cho tới khi có bằng chứng.

### Bước 5 — Xác minh phục hồi

- Smoke test qua Gateway đạt và xác nhận đúng release.
- Error rate/latency trở lại ngưỡng.
- Không có side effect từ test thất bại.
- Rollout/promotion chỉ tiếp tục sau quyết định có audit.

## 17. Bài thực hành: cấu hình probe và smoke test cho checkout-api

**Bối cảnh:** checkout-api chạy trên Kubernetes với ba replica. Startup mất 40–100 giây tùy node. Khi database chậm, ứng dụng vẫn có thể phục vụ endpoint catalog từ cache nhưng không thể tạo đơn mới. Release v2 thay đổi logic tạo đơn và được triển khai bằng Rolling Update, sau đó mở Canary.

### Nhiệm vụ

1. Thiết kế ba endpoint `/health/startup`, `/health/ready` và `/health/live`.
2. Quyết định readiness phản ánh khả năng phục vụ catalog và create-order như thế nào khi database chậm.
3. Giải thích vì sao liveness không gọi database trực tiếp.
4. Chọn startup budget bao phủ thời gian khởi động p99 và có headroom.
5. Cấu hình startup/readiness/liveness trong Deployment.
6. Thiết kế `minReadySeconds`, `maxSurge`, `maxUnavailable` và `progressDeadlineSeconds`.
7. Chạy thử với startup chậm, dependency timeout, process deadlock và Pod shutdown.
8. Tạo smoke test qua Gateway, xác nhận request tới đúng image v2.
9. Dùng test tenant, idempotency key và payment sandbox cho write path.
10. Mô phỏng Pod Ready nhưng Gateway route sai; xác định test nào phát hiện.
11. Mô phỏng Canary có error rate cao; giữ promotion và abort/rollback.
12. Thu thập event, probe metrics, trace và smoke result làm bằng chứng.

### Ma trận kiểm thử

| Tình huống | Startup | Readiness | Liveness | Smoke test |
|---|---|---|---|---|
| Ứng dụng đang warm-up | Chưa đạt | Chưa chạy khi startup probe chưa thành công | Chưa chạy khi startup probe chưa thành công | Chưa chạy |
| Khởi tạo xong, phục vụ được | PASS | PASS | PASS | PASS |
| Database tạm lỗi, catalog có cache fallback | PASS | Có thể PASS theo degraded capability | PASS | Catalog PASS; create-order theo policy |
| Database bắt buộc cho mọi request bị lỗi | PASS | NotReady nếu không thể phục vụ an toàn | Thường vẫn PASS nếu process sống | FAIL ở luồng phụ thuộc DB |
| Process deadlock | Có thể đã PASS | Có thể fail | FAIL sau threshold, container restart | FAIL/timeout |
| Gateway route sai | PASS | PASS | PASS | FAIL |
| Pod shutdown | Không liên quan sau startup | Chuyển NotReady/drain | Không dùng để điều khiển shutdown | Có thể fail nếu test chạy đúng lúc cutover |

### Câu hỏi tự kiểm tra

1. **Startup probe thất bại đủ ngưỡng thì điều gì xảy ra?**  
   *Kubelet restart container; liveness và readiness chưa bắt đầu cho tới khi startup thành công.*

2. **Readiness thất bại có restart container không?**  
   *Không. Pod bị đánh dấu NotReady để ngừng nhận traffic mới qua Service thông thường.*

3. **Vì sao không kiểm tra database trong liveness?**  
   *Database dùng chung lỗi có thể khiến mọi Pod restart đồng loạt, tạo restart storm mà không sửa được database.*

4. **Pod Ready có chứng minh người dùng truy cập được qua DNS/Gateway không?**  
   *Không. Smoke test qua đường truy cập thực tế mới kiểm tra routing, TLS, auth và luồng nghiệp vụ.*

5. **Smoke test có nên tạo payment thật không?**  
   *Không. Dùng sandbox/stub và test identity có idempotency để tránh side effect thật.*

6. **Smoke test thất bại nhưng probe đều PASS thì có promotion không?**  
   *Không. Giữ rollout, xác định lỗi route/dependency/logic hoặc test infrastructure; chỉ tiếp tục khi có kết quả PASS đáng tin cậy.*

## 18. Checklist trước và sau triển khai

**Thiết kế probe**

- [ ] Startup, readiness và liveness có semantics riêng.
- [ ] Startup budget dựa trên số đo khởi động thực tế.
- [ ] Readiness kiểm tra khả năng nhận traffic hiện tại.
- [ ] Liveness tập trung vào trạng thái process có thể phục hồi bằng restart.
- [ ] Dependency được phân loại theo criticality và fallback.
- [ ] Probe endpoint nhẹ, nhanh, không tạo side effect.
- [ ] Timeout, period và failure threshold được kiểm tra dưới tải.

**Kubernetes rollout**

- [ ] Deployment dùng image digest/version rõ ràng.
- [ ] `minReadySeconds` và `progressDeadlineSeconds` phù hợp.
- [ ] `maxSurge`/`maxUnavailable` bảo đảm capacity.
- [ ] Pod mới Ready trước khi Pod cũ bị thay thế theo policy.
- [ ] SIGTERM, readiness false và graceful drain phối hợp đúng.
- [ ] EndpointSlice và routing thực tế được xác minh.

**Smoke test và promotion**

- [ ] Test chạy qua DNS/TLS/Gateway/Ingress cần thiết.
- [ ] Test xác nhận đúng release/track.
- [ ] Test có luồng đọc và nghiệp vụ quan trọng.
- [ ] Write test dùng tenant/resource thử nghiệm và idempotency key.
- [ ] Payment, notification và webhook dùng sandbox/sink.
- [ ] Test không ghi token hoặc dữ liệu nhạy cảm vào log.
- [ ] Có phân loại PASS/FAIL/INCONCLUSIVE.
- [ ] Smoke test PASS và metric đủ tin cậy trước promotion.

**Rollback và hậu kiểm**

- [ ] Có thể abort Canary hoặc route về Stable/Blue.
- [ ] Đã xác định side effect của smoke test và cách cleanup.
- [ ] Sau rollback xác minh probe, Gateway và business flow.
- [ ] Lưu release ID, probe events, smoke result và quyết định promotion.
- [ ] Theo dõi sau deploy đủ lâu cho các lỗi xuất hiện trễ.

**Kết luận:** startup, readiness và liveness phục vụ ba quyết định khác nhau trong vòng đời container; smoke test xác nhận bản phát hành qua đường truy cập và luồng nghiệp vụ thực tế. Startup bảo vệ ứng dụng khởi tạo chậm, readiness kiểm soát Pod có nhận traffic hay không, còn liveness chỉ nên yêu cầu restart khi process thực sự cần được khởi động lại. Kết hợp các probe nhẹ với smoke test an toàn, metric theo release và promotion gate rõ ràng giúp rollout phát hiện lỗi sớm mà không tự tạo restart storm hoặc side effect ngoài ý muốn.
