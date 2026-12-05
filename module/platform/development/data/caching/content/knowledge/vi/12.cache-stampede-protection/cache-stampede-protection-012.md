# Thiết kế thử lại có giãn cách và tránh khuếch đại tải

## 1. Khi retry biến cache miss thành sự cố toàn hệ thống

Trong chương **Chống dồn tải** thuộc module **DATA_CACHING**, nhiệm vụ không chỉ là giảm số request đọc database khi cache hit. Khi một key nóng hết TTL, Redis gặp lỗi hoặc nguồn dữ liệu timeout, chính các cơ chế **thử lại (retry)** có thể khuếch đại lượng công việc vượt xa traffic gốc.

Giả sử 1.000 request cùng đọc sản phẩm `P123`. Redis chưa có key; mọi request gọi database. Database chậm và 1.000 lời gọi đầu đều timeout. Nếu mỗi request thử lại ngay ba lần nữa, có thể xuất hiện tới **4.000 lần gọi nguồn** trong một khoảng ngắn. DB càng nghẽn, request càng timeout, rồi các tầng lại thử tiếp: đó là **retry storm**.

Kết quả mong muốn của DATA_CACHING là **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Một thiết kế retry tốt phải chống cache stampede, hiểu vai trò của cache key, TTL, eviction, invalidation, Caffeine, Redis và Spring Cache, đồng thời không làm người dùng chờ vô hạn hoặc trả dữ liệu cũ vượt thỏa thuận nghiệp vụ.

Sau bài học, bạn sẽ:

1. Phân biệt **thử gọi lại nguồn**, **đọc lại cache**, **xin lại khóa** và **làm mới nền**.
2. Tính được khả năng **khuếch đại số attempt** khi nhiều tầng độc lập retry.
3. Thiết kế **exponential backoff, full/equal jitter, cap**, max attempts và deadline tổng.
4. Phân loại lỗi được phép retry, kiểm soát `Retry-After` và lệnh ghi có side effect.
5. Kết hợp **retry budget, single-flight, bulkhead, circuit breaker** và fallback hợp lệ.
6. Kiểm thử tải xấu nhất, đo p95/p99, DB QPS, Redis QPS và sự sai lệch phiên bản.

## 2. Bốn hành vi retry phải có hợp đồng khác nhau

| Hành vi | Mục đích | Tải bị tăng nếu lặp liên tục | Giới hạn cần thiết |
| --- | --- | --- | --- |
| **Source retry** | Gọi lại database/API sau lỗi tạm thời | Tăng trực tiếp tải nguồn, connection và I/O | Max attempts, timeout, deadline, retry budget |
| **Cache recheck** | Chờ loader khác nạp xong bằng cách đọc Redis/Caffeine | Tăng QPS cache và số waiter đang giữ tài nguyên | Backoff, jitter, số lượt recheck, wait deadline |
| **Lock acquisition retry** | Chờ quyền nạp cùng một cache key | Tăng QPS lock store, contention | Owner token/lease, deadline, backoff, giới hạn người chờ |
| **Background refresh retry** | Lấy snapshot mới sau lỗi làm mới | Bão tải nền, lấn nguồn của request người dùng | Refresh budget, concurrency, cooldown, TTL/hard deadline |

**Thất bại khi giành khóa không đồng nghĩa database lỗi.** Khi pod B không lấy được lease vì pod A đang nạp cùng key, B nên **chờ và kiểm tra cache**, không biến một lock miss thành ba lần truy vấn database.

**Cache miss không đồng nghĩa Redis unavailable.** `GET` trả “không có key” khác với Redis timeout. Nếu xử lý Redis outage như cache miss rồi mọi pod fallback trực tiếp DB, nguồn có thể sập ngay cả khi dữ liệu vẫn còn trong cache của một số instance.

### Sơ đồ đường đọc được bảo vệ

~~~mermaid
flowchart TD
    A["Request đọc K"] --> B{"Cache có snapshot hợp lệ?"}
    B -->|Có| H["Trả cache hit"]
    B -->|Không| C{"Có loader được điều phối?"}
    C -->|Có| W["Wait/recheck với deadline và jitter"]
    C -->|Không| L["Thử quyền nạp hoặc single-flight"]
    L --> D{"Được phép nạp?"}
    D -->|Không| W
    D -->|Có| F["Double-check cache, rồi gọi nguồn"]
    F --> G{"Nguồn thành công?"}
    G -->|Có| P["Publish với freshness/revision check"]
    P --> H
    G -->|Lỗi| R{"Transient + còn budget/deadline?"}
    R -->|Có| J["Backoff + jitter, thử có điều kiện"]
    J --> F
    R -->|Không| E["Fallback/lỗi theo hợp đồng"]
    W --> T{"Cache có bản hợp lệ?"}
    T -->|Có| H
    T -->|Chưa, còn budget| W
    T -->|Hết budget| E
~~~

Đây là sơ đồ **logic**, chưa mô tả thao tác release khóa hay cập nhật revision. Trong triển khai thực, việc thử lại ở nhánh nguồn phải được giới hạn cả **số attempt lẫn concurrency**; nhánh waiter không được polling không giới hạn.

## 3. Tính mức khuếch đại tải, không chỉ đếm số request

### 3.1. Một tầng retry

Gọi `N` là số request gốc phải tới nguồn và `r` là số lần retry **bổ sung** được phép. Nếu tất cả request thử đủ số lần, giới hạn trên của số lời gọi nguồn là:

\[
A_{\max}=N(1+r)
\]

Ví dụ `N=500`, `r=3`:

\[
A_{\max}=500\times4=2.000\text{ source attempts}
\]

Đây là **worst-case count**, không phải kết quả chắc chắn. Trong thực tế request có thể thành công sớm, deadline hết hoặc retry budget bị từ chối.

