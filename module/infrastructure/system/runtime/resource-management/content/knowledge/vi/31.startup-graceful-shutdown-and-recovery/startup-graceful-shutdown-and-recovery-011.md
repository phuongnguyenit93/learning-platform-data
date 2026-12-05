# Tín hiệu dừng container và thời gian kết thúc được cấp

Khi container bị dừng, nền tảng chạy container gửi một tín hiệu tới tiến trình chính rồi dành một khoảng thời gian để ứng dụng kết thúc có trật tự. Nếu ứng dụng hoàn tất trong khoảng đó, process thoát bình thường. Nếu hết thời gian được cấp, runtime có thể gửi SIGKILL để kết thúc process ngay lập tức. SIGKILL không cho ứng dụng chạy cleanup handler, shutdown hook hoặc ghi nốt trạng thái.

Vì vậy, graceful shutdown phải được thiết kế theo thời gian mà orchestrator thực sự cấp. Ứng dụng cần ngừng nhận công việc mới, báo trạng thái không sẵn sàng, drain request đang chạy, dừng consumer và scheduler, hủy công việc còn lại theo deadline, đóng resource theo thứ tự sở hữu rồi flush telemetry trước khi thoát. Một shutdown hook chỉ là điểm bắt đầu của quy trình; nó không tự bảo đảm mọi request, transaction hoặc remote task đã kết thúc.

Bài học này giải thích đường đi của stop signal từ container runtime tới JVM, cách Docker và Kubernetes cấp termination grace period, ảnh hưởng của PID 1 và entrypoint, cách tính shutdown budget, phối hợp drain/cancel/cleanup trong Java, và cách kiểm thử để tránh mất dữ liệu hoặc bị SIGKILL trước khi hoàn tất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt stop signal, SIGTERM và SIGKILL.
- Mô tả vai trò của PID 1 và cách signal được chuyển tới tiến trình Java.
- Giải thích tác dụng của Docker STOPSIGNAL và thời gian chờ khi stop container.
- Giải thích terminationGracePeriodSeconds và preStop hook trong Kubernetes.
- Tính thời gian ứng dụng thực sự còn lại sau preStop và phần dự phòng của nền tảng.
- Phân biệt readiness, liveness và trạng thái draining.
- Thiết kế quy trình ngừng nhận request mới và drain request đang chạy.
- Dừng scheduler, consumer và background task có kiểm soát.
- Dùng JVM shutdown hook hoặc framework lifecycle đúng cách.
- Đặt deadline cho từng phase và tránh chờ vô hạn.
- Hủy task, rollback transaction và giải phóng resource đúng owner.
- Flush log/metrics/traces trước khi process thoát.
- Kiểm thử SIGTERM, SIGKILL, timeout và rolling deployment.
- Theo dõi shutdown duration, drain progress và forced termination.

## 1. Container stop là một quy trình có giới hạn thời gian

Container không có một cơ chế tự động hiểu nghiệp vụ để biết request nào cần hoàn tất, message nào đã commit hoặc connection nào cần đóng. Runtime chỉ có thể gửi tín hiệu dừng và chờ trong một khoảng thời gian được cấu hình.

Một quy trình điển hình:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant R as Container runtime
    participant P as PID 1 / JVM
    participant A as Application
    participant D as Dependencies

    O->>R: Stop container
    R->>P: Configured stop signal (usually SIGTERM)
    P->>A: JVM begins shutdown sequence
    A->>A: Mark unready and stop intake
    A->>A: Drain in-flight work
    A->>D: Finish or cancel downstream work
    A->>D: Close pools and flush telemetry
    A-->>P: Shutdown hooks/lifecycle complete
    P-->>R: Process exits
    alt Grace period expires first
        R->>P: SIGKILL
    end
~~~

Các bước thực tế có thể khác giữa Docker, Kubernetes và runtime. Điểm chung là có một hard deadline. Ứng dụng cần kết thúc trước deadline đó; runtime không chờ vô hạn chỉ vì ứng dụng còn đang cleanup.

### Graceful shutdown và process termination

- **Graceful shutdown:** ứng dụng chủ động ngừng nhận việc mới, hoàn tất hoặc hủy công việc đang chạy, đóng resource và thoát.
- **Forced termination:** runtime kết thúc process khi grace period hết hoặc operator yêu cầu kill ngay.
- **Crash:** process dừng bất thường do lỗi, OOM kill, native crash hoặc runtime failure.
- **Restart:** orchestrator tạo process/container mới sau khi process cũ kết thúc hoặc bị đánh dấu unhealthy.

Graceful shutdown không thay thế durability. Nếu process bị SIGKILL hoặc node mất điện, dữ liệu vẫn phải an toàn nhờ transaction, checkpoint, durable queue, idempotency và recovery protocol.

## 2. SIGTERM và SIGKILL

### SIGTERM

SIGTERM là tín hiệu yêu cầu process kết thúc. Process có thể nhận biết và xử lý tín hiệu này. Với JVM, SIGTERM thông thường khởi động chuỗi shutdown của JVM và chạy các shutdown hook đã đăng ký.

Ứng dụng nên coi SIGTERM là thông báo bắt đầu một quy trình có deadline:

1. Chuyển trạng thái sang draining.
2. Ngừng nhận công việc mới.
3. Cho phép công việc đang chạy hoàn tất trong budget.
4. Hủy phần còn lại khi đến ngưỡng.
5. Đóng resource và thoát.

### SIGKILL

SIGKILL buộc kernel kết thúc process. Process không thể bắt, chặn hoặc xử lý SIGKILL. JVM không có cơ hội chạy shutdown hook khi bị SIGKILL.

Vì vậy, không thể dùng shutdown hook để bảo đảm ghi dữ liệu cuối cùng sau SIGKILL. Trạng thái quan trọng phải được commit/checkpoint thường xuyên trong lúc xử lý, không đợi tới lúc container dừng.

### Stop signal có thể được cấu hình

Container image có thể khai báo signal dừng bằng STOPSIGNAL. Runtime dùng stop signal được cấu hình khi dừng container; nếu không có cấu hình riêng, SIGTERM là lựa chọn thường gặp.

