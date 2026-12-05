# Cô lập tài nguyên bằng bulkhead và giới hạn đồng thời

## Mục tiêu học tập

Trong chương **Khả năng chịu lỗi** của module **DATA_CACHING**, bài này giải quyết một tình huống có vẻ nghịch lý: **hệ thống đã có cache để giảm tải nguồn nhưng vẫn sập khi cache gặp sự cố**. Một Redis timeout, Caffeine L1 bị làm lạnh sau deploy hoặc hàng nghìn key hết TTL cùng lúc có thể biến những yêu cầu từng được phục vụ rất nhanh thành một làn sóng gọi database/API nguồn. Nếu tất cả những lời gọi đó dùng chung connection pool, worker threads và queue không giới hạn, lỗi từ một thành phần dễ lan sang toàn ứng dụng.

**Bulkhead** là cơ chế cô lập tài nguyên thành những ngăn có ngân sách độc lập; **giới hạn đồng thời** (*concurrency limit*) giới hạn số công việc cùng chạy trong một ngăn. Kết hợp với timeout, backpressure, single-flight và chính sách fallback, bulkhead giúp hệ thống **giảm phạm vi lỗi** thay vì cố phục vụ không giới hạn cho đến khi hết tài nguyên.

Module DATA_CACHING hướng tới giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới, dung lượng và vận hành**; bulkhead là thành phần bảo vệ những mục tiêu đó trong điều kiện **cache MISS, cache outage và traffic burst**.

Sau bài học, bạn có thể:

- Giải thích bulkhead, **semaphore bulkhead**, **thread-pool bulkhead**, giới hạn in-flight và hàng đợi có giới hạn.
- Phân biệt bulkhead với **rate limiter**, **circuit breaker**, **timeout**, **retry**, **single-flight**, cache eviction và connection pool.
- Xác định những đường gọi cần cô lập: **Redis L2, database trên cache MISS, search service, API bên ngoài, background refresh** và các lớp ưu tiên khác nhau.
- Ước lượng ngân sách in-flight từ throughput và latency bằng **Little's Law**, rồi điều chỉnh bằng p95/p99, connection limits và tải thử.
- Thiết kế kiến trúc **Caffeine L1 → Redis L2 → origin** trong đó cache HIT không chiếm permit của database bulkhead.
- Dùng **Java `Semaphore`** và **Resilience4j `Bulkhead`/`ThreadPoolBulkhead`** trong Spring Boot, hiểu giới hạn của annotation/AOP.
- Thiết kế thứ tự **authorization → key/TTL validation → single-flight → bulkhead → source**; tránh giữ permit khi đợi một request khác.
- Giảm thác đổ khi Redis timeout bằng **fail-fast, global source concurrency limit, bounded queue và fallback chỉ khi đúng nghiệp vụ**.
- Chống **stale refill**, cache timeout thành kết quả âm, mất công bằng giữa tenants và retry storm.
- Định nghĩa các chỉ số `available_concurrent_calls`, `rejected_total`, queue depth, origin QPS, p99, Redis errors và stale served; kiểm thử có fault injection.
- Giải thích vì sao **bulkhead theo pod không tự thành giới hạn trên toàn cụm**, và chọn giới hạn ở cấp global khi cần.

## 1. Bulkhead là gì?

Thuật ngữ *bulkhead* xuất phát từ vách ngăn tàu biển: một khoang ngập nước không nhất thiết làm ngập toàn bộ con tàu. Trong ứng dụng, nó có nghĩa:

> **Dành một lượng tài nguyên hữu hạn cho một nhóm công việc để nhóm đó không thể chiếm hết tài nguyên mà nhóm khác cần.**

Tài nguyên có thể là:

- Số HTTP requests đang gọi một API bên ngoài.
- Số JDBC/DB operations trên đường cache MISS.
- Số Redis commands có thể cùng chờ kết quả.
- Số task refresh chạy song song.
- Worker threads/connection slots.
- Dung lượng hàng đợi hữu hạn và deadline chờ.
- Ngân sách được phân chia giữa tenants hoặc các loại request.

**Bulkhead không tạo thêm tài nguyên.** Nó định rõ **ai được sử dụng tài nguyên, bao nhiêu cùng lúc, và điều gì xảy ra khi hết chỗ**.

### 1.1. Ví dụ dễ hình dung

Không có bulkhead:

```text
                  300 request Redis timeout
                           |
                           v
                 Worker pool chung: 200
                      full / blocked
                           |
           +---------------+-----------------+
           |                                 |
  API search không hoạt động       API health/config cũng chậm
  dù không liên quan Redis         vì không còn worker/connection
```

Có ngân sách riêng:

```text
                  Cache-dependent requests
                           |
            +--------------+---------------+
            |                              |
      Redis bulkhead 40              DB fallback bulkhead 24
            |                              |
       redis timeout                  DB còn budget
            |
       40 in-flight tối đa
       phần dư bị reject/bypass
       trong giới hạn policy

        Các đường khác giữ được worker và nguồn riêng
```

Ví dụ trên minh họa **cô lập về ngân sách**, không tự có chỉ nhờ đặt hai object semaphore. Nếu cùng một event-loop hoặc thread pool bị chặn bởi synchronous I/O vô hạn, vách ngăn logic vẫn có thể thất bại; cần giới hạn và cách gọi non-blocking phù hợp.

## 2. Cache biến lỗi nhỏ thành lỗi dây chuyền như thế nào?

Một ứng dụng Spring Boot có:

```text
Browser/CDN
    |
Spring API
    |
Caffeine L1 (mỗi pod)
    |
Redis L2 (dùng chung)
    |
PostgreSQL / search / external API
```

Ở trạng thái bình thường:

1. Đa số request trúng Caffeine.
2. Phần còn lại chủ yếu trúng Redis.
3. Chỉ một phần nhỏ gọi nguồn.

Khi Redis gặp timeout hoặc keyspace bị evict:

1. Caffeine MISS đi Redis và chờ.
2. Nhiều requests dùng hết request workers hoặc Redis client connection/command backlog.
3. Code có thể fallback database khi Redis lỗi.
4. Database đột ngột nhận gấp nhiều lần QPS bình thường.
5. Pool JDBC hết connections; requests bắt đầu chờ pool.
6. Thread/request queue tích tụ; p99 tăng, caller retry.
7. Retry tạo thêm tải, dẫn tới thác đổ.

### 2.1. Cache hit rate cao không loại bỏ rủi ro

Ví dụ giả định:

```text
Incoming read QPS:        20.000/s
Caffeine L1 hit rate:     95% trên các reads tới service
Redis L2 hit rate:        80% trên L1 misses
```

Ta có:

```text
L1 misses/s = 20.000 × 0,05 = 1.000

L2 hits/s = 1.000 × 0,80 = 800

Origin misses/s = 1.000 × 0,20 = 200
```

Nguồn thường chỉ chịu **200 calls/s** theo giả định một MISS gọi nguồn một lần. Khi Redis không hoạt động nhưng L1 còn nóng, **1.000 calls/s** có thể tìm đến nguồn nếu fallback vô giới hạn. Khi L1 cũng lạnh sau rolling deploy, con số có thể tiến gần **20.000 requests/s** trước khi xét single-flight, giới hạn và HTTP caching.

**Bulkhead là một trong những van an toàn của đường MISS**, nhất là khi hệ thống phụ thuộc các tỷ lệ HIT cao mà không thể bảo đảm mãi.

## 3. Bulkhead bảo vệ cái gì, và không bảo vệ cái gì?

Bulkhead giúp:

- Không cho một downstream dùng hết mọi in-flight slots.
- Đặt **giới hạn tải đang được xử lý** thay vì tạo hàng đợi vô hạn.
- Giữ lại tài nguyên cho luồng nghiệp vụ quan trọng hơn.
- Đưa overload thành **rejection có thể quan sát** thay vì timeout hàng loạt.
- Giới hạn số database/API loads khi cache đồng loạt MISS.
- Tách tài nguyên giữa các tác vụ background refresh và request trực tiếp.

Bulkhead **không tự**:

- Giảm số query khác key phát sinh nếu caller cứ gọi lại.
- Chọn key/TTL hoặc invalidate cache đúng.
- Ngăn một loader cũ ghi đè dữ liệu mới.
- Dự đoán nguồn còn chịu được bao nhiêu requests.
- Tránh lộ dữ liệu nếu cache key thiếu tenant/permission scope.
- Thay thế timeout, circuit breaker hoặc rate limiter.
- Tạo giới hạn **toàn cụm** khi mỗi pod chỉ có semaphore riêng.
- Duy trì tính nhất quán giữa Caffeine L1 và Redis L2.

Đừng gọi một hệ thống “đã an toàn vì có bulkhead” nếu connection pool, retries hoặc upstream queue vẫn có thể phình vô hạn.

## 4. Phân biệt các cơ chế bảo vệ liên quan

| Cơ chế | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Bulkhead/concurrency limit** | Có tối đa bao nhiêu công việc cùng chạy tại thời điểm này? | Tối đa 24 database loads |
| **Rate limiter** | Cho phép bao nhiêu lượt bắt đầu trong một khoảng thời gian? | 200 requests/giây |
| **Circuit breaker** | Khi nguồn lỗi/chậm, tạm thời có nên ngừng gọi không? | Mở circuit khi tỷ lệ lỗi đạt ngưỡng |
| **Timeout/deadline** | Một công việc được phép chiếm tài nguyên bao lâu? | 150 ms budget tới Redis |
| **Retry** | Khi thất bại tạm thời, thử lại như thế nào? | Tối đa một lần retry có jitter |
| **Single-flight** | Nhiều caller cùng key có thể chia sẻ một lần load không? | Một key chỉ có một loader/JVM |
| **Connection pool** | Có tối đa bao nhiêu connection tới nguồn? | JDBC pool 32 connections |
| **Cache** | Có thể dùng lại result để không gọi nguồn không? | Caffeine/Redis HIT |
| **Load shedding** | Khi quá tải, bỏ bớt công việc nào? | Trả 503 cho optional query |
| **Backpressure** | Bên tạo tải có giảm tốc khi bên nhận hết năng lực không? | Bounded queue, rejection |

