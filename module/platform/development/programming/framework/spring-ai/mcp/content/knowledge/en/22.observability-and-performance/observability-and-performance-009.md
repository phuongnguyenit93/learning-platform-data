# Xác định nghẽn ở thread pool, kết nối mạng và dịch vụ phụ thuộc

Trong chương **Quan sát hệ thống và tối ưu hiệu năng** của module **SPRING_AI_MCP**, bài này hướng dẫn chẩn đoán **vì sao một lời gọi công cụ MCP chậm hoặc bị timeout** khi ứng dụng Spring AI dùng `ChatClient` kết nối **MCP Client/Server**, truy cập **tools, resources và prompts** qua Model Context Protocol (MCP). Ba nguồn nghẽn thường gặp là **thread pool/hàng đợi**, **kết nối mạng/transport** và **dịch vụ phụ thuộc** (database, HTTP API, dịch vụ xác thực, model provider...). Chúng có triệu chứng giống nhau ở người dùng — “trợ lý trả lời chậm” — nhưng nguyên nhân và biện pháp khắc phục khác nhau.

Ví dụ xuyên suốt: người dùng hỏi “Đơn DH-1001 đang ở trạng thái nào?”; `ChatClient` gọi model, model đề xuất tool `lookup_order`, Spring AI gọi MCP Client, MCP Client gửi `tools/call` qua Streamable HTTP hoặc `stdio`, MCP Server tra cứu Orders API và database, rồi trả kết quả cho model. Thời gian chờ có thể đến từ **worker bị xếp hàng**, **chờ connection trong pool**, **DNS/TLS/HTTP**, **database connection**, **query chậm**, **API downstream quota** hoặc **model inference**. Không đo đạc từng chặng, việc “tăng `maxPoolSize`” hay “retry mọi timeout” có thể khiến tình hình xấu hơn.

Mục tiêu thực hành là xây dựng **bằng chứng quan sát được**: latency histogram, p95/p99, queue depth, active threads, pending connection acquisitions, in-flight requests, error/timeout categories và distributed traces với correlation ID. Sau đó dùng kiểm thử tải/fault injection để phân biệt **nghẽn cục bộ**, **nghẽn transport** và **nghẽn downstream**, xác minh biện pháp sửa thật sự cải thiện SLO mà không làm rò dữ liệu hoặc thực thi công cụ có tác dụng phụ hai lần.

> **Lưu ý phiên bản:** Spring AI, Spring Boot, Micrometer, Reactor Netty và MCP Java SDK thay đổi cách đặt tên metrics, cấu hình transport, tính năng auto-observation và lifecycle qua các release. Ví dụ bên dưới minh họa **mẫu kiến trúc và mã ứng dụng** trên các dòng Spring Boot 3.x/Spring AI tương thích; cần kiểm tra **BOM, API công khai, metric names và transport thực tế** của dự án trước khi áp dụng. Các metric bắt đầu bằng `app.mcp.` do ví dụ tự định nghĩa, **không phải metric mặc định của MCP**. Mọi số liệu benchmark đều là **tình huống giả định để học cách suy luận**, không phải kết quả chạy trên hệ thống của bạn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ đường đi `ChatClient → model → ToolCallback → MCP Client → MCP Server → downstream` và nhận diện vị trí có thể chờ.
2. Phân biệt **latency tăng do xếp hàng**, **chờ kết nối**, **thời gian thực thi dịch vụ phụ thuộc** và **thời gian model sinh tokens**.
3. Đọc và giải thích p50/p95/p99, throughput, concurrency, error rate, timeout rate, queue size, active threads, pending connections, CPU và GC.
4. Dùng **Little's Law** để kiểm tra tính hợp lý của lượng request đồng thời, nhưng không nhầm concurrency với số thread trong mô hình non-blocking.
5. Phân biệt `ThreadPoolTaskExecutor`, Servlet/Tomcat request threads, Reactor Netty event loops, virtual threads và worker của MCP Java SDK.
6. Xác định dấu hiệu thread pool starvation, bounded/unbounded queue, blocking trong event-loop và thread contention.
7. Tách độ trễ mạng thành **pool acquisition, DNS, TCP connect, TLS handshake, request send, time-to-first-byte và body/stream consumption**.
8. Chẩn đoán `stdio` pipe backpressure và Streamable HTTP session/connection problems mà không nhầm với lỗi backend.
9. Đo riêng latency của Orders API, database/HikariCP, OAuth/JWKS và model provider.
10. Tạo **Micrometer timers/gauges/counters** và traces có cardinality an toàn, không đưa token hoặc dữ liệu khách hàng vào metrics.
11. Xây timeout budgets, concurrency limits, bulkheads, circuit breaker và retry policy **không tạo duplicate side effects**.
12. Thiết kế load tests, stress tests, fault injection và runbook điều tra nghẽn có kết quả xác minh.

## 2. Đường đi của một MCP tool call: chậm ở đâu?

```mermaid
flowchart LR
    U[Người dùng] --> H[Spring AI Host]
    H --> M[ChatModel provider]
    M -->|Tool call| C[ToolCallback]
    C --> CL[MCP Client]
    CL --> T[stdio / Streamable HTTP]
    T --> S[MCP Server]
    S --> A[AuthN/AuthZ]
    A --> W[Worker / Event loop]
    W --> API[Orders API]
    API --> CP[DB connection pool]
    CP --> DB[(Database)]
    DB --> CP
    CP --> API
    API --> W
    W --> S
    S --> T
    T --> CL
    CL --> C
    C --> H
    H --> M
    M --> H
    H --> U
```

Một cuộc hội thoại có gọi tool thường có **ít nhất hai lượt model**: model chọn tool, rồi model diễn giải kết quả. Nếu model chọn nhiều tools, số kết nối/chặng downstream có thể tăng. Vì vậy phải phân biệt **thời gian toàn cuộc hội thoại** với **thời gian chỉ gọi tool**.

### 2.1. Phân rã latency

Một mô hình gần đúng cho một tool call đồng bộ:

\[
T_{\text{tool}} =
T_{\text{hostQueue}} +
T_{\text{transportAcquire}} +
T_{\text{networkRequest}} +
T_{\text{serverQueue}} +
T_{\text{auth}} +
T_{\text{backend}} +
T_{\text{networkResponse}} +
T_{\text{decode}}
\]

Trong đó:
- `T_hostQueue`: chờ executor/bulkhead được phép chạy callback.
- `T_transportAcquire`: chờ HTTP connection từ pool hoặc khởi tạo process/session.
- `T_networkRequest`: DNS/TCP/TLS/gửi request khi chưa có kết nối sẵn.
- `T_serverQueue`: chờ request worker, event loop, application executor hoặc limiter.
- `T_auth`: kiểm JWT, scope, object-level policy, đôi khi gọi JWKS/introspection.
- `T_backend`: gọi Orders API, lấy DB connection, chạy query/transaction.
- `T_networkResponse`: nhận HTTP/SSE response hoặc đọc stdout.
- `T_decode`: parse JSON-RPC, ánh xạ kết quả vào tool response.

Công thức trên chỉ là **khung thời gian cộng dồn**, không phải mọi chặng đều đo được tách biệt hoặc tuần tự trong hệ thống bất đồng bộ. Khi có concurrent work, một số bước có thể chồng lấn; traces giúp tìm **critical path**, không nên cộng bừa mọi span con vào thời gian cha.

Thời gian toàn request:

\[
T_{\text{chat}} \approx
T_{\text{model-choose}} +
T_{\text{tool-critical-path}} +
T_{\text{model-final}} +
T_{\text{host-overhead}}
\]

Nếu có nhiều tool calls song song, `T_tool-critical-path` gần thời gian đường chậm nhất **cộng các phụ thuộc tuần tự**, chứ không nhất thiết bằng tổng tất cả tools.

### 2.2. Đặt câu hỏi đúng trước khi tối ưu

| Triệu chứng | Giả thuyết cần kiểm | Dữ liệu cần có |
|---|---|---|
| p99 cao, p50 ổn | Tail latency, queueing, contention, GC, retry | Histograms + thread/connection queue |
| Throughput tăng rồi đứng yên | Pool/CPU/quota/downstream saturation | Arrival rate, completed rate, utilization |
| CPU thấp nhưng latency rất cao | Nhiều threads chờ IO/locks/connections | Thread dump, pending pool, downstream spans |
| Chỉ một MCP Server chậm | Network/server backend riêng hoặc tool catalog/version | Per-connection metrics + traces |
| Chỉ HTTP MCP chậm | HTTP pool/TLS/proxy/session | HTTP client phases, connection metrics |
| Chỉ stdio MCP chậm | Process CPU/pipe/logging/framing | Child CPU, pipe backlog, stderr |
| Một tool đọc chậm, tool khác nhanh | Query/index/remote API/business hot spot | Per-tool spans, DB plans, dependency timers |
| Trả lời cuối chậm dù tool nhanh | Model inference sau tool | Model spans, tokens/second, provider latency |
| Tỷ lệ timeout tăng sau thêm retry | Retry amplification | Attempts per request, retry budgets, dependency load |

**Đừng kết luận từ một biểu đồ duy nhất.** p99 tăng có thể do thread starvation, nhưng cũng do JVM GC, external API latency hoặc model provider. Cần ít nhất một phép đo **định vị chặng chờ** và một kiểm chứng nguyên nhân.

## 3. Ba nhóm nghẽn và ranh giới trách nhiệm

### 3.1. Thread pool / scheduler saturation

Dấu hiệu:
- `activeThreads` sát giới hạn.
- `queueDepth` tăng liên tục.
- Thời gian từ **submit → bắt đầu** tăng.
- `RejectedExecutionException` hoặc queue timeout.
- CPU có thể **thấp** nếu threads bị block trên IO.
- Thread dump có nhiều `WAITING/TIMED_WAITING` ở HTTP client, DB pool hoặc lock.

Biện pháp phải dựa trên câu hỏi: thread đang **bận tính toán**, đang **đợi IO** hay bị **khóa**? Tăng số thread khi database pool đã cạn có thể chỉ tạo thêm người đứng chờ.

### 3.2. Network / transport saturation

Dấu hiệu:
- Chờ acquire HTTP connection kéo dài.
- Connect timeout, TLS handshake delay, connection reset, pool pending.
- Gateway `502/503/504`, HTTP `429`, stream bị cắt.
- DNS hoặc proxy latency tăng.
- Với stdio: child process bận, pipe bị nghẽn hoặc log tràn stdout.

Biện pháp: kiểm pool đúng instance, keep-alive/HTTP2 semantics, timeout budgets, proxy/gateway, DNS/TLS và stream lifecycle. **Không tự tăng HTTP connections** nếu downstream đã quá tải hoặc rate limit.

### 3.3. Downstream dependency saturation

Dấu hiệu:
- Orders API span chiếm phần lớn tool latency.
- DB query p95 tăng, lock wait cao.
- HikariCP `pending connections` tăng, pool active sát max.
- Downstream trả `429/503` hoặc giới hạn concurrency.
- OAuth token introspection/JWKS refresh gây chậm theo đợt.
- Model provider queueing/TTFT/tokens per second giảm.

Biện pháp: tối ưu query/index, rút ngắn transaction, giới hạn fanout, cache hợp lệ, cải thiện downstream capacity, tránh retries gây bão. Không dùng service-admin credential để “giải quyết” lỗi quyền/quota.

### 3.4. Một dấu hiệu có thể che nguồn gốc khác

Nếu DB pool hết connection, thread của MCP Server sẽ chờ DB. Kết quả:
- Thread pool MCP Server đầy.
- HTTP response chậm.
- Client timeout.
- Host retry khiến số lời gọi tăng.

**Nguyên nhân gốc có thể là DB pool/transaction**, dù tầng ngoài báo lỗi network và thread pool. Điều tra từ **trace chậm nhất tới dependency sâu nhất**, đừng sửa triệu chứng đầu tiên được nhìn thấy.

## 4. Định nghĩa SLO và baseline trước khi thay đổi cấu hình

### 4.1. SLI gợi ý

Một số chỉ số ở góc nhìn người dùng:

- `chat_answer_latency`: thời gian tới câu trả lời cuối hợp lệ.
- `mcp_tool_call_latency`: thời gian từ host dispatch đến có kết quả tool/protocol error.
- `mcp_tool_success_rate`: tỷ lệ thành công **nghiệp vụ** (không gộp `isError=true` vào thành công chỉ vì HTTP 200).
- `mcp_tool_timeout_rate`: tỷ lệ request không có kết quả trong deadline.
- `dependency_availability`: tỷ lệ downstream đáp ứng đúng contract.
- `side_effect_uncertain_rate`: số thao tác có side effect ở trạng thái `UNKNOWN`.
- `queue_wait_latency`: thời gian chờ trước khi worker bắt đầu.
- `connection_acquire_latency`: thời gian chờ connection nếu client hỗ trợ đo.

Đặt SLO theo **use case**: `lookup_order` đọc có thể có mục tiêu khác `generate_report`/`cancel_order`. Mọi ngưỡng phải do nhóm vận hành thống nhất, không coi một con số mẫu là chuẩn MCP.

### 4.2. Ví dụ baseline giả định

