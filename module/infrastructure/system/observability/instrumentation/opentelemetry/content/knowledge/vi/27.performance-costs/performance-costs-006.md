# Chi phí callback, đồng bộ hóa và truy cập nguồn số đo

Metric instrumentation có thể tạo tải lên chính ứng dụng đang được quan sát. Với synchronous instruments, mỗi lần `add()` hoặc `record()` thường nằm ngay trên đường xử lý nghiệp vụ. Với asynchronous instruments, SDK gọi callback khi reader thu thập metrics; callback có thể đọc trạng thái hiện tại nhưng cũng có thể làm chậm cả lần collection nếu truy cập nguồn số đo quá lâu. Lock contention, I/O đồng bộ và tạo attributes liên tục có thể biến telemetry thành một nguồn overhead đáng kể.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot cần thu thập traces, metrics và logs có ngữ cảnh thống nhất. Bài này tập trung vào chi phí của metric callbacks, đồng bộ hóa giữa luồng nghiệp vụ và luồng collection, cách truy cập JVM/connection pool/OS hoặc nguồn bên ngoài, và thiết kế cache snapshot để callback nhanh, ổn định. Các ví dụ dùng OpenTelemetry Java API; cần đối chiếu API và SDK version của ứng dụng trước khi áp dụng.

## 1. Hai cách ghi metrics có chi phí khác nhau

OpenTelemetry Metrics API có hai nhóm instrument chính:

| Nhóm | Cách ghi | Thời điểm thực thi | Ví dụ |
|---|---|---|---|
| Synchronous | Ứng dụng gọi `add()` hoặc `record()` | Ngay trong luồng đang xử lý nghiệp vụ | Counter request, histogram duration |
| Asynchronous / observable | SDK gọi callback và callback báo giá trị hiện tại | Khi reader thực hiện collection | Số thread hiện tại, số kết nối đang active |

Synchronous instrument phù hợp với sự kiện xảy ra theo request hoặc operation. Asynchronous instrument phù hợp với trạng thái có thể đọc tại thời điểm collection, như số thread, bộ nhớ đang dùng hoặc số kết nối hiện tại.

Không nên chọn callback chỉ vì muốn tránh gọi `record()` trong request. Nếu số liệu là sự kiện tích lũy như số đơn hàng đã xử lý, synchronous counter thường diễn đạt đúng semantics hơn. Nếu số liệu là trạng thái tại một thời điểm như số connection đang mở, observable gauge phù hợp hơn.

## 2. Chi phí của synchronous recording trên hot path

Một lần gọi `counter.add()` hoặc `histogram.record()` có chi phí nhỏ nhưng không bằng zero. Nó có thể bao gồm:

- Lấy current aggregation state và cập nhật số liệu thread-safe.
- Xử lý attributes và tìm đúng aggregation theo attribute set.
- Cấp phát object nếu code tạo `Attributes` hoặc chuỗi mới ở mỗi lần ghi.
- Tranh chấp khi nhiều luồng cùng cập nhật một aggregation.
- Chi phí gián tiếp nếu instrumentation gọi thêm code để tính attribute value.

Ví dụ ghi request counter:

```java
private static final Attributes SUCCESS_ATTRIBUTES = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}",
    AttributeKey.stringKey("http.response.status_class"), "2xx"
);

private final LongCounter requests;

public CheckoutMetrics(Meter meter) {
    this.requests = meter.counterBuilder("checkout.requests")
        .setDescription("Số request checkout đã xử lý")
        .build();
}

public void recordSuccess() {
    requests.add(1, SUCCESS_ATTRIBUTES);
}
```

Instrument được tạo một lần và dùng lại. `Attributes` có tập giá trị ổn định nên tránh tạo một tổ hợp label mới theo từng request. Không tạo instrument mới trong handler hoặc trong vòng lặp nghiệp vụ.

### 2.1. Không để instrumentation tự làm công việc đắt tiền

Tránh các mẫu sau trên hot path:

```java
// Không nên: truy vấn database chỉ để cập nhật metric.
long activeOrders = repository.countActiveOrders();
orderGauge.record(activeOrders);

// Không nên: tạo attribute cardinality cao theo từng request.
requests.add(1, Attributes.of(
    AttributeKey.stringKey("request.id"), requestId
));
```

Đo số lượng đơn hàng đang active là trạng thái có thể được cập nhật nền và cache. Request ID là định danh riêng của từng request, không phù hợp làm metric dimension.

