# Xử lý SIGTERM và đóng tài nguyên trước khi dừng instance hoặc Pod

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud — từ tài khoản/RAM, VPC, ECS, OSS, RDS đến container, serverless và tích hợp sự kiện — đồng thời chú trọng bảo mật, mở rộng, giám sát và chi phí. Bài thuộc chương **Triển khai và tối ưu ứng dụng Java** này tập trung vào việc **đóng ứng dụng có kiểm soát khi ECS instance hoặc Kubernetes Pod được yêu cầu dừng**.

Ví dụ xuyên suốt: một `enrollment-service` Spring Boot chạy trên **Alibaba Cloud Container Service for Kubernetes (ACK)** sau **ALB Ingress**; sử dụng **ApsaraDB RDS for MySQL**, **Tair/Redis**, **ApsaraMQ**, OSS Java SDK và background workers. Khi rolling update hoặc scale-down, Pod cũ có thể nhận `SIGTERM` trong lúc đang xử lý `POST /enrollments`. Nếu tắt web server quá sớm, ALB vẫn có thể route traffic và trả **502/504**; nếu đóng datasource trước khi worker commit, mất tiến độ; nếu ACK một message trước khi ghi DB, message có thể mất hiệu lực nghiệp vụ.

**Graceful shutdown không đơn thuần là bắt `SIGTERM` rồi gọi `System.exit(0)`.** Cần phối hợp traffic draining, dừng nhận công việc mới, đợi hoặc checkpoint in-flight work, đóng tài nguyên theo thứ tự và bảo đảm retry/idempotency nếu không thể hoàn tất trước deadline.

> **Phạm vi và phiên bản:** Linux, Java 17+/21, Spring Boot 3.x, ACK/Kubernetes, ALB Ingress và ECS/systemd. Spring Boot 3.5 docs mô tả graceful web-server shutdown **bật mặc định**; ở các dòng cũ hơn như 3.3 thường cần `server.shutdown=graceful`. Ví dụ luôn ghi cấu hình tường minh. Kubernetes có mặc định **30 giây termination grace**, nhưng workload có thể đổi. Tài liệu ACK preStop cập nhật tháng 6/2026 và ECS Stop tháng 4/2026; các khoảng 10, 25, 75 giây trong bài là **giá trị lab**, không phải SLA. Soạn ngày 29/11/2026.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `SIGTERM`, `SIGINT`, `SIGKILL`, process exit codes và các nguồn dừng process khác nhau.
2. Giải thích vì sao **JVM shutdown hooks không chạy dưới SIGKILL/OOM kill/force power-off**.
3. So sánh ECS Stop thường/Force Stop, `systemctl stop`, `docker stop`, ACK Pod delete/rollout/scale-down.
4. Mô tả **Pod Terminating → EndpointSlice `ready=false` → preStop → stop signal → cleanup → SIGKILL nếu quá hạn**.
5. Chọn `terminationGracePeriodSeconds` đủ cho **deregistration + graceful web + worker + resource cleanup + margin**.
6. Hiểu `preStop` **chạy trước SIGTERM nhưng tiêu hao cùng grace budget**, không có budget độc lập.
7. Dùng **exec-form ENTRYPOINT** hoặc `exec java` để JVM nhận tín hiệu với PID 1.
8. Cấu hình `server.shutdown=graceful` và `spring.lifecycle.timeout-per-shutdown-phase` đúng semantics.
9. Phân biệt `@PreDestroy`, `SmartLifecycle.stop(Runnable)` và JVM shutdown hooks.
10. Dừng nhận requests/jobs mới, hoàn tất/checkpoint in-flight trước khi đóng RDS pool/Redis/MQ/SDK.
11. Dùng readiness/liveness/startup probes phù hợp, không restart cả cluster vì dependency RDS tạm lỗi.
12. Thiết kế ACK Deployment/ALB Ingress với preStop, rolling update và connection draining.
13. Xử lý keep-alive, SSE, WebSocket, long polling, gRPC streams và deadlines.
14. Duy trì dữ liệu đúng qua termination bằng **idempotency, outbox/inbox, ACK sau DB commit**.
15. Thứ tự shutdown scheduler, executors, HikariCP, Redis, HTTP SDK, broker clients và exporters.
16. Thiết lập `TimeoutStopSec` và `ExecStart` trên ECS systemd, hiểu giới hạn host Stop.
17. Thử SIGTERM trên local/test Pod/ECS lab đã được phê duyệt, không phá production.
18. Đo elapsed shutdown, request in-flight, lost work, 502/504, retry, consumer lag và exit reasons.
19. Chẩn đoán exit 143/137, PID1 swallowing, preStop failed/hung, deadlocks và double ACK.
20. Xây checklist rollout/rollback, bảo mật, chi phí và tiêu chí GO/NO-GO.

## 2. Phân biệt các đường dừng

| Sự kiện | Cơ chế thường gặp | Có bảo đảm dọn dẹp? |
| --- | --- | --- |
| `systemctl stop` service ECS | systemd gửi SIGTERM, chờ `TimeoutStopSec` rồi có thể SIGKILL | Có cửa sổ grace, **không vô hạn** |
| ECS Console **Stop** | OS shutdown, các services được dừng theo init/systemd | Graceful tùy OS; Stop có thể bị cưỡng bức sau timeout |
| ECS **Force Stop** | Tắt nguồn gần tương đương unplug power | **Không** kỳ vọng Java hooks |
| `docker stop` | Stop signal tới PID 1, rồi force kill sau timeout | Tùy ENTRYPOINT, container runtime |
| ACK Pod delete/rolling update/scale-down | kubelet preStop/stop signal, `terminationGracePeriodSeconds` | Có grace bình thường, SIGKILL khi hết |
| ACK Pod forced delete | API có thể xóa ngay, node cleanup không được đợi hoàn thành | **Không** giả định mọi hook chạy |
| OOMKilled, host crash, `SIGKILL` | Kernel/host chấm dứt đột ngột | **Không** |
| `System.exit` | JVM normal shutdown sequence | Hooks nếu runtime chưa bị kill |
| `Runtime.halt` | Bỏ qua normal JVM shutdown | **Không** |

**Exit codes:** `143 = 128+SIGTERM(15)` và `137 = 128+SIGKILL(9)` thường xuất hiện trong Linux shell/container; **137 không tự động chứng minh OOM**, hãy đọc Pod `terminated.reason` và events. Exit 143 không chứng minh mọi request được hoàn tất.

### 2.1. Shutdown hooks không phải durability protocol

Một JVM có thể chạy hooks khi nhận TERM đúng đường xử lý, nhưng không thể chạy khi SIGKILL/OOM/native crash hoặc VM mất nguồn. Hooks cũng có thể treo vì deadlock, network outage hoặc hết grace budget. Do đó **DB transaction, MQ offset, payment idempotency và job checkpoint phải có thiết kế bền vững trước khi termination xảy ra**.

### 2.2. Sơ đồ cơ chế end-to-end

~~~mermaid
flowchart LR
  REQ["Controller/Operator requests stop"] --> CTRL["Kubelet or systemd"]
  CTRL --> ROUTE["Drain Service/ALB routing"]
  CTRL --> SIG["Stop signal to main Java PID"]
  ROUTE -.-> APP["Spring graceful lifecycle"]
  SIG --> APP
  APP --> HTTP["Reject new; complete in-flight HTTP"]
  APP --> JOB["Stop new jobs/messages; checkpoint"]
  HTTP --> CLOSE["Close DB, MQ, Redis, SDK, logging"]
  JOB --> CLOSE
  CLOSE --> DONE["Process exits"]
  CTRL -->|"Grace expired"| KILL["SIGKILL: no further cleanup"]
~~~

Ở ACK, cập nhật routing và container termination là **hai tiến trình song song**. Trên ECS, traffic draining từ ALB/server group phải được thiết kế trước hoặc đi kèm OS shutdown; `systemctl stop` một mình không khiến ALB ngừng gửi request ngay.

## 3. ACK Pod termination flow

### 3.1. Thứ tự Kubernetes công bố

~~~mermaid
sequenceDiagram
  autonumber
  participant O as Deployment controller / operator
  participant K as API server + kubelet
  participant E as EndpointSlice / ALB
  participant P as Container Java PID 1
  O->>K: Delete Pod with grace period
  K->>K: Pod Terminating; timer starts
  par Routing changes
    K->>E: Endpoint terminating, ready=false
    E->>E: Remove backend / drain (async)
  and Container shutdown
    K->>P: Run preStop hook if configured
    Note over P: preStop uses same grace period
    K->>P: TERM / stop signal
    P->>P: Spring context shutdown
    P-->>K: Exit
  end
  alt Still running after grace
    K->>P: SIGKILL
  end
~~~

1. Pod được gắn deletion timestamp, kubelet bắt đầu đếm `terminationGracePeriodSeconds`.
2. `preStop` chạy nếu có hook và grace khác 0; **TERM được gửi sau khi hook kết thúc**.
3. Container runtime gửi stop signal tới **PID 1**. Mặc định thường `SIGTERM`, nhưng image `STOPSIGNAL` hoặc Kubernetes lifecycle stopSignal theo version/feature gate có thể thay đổi.
4. EndpointSlice đánh dấu endpoint terminating với `ready=false` để loại khỏi lưu lượng bình thường; condition `serving` có thể giúp draining clients nâng cao.
5. ALB/Ingress controller cập nhật backend **không tức thì**, nên request vẫn có thể tới Pod đang tắt.
6. Khi hết grace, nếu process còn sống kubelet yêu cầu `SIGKILL`. Kubernetes mô tả **gia hạn nhỏ 2 giây trong trường hợp preStop vẫn chạy khi hết grace**, **không** coi đó là thời gian dự phòng thường lệ.
7. Multi-container Pods không bảo đảm mọi container nhận stop theo thứ tự tùy ý; Kubernetes có sidecar-specific termination semantics theo version.

### 3.2. Vì sao chỉ readiness=false vẫn có 502?

Một ALB backend có thể chưa deregister kịp; existing TCP keep-alive, WebSockets và gRPC HTTP/2 streams có thể tiếp tục sống. Khi JVM đóng listener trước khi ALB hoàn tất cập nhật backend, upstream reset/connection refusal dẫn tới 502/504. Tài liệu ACK hướng dẫn **preStop delay** và **ALB health checks/readiness gates** để giảm race, nhưng không tuyên bố zero errors với mọi failure.

**Đừng giảm readiness và lập tức đóng mọi socket** nếu chưa tính thời gian ALB propagation hoặc response đang xử lý. Ngược lại, không chờ vô hạn để một long-lived stream giữ Pod mãi.

## 4. Tính ngân sách shutdown

Đặt `T_route` = chờ deregistration/propagation, `T_http` = hoàn tất in-flight HTTP, `T_jobs` = jobs/consumers checkpoint, `T_close` = đóng client/pool/exporter, `T_margin` = GC/scheduling/network margin.

Với các bước tuần tự, công thức dự phòng:

\[
T_{\mathrm{grace}} > T_{\mathrm{preStop}} + T_{\mathrm{http}} + T_{\mathrm{jobs}} + T_{\mathrm{close}} + T_{\mathrm{margin}}.
\]

Nếu các bước thực sự **song song**, có thể thay tổng bằng đường găng; nhưng phải **đo** trên staging, không tự đoán. `preStop` dùng **cùng** timer với SIGTERM. `spring.lifecycle.timeout-per-shutdown-phase` là **thời gian tối đa cho từng Spring lifecycle phase**, **không nhất thiết là một đồng hồ tổng**.