| Tín hiệu (giả định) | Trước tải | Khi tăng tải | Gợi ý |
|---|---:|---:|---|
| Tool p50 | 110 ms | 130 ms | Đa số request vẫn nhanh |
| Tool p95 | 260 ms | 980 ms | Hàng đợi/tail bắt đầu tăng |
| Tool p99 | 430 ms | 2.800 ms | Tail rất xấu |
| Queue wait p95 | 4 ms | 620 ms | Nghi executor quá tải |
| HTTP connection acquire p95 | 2 ms | 15 ms | Chưa phải dấu hiệu chính |
| Orders API p95 | 180 ms | 210 ms | Downstream gần như ổn |
| Error rate | 0,2% | 5% | Có thể do queue timeouts/rejections |

**Cách suy luận:** trong ví dụ này, `queue wait` tăng cùng p95/p99, còn Orders API và HTTP connection acquire không tăng tương xứng. Hãy ưu tiên **đo executor saturation và lý do workers bị giữ lâu**. Nhưng cần xác minh bằng thread dumps/traces/load test có đối chứng; không phải kết luận chắc chắn chỉ từ một bảng.

### 4.3. Không chỉ nhìn average

Với 99 request 100 ms và 1 request 5.000 ms, average có thể còn trông chấp nhận được trong khi một người dùng chờ rất lâu. Cần histogram đủ phân giải và phân vị p95/p99 trên window có số mẫu phù hợp.

**Không lấy trung bình p95 của nhiều instances để tính p95 toàn hệ thống.** Nếu dùng histogram metrics, hợp nhất buckets/observations theo cách backend monitoring hỗ trợ, rồi tính quantile tổng hợp; không dùng phép trung bình đơn giản giữa quantiles.

## 5. Little's Law và queueing: ước lượng tải hợp lý

Little's Law trong điều kiện hệ thống ổn định:

\[
L=\lambda W
\]

Với:
- `L`: số công việc trung bình trong hệ thống (đang xử lý **và** đang chờ).
- `\lambda`: throughput/arrival rate trung bình ở trạng thái ổn định (jobs/s).
- `W`: thời gian một công việc nằm trong hệ thống (s).

Ví dụ giả định: 25 tool calls mỗi giây, thời gian trung bình 0,4 giây:

\[
L = 25 \times 0.4 = 10 \text{ tool calls đồng thời trung bình}
\]

**Không kết luận phải có chính xác 10 Java threads.** Nếu callback blocking và mỗi request giữ một worker trong toàn bộ 0,4 s, cần năng lực đồng thời thích hợp với lượng việc đó, có headroom. Nếu callback non-blocking, 10 in-flight operations có thể dùng ít thread hơn. Nếu `W` đã bao gồm queue wait, `L` là queued + executing, không chỉ active workers.

### 5.1. Khi throughput vượt năng lực

Giả sử một nhóm worker blocking có 8 threads, mỗi job chiếm thread trung bình 0,4 s. Năng lực lý tưởng gần:

\[
\mu_{\max} \approx 8 / 0.4 = 20 \text{ jobs/s}
\]

Nếu arrival rate 25 jobs/s được duy trì, hàng đợi có xu hướng tăng nếu không có backpressure/limits và không cải thiện service time. Thực tế còn CPU, lock, IO variability và overhead nên 20 jobs/s **không phải throughput cam kết**.

### 5.2. Tail latency tăng trước khi đạt 100% sử dụng

Khi utilization sát giới hạn, biến thiên arrival/service time làm queue wait và p99 tăng mạnh. Không nên cấu hình pool chỉ vừa đủ tải trung bình. Cần:
- Đo peak/burst arrivals.
- Đo p95/p99 service time và queue wait.
- Đặt bounded queue và backpressure.
- Thử với load profile thực (không chỉ fixed RPS).
- Giới hạn concurrency theo backend capacity.
- Tính CPU/memory và number of instances.
- Kiểm failure mode khi traffic vượt dự kiến.

### 5.3. Đừng suy luận từ một tỷ lệ CPU thấp

CPU 25% + thread queue dài có thể là **IO-bound**. CPU 95% + queue dài thường cho thấy CPU-bound hoặc serialization/GC contention. Nhưng nếu VM/container cgroup quota, process có thể bị CPU throttling dù host báo CPU thấp. Cần nhìn `process CPU`, `system CPU`, cgroup throttled time, GC pauses và thread states.

## 6. ThreadPoolTaskExecutor trong Spring Boot: đúng nơi, đúng mục đích

### 6.1. Một executor không điều khiển mọi thread

Trong Spring AI/MCP có thể có:
- Tomcat/Jetty request threads cho Spring MVC.
- Reactor Netty event-loop threads cho WebFlux/HTTP client.
- `ThreadPoolTaskExecutor` do ứng dụng tạo cho blocking tool work.
- Worker/scheduler của MCP Java SDK theo transport.
- Database pool của HikariCP: **pool connections**, không phải Java thread pool.
- Threads trong HTTP client.
- Virtual threads khi bật theo JDK/framework thích hợp.
- Threads của model provider SDK hoặc async task executors.

**Một bean `ThreadPoolTaskExecutor` mới không tự gắn vào mọi MCP tool handler**. Nó chỉ có tác dụng khi ứng dụng/framework **thực sự submit công việc qua executor đó**. Test phải xác nhận đường đi thực tế trước khi cho rằng đổi `corePoolSize` sẽ cải thiện tool latency.

### 6.2. Bounded executor minh họa

```java
package example.observability;

import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ToolExecutorConfiguration {

    @Bean(name = "mcpBlockingToolExecutor")
    ThreadPoolTaskExecutor mcpBlockingToolExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setThreadNamePrefix("mcp-blocking-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(32);
        executor.setKeepAliveSeconds(30);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(15);

        return executor;
    }
}
```

**Các số 8/16/32 là minh họa**, không phải khuyến nghị sizing. Với `ThreadPoolExecutor` dùng queue có capacity dương, khi các core threads đã bận, executor thường **xếp hàng trước khi mở đến `maxPoolSize`**. Nếu queue quá lớn hoặc unbounded, pool có thể không bao giờ dùng đến max size như kỳ vọng; thay đổi queue policy có tác động lớn hơn tăng max size.

`AbortPolicy` trả rejection thay vì xếp vô hạn. Cần handler biến rejection thành **lỗi backpressure có kiểm soát**, không gửi stack trace hoặc retry mutation mù. `CallerRunsPolicy` có thể chạy task ngay trên **event-loop/request thread**: nguy hiểm nếu task blocking vì có thể làm nghẽn chính luồng tiếp nhận request. Không chọn chính sách rejection chỉ theo “không muốn exception”.

### 6.3. Đo thời gian chờ queue riêng thời gian thực thi

Nếu đo timer chỉ bao quanh method handler, bạn có thể bỏ qua thời gian task **đang nằm trong queue trước khi method bắt đầu**. Cần:
- Ghi `submittedAt` lúc enqueue.
- Ghi `startedAt` ngay khi worker bắt đầu.
- `queueWait = startedAt - submittedAt`.
- `executionTime = finishedAt - startedAt`.
- `endToEnd = finishedAt - submittedAt`.

Một wrapper đơn giản:

```java
package example.observability;

import java.time.Duration;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicInteger;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class TimedExecutor {

    private final Executor delegate;
    private final Timer queueWait;
    private final Timer workTime;
    private final AtomicInteger submitted = new AtomicInteger();

    public TimedExecutor(
            Executor delegate,
            MeterRegistry meters) {
        this.delegate = delegate;
        this.queueWait = meters.timer(
            "app.mcp.executor.queue.wait", "pool", "blocking-tools");
        this.workTime = meters.timer(
            "app.mcp.executor.work", "pool", "blocking-tools");
    }

    public void execute(Runnable task) {
        long enqueuedAt = System.nanoTime();
        submitted.incrementAndGet();

        try {
            delegate.execute(() -> {
                long startedAt = System.nanoTime();
                queueWait.record(
                    Duration.ofNanos(startedAt - enqueuedAt)
                );
                try {
                    task.run();
                } finally {
                    workTime.record(
                        Duration.ofNanos(
                            System.nanoTime() - startedAt
                        )
                    );
                    submitted.decrementAndGet();
                }
            });
        } catch (RuntimeException error) {
            submitted.decrementAndGet();
            throw error;
        }
    }

    public int submittedButNotFinished() {
        return submitted.get();
    }
}
```

Đây là **wrapper ứng dụng minh họa**. `submittedButNotFinished` đếm cả queued + executing, **không phải queue depth**. Nếu executor bị shutdown/cancel và bỏ tasks chưa chạy, counter có thể cần cleanup riêng; production nên dùng `ThreadPoolExecutor`/task instrumentation phù hợp để tránh lệch số liệu. Dùng `System.nanoTime()` cho elapsed time; không dùng đồng hồ wall-clock dễ nhảy do NTP.

### 6.4. Khi nào không nên tăng thread pool?

- Thread dump cho thấy phần lớn workers **đang chờ Hikari connection**.
- Downstream `429` hoặc `503` cho biết đã quá quota.
- CPU đã bị throttled và tăng threads chỉ thêm context switching.
- Một synchronized block/lock khiến mọi tasks xếp hàng.
- Event-loop bị blocking bởi một tool callback đồng bộ.
- Memory/stack và connection count sẽ vượt giới hạn container.
- Business API không idempotent, tăng parallelism tạo race/duplicate writes.

Trong các trường hợp này, **giới hạn concurrency** hoặc tối ưu thời gian giữ connection/lock có thể hiệu quả hơn tăng threads.

## 7. Spring MVC, WebFlux và virtual threads: quan sát khác nhau

### 7.1. Servlet / Spring MVC

Một HTTP request xử lý đồng bộ thường giữ một servlet worker. Nếu endpoint gọi `ChatClient.call()` rồi chờ model/tool qua network:
- Servlet thread có thể bị giữ trong thời gian IO.
- Request threads đạt max làm request mới chờ ở container.
- Thread dump thấy các calls blocking ở HTTP client.
- Có thể cần async handling/virtual threads/bounded concurrency tùy kiến trúc.

**Đừng quy mọi `http.server.requests` chậm cho MCP tool**; model inference trước/sau tool và HTTP server request queue cũng đóng góp latency.

### 7.2. WebFlux / Reactor Netty

Event-loop phù hợp tác vụ non-blocking, **không phù hợp chạy lâu một handler blocking**. Nếu code reactive gọi:
- `Thread.sleep(...)`;
- `JdbcTemplate` synchronous query;
- HTTP client blocking;
- local filesystem blocking;
- công cụ Java có tính toán nặng;

ngay trên event-loop, nhiều connections có thể cùng bị nghẽn.

Biện pháp:
- Dùng non-blocking downstream client khi phù hợp.
- Nếu phải gọi blocking API, chuyển sang scheduler/executor dành cho blocking với giới hạn concurrency.
- Theo dõi Reactor Netty event-loop delay, active tasks, thread dumps và blocking detection trong môi trường test.
- Đảm bảo **security/tracing context propagation** đúng qua reactor/scheduler; không tự chuyển role hoặc access token vào `ToolContext` để khắc phục mất context.

Không tự viết `subscribe()` trong HTTP handler để “trả nhanh” rồi làm mất lifetime/authorization/outcome của tool.

### 7.3. Virtual threads

JDK 21+ và Spring Boot có thể hỗ trợ virtual threads cho một số đường execution, nhưng:
- Virtual threads giúp giảm chi phí blocking platform threads, **không tăng capacity của database/API downstream**.
- Semaphore/bulkhead vẫn cần để ngăn hàng nghìn requests đồng thời đổ vào DB pool 20 connections.
- Một số synchronized/pinning behavior hoặc native blocking cần đo theo JFR/JDK cụ thể.
- Một application sử dụng virtual threads vẫn có thể bị **connection pool starvation**, quota hoặc lock contention.

Test phải xác minh executor/framework đang dùng virtual threads thật; không giả định chỉ bật cấu hình chung là mọi tool callback đã chuyển.

## 8. Micrometer và Actuator: thêm số đo có nguồn gốc

### 8.1. Dependency thông thường

Với Spring Boot sử dụng Micrometer/Actuator, ví dụ Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Phiên bản thường do Spring Boot dependency management/BOM quản lý. Tracing có thể cần thêm Micrometer tracing bridge và exporter phù hợp với OpenTelemetry/Zipkin, tùy kiến trúc.

Một cấu hình thử nghiệm:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  tracing:
    sampling:
      probability: 0.1
