# Cấu hình thread pool và connection pool theo tài nguyên cloud

Một ứng dụng Spring Boot có thể chạy ổn trên máy phát triển nhưng chậm đột ngột sau khi triển khai lên Alibaba Cloud ECS, ACK hay Serverless App Engine (SAE). HTTP request chờ hàng giây, RDS báo `Too many connections`, worker queue tăng liên tục hoặc CPU rất thấp nhưng p99 latency lại cao. Vấn đề thường nằm ở cách **thread pool, JDBC connection pool và HTTP connection pool tương tác với nhau**, đặc biệt khi một dịch vụ có nhiều replica cùng sử dụng RDS, OSS, Redis/Tair và các API cloud.

Bài thuộc chương **Triển khai và tối ưu ứng dụng Java** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn triển khai và vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, sự kiện, bảo mật, giám sát và chi phí. Bài này tập trung vào lựa chọn giới hạn đồng thời theo CPU/RAM, năng lực hạ tầng phụ thuộc, số replica tối đa, thời gian chờ và kết quả đo tải; có ví dụ **Java 17+, Spring Boot 3.x, Tomcat Servlet, HikariCP, ThreadPoolTaskExecutor và Reactor Netty**. Java 21 virtual threads được giải thích riêng.

**Các giá trị cấu hình dưới đây là ví dụ để kiểm thử tải.** Không tồn tại một bộ số thread/connection tối ưu cho mọi instance Alibaba Cloud. Việc chọn giá trị production phải dựa trên kích thước instance, phiên bản driver/framework, mục tiêu SLO và khả năng chịu tải đo được của RDS, HTTP upstream, OSS, network.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Tomcat request threads, background executors, reactive event loops, JDBC connections và outbound HTTP connections.
2. Kiểm kê CPU, RAM, network, vCPU quotas, HPA, rolling update, giới hạn RDS và quota dịch vụ cloud.
3. Dùng Little's Law, ước lượng thời gian chờ/tính toán và ngân sách kết nối toàn cụm để chọn cấu hình ban đầu.
4. Cấu hình `server.tomcat.threads.*`, `ThreadPoolTaskExecutor`, `spring.datasource.hikari.*` và WebClient connection provider.
5. Thiết kế timeout, backpressure, queue hữu hạn, retry budget và giới hạn concurrency để bảo vệ dependency.
6. Theo dõi active/idle/pending connections, executor queue/rejections, GC, CPU throttling, RDS sessions và latency bằng Spring Actuator/Micrometer và Alibaba Cloud ARMS/CloudMonitor.
7. Thiết kế load test có kiểm soát và giải thích được khi nào phải giảm concurrency, tối ưu query hoặc tăng capacity.

## 2. Một HTTP request có thể bị chặn ở nhiều lớp

~~~mermaid
flowchart TD
    U["Client"] --> LB["ALB / API Gateway / Ingress"]
    LB --> T["Tomcat worker thread"]
    T --> S["Spring Service"]
    S --> D["HikariCP JDBC pool"]
    D --> R["Alibaba Cloud RDS"]
    S --> H["HTTP outbound connection pool"]
    H --> C["OSS / OpenAPI / REST service"]
    S --> Q["Async task queue"]
    Q --> E["Executor workers"]
    E --> D
    E --> H
    R -. "CPU / IOPS / max_connections" .-> D
    C -. "QPS / rate limit / network" .-> H
~~~

Một Tomcat request thread có thể chờ 300 ms để hoàn tất HTTP call nhưng chỉ mượn JDBC connection trong 20 ms. Một task bất đồng bộ có thể dùng một executor thread, sau đó lại tranh connection với Tomcat worker. Pool là các **cửa giới hạn tài nguyên**, không có tỷ lệ 1:1 cố định.

| Pool hoặc tài nguyên | Giới hạn cái gì? | Khi bão hòa | Không nên nhầm với |
|---|---|---|---|
| Tomcat HTTP threads | Số worker phục vụ request Servlet đồng bộ | Request đợi hoặc bị từ chối theo connector/LB | Số socket, số JDBC connection |
| `ThreadPoolTaskExecutor` | Số task chạy và task đang xếp hàng | Queue tăng, task bị reject | Tomcat pool, message queue |
| HikariCP | Số JDBC connection một JVM có thể mượn đồng thời | `connectionTimeout`, pending tăng | DB CPU/IOPS, số truy vấn tối ưu |
| Reactor Netty HTTP pool | Kết nối HTTP tới đích/pool | Chờ acquire hoặc timeout | Java threads, connection RDS |
| CPU và RAM | Khả năng tính toán và memory/container | CPU throttling, OOMKilled, context switching | Concurrent requests |
| RDS/OSS/Redis quota | Năng lực dịch vụ downstream | Query chậm, throttling, 429/5xx | Pool size từng JVM |

Khi xuất hiện lỗi hiệu năng, hỏi **request đang mắc ở lớp nào** trước khi tăng bất kỳ pool nào.

## 3. Kiểm kê tài nguyên ECS, ACK, SAE và dependency

| Môi trường Alibaba Cloud | Kiểm tra | Tác động lên quyết định |
|---|---|---|
| **ECS** | Instance vCPU/RAM, băng thông, process khác, network/VPC, socket limit | Pool phải phù hợp phần tài nguyên thực còn dành cho JVM |
| **ACK** | `resources.requests`, `resources.limits`, CPU throttling, replica/HPA, maxSurge, node allocatable | Pod limit 2 CPU không có nghĩa được dùng 8 core của node |
| **SAE** | Instance CPU/memory, min/max instance, autoscaling và deployment rollout | Mỗi Java instance mở pool riêng |
| **Function Compute** | Memory, concurrency, timeout, warm/cold runtime | Nhiều execution environments tạo pool riêng, singleton chỉ trong một runtime |
| **RDS** | Instance family, engine/version, `max_connections`, `max_user_connections`, CPU/IOPS/locks | Số connection chịu được không đồng nghĩa số query nặng xử lý tốt |
| **Redis/Tair** | Command latency, memory, client model, connection/command limits | Không phải mọi client cần 1 TCP connection/Java thread |
| **OSS/OpenAPI** | Region, endpoint, QPS, rate limit, timeout, network egress | Pool HTTP lớn không giải quyết throttle ở server |

**Ví dụ giả lập xuyên suốt:** một Pod Spring Boot chạy trong ACK, CPU limit 2 vCPU và memory limit 4 GiB; HPA min 3/max 8; rolling update `maxSurge=2`; ứng dụng gọi RDS MySQL và OSS. Ban đầu xem xét Tomcat max 64, executor I/O core 8/max 16/queue 64, Hikari max 12, HTTP outbound pool max 32. Những con số này phải được benchmark để giữ hoặc thay đổi.