### 4.1. Một phép so sánh

- Rate limiter 100 requests/s vẫn có thể cho **1.000 in-flight** nếu mỗi request bị treo 10 giây và caller tạo lưu lượng đủ lâu.
- Bulkhead 20 in-flight giới hạn số đang chạy, nhưng nếu mỗi call chỉ 1 ms, hệ thống vẫn có thể bắt đầu rất nhiều calls/s.
- Circuit breaker không bảo đảm giới hạn 20 in-flight trước khi đủ điều kiện mở.
- Connection pool 20 chỉ bảo vệ số kết nối; **hàng nghìn threads có thể đang chờ** lấy connection.

**Thiết kế tốt thường kết hợp các công cụ** theo đúng vai trò, không dùng một công cụ để giả làm mọi công cụ khác.

## 5. Hai kiểu bulkhead chính

### 5.1. Semaphore bulkhead

Semaphore giới hạn số lời gọi được chạy đồng thời. Nó **không tạo thread pool mới**.

```text
Caller threads
    |
try acquire permit (limit=16)
    |
    +-- permit available -> gọi Redis/source trên thread hiện tại
    |
    +-- full -> reject ngay hoặc chờ có giới hạn
```

Ưu điểm:

- Ít overhead và dễ đặt tại boundary.
- Có thể dùng với synchronous service call.
- Tách ngân sách in-flight mà không cần executor riêng.
- Dễ quan sát permits available/used và rejected calls.

Giới hạn:

- Nếu caller chờ permit, thread caller vẫn có thể bị giữ.
- Nếu downstream I/O treo, permit bị giữ đến khi operation thực sự kết thúc.
- Không cung cấp isolation worker threads tự động.
- Một Redis timeout lớn có thể khiến threads chờ nếu thiết kế thiếu timeout/fail-fast.

### 5.2. Thread-pool bulkhead

Thread-pool bulkhead cấp **executor riêng** với số worker và queue có giới hạn.

```text
Caller
    |
submit task
    |
Dedicated thread pool: 8 workers
    |
Bounded queue: 16 tasks
    |
Full -> reject
```

Ưu điểm:

- Tách worker threads của downstream hoặc workload khỏi các việc khác.
- Bounded queue cho phép hấp thụ burst nhỏ.
- Hợp với một số blocking sources nếu chuyển sang async API ở tầng gọi.

Đánh đổi:

- Tốn threads, context switches và memory.
- Queue làm tăng latency trước khi công việc bắt đầu.
- Caller chặn để đợi `Future.get()` thì lợi ích cô lập threads có thể giảm.
- Không tự hủy an toàn một synchronous I/O call bị treo.
- Với Reactor/Netty, phải tránh block event-loop; chọn client/cơ chế async phù hợp.

### 5.3. Khi chọn kiểu nào?

| Đặc điểm | Semaphore | Thread-pool |
| --- | --- | --- |
| Caller synchronous, nguồn có timeout tốt | Thường đơn giản | Có thể không cần |
| Cần tách worker blocking jobs | Không tạo worker riêng | Hữu ích |
| API reactive non-blocking | Có thể giới hạn in-flight với wrapper phù hợp | Tránh dùng chỉ để block thread |
| Latency rất thấp, overhead tối thiểu | Thường phù hợp | Có overhead scheduling |
| Muốn queue ngắn hấp thụ burst | Chờ permit có giới hạn, coi chừng giữ caller | Queue bounded rõ ràng |
| Cần giới hạn số DB loads | Cả hai được nếu đặt đúng chỗ | Cả hai được nếu đặt đúng chỗ |

**Chọn theo mô hình thread/I/O thực tế, không theo tên framework.**

## 6. “In-flight” khác “QPS” và khác “queue length”

Ba biến:

- **Arrival rate** `λ`: số request tới mỗi giây.
- **Mean time in system/service** `W`: thời gian một công việc chiếm phần hệ thống đang xét.
- **Average concurrency** `L`: số công việc đồng thời trung bình.

Theo **Little's Law** trong trạng thái ổn định với ranh giới đo nhất quán:

```text
L = λ × W
```

Ví dụ:

```text
Origin load rate:         500 calls/s
Mean active load time:    40 ms = 0,040 s

Mean active concurrency ≈ 500 × 0,040 = 20
```

20 chỉ là **giá trị trung bình**, không phải giới hạn tối ưu. Nếu latency tăng lên 200 ms trong outage:

```text
Concurrency needed to accept all 500/s
≈ 500 × 0,200 = 100
```

Nếu chỉ có 24 permits, hệ thống cần **chờ có giới hạn, giảm nhận tải hoặc reject**; không thể tiếp tục hoàn thành 500/s chỉ bằng semaphore.

### 6.1. Một giới hạn thô về throughput

Với `N` permits và mean active service time `W`:

```text
Theoretical sustainable completions/s
≈ N / W
```

Ví dụ:

```text
N = 32
W = 0,040 s  -> 800 calls/s (theoretical ceiling)
W = 0,200 s  -> 160 calls/s (theoretical ceiling)
```

Đây là xấp xỉ **không phải SLO**; overhead, uneven service times, downstream connection limit và contention có thể làm throughput thấp hơn. Tại ngưỡng bão hòa, latency/hàng đợi thường tăng mạnh.

### 6.2. Tính W ở đúng ranh giới

Nếu bulkhead chỉ bao quanh SQL execution, `W` cần đo thời gian giữ permit cho SQL. Nếu permit bao gồm **chờ JDBC connection**, W tăng bởi cả pool wait và có thể che chính nút thắt cần bảo vệ.

Tốt nhất thường là **acquire budget trước khi mở transaction/connection**, thực hiện bounded source I/O, rồi release khi operation thật sự hoàn tất.

## 7. Cách chọn số permit ban đầu

Không lấy một con số như 20/50/100 từ bài viết rồi áp mọi hệ thống. Hãy đo:

1. QPS nguồn trong trạng thái khỏe và peak.
2. Mean, p95, p99 của từng source operation.
3. Connection/query slots thực có của nguồn.
4. CPU, I/O, lock, pool wait khi tăng concurrency.
5. Số pods và các services cùng truy cập nguồn.
6. Cấp ưu tiên của workload, tần suất fan-out/retries.
7. Deadline/SLO của caller và nguồn.
8. Mức overload/rejection chấp nhận được.

Ví dụ thử nghiệm:

```text
Source safe concurrency budget toàn fleet: 120
Service có 6 pods, chia đều source budget: 120 / 6 = 20
Chừa khoảng cho service khác và skew: thử 12-16/pod trước
```

**Cẩn thận:** phân đều 20/pod chỉ phù hợp khi đúng 6 pods và traffic khá đều. Autoscaling lên 18 pods với 20 permits/pod thành 360 in-flight — vượt budget 120. Cần global admission hoặc cập nhật per-pod limit theo số pod, kèm headroom cho các services khác.

### 7.1. Chọn bằng load test, không chỉ Little's Law

- Bắt đầu nhỏ theo safe capacity đã đo.
- Tăng dần concurrency cho tới khi throughput không tăng đáng kể hoặc p95/p99/DB CPU/pool wait tăng xấu.
- Giữ biên an toàn dưới “knee” của đường throughput-latency.
- Thử khi nguồn chậm, Redis timeout và rolling restart.
- Quan sát reject rate, queue wait, business outcomes và recovery time.

Một bulkhead tốt có thể **tăng số rejected requests** trong quá tải nhưng giảm tổng thời gian treo, giảm lỗi lan và giữ dịch vụ quan trọng hoạt động. Không xem mọi rejection là thất bại của cơ chế.

## 8. Đặt vách ngăn ở đâu trong hệ thống caching?

Một đường đọc có thể cần **những ngân sách khác nhau**:

```mermaid
flowchart TD
    A[HTTP request + auth] --> B{Caffeine L1 HIT hợp lệ?}
    B -->|Có| R[Trả read DTO]
    B -->|Không| C[Redis L2 bulkhead]
    C -->|HIT| D[Populate L1 nếu valid]
    D --> R
    C -->|MISS hoặc ERROR| E{Fallback được phép?}
    E -->|Có| F[Per-key single-flight]
    F --> G[DB origin bulkhead]
    G --> H[Authoritative load có timeout]
    H --> I[Version/TTL validation]
    I --> J[Conditional cache publish]
    J --> R
    E -->|Không| K[Reject/degrade theo SLO]
```

**Nguyên tắc quan trọng:** Redis bulkhead phải bảo vệ Redis lookup; origin bulkhead chỉ bảo vệ **thực sự gọi nguồn**. Không chiếm origin permit cho Caffeine HIT hoặc cho một request đang chờ một loader cùng key.

### 8.1. Cô lập theo dependency

- Redis: chặn command backlog/network timeout không giới hạn.
- Database: giới hạn query loads từ MISS.
- Search backend: ngân sách khác database transactional.
- External pricing API: ngân sách riêng.
- Background refresh: quota thấp hơn requests trực tiếp.

### 8.2. Cô lập theo lớp nghiệp vụ

- Checkout/authorization cần ưu tiên cao hơn public catalog browsing.
- Bulk import không được chiếm hết DB connections của API online.
- Report/search query nặng không được ăn hết nguồn của product detail.
- Một tenant phát traffic bất thường không làm các tenants khác hết permits.

Có thể dùng **per-dependency** và **per-class/per-tenant** ngân sách cùng lúc. Nhưng quá nhiều tầng lock/permit không có thứ tự rõ dễ gây deadlock hoặc priority inversion.

## 9. Thứ tự single-flight và bulkhead quyết định hiệu quả

Giả sử 1.000 requests cùng key `product:t1:SKU-123`.

**Tổ chức không tốt:**

```text
Mỗi request:
    acquire DB bulkhead permit
    await singleFlight(key)

=> 16 permits có thể bị chiếm bởi 16 followers chỉ đang chờ
   trong khi chỉ cần một loader thực sự.
```