```

**Đừng phơi `/actuator/prometheus`, `/actuator/env`, `/actuator/heapdump` hoặc thread dump endpoint công khai**. Giới hạn mạng, RBAC và authentication cho observability endpoints; loại bỏ endpoints chứa secrets. Sampling probability `0.1` là ví dụ, cần cân bằng độ chính xác và chi phí.

### 8.2. Bộ chỉ số gợi ý

| Nhóm | Metric ứng dụng hoặc hệ thống | Dùng để xác định |
|---|---|---|
| Host | `app.mcp.chat.duration` | Tổng thời gian ChatClient |
| Model | `app.mcp.model.duration` | Chậm do model/provider |
| Tool callback | `app.mcp.tool.duration` | Thời gian tool-level |
| Executor | `app.mcp.executor.queue.wait` | Chậm do chờ worker |
| Executor | `app.mcp.executor.work` | Thời gian xử lý sau khi bắt đầu |
| Executor | `app.mcp.executor.active` | Số workers đang chạy |
| Executor | `app.mcp.executor.queue.depth` | Queue backlog |
| HTTP client | `app.mcp.http.acquire.duration` | Chờ connection từ pool |
| HTTP client | `app.mcp.http.response.duration` | Thời gian network/response |
| DB | `hikaricp.connections.active` / `pending` | Cạn DB connections |
| JVM | `jvm.threads.live` / `jvm.gc.pause` | Thread/GC health |
| Dependency | `app.mcp.orders_api.duration` | Orders API chậm |
| Reliability | `app.mcp.tool.failures` | Phân loại lỗi |
| Reliability | `app.mcp.tool.unknown_outcomes` | Side effect không rõ kết quả |

Tên có tiền tố `app.mcp.` là **đề xuất tự tạo**; tên `hikaricp.*`/`jvm.*` là **ví dụ thường gặp**, chỉ xuất hiện khi dependency/metric binding phù hợp được kích hoạt. Spring AI và Micrometer có metric/tracing conventions riêng theo version. **Phải kiểm `/actuator/metrics` hoặc registry thực**, không phát minh một metric như thể nó tự có.

### 8.3. Instrument một tool bằng Timer.Sample

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class ObservedOrderTools {

    private final OrderService orders;
    private final MeterRegistry metrics;

    public ObservedOrderTools(
            OrderService orders,
            MeterRegistry metrics) {
        this.orders = orders;
        this.metrics = metrics;
    }

    @Tool(
        name = "lookup_order",
        description = "Tra cứu đơn mà người dùng được phép xem"
    )
    public OrderSummary lookup(
            @ToolParam(description = "Mã đơn như DH-1001")
            String orderId) {

        Timer.Sample sample = Timer.start(metrics);
        String outcome = "success";

        try {
            // OrderService PHẢI kiểm principal, tenant và object ACL.
            return orders.findAuthorizedOrder(orderId);
        } catch (RuntimeException error) {
            outcome = "error";
            throw error;
        } finally {
            Timer timer = Timer.builder("app.mcp.tool.duration")
                .description("Business tool handler duration")
                .tag("tool", "lookup_order")
                .tag("outcome", outcome)
                .register(metrics);

            sample.stop(timer);
        }
    }
}
```

`OrderService` và `OrderSummary` là **lớp ứng dụng cần tự triển khai**. `@Tool` có thể được đăng ký để dùng local tool calling hoặc công bố qua MCP Server adapter hỗ trợ; cách đăng ký theo Spring AI version. Timer này chỉ đo **method handler duration**, **không bao gồm thời gian queue trước khi handler bắt đầu**, transport latency hoặc model latency. Phải tránh **double count** khi framework đã tự observation ở cùng ranh giới.

### 8.4. Gauge cho executor đang dùng thật

```java
package example.observability;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ExecutorMetricsConfiguration {

    @Bean
    ApplicationRunner bindMcpExecutorMetrics(
            @Qualifier("mcpBlockingToolExecutor")
            ThreadPoolTaskExecutor executor,
            MeterRegistry registry) {

        return args -> {
            Gauge.builder(
                "app.mcp.executor.active",
                executor,
                e -> e.getActiveCount()
            ).tag("pool", "blocking-tools")
             .register(registry);

            Gauge.builder(
                "app.mcp.executor.queue.depth",
                executor,
                e -> e.getThreadPoolExecutor().getQueue().size()
            ).tag("pool", "blocking-tools")
             .register(registry);

            Gauge.builder(
                "app.mcp.executor.pool.size",
                executor,
                e -> e.getPoolSize()
            ).tag("pool", "blocking-tools")
             .register(registry);
        };
    }
}
```

Chạy ở `ApplicationRunner` giúp executor đã được Spring container khởi tạo trước khi đọc `getThreadPoolExecutor()`. Tuy nhiên một số metric registry giữ **weak reference** đến gauge target hoặc có lifecycle binding riêng; xác minh giá trị thực trong monitoring. Quan trọng nhất: **executor này phải thực sự được dùng bởi công việc cần đo**. Một gauge luôn bằng 0 không phải bằng chứng hệ thống không bận nếu MCP callbacks thực chạy ở executor khác.

### 8.5. Counters khác timers và histograms

- Counter: tổng số events, ví dụ `timeout_total` hoặc `rejection_total`.
- Timer: số lần và thời gian mỗi operation.
- Gauge: giá trị tức thời, ví dụ active threads/pending connections.
- Distribution summary: kích thước response hoặc queue depth sampling khi phù hợp.
- Histogram: phân phối latency và tính percentiles theo cửa sổ.

**Một gauge queue depth lấy mẫu chậm có thể bỏ qua burst ngắn**; cần kết hợp queue wait histograms/rejection counters và tracing. Không dùng một “average latency” để đại diện tail latency.

## 9. Tracing: định vị chặng nào thực sự chậm

### 9.1. Cây spans mục tiêu

```text
HTTP POST /assistant/chat                 [server span]
  ├─ chatclient.model.select             [client/model]
  ├─ chatclient.tool.lookup_order        [host tool callback]
  │    └─ mcp.client.tools_call          [MCP client]
  │         └─ HTTP POST /mcp            [network client]
  │              └─ mcp.server.tools_call [server handler]
  │                   ├─ authz.evaluate
  │                   └─ orders_api.lookup [downstream client]
  │                        └─ db.query    [database]
  └─ chatclient.model.final              [client/model]
```

Đây là **cấu trúc trace mong muốn**, không phải danh sách span names auto-generated bởi Spring AI. Spans qua mạng chỉ nối được với nhau nếu có **context propagation** và sampling/collector phù hợp. Trên `stdio`, propagation mechanism có thể khác HTTP; không giả định mọi MCP SDK tự chuyển W3C `traceparent` qua JSON-RPC `_meta`.

### 9.2. Trace tốt trả lời ba câu hỏi

1. **Chờ ở đâu?** Span host tool kéo dài nhưng server handler span ngắn có thể do pool/network/serialization. Server span dài và DB span dài → ưu tiên DB.
2. **Có gọi bao nhiêu lần?** Một request chat có thể gọi tool nhiều lần, retry tăng fanout, hoặc model loop. Chỉ một trace ID không đủ để đếm business operation nếu có retry.
3. **Lỗi đến từ đâu?** `CallToolResult.isError=true` là lỗi execution tool, khác JSON-RPC protocol `error` hoặc HTTP timeout mà không có result.

Nếu trace có gaps, cần thêm instrumentation ở boundary chưa được đo; đừng tự lấp gap bằng giả thuyết chưa kiểm.

### 9.3. Tín hiệu trong spans và nhãn an toàn

Nên dùng low-cardinality:
- `tool.name=lookup_order`.
- `mcp.connection=orders-http` (connection alias do config tin cậy).
- `transport=streamable-http`.
- `outcome=success|tool_error|protocol_error|timeout`.
- `dependency=orders-api`.
- `retry.attempt=1` hoặc một bucket nhỏ.

Cần thận trọng với:
- `user.id`, `tenant.id`, `orderId`.
- Raw arguments, prompts, results.
- OAuth token/cookie/session credentials.
- URL có query parameters nhạy cảm.
- Exception message có PII, SQL, private file path.

**High-cardinality tags** (trace ID, order ID, user ID) không nên đưa vào metric labels. Correlation IDs có thể được giữ ở logs/spans có quyền truy cập phù hợp, nhưng vẫn cần chính sách retention và che dữ liệu.

### 9.4. Span chồng lấn và thời gian “unaccounted”

Khi một parent span 1.500 ms chứa hai child spans song song, mỗi span 1.000 ms, không thể nói parent phải dài 2.000 ms. Để tìm critical path:
- Nhìn biểu đồ thời gian thực của các spans.
- So sánh **wall-clock duration**, không chỉ tổng span durations.
- Đo queue wait và pending connection wait tách khỏi handler time.
- Kiểm clock skew giữa hosts khi traces không nhất quán.
- Dùng service graph/error rates để xác định dependency chịu tác động.

### 9.5. Sampling và tìm lỗi hiếm

Sampling 10% có thể bỏ sót lỗi p99 hiếm. Khi điều tra:
- Tăng sampling **có thời hạn** ở môi trường/tuyến quan trọng khi được phép.
- Dùng head/tail-based sampling nếu pipeline hỗ trợ.
- Bảo đảm metrics histogram vẫn đủ để thấy tail ngay cả khi trace không được giữ.
- Không bật log raw prompt/token chỉ để “điều tra nhanh”.
- Có correlation ID để nối metrics/exemplars/traces khi backend hỗ trợ.

## 10. Chẩn đoán connection pool và network latency

### 10.1. Phân rã chặng HTTP

Một request tới MCP Server có thể gồm:

```text
t0  submit HTTP request
t1  acquire connection từ pool
t2  DNS lookup (nếu connection mới)
t3  TCP connection established
t4  TLS handshake completed
t5  request headers/body sent
t6  first response headers/bytes received (TTFB)
t7  response body/stream complete
t8  MCP JSON-RPC decode complete
```

Các chặng DNS/TCP/TLS **không xuất hiện trên mọi request** khi connection reuse/HTTP2 multiplexing. Instrument theo API của HTTP client đang dùng (Reactor Netty, JDK HttpClient, Apache HC5 hoặc transport tích hợp SDK). Đừng nói “MCP có property thống nhất `connectTimeout` cho mọi client” nếu chưa đối chiếu.

### 10.2. Các kiểu timeout cần phân biệt

| Loại | Điều kiện | Có thể suy ra request chưa thực thi? |
|---|---|---|
| Connection acquisition timeout | Không lấy được connection | Thường chưa gửi trên connection đó, cần bằng chứng dispatcher |
| DNS failure | Không phân giải host | Request không tới đích qua kết nối ấy |
| TCP connect timeout | Chưa thiết lập kết nối | Thường chưa gửi HTTP body |
| TLS handshake failure | Chưa có kênh bảo mật | Không bỏ xác minh TLS; chưa gửi request trên kênh đó |
| Response/read timeout | Đã gửi hoặc đang nhận | **Không**, backend có thể đã commit |
| HTTP gateway 504 | Proxy timeout chờ upstream | **Không**, upstream có thể đã xử lý |
| Stream idle timeout | Stream lâu không có dữ liệu | Không chứng minh Task/job đã dừng |
| Total request deadline | Hết ngân sách end-to-end | Không tự khẳng định side effect rollback |

Một cấu hình timeout đúng phải đi kèm **outcome classification**. Với `cancel_order` sau khi request có thể đã đi, trạng thái đúng thường là `UNKNOWN` cho đến khi đối soát, không phải `FAILED_FINAL` chỉ vì client timeout.

### 10.3. Chờ connection pool vs mạng thật sự chậm

Giả sử connection acquisition p95 = 900 ms, TCP/TLS mới = 20 ms, TTFB = 90 ms. Khi đó **pool wait** đóng góp lớn hơn network transit. Tăng `readTimeout` không làm pool mở nhanh hơn. Điều tra:
- Max connections vs in-use/pending.
- HTTP keep-alive/connection reuse.
- Number of long-lived streams.
- Chưa đọc/đóng response body.
- Session và timeout lifecycle.
- Các request dùng chung pool không mong muốn.
- Downstream concurrency/bulkhead limits.

**HTTP/2 multiplexing và long-lived streaming** làm quan hệ “một request = một connection” không còn đúng. Dựa trên active streams/pending acquisitions và implementation thực, không suy một HTTP connection phải phục vụ đúng một MCP call.

### 10.4. Với Streamable HTTP

MCP over Streamable HTTP có thể dùng request/response HTTP thông thường hoặc streaming responses theo protocol version. Cần quan sát:
- URL endpoint chính xác và TLS identity.
- Sessions/headers được SDK quản lý.
- Proxy buffering cho streaming/SSE.
- Connection and idle timeouts của reverse proxy/load balancer.
- Session expiration/reinitialize.
- Stream closure và release resources.
- Số lời gọi `tools/call` đồng thời.
- Lỗi authorization `401/403` được phân loại đúng, không xem như network restart.

Không tự restart/retry side-effecting tool chỉ vì HTTP session bị mất. Session mới không chứng minh operation cũ chưa chạy.

## 11. stdio: process, stdout và backpressure

`stdio` không dùng HTTP connection pool cho giao tiếp host↔server, nhưng vẫn có **bottleneck IO và process**.

### 11.1. Dấu hiệu nghẽn ở stdio

- Server child process CPU cao hoặc GC pause dài.
- `stdout` bị chặn vì host không tiêu thụ dữ liệu đủ nhanh.
- Host ghi stdin bị block hoặc pipe closed.
- Server ghi log debug vào stdout làm hỏng MCP framing.
- Một tool handler blocking làm process không xử lý được requests khác.
- Child process spawn/restart quá thường xuyên.
- Server giữ in-memory locks/queues hoặc đợi downstream DB.
- Tool result payload quá lớn, JSON serialization chậm.

### 11.2. Cách đo

