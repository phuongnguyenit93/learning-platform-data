# Phát hiện nghẽn ở CPU, heap, GC, pool hoặc hệ thống đích

> **Chương:** Hiệu năng  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Chẩn đoán hiệu năng end-to-end của HTTP client outbound trong ứng dụng Java/Spring. Bài học phân tích CPU, heap, allocation, garbage collection, direct/native memory, thread/executor/event loop, JDBC/HTTP connection pools, hàng chờ, DNS/TCP/TLS, network và năng lực của hệ thống đích. Ví dụ dùng Java 17+, Spring, Micrometer, JFR, JDK Flight Recorder, JDK HttpClient, Apache HttpClient 5, OkHttp và Reactor Netty; API/meter cụ thể cần xác minh theo phiên bản triển khai.

## 1. Tình huống: HTTP client chậm nhưng nguyên nhân không nằm ở HTTP

Một ứng dụng tích hợp gọi Inventory API. Dashboard cho thấy p99 của thao tác kiểm tra tồn kho tăng từ 250 ms lên 8 giây. Nhóm vận hành nhìn thấy nhiều timeout và lập tức nghi ngờ nhà cung cấp. Tuy nhiên, cùng thời điểm:

- CPU của pod gần mức quota tối đa, có CPU throttling.
- Heap occupancy tăng liên tục, GC chạy dày và có pause dài.
- HTTP connection pool gần hết capacity, pending acquire tăng.
- Một số requests mất nhiều giây trước khi thực sự gửi ra mạng.
- Inventory API ở phía đối tác vẫn có server-side p95 gần bình thường.

Một HTTP request đi qua nhiều tài nguyên và nhiều hệ thống. Nếu chỉ nhìn tổng latency hoặc HTTP status, ta không biết nó đang **tính toán**, **chờ bộ nhớ**, **đợi thread**, **đợi connection**, **đợi mạng** hay **đợi upstream**.

```mermaid
flowchart LR
    A["Business operation"] --> B["Application queue"]
    B --> C["CPU / worker / event loop"]
    C --> D["Heap / allocation / GC"]
    C --> E["HTTP connection pool"]
    E --> F["DNS / TCP / TLS / proxy"]
    F --> G["Target service"]
    G --> H["Response headers / body"]
    H --> I["Decode / validation"]
    I --> J["Database / downstream"]
    J --> K["Operation result"]
```

**Nghẽn (bottleneck)** là tài nguyên hoặc giai đoạn giới hạn throughput/latency của hệ thống trong workload đang xét. Một ứng dụng có thể có nhiều nghẽn cùng lúc; nghẽn đầu tiên tạo ra backlog, sau đó backlog làm các tài nguyên khác bận theo.

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân rã latency của một logical operation thành queue wait, admission, pool acquire, connect/TLS, response, body decode và downstream persistence.
2. Phân biệt CPU utilization cao với CPU saturation, wall-clock wait và thread blocked.
3. Phát hiện allocation pressure, heap retention, GC overhead, direct/native memory và buffer leaks.
4. Đọc thread dumps/JFR để phân biệt CPU hot path, lock contention, thread starvation và event-loop blocking.
5. Phân tích Hikari/JDBC pool, HTTP connection pools, HTTP/2 streams, bulkheads và application queues.
6. Nhận biết DNS, TCP, TLS, proxy, network bandwidth, packet loss và target service là nguồn gây chậm.
7. Dùng Little's Law, throughput, concurrency, utilization và latency percentiles để ước lượng capacity.
8. Thiết kế load tests, stress tests, soak tests và fault injection để tái hiện bottleneck.
9. Chọn mitigation có kiểm chứng, không tăng pool/threads/heap một cách mù quáng.
10. Xây dashboard, alerts và runbook dựa trên triệu chứng lẫn bằng chứng nguyên nhân.

## 2. Nguyên tắc chẩn đoán: đo đường đi trước khi thay cấu hình

### 2.1. Một logical operation có nhiều HTTP attempts

Ví dụ business operation `reserveInventory` có thể gọi:

```text
logical operation: reserve order-104
  attempt 1: POST /reservations -> 503
  backoff: 200ms
  attempt 2: POST /reservations -> 201
  database commit: 40ms
```

Metrics cần phân biệt:

| Đại lượng | Đơn vị đo | Ví dụ |
| --- | --- | --- |
| Logical operations | Business actions | 1 reservation |
| HTTP attempts | Requests thực gửi | 2 attempts |
| Redirect hops | Requests follow qua Location | 0 hoặc nhiều |
| Pool acquire | Lần chờ lấy capacity | 2 leases |
| Connections created | Kết nối mạng mới | Có thể chỉ 1 hoặc 2 |
| Target operations | Work provider thực hiện | Có thể 1 nếu idempotency dedupe |

Nếu timer đặt quanh toàn bộ operation, nó đo logical latency. Nếu timer đặt quanh connector, nó đo HTTP attempt theo boundary của connector. Không so hai loại timer như cùng một population.

### 2.2. Decompose latency

```text
T_total =
    T_app_queue
  + T_admission
  + T_executor_wait
  + T_pool_acquire
  + T_dns
  + T_tcp_connect
  + T_tls_handshake
  + T_request_write
  + T_server_wait_and_processing
  + T_response_transfer
  + T_decode_validate
  + T_downstream_persist
```

Đây là mô hình tư duy. Trong async I/O, streaming, multiplexing hoặc instrumentation khác nhau, một số giai đoạn chồng lấn và không thể cộng chính xác các timer độc lập. Cần xác định timestamp start/end của từng span/meter trước khi phân tích.

### 2.3. Thứ tự chẩn đoán thực dụng

1. Xác định user/business SLO nào đang vi phạm và từ thời điểm nào.
2. Xem throughput, attempts per operation, error/timeout/retry rate.
3. Phân rã latency theo các phases và xác định **giai đoạn tăng đầu tiên**.
4. So sánh CPU, memory, GC, thread, pools, queues và target metrics cùng time window.
5. Dùng JFR/thread dump/profiler/network traces để kiểm tra giả thuyết.
6. Thay đổi một biến có kiểm soát, chạy lại workload tương đương và đo kết quả.

Không bắt đầu bằng tăng maxConnections, maxThreads, heap size hoặc timeout. Một thay đổi có thể che symptom và chuyển overload sang tầng kế tiếp.

### 2.4. Bảng triệu chứng ban đầu

| Triệu chứng | Nghẽn cần kiểm tra trước |
| --- | --- |
| CPU cao, latency tăng, throughput không tăng | CPU saturation, allocation/GC, serialization, crypto |
| CPU thấp, requests chờ lâu | Network, pool acquire, locks, queue, upstream |
| Heap tăng, GC thường xuyên | Allocation rate, retained objects, unbounded buffering |
| Heap ổn nhưng RSS tăng | Direct buffers, native memory, thread stacks, mmap |
| Hikari active=max, pending tăng | JDBC connection hold, DB slow/locks |
| HTTP pool leased=max, pending tăng | Upstream slow, body leak, concurrency quá cao |
| Event-loop lag tăng | Blocking callback, CPU throttling, GC pause |
| DNS/connect/TLS tăng | Resolver, network, proxy, handshake churn |
| Client TTFB cao, target server processing thấp | Queue/proxy/network trước hoặc sau target |
| 429/503 tăng cùng retry ratio | Quota saturation, retry amplification |
| p50 ổn, p99 tăng mạnh | Heavy-tail, queueing, lock, GC pause, noisy neighbor |

## 3. Latency, throughput, concurrency và saturation

### 3.1. Định luật Little

Trong một hệ thống ổn định, với định nghĩa boundary nhất quán:

\[
L = \lambda W
\]

Trong đó:

- `L` là số operations trung bình đang ở trong hệ thống (in-flight).
- `λ` là throughput/arrival rate trung bình (operations mỗi giây).
- `W` là thời gian trung bình trong hệ thống (giây).

Ví dụ: HTTP client hoàn tất 100 attempts/giây, latency trung bình 200 ms:

\[
L = 100 \times 0.2 = 20
\]

Khoảng 20 attempts đang in-flight trung bình. Nếu latency tăng lên 2 giây và throughput vẫn là 100/s, concurrency cần khoảng 200. Nếu pool/bulkhead chỉ cho phép 32 attempts, queue sẽ tăng hoặc requests bị reject.

**Giới hạn:** Little's Law nói về trung bình ở trạng thái ổn định. Không thay p99 vào công thức để khẳng định capacity chính xác; burst traffic, heavy-tail latency, retries, HTTP/2 streams và cancellation cần load test riêng.

### 3.2. Queueing làm latency tăng phi tuyến

Khi utilization của một resource tiến sát 100%, một burst nhỏ hoặc một vài tasks chậm có thể tạo hàng chờ lớn. Pool có 32 permits không có nghĩa 32 permits luôn đủ; throughput thực phụ thuộc service time, distribution, fairness và thời gian resource bị giữ.

```text
arrival rate < service capacity:
  queue may remain bounded

arrival rate ~= service capacity:
  small variance/burst can grow queue

arrival rate > service capacity:
  queue grows until rejection, timeout or memory exhaustion
```

Đừng dùng queue không giới hạn để che việc hệ thống đang nhận nhiều work hơn khả năng xử lý. Bounded queue + admission control + explicit rejection/defer policy giúp overload có thể quan sát và kiểm soát.

### 3.3. p50, p95, p99 và max

- p50 mô tả request điển hình, nhưng có thể che một nhóm bị chậm.
- p95/p99 cho biết tail latency và thường quan trọng với user-facing SLO.
- Max rất nhạy với outliers, scrape windows và sample size.
- Average có thể trông bình thường dù một tỷ lệ requests timeout.

So sánh percentiles trên cùng population, cùng time window và cùng timer boundary. Không lấy average của p99 từ nhiều pods làm p99 tổng; dùng histogram buckets có thể aggregate đúng theo hệ metrics.

### 3.4. Throughput và goodput

Throughput HTTP attempts có thể tăng trong khi số logical operations thành công không đổi vì retries/redirects. Theo dõi:

```text
attempts_per_second
logical_operations_per_second
successful_operations_per_second
attempts_per_logical_operation
bytes_received_per_second
business_records_completed_per_second
```

**Goodput** là lượng công việc hữu ích hoàn tất, không phải tổng requests gửi đi. Khi tối ưu hiệu năng, cần tăng goodput trong khi giữ SLO và correctness, không đơn giản làm số HTTP calls/giây cao hơn.

## 4. CPU bottleneck: compute, contention hay throttling?

### 4.1. CPU utilization không đủ để kết luận

CPU usage cao có thể do:

- JSON serialization/deserialization, validation, compression.
- TLS encryption/decryption và certificate verification.
- Hashing, signature, token generation hoặc cryptographic operations.
- Logging, regex, mapping và object transformations.
- Garbage collection.
- Busy loops, retry loops hoặc polling.

CPU usage thấp nhưng latency cao có thể là threads đang block trên network, pool, locks hoặc scheduler. Trong container, process CPU thấp so với host có thể do **CPU quota throttling**.

### 4.2. Dấu hiệu CPU saturation