## 3. Asynchronous callback được gọi khi nào?

Observable instrument không được cập nhật bằng lời gọi record từ code nghiệp vụ. Thay vào đó, ứng dụng đăng ký callback; SDK gọi callback khi reader thu thập metric data.

Các thời điểm collection thường gặp:

- `PeriodicMetricReader` thu thập theo export interval.
- Pull reader thu thập khi backend hoặc scraper gọi endpoint metrics.
- Test reader thu thập khi test chủ động gọi collection.

Callback không chạy một lần cho mỗi request. Nó chạy theo nhịp collection của reader và có thể được gọi trong quá trình export hoặc scrape. Nếu reader collection bị chậm, metric export/scrape cũng có thể chậm theo.

### 3.1. Callback nên làm ít việc

Callback nên đọc trạng thái đã có sẵn, ghi một số measurement và kết thúc nhanh. Tránh dùng callback để:

- Gọi database hoặc REST/gRPC service.
- Đọc file lớn hoặc scan filesystem.
- Gọi Kubernetes API.
- Chờ lock đang được giữ bởi luồng nghiệp vụ.
- Chạy truy vấn tổng hợp qua hàng triệu records.
- Tạo instrument, scheduler hoặc thread mới.

Nếu callback bị block, reader phải chờ callback hoàn tất hoặc xử lý lỗi theo implementation. Điều đó có thể làm chậm collection của nhiều metric khác cùng reader, tạo khoảng trễ hoặc làm scrape timeout.

## 4. Ví dụ ObservableLongGauge đọc trạng thái JVM

Một giá trị như số thread đang sống có thể đọc trực tiếp từ JVM Management API. Ví dụ dưới đây đăng ký observable gauge một lần và đọc giá trị khi SDK collection:

```java
ThreadMXBean threadMXBean = ManagementFactory.getThreadMXBean();

ObservableLongGauge liveThreads = meter.gaugeBuilder("jvm.threads.live")
    .ofLongs()
    .setDescription("Số thread JVM hiện đang sống")
    .setUnit("{thread}")
    .buildWithCallback(measurement -> {
        int count = threadMXBean.getThreadCount();
        measurement.record(count);
    });
```

`getThreadCount()` trả về snapshot số thread hiện tại mà JVM cung cấp. Callback không cần lặp qua tất cả thread IDs hoặc lấy stack trace. Những thao tác đó tốn CPU và có thể làm collection lâu hơn đáng kể.

Observable instrument nên được giữ lại trong lifecycle của ứng dụng và đóng khi không còn cần đăng ký callback. Với Spring bean, có thể quản lý lifecycle bằng `@PreDestroy` nếu API version dùng trả về handle có `close()`.

## 5. Callback không nên truy cập nguồn số đo từ xa

Một callback có vẻ đơn giản nhưng có thể chứa latency không ổn định:

```java
// Anti-pattern: collection phụ thuộc vào database latency.
meter.gaugeBuilder("orders.active")
    .ofLongs()
    .buildWithCallback(measurement -> {
        long count = jdbcTemplate.queryForObject(
            "select count(*) from orders where status = 'ACTIVE'",
            Long.class
        );
        measurement.record(count);
    });
```

Nếu database mất 2 giây hoặc connection pool cạn, callback có thể kéo dài toàn bộ lần collection. Nếu scrape interval là 10 giây, một callback chậm có thể chiếm phần đáng kể ngân sách scrape; nhiều callback cùng truy vấn có thể tạo tải phụ lên database và gây feedback loop.

Thiết kế tốt hơn là cập nhật snapshot ở luồng nền theo lịch hoặc theo sự kiện, sau đó callback chỉ đọc snapshot trong bộ nhớ.

## 6. Dùng background polling và immutable snapshot

Ví dụ dưới đây lấy số kết nối active theo lịch, lưu snapshot trong `AtomicReference`, rồi callback đọc snapshot mà không truy cập database:

```java
public final class PoolMetrics implements AutoCloseable {
    private final AtomicReference<PoolSnapshot> snapshot =
        new AtomicReference<>(new PoolSnapshot(0, 0));
    private final ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();
    private final ObservableLongGauge activeConnections;

    public PoolMetrics(Meter meter, DataSource dataSource) {
        HikariDataSource hikari = dataSource.unwrap(HikariDataSource.class);

        scheduler.scheduleWithFixedDelay(() -> {
            try {
                HikariPoolMXBean pool = hikari.getHikariPoolMXBean();
                if (pool != null) {
                    snapshot.set(new PoolSnapshot(
                        pool.getActiveConnections(),
                        pool.getIdleConnections()
                    ));
                }
            } catch (RuntimeException error) {
                // Ghi log an toàn hoặc tăng một health/error counter riêng.
                // Không log credentials hoặc connection string.
            }
        }, 0, 5, TimeUnit.SECONDS);

        activeConnections = meter.gaugeBuilder("db.client.connections.active")
            .ofLongs()
            .setDescription("Số kết nối database đang active")
            .setUnit("{connection}")
            .buildWithCallback(measurement ->
                measurement.record(snapshot.get().active())
            );
    }

    @Override
    public void close() {
        activeConnections.close();
        scheduler.shutdown();
    }

    private record PoolSnapshot(int active, int idle) {}
}
```

Đây là ví dụ minh họa cho HikariCP và Java hiện đại; cần điều chỉnh cách unwrap DataSource, API MXBean và lifecycle theo phiên bản thư viện. Các điểm thiết kế quan trọng:

- Polling diễn ra ngoài callback collection.
- Snapshot bất biến được publish atomically.
- Callback chỉ đọc một reference và record một số.
- Polling interval độc lập với metric export interval.
- Scheduler và observable instrument có lifecycle rõ ràng.

Nếu poll thất bại, ví dụ trên giữ snapshot cuối cùng. Trong hệ thống thực tế nên ghi nhận tuổi snapshot hoặc trạng thái nguồn để người vận hành biết số liệu đã cũ, thay vì âm thầm coi giá trị cũ là mới.

## 7. Chọn cách đồng bộ hóa theo loại trạng thái

Không có một primitive đồng bộ phù hợp cho mọi metric source. Chọn cách đơn giản nhất đáp ứng yêu cầu consistency:

| Cơ chế | Phù hợp | Chi phí/lưu ý |
|---|---|---|
| `AtomicLong` | Một giá trị số cập nhật độc lập | Atomic operations; snapshot từng giá trị có thể không đồng bộ với các giá trị khác |
| `LongAdder` | Counter có nhiều luồng cập nhật | Throughput tốt khi contention; `sum()` là snapshot gần đúng trong lúc cập nhật đồng thời |
| `AtomicReference` với immutable object | Nhiều trường cần publish cùng một snapshot | Reader đọc nhất quán một object; writer tạo snapshot mới |
| `ConcurrentHashMap` | Map key có tập hữu hạn, cập nhật đồng thời | Cần giới hạn số keys; snapshot toàn map có chi phí |
| `synchronized`/Lock | Invariant cần bảo vệ qua nhiều trường | Callback có thể phải chờ lock; critical section dài làm tăng latency |

Với gauge đọc trạng thái gần đúng như số thread hoặc connection count, snapshot có thể đủ chính xác. Với số liệu cần consistency giữa nhiều trường, publish một immutable snapshot bằng `AtomicReference` thường dễ kiểm soát hơn việc đọc từng field riêng lẻ.

## 8. Lock contention giữa request threads và callback

Một anti-pattern phổ biến là callback lấy cùng lock mà request handler dùng để cập nhật trạng thái:

```java
private final Object lock = new Object();
private long activeJobs;

void jobStarted() {
    synchronized (lock) {
        activeJobs++;
    }
}

void jobFinished() {
    synchronized (lock) {
        activeJobs--;
    }
}

void collect() {
    synchronized (lock) {
        // Không nên giữ lock trong khi thực hiện thêm công việc.
        gauge.record(activeJobs);
    }
}
```

Nếu callback bị trì hoãn bởi công việc khác đang giữ lock, collection sẽ chờ. Nếu request path cũng thường xuyên chờ lock, telemetry có thể làm tăng latency nghiệp vụ.

Nếu cần lock để đọc state, hãy copy dữ liệu tối thiểu vào local variable rồi nhả lock ngay:

```java
long current;
synchronized (lock) {
    current = activeJobs;
}
measurement.record(current);
```

Không thực hiện I/O, tạo attributes hoặc gọi service khi đang giữ lock. Nếu state có thể publish bằng atomic snapshot, có thể tránh lock ở phía callback.

## 9. Thread safety và callback concurrency

Không dựa vào giả định callback chỉ chạy trên một thread. Một SDK có thể có nhiều readers, collection requests có thể đến từ nhiều nguồn hoặc implementation có thể thay đổi concurrency behavior theo version. State dùng chung cần được thread-safe.