Không nên chọn signal lạ chỉ vì muốn phân biệt shutdown. Ứng dụng, runtime và process supervisor phải hiểu cùng một contract. Với Java application thông thường, SIGTERM là lựa chọn phù hợp.

## 3. PID 1 và signal forwarding

Trong container, runtime gửi stop signal tới tiến trình chính của container, thường là PID 1. Nếu Java process là PID 1, JVM nhận signal trực tiếp.

Vấn đề xuất hiện khi ENTRYPOINT khởi chạy shell hoặc wrapper:

~~~dockerfile
# Dạng exec: Java process trở thành process chính
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

Dạng shell-form có thể để shell làm PID 1 và shell không nhất thiết forward signal như ứng dụng mong đợi:

~~~dockerfile
# Shell form: cần kiểm tra signal forwarding của shell/wrapper
ENTRYPOINT java -jar app.jar
~~~

Nếu buộc phải dùng shell script, dùng exec để thay shell bằng Java process sau khi hoàn tất chuẩn bị:

~~~sh
#!/bin/sh
set -eu

# Chuẩn bị cấu hình hoặc quyền truy cập cần thiết.
exec java -jar /opt/app/app.jar
~~~

### Khi container có nhiều process

Nếu container chạy nhiều process, PID 1 cần quản lý signal forwarding và reap zombie process. Có thể dùng init process nhỏ như tini hoặc cơ chế init của runtime. Không giả định signal gửi tới PID 1 tự động tới mọi child process.

Với container chỉ chạy một Java application, exec-form entrypoint thường đơn giản và dễ dự đoán nhất.

### Kiểm tra process tree

Khi shutdown không chạy, kiểm tra:

- PID 1 thực tế là process nào.
- Java process có phải child của shell không.
- Wrapper có forward SIGTERM không.
- Có child worker hoặc sidecar process nào cần signal riêng không.
- Process có bị runtime gửi SIGKILL trước khi hook hoàn tất không.

Log của ứng dụng chỉ cho biết JVM đã nhận tín hiệu nếu signal thực sự tới được JVM. Nếu log shutdown hook không xuất hiện, kiểm tra process tree và runtime event trước khi kết luận code hook bị lỗi.

## 4. Docker stop signal và timeout

Khi chạy lệnh stop container, Docker gửi stop signal được cấu hình tới process chính rồi chờ trong timeout. Nếu process chưa thoát khi hết timeout, Docker gửi SIGKILL.

Ví dụ:

~~~dockerfile
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
~~~

Dừng container với thời gian chờ cụ thể:

~~~sh
docker stop --timeout 45 my-service
~~~

Giá trị 45 giây ở đây là ví dụ. Cần cấu hình theo thời gian drain và cleanup đo được của ứng dụng.

### Timeout phải phù hợp với workload

Một API service có request ngắn có thể drain nhanh. Worker xử lý file lớn, batch hoặc message có thể cần checkpoint/cancel. Không chọn timeout dài chỉ để che giấu request không có deadline; cũng không chọn quá ngắn khiến request hợp lệ thường xuyên bị kill.

### Docker Compose

Trong Compose có thể cấu hình stop_grace_period và stop_signal cho service. Giá trị này cần đồng bộ với shutdown budget của application và các dependency.

~~~yaml
services:
  api:
    image: example/api:latest
    stop_signal: SIGTERM
    stop_grace_period: 45s
~~~

Tên và hành vi cấu hình phải được kiểm tra theo phiên bản Docker Compose/runtime đang triển khai.

## 5. Kubernetes termination flow

Khi Pod bị xóa hoặc thay thế trong một rollout, kubelet bắt đầu quá trình termination. Một flow thường gặp:

1. Pod chuyển sang trạng thái terminating.
2. Thời gian termination grace period bắt đầu được tính.
3. Endpoint/traffic routing cập nhật trạng thái của Pod; việc lan truyền tới mọi proxy/load balancer có thể mất thời gian.
4. Nếu có preStop hook, kubelet thực thi hook trong container.
5. Khi hook hoàn tất, runtime gửi stop signal tới process chính.
6. Ứng dụng thực hiện graceful shutdown trong thời gian còn lại.
7. Khi grace period hết, process còn chạy có thể bị SIGKILL.

~~~mermaid
flowchart TD
    A[Pod termination begins] --> B[Grace countdown starts]
    B --> C[Endpoint routing begins to remove Pod]
    C --> D{preStop configured?}
    D -- Yes --> E[Run preStop within grace period]
    D -- No --> F[Send stop signal]
    E --> F
    F --> G[Application drains and cleans up]
    G --> H{Process exits before deadline?}
    H -- Yes --> I[Container exits normally]
    H -- No --> J[SIGKILL after grace expires]
~~~

Các bước cập nhật endpoint và gửi signal có thể diễn ra chồng lấp ở cấp control plane. Ứng dụng không nên giả định mọi load balancer đã ngừng gửi request ngay khi nhận SIGTERM.

### terminationGracePeriodSeconds

terminationGracePeriodSeconds là thời gian tối đa Kubernetes dành cho việc kết thúc Pod theo cấu hình. Nó bao gồm thời gian thực thi preStop hook. Nếu hook mất 10 giây, ứng dụng không còn nguyên vẹn toàn bộ grace period để drain sau khi nhận SIGTERM.

Không đặt internal application shutdown timeout bằng đúng giá trị grace period mà bỏ qua preStop và phần dự phòng. Hãy trừ thời gian hook, runtime propagation và safety margin.

### Endpoint removal không phải tức thời

Kubernetes cập nhật endpoint state khi Pod terminating, nhưng proxy, ingress, service mesh hoặc client-side discovery có thể chưa quan sát thay đổi ngay. Ứng dụng vẫn cần readiness/draining gate và xử lý request mới đến trong giai đoạn chuyển tiếp.

### Forced deletion không phải graceful shutdown