- CPU gần quota/capacity trong một khoảng thời gian liên tục.
- Throughput không tăng khi tăng request concurrency.
- Run queue hoặc CPU pressure tăng.
- Thread dumps cho thấy nhiều threads RUNNABLE ở cùng hot methods.
- JFR/CPU profiler cho thấy một vài methods chiếm phần lớn CPU samples.
- p99 tăng cùng CPU throttling hoặc GC CPU.

CPU gần 100% chưa đủ: trên multi-core, process CPU có thể được báo theo cores; cần hiểu cách dashboard chuẩn hóa. So CPU usage với container limit, process CPU và host pressure.

### 4.3. Dùng JFR để tìm hot path

JDK Flight Recorder ghi sự kiện JVM với overhead thường phù hợp cho quan sát production khi cấu hình hợp lý. Có thể thu recording ngắn trong lúc tái hiện:

```bash
jcmd <pid> JFR.start name=http-perf settings=profile duration=120s filename=/tmp/http-perf.jfr
```

Hoặc khởi động recording bằng JFR options phù hợp với deployment. Sau đó mở file bằng Java Mission Control hoặc công cụ đọc JFR:

```bash
jfr summary /tmp/http-perf.jfr
jfr print --events jdk.ExecutionSample,jdk.CPULoad /tmp/http-perf.jfr
```

Các lệnh là ví dụ cho JDK distributions có `jcmd` và `jfr` trong PATH; kiểm tra command flags theo JDK version. Không đưa PID/path có dữ liệu nhạy cảm vào shared logs.

JFR có thể giúp xem:

- CPU execution samples/hot methods.
- Thread scheduling/park/block events khi được bật.
- Allocation samples và object statistics theo event/settings.
- GC pauses, heap summaries và safepoints.
- Socket read/write events nếu cấu hình event phù hợp.
- Class loading, monitor contention và exceptions.

**Sampling không phải exact CPU accounting cho từng request.** Kết hợp trace/operation labels an toàn, profiler và controlled load test để nối hot path với workload.

### 4.4. CPU profiling với async-profiler

Một CPU flame graph cho biết stack traces nào chiếm nhiều CPU samples:

```bash
asprof -e cpu -d 60 -f /tmp/cpu.html <pid>
```

Ví dụ chỉ áp dụng khi async-profiler đã cài, phiên bản tương thích JDK/OS/container và quyền attach cho phép. Flame graph giúp nhận ra:

- Jackson/JSON mapping.
- TLS/crypto/compression.
- Regex/validation.
- Logging/formatting.
- Application loops hoặc framework interceptors.

Không bật profiler nặng vô thời hạn; đo overhead và thu trong thời gian đủ tái hiện. Nếu không có quyền attach ở production, dùng JFR startup recording hoặc staging reproduction.

### 4.5. CPU profiling khác wall-clock profiling

Một request mất 5 giây nhưng chỉ dùng 20 ms CPU có thể chờ network/pool. CPU flame graph không hiển thị đầy đủ thời gian chờ. Ngược lại, wall-clock profiler hoặc traces cho biết thread bị block/park trong khoảng nào. Chọn profiler theo câu hỏi:

| Câu hỏi | Công cụ phù hợp |
| --- | --- |
| Method nào tiêu tốn CPU? | CPU sampling profiler, JFR execution samples |
| Thread đang chờ gì? | Thread dump, JFR park/block/monitor events |
| Request đợi ở phase nào? | Distributed tracing và phase timers |
| Có lock contention không? | JFR monitor/park events, thread dump |
| CPU quota có bị throttle không? | Container/cgroup metrics |

### 4.6. CPU throttling trong container

Kubernetes CPU limit/cgroup quota có thể làm thread bị throttled dù host còn CPU. Theo dõi:

- CPU usage so với CPU limit/request.
- Throttled periods/time và throttled ratio từ cgroup/container metrics.
- JVM safepoints/GC và thread scheduling.
- Event-loop lag, executor queue age và HTTP latency.

Nếu CPU throttling tăng cùng event-loop lag, tăng event-loop threads có thể không giải quyết; container vẫn bị giới hạn CPU. Cần điều chỉnh resource requests/limits dựa trên capacity, workload và cluster policy.

## 5. Heap, allocation và garbage collection

### 5.1. Heap occupancy không đồng nghĩa memory leak

Java heap chứa objects managed bởi garbage collector. Heap usage tăng có thể là:

- Allocation rate tăng do request volume hoặc JSON/body copies.
- Live set tăng vì cache/queue/retained responses.
- Objects được giữ bởi references không còn cần thiết.
- GC chưa chạy đến chu kỳ reclaim.
- Heap sizing/collector behavior làm occupancy dao động.

Một memory leak thực sự thường biểu hiện **live set sau GC tăng dần qua nhiều chu kỳ** dưới workload tương đương. Một heap usage tăng trước GC rồi giảm sau GC có thể là allocation pressure bình thường, nhưng nếu GC quá dày thì vẫn là vấn đề hiệu năng.

### 5.2. Allocation rate là chỉ số quan trọng

Một API nhận 500 requests/s, mỗi request tạo 200 KB objects/buffers:

\[
500 \times 200\,KB \approx 100\,MB/s
\]

Ứng dụng có thể tạo hàng trăm MB allocations mỗi giây dù số object còn sống nhỏ. GC phải reclaim liên tục; CPU và tail latency tăng. Hãy đo allocation rate và bytes/request, không chỉ heap max.

### 5.3. Những nguồn allocation thường gặp trong HTTP client

- Buffering toàn bộ response thành `String`/`byte[]`.
- Parse JSON thành object graph lớn rồi map sang DTO khác.
- Copy request body nhiều lần qua interceptors/retries.
- Gzip decompression tạo buffers lớn.
- Multipart/file upload buffering.
- Collect `Flux` thành `List` dù payload lớn.
- Logging request/response bodies và serialize lại.
- Tạo client, TLS context hoặc executor mới theo mỗi request.
- Tạo exception stack traces cho lỗi lặp lại với tần suất cao.

### 5.4. Streaming và giới hạn body

Với response lớn, không dùng buffering không giới hạn:

```java
// Ví dụ giới hạn bytes khi đọc response stream.
static byte[] readAtMost(
        java.io.InputStream input, int maxBytes)
        throws java.io.IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes");
    }
    java.io.ByteArrayOutputStream out =
            new java.io.ByteArrayOutputStream();
    byte[] buffer = new byte[8192];
    int total = 0;
    int read;
    while ((read = input.read(buffer)) != -1) {
        if (read > maxBytes - total) {
            throw new java.io.IOException(
                    "Response exceeds configured size limit");
        }
        total += read;
        out.write(buffer, 0, read);
    }
    return out.toByteArray();
}
```

Đây là ví dụ giới hạn dữ liệu **sau khi đọc**, không phải streaming zero-copy; buffer output vẫn giữ tối đa `maxBytes` trong heap. Production cần đóng stream bằng try-with-resources, đặt giới hạn theo endpoint, xử lý compressed vs decompressed size và tránh log body. Nếu response có thể lớn hơn giới hạn, dùng streaming sink/file với quota và cleanup.

### 5.5. GC pause và GC overhead

Theo dõi:

- Pause duration p50/p95/max và frequency.
- Tổng thời gian GC so với thời gian ứng dụng.
- Allocation rate và promotion/old-generation pressure.
- Concurrent GC CPU usage.
- Humongous allocations/large objects nếu collector có khái niệm tương ứng.
- Full GC count và nguyên nhân.
- Safepoint duration, không chỉ GC pause.

G1, ZGC, Shenandoah và các collectors khác có trade-offs khác nhau; không chọn collector chỉ theo một con số heap usage. GC logs/JFR giúp xem pauses và allocation, còn heap dump giúp xem retention.

### 5.6. Bật GC logs trên JDK 17+

```bash
java -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags ...
```

Flag minh họa unified logging của HotSpot JDK; kiểm tra file rotation/retention và quyền ghi. GC logs có thể chứa environment/runtime details; bảo vệ theo chính sách vận hành.

### 5.7. Heap dump khi cần tìm retained objects

```bash
jcmd <pid> GC.heap_dump /tmp/heap.hprof
```

Heap dump có thể chứa payload, customer data, tokens, cookies, request/response bodies và secrets đang được giữ trong memory. Chỉ thu khi cần, dùng storage hạn chế truy cập/mã hóa, tránh copy vào CI artifacts hoặc shared tickets; xóa theo retention policy. Dump lớn có thể pause hoặc tăng disk I/O, cần đánh giá impact.

Phân tích dominator tree/retained size để tìm:

- Collections/queues không giới hạn.
- Cache không eviction.
- Response body buffers còn được giữ.
- Reactor/Netty DataBuffers bị retain.
- ThreadLocal/security context references.
- Completed futures/tasks vẫn giữ closure/payload.

### 5.8. Heap dump khác histogram

Một class histogram cho biết số lượng và tổng shallow bytes theo class, nhưng không cho toàn bộ object graph/reference path. Dùng histogram để sàng lọc; dùng heap dump để tìm **ai giữ object**. Không gọi shallow size là retained size.

## 6. Direct memory, native memory và RSS

### 6.1. Heap không phải toàn bộ process memory

Một Java service có:

```text
Process RSS
  ├─ Java heap
  ├─ Metaspace / class metadata
  ├─ Code cache
  ├─ Thread stacks
  ├─ Direct ByteBuffers / Netty pooled buffers
  ├─ JNI / native libraries / TLS buffers
  ├─ Memory-mapped files
  └─ JVM / allocator overhead
```

Nếu heap ổn nhưng container OOMKilled, đừng kết luận JVM heap leak ngay. Direct buffers, native memory, thread count, mapped files và memory limit có thể là nguyên nhân.

### 6.2. Direct ByteBuffer và Netty buffers

NIO clients/Netty có thể dùng direct buffers ngoài Java heap để I/O hiệu quả. Chúng không được nhìn đầy đủ trong heap occupancy. Quan sát:

- Direct buffer pool count/capacity/used khi có MXBean.
- Netty allocator metrics nếu bật và version hỗ trợ.
- Native Memory Tracking (NMT) nếu đã bật.
- Process RSS/container memory working set.
- Allocation/release/lifecycle của response DataBuffers.

Không tăng `-XX:MaxDirectMemorySize` chỉ để tránh exception khi chưa xác định buffers có được release không; điều đó có thể chuyển lỗi thành native memory exhaustion.

### 6.3. Native Memory Tracking

NMT có thể bật khi JVM khởi động:

```bash
java -XX:NativeMemoryTracking=summary ...
jcmd <pid> VM.native_memory summary
```

NMT có overhead và chỉ theo dõi những nhóm native allocations JVM biết; không bao gồm mọi allocation của native libraries theo cách hoàn hảo. Nếu cần so sánh delta, dùng baseline/summary theo JDK docs. Không thể bật NMT đầy đủ sau khi JVM đã khởi động nếu chưa cấu hình từ startup.

### 6.4. Thread stacks và thread explosion

Mỗi platform thread có stack/native memory và chi phí scheduling. Nếu một client tạo executor/thread pool mới mỗi request, số threads và memory tăng. Theo dõi:

- Live thread count và peak.
- Thread creation rate.
- Stack sizes/configuration.
- Executor active/queue/rejections.
- Thread states (RUNNABLE, BLOCKED, WAITING, TIMED_WAITING).

Không hạ stack size tùy tiện trước khi kiểm tra stack overflow risk và workload.

## 7. Thread pools, event loops và lock contention

### 7.1. Đọc thread dump theo pattern

Một thread dump có thể cho biết:

| Stack/state | Khả năng |
| --- | --- |
| RUNNABLE ở Jackson/crypto/regex nhiều threads | CPU hot path |
| WAITING ở Future.get/join | Chờ async task, có thể starvation |
| BLOCKED ở synchronized monitor | Lock contention |
| WAITING ở Hikari pool getConnection | DB connection pool exhausted |
| Socket read/connect frames | Blocking network I/O |
| Reactor Netty event-loop thread ở JDBC/Thread.sleep | Event-loop blocking |
| Nhiều workers chờ semaphore | Bulkhead saturation |
| ScheduledExecutor delay tasks | Timer/executor backlog |

Thread dump là snapshot; lấy 2–3 dumps cách nhau một khoảng ngắn có kiểm soát để xem threads có tiến triển không. Không spam thread dumps liên tục trên production.

### 7.2. RUNNABLE không nhất thiết đang chạy CPU

Trong JVM, trạng thái RUNNABLE có thể bao gồm thread đang thực thi hoặc chờ một số native operations; đọc stack trace và OS thread CPU để phân biệt. Ngược lại, WAITING có thể là trạng thái bình thường của worker idle. Đừng alert chỉ vì số WAITING threads cao.

### 7.3. Executor queue và rejection

Một bounded `ThreadPoolExecutor`:

```java
var executor = new java.util.concurrent.ThreadPoolExecutor(
        8, 16, 30, java.util.concurrent.TimeUnit.SECONDS,
        new java.util.concurrent.ArrayBlockingQueue<>(100),
        new java.util.concurrent.ThreadPoolExecutor.AbortPolicy());
```

Khi core threads bận, tasks thường vào queue trước; chỉ khi queue đầy mới tăng pool size đến max. Sau đó task bị reject. Đo active, pool size, queue depth, queue wait, completed và rejected. Không gán local executor rejection thành HTTP 429 của provider.

### 7.4. Event-loop blocking

Reactor Netty/Netty event loops chia sẻ nhiều connections. Nếu callback thực hiện JDBC, blocking file I/O, `Thread.sleep`, `Future.get` hoặc CPU-heavy processing, các requests khác cùng loop bị chậm.

Phản mẫu:

```java
webClient.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .map(dto -> {
            return blockingJpaRepository.findAndMerge(dto);
        });
```

Nếu JPA blocking được chạy trên event-loop, throughput/latency có thể suy giảm. Offload có kiểm soát:

```java
webClient.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .flatMap(dto -> reactor.core.publisher.Mono
                .fromCallable(() ->
                        blockingJpaRepository.findAndMerge(dto))
                .subscribeOn(reactor.core.scheduler.Schedulers
                        .boundedElastic()));
```

`boundedElastic` có giới hạn threads/queue tùy version/configuration, không phải capacity vô hạn. Nếu scheduler bị saturated, queue wait sẽ tăng; giải pháp lâu dài có thể là R2DBC hoặc giảm blocking work.

### 7.5. Thread starvation qua nested waits

Ví dụ executor có 8 threads. Tám tasks cha chạy trên pool, mỗi task submit task con vào cùng pool rồi `join()`. Nếu không có worker rảnh để chạy tasks con, toàn bộ pool có thể starvation/deadlock. Không dùng async futures như cách “miễn phí”; thiết kế executor boundaries và tránh blocking waits trên cùng constrained pool.

### 7.6. Virtual threads không xóa mọi bottleneck

Java virtual threads có thể giảm chi phí nhiều blocking tasks trong một số workload, nhưng không làm:

- Database pool lớn hơn.
- Provider quota tăng.
- HTTP connection/stream capacity tự tăng.
- CPU compute rẻ hơn.
- Heap/native buffers không giới hạn.
- Lock contention hoặc remote side effects biến mất.

Virtual threads có thể làm việc tạo nhiều concurrent blocking requests dễ hơn, từ đó **đẩy pressure lên HTTP pool, DB pool và provider**. Vẫn cần admission control, timeouts và concurrency caps; kiểm tra pinning/monitor behavior theo JDK version.

## 8. JDBC connection pool và database bottleneck

### 8.1. HikariCP: active, idle, pending

Với HikariCP, các metrics thường quan tâm:

- Active connections: connections đang được application mượn.
- Idle connections: connections sẵn sàng cấp.
- Total connections: tổng số connections pool quản lý.
- Pending threads: threads đang chờ lấy connection.
- Acquire wait: thời gian chờ connection nếu instrumentation cung cấp.
- Usage/hold duration: thời gian application giữ connection, tùy instrumentation.
- Timeout count: số lần chờ pool vượt `connectionTimeout`.

Một snapshot `active=max, idle=0, pending>0` chỉ nói pool đang saturated. Nguyên nhân có thể là query chậm, transaction giữ connection qua HTTP, lock waits, connection leak hoặc burst concurrency.

### 8.2. Hikari metrics bằng Micrometer/Actuator

Trong Spring Boot, Hikari metrics thường được bind khi Actuator/Micrometer và datasource instrumentation được cấu hình đúng. Tên meter thay đổi theo registry/version; xác minh trên runtime thay vì hardcode dashboard từ một tutorial.

Các họ meter có thể gặp:

```text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.max
hikaricp.connections.min
hikaricp.connections.pending
hikaricp.connections.acquire
hikaricp.connections.usage
hikaricp.connections.timeout
```

Đây là danh mục phổ biến, không bảo đảm mọi version/registry phát đủ tất cả meters. Nếu custom binder, đảm bảo meter không đếm đôi và pool name ổn định.

### 8.3. Connection acquire timeout không phải query timeout

`connectionTimeout` của Hikari quy định thời gian chờ lấy connection từ pool. Nó không phải:

- SQL statement timeout.
- DB lock wait timeout.
- Transaction lifetime timeout.
- HTTP connect/response timeout.

Nếu pool hết connection, query thậm chí **chưa được gửi**. Ghi nhận rõ `POOL_ACQUIRE_TIMEOUT` khác `SQL_TIMEOUT` và `DB_LOCK_TIMEOUT`.

### 8.4. Transaction giữ connection quá lâu

Ví dụ:

```java
@Transactional
public OrderResult checkout(String orderId) {
    Order order = repository.lockAndLoad(orderId);
    InventoryReceipt receipt =
            inventoryClient.reserve(order); // Network wait.
    order.markReserved(receipt.id());
    return toResult(order);
}
```

Nếu transaction đã lấy JDBC connection/row lock trước khi gọi HTTP, connection/lock có thể bị giữ suốt thời gian chờ provider. Một upstream slowdown làm Hikari active tăng, pending tăng, dù DB query latency riêng lẻ vẫn thấp.

**Sửa theo boundary:** commit intent trong transaction ngắn; gọi HTTP ngoài transaction; finalize kết quả trong transaction ngắn khác; dùng operation ID, idempotency, optimistic version/CAS và reconciliation cho các failure windows. Xem bài học về giữ giao dịch dữ liệu/khóa lâu khi chờ HTTP để thiết kế workflow chi tiết.

### 8.5. DB query/lock bottleneck

Theo dõi:

- Query latency theo fingerprint/operation (không tag SQL chứa literal PII).
- Slow queries, execution plans và index usage.
- Lock wait duration, deadlocks và serialization failures.
- Active/idle transactions và transaction age.
- DB CPU, I/O latency, storage throughput và connection limits.
- Replication lag/connection limits nếu dùng replicas.

Với PostgreSQL, có thể dùng `pg_stat_activity`, `pg_locks`, `pg_stat_statements` (nếu bật). Với MySQL, xem performance_schema/InnoDB diagnostics. Không dùng một query/view cụ thể cho mọi database engine.

### 8.6. Đừng tăng Hikari max pool tùy tiện

Tăng pool size có thể làm nhiều queries chạy đồng thời hơn nhưng cũng:

- Tăng DB concurrency, lock contention và memory.
- Tạo thêm load cho DB vốn đã saturated.
- Tăng connections so với DB max_connections.
- Làm latency tail xấu hơn do queue chuyển vào database.

Pool size nên được benchmark theo DB capacity, workload, query time, number of application replicas và transaction pattern. Một connection pool nhỏ nhưng transaction ngắn có thể throughput tốt hơn pool lớn bị giữ lâu.

## 9. HTTP connection pools và client-side saturation

### 9.1. Các trạng thái cần quan sát

| Metric | Ý nghĩa |
| --- | --- |
| Active/leased | Connections đang được sử dụng |
| Idle/available | Connections có thể reuse |
| Max | Capacity configured |
| Pending acquire | Requests chờ pool cấp capacity |
| Acquire duration | Thời gian chờ lease |
| Acquire timeout | Local không lấy được capacity |
| Created/closed | Connection churn |
| In-flight requests | Logical HTTP attempts đang hoạt động |
| Active HTTP/2 streams | Requests multiplex nếu transport cung cấp |

Không phải client nào cũng cung cấp tất cả metrics. Apache HC5 có `PoolStats`; OkHttp có Dispatcher và ConnectionPool counters; Reactor Netty có ConnectionProvider metrics khi bật; JDK HttpClient không có public per-instance pool stats API tương đương HC5.

### 9.2. Pool max và HTTP/2

HTTP/1.1 connection thường chỉ xử lý một exchange đồng thời theo cách client pool quản lý; HTTP/2 có thể multiplex nhiều streams trên một connection. Do đó:

```text
HTTP/1.1:
  20 active requests may require many leased connections

HTTP/2:
  20 active streams may share 1 or a few connections
```

Capacity thực còn phụ thuộc server concurrent-stream settings, flow-control windows, client implementation và stream lifetime. Đừng coi maxConnections là max concurrent HTTP requests.

### 9.3. Response body leak gây pool starvation

Một response stream chưa consume/close có thể giữ connection/stream. Dấu hiệu:

- Active leases không giảm sau khi caller nghĩ request đã xong.
- Pending acquire tăng dù origin latency bình thường.
- Connection release event thiếu so với acquire.
- Requests sau timeout tại pool acquire.

Dùng try-with-resources cho blocking APIs, consume/close đúng response entity, và cleanup/cancel DataBuffers/streams trong reactive code. Test slow body, early return và cancellation.

### 9.4. Tạo HTTP client mỗi request

Tạo `HttpClient`/`OkHttpClient`/`ConnectionProvider` mới theo mỗi call có thể phá connection reuse, tăng DNS/TCP/TLS handshakes, socket churn, file descriptors và memory. Client/pool nên được reuse theo service/traffic class, có lifecycle dispose/shutdown đúng khi application stop.

### 9.5. Pool riêng theo provider và traffic class

Có thể tách:

```text
inventory-read-pool
inventory-write-pool
payments-critical-pool
catalog-bulk-pool
```

