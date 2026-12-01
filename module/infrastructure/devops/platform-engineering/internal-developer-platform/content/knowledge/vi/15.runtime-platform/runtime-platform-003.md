# Đóng gói mặc định về tài nguyên, mạng, sức khỏe và kết thúc êm

## 1. Vì sao runtime defaults cần được chuẩn hóa?

Khi một lập trình viên tạo dịch vụ qua Internal Developer Platform (IDP), họ cần nhiều quyết định runtime trước khi ứng dụng có thể chạy ổn định: cấp bao nhiêu CPU và bộ nhớ, mở cổng nào, dịch vụ nào được phép kết nối, kiểm tra sức khỏe ra sao và ứng dụng phải dừng như thế nào khi triển khai phiên bản mới.

Nếu mỗi nhóm tự thiết kế các thiết lập này, những dịch vụ có cùng loại workload có thể vận hành rất khác nhau. Một dịch vụ có thể thiếu bộ nhớ và liên tục bị OOM; dịch vụ khác mở network quá rộng; một ứng dụng bị restart chỉ vì database tạm thời chậm; hoặc một lần rollout làm mất request đang xử lý vì tiến trình bị dừng đột ngột.

IDP nên đóng gói các thiết lập nền tảng thành **runtime defaults** theo loại workload và môi trường. Defaults giúp dịch vụ mới có cấu hình khởi đầu an toàn, dễ quan sát và có thể vận hành. Người dùng chỉ cần chọn nhu cầu ở mức phù hợp; nền tảng ánh xạ thành cấu hình cụ thể, kiểm tra policy và cho phép ngoại lệ có kiểm soát.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, runtime defaults là một phần của golden path và project template. Chúng cần kết hợp bốn nhóm: **tài nguyên**, **mạng**, **sức khỏe** và **kết thúc êm (graceful shutdown)**. Bốn nhóm này tác động lẫn nhau: resource profile ảnh hưởng khả năng xử lý tải; network policy giới hạn dependency; health check điều khiển traffic và restart; graceful shutdown bảo vệ request và công việc đang thực hiện khi rollout hoặc scale down.

## 2. Đóng gói defaults theo workload và profile

Không nên áp dụng một cấu hình duy nhất cho mọi ứng dụng. HTTP API, worker xử lý queue, scheduled job và ứng dụng stateful có hành vi runtime khác nhau.

| Loại workload | Nhu cầu thường gặp | Runtime defaults cần chú ý |
|---|---|---|
| HTTP API | Nhận request liên tục, cần latency và availability ổn định | CPU/RAM, ingress, readiness/liveness, connection draining, graceful shutdown |
| Background worker | Lấy message và xử lý công việc kéo dài | CPU/RAM, egress tới broker, concurrency, thời hạn xử lý, ack/requeue khi shutdown |
| Scheduled job | Chạy theo lịch và kết thúc sau khi hoàn thành | Giới hạn tài nguyên, quyền truy cập dependency, deadline, retry và exit status |
| Stateful service | Lưu trạng thái hoặc duy trì kết nối lâu dài | Storage, network identity, readiness, backup, shutdown và quy trình failover |
| Development service | Thay đổi thường xuyên, tải thấp và cần debug | Profile nhỏ, log phù hợp, quota, môi trường sandbox và thời hạn tài nguyên |

IDP có thể cung cấp các profile như `small`, `standard` và `high-throughput`, nhưng tên profile phải đi kèm mô tả CPU, RAM, giới hạn, workload phù hợp và tác động chi phí. Các giá trị số nên được xác định từ dữ liệu workload thực tế và năng lực hạ tầng, không sao chép tùy tiện giữa các tổ chức.

Một runtime profile có thể gom các trường sau:

- Resource requests và limits.
- Port, ingress/egress và service discovery.
- Health probe type, path, port và timing.
- Graceful shutdown timeout và cách drain traffic.
- Security context, service identity và network policy.
- Logging, metrics, tracing và nhãn service/environment.