Lệnh force delete với grace period bằng 0 bỏ qua việc chờ Pod kết thúc theo quy trình graceful thông thường. API object có thể bị xóa trước khi node xác nhận process đã dừng; nếu node mất liên lạc, process cũ có thể vẫn chạy trong lúc workload thay thế được tạo ở nơi khác. Với consumer, leader hoặc task có side effect, cần lease/fencing và idempotency để ngăn hai owner cùng commit. Không dùng force delete như thao tác rollout thường ngày.

PodDisruptionBudget giúp giới hạn số Pod bị gián đoạn trong một số voluntary disruption; nó không tự kéo dài termination grace period của từng Pod.

## 6. preStop hook dùng để làm gì?

preStop hook chạy trước khi runtime gửi stop signal tới process trong container. Hook thường dùng để báo ứng dụng bắt đầu drain, gọi endpoint nội bộ hoặc thực hiện bước chuẩn bị ngắn.

Ví dụ Pod:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: example/api:latest
      ports:
        - name: admin
          containerPort: 8081
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: admin
            scheme: HTTP
~~~

Endpoint /internal/drain nên:

- Chuyển readiness sang false ngay.
- Ngừng nhận request mới theo policy.
- Báo các consumer/scheduler bắt đầu pause.
- Trả response nhanh sau khi đã khởi động trạng thái draining.
- Có tính idempotent nếu hook bị gọi lặp hoặc operator gọi thủ công.
- Chỉ được truy cập từ mạng nội bộ/đường quản trị phù hợp.

Hook trên không nên chờ toàn bộ request hoàn tất nếu ứng dụng còn phải chờ SIGTERM để bắt đầu shutdown lifecycle. Nó có thể chỉ kích hoạt drain và trả về; ứng dụng tiếp tục chờ và cleanup sau khi nhận signal.

### preStop tiêu thụ grace period

Grace countdown đã bắt đầu trước khi hook chạy. Nếu preStop bị block, thời gian còn lại cho ứng dụng giảm tương ứng. Không dùng sleep cố định để hy vọng load balancer đã cập nhật; đo propagation thực tế và dành budget cụ thể.

Nếu hook gọi endpoint không phản hồi, Kubernetes vẫn phải tiếp tục theo grace period. Do đó endpoint cần timeout và hành vi fail-safe.

### Không đặt toàn bộ cleanup trong preStop

preStop có thể không chạy trong mọi dạng process failure. Nó không thay thế JVM shutdown hook hoặc framework lifecycle. Cleanup quan trọng phải được kích hoạt khi JVM nhận stop signal; preStop chỉ là một cơ hội bổ sung để báo drain sớm.

## 7. Readiness, liveness và draining

Ba trạng thái này có mục đích khác nhau:

| Trạng thái | Câu hỏi | Hành vi |
|---|---|---|
| Readiness | Instance có nhận traffic mới không? | False khi bắt đầu drain |
| Liveness | Process có còn sống và có thể tiến triển không? | Không dùng để báo shutdown thông thường |
| Draining | Instance đang kết thúc có kiểm soát không? | Từ chối intake mới, hoàn tất work đang chạy |

Khi bắt đầu shutdown:

- Đặt readiness false.
- Giữ liveness ổn định trong lúc drain nếu process vẫn khỏe.
- Không cố tình làm liveness fail để yêu cầu orchestrator restart; điều đó có thể biến graceful shutdown thành restart/kill.
- Server cần có cơ chế ngừng nhận request mới ngay cả khi endpoint routing chưa cập nhật.

Readiness false không tự động đóng listener hoặc dừng mọi connection keep-alive. Cần cấu hình graceful shutdown của server hoặc thực hiện admission gate ở tầng application.

## 8. Shutdown budget: tính thời gian thực sự có

Gọi:

- G: tổng grace period do runtime/orchestrator cấp.
- P: thời gian preStop đã tiêu thụ.
- M: margin cho signal delivery, runtime và sai số lập lịch.
- A: budget ứng dụng còn lại sau khi nhận signal.

Có thể ước lượng:

\[
A = G - P - M
\]

Ứng dụng phải hoàn tất drain và cleanup trong A. Không dùng toàn bộ A cho request drain; cần reserve cho cancellation, đóng resource và flush telemetry.

### Chia budget thành các phase

Một policy có thể chia:

| Phase | Mục tiêu |
|---|---|
| Stop intake | Đánh dấu unready, ngừng nhận việc mới |
| Drain | Chờ request/task đang chạy trong giới hạn |
| Cancel | Hủy task còn lại, rollback/checkpoint |
| Close | Đóng executor, pool, socket và file |
| Flush | Flush log/metrics/traces |
| Reserve | Dự phòng cho scheduling và cleanup chậm |

Các phase phải có deadline riêng và tổng thời gian không vượt budget ứng dụng.

### Ví dụ tính budget

Giả sử Kubernetes cấp 45 giây:

| Khoản | Thời gian |
|---|---:|
| preStop | 4 giây |
| Margin nền tảng | 3 giây |
| Budget sau SIGTERM | 38 giây |
| Drain request/task | 24 giây |
| Cancel công việc còn lại | 5 giây |
| Đóng resource | 5 giây |
| Flush telemetry | 1 giây |
| Reserve cuối | 3 giây |

Đây là số minh họa. Lấy p95/p99 shutdown duration từ production-like test để chọn grace period. Nếu request hợp lệ có thể chạy 60 giây nhưng grace chỉ còn 30 giây, cần điều chỉnh request deadline hoặc chuyển công việc dài sang workflow durable.

### Dùng monotonic clock

Đo thời lượng shutdown bằng System.nanoTime(), không dùng wall clock vì đồng hồ hệ thống có thể được điều chỉnh. Tạo một deadline cục bộ khi bắt đầu drain và truyền remaining duration cho các phase.

Không truyền giá trị nanoTime giữa process hoặc host. Truyền remaining duration/deadline theo protocol, rồi mỗi process tạo monotonic deadline local.

## 9. Thiết kế state machine cho shutdown