Tách pool giúp bulk traffic không chiếm hết capacity của critical calls. Nhưng nếu tất cả pools dùng cùng provider quota, cần **shared rate limiter/bulkhead**; tách pool không làm quota đối tác tăng.

### 9.6. Bulkhead khác connection pool

Bulkhead giới hạn số operations được phép in-flight; connection pool quản lý transport connections. Có thể đặt bulkhead trước pool acquire để tránh quá nhiều requests xếp hàng ở transport. Đo:

- Permit wait và permit rejected.
- Permit hold duration (toàn attempt/body lifecycle).
- Pool acquire wait/pending.
- HTTP attempt duration.

Không giữ permit qua `Retry-After` dài; schedule retry như work mới. Không giữ JDBC transaction trong khi chờ permit.

### 9.7. Retry amplification

Nếu mỗi logical operation retry 3 lần, một outage có thể nhân traffic. Theo dõi:

\[
amplification = \frac{HTTP\ attempts}{logical\ operations}
\]

Khi ratio tăng, provider receives more requests đúng lúc đang chậm, pool leases giữ lâu hơn, queue dâng và timeout tăng. Dùng bounded retries, exponential backoff với jitter, Retry-After, retry budget, idempotency và circuit breaker; không retry mù POST outcome unknown.

## 10. DNS, TCP, TLS, proxy và network bottleneck

### 10.1. DNS resolution

DNS chậm hoặc lỗi có thể xuất hiện trước TCP connect. Theo dõi:

- DNS lookup latency/failure.
- Resolver/CoreDNS health và cache hit/miss nếu có.
- NXDOMAIN, SERVFAIL, timeout và search-domain behavior.
- Hostname resolution khác nhau giữa pods/zones.
- DNS retries và TTL/refresh.

Một connection reuse có thể không thực hiện DNS lookup ở mỗi request. Vì vậy DNS timer chỉ xuất hiện khi cần resolve, không phải mọi HTTP attempt. Khi DNS cache hết hạn, có thể xuất hiện spike connect/latency đồng loạt.

### 10.2. TCP connect và socket exhaustion

Dấu hiệu:

- Connect timeout/refused/reset tăng.
- SYN retries hoặc connection establishment time cao.
- File descriptor usage tăng.
- Ephemeral port/NAT/SNAT exhaustion.
- TIME_WAIT/ESTABLISHED sockets bất thường.
- Connection churn do client không reuse.

Kiểm tra OS/container/proxy/LB/network telemetry; không kết luận do Java pool chỉ từ exception message.

### 10.3. TLS handshake và certificate

TLS latency tăng có thể do:

- Nhiều connections mới vì pool reuse kém.
- CPU quota/TLS crypto overhead.
- Certificate chain validation/OCSP/CRL theo môi trường.
- mTLS certificate selection/keystore access.
- Proxy TLS termination/CONNECT behavior.

Đo connect/TLS phases khi transport hỗ trợ. Không disable hostname verification hoặc trust validation để “tăng performance”; tối ưu connection reuse, TLS configuration đúng và CPU capacity.

### 10.4. Proxy/service mesh

Một outbound call có thể đi qua egress proxy, service mesh sidecar, gateway hoặc load balancer. Client-side connection time thường đo app→proxy, không đo proxy→origin. Thu thập:

- Proxy upstream connect/queue/retry metrics.
- Sidecar CPU/memory/connection pool.
- Retry/redirect policy ở proxy.
- TLS termination/re-encryption.
- Egress policy/DNS route.

Nếu application ghi 1 attempt nhưng proxy gửi 3 upstream attempts, phải đưa retry count của proxy vào phân tích. Không để retries ẩn làm sai capacity model.

### 10.5. Network bandwidth, packet loss và payload

Một endpoint trả JSON 10 MB có thể chậm do network transfer hoặc parse, không phải server CPU. Đo:

- Request/response bytes.
- Throughput bytes/s.
- Packet retransmissions/loss khi có telemetry.
- Compression ratio và CPU compression/decompression.
- TTFB vs full body duration.
- Slow consumer/backpressure.

Compression giảm bytes nhưng tăng CPU; payload nhỏ hơn không luôn đồng nghĩa latency thấp hơn. Benchmark theo payload distributions thực tế.

### 10.6. HTTP/2 flow control và stream contention

Một connection HTTP/2 có thể có nhiều streams nhưng flow-control windows hoặc server concurrency limits làm throughput giảm. Quan sát active streams/stream wait nếu có, response body rate, RST_STREAM, GOAWAY và protocol errors. Không lấy số TCP sockets làm request concurrency.

## 11. Hệ thống đích: phân biệt client-side wait và server-side processing

### 11.1. Client latency vs server latency

Một HTTP client timer thường bắt đầu trước network call và kết thúc theo response handler/body semantics. Server processing timer thường chỉ đo thời gian server nhận request đến lúc hoàn tất xử lý. Hai timer khác boundary.

```text
Client total attempt:       2.4s
Client pool acquire:        0.8s
DNS/TCP/TLS:                0.1s
Proxy/network overhead:     0.2s
Server queue + processing:  0.9s
Response body transfer:     0.3s
Decode:                     0.1s
```

Các số minh họa; cần trace context hoặc provider-side telemetry để đo từng phase. Nếu target không cung cấp metrics/traces, không gọi phép trừ client/server duration là server processing chính xác.

### 11.2. Target-side signals

Khi có quyền quan sát provider:

- Request arrival rate/concurrency.
- Server queue wait và worker saturation.
- CPU, heap/GC, DB pools và internal dependencies.
- Rate limit/quota and 429/503.
- Server processing p50/p95/p99.
- Response body size/streaming duration.
- Errors, circuit breaker and retry behavior.

Nếu server p99 tăng trước client pool pending, target slowdown có thể là root cause. Nếu client acquire wait tăng trước khi provider thấy request, bottleneck local.

### 11.3. 429, 503 và 504

| Status | Nguồn có thể | Chẩn đoán |
| --- | --- | --- |
| 429 | API quota/rate limiter ở origin hoặc gateway | Quota, burst, per-key limits, Retry-After |
| 503 | Origin/gateway unavailable, overload, maintenance | Target saturation, deploy, circuit breaker |
| 504 | Gateway/proxy timeout khi chờ upstream | Upstream latency hoặc proxy timeout budget |

Status có thể do proxy chứ không phải origin. Dùng response headers, gateway trace IDs và server-side logs nếu có. Không phân loại chỉ dựa status code mà bỏ qua hop.

### 11.4. Provider quota không bằng connection count

Quota có thể tính requests/second, concurrent requests, tokens/minute, bytes/day hoặc business operations. Một HTTP/2 connection có thể tạo nhiều requests; nhiều pools có thể dùng chung API key. Cần shared limiter theo provider/account/tenant policy, không suy quota từ số connections.

### 11.5. Idempotency và retries trong target saturation

Khi target chậm, client retries có thể tăng tải và tạo duplicate side effects. Với POST:

- Stable idempotency key cho logical operation.
- Phân loại definite rejection và outcome unknown.
- Không retry side-effecting call nếu contract không hỗ trợ deduplication/status lookup.
- Tôn trọng Retry-After, deadline, jitter và retry budget.
- Quan sát attempts/logical operation và provider dedupe metrics nếu có.

Hiệu năng phải được tối ưu cùng correctness; tăng throughput bằng cách tạo duplicate payments/reservations là thất bại.

## 12. Metric contract và dashboard hiệu năng

### 12.1. Metrics theo từng tầng

| Tầng | Metrics nên có | Dùng để trả lời |
| --- | --- | --- |
| Business operation | throughput, success/error, p50/p95/p99 | Người dùng bị ảnh hưởng thế nào? |
| HTTP attempts | attempts/s, attempts/operation, status, timeout, retry | Có retry amplification không? |
| CPU | process CPU, container usage/throttling, run queue | Compute hay scheduling đang giới hạn? |
| Heap/GC | used/committed/max, allocation rate, GC pause/CPU | Memory pressure có tạo latency không? |
| Native/direct | RSS, direct buffers, NMT, FD count | Heap ổn nhưng process memory tăng vì sao? |
| Threads | live/peak, executor active/queued/rejected | Worker starvation hoặc thread explosion? |
| Event loop | pending tasks/lag, blocked stacks | I/O loop có bị chặn không? |
| JDBC pool | active/idle/pending/acquire/usage/timeout | DB resource có bị giữ lâu? |
| HTTP pool | active/idle/pending/acquire/connect/churn | Client transport có saturated/leaked? |
| Queue/bulkhead | depth, oldest age, wait, inflight, rejected | Work chờ ở lớp nào? |
| Network | DNS/connect/TLS, bytes, resets/retransmits | Kết nối hoặc truyền dữ liệu chậm? |
| Target | server p95/p99, queue, quota, 429/503 | Upstream có phải bottleneck? |

### 12.2. Logical timer và HTTP timer

Đặt timer cho business operation ở boundary service:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

public final class OperationTimer {
    private final MeterRegistry registry;