Template nên sinh cấu hình dùng được ngay, đồng thời cho biết trường nào người dùng được chọn, trường nào nền tảng quản lý và trường nào cần phê duyệt. Mọi override phải được kiểm tra ở server hoặc policy engine; không chỉ dựa vào giao diện portal.

## 3. Đặt requests và limits cho tài nguyên

### 3.1. CPU request và CPU limit

Trong môi trường điều phối container như Kubernetes, CPU request thể hiện lượng CPU mà workload cần để scheduler bố trí tài nguyên. CPU limit đặt giới hạn lượng CPU workload có thể sử dụng. Nếu workload chạm CPU limit, container có thể bị throttling và xử lý chậm dù ứng dụng vẫn đang chạy.

Vì vậy:

- Request quá thấp có thể khiến workload bị xếp lịch trên node không đủ năng lực hoặc bị tranh chấp CPU khi tải tăng.
- Limit quá thấp có thể gây throttling, tăng latency và kéo dài thời gian xử lý.
- Request quá cao làm giảm khả năng đặt lịch và lãng phí capacity.
- Không có giới hạn có thể khiến một workload tiêu thụ tài nguyên ảnh hưởng workload khác, tùy chính sách cluster.

Không nên đặt CPU request và limit theo một tỷ lệ cố định cho mọi dịch vụ. Hãy bắt đầu từ profile, đo CPU usage và latency trong điều kiện tải đại diện, rồi điều chỉnh theo mục tiêu hiệu năng và năng lực cụm.

### 3.2. Memory request và limit

Memory request hỗ trợ scheduler chọn node có đủ bộ nhớ; memory limit giới hạn lượng bộ nhớ container có thể sử dụng. Khi vượt memory limit, container có thể bị hệ thống kết thúc do out-of-memory (OOM).

Đặt memory limit quá thấp có thể làm ứng dụng restart khi tải tăng, cache mở rộng hoặc runtime cần thêm heap. Đặt quá cao làm giảm khả năng đóng gói workload trên node và tăng rủi ro thiếu bộ nhớ ở cấp cluster.

Đối với runtime có heap như JVM, cần tính cả heap, metaspace, thread stack, direct buffer và native memory. Giới hạn container không đồng nghĩa với heap tối đa. Template nên dùng cấu hình runtime phù hợp với giới hạn container và theo dõi cả memory working set lẫn dấu hiệu OOM.

### 3.3. Ephemeral storage và tài nguyên phụ

Ngoài CPU và RAM, workload có thể sử dụng ephemeral storage cho writable layer, log tạm và file trung gian. Nếu không giới hạn, một ứng dụng ghi log hoặc file tạm liên tục có thể làm đầy node. Cần đặt request/limit phù hợp nếu nền tảng hỗ trợ, quản lý log rotation và tránh lưu dữ liệu bền vững trong filesystem tạm.

Với workload cần GPU, huge pages hoặc tài nguyên chuyên dụng, profile cần khai báo rõ yêu cầu và quota. Không nên để người dùng tự nhập tài nguyên đặc biệt nếu nền tảng chưa có khả năng cấp phát, quan sát và hỗ trợ.

### 3.4. Ví dụ cấu hình tài nguyên

Đoạn manifest dưới đây chỉ minh họa cách đóng gói cấu hình cho một HTTP API; con số phải được hiệu chỉnh theo runtime, tải và cluster thực tế.

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

Khi cung cấp qua IDP, người dùng có thể chọn profile `standard`; nền tảng ánh xạ profile thành các giá trị tương ứng và áp dụng quota. Nếu service cần profile khác, yêu cầu cần có lý do và được kiểm tra theo policy.

## 4. Thiết kế network defaults và ranh giới truy cập

Network defaults xác định cách workload nhận traffic, tìm dependency và giao tiếp với hệ thống khác. Mục tiêu là cung cấp connectivity cần thiết nhưng giới hạn bề mặt truy cập.

### 4.1. Ingress và service exposure