Một state machine đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> DRAINING: preStop or SIGTERM
    DRAINING --> CANCELLING: drain deadline reached
    DRAINING --> CLOSING: all work completed
    CANCELLING --> CLOSING: cancellation phase completed
    CLOSING --> FLUSHING: resources closed
    FLUSHING --> TERMINATED: process exits
~~~

State machine giúp các thành phần không tự shutdown theo thứ tự riêng. Các lệnh drain/close nên idempotent vì preStop và SIGTERM có thể cùng kích hoạt coordinator.

### RUNNING

- Readiness true.
- Server nhận request.
- Consumers poll message.
- Scheduler tạo công việc.
- Background worker nhận task.

### DRAINING

- Readiness false.
- Không nhận request/task mới.
- Dừng accept hoặc chuyển server sang graceful mode.
- Pause consumer polling và scheduler.
- Chờ in-flight request/task trong deadline.

### CANCELLING

- Gửi cancellation tới task chưa hoàn tất.
- Rollback transaction chưa commit.
- Persist checkpoint hoặc để message được redeliver.
- Đóng stream/response đang thuộc loser task.
- Không nhận thêm child task.

### CLOSING

- Dừng worker executor sau khi task đã drain/cancel.
- Đóng connection pool, HTTP client, socket, file và native resource.
- Đảm bảo resource owner không còn sử dụng object đang đóng.

### FLUSHING

- Flush log/metrics/traces trong timeout ngắn.
- Ghi shutdown summary.
- Đóng telemetry exporter.
- Thoát process.

## 10. Ngừng nhận HTTP request mới

Khi readiness false, traffic routing sẽ dần ngừng gửi request tới instance. Tuy nhiên, request mới vẫn có thể đến trong thời gian propagation, qua keep-alive connection hoặc client đã cache endpoint.

Cần thêm admission gate:

- Kiểm tra trạng thái RUNNING trước khi bắt đầu operation.
- Trả lỗi retryable/overloaded có contract rõ cho request mới khi DRAINING.
- Không nhận request mới vào queue vô hạn.
- Cho request đã được nhận hoàn tất trong drain budget.
- Không bắt đầu optional fan-out khi deadline shutdown đã gần hết.

### Keep-alive và HTTP/2

Một TCP connection có thể tồn tại sau khi readiness false. Server cần xử lý request mới trên connection cũ theo policy drain.

HTTP/2 có thể gửi GOAWAY để báo client không tạo stream mới trên connection đó; stream đang xử lý có thể được phép hoàn tất trong budget. gRPC server có graceful shutdown API riêng tùy framework.

### WebSocket và streaming response

WebSocket, Server-Sent Events và streaming response có thể tồn tại lâu hơn request thông thường. Cần:

- Gửi thông báo reconnect/shutdown nếu protocol hỗ trợ.
- Ngừng nhận subscription mới.
- Đặt maximum drain duration cho stream.
- Flush frame cuối trong budget.
- Đóng connection trước hard deadline.
- Cho client reconnect tới instance khỏe khác.

Không để một stream không giới hạn giữ container sống tới SIGKILL.

## 11. Dừng scheduler và background producer

Scheduler có thể tiếp tục tạo task trong lúc executor đang drain. Vì vậy, dừng nguồn tạo work trước khi chờ worker.

Thứ tự:

1. Chuyển application state sang DRAINING.
2. Ngăn scheduler tạo lịch chạy mới.
3. Ngừng producer tạo event/task mới.
4. Pause queue consumer hoặc message poll.
5. Chờ task đã nhận hoàn tất.
6. Hủy task còn lại theo deadline.
7. Đóng executor.

Nếu chỉ gọi shutdown executor trước khi dừng scheduler, scheduler có thể submit task mới vào executor đang shutdown và tạo rejection/error noise.

### Task định kỳ

- Không bắt đầu lần chạy mới khi đang drain.
- Lần chạy đang hoạt động được phép hoàn tất trong budget nếu an toàn.
- Task dài cần checkpoint hoặc cancellation token.
- Không schedule retry mới trong shutdown.
- Persist trạng thái để lần chạy sau tiếp tục.

## 12. Dừng message consumer an toàn

Với message consumer, graceful shutdown phải bảo toàn semantics của broker và consumer:

- Ngừng poll/receive message mới.
- Hoàn tất xử lý message đang in-flight trong budget.
- Chỉ ACK/commit offset sau khi xử lý và side effect đã commit thành công.
- Message chưa hoàn tất phải được redeliver theo contract.
- Đảm bảo consumer idempotent vì redelivery có thể xảy ra.
- Giải phóng lease/partition ownership theo giao thức.
- Không commit offset vượt qua message chưa xử lý nếu broker dùng ordered offset commit.

### Khi hết drain budget

Nếu task chưa hoàn tất:

- Yêu cầu task dừng hợp tác.
- Rollback transaction nếu chưa commit.
- Không ACK message chưa xử lý.
- Đóng consumer để broker có thể redeliver.
- Ghi lại task/partition/offset cần điều tra mà không log payload nhạy cảm.

Không cố hoàn tất mọi message bằng cách tăng vô hạn grace period. Đặt maximum processing duration và thiết kế redelivery/idempotency.

## 13. Request và task có deadline riêng

Shutdown deadline là hard outer bound. Request/task có deadline riêng có thể ngắn hơn.

Khi vào DRAINING:

- Không reset deadline của request đang chạy.
- Có thể rút ngắn deadline theo shutdown deadline nếu contract cho phép.
- Không nhận task mới có expected duration vượt budget còn lại.
- Không retry operation đã hết deadline.
- Propagate remaining time tới downstream.
- Hủy child task khi parent hết deadline.

Một request còn 2 giây deadline nhưng shutdown budget còn 20 giây vẫn phải kết thúc trong deadline 2 giây của chính request. Ngược lại, request còn 60 giây nhưng shutdown budget còn 10 giây phải được drain/cancel theo outer bound.

## 14. Java shutdown hook

JVM cho phép đăng ký shutdown hook:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(
        () -> shutdownCoordinator.shutdown(Duration.ofSeconds(30)),
        "application-shutdown"
    )
);
~~~

