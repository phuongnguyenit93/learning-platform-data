# Giới hạn tốc độ và dung lượng khi nạp trước

## 1. Nạp trước giúp nhanh hơn, nhưng cũng có thể khiến hệ thống quá tải

Trong chương **Làm mới dữ liệu** của module **DATA_CACHING**, mục tiêu của cache là giảm độ trễ và tải nguồn dữ liệu **mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Một cách cải thiện độ trễ là **nạp trước (preloading, prewarming/cache warming)**: chuẩn bị những entry có khả năng được truy cập trước khi người dùng gửi request tương ứng.

Giả sử dịch vụ có 300.000 sản phẩm, trong đó 5.000 sản phẩm bán chạy thường xuyên xuất hiện trên trang chủ. Sau khi một instance Spring Boot khởi động lại, Caffeine L1 trống; nếu Redis L2 cũng đang lạnh, các request đầu tiên sẽ cùng phải truy vấn database. Preload có chọn lọc có thể làm nóng những entry quan trọng trước giờ cao điểm.

Nhưng một tác vụ preload **không giới hạn** lại tạo vấn đề khác:

~~~text
16:00:00  Triển khai 4 instance mới cùng lúc.
16:00:01  Mỗi instance cố preload 50.000 sản phẩm.
16:00:02  Các worker đồng loạt query DB, ghi Redis và Caffeine.
16:00:03  Connection pool bị chiếm, Redis memory tăng nhanh.
16:00:04  Request người dùng phải chờ DB, p99 tăng hoặc timeout.
~~~

Preload đã trở thành một **nguồn tải cạnh tranh với traffic thực**, thậm chí có thể gây hiệu ứng tương tự cache stampede. Vì vậy, câu hỏi của bài không phải “nạp trước càng nhiều càng tốt” mà là:

> Nạp **key nào, nhanh đến mức nào, bao nhiêu tác vụ cùng lúc, tối đa bao nhiêu byte**, và khi nào phải giảm tốc hoặc dừng?

Sau bài học, bạn cần thiết kế được quy trình preload có ngân sách tốc độ, concurrency, hàng đợi và bộ nhớ; phân biệt hạn mức một JVM với toàn cụm; thực hành trên **Caffeine, Redis và Spring Cache**; và đo được liệu việc nạp trước có thực sự giảm API p95/p99 mà không làm tăng DB QPS hoặc eviction quá mức.

## 2. Phân biệt preloading, prefetch, refresh và cache-aside

Các khái niệm liên quan nhưng không hoàn toàn giống nhau:

| Hoạt động | Tác nhân kích hoạt | Ví dụ | Điều cần giới hạn |
| --- | --- | --- | --- |
| **Cache-aside khi miss** | Request cần dữ liệu nhưng cache không có | GET product 42 bị miss | Số loader đồng thời, DB QPS |
| **Preloading / warming** | Đợt khởi động, deploy hoặc kế hoạch có sẵn | Nạp 5.000 sản phẩm hot trước giờ mở bán | QPS preload, concurrency, RAM/Redis |
| **Prefetch** | Dự đoán request sẽ đến tiếp | Người dùng mở trang 1, nạp nhẹ trang 2 | Độ chính xác dự đoán, lãng phí nếu không dùng |
| **Refresh** | Entry hiện có gần hết hạn hoặc đến lịch | Nạp lại product 42 trước khi TTL hết | Tốc độ refresh, stale window, version |
| **Invalidation** | Dữ liệu nguồn thay đổi | Commit sửa giá rồi làm mất hiệu lực key liên quan | Phạm vi xóa, lan truyền sự kiện |

Trong bài này, **nạp trước** bao gồm cả warming theo danh sách key được dự đoán và prefetch có giới hạn. Nó không có nghĩa cần tải toàn bộ bảng vào cache. **Warm cache** là trạng thái có các key hữu ích, không phải một mục tiêu tự thân; một cache có 100% RAM được sử dụng nhưng phần lớn chứa key ít được đọc lại là dấu hiệu chọn tập preload kém.

### 2.1. Nạp trước không thay thế kiểm tra tính đúng đắn

Một entry được preload vẫn phải có:

- Cache key đủ thông tin để không lẫn tenant, locale, quyền xem hoặc biến thể khác.
- Value đến từ nguồn đủ mới và không vượt chính sách stale.
- TTL/expiration, eviction và invalidation theo đúng yêu cầu dữ liệu.
- Cơ chế bảo vệ khi cập nhật xảy ra **trong lúc tác vụ preload đang tải**.

Preload là tối ưu hóa hiệu năng, **không phải cơ chế phân quyền**. Không dùng một worker có quyền cao tải dữ liệu nhạy cảm rồi đưa vào cache chung cho các request không có quyền.

## 3. Bốn ngân sách cần quản lý độc lập

Không thể giới hạn preload bằng một tham số “số luồng” duy nhất. Bốn ngân sách thường cần được xác định riêng:

| Ngân sách | Ý nghĩa | Ví dụ giới hạn thử nghiệm |
| --- | --- | --- |
| **Rate budget** | Số key hoặc thao tác nạp được bắt đầu trên một giây | Tối đa 20 tác vụ tải sản phẩm/giây |
| **Concurrency budget** | Số tác vụ cùng đang chạy hoặc đang chờ tài nguyên nguồn | Tối đa 4 tác vụ đang thực thi |
| **Queue/backlog budget** | Số candidate được phép chờ preload | Tối đa 500 key trong bộ nhớ |
| **Memory/admission budget** | Dung lượng hoặc số entry được phép chiếm | Tối đa 64 MiB payload ước lượng cho tập warm |

Các con số chỉ là **ví dụ thiết kế**, không phải mặc định của Spring Cache, Redis hay Caffeine.