Với HTTP API, template có thể tạo service nội bộ và chỉ công bố ra ngoài qua ingress hoặc gateway được quản lý. Không phải mọi workload đều cần endpoint công khai. Worker và scheduled job thường không cần ingress.

Các quyết định cần xác định:

- Port và protocol mà ứng dụng lắng nghe.
- Service nội bộ hay endpoint bên ngoài.
- Hostname, route và TLS termination.
- Authentication hoặc authorization ở gateway hay ứng dụng.
- Rate limit, request size và timeout phù hợp.
- Health endpoint có được expose công khai hay chỉ dùng nội bộ.

Không nên expose health endpoint chứa thông tin chi tiết về dependency, phiên bản hoặc cấu hình nhạy cảm ra Internet. Có thể tách endpoint health tối giản cho probe khỏi endpoint diagnostics được bảo vệ.

### 4.2. Egress và network policy

Egress policy giới hạn nơi workload có thể kết nối ra. Một API có thể chỉ cần truy cập database, message broker, secret service, telemetry collector và một số endpoint bên ngoài được phê duyệt. Worker có thể cần kết nối tới broker nhưng không cần quyền truy cập toàn bộ mạng nội bộ.

IDP nên dùng metadata dependency hoặc khai báo service để tạo network rule phù hợp. Mặc định nên hạn chế kết nối không cần thiết; khi thêm dependency, workflow kiểm tra owner, môi trường, port và protocol. Network policy cần được kiểm thử vì rule quá chặt có thể làm ứng dụng không khởi động, còn rule quá rộng làm mất tác dụng phân tách.

### 4.3. Service discovery và DNS

Ứng dụng nên dùng tên dịch vụ hoặc endpoint được cấp qua service discovery thay vì hardcode IP. Địa chỉ IP của pod hoặc instance có thể thay đổi khi reschedule hoặc rollout. DNS name, service registry hoặc endpoint abstraction giúp ứng dụng kết nối ổn định hơn.

DNS caching cần được xem xét cùng TTL và cách client tái kết nối. Một client giữ IP quá lâu có thể tiếp tục gọi endpoint cũ sau khi dịch vụ thay đổi. Với connection pool, cần có timeout và khả năng tạo kết nối mới khi endpoint thay đổi.

### 4.4. TLS và danh tính workload

Kết nối giữa workload và dependency cần được mã hóa theo yêu cầu bảo mật. IDP có thể tích hợp service identity, certificate issuance hoặc service mesh để cấp danh tính và TLS. Service mesh là một lựa chọn triển khai; không nên thêm chỉ vì muốn có một lớp kỹ thuật nữa nếu nền tảng chưa cần hoặc chưa đủ năng lực vận hành.

Credential và certificate cần có vòng đời: cấp phát, gia hạn, thu hồi và theo dõi lỗi hết hạn. Ứng dụng không nên dùng một credential quản trị chung cho mọi môi trường.

## 5. Thiết kế health checks đúng mục đích

Health check cho runtime thường có ba loại: startup, readiness và liveness. Chúng trả lời ba câu hỏi khác nhau và không nên dùng thay thế cho nhau.

| Probe | Câu hỏi | Khi thất bại | Ví dụ |
|---|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi động chưa? | Hệ thống tiếp tục chờ trong thời gian cho phép; quá thời hạn thì xử lý như khởi động thất bại | JVM đang nạp cấu hình và khởi tạo component |
| Readiness | Ứng dụng có thể nhận traffic mới không? | Tạm ngừng gửi traffic tới instance đó | API chưa kết nối được dependency bắt buộc hoặc đang drain |
| Liveness | Tiến trình còn ở trạng thái có thể tiếp tục chạy không? | Restart container/process theo chính sách runtime | Event loop bị treo hoặc tiến trình không còn phản hồi |

### 5.1. Startup probe

Startup probe hữu ích với ứng dụng khởi động lâu. Nó tránh việc liveness hoặc readiness bị đánh giá thất bại trước khi ứng dụng có đủ thời gian khởi động. Cần đặt thời gian và số lần thử dựa trên startup duration quan sát được, cộng biên an toàn hợp lý.