| Nguồn | Tín hiệu cần thu | Phạm vi |
|---|---|---|
| Host | Thời gian gửi/nhận message, queue, parse | MCP Client |
| Child process | CPU, RSS, thread states, GC, uptime | MCP Server process |
| stdio pipe | Bytes in/out, backlog/blocking | Giao tiếp |
| Server handler | Per-tool duration, concurrency, outcome | Tool code |
| Backend | Query/API latency | Dependency |
| Lifecycle | Process exits, restart count | Khả dụng |

Không dùng `stdout` để in metrics/log thông thường nếu transport yêu cầu luồng này dành riêng cho MCP messages. Dùng stderr, file hoặc metrics endpoint/exporter khác phù hợp. Với MCP `stdio`, **không tự tạo một /actuator endpoint nếu không được cấu hình độc lập**.

### 11.3. Không tăng “HTTP max connections” cho stdio

Nếu bottleneck ở `stdio` pipe hoặc child process, cấu hình HTTP pool của host có thể **không liên quan**. Ngược lại, child process vẫn có thể dùng HTTP client riêng để gọi Orders API; khi đó **downstream HTTP pool bên trong server** vẫn là nơi cần đo. Phải vẽ đúng boundary và client instance.

## 12. Dịch vụ phụ thuộc: DB, Orders API, OAuth, model provider

### 12.1. HikariCP: pool connections chứ không phải thread pool

Giả sử tool handler:

```text
MCP handler
  -> OrderService
     -> repository
        -> HikariCP acquire DB connection
           -> SQL query
```

Một request có thể tốn:
- 800 ms **chờ connection** từ Hikari.
- 20 ms chạy query.
- 5 ms mapping DTO.

Nếu chỉ đo query time, bạn sẽ bỏ qua phần nghẽn chính. Các metrics thường gặp:
- `hikaricp.connections.active`.
- `hikaricp.connections.idle`.
- `hikaricp.connections.pending`.
- `hikaricp.connections.max`.
- `hikaricp.connections.acquire` / `usage` (tùy binder/version).

**Đừng mặc định `hikaricp.connections.max=20` cần tăng lên 200**. Database có giới hạn session/CPU/IO, tăng connections có thể làm query tranh lock lâu hơn và p99 tệ hơn. Cần đo thời gian giữ transaction, slow queries, indexes, locks và actual throughput.

### 12.2. Orders API: timeout/quota/lock

Một Orders API có thể:
- Trả `429` do rate limit.
- Trả `503` khi deployment.
- Có worker pool riêng bị đầy.
- Gọi DB pool khác đã cạn.
- Chờ mutex/lock trên cùng orderId.
- Chạy đồng thời nhiều cập nhật và phát sinh optimistic lock conflicts.

Khi tool chậm, so sánh:
- `mcp.server.handler.duration`.
- `orders_api.client.duration`.
- `orders_api.server.duration` nếu có distributed trace.
- DB query spans, lock metrics.
- Retry attempts và response status by dependency.

Nếu server MCP span = 1.5 s và Orders API span = 1.4 s, không ưu tiên tăng thread pool host trước khi điều tra Orders API.

### 12.3. OAuth/JWKS/introspection

Authentication cũng có thể là dependency:
- JWT validation cục bộ thường nhanh khi key cache đã đủ.
- JWKS refresh khi key rotation có thể tạo network call.
- Opaque token introspection có thể phải đi network mỗi request tùy cache/policy.
- Một identity provider gặp sự cố làm `tools/call` bị chặn/chậm.

**Không giải quyết bằng cách tắt chữ ký/audience validation hoặc bỏ authz.** Đo cache TTL, timeout, retry budget và khả năng fail-closed. Khi policy không thể xác minh quyền, server không được mặc định ALLOW để giữ latency thấp.

### 12.4. Model provider là một dependency riêng

`ChatClient` có thể gọi model hai lần cho tool workflow. Model latency phụ thuộc:
- Thời gian chờ queue ở provider.
- Time to first token (TTFT).
- Prompt/context size.
- Number of output tokens.
- Tool schema kích thước lớn làm tăng prompt processing.
- Model rate limits và số lượt lặp do tool errors.
- Streaming vs non-streaming response.

Nếu tool handler p95 chỉ 100 ms nhưng toàn chat p95 8 s, cần đo model spans **trước và sau tool**. Không nên tăng MCP Server CPU trước khi xác định model/provider là bottleneck.

### 12.5. Fanout biến một request thành nhiều dependencies

Một lượt chat có thể tạo:
- 1 model request để chọn tool.
- 3 MCP tool calls.
- Mỗi MCP tool gọi 2 downstream APIs.
- 1 model request tổng hợp.

Ở 10 chat requests/s, tải downstream có thể thành **60 API requests/s** nếu mỗi chat luôn gọi 3 tools × 2 APIs. Nếu model retries tăng, fanout còn lớn hơn. Phải đo:
- Tools per chat.
- Downstream calls per tool.
- Retry attempts per original intent.
- Peak concurrent connections.
- Rate limits theo tenant/user/service.

**Đừng chỉ capacity plan theo số HTTP request vào ChatClient endpoint.**


## 13. Quy trình chẩn đoán theo giả thuyết, không đoán theo triệu chứng

### 13.1. Bước 1: xác định phạm vi và cửa sổ sự cố

Trước khi sửa cấu hình:
1. Chọn **một khoảng thời gian cụ thể** có p95/p99 tăng.
2. So sánh với một khoảng bình thường có cùng kiểu traffic.
3. Phân biệt các tuyến: `ChatClient` tổng, MCP tool `lookup_order`, `cancel_order`, resources/prompts và các servers.
4. Xác nhận số requests đến, số hoàn tất, số từ chối, số timeout và retry attempts.
5. Xác nhận hệ thống có deploy, JVM GC, autoscaling, DB failover hoặc thay model provider không.
6. Chọn 3–5 traces chậm **có ý nghĩa** từ các tầng.
7. Kiểm dữ liệu metrics có gaps, sampling hay clock skew không.
8. Ghi rõ giả thuyết ban đầu, phép đo cần thêm và tiêu chí bác bỏ.

**Mọi thay đổi cấu hình phải có phép đo trước/sau dưới tải tương đương**. “Đã tăng timeout và hết lỗi” không chứng minh hệ thống khỏe nếu p99 tăng gấp ba và queue vẫn tích tụ.

### 13.2. Bước 2: quyết định chậm nằm trước hay sau MCP Server

Một cách phân tích trace:

| Quan sát | Điều nên kiểm trước |
|---|---|
| `ChatClient` chậm nhưng `ToolCallback` nhanh | Model provider / prompt length / tool selection loop |
| Host `ToolCallback` chậm nhưng MCP Server handler nhanh | HTTP pool, network/proxy, callback scheduling, serialization |
| MCP Server handler chậm nhưng Orders API nhanh | Server worker queue, auth, JSON serialization, locks |
| Orders API span dài | DB acquire, query, remote dependency, locks, quota |
| Traces thiếu server span | Propagation/sampling/clock; không đủ bằng chứng để kết luận |
| Tool p99 tăng nhưng server CPU thấp | Queue wait, IO/connection acquisition, downstream |
| Tool latency tăng cùng response payload size | Serialization, streaming, transfer, model context |
| Nhiều tool calls cho một chat | Model/tool loop, fanout, retries, missing termination |

Khi MCP Client và MCP Server không chia sẻ trace context, bạn vẫn có thể **so log bằng request ID/operation ID được cấp từ ứng dụng**. Cần bảo đảm ID đó không được dùng làm quyền, và không ghi nhầm token/PII.

### 13.3. Bước 3: phân biệt queue wait, connection wait và backend service time

```mermaid
flowchart TD
    A[Tool latency p95/p99 tăng] --> B{Queue wait tăng?}
    B -- Có --> C{Active workers sát max?}
    C -- Có --> D[Thread pool saturation / workers đang chờ IO?]
    C -- Không --> E[Kiểm scheduler/lock/rejection/measurement]
    B -- Không --> F{HTTP connection acquire tăng?}
    F -- Có --> G[Pool saturation / stream leak / connection reuse]
    F -- Không --> H{Downstream span tăng?}
    H -- Có --> I[API/DB/quota/lock/GC ở dependency]
    H -- Không --> J{Model/serialization/other spans tăng?}
    J -- Có --> K[Kiểm model tokens, JSON size, context, GC]
    J -- Không --> L[Instrumentation gap: thu thập thêm]
```

Trong thực tế có thể **nhiều bottlenecks đồng thời**. Ví dụ connection pool của server bị đầy khiến handler giữ thread lâu, rồi chính thread pool cũng đầy. Giải quyết triệt để phải xem quan hệ nhân quả, không chỉ chọn một ô trong flowchart.

### 13.4. Bước 4: thay đổi một biến rồi kiểm chứng

Nếu nghi queue:
- Giảm thời gian tool giữ thread hoặc chuyển IO blocking đúng scheduler.
- Đặt bounded queue và backpressure.
- Điều chỉnh số workers **cùng** giới hạn downstream.
- Đo queue wait, rejections, p99 và CPU trước/sau.

Nếu nghi HTTP connection:
- Tìm connection leak/response body chưa đóng.
- Xác minh max connections phù hợp thực tế và HTTP2 multiplexing.
- Điều chỉnh pending acquisition timeout/budget.
- Đo in-use/pending, connect/TLS latency, p99 và downstream error rate.

Nếu nghi backend:
- Kiểm slow query và DB locks.
- Cải thiện index/transaction.
- Cache dữ liệu có policy và TTL thích hợp, không cache trái tenant.
- Giảm fanout/retry, giới hạn concurrency.
- Đo p95 dependency và business correctness trước/sau.

## 14. Chẩn đoán bằng thread dump, JFR và profiling

### 14.1. Khi nào lấy thread dump?

Khi:
- Executor queue dài nhưng CPU thấp.
- Servlet/request thread đang bị giữ bất thường.
- Có nghi deadlock/monitor contention.
- `ThreadPoolTaskExecutor.active` sát max nhưng tool handler timer không tăng.
- Một số MCP calls treo lâu hơn dependency timeout dự kiến.

Một thread dump có thể cho thấy:

```text
"mcp-blocking-7" WAITING
  at java.util.concurrent.locks.LockSupport.park(...)
  at ...HikariPool.getConnection(...)
  at ...OrderRepository.findById(...)
  at ...OrderTools.lookup(...)
```

Đây là **stack trace minh họa**, không phải output thực. Nếu nhiều workers bị chặn ở `HikariPool.getConnection()`, hãy đo DB pool pending/acquire và transaction usage; tăng threads của MCP Server có thể chỉ tạo thêm người chờ connection.

### 14.2. Lệnh chẩn đoán trên JVM

Ví dụ để operator chạy trong môi trường được phép:

```bash
# Chỉ dùng với PID của dịch vụ bạn được quyền vận hành.
jcmd <java-pid> Thread.print

# Xem tình trạng JVM, tùy JDK/cấu hình quyền.
jcmd <java-pid> VM.info

# Bật Java Flight Recorder có kiểm soát, tùy chính sách.
jcmd <java-pid> JFR.start name=mcp-diag settings=profile
```

Đây là **lệnh minh họa**, không phải yêu cầu thực thi trong bài. Thu thập thread dumps/JFR có thể chứa class names, endpoints, thông tin request nhạy cảm hoặc tăng overhead. Cần quyền vận hành, thời gian thu thập ngắn và chính sách retention; không tải dumps lên kênh công khai.

### 14.3. Phân biệt CPU-bound với blocking IO

Nếu thread ở trạng thái `RUNNABLE` liên tục và CPU profile chỉ vào JSON serialization, hash hoặc loop, ưu tiên tối ưu CPU/hot path. Nếu thread ở `WAITING/TIMED_WAITING`, cần xem nó chờ connection, lock, sleep, queue hay scheduler.

**Một thread ở `RUNNABLE` không mặc nhiên đang dùng CPU** trên mọi JVM/native IO implementation. Kết hợp profile CPU, wall-time/async-profiler và traces để không nhầm native socket wait với tính toán.

### 14.4. Đừng bật profiler liên tục thiếu kiểm soát

JFR/async-profiler có chi phí; profiling production cần giám sát overhead. Không bật full heap dump chỉ để tìm network latency. Nếu cần heap/lock info, phạm vi và bảo vệ dữ liệu phải được duyệt. Khi có thể, dùng metrics/tracing nhẹ trước và profiler có mục tiêu sau.

## 15. Kết nối mạng: phân tích với client và gateway thật

### 15.1. Một phép đo HTTP phase ở môi trường test

Ví dụ dùng `curl` trên **endpoint HTTP test được phép** để ước lượng DNS/TCP/TLS/TTFB; không phải đo trực tiếp toàn bộ MCP workflow:

```bash
# TARGET_URL trỏ endpoint kiểm thử có quyền truy cập.
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  "$TARGET_URL"
```

Các trị số `time_...` được tính **từ đầu request**, không phải tất cả đều là duration độc lập có thể cộng lại. Để lấy từng khoảng, lấy **hiệu** giữa các mốc thích hợp. Kết quả không cho biết thời gian chờ connection trong pool của Java HTTP client; `curl` dùng client/pool riêng.