Các nguyên tắc:

- Không sửa một mutable object dùng chung mà callback đang đọc nếu không có cơ chế publish/snapshot.
- Dùng `AtomicReference` để thay snapshot hoàn chỉnh.
- Nếu dùng map, giới hạn cardinality và xác định cách snapshot an toàn.
- Không dùng mutable `AttributesBuilder` dùng chung qua nhiều threads.
- Không lưu request-specific Context vào field toàn cục.
- Không tạo thread mới trong callback.

Callback nên chỉ đọc state và ghi measurement. Tránh để callback có side effects như cập nhật database, reset counter nghiệp vụ hoặc gọi API điều khiển hệ thống.

## 10. Đọc JVM metrics: chọn API rẻ và phù hợp

Một số nguồn JVM cung cấp snapshot tương đối rẻ:

| Số đo | Nguồn thường dùng | Cân nhắc |
|---|---|---|
| Live thread count | `ThreadMXBean.getThreadCount()` | Nhẹ hơn lấy danh sách thread và stack traces |
| Heap used/committed | `MemoryMXBean` hoặc `MemoryUsage` | Đọc snapshot; không gọi full GC để lấy số liệu |
| GC count/time | `GarbageCollectorMXBean` | Đọc counters đã tích lũy, tính delta ở nơi phù hợp |
| Class loaded count | `ClassLoadingMXBean.getLoadedClassCount()` | Snapshot đơn giản |
| Thread CPU time | `ThreadMXBean` với tính năng phù hợp | Có thể cần quyền/tùy chọn JVM; không quét mọi thread ở mỗi collection |

Không gọi `System.gc()` để cập nhật metric. Tránh `dumpAllThreads`, `getAllThreadIds` hoặc stack trace collection trong callback định kỳ nếu không có lý do và ngân sách riêng.

Trong nhiều ứng dụng, Java agent hoặc runtime instrumentation đã cung cấp JVM metrics. Trước khi tự viết callback, kiểm tra xem metric tương tự đã được phát ra chưa để tránh duplicate series và overhead không cần thiết.

## 11. Đọc trạng thái connection pool

Connection pool thường cung cấp active, idle, pending và max connections. Nguồn như HikariCP MXBean có thể đọc snapshot trong process, nhưng cần xác minh chi phí và thread-safety theo version.

Tránh callback:

- Gọi `DataSource.getConnection()` chỉ để đo số connection.
- Chạy `SELECT COUNT(*)` trên database mỗi lần scrape.
- Lấy toàn bộ connection objects hoặc duyệt danh sách request đang chờ.
- Chờ lock nội bộ của pool nếu có API snapshot sẵn.

Ưu tiên API metrics/MXBean mà pool đã cung cấp hoặc instrument chính thức của Micrometer/OpenTelemetry. Nếu cần tổng hợp nhiều pool, poll ở nền và publish snapshot có labels ổn định như pool name hoặc service role.

## 12. Đọc OS, container và Kubernetes metrics

Một số số đo host/container có thể được thu thập bởi Collector receiver thay vì callback trong ứng dụng:

| Nguồn | Cách phù hợp thường gặp | Vì sao |
|---|---|---|
| CPU/memory/filesystem của host | Collector `hostmetrics` receiver | Thu thập tập trung, không buộc app tự đọc hệ điều hành |
| Container CPU/memory | Receiver hoặc integration phù hợp với runtime/orchestrator | Có thể cần quyền và mount riêng |
| Kubernetes pod/node metadata | `k8sattributes` processor hoặc Kubernetes integration | Dùng Kubernetes API/cache ở Collector |
| Process/JVM metrics | Java runtime metrics hoặc Java agent | Có sẵn trong process, gắn với service Resource |

Không gọi Kubernetes API từ callback của từng ứng dụng chỉ để đọc pod labels hoặc node status. Một ứng dụng có thể có nhiều metric callbacks và nhiều replicas; polling từ mọi pod sẽ nhân tải API server.

## 13. Nguồn bên ngoài cần cache và timeout riêng

Nếu metric phụ thuộc một dịch vụ từ xa, ví dụ quota service, inventory service hoặc control plane, không gọi trực tiếp trong callback. Thay vào đó:

1. Tạo một polling task độc lập với metric reader.
2. Đặt connect/read timeout ngắn và giới hạn số lần retry.
3. Cập nhật snapshot chỉ khi có kết quả hợp lệ.
4. Lưu timestamp lần cập nhật gần nhất.
5. Khi nguồn lỗi, giữ giá trị cũ trong một giới hạn tuổi hoặc đánh dấu stale.
6. Phát metric riêng về polling success/failure và snapshot age.