### 3.1. JVM nhìn thấy bao nhiêu CPU?

~~~java
public final class CapacityProbe {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        System.out.println("processors=" + runtime.availableProcessors());
        System.out.println("maxHeapBytes=" + runtime.maxMemory());
    }
}
~~~

JDK hiện đại hỗ trợ nhận biết giới hạn container, nhưng cần kiểm tra **phiên bản JDK và cgroup thật** trên ECS/ACK. `availableProcessors()` chỉ là tín hiệu đầu vào; CPU request và CPU limit trên Kubernetes khác nhau. Container còn dùng bộ nhớ ngoài heap: native stacks, metaspace, direct buffers, TLS/network buffers, JIT và native libraries. Vì thế Pod có thể bị `OOMKilled` dù heap chưa chạm `-Xmx`.

Khi CPU limit 2 vCPU, tạo 200 platform threads làm CPU-bound work không giúp JVM có thêm 198 CPU. Nếu CPU throttling cao, latency có thể tăng ngay cả khi thread pool còn worker rảnh.

## 4. Ba công thức nền tảng

### 4.1. Little's Law

Ở trạng thái tương đối ổn định:

\[
L = \lambda \times W
\]

`L` là số việc đồng thời trung bình, `λ` là throughput (việc/giây), `W` là thời gian trung bình một việc tồn tại trong phạm vi đo (giây).

**Ví dụ:** mỗi Pod phục vụ 100 request/giây, response time trung bình 0,3 giây. Số request in-flight trung bình xấp xỉ:

\[
L_{\mathrm{HTTP}}=100\times0{,}3=30
\]

Nếu mỗi request chỉ **giữ JDBC connection** khoảng 0,04 giây, nhu cầu connection bận trung bình gần:

\[
L_{\mathrm{JDBC}}=100\times0{,}04=4
\]

Không thể kết luận Tomcat phải đúng 30 threads hay Hikari đúng 4 connections: burst, p95/p99, query nặng, queue time, lock contention và retry thay đổi độ đồng thời thật. Công thức giúp lập giả thuyết để load test.

### 4.2. Ước lượng số platform threads cho CPU/I/O

Một công thức tham khảo:

\[
N_{\mathrm{threads}}\approx N_{\mathrm{CPU}}\left(1+
\frac{W_{\mathrm{wait}}}{C_{\mathrm{compute}}}\right)
\]

Nếu Pod có 2 vCPU và task chờ I/O dài gấp 5 lần thời gian dùng CPU, kết quả gợi ý ban đầu khoảng 12 threads. Đây là **heuristic**, không phải yêu cầu kỹ thuật bắt buộc. CPU-bound task thường nên giới hạn gần số core; I/O-bound có thể sử dụng thêm threads nếu downstream còn năng lực, có timeout và memory headroom.

### 4.3. Ngân sách JDBC connection trên toàn cụm

\[
C_{\mathrm{total}} =
N_{\mathrm{max\ instances}}\times C_{\mathrm{pool\ per\ instance}}
+C_{\mathrm{other}}+C_{\mathrm{reserve}}
\]

Ví dụ nhóm vận hành **giả định** ngưỡng sử dụng an toàn của RDS là **180 connections**. Hệ khác/batch dùng nhiều nhất 20; giữ 40 cho admin, migration và dự phòng; HPA có thể có 8 Pod cộng 2 Pod surge = **10 Pod**.

\[
C_{\mathrm{pool\ per\ Pod}}\le
\left\lfloor\frac{180-20-40}{10}\right\rfloor=12
\]

Nếu `maximumPoolSize=12`, mười Pod có thể dùng 120 connections; cộng 20 khác và 40 dự phòng bằng 180. Nếu một lập trình viên chọn `maximumPoolSize=40` vì chỉ đang có 3 Pod, lúc scale/rollout có thể thành 400 connections **trước cả các nguồn khác**.

**180 là số giả định để thực hành, không phải giá trị mặc định của Alibaba Cloud RDS.** Giới hạn `max_connections` thay đổi theo engine, edition, loại instance và cấu hình. RDS có thể hết CPU/IOPS trước khi chạm ngưỡng kết nối.

## 5. Cấu hình Tomcat trong Spring Boot

Dành cho Spring Boot 3.x dùng **Servlet stack với Tomcat và platform threads**:

~~~yaml
server:
  tomcat:
    threads:
      max: 64
      min-spare: 8
    max-connections: 1024
    accept-count: 128
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

| Thuộc tính | Ý nghĩa | Cần tránh |
|---|---|---|
| `threads.max` | Số request workers tối đa | Đồng nhất với JDBC pool |
| `threads.min-spare` | Số workers rảnh tối thiểu | Đặt gần max khi workload rất nhỏ mà không đo |
| `max-connections` | Số kết nối Tomcat có thể quản lý qua connector | Hiểu là active requests hoặc số query |
| `accept-count` | Độ dài hàng chờ kết nối khi connector chịu tải | Xem như application-level queue/backpressure |
| `shutdown=graceful` | Thoát êm trong giai đoạn shutdown | Quên đồng bộ LB draining và termination grace |

Tăng `threads.max` từ 64 lên 500 có thể tạo thêm hàng trăm request **đợi Hikari pool 12**, làm memory và p99 latency tệ hơn. Nếu thấy request worker bận nhưng RDS CPU thấp, cần trace để xem thread bị chặn ở `getConnection()`, HTTP call, synchronized lock hay tác vụ CPU.

Mô hình WebFlux/Netty, Servlet async hoặc Java virtual threads có semantics khác; không áp các property trên máy móc.

## 6. Cấu hình executor riêng cho tác vụ nền

Spring `ThreadPoolTaskExecutor` hỗ trợ `@Async`, xử lý nền và các jobs được submit. Ví dụ cho blocking I/O nhỏ:

~~~java
package sample.tuning;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class WorkerPoolConfig {

    @Bean(name = "cloudIoExecutor")
    public ThreadPoolTaskExecutor cloudIoExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("cloud-io-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(64);
        executor.setKeepAliveSeconds(60);

        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        executor.initialize();
        return executor;
    }
}
~~~

~~~java
package sample.tuning;

import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class InvoiceWorker {

    @Async("cloudIoExecutor")
    public CompletableFuture<String> process(String objectKey) {
        // Thực tế: có timeout, giới hạn payload, retry/idempotency.
        return CompletableFuture.completedFuture("processed:" + objectKey);
    }
}
~~~