Với MCP, endpoint có thể yêu cầu headers, authentication, session và JSON-RPC đúng version. Không gửi request `GET` thiếu protocol rồi diễn giải `405` hoặc `401` như latency của `tools/call` thực.

### 15.2. Giữ một client HTTP pool đúng scope

Ví dụ WebClient cho **Orders API downstream**, không tự gắn với Spring AI MCP Client:

```java
package example.observability;

import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class OrdersApiClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider ordersConnectionProvider() {
        return ConnectionProvider.builder("orders-api")
            .maxConnections(40)
            .pendingAcquireTimeout(Duration.ofMillis(500))
            .build();
    }

    @Bean
    WebClient ordersApiWebClient(
            WebClient.Builder builder,
            ConnectionProvider ordersConnectionProvider) {

        HttpClient http = HttpClient
            .create(ordersConnectionProvider)
            .option(
                ChannelOption.CONNECT_TIMEOUT_MILLIS,
                1000
            )
            .responseTimeout(Duration.ofSeconds(3));

        return builder
            .baseUrl("https://orders-api.example.internal")
            .clientConnector(
                new ReactorClientHttpConnector(http)
            )
            .build();
    }
}
```

Đây là **cấu hình minh họa cho một client riêng gọi Orders API**, với các số 40/500 ms/1 s/3 s chỉ để học cách định vị. Nó **không tự thay pool của MCP Java SDK**: để chỉnh MCP HTTP transport phải dùng API/customizer hoặc HTTP client factory được **phiên bản SDK đó hỗ trợ**. Mọi cấu hình timeout cần phù hợp với total deadline và backend SLO. Đóng/dispose pool theo lifecycle để tránh leak.

### 15.3. Vì sao pendingAcquireTimeout cần kiểm theo workload?

Nếu một connection pool hết connection, client có thể chờ lâu trước khi gửi HTTP request. Khi hết `pendingAcquireTimeout`, đây là lỗi **local pool acquisition**. Chuyển nó thành “Orders API trả 504” sẽ đánh lạc hướng operator.

Đo:
- Pending acquire count.
- Thời gian chờ acquire.
- In-use/idle connections.
- HTTP client active streams nếu có.
- Response body consumption/connection release.
- Độ trễ server backend thực.

Nếu pending acquire luôn tăng nhưng server latency thấp, có thể tăng pool **sau khi** kiểm tra budget/quota. Nếu server vốn chậm và pool đầy vì mỗi request giữ connection lâu, tăng pool có thể khiến backend bị dồn tải thêm.

### 15.4. TLS và DNS không phải những thứ cần “tắt để tăng tốc”

- Không tắt certificate/hostname verification khi thấy handshake chậm hoặc lỗi.
- Không dùng HTTP thay HTTPS cho MCP protected resource chỉ để giảm latency.
- Không cache DNS vô hạn khi service discovery cần thay IP.
- Không bỏ token audience validation để “tiết kiệm thời gian auth”.
- Nếu dùng mTLS, đo handshake/resumption/connection reuse đúng contract.

Tối ưu hiệu năng **không được làm mất ranh giới bảo mật**.

## 16. Bounded concurrency và backpressure: bảo vệ dependency

Nếu backend Orders API chỉ cho phép 20 requests đồng thời ổn định, một MCP Server có thể cần **bulkhead/concurrency limiter** để không đổ 200 calls vào cùng dependency.

### 16.1. Semaphore đơn giản

```java
package example.observability;

import java.util.concurrent.Semaphore;

public final class BoundedOrderLookup {

    private final Semaphore permits = new Semaphore(16, true);
    private final OrderService orders;

    public BoundedOrderLookup(OrderService orders) {
        this.orders = orders;
    }

    public OrderSummary lookup(String orderId) {
        if (!permits.tryAcquire()) {
            throw new DependencyBusyException(
                "ORDERS_DEPENDENCY_BUSY"
            );
        }

        try {
            return orders.findAuthorizedOrder(orderId);
        } finally {
            permits.release();
        }
    }
}
```

`OrderService`, `OrderSummary` và `DependencyBusyException` là **thành phần ứng dụng tự định nghĩa**. Số 16 là **giới hạn ví dụ**, không phải cấu hình mặc định. `tryAcquire()` cho phản hồi nhanh khi đã đủ concurrency; một policy khác có thể dùng bounded wait hợp lệ nếu total deadline cho phép.

**Đừng coi semaphore là authorization.** Service vẫn phải kiểm principal/tenant/object scope, và thao tác có side effect vẫn cần idempotency/approval.

### 16.2. Limit theo đúng scope

Có thể giới hạn:
- Per MCP connection.
- Per tool/action.
- Per downstream backend.
- Per tenant/user để chống một tenant chiếm hết năng lực.
- Global across cluster nếu dependency có quota toàn cục.

Một `Semaphore` in-memory chỉ giới hạn **một JVM instance**. Nếu 10 pods mỗi pod cho 16 calls, downstream có thể nhận 160 concurrent calls. Cần capacity plan/global rate limits khi quotas dùng chung.

### 16.3. Backpressure không phải retry vô hạn

Khi limiter từ chối:
- Trả lỗi an toàn có mã như `DEPENDENCY_BUSY`.
- Có thể gợi ý retry sau, nhưng không mở vòng lặp không giới hạn.
- Tôn trọng remaining deadline và `Retry-After` nếu nguồn tin cậy có.
- Không tự retry `cancel_order` nếu trạng thái side effect chưa xác minh.
- Đo rejected/queued/dropped counts và SLO.

Nếu mọi tầng tự retry 3 lần, một request gốc có thể bị khuếch đại rất mạnh. Giả sử 50 user requests/s, mỗi lần gọi tool trung bình hai lần retry bổ sung:

\[
\lambda_{\text{tool attempts}}
= 50 \times (1 + 2)
= 150 \text{ attempts/s}
\]

Nếu downstream đang quá tải, retry mù làm nặng thêm sự cố. Cần **một retry policy có chủ đích**, không để HTTP client, MCP SDK, service layer và worker queue cùng retry độc lập mà không đếm tổng attempts.

## 17. Thiết lập deadline và timeout đúng theo đường đi

### 17.1. Ngân sách tổng

Giả sử hệ thống có deadline user-facing 8 giây **cho một use case cụ thể** (con số giả định):

| Chặng | Ngân sách ví dụ | Ghi chú |
|---|---:|---|
| Model chọn tool | 2.0 s | Giới hạn theo provider |
| MCP tool call | 3.0 s | Gồm queue, network, handler và dependency |
| Model tạo final answer | 2.0 s | Tùy output tokens |
| Overhead/retry headroom | 1.0 s | Không được vượt 8 s |
| **Tổng** | **8.0 s** | Mục tiêu workshop |

**Đây không phải các timeouts tự cộng chính xác trong async execution**; nó là ví dụ thiết kế budget. Nếu model đầu tiên dùng 4 s, không thể dành nguyên 3 s + 2 s + 1 s nữa mà vẫn giữ 8 s. Cần truyền **remaining budget/deadline** cho các phần tiếp theo.

### 17.2. Timeout hierarchy

Một thứ tự hợp lý theo mục tiêu thường là:
- Connect timeout ngắn hơn total tool deadline.
- Connection acquisition wait giới hạn riêng.
- Response timeout/idle timeout phù hợp với cách streaming.
- Downstream API timeout không vượt ngân sách tool còn lại.
- DB connection acquisition/query timeout có cơ chế rõ.
- Host cancellation không tự được hiểu là business rollback.

Không có thứ tự số học cứng áp dụng cho mọi RPC. Với SSE/streaming dài, `responseTimeout` và `idleTimeout` có semantics khác `totalDeadline`; kiểm client SDK.

### 17.3. Cancellation không đồng nghĩa rollback

Nếu host hủy `ChatClient` call hoặc đóng MCP connection khi quá deadline:
- MCP Server có thể vẫn chạy tool.
- Downstream Orders API có thể đã commit.
- Acknowledgment/response có thể bị mất.
- Trạng thái business outcome có thể là `UNKNOWN`.

Với read-only tool, retry có thể an toàn nếu contract thật sự read-only. Với mutation, cần operation ledger/idempotency/reconciliation. Không dùng `Thread.interrupt()` như bằng chứng backend hủy transaction.

### 17.4. Không đặt timeout dài chỉ để che queue

Nếu queue wait p95 tăng lên 4 giây, tăng HTTP client timeout từ 5 lên 30 giây có thể giảm số timeout nhưng:
- Giữ kết nối/threads lâu hơn.
- Tăng in-flight calls.
- Làm p99 tệ hơn.
- Tạo áp lực GC/memory.
- Khi server restart, nhiều operations có outcome chưa chắc.

Phải sửa nguyên nhân: giảm queue wait, capacity, backpressure, dependency latency hoặc fanout, và chỉ sau đó tinh chỉnh timeout.

## 18. Micrometer histograms, Prometheus và alerts

### 18.1. Bật histogram cho timer ứng dụng

Ví dụ phát triển mẫu timer theo các bucket:

```java
Timer timer = Timer.builder("app.mcp.tool.duration")
    .description("Tool handler latency")
    .tag("tool", "lookup_order")
    .tag("outcome", "success")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        java.time.Duration.ofMillis(100),
        java.time.Duration.ofMillis(500),
        java.time.Duration.ofSeconds(2)
    )
    .register(meterRegistry);
```

Ví dụ giả định `meterRegistry` là instance đã inject trong method. Các API Micrometer này có ở nhiều phiên bản, nhưng cần đối chiếu bản dependency. Việc phát các bucket có chi phí lưu trữ; chọn **SLO boundaries** và cardinality hợp lý. Nếu muốn dùng Prometheus `histogram_quantile`, cần có `_bucket` metrics trong registry thật; **timer count/sum một mình không đủ**.

### 18.2. PromQL minh họa

Nếu application timer được export với tên `app_mcp_tool_duration_seconds_bucket`, câu truy vấn tính p95 theo tool trong 5 phút:

```promql
histogram_quantile(
  0.95,
  sum by (le, tool) (
    rate(app_mcp_tool_duration_seconds_bucket[5m])
  )
)
```

Tốc độ tool calls (dựa trên timer count):

```promql
sum by (tool) (
  rate(app_mcp_tool_duration_seconds_count[5m])
)
```

Tỷ lệ lỗi ứng dụng (nếu timer có label `outcome`):

```promql
sum(rate(app_mcp_tool_duration_seconds_count{outcome="error"}[5m]))
/
sum(rate(app_mcp_tool_duration_seconds_count[5m]))
```

**Caveat:** tên metric có thể đổi theo naming convention của registry và cấu hình Micrometer; dùng đúng series hiện có. Biểu thức chia phải xử lý mẫu số bằng 0, cửa sổ ít sample và metric labels theo thực tế. Không dùng một query PromQL như “bằng chứng Spring AI tự xuất mọi timers”.

### 18.3. Alert conditions phải có nhiều tín hiệu

Một alert chỉ dựa trên “p99 lớn hơn X ms” dễ nhiễu nếu quá ít request. Có thể kết hợp:
- p95/p99 vượt SLO trong 5–15 phút.
- Có đủ lượng samples.
- Queue wait tăng và active pool sát max.
- Dependency error rate/timeout rate tăng.
- HTTP connection pending vượt mức.
- Saturation kéo dài qua các instances.
- Tỷ lệ business errors vs transport errors được tách riêng.

Cần phân biệt **user-facing SLO** và **hệ thống nội bộ**. Nếu một tool bị từ chối do `403` theo policy, đó là outcome bảo mật đúng, không nên tự đánh dấu là server outage.

### 18.4. Dashboard theo quan hệ nguyên nhân

Một dashboard hữu ích có các vùng:
1. Chat end-to-end p50/p95/p99 và thành công.
2. Model select/final latency + token rate.
3. MCP tool duration p95/p99 theo connection/tool.
4. Executor active/pool/queue wait/rejections.
5. HTTP client pending acquire/TTFB/connect errors.
6. MCP Server handler duration/concurrency.
7. Orders API p95/p99/error/429.
8. Hikari active/idle/pending/acquire/query latency.
9. JVM CPU/GC/threads/cgroup throttling.
10. Retry attempts, timeouts, `UNKNOWN` business outcomes.

Không cần 10 dashboard rời nếu một view tổng hợp có drill-down rõ. Mục đích là **so sánh đồng thời theo cùng time window** để tìm mối liên hệ.

## 19. Kiểm thử tải: đo saturation thay vì chỉ thử một request

### 19.1. Thiết kế workload

Một load test phải mô phỏng **tỷ lệ use cases** thực:
- 70% `lookup_order` đọc nhỏ, dễ cache.
- 20% `search_orders` trả danh sách có pagination.
- 10% tool tính toán/báo cáo chậm.

Các tỷ lệ là **mẫu workshop**, không phải số liệu traffic của doanh nghiệp. Với tool mutation `cancel_order`, dùng backend giả/test và dữ liệu không thật; không tạo hủy đơn production để đo throughput.

Cần ghi:
- Arrival rate (requests/s).
- Target concurrent users.
- Completion throughput.
- Error/timeout rate.
- p50/p95/p99.
- Mean and peak in-flight.
- Queue wait, connection acquire wait.
- Dependency saturation và resource utilization.
- Fanout tools per chat.
- Model simulation vs real provider.