Callback chỉ đọc snapshot. Việc này cô lập latency của nguồn bên ngoài khỏi metric collection và tránh việc scrape liên tục gây truy vấn dồn dập đến dependency.

## 14. Tránh stale data và giá trị sentinel gây hiểu nhầm

Cache làm callback nhanh hơn nhưng tạo một vấn đề khác: giá trị có thể cũ. Không nên đổi lỗi đọc nguồn thành `0` nếu zero là một giá trị hợp lệ. Ví dụ database pool có 0 active connections có thể là trạng thái thật; nó không đồng nghĩa truy vấn pool thất bại.

Nên cung cấp các metrics riêng:

- Giá trị đo gần nhất, ví dụ `db.client.connections.active`.
- Thời điểm cập nhật gần nhất hoặc tuổi snapshot, ví dụ `app.metric.source.snapshot_age`.
- Trạng thái refresh thành công/thất bại, ví dụ counter `app.metric.source.refresh_errors`.

Giữ labels có cardinality thấp như `source=connection_pool`. Không gắn raw error message hoặc timestamp chính xác làm label. Khi snapshot quá cũ, chọn policy rõ ràng: vẫn xuất giá trị cuối cùng kèm age, hoặc không record measurement nếu API/aggregation semantics phù hợp.

## 15. Callback lifecycle và resource cleanup

Observable instruments đăng ký callback với Meter. Callback nên được tạo một lần trong quá trình khởi động ứng dụng, không đăng ký lại ở mỗi request hoặc mỗi lần collection.

Với API trả về handle có `close()`, đóng handle khi component dừng để callback không tiếp tục được đăng ký sau lifecycle của bean. Scheduler/background poller cũng cần được shutdown. Nếu không cleanup:

- Callback có thể giữ reference đến bean, pool hoặc classloader.
- Test context reload có thể đăng ký callback trùng.
- Scheduled task có thể tiếp tục chạy sau khi datasource đã đóng.
- Metric series có thể bị phát trùng hoặc gây rò rỉ thread.

Trong Spring Boot, có thể quản lý bằng constructor/init method và `@PreDestroy`, `DisposableBean` hoặc `AutoCloseable` tùy cấu trúc ứng dụng. Tránh tạo static scheduler không có lifecycle.

## 16. Callback errors và collection failures

Callback có thể gặp lỗi khi nguồn số đo đã đóng, snapshot chưa khởi tạo hoặc code chuyển đổi dữ liệu lỗi. Không để exception làm vỡ lifecycle của ứng dụng hoặc in dữ liệu nhạy cảm vào Collector/SDK logs.

Thực hành:

- Khởi tạo snapshot mặc định có ý nghĩa trước lần collection đầu tiên.
- Catch các lỗi dự kiến ở polling task và ghi nhận bằng counter/health state.
- Không nuốt mọi `Throwable`; lỗi nghiêm trọng như JVM errors không nên bị che giấu.
- Không ghi raw credentials, query hoặc payload trong error log.
- Theo dõi collection errors và callback duration nếu SDK/reader expose số đo tương ứng.

Nếu callback không thể cung cấp giá trị, hãy xác định rõ nên bỏ measurement, dùng snapshot gần nhất hay phát trạng thái lỗi riêng. Không thay lỗi bằng số 0 một cách im lặng.

## 17. Collection interval và tác động lên chi phí

Periodic reader thường thu thập theo interval. Interval ngắn hơn làm metrics mới hơn nhưng tăng tần suất callback, aggregation collection, encoding và export. Interval dài hơn giảm overhead nhưng làm dashboard chậm cập nhật và tăng khoảng thời gian giữa các snapshot.

Ví dụ:

| Interval | Tần suất mỗi phút | Hệ quả |
|---|---:|---|
| 5 giây | 12 lần | Dữ liệu mới hơn, callback/export thường xuyên hơn |
| 15 giây | 4 lần | Cân bằng thường dùng cho nhiều workload |
| 60 giây | 1 lần | Ít overhead hơn nhưng phản ánh chậm hơn |

Đây là so sánh tần suất, không phải khuyến nghị mặc định. Nếu callback mất 100 ms và có 20 callbacks được gọi mỗi collection, tổng thời gian callback có thể đáng kể. Đo cả tổng collection duration, không chỉ thời gian của một callback.