### 6.1. Core, max và queue có quan hệ rất cụ thể

Với executor dựa trên `java.util.concurrent.ThreadPoolExecutor`:

1. Khi số threads dưới `corePoolSize`, executor thường tạo worker.
2. Đạt core thì task tiếp theo ưu tiên vào **queue** nếu queue còn chỗ.
3. Khi queue đầy, executor mới mở rộng dần tới `maxPoolSize`.
4. Khi thread và queue đều đầy, task bị **rejected**.

Vì vậy `core=8, max=64, queue=100000` rất có thể tích nhiều task chờ rất lâu mà hiếm khi chạm 64 workers. Hàng chờ vô hạn có thể che quá tải, tăng RSS và tạo latency vô hạn.

| Quyết định | Rủi ro nếu sai |
|---|---|
| `corePoolSize` quá cao | Platform threads chiếm memory và gây contention |
| `maxPoolSize` quá cao | Dồn nhiều tác vụ vào cùng RDS/OSS/OpenAPI |
| `queueCapacity` quá lớn | Memory/queue latency tăng, SLO mất kiểm soát |
| Không xử lý rejection | Lỗi 500 mơ hồ hoặc mất task |
| Dùng `CallerRunsPolicy` tùy tiện | Task quay lại chạy trên Tomcat thread, gây chậm API |
| Dùng `DiscardPolicy` cho job quan trọng | Công việc bị bỏ âm thầm |

Với API đồng bộ, rejection nên được ánh xạ thành 429/503 theo hợp đồng, kèm hướng dẫn retry có backoff. Với job bắt buộc phải xử lý, nên **ghi việc vào queue bền vững** thay vì phụ thuộc hàng chờ trong RAM của một JVM.

### 6.2. Tách pool theo bản chất công việc

- **CPU-bound:** render PDF/ảnh, mã hóa, nén, parse dữ liệu lớn; giới hạn gần năng lực vCPU, thử thêm threads bằng benchmark.
- **Blocking I/O-bound:** gọi OSS, HTTP SDK, JDBC; dùng worker pool và bulkhead riêng theo downstream.
- **Scheduled:** cron/reconciliation; tránh dùng chung với request hot path.
- **Message consumer:** RocketMQ, EventBridge handler hoặc workers; giới hạn riêng theo số queue, throughput, retry và phụ thuộc DB/HTTP.

Nhiều executor khác nhau tạo ra **tổng số threads lớn hơn**; không được quên cộng native thread memory vào ngân sách Pod.

## 7. `@Async`, transaction và context propagation

`@Async` thường chạy qua Spring proxy. **Self-invocation** trong cùng một object có thể không đi qua proxy nên vẫn chạy đồng bộ. Ngoài ra, transaction `@Transactional` trong request thread không tự đi qua thread của executor; JPA `EntityManager` không thread-safe. Nên truyền ID/DTO bất biến rồi mở transaction đúng phạm vi trong worker.

MDC, SecurityContext và tracing context cũng **không tự động truyền an toàn** khi reuse platform threads. Ví dụ truyền MDC:

~~~java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class MdcDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable delegate) {
        Map<String, String> submitted = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (submitted == null) MDC.clear();
                else MDC.setContextMap(submitted);
                delegate.run();
            } finally {
                if (previous == null) MDC.clear();
                else MDC.setContextMap(previous);
            }
        };
    }
}
~~~

Có thể gọi `executor.setTaskDecorator(new MdcDecorator())` trước `initialize()`. Ví dụ này **chỉ truyền MDC**; không tự truyền Spring Security hoặc OpenTelemetry context. Phải dùng đúng context propagation cho thư viện và xóa ThreadLocal khi task kết thúc để không lộ dữ liệu giữa request.

## 8. HikariCP: JDBC pool cho Alibaba Cloud RDS

Với Spring Boot có HikariCP trên classpath, cấu hình ban đầu cho Pod minh họa:

~~~yaml
spring:
  datasource:
    # url/username/password lấy từ secret store hoặc cấu hình an toàn
    hikari:
      pool-name: order-rds
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 1500
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

Các giá trị thời gian trong Hikari ở ví dụ là **mili giây**. `max-lifetime=1500000` tương đương 25 phút, chỉ phù hợp khi server/proxy idle lifetime và policy kết nối đã được kiểm tra; nếu network cắt connection sớm hơn thì phải giảm/chỉnh cùng keepalive theo tài liệu.

| Thuộc tính | Giải thích |
|---|---|
| `maximumPoolSize` | Số JDBC connection tối đa **mỗi JVM** |
| `minimumIdle` | Số idle connection Hikari cố duy trì; không phải giới hạn cứng |
| `connectionTimeout` | Thời gian chờ **mượn** connection; khác SQL query timeout |
| `validationTimeout` | Thời gian kiểm tra connection còn hợp lệ |
| `idleTimeout` | Thời gian idle trước khi có thể retire connection vượt mức minimumIdle |
| `maxLifetime` | Tuổi tối đa connection trong pool, nên ngắn hơn giới hạn hạ tầng bên ngoài |
| `keepaliveTime` | Keepalive cho idle connection khi được hỗ trợ và cấu hình hợp lệ |

Mặc định nếu không cấu hình `minimumIdle`, Hikari có thể duy trì một lượng idle gần `maximumPoolSize`. Giảm `minimumIdle` có thể giảm số session nhàn rỗi khi scale-out, đổi lại có thể tốn thêm thời gian tạo connection khi burst.

`maxLifetime` không hủy ngay connection đang phục vụ transaction; pool retire khi connection được trả/đủ điều kiện. `keepaliveTime` không làm query lâu hay transaction treo tự hồi phục.

### 8.1. Pool nhỏ có thể cho throughput tốt hơn pool lớn

Số connection nhiều không đồng nghĩa database chạy query nhanh hơn. RDS bị giới hạn CPU, IOPS, memory, lock contention và các session/connections khác. Khi Hikari 12/12 active, cần quan sát:

- `hikaricp.connections.pending` có tăng không?
- Thời gian **mượn connection** và **giữ connection** tăng ở đâu?
- RDS `Threads_running`, CPU/IOPS, slow query, lock waits thế nào?
- Có transaction gọi HTTP/OSS khi đang mở transaction DB không?
- Có query N+1, thiếu index, connection leak hay query timeout không?

Nếu RDS đang bão hòa 95% CPU, tăng Hikari 12 → 48 thường làm contention và p99 nặng hơn. HikariCP khuyến nghị tránh over-provision connection pool và sizing dựa trên năng lực database đo thực tế.