### 19.2. Thử tải theo các bậc và giữ đủ thời gian

Ví dụ mức thử **giả định**, không phải lệnh chạy ngay:

| Giai đoạn | Mức tải ví dụ | Quan sát |
|---|---|---|
| Baseline | 5 requests/s | Chi phí mỗi request và correctness |
| Step 1 | 10 requests/s | Queue/connection wait |
| Step 2 | 20 requests/s | p95/p99 và throughput |
| Step 3 | 30 requests/s | Bắt đầu saturation ở đâu |
| Stress | 40–50 requests/s | Rejections và recovery |
| Cooldown | 5 requests/s | Hàng đợi có thoát không, memory leak? |

Dùng cùng workload, tool results và model fake để tái lập. Nếu chạy với model provider thật, throughput có thể bị provider rate limit trước khi tới MCP, khiến kết quả **không phản ánh capacity của MCP Server**.

### 19.3. k6 script minh họa cho endpoint test

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 10 },
    { duration: '2m', target: 20 },
    { duration: '1m', target: 0 }
  ],
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<1500']
  }
};

const BASE = __ENV.TEST_BASE_URL;
const TOKEN = __ENV.TEST_BEARER_TOKEN;

export default function () {
  if (!BASE || !TOKEN) {
    throw new Error('Missing test endpoint/token');
  }

  const payload = JSON.stringify({
    message: 'Tra cứu đơn test DH-1001'
  });

  const res = http.post(
    BASE + '/api/assistant/chat',
    payload,
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: 'Bearer ' + TOKEN
      },
      timeout: '8s'
    }
  );

  check(res, {
    'HTTP success': (r) => r.status === 200
  });
  sleep(0.2);
}
```

**Đây là ví dụ k6 trên endpoint ứng dụng `/api/assistant/chat` giả định**, không phải MCP `/mcp` wire request. Test đòi test environment, quyền và token thử nghiệm. Các thresholds 2%/1.500 ms là ví dụ, cần thay bằng SLO. Không lưu/in token trong logs hoặc source; không chạy script lên production/đơn hàng thật nếu chưa có kế hoạch và quyền.

**Quan trọng:** `stages.target` ở ví dụ là số virtual users theo mô hình closed workload, **không trực tiếp là requests/s**. Nếu muốn áp arrival rate xác định, dùng k6 scenarios dạng constant-/ramping-arrival-rate và capacity VUs phù hợp. Khi báo cáo phải phân biệt virtual users với actual RPS đo được.

### 19.4. Tách model latency khỏi MCP latency trong load test

Dùng hai lượt thử:
- **Test A:** Scripted/Fake ChatModel chọn `lookup_order` cố định và trả final cố định. Mục tiêu đo host/tool/MCP/backend.
- **Test B:** Provider model thật trong staging, nhỏ hơn và có giới hạn. Mục tiêu đo chất lượng tool selection, provider latency/rate limit và full end-to-end.

Không lấy capacity trong Test B để kết luận MCP transport nghẽn khi model provider đang `429`.

### 19.5. Test nên có positive controls

Nếu mock tool trả text mà không đi qua MCP, load test có thể báo throughput rất cao nhưng không đo server. Cần assert:
- `tools/call` thật được gửi.
- MCP Server counter tăng theo workload.
- Backend mock/test DB nhận đúng request count.
- Không có các lời gọi ngoài phạm vi tenant/quyền.
- Errors và p99 phản ánh toàn bộ tool path.

## 20. Fault injection: tạo nghẽn có chủ đích để kiểm công cụ quan sát

### 20.1. Tạo nghẽn thread pool

Trong test environment:
1. Tạo executor với `corePoolSize=2`, `maxPoolSize=2`, queue capacity 4.
2. Submit tasks blocking có barrier để giữ workers.
3. Tăng số requests đến khi queue đầy.
4. Quan sát queue depth/queue wait tăng, rồi rejection.
5. Xác minh tool failure được trả an toàn, không treo.
6. Release barrier và xem hệ thống phục hồi.
7. Đảm bảo không có mutation bị retry trùng.

Không dùng `Thread.sleep(...)` trong production endpoint để giả lập nghẽn. Fault injection phải cô lập vào test fixture, không ảnh hưởng dữ liệu thật.

### 20.2. Test JUnit bounded executor

```java
package example.observability;

import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

class ExecutorSaturationTest {