### 5.2. Readiness probe

Readiness điều khiển việc một instance có nhận traffic hay không. Nó nên kiểm tra ứng dụng đã khởi tạo đủ để xử lý request và có các dependency bắt buộc theo định nghĩa service. Khi đang shutdown, ứng dụng có thể chuyển readiness sang false để ngừng nhận request mới.

Không nên đưa mọi dependency tùy chọn vào readiness. Một hệ thống báo cáo phụ trợ tạm thời lỗi không nhất thiết phải làm API ngừng nhận mọi traffic nếu chức năng chính vẫn hoạt động.

### 5.3. Liveness probe

Liveness nên phát hiện trạng thái tiến trình không thể tự phục hồi, chẳng hạn deadlock hoặc event loop bị treo. Không nên để liveness phụ thuộc trực tiếp vào database, cache hoặc API bên ngoài. Nếu database tạm thời mất kết nối, tất cả pod có thể bị restart cùng lúc dù tiến trình vẫn hoạt động; điều này có thể làm sự cố nặng hơn.

Health endpoint nên nhẹ, nhanh và không thực hiện truy vấn tốn kém. Nếu cần kiểm tra dependency sâu, có thể cung cấp endpoint diagnostics riêng hoặc synthetic check bên ngoài.

### 5.4. Timing và ngưỡng

Các tham số như `initialDelaySeconds`, `periodSeconds`, `timeoutSeconds`, `failureThreshold` và `successThreshold` cần được chọn theo hành vi thực tế. Probe quá nhạy gây restart hoặc loại instance khỏi traffic không cần thiết; probe quá chậm làm phát hiện lỗi muộn. Hãy đo startup time, thời gian phục hồi và mức độ ảnh hưởng của một lần probe thất bại.

## 6. Kết thúc êm để bảo vệ request và công việc đang chạy

Graceful shutdown là quá trình ứng dụng dừng có trật tự khi nhận tín hiệu kết thúc, thay vì bị chấm dứt đột ngột. Nó quan trọng trong rolling deployment, scale down, node drain và khi runtime cần thu hồi tài nguyên.

Một quy trình cho HTTP API thường gồm:

1. Runtime hoặc orchestrator yêu cầu dừng instance.
2. Ứng dụng ngừng nhận request mới và chuyển readiness sang false.
3. Endpoint/service discovery cập nhật để traffic mới được chuyển sang instance khỏe mạnh khác.
4. Ứng dụng tiếp tục xử lý các request đang chạy trong khoảng thời gian giới hạn.
5. Ứng dụng đóng connection pool, flush telemetry và giải phóng tài nguyên.
6. Tiến trình kết thúc trước deadline; nếu vượt thời hạn, runtime có thể buộc kết thúc.

Thời gian graceful shutdown phải đủ cho request hoặc tác vụ hợp lệ hoàn tất nhưng không dài vô hạn. Nó cần phối hợp với request timeout, load balancer draining, rollout timeout và termination grace period của nền tảng.

### 6.1. Xử lý SIGTERM và SIGKILL

Trong môi trường container, ứng dụng thường nhận `SIGTERM` khi được yêu cầu dừng. Ứng dụng cần xử lý tín hiệu này để bắt đầu shutdown. Nếu không kết thúc trước thời hạn, runtime có thể gửi `SIGKILL`; tín hiệu này không cho tiến trình cơ hội dọn dẹp.

Đảm bảo process chính nhận được tín hiệu. Nếu container chạy shell wrapper, wrapper cần forward signal tới child process hoặc dùng cơ chế exec phù hợp. Nếu không, ứng dụng có thể không nhận `SIGTERM` đúng cách.

### 6.2. Pre-stop hook và thời hạn dừng

Một số orchestrator hỗ trợ hook trước khi gửi tín hiệu kết thúc. Hook có thể thông báo cho ứng dụng hoặc kích hoạt bước chuẩn bị drain, nhưng không nên dùng một khoảng sleep dài tùy tiện thay cho cơ chế readiness và connection draining.