**Rate và concurrency không thay thế nhau.** Với tốc độ khởi chạy 20 tác vụ/giây và độ trễ trung bình 150 ms, số tác vụ đang chạy theo xấp xỉ Little's Law là:

~~~text
L ≈ λ × W
  ≈ 20 tác vụ/giây × 0,15 giây
  ≈ 3 tác vụ đồng thời trung bình
~~~

Giới hạn concurrency 4 có thể gần đủ cho ví dụ này, nhưng cần đo phân bố độ trễ thực tế, burst và p95/p99. Nếu DB chậm thành 500 ms, bốn slot thực thi không thể duy trì 20 tác vụ/giây một cách ổn định; hệ thống phải **giảm tốc** thay vì dồn việc vào hàng đợi vô hạn.

### 3.1. Hạn mức không được tính trên traffic preload một cách cô lập

Giả sử DB xử lý được 200 truy vấn/giây trong điều kiện hiện tại, request người dùng đã dùng 150 và cần headroom cho spike. Không nên dành toàn bộ 50 truy vấn/giây còn lại cho preload: còn tác vụ ghi, backup, query phức tạp và sai số đo. Hạn mức preload phải dựa trên **phần capacity còn an toàn sau khi ưu tiên traffic nghiệp vụ**.

Nếu cùng một product được tải qua nhiều query/joins, “20 key/giây” không nhất thiết tương đương “20 DB queries/giây”. Đo **DB reads, thời gian query, pool saturation và CPU/IO**, không chỉ số key đã xử lý.

### 3.2. Ưu tiên traffic người dùng

Một nguyên tắc hữu ích:

~~~text
Nếu p95/p99 API hoặc DB pool saturation vượt ngưỡng cảnh báo:
    giảm tốc preload hoặc tạm dừng
Nếu nguồn khỏe trở lại trong một khoảng thời gian:
    tăng tốc từ từ tới giới hạn đã cấu hình
~~~

Đây là **backpressure**, không phải một vòng lặp luôn chạy đúng tốc độ định sẵn. Một preload thành công phải **nhường tài nguyên** khi nguồn nóng lên; không được làm request người dùng thất bại để đạt chỉ tiêu “đã warm đủ 50.000 key”.

## 4. Chọn đúng tập key trước khi tối ưu tốc độ

Không phải key nào có trong database cũng đáng preload. Nếu chọn sai, preload làm tăng DB QPS và memory nhưng hit rate không cải thiện.

Một tập candidate có thể được tạo từ:

1. **Hot keys gần đây:** key có truy cập lặp lại trong cửa sổ 5–30 phút, tùy workload.
2. **Danh sách sự kiện sắp diễn ra:** sản phẩm mở bán, chương trình khuyến mại hoặc danh mục được đưa lên trang chủ.
3. **Dữ liệu có miss đắt:** kết quả tổng hợp hợp lệ, query nguồn tốn CPU/IO, key thường được tái sử dụng.
4. **Dữ liệu có số biến thể hữu hạn:** tenant/locale/view thực sự cần thiết; tránh nạp mọi tổ hợp không được sử dụng.
5. **Dữ liệu phục vụ nhiều request:** một cache entry tốt có thể tránh nhiều lần đọc nguồn.

Một heuristic ưu tiên tham khảo:

~~~text
priority(key)
    = recent_request_rate(key)
      × expected_miss_cost_ms(key)
      × probability_of_reuse(key)
      / max(estimated_weight_bytes(key), minimum_weight)
~~~

Đây là **điểm xếp hạng ước lượng**, không phải công thức tối ưu phổ quát. Không tính được probability chính xác thì có thể bắt đầu bằng `recent_request_rate × miss_cost` và loại key có payload quá lớn. Giữ thời gian quan sát đủ ngắn để các key từng hot nhưng nay nguội tự rơi khỏi danh sách.

### 4.1. Bảo đảm công bằng giữa tenant và loại cache

Giả sử tenant A có 90% traffic, nhưng tenant B có các API quan trọng yêu cầu cold-start thấp. Nếu chỉ lấy top key toàn hệ thống, preload của A có thể chiếm mọi slot và RAM.

Cân nhắc **quota theo tenant/cache group**, ví dụ mỗi tenant có mức tối thiểu hợp lý, sau đó phân phối phần ngân sách dư theo nhu cầu. Tránh một nhóm danh sách có hàng nghìn biến thể page/sort/locale lấn hết ngân sách dành cho key detail phổ biến.

Khi phát sinh dữ liệu riêng theo người dùng, phải xác định rõ nó có được phép preload trong cache dùng chung không. Với dữ liệu nhạy cảm, thường nên tránh prewarm rộng và giữ kiểm soát quyền trên đường đọc thực tế.

### 4.2. Không preload mọi trang phân trang

Với `GET /products?page=N`, trang 0 và 1 thường được truy cập nhiều hơn các trang sâu; preload mọi page đến hàng chục nghìn có thể gây lãng phí.

Nên đặt giới hạn:

~~~text
maxPagesPerQuery = 3
maxLocalesPerResource = số locale thực sự được dùng lại
maxKeysPerTenant = quota đã đo
maxWarmupCandidates = 5.000
~~~

Đây là ví dụ chính sách; tham số thực cần dựa trên request trace. Quan trọng là biết **vì sao một key được chọn** và khi nào key đó không còn đủ điều kiện.

## 5. Giới hạn rate: token bucket, pacing và burst

### 5.1. Token bucket hoạt động thế nào?

Token bucket có hai tham số:

- `R`: tốc độ cấp token, ví dụ 20 token/giây.
- `B`: số token tối đa giữ được, ví dụ 10 token; đây là **burst budget**.

Mỗi tác vụ preload cần một token trước khi bắt đầu. Nếu không có token, worker phải chờ, bỏ qua hoặc dời tác vụ theo chính sách.