### 3.2. Các tầng retry độc lập có thể nhân nhau

Giả sử gateway cho **2 attempts tổng**, service A cho **3 attempts tổng** và service B cho **4 attempts tổng** khi gọi DB:

\[
A_{\max\text{ trên mỗi request gốc}}=2\times3\times4=24
\]

| Cấu hình | Số attempts nguồn tối đa minh họa |
| --- | ---: |
| Không tầng nào retry | 1 |
| Chỉ B retry (4 attempts tổng) | 4 |
| A và B retry | 12 |
| Gateway + A + B retry | 24 |

Nếu nhiều lớp đều có `@Retryable`, HTTP client retry hoặc driver auto-retry, **không thể tính tổng chỉ nhìn một annotation**. Cần vẽ chuỗi calls và phân biệt `maxRetries` với `maxAttempts`: “retry 3 lần” thường tương đương **4 attempts gồm lần đầu**.

### 3.3. Lượng công việc đang chờ cũng là tải

Theo định luật Little ở trạng thái ổn định, dưới các giả định phù hợp:

\[
L=\lambda W
\]

Với tốc độ `\lambda=200` request/giây, thời gian request nằm trong hệ `W=0,5` giây thì trung bình khoảng **100 request đồng thời**. Nếu retry/backoff kéo dài `W` lên 2 giây mà tốc độ đến vẫn như cũ, khoảng **400 request** đồng thời cần tài nguyên. Chỉ giảm DB attempts nhưng giữ hàng nghìn request ngủ trên thread pool cũng có thể phá SLO.

Vì thế luôn quản lý **attempt count, deadline, số loader đang chạy và hàng đợi người chờ**.

## 4. Tại sao retry ngay và fixed delay dễ tạo dồn tải?

### 4.1. Retry ngay

~~~text
t=0ms:   500 request nhận timeout
t=1ms:   500 request retry lần 1
t=2ms:   500 request retry lần 2
t=3ms:   500 request retry lần 3
~~~

Nếu nguồn vừa quá tải, vài mili-giây thường chưa đủ để hồi phục; retry ngay chỉ tiếp tục chiếm connection và CPU.

### 4.2. Delay cố định

~~~text
500 client nhận lỗi cùng lúc, mỗi client chờ 100ms:
t=100ms: 500 requests đồng loạt
t=200ms: 500 requests đồng loạt
t=300ms: 500 requests đồng loạt
~~~

Trì hoãn giúp giảm tốc độ **trung bình** nhưng không phá đồng bộ thời điểm. Cả cụm tiếp tục “đập cửa” theo nhịp chung.

### 4.3. Exponential backoff không jitter

Nếu `base=100ms`, các khoảng chờ tăng 100, 200, 400, 800 ms. Nhiều client bắt đầu cùng lúc vẫn đồng bộ ở mốc 100, 300, 700, 1500 ms. **Jitter** tạo sự khác nhau giữa client; nó không tự giảm **tổng số attempts**.

## 5. Exponential backoff và ba cách thêm jitter

Gọi `b` là base delay, `c` là cap, `k` là chỉ số retry bắt đầu từ 0:

\[
B_k=\min(c,\;b\cdot2^k)
\]

Ví dụ `b=100ms`, `c=1600ms`:

| Retry thứ | Delay chưa jitter |
| ---: | ---: |
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6 | 1.600 ms, đã chạm cap |

### 5.1. Full jitter

\[
D_k\sim\operatorname{Uniform}(0,B_k)
\]

Mỗi client chọn độc lập một khoảng trong `[0,B_k]`. Full jitter phân tán mạnh các lần retry, nhất là khi cả cụm cùng nhận lỗi.

### 5.2. Equal jitter

\[
D_k=\frac{B_k}{2}+\operatorname{Uniform}(0,\frac{B_k}{2})
\]

Với `B_k=400ms`, delay trong khoảng **200–400 ms**. So với full jitter, chính sách này giảm khả năng delay sát 0, nhưng cũng ít phân tán hơn.

### 5.3. Decorrelated jitter

Một biến thể:

~~~text
nextDelay = min(cap, randomBetween(base, previousDelay * 3))
~~~

Delay phụ thuộc giá trị trước đó, tạo chuỗi khó đồng bộ. Phải cẩn thận giới hạn/overflow. Không có kiểu jitter nào luôn tối ưu; hãy chọn bằng đo lường distribution, tail latency, concurrency và khả năng phục hồi của dependency.

### 5.4. So sánh trực quan

~~~text
Không jitter:
Client A: 100ms -- 300ms -- 700ms -- 1500ms
Client B: 100ms -- 300ms -- 700ms -- 1500ms
Client C: 100ms -- 300ms -- 700ms -- 1500ms

Có jitter (minh họa, không phải lịch cố định):
Client A:  41ms -- 174ms -- 410ms -- 975ms
Client B:  88ms -- 256ms -- 532ms -- 1192ms
Client C:  16ms -- 131ms -- 298ms -- 1007ms
~~~

**Không chọn jitter để thay max attempts.** Nếu 10.000 client được phép retry bốn lần, tổng tải có thể vẫn đạt tới **40.000 retries bổ sung**, chỉ khác thời điểm. Giới hạn tổng tải cần retry budget và concurrency control.

## 6. Phân loại lỗi trước khi retry