Trong Kubernetes, `terminationGracePeriodSeconds` bao gồm thời gian thực thi `preStop` hook và thời gian tiến trình kết thúc sau tín hiệu. Vì vậy, cần tính tổng ngân sách shutdown và tránh để hook tiêu thụ hết thời gian dành cho ứng dụng.

### 6.3. Drain connection và request đang chạy

Load balancer, ingress và service routing có thể cần thời gian để ngừng gửi traffic tới instance đang kết thúc. Ứng dụng nên ngừng nhận kết nối mới, xử lý request đang chạy trong giới hạn và đóng keep-alive connection theo quy tắc. Với WebSocket hoặc stream dài, cần chính sách thông báo đóng kết nối và client reconnect.

Không có một thời gian drain phù hợp cho mọi dịch vụ. Nó phụ thuộc request duration, timeout phía client, gateway và SLO. Cần tránh đặt timeout shutdown ngắn hơn thời gian tối đa của request hợp lệ.

### 6.4. Graceful shutdown cho worker

Worker cần dừng nhận message mới, hoàn thành message đang xử lý nếu còn trong deadline, sau đó ack. Nếu không thể hoàn tất, cần nack hoặc để visibility timeout/requeue theo hợp đồng của broker. Handler phải idempotent vì message có thể được giao lại.

Với job dài, có thể checkpoint tiến độ để worker khác tiếp tục. Không ack message trước khi tác vụ được lưu bền vững; nếu tiến trình chết sau ack nhưng trước khi lưu kết quả, công việc có thể bị mất.

## 7. Ví dụ runtime defaults cho HTTP API

Manifest minh họa dưới đây kết hợp tài nguyên, network exposure, probes và graceful shutdown. Nó sử dụng các trường quen thuộc của Kubernetes; tổ chức cần điều chỉnh theo phiên bản cluster, ingress, policy và runtime thực tế.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-status-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-status-api
  template:
    metadata:
      labels:
        app: order-status-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example/commerce/order-status-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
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
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
```

Ví dụ này giả định ứng dụng có endpoint `/internal/drain` để bắt đầu drain. Endpoint phải được bảo vệ và không được expose qua ingress công khai. Ứng dụng vẫn cần xử lý `SIGTERM`; hook không thay thế signal handling. Các giá trị CPU, RAM, probe timing và grace period chỉ là ví dụ khởi đầu, cần đo và điều chỉnh.

Service và NetworkPolicy có thể được sinh riêng để chỉ expose cổng HTTP nội bộ hoặc qua gateway được phê duyệt. Không nên tạo ingress public mặc định cho mọi workload.

## 8. Ví dụ runtime defaults cho worker xử lý queue

Worker không cần HTTP ingress công khai nhưng cần kết nối tới broker và có quy tắc dừng khác API.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-event-worker
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-event-worker
  template:
    metadata:
      labels:
        app: order-event-worker
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: worker
          image: registry.example/commerce/order-event-worker:1.8.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "2Gi"
          env:
            - name: SHUTDOWN_TIMEOUT_SECONDS
              value: "75"
            - name: MAX_CONCURRENCY
              value: "8"
```

Worker cần có logic ứng dụng để ngừng poll message, chờ hoặc checkpoint công việc đang chạy, rồi ack/nack theo kết quả. `terminationGracePeriodSeconds` không tự đảm bảo message được xử lý an toàn; đó chỉ là thời gian runtime cho tiến trình dừng. Broker visibility timeout, consumer session timeout và thời gian xử lý tối đa cần được phối hợp.

## 9. Kết hợp probes, rollout và availability

Health checks là một phần của rollout. Khi instance mới chưa readiness, nó không nên nhận traffic. Khi instance cũ bắt đầu shutdown, nó cần được loại khỏi endpoint và drain request. Nếu triển khai nhiều replica, rollout strategy và PodDisruptionBudget (PDB) có thể giúp duy trì số instance sẵn sàng trong quá trình cập nhật hoặc gián đoạn tự nguyện.