~~~mermaid
flowchart LR
    S[Danh sách candidate] --> T{Rate limiter còn token?}
    T -- Không --> W[Chờ / hoãn / bỏ qua]
    T -- Có --> C{Còn slot concurrency?}
    C -- Không --> W
    C -- Có --> L[Tải dữ liệu nguồn]
    L --> V[Kiểm tra version và ngân sách]
    V --> P[Populate cache nếu hợp lệ]
~~~

Token bucket **không** giới hạn số task cùng chạy nếu chúng mất nhiều giây; phải kết hợp concurrency limiter. Ngược lại, semaphore chỉ giới hạn số tác vụ đang chạy, không ngăn các tác vụ cực nhanh bắt đầu với QPS quá cao.

### 5.2. Pacing cố định cho một batch

Nếu mục tiêu là 20 tác vụ/giây trên một worker đơn giản, có thể **khởi chạy cách nhau tối thiểu 50 ms**. Cách này không cho burst lớn như token bucket, nhưng dễ kiểm soát đối với preload chạy theo batch. Lựa chọn rate limiter production cần xét fairness, cancellation, timeout và phân tán.

Đặc biệt, rate limit áp dụng cho **tác vụ nạp thật**, không chỉ số lần kiểm tra cache. Nếu preload worker bỏ qua một key đã tồn tại và còn hiệu lực, không nên đếm nó như một lượt DB load. Khi nguồn có query rất nặng, cân nhắc token có **trọng số** theo chi phí dự kiến thay vì mỗi key bằng một token.

### 5.3. Giới hạn theo instance hay toàn cụm?

Một giới hạn **20 tác vụ/giây trên mỗi JVM** sẽ cho tổng lý thuyết gần **80 tác vụ/giây** nếu bốn JVM đồng thời warm cache, chưa tính dao động. Cách này không phù hợp khi DB chỉ cho phép 20 preload/giây **toàn cụm**.

Các cách kiểm soát toàn cụm:

- **Một coordinator/leader duy nhất:** chỉ một worker được phép preload Redis L2; các JVM khác không nhân bản nhiệm vụ.
- **Distributed rate limiter:** token bucket hoặc cửa sổ quota được cập nhật nguyên tử tại nơi dùng chung; cần chính sách khi Redis không sẵn sàng.
- **Chia quota tĩnh hoặc động:** tổng quota per-instance không vượt ngân sách toàn cụm, có cơ chế xử lý tăng/giảm instance.
- **Queue với số consumer hữu hạn:** phân phối key cho các worker, deduplicate theo key và kiểm soát tổng rate/concurrency.

Nếu chọn Redis để điều phối token, chú ý rằng Redis cũng là nơi nhận ghi cache; workload limiter không được khiến Redis nghẽn. Không nhầm `maxmemory-policy` với một distributed rate limiter — chúng giải quyết hai vấn đề khác nhau.

## 6. Giới hạn đồng thời và hàng đợi: không tạo backlog vô hạn

Một pattern xấu:

~~~java
for (WarmKey key : millionsOfKeys) {
    executor.submit(() -> loadAndPopulate(key));
}
~~~

Nếu executor sử dụng queue không giới hạn, hàng triệu task có thể chiếm heap. Đặt số thread thấp **chưa đủ** khi producer vẫn submit vô hạn.

### 6.1. Mẫu Java dùng pacing + semaphore

Đây là **một worker prewarming theo batch trong một JVM**, minh họa hai ranh giới: tối đa 20 lần khởi chạy mỗi giây và tối đa 4 tác vụ đã được nhận nhưng chưa kết thúc. Các import và bean khởi tạo được lược bỏ.

~~~java
public final class WarmupRunner implements AutoCloseable {
    private final WarmupLoadPort loader;
    private final ExecutorService pool = Executors.newFixedThreadPool(4);
    private final Semaphore inFlight = new Semaphore(4);

    public WarmupRunner(WarmupLoadPort loader) {
        this.loader = loader;
    }

    public void run(List<WarmKey> candidates) throws InterruptedException {
        long intervalNanos = TimeUnit.MILLISECONDS.toNanos(50); // 20/s
        long nextStart = System.nanoTime();

        for (WarmKey key : candidates) {
            // Không chờ vô hạn khi nguồn đang chậm.
            if (!inFlight.tryAcquire(200, TimeUnit.MILLISECONDS)) {
                recordDeferred(key);
                continue;
            }

            long waitNanos = nextStart - System.nanoTime();
            if (waitNanos > 0) {
                TimeUnit.NANOSECONDS.sleep(waitNanos);
            }
            nextStart = Math.max(
                nextStart, System.nanoTime()) + intervalNanos;

            try {
                pool.execute(() -> {
                    try {
                        loader.loadAndPublishIfCurrent(key);
                    } catch (Exception error) {
                        recordFailed(key, error);
                    } finally {
                        inFlight.release();
                    }
                });
            } catch (RejectedExecutionException error) {
                inFlight.release();
                recordDeferred(key);
            }
        }
    }

    @Override
    public void close() {
        pool.shutdown();
    }

    private void recordDeferred(WarmKey key) { /* metric/log */ }
    private void recordFailed(WarmKey key, Exception error) { /* metric */ }
}
~~~

Giải thích phạm vi:

- `WarmupLoadPort.loadAndPublishIfCurrent` là **giao diện do ứng dụng định nghĩa**, phải xác minh entry hợp lệ, revision/generation và điều kiện admission trước khi ghi cache. Đoạn code không tự thực hiện các phần đó.
- `candidates` phải có **giới hạn kích thước trước khi truyền vào**. Nếu cần duyệt hàng triệu ID, dùng phân trang/keyset/cursor và queue có sức chứa hữu hạn, không cấp phát một `List` khổng lồ.
- Semaphore giới hạn **cả task đang chạy và đã được submit** vì chỉ release sau khi tác vụ kết thúc. Hệ thống production cần xử lý thêm cancellation, shutdown, interrupted thread, lỗi metrics và vòng đời pool; không chạy runner này trong servlet request.
- Pacing là **theo JVM**, không phải QPS toàn cụm. Nếu cần phối hợp nhiều instance, đặt thêm coordinator/distributed limiter phía trước.
- `close()` yêu cầu hệ thống quản lý vòng đời worker và chờ/huỷ tác vụ theo chính sách; không được tắt pool lúc batch còn hoạt động mà không xác định hành vi cần thiết.

Đoạn mã khởi tạo `newFixedThreadPool(4)` thường dùng queue bên trong không giới hạn, nhưng ở đây số task được nhận vào pool **đã bị semaphore chặn ở mức 4**. Nếu bỏ `inFlight.acquire` hoặc submit từ nhiều đường khác, bảo đảm này không còn đúng.

### 6.2. Queue và chính sách khi đầy

Một preload job cần biết làm gì nếu queue đã đầy:

| Phương án | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Hoãn lại** | Key vẫn có khả năng được dùng sau đó | Backlog tăng và key trở nên không còn hot |
| **Bỏ qua** | Preload chỉ là tối ưu hóa, request thực vẫn có cache-aside | Một số key cold đến lúc được truy cập |
| **Thay candidate ưu tiên thấp** | Nguồn hot key được cập nhật liên tục | Cần priority queue có giới hạn, không gây starvation |
| **Dừng batch** | SLO request thực đang xấu | Chưa warm hết key nhưng bảo vệ hệ thống |

Không nên retry một key thất bại **ngay lập tức vô hạn**. Cần backoff, jitter, giới hạn số lần thử và dead-letter/observability nếu việc nạp có giá trị nghiệp vụ cần theo dõi.

## 7. Giới hạn dung lượng: số entry khác byte RAM

Một preload “chỉ 10.000 key” có thể vẫn quá lớn nếu mỗi value chứa nhiều dữ liệu.

### 7.1. Ước lượng sơ bộ

Giả sử mỗi entry có key + value được serialize trung bình **2 KiB**, và preload 5.000 entry:

~~~text
5.000 × 2 KiB = 10.000 KiB ≈ 9,77 MiB payload thô
~~~

Đây **không phải** dung lượng heap hoặc Redis thực tế. Còn có object headers, tham chiếu, map entries, allocator/fragmentation, TTL metadata, serializer, GC và replication. Với ba JVM, Caffeine L1 là **ba bộ nhớ độc lập**; nếu cùng nạp 5.000 key ở mỗi JVM thì bộ nhớ tổng của L1 có thể lớn gần ba lần so với một JVM, tùy tập key thực tế.

Tổng RAM budget cần xét:

~~~text
memory_for_cache
    <= memory_available
       - runtime_and_application_headroom
       - GC / allocator / buffer headroom
       - other_workloads
~~~

Không dùng hết heap chỉ vì cache có thể làm tăng hit rate. Giá trị vài MB có thể làm tăng GC và p99 dù số key không lớn.

### 7.2. Caffeine: maximumSize hoặc maximumWeight

Caffeine cho phép giới hạn **số entry** bằng `maximumSize`:

~~~java
Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(3))
    .recordStats();
~~~

Khi kích thước value chênh lệch lớn, có thể dùng `maximumWeight` và `weigher`:

~~~java
Caffeine<ProductKey, ProductView> builder =
    Caffeine.<ProductKey, ProductView>newBuilder()
        .maximumWeight(64L * 1024 * 1024)  // budget trọng số ≈ 64 MiB
        .weigher((key, value) -> estimateWeightBytes(key, value))
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats();
~~~

`estimateWeightBytes` là hàm do ứng dụng định nghĩa, trả về `int` không âm, ước lượng chi phí của key/value; cần xử lý value lớn hơn `Integer.MAX_VALUE` theo chính sách (ví dụ không admission), tránh overflow. `maximumWeight` kiểm soát **trọng số ước lượng**, không trực tiếp đo byte heap chính xác. Trọng số thường được tính khi entry được thêm/thay thế, không tự cập nhật nếu bạn mutate object đang lưu.

**Không cấu hình `maximumSize` và `maximumWeight` đồng thời** trên cùng Caffeine builder: đây là hai lựa chọn thay thế để giới hạn dung lượng.

### 7.3. Budget preload nhỏ hơn budget toàn cache

`maximumSize(10_000)` hoặc `maximumWeight(64 MiB)` chỉ bảo vệ tổng cache ở mức cấu hình; nó **không phân biệt entry được nạp do request thật hay preload**. Một batch preload có thể đẩy những entry đang hot ra khỏi Caffeine, khiến người dùng miss nhiều hơn.

Vì vậy, ngoài giới hạn chính của cache cần một **admission budget riêng cho preload**:

- Chỉ preload nếu entry thuộc tập candidate có ưu tiên cao.
- Giới hạn số entry/byte **mới được thêm** trong một batch.
- Khi eviction tăng nhanh hoặc hit rate người dùng giảm, giảm/dừng nạp.
- Không ghi các payload vượt ngưỡng kích thước cho phép, kể cả khi `maximumSize` còn chỗ.
- Có thể dùng vùng cache riêng với quota nếu warmup và request phải có ngân sách tách biệt; cần cân nhắc khả năng chia sẻ hit.

Một entry được preload sẽ không còn được phân biệt “entry preload” sau khi nó trở thành hit thực, trừ khi hệ thống lưu metadata theo chính sách. Đừng thiết kế đo lường chỉ dựa vào nguồn gốc entry mà không có khả năng kiểm chứng.