    @Test
    void boundedPoolRejectsWhenBusyAndQueueFull()
            throws InterruptedException {

        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(1);
        executor.setMaxPoolSize(1);
        executor.setQueueCapacity(1);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.initialize();

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                entered.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(entered.await(2, TimeUnit.SECONDS));

            // Worker bận; task này chiếm ô queue duy nhất.
            executor.execute(() -> {});

            // Lượt tiếp theo phải bị từ chối.
            assertThrows(RuntimeException.class, () ->
                executor.execute(() -> {})
            );
        } finally {
            release.countDown();
            executor.shutdown();
        }
    }
}
```

Ví dụ test trên là **unit/integration test executor Java**, chưa đi qua `ChatClient`/MCP. Với một Spring version, exception có thể là `TaskRejectedException` hay wrapper khác; chỉ yêu cầu một runtime rejection đã được kiểm. Dùng latch giúp xác định worker đang bận; timeout 2 s là guard cho test treo, không phải business timeout chuẩn.

### 20.3. Inject connection acquisition timeout

Dựng một test HTTP client pool có capacity thấp và một server chậm:
- Giữ tất cả connections đang xử lý các requests.
- Gửi request kế tiếp.
- Quan sát pending acquire và timeout.
- Xác nhận không tự phân loại thành `JSON-RPC error`.
- Nếu request chưa được gửi và có bằng chứng transport, có thể đánh dấu `NOT_SENT_CONFIRMED`.
- Nếu response timeout sau gửi, side-effecting operation có thể là `UNKNOWN`.

**Không dùng một tool mutation thật trong môi trường production để ép pool timeout**.

### 20.4. Inject downstream latency

Giả lập Orders API trả sau 1,5 s trong khi MCP Server CPU thấp:
- Tool handler span phải kéo dài.
- Orders API span chiếm phần lớn thời gian.
- Nếu thread blocking, active threads tăng và queue hình thành.
- Nếu callback reactive đúng, event loop không nên bị block bởi chờ non-blocking.
- Khi trả chậm kéo dài, concurrency limiter/retry budget phải hoạt động.

Mục tiêu: chứng minh **dependency chậm** là nguyên nhân trước khi tăng server threads.

### 20.5. Inject Hikari pool saturation

Trong test DB:
- Giới hạn pool connection count nhỏ.
- Tạo transactions/test fixtures giữ connection có kiểm soát.
- Gửi nhiều queries qua MCP tool.
- Quan sát `hikaricp.connections.pending` và acquire latency.
- Phân biệt queue wait của worker với DB pool wait.
- Release transactions và xem hệ thống phục hồi.
- Kiểm object-level authorization vẫn đúng khi load cao.

Đừng giữ transaction mở quá lâu trong một test dùng chung database của nhóm; dùng DB riêng/transaction teardown.

### 20.6. Inject server restart sau business commit

Với `cancel_order`:
1. Ghi operation ID/idempotency key trong store bền vững.
2. Cho backend commit action một lần.
3. Làm MCP Server mất kết nối trước khi gửi response.
4. Host quan sát timeout/EOF; outcome `UNKNOWN`.
5. Reconnect transport nếu cần, refresh catalog/session.
6. Đối soát theo operation key với backend.
7. Xác minh result `SUCCEEDED` và **side-effect count = 1**.
8. Không tự retry mutation với key mới hoặc server khác.

**Tuning performance không được phá tính đúng nghiệp vụ.** Retry để cải thiện availability mà tạo hai lần hoàn tiền là regression nghiêm trọng.

## 21. Phân tích ba tình huống bằng bảng số liệu giả định

### 21.1. Ca A — nghẽn thread pool của MCP Server

| Signal | Bình thường | Khi lỗi |
|---|---:|---:|
| Tool p95 | 250 ms | 2.300 ms |
| Queue wait p95 | 5 ms | 1.700 ms |
| Active workers | 4/16 | 16/16 |
| Queue depth | 0 | 30/32 |
| HTTP acquire p95 | 5 ms | 7 ms |
| Orders API p95 | 180 ms | 210 ms |
| DB pending | 0 | 0 |

**Giả thuyết ưu tiên:** workers/queue bị saturation; Orders API và network gần như bình thường.

**Điều cần kiểm tiếp:** vì sao workers giữ lâu? Thread dumps có chờ IO/lock, sync tool callback chạy trên pool đúng không, serialization có kéo dài không, arrival rate có vượt capacity hay không.

**Sửa thử nghiệm:** giảm thời gian giữ worker hoặc chuyển blocking IO đúng scheduler, giới hạn fanout, điều chỉnh pool/queue trong phạm vi backend capacity.

**Không làm:** tăng timeout lên 30 s mà không đo queue wait.

### 21.2. Ca B — nghẽn HTTP connection pool ở host

| Signal | Bình thường | Khi lỗi |
|---|---:|---:|
| Tool p95 | 250 ms | 1.500 ms |
| Host executor queue p95 | 3 ms | 5 ms |
| HTTP pending acquire | 0 | 70 |
| HTTP acquire p95 | 2 ms | 1.050 ms |
| MCP Server handler p95 | 170 ms | 180 ms |
| Orders API p95 | 130 ms | 140 ms |
| HTTP request errors | 0,2% | 4,0% |

**Giả thuyết ưu tiên:** connection pool/acquisition là điểm nghẽn trước khi server nhận request.

**Điều cần kiểm:** response bodies có được tiêu thụ/đóng không; có long-lived streams hay pool shared giữa các destinations; HTTP2 multiplexing; max pending/acquire timeouts; server quota và khả năng mở thêm connections.

**Sửa thử nghiệm:** xử lý connection leak, điều chỉnh pool đúng client/connection, bounded concurrency theo server. Nếu chỉ tăng pool mà backend quá tải, lỗi có thể chuyển xuống server.

### 21.3. Ca C — Orders DB pool cạn

| Signal | Bình thường | Khi lỗi |
|---|---:|---:|
| Tool p95 | 250 ms | 3.100 ms |
| Queue wait p95 | 5 ms | 400 ms |
| MCP Server handler p95 | 220 ms | 2.500 ms |
| Orders API p95 | 160 ms | 2.400 ms |
| DB acquire p95 | 3 ms | 1.900 ms |
| Hikari active | 5/20 | 20/20 |
| Hikari pending | 0 | 45 |
| Query execution p95 | 80 ms | 95 ms |

**Giả thuyết ưu tiên:** thiếu DB connections hoặc transactions giữ connection quá lâu; query runtime bản thân gần như không tăng.

**Điều cần kiểm:** transaction scope, long-running locks, số application pods × pool size, database max connections, blocking calls bên trong transaction. Nếu tăng pool 20→40 trên mỗi pod, database có đủ capacity không?

**Sửa thử nghiệm:** rút ngắn transaction, tránh giữ DB connection trong khi chờ HTTP/model, tối ưu pool sizing giữa nhiều pods, giới hạn concurrency. Tăng MCP Server threads lúc này có thể làm DB pending lớn hơn.

## 22. Những sai lầm quan sát và tối ưu phổ biến

### 22.1. “CPU thấp nên không có nghẽn”

Sai. IO-bound tool có thể giữ rất nhiều platform threads và connection dù CPU thấp. Hãy kiểm queue wait, thread states và connection pools.

### 22.2. “Tăng maxPoolSize luôn tăng throughput”

Sai. Nếu queue unbounded, executor có thể không tạo thêm workers như mong muốn. Nếu backend đã saturation, tăng workers còn làm pressure lớn hơn.

### 22.3. “Một HTTP 200 là thành công”

Sai. MCP có thể trả JSON-RPC `result` với `CallToolResult.isError=true`; nghiệp vụ thất bại. Ngược lại JSON-RPC `error` và HTTP transport errors là các lớp khác.

### 22.4. “Timeout nghĩa là request không tới server”

Sai. Read timeout hoặc HTTP `504` có thể xảy ra **sau khi backend commit**. Với mutation phải đối soát.

### 22.5. “Prometheus có app_mcp_tool_duration là đã bao phủ toàn chat”

Sai. Tool timer thường chỉ đo handler; model, queue, network và final answer cần phép đo riêng.

### 22.6. “Đặt tag traceId/orderId/userId giúp lọc metrics tốt hơn”

Sai về chi phí/cardinality và nguy cơ riêng tư. Dùng tags low-cardinality cho metrics; correlation IDs ở traces/logs được bảo vệ.

### 22.7. “Chỉ cần log thời gian method”

Sai. Queue wait, connection acquisition và GC/timing ngoài method có thể chiếm p99. Đo boundary và critical path.

### 22.8. “Tăng mọi timeout sẽ làm dịch vụ đáng tin hơn”

Sai. Nó có thể giữ threads/connections lâu, làm timeout hiếm hơn nhưng tail latency và resource pressure nặng hơn.

### 22.9. “WebFlux luôn non-blocking”

Sai. Một `block()`/JDBC/Thread.sleep trong event loop vẫn có thể nghẽn toàn bộ event loop. Phải kiểm path thực tế.

### 22.10. “Virtual threads giải quyết giới hạn database”

Sai. Virtual threads giúp xử lý blocking thread efficiency, không tạo thêm DB connections hoặc quota downstream.

### 22.11. “MCP Client HTTP config cũng chỉnh Orders API HTTP pool”

Không mặc định. MCP transport và downstream Orders API có thể dùng hai client instances, pool implementations và timeouts khác nhau.

### 22.12. “Connection reset là server restart”

Không đủ bằng chứng. Proxy, firewall, idle timeout, TLS, application deploy hoặc client resource leak đều có thể gây reset.

### 22.13. “Nhìn trung bình p95 giữa các pods là p95 toàn hệ thống”

Sai. Phải hợp nhất histograms/buckets/observations, không trung bình quantiles của các instances.

### 22.14. “Retry để khắc phục saturation”

Không mặc định. Khi dependency đang quá tải, retry không giới hạn có thể khuếch đại traffic. Với side effects còn có rủi ro lặp nghiệp vụ.

### 22.15. “Dùng server khác cùng tên tool khi một server chậm”

Sai nếu không có failover contract. Tool name không chứng minh cùng backend, tenant, authorization hoặc idempotency store.


## 23. Ma trận kiểm thử nghẽn và bằng chứng cần thu

Bảng dưới là **kế hoạch test**, không phải kết quả đã chạy. Mỗi trường hợp cần ghi phiên bản Spring AI/MCP SDK, transport, mức tải, test environment, dependency configuration và bằng chứng quan sát (metrics, traces, backend state, thread dump nếu cần).

### 23.1. Thread pool và scheduler

| Mã | Tình huống | Tín hiệu cần chứng minh |
|---|---|---|
| TP01 | Chạy tool bình thường với tải thấp | Queue wait thấp, handler đo đúng |
| TP02 | Cố định core/max pool nhỏ rồi tăng arrival rate | Active sát max, queue tăng |
| TP03 | Bounded queue đầy | Rejection được ghi và trả lỗi an toàn |
| TP04 | Unbounded queue khi tải quá capacity | Queue tăng, không ảo tưởng tăng maxPool |
| TP05 | Workers blocked ở HTTP downstream | CPU thấp nhưng active cao/queue tăng |
| TP06 | Workers blocked ở Hikari acquisition | Thread dump + DB pending cùng tăng |
| TP07 | CPU-bound tool với nhiều requests | CPU/GC/active threads cùng đo |
| TP08 | `CallerRunsPolicy` gọi từ event loop | Phát hiện risk blocking, không dùng production |
| TP09 | Reactive handler cố tình `block()` trong test | Event loop delay tăng, test phát hiện |
| TP10 | Chuyển blocking handler sang bounded scheduler | Event loop không còn bị giữ lâu |
| TP11 | Virtual threads được bật theo config | Không nhầm với downstream connection capacity |
| TP12 | Executor bean không được dùng bởi tool | Gauge 0 nhưng traces xác nhận tool đi nơi khác |
| TP13 | Task bị hủy trước khi chạy | Queue/in-flight counters không bị rò |
| TP14 | Thread pool shutdown trong lúc xử lý | Không mất audit/outcome, cleanup đúng |
| TP15 | Hai tenant cùng gửi công việc lớn | Per-tenant fairness/quota theo policy |

### 23.2. Network, transport và connection pool

| Mã | Tình huống | Tín hiệu cần chứng minh |
|---|---|---|
| NW01 | Connection reuse ở tải thấp | DNS/TCP/TLS không lặp không cần thiết |
| NW02 | HTTP connection pool saturated | Pending acquire và acquire p95 tăng |
| NW03 | HTTP response body không được release trong test | Leak/pending được phát hiện |
| NW04 | HTTP/2 multiplexing hoạt động | Không suy một request/một connection |
| NW05 | DNS lookup chậm | DNS phase tăng, không đổ lỗi query |
| NW06 | TCP connect timeout | Phân loại connect error, không parse thành MCP error |
| NW07 | TLS handshake mismatch | Fail closed, không tắt certificate verify |
| NW08 | Reverse proxy tăng TTFB | So client/server spans và gateway metrics |
| NW09 | Streamable HTTP session hết hạn | Reinitialize đúng version, không retry mutation mù |
| NW10 | Stream/SSE bị cắt sau khi tool xử lý | Kết quả chưa xác minh, đối soát nếu side effect |
| NW11 | HTTP 401/403 khi gọi MCP | Phân loại auth khác network saturation |
| NW12 | HTTP 429 từ MCP Server | Tôn trọng policy/quota và deadline |
| NW13 | stdio child process CPU cao | Child metrics tăng, HTTP host pool không liên quan |
| NW14 | stdio stdout bị trộn log thường | Framing lỗi và log chuyển stderr |
| NW15 | stdio process crash giữa tool call | Không coi restart là rollback |

### 23.3. Dịch vụ phụ thuộc và data layer

| Mã | Tình huống | Tín hiệu cần chứng minh |
|---|---|---|
| DP01 | Orders API nhanh, MCP handler chậm | Phân biệt server queue/auth/serialization |
| DP02 | Orders API cố tình delay | Downstream span chiếm phần lớn critical path |
| DP03 | Downstream trả 429 | Không retry khuếch đại vượt quota |
| DP04 | Downstream trả 503 | Circuit breaker/backoff theo ranh giới |
| DP05 | Hikari connection pool cạn | Active=max, pending/acquire latency tăng |
| DP06 | SQL query chậm do thiếu index (test DB) | Query execution span tăng |
| DP07 | DB lock contention | Lock wait/transaction timing tăng |
| DP08 | Transaction giữ connection khi chờ HTTP | Tìm giữ connection không cần thiết |
| DP09 | Nhiều app pods × Hikari max pool | Tổng DB connections không vượt capacity |
| DP10 | JWKS refresh/network introspection chậm | Auth dependency được đo riêng |
| DP11 | JWT sai audience/issuer | Bị từ chối, không giảm security để tăng tốc |
| DP12 | Model inference lượt đầu chậm | Model select span tăng, tool span ổn |
| DP13 | Model final inference chậm | Model final span tăng, không nhầm MCP |
| DP14 | Context/tool schema quá lớn | Model latency, token usage và payload đo được |

### 23.4. Observability và thống kê

| Mã | Tình huống | Tín hiệu cần chứng minh |
|---|---|---|
| OB01 | Một tool handler có Timer.Sample | Timer count/duration tăng đúng |
| OB02 | Queue trước handler tăng nhưng handler nhanh | Có queue wait metric độc lập |
| OB03 | Một callback chạy hai lần | Count và trace cho thấy duplicate |
| OB04 | `isError=true` với HTTP 200 | Không tính thành business success |
| OB05 | JSON-RPC error khác HTTP timeout | Error categories độc lập |
| OB06 | Metric chứa userId/orderId làm label | Cardinality policy chặn |
| OB07 | Raw prompt/token xuất hiện trong trace | Security check FAIL; sanitize |
| OB08 | Distributed trace thiếu MCP Server span | Ghi rõ propagation gap |
| OB09 | Trace spans song song | Critical path không tính bằng tổng child durations |
| OB10 | Sampling thấp bỏ sót sự cố p99 | Histogram/sampling plan đủ bằng chứng |
| OB11 | Mỗi pod có p95 khác nhau | Tính quantile tổng từ histogram, không trung bình p95 |
| OB12 | Agent/tool metrics tự instrumentation trùng | Không double-count cùng một boundary |

### 23.5. Resilience, tải và tính đúng nghiệp vụ

| Mã | Tình huống | Tín hiệu cần chứng minh |
|---|---|---|
| RL01 | Ramp load từ thấp đến cao | Saturation point có bằng chứng |
| RL02 | Tải cao kéo dài | Queue không tăng vô hạn khi đã bounded |
| RL03 | Giảm tải sau stress | Queue/latency phục hồi, không leak |
| RL04 | Retry 2 lần ở 50 req/s | Metrics thấy traffic amplification |
| RL05 | Timeout connect trước khi gửi | Phân loại đúng request dispatch evidence |
| RL06 | Timeout sau `cancel_order` commit | Outcome `UNKNOWN` rồi reconcile |
| RL07 | Retry mutation với idempotency key cũ | Backend chỉ có một side effect |
| RL08 | Retry cùng key nhưng payload khác | Backend từ chối fingerprint mismatch |
| RL09 | Downstream policy từ chối | Không dùng token/admin fallback |
| RL10 | Quyền requester bị thu hồi trước dispatch | Chặn action dù callback còn được đăng ký |
| RL11 | Load test bằng fake model | Chứng minh đã thật sự đi qua MCP Server |
| RL12 | Load test dùng model thật và bị 429 | Phân biệt provider quota với MCP capacity |
| RL13 | Hai MCP Servers cùng tool name | Không failover nhầm server khi nghẽn |
| RL14 | Thay executor max size trong test | So sánh p99, queue, DB pending, errors trước/sau |
| RL15 | Reconnect storm sau server restart | Backoff/jitter + single-flight reconnect |
| RL16 | MCP SDK upgrade | Metric names và callback execution được kiểm lại |

### 23.6. Chấm kết quả test

Không chỉ ghi “PASS vì API trả 200”. Mỗi test nên ghi:
- **Điều kiện ban đầu**: concurrency, RPS, pool sizes, protocol/SDK version.
- **Fault injection point**: trước enqueue, lúc acquire connection, trước/ sau DB commit.
- **Observations**: timer, counter, gauge, traces và CPU/GC.
- **Expected behavior**: queue bounded, HTTP response shape, denial, retry behavior.
- **Business outcome**: side effect count, idempotency key, authorization.
- **Exit criteria**: đúng SLO, không mất quyền, không duplicate side effects.
- **Status**: PASS, FAIL, NOT_RUN hoặc SKIPPED_WITH_REASON.

## 24. Thực hành: xác định nút nghẽn của lookup_order

### 24.1. Kiến trúc bài lab

```mermaid
flowchart LR
    LOAD[k6 / JUnit Load Driver] --> HOST[Spring AI Host]
    HOST --> FAKE[Scripted ChatModel]
    HOST --> MCPCL[MCP Client]
    MCPCL --> MCPS[MCP Server]
    MCPS --> ORD[Controlled Orders API]
    ORD --> DB[(Test DB)]
    HOST --> OBS[Micrometer Registry]
    MCPS --> OBS
    ORD --> OBS
    OBS --> DASH[Grafana / Trace Backend]