### 8.2. Connection budget phải có thêm các nguồn khác

Nếu một JVM sử dụng **hai DataSource**, có thể có **hai Hikari pools**. Batch worker, migration, dashboard, admin, DMS và các service khác đều có thể kết nối cùng RDS. Khi autoscaling, đừng chỉ nhân số replica hiện tại; tính **HPA max + rollout surge + mọi consumers + reserve**.

| Nguồn | Worst-case connections trong ví dụ |
|---|---:|
| 10 API Pods × 12 | 120 |
| Batch + dashboard + dịch vụ khác | 20 |
| Ngân sách dự phòng | 40 |
| **Tổng ngưỡng an toàn giả định** | **180** |

Thực tế phải kiểm tra `max_connections` và `max_user_connections` trên đúng RDS instance/engine. Dùng Connection budget thấp hơn giới hạn vật lý nếu benchmark cho thấy RDS đạt trần CPU/IOPS từ trước.

## 9. Vì sao phải rút ngắn thời gian giữ connection?

Một thiết kế nguy hiểm:

~~~java
@Transactional
public void saveAndCallRemote(Order order) {
    orderRepository.save(order);

    // Có thể phải đợi HTTPS/OSS nhiều giây ngay trong transaction.
    paymentClient.notifyExternalService(order.id());
}
~~~

Tùy thời điểm JPA thực hiện SQL và driver cấp connection, transaction này có thể giữ JDBC connection trong suốt lời gọi network. Với nhiều requests đồng thời, Hikari active nhanh chóng chạm trần dù RDS CPU tương đối thấp.

Hướng cải tiến:

~~~java
@Transactional
public void saveOrderAndOutbox(Order order) {
    orderRepository.save(order);
    outboxRepository.save(OrderCreatedEvent.from(order));
}

// Worker đọc transactional outbox rồi phát message/gọi HTTP
// sau khi transaction local đã commit, có retry và idempotency.
~~~

**Transactional outbox** giúp ghi dữ liệu nghiệp vụ và ý định gửi event trong cùng transaction DB; worker thực hiện side effect sau đó. Cần có idempotency và đối soát, không giả định gửi event/HTTP là atomic với database.

Tránh giữ `ResultSet`/`Stream`/connection lâu, tránh N+1 queries, tối ưu index và dùng `try-with-resources` cho JDBC thủ công. Phân biệt **connection leak** (không trả connection) với **connection bị giữ lâu hợp lệ** (transaction chậm).

## 10. HTTP connection pool khi gọi OSS, OpenAPI và dịch vụ ngoài

Outbound HTTP sử dụng TCP/TLS connection riêng, khác JDBC. Tạo SDK HTTP client mới cho mỗi request có thể tăng DNS/TLS handshake, số socket `TIME_WAIT`, tiêu thụ ephemeral ports hoặc gây áp lực lên SNAT/NAT Gateway.

### 10.1. WebClient/Reactor Netty với giới hạn rõ ràng

Ví dụ dùng Spring WebClient với Reactor Netty trên classpath:

~~~java
package sample.tuning;

import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class HttpClientPoolConfig {

    @Bean(destroyMethod = "dispose")
    public ConnectionProvider upstreamPool() {
        return ConnectionProvider.builder("cloud-upstream")
                .maxConnections(32)
                .pendingAcquireMaxCount(64)
                .pendingAcquireTimeout(Duration.ofMillis(800))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .build();
    }

    @Bean
    public WebClient cloudWebClient(ConnectionProvider upstreamPool) {
        HttpClient http = HttpClient.create(upstreamPool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .responseTimeout(Duration.ofSeconds(8));

        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(http))
                .build();
    }
}
~~~

| Thiết lập | Ý nghĩa |
|---|---|
| `maxConnections=32` | Giới hạn connection trong một pool theo remote host/đích thực tế |
| `pendingAcquireMaxCount=64` | Số yêu cầu mượn connection được xếp hàng tối đa |
| `pendingAcquireTimeout=800 ms` | Thời gian chờ mượn connection |
| `CONNECT_TIMEOUT_MILLIS=3000` | Timeout kết nối TCP |
| `responseTimeout=8 s` | Timeout giai đoạn response theo Reactor Netty |
| `maxIdleTime` / `maxLifeTime` | Giới hạn reuse connection nhàn rỗi/quá tuổi |

**Quan trọng:** Reactor Netty có thể quản lý các connection pools **theo remote host**; `maxConnections=32` không đồng nghĩa toàn JVM chỉ dùng 32 sockets nếu gọi nhiều host. Deadline nghiệp vụ toàn request cũng khác từng timeout ở code: nếu API có SLO 2 giây, một response timeout 8 giây là quá dài cho luồng đó và cần chỉnh.

Spring MVC gọi `WebClient.block()` vẫn chiếm Tomcat thread trong lúc chờ. Trong Spring WebFlux, không chạy JDBC blocking hoặc SDK synchronous trực tiếp trên event loop; cần chuyển sang bounded worker scheduler thích hợp hoặc chọn kiến trúc Servlet theo workload. Không coi WebClient là giải pháp tự động cho mọi vấn đề blocking.

### 10.2. SDK Alibaba Cloud có client/pool riêng

SDK OSS Java, ECS/OpenAPI Java SDK, message client và Redis client có thể dùng transport riêng; chúng **không tự chia sẻ** connection provider của WebClient. Cần đọc tài liệu của đúng SDK/phiên bản, cấu hình connection/timeout/retry trên transport đó, dùng client vòng đời dài khi được hỗ trợ và đóng đúng lúc shutdown.

## 11. Network/VPC cũng đặt giới hạn kết nối

Khi triển khai trên Alibaba Cloud, cần nhìn thêm:

- **Private/public endpoint và Region**: kết nối RDS cùng VPC qua endpoint nội bộ khi phù hợp; cross-region tăng latency và chi phí.
- **SNAT/NAT Gateway và ephemeral ports**: quá nhiều outbound connections mới có thể làm cạn cổng/connection tracking.
- **File descriptors**: số socket mở lớn có thể dẫn tới `Too many open files`.
- **DNS**: cache quá lâu có thể giữ IP không còn hiệu lực sau chuyển đổi endpoint/failover.
- **Proxy/ALB/SLB idle timeout**: connection trong pool có thể bị network trung gian đóng; cần keepalive/validation hợp lý.
- **TLS handshakes**: tạo/kết thúc connection liên tục làm tăng CPU và latency.
- **Bandwidth/packet loss**: mở thêm connection không vượt được giới hạn vật lý.