Ví dụ trên chỉ phù hợp nếu ứng dụng tự quản lý lifecycle. Framework như Spring Boot có thể đã quản lý graceful shutdown và hook riêng. Không đăng ký nhiều coordinator độc lập cùng đóng một resource.

### Shutdown hook chạy khi nào?

Shutdown hooks thường chạy khi JVM bắt đầu shutdown do SIGTERM hoặc System.exit. JVM chạy các hook đồng thời; không có bảo đảm thứ tự giữa các hook.

Do đó:

- Không dựa vào thứ tự đăng ký để đóng dependency.
- Dùng một lifecycle coordinator có thứ tự rõ.
- Các hook không được block vô hạn.
- Không để hook phụ thuộc vào executor đã bị hook khác shutdown.
- Không giả định hook sẽ chạy khi SIGKILL, Runtime.halt hoặc process/node crash.

### Idempotency

Coordinator cần chống gọi lặp:

~~~java
private final AtomicBoolean shutdownStarted = new AtomicBoolean();

void shutdown(Duration budget) {
    if (!shutdownStarted.compareAndSet(false, true)) {
        return;
    }

    // Bắt đầu các phase theo deadline.
}
~~~

Nếu preStop endpoint đã chuyển app sang DRAINING, hook sau đó phải tiếp tục cùng lifecycle thay vì bắt đầu một lần cleanup thứ hai.

## 15. Java: coordinator có deadline tổng

Ví dụ dưới đây mô tả cấu trúc điều phối. Các component cần cung cấp API bounded hoặc tự quản lý timeout; không được để một close() tùy ý block vô hạn.

~~~java
final class ShutdownCoordinator {
    private final AtomicBoolean started = new AtomicBoolean();
    private final Readiness readiness;
    private final HttpIntake http;
    private final ConsumerGroup consumers;
    private final Scheduler scheduler;
    private final InFlightTracker inFlight;
    private final WorkerPool workers;
    private final ResourceCloser resources;
    private final Telemetry telemetry;
    private final Duration cancellationReserve;
    private final Duration closeReserve;
    private final Duration telemetryReserve;

    void shutdown(Duration budget) {
        if (!started.compareAndSet(false, true)) {
            return;
        }

        long deadline = System.nanoTime() + budget.toNanos();
        long telemetryReserveNanos = telemetryReserve.toNanos();
        long closeReserveNanos = closeReserve.toNanos();
        long cancellationReserveNanos = cancellationReserve.toNanos();
        long closeDeadline = deadline - telemetryReserveNanos;
        long cancellationDeadline = closeDeadline - closeReserveNanos;
        long drainDeadline = cancellationDeadline - cancellationReserveNanos;

        readiness.markNotReady();
        scheduler.stopScheduling();
        consumers.pausePolling();
        http.stopAcceptingNewRequests();

        inFlight.awaitUntil(drainDeadline);
        workers.awaitUntil(drainDeadline);
        consumers.awaitInFlight(drainDeadline);

        consumers.cancelUnfinished();
        workers.cancelOutstanding();
        consumers.awaitTerminationUntil(cancellationDeadline);
        workers.awaitUntil(cancellationDeadline);

        resources.closeWithin(closeDeadline);
        telemetry.flushWithin(deadline);
    }
}
~~~

Đây là pseudocode có API minh họa. Các reserve phải lấy từ cấu hình đã validate và phần thời gian còn lại sau preStop/runtime margin. Drain dừng trước deadline tổng để cancellation, close và flush còn thời gian. Nếu drain chờ tới sát deadline tổng, các bước sau sẽ không còn budget.

### Chia phase deadline

~~~java
long telemetryDeadline = shutdownDeadline;
long closeDeadline = telemetryDeadline - telemetryReserveNanos;
long cancellationDeadline = closeDeadline - closeReserveNanos;
long drainDeadline = cancellationDeadline - cancellationReserveNanos;

inFlight.awaitUntil(drainDeadline);
workers.awaitUntil(drainDeadline);
consumers.awaitInFlight(drainDeadline);
workers.cancelOutstanding();
workers.awaitUntil(cancellationDeadline);
resources.closeWithin(closeDeadline);
telemetry.flushWithin(telemetryDeadline);
~~~

Đây vẫn là pseudocode. Cần validate các duration không âm, đảm bảo tổng phase budget không vượt budget tổng và tránh arithmetic overflow nếu cấu hình duration không giới hạn. Nếu một phase kết thúc sớm, phase tiếp theo có thể dùng phần thời gian còn lại nhưng không được vượt deadline kế tiếp.

## 16. Executor shutdown có giới hạn

Với ExecutorService:

~~~java
try {
    executor.shutdown();

    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();

        if (!executor.awaitTermination(3, TimeUnit.SECONDS)) {
            recordShutdownTimeout();
        }
    }
} catch (InterruptedException interrupted) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Ví dụ có timeout minh họa. Trong production, các con số phải lấy từ shutdown budget còn lại, không hard-code độc lập với orchestrator grace period. Nếu thread điều phối bị interrupt, code yêu cầu dừng executor rồi khôi phục interrupt status để caller xử lý tín hiệu đó.

### Ý nghĩa các bước

- shutdown(): từ chối task mới, cho task đã submit tiếp tục.
- awaitTermination(): chờ có giới hạn.
- shutdownNow(): yêu cầu interrupt task đang chạy và trả về task chưa bắt đầu.
- awaitTermination lần nữa: cho task cơ hội phản ứng và kết thúc.

shutdownNow() không bảo đảm task đang chạy dừng. Task cần cooperative interruption/cancellation. Không release resource permit hoặc đánh dấu task đã dừng khi worker vẫn còn chạy.

### Task chưa bắt đầu

Danh sách task trả về từ shutdownNow() cần được xử lý theo ownership:

- Nếu task thuộc durable queue, để broker redeliver hoặc requeue.
- Nếu task chỉ ở memory, ghi nhận task bị bỏ theo contract.
- Không chạy lại task một cách mù quáng nếu side effect có thể đã xảy ra.
- Đảm bảo idempotency khi task được giao lại.