**Tổ chức phù hợp hơn:**

```text
Mỗi request:
    join singleFlight(key)
        nếu đã có loader:
            chờ có deadline, không chiếm origin permit
        nếu là loader:
            acquire origin bulkhead
            load source
            publish hợp lệ
            complete waiters
```

### 9.1. Nguy cơ phía followers

Single-flight không giới hạn số caller đang chờ cùng key. Có thể cần:

- Giới hạn số followers đang đợi.
- Deadline riêng cho caller.
- Cancellation nếu caller không còn cần.
- Không giữ request thread nếu API hỗ trợ async/non-blocking.
- Không broadcast một error thành kết quả âm hợp lệ.
- Không để một loader bị treo giữ vô hạn hàng nghìn waiters.

### 9.2. Key phải đúng

Nếu key thiếu tenant/visibility, single-flight có thể gom **hai yêu cầu không được phép chia sẻ kết quả**. Định nghĩa canonical cache key/authorization scope **trước** khi gộp loads.

### 9.3. Single-flight không thay global limit

Với 1.000 **key khác nhau**, mỗi key vẫn có một loader. Origin bulkhead giữ tổng in-flight trong budget, rate limiter giữ incoming work ở mức phù hợp.

## 10. Đừng giữ permit khi chưa cần resource

Một bulkhead đặt quá rộng có thể làm giảm chính hiệu năng mà nó muốn bảo vệ:

```java
// PHẢN VÍ DỤ: chiếm source permit cho cả cache HIT.
public ProductView getProduct(String key) {
    return guardedOriginBulkhead.executeSupplier(
        () -> {
            ProductView hit = localCache.getIfPresent(key);
            return hit != null ? hit : source.load(key);
        });
}
```

Giả sử 95% là L1 HIT: phần lớn permits bị dùng cho công việc không gọi source. Lượt MISS có thể bị reject vì các HIT ngắn trùng thời điểm.

**Hướng đúng:** kiểm tra L1 trước, acquire origin permit **chỉ trong loader thực sự**:

```text
get(key):
  if valid L1 HIT:
      return
  if valid L2 HIT:
      return
  singleFlight(key, () -> originBulkhead(source.load(key)))
```

Khi cần hạn chế CPU mapping lớn hay serialization trên mọi HIT, có thể đặt **một bulkhead riêng cho công việc đó**; không mượn ngân sách DB origin.

## 11. Semaphore Java: ví dụ giới hạn số loads đồng thời

Một mẫu Java 17+:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.RejectedExecutionException;

public final class BoundedProductSource {
    private final Semaphore permits = new Semaphore(24);
    private final ProductSource source;

    public BoundedProductSource(ProductSource source) {
        this.source = source;
    }

    public ProductSnapshot load(String tenantId, String sku) {
        // Fail fast, không tạo hàng đợi permit không giới hạn.
        if (!permits.tryAcquire()) {
            throw new RejectedExecutionException(
                    "product source at concurrency capacity");
        }

        try {
            return source.load(tenantId, sku);
        } finally {
            permits.release();
        }
    }
}
```

`ProductSource` và `ProductSnapshot` là interface/read DTO của ứng dụng, ví dụ:

```java
public interface ProductSource {
    ProductSnapshot load(String tenantId, String sku);
}

public record ProductSnapshot(
        String tenantId,
        String sku,
        long sourceVersion,
        String title) {}
```

### 11.1. Đúng chỗ đặt finally

`release()` phải chạy **dù source trả thành công hay throw**. Nếu quên release sau exception, available permits giảm dần tới 0: hệ thống tự “đóng cửa”.

### 11.2. Một hạn chế quan trọng

Semaphore chỉ giới hạn **số thread đang ở trong `source.load`**. Nếu source call chờ network mãi, permit cũng được giữ mãi. Cần connection/read timeout và request deadline phù hợp. Không hiểu `finally` là bảo đảm operation không treo: finally chỉ chạy **sau khi luồng thực thi thoát khỏi try**.

### 11.3. Fair semaphore

`new Semaphore(24, true)` dùng fairness policy, có thể giảm starvation trong một số tình huống nhưng tăng overhead/giảm throughput; fair ordering không có nghĩa bảo đảm fairness giữa tenants nếu callers upstream không được phân bổ đúng. Cần test trước khi chọn.

## 12. Timeout chờ permit: khi nào dùng tryAcquire với thời hạn?

Một số business operation có thể chờ ngắn nếu công việc dự kiến sớm hoàn tất:

```java
import java.util.concurrent.TimeUnit;

boolean acquired;
try {
    acquired = permits.tryAcquire(10, TimeUnit.MILLISECONDS);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new RejectedExecutionException("interrupted");
}

if (!acquired) {
    throw new RejectedExecutionException(
            "source bulkhead wait exceeded");
}
try {
    return source.load(tenantId, sku);
} finally {
    permits.release();
}
```

Tuy nhiên:

- Mỗi caller chờ permit vẫn chiếm thread nếu dùng blocking wait.
- Khi hàng nghìn callers cùng chờ 10 ms, thread/request scheduler vẫn có thể chịu áp lực.
- Chỉ chờ nếu còn **request deadline** đủ để thực hiện source load sau đó.
- Nên giới hạn cả số người chờ nếu framework tạo queue riêng.
- Ngay cả `maxWaitDuration=0` cũng cần chú ý scheduling, overload response và metrics.

### 12.1. Bản chất của fail-fast

Fail-fast có thể trả lỗi nhanh hơn thay vì xếp hàng 3 giây. Điều đó bảo vệ các requests khác và giúp client chọn retry có kiểm soát. Nhưng để đạt UX phù hợp, nên kết hợp:

- HTTP `503 Service Unavailable` khi service tạm quá tải.
- `429 Too Many Requests` khi chính sách là hạn ngạch/rate limit của caller.
- `Retry-After` khi biết khoảng thích hợp và client có thể retry an toàn.
- Optional degraded response chỉ khi nghiệp vụ cho phép.
- Deadline/cancellation và jitter tránh synchronized retries.

**Không tự thêm Retry-After tùy tiện với lời hứa recovery chắc chắn** khi backend chưa biết lúc nào hết tải.

## 13. Resilience4j semaphore Bulkhead: cách dùng có cấu hình

Resilience4j cung cấp `Bulkhead` theo kiểu semaphore và `ThreadPoolBulkhead` cho mô hình executor. Ví dụ Java (dựa trên API Resilience4j 2.x phổ biến, cần kiểm tra artifact/phiên bản thực tế):

```java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;
import java.util.function.Supplier;

BulkheadConfig config = BulkheadConfig.custom()
        .maxConcurrentCalls(24)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead originBulkhead =
        Bulkhead.of("product-origin", config);

Supplier<ProductSnapshot> boundedLoad =
        Bulkhead.decorateSupplier(
                originBulkhead,
                () -> source.load(tenantId, sku));

ProductSnapshot snapshot = boundedLoad.get();
```

Khi không lấy được permit theo policy, Resilience4j có thể ném `BulkheadFullException`. Ứng dụng cần ánh xạ exception đó sang **overload/degraded outcome** theo loại endpoint thay vì nuốt im lặng hoặc coi là NOT_FOUND.

### 13.1. Không đồng nhất BulkheadFullException với lỗi nguồn

Cần phân biệt:

- `BulkheadFullException`: chính ứng dụng không cấp thêm execution slot.
- `TimeoutException`/network exception: downstream không trả lời kịp.
- Source `404`/`NOT_FOUND`: câu trả lời nghiệp vụ từ nguồn.
- Authorization `FORBIDDEN`: quyền truy cập bị từ chối.
- Redis `MISS`: key không có.

Nếu metrics gom tất cả thành “cache miss”, dashboard và fallback policy đều sai.

### 13.2. Đặt tại đúng boundary

Nên bọc **lời gọi nguồn trên cache MISS**:

```java
public ProductSnapshot loadFromOrigin(String tenantId, String sku) {
    Supplier<ProductSnapshot> call =
            Bulkhead.decorateSupplier(
                    originBulkhead,
                    () -> productSource.load(tenantId, sku));
    return call.get();
}
```

Không đặt annotation/bulkhead bao trùm cả method có 95% cache HIT rồi khiến HIT bị reject do origin bận, trừ khi có lý do cô lập toàn route và chọn ngân sách riêng.

### 13.3. Cẩn thận với bulkhead trong transaction

Nếu mở transaction/connection **trước khi acquire permit**, mỗi request bị reject có thể vẫn từng chiếm connection. Đặt source admission trước vùng tài nguyên đắt, hoặc bảo đảm transaction/pool allocation chỉ xảy ra **sau khi đã qua gate**.

## 14. ThreadPoolBulkhead cho công việc blocking

Resilience4j có thể dùng thread-pool bulkhead cho downstream blocking call. Ví dụ khái niệm:

```java
import io.github.resilience4j.bulkhead.ThreadPoolBulkhead;
import io.github.resilience4j.bulkhead.ThreadPoolBulkheadConfig;
import java.time.Duration;
import java.util.concurrent.CompletionStage;

ThreadPoolBulkheadConfig config =
        ThreadPoolBulkheadConfig.custom()
                .coreThreadPoolSize(4)
                .maxThreadPoolSize(8)
                .queueCapacity(16)
                .keepAliveDuration(Duration.ofSeconds(1))
                .build();

ThreadPoolBulkhead tp =
        ThreadPoolBulkhead.of("report-source", config);

CompletionStage<ReportSnapshot> task =
        tp.executeSupplier(
                () -> reportSource.loadAuthoritative(reportKey));