Không chọn endpoint chỉ vì tên `internal` có vẻ nhanh: client phải thực sự ở mạng có route tới endpoint. Nếu ứng dụng đặt trong ACK và truy cập OSS qua internet/NAT, cần xác định topography và chi phí trước khi tăng pool.

## 12. Timeout và retry phải đi cùng deadline toàn cục

| Timeout | Tình huống | Phân biệt |
|---|---|---|
| HTTP request deadline | API phải trả kết quả trong ví dụ 2 s | Giới hạn toàn bộ workflow |
| Executor queue wait | Task được phép xếp hàng không quá thời gian hợp lệ | Không phải `keepAliveSeconds` |
| Hikari connection timeout | Chờ mượn DB connection 1,5 s | Không kiểm soát SQL chạy lâu |
| JDBC statement/query timeout | Giới hạn query | Tùy driver/database và cách cancellation |
| HTTP connect timeout | Mở TCP/TLS tới endpoint | Chưa bao gồm mọi thời gian xử lý upstream |
| HTTP read/response timeout | Chờ dữ liệu phản hồi | Không chắc server chưa xử lý thao tác ghi |
| Retry total budget | Tổng thời gian và attempts cho các lần thử | Cần nằm trong deadline bên ngoài |

Ví dụ API có SLO 2 s **không thể** dùng toàn bộ `1,5 s` chờ Hikari, `8 s` chờ HTTP, rồi retry ba lần mà vẫn đáp ứng. Hãy phân bổ ngân sách thời gian theo critical path và hủy/báo lỗi khi deadline hết.

### 12.1. Retry storm khuếch đại pool pressure

Nếu middleware A, HTTP client B và SDK C đều retry tối đa 3 lần, trong trường hợp xấu có thể nhân số lần gọi tới downstream lên nhiều lần. Khi RDS hoặc OSS đang chậm, retries đồng loạt làm pending queue tăng và recovery chậm hơn.

- Chọn **một tầng chịu trách nhiệm retry** cho một thao tác, nếu có thể.
- Giới hạn attempts và tổng thời gian, dùng exponential backoff + jitter.
- Chỉ retry lỗi thực sự tạm thời; 400 sai tham số và 403 thiếu quyền không tự hết.
- Với thao tác có side effect, phải có **idempotency/đối soát trạng thái** trước khi gọi lại.
- Áp dụng circuit breaker, rate limit và **concurrency bulkhead** để không kéo sập dependency khác.

## 13. Giới hạn concurrency ở tầng nghiệp vụ

Một semaphore tách biệt với Tomcat/HTTP pool có thể bảo vệ dependency khi nhiều loại request cùng gọi tới một upstream:

~~~java
package sample.tuning;

import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class CloudCallGate {
    private final Semaphore permits = new Semaphore(12);

    public String run(CloudOperation operation) throws Exception {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new TooBusyException("Cloud dependency saturated");
        }
        try {
            return operation.call(); // Lời gọi cần timeout riêng.
        } finally {
            permits.release();
        }
    }

    @FunctionalInterface
    public interface CloudOperation {
        String call() throws Exception;
    }

    public static class TooBusyException extends RuntimeException {
        public TooBusyException(String message) {
            super(message);
        }
    }
}
~~~

Semaphore trên giới hạn **12 lời gọi đồng thời trong một JVM**, không phải 12 QPS và không phải giới hạn toàn cluster. Với 10 Pod, worst-case có thể là 120 lời gọi concurrent. Nếu upstream có quota QPS, thêm rate limiter; với reactive flow dùng cơ chế non-blocking tương ứng để không chặn event loop. Mapping `TooBusyException` thành 429 hoặc 503 cần nhất quán với hợp đồng API.

## 14. RDS, Redis/Tair, queue và scheduler là các loại phụ thuộc khác nhau

### 14.1. RDS connection và query capacity

Trên RDS MySQL, có thể kiểm tra bằng SQL chẩn đoán khi được cấp quyền:

~~~sql
SELECT @@max_connections AS max_connections;
SHOW STATUS LIKE 'Threads_connected';
SHOW STATUS LIKE 'Threads_running';
SHOW STATUS LIKE 'Max_used_connections';
SHOW GLOBAL STATUS LIKE 'Aborted_connects';
~~~

`Threads_connected` là số client sessions đang mở; `Threads_running` cho biết threads đang xử lý. Không kết luận DB đã khỏe chỉ vì connections ít; phải xem slow queries, CPU, IOPS, lock waits và memory. `max_user_connections` có thể giới hạn theo tài khoản DB trước khi chạm `max_connections` toàn instance.

### 14.2. Redis/Tair không đồng nhất với JDBC

Một Redis client như Lettuce có thể quản lý event loop và nhiều requests in-flight qua connection theo mô hình của nó; Jedis và Redisson lại có cơ chế pooling riêng theo phiên bản. Không lấy số Tomcat threads làm số Redis connections. Nên đo command latency, hot key, cache hit, queue, network và client metrics trước khi tăng connections.

### 14.3. RocketMQ/EventBridge

Consumer threads/concurrency cần dựa trên khả năng CPU, số queue, tốc độ downstream, retry/dead-letter, idempotency và số consumer instances. Nếu mỗi message gọi RDS, tổng consumer concurrency cùng các HTTP requests có thể tranh **chung Hikari pool**. Không để một batch worker chạy hàng nghìn message đồng thời làm API đọc mất khả năng truy cập database.

### 14.4. `@Scheduled` jobs

Job theo cron chạy trên mọi Pod có thể tạo thác truy vấn cùng thời điểm. Tùy hệ thống, cần job coordinator, leader election/lease, distributed lock chính xác hoặc managed scheduler. Scheduler pool nên có giới hạn riêng; không cho job chậm chặn các tác vụ cần chạy đúng hạn.

## 15. Java 21 virtual threads

Java 21 giới thiệu virtual threads giúp nhiều tác vụ chờ I/O mà không cần tạo một platform thread cho mỗi tác vụ. Với phiên bản Spring Boot hỗ trợ:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
  main:
    keep-alive: true
~~~

Chỉ sử dụng trên **JDK 21+** và đánh giá tương thích framework/driver. Khi bật virtual threads, một số thuộc tính thread pool truyền thống như Tomcat worker/max-size có thể không còn tác dụng theo cách platform threads. Spring Boot còn lưu ý virtual threads là daemon threads trong một số ngữ cảnh; `spring.main.keep-alive=true` hữu ích cho ứng dụng dựa vào scheduled tasks để giữ JVM sống.