| Kết quả | Cách xử lý gợi ý | Vì sao |
| --- | --- | --- |
| HTTP `429` | Có thể retry có giới hạn, tôn trọng `Retry-After` | Server báo giới hạn tốc độ |
| HTTP `503` | Có thể backoff/retry nếu transient | Nguồn có thể đang quá tải hoặc bảo trì |
| HTTP `502/504` hoặc network timeout | Chỉ retry khi outcome/idempotency cho phép | Server có thể đã xử lý nhưng response bị mất |
| HTTP `500` | Phân loại theo hợp đồng API | Không phải mọi lỗi 500 đều sẽ hết khi gọi lại |
| HTTP `400` | Không retry cùng payload | Payload/điều kiện request không hợp lệ |
| HTTP `401/403` | Thường dừng, xử lý auth | Retry cùng thông tin sai thường vô ích |
| HTTP `404` đáng tin | Thường dừng hoặc negative cache ngắn | Không tồn tại thật; phải phân biệt lỗi replica/trễ index |
| DB deadlock/serialization conflict | Có thể retry **toàn transaction** có giới hạn | Phải bắt đầu transaction mới, bảo vệ side effects |
| Vi phạm unique constraint/business conflict | Thường không retry nguyên lệnh | Trạng thái nghiệp vụ không tự sửa bởi retry |
| Redis GET miss | Không phải lỗi cần retry nguồn | Có thể đi qua loader coordination |
| Redis GET timeout | Cache unavailable, fallback có quota | Nếu mọi request coi như miss và đọc DB sẽ dồn tải |
| Không lấy được Redis lock | Đợi/recheck có deadline | Đã có loader khác; không cần tạo thêm DB load ngay |

### 6.1. `Retry-After` và deadline

HTTP `Retry-After` có thể là **số giây** hoặc **HTTP-date**. Nếu server yêu cầu chờ 60 giây còn request deadline chỉ 400 ms, không nên ngủ 60 giây giữ thread, cũng không retry trước mốc server yêu cầu để vượt điều tiết. Hãy kết thúc có kiểm soát hoặc chuyển sang một job bất đồng bộ với budget riêng khi nghiệp vụ cho phép.

Không dùng timestamp client làm bằng chứng idempotency. Lệnh `POST` tạo đơn hàng có thể đã **commit** dù client nhận timeout; retry thiếu idempotency key bền có thể tạo đơn trùng.

## 7. Deadline tổng quan trọng hơn timeout mỗi attempt

Một request có SLO 800 ms không thể cấu hình “mỗi source attempt timeout 2 giây, retry 3 lần” mà kỳ vọng vẫn đúng SLO.

~~~text
Request deadline: 900 ms từ lúc vào API
  80 ms: validate / authorization
  70 ms: cache lookup + coordination
 650 ms: source load + retry + backoff
 100 ms: response & margin
~~~

Các con số là **ví dụ phân bổ**, phải được đo lại trong hệ thật. Deadline phải được truyền xuống các tầng bằng **thời gian còn lại**, tránh mỗi tầng tự khởi động một timeout mới bằng toàn bộ budget ban đầu.

### Quy tắc kiểm trước mỗi attempt

~~~text
remaining = deadline - monotonicNow()
if remaining <= minimumUsefulTime:
    stop

delay = jitteredBackoff(retryIndex)
if delay + minimumAttemptTime > remaining:
    stop

sleep(delay)                  # hoặc async schedule
attemptTimeout = min(perAttemptTimeout, deadline - monotonicNow())
if attemptTimeout <= 0:
    stop
callSource(timeout=attemptTimeout)
~~~

`System.nanoTime()` hoặc một monotonic clock thích hợp để đo **thời lượng**; đồng hồ wall clock có thể bị điều chỉnh. Không dùng `Thread.sleep` trên reactive event loop. Đừng giữ thread chờ lâu nếu có thể dùng future/condition/scheduler.

### Tránh retry ở mọi tầng

Một nguyên tắc thực dụng là **định nghĩa một nơi sở hữu retry policy cho dependency**. Ví dụ catalog service biết source QPS, cache key, request deadline và liệu có được trả stale; nó có thể quyết định source retries, trong khi gateway/Redis driver không nên tự cộng thêm nhiều retries không được tính chung.

## 8. Retry budget và giới hạn số loader đồng thời

`maxAttempts=3` chỉ giới hạn **từng request**. Khi có 50.000 request cùng lỗi, vẫn có thể có hàng chục nghìn retries. Vì thế phải kiểm soát **ngân sách cấp dependency/cụm**.

### 8.1. Retry budget theo tỷ lệ hoặc token bucket

Ví dụ minh họa một dependency DB:

~~~text
Original read target: 400 attempts/s
Retry budget refill: 20 tokens/s
Burst retry capacity: 40 tokens

Mỗi retry bổ sung cần 1 token.
Hết token -> không retry, chọn fallback/lỗi có giới hạn.
~~~

Những giá trị này là **giả định của bài**, không phải khuyến nghị cấu hình production. Cần giới hạn cả số retries so với originals lẫn một mức tuyệt đối theo capacity nguồn.

**Chú ý phạm vi:** 10 pod mỗi pod nạp 20 token/giây có thể tạo **200 retries/giây**, không phải 20 retries/giây toàn cụm. Nếu budget cần áp dụng cấp cụm, phải thiết kế bộ điều phối quota phù hợp hoặc chia quota theo pod/shard.

### 8.2. Bulkhead và queue có giới hạn

Nếu mỗi pod cho 12 source loaders đồng thời và có 10 pod, có thể xuất hiện **120 source calls cùng lúc**; chưa tính service khác và background jobs. DB có thể không chịu được mức đó.

Bulkhead/semaphore giới hạn **số công việc đang gọi nguồn**. Khi không còn suất, request không được vào hàng đợi vô hạn. Cần queue capacity, wait timeout, rate limit và chính sách fail nhanh hoặc fallback phù hợp.

### 8.3. Circuit breaker không thay thế retry budget

Breaker giúp ngừng gọi dependency đang lỗi nặng. Khi breaker open, **không retry bằng cách đi đường khác tới cùng dependency**. Khi thử phục hồi ở half-open, chỉ cho một số probes có kiểm soát; nếu toàn cụm cùng thử hàng nghìn lần khi breaker chuyển trạng thái, sự cố sẽ lặp.