## 17. Đóng resource theo thứ tự ownership

Một thứ tự thường hợp lý:

1. Ngừng intake và tạo work mới.
2. Drain request/task đang dùng resource.
3. Cancel/rollback/checkpoint work còn lại.
4. Dừng executor sau khi task kết thúc.
5. Đóng connection pool và client sau khi không còn borrower.
6. Đóng file, socket, buffer và resource native còn thuộc application.
7. Flush telemetry/log rồi đóng exporter.

Thứ tự thực tế tùy dependency graph. Nếu worker còn cần DB để commit, không đóng DB pool trước khi worker hoàn tất. Nếu telemetry exporter dùng HTTP client riêng, đừng đóng client đó trước khi flush.

### Resource owner chịu trách nhiệm cleanup

Mỗi resource cần một owner rõ:

- Server owner đóng listener và connection.
- Consumer owner pause/close consumer.
- Task owner đóng stream/file/statement của task.
- Pool owner đóng pool sau khi borrower đã drain.
- Application lifecycle owner điều phối thứ tự tổng.

Không để nhiều shutdown hook cùng đóng một connection pool hoặc executor mà không có idempotency.

### Close có thể block

Một số client close/flush có thể chờ network hoặc worker. Đặt timeout nếu API hỗ trợ, chạy cleanup trong bounded executor phù hợp và dành thời gian riêng. Không chờ vô hạn trong shutdown hook.

## 18. Transaction và dữ liệu đang ghi

Khi shutdown xảy ra giữa transaction:

- Nếu commit đã hoàn tất, giữ kết quả đã commit.
- Nếu transaction chưa commit, rollback khi có thể.
- Nếu commit outcome không rõ vì connection mất, dùng idempotency key hoặc query trạng thái operation trước khi retry.
- Không ghi một trạng thái “success” chỉ vì process đang shutdown.
- Không ACK message trước khi side effect durable.

Với file hoặc object storage:

- Ghi vào temporary/staging path.
- Flush dữ liệu theo contract.
- Atomic rename/commit metadata nếu hệ thống hỗ trợ.
- Xóa staging file của task bị hủy.
- Lần khởi động sau có thể phát hiện và dọn staging artifact còn sót.

Graceful shutdown giảm xác suất interruption giữa chừng; durability protocol xử lý trường hợp interruption vẫn xảy ra.

## 19. HTTP client, JDBC pool và socket cleanup

Trước khi đóng client/pool:

- Chờ request đang dùng client kết thúc.
- Hủy call còn lại theo deadline.
- Đóng response body/stream.
- Cancel statement và rollback transaction chưa commit.
- Trả connection về pool khi operation đã dừng sử dụng.
- Sau đó mới đóng pool/client.

Không đóng JDBC pool ngay khi bắt đầu SIGTERM nếu request đang chạy cần connection để commit hoặc rollback. Cũng không để borrower vô hạn giữ connection sau drain deadline.

### Socket và server listener

Ngừng accept connection mới nhưng cho connection hiện tại hoàn tất theo policy. Với connection idle hoặc stream dài, đặt timeout drain. Đóng socket trước hard deadline để tránh runtime phải kill process khi socket vẫn giữ resource.

## 20. Long-running task và checkpoint

Batch, export, media processing và background computation có thể vượt termination grace period.

Thiết kế task dài với:

- Checkpoint định kỳ.
- Durable progress state.
- Cancellation token.
- Maximum task duration.
- Idempotent chunk processing.
- Lease/ownership token.
- Cleanup temporary output.
- Resume protocol khi process mới khởi động.

Khi shutdown:

1. Ngừng nhận task mới.
2. Yêu cầu task đang chạy checkpoint tại điểm an toàn.
3. Cho checkpoint một budget ngắn.
4. Hủy task chưa checkpoint xong khi hết budget.
5. Để durable queue giao lại task.
6. Instance mới tiếp tục từ checkpoint hợp lệ.

Không cố hoàn tất một batch 30 phút trong grace period 30 giây. Chia batch thành đơn vị công việc có thể resume.

## 21. Shutdown và virtual threads

Virtual thread không làm shutdown tự động an toàn. Ứng dụng vẫn cần:

- Ngừng submit operation mới.
- Theo dõi task đang active.
- Propagate cancellation/deadline.
- Đóng resource mà task đang sử dụng.
- Chờ task dừng trong budget.
- Không để hàng nghìn virtual thread tiếp tục chờ connection sau khi container đã drain.

Structured concurrency có thể giúp quản lý child task theo scope, nhưng scope và API phụ thuộc JDK/framework. Dù dùng virtual thread, DB pool, socket, file descriptor và downstream capacity vẫn hữu hạn.

## 22. Startup và shutdown readiness

Shutdown readiness là phần tiếp nối của startup lifecycle:

- Startup: chỉ chuyển readiness true khi dependency và application state đủ sẵn sàng.
- Running: readiness phản ánh khả năng nhận traffic mới.
- Draining: readiness false trước khi process đóng.
- Terminated: process đã thoát.

Không dùng một readiness endpoint chỉ kiểm tra process còn sống. Nó cần phản ánh application state, nhưng cũng không nên thực hiện dependency check nặng ở mỗi probe.

Liveness có mục đích phát hiện process không thể tiến triển. Đừng làm liveness fail chỉ để loại instance khỏi traffic khi shutdown; readiness/draining đã đảm nhận việc đó.

## 23. Nhiều tín hiệu shutdown và gọi lặp

Một ứng dụng có thể nhận nhiều yêu cầu dừng:

- preStop endpoint.
- SIGTERM.
- Operator gọi internal drain.
- Framework context close.
- JVM shutdown hook.
- Application admin endpoint.

Tất cả phải hội tụ về một coordinator/state machine.

Quy tắc:

- Transition RUNNING → DRAINING chỉ xảy ra một lần.
- Deadline shutdown không được kéo dài khi có signal lặp.
- Không tạo nhiều thread cleanup cho cùng resource.
- Lệnh lặp trả về trạng thái hiện tại hoặc kết quả drain đã bắt đầu.
- Lỗi ở một phase không được làm các phase cleanup thiết yếu bị bỏ qua.
- Ghi nguyên nhân khởi động shutdown và timestamp đơn điệu.

SIGTERM lần thứ hai không nên được coi là cách gia hạn thời gian. Runtime vẫn có hard deadline riêng và có thể gửi SIGKILL.

## 24. Shutdown failure và fallback

Nếu một component không dừng đúng hạn:

- Ghi component, phase và remaining budget.
- Gửi cancellation/interrupt theo API.
- Không block các component độc lập khác nếu có thể cleanup song song an toàn.
- Đóng resource có thể đóng mà không làm hỏng task khác.
- Giữ durable state để instance mới phục hồi.
- Thoát trước hard deadline khi đã dùng hết budget.

Không cố chạy một diagnostic dump nặng khi chỉ còn vài trăm millisecond. Thu thập log/metrics nhẹ trong lúc còn đủ budget; diagnostic sâu nên được thực hiện trước hoặc qua cơ chế ngoài process.

### Không giả lập cleanup thành công

Nếu task vẫn chạy sau cancellation timeout, ghi rõ outstanding task. Không ghi shutdown completed hoặc release permit giả. Process có thể bị runtime kill; lần startup tiếp theo phải dựa vào recovery protocol.

## 25. Ví dụ Kubernetes với drain endpoint

Một cấu hình minh họa:

~~~yaml
apiVersion: v1
kind: Pod
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: api
      image: example/api:latest
      ports:
        - name: http
          containerPort: 8080
        - name: admin
          containerPort: 8081
      readinessProbe:
        httpGet:
          path: /ready
          port: http
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: admin
            scheme: HTTP
~~~

Endpoint /internal/drain cần chuyển state sang DRAINING và trả về nhanh. Khi preStop hoàn tất, runtime gửi stop signal; JVM shutdown hook hoặc framework lifecycle tiếp tục drain/cancel/close theo budget còn lại.

Đảm bảo admin port không public và endpoint drain có authorization phù hợp. Nếu readiness probe chỉ đọc một biến state, transition sang false phải xảy ra đồng bộ trước khi endpoint trả response.

## 26. Ví dụ Dockerfile và stop command

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /opt/app
COPY app.jar /opt/app/app.jar
STOPSIGNAL SIGTERM
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
~~~

Dừng với grace period cụ thể:

~~~sh
docker stop --timeout 45 my-api
~~~

Nếu dùng shell wrapper, hãy dùng exec để Java thay thế shell:

~~~sh
#!/bin/sh
set -eu
exec java -jar /opt/app/app.jar
~~~

Kiểm thử image đã build thực tế; Dockerfile đúng không đảm bảo runtime deployment không thêm wrapper khác ở phía ngoài.

## 27. Observability cho shutdown

Shutdown cần có metric/log để trả lời: signal tới lúc nào, còn bao nhiêu thời gian, request nào chưa drain, resource nào không đóng được?

### Lifecycle metrics

- Shutdown initiated count.
- Shutdown reason/signal.
- Current lifecycle state.
- Shutdown duration.
- Time spent in preStop/drain/cancel/close/flush nếu đo được.
- Remaining budget tại mỗi phase.
- Normal exit và forced termination count từ platform.

### In-flight work

- Active HTTP requests.
- Active streams/WebSocket sessions.
- Active worker tasks.
- Queue pending count/age.
- Consumer in-flight messages.
- Consumer lag/partition assignment.
- Outstanding cancellation count.

### Cleanup outcome

- Cancel requested/acknowledged/completed.
- Tasks still running at deadline.
- Connection pool close duration/error.
- Open file/socket count nếu có.
- Transaction rollback count.
- Checkpoint success/failure.
- Telemetry flush success/timeout.

SIGKILL không cho process ghi metric cuối cùng. Forced termination cần được quan sát từ container runtime/orchestrator events, exit code và termination reason ở platform layer.

### Structured shutdown log

Mỗi log phase nên có:

- Application instance/pod identity.
- Shutdown reason.
- Lifecycle state.
- Phase name.
- Monotonic elapsed duration hoặc elapsed time đã chuẩn hóa.
- Remaining budget.
- In-flight count.
- Outcome/error.

Không ghi payload, credential hoặc dữ liệu người dùng trong shutdown log.

## 28. Alert và runbook

Alert có ích:

- Shutdown duration thường xuyên gần grace period.
- Pod/container thường xuyên kết thúc bằng forced kill.
- preStop hook timeout.
- Drain không giảm in-flight count.
- Consumer lag tăng bất thường sau rollout.
- Cleanup/telemetry flush timeout.
- Executor task còn chạy sau cancellation grace.
- Connection pool không đóng hoặc close kéo dài.
- Rolling deployment làm core SLO giảm do quá nhiều replica cùng drain.

Khi alert:

1. Xem termination reason và runtime event.
2. So sánh thời gian preStop với grace period.
3. Xem phase nào tiêu thụ nhiều budget.
4. Kiểm tra request/stream/task còn in-flight.
5. Xem signal có tới JVM process không.
6. Kiểm tra PID 1 và wrapper.
7. Xác định dependency/driver nào không hỗ trợ cancellation.
8. Điều chỉnh request/task deadline hoặc checkpoint.
9. Chỉ tăng grace period khi đã xác định công việc hợp lệ cần thêm thời gian.
10. Kiểm thử lại rollout và forced termination.

Tăng grace period có thể là giải pháp hợp lý cho workload có thời gian drain đo được. Nhưng nếu task không có deadline hoặc bị leak, tăng thời gian chỉ trì hoãn sự cố.

## 29. Kiểm thử graceful shutdown

Kiểm thử trong môi trường staging hoặc test container với workload thực tế.

### Signal và process tests

- SIGTERM tới Java process trực tiếp.
- SIGTERM khi shell là PID 1.
- Exec-form entrypoint.
- Container có init process.
- SIGKILL trước khi cleanup hoàn tất.
- Runtime stop timeout ngắn hơn shutdown duration.
- Signal lặp hoặc admin drain gọi lặp.