**Virtual threads không làm tăng CPU, RDS connections, HTTP quotas hoặc băng thông.** Mười nghìn virtual threads cùng mượn 12 Hikari connections vẫn có thể tạo hàng nghìn tác vụ chờ. Có thể gặp **pinned virtual threads** hoặc blocking trong native/monitor code tùy JDK/library; cần đo bằng JFR/JDK tools và benchmark p99, GC, RSS, DB pending trước khi bật rộng rãi.

## 16. HPA, rolling update và tối ưu theo toàn cụm

~~~mermaid
flowchart LR
    A["Traffic tăng"] --> B["ACK HPA / SAE autoscaling"]
    B --> C["Replica tăng"]
    C --> D["Tổng Hikari + HTTP pools tăng"]
    D --> E["RDS / OSS / Redis load tăng"]
    E --> F["Latency + retries tăng"]
    F --> A
    G["Global budget + bulkhead + timeout"] -. "Ngăn vòng lặp" .-> D
~~~

ACK HPA có thể scale theo CPU, memory hoặc custom metrics. Khi tất cả threads đang **chờ RDS**, CPU Pod có thể thấp nhưng p99 cao. Nếu HPA scale thêm Pod mà RDS đã chậm, tổng connection/retry sẽ tăng áp lực lên DB. Do đó **HPA maxReplicas, rollout surge và connection budget phải được duyệt cùng nhau**.

Manifest rút gọn minh họa request/limit của Pod và surge:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 35
      containers:
        - name: order-api
          image: registry.example.invalid/order-api:1.0
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
~~~

Image ở ví dụ là placeholder, không phải image thật để deploy. `requests.cpu=500m` và `limits.cpu=2` có ý nghĩa khác nhau; Pod không được đảm bảo dùng liên tục 2 CPU nếu node thiếu capacity, nhưng không được vượt limit theo cách bình thường. ACK còn cần node allocatable cho system daemons. HPA tối đa 8 Pod là một resource/setting khác; không suy ra từ `replicas:3`.

Khi scale down/rolling update, cần graceful shutdown, readiness phù hợp, draining LB/Ingress, hoàn thành/ghi lại tasks và đóng JDBC/HTTP clients. Tránh liveness phụ thuộc chặt vào RDS khiến toàn bộ Pod bị restart khi database gặp lỗi tạm thời.

## 17. Observability trên Java và Alibaba Cloud

Không thể tuning bằng trực giác khi không thấy thời gian chờ. Nên thu thập metric/tracing ở ba lớp: **app/JVM**, **cloud dependency** và **quy mô deployment**.

| Lớp | Metrics cần xem | Tín hiệu bão hòa |
|---|---|---|
| Tomcat | Active/max threads, requests, response p95/p99, 5xx | Threads chạm max, request latency tăng |
| Executor | Active/core/max, queue length, task wait, rejected | Queue dài, task chờ lâu, reject tăng |
| Hikari | `hikaricp.connections.active`, `idle`, `pending`, `max`, `timeout` | Pending > 0 kéo dài, active sát max |
| HTTP outbound | Active/pending connection, connect/read/acquire timeout, 429/5xx | Chờ acquire, socket churn, throttling |
| RDS | CPU/IOPS, sessions, max connections, slow queries, lock waits | Query latency cao hoặc `Too many connections` |
| Redis/Tair | Command latency, hot keys, connections, cache hit rate | Cache thành nút thắt |
| JVM/container | RSS, heap, GC pause, native threads, CPU throttling, OOM | Thread/memory tăng, latency bất ổn |
| Scaling | HPA replica count, deploy surge, pending Pods | Replica tăng kéo tổng pool vượt budget |
| Chi phí | ECS/ACK/SAE size, RDS tier, NAT/network, ARMS/SLS | Chi phí tăng nhưng throughput không cải thiện |

### 17.1. Spring Boot Actuator/Micrometer

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-api
~~~

Để dùng `/actuator/prometheus` cần dependency `spring-boot-starter-actuator` và `micrometer-registry-prometheus` tương thích. Endpoint metrics phải được bảo vệ bằng network/auth; không công khai toàn bộ quản trị app lên Internet.

### 17.2. ARMS/CloudMonitor của Alibaba Cloud

Tài liệu ARMS Application Monitoring công bố theo dõi thread pool, connection pool và JVM, nhưng **cần kiểm tra edition và agent version**. Theo tài liệu agent 4.1.x, có metric như `arms_thread_pool_active_thread_count`, `arms_thread_pool_queue_size`, `arms_connection_pool_connection_count` và `arms_connection_pool_pending_request_count` ở những framework được hỗ trợ.

CloudMonitor/RDS cho phép theo dõi connection usage, CPU, IOPS và các chỉ số liên quan; trong MySQL có `Threads_connected` và `Threads_running`. Không giả định tên metric của Micrometer và ARMS giống nhau; dashboard phải dựa trên metric thực sự tồn tại ở môi trường sử dụng.

## 18. Chẩn đoán sự cố dựa trên triệu chứng

| Triệu chứng | Nghi vấn đầu tiên | Kiểm tra / hành động |
|---|---|---|
| CPU Pod 15%, HTTP p99 cao, Hikari pending tăng | Transaction giữ connection/lock/leak | Trace thời gian mượn/giữ JDBC, thread dump, slow query |
| CPU Pod 95%, tăng threads làm p99 xấu hơn | CPU-bound, GC, throttling, lock | Giảm concurrency, profiling, điều chỉnh CPU/memory |
| RDS `Too many connections` sau HPA scale | Per-Pod Hikari quá lớn | Tính tổng pools theo max replicas + surge + batch |
| Executor queue tăng, maxPoolSize ít khi được dùng | Queue quá lớn khiến thread không mở rộng | Thu nhỏ queue, quan sát rejection, xác định task service time |
| OSS HTTP timeout và nhiều socket mới | Tạo client mỗi request/SNAT hoặc DNS issue | Reuse client, per-host pool, kiểm tra NAT/VPC/FD |
| RDS CPU 100%, Hikari pending nhiều | Query/IOPS/lock là nút thắt | Tối ưu index/transaction, giảm concurrency, cân nhắc nâng DB |
| `@Async` vẫn chạy trong request thread | Self-invocation hoặc cấu hình proxy | Kiểm tra bean, `@EnableAsync`, executor name và thread name |
| Bật virtual threads nhưng pool DB vẫn nghẽn | DB capacity không đổi | Bulkhead, ngắn transaction, tối ưu RDS |
| RSS gần 4 GiB, heap còn thấp | Native stack/direct buffers/metaspace | Heap/native profiling, giảm threads/queue hoặc tăng RAM |
| Chậm sau scale nhưng CPU thấp | Nút thắt downstream hoặc queueing | Trace và đo RDS/HTTP, không tự tăng replica thêm |