## 8. Redis: giới hạn RAM và chính sách eviction không thay thế admission

Redis là cache dùng chung giữa các instance, thường chịu giới hạn `maxmemory` và chính sách `maxmemory-policy`. Ví dụ trong môi trường **thử nghiệm riêng cho cache**:

~~~conf
maxmemory 256mb
maxmemory-policy allkeys-lru
~~~

Khi Redis thiếu bộ nhớ, policy `allkeys-lru` có thể đẩy ra các key lâu không được truy cập; đây là **LRU xấp xỉ**, không phải lựa chọn LRU tuyệt đối. `allkeys-lfu` cân nhắc tần suất dùng; `volatile-lru` chỉ xem các key có expiration; `noeviction` có thể làm lệnh ghi cần bộ nhớ mới thất bại khi đạt giới hạn.

Hệ quả với preload:

1. **Preload không bị miễn eviction.** Key vừa warm có thể nhanh chóng bị loại nếu Redis đang chịu áp lực bộ nhớ.
2. **Preload có thể gây eviction key quan trọng** của workload khác dùng chung Redis. Vì vậy, giới hạn `maxmemory` không đồng nghĩa đã bảo vệ hit rate của user.
3. Khi gần `maxmemory`, cần dùng ngưỡng **soft budget** thấp hơn hard cap để còn headroom cho request thật, metadata, replication/AOF buffer và hoạt động của Redis.
4. Với Redis đa ứng dụng, `evicted_keys` là metric **cấp instance**. Cần đo ứng dụng riêng nếu muốn biết preload nào làm mất entry của dịch vụ.

Một số lệnh giúp khảo sát:

~~~text
INFO memory
INFO stats
CONFIG GET maxmemory maxmemory-policy
MEMORY USAGE product-summary::t17:42
~~~

`MEMORY USAGE` ước lượng memory của một key cụ thể trong Redis, không phải phép đo mỗi entry phải gọi ở mọi request; dùng sampling có giới hạn. `used_memory` không đồng nghĩa với RSS thực, nên quan sát thêm fragmentation và headroom của node.

### 8.1. Không dùng scan toàn Redis làm danh sách warm mặc định

`KEYS *` trên Redis lớn có thể gây block đáng kể; `SCAN` hỗ trợ duyệt tăng dần nhưng vẫn tốn CPU và không cung cấp snapshot nguyên tử. Nếu cần tạo danh sách prewarm, tốt hơn là lấy **hot keys từ telemetry/nhật ký truy cập đã tổng hợp** hoặc danh mục nghiệp vụ có giới hạn, thay vì quét toàn Redis hoặc DB mỗi lần deploy.

Nếu phải đọc từ DB, dùng **keyset pagination** trên cột ID/index ổn định và batch size giới hạn; tránh một câu `SELECT *` tải toàn bộ hàng trăm nghìn value vào RAM của preloader.

## 9. Preload trong Spring Cache: đường nạp phải đúng ngữ nghĩa key

Spring Cache cung cấp `@Cacheable`, `@CachePut` và `@CacheEvict` để kết hợp cache với service method. Nhưng nó **không tự quyết định** candidate, tốc độ warm, memory budget hay quota theo tenant.

Ví dụ query cache:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSummary getSummary(String tenantId, long productId) {
        return repository.findSummary(tenantId, productId);
    }
}
~~~

Có hai cách warm cơ bản:

1. **Gọi đường đọc qua Spring bean/proxy** để đi qua cùng cache key/serializer/TTL, nếu đảm bảo kiểm tra quyền và dữ liệu nguồn thích hợp.
2. **Nạp riêng và put có kiểm soát** thông qua `CacheManager`/adapter, khi cần generation guard, admission budget hoặc preload không nằm trong đường request thật.

Cách 1 đơn giản hơn nhưng dễ vấp **self-invocation**: gọi method `@Cacheable` từ chính bean chứa method đó có thể bỏ qua interceptor trong Spring proxy mode. Nó cũng có thể lãng phí DB load nếu worker không kiểm tra được budget trước khi gọi.

Cách 2 cần tạo key **giống hệt đường đọc**. Ví dụ `@Cacheable(key = "#p0 + ':' + #p1")` cho `t17` và `42` tạo phần key `t17:42`. Khi dùng Redis, `RedisCacheManager` có thể tự thêm prefix theo cache name; không tự ghép prefix hai lần hoặc tạo key cache khác giữa đường đọc và preload.

**Không bypass phân quyền:** với value riêng theo tenant hoặc user, context của worker phải là context được server xác thực và được phép chia sẻ; cache hit vẫn cần đi qua kiểm tra quyền cần thiết. Không preload dữ liệu cá nhân vào cache vùng công khai.

### 9.1. Cấu trúc service gợi ý

~~~text
WarmupCandidateSource
    -> chọn top key, áp quota tenant, giới hạn số candidate
    -> WarmupRateLimiter (toàn cụm nếu cần)
    -> WarmupConcurrencyLimiter + bounded queue
    -> ProductCacheWarmupService
         -> kiểm tra entry có cần nạp không
         -> đọc nguồn đủ mới
         -> kiểm tra revision/generation
         -> admission/memory budget
         -> CacheManager hoặc Redis/Caffeine adapter
    -> metrics + checkpoint
~~~

Không để preloader **gọi trực tiếp endpoint HTTP công khai hàng loạt** nếu việc đó vượt rate limits hoặc tạo side effect không cần thiết. Thường dễ kiểm soát hơn khi gọi application service được thiết kế cho warmup và quan sát query nguồn.

## 10. Nhiều instance: tránh nhân preload sau một đợt deploy

### 10.1. Redis L2 nên warm ở phạm vi nào?