```

Đây là mẫu sử dụng API; cần quản lý **lifecycle/close** của bulkhead, hành vi lỗi của `CompletionStage`, executor và cleanup theo framework/config triển khai.

### 14.1. Vì sao queue phải bounded?

Nếu 8 workers và **unbounded queue**, 20.000 tasks có thể nằm chờ, chiếm memory và trở nên quá hạn từ lâu trước khi được xử lý. Một queue capacity 16 giúp giới hạn chờ, nhưng vẫn phải xét:

- Request deadline của từng task.
- Nếu task bị cancel trong queue, task có thật sự bị loại khỏi queue không?
- Nếu caller bị timeout, worker có tiếp tục gọi downstream không?
- Queue wait metrics, chứ không chỉ active worker count.
- Độ ưu tiên giữa foreground/background.
- Lúc executor đầy, reject nhanh theo policy.

### 14.2. Không chặn event loop hoặc request worker vô ích

Trong reactive web stack, pattern:

```java
tp.executeSupplier(() -> blockingSource.load(key))
  .toCompletableFuture()
  .get(); // BLOCKING WAIT trên caller
```

có thể tạo nghẽn nếu gọi trên event-loop. Nếu dùng reactive/non-blocking source client, áp concurrency admission theo reactive pipeline và deadline/cancellation phù hợp, không nhất thiết chuyển mọi tác vụ qua thread pool.

ThreadPoolBulkhead không phải công cụ làm I/O vốn synchronous trở thành non-blocking tại mọi tầng; nó chỉ chuyển nơi chạy và cách biểu diễn kết quả.

## 15. Spring Boot/Resilience4j: cấu hình theo dependency

Ví dụ cấu hình YAML mang tính định hướng:

```yaml
resilience4j:
  bulkhead:
    instances:
      redisLookup:
        maxConcurrentCalls: 40
        maxWaitDuration: 0ms
      productOrigin:
        maxConcurrentCalls: 24
        maxWaitDuration: 0ms
      reportOrigin:
        maxConcurrentCalls: 4
        maxWaitDuration: 0ms
  thread-pool-bulkhead:
    instances:
      blockingReport:
        coreThreadPoolSize: 4
        maxThreadPoolSize: 8
        queueCapacity: 16
        keepAliveDuration: 1s
```

Tên properties và integration hỗ trợ phụ thuộc đúng **Resilience4j Spring Boot starter/phiên bản**; cần chọn artifact và mapping configuration phù hợp cho Spring Boot 2/3+ thay vì trộn dependencies. Ví dụ này không tự có tác dụng nếu chưa khai báo starter và chưa thực sự gọi bulkhead.

### 15.1. Annotation @Bulkhead

```java
import io.github.resilience4j.bulkhead.annotation.Bulkhead;

@Bulkhead(name = "productOrigin",
          type = Bulkhead.Type.SEMAPHORE)
public ProductSnapshot loadAuthoritative(
        String tenantId, String sku) {
    return productSource.load(tenantId, sku);
}
```

Đây là cách declarative khi AOP integration đã cấu hình đúng. Để an toàn:

- Method nên ở Spring-managed bean và được gọi **qua proxy**.
- `this.loadAuthoritative(...)` trong cùng bean có thể bypass interceptor ở proxy mode.
- Nếu method có `@Transactional`/`@Cacheable`/`@Retry`, thứ tự aspects ảnh hưởng nơi permit được giữ và semantics; đừng đoán thứ tự từ thứ tự annotation trong source.
- Fallback signatures/phương thức, exceptions và resilience decorators cần kiểm tra theo phiên bản.
- Luôn test **actual rejected calls** khi đã đạt maxConcurrentCalls.

### 15.2. Programmatic vs annotation

- **Programmatic** phù hợp với cache adapter điều phối L1/L2/source, đặc biệt cần bảo đảm chỉ MISS mới acquire origin permit.
- **Annotation** tiện cho method boundary đơn giản nhưng dễ bọc quá rộng hoặc bị self-invocation.
- Với multi-tier/single-flight và sourceVersion conditional publish phức tạp, một cache adapter có explicit gates dễ review và test hơn.

## 16. Caffeine L1 + bulkhead: một ví dụ cache-aside

Một model đơn giản chỉ có Caffeine L1 và database, dùng Resilience4j gate **trong** cache loader:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import java.time.Duration;

public final class CachedProductReader {
    private final ProductSource source;
    private final Bulkhead originBulkhead;
    private final Cache<ProductKey, ProductSnapshot> l1;

    public CachedProductReader(ProductSource source) {
        this.source = source;
        this.originBulkhead = Bulkhead.of(
                "product-origin",
                BulkheadConfig.custom()
                        .maxConcurrentCalls(24)
                        .maxWaitDuration(Duration.ZERO)
                        .build());
        this.l1 = Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .recordStats()
                .build();
    }

    public ProductSnapshot read(ProductKey key) {
        return l1.get(key, k ->
                Bulkhead.decorateSupplier(
                        originBulkhead,
                        () -> source.load(
                                k.tenantId(), k.sku()))
                        .get());
    }
}
```

Hợp đồng type minh họa:

```java
public record ProductKey(String tenantId, String sku) {}
public record ProductSnapshot(
        String tenantId, String sku,
        long sourceVersion, String title) {}
public interface ProductSource {
    ProductSnapshot load(String tenantId, String sku);
}
```

### 16.1. Những điều code này **có** làm

- Một L1 HIT trả về ngay, không acquire origin permit.
- Caffeine `Cache.get(key, mappingFunction)` dùng atomic per-key load phù hợp, giúp nhiều callers cùng key **không đồng thời gọi source cho cùng key trong cache instance**.
- Nhiều **key khác nhau** vẫn bị giới hạn tổng 24 active source loads trong JVM.
- Nếu loader throw `BulkheadFullException`, phép nạp không tạo snapshot hợp lệ để cache; caller nhận lỗi theo policy.
- Có maximumSize và TTL local để tránh cache sống vô hạn.

### 16.2. Những điều code này **chưa** làm

- Chưa có Redis L2, distributed coordination, cross-pod invalidation.
- Không có hard source deadline/sourceVersion compare khi DB update.
- Chưa có timeout cho `source.load`; phải cấu hình ở JDBC/network client hoặc dùng deadline thích hợp.
- Chưa kiểm tra authorization/tenant ở entry point; phải làm tại use case.
- Chưa giới hạn số waiters trên hot key hoặc request timeout.
- `maximumSize` là số entries, không giới hạn chính xác heap bytes.
- Chưa có error/fallback policy theo business SLO.

**Đây là mẫu dạy kỹ thuật, không phải production cache adapter hoàn chỉnh.**

## 17. Thêm Redis L2 và hai bulkheads có phạm vi rõ

Khi có Redis L2, một luồng đọc khái niệm:

```text
getProduct(actor, tenantId, sku):
    authorize(actor, tenantId, sku)
    key = canonicalize(tenantId, sku)

    if fresh(l1.get(key)):
        return l1.value

    result = redisBulkhead.execute(
        () -> redis.get(key) with client timeout
    )

    if result == VALID_HIT:
        l1.populateWithRemainingFreshness(key, result)
        return result.value

    if result == MISS:
        return joinSingleFlight(key, () ->
            originBulkhead.execute(
                () -> loadAuthoritativeWithDeadline(key)
            )
        )

    if result == REDIS_ERROR:
        if fallbackToOriginAllowed
           and originBudgetAvailable:
            return joinSingleFlight(key, () ->
                originBulkhead.execute(loadAuthoritative))
        else:
            rejectOrDegrade()

    // Khi có result: kiểm tra identity/version/freshness;
    // publish có điều kiện, không ghi lùi.
```

Các hàm `fresh`, `joinSingleFlight`, `execute` và `populateWithRemainingFreshness` là **pseudocode API của ứng dụng**, không phải methods mặc định của Redis/Resilience4j.

### 17.1. Vì sao Redis và DB nên có budget tách biệt?

Nếu Redis timeout ở 100 requests:

- Redis bulkhead giới hạn tối đa số Redis commands in-flight.
- Origin bulkhead đảm bảo chỉ một số fallback loads được phép gọi DB.
- Requests còn lại fail fast/degrade theo SLO, không chiếm DB pool rồi chờ quá hạn.
- Các request quan trọng dùng một reserved budget khác có thể tiếp tục.

Một semaphore chung cho cả Redis GET lẫn DB fallback có thể khiến Redis timeout chiếm hết permits, làm DB recovery cũng bị tê liệt.

### 17.2. Redis errors không đồng nghĩa misses

Nếu Redis timeout, đó là **ERROR**, không phải MISS. Cấu hình fallback nên phân biệt:

- MISS: key không có, source load bình thường theo budget.
- ERROR: backend cache đang có sự cố, nên mở breaker/giảm retry.
- STALE: có data nhưng đã quá `validUntil`, không tùy tiện phục vụ.
- FORBIDDEN: auth không cho phép, tuyệt đối không tải/trả private snapshot nhờ cache.

### 17.3. Chú ý local L1 stale

Nếu Pod B có Caffeine v41 trong lúc Redis đã cập nhật v42, Pod B có thể HIT L1 và **không vào Redis bulkhead**. Bulkhead bảo vệ tài nguyên nhưng **không sửa freshness**. Cần sourceVersion, TTL, invalidation event/epoch hoặc critical read revalidation.

## 18. Bảo vệ database đúng mức: connection pool và bulkhead

Giả sử HikariCP pool cho service có 32 connections. Có nên đặt origin bulkhead bằng 32?

Không nhất thiết. Phải xem:

- Các query khác cần kết nối cùng pool.
- Transaction duration và pool checkout wait.
- Một API có thể giữ nhiều connection theo đường gọi?
- Pool size phân bổ cho 10 pods khác nhau → tổng 320 connections, còn database max_connections và các clients khác.
- DB CPU/IO/locks có thể bão hòa **trước khi** hết connections.

### 18.1. Ví dụ phân ngân sách

```text
HikariCP maximumPoolSize trên mỗi pod: 32

Khối lượng online quan trọng:
  reserve 8 concurrent slots tương đương để không bị starve

Cache-miss product queries:
  origin bulkhead maxConcurrentCalls = 16

Batch/report:
  bulkhead = 4

Phần còn lại:
  transaction/application overhead và headroom
```