PDB không thay thế readiness hoặc graceful shutdown. Nó giới hạn một số voluntary disruptions theo policy; nó không bảo vệ khỏi mọi sự cố node hoặc lỗi ứng dụng. `maxUnavailable`, `maxSurge`, replica count và PDB cần được xem xét cùng nhau để tránh rollout bị kẹt hoặc giảm availability quá mức.

Các quy tắc nên thống nhất:

- Readiness phản ánh khả năng nhận traffic, không chỉ việc process tồn tại.
- Liveness chỉ restart khi tiến trình không thể tự phục hồi.
- Startup probe bảo vệ ứng dụng khởi động lâu.
- Grace period phải lớn hơn ngân sách drain và xử lý công việc còn lại.
- Request timeout không được vượt quá giới hạn mà ứng dụng có thể giữ trong shutdown nếu muốn hoàn tất request.
- Rollout cần có chiến lược và khả năng rollback khi health không đạt.

## 10. Cung cấp defaults qua IDP và template

IDP có thể đóng gói runtime defaults thành workload profile hoặc policy bundle. Khi người dùng chọn loại dịch vụ, nền tảng chọn bộ cấu hình phù hợp rồi sinh manifest, Helm values, Kustomize overlay hoặc cấu hình của hệ thống triển khai.

Một luồng tham khảo:

1. Người dùng chọn `http-service` hoặc `queue-worker` trong project template.
2. IDP lấy resource profile, môi trường, data classification và dependency metadata.
3. Policy engine xác định ingress, egress, identity và các giới hạn bắt buộc.
4. Template sinh resource requests/limits, probes, shutdown settings và telemetry labels.
5. CI validate schema, policy và cấu hình runtime trước khi build hoặc deploy.
6. Workflow triển khai vào môi trường và kiểm tra readiness, rollout cùng health.
7. Runtime telemetry được dùng để đánh giá profile và điều chỉnh defaults theo phiên bản.

Nền tảng nên công bố profile version, owner và changelog. Nếu thay đổi default memory hoặc probe timing, cần đánh giá tác động tới dịch vụ hiện hữu và cung cấp migration có kiểm soát. Không tự động ghi đè cấu hình runtime đã được nhóm điều chỉnh nếu thay đổi có thể ảnh hưởng availability.

## 11. Bảo mật và guardrails

Runtime defaults ảnh hưởng trực tiếp đến bề mặt tấn công và phạm vi tác động của lỗi. Một số guardrails nên được áp dụng mặc định:

- Chạy container bằng user không phải root nếu workload hỗ trợ.
- Giới hạn Linux capabilities và tránh privileged mode nếu không có nhu cầu được phê duyệt.
- Dùng read-only root filesystem khi tương thích; mount writable volume riêng cho dữ liệu cần ghi.
- Cấp service identity riêng cho workload và chỉ cho phép quyền cần thiết.
- Giới hạn ingress/egress theo dependency và môi trường.
- Không expose diagnostics hoặc management endpoint công khai.
- Không đưa secret vào image, manifest hoặc log; dùng secret reference và workload identity.
- Áp dụng resource quota để một workload không ảnh hưởng toàn cluster.
- Kiểm tra image, runtime version và policy trước khi triển khai.
- Ghi audit cho thay đổi profile, network rule, quyền và override.

Defaults cần có ngoại lệ cho workload thật sự cần quyền đặc biệt, nhưng ngoại lệ phải có owner, lý do, phạm vi, thời hạn và phê duyệt. Không nên biến một ngoại lệ cho một workload thành mặc định toàn nền tảng.

## 12. Quan sát và điều chỉnh runtime defaults

Defaults là điểm khởi đầu, không phải giá trị bất biến. Đội nền tảng cần đo để biết profile có phù hợp với workload hay không.