Nếu bốn JVM cùng thấy Redis L2 trống và mỗi JVM preload 5.000 key giống nhau, database có thể bị đọc cùng bộ dữ liệu bốn lần. Một cách tiếp cận là **chỉ một coordinator warm L2 dùng chung**, còn Caffeine L1 trên mỗi JVM chỉ warm một tập rất nhỏ dựa trên nhu cầu local hoặc đọc từ L2 đã có.

~~~mermaid
flowchart TD
    A[Deploy 4 JVM] --> K[Coordinator / distributed ownership]
    K --> B[Bounded queue: top keys]
    B --> R[Global rate + concurrency budget]
    R --> DB[DB nguồn]
    DB --> L2[Redis L2 được warm đúng key]
    L2 --> L1A[Caffeine L1 JVM A theo nhu cầu]
    L2 --> L1B[Caffeine L1 JVM B theo nhu cầu]
    L2 --> L1C[Caffeine L1 JVM C theo nhu cầu]
~~~

Nếu Redis đã chứa key đủ mới, **không cần** đọc DB để preload lại Redis. Tuy nhiên, kiểm tra tồn tại rồi put không nguyên tử có thể race với invalidation; đường publish phải bảo vệ revision/generation khi dữ liệu có thể đổi.

### 10.2. Leader/lease và giới hạn toàn cụm

Một worker có thể thử chiếm quyền chạy job:

~~~text
SET cache:warmup:leader <unique-owner-token> NX PX <lease-ms>
~~~

Khi release, chỉ xóa khóa nếu token vẫn khớp; không `DEL` vô điều kiện sau khi lease có thể đã hết và worker khác đã nhận quyền. Với job chạy dài, cần heartbeat/renew lease đáng tin cậy và **fencing** hoặc kiểm tra phiên bản khi ghi. Lease chỉ ngăn nạp trùng trong điều kiện bình thường, không bảo đảm một worker đã mất quyền không thể tiếp tục ghi sau khi tỉnh lại.

Một số tình huống:

| Sự kiện | Cách xử lý |
| --- | --- |
| Hai JVM khởi động cùng lúc | Một coordinator nhận batch; các JVM còn lại không khởi chạy lại cùng batch |
| Leader chết giữa batch | Lease hết hạn; coordinator khác tiếp tục từ checkpoint an toàn |
| Leader cũ tỉnh lại sau khi hết lease | Fencing/revision guard từ chối publish không còn hợp lệ |
| Redis timeout | Không giả định đã giành lock hoặc đã ghi cache; chọn chính sách an toàn |
| Thêm/bớt instance | Global rate giữ ổn định, không nhân theo số node |
| Tăng traffic người dùng | Coordinator hạ rate hoặc dừng job để trả nguồn lực |

Nếu nguồn dữ liệu nằm ở nhiều shard, rate/concurrency budget có thể cần **theo shard** để không dồn toàn bộ tác vụ về một node DB.

## 11. Tính đúng đắn khi đang preload: commit, invalidation và stale-fill

Một loader preload có thể bắt đầu trước khi writer cập nhật DB và hoàn tất **sau** khi cache đã bị invalidated:

~~~text
Preloader: đọc Product 42 rev10 từ DB, chưa put.
Writer: COMMIT Product 42 rev11.
Writer: evict hoặc tăng generation của Product 42.
Preloader: hoàn tất và muốn put rev10 vào cache.
~~~

Đây là **stale-fill race**. Giới hạn tốc độ nạp không tự giải quyết lỗi này.

Một phương án:

1. Khi bắt đầu load, worker lấy **cache generation** hoặc version dự kiến.
2. Writer chỉ tăng generation/invalidate **sau DB commit thành công**.
3. Khi publish value, worker dùng **atomic guarded put**: chỉ ghi nếu generation chưa đổi và `loadedRevision` không thấp hơn `requiredRevision` nếu có.
4. Nếu bị từ chối, bỏ kết quả và có thể retry **có giới hạn** nếu key vẫn đủ ưu tiên. Không tăng TTL cho bản cũ.
5. Nếu nguồn là DB replica đang lag, phải đọc primary hoặc kiểm tra revision khi populate.

Với Redis có thể dùng Lua script/compare-and-set phù hợp để gộp check + put nguyên tử; với Caffeine L1, dùng coordinator/lock hoặc cách versioned key phù hợp. **Kiểm tra epoch bằng GET rồi SET rời rạc có race** nếu không có ranh giới nguyên tử.

Nếu dùng L1 Caffeine + L2 Redis, xóa Redis **không tự xóa** Caffeine đang giữ bản cũ ở JVM khác. TTL L1 ngắn, broadcast invalidation, revision check hoặc bỏ L1 cho dữ liệu quan trọng là các lựa chọn cần đánh giá.

### 11.1. Khi event invalidation đến trễ hoặc mất

Nếu process writer crash sau DB commit nhưng trước khi gửi event, preloader vẫn có thể đưa bản cũ vào cache. Với yêu cầu bền vững, cân nhắc **transactional outbox** lưu event trong cùng DB transaction, relay có retry và consumer idempotent. Redis Pub/Sub một mình không phát lại event cho subscriber offline.

Preloading phải biết khi nào **không nên phục vụ stale**: giá chốt giao dịch, tồn kho chính thức hoặc quyền truy cập được kiểm tra bằng nguồn tin cậy khi quyết định nghiệp vụ. Một batch warm không phải lý do hợp lệ để bỏ qua cam kết freshness.

## 12. Khi nào nên dừng, hoãn hoặc bỏ qua preload?

Một thiết kế đúng phải có cơ chế **backpressure** và **circuit breaker** theo nghĩa vận hành, không chỉ một vòng lặp chạy đến hết key.