Thứ tự kết hợp timeout, retry, bulkhead và circuit breaker phụ thuộc framework; phải kiểm tra liệu breaker đếm **mỗi attempt** hay **một operation**, và không để wrapper retry ẩn nhân số source calls.

## 9. Dùng single-flight trước khi nghĩ tới retry

**Single-flight/load coalescing** gộp nhiều lượt yêu cầu cùng key thành một loader trong phạm vi được quản lý. Đây thường là cách giảm tải hiệu quả nhất cho một hot key.

~~~text
800 request đồng thời cùng cache miss
Không coalescing: có thể 800 initial DB loads
Single-flight trong 8 pod: tối đa khoảng 8 loaders ban đầu
Coalescing cấp cụm tại L2 miss: có thể ít hơn nữa
~~~

Đây là ví dụ lý tưởng hóa, còn phụ thuộc thời điểm đến, sự tồn tại key và cách loader/lock được triển khai. Quan trọng là **ngăn duplicate initial calls** trước khi phải xử lý retry của chúng.

### 9.1. Caffeine local single-flight

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build(key -> source.loadSnapshot(key));

ProductSnapshot result = cache.get(productKey);
~~~

`ProductKey`, `ProductSnapshot` và `source` do ứng dụng định nghĩa. Caffeine phối hợp tính toán cho cùng key trong **một instance**; các JVM khác không tự chia sẻ loader.