| Nhóm | Chỉ số gợi ý | Dấu hiệu cần xem lại |
|---|---|---|
| CPU | Usage, throttling, saturation, latency | Throttling kéo dài hoặc request cao hơn nhiều so với usage thực tế |
| Memory | Working set, peak, OOM kill, restart count | OOM lặp lại hoặc request/limit quá cao so với nhu cầu |
| Storage | Ephemeral storage usage, disk pressure | Pod bị eviction hoặc log làm đầy node |
| Network | Request error, connection reset, DNS failure, egress deny | Dependency lỗi hoặc policy chặn luồng cần thiết |
| Health | Probe failure, readiness transition, restart rate | Probe quá nhạy hoặc không phát hiện lỗi đúng lúc |
| Shutdown | Drain duration, in-flight request interrupted, worker redelivery | Grace period quá ngắn hoặc handler không dừng đúng cách |
| Rollout | Deployment duration, unavailable replicas, rollback | Cấu hình rollout không phù hợp số replica và thời gian khởi động |
| Chi phí | Resource utilization và cost theo service/profile | Profile overprovisioned hoặc tài nguyên nhàn rỗi |

Phân tích theo loại workload và môi trường. Một API có traffic thấp và worker xử lý batch không nên dùng chung ngưỡng đánh giá CPU hoặc shutdown. Hãy thay đổi profile theo phiên bản, thử nghiệm với nhóm đại diện và đo trước/sau.

## 13. Những sai lầm thường gặp

- **Dùng một resource profile cho mọi workload:** API, worker và job có hành vi khác nhau. Hãy phân loại workload và đo tài nguyên.
- **Đặt CPU limit quá thấp:** throttling làm tăng latency dù CPU request có vẻ đủ. Hãy quan sát throttling và tải thực tế.
- **Đặt memory limit theo heap mà quên native memory:** ứng dụng có thể OOM ngoài dự kiến. Hãy tính tổng memory footprint.
- **Dùng liveness để kiểm tra mọi dependency:** dependency tạm thời lỗi có thể khiến toàn bộ instance restart. Hãy tách readiness và liveness.
- **Probe endpoint quá nặng:** health check tự tạo tải hoặc timeout. Hãy giữ probe nhẹ và có mục đích rõ.
- **Mở ingress hoặc egress mặc định quá rộng:** tăng bề mặt truy cập. Hãy chỉ cấp luồng cần thiết.
- **Không xử lý SIGTERM:** rollout có thể cắt request hoặc mất message đang xử lý. Hãy dừng nhận việc mới và drain có giới hạn.
- **Đặt grace period quá ngắn:** ứng dụng bị SIGKILL trước khi hoàn tất. Hãy đo shutdown duration và phối hợp timeout.
- **Dùng preStop sleep dài để thay graceful shutdown:** tốn ngân sách dừng mà không bảo đảm ứng dụng đã ngừng nhận traffic. Hãy dùng readiness, signal handling và connection draining.
- **Cho rằng PDB bảo vệ mọi sự cố:** PDB chỉ áp dụng cho một số voluntary disruptions. Hãy kết hợp replicas, rollout strategy, health và capacity.
- **Không version hóa defaults:** thay đổi cấu hình có thể tác động âm thầm tới workload hiện hữu. Hãy quản lý profile và migration.

## 14. Kết luận

Runtime defaults giúp dịch vụ mới có cấu hình tài nguyên, mạng, health và shutdown nhất quán ngay từ đầu. Resource requests/limits cần phù hợp với workload và được điều chỉnh từ telemetry. Network defaults phải cung cấp dependency cần thiết với phạm vi truy cập tối thiểu. Startup, readiness và liveness cần trả lời đúng mục đích. Graceful shutdown cần dừng nhận công việc mới, drain request hoặc message đang chạy và kết thúc trước deadline.

IDP nên đóng gói các thiết lập này thành profile có phiên bản, sinh chúng qua template và kiểm tra bằng policy trước khi triển khai. Khi defaults được đo lường, có owner và có lộ trình nâng cấp, nền tảng giúp đội phát triển vận hành dịch vụ an toàn hơn mà không phải tự giải quyết lại các quyết định runtime cơ bản cho từng dự án.