| Dấu hiệu | Hành động phù hợp | Lý do |
| --- | --- | --- |
| DB connection pool gần bão hòa | Hạ rate, giảm concurrency hoặc dừng | Request người dùng được ưu tiên |
| API p99 tăng rõ sau khi warmup bắt đầu | Tạm dừng và điều tra | Preload có thể tạo contention |
| Redis used memory chạm ngưỡng mềm | Dừng ghi preload mới | Tránh eviction hot entry và tăng RSS |
| `evicted_keys` tăng mạnh | Giảm preload và xem lại admission | Đang đẩy key hữu ích ra khỏi Redis |
| Tỉ lệ preload được dùng lại rất thấp | Thu hẹp candidate | Phân bổ sai ngân sách DB/RAM |
| Backlog quá hạn, key không còn hot | Bỏ qua candidate cũ | Không nạp dữ liệu đã hết giá trị dự đoán |
| Nhiều loader thất bại hoặc timeout | Backoff, giới hạn retry | Tránh khuếch đại sự cố nguồn |
| Có deploy/routing làm đổi schema cache | Tạm dừng hoặc dùng key version mới | Tránh populate sai định dạng |

**Không cần hoàn thành 100% danh sách preload bằng mọi giá.** Khi hệ thống đang phục vụ người dùng với p95/p99 tốt, việc dừng một batch warm có thể là quyết định chính xác hơn việc ép DB chạy hết việc nền.

### 12.1. Checkpoint và phục hồi

Batch kéo dài nên lưu **checkpoint nhẹ**: phiên bản danh sách candidate, vị trí đã xử lý, số success/skip/failure và thời điểm chạy. Khi retry sau crash, cho phép nạp lại một key (idempotent) nhưng tránh phát sinh vô hạn duplicate tasks.

Không ghi nhận một key “đã preload thành công” ngay khi mới submit job vào executor. Chỉ đánh dấu sau khi publish cache thành công và hợp lệ, hoặc phân biệt rõ `scheduled`, `loaded` và `published`. Khi candidate đã cũ, chạy lại bước chọn hot key trước khi tiếp tục từ checkpoint.

## 13. Đo hiệu quả: trước và sau preloading

Một preload tốt không chỉ có metric “đã nạp 5.000 key”. Phải chứng minh hiệu quả trên người dùng và giới hạn tải nguồn.

### 13.1. Nhóm chỉ số

| Nhóm | Metric đề xuất | Diễn giải |
| --- | --- | --- |
| Đầu vào | `candidates_total`, `eligible_total`, `skipped_total` | Bao nhiêu key thật sự đáng warm? |
| Tiến trình | `warmup_started_total`, `warmup_success_total`, `warmup_failed_total` | Tác vụ chạy và publish ra sao? |
| Rate | `warmup_loads_per_second`, rate limiter wait | Có giữ QPS trong ngân sách? |
| Concurrency | `warmup_inflight`, `warmup_queue_depth` | Có vượt số task hoặc backlog cho phép? |
| Dung lượng | Caffeine weight/size, Redis used memory, eviction | Preload có đẩy key khác ra không? |
| Hiệu quả | Hit rate request thực, preloaded-key reuse rate | Entry đã nạp có được dùng lại không? |
| Độ trễ | API p50/p95/p99 và cold-start p99 | Người dùng có nhận lợi ích? |
| Nguồn | DB QPS, pool saturation, query p95, CPU/IO | Có làm nguồn quá tải? |
| Tính đúng | Stale read, guarded-put rejected, lỗi invalidation | Không ghi sai dữ liệu khi update |
| Phân tán | Số job leader, duplicate candidates, Redis timeout | Nhiều node có đang nhân việc? |

**Preloaded-key reuse rate** có thể đo bằng tỷ lệ entry được warm rồi **được đọc bởi request thật trước khi expiration/eviction**. Đừng đếm việc preloader kiểm tra key như một hit của người dùng. Nếu công cụ không phân biệt nguồn request, cần instrument đường warmup và đường API riêng.

### 13.2. Ví dụ bảng thí nghiệm

Giữ nguyên workload giả định trong một đợt deploy với ba JVM, 5.000 candidate hot, nguồn DB có độ trễ tải trung bình 150 ms:

| Phương án | Cấu hình | API p99 sau deploy | DB QPS đỉnh | Eviction | Số key warm được dùng lại |
| --- | --- | --- | --- | --- | --- |
| A — Không preload | Cache-aside khi miss | Đo | Đo | Đo | Không áp dụng |
| B — Preload không giới hạn | Mỗi JVM tải tất cả candidate | Đo | Đo | Đo | Đo |
| C — Preload có giới hạn | Global 20 load/s, max 4 in-flight, warm budget | Đo | Đo | Đo | Đo |
| D — Preload chọn hot set | Như C, thêm ranking/quota và admission | Đo | Đo | Đo | Đo |

Không có số liệu nào trong bảng được giả định là kết quả thực nghiệm. Kết luận dựa vào **đỉnh DB QPS, p95/p99 trong giai đoạn cold-start, hit rate hữu ích và RAM đã tiêu**, không chỉ số entry đã ghi.

### 13.3. Một phép tính ngân sách để bắt đầu

Giả sử có 5.000 candidate, tốc độ nạp toàn cụm 20 key/giây:

~~~text
Thời gian khởi chạy lý tưởng tối thiểu
    = 5.000 / 20 = 250 giây
~~~

Đây **không phải thời gian hoàn thành cam kết**: concurrency, latency DB, retry, rate thích nghi và số key bị bỏ qua đều ảnh hưởng kết quả. Nếu yêu cầu warm xong trước một thời điểm cứng, hãy tính ngân sách dựa trên dữ liệu tải thực và có phương án giảm tập candidate. Không ép rate vượt headroom DB chỉ để đáp ứng thời gian dự kiến.

## 14. Kịch bản kiểm thử bắt buộc