### 18.1. Lỗi Hikari bị hiểu sai

`SQLTransientConnectionException: Connection is not available, request timed out` thường chỉ ra **không lấy được connection trong thời hạn chờ**, chưa đủ để kết luận “phải tăng maximumPoolSize”. Nếu RDS đang bão hòa, tăng pool làm bệnh nặng hơn; nếu connection leak, cần sửa việc trả connection.

### 18.2. Lỗi executor bị che khuất

`RejectedExecutionException` hoặc `TaskRejectedException` khi queue đầy có thể là **cơ chế bảo vệ thành công**. Hãy trả lỗi/ghi job bền vững phù hợp thay vì tự gửi lại task vô hạn, làm hệ thống sập.

## 19. Quy trình load test và tối ưu lặp

### Bước 1. Chọn SLO và workload thực

Ví dụ mục tiêu thử nghiệm: p95 < 300 ms ở 100 req/s/Pod, p99 < 800 ms với burst, error rate < 1%, không vượt ngưỡng an toàn RDS và không có OOM. Đây chỉ là SLO **minh họa**; mỗi API và tenant có yêu cầu riêng.

Chọn tỷ lệ GET/POST, số SQL request, payload bytes, OSS access và dependency latency gần thực tế. Nếu benchmark chỉ GET từ cache, kết quả không nói được hiệu năng thao tác ghi RDS.

### Bước 2. Ghi baseline

Đo QPS, p50/p95/p99, 5xx, CPU/RSS/GC, thread count, Tomcat active, executor queue/reject, Hikari active/pending, HTTP pending/acquire timeout, RDS CPU/IOPS/connections, HPA replica count. Chạy trên sandbox có cỡ Pod/RDS/network tương đương production khi có thể.

### Bước 3. Tăng tải theo nấc

Ví dụ 25 → 50 → 100 → 150 req/s/Pod, có warm-up trước khi ghi kết quả; giữ mỗi nấc đủ lâu để quan sát metric. Công cụ có thể là k6, Gatling hoặc JMeter. Kiểm tra stability của upstream giả lập và traffic model.

### Bước 4. Mỗi lần thay một giả thuyết

| Lần đo | Tomcat max | Executor core/max/queue | Hikari max | Mục tiêu |
|---|---:|---|---:|---|
| Baseline | 64 | 8 / 16 / 64 | 12 | Xác định nút thắt |
| A | 32 | 8 / 16 / 64 | 12 | Giảm worker; kiểm tra queue và CPU |
| B | 64 | 8 / 12 / 32 | 12 | Thử overload rejection sớm hơn |
| C | 64 | 8 / 16 / 64 | 8 | Xem pool nhỏ hơn có cải thiện RDS không |
| D | 64 | 8 / 16 / 64 | 12 | Giữ pool, tối ưu query/transaction rồi đo lại |

Các lần đo **khởi đầu từ baseline riêng**, không cộng dồn cấu hình mà không ghi lại. So sánh throughput, p95/p99, error%, RDS CPU/IOPS, RSS/GC, network và cost.

### Bước 5. Chạy soak, spike, rollout và failure test

- **Soak 30–120 phút:** phát hiện memory creep, connection leak, giữ connection quá lâu.
- **Spike:** kiểm tra queue, throttle, reject và thời gian hồi phục.
- **Rollout/HPA:** scale 3 → 8 Pod và triển khai surge, quan sát tổng RDS sessions.
- **Downstream failure injection:** dùng fake HTTP/DB adapter hoặc môi trường cô lập để mô phỏng timeout/429/5xx.
- **Scale-down:** kiểm tra kết thúc tác vụ, graceful shutdown và giải phóng connections.

Không gây lỗi network hay stress test lên tài nguyên production khi chưa có phạm vi kiểm soát.

## 20. Bài thực hành: tối ưu ứng dụng quản lý đơn hàng trên ACK

**Bối cảnh:** Spring Boot API tạo đơn hàng vào RDS MySQL, gọi dịch vụ thanh toán giả lập và lưu hóa đơn vào OSS. Chạy trên ACK với 2 vCPU/4 GiB mỗi Pod, HPA 3–8 replica và rolling update surge 2.

**Nhiệm vụ:**

1. Thiết lập cấu hình Tomcat 64 threads, `cloudIoExecutor` 8/16/64, Hikari max 12/minIdle 2 và HTTP pool 32 trên môi trường sandbox.
2. Kiểm tra `Runtime.availableProcessors()`, CPU limit thực và memory headroom của Pod.
3. Với ngân sách RDS giả định 180, 20 connections cho service khác và 40 dự phòng, tính được tối đa **12 JDBC connections/Pod** khi có thể tồn tại 10 Pod.
4. Bật Actuator/Micrometer và ARMS hoặc CloudMonitor, đo p95/p99 và 4 loại pending/queue.
5. Gửi 100 req/s/Pod với workload 70% GET, 20% POST order, 10% read hóa đơn; ghi số liệu.
6. Thử Hikari max 8 so với 12; giải thích bằng RDS CPU/IOPS/lock wait và thời gian giữ connection.
7. Cố ý gọi remote HTTP trong transaction trên sandbox, sau đó chuyển sang transactional outbox và so sánh mức Hikari pending.
8. Giả lập outbound 429/503, kiểm tra retry budget và bulkhead; xác minh queue/rejection hữu hạn.
9. Thử scale-out và rolling update khi đang có tải, kiểm tra connection budget.
10. Dọn object OSS, metadata test và hạ tầng tạm; ghi lại bảng trước/sau cùng cost tương đối.

**Tiêu chí đạt:** không có `Too many connections`, không bị OOM, queue không tăng vô hạn, p95/p99 đáp ứng SLO đã đặt, retry không khuếch đại tải, total connections vẫn nằm trong ngân sách khi scale và có bằng chứng số đo.

## 21. Những lỗi thiết kế thường gặp