| Giai đoạn ví dụ | Budget |
| --- | ---: |
| `preStop` chờ ALB cập nhật | 10s |
| Spring HTTP graceful drain | 25s |
| Worker/consumer finish + checkpoint | 15s |
| Đóng SDK/pool/logging | 5s |
| Safety margin | 10s |
| **Tổng bảo thủ** | **65s** |

Lab có thể chọn `terminationGracePeriodSeconds: 75` để có 10s headroom. **Không** coi 75s là mức khuyến nghị chung: streaming workloads có thể cần tách khỏi deployment, app có nhiều lifecycle phases có thể tốn thêm thời gian, và grace quá dài khiến rollout/node drain chậm. Đo p95/p99 của **route deregistration + app shutdown** trên hạ tầng thật.

## 5. Docker PID 1 và JVM shutdown hooks

### 5.1. Dockerfile đúng: exec-form

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**Không ưu tiên shell-form:**

~~~dockerfile
# /bin/sh -c làm PID 1, có thể không forward SIGTERM tới JVM.
ENTRYPOINT java -jar /app/app.jar
~~~

Docker docs nêu shell-form `ENTRYPOINT` chạy qua `/bin/sh -c` và không tự forward Unix signals. Nếu bắt buộc dùng shell script:

~~~sh
#!/bin/sh
set -eu
# Prepare safe config here. Replace shell so Java receives stop signal.
exec java -jar /app/app.jar
~~~

Nếu cần JVM options, dùng `JAVA_TOOL_OPTIONS` hoặc một script phân tích arguments an toàn, tránh nối raw user input vào shell command. Khi có nhiều child processes, cân nhắc `tini`/`dumb-init` để forward signals và reap zombie processes; kiểm thật PID tree sau build.

### 5.2. Java thuần: hook chỉ để bounded cleanup

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ShutdownDemo {
    private static final AtomicBoolean accepting = new AtomicBoolean(true);
    private static final ExecutorService workers = Executors.newFixedThreadPool(2);

    public static void main(String[] args) throws Exception {
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            accepting.set(false);
            workers.shutdown();
            try {
                if (!workers.awaitTermination(12, TimeUnit.SECONDS)) {
                    // Interrupt is best effort; durable jobs require checkpoints.
                    workers.shutdownNow();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                workers.shutdownNow();
            }
            System.out.println("shutdown hook finished");
        }, "cleanup-hook"));

        // Lab only: block until signal to observe JVM termination.
        new CountDownLatch(1).await();
    }

    public static boolean isAccepting() { return accepting.get(); }
}
~~~

Ví dụ **không** tạo durable queue và **không** đảm bảo `shutdownNow()` sẽ ngừng network I/O hay rollback một write đã commit. Với Spring Boot, ưu tiên lifecycle do framework quản lý (`SmartLifecycle`, `@PreDestroy`), thay vì mỗi bean tạo một JVM hook với thứ tự không dự đoán.

### 5.3. Những lỗi phổ biến với hook

- Hook A chờ hook B nhưng JVM không bảo đảm hook order → **deadlock**.
- Trong hook gọi `System.exit` hoặc blocking HTTP flush không deadline → có thể treo.
- Hook đóng Hikari datasource trước khi worker đang commit → SQL errors.
- PID 1 shell nuốt TERM, JVM không thấy signal → kết thúc bằng SIGKILL.
- Lưu work chỉ trong RAM để “hook flush sau” → SIGKILL/OOM mất work.
- Hook in raw DB password, JWT, PII để debug → vi phạm bảo mật.

### 5.4. Xác nhận PID trong Pod lab

~~~bash
# Read-only diagnostics; requires a shell/ps in the image.
kubectl exec -n learning-lab deploy/enrollment-lab -- ps -o pid,ppid,comm,args -p 1
~~~

Nếu distroless/minimal image không có `ps`, dùng ephemeral debug container hoặc kiểm image metadata theo quyền được duyệt. **Không cài tools trực tiếp vào production image chỉ để chạy lệnh này.**

## 6. Spring Boot graceful shutdown: HTTP, context và timeout

### 6.1. Cấu hình tường minh cho Spring Boot 3.x

~~~yaml
# application.yml — Spring Boot 3.x, servlet hoặc reactive app.
server:
  port: 8080
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 25s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,metrics
~~~

**Cần hiểu đúng version:** Spring Boot **3.5** documentation nói graceful shutdown **bật mặc định** cho embedded Tomcat, Jetty, Reactor Netty, Undertow; Spring Boot **3.3** documentation cần `server.shutdown=graceful`. Cấu hình explicit không gây nhầm khi dự án chuyển dòng. Spring graceful shutdown diễn ra trong **ApplicationContext close**, ở phase đầu của việc dừng `SmartLifecycle` beans; web server ngừng chấp nhận work mới theo implementation và chờ những in-flight requests trong thời hạn.

- **Tomcat, Jetty, Reactor Netty** thường ngừng chấp nhận new requests ở network layer.
- **Undertow** có thể tiếp nhận connections mới nhưng trả **503** trong grace period theo tài liệu Spring.
- **HTTP keep-alive/HTTP2 streams** có hành vi cụ thể phụ thuộc server/proxy.
- `timeout-per-shutdown-phase` không bảo đảm toàn bộ JVM thoát trong một số giây khi có nhiều phases, bean destroy blocking hoặc hook khác.
- Khi IDE dừng program, công cụ có thể force kill thay vì gửi TERM, không nên dùng nút Stop IDE làm bài kiểm graceful SIGTERM chuẩn.

### 6.2. Spring Boot readiness/liveness states

Theo Actuator 3.5, khi ứng dụng graceful shutdown, `ReadinessState` được đổi sang **`REFUSING_TRAFFIC`**, còn liveness có thể vẫn `CORRECT` trong lúc process đang hoàn tất requests. Điều này đúng về ý nghĩa:

| Thời điểm | Readiness | Liveness | Router nên làm gì? |
| --- | --- | --- | --- |
| App đang startup | `REFUSING_TRAFFIC` | Có thể `BROKEN` cho đến startup hoàn tất | Đừng route đến trước ready |
| App đã sẵn sàng | `ACCEPTING_TRAFFIC` | `CORRECT` | Cho nhận requests |
| App đang graceful shutdown | `REFUSING_TRAFFIC` | Thường vẫn `CORRECT` | Loại backend khỏi traffic mới, giữ in-flight |
| App đã dừng | Không còn HTTP endpoint | Không còn process | Kubelet xử lý trạng thái container |

**Không tạo liveness probe kiểm RDS, OSS hay ApsaraMQ mỗi 5 giây:** dependency outage có thể làm Kubernetes restart toàn bộ pods và gây cascading failure. Readiness có thể phụ thuộc những dependency thật sự bắt buộc, nhưng cần kiểm thời gian phục hồi, degraded modes và tránh readiness flapping.

### 6.3. `@PreDestroy` không thay thế web graceful drain

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public final class LocalMetricsCleanup {
    @PreDestroy
    public void stop() {
        // Shutdown of a local in-memory component only.
        // Keep this operation bounded and idempotent.
        System.out.println("Local metrics component is closing");
    }
}
~~~

`@PreDestroy` chạy trong vòng đời Spring bean destruction, **không phải signal handler trực tiếp**. Nó phù hợp đóng resource đơn giản, nhưng:

- Không đảm bảo thứ tự với các shutdown hooks tự đăng ký ngoài Spring.
- Không nên ở đây flush MQ hàng triệu messages, gọi REST API chờ vô hạn hoặc bắt đầu DB transaction dài.
- Trong thời gian destroy, một số dependencies có thể đã ngừng nhận công việc; cần thiết kế **thứ tự qua lifecycle**.
- Nếu ứng dụng bị `SIGKILL`/OOM, `@PreDestroy` không chạy.
- Đừng gọi `System.exit(0)` trong bean destructor hoặc đo thành công chỉ từ log “closing”.

### 6.4. `SmartLifecycle` khi cần kiểm soát worker intake

`SmartLifecycle` cho phép một bean **stop và thông báo hoàn thành bằng callback**, có phase để quyết định thứ tự các lifecycle beans. Trong Spring Framework, **phase lớn hơn thường stop trước phase nhỏ hơn**; cần xác minh phase của web server, Kafka/MQ listeners, task executor và các beans đang dùng.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

@Component
public final class BackgroundJobLifecycle implements SmartLifecycle {
    private final AtomicBoolean running = new AtomicBoolean(false);
    private final ExecutorService workerPool = Executors.newFixedThreadPool(2);

    @Override
    public void start() {
        running.set(true);
    }

    public void submit(Runnable job) {
        if (!running.get()) {
            throw new RejectedExecutionException("worker is draining");
        }
        workerPool.execute(job); // Queue must be bounded in production.
    }