### Request drain tests

- Request ngắn đang chạy.
- Request gần hết deadline.
- Request mới tới sau readiness false.
- Keep-alive connection gửi request mới.
- HTTP/2 stream đang active.
- WebSocket/SSE dài hạn.
- Request gọi downstream chậm.

### Background work tests

- Scheduler đang chuẩn bị submit task.
- Consumer đang xử lý message.
- Message đã xử lý nhưng chưa ACK.
- Task cần checkpoint.
- Task không phản hồi interrupt.
- Executor queue còn task chưa chạy.
- Retry timer đang chờ.

### Resource cleanup tests

- JDBC transaction commit/rollback.
- HTTP response body/stream.
- Socket/file descriptor.
- Native/direct buffer owner.
- Connection pool có borrower.
- Telemetry exporter cần flush.
- Cleanup API bị block hoặc ném exception.

### Assertions

- Readiness false ngay khi bắt đầu drain.
- Không nhận thêm công việc ngoài policy.
- Request/task đang chạy được drain hoặc cancel trong budget.
- Không ACK/commit công việc chưa hoàn tất.
- Side effect không bị lặp khi redelivery.
- Pool/socket/file được đóng đúng owner.
- Telemetry flush có timeout.
- Process thoát trước grace deadline trong trường hợp bình thường.
- SIGKILL case không được kỳ vọng chạy shutdown hook.
- Startup mới phục hồi task/checkpoint còn dang dở.

## 30. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ SIGKILL cũng chạy shutdown hook | Mất cleanup và dữ liệu cuối | Commit/checkpoint thường xuyên |
| Shell làm PID 1 nhưng không forward signal | JVM không nhận SIGTERM đúng lúc | Exec-form hoặc init/signal proxy |
| App timeout bằng toàn bộ grace period | Không còn thời gian cho preStop/runtime | Trừ hook và safety margin |
| preStop sleep quá lâu | Ăn hết termination budget | Hook nhanh, đo propagation |
| Chỉ đặt readiness false | Keep-alive/stream vẫn gửi work | Admission gate và server drain |
| Dùng liveness để drain | Pod có thể bị restart/kill | Dùng readiness và lifecycle state |
| Đóng DB pool trước khi drain request | Transaction lỗi hoặc rollback bất ngờ | Drain borrower trước khi close |
| Dừng executor trước scheduler | Scheduler submit vào executor đã đóng | Dừng producer trước worker |
| ACK message khi task chưa commit | Mất message khi process bị kill | ACK sau durable success |
| Chờ request vô hạn | Bị SIGKILL | Deadline và bounded drain |
| shutdownNow được coi là task đã dừng | Task vẫn giữ resource | Theo dõi actual termination |
| Mỗi component có shutdown hook riêng | Race và đóng resource sai thứ tự | Một coordinator có owner rõ |
| Flush telemetry không timeout | Process không thoát | Flush budget ngắn |
| Tăng grace period để che leak | Shutdown kéo dài mà lỗi còn đó | Điều tra phase và resource owner |
| Không test wrapper/container thật | Khác biệt giữa local và production | Test image/deployment thực tế |

## 31. Checklist thiết kế

- [ ] Container image có stop signal rõ ràng.
- [ ] Java là PID 1 hoặc wrapper forward signal đúng.
- [ ] SIGTERM bắt đầu lifecycle shutdown.
- [ ] SIGKILL được coi là forced termination không thể xử lý.
- [ ] Docker/Kubernetes grace period phù hợp với measured shutdown duration.
- [ ] preStop được tính vào tổng grace period.
- [ ] Có safety margin cho runtime và scheduling.
- [ ] Readiness chuyển false khi bắt đầu drain.
- [ ] Liveness không bị dùng làm tín hiệu drain.
- [ ] Server ngừng nhận request mới và drain connection hiện tại.
- [ ] Scheduler/producer dừng trước worker executor.
- [ ] Consumer pause polling và ACK/commit đúng semantics.
- [ ] Request/task có deadline và cancellation.
- [ ] Transaction được commit hoặc rollback có kiểm soát.
- [ ] Resource được đóng theo ownership/dependency order.
- [ ] Shutdown coordinator idempotent.
- [ ] Mọi phase có timeout và tổng budget hữu hạn.
- [ ] Log/metrics/traces flush trong budget.
- [ ] Có checkpoint/idempotency cho recovery sau forced kill.
- [ ] Có test SIGTERM, SIGKILL, preStop, PID 1 và rollout.
- [ ] Dashboard/alert thể hiện forced termination và shutdown phase.

## Kết luận

Container stop signal là yêu cầu bắt đầu kết thúc process trong một khoảng thời gian được cấp. SIGTERM cho JVM cơ hội chạy shutdown lifecycle; SIGKILL kết thúc process ngay và không chạy hook. PID 1, shell wrapper và signal forwarding quyết định JVM có thực sự nhận được yêu cầu dừng hay không.

Trong Kubernetes, termination grace countdown bao gồm thời gian preStop. Trong Docker, stop timeout quyết định thời gian runtime chờ trước khi buộc kill. Ứng dụng phải tính budget thực tế sau hook và safety margin, rồi chia cho drain, cancellation, resource close và telemetry flush.

Một shutdown coordinator idempotent nên chuyển readiness sang false, ngừng intake, pause producer/consumer, drain request/task, cancel phần còn lại, đóng resource theo ownership và flush telemetry trong deadline. Không ACK công việc chưa commit và không giả định cancellation request đã dừng remote work. Checkpoint, transaction và idempotency bảo vệ dữ liệu khi graceful shutdown không thể hoàn tất.

Hãy đo shutdown duration và từng phase trong môi trường gần production, kiểm thử process tree/container thật và đặt grace period dựa trên dữ liệu. Mục tiêu là process thoát bình thường trước hard deadline, đồng thời instance mới có thể phục hồi an toàn mọi công việc còn dang dở.