1. Đặt Tomcat, executor, Hikari và outbound HTTP pool cùng một con số vì nghĩ chúng tương đương.
2. Dùng vCPU của **node ECS** để sizing Pod có CPU limit thấp hơn.
3. Chỉ tính kết nối theo số Pod hiện tại, quên `maxReplicas`, rollout surge, worker và migrations.
4. Tăng Hikari khi query chậm do index/lock/IOPS hoặc transaction giữ connection lâu.
5. Tạo queue không giới hạn để tránh bị reject, đẩy overload thành latency lớn và OOM.
6. Bật `CallerRunsPolicy` trong luồng HTTP mà không nhận ra task nặng sẽ chiếm Tomcat worker.
7. Giữ `@Transactional` qua HTTP/OSS call hoặc đẩy entity lazy JPA sang `@Async`.
8. Khởi tạo HTTP SDK client mỗi request, khiến TLS/SNAT/FD bị tiêu hao.
9. Retry nhiều tầng mà không kiểm soát idempotency và deadline.
10. Bật Java virtual threads rồi bỏ giới hạn JDBC/HTTP concurrency.
11. Dùng một executor cho CPU render, I/O nền, cron và message consumers.
12. Chỉ xem average latency/CPU, bỏ qua p99, pending và throttling.
13. Dùng cấu hình của laptop 8 core cho Pod production 1–2 core.
14. Không giám sát native memory ngoài heap hoặc connection churn khi HPA scale.
15. Không chuẩn bị graceful shutdown, readiness và đóng pool khi rolling update.

## 22. Checklist vận hành trước production

- [ ] Biết chính xác JDK, Spring Boot, CPU/memory limit, số Pod/instance tối đa và native memory headroom.
- [ ] Có SLO/QPS, latency p50/p95/p99, error rates và workload model thực tế.
- [ ] Phân tách HTTP workers, async executors, DB pool, outbound HTTP pool và message/scheduler workers.
- [ ] Executor có queue hữu hạn, rejection policy và timeout/backpressure rõ ràng.
- [ ] Hikari `maximumPoolSize` nằm trong ngân sách RDS tính theo max replicas + surge + other clients + reserve.
- [ ] `minimumIdle`, `idleTimeout`, `maxLifetime` và `keepaliveTime` phù hợp với RDS/network lifecycle.
- [ ] Transaction ngắn, SQL/JDBC connections được trả đúng; không giữ qua outbound network.
- [ ] HTTP/OSS/OpenAPI SDK clients được tái sử dụng, đóng đúng vòng đời và có connect/read/acquire timeouts.
- [ ] Rate limiting, concurrency bulkheads và retry budgets được kiểm tra khi downstream chậm.
- [ ] VPC/SNAT/FD/DNS/TLS và endpoint/Region được xác minh cho topology thực.
- [ ] ARMS/Actuator/CloudMonitor thực sự xuất metrics về threads, queues, Hikari pending, RDS sessions, CPU throttling.
- [ ] Đã load test, soak, spike, rollout và kiểm thử hồi phục trong sandbox.
- [ ] Có cấu hình rollback và theo dõi chi phí trước/sau thay đổi.

## 23. Câu hỏi tự kiểm tra

1. Vì sao `server.tomcat.threads.max=100` không có nghĩa Hikari nên là 100?
2. Nếu Pod 2 vCPU chủ yếu chờ I/O, công thức ước lượng thread có hạn chế nào?
3. `Hikari connectionTimeout` khác `SQL query timeout` và HTTP `responseTimeout` thế nào?
4. Với RDS budget 180, other clients 20, reserve 40, max 8 Pod và surge 2, pool mỗi Pod không nên vượt bao nhiêu theo ngân sách?
5. Vì sao executor có `core=8, max=64` vẫn có thể không tạo 64 threads nếu queue không giới hạn?
6. Khi Hikari pending tăng nhưng RDS CPU thấp, những nguyên nhân nào cần điều tra?
7. Vì sao virtual threads không giải quyết được giới hạn JDBC connections?
8. Khi HPA scale thêm Pod, tổng Hikari pool và outbound HTTP sockets thay đổi thế nào?
9. Vì sao semaphore giới hạn concurrency không đồng nghĩa rate limit QPS?
10. Điều gì xảy ra khi ứng dụng retry 3 lần ở nhiều tầng nhưng downstream đang quá tải?
11. Vì sao `@Async` có thể không chạy bất đồng bộ khi self-invocation?
12. Cần đo những chỉ số nào trước khi tăng `maximumPoolSize`?
13. Sự khác nhau giữa CPU request và CPU limit trong Pod ACK là gì?
14. Tại sao bật `spring.threads.virtual.enabled=true` có thể làm các setting thread pool truyền thống mất tác dụng?
15. Mối quan hệ giữa short transaction, active Hikari connections và p99 latency là gì?

## 24. Tài liệu tham khảo

Dùng các nguồn bên dưới và đối chiếu **phiên bản SDK, framework, service và instance** thực đang chạy:

- [Spring Boot 3.4 — Common Application Properties](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/) — Tomcat threads, task execution, virtual threads và cấu hình runtime.
- [Spring Boot 3.4 — Virtual threads](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html) — yêu cầu Java 21+, giới hạn platform thread pool settings và keep-alive.
- [Spring Framework — ThreadPoolTaskExecutor](https://github.com/spring-projects/spring-framework/blob/main/spring-context/src/main/java/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.java) — quan hệ core, max, queue, rejection và monitoring.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP/wiki/Configuration) — `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime` và keepalive.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing) — cách sizing nhỏ gọn và phụ thuộc CPU/IO capacity của DB.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `ConnectionProvider`, per-host pools, pending acquire và response/connect timeout.
- [Alibaba Cloud RDS MySQL — Maximum connections parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-that-specify-the-maximum-number-of-connections-to-an-apsaradb-rds-for-mysql-instance) — `max_connections` và `max_user_connections`.
- [Alibaba Cloud RDS MySQL — Too many connections](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-the-number-of-connections-to-an-apsaradb-rds-for-mysql-instance-reaches-the-upper-limit) — chẩn đoán Sessions và database connection limit.
- [Alibaba Cloud ACK — Horizontal Pod Autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/horizontal-pod-autoscaling) — workload scaling theo CPU/memory/custom metrics.
- [Alibaba Cloud ACK — Auto Scaling Overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) — workload scaling và node scaling.
- [Alibaba Cloud ARMS — Thread pool and connection pool monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/thread-pool-monitoring) — hỗ trợ agent/edition và pool metrics.
- [Alibaba Cloud ARMS — Application monitoring metrics](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/application-monitoring-metrics) — thread/connection/JVM/host metrics.
- [Alibaba Cloud CloudMonitor — MySQL metrics](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/integrate-apsaradb-rds-for-mysql) — current connections, active queries, slow queries và errors.

**Ghi nhớ:** chọn kích thước pool theo **CPU và RAM trên từng instance, thời gian chờ đo được, khả năng của dependency và số replica tối đa toàn cụm**. Giữ queue/timeout/retry hữu hạn, rút ngắn giao dịch và tái sử dụng client thường đem lại hiệu quả rõ hơn việc tăng số threads hoặc connections một cách cơ học.