    public OperationTimer(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return action.get();
        } catch (RuntimeException | Error ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder(
                            "integration.operation.duration")
                    .tag("operation", operation)
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
```

Ví dụ này đo **synchronous method duration**, bao gồm thời gian chờ mà method thực hiện; nếu method trả `CompletableFuture`/`Mono` ngay, timer sẽ dừng trước khi async work kết thúc. Với async/reactive code, gắn timer vào completion/error/cancel signal và phân biệt caller wait với background workflow lifetime. Không dùng raw exception message làm tag.

### 12.3. HTTP attempt timer

HTTP connector/observation nên đo từng attempt và gắn tags low-cardinality:

```text
client="inventory"
operation="reservation.create"
method="POST"
uri="/v1/reservations"
status="2xx|4xx|5xx|IO_ERROR"
outcome="success|timeout|connect_error|cancelled"
protocol="http1.1|h2|unknown"
```

Không dùng URL đầy đủ, order ID, tenant ID, token, idempotency key hoặc request body làm metric labels. Những thông tin correlation cần thiết đặt trong traces/logs đã redaction và có access controls.

### 12.4. Pool metrics phải theo đúng implementation

| Client | Public/typical data | Giới hạn |
| --- | --- | --- |
| Apache HC5 classic | `PoolStats`: leased, available, pending, max | Snapshot; acquire duration cần instrumentation bổ sung |
| OkHttp | Dispatcher running/queued calls; ConnectionPool total/idle | Async queue khác sync execution; socket count khác HTTP/2 streams |
| Reactor Netty | ConnectionProvider active/idle/pending/max và timers nếu metrics bật | Tên/availability theo version; HTTP/2 stream count riêng |
| JDK HttpClient | Per-attempt timers, custom executor, JFR/JVM/network telemetry | Không có public per-instance general pool stats API |
| HikariCP | active, idle, pending, max, acquire/usage/timeout | DB pool, không phải HTTP pool |

Không tạo một meter giả `http.pool.pending` bằng số futures đang chờ application queue. Nếu không đo được chính xác, dùng tên `application.queue.pending` và ghi rõ phạm vi.

### 12.5. Cardinality và histogram

Chọn buckets theo SLO, ví dụ 10 ms, 25 ms, 50 ms, 100 ms, 250 ms, 500 ms, 1 s, 2.5 s, 5 s, 10 s; điều chỉnh theo operation thực tế. Bật histogram cho những timer cần p95/p99 và kiểm soát series count. Không tạo percentile riêng cho mỗi dynamic URL/tenant.

Với Prometheus, histogram buckets có thể được aggregate giữa instances rồi tính quantile. Client-side percentile gauges không cộng gộp như histogram buckets. Theo dõi series count/exporter memory; observability itself có thể thành bottleneck.

### 12.6. Dashboard gợi ý

```text
ROW 1 — User/business:
  operations/s, goodput/s, p50/p95/p99, success/error

ROW 2 — Attempts/dependencies:
  attempts/s, attempts/operation, 429/503, retry, timeout
  target p95/p99 and quota if available

ROW 3 — CPU:
  process CPU, container CPU, throttled time, run queue

ROW 4 — Memory/GC:
  heap used/committed/max, allocation rate, GC pause/CPU,
  RSS, direct buffer usage, OOM/GC overhead

ROW 5 — Pools:
  Hikari active/pending, HTTP active/pending/max,
  acquire wait and timeout

ROW 6 — Threads/queues:
  live threads, executor active/queue/reject,
  event-loop lag, app queue oldest age

ROW 7 — Network:
  DNS/TCP/TLS, connection churn, bytes/s, resets
```

Mỗi panel phải có labels/units, scope, timer boundary và link tới runbook. Dùng cùng time range khi correlate các metrics.

## 13. JVM và runtime observability thực hành

### 13.1. Micrometer/Actuator

Spring Boot Actuator có thể expose JVM/process/datasource/http metrics khi dependencies và registry được cấu hình. Một số meter names phổ biến:

```text
jvm.memory.used
jvm.memory.committed
jvm.gc.pause
jvm.threads.live
jvm.threads.peak
process.cpu.usage
system.cpu.usage
http.client.requests
hikaricp.connections.active
hikaricp.connections.pending
```

Tên và tags cụ thể phụ thuộc Spring Boot/Micrometer version, binder và registry. Kiểm tra runtime `/actuator/metrics` (nếu được expose an toàn), Prometheus scrape và actual meter registry; không expose Actuator endpoints công khai không có authentication/network controls.

### 13.2. JFR: một recording profile có mục tiêu

```bash
jcmd <pid> JFR.start name=outbound-perf settings=profile duration=90s filename=/tmp/outbound-perf.jfr
jfr summary /tmp/outbound-perf.jfr
```

Khi phân tích, tập trung vào:

- CPU samples: hot methods và call stacks.
- Allocation samples: nơi tạo nhiều objects.
- GC events: pause, heap before/after, collector activity.
- Thread park/monitor contention: locks, semaphores, pool waits.
- Socket events: read/write/connect khi được bật và hỗ trợ.
- Safepoint events: thời gian JVM dừng threads.

JFR settings `profile` có thể ghi nhiều sự kiện hơn `default` và tạo file lớn hơn; bảo vệ file, đặt duration và retention. Không mặc định mọi socket event được bật/đủ chi tiết trong mọi JDK.

### 13.3. Thread dumps

```bash
jcmd <pid> Thread.print -l
```

Hoặc dùng `jstack -l <pid>` tùy JDK. So sánh nhiều dumps để thấy progress. Tránh paste raw dumps vào nơi công khai: stack traces có thể lộ hostnames, URLs, usernames, query values hoặc business identifiers.

### 13.4. Heap histogram và heap dump

```bash
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /secure/tmp/app.hprof
```

Histogram là bước sàng lọc; heap dump là dữ liệu nhạy cảm. Không chạy heap dump trong giờ cao điểm nếu không đánh giá disk/pause/heap impact. Dùng heap analyzer để tìm retained paths, không chỉ class có shallow size lớn.

### 13.5. Native memory

```bash
jcmd <pid> VM.native_memory summary
```

Chỉ hữu ích đầy đủ nếu NMT đã được bật lúc startup. So sánh committed/reserved theo categories; RSS vẫn cần OS/container metrics để đối chiếu. NMT không bao trùm mọi third-party native allocation.

### 13.6. GC logs

```bash
java -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags ...
```

Tạo rotation/retention; không để disk full do log GC. Dùng cùng clock/time markers với traces nếu cần correlate, lưu ý wall-clock và uptime khác nhau.

### 13.7. CPU flame graph và JFR không thay distributed tracing

Profiler trả lời “JVM đang tiêu tốn CPU vào đâu?”; trace trả lời “request đang đi qua service/phase nào?”; metrics trả lời “điều này xảy ra với bao nhiêu requests và xu hướng ra sao?”. Một công cụ đơn lẻ không trả lời cả ba câu hỏi.

## 14. Load testing: tái hiện nghẽn có thể lặp lại

### 14.1. Chọn workload model

| Model | Đặc điểm | Phù hợp |
| --- | --- | --- |
| Closed workload | Số virtual users cố định, user chờ response rồi gửi tiếp | Kiểm tra concurrency và response behavior |
| Open workload | Arrival rate mục tiêu độc lập với response latency | Đánh giá queueing, overload và SLO dưới arrival bursts |
| Spike test | Traffic tăng nhanh trong thời gian ngắn | Pool warm-up, autoscaling, admission |
| Stress test | Tăng tải tới saturation/breaking point | Tìm capacity limit và failure mode |
| Soak test | Tải vừa/cao kéo dài | Memory leaks, connection churn, pool degradation |
| Endurance test | Workload đại diện trong thời gian dài | GC behavior, cache growth, periodic tasks |

Closed workload có coordinated omission risk: khi hệ thống chậm, virtual users cũng gửi ít requests hơn, có thể đánh giá thấp latency của requests lẽ ra đến trong thời gian hệ thống bị nghẽn. Open workload giúp giữ arrival rate độc lập; chọn mô hình theo câu hỏi.

### 14.2. Định nghĩa scenario thực

Một benchmark HTTP client cần mô tả:

- Tỷ lệ GET/POST/PUT và request body sizes.
- Response body sizes, compression và JSON complexity.
- HTTP/1.1 hay HTTP/2; keep-alive/pool reuse.
- DNS/TLS/proxy path và connection warm-up.
- Provider latency distributions (p50/p95/p99) và quota.
- Retry/redirect/error mix.
- Số pods/instances, CPU/memory limits và DB pool.
- Cache hit/miss, token refresh, logging/tracing overhead.

Một benchmark chỉ gửi GET 100-byte body từ loopback không đại diện cho production workflow có TLS, auth, JSON 2 MB, database writes và provider quota.

### 14.3. Warm-up và JIT

JVM có JIT compilation, class loading, connection establishment và caches. Chạy load test ngay khi app vừa start có thể đo startup/warm-up chứ không phải steady-state. Phân tách:

1. Cold start/warm-up measurements.
2. Steady-state throughput/latency.
3. Sustained load/soak.
4. Recovery sau overload/GC/connection resets.

Không bỏ qua cold start nếu production scale-to-zero/autoscaling hoặc pods restart thường xuyên; đo riêng.

### 14.4. Tăng tải theo bậc

```text
50 req/s  -> 5 min
100 req/s -> 5 min
150 req/s -> 5 min
200 req/s -> 5 min
250 req/s -> stop when SLO/resource guardrail fails
```

Đây chỉ là ví dụ. Mỗi step phải đủ dài để pools/queues/GC đạt trạng thái quan sát được. Ghi latency percentiles, goodput, resource saturation và errors. Đừng tiếp tục tăng tải khi có nguy cơ gây ảnh hưởng provider thật; dùng mock/staging hoặc quota được cấp phép.

### 14.5. Xác định saturation point

Capacity không phải số requests/s tối đa trước khi process crash. Chọn điểm mà:

- Goodput tăng gần tuyến tính theo offered load.
- p95/p99 vẫn trong SLO.
- Queue/pool wait không tăng không kiểm soát.
- Error/retry rate trong budget.
- CPU/GC/memory/DB/target còn headroom cần thiết.

Khi throughput không tăng nữa nhưng latency/queue tăng, hệ thống đã chạm saturation. Đo theo provider/operation class để không để bulk traffic che critical path.

### 14.6. Kiểm tra benchmark client vs target

Có thể dùng mock server có delay phân phối xác định để cô lập client-side resource. Sau đó chạy sandbox target để đo network/proxy/target effects. Hai benchmark trả lời hai câu hỏi khác nhau; không lấy kết quả loopback thay cho provider performance.

### 14.7. Giữ tải test an toàn

- Dùng test tenant/data và idempotency keys riêng.
- Có giới hạn request rate, concurrency và duration.
- Không chạy POST tạo payment/reservation thật nếu chưa có sandbox/authorization.
- Có egress allowlist để không bắn nhầm production.
- Dừng khi quota/error/latency guardrails vượt ngưỡng.
- Không để load generator trở thành bottleneck; monitor CPU/network của generator.

## 15. Microbenchmark, macrobenchmark và profiling

### 15.1. JMH dành cho code CPU-bound

JMH phù hợp đo những đoạn nhỏ như JSON mapping, checksum, header normalization hoặc object transformation. Nó **không** tự mô phỏng đầy đủ network latency, DNS, TLS, connection pool, provider quota hoặc end-to-end request load.

Ví dụ khung benchmark:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class MappingBenchmark {
    private final String json =
            "{\"id\":\"item-42\",\"available\":true}";

    @Benchmark
    public ItemDto decode() throws Exception {
        return configuredObjectMapper.readValue(
                json, ItemDto.class);
    }
}
```

Đây là skeleton, giả định `configuredObjectMapper` và `ItemDto` được khai báo phù hợp trong benchmark state; không tạo ObjectMapper mới trong mỗi invocation nếu mục tiêu là đo mapper đã cấu hình dùng trong ứng dụng. JMH cần warmup, measurement iterations, forks và GC profiler phù hợp. Không so hai microbench runs trên noisy hosts như kết quả production capacity.

### 15.2. Đừng benchmark một method có side effects không kiểm soát

JMH có thể tối ưu/loại bỏ code nếu kết quả không được sử dụng; setup/teardown, input state và blackhole cần đúng. Không dùng JMH để gửi hàng nghìn payment POSTs tới partner thật. Microbenchmark chỉ cho CPU/memory behavior của đoạn code cô lập.

### 15.3. Macrobenchmark end-to-end

Dùng load generator như Gatling, k6, wrk/vegeta hoặc custom harness để gửi traffic qua đúng HTTP client stack trong app/test service. Theo dõi cả client và target. Một benchmark có 1 thread và 1 connection có thể không phát hiện queue contention hoặc tail latency.

### 15.4. So sánh trước/sau theo nhiều trục

```text
Change: switch response buffering -> streaming
Compare:
  p50/p95/p99 logical latency
  goodput / success rate
  allocation bytes per operation
  heap live set / GC CPU
  direct buffer usage
  HTTP connection hold duration
  CPU and target request rate
```

Một thay đổi có thể giảm heap allocation nhưng tăng connection lifetime hoặc CPU. Không đánh giá tối ưu dựa trên một metric.

### 15.5. Statistical discipline

- Giữ workload/profile/environment giống nhau.
- Có đủ samples ở p99; p99 từ 100 samples không ổn định.
- Chạy nhiều iterations và xem distribution/variance.
- Ghi commit/config/JDK/container/provider version.
- Đo cả baseline và treatment trong cùng điều kiện hoặc controlled A/B.
- Không loại bỏ outliers nếu chưa hiểu nguồn gốc.
- Dùng confidence intervals/benchmark tooling khi so chênh lệch nhỏ.

## 16. Fault injection: tạo đúng triệu chứng để kiểm tra giả thuyết

### 16.1. Ma trận fault injection

| Fault | Cách mô phỏng an toàn | Metrics cần quan sát |
| --- | --- | --- |
| CPU saturation | CPU-bound worker có giới hạn trong test | CPU, throttling, executor queue, p99 |
| High allocation | Tạo DTO/buffer lớn có giới hạn | Allocation rate, GC, heap |
| Retained objects | Giữ references trong test fixture | Live set sau GC, heap histogram |
| Long GC pause | Controlled heap pressure/test JVM | GC pause, safepoint, event-loop lag |
| Thread starvation | Bounded executor với latch | Active, queue age, rejects |
| HTTP pool exhaustion | Max connections=1 + delayed response | Active, pending, acquire timeout |
| Slow origin | Mock server delay/slow body | TTFB/body, connection lifetime |
| DNS failure | Controlled resolver/test hostname | DNS errors/duration |
| TCP connect failure | Isolated firewall/proxy fixture | Connect timeout/refused |
| TLS handshake failure | Test CA/hostname mismatch | TLS error, handshake duration |
| Packet loss | Network namespace/proxy tool in test | Retransmits, connect/read latency |
| Provider 429/503 | Mock response and Retry-After | Attempts, retries, quota, queues |
| DB slow query/lock | Test DB with controlled lock | Hikari pending, DB lock wait |
| Response leak | Omit close only in negative test | Leased connections, pending |
| Cancellation | Cancel future/subscription mid-body | In-flight, release, orphan work |

Fault injection phải được giới hạn ở local/test/staging được phép. Không gây CPU exhaustion, packet loss hoặc traffic flood trên production provider.

### 16.2. CPU load test có giới hạn

Một test có thể chạy workload CPU-bound với số workers hữu hạn, đo CPU/queue/latency rồi dừng theo timeout. Không tạo vòng lặp vô hạn hoặc để load generator chạy ngoài guardrail. Mục tiêu là xác minh service giảm goodput/queue tăng ra sao khi CPU budget bị giới hạn, không làm CI host mất ổn định.

### 16.3. Heap/allocation pressure

Trong test, tạo request/response payload sizes theo bậc và concurrency bounded. Quan sát bytes allocated/operation, GC pauses, peak heap và RSS. Dừng trước OOM; không dùng OOM làm tiêu chí thành công của test.

### 16.4. Slow response body

Mock server gửi headers nhanh nhưng body theo chunk chậm. Kiểm tra:

- Header latency vs full-body duration.
- HTTP stream/connection hold time.
- Buffer/direct memory growth.
- Consumer backpressure.
- Cancellation cleanup và connection reuse.

### 16.5. Provider saturation

Mock target trả 429/503 theo tỷ lệ xác định hoặc delay p99 tăng dần. Kiểm tra circuit breaker, retry budget, Retry-After, bulkhead và goodput. Kết quả mong muốn là hệ thống **defer/fail fast có kiểm soát**, không khuếch đại traffic.

## 17. Tối ưu HTTP client dựa trên bằng chứng

### 17.1. Reuse client và connection pool

Reuse JDK HttpClient, Apache CloseableHttpClient, OkHttpClient, Reactor Netty ConnectionProvider và Spring RestClient/WebClient theo service/traffic class. Khởi tạo mỗi request làm mất keep-alive/TLS reuse và tăng resource churn. Quản lý lifecycle shutdown/dispose ở application context.

### 17.2. Tune pool theo service time và quota

Đặt concurrency cap theo:

- Target service quota/concurrency limits.
- Measured p95/p99 latency.
- Application CPU/thread capacity.
- Response body size/streaming duration.
- Number of replicas and per-replica pool.
- HTTP/2 stream behavior.

Nếu mỗi pod có pool max 64 và 20 pods, provider có thể nhận tới 1.280 concurrent connections/streams (chưa tính retries/other clients). Sizing phải tính **toàn fleet**, không chỉ một pod.

### 17.3. Giảm payload và allocation

- Chọn response fields cần thiết (projection/field selection) nếu API hỗ trợ.
- Dùng pagination thay payload cực lớn.
- Stream file/binary thay buffer toàn bộ.
- Giới hạn decompressed size để tránh compression bombs.
- Tránh serialize/deserialize cùng payload nhiều lần.
- Hạn chế logging raw body.
- Dùng DTO phù hợp và mapper hiệu quả, nhưng đo trước khi thay.

### 17.4. Batch và fan-out

Nếu một operation gọi 20 endpoints tuần tự, latency tổng gần tổng các waits. Parallel fan-out có thể giảm wall time nhưng tăng concurrency, pool pending và provider quota. Batch endpoint có thể giảm round trips nếu contract hỗ trợ, nhưng body lớn hơn và failure granularity khác.

```text
Sequential:
  20 calls x 100ms ~= 2s (excluding overhead)

Parallel:
  20 calls concurrently ~= 100ms in ideal case
  but consumes 20 slots and may overload target

Batch:
  1 call with 20 items
  lower round-trip count, different payload/partial-failure semantics
```

Đánh giá concurrency/batch theo quota, failure handling, idempotency và body size; không mặc định parallel luôn tốt hơn.

### 17.5. Cache khi semantics cho phép

Cache có thể giảm target traffic và latency nhưng phải:

- Respect TTL/ETag/Cache-Control contract.
- Partition theo tenant/auth scope khi dữ liệu riêng tư.
- Invalidate khi mutations xảy ra.
- Không cache 401/403 hoặc sensitive response ngoài policy.
- Đo hit/miss/staleness và memory footprint.

Cache không được dùng để che outage bằng cách trả dữ liệu stale không có business consent.

### 17.6. Compression và CPU trade-off

Gzip/Brotli giảm network bytes nhưng tăng CPU và memory. Benchmark với payload thực, CPU quota và target. Đo wire bytes, decoded bytes, CPU/operation và body completion; đặt decompressed size limits để chống resource exhaustion.

### 17.7. Timeouts và deadline

Có timeout riêng cho:

- Application queue/admission.
- Connection pool acquire.
- DNS/TCP/TLS.
- Response headers/body idle.
- Overall logical operation.

Retry/backoff phải dùng remaining overall deadline, không reset timeout mỗi attempt. Timeout ngắn không tự làm upstream stop xử lý request; side effects có thể đã xảy ra, cần idempotency/status lookup.

### 17.8. Không dùng timeout như capacity knob

Tăng response timeout từ 2 lên 30 giây có thể làm ít errors hơn nhưng giữ threads/connections/streams lâu hơn, tăng in-flight concurrency và memory. Chọn timeout theo SLA/target contract; khi downstream chậm, có thể cần fail fast/defer thay vì giữ mọi resources.

## 18. Performance anti-patterns thường gặp

### 18.1. Tăng maxConnections khi origin chậm

**Vấn đề:** tạo nhiều concurrent requests hơn, có thể làm provider 429/503 và giữ thêm sockets.  
**Cách xử lý:** đo origin latency/quota/body lifecycle; đặt bulkhead và pool theo capacity toàn fleet.

### 18.2. Tăng Hikari max vì pending cao

**Vấn đề:** DB vốn đã saturated hoặc transaction giữ connection qua HTTP.  
**Cách xử lý:** đo query/lock/transaction age, rút ngắn transaction trước khi sizing pool.

### 18.3. Tăng heap để chữa allocation storm

**Vấn đề:** heap lớn có thể kéo dài collection/reclamation hoặc chỉ trì hoãn OOM khi queue/buffer không giới hạn.  
**Cách xử lý:** đo allocation/live set/retained paths; giới hạn payload và queue.

### 18.4. Chỉ nhìn average latency

**Vấn đề:** p99/timeout group bị che.  
**Cách xử lý:** histograms, percentiles, sample count và same-boundary comparisons.

### 18.5. Coi 100% CPU là server target

**Vấn đề:** CPU có thể bị quota throttled hoặc GC/serialization chiếm.  
**Cách xử lý:** JFR/CPU profile, process/container metrics và goodput.

### 18.6. Coi CPU thấp là app khỏe

**Vấn đề:** threads có thể chờ pool, network, lock hoặc DB.  
**Cách xử lý:** wall-clock traces, thread dumps, queue/pool pending.

### 18.7. Tạo HTTP client mới mỗi request

**Vấn đề:** mất connection reuse, TLS churn, threads/pools tăng.  
**Cách xử lý:** shared client lifecycle-managed, named pools.

### 18.8. Dùng queue không giới hạn

**Vấn đề:** memory tăng, deadline violations, GC pressure, OOM.  
**Cách xử lý:** bounded queue, admission control, oldest-age metrics và durable defer.

### 18.9. Retry ngay không backoff

**Vấn đề:** retry storm tăng attempts/operation và làm target yếu thêm.  
**Cách xử lý:** exponential backoff + jitter, budget, Retry-After, idempotency.

### 18.10. Gọi JPA trong event loop

**Vấn đề:** blocking callback chặn nhiều connections.  
**Cách xử lý:** offload có giới hạn hoặc reactive DB, theo dõi event-loop lag.

### 18.11. Buffer toàn bộ file/response

**Vấn đề:** heap/direct memory tăng theo body size x concurrency.  
**Cách xử lý:** bounded streaming, size caps, backpressure và cleanup.

### 18.12. Không đóng response body

**Vấn đề:** connection/stream bị giữ, pool pending tăng.  
**Cách xử lý:** explicit resource ownership, try-with-resources/cancel tests.

### 18.13. Coi HTTP/2 connection count là request concurrency

**Vấn đề:** multiplex nhiều streams trên một socket.  
**Cách xử lý:** đo in-flight attempts/streams và stream lifetime.

### 18.14. Coi connect time là toàn bộ HTTP latency

**Vấn đề:** connection reuse có thể không có connect event; server/body/decode còn thời gian.  
**Cách xử lý:** phase decomposition và exact timer boundaries.

### 18.15. Tắt TLS verification để giảm handshake overhead

**Vấn đề:** phá xác thực peer, không phải tối ưu hợp lệ.  
**Cách xử lý:** connection reuse, trust chain đúng, TLS session reuse theo transport; giữ hostname verification.

### 18.16. Đo metrics bằng labels động

**Vấn đề:** cardinality/heap/exporter pressure.  
**Cách xử lý:** provider aliases, URI templates, fixed outcome labels.

### 18.17. Load test chỉ trên loopback

**Vấn đề:** bỏ qua DNS/TLS/proxy/network/provider quota.  
**Cách xử lý:** dùng loopback để cô lập client; staging/sandbox để đánh giá full path.

### 18.18. Chạy benchmark không warm-up

**Vấn đề:** đo JIT/class loading/connection setup thay steady state.  
**Cách xử lý:** tách cold start, warm-up và steady-state runs.

### 18.19. Thay nhiều configs cùng lúc

**Vấn đề:** không biết thay đổi nào cải thiện hay gây regression.  
**Cách xử lý:** one variable at a time, controlled experiment, lưu baseline.

### 18.20. Dựa vào một snapshot gauge

**Vấn đề:** bỏ lỡ burst/queue spikes.  
**Cách xử lý:** timer/histogram queue wait, timeout/reject counters, scrape interval phù hợp.

### 18.21. Tăng thread count để xử lý event-loop blocking

**Vấn đề:** vẫn block event loops; thêm threads không sửa callback placement.  
**Cách xử lý:** bỏ blocking hoặc offload có kiểm soát; xác minh thread names/stacks.

### 18.22. Dùng virtual threads như concurrency unlimited

**Vấn đề:** DB/HTTP pools/provider vẫn hữu hạn.  
**Cách xử lý:** admission/bulkhead, deadline, rate limiter và capacity test.

### 18.23. Không monitor load generator

**Vấn đề:** generator CPU/network bão hòa khiến offered load thấp hơn dự định.  
**Cách xử lý:** distributed load generation, monitor generator CPU/network and dropped iterations.

### 18.24. Coi 200 response là goodput

**Vấn đề:** HTTP 200 có thể là stale/partial/wrong tenant, body decode thất bại hoặc downstream commit fail.  
**Cách xử lý:** đo business completion và correctness outcomes.

### 18.25. Tối ưu một pod, bỏ qua tổng fleet

**Vấn đề:** 64 connections/pod x 30 pods = 1.920 outbound connections.  
**Cách xử lý:** capacity planning theo replicas/autoscaling/provider quota và shared rate budgets.

## 19. Bài tập tình huống và đáp án định hướng

### A — CPU 95%, HTTP p99 tăng, provider p99 ổn

CPU container gần quota; JFR cho thấy Jackson deserialization và validation chiếm nhiều samples.

**Đáp án:** Nghi CPU bottleneck trong app. Đo allocation bytes/request, response sizes và CPU/operation; tối ưu DTO/mapping/validation hoặc giới hạn concurrency. Không tăng HTTP pool vì provider khỏe và client compute là nút thắt.

### B — CPU 15%, pool pending tăng

HTTP pool leased=max, pending acquire p99=2 giây, target server p95=80 ms.

**Đáp án:** Nghi connection hold/leak, pool sizing, app admission hoặc protocol capacity. Kiểm response body close, HTTP/2 stream limits, in-flight attempts và acquire time. Không tăng CPU threads trước khi tìm nguyên nhân pool full.

### C — Heap 70% rồi 95% sau mỗi đợt traffic

GC chạy thường xuyên, live set sau GC tăng dần qua nhiều giờ.

**Đáp án:** Có thể retained objects/cache/queue leak. Thu histogram và heap dump an toàn, tìm dominator/retained paths; xem response buffers/futures/ThreadLocals. Tăng heap chỉ trì hoãn sự cố.

### D — Heap ổn nhưng container bị OOMKilled

RSS tăng, heap used bình thường, direct buffer/native memory không có dashboard.

**Đáp án:** Kiểm direct buffers/Netty allocator, thread stacks, native libraries, mmap và cgroup memory. Dùng NMT nếu đã bật và OS metrics; không kết luận heap leak.

### E — GC pause 1,2 giây mỗi phút

HTTP p99 tăng đồng bộ pause.

**Đáp án:** Correlate GC logs/JFR/safepoint với request traces; xem allocation rate/live set/large objects. Giảm allocations hoặc chỉnh collector/heap theo workload sau benchmark; không chỉ tăng timeout.

### F — Event-loop lag tăng nhưng CPU process thấp

Thread dump cho thấy Netty event loop đang chờ synchronous JDBC call.

**Đáp án:** Blocking I/O trên event loop. Offload JPA có bounded scheduler hoặc chuyển reactive DB; đo scheduler queue và Hikari pending. Tăng số event-loop threads không sửa root cause.

### G — Executor active=max, queue age 10 giây

HTTP pool idle có nhiều connections.

**Đáp án:** Bottleneck trước transport ở executor. Xem task duration/thread stacks/CPU; có thể blocking DB, CPU work hoặc nested future waits. Đừng tăng HTTP pool.

### H — Hikari pending tăng cùng HTTP latency

Code mở `@Transactional` trước khi gọi RestClient, giữ order lock trong khi provider mất 5 giây.

**Đáp án:** Transaction giữ JDBC resource/row lock qua network wait. Tách intent transaction ngắn, HTTP ngoài transaction, finalize transaction ngắn; CAS/idempotency/reconciliation.

### I — New TCP connections gần bằng HTTP attempts

TLS handshake time tăng; client factory được tạo trong mỗi method call.

**Đáp án:** Client/pool không reuse. Tạo shared lifecycle-managed client, đo connection reuse/TLS churn và so sánh p95/CPU/FD.

### J — 429 tăng sau khi tăng replicas

Mỗi pod có max 50 requests, autoscaling từ 4 lên 20 replicas.

**Đáp án:** Fleet concurrency budget tăng từ khoảng 200 lên 1.000 (chưa tính retries), vượt quota provider. Shared rate limiter/provider-wide concurrency budget, autoscaling-aware capacity.

### K — 504 từ gateway, target server logs không có request

Client p99 cao; proxy reports upstream connect timeout.

**Đáp án:** Nghẽn giữa gateway và target (DNS/TCP/network/egress) hoặc gateway routing; không quy origin application processing. Thu proxy connect metrics và network telemetry.

### L — 200 response nhanh, business operation chậm

HTTP timer=100 ms, DB commit sau đó mất 4 giây.

**Đáp án:** HTTP client không phải bottleneck. Đo downstream DB transaction/lock/query, không chỉ http.client.requests. Goodput/business timer cần bao persistence.

### M — Average latency giảm, p99 tăng

Một nhóm requests bình thường nhanh hơn nhưng 1% requests bị pool timeout.

**Đáp án:** Phân phối bị tail; xem p95/p99/histogram, pool pending và timeout cohorts, operation labels. Average không đủ.

### N — Retries làm attempts/s tăng gấp ba

Provider 503 tăng, client retry 3 lần ngay không jitter.

**Đáp án:** Retry amplification. Bounded retry budget, exponential backoff+jitter, Retry-After, circuit breaker và idempotency. Tính goodput, không chỉ attempts.

### O — JSON response 20 MB

Client dùng `bodyToMono(String.class)` rồi parse thành object graph, sau đó map lần nữa.

**Đáp án:** Buffer/copy/allocation pressure. Dùng streaming hoặc pagination/projection, giới hạn body/decompressed size, tránh duplicate mapping/logging; benchmark allocation bytes/op.

### P — Thread count tăng hàng nghìn

Một `newCachedThreadPool` được tạo theo mỗi tenant integration.

**Đáp án:** Executor lifecycle/thread explosion. Reuse bounded executors theo traffic class, cap tenant concurrency, instrument threads/queue/rejections và shutdown đúng.

### Q — Virtual threads tăng concurrency nhưng Hikari timeout

Sau migration, mỗi inbound request dễ dàng mở blocking DB/HTTP calls.

**Đáp án:** Virtual threads giảm thread cost nhưng không tăng DB pool/provider quota. Add admission control, DB/HTTP bulkheads và deadlines; capacity test toàn stack.

### R — Pool active=max nhưng throughput vẫn ổn

Pool pending=0, p99 trong SLO, offered load ổn định.

**Đáp án:** Pool ở capacity nhưng chưa nhất thiết là bottleneck. Quan sát headroom/burst behavior; không alert chỉ vì active=max một thời điểm.

### S — p99 tăng theo CPU throttling

Pod process CPU có vẻ chỉ 60% nhưng throttled time cao.

**Đáp án:** So process CPU với container quota/throttled periods; host CPU còn trống không giúp pod vượt limit. Điều chỉnh CPU request/limit theo capacity và cluster constraints.

### T — Target p99 bình thường, client connect p99 tăng

DNS lookup duration tăng sau thay đổi CoreDNS.

**Đáp án:** DNS/network resolution là bottleneck trước HTTP request. So DNS failure/cache/TTL, resolver metrics và pod-level differences; không tune target server.

### U — Hikari healthy, HTTP pool healthy, queue age cao

Executor queue depth thấp nhưng oldest job age 45 giây.

**Đáp án:** Có thể job bị stuck/starved ở durable queue, partition/priority hoặc worker lease. Đo queue oldest age, per-class progress, worker ownership và retries.

### V — Load test báo 1000 req/s nhưng server chỉ nhận 400

Load generator CPU 100%, network saturated.

**Đáp án:** Generator là bottleneck; offered load không đạt mục tiêu. Scale/distribute generator, theo dõi dropped iterations và network, không kết luận app capacity=1000.

### W — Loopback benchmark nhanh hơn sandbox 10 lần

Loopback không có TLS, proxy, DNS hoặc provider quota.

**Đáp án:** Hai bài test có phạm vi khác nhau. Loopback cô lập client CPU/pool; sandbox đo end-to-end network/target. Không extrapolate loopback throughput sang production.

### X — Cancel request nhưng active lease không giảm

WebClient stream bị cancel giữa body; cleanup chưa đúng.

**Đáp án:** Test DataBuffer/response lifecycle và connection/stream release. Đợi resource cleanup theo semantics transport; phân biệt socket keep-alive idle với in-flight stream bị leak.

### Y — Heap dump cho thấy hàng triệu completed CompletableFuture

Các callbacks capture response DTO lớn, cache giữ future không eviction.

**Đáp án:** Tìm retention path/dominator, bỏ references/cache completed futures có TTL/size bound; không chỉ đổi collector.

### Z — Tăng response timeout giúp giảm errors nhưng memory tăng

Requests chậm giữ connections/threads lâu hơn.

**Đáp án:** Timeout tăng làm in-flight work sống lâu và queue/heap/connection hold tăng. Chọn deadline theo SLO, bulkhead/defer/fail fast và giải quyết target latency.

## 20. Runbook: HTTP client p99 tăng đột ngột

### Bước 1 — Xác nhận impact và scope

Thu thập:

```text
service / pod / provider alias / operation
start time / deploy or config change
logical operations/s and goodput/s
HTTP attempts/s and attempts per operation
p50/p95/p99 and timeout/error rate
affected traffic classes
```

Đừng bắt đầu bằng một giả thuyết duy nhất như “provider down”. Xác định sự cố ảnh hưởng một endpoint, một pod, một zone, một client pool hay toàn fleet.

### Bước 2 — Phân rã latency

So:

- Application queue/admission wait.
- Executor wait.
- HTTP pool acquire.
- DNS/TCP/TLS/proxy.
- Time to response headers.
- Full body transfer/stream consumption.
- Decode/validation.
- DB transaction/commit.
- Target server queue/processing.

Nếu transport không expose một phase, ghi rõ unknown; dùng traces, server telemetry hoặc controlled test để xác minh. Không suy server processing từ tổng client latency.

### Bước 3 — Đọc resource metrics cùng time window

| Resource | Câu hỏi |
| --- | --- |
| CPU | Process/container usage? Throttled? Hot methods? |
| Heap/GC | Allocation rate? Live set after GC? Pause? |
| Native | RSS/direct buffers/threads/FDs? |
| Thread pool | Active/max? Queue age? Rejections? |
| Event loop | Lag/pending? Blocking stack? |
| Hikari | Active/pending/acquire/transaction age? |
| HTTP pool | Leased/idle/pending/acquire/connection churn? |
| Application queue | Depth/oldest age/fairness/deferred? |
| Target | p95/p99, queue, quota, 429/503? |

### Bước 4 — Tìm tín hiệu tăng đầu tiên

```text
target p99 rises first -> active HTTP leases rise -> pool pending
  => likely upstream slowdown

CPU throttling rises first -> event-loop lag -> pool pending
  => likely local CPU scheduling bottleneck

heap/allocation rises first -> GC pauses -> event-loop and worker delay
  => likely memory/GC pressure

executor queue rises first while HTTP pool idle
  => likely worker/executor bottleneck

Hikari pending rises while HTTP wait occurs inside transaction
  => likely DB resources held during network wait
```

Đây là pattern gợi ý; cần trace/thread/JFR evidence trước khi chốt root cause.

### Bước 5 — Mitigate theo resource bị nghẽn

| Root cause đã xác nhận | Mitigation có kiểm soát |
| --- | --- |
| CPU hot path | Giảm work/serialization, scale CPU theo capacity, cap concurrency |
| CPU throttling | Điều chỉnh requests/limits hoặc scheduling sau benchmark |
| Allocation/heap pressure | Giới hạn payload/buffer/queue, streaming, giảm copies |
| GC pause/retained objects | Xác định allocation/live-set cause, xử lý retention trước collector tuning |
| Executor saturated | Bounded queue/admission, xử lý blocking task, scale worker có giới hạn |
| Event loop blocked | Loại blocking/offload bounded, kiểm tra CPU/GC |
| JDBC pool saturated | Rút ngắn transaction, query/lock tuning, pool sizing sau đo |
| HTTP pool saturated | Tìm upstream slow/leak, giảm concurrency, điều chỉnh pool có benchmark |
| DNS/TCP/TLS | Sửa resolver/network/proxy/connection reuse |
| Target quota/overload | Rate limit, Retry-After, backoff, circuit breaker, defer |

Không tăng mọi pool cùng lúc. Nếu provider đang quá tải, giảm concurrency có thể phục hồi goodput và latency tốt hơn việc tăng client capacity.

### Bước 6 — Bảo vệ correctness khi overload

- Không drop critical outbox/payment/reservation jobs.
- Không retry POST outcome unknown với idempotency key mới.
- Không kill transactions hàng loạt nếu chưa đánh giá remote side effects.
- Không bỏ TLS verification hoặc nới egress để giảm connect errors.
- Không tắt metrics/traces quan trọng để giảm CPU trước khi đo overhead.
- Trả overloaded/deferred result rõ ràng khi không thể đáp ứng deadline.

### Bước 7 — Xác minh phục hồi

```text
business goodput recovers
logical p95/p99 return within SLO
queue oldest age falls
pool pending/acquire timeout decreases
CPU throttling / GC overhead / event-loop lag stabilizes
attempts per operation returns toward baseline
provider 429/503 returns to expected range
critical operations reconcile and complete
```

Không tuyên bố phục hồi chỉ vì queue depth về 0 nếu traffic đã bị reject/drop hoặc worker đã dừng.

### Bước 8 — Regression và post-incident

Ghi:

- Root cause và bằng chứng (trace/JFR/metrics/target logs).
- First signal và causal sequence.
- Mitigation và side effects.
- Capacity assumptions/limits toàn fleet.
- Test reproducer, fault injection và expected metrics.
- Dashboard/alert/runbook updates.

## 21. Checklist production performance

### Workload và SLO

- [ ] Có logical operation SLO và HTTP attempt metrics riêng.
- [ ] Theo dõi p50/p95/p99, goodput, errors/timeouts và attempts per operation.
- [ ] Workload profile bao gồm method/body/response size/protocol/auth/retry.
- [ ] Capacity model tính số replicas, per-pod pools và provider-wide quotas.
- [ ] Đã xác định cold-start và steady-state behavior.

### CPU và JVM

- [ ] Process CPU so với container CPU quota/throttling.
- [ ] Có JFR/CPU profiling procedure an toàn và người có quyền thực hiện.
- [ ] Thread dumps/JFR được dùng để phân biệt CPU hot path, blocking, locks và pool waits.
- [ ] Không để logging/serialization/crypto nặng chặn event-loop.
- [ ] Theo dõi live threads, executor active/queue/reject.

### Heap/GC/native

- [ ] Theo dõi heap used/committed/max và live set sau GC.
- [ ] Đo allocation rate/bytes per operation nếu cần.
- [ ] Theo dõi GC pauses, frequency, CPU và safepoint duration.
- [ ] Response bodies/queues/cache có size limits và lifecycle.
- [ ] RSS/direct buffer/native memory/thread stack/FD được quan sát.
- [ ] Heap dumps/native diagnostics được bảo vệ vì có thể chứa secrets/PII.

### Pools/queues/network

- [ ] Hikari active/idle/pending/acquire/usage/timeouts.
- [ ] HTTP pool active/idle/pending/max/acquire/connect/churn nếu transport hỗ trợ.
- [ ] HTTP/2 streams không bị nhầm với socket connections.
- [ ] Response streams được consume/close/cancel đúng.
- [ ] Executor/application queues bounded, có oldest age/wait/rejection.
- [ ] Bulkhead/rate limit có shared budgets và traffic class fairness.
- [ ] DNS/TCP/TLS/proxy/network/bytes được phân tích khi cần.
- [ ] Target p95/p99/quota/429/503 có nguồn telemetry hoặc được đánh dấu unknown.

### Timeout/retry/correctness

- [ ] Có overall deadline xuyên admission, pool, network, body và retries.
- [ ] Acquire/connect/response/body/DB timeouts được phân biệt.
- [ ] Retry budget/backoff/jitter/Retry-After có giới hạn.
- [ ] POST idempotency/outcome unknown có recovery.
- [ ] Overload policy không làm mất critical jobs.

### Testing và vận hành

- [ ] Có open/closed workload test phù hợp.
- [ ] Có spike/stress/soak tests theo business traffic mix.
- [ ] Load generator không phải bottleneck.
- [ ] Có fault injection cho CPU, allocation, GC, pools, DNS/TLS, slow target.
- [ ] Benchmark ghi JDK/framework/transport/container/provider versions.
- [ ] Thay đổi config được thử từng biến với baseline so sánh.
- [ ] Dashboard hiển thị latency decomposition và resource metrics cùng thời gian.
- [ ] Alerts kết hợp user SLO và resource saturation.
- [ ] Có runbook, owner và rollback plan cho tuning.

## 22. Lưu đồ chọn hướng điều tra

```mermaid
flowchart TD
    A["Business p95/p99 violates SLO"] --> B{"CPU near quota or throttled?"}
    B -- "Yes" --> C{"CPU profile shows hot path?"}
    C -- "Yes" --> D["Optimize compute / reduce work / scale CPU"]
    C -- "No" --> E["Check GC, safepoints, scheduler and OS pressure"]
    B -- "No" --> F{"Heap/GC/native memory pressure?"}
    F -- "Yes" --> G["Inspect allocation, live set, buffers, RSS and dumps"]
    F -- "No" --> H{"Executor/event loop queue or lag high?"}
    H -- "Yes" --> I["Thread dumps; remove blocking; bound/offload work"]
    H -- "No" --> J{"JDBC or HTTP pool pending high?"}
    J -- "Yes" --> K{"Which pool and what holds resource?"}
    K --> L["DB locks/transactions or HTTP streams/origin wait"]
    J -- "No" --> M{"DNS/TCP/TLS/proxy slow?"}
    M -- "Yes" --> N["Resolver/network/proxy/connection reuse"]
    M -- "No" --> O{"Target queue/processing/quota slow?"}
    O -- "Yes" --> P["Rate limit, backoff, circuit breaker, provider capacity"]
    O -- "No" --> Q["Inspect decode, downstream sink and missing spans"]
    D --> R["Run controlled experiment and verify goodput/SLO"]
    E --> R
    G --> R
    I --> R
    L --> R
    N --> R
    P --> R
    Q --> R
```

Lưu đồ là định hướng; nhiều nghẽn có thể đồng thời tồn tại và một bottleneck có thể gây ra các triệu chứng ở những tầng phía sau. Xem thứ tự thời gian, không dừng ở nhánh đầu tiên có metric cao.

### 22.1. Câu hỏi code review

1. **Timer đang đo logical operation, HTTP attempt, headers hay full body?**
2. **Resource nào bị giữ trong lúc chờ, và có queue/timeout rõ ở boundary đó không?**
3. **CPU/heap/GC/native metrics có phân biệt compute, allocation và retained memory không?**
4. **Pool capacity được tính theo toàn fleet và provider quota chưa?**
5. **Nếu upstream chậm, retry/admission policy có khuếch đại tải không?**
6. **Load test có workload, arrival model, warm-up và generator capacity phù hợp không?**
7. **Mitigation cải thiện goodput/SLO hay chỉ giảm một gauge bằng cách drop work?**

## 23. Kết luận

**Phát hiện nghẽn ở CPU, heap, GC, pool hoặc hệ thống đích** đòi hỏi nhìn HTTP client như một chuỗi tài nguyên có giới hạn. CPU có thể bị tiêu hao bởi JSON, TLS, logging hoặc GC; heap pressure có thể đến từ response buffering và queues; RSS có thể tăng do direct/native buffers hoặc thread stacks; executor/event loop có thể bị block; JDBC/HTTP pools có thể bị giữ lâu; DNS/TCP/TLS/proxy hoặc chính target có thể làm request chờ trước khi business operation hoàn tất.

Một quy trình đáng tin cậy bắt đầu từ business SLO và **latency decomposition**, sau đó đối chiếu throughput/goodput, attempts, queue age, CPU/throttling, heap/allocation/GC, thread states, pool metrics, network phases và target telemetry. JFR, CPU profiler, thread dumps, heap analysis và network traces được chọn theo câu hỏi cụ thể. Load tests phải mô phỏng traffic mix, payload, retries, protocol và arrival model thực; loopback tests cô lập client, sandbox tests đo full path.

**Nguyên tắc cuối:** đừng tăng pool, threads, heap hoặc timeout chỉ vì thấy một gauge cao. Hãy tìm giai đoạn đầu tiên bị chậm, xác định tài nguyên đang bị giữ, tái hiện bằng một thử nghiệm có kiểm soát, thay đổi một yếu tố và đo lại **goodput, tail latency, correctness cùng headroom**. Một hệ thống nhanh là hệ thống hoàn tất đúng công việc trong SLO với tài nguyên có giới hạn và overload được kiểm soát.