| Kịch bản | Cách mô phỏng | Điều cần kiểm chứng |
| --- | --- | --- |
| Nhiều instance khởi động cùng lúc | Deploy 4 JVM, Redis L2 lạnh | Global preload rate không tăng thành 4 lần |
| DB tải chậm | Tăng thời gian query trong test | In-flight/queue bounded, không tăng task vô hạn |
| Redis gần đầy | Hạ memory soft budget | Preload dừng trước khi gây eviction ngoài kiểm soát |
| Candidate quá nhiều | Đưa danh sách hàng triệu key | Duyệt phân trang và queue bounded |
| Một tenant rất nóng | Dồn top key vào tenant A | Tenant B vẫn có quota đã thiết kế |
| Hot set đổi nhanh | Đảo top key sau 60 giây | Candidate cũ giảm ưu tiên, không refresh vô ích |
| Entry quá lớn | Đưa payload vài MB | Admission từ chối hoặc có weight policy đúng |
| DB thay đổi trong lúc preload | Chặn loader rev10, writer commit rev11, rồi thả loader | Không put rev10 vào generation mới |
| Replica lag | Reader lấy DB replica còn rev cũ | Guard revision bảo vệ theo freshness contract |
| Event bị mất | Dừng consumer sau DB commit | Outbox/retry/revision/TTL theo chính sách |
| Coordinator lease hết hạn | Pause leader A, leader B tiếp quản | A không ghi đè trạng thái mới sau khi mất quyền |
| Cache miss user trong lúc warmup | Gửi request hot key concurrent | Request ưu tiên, nguồn không bị flood |
| Pool/Redis timeout | Gây lỗi ngẫu nhiên | Backoff, retry bounded, metric và fallback an toàn |
| Rerun batch | Khởi chạy lại cùng danh sách | Không sinh vô hạn bản sao, không nhân tải không cần thiết |

Đối với test concurrency, sử dụng `CountDownLatch` hoặc barrier để ép đúng thứ tự: preloader đọc bản cũ → writer commit và invalidate → preloader thử put. Test bằng sleep ngẫu nhiên không đủ tin cậy để chứng minh chống stale-fill.

Với Spring integration test, chú ý method test gắn `@Transactional` có thể rollback tự động, khiến listener `@TransactionalEventListener(AFTER_COMMIT)` không chạy. Cần một transaction commit thực để test thứ tự after-commit.

## 15. Bài thực hành tổng hợp

Xây dịch vụ tối thiểu có:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}
GET   /categories/{id}/products
PATCH /products/{id}/name
~~~

Dùng **Spring Boot**, **Caffeine** để cache local và **Redis** để thử cache dùng chung; DB là nguồn dữ liệu chính. Thực hiện:

1. **Thu thập candidate:** tạo danh sách hot key từ request trace tổng hợp, giới hạn 1.000–5.000 candidate, xếp hạng theo tần suất gần đây và chi phí miss, tách tenant.
2. **Áp dụng rate budget:** đặt tốc độ tải nạp 10/20/40 key/s qua một coordinator; đo QPS thực, không chỉ số task submit.
3. **Áp dụng concurrency/queue budget:** tối đa 4 task in-flight, 500 candidate đang chờ; khi đầy phải hoãn/bỏ qua theo thứ tự ưu tiên.
4. **Áp dụng memory/admission budget:** Caffeine `maximumSize` hoặc `maximumWeight`, Redis soft budget; không đẩy hot entry của request thật ra khỏi cache chỉ để đạt chỉ tiêu warm.
5. **Bảo vệ dữ liệu:** key đúng tenant, TTL hợp lý, invalidation sau commit; preload dùng guarded put để không ghi snapshot cũ khi writer đổi revision.
6. **Thử nhiều JVM:** chỉ một coordinator warm Redis L2, các L1 warm nhỏ theo nhu cầu; thử crash/lease timeout và duplicate candidate.
7. **Báo cáo kết quả:** API p95/p99 sau khởi động, hit rate, reuse rate, DB QPS peak, Redis memory/evictions, retry và thời gian preload; giải thích nên chọn tốc độ/budget nào.

### Câu hỏi tự đánh giá

- Vì sao `maximumSize` của Caffeine không đủ để kiểm soát riêng dung lượng **do preload** chiếm?
- Khác biệt giữa **20 key/giây** và **4 task đồng thời** là gì?
- Nếu bốn JVM đều giới hạn 20 task/giây, DB có chịu tối đa 20 task/giây toàn cụm không?
- Vì sao queue không giới hạn vẫn nguy hiểm dù thread pool chỉ có bốn thread?
- Khi key rất lớn nhưng `maximumSize` còn chỗ, cần chính sách admission nào?
- `allkeys-lru` của Redis có ngăn preload đẩy các entry hot khác ra không?
- Vì sao một key cold không nên được refresh theo timer vô hạn?
- Nếu preload đọc version 10 rồi writer commit version 11, điều gì ngăn preload ghi version 10 sau invalidation?
- Khi source chậm làm API p99 tăng, nên hoàn thành batch warm nhanh hơn hay hạ rate?
- Làm sao chứng minh key preload đã được **dùng lại bởi request thật**, thay vì chỉ được nạp vào cache rồi hết hạn?

**Kết luận:** Giới hạn tốc độ và dung lượng khi nạp trước là một bài toán **bảo vệ tài nguyên chung**. Cần đồng thời giới hạn rate, concurrency, backlog và memory; chỉ preload những key có khả năng tái sử dụng; ưu tiên request người dùng; và giữ revision/TTL/invalidation đúng khi writer cập nhật song song. Với DATA_CACHING, một warmup thành công không phải warm được nhiều key nhất, mà là **giảm cold-start latency và tải nguồn trong phạm vi ngân sách bộ nhớ mà không làm suy giảm độ đúng và độ mới**.