Đây chỉ là một **phương án phân bổ đầu tiên**. Các ngân sách không tự tạo ra partition cứng trong cùng JDBC pool; nếu phần khác lấy toàn bộ connections trước, các slots logic không còn ý nghĩa. Cô lập thực sự có thể cần **pool riêng**, admission chung hoặc QoS ở nguồn.

### 18.2. Acquire permit trước JDBC connection

Một flow tốt:

```text
Cache MISS
    -> source bulkhead permit
    -> acquire JDBC connection / transaction begin
    -> run query với statement/query timeout
    -> close connection / complete work
    -> release permit
```

Không giữ DB connection rồi chờ 500 ms để lấy origin permit; đó là inversion gây lãng phí capacity.

### 18.3. DB concurrency khác rate limit

Có 16 in-flight queries mỗi pod nhưng 20 pods → tối đa 320 queries concurrent **chỉ tính service này**, chưa kể ứng dụng khác. Nếu DB chỉ chịu 120 tốt, per-pod gate chưa đạt mục tiêu. Cần áp tổng budget động/phân quyền hoặc distributed queue/admission ở một nơi đáng tin.

## 19. Redis client và thread/connection semantics

Redis async client như Lettuce có thể multiplex nhiều commands trên connection, trong khi Jedis/pool và các client wrappers có mô hình khác. Vì vậy:

- `maxConcurrentCalls=40` **không có nghĩa** “40 TCP connections”.
- Redis client command queue có thể chứa nhiều pending commands.
- Client event-loop threads có thể bị ảnh hưởng nếu code block ngay trên loop.
- Network timeout có thể để lại pending operations tùy driver.
- Pipeline/batching có thể giảm round trips nhưng tăng batch size và tail latency.

**Đo số commands in-flight và Redis queue/latency thật**, không suy đoán từ connection count.

### 19.1. Chọn bulkhead theo thao tác

`GET` small keys, `MGET` 1.000 large values và Lua script đắt không có cùng resource cost. Có thể tách ngân sách hoặc thêm **weighted cost admission** nếu một request nặng tiêu thụ nhiều hơn một slot tương đương.

### 19.2. Không để Redis bulkhead làm “đổ tải nguyên xi sang DB”

Nếu Redis errors khiến 40 concurrent GET đều lập tức fallback DB, origin cần budget riêng. Nếu không, bulkhead Redis chỉ chuyển tắc nghẽn sang nơi khác.

## 20. Deadline, cancellation và bounded queue

Một request có deadline 300 ms, đi qua:

```text
Auth/validation:       20 ms
Caffeine lookup:        1 ms
Redis timeout budget:  60 ms
Origin loading budget: 150 ms
Mapping/response:      30 ms
Reserve/jitter:        39 ms
Total:                300 ms
```

Đây là **budget minh họa**, không phải phép cộng động đảm bảo chính xác; queue wait, network và GC biến thiên.

### 20.1. Deadline tổng, không phải từng tầng tự đặt 300 ms

Nếu Redis timeout 300 ms rồi DB timeout 300 ms rồi retry 300 ms, một request có thể chờ gần 900 ms, vượt deadline ban đầu.

Một kế hoạch tốt:

1. Nhận deadline tổng của request.
2. Cấu hình max wait/acquire theo remaining deadline.
3. Redis client timeout nằm trong budget.
4. Nếu Redis lỗi, chỉ fallback khi còn đủ budget và origin permit.
5. Khi caller cancelled, dừng công việc không cần thiết nếu client/source hỗ trợ.
6. Không cache một partial/error result như thành công.

### 20.2. Queue wait không được ẩn trong “source latency”

Khi dashboard chỉ đo `database.execution_ms`, một request có thể:

```text
Wait bulkhead: 100 ms
Wait connection: 80 ms
Run SQL: 10 ms
Serialize: 5 ms
-------------------
Total: 195 ms
```

Nếu chỉ báo SQL 10 ms, đội ngũ dễ cho rằng database rất khỏe trong khi caller gần timeout. Đo riêng **permit wait, queue depth, pool checkout wait và execution time**.

### 20.3. Hàng đợi không giới hạn là lỗi kiến trúc chịu lỗi

Một queue dài làm ba điều:

- Giữ bộ nhớ/threads và metadata.
- Tăng độ trễ trước khi bắt đầu, khiến request không còn giá trị khi được xử lý.
- Gây “delayed overload”: khi source hồi phục, hàng nghìn tasks quá hạn đồng loạt chạy.

Do đó ưu tiên **small bounded queue hoặc no queue**, tùy SLO, và admission phản ánh remaining deadline.

## 21. Cô lập theo tenant và lớp ưu tiên

Một tenant A có thể bắn 10.000 query requests/s trong khi tenant B chỉ có 100/s. Nếu mọi thứ dùng chung gate 20 permits, A có thể chiếm gần toàn bộ, khiến B bị reject.

### 21.1. Thiết kế ngân sách tầng

```text
Global source budget: 100 concurrent
    |
    +-- Reserved critical traffic: 30
    +-- Interactive reads:         50
    +-- Background/report:         20

Interactive reads:
    per-tenant cap hoặc weighted fair admission
```

Không nhất thiết tạo một semaphore cho mọi tenant nếu số tenants hàng triệu; có thể dùng tenant class, bounded admission registry hoặc fair scheduler được giới hạn memory.

### 21.2. Đề phòng idle capacity bị lãng phí

Một fixed partition quá cứng có thể làm background jobs không dùng 20 permits trong khi interactive overloaded. Có thể cho phép **borrowing** với trần và điều kiện reclaim, nhưng phải kiểm thử fairness và ưu tiên cho critical traffic.

### 21.3. Per-tenant và global cả hai cần thiết

Nếu mỗi tenant có 10 permits nhưng 1.000 tenants cùng active, global vẫn có thể là 10.000 concurrent loads. Cần **global cap** bên ngoài các tenant caps.

Ngược lại, global cap không tự ngăn một tenant chiếm hết capacity.

## 22. Retry, circuit breaker và bulkhead: thứ tự ảnh hưởng tài nguyên

Một lời gọi có retry có thể được trang trí theo hai cách khái niệm:

**A — Bulkhead bao toàn chuỗi retries:**

```text
acquire permit
    attempt 1
    backoff
    attempt 2
release permit
```

Ưu điểm: tổng số retrying operations đồng thời bị giới hạn. Đánh đổi: permit bị giữ cả trong backoff, làm giảm throughput.

**B — Retry bao từng attempt được bulkhead bảo vệ:**

```text
attempt 1: acquire -> call -> release
backoff (không giữ permit)
attempt 2: acquire -> call -> release
```

Ưu điểm: không giữ permit khi ngủ giữa attempts. Đánh đổi: rất nhiều request chờ backoff có thể đồng thời tái thử và gây burst; cần **retry budget, jitter, deadline và rate limit**.

### 22.1. Không retry BulkheadFullException vô hạn

Nếu gate đã full, request retry ngay lập tức chỉ tạo vòng quay CPU/queue. Với policy retry:

- Phân biệt transient network failures và overload rejection.
- Không retry 4xx domain/authorization errors.
- Giới hạn attempts và thời gian tổng.
- Backoff có jitter nếu có ích.
- Tôn trọng `Retry-After` nếu server cung cấp hợp lệ.
- Không retry một side effect không idempotent nếu chưa có idempotency contract.

### 22.2. Circuit breaker bảo vệ theo sức khỏe downstream

Breaker có thể ngừng gọi nguồn khi timeout/error tăng; bulkhead giữ số in-flight bounded **trước khi** breaker mở và trong các giai đoạn half-open. Cả hai phối hợp nhưng có policy khác nhau.

Khi dùng annotation Resilience4j với `@Retry`, `@CircuitBreaker`, `@Bulkhead`, `@TimeLimiter`, cấu hình aspect order có thể ảnh hưởng ai bọc ai; test **hành vi thật** chứ không đoán.

## 23. Fallback: giảm chức năng nhưng giữ tính đúng đắn

Khi source bulkhead đầy, có các lựa chọn tùy endpoint:

| Loại dữ liệu/operation | Fallback khả thi | Điều phải giữ |
| --- | --- | --- |
| Public catalog browse | Stale snapshot trong grace window đã phê duyệt | Không vượt hard security/freshness SLA |
| Product image/public document | CDN/object-store cached bytes | Cache key/version đúng |
| Recommendation feed | Ít kết quả hơn hoặc default public list | Không tiết lộ user-specific content |
| Search tùy ý | 503/partial explicit nếu UI hỗ trợ | Không biến lỗi thành empty result hoàn chỉnh |
| Checkout price validation | Reject/defer hoặc authoritative check được bảo vệ | Không chấp nhận giá stale như quyết định cuối |
| Permission check | Fail-safe hoặc authorization protocol mạnh được định nghĩa | Không bypass access control |
| Config critical | Last-known-good có version/validUntil được quản lý | Không dùng config đã bị revoke |
| Telemetry background refresh | Skip/defer task có giới hạn | Không làm mất event nghiệp vụ cần durable |

### 23.1. Fail-open và fail-closed

**Fail-open** trong cache context thường là “cache lỗi thì đọc nguồn”. Nhưng nếu nguồn cũng đang quá tải, fail-open không giới hạn là **cơ chế khuếch đại lỗi**.

**Fail-closed** có thể là trả 503 khi không thể xác thực dữ liệu/permission. Với product catalog public và SLA cho phép, stale fallback có thể giảm lỗi. Quyết định thuộc **domain contract**, không phải một flag chung cho toàn service.

### 23.2. Không cache kết quả fallback như nguồn authoritative

Nếu source timeout rồi ứng dụng trả:

```json
{
  "status": "DEGRADED",
  "items": [],
  "reason": "UPSTREAM_UNAVAILABLE"
}
```

Không được âm thầm ghi `[]` vào query cache như một EMPTY result nguồn đã xác nhận. Cần phân biệt:

```text
FOUND / EMPTY / NOT_FOUND  (logical result)
STALE                     (cached but not fresh)
ERROR / OVERLOADED        (infrastructure outcome)
FORBIDDEN                 (authorization)
```

## 24. Invalidation và stale refill vẫn phải kiểm soát

Bulkhead giới hạn số source loads nhưng không đảm bảo dữ liệu mới:

```text
T1 Loader A đọc source Product v41 và giữ 1 origin permit
T2 Writer commit Product v42 + invalidation
T3 Loader B đọc v42 và ghi cache
T4 Loader A hoàn tất, cố put v41
```

Nếu `cache.put`/Redis `SET` unconditional, cache có thể **lùi từ v42 về v41**.

### 24.1. Bảo vệ phiên bản

- Entity cache: conditional publication theo `sourceVersion`.
- Query result: generation/indexRevision cho membership/order/count.
- Loader gắn với generation đã chọn, không publish result cũ vào namespace mới.
- Redis compare-and-publish nguyên tử trong key/slot phù hợp khi dùng script.
- Cache entry đã evict có thể mất version; nếu cần monotonic invariant mạnh, dùng watermark/tombstone/generation đáng tin.
- Invalidation event duplicate/out-of-order phải được xử lý idempotent.
- Với critical reads, có thể cần authoritative source/revalidation.

### 24.2. Không kéo dài TTL khi chuyển Redis sang Caffeine

```text
T0: Redis L2 lưu v41, hard deadline T0 + 60s
T+55: Pod mới copy v41 vào Caffeine L1
```

Nếu Caffeine cấp full TTL 60s từ T+55, nó có thể trả v41 đến T+115 — vượt hard freshness.

```text
remainingHardTtl = max(0, sourceDeadline - now)
l1Ttl = min(configuredL1Ttl, remainingHardTtl)
```

Bulkhead đúng mà TTL sai vẫn phục vụ dữ liệu không đúng. Không xem cache HOT là bằng chứng freshness.

### 24.3. Bulkhead không bảo đảm sự kiện invalidation được phát sau commit

Một lỗi khác không thuộc concurrency là **DB đã commit v42 nhưng process crash trước khi phát sự kiện xóa cache**. Dù source bulkhead chỉ cho phép 24 calls cùng lúc, các pod khác vẫn có thể giữ Caffeine/Redis v41 nếu không có protocol phát hiện thay đổi.

Với hệ thống yêu cầu invalidation đáng tin:

1. Ghi thay đổi dữ liệu **và outbox record trong cùng transaction database**.
2. Chỉ sau commit, dispatcher/CDC phát sự kiện `ProductChanged(tenant, sku, version=42)`.
3. Consumer invalidation xử lý idempotent, có retry và theo dõi lag/dead-letter.
4. Cache reader kiểm tra `sourceVersion`/`validUntil` hoặc generation khi SLA yêu cầu.
5. Nếu event lag hoặc mất, TTL hard deadline và reconciliation phải giữ mức stale đã chấp nhận.

`@TransactionalEventListener(phase = AFTER_COMMIT)` có thể giúp chạy callback sau commit ở trong process, **nhưng không tự là durable outbox** khi process crash. Outbox cũng **không làm DB và Redis thành một transaction ACID chung**: vẫn cần kiểm soát thứ tự version, retry và fallback.


## 25. Từ “per-pod gate” tới “fleet-wide source budget”

Một Resilience4j `Bulkhead` instance được tạo trong từng Spring Boot pod thường chỉ biết concurrency của **pod đó**.

Ví dụ:

```text
12 pods
productOrigin.maxConcurrentCalls = 24 / pod

Worst-case simultaneous source loads
= 12 × 24 = 288
```

Nếu database chỉ chịu an toàn 100 concurrent queries, local config 24 là quá rộng toàn fleet.

### 25.1. Những cách tiếp cận

- **Per-pod limits có điều chỉnh theo deployment replicas** và có headroom, khi topology được kiểm soát.
- **Distributed admission/lease** ở một coordinator đáng tin, với timeout/fencing/recovery.
- **Source-side limits** tại API gateway, database proxy hoặc service sở hữu nguồn.
- **Dedicated worker/queue architecture** với bounded concurrency.
- **Per-priority reserves** tại nguồn để các call quan trọng không bị workload phụ lấn át.

Không dùng một Redis counter increment/decrement đơn giản như hard distributed semaphore mà không xử lý crash, TTL, lease expiry, lost release, fencing và split-brain/failover.

### 25.2. Distributed limit có failure mode riêng

Một distributed permit không được release khi pod crash có thể làm hệ thống **tự khóa**. Lease tự hết hạn giúp phục hồi nhưng có thể làm hai chủ thể cùng nghĩ mình có quyền khi old worker vẫn chạy.

Khi cần bảo vệ **correctness**, downstream nên chấp nhận fencing token hoặc sourceVersion để loại kết quả/write của chủ sở hữu cũ. Concurrency coordination và data version phải nhất quán.

### 25.3. Bảo vệ ở source vẫn quan trọng

Ngay cả khi service A có limit, service B/C hoặc batch import vẫn có thể làm database quá tải. Nguồn cần capacity plan/monitoring tổng, không giao hết trách nhiệm cho một client.

## 26. Observability: đo “được bảo vệ” chứ không chỉ “thất bại ít”

Các metric gợi ý (tên minh họa; có thể khác tên Micrometer/Resilience4j thực tế):

```text
cache_l1_hit_total
cache_l1_miss_total
cache_l2_hit_total
cache_l2_miss_total
cache_l2_error_total

bulkhead_available_concurrent_calls
bulkhead_max_allowed_concurrent_calls
bulkhead_calls_permitted_total
bulkhead_calls_rejected_total
bulkhead_acquire_wait_seconds
bulkhead_active_calls
threadpool_bulkhead_queue_depth

origin_load_total
origin_load_duration_seconds
origin_active_requests
origin_connection_pool_wait_seconds
origin_qps
api_request_duration_seconds
api_overload_response_total
stale_fallback_total
invalidation_lag_seconds
version_regression_prevented_total
```

### 26.1. Điều tra qua dashboard

| Dấu hiệu | Có thể đang xảy ra | Cần xem thêm |
| --- | --- | --- |
| Redis timeout tăng | Redis/network/queue overload | L2 error, latency, client pending |
| Origin rejection tăng | Gate chặn nguồn như thiết kế | API 503, source CPU, origin queue |
| L1 hit tăng nhưng source sai | Stale L1 | SourceVersion/invalidation lag |
| Acquire wait p99 tăng | Đang chờ permits | Caller deadline/queue depth |
| DB pool wait tăng | Cạn connections/transactions dài | Active source calls, transaction scope |
| Source QPS tăng sau Redis outage | Fallback bắn tải | Bulkhead reject + limiter |
| Queue sâu nhưng active threads thấp | Executor config/blocked tasks | Thread dumps/cancellation |
| Cache cold-start kéo dài | Autoscaling/prewarm kém | L1 miss, L2 health, origin QPS |
| 429/503 tăng nhưng p99 giảm | Load shedding đang làm việc | SLO thành công, user retry outcomes |
| Một tenant chiếm đa số permits | Noisy neighbor | Per-tenant budget/fairness |
| Fallback stale tăng | Degrade nhiều | Hard freshness, business correctness |

### 26.2. Mẫu số khi tính hit rate

Nếu có 10.000 reads tới app, L1 hit 8.000 và L2 hit 1.500 trên 2.000 L1 misses:

```text
L1 hit rate = 8.000 / 10.000 = 80%

L2 conditional hit rate = 1.500 / 2.000 = 75%

Origin avoidance (giả định một request một logical load)
= (8.000 + 1.500) / 10.000
= 95%
```

Không cộng 80% + 75% = 155%, và **không** suy từ hit rate 95% rằng 500 origin misses còn lại không cần bulkhead.

### 26.3. Label cardinality

Metrics nên dùng labels có cardinality thấp: `bulkhead_name`, `dependency`, `outcome`, `service`, `environment`, `query_class`. Không gắn raw tenant IDs/hàng triệu cache keys/user tokens làm labels.

Nếu dùng Micrometer/Actuator, xác minh meter names và tags theo dependencies/versions thật, không giả định các tên ở trên tự xuất hiện.

## 27. Kế hoạch tuning với load test

Một vòng thử nghiệm có kiểm soát:

1. **Baseline**: origin QPS, Redis latency/error, DB CPU, connection wait, API p95/p99.
2. Tách traffic lớp: public catalog, checkout, report, refresh và tenants.
3. Đo source safe concurrency và latency distribution.
4. Đặt source bulkhead fail-fast nhỏ hơn safe budget theo pod/fleet.
5. Thêm Redis bulkhead riêng để giới hạn pending lookups.
6. Thêm single-flight cho hot keys và origin concurrency/rate limits cho distinct keys.
7. Kiểm tra timeouts/deadlines/queue lengths.
8. Chạy warm steady state, cache cold, Redis 100% errors và source slowdown.
9. Quan sát các SLO cả thành công và rejection: có bảo vệ core routes không?
10. Tăng dần permits nếu source còn headroom và tail latency/reject không quá cao.
11. Cập nhật limit khi số pod thay đổi; nếu không ổn định, chọn global admission.
12. Có feature flag/rollback, không để tắt bulkhead thành unlimited load mặc định.

### 27.1. Chọn điểm vận hành

Mục tiêu không phải đạt **0 rejection trong mọi traffic burst**; điều đó có thể cần unbounded queue, làm p99 và outage dài hơn. Mục tiêu là:

- Healthy traffic hoàn thành trong SLO.
- Overload được loại sớm và phân bổ công bằng.
- Nguồn và critical routes tiếp tục có khả năng phục vụ.
- Tài nguyên phục hồi nhanh khi traffic/lỗi giảm.

### 27.2. So sánh trước và sau