Với Prometheus pull, tần suất scrape do scraper quyết định; không giả định `PeriodicMetricReader` interval cũng điều khiển pull endpoint. Kiểm tra reader/exporter thực tế của ứng dụng.

## 18. Attributes và allocation trong callback

Tạo `Attributes` mới, nối chuỗi hoặc tính toán map lớn ở mỗi lần callback có thể tăng allocation rate và GC. Dùng attributes bất biến, tái sử dụng khi giá trị ổn định và chỉ tạo attributes mới khi dimension thực sự thay đổi.

Ví dụ:

```java
private static final Attributes POOL_ATTRIBUTES = Attributes.of(
    AttributeKey.stringKey("pool.name"), "primary"
);

private final AtomicLong activeConnections = new AtomicLong();

ObservableLongGauge gauge = meter.gaugeBuilder("db.client.connections.active")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(activeConnections.get(), POOL_ATTRIBUTES)
    );
```

Không tạo attribute `pool.name` bằng cách đọc config và format string lại mỗi collection nếu giá trị không đổi. Tuy nhiên, không tái sử dụng một mutable builder giữa nhiều luồng; dùng `Attributes` bất biến hoặc tạo builder cục bộ khi cần.

## 19. Cardinality và chi phí aggregation

Số lượng attribute combinations có thể quan trọng hơn số lần callback. Một metric với `pool.name` có 3 giá trị ổn định dễ quản lý hơn metric với `request.id` có hàng triệu giá trị.

Cardinality cao có thể làm tăng:

- Số aggregation state mà SDK phải giữ.
- CPU khi cập nhật/collect.
- RAM trong SDK và Collector.
- Số time series, index và storage ở backend.
- Thời gian query và chi phí vận hành.

Với observable instrument, không duyệt map có key thay đổi vô hạn rồi record một datapoint cho mỗi key. Giới hạn số pool/queue/source được báo cáo hoặc nhóm các giá trị hiếm vào bucket tổng hợp.

## 20. Đồng bộ hóa cho counter và gauge tự quản lý

Nếu ứng dụng cần giữ trạng thái riêng để callback đọc, chọn primitive theo semantics:

### 20.1. AtomicLong cho một giá trị

```java
private final AtomicLong pendingTasks = new AtomicLong();

void taskQueued() {
    pendingTasks.incrementAndGet();
}

void taskCompleted() {
    pendingTasks.decrementAndGet();
}

void collect(ObservableLongMeasurement measurement) {
    measurement.record(pendingTasks.get());
}
```

Đọc atomic không cần lấy lock ứng dụng. Cần bảo đảm logic increment/decrement luôn cân bằng; atomicity không tự sửa lỗi nghiệp vụ làm số pending âm.

### 20.2. LongAdder cho cập nhật nhiều luồng

`LongAdder` phù hợp với counter có nhiều writer và một reader lấy tổng gần đúng:

```java
private final LongAdder completedJobs = new LongAdder();

void jobCompleted() {
    completedJobs.increment();
}

void collect(ObservableLongMeasurement measurement) {
    measurement.record(completedJobs.sum());
}
```

`sum()` trong lúc cập nhật đồng thời không phải snapshot tuyến tính hoàn hảo. Điều đó thường chấp nhận được với metric quan sát. Nếu cần một snapshot nhất quán giữa nhiều trường, dùng immutable snapshot hoặc cơ chế đồng bộ phù hợp.

### 20.3. Immutable snapshot cho nhiều giá trị liên quan

```java
record RuntimeSnapshot(long active, long idle, long pending) {}

private final AtomicReference<RuntimeSnapshot> state =
    new AtomicReference<>(new RuntimeSnapshot(0, 0, 0));

void refreshFromPool(PoolMXBean pool) {
    state.set(new RuntimeSnapshot(
        pool.getActiveConnections(),
        pool.getIdleConnections(),
        pool.getThreadsAwaitingConnection()
    ));
}

void collect(ObservableLongMeasurement active,
             ObservableLongMeasurement idle,
             ObservableLongMeasurement pending) {
    RuntimeSnapshot current = state.get();
    active.record(current.active());
    idle.record(current.idle());
    pending.record(current.pending());
}
```

Callback đọc một reference duy nhất nên ba giá trị thuộc cùng snapshot. Việc refresh vẫn phải chạy ở nơi có timeout/error handling thích hợp.

## 21. Tránh deadlock và lock inversion