### 9.2. Spring Cache và giới hạn của `sync = true`

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return source.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` yêu cầu provider phối hợp nạp cùng key nếu hỗ trợ. Nó **không tự tạo distributed lock giữa tất cả Spring Boot pods**. Cần xác minh semantics của `CacheManager`, provider, đường gọi qua Spring proxy và phiên bản framework; self-invocation trong cùng bean thường không đi qua cache interceptor.

### 9.3. Single-flight không bảo vệ dữ liệu cũ

Loader nạp revision 10 có thể đang chạy khi writer commit revision 11 và evict key. Sau invalidation, loader cũ vẫn có thể put revision 10. Single-flight giảm duplicate load nhưng **không loại read–invalidate–put race**. Phải kiểm soát revision/freshness tại điểm publish hoặc có chính sách stale rõ ràng.

## 10. Khi Redis miss: bên thua khóa không được tự tạo thêm DB load

Một luồng phổ biến trong hệ nhiều pod:

~~~text
Client → Caffeine L1 (per JVM)
       → Redis L2 (shared)
       → PostgreSQL (source of truth)
~~~

Nếu Redis L2 không có key, có thể dùng **lease theo key** để điều phối quyền nạp. Đây là kỹ thuật **giảm duplicate work**, không phải cơ chế transaction cho dữ liệu nguồn:

~~~text
Data key:
  catalog:v4:tenant:42:product:P123

Lock key:
  lock:cache-load:v1:tenant:42:product:P123

Winner:
  acquire → double-check cache → load source với timeout
  → publish nếu version hợp lệ → release đúng owner

Loser:
  chờ có deadline và recheck cache với jitter
  → nhận bản hợp lệ hoặc fallback/lỗi đã định nghĩa
~~~

### 10.1. Acquire và release đúng quyền sở hữu

Đặt Redis lease cùng lệnh:

~~~redis
SET lock:cache-load:v1:tenant:42:product:P123 "unique-owner-token" NX PX 3000
~~~

`NX` chỉ cho lấy khóa khi key chưa tồn tại; `PX` đặt hạn thuê 3.000 ms. Owner token phải khác nhau cho **mỗi lần acquisition**. Đừng dùng `GET` rồi `SET` rồi `EXPIRE` trong ba lệnh, vì có race và crash có thể để lại key không TTL.

Khi giải phóng, không gọi `DEL lockKey` mù; lease có thể đã hết, một pod mới đã lấy khóa. Lua compare-and-delete:

~~~lua
-- KEYS[1] = lock key, ARGV[1] = token lúc acquire
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Kiểm tra và xóa chạy nguyên tử ở Redis instance. Nó chỉ bảo vệ việc **xóa đúng khóa hiện hành**, không ngăn loader cũ thức dậy sau lease expiry rồi ghi snapshot cũ. Nếu cần tính đúng đắn, protected resource phải kiểm tra revision/fencing khi publish.

### 10.2. Không nhầm một lease Redis với an toàn xuyên failover

Redis dùng replication bất đồng bộ có thể thăng một replica chưa kịp nhận lock đã được primary cũ ACK, khiến cả A và B nghĩ mình có lease. Vì vậy, đối với cache nạp dữ liệu hiển thị, lease có thể được chấp nhận như **tối ưu tải có giới hạn rủi ro**; đối với tiền, tồn kho và quyền truy cập, phải dùng transaction/version/consistency phù hợp ở nguồn, không trông cậy duy nhất vào lease.

### 10.3. Vì sao polling lock key quá thường xuyên cũng là dồn tải?

Giả sử 1.000 loser đồng thời, mỗi request recheck Redis **10 lần/giây** trong một giây. Chỉ việc chờ đã có thể sinh khoảng **10.000 lệnh đọc Redis**, chưa kể các lượt ban đầu. Cần:

- Hợp nhất waiter cùng key **trong một pod** bằng future/condition khi có thể.
- Chờ có **deadline** và số recheck tối đa.
- Backoff với jitter để phân tán thời điểm.
- Đọc **data cache** xem bản hợp lệ đã xuất hiện chưa, không chỉ kiểm tra lock key.
- Khi chờ hết hạn, **không tự mở đường DB không giới hạn**.

## 11. Ví dụ Java: loser recheck cache với deadline, cap và full jitter

Đoạn mã sau minh họa một **blocking waiter** dùng trong luồng servlet/request thread với lượng chờ đã bị giới hạn. Nó **không retry database**, chỉ thăm dò cache đang được một loader khác điền. Nếu dùng hệ thống reactive/event loop, thay `sleep` bằng scheduler/tín hiệu bất đồng bộ để không chặn event loop.

~~~java
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

final class BoundedCacheWaiter {
    static <T> Optional<T> await(
        Supplier<Optional<T>> readValidCache,
        Duration waitBudget,
        long baseDelayMs,
        long capDelayMs,
        int maxRechecks
    ) throws InterruptedException {
        if (waitBudget.isZero() || waitBudget.isNegative()
                || waitBudget.compareTo(Duration.ofSeconds(10)) > 0
                || baseDelayMs <= 0 || capDelayMs < baseDelayMs
                || capDelayMs > 10_000 || maxRechecks < 0) {
            throw new IllegalArgumentException("Invalid wait policy");
        }

        long deadline = System.nanoTime() + waitBudget.toNanos();
        Optional<T> value = readValidCache.get(); // cần I/O timeout riêng
        if (value.isPresent()) return value;

        long backoffMs = baseDelayMs;
        for (int i = 0; i < maxRechecks; i++) {
            long remainingNs = deadline - System.nanoTime();
            if (remainingNs <= 0) break;

            // Full jitter trong [1, upperMs] để tránh busy spin.
            long upperMs = Math.min(capDelayMs, backoffMs);
            long jitterMs = ThreadLocalRandom.current()
                .nextLong(1, upperMs + 1);

            TimeUnit.NANOSECONDS.sleep(
                Math.min(remainingNs, TimeUnit.MILLISECONDS.toNanos(jitterMs))
            );
            if (System.nanoTime() >= deadline) break;

            value = readValidCache.get();
            if (value.isPresent()) return value;

            // Saturating doubling: không cho phép overflow.
            if (backoffMs >= capDelayMs / 2) {
                backoffMs = capDelayMs;
            } else {
                backoffMs *= 2;
            }
        }
        return Optional.empty();
    }
}
~~~

**Giả định và giới hạn của ví dụ:**

- Kiểm tra input giới hạn `waitBudget` và `capDelayMs` để phép toán thời gian và jitter có miền nhỏ, tránh overflow với các giá trị cấu hình thông thường.
- `readValidCache.get()` vẫn có thể bị kẹt do Redis timeout. Phải đặt **I/O timeout nhỏ hơn deadline còn lại** hoặc dùng API async được hủy theo deadline; đoạn mã này không tự áp đặt timeout cho supplier.
- Nếu Redis throw exception, caller phải xử lý như **cache unavailable**; không coi nó tương đương `Optional.empty()`.
- Một thread chờ vẫn tốn bộ nhớ/thread. Với hàng nghìn waiter, dùng future per key, bounded queue hoặc async notification khi thích hợp.
- Khi `InterruptedException` xảy ra, caller phải tôn trọng hủy công việc; không nuốt interrupt rồi tiếp tục polling.
- `Optional.empty()` nghĩa là **chờ không có kết quả trong budget**; nó không cho phép caller tự mở vô hạn lời gọi database.

Đây là code giảng dạy có kiểm soát input, không phải một framework retry đầy đủ. Ứng dụng production cần kết nối trực tiếp request deadline, cancellation, circuit breaker, metrics và chính sách fallback.

## 12. Retry gọi nguồn: một attempt phải đi qua các giới hạn giống nhau

Với bên giành quyền nạp, cần tách **policy quyết định retry** khỏi logic SQL/HTTP. Giao thức:

~~~text
loadWithBudget(key, deadline):
    kiểm tra circuit breaker
    xin suất bulkhead/source concurrency
    gọi nguồn với timeout theo remaining deadline
    nếu thành công -> validate snapshot, version, publish
    nếu lỗi:
        phân loại transient + idempotency
        nếu permanent -> dừng
        nếu hết request deadline -> dừng
        nếu đã đạt max attempts -> dừng
        nếu không có retry token -> dừng
        tính backoff+jitter, kiểm tra đủ thời gian -> schedule attempt mới
    cuối cùng -> giải phóng đúng tài nguyên và owner token
~~~

### 12.1. Mỗi attempt cần được đo

Một lỗi thường gặp là chỉ đo `loadWithBudget()` một lần cho toàn bộ operation, bỏ qua 4 lần gọi thật tới DB bên trong. Nên tách metric:

~~~text
logical_load_operations_total = 1
source_attempts_total = 4
source_retries_total = 3
logical_load_failed_total = 1
~~~

Khi đó **attempt amplification** của operation này là 4, dù ứng dụng chỉ xử lý **một** request logic. Chỉ dựa vào số HTTP request hoặc cache miss sẽ đánh giá thiếu tải nguồn.

### 12.2. Retry giao dịch DB cần bắt đầu lại transaction phù hợp

Nếu lỗi do serialization conflict/deadlock và có cơ chế retry, cần khởi tạo **transaction mới** để đọc và tính lại dữ liệu theo trạng thái hợp lệ; không dùng biến được tính từ snapshot cũ rồi ghi lại mù. Nếu lệnh ghi có side effect không rõ outcome, phải có **idempotency key/transaction ID bền**, không dùng cache hit như bằng chứng giao dịch chưa diễn ra.

## 13. Jitter TTL, refresh-ahead và stale fallback

### 13.1. TTL jitter giải quyết một nguyên nhân khác với retry jitter

Nếu 10.000 key được warmup lúc deploy, cùng TTL 120 giây, chúng có thể hết hạn đồng thời và gây **synchronized misses**. Có thể trải thời điểm expire:

~~~text
Hard freshness budget: 120s
jitter: random integer trong [0,20]s
effectiveTTL = 120s - jitter
Khoảng TTL thực: 100..120s
~~~

Nếu 120 giây là **hạn độ mới cứng**, cộng jitter thêm 20 giây có thể **vi phạm nghiệp vụ**. TTL jitter phân tán **sự kiện hết hạn của nhiều key**; retry jitter phân tán **lần thử lại sau lỗi**. Hai cơ chế bổ sung nhưng không thay thế nhau.

### 13.2. Refresh-ahead cũng có thể tạo bão tải

Một job refresh 50.000 key vào đúng phút 00 mỗi giờ có thể làm DB nghẽn dù API chưa có request nào. Cần phân batch/shard, giới hạn số refresh đồng thời, randomize lịch và có retry budget **riêng cho background work** để không lấn ngân sách request người dùng.

Với Caffeine, `refreshAfterWrite` có semantics **đủ điều kiện làm mới theo hoạt động truy cập** trong cơ chế loader tương ứng; không tự hiểu là cron tự động refresh mọi key trong cache.

### 13.3. Stale-while-revalidate có thể giúp nhưng phải có hard deadline

Với dữ liệu hiển thị cho phép stale ngắn:

1. Trả snapshot cũ **chỉ trong một cửa sổ stale đã được nghiệp vụ cho phép**.
2. Một loader duy nhất refresh ở nền với deadline, backoff/jitter và budget.
3. Khi hard freshness deadline qua, không tiếp tục trả snapshot cũ như thể vẫn tươi.
4. Nếu nguồn vẫn lỗi, trả lỗi/fallback khác theo contract, không tự gia hạn độ tuổi.

Đừng đặt TTL 30 giây cho Redis rồi nạp snapshot đã 29 giây tuổi vào Caffeine với **TTL mới 30 giây** khi freshness budget tổng chỉ 30 giây. Cần `sourceReadAt`/`freshUntil` đáng tin hoặc revision để kiểm soát tuổi dữ liệu xuyên tầng.

**Không dùng stale fallback** trong đường quyết định quyền, số dư, giá chốt đơn hoặc tồn kho nếu nghiệp vụ không cho phép stale. Retry có thể tăng availability của nguồn tạm thời, nhưng không được biến dữ liệu sai thành câu trả lời “thành công”.

### 13.4. Negative cache và lỗi nguồn

Một `NotFound` được xác nhận có thể được negative-cache với TTL ngắn, scope key đúng và cơ chế invalidation thích hợp. Nhưng `timeout`, HTTP 503, pool exhausted hoặc Redis unavailable **không có nghĩa không tồn tại**. Nếu cache một lỗi tạm thời thành “không có sản phẩm”, có thể làm sự cố kéo dài hơn thời gian nguồn bị lỗi.

## 14. Khi các cơ chế bảo vệ tương tác: cắt vòng khuếch đại

~~~mermaid
sequenceDiagram
    participant C as 1000 clients
    participant A as API pods
    participant R as Redis
    participant D as Database
    C->>A: 1000 request cùng product K
    A->>R: GET K -> miss
    Note over A: Không single-flight: 1000 loaders
    A->>D: Có thể 1000 initial attempts
    D-->>A: Timeout do quá tải
    Note over A: Retry 3 lần ngay
    A->>D: Có thể thêm 3000 attempts
    Note over D: Queue dài hơn, hồi phục chậm hơn
~~~

**Lớp phòng vệ cần triển khai theo nguyên nhân:**

| Trước khi... | Kiểm soát phải áp dụng | Không được làm |
| --- | --- | --- |
| Nạp source sau cache miss | Single-flight / coordination theo key | Cho mỗi waiter làm một loader mới |
| Gọi dependency | Timeout + bulkhead + rate limit | Gửi thêm attempt khi pool đã đầy |
| Retry sau lỗi | Error classification + idempotency | Retry lỗi 400 hoặc POST không biết đã commit |
| Chờ tới lần thử sau | Backoff + jitter + remaining deadline | Sleep cố định đồng bộ hoặc chờ quá SLO |
| Gửi retry mới | Token từ retry budget | Mỗi pod có quota riêng vô tình nhân ngân sách cụm |
| Khi dependency lỗi hàng loạt | Circuit breaker + bounded half-open probes | Mọi request tự “thăm dò” nguồn |
| Khi loader không hoàn tất | Lock lease, recovery, wait deadline | Xóa khóa người khác hoặc polling vô hạn |
| Trả fallback | Freshness/authorization policy | Trả snapshot stale ngoài hard budget |

Một bộ cơ chế được cấu hình nhưng **không biết thứ tự áp dụng** có thể gây tác dụng ngược: ví dụ một wrapper retry nằm ngoài breaker có thể tiếp tục gửi requests không cần thiết; một retry loop có mỗi attempt timeout 2 giây có thể kéo dài request 10 giây. Hãy kiểm tra thực nghiệm tổng số source calls.

## 15. Bốn tình huống thiết kế có lựa chọn khác nhau

### Tình huống A: catalog hot key và database chậm tạm thời

**Đầu vào:** 15 pod, 900 request đồng thời miss cùng key, DB load p99 200 ms, bản mô tả hiển thị cho phép stale ngắn.

**Hướng thiết kế:** Caffeine coalesce trong pod, Redis chia sẻ L2, sau Redis miss có per-key loader coordination nếu lợi ích vượt overhead. Loser bounded wait và recheck với jitter. Source retries chỉ khi transient với max attempts và budget; trả stale trong grace window nếu hợp đồng cho phép. Theo dõi loader concurrency và số lời gọi nguồn thật.

### Tình huống B: Redis outage, mọi instance fallback database

**Đầu vào:** Redis GET timeout trong 2 giây, service hiểu nhầm thành cache miss.

**Hướng thiết kế:** Phân biệt `cacheUnavailable` và `keyMissing`; mở breaker cho Redis khi lỗi kéo dài, hạn chế **DB fallback concurrency**, phần còn lại trả `503` hoặc fallback được phê duyệt. Retry Redis có giãn cách nhưng tính cả auto-retry của client; tránh nhân bản attempts ở nhiều tầng.

### Tình huống C: gửi command giao dịch, response timeout sau commit

**Đầu vào:** Client không nhận được phản hồi tạo đơn.

**Hướng thiết kế:** Mỗi command có idempotency key bền trong transaction/ledger thích hợp. Khi outcome không rõ, client tra trạng thái bằng ID thay vì tự gửi lại một thao tác không idempotent. Cache và Redis lease chỉ hỗ trợ hiệu năng, không thay thế bằng chứng giao dịch đã commit.

### Tình huống D: refresh hàng nghìn key lúc deploy

**Đầu vào:** 50.000 key được refresh cùng một mốc thời gian; nguồn bắt đầu trả 429/503.

**Hướng thiết kế:** Chia batch, randomize lịch, refresh theo nhu cầu tái sử dụng, background budget và max concurrency riêng. Tôn trọng `Retry-After`, giảm tốc khi nguồn báo quá tải, tránh refresh lấy hết connection của request người dùng.

## 16. Đo tải gốc, tải nhân thêm và độ trễ hồi phục

| Metric | Ý nghĩa vận hành |
| --- | --- |
| `original_requests_total` | Tổng request người dùng để chuẩn hóa tải |
| `logical_source_operations_total` | Số operation nguồn logic cần thực hiện, chưa tính retry |
| `source_attempts_total` | Số lần gọi thật tới DB/API; phân tích amplification |
| `source_retries_total` | Attempts bổ sung phát sinh từ retry |
| Retry tokens consumed/denied | Budget có đang chặn retry storm không? |
| Source inflight, queue depth, rejections | Bulkhead và queue có giữ giới hạn không? |
| Retry delay distribution p50/p95/p99 | Backoff/jitter có gây đồng bộ hoặc đợi quá lâu không? |
| Single-flight waiters và duplicate loads | Bao nhiêu công việc được hợp nhất? |
| Lock wait time, lease expiry, owner release failure | Coordination có thêm contention không? |
| Redis GET QPS, hit/miss L1/L2 | Polling có làm Redis nghẽn dù DB QPS giảm? |
| DB QPS/CPU/connection utilization | Nguồn có được bảo vệ khi outage/expire? |
| API p95/p99, timeout/error rates | Người dùng có bị kéo dài latency vì retry không? |
| Circuit breaker open/half-open probes | Có ngăn được retry khi nguồn hỏng không? |
| Revision mismatch, data age, stale responses | Bảo vệ tải có giữ đúng freshness/correctness không? |
| Cache eviction, memory, GC pause, TTL expiry | Thời điểm miss hàng loạt từ đâu? |

**Không lấy retry count giảm làm bằng chứng thành công duy nhất.** Có thể retry giảm vì mọi request bị fail ngay. Phải xem đồng thời tỉ lệ phục vụ thành công, độ trễ, tải nguồn và độ mới dữ liệu.

### 16.1. Dashboard theo ba khu vực

1. **Ingress/cache:** RPS, hit/miss L1/L2, latency p95/p99, request timeout.
2. **Coordination/retry:** loader inflight, single-flight dedupe, attempt ratio, retry token denial, wait p99, Redis lock errors.
3. **Nguồn/freshness:** DB QPS/CPU/connections, Redis QPS/memory, event lag/invalidation, data age và revision mismatch.

Không dùng từng `productId`, user ID hoặc toàn bộ cache key làm metric label: cardinality và rủi ro lộ dữ liệu rất cao. Dùng cache region, dependency, API route, shard, tier; trace/log key cụ thể nên được lấy mẫu và bảo vệ quyền truy cập.

## 17. Kiểm thử dưới tải và lỗi có chủ đích

### Test 1 — cache miss đồng loạt

~~~text
Given:
  10 pod, 1 hot key K chưa nằm trong Redis.
  1000 request đến gần như đồng thời.
  DB load mất 150ms.
When:
  Bắn tất cả request vào API.
Then:
  Nguồn nhận ít loaders hơn đáng kể số request.
  Loser không tự tạo 1000 truy vấn DB.
  Redis polling rate, wait time, p99 và load concurrency nằm trong budget.
~~~

### Test 2 — source lỗi rồi phục hồi

~~~text
t=0s: DB timeout với mọi attempt.
t=2s: DB bắt đầu phục hồi từ từ.
t=5s: DB hoạt động ổn định.

Đo từng giây:
  source attempts, retry token denial, inflight load
  DB QPS, error rate, API p99, breaker transitions
  thời điểm mọi service ổn định trở lại
~~~

Nếu delay có jitter nhưng source attempts vẫn tăng vọt, hệ thống có thể thiếu **budget hoặc concurrency limit**. Nếu attempt giảm nhưng request chết hàng loạt, cần xem lại cache availability, grace policy và capacity.

### Test 3 — retry lồng nhau

Cho gateway, service A, service B lần lượt thử 2, 3, 4 attempts tổng. Đo thực tế có thể xuất hiện tối đa **24 source attempts** cho một request. Sau đó chỉ một tầng retry nguồn, tầng khác truyền deadline/budget; so sánh khả năng thành công, tail latency và tải.

### Test 4 — winner chết, waiter phục hồi

1. Pod A lấy lease nạp key rồi crash trước khi publish.
2. Các loser recheck cache với backoff/jitter và deadline.
3. Lease hết; pod B được phép thử acquire và nạp theo policy.
4. Đảm bảo không có vòng chờ vô hạn hay fallback DB không kiểm soát.
5. A thức dậy muộn và định publish snapshot cũ: revision/fencing chặn nếu contract cấm stale.

### Test 5 — dữ liệu giao dịch không được retry mù

Client `POST` tạo đơn, server đã commit nhưng response timeout. Gửi lại cùng idempotency key; xác minh không tạo đơn trùng. Thử tiếp cùng request nhưng khác idempotency key theo policy để chứng minh trách nhiệm của API contract. Cache miss hoặc Redis lock không bảo đảm idempotency của giao dịch.

## 18. Bài thực hành: thiết kế chính sách chống khuếch đại cho Spring Boot

Hệ thống giả định:

- **12 pod Spring Boot**, mỗi pod dùng **Caffeine L1**, cả cụm dùng **Redis L2** và PostgreSQL nguồn chân lý.
- Lưu lượng bình thường 600 request/giây; 150 key nóng chiếm 75% lượt đọc.
- Nạp snapshot mất p50 20 ms, p99 180 ms; database có capacity được nhóm vận hành xác định.
- Một đợt deploy làm 5.000 key gần như đồng loạt hết hạn; Redis/network gặp lỗi ngắt quãng 2 giây.
- Mô tả sản phẩm được phép stale theo budget cụ thể; **giá lúc xác nhận đơn hàng phải đúng tại điểm giao dịch**.

### Nhiệm vụ A — lập policy

Điền bảng thiết kế; không dùng một cấu hình chung cho mọi operation.

| Operation | Max attempts | Backoff/jitter | Deadline | Global budget / bulkhead | Khi hết budget |
| --- | --- | --- | --- | --- | --- |
| Redis GET khi network lỗi | Theo client contract | Có điều kiện | Theo request | Cache I/O quota | Fallback với DB quota hoặc lỗi |
| Chờ loader của key K | Số lần recheck hữu hạn | Full jitter, capped | Bounded wait | Future/waiter per key | Trả bản hợp lệ hoặc lỗi |
| Source load DB | Chỉ lỗi transient safe | Exponential + jitter | Dưới request deadline | Retry token + max inflight | Fail/stale được phê duyệt |
| Background refresh | Retry policy riêng | Randomize lịch/cooldown | Job deadline | Batch/quota nền | Retry sau hoặc alert |
| Tạo đơn hàng | Theo idempotency contract | Tùy outcome | Transaction budget | DB/queue quota | Tra trạng thái, không gửi lại mù |

### Nhiệm vụ B — tính tải và giải thích kết quả

1. Nếu 800 request gốc cùng tới database, mỗi request được retry **3 lần bổ sung**, tối đa có bao nhiêu source attempts?
2. Nếu có ba tầng với 2, 3 và 4 attempts tổng, một request có thể sinh bao nhiêu attempts cuối?
3. Vì sao jitter không làm hai số đếm trên nhỏ đi?
4. Nếu mỗi pod có retry budget 20 tokens/giây mà có 12 pod, ngân sách toàn cụm có thực sự là 20 tokens/giây không?

### Nhiệm vụ C — thêm single-flight và bounded waiter

1. Coalesce cùng key ở Caffeine trong một pod, đo số loaders còn lại ở 12 pod.
2. Tại Redis miss, thử một per-key lease nếu lợi ích vượt overhead; loser chỉ recheck cache trong deadline, không tự load DB.
3. Thử owner cũ hết lease rồi release: compare-token-and-delete không được xóa khóa chủ mới.
4. Kiểm tra revision/source deadline trước khi publish để tránh loader cũ ghi lại sau invalidation.

### Nhiệm vụ D — tiêm lỗi và đánh giá

Thử DB timeout, Redis outage, breaker open, winner crash, 5.000 TTL expiry đồng loạt, một pod GC pause và client `POST` timeout sau commit. Đo **attempts/second, source inflight, retry token consumption, Redis polling QPS, API p99, DB QPS, cache hit/miss và stale reads**.

### Câu hỏi tự kiểm tra

1. Vì sao fixed delay làm nhiều request cùng retry theo một nhịp?
2. Full jitter khác exponential backoff không jitter ở tác dụng nào?
3. “3 retries bổ sung” nghĩa là tối đa 3 hay 4 attempts?
4. Vì sao các tầng retry độc lập có thể nhân số source calls?
5. `maxAttempts` đã đủ chống retry storm toàn cụm chưa? Vì sao cần retry budget?
6. Khi không lấy được khóa nạp cùng key, nên recheck Redis hay tự gọi database?
7. Vì sao polling Redis mỗi 10 ms vẫn có thể gây overload?
8. Khi `Retry-After` dài hơn request deadline, client nên làm gì?
9. Spring Cache `sync=true` có tự coalesce load giữa 12 pod không?
10. Single-flight và Redis lease có tự ngăn snapshot cũ được publish sau invalidation không?
11. Tại sao HTTP 400, 429 và timeout không dùng cùng một retry policy?
12. Vì sao retry POST tạo đơn hàng cần idempotency key bền?
13. TTL jitter và retry jitter tác động lên hai hiện tượng khác nhau thế nào?
14. Dashboard nào chứng minh tải nguồn được giảm mà dữ liệu vẫn đúng độ mới?

**Tiêu chí hoàn thành:** bạn chọn đúng lỗi cần thử lại, dùng **exponential backoff + jitter** để giãn và phân tán thời điểm, áp dụng **max attempts + deadline + retry budget + concurrency limit** để tránh khuếch đại, và ngăn loser trong cache stampede tự tạo thêm tải database. Bạn đo được số source attempts thật, p95/p99, hit/miss, Redis QPS, DB QPS và data age. Đó là cách chống dồn tải trong **DATA_CACHING** mà vẫn giữ tính đúng đắn, độ mới và dung lượng thay vì chỉ tối ưu số lượt retry thành công.