| Tình huống | Không bulkhead | Có bulkhead và giới hạn |
| --- | --- | --- |
| Redis healthy, cache warm | Nhanh | Gần tương đương nếu gate đặt đúng |
| Redis timeout, L1 warm | Có nguy cơ burst DB | Fallback DB trong budget, phần dư reject/degrade |
| L1+L2 cold | DB stampede | Single-flight + origin gate |
| Source chậm 10× | Pool/thread queue tăng | Active calls giới hạn, reject sớm |
| Report query 3 giây | Có thể chặn product reads | Separate report bulkhead |
| Một tenant traffic 100× | Chiếm shared capacity | Tenant cap + global budget |
| Pod count tăng 3× | Nguồn in-flight tăng 3× | Limit budget điều chỉnh/global |
| Loader cũ ghi trễ | Stale refill | Vẫn cần version/fencing ngoài bulkhead |

## 28. Kiểm thử Java: semaphore không vượt giới hạn

Một ví dụ JUnit 5 minh họa dùng `Semaphore` trực tiếp để kiểm tra property “không vượt hai concurrent source calls”. Ở production, cũng cần test lớp Resilience4j/Spring thực tế.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ConcurrencyGateTest {
    @Test
    void neverEntersSourceMoreThanTwoAtOnce() throws Exception {
        Semaphore permits = new Semaphore(2);
        CountDownLatch twoStarted = new CountDownLatch(2);
        CountDownLatch releaseSource = new CountDownLatch(1);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            Callable<Boolean> load = () -> {
                if (!permits.tryAcquire()) {
                    return false; // Rejected.
                }
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                twoStarted.countDown();

                try {
                    if (!releaseSource.await(
                            2, TimeUnit.SECONDS)) {
                        throw new TimeoutException("fixture timeout");
                    }
                    return true;
                } finally {
                    active.decrementAndGet();
                    permits.release();
                }
            };

            Future<Boolean> a = pool.submit(load);
            Future<Boolean> b = pool.submit(load);

            assertTrue(twoStarted.await(
                    1, TimeUnit.SECONDS));

            Future<Boolean> c = pool.submit(load);
            assertFalse(c.get(1, TimeUnit.SECONDS));

            releaseSource.countDown();
            assertTrue(a.get(1, TimeUnit.SECONDS));
            assertTrue(b.get(1, TimeUnit.SECONDS));
            assertEquals(2, peak.get());
            assertEquals(2, permits.availablePermits());
        } finally {
            releaseSource.countDown();
            pool.shutdownNow();
        }
    }
}
```

**Lưu ý test:** thread scheduling/CI máy chậm có thể cần điều chỉnh fixture deadlines; test sử dụng latch để hạn chế race, nhưng vẫn phải kiểm tra test không flaky. `Future.get`/`await` có timeout để tránh treo vô hạn.

### 28.1. Test Resilience4j thay vì chỉ custom semaphore

Một integration test tốt phải chứng minh:

- `maxConcurrentCalls` được áp dụng thật.
- Calls thứ N+1 bị reject/fallback đúng exception/status.
- Permit được release khi source throw, timeout hoặc cancel theo contract.
- Metrics reflect permitted/rejected correctly.
- Spring proxy/annotation thực sự chạy.
- Với Caffeine cache HIT, **origin bulkhead không acquire**.

### 28.2. Không chỉ test 2 concurrent keys

Thử thêm:

- 1.000 requests **cùng key** (single-flight).
- 1.000 requests **khác key** (global source cap).
- 50% requests bị caller cancel khi đang chờ.
- Source query duration theo heavy-tail.
- Redis outage trong lúc L1 cold.
- Database pool/connection limit thấp hơn tổng concurrent calls của pods.

## 29. Ma trận fault injection cho cache + bulkhead

| Kịch bản | Điều kiện PASS |
| --- | --- |
| Redis GET timeout 100% | Redis bulkhead giới hạn in-flight; DB fallback vẫn bounded |
| Redis MISS bình thường | Không bị coi là ERROR, origin load theo budget |
| Caffeine HIT 95% | Không chiếm origin permits |
| Source chậm 10× | Active loads không vượt cap; bounded wait |
| Hot key expire | Single-flight gom loaders trong phạm vi hỗ trợ |
| Nhiều distinct keys MISS | Origin concurrency cap và rate limiter làm việc |
| 20 pods cùng cold start | Fleet-wide load trong safe source budget |
| Background refresh flood | Không ăn hết critical request permits |
| Tenant A traffic tăng 100× | Tenant B vẫn có reserved/fair capacity |
| Caller deadline 200 ms | Không còn tasks vô ích chạy quá budget nếu cancellation hỗ trợ |
| Bulkhead full | 503/429/degrade đúng contract; không ghi NOT_FOUND |
| Source throw exception | Không leak permits |
| ThreadPool queue full | Rejection rõ; không unbounded memory |
| Retry-on-overload | Attempts và backoff bị giới hạn |
| Circuit breaker opens | Không tiếp tục load nguồn vô ích |
| Redis failover | ERROR metrics riêng MISS; recovery có budget |
| Cache invalidated sau commit | Events/TTL bảo đảm freshness contract |
| Loader v41 tới sau v42 | Conditional publish không ghi lùi |
| Pod B giữ Caffeine v41 | Cross-pod invalidation/source deadline kiểm soát |
| L2 value gần hết hạn copy L1 | Không reset hard source TTL |
| Authorization DENY trên hot cache | Không trả dữ liệu riêng tư |
| Query result stale membership | Không coi entity detail fresh là query page đúng |
| Source NOT_FOUND | Negative TTL/invalidation đúng, không cache TIMEOUT |
| HTTP 503 dưới overload | Không bị CDN cache như response công khai dài hạn sai |
| Metrics overload | Reject, queue, source QPS và p99 thể hiện rõ tác dụng |

### 29.1. Cần test toàn đường, không chỉ một bean

Một test đơn vị có `Bulkhead.of(...)` không chứng minh:

- `@Cacheable` đã intercept qua Spring proxy.
- Redis client timeout thực sự nằm trong deadline.
- Pod A/B không vượt global DB concurrency.
- Một worker cũ không publish stale cache value.
- CDN không cache lỗi overload hoặc thông tin người dùng.

Dùng integration test với Spring context và Redis/test service, sau đó chạy fault/load test nhiều instances ở staging.

## 30. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đặt origin bulkhead bao cả cache HIT | HIT chiếm slots, miss bị reject | Gate chỉ trong loader |
| Acquire permit trước single-flight rồi chờ | Followers ăn hết permits | Coalesce trước, loader acquire |
| Unbounded queue trước bulkhead | Hàng nghìn requests vẫn tích tụ | Bounded admission trước queue |
| No timeout trong source call | Permit bị giữ mãi | Client timeout/deadline |
| Chỉ dùng connection pool như bulkhead | Nhiều threads vẫn chờ connection | Admission trước checkout |
| Redis lỗi thì gọi DB vô giới hạn | Thác đổ sang database | Origin gate, rate limit, breaker |
| Mỗi pod limit 100, 50 pods | 5.000 concurrent tới nguồn | Fleet-wide budget |
| Rate limit coi là concurrency limit | Slow requests tích lũy | Cần in-flight cap |
| Bulkhead coi là circuit breaker | Gọi nguồn lỗi liên tục trong slots | Breaker theo health |
| Single-flight coi là global limit | Nhiều keys khác nhau vẫn quá tải | Global origin cap |
| Retry `BulkheadFullException` ngay | CPU/retry storm | Fail fast, retry budget+jitter |
| ThreadPoolBulkhead queue vô hạn | Memory/latency bùng nổ | Queue capacity hữu hạn |
| Blocking `Future.get` trên event-loop | Event-loop nghẽn | Async/non-blocking pipeline |
| Redis connection count = command concurrency | Điều chỉnh sai limit | Đo client pending operations |
| Trả [] khi bulkhead full | Sai dữ liệu, cache thành empty | Error/degraded outcome rõ |
| Fallback stale không check quyền | Data leak | Auth/freshness contract |
| Bulkhead đủ rồi bỏ version check | Stale refill | SourceVersion/generation/fencing |
| L1 copy full TTL từ L2 cũ | Source age vượt SLA | Remaining hard TTL |
| Chỉ đo hit rate | Không thấy rejection/source overload | Per-tier metrics + p99 |
| Không tách foreground/background | Refresh chiếm slots online | Isolation theo class |
| Fixed per-tenant caps không có global | Tổng loads vẫn vượt source | Global + tenant limits |
| Cấu hình annotation nhưng self-invocation | Gate không chạy | Test proxy qua context |
| Transaction mở trước permit wait | Giữ DB connection khi bị reject | Gate trước resource acquire |
| Không release permit on exception | Capacity giảm dần về 0 | `finally`/decorator |
| Lease hết hạn nhưng old worker ghi | Race gây inconsistency | Fencing/version |
| Cache overload HTTP response dài hạn | CDN giữ 503/429 ngoài ý muốn | Header/status cache policy rõ |

## 31. Checklist thiết kế bulkhead cho caching

Trước khi rollout, trả lời:

1. **Nguồn nào cần bảo vệ?** Redis, DB, external API, search, report?
2. **Class nào có thể ảnh hưởng lẫn nhau?** Foreground, background, tenants, critical routes?
3. **Đơn vị đo in-flight?** Commands, SQL statements, HTTP calls, logical loads?
4. **Source safe concurrency?** Đã đo dưới normal và degraded latency chưa?
5. **Số pods?** Local maxConcurrentCalls nhân lên toàn cụm có vượt budget không?
6. **Ngân sách connections/threads?** Đã chừa headroom cho những workload khác?
7. **Acquisition order?** Có giữ permit khi chờ single-flight hoặc connection sai vị trí?
8. **Queue?** Số waiters/tasks được giới hạn ở đâu?
9. **Deadline?** Client, Redis, source, permit wait có chia sẻ budget không?
10. **Retry?** Attempts/backoff/jitter có tránh khuếch đại tải không?
11. **Breaker?** Redis/source outage có được ngừng gọi khi không thể phục hồi ngay?
12. **Fallback?** Giá trị nào được phép stale, endpoint nào phải fail safe?
13. **Key/scope?** Tenant, authorization và query identity đã đúng trước coalescing?
14. **Freshness?** SourceVersion, validUntil, TTL còn lại có được kiểm tra?
15. **Invalidation?** Event after commit, cross-pod L1 và Redis có đảm bảo SLA?
16. **Error classification?** MISS, NOT_FOUND, ERROR, STALE, FORBIDDEN, OVERLOADED tách riêng?
17. **Metrics?** Permits available/used, rejected, queue wait, origin QPS, API p99?
18. **Fault tests?** Redis timeout, source slowdown, cold start, loader race, multi-pod?
19. **Rollback?** Có cách tắt/điều chỉnh gate mà không mở nguồn ra unlimited load?
20. **Business impact?** Những request nào được ưu tiên, những request nào có thể shed?

## 32. Bài tập tình huống tổng hợp

Một hệ thống bán hàng có **12 pod Spring Boot**, mỗi pod dùng **Caffeine L1** và Redis L2 dùng chung. PostgreSQL chịu được an toàn khoảng **120 concurrent product read queries** trên toàn môi trường sau khi đã chừa ngân sách cho giao dịch ghi. Mỗi pod có HikariCP pool tối đa 24 connections; endpoint catalog có 20.000 QPS.

Số liệu lúc khỏe (giả định):

```text
L1 hit rate:                95%
L2 conditional hit rate:    80%
Origin average latency:    40ms
Redis median latency:      2ms
App p99:                   70ms
```

Hệ thống gặp hai sự cố:

- Redis timeout 100% trong 2 phút.
- Một rolling deployment làm 6 pod mới có L1 lạnh.

Developer dự định:

```text
Redis Bulkhead maxConcurrentCalls = 500 trên mỗi pod
Origin Bulkhead maxConcurrentCalls = 24 trên mỗi pod
Retry mọi Redis error tối đa 5 lần không backoff
Caffeine @Cacheable(sync=true) cho mọi query
Nếu DB bulkhead full thì trả Product NOT_FOUND
ThreadPoolBulkhead queueCapacity = 100000
Không có sourceVersion hoặc hard freshness
```

### 32.1. Câu hỏi

1. Giải thích bulkhead bảo vệ tài nguyên theo cơ chế nào; nó có tạo thêm DB capacity không?
2. Phân biệt concurrency limit với rate limiter và circuit breaker.
3. Với 20.000 QPS, L1 hit 95%, L2 conditional hit 80%, có bao nhiêu logical origin misses/s lúc khỏe?
4. Nếu Redis lỗi và L1 còn nóng 95%, bao nhiêu logical requests/s có thể tìm tới fallback DB trước các giới hạn?
5. Khi 6 pod L1 lạnh, vì sao source load có thể cao hơn rất nhiều so với trạng thái khỏe?
6. Tại sao Origin Bulkhead 24/pod trên 12 pods có thể vượt global budget 120?
7. Với mean source latency 40ms và global source concurrency 120, trần throughput lý thuyết theo công thức đơn giản là bao nhiêu calls/s?
8. Nếu source latency tăng lên 200ms, trần throughput lý thuyết theo cùng công thức giảm còn bao nhiêu?
9. Tại sao không nên đặt origin permit bao quanh cả Caffeine HIT?
10. Khi 500 callers cùng cache key miss, vì sao nên single-flight trước origin bulkhead?
11. Nếu 500 callers mang 500 keys khác nhau, single-flight giúp được bao nhiêu về tổng load?
12. Vì sao Redis bulkhead 500/pod có thể chưa bảo vệ Redis client/threads tốt?
13. 5 retries không backoff trong Redis outage có nguy cơ gì?
14. Vì sao `queueCapacity=100000` không phù hợp với request deadline vài trăm milliseconds?
15. Nếu trả NOT_FOUND khi bulkhead full, điều gì xảy ra với tính đúng đắn và negative cache?
16. Chọn một chính sách phù hợp cho catalog browse khi origin gate full; checkout price confirm có được dùng cùng fallback không?
17. `@Cacheable(sync=true)` có đảm bảo toàn 12 pod chỉ có một loader cho một key không?
18. Cho 1.000 keys khác nhau miss đồng thời, cần dùng cơ chế nào ngoài single-flight?
19. `maxConcurrentCalls` theo pod cần điều chỉnh thế nào khi autoscale từ 12 lên 24 pods?
20. Tại sao Redis timeout phải được ghi là ERROR chứ không phải cache MISS?
21. Bulkhead có ngăn loader v41 ghi đè v42 khi hoàn tất muộn không? Cần thêm gì?
22. Nếu Redis value chỉ còn 5 giây hard TTL, L1 có được cấp TTL mới 2 phút không?
23. Một permission-check method đặt trong `@Cacheable` body có thể bị bỏ qua thế nào khi HIT?
24. Đề xuất ba bulkheads/partitions cho Redis GET, product DB load và background report.
25. Nêu các chỉ số bắt buộc để đánh giá bulkhead đang có tác dụng.
26. Đề xuất ít nhất tám fault/integration tests trước production.
27. Nếu rejection tăng nhưng database không còn sập và critical checkout vẫn hoạt động, đánh giá thành công ra sao?
28. Khi dùng Resilience4j `@Bulkhead` trong Spring, vì sao phải kiểm thử self-invocation và aspect order?

### 32.2. Gợi ý đáp án

1. Bulkhead chia budget in-flight/threads/queue cho từng nhóm; không tăng sức chứa nguồn.
2. Concurrency limit giữ N active; rate limiter giới hạn tốc độ bắt đầu; breaker ngừng gọi nguồn khi health xấu.
3. 20.000 × 0,05 × 0,20 = **200 logical origin misses/s**.
4. 20.000 × 0,05 = **1.000 requests/s** muốn fallback nếu mọi L1 misses đi nguồn.
5. Pod mới có nhiều L1 misses hơn; nếu L2 cũng timeout, DB phải hấp thụ nhiều hơn, có thể gần incoming requests tới cold pods.
6. 12 × 24 = **288 concurrent loads**, lớn hơn safe global source budget 120.
7. 120 / 0,040 ≈ **3.000 calls/s**, chỉ là trần xấp xỉ lý thuyết nếu nguồn chịu được.
8. 120 / 0,200 ≈ **600 calls/s**; latency xấu làm throughput với cùng concurrency budget giảm.
9. HIT không dùng DB; chiếm slot sẽ làm MISS bị reject không cần thiết.
10. Một loader đại diện nhóm, chỉ loader chiếm permit; followers chờ bounded/deadline.
11. Ít; mỗi distinct key vẫn có loader, cần global origin limiter.
12. 500 × 12 = 6.000 Redis commands in-flight tiềm năng; client pending queue/threads/network có thể quá tải.
13. Retry storm làm tăng commands/connection wait, kéo dài outage; cần budget, backoff+jitter và breaker.
14. Hàng trăm nghìn tasks chờ quá deadline, chiếm memory và gây delayed overload.
15. OVERLOADED không phải NOT_FOUND; có thể cache kết quả âm giả, che lỗi và trả sai dữ liệu.
16. Catalog public có thể stale fallback **nếu** còn trong grace/freshness budget; checkout phải kiểm tra authoritative state hoặc reject/defer.
17. Không. Chỉ có thể gộp within provider/JVM/cache instance phù hợp.
18. Global concurrency/rate limit, bounded queue, admission và optimized origin query.
19. Đặt budget per-pod thấp hơn hoặc dùng global admission; tránh tổng in-flight tăng gấp đôi.
20. ERROR nghĩa cache backend không phản hồi, còn MISS là key không có; fallback/circuit/metrics khác nhau.
21. Không; cần sourceVersion/conditional publish/generation/fencing.
22. Không; remaining hard TTL ≤5 giây hoặc validate hard deadline khi đọc.
23. Interceptor trả cache HIT trước khi body chạy; auth bắt buộc phải ở use case ngoài cached reader.
24. Redis GET gate ~theo client budget; product DB origin gate theo DB safe capacity; report/background gate nhỏ và tách khỏi interactive traffic.
25. Available/active permits, rejections, wait/queue depth, Redis errors, origin QPS, DB pool wait, API p95/p99, 503/429, stale served.
26. Redis outage, L1 cold, source slowdown, same-key stampede, distinct-key flood, multi-pod cap, source exception permit release, cancel/deadline, stale refill, tenant fairness.
27. Có thể là hoạt động bảo vệ đúng nếu rejection đã nằm trong policy và user-critical SLA giữ được; vẫn cần theo dõi retry/user impact.
28. Annotation dựa vào AOP proxy, self-invocation có thể bypass và aspect order quyết định permit bị giữ qua những bước nào.

## Ghi nhớ

**Bulkhead** cô lập tài nguyên để một đường đọc/cache dependency lỗi không kéo sập phần còn lại. **Giới hạn đồng thời** đặt trần cho số lời gọi đang thực thi; **rate limiter** kiểm soát tốc độ bắt đầu; **circuit breaker** giảm gọi nguồn lỗi; **timeout/deadline** chặn việc giữ tài nguyên mãi; **single-flight** gộp các lời gọi cùng cache key. Trong hệ thống **Caffeine L1 → Redis L2 → database/API**, đặt Redis bulkhead ở Redis operations và **origin bulkhead chỉ ở loader sau MISS**, ưu tiên single-flight trước permit và giữ queue bounded; khi cache outage không fallback nguồn vô giới hạn. Một gate local 24/pod trên 12 pods có thể cho tới 288 in-flight — cần xem **ngân sách toàn cụm**. Không nhầm `BulkheadFullException` với NOT_FOUND/MISS, không bỏ qua authorization, không cache lỗi thành dữ liệu thật và không coi bulkhead thay sourceVersion/TTL/invalidation. Đo `rejected`, active permits, wait/queue, origin QPS, connection pool wait, API p95/p99 và stale served để chứng minh hệ thống **chịu lỗi tốt hơn, không chỉ nhanh khi cache còn nóng**.