    @Override
    public void stop(Runnable callback) {
        running.set(false);       // Stop accepting new jobs first.
        workerPool.shutdown();    // Allow queued/in-flight jobs to finish.
        try {
            if (!workerPool.awaitTermination(15, TimeUnit.SECONDS)) {
                // Need durable checkpoints/dedupe before interrupting work.
                workerPool.shutdownNow();
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            workerPool.shutdownNow();
        } finally {
            callback.run();       // REQUIRED: notify lifecycle processor.
        }
    }

    @Override
    public void stop() {
        stop(() -> { });
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public int getPhase() {
        return 100; // Example only; inspect real dependent beans/phases.
    }
}
~~~

**Đây là skeleton**, không phải production queue: `Executors.newFixedThreadPool` có **unbounded queue**, không thích hợp nhận khối lượng không kiểm soát. Production dùng bounded `ThreadPoolExecutor`, rejection policy, durable message broker và metrics. `shutdownNow()` chỉ yêu cầu ngắt, không đảm bảo kill JDBC/MQ transaction; để dữ liệu an toàn phải có **checkpoint/idempotency**. Callback cần được gọi **đúng một lần** kể cả khi cleanup lỗi; nếu không, Spring phase có thể đợi tới timeout. Một bean `SmartLifecycle` nên không chặn lâu hơn **budget đã định**; có thể dùng asynchronous stop callback với bounded deadline nếu phù hợp.

**Lưu ý:** `getPhase()=100` là giá trị minh họa, **không thể bảo đảm order với embedded server/containers trong mọi Spring Boot version**. Test thực tế thứ tự `server stops accepting → workers stop leasing → workers finish → resources close` bằng logs/traces trước production.

### 6.5. `ThreadPoolTaskExecutor` và scheduler shutdown

Nếu Spring đang quản lý `ThreadPoolTaskExecutor`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class WorkerExecutorConfig {
    @Bean
    ThreadPoolTaskExecutor businessExecutor() {
        ThreadPoolTaskExecutor exec = new ThreadPoolTaskExecutor();
        exec.setCorePoolSize(2);
        exec.setMaxPoolSize(4);
        exec.setQueueCapacity(64); // Bounded, avoid memory growth.
        exec.setThreadNamePrefix("enroll-work-");
        exec.setWaitForTasksToCompleteOnShutdown(true);
        exec.setAwaitTerminationSeconds(15);
        return exec;
    }
}
~~~

`setWaitForTasksToCompleteOnShutdown(true)` cho phép executor tiếp tục xử lý queued/in-flight tasks trong shutdown theo semantics Spring; **không phù hợp** khi task cần một bean đã bị destroy hoặc công việc phải chuyển sang consumer khác. Spring versions có lifecycle integration khác nhau, nên đo shutdown ordering. Với scheduled tasks, ngừng **tạo tasks mới** trước khi đợi running tasks; **không coi `@Scheduled` là distributed singleton job** khi nhiều ACK pods cùng chạy.

### 6.6. `ContextClosedEvent` và SmartLifecycle dùng khác nhau

`ContextClosedEvent` thích hợp ghi event “context bắt đầu đóng”, còn `SmartLifecycle.stop(Runnable)` thích hợp coordination khi cần **chờ dừng một worker**. `@PreDestroy` phù hợp đóng local resource sau đó. Một application nên có **một shutdown coordinator** cho các component có quan hệ phụ thuộc phức tạp, tránh 10 beans tự chạy hooks không đồng bộ rồi tranh nhau đóng datasource.

## 7. Thứ tự đóng tài nguyên: giữ dependencies đến cuối

### 7.1. Trật tự an toàn có điều kiện

~~~mermaid
flowchart TD
  TERM["Termination request"] --> ROUTE["Stop new routing/work intake"]
  ROUTE --> HTTP["Drain HTTP/gRPC/WebSocket"]
  ROUTE --> CON["Pause/stop new MQ polls and schedulers"]
  HTTP --> INFLIGHT["Finish or checkpoint in-flight business operations"]
  CON --> INFLIGHT
  INFLIGHT --> MQ["Commit/ACK durable work; flush bounded outbox producer"]
  MQ --> OUT["Close MQ producers/consumers and outbound HTTP SDK clients"]
  OUT --> DATA["Close Redis/RDS pools after no more business work"]
  DATA --> LOG["Flush telemetry/logs with short deadline"]
  LOG --> EXIT["Process exits"]
~~~

**Đây là dependency ordering mục tiêu**, không phải một universal sequence. Nếu MQ publisher cần database để load outbox pending, **không đóng RDS trước khi publisher đã stop/checkpoint**. Nếu DB shutdown cần metrics/exporter, giữ exporter tới sau khi DB close. Các Spring beans có phase khác nhau; kiểm việc đóng thực tế.

### 7.2. Bảng theo loại resource

| Resource | Trước dừng | Khi dừng | Cần bảo đảm |
| --- | --- | --- | --- |
| **HTTP/Tomcat/Netty** | In-flight counter/timeout | Reject new, drain active requests | Không reset request sau DB commit mà thiếu idempotency |
| **ExecutorService/TaskExecutor** | Bounded queue, task IDs | Stop submit, await bounded, checkpoint | Không mất job chỉ tồn tại trong RAM |
| **`@Scheduled`/Quartz** | Ownership, leader lock | Stop new triggers, finish/checkpoint | Không duplicate jobs trên pods khác |
| **Spring Kafka/ApsaraMQ consumers** | Durable broker, inbox/offset strategy | Stop poll/lease, finish message, ACK/commit sau DB TX | At-least-once redelivery không tạo duplicate |
| **MQ producers** | Stable event IDs, transactional outbox | Flush/bounded close nếu SDK hỗ trợ | Broker ACK lost vẫn phải dedupe |
| **HikariCP/RDS** | DB TX timeout, unique constraints | Sau in-flight business DB writes, close pool | Không tin rằng closing connection chứng minh rollback một COMMIT unknown |
| **Tair/Redis** | Cache vs durable semantics rõ | Stop users, close client/event loop theo SDK | Lock/lease TTL và fencing nếu có |
| **OSS/Alibaba OpenAPI SDK Java** | Track pending uploads/calls | Await/cancel within budget, close when API hỗ trợ | Unknown outcome của mutating APIs; không log tokens |
| **WebClient/Apache HttpClient** | Reuse shared connection pools | Stop new outbound calls; close owned transport | Không đóng shared Reactor resources sớm |
| **Logs/traces (SLS/Otel)** | Bounded exporter buffers | Flush với deadline ngắn | Không giữ process vô hạn vì log endpoint outage |
| **Temporary files** | Atomic write/rename/checkpoint | Delete safe scratch only | Không xóa dữ liệu chưa upload hoặc shared mounted files |

### 7.3. Không giả định `close()` có cùng tên trên mọi SDK

- `HikariDataSource` có `close()`; nếu do Spring Boot tạo bean, để **Spring Context đóng**, không gọi bằng một custom SIGTERM hook ở thời điểm bất kỳ.
- Redis client (Lettuce/Jedis, Tair SDK) có lifecycle khác nhau; kiểm ai sở hữu connection factory và khi nào shutdown.
- OSS SDK Java đời khác có `shutdown()`/`close()` khác nhau; Alibaba Cloud OpenAPI generated clients cũng khác API transport. **Không tự phát minh `ossClient.close()` trên một SDK chưa kiểm version**.
- Reactor Netty shared `HttpResources` có thể được nhiều apps/beans dùng; không dispose global resources khi một component nhỏ dừng.
- Kafka/Apache RocketMQ consumers có `shutdown/close` theo client/version và ACK semantics; **không coi “consumer.close() trả về” nghĩa là mọi business side effects exactly once**.
- Tracing/log exporters có thể drop buffered spans nếu vượt deadline; cần signal và metrics cho `flush_success/flush_timeout`.

### 7.4. RDS transaction và ngữ nghĩa retry

Giả sử `POST /orders` ghi một đơn và transaction **commit trước khi Pod nhận SIGKILL** nhưng HTTP response chưa trả. Client có thể retry ở Pod mới:

- Bắt buộc có **stable `Idempotency-Key`**, scope theo tenant đã xác thực và unique constraint ở RDS.
- Retry lấy **cùng business key**, tra authoritative row/operation status; không tạo ID mới cho lần cùng ý định.
- Không chuyển uncommitted JDBC transaction sang Pod mới; connection chết thì context cũ không thể tiếp tục.
- Nếu dùng transactional outbox, ghi `orders` và `outbox` trong **cùng DB transaction**, dispatcher khác có thể phát event về sau.
- Consumer có durable inbox/`processed_events` unique key để xử lý duplicate broker deliveries.
- Payment bên ngoài cần provider idempotency/ledger; `@Transactional` hoặc JVM shutdown hook không rollback charge.

## 8. HTTP keep-alive, WebSocket, SSE và gRPC khi drain

### 8.1. HTTP thông thường

Một Spring Boot app có:

- **Request đã nhận**: cố hoàn tất trong grace budget, trả response thực.
- **Request mới tới Pod đã bắt đầu shutdown**: server/gateway có thể reject hoặc reset theo server implementation; clients cần retry idempotent request khi hợp lệ.
- **HTTP keep-alive**: connection cũ không nhất thiết có thể dùng để tạo request mới sau shutdown; ALB may keep/drain existing connections theo annotation.
- **Streaming response/large downloads**: thời gian tới last byte có thể vượt grace; dùng OSS presigned URL, object storage hoặc download resume khi hợp contract.
- **Upload**: staging multipart/data integrity và idempotent completion, không lưu duy nhất vào ephemeral Pod filesystem.

Để giảm 502/504 phải đo cả **ALB backend de-registration latency** và **application remaining in-flight work**, chứ không chỉ tăng `terminationGracePeriodSeconds`.

### 8.2. WebSocket

Với các connections dài hàng giờ, **không chờ tất cả tự kết thúc** trong 75 giây. Khi shutdown đã bắt đầu:

1. Đánh dấu connection/server là draining và không nhận phiên mới.
2. Gửi message ứng dụng yêu cầu reconnect với retry jitter nếu protocol cho phép.
3. Dùng WebSocket close code **1001 (Going Away)** khi phù hợp.
4. Giữ session/resume token hoặc event sequence durable; không tin client đã nhận last message nếu ACK chưa có.
5. Đợi một **short bounded window**, đóng sessions còn lại, để client reconnect Pod mới.
6. Không ghi token/session secret vào logs.

### 8.3. Server-Sent Events/long polling

SSE/long poll có thể giữ request mở lâu. Khi drain, trả **event/heartbeat cuối có ý nghĩa**, đóng stream có kiểm soát, client dùng `Last-Event-ID` hoặc application cursor để tiếp tục nếu API hỗ trợ. Nếu không có event replay/sequence store, reconnect có thể mất hoặc lặp dữ liệu; timeout dài hơn không giải quyết consistency.

### 8.4. gRPC/HTTP2

gRPC server/client cần **graceful stop** phù hợp implementation, ví dụ gửi **GOAWAY** và ngăn new streams trong lúc in-flight RPCs hoàn tất, sau đó deadline/force stop nếu quá hạn. Không coi một TCP connection đang mở là “không còn request mới”: HTTP/2 multiplexing có thể cho nhiều streams đồng thời. **Không force-cancel transaction RPC đã commit nếu client chưa biết outcome**; idempotency vẫn quan trọng.

### 8.5. Background work khởi phát từ HTTP

Sai: trả `202 Accepted` rồi lưu job **chỉ trong local ExecutorService memory**. Nếu Pod nhận SIGTERM/SIGKILL trước khi job hoàn tất, người dùng tin hệ thống đã nhận job nhưng nó mất vĩnh viễn.

Đúng: **ghi durable job/outbox vào RDS/ApsaraMQ trước khi trả 202**, worker lấy job với lease/ack hợp lệ. Termination chỉ dừng leasing, finish/checkpoint current item; Pod khác nhận redelivery và xử lý idempotently.

## 9. ApsaraMQ/Kafka/Redis jobs: dừng nhận mới, bảo toàn in-flight

### 9.1. Thứ tự cho một consumer nghiệp vụ

~~~mermaid
sequenceDiagram
  participant B as ApsaraMQ / Kafka
  participant C as Java consumer Pod
  participant DB as RDS MySQL
  participant N as New consumer Pod
  B->>C: Deliver event_id E
  C->>DB: Begin TX; dedupe E; update entitlement
  Note over C: SIGTERM / draining: stop new polls
  alt DB commits before grace ends
    DB-->>C: COMMIT
    C->>B: ACK/commit offset
  else Pod killed before ACK
    B-->>N: Redeliver E after lease/offset recovery
    N->>DB: Dedupe E and finish once
    N->>B: ACK after durable result
  end
~~~

**Không ACK message ngay khi poll nhận** nếu business action còn chưa commit; cũng không chờ một external API vô hạn trong `preStop`. Với Kafka consumer groups, partition reassignment/rebalance có thể xảy ra khi Pod dừng; với RocketMQ và các ApsaraMQ models, ACK/visibility timeout semantics khác nhau theo client/version.

### 9.2. Spring Kafka containers và async listeners

Spring Kafka có `shutdownTimeout` (docs hiện hành mô tả mặc định thường **10.000ms**) và `stopImmediate` để điều khiển stop behavior. Với **asynchronous listener results**, một số Spring Kafka versions có hỗ trợ `awaitAsyncResultsOnStop` để chờ in-flight results (ví dụ tài liệu 4.2); **không bật property này trên bản Spring Kafka cũ khi chưa có API**.

Nếu ngắt sau khi xử lý DB xong nhưng trước khi commit Kafka offset, record được phát lại: **consumer phải idempotent**. Nếu commit offset trước DB result, có thể mất business update. Nếu broker/DB failover đồng thời, dùng retry/DLQ/reconciliation, đừng coi shutdown hook đảm bảo exactly-once trên nhiều hệ độc lập.

### 9.3. ApsaraMQ for RocketMQ

Với RocketMQ client, kiểm message consumption mode (push/simple/pull), **invisible duration**, ACK và retry/DLQ. Khi dừng:

- Ngừng nhận/lease messages mới trước khi đóng client.
- Bảo đảm xử lý mỗi message có **event ID/business key unique**.
- Ghi DB effect bền vững rồi mới ACK theo SDK contract.
- Nếu SDK không ACK kịp, **chấp nhận redelivery**; không xóa message/DLQ để che duplicates.
- Đóng SDK theo đúng version; không giả định Spring Kafka `shutdownTimeout` điều khiển RocketMQ client.
- Không mở một consumer mới trong shutdown hook để “xử lý nốt queue”.

### 9.4. Scheduler, distributed leases và locks

Một `@Scheduled` job chạy trên nhiều Pods có thể chạy trùng sau rollout. Dùng **leader election, DB unique job key, lease với TTL/fencing token hoặc Quartz cluster** tùy workload. Khi SIGTERM:

1. Ngừng tạo/lấy job mới.
2. Hoàn tất hoặc ghi checkpoint có transaction.
3. Release lease nếu an toàn; nếu crash thì lease **tự hết hạn** để pod khác takeover.
4. Fencing/version guards ngăn worker cũ hoàn tất muộn đè kết quả worker mới.
5. Không xóa distributed lock không thuộc job hoặc không còn quyền sở hữu (stale owner).

### 9.5. Redis/Tair không phải durable queue mặc định

Nếu job IDs/offsets chỉ ở local memory hoặc Redis cache eviction-prone keys mà không có persistence/durability contract, shutdown clean vẫn không đủ để bảo đảm công việc đã nhận không mất. Dùng ApsaraMQ, RDS outbox, OSS checkpoint hoặc cơ chế lưu bền được chứng minh. **Đừng coi close Redis connection = dữ liệu job đã an toàn**.

## 10. ACK Deployment: cấu hình Pod termination và rolling update

### 10.1. Manifest mẫu cho Spring Boot lab

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: enrollment-lab
  namespace: learning-lab
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: enrollment-lab
  template:
    metadata:
      labels:
        app: enrollment-lab
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: enrollment
          image: registry.example.invalid/learning/enrollment:lab-1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1000m"
              memory: "1Gi"
          lifecycle:
            preStop:
              exec:
                command:
                  - /bin/sh
                  - -c
                  - "sleep 10"
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: enrollment-lab
  namespace: learning-lab
spec:
  selector:
    app: enrollment-lab
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Đây là manifest mẫu, không triển khai trực tiếp:** image hostname `registry.example.invalid` là placeholder không tồn tại. Trước khi áp lab, phải thay bằng image đã build/scan, namespace có sẵn, role/Secrets/cấu hình RDS riêng và policy cần thiết. `/actuator/health/liveness`/`readiness` yêu cầu Actuator/probes được bật, server port và management port phù hợp. Nếu dùng distroless image **không có `/bin/sh`**, `preStop.exec sleep` sẽ thất bại; dùng Kubernetes `preStop.sleep` nếu ACK/K8s version có hỗ trợ hoặc một helper được phép trong image, **không cài shell vào production image chỉ để sleep**.

### 10.2. Giải thích các lựa chọn

| Trường | Giá trị lab | Tác dụng và đánh đổi |
| --- | --- | --- |
| `replicas: 3` | 3 | Có backend khác khi 1 Pod Terminating; không bảo đảm HA nếu đều cùng node/AZ |
| `maxUnavailable: 0` | 0 | RollingUpdate không chủ động làm giảm số available pods xuống dưới desired count |
| `maxSurge: 1` | 1 | Cho 1 Pod bổ sung lúc rollout, cần node capacity/quota |
| `minReadySeconds: 5` | 5s | Đảm bảo Pod mới ready liên tục một khoảng trước khi coi available |
| `preStop sleep 10` | 10s | Cho ALB backend deregistration bắt kịp Pod deletion |
| `terminationGracePeriodSeconds: 75` | 75s | Bao gồm preStop + Spring graceful + jobs + cleanup |
| `startupProbe` | Bật | Tránh liveness giết app lúc startup/warm-up |
| `readinessProbe` | Bật | Pod chưa sẵn sàng không nhận Service traffic |
| `livenessProbe` | Bật | Chỉ phát hiện process deadlock/hỏng nội bộ, tránh external dependency restart storm |

**RollingUpdate không có nghĩa zero downtime mặc định**: backend readiness cần đồng nhất với ALB health check; node placement/capacity phải có room cho surge; connection drain/proxy propagation vẫn có race. Một **PodDisruptionBudget** có thể bảo vệ **voluntary evictions** như `kubectl drain`, nhưng **không thay thế cấu hình Deployment RollingUpdate**.

### 10.3. `preStop` pattern A: sleep trước SIGTERM

Tài liệu Alibaba ACK về ALB Ingress minh họa:

~~~yaml
lifecycle:
  preStop:
    exec:
      command: ["/bin/sh", "-c", "sleep 10"]
terminationGracePeriodSeconds: 75
~~~

Trong 10 giây đó, JVM chưa nhận SIGTERM do lifecycle; app **vẫn có thể phục vụ traffic đã được ALB route** trong khi controller đang deregister backend. Sau sleep, kubelet gửi TERM, Spring Boot bắt đầu graceful shutdown.

**Trade-off:** producer/consumer background có thể vẫn lấy công việc mới trong sleep, làm thời gian close khó dự đoán. Nếu cần dừng worker intake sớm, cân nhắc pattern B.

### 10.4. `preStop` pattern B: nội bộ đánh dấu draining trước khi sleep

Một chiến lược nâng cao:

1. `preStop` gọi một **internal loopback-only endpoint** hoặc chạm vào shared app state `draining=true`.
2. Endpoint đó ngừng **MQ leasing/scheduled work** và admission của **new long-running jobs**, nhưng **giữ in-flight requests/DB/HTTP server** hoạt động đủ lâu.
3. Sleep/chờ một khoảng ALB deregistration phù hợp, rồi kubelet gửi SIGTERM để Spring đóng context.
4. Endpoint drain phải **không public**, có auth/network restrictions, idempotent, và **không** trigger `System.exit` trước khi router hoàn tất.
5. Image có thể không có curl/wget; dùng exec binary/hook hỗ trợ ở image, không lộ Bearer token trong Pod spec.
6. Khi app đã đang draining hoặc hook được gọi lại, thao tác phải có **idempotency**.

**Cảnh báo:** nếu internal drain lập tức trả 503 cho tất cả HTTP requests **trước** khi ALB deregister xong, sẽ tạo 503 thay vì 502. Thiết kế phân biệt **new job intake** và **requests đã được ALB gửi/được server chấp nhận**; thử timing thực tế.

### 10.5. Grace period không chờ ALB toàn bộ timeout

Trong ACK, `terminationGracePeriodSeconds` chủ yếu điều khiển **Pod lifecycle**, còn ALB connection draining giữ **backend connections** theo setting riêng. Nếu ALB drain timeout 90s nhưng Pod grace 30s, ALB **không thể bảo đảm Pod còn sống 90s**. Ngược lại, grace 75s không buộc ALB stop sending new traffic nhanh hơn. Cần thiết kế **liên kết** hai cấu hình bằng telemetry.

### 10.6. Scaling down và node drain

- **Deployment scale-down** khiến Pod Terminating với grace giống rollout.
- **HPA scale-down** có thể xảy ra trong giờ thấp tải nhưng một request/video upload vẫn dài.
- **Node drain** gây voluntary evictions theo policies và PDB; không tắt ECS worker node trước khi Kubernetes đã di chuyển/dừng workloads đúng.
- **Node failure/OOM** không đảm bảo preStop/TERM; mọi durable operation vẫn phải chịu crash.
- **TerminationGracePeriodSeconds quá dài** có thể làm node maintenance/rollout treo lâu và giữ old versions cùng chạy lâu hơn.
- Khi nhiều pods cùng Terminating, kiểm **remaining available replicas** và capacity, đừng giả định PDB xử lý mọi loại disruption.

## 11. ACK ALB Ingress: backend deregistration và connection draining

### 11.1. Cấu hình Ingress mẫu

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: enrollment-lab
  namespace: learning-lab
  annotations:
    alb.ingress.kubernetes.io/connection-drain-enabled: "true"
    alb.ingress.kubernetes.io/connection-drain-timeout: "20"
spec:
  ingressClassName: alb
  rules:
    - host: enrollment-lab.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: enrollment-lab
                port:
                  number: 80
~~~

**Đây là ví dụ minh họa**, không phải Ingress sẵn sàng triển khai. Cần ALB Ingress controller, ALB instance/domain/TLS/health-check/RAM permissions đã được cấu hình đúng; hostname `example.invalid` là placeholder. Annotation `connection-drain-timeout` kiểm tra lại **version/controller/Region**; tài liệu ACK năm 2026 có mô tả `alb.ingress.kubernetes.io/connection-drain-enabled` và `-timeout`. Giá trị 20 giây là lab; **không hứa ALB đã hoàn tất drain trước khi Pod exit**.

### 11.2. Ba thời gian không được nhầm

| Timer | Chủ sở hữu | Điều khiển |
| --- | --- | --- |
| `preStop` sleep | kubelet/container | Chờ trước khi gửi TERM, góp phần cho deregistration |
| `terminationGracePeriodSeconds` | Kubernetes/kubelet | Thời gian tối đa Pod được graceful stop trước force kill |
| ALB `connection-drain-timeout` | Alibaba Cloud ALB | Thời gian cho existing backend connections được drain theo feature |
| Spring `timeout-per-shutdown-phase` | Spring LifecycleProcessor | Ngân sách riêng của từng lifecycle phase |

**Các timer không đồng nhất, không cộng theo kiểu “Kubernetes 75 + ALB 20” để bảo đảm process sống 95 giây.** Endpoint `ready=false` thường giúp ngừng traffic mới, nhưng ALB update có độ trễ. ALB connection draining không thay thế servlet/webserver drain; Spring graceful shutdown không thay thế ALB routing changes.

### 11.3. Readiness gate và ALB health checks

Tài liệu **ACK ALB Ingress high availability best practices** khuyến nghị:

- Cấu hình **readinessProbe** của Pod với endpoint phù hợp.
- Đảm bảo **ALB health checks** phản ánh đúng backend và port/path; health check của ALB không phải cùng một cơ chế với kubelet.
- Dùng **readinessGate** nếu ALB controller/feature và workload topology có hỗ trợ, để Pod được coi ready sau khi load balancer đã sẵn sàng nhận traffic.
- **preStop** cho backend deregistration và drain.
- Kiểm rollout logic trên **cluster thật**; tên readinessGate condition/annotation có thể khác theo controller version.
- Tránh liveness gọi RDS để không làm toàn bộ Pod restart vì một sự cố dependency.

### 11.4. Lỗi 502/504 thường xuất hiện khi nào?

- 502: ALB gửi request đến backend đã đóng/connection reset trong khoảng Pod termination ↔ backend deregistration.
- 504: Request đã in-flight nhưng không hoàn tất trước route/proxy/application timeout, đôi khi side effect đã commit.
- 503: App hoặc ALB chủ động từ chối do draining/unhealthy/no healthy backend.
- Client reconnect từ WebSocket/gRPC có thể bị reset; cần logic retry/resume.
- **Không tự gộp mọi 5xx thành SIGTERM lỗi**: có thể network, RDS timeout, SSL, health check hoặc rollout bad version.

Quan sát **ALB access logs + controller logs + Pod `Terminating` timestamp + JVM shutdown start/end** để xác định race, không chỉ dùng HTTP status code.

### 11.5. Điều kiện giảm downtime nhưng không thể hứa 0 lỗi

- Có ít nhất một **healthy ready backend** khác trong lúc pod cũ terminate.
- New pods pass startup/readiness và ALB health check **trước** khi old pods bị loại.
- Controller cập nhật server group trong khoảng preStop/sleep.
- Server có đủ grace để hoàn tất request đã được chấp nhận.
- Caller có **idempotent retries/operation lookup** khi response bị mất.
- Không có node/network crash ngoài normal termination path.

Ngay cả khi tất cả đạt, **forced deletion, host OOM hoặc network partition** vẫn có thể gây lỗi. Vì vậy đặt **SLO/alert** thay vì tuyên bố tuyệt đối “zero downtime”.

## 12. ECS instance và systemd: SIGTERM trước khi Stop/Restart

### 12.1. ECS Stop thường khác Force Stop

Tài liệu **Elastic Compute Service: Stop an instance** mô tả:

- **Stop** thông thường yêu cầu OS dừng services và shutdown theo đường bình thường.
- **Force Stop** tắt nguồn ngay (tương đương rút dây điện), có thể gây mất dữ liệu chưa flush.
- Instance ở **Stopping** có thể mất thời gian do OS services chưa kết thúc; tài liệu nêu có thể bị force restart sau khoảng 10–20 phút khi shutdown bị treo.
- Billing khi Stop tùy **subscription/pay-as-you-go/standard/economical mode**, không phải mọi Stop đều miễn phí.
- **Spot instance** có rủi ro bị reclaim/không restart được, không thể dựa vào Shutdown Hooks như bảo đảm duy nhất.

**Kết luận:** nếu application cần drain traffic trước khi ECS dừng, phải có workflow ở tầng **ALB/server group/registry** trước bước Stop, không chỉ dựa vào OS shutdown.

### 12.2. systemd service unit mẫu

~~~ini
[Unit]
Description=Learning enrollment Spring Boot service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=learning
Group=learning
WorkingDirectory=/opt/learning
EnvironmentFile=/etc/learning/enrollment.env
ExecStart=/usr/bin/java -jar /opt/learning/enrollment-service.jar
KillSignal=SIGTERM
KillMode=control-group
TimeoutStopSec=75s
Restart=on-failure
RestartSec=5s
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

**Đây là systemd unit ví dụ**, cần tạo `learning` user, thư mục/JAR/env permissions và theo dõi OS version. `ExecStart` gọi `java` trực tiếp, không qua `sh -c` không forward signal. Với systemd, nếu không có `ExecStop`, mặc định manager sẽ gửi `SIGTERM` (hoặc `KillSignal`) khi stop rồi chờ `TimeoutStopSec` trước khi cưỡng chế kết thúc. Nếu `ExecStop` được thêm, xem đặc biệt **nó có thể tiêu thụ shutdown budget**; đừng viết một ExecStop chặn vô hạn khiến systemd kill JVM trước khi Spring graceful cleanup.

`SuccessExitStatus=143` là ví dụ cho các môi trường trả exit 143 khi signal; không bắt buộc nếu systemd đã xem SIGTERM là clean termination. `Restart=on-failure` không nhất thiết restart sau administrative stop. Trên ECS, shutdown toàn OS có thời hạn khác với `TimeoutStopSec` của một unit; không coi 75s là cam kết của toàn instance.

### 12.3. Quy trình trước khi dừng ECS application node

1. Xác định ECS instance **không phải shared ACK worker node**; nếu là ACK node, dùng Kubernetes cordon/drain workflow được duyệt.
2. Xác nhận ALB/SLB server group còn **healthy backend khác**.
3. **Deregister/drain node** theo ALB/CLB/server registry và đợi đúng routing propagation.
4. Dừng tạo/schedule new jobs; đảm bảo leader/lease failover sang node khác.
5. Gửi `systemctl stop` cho service qua change procedure hoặc dùng **ECS Stop thông thường** sau pre-drain nếu hợp vận hành.
6. Theo dõi `journalctl`, app shutdown logs, RDS/MQ inflight, thread count.
7. Khi process đã exit, xác nhận no incomplete business effects và broker redelivery hoạt động.
8. Dừng ECS instance theo change plan; **không dùng Force Stop để rút ngắn lab**.
9. Xác nhận instance billing/stop mode/ephemeral data, không tưởng Stop = Release.
10. Khởi động thay thế/rollback, re-register healthy backend sau startup/readiness.

### 12.4. systemd và Pod khác nhau ở đâu?

| Khía cạnh | ECS/systemd | ACK Pod |
| --- | --- | --- |
| Cấp tín hiệu | systemd stop service/OS shutdown | kubelet/container runtime |
| Deadline chính | `TimeoutStopSec` + OS shutdown time | `terminationGracePeriodSeconds` |
| Route draining | Phải tự phối hợp ALB/registry | EndpointSlice/controller có cơ chế riêng nhưng async |
| Graceful Spring | Cùng JVM `SIGTERM`/context lifecycle | Cùng JVM `SIGTERM`/context lifecycle |
| Forced termination | Force Stop/host failure | SIGKILL/force delete/OOM |
| Process management | systemd main PID/cgroups | Container PID 1/image entrypoint |
| Recovery | systemd restart/ASG replacement | ReplicaSet/Deployment reschedule |
| Business durability | RDS/MQ/outbox/idempotency | RDS/MQ/outbox/idempotency |

**Không chuyển nguyên `preStop` YAML sang systemd hoặc `TimeoutStopSec` sang Pod spec**; cần hiểu đúng controller của mỗi môi trường.

## 13. Tránh mất dữ liệu khi JVM bị kill giữa operation

### 13.1. Bốn failure windows của `POST /enrollments`

| Mốc SIGTERM/SIGKILL | DB/MQ state | Rủi ro | Hàng rào |
| --- | --- | --- | --- |
| Trước khi nhận request | Chưa có work | Client nhận lỗi và retry | Route healthy pod khác |
| Sau khi nhận, trước RDS commit | Transaction có thể rollback nếu session chết | Partial business attempt | DB local TX/unique key |
| Sau RDS commit, trước HTTP response | Business row đã commit | Caller thấy timeout rồi retry duplicate | Stable idempotency key/status query |
| Sau DB commit, trước MQ publish | Order row có nhưng event chưa phát | Mất enrollment event | Transactional outbox |
| Sau MQ processing, trước broker ACK | DB effect đã commit | Broker redelivery gây duplicate | Inbox/dedupe/event ID |
| Sau external PSP charge, trước DB status update | Payment đã xảy ra | Double charge nếu retry mới | Provider idempotency/ledger/reconciliation |

### 13.2. Schema tối giản dùng trong bài thực hành

~~~sql
-- Dành cho RDS MySQL LAB được phê duyệt.
CREATE TABLE enrollment_jobs (
  job_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  status VARCHAR(24) NOT NULL,
  requested_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  UNIQUE KEY uq_job_attempt (tenant_id, idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
  event_id VARCHAR(128) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(64) NOT NULL,
  type VARCHAR(64) NOT NULL,
  payload JSON NOT NULL,
  state VARCHAR(16) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  KEY ix_outbox_pending (state, created_at)
) ENGINE=InnoDB;
~~~

Trong transaction local, ghi `enrollment_jobs` và `event_outbox` cùng commit; dispatcher phát event sau đó. Broker có thể deliver **at least once**, cần consumer durable processed-event table và dedupe. Không cần cố “flush tất cả outbox trong preStop” trước khi Pod được phép exit; worker mới có thể tiếp tục. **Không lưu job IDs duy nhất trong RAM rồi đợi hook lưu lại khi chết**.

### 13.3. Unknown outcome không giải bằng thêm thời gian

Nếu RDS đã commit nhưng HTTP response mất do Pod bị SIGKILL, client có thể tạo request mới sau 10 giây, 1 phút hoặc ngày hôm sau. Dù grace là **30 hay 300 giây**, vẫn cần idempotency key và endpoint tra state. Việc tăng grace chỉ giảm xác suất mất response ở shutdown bình thường, **không loại bỏ host failure**.

### 13.4. Chuyển tiếp long-running jobs an toàn

Với video processing, import bài học hoặc AI inference mất hàng phút:

1. Ghi durable job và idempotency key trước khi trả 202.
2. Worker claim job với lease/visibility deadline/fencing.
3. Ghi checkpoint từng step và output OSS theo immutable/object key thích hợp.
4. Khi SIGTERM, **ngừng claim** và cố hoàn tất/ghi checkpoint trong budget.
5. Nếu hết thời gian, để lease expire/redeliver với dedupe; không ACK khi chưa durable.
6. Worker mới xác minh completed step/output trước khi xử lý lại.
7. Dùng DLQ/reconciliation/manual repair khi retry quá hạn.
8. Không viết side effects như charge/notify trực tiếp từ một step có thể retry mà thiếu transaction key.

## 14. Lab A — kiểm chứng SIGTERM với Spring Boot local

### 14.1. Mục tiêu và giới hạn

Lab **không cần tài khoản Alibaba Cloud**: dùng Spring Boot 3.x, Java 17+/21 và Docker/Podman trên **máy/sandbox riêng**. Người học quan sát Java nhận `SIGTERM`, in-flight request có kịp hoàn tất không, Spring lifecycle shutdown mất bao lâu, và thay đổi khi grace quá ngắn. Đây **không phải thử nghiệm durability của RDS/ApsaraMQ**.

### 14.2. Endpoint giả lập request chậm

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class SlowLabController {
    private final AtomicInteger active = new AtomicInteger();

    @GetMapping("/lab/slow")
    public String slow() throws InterruptedException {
        int current = active.incrementAndGet();
        try {
            Thread.sleep(TimeUnit.SECONDS.toMillis(8));
            return "done; active-at-start=" + current;
        } finally {
            active.decrementAndGet();
        }
    }

    @GetMapping("/lab/active")
    public int active() {
        return active.get();
    }
}
~~~

**Chỉ dùng trong lab**: `Thread.sleep` không đại diện cho DB transaction/commit. Nếu request bị interrupt, HTTP response có thể thất bại. Không triển khai endpoint này trên production.

### 14.3. Spring và Docker mẫu

~~~yaml
server:
  port: 8080
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY enrollment-lab.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

JAR image cần được build qua workflow lab, **STEP 4 không chạy build**. Có thể thử signal Java trực tiếp nếu máy không có Docker.

### 14.4. Thao tác an toàn trên container lab

~~~bash
# Terminal 1: only local owned image, loopback port.
docker run --rm -d --name graceful-lab -p 127.0.0.1:18080:8080 enrollment-lab:local

# Terminal 2: start slow 8s request and watch its response.
curl -v --max-time 20 http://127.0.0.1:18080/lab/slow

# Terminal 3: while request is in flight, stop with 30s grace.
docker stop --time 30 graceful-lab
~~~

**Không** chạy các lệnh này trên container chung/production. Phải gửi stop **sau khi slow request thực sự bắt đầu**. Do `docker stop` chờ container exit, nên dùng terminal khác để xem curl/log.

### 14.5. Quan sát và biến thể

| Test | Điều chỉnh | Kỳ vọng cần xác minh |
| --- | --- | --- |
| A1 | `server.shutdown=graceful`, stop time 30s | Slow 8s có cơ hội trả 200 nếu còn budget |
| A2 | `server.shutdown=immediate` | Request có thể bị reset/không hoàn tất |
| A3 | Stop timeout 1s | Container có nguy cơ bị kill trước khi request kết thúc |
| A4 | Shell-form ENTRYPOINT | JVM có thể không nhận TERM vì PID 1 shell |
| A5 | Exec-form ENTRYPOINT | JVM nhận stop signal và đóng context |
| A6 | Worker task chưa có checkpoint | Phơi bày rủi ro mất việc khi force kill |

Đo timestamps: `request_started`, `TERM_received/shutdown_started`, `last HTTP success`, `context_closed`, `process_exit`, exit reason và total elapsed. **Không tự điền số liệu giả**, không kết luận A1 luôn 200 vì timing/runtime/server có thể khác.

## 15. Lab B — rolling update ACK với ALB Ingress

### 15.1. Điều kiện bắt buộc

| Thành phần | Điều kiện |
| --- | --- |
| ACK | Cluster/namespace `learning-lab` được phê duyệt |
| Deployment | `enrollment-lab`, ≥3 ready pods nếu node capacity cho phép |
| ALB | Controller, Ingress lab, healthy backends và logs |
| Spring | Graceful 25s, probes hoạt động |
| Pod | `preStop` 10s, `terminationGracePeriodSeconds` 75s |
| Traffic | Vài requests/s, slow endpoint 8s, **không stress production** |
| Data | Chỉ test IDs, không PII/payment thật |
| Cleanup | Chỉ tài nguyên thuộc sở hữu lab |

### 15.2. Bước 1 — xác nhận baseline

- So image/revision thực, ENTRYPOINT, Spring Boot version, probes.
- Kiểm `kubectl get pods` Ready; ALB target group healthy.
- Kiểm Ingress `connection-drain-enabled` và ALB timeout theo feature hỗ trợ.
- Ghi timestamps/trace ID, 200/502/503/504 rate và Pod current in-flight.
- Xác nhận `maxSurge=1` có đủ tài nguyên và có rollback plan.

### 15.3. Bước 2 — rolling restart có giới hạn

~~~bash
# Chỉ trên ACK lab context; không chạy trên shared production namespace.
kubectl config current-context
kubectl -n learning-lab get deployment enrollment-lab
kubectl -n learning-lab get pods -l app=enrollment-lab -o wide
kubectl -n learning-lab rollout restart deployment/enrollment-lab
kubectl -n learning-lab rollout status deployment/enrollment-lab
kubectl -n learning-lab get pods -l app=enrollment-lab -w
~~~

Khi Pod Terminating, ghi:

~~~text
T0        deletionTimestamp/EndpointSlice terminating
T0+...    ALB removes backend after asynchronous reconciliation
T0+10s    preStop sleep completes; container receives TERM
T0+...    Spring graceful shutdown / workers checkpoint
T0+...    DB/MQ/Redis/SDK clients close in dependency order
T0+...    Pod exit, or SIGKILL on grace expiry
~~~

**Thời điểm là khung quan sát, không phải metrics được đo sẵn.** EndpointSlice ready=false không có nghĩa ALB đã remove backend ngay tại T0.

### 15.4. Bước 3 — đọc dấu vết

- ALB access/error logs theo backend, latency và 502/504.
- Kubelet/events/Pod `lastState.terminated.reason`/exit code.
- Spring shutdown timestamps, phase timeouts, active HTTP requests.
- MQ inflight/unacked/redelivery, RDS TX count, outbox pending.
- New Pods readiness và ALB health trước khi old Pods exit.
- Nếu có WebSocket/gRPC, test reconnect/resume riêng.

**PASS chỉ khi** rolling update ổn, không duplicate/mất business effects, có backend healthy xuyên rollout và app hoàn tất/checkpoint đúng contract. Không tuyên bố “zero downtime” chỉ vì `kubectl rollout status` thành công.

### 15.5. Bước 4 — thay đổi một biến/lần

| Thử nghiệm | preStop | Grace | Vấn đề muốn đo |
| --- | ---: | ---: | --- |
| Baseline | 0s | 30s | 502/504 khi routing chưa cập nhật |
| B | 10s | 45s | Độ trễ ALB deregistration |
| C | 10s | 75s | Thời gian jobs/resources cleanup |
| D | 20s | 75s | Liệu sleep quá lâu làm thiếu JVM budget |
| E | 10s | 75s | Có durable outbox vs job RAM-only |

Chỉ so sánh trong **môi trường lab** có traffic pattern hợp lý; sample nhỏ không đủ kết luận p99 của production. Sau test rollback/cleanup **chỉ** Deployment/Ingress/ALB resources lab được duyệt, kiểm SLS/ACK/ALB billing.

## 16. Lab C — Spring Boot systemd trên ECS thử nghiệm

### 16.1. Chuẩn bị

Một ECS instance **riêng** (không là ACK worker node), systemd unit `enrollment-lab.service` theo mục 12, JAR/config lab, private endpoint, IAM/RAM quyền tối thiểu, backup/rollback plan và người duyệt. Không cần Force Stop để làm lab.

### 16.2. Kiểm unit và gửi SIGTERM theo systemd

~~~bash
# Chỉ trên ECS LAB đã được phê duyệt.
systemctl status enrollment-lab.service
systemctl show enrollment-lab.service -p MainPID -p TimeoutStopUSec
journalctl -u enrollment-lab.service -n 100 --no-pager

# Normal service stop sends TERM; wait up to configured TimeoutStopSec.
sudo systemctl stop enrollment-lab.service
journalctl -u enrollment-lab.service -n 150 --no-pager
~~~

Kỳ vọng cần **đo**: Java nhận TERM, web drain, workers stop/checkpoint, dependencies close, systemd ghi service stopped trong `TimeoutStopSec`. Nếu đã đặt `ExecStop` custom, nó có thể dùng một phần budget; phải kiểm unit behavior thực. Không dùng `kill -9` hoặc ECS Force Stop để “đỡ mất thời gian”.

### 16.3. Tuỳ chọn: ECS Stop thông thường sau ALB deregistration

Chỉ khi instance **có thể dừng mà không ảnh hưởng người khác** và đã được ủy quyền: drain khỏi ALB/server group, đợi in-flight, chọn **ECS Stop bình thường** trong Console. Phân biệt stop instance với stop service; OS có thể dừng nhiều services và có giới hạn riêng. Sau restart, kiểm readiness/HA, MQ redelivery, no duplicate orders và quyền network/TLS. Nếu không có permission, **lab `systemctl stop` riêng service đã đủ**.

### 16.4. Bằng chứng nghiệm thu

| Mục | Bằng chứng |
| --- | --- |
| Main PID đúng | Process tree/systemd show |
| Signal | Spring shutdown log time |
| Deadline | `TimeoutStopSec` + elapsed |
| Routing | ALB backend dereg trước stop |
| Data | Durable jobs/outbox/replay, no double effect |
| Dependencies | DB/MQ/SDK closed after in-flight |
| Restart | Startup + readiness + functional smoke |
| Security | No public DB/secret/log leakage |
| Cost | ECS stop mode, storage/ALB/SLS billing checked |

## 17. Giám sát và troubleshooting

### 17.1. Dashboard tối thiểu

| Lớp | Metrics cần đo | Ý nghĩa |
| --- | --- | --- |
| ACK/ECS | Terminating timestamps, exit reason, grace, restarts | Normal stop vs kill/OOM |
| ALB | Backend dereg latency, draining connections, 502/503/504 | Traffic routing race |
| Spring HTTP | In-flight count, accepted/rejected new requests, p95 | Graceful request handling |
| Lifecycle | Shutdown start/end, phases elapsed, hook failures | Bean/resource stop order |
| Executors | Active/queued, checkpoint age, rejects | Work durability |
| MQ | Inflight/unacked/offset lag/retry/DLQ | At-least-once redelivery |
| RDS/Hikari | Active/idle/pending, open TX, errors | Pool closed too early? |
| Redis/OSS | Inflight jobs/lease TTL/upload state | Checkpoint/recovery |
| SLS/APM | Last export/flush, traces with Pod UID | Observability preserved |
| Business | Orders/payments duplicate count, outbox oldest age | End-to-end correctness |
| Cost | ACK surge capacity, ALB, log retention | Rollout cost |

### 17.2. Structured shutdown log (schema tham khảo)

~~~json
{
  "event": "graceful_shutdown",
  "service": "enrollment-service",
  "pod_uid": "pod-lab-21",
  "reason": "SIGTERM",
  "phase": "workers_drain",
  "shutdown_elapsed_ms": 13200,
  "inflight_http": 0,
  "inflight_jobs": 1,
  "mq_unacked": 1,
  "db_transactions_open": 0,
  "status": "CHECKPOINT_PENDING"
}
~~~

Đây không phải log SDK tự sinh. Không log raw JWT, database passwords, RAM/STS tokens, user PII/payment payloads. **Không có `shutdown_complete` log có thể nghĩa là SIGKILL hoặc log exporter bị cắt**, cần đối chiếu kubelet/systemd/RDS/MQ.

### 17.3. Triệu chứng và nguyên nhân

| Triệu chứng | Giả thuyết | Cách điều tra/sửa |
| --- | --- | --- |
| Exit 137 | Grace expired/SIGKILL/OOM | Pod reason/events, node OOM |
| Exit 143 nhưng 502 | TERM tới JVM trước ALB dereg | preStop delay, backend logs |
| `preStop` failed | No shell/command permission | Image command/version, kubelet event |
| preStop treo | Hook gọi network không deadline | Bound wait, tránh external calls |
| Không có Spring shutdown log | PID1 shell, SIGKILL, JVM crash | ENTRYPOINT, process tree |
| Shutdown phase vượt grace | Bean stop hangs/many sequential phases | Lifecycle elapsed, bound awaits |
| `@PreDestroy` có log nhưng job mất | RAM-only task/ACK too early | Durable queue/inbox/outbox |
| Hikari closed trước worker | Wrong lifecycle ordering | SmartLifecycle phase/bean dependencies |
| MQ duplicate sau rollout | Offset/ACK lost | Stable event ID, consumer dedupe |
| Payment/order duplicate | HTTP response lost after commit | Stable idempotency key/state query |
| ALB gửi request sau ready=false | Controller propagation/existing connection | ALB drain, readiness, preStop |
| WebSocket drops | No graceful close/reconnect | Close 1001, resume token |
| gRPC errors | GOAWAY/stream cancellation/deadline | gRPC graceful stop implementation |
| Probe restart storm | Liveness depends on external DB | Isolate liveness/readiness |
| Rollout stuck | Surge capacity/readiness/grace too long | Deployment events/quotas |
| systemd times out | ExecStop hangs/worker deadlock | Journal, `TimeoutStopSec` |
| SLS missing last logs | Exporter flush interrupted | Timeout and external evidence |
| Cost spike | Surging pods/ALB/logs | Resource inventory/billing |

### 17.4. Runbook 14 bước

1. Xác định Region, ACK cluster/namespace/Pod UID hoặc ECS instance/unit.
2. Phân loại normal TERM, force delete, OOMKilled, ECS Force Stop, JVM crash.
3. Thu thập Terminating/preStop/SIGTERM/app exit timestamps.
4. Kiểm JVM PID 1 hoặc systemd MainPID/KillSignal.
5. Kiểm Boot version và `server.shutdown`/phase timeout.
6. Đối chiếu ALB backend deregistration với 502/504.
7. Xem remaining healthy Pods, readiness/liveness/startup probes.
8. Đo HTTP/gRPC/WebSocket/SSE in-flight, deadlines.
9. Kiểm workers/`@Scheduled`/MQ consumer unacked, checkpoint.
10. Kiểm RDS/Redis/SDK clients được đóng sau business work, không trước.
11. Kiểm unknown commits, idempotency ledger/outbox/inbox, external payment.
12. Kiểm Pod grace vs preStop và phase budget; không chỉ tăng timeout không giới hạn.
13. Rollback release/cấu hình trên lab hoặc theo production change process nếu regression.
14. Ghi postmortem: cause, business impact, error budget, lost/duplicate effects, cost và preventive tests.

### 17.5. Những việc không được làm

- Không Force Stop ECS hoặc delete Pod `--force --grace-period=0` chỉ để rollout nhanh khi có non-idempotent jobs.
- Không gọi `System.exit(0)` ngay khi còn requests/transactions.
- Không bỏ auth/TLS hoặc mở public endpoint để gọi preStop/internal drain.
- Không ACK broker trước DB commit hoặc xóa DLQ để dashboard xanh.
- Không chờ video job hàng giờ trong Pod grace; dùng durable jobs.
- Không đóng Hikari/Redis/MQ trước khi business workers thực sự dừng.
- Không đặt preStop network call vô hạn hoặc chờ shutdown hook lẫn nhau.
- Không coi exit code 143 là chứng minh dữ liệu đã flush.

## 18. Bảo mật, chi phí và tiêu chí vận hành

### 18.1. Phân quyền và bảo vệ nội dung shutdown

- `preStop` chạy trong container với quyền của process/container; không dùng nó để tải secrets từ nguồn công khai hoặc gọi command yêu cầu RAM admin.
- Nếu có `/internal/drain`, endpoint phải **không public**, có authentication/authorization và network policy phù hợp; chỉ bind loopback nếu hook nằm cùng container.
- Không đưa database password, RAM AccessKey, STS token hoặc bearer token vào `lifecycle.exec.command`, vì Pod spec/events có thể được đọc bởi người có quyền xem workloads.
- Dùng ACK namespace isolation, ServiceAccount/Cloud RAM least privilege và Secrets Manager/Kubernetes Secrets đúng policy.
- Khi đóng OSS/OpenAPI SDK Java, không log full signed URLs, Authorization headers, credentials chain hay learner PII.
- Khi cleanup Kubernetes resources, chỉ xóa các resource IDs thuộc lab; **không xoá ALB, namespace, VPC, RDS, log project dùng chung**.
- Không chạy privileged init container hoặc hostPath script để can thiệp PID của Pods khác chỉ để “ép graceful shutdown”.
- Ngăn caller tự chọn `Idempotency-Key` thay cho business-tenant scope đã xác thực: unique key phải gắn tenant/user identity server-verified.

### 18.2. Chi phí và độ trễ khi kéo dài grace

\[
C_{\text{rollout}} \approx C_{\text{extra Pods/nodes during surge}}+
C_{\text{ALB/ingress connections}}+
C_{\text{MQ/RDS/Redis overlap}}+
C_{\text{monitoring logs}}+
C_{\text{operator time}}.
\]

Đây là **mô hình quyết định**, không phải bảng giá Alibaba Cloud. Trên ACK, `maxSurge=1` có thể giữ thêm một Pod tốn CPU/memory trong rollout; nếu node không đủ capacity sẽ cần scale nodes hoặc Pod Pending. `terminationGracePeriodSeconds` dài và preStop sleep làm old Pods linger, có thể tăng rollout duration, giữ connections và logs.

Tuy nhiên grace ngắn gây **502/504, lost work và support incidents** còn đắt hơn. Chọn thời gian từ **p95/p99 của actual request durations, ALB backend deregistration, MQ lease/ACK, lifecycle phases** và thử failover, không chỉ tối ưu số giây billing.

### 18.3. Checklist GO/NO-GO trước production

| Kiểm tra | Điều kiện GO |
| --- | --- |
| Container process | Exec-form ENTRYPOINT/forward signal, correct PID1 |
| JVM/Boot version | Graceful setting rõ, phase timeouts được kiểm |
| Kubernetes lifecycle | preStop + grace + margin đủ, no forced deletion |
| Traffic routing | ALB health check/readiness gate/drain verified |
| Capacity | >= desired healthy replicas qua maxUnavailable/maxSurge |
| Long connections | SSE/WebSocket/gRPC reconnect/resume design |
| In-flight HTTP | Bounded operation deadline + idempotency |
| Job durability | Accepted jobs saved to RDS/MQ before 202 |
| MQ consumers | ACK after durable effect, redelivery/inbox tested |
| DB/Redis/SDK | Resource closure follows business worker completion |
| Shutdown order | Phases measured, no deadlock and callback invoked |
| Metrics/logs | Start/end, errors, Pod reason, 502/504 and business state |
| ECS path | systemd TimeoutStopSec + ALB pre-drain |
| Security | No exposed internal drain/credential logs |
| DR | SIGKILL/OOM survival via data recovery and replay |
| Billing | Surge Pods/ALB/logs/extra nodes have budget |
| Rollback | Deployment version and config revert rehearsed |

**NO-GO** nếu bất kỳ một hoạt động quan trọng nào chỉ tồn tại trong RAM và người dùng đã nhận 202, hoặc nếu `preStop + shutdown phases` dài hơn grace, hoặc nếu pipeline không phân biệt lost `COMMIT` response với rollback.

## 19. Case study: cập nhật enrollment-service vào giờ cao điểm

### 19.1. Giả định

Một nền tảng học trực tuyến:

- ACK Deployment có **4 Pods**, mỗi Pod Spring Boot xử lý enrollment qua **ALB Ingress**.
- RDS MySQL lưu orders/outbox; RocketMQ consumer xử lý grants; Tair giữ cache.
- Một request `POST /enrollments` thường **200ms**, nhưng p99 có thể **12 giây** khi inventory hot row.
- Một job xử lý batch kéo dài **35 giây**, trước đây chỉ lưu trong `ThreadPoolExecutor` RAM.
- ALB server group propagation khi rollout có p95 **6 giây**, p99 **14 giây** (số giả định).
- Deployment dùng `preStop sleep 10`, `terminationGracePeriodSeconds=30`.
- Spring phase timeout `25s` và một worker cleanup có thể cần `15s`.
- Mới bật `server.shutdown=graceful` nhưng Docker image vẫn dùng `ENTRYPOINT java -jar ...` dạng shell form.
- Client khi nhận 504 tự retry POST với **orderId mới**, tạo nguy cơ duplicate enrollment.

Tất cả số liệu trong case là **giả định để luyện thiết kế**, không phải benchmark của Alibaba Cloud.

### 19.2. Vì sao cấu hình hiện tại chưa an toàn?

Về budget, nếu các pha tuần tự:

\[
10_{\mathrm{preStop}}+
25_{\mathrm{HTTP}}+
15_{\mathrm{worker}}+
5_{\mathrm{close}}+
10_{\mathrm{margin}}=65\ \mathrm{seconds}.
\]

Grace chỉ **30 giây** ⇒ kubelet có thể SIGKILL trước khi Spring/worker cleanup hoàn tất. Hơn nữa ALB p99 propagation **14s** > preStop **10s**, nên một phần nhỏ requests có thể vẫn tới backend đã nhận TERM. Shell-form ENTRYPOINT làm JVM có thể **không nhận TERM**; 35s job chỉ ở RAM không thể được bảo toàn khi Pod bị kill. Client retry key mới làm double order bất kể 30s/75s.

### 19.3. Hai phương án cần so sánh

| Giải pháp | Tác động | Nhược điểm |
| --- | --- | --- |
| Tăng grace từ 30→90s và preStop 10→17s | Có thêm budget cho ALB và request drain | Rollout dài hơn; vẫn không cứu OOM/SIGKILL |
| Chuyển 35s job sang durable ApsaraMQ/RDS outbox, checkpoint trong 10s | Có thể dừng Pod nhanh an toàn, worker khác tiếp quản | Cần inbox/dedupe, queue monitoring và retry semantics |
| Dùng cả hai có đo đạc | Giảm 502 đồng thời bảo vệ long jobs | Complexity/cost bổ sung |
| Chỉ tăng Spring phase 25→60s | Có thêm thời gian ở Spring (nếu Pod sống) | **Không tác dụng** khi Pod grace chỉ 30s |

Phương án hợp lý thường **kết hợp**: dùng Docker exec-form, Pod grace thỏa đo đạc ALB + web drain + cleanup, và chuyển long jobs sang durable work protocol. Không dùng grace kéo dài vô hạn để thay queue/replay.

### 19.4. Thiết kế cải tiến

~~~mermaid
flowchart LR
  USER["Client with stable Idempotency-Key"] --> ALB["ALB Ingress, drain"]
  ALB --> API["Spring Boot Pods on ACK"]
  API --> TX["RDS TX: order + outbox"]
  TX --> DB["RDS MySQL"]
  TX --> PUB["Outbox dispatcher"]
  PUB --> MQ["ApsaraMQ message"]
  MQ --> WORKER["Consumer with durable dedupe"]
  WORKER --> ENT["Enrollment entitlement"]
  K8S["Pod Terminating"] -.-> PRE["preStop and TERM"]
  PRE -.-> API
  OBS["CloudMonitor/SLS"] -.-> ALB
  OBS -.-> API
  OBS -.-> WORKER
~~~

- Image exec-form để TERM tới JVM.
- Spring graceful shutdown rõ ràng và lifecycle phase ordering đã test.
- preStop delay từ số liệu ALB, Pod grace có margin đủ.
- `maxUnavailable:0`/`maxSurge:1` nếu có capacity và healthy replacements.
- Đừng để batch job 35s chỉ ở RAM sau khi trả 202; dùng durable queue/outbox.
- Consumer ACK sau DB commit, stable event ID; idempotent redelivery.
- Stable enrollment key cho POST; khi HTTP response lost, lookup order hiện hữu.
- WebSocket/gRPC endpoints có reconnect/resume thay vì chờ streams vô hạn.
- Dashboard measure Pod exit 137/143, 502/504 và business duplicate count.

### 19.5. Bài toán cho người học

1. Tính tổng thời gian stop nếu preStop=17s, HTTP=25s, worker checkpoint=10s, close=5s, margin=10s.
2. Nếu tổng là 67s, có nên đặt grace=70 hay 90s? Cần kiểm thêm gì?
3. Docker shell-form ảnh hưởng tín hiệu tới JVM thế nào? Đề xuất Dockerfile sửa.
4. Vì sao Spring `@PreDestroy` không thể thay vai trò của ALB draining?
5. Phân biệt EndpointSlice `ready=false` với ALB server group đã deregister.
6. Khi 504 xảy ra sau RDS commit, tại sao retry orderId mới nguy hiểm?
7. Thiết kế unique key và outbox cho một enrollment attempt.
8. Vẽ luồng RocketMQ redelivery khi consumer killed trước ACK.
9. Chọn thứ tự dừng HTTP, workers, MQ clients, RDS, logs.
10. So sánh cost và availability của grace 30/75/90s.
11. Thiết kế readiness/liveness không gây cascading restarts khi RDS down.
12. Đặt chỉ số cảnh báo trước/sau rollout để phát hiện regression.
13. Nêu lý do Pod exit 137 chưa đủ kết luận OOM.
14. Nếu một `preStop` script mất 50s và grace=60s, Java còn bao nhiêu thời gian tối đa?
15. Khi ECS Force Stop, điều gì vẫn phải bảo vệ công việc?
16. Liệt kê bằng chứng lab cần có để duyệt production.

### 19.6. Rubric bài tập

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Tín hiệu | TERM/KILL/PID1 hiểu đúng, không hứa hooks trong SIGKILL |
| Lifecycle | preStop và Spring phases được tính vào cùng grace |
| Traffic | EndpointSlice/ALB propagation và drain được đo |
| Spring | Correct graceful shutdown/readiness vs liveness |
| Resource order | Worker finishes/checkpoints trước khi DB/MQ close |
| Durability | Stable key, outbox/inbox, redelivery |
| Failure handling | Unknown commit outcome không bị retry mù |
| ECS | systemd TimeoutStopSec và normal vs forced Stop |
| Observability | Exit reason + metrics + business invariant |
| Safety | Chỉ lab approved, no secret leaks |
| Economics | RTO/rollout/cost trade-off có số liệu |

## 20. Câu hỏi tự kiểm tra

1. `SIGTERM` khác `SIGKILL` ở khả năng cleanup thế nào?
2. Tại sao exit code 137 không đủ để kết luận OOMKilled?
3. Pod delete bình thường có grace mặc định bao nhiêu giây?
4. `preStop` chạy trước hay sau stop signal?
5. `preStop` có budget độc lập với `terminationGracePeriodSeconds` không?
6. Khi preStop còn đang chạy lúc grace hết, Kubernetes có thể gia hạn thêm một chút không và có nên dựa vào không?
7. Terminating EndpointSlice có condition `ready` như thế nào?
8. EndpointSlice ready=false có nghĩa ALB ngừng gửi ngay lập tức không?
9. Vì sao Docker shell-form ENTRYPOINT có thể khiến Java không nhận TERM?
10. Exec-form Docker ENTRYPOINT cho JVM trông như thế nào?
11. JVM shutdown hook có chạy khi host mất nguồn không?
12. `@PreDestroy` và JVM hook có cùng lifecycle ordering không?
13. `SmartLifecycle.stop(Runnable)` phải làm gì với callback?
14. Phase lớn hơn trong Spring SmartLifecycle thường stop trước hay sau phase nhỏ?
15. Spring Boot 3.5 graceful shutdown có mặc định gì?
16. `spring.lifecycle.timeout-per-shutdown-phase` có là tổng thời gian JVM shutdown không?
17. Khi Undertow graceful, new requests có thể nhận mã nào?
18. Liveness probe có nên query RDS ở mỗi lần health check không?
19. Liveness và readiness khác mục tiêu ở đâu?
20. `preStop sleep 10` và Spring drain 25s trong grace=30s có đủ không?
21. ALB connection drain timeout có bắt Kubernetes giữ Pod sống không?
22. `maxSurge:1` cần thêm loại capacity nào?
23. PDB có thay `maxUnavailable` của Deployment RollingUpdate không?
24. Cần xử lý HTTP keep-alive khi server đang draining như thế nào?
25. WebSocket close code nào thường phù hợp khi server Going Away?
26. SSE reconnect muốn không mất event cần cursor nào?
27. gRPC stream termination nên có cơ chế gì với HTTP/2?
28. Vì sao không trả 202 khi job chỉ được submit vào queue RAM?
29. MQ consumer nên ACK trước hay sau khi business DB commit?
30. Sau ACK lost, redelivery có thể khiến duplicate effects không?
31. `HikariDataSource.close()` có thể chạy trước MQ worker commit không?
32. Với Spring `ThreadPoolTaskExecutor`, shutdown wait có đảm bảo mọi network write an toàn không?
33. Khi SIGTERM tới Pod đang xử lý payment, idempotency key dùng để làm gì?
34. Tại sao grace dài hơn không loại bỏ lost COMMIT response do host crash?
35. ECS Stop thông thường khác Force Stop thế nào?
36. systemd `TimeoutStopSec` điều khiển điều gì?
37. Khi instance ECS là ACK node, nên làm gì trước khi dừng?
38. Vì sao `preStop` gọi public HTTP endpoint chứa token là nguy hiểm?
39. Metrics nào giúp xác định lỗi 502 do ALB deregistration trễ?
40. Kết quả lab nào đủ chứng minh graceful shutdown đã hoạt động?
41. Một job dài 35s nhưng checkpoint mất 8s nên thiết kế termination theo cách nào?
42. Có nên dùng `--force --grace-period=0` để rollout nhanh production không?
43. Vì sao log `shutdown_complete` có thể thiếu khi SIGKILL?
44. Resource nào nên đóng sau khi business jobs hoàn tất?
45. Vì sao một Pod exit=143 không bảo đảm không duplicate orders?

**Gợi ý đáp án:** (1) TERM có normal cleanup, KILL không; (2) cũng có thể timeout/forced kill; (3) 30s; (4) trước; (5) không; (6) có gia hạn nhỏ tình huống cụ thể nhưng không được dựa; (7) false; (8) không; (9) shell parent không forward; (10) `ENTRYPOINT ["java","-jar","/app/app.jar"]`; (11) không; (12) không bảo đảm; (13) gọi đúng một lần sau stop; (14) thường trước; (15) enabled; (16) không, per phase; (17) 503; (18) không; (19) traffic admission vs process recovery; (20) không; (21) không; (22) node CPU/memory/quota; (23) không; (24) drain/stop accepting new within budget; (25) 1001; (26) Last-Event-ID/event sequence; (27) GOAWAY/resume/deadline; (28) mất khi SIGKILL; (29) sau; (30) có; (31) không; (32) không, cần durable checkpoint; (33) tránh double charge; (34) crash bypass hooks; (35) OS graceful vs hard power-off; (36) waiting for service stop before kill; (37) cordon/drain theo K8s/PDB; (38) token leakage/auth bypass; (39) Pod TERM vs ALB backend removal vs HTTP 502 timestamps; (40) app logs + in-flight completion + no duplicate effects, không chỉ exit code; (41) durable job + checkpoint; (42) không; (43) exporter/process bị kill; (44) datasource/SDK/MQ owned clients; (45) response may be lost after commit.

## 21. Tổng kết và tài liệu tham khảo chính thức

### 21.1. Mười nguyên tắc chính

1. **SIGTERM là cơ hội, không phải bảo đảm.** SIGKILL/OOM/force power-off không chạy JVM shutdown hooks.
2. **Đúng PID 1.** Dùng exec-form ENTRYPOINT hoặc init wrapper forward signal.
3. **Đúng thứ tự ACK:** `Terminating`, EndpointSlice/ALB async update, `preStop`, TERM, Spring close, SIGKILL nếu quá hạn.
4. **Một budget chung:** preStop, HTTP drain, worker checkpoint, close và margin nằm trong `terminationGracePeriodSeconds`.
5. **Graceful Spring Boot** cần đúng version/cấu hình và đo per-phase; `@PreDestroy` không thay routing.
6. **ALB connection draining/readiness** giảm race nhưng không ngăn mọi request loss; giám sát 502/504.
7. **Đóng đúng dependency order:** stop new work, finish/checkpoint, MQ commit/ACK, đóng outbound clients và RDS/Redis, cuối cùng flush logs.
8. **Đừng tin RAM-only jobs:** durable outbox/MQ + idempotent consumer và checkpoint là hàng rào trước SIGKILL.
9. **ECS Stop thường khác Force Stop**; systemd `TimeoutStopSec` không thay thế ALB pre-drain hoặc business recovery.
10. **Đo business correctness:** request in-flight/exit reason/ALB logs/unknown commits/duplicate effects, không chỉ thấy JVM exited.

### 21.2. Kubernetes và Docker chính thức

- [Kubernetes — Pod termination: grace, preStop, TERM/KILL và terminating EndpointSlice](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Container lifecycle hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
- [Kubernetes — Deployments, RollingUpdate, maxUnavailable/maxSurge](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Liveness, readiness and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [Kubernetes — Pod and Endpoint termination flow](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/)
- [Docker — Dockerfile ENTRYPOINT exec vs shell form and signal forwarding](https://docs.docker.com/reference/dockerfile/)
- [Docker — JSON arguments recommended for signal handling](https://docs.docker.com/reference/build-checks/json-args-recommended/)

### 21.3. Spring Boot, Spring Framework và Spring Kafka

- [Spring Boot 3.5 — Graceful shutdown, embedded servers và per-phase timeout](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html)
- [Spring Boot 3.5 — Actuator availability, readiness/liveness và graceful shutdown](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)
- [Spring Boot 3.3 — Graceful shutdown explicit configuration](https://docs.spring.io/spring-boot/3.3/reference/web/graceful-shutdown.html)
- [Spring Framework — SmartLifecycle.stop(Runnable) và phases](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/context/SmartLifecycle.html)
- [Spring Kafka — Listener container properties, shutdownTimeout/stopImmediate](https://docs.spring.io/spring-kafka/reference/kafka/container-props.html)
- [Spring Kafka — Async listener results during shutdown](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/async-returns.html)

### 21.4. Alibaba Cloud ACK, ALB và ECS

- [Alibaba Cloud ACK — preStop giảm 502/504 khi ALB Ingress rolling update (16/06/2026)](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-prestop-hook-to-implement-smooth-offline-pods-during-the-rolling-upgrade-of-alb-ingress-backend-pods)
- [Alibaba Cloud ACK — ALB Ingress high availability best practices (17/06/2026)](https://help.aliyun.com/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-high-availability-best-practices)
- [Alibaba Cloud ACK — ALB Ingress advanced settings and connection draining](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/advanced-alb-ingress-configurations)
- [Alibaba Cloud ECS — Stop vs Force Stop, OS shutdown và billing (28/04/2026)](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance)
- [Alibaba Cloud ECS — Troubleshoot instance stuck in Stopping](https://www.alibabacloud.com/help/en/ecs/support/troubleshooting-and-resolution-to-instance-issues-in-the-stopping-state)
- [systemd — TimeoutStopSec, KillSignal and service stop semantics](https://www.freedesktop.org/software/systemd/man/255/systemd.service.html)
- [Alibaba Cloud ApsaraMQ for RocketMQ](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/)
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/)
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/)
- [Alibaba Cloud Container Service for Kubernetes (ACK)](https://www.alibabacloud.com/help/en/ack/)

**Trước production:** kiểm lại **Kubernetes/ACK/ALB controller/Boot/JDK/image versions, lifecycle settings, readiness/health checks, MQ/DB/SDK shutdown APIs và billing theo Region**, sau đó thử **authorized rolling update / instance drain lab**, đo **shutdown elapsed + ALB error rates + business invariants**. **Không áp force kill hoặc Stop production chỉ để kiểm chứng kiến thức của bài.** Nội dung thuộc STEP 4, chưa phải kết quả kiểm thử/Content QA của STEP 6.