```

Dùng **fake ChatModel** để kiểm soát số lần gọi tool và không để model provider chiếm latency. MCP Server/Client vẫn phải chạy trên **transport được kiểm thử**; test không được chỉ mock toàn bộ `ToolCallback` rồi tuyên bố đã đo MCP performance.

### 24.2. Chuẩn bị

1. Khóa Spring Boot/Spring AI BOM, MCP Java SDK, JDK và protocol version.
2. Chọn một transport `stdio` hoặc Streamable HTTP; nếu ứng dụng dùng cả hai, lặp lại test cho cả hai.
3. Dựng backend `lookup_order` trong môi trường test có dữ liệu fixture, không dùng production orders.
4. Cấu hình `ChatClient` với scripted/fake model luôn gọi `lookup_order("DH-1001")` một lần rồi trả final.
5. Xác nhận MCP Server có `lookup_order` trong `tools/list` và inputSchema đúng.
6. Thêm timer ở host callback, server handler, Orders API, DB query.
7. Thêm gauges executor active/queue và HTTP pending/DB pending theo client/pool thực.
8. Kích hoạt tracing phù hợp; không gửi token hoặc raw order data vào spans.
9. Chạy smoke request và assert **MCP Server backend counter = 1**.
10. Chạy các mức tải thấp, trung bình và cao; thu kết quả ít nhất một window đủ sample cho p95/p99.

### 24.3. Bài A — giả lập worker pool nghẽn

1. Chọn một blocking tool executor **thực sự được dùng**, giới hạn core/max nhỏ ở test.
2. Đặt backend delay có kiểm soát.
3. Tăng arrival rate để queue dần đầy.
4. Đo `queueWait` và `workTime` riêng.
5. Tìm rejection threshold.
6. Chứng minh khi giảm delay backend hoặc tăng concurrency hợp lý thì queue wait thay đổi.
7. Nếu tăng threads làm DB pending tăng, ghi nhận đó là bottleneck dịch chuyển, không coi là tối ưu thành công.

**Kết quả mong đợi:** thấy rõ queue wait trước handler tăng, có bounded rejection, và không mất audit/authorization.

### 24.4. Bài B — giả lập HTTP pool nghẽn

1. Dùng HTTP transport test đã được khóa với pool size nhỏ.
2. Tạo nhiều read-only tool calls song song.
3. Đo pending acquire, acquire timeout và HTTP response latency.
4. Xem MCP Server handler vẫn nhanh nhưng host tool timer kéo dài.
5. Kiểm response bodies được consume/release.
6. Thay pool size hoặc concurrency, so sánh queue wait.
7. Không cho test dùng sai server/endpoint hoặc tắt TLS verification để dễ PASS.

**Kết quả mong đợi:** có bằng chứng rằng nghẽn nằm **trước server** trong connection acquisition, không phải backend query.

### 24.5. Bài C — giả lập DB pool nghẽn

1. MCP Server gọi Orders API test.
2. Backend dùng một Hikari pool nhỏ; giới hạn DB concurrency trong môi trường cô lập.
3. Có barrier để một số transactions giữ connection.
4. Tăng số `lookup_order` requests.
5. Đo Hikari pending/acquire và query execution riêng.
6. Chứng minh acquire tăng mạnh trong khi query time gần như không tăng.
7. Giảm thời gian giữ transaction hoặc giới hạn callers rồi đo lại.
8. So sánh total latency, tool p99 và kết quả business.

**Kết quả mong đợi:** chứng minh nguyên nhân nằm ở database connection wait; tăng MCP threads không giải quyết tận gốc.

### 24.6. Bài D — kiểm chống thực thi trùng dưới tải

1. Thêm tool `cancel_order` trong backend test với authorization và approval.
2. Mỗi operation có idempotency key bền vững.
3. Tiêm fault **sau backend commit nhưng trước MCP response**.
4. Host không tự retry operation với key mới.
5. Backend status lookup xác nhận outcome.
6. Assert side-effect count = 1 dù có reconnect/retry cho cùng operation.
7. Test quyền bị thu hồi trong khi chờ → không thực thi action mới.
8. Metrics/traces phải báo rõ `UNKNOWN` rồi `SUCCEEDED` sau đối soát.

**Kết quả mong đợi:** biện pháp resilience không đánh đổi **business correctness**.

### 24.7. Báo cáo lab

Một mẫu ngắn:

```text
Use case: lookup_order
Tool: lookup_order
Model: scripted fake
Transport: streamable-http
Concurrency profile: [điền]
Arrival rate / actual throughput: [điền]
Client p95/p99: [điền]
Server handler p95/p99: [điền]
Executor queue-wait p95: [điền]
HTTP acquire p95: [điền]
Orders API p95: [điền]
DB acquire/query p95: [điền]
Error categories: [điền]
Root cause hypothesis: [điền]
Evidence confirming/rejecting hypothesis: [điền]
Change applied: [điền]
Before/after comparison: [điền]
Security/business correctness: PASS/FAIL/NOT_RUN
```

Đừng điền số liệu giả thành kết quả production. Khi chưa chạy test thì ghi `NOT_RUN`; bài học này cung cấp phương pháp, không tự tạo evidence.

## 25. Runbook: điều tra một đợt p99 đột ngột tăng

### 25.1. Thu thập tối thiểu trong cửa sổ sự cố

1. **Triage:** xác định endpoint/tool/tenant impact, time window và mức độ user-facing.
2. **SLO:** p95/p99/throughput/errors trước và trong sự cố.
3. **Trace:** chọn một số request chậm, kiểm timeline model/tool/network/downstream.
4. **Thread:** executor queue wait/active/rejections; thread dump nếu cần.
5. **Network:** pending connection acquisition, connect/TLS/TTFB/timeouts.
6. **Dependency:** Orders API p95, DB/Hikari, locks, quota/rate limit.
7. **JVM:** CPU, GC pauses, memory, cgroup throttling.
8. **Fanout:** calls/chat, retries, backoff, concurrent streams.
9. **Change events:** deployment, SDK upgrade, policy/OAuth rotation, autoscaling.
10. **Correctness:** có operation `UNKNOWN`/duplicate side effects nào không?

### 25.2. Mitigation tạm thời đúng ranh giới

Nếu hệ thống đang quá tải:
- Giới hạn concurrency ở ingress/tool/downstream.
- Chặn retries gây khuếch đại.
- Giảm số tools mỗi request nếu có thể mà không làm sai chức năng.
- Ưu tiên read-only paths nếu business policy cho phép.
- Mở circuit breaker tại dependency không sẵn sàng.
- Tạm ngừng tool mutation rủi ro nếu không xác minh được outcome.
- Chạy đối soát operations `UNKNOWN`.
- Kiểm authz không bị bypass khi bật fallback/cache.

**Không dùng cách “khắc phục” như tắt xác thực, tắt TLS, gửi token admin, xóa idempotency ledger hoặc retry giao dịch với key mới.**

### 25.3. Xác nhận phục hồi

Sau mitigation:
1. Tool p95/p99 giảm về SLO đã định.
2. Queue wait không tăng liên tục.
3. Connection pending giảm, không còn leak.
4. Downstream p95/429/503 cải thiện.
5. Error/timeout rate giảm ở **đúng tầng**.
6. Throughput đáp ứng nhu cầu và không tạo retry storm.
7. Hệ thống không rò identity/PII/trace data.
8. Side-effecting operations được đối soát; không còn unknown outcomes không kiểm soát.
9. Có regression tests cho trigger của sự cố.
10. Có kế hoạch revert nếu thay đổi capacity gây tác dụng phụ.

## 26. Checklist triển khai production

### 26.1. Ranh giới đo lường

- [ ] Đã phân biệt chat end-to-end, model, callback, MCP transport, server handler, dependency.
- [ ] Có p50/p95/p99 theo tool và connection, không chỉ average.
- [ ] Có queue wait độc lập với handler execution time.
- [ ] Có HTTP connection acquisition/timing nếu client hỗ trợ.
- [ ] Có DB pool acquisition và query duration riêng.
- [ ] Có model select/final latency và tool calls per chat.
- [ ] Không tính `isError=true` thành business success.
- [ ] Trace spans/metrics có identity nguồn, không tự ghép bằng tool name mơ hồ.
- [ ] Ghi rõ version và metric/Observation conventions đang dùng.

### 26.2. Executor, network và dependencies

- [ ] Biết executor thực sự xử lý từng MCP tool/callback.
- [ ] Queue được giới hạn và rejection được xử lý an toàn.
- [ ] Không block Reactor event loop bởi IO/JDBC/`Thread.sleep`.
- [ ] Không tăng threads nếu downstream/DB pool đang cạn.
- [ ] HTTP pool/connection reuse/stream lifecycle được đo.
- [ ] TLS và OAuth vẫn được xác minh khi có performance issue.
- [ ] Hikari pool sizing tính theo tổng pods và DB capacity.
- [ ] Có per-connection/per-tool concurrency limits theo capacity.
- [ ] Timeout budgets phù hợp total request deadline.
- [ ] Không dùng retry vô hạn hoặc fallback sang server khác sai quyền.
- [ ] Với `stdio`, stdout chỉ chứa protocol messages theo transport, logging được tách.

### 26.3. Tính đúng và bảo mật

- [ ] Model/ToolContext/`_meta` không cung cấp quyền truy cập đáng tin.
- [ ] MCP Server kiểm principal, tenant, object-level access trước thao tác.
- [ ] Logs/traces/metrics không chứa token, raw prompts hoặc PII không cần thiết.
- [ ] Metrics không dùng high-cardinality userId/orderId/traceId labels.
- [ ] Backpressure không làm host retry side effects thiếu idempotency.
- [ ] Timeout sau khi gửi mutation dẫn tới `UNKNOWN` và đối soát.
- [ ] Có idempotency key/ledger thực sự ở backend.
- [ ] Server restart/reconnect không tự thực thi lại nghiệp vụ.
- [ ] Có fault-injection tests cho commit-before-response và quyền bị thu hồi.

### 26.4. Vận hành và kiểm thử

- [ ] Có dashboards đồng bộ time window cho host, MCP Server và dependencies.
- [ ] Có alert trên latency **và** saturation/error rate với lượng mẫu phù hợp.
- [ ] Có playbook lấy thread dumps/JFR có quyền và retention an toàn.
- [ ] Có load tests với fake model để tách MCP capacity khỏi model provider.
- [ ] Có provider smoke tests riêng, không nhầm với benchmark MCP.
- [ ] Có kiểm thử hàng đợi đầy, connection pending, Hikari pending và downstream delay.
- [ ] Có đo trước/sau khi điều chỉnh pool, concurrency hoặc timeout.
- [ ] Không tuyên bố một optimization thành công nếu p99/correctness xấu đi.
- [ ] Có review lại sau nâng Spring AI, MCP Java SDK, Netty, Boot và Micrometer.

## 27. Tổng kết

- **Một câu trả lời chậm không đủ để biết nghẽn ở đâu.** Cần phân rã `ChatClient → ToolCallback → MCP Client → MCP Server → downstream` và quan sát critical path.
- **Thread pool nghẽn** thường thể hiện qua active workers cao, queue wait tăng, rejection; nhưng nguyên nhân sâu có thể là workers đang chờ IO/DB.
- **Connection pool/mạng nghẽn** thể hiện qua pending acquire, DNS/TCP/TLS/TTFB, proxy/stream timeout; không đồng nhất với server xử lý chậm.
- **Dịch vụ phụ thuộc nghẽn** thể hiện qua Orders API latency, Hikari pending, SQL locks/queries, OAuth introspection hoặc model provider.
- **Little's Law** giúp kiểm tra concurrency trung bình trong hệ thống ổn định, không được diễn giải thành công thức bắt buộc cho số Java threads.
- **Micrometer timers + gauges + histograms + tracing** giúp đưa ra giả thuyết dựa trên bằng chứng; metric names và instrumentation phụ thuộc dependency/version.
- **Không đặt traceId/userId/orderId làm metric labels** vì cardinality, privacy và storage cost; dùng correlation an toàn ở logs/traces.
- **Bounded queues, bulkheads, backpressure và deadline budgets** thường hữu ích hơn việc chỉ tăng threads/connections/timeouts.
- **Retry có thể làm tình hình tệ hơn** khi dependency saturation và có thể gây double execution với mutation.
- **Timeout sau dispatch không chứng minh side effect thất bại**. Với tool có side effect, phải dùng idempotency/reconciliation và chỉ báo outcome đúng khi có bằng chứng.
- **Test performance phải kiểm business correctness**: load test có p99 đẹp nhưng sai tenant hoặc hoàn tiền hai lần là không đạt.

**Câu hỏi tự kiểm tra:** `lookup_order` p99 tăng từ 400 ms lên 3 s. MCP Server CPU chỉ 20%, các thread xử lý đều bận, `hikaricp.connections.pending` tăng từ 0 lên 45, thời gian lấy DB connection p95 lên 1,9 s, còn query execution p95 chỉ tăng từ 80 lên 95 ms. Có nên tăng ngay `ThreadPoolTaskExecutor.maxPoolSize`? **Không.** Bằng chứng cho thấy điểm nghẽn lớn nằm ở **DB connection acquisition** hoặc transaction đang giữ connection quá lâu. Cần kiểm pool/transaction/DB capacity và giới hạn concurrency trước; tăng số worker có thể làm nhiều request cùng chờ DB hơn.

## 28. Nguồn đối chiếu phiên bản và công cụ

Tài liệu nên tra cứu khi xây instrumentation/test theo bộ dependency đang chạy (các đường dẫn chỉ để đối chiếu, **không phải xác nhận rằng một metric tự xuất hiện trong mọi phiên bản**):

- **Spring AI Reference:** `ChatClient`, tool calling, MCP Client/Server và các tính năng observability tùy version. https://docs.spring.io/spring-ai/reference/
- **MCP Specification:** `tools/call`, results/errors, `stdio`/Streamable HTTP, session/authorization theo protocol version. https://modelcontextprotocol.io/specification
- **MCP Java SDK:** transport, lifecycle, tool callbacks và request/response API theo release. https://github.com/modelcontextprotocol/java-sdk
- **Spring Boot Actuator & Observability:** quản lý metrics, tracing, health và exposure policies. https://docs.spring.io/spring-boot/reference/actuator/observability.html
- **Micrometer Reference:** Timer, Gauge, Distribution Statistics, Percentile Histograms, Observation API và meter filtering. https://docs.micrometer.io/micrometer/reference/
- **Reactor Netty Reference:** HTTP client, connection providers, metrics, timeouts và event loop behavior. https://projectreactor.io/docs/netty/release/reference/
- **Spring Framework Task Execution/Scheduling:** `ThreadPoolTaskExecutor` và executor configuration. https://docs.spring.io/spring-framework/reference/integration/scheduling.html
- **HikariCP Project:** pool properties và connection metrics theo version. https://github.com/brettwooldridge/HikariCP
- **OpenTelemetry:** distributed tracing, context propagation, cardinality và spans. https://opentelemetry.io/docs/
- **Prometheus:** histograms, rates, `histogram_quantile` và alerting. https://prometheus.io/docs/
- **Grafana k6:** load testing, arrival-rate scenarios, thresholds và scripting. https://grafana.com/docs/k6/latest/
- **Java Flight Recorder (JFR):** JVM profiling/diagnostics theo JDK version. https://docs.oracle.com/en/java/

**Nguyên tắc cuối:** muốn tối ưu Spring AI MCP đúng, trước hết phải biết **“request đang chờ worker, chờ connection hay chờ dependency nào?”**. Trả lời bằng **queue wait, connection acquisition, dependency spans và backend evidence**, rồi thử sửa trong môi trường kiểm soát và xác nhận **latency, throughput, bảo mật lẫn tính đúng nghiệp vụ** đều đạt.