Deadlock có thể xảy ra nếu callback lấy lock A rồi gọi code chờ lock B, trong khi request thread giữ B và chờ A. Callback nên tránh gọi code có lock graph phức tạp.

Không nên:

- Gọi service/container API bên trong synchronized block.
- Lấy lock của connection pool rồi gọi database.
- Giữ lock trong khi tạo nhiều attributes hoặc serialize object.
- Gọi callback/collection lồng nhau từ bên trong callback.
- Chờ `Future.get()` hoặc `CompletableFuture.join()` không có timeout.

Thiết kế callback đọc atomic snapshot giúp giảm khả năng lock inversion. Nếu buộc phải dùng lock, critical section cần ngắn, không gọi external code và có test contention.

## 22. Tránh tạo callback và instrument trùng lặp

Một lỗi lifecycle là đăng ký observable instrument trong mỗi lần tạo request-scoped object hoặc mỗi lần refresh configuration. Điều đó có thể tạo nhiều callbacks cùng xuất một metric name, tăng CPU và gây dữ liệu khó hiểu.

Nên:

- Tạo Meter và instrument ở singleton/application lifecycle.
- Đăng ký callback một lần cho mỗi source/instrument.
- Reuse instrument từ bean dùng chung.
- Đóng handle khi bean dừng nếu API yêu cầu.
- Kiểm tra test context không tạo nhiều SDK/provider ngoài dự kiến.
- Không khởi tạo SDK provider riêng trong mỗi service class.

Nếu dùng Spring Boot starter hoặc Java agent đã cấu hình MeterProvider, inject OpenTelemetry/Meter từ provider đó thay vì tự tạo một provider khác không có cùng exporter/reader.

## 23. Khi nào nên dùng Collector receiver thay vì callback trong ứng dụng?

Không phải mọi số đo cần được tạo trong Java process:

| Nguồn số đo | Lựa chọn thường hợp lý |
|---|---|
| Request count, operation duration | Synchronous Counter/Histogram trong app |
| JVM live threads, heap usage | Java runtime metrics/agent hoặc observable callback nhẹ |
| HikariCP active/idle connections | Instrumentation/MXBean của pool hoặc cached observable gauge |
| Host CPU, filesystem, network | Collector hostmetrics receiver |
| Kubernetes pod/node metadata | Collector k8sattributes hoặc Kubernetes metrics integration |
| Database health/quota từ xa | Background poller/cache hoặc exporter chuyên dụng |
| Prometheus endpoint của dependency | Prometheus receiver nếu pull model phù hợp |

Chọn nơi thu thập gần nguồn và có ownership rõ ràng. Không tạo callback trong mọi ứng dụng để đọc lại cùng một số liệu host hoặc cluster đã có thể thu thập tập trung.

## 24. Đo chi phí callback và đồng bộ hóa

Đánh giá overhead bằng benchmark và load test đại diện. Các chỉ số hữu ích:

- Callback duration p50/p95/p99 và max.
- Tổng collection duration và thời gian export.
- Số callback errors/failures.
- Số collection bị trễ hoặc scrape timeout.
- CPU usage và CPU throttling.
- Allocation rate, GC frequency và pause time.
- Lock wait time/contended monitor nếu có.
- Request latency p50/p95/p99 trước và sau khi bật instrumentation.
- SDK export queue/drop và Collector receiver/exporter errors.

### 24.1. So sánh các phương án

Thiết kế benchmark theo từng biến thể:

1. Không có metric callback.
2. Callback đọc một atomic value.
3. Callback đọc JVM MXBean.
4. Callback lấy lock ngắn.
5. Callback gọi nguồn bên ngoài có latency mô phỏng.
6. Polling nền + immutable snapshot.

Giữ nguyên request load, collection interval, số instruments và attributes. Đo warm-up và nhiều lần chạy. Không so sánh kết quả từ hai môi trường có CPU quota hoặc JVM settings khác nhau.

JMH có thể giúp đo microbenchmark cho thao tác atomic/attributes, còn load test ứng dụng giúp thấy tác động tổng thể lên latency, GC và export pipeline. Không dùng microbenchmark đơn lẻ để kết luận hệ thống production sẽ có cùng overhead.

## 25. Checklist review callback

Trước khi merge instrumentation, review các câu hỏi:

1. Số liệu là event counter/histogram hay trạng thái hiện tại? Đã chọn đúng synchronous/observable instrument chưa?
2. Callback có chạy nhanh và bounded không?
3. Callback có database/network/file/Kubernetes I/O không?
4. Có chờ lock, future hoặc semaphore không?
5. State có thread-safe và snapshot có nhất quán đủ dùng không?
6. Callback có tạo object/attributes/strings lớn ở mỗi collection không?
7. Attribute dimensions có cardinality giới hạn không?
8. Collection interval có phù hợp với độ mới cần thiết không?
9. Polling task có timeout, error handling và snapshot age không?
10. Callback và scheduler có cleanup khi Spring context dừng không?
11. Có metric/runtime agent nào đã cung cấp cùng số đo chưa?
12. Đã đo tác động lên request latency, CPU, memory, GC và export chưa?

## 26. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Scrape/metric export chậm | Callback block hoặc truy cập nguồn từ xa | Chuyển I/O sang poller nền và callback đọc snapshot |
| Request latency tăng khi bật metrics | Synchronous recording tạo attributes hoặc lock contention | Reuse instruments/attributes, rút ngắn critical section |
| CPU/GC tăng theo collection | Callback allocation nhiều hoặc interval quá ngắn | Giảm allocation, tăng interval và đo lại |
| Metric gauge không cập nhật | Callback không được đăng ký hoặc reader không collect instrument | Kiểm tra MeterProvider, reader và lifecycle |
| Giá trị metric cũ | Poller lỗi nhưng snapshot cuối vẫn được xuất | Thêm snapshot age và refresh error metric |
| Gauge đột ngột về zero | Lỗi nguồn bị chuyển thành sentinel 0 | Phân biệt zero thật với unavailable/stale state |
| Deadlock hoặc thread blocked | Callback và request thread tranh lock theo thứ tự khác nhau | Dùng snapshot/atomic và loại external call khỏi lock |
| Số liệu trùng | Callback/instrument được đăng ký nhiều lần hoặc provider bị tạo trùng | Quản lý lifecycle singleton và đóng handle |
| Cardinality tăng | Callback record theo từng ID động | Giới hạn dimensions và nhóm giá trị |
| Nguồn DB bị quá tải khi scrape | Mỗi callback chạy query | Dùng pool snapshot/background polling hoặc exporter chuyên dụng |

## 27. Quy trình triển khai

1. Xác định semantics của từng số đo: sự kiện hay trạng thái.
2. Dùng synchronous counter/histogram cho event trên request path với attributes ổn định.
3. Dùng observable instrument cho trạng thái có thể đọc nhanh tại collection.
4. Giữ callback ngắn, không block và không gọi nguồn từ xa.
5. Với nguồn đắt tiền, poll nền có timeout rồi publish immutable snapshot.
6. Chọn `AtomicLong`, `LongAdder`, `AtomicReference` hoặc lock theo consistency/concurrency requirement.
7. Giới hạn cardinality và allocation trong callback.
8. Chọn collection interval theo freshness và overhead.
9. Quản lý lifecycle callback, scheduler và MeterProvider.
10. Đo callback/collection duration, CPU, allocation, GC, lock contention và request latency.
11. Kiểm tra duplicate metrics và xem agent/runtime receiver đã cung cấp số liệu chưa.
12. Kiểm thử dưới tải bình thường, peak và khi nguồn số đo bị chậm/lỗi.

## 28. Những điểm cần ghi nhớ

- Synchronous instruments ghi ngay trên đường nghiệp vụ; asynchronous callbacks chạy khi reader collection.
- Callback không chạy theo từng request nhưng có thể làm chậm cả lần collection/export nếu bị block.
- Không thực hiện database, network, filesystem hoặc Kubernetes API calls trong callback.
- Đọc JVM snapshot rẻ; tránh scan thread, stack trace hoặc full GC trong collection path.
- Với nguồn đắt tiền, dùng background polling và publish snapshot qua `AtomicReference`.
- `AtomicLong` phù hợp một giá trị; `LongAdder` tối ưu nhiều writer với snapshot gần đúng; immutable snapshot giúp đọc nhiều trường nhất quán.
- Không giữ lock lâu hoặc gọi external code trong critical section.
- Tạo instrument/callback một lần và cleanup theo lifecycle ứng dụng.
- Attributes phải ổn định, cardinality thấp và hạn chế allocation.
- Collection interval ngắn tăng freshness nhưng cũng tăng callback, encoding và export work.
- Theo dõi snapshot age để không nhầm dữ liệu cũ với trạng thái hiện tại.
- Đo callback duration, collection delay, CPU, GC, lock contention và request latency trước khi kết luận overhead.
