# TTL, thời gian không truy cập và chính sách eviction

## 1. Cache là bộ nhớ có chủ đích và có giới hạn

Cache giữ bản sao dữ liệu để giảm latency, giảm tải database/service hoặc tránh tính toán lặp lại. Dữ liệu cache thường sống lâu hơn một request, vì vậy nó trở thành một phần của ngân sách tài nguyên runtime.

Một cache có ích phải trả lời được bốn câu hỏi:

- Dữ liệu được giữ lại trong bao lâu?
- Khi nào một entry được xem là cũ hoặc không còn được dùng?
- Khi bộ nhớ gần đầy, entry nào phải bị loại?
- Khi dữ liệu nguồn thay đổi, cache được cập nhật hoặc invalidated ra sao?

TTL, thời gian không truy cập và eviction là các cơ chế khác nhau:

| Cơ chế | Điều kiện loại entry | Mục tiêu |
|---|---|---|
| TTL / expire after write | Đã quá thời gian kể từ lần ghi hoặc refresh | Giới hạn độ cũ của dữ liệu |
| Idle expiration / expire after access | Đã quá lâu không được đọc hoặc ghi | Loại dữ liệu ít còn được sử dụng |
| Size/weight eviction | Cache vượt giới hạn entry hoặc trọng số | Giữ memory usage trong ngân sách |
| Explicit invalidation | Có sự kiện cho biết dữ liệu không còn hợp lệ | Phản ánh thay đổi từ nguồn |
| Weak/soft reference collection | Garbage collector thu hồi reference theo semantics của cache | Cho phép GC ảnh hưởng retention; không phải budget chính xác |

Một entry có thể bị loại bởi bất kỳ điều kiện nào trong số này. Nếu cấu hình cả TTL và idle timeout, entry hết hạn khi điều kiện nào đến trước.

## 2. TTL: giới hạn tuổi kể từ lần ghi

TTL (time to live) thường biểu diễn khoảng thời gian tối đa một giá trị được xem là hợp lệ kể từ lúc được tạo hoặc ghi vào cache.

Ví dụ:

- Product metadata có thể dùng TTL 10 phút.
- Feature/configuration có thể dùng TTL ngắn hơn nếu thay đổi thường xuyên.
- Country code hoặc dữ liệu tham chiếu ít thay đổi có thể dùng TTL dài hơn.
- Kết quả lỗi tạm thời có thể được cache trong thời gian rất ngắn để tránh retry storm.

Với expire-after-write, mỗi lần ghi hoặc thay thế entry bắt đầu một khoảng TTL mới. Việc chỉ đọc entry không kéo dài TTL.

Nếu ghi entry tại thời điểm T0 với TTL 10 phút, entry hết hạn sau T0 + 10 phút, kể cả khi nó được đọc liên tục trong suốt thời gian đó. Đây là cách giới hạn tuổi dữ liệu, không phải cách đo mức độ phổ biến.

### 2.1. TTL là ngân sách stale-data

TTL nên được chọn dựa trên mức độ cũ mà business chấp nhận:

- Dữ liệu hiển thị có thể chấp nhận chậm vài phút hay không?
- Dữ liệu quyền truy cập hoặc trạng thái tài khoản có yêu cầu cập nhật gần thời gian thực không?
- Khi nguồn dữ liệu thay đổi, có cơ chế invalidation chủ động không?
- Nếu cache hết hạn, tải lên nguồn dữ liệu tăng bao nhiêu?
- Nếu nguồn dữ liệu không truy cập được, có được dùng stale value tạm thời không?

TTL dài giảm số lần load nhưng tăng khoảng thời gian có thể trả dữ liệu cũ. TTL ngắn cải thiện freshness theo thời gian nhưng tăng miss rate, network/database load và nguy cơ cache stampede.

TTL không bảo đảm dữ liệu luôn mới. Nếu nguồn thay đổi ngay sau khi cache ghi, entry vẫn có thể cũ cho tới khi hết TTL hoặc bị invalidated. Nếu business cần phản ánh thay đổi tức thì, cần event-driven invalidation/versioning hoặc đọc nguồn trực tiếp cho các quyết định nhạy cảm.

## 3. Idle expiration: thời gian không truy cập

Idle expiration giới hạn thời gian một entry được giữ khi không có ai sử dụng nó. Trong Caffeine, expire-after-access tính từ lần đọc hoặc ghi gần nhất.

Ví dụ, một entry có expire-after-access 5 phút:

- Entry được ghi lúc 09:00.
- Được đọc lúc 09:04.
- Mốc idle expiration được dời theo lần truy cập đó.
- Nếu không có lần đọc/ghi tiếp theo, entry có thể hết hạn sau 5 phút idle.

Idle expiration phù hợp với dữ liệu chỉ hữu ích khi còn được sử dụng, chẳng hạn session cache, metadata theo tenant hoạt động hoặc object được truy cập theo phiên.

### 3.1. Idle timeout không phải TTL

Nếu một entry được đọc liên tục, expire-after-access có thể giữ nó rất lâu. Vì vậy, idle timeout không giới hạn tuổi tối đa.

Ví dụ, cache session có idle timeout 30 phút nhưng người dùng hoạt động đều đặn nhiều giờ. Entry vẫn tồn tại qua các lần truy cập. Nếu policy yêu cầu session phải hết hạn tuyệt đối sau 8 giờ, cần thêm absolute lifetime hoặc expire-after-write/metadata expiry riêng.

Một cách kết hợp thường gặp:

- TTL 8 giờ để giới hạn tuổi tối đa.
- Idle timeout 30 phút để loại session không hoạt động.
- Explicit invalidation khi logout, revoke hoặc thay đổi quyền.

Entry bị loại khi chạm bất kỳ giới hạn nào trước.

### 3.2. Đọc có làm mới idle timer không?

Điều này phụ thuộc semantics của cache implementation. Với Caffeine, expire-after-access được tính lại khi entry được đọc hoặc ghi. Một số cache API có chính sách khác hoặc cho phép cấu hình riêng.

Không tự giả định rằng mọi thao tác quan sát như iteration, stats hoặc lookup metadata đều có cùng ảnh hưởng tới idle timer. Hãy đọc contract của cache đang dùng và viết test cho hành vi mong muốn.

## 4. TTL và idle timeout trong cùng một cache

Caffeine cho phép kết hợp expire-after-write và expire-after-access. Entry sẽ hết hạn khi một trong hai thời hạn đạt tới.

Ví dụ:

~~~java
Cache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .expireAfterAccess(Duration.ofMinutes(2))
    .recordStats()
    .build();
~~~

Ý nghĩa:

- Entry không thể sống quá 10 phút kể từ lần ghi gần nhất.
- Entry không thể nằm idle quá 2 phút kể từ lần truy cập gần nhất.
- Đọc thường xuyên không vượt qua được TTL 10 phút.
- Ghi mới bắt đầu lại TTL và cũng cập nhật thời điểm access.

Cấu hình này phù hợp khi dữ liệu cần có tuổi tối đa, đồng thời entry không hoạt động nên được thu hồi sớm.

Không chọn thời hạn chỉ theo cảm tính. Hãy đối chiếu freshness requirement, request rate, cost load và bộ nhớ trung bình mỗi entry.

## 5. Absolute expiration và business expiration

Có những dữ liệu mang thời điểm hết hạn do nghiệp vụ quyết định, ví dụ signed URL, voucher, access token hoặc quyền truy cập tạm thời. Đây là absolute expiration.

Ví dụ, token có expiresAt cố định lúc 12:00. Việc đọc token lúc 11:59 không được phép kéo dài hạn tới 12:05. Vì vậy, expire-after-access không thể thay thế business expiration.

Có thể lưu expiration cùng value:

~~~java
record CachedToken(Token token, Instant expiresAt) {
    boolean isExpired(Clock clock) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Khi đọc, kiểm tra business expiration trước khi dùng. TTL của cache chỉ là lớp dọn dẹp để loại entry đã hết hạn; logic nghiệp vụ vẫn phải từ chối token quá hạn kể cả khi entry chưa bị cache engine thu hồi vật lý.

Dùng Clock có thể inject trong test để kiểm soát thời gian nghiệp vụ. Đối với phép đo duration/timeout trong một tiến trình, dùng monotonic clock như System.nanoTime thay vì wall clock.

## 6. Expiration logic và việc thu hồi bộ nhớ vật lý

Một entry có thể đã hết hạn về mặt logic nhưng chưa được xóa khỏi cấu trúc nội bộ ngay tại đúng thời điểm deadline.

Cache implementation thường thực hiện maintenance khi có read/write, qua scheduler hoặc theo batch để tránh một timer riêng cho mỗi entry. Caffeine dùng maintenance amortized và có thể cấu hình scheduler để prompt expiration cleanup.

Điều cần phân biệt:

- **Logically expired:** entry không còn được trả về như dữ liệu hợp lệ.
- **Physically removed:** entry đã bị xóa khỏi cấu trúc cache và reference có thể được GC thu hồi nếu không còn owner khác.

Vì vậy, không nên suy ra memory đã giảm ngay chỉ vì TTL đã qua. Nếu cần kiểm tra cleanup trong test, dùng maintenance hook của cache hoặc chờ cơ chế scheduler theo contract, thay vì sleep một khoảng tùy ý rồi kỳ vọng GC chạy.

Ví dụ cấu hình scheduler với Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;
import java.time.Duration;

Cache<Key, Value> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(5))
    .scheduler(Scheduler.systemScheduler())
    .build();
~~~

Scheduler giúp việc dọn entry hết hạn được kích hoạt kịp thời hơn. Nó không biến cache thành hệ thống real-time và không thay thế capacity bound.

## 7. Eviction theo số lượng entry

TTL trả lời câu hỏi entry còn hợp lệ về thời gian hay không. Eviction theo size trả lời câu hỏi cache có đủ chỗ để giữ entry mới hay không.

Ví dụ:

~~~java
Cache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(15))
    .build();
~~~

Khi cache vượt giới hạn, implementation sẽ chọn entry để loại theo eviction policy. Với Caffeine, policy admission/eviction dùng Window TinyLFU để cân bằng recency và frequency, giúp chống một số workload scan làm đẩy dữ liệu thường dùng ra khỏi cache.

Không nên hiểu maximumSize là giới hạn byte chính xác. Nó giới hạn số entry. Một entry 200 byte và một entry giữ object graph vài megabyte đều tính là một entry.

Size bound là lớp bảo vệ quan trọng kể cả khi đã có TTL. Nếu entry được refresh thường xuyên hoặc traffic liên tục tạo key mới, TTL có thể không đủ để giữ memory trong ngân sách.

## 8. Eviction theo weight và ngân sách bộ nhớ

Khi entry có kích thước khác nhau đáng kể, maximumWeight phù hợp hơn maximumSize. Ứng dụng cung cấp weigher để gán trọng số cho mỗi entry.

Ví dụ trọng số theo payload byte:

~~~java
Cache<String, byte[]> payloads = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> value.length)
    .expireAfterAccess(Duration.ofMinutes(3))
    .build();
~~~

Trong ví dụ, tổng weight tối đa là khoảng 64 MiB payload theo cách tính của ứng dụng. Đây không phải phép đo chính xác toàn bộ heap:

- Chưa tính object header và reference.
- Chưa tính key, wrapper, map node và metadata của cache.
- Chưa tính object khác được value tham chiếu tới.
- Chưa tính temporary allocation trong lúc load/serialize.
- Chưa tính overhead của allocator hoặc native resource liên quan.

Nếu cần memory budget thực tế, hãy ước lượng overhead trên một entry, đo heap histogram/JFR và để headroom cho GC, request in-flight cùng các cấu trúc khác.

Weigher nên rẻ, xác định và không có side effect. Trọng số cần phản ánh cost tương đối mà ứng dụng muốn kiểm soát; không nên tính toán đắt hoặc truy cập remote trong weigher.

## 9. Eviction policy: LRU, LFU và admission

Các chính sách eviction thường dùng tín hiệu truy cập để quyết định entry nào nên ở lại:

- **LRU (Least Recently Used):** ưu tiên giữ entry được dùng gần đây; entry lâu không được truy cập dễ bị loại.
- **LFU (Least Frequently Used):** ưu tiên giữ entry có tần suất truy cập cao.
- **Segmented/adaptive policies:** kết hợp recency và frequency để thích nghi với workload.
- **Admission policy:** quyết định entry mới có xứng đáng chiếm chỗ hay không trước khi đẩy entry cũ ra.

LRU có thể phù hợp với locality theo thời gian nhưng dễ bị scan lớn làm nhiễu. LFU có thể giữ key phổ biến lâu nhưng phản ứng chậm khi workload đổi. Caffeine dùng Window TinyLFU để kết hợp admission dựa trên frequency với vùng window recency.

Không có policy nào tốt nhất cho mọi workload. Hãy đo hit rate, miss rate, eviction count, load cost và phân bố key thực tế.

### 9.1. Scan pollution

Một batch job có thể đọc hàng triệu key chỉ một lần. Nếu cache dùng policy chỉ dựa vào lần truy cập gần nhất, dữ liệu scan có thể đẩy các entry nóng ra khỏi cache.

Các cách giảm ảnh hưởng:

- Tách cache workload batch khỏi cache request latency-sensitive.
- Không cache kết quả chỉ dùng một lần.
- Dùng admission policy để entry mới cần chứng minh có ích trước khi chiếm capacity.
- Giới hạn kích thước cache riêng cho từng data class.
- So sánh hit rate theo route/tenant/resource type.

## 10. Cache key và phạm vi dữ liệu

Cache key phải đại diện đầy đủ cho mọi yếu tố làm thay đổi kết quả.

Ví dụ kết quả product có thể phụ thuộc productId, locale, currency, tenant hoặc permission scope. Nếu key chỉ chứa productId, một tenant có thể nhận dữ liệu đã cache từ tenant khác.

Cần kiểm tra:

- Key có đủ tham số nghiệp vụ không?
- Có phân biệt tenant/principal khi response khác nhau không?
- Có version/schema trong key khi format thay đổi không?
- Có canonicalization cho case, Unicode hoặc query parameter không?
- Key có chứa secret hoặc dữ liệu cá nhân không nên xuất hiện trong logs/metrics không?

Một key sai có thể gây lỗi correctness hoặc rò dữ liệu giữa tenant. TTL ngắn không sửa được key thiếu thành phần.

## 11. Cache invalidation khi nguồn dữ liệu thay đổi

TTL là cơ chế fallback cho freshness; explicit invalidation giúp phản ánh thay đổi sớm hơn.

Các chiến lược:

- **Write-through:** ghi nguồn và cập nhật cache trong cùng flow.
- **Write-around:** ghi nguồn, bỏ cache entry để lần đọc sau load lại.
- **Event-driven invalidation:** nhận sự kiện thay đổi và invalidate key liên quan.
- **Versioned key:** gắn version vào key để dữ liệu mới dùng namespace mới.
- **Short TTL:** chấp nhận độ trễ cập nhật trong một budget rõ ràng.

Ví dụ:

~~~java
productCache.invalidate(productId);
~~~

Invalidation nên xảy ra sau khi thay đổi nguồn đã commit thành công. Nếu invalidate trước rồi transaction rollback, cache có thể load lại giá trị cũ trong lúc transaction chưa hoàn tất; nếu invalidate quá muộn, caller có thể tiếp tục đọc stale value.

Với event-driven invalidation, event có thể bị trễ hoặc mất. Cần idempotency, retry, version hoặc TTL làm lớp bảo vệ cuối.

## 12. Refresh khác với expiration

Expiration loại entry khỏi cache khi thời hạn kết thúc. Refresh chủ động tải giá trị mới trong khi có thể vẫn giữ giá trị cũ để phục vụ caller.

Trong Caffeine, refresh-after-write là ngưỡng cho phép refresh khi entry được truy cập; nó không tự động tạo một background refresh cho mọi key. Cache cần được truy cập để trigger refresh. Trong thời gian load mới, implementation có thể tiếp tục trả giá trị cũ theo semantics của cache.

Ví dụ:

~~~java
LoadingCache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofMinutes(2))
    .expireAfterWrite(Duration.ofMinutes(10))
    .build(this::loadProduct);
~~~

Ở đây:

- Sau 2 phút, lần truy cập tiếp theo có thể trigger refresh.
- Giá trị cũ có thể được dùng trong lúc refresh theo contract.
- Sau 10 phút, entry hết hạn nếu không được cập nhật.
- Refresh failure không được coi là dữ liệu mới; cần log/metric và quyết định có cho phép stale value tiếp tục được dùng hay không.

Refresh phù hợp khi stale value ngắn hạn có thể chấp nhận và load mới có thể chạy bất đồng bộ. Với authorization, balance hoặc dữ liệu cần consistency mạnh, không dùng stale-while-refresh nếu business không cho phép.

## 13. Cache stampede và đồng bộ hết hạn

Nếu nhiều request cùng cần một key vừa hết TTL, tất cả có thể cùng load nguồn. Đây là cache stampede hoặc thundering herd.

Hậu quả:

- Database/service nhận burst request cùng lúc.
- Connection pool downstream bị đầy.
- Request latency tăng và timeout dây chuyền.
- Retry làm tải tăng thêm.
- Nhiều kết quả giống nhau cùng được tạo và bỏ đi.

Các biện pháp:

- Dùng atomic per-key loading/single-flight để một lần load phục vụ nhiều waiter.
- Thêm jitter vào TTL để các key không hết hạn đồng loạt.
- Dùng refresh trước thời điểm hard expiry nếu stale value được chấp nhận.
- Giới hạn concurrency và queue của loader.
- Dùng timeout, circuit breaker và retry có backoff.
- Negative cache lỗi/không tồn tại trong thời gian ngắn nếu phù hợp.

Không dùng synchronized toàn cache nếu chỉ cần phối hợp theo key. Một key chậm không nên chặn load các key khác.

### 13.1. Ví dụ single-flight với Caffeine

~~~java
Cache<String, Product> products = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .build();

Product product = products.get(productId, this::loadProduct);
~~~

Cache API get với mapping function cho phép phối hợp việc tính toán cho cùng key theo contract của Caffeine. Loader phải có timeout và không được block vô hạn. Nếu loader gọi service khác, hãy giới hạn concurrency và quan sát latency/failure riêng.

## 14. Jitter để phân tán thời điểm hết hạn

Nếu hàng nghìn entry được nạp trong một batch và cùng TTL 10 phút, chúng có thể hết hạn gần nhau. Thêm jitter giúp dàn đều expiry time.

Ví dụ chọn TTL ngẫu nhiên trong khoảng 8–12 phút thay vì cố định 10 phút. Jitter cần có biên rõ và không được vượt freshness budget tối đa.

Với dữ liệu có hard business expiration, jitter không được kéo dài thời hạn hợp lệ. Có thể rút ngắn cache retention trước hard expiry, nhưng không dùng jitter để phục vụ dữ liệu sau khi nghiệp vụ đã hết hạn.

## 15. Negative caching

Negative caching lưu kết quả “không tồn tại” hoặc một số lỗi tạm thời để tránh gọi nguồn liên tục cho cùng key.

Ví dụ:

- Product ID không tồn tại: cache not-found trong thời gian ngắn.
- DNS lookup thất bại tạm thời: cache failure rất ngắn nếu retry storm là rủi ro.
- Permission denied: cần cẩn trọng vì quyền có thể thay đổi nhanh và kết quả phụ thuộc principal.

Không dùng cùng TTL cho positive và negative result nếu semantics khác nhau. Không cache lỗi 5xx hoặc timeout quá lâu; dependency có thể đã phục hồi. Negative cache key phải bao gồm tenant/principal nếu kết quả phụ thuộc identity.

## 16. Cache memory là long-lived data

Cache entry giữ reference tới key, value và toàn bộ object graph mà value tham chiếu. Một object nhỏ có thể giữ một graph lớn thông qua collection, byte array, classloader hoặc callback.

Memory budget nên tính:

- Số entry tối đa.
- Kích thước trung bình và phân vị cao của value.
- Key và object wrapper.
- Cache metadata, map node và policy bookkeeping.
- Temporary objects khi load/refresh.
- Concurrent in-flight loads.
- Headroom cho heap và GC.

Đừng đặt cache maximumSize bằng một con số lớn rồi bỏ qua memory profile. Nếu value có kích thước không đều, maximumWeight theo byte estimate thường phù hợp hơn.

### 16.1. Cache không phải nơi lưu vô hạn

Một ConcurrentHashMap không tự có TTL, maximum size hay eviction. Nếu dùng map làm cache, ứng dụng phải tự triển khai expiration, capacity bound, concurrency và cleanup. Nếu thiếu một trong các cơ chế đó, map có thể trở thành nguồn memory retention không giới hạn.

### 16.2. Weak và soft references

Weak/soft references có semantics khác với TTL và capacity:

- Weak reference cho phép GC thu hồi object khi không còn strong reference phù hợp.
- Soft reference cho GC quyền thu hồi theo áp lực memory; thời điểm thu hồi không xác định.
- Kết quả có thể khác nhau giữa runtime và workload.

Không dùng SoftReference làm memory budget hoặc eviction policy chính. Ứng dụng không kiểm soát được chính xác lúc entry bị thu hồi và có thể gặp hành vi cache khó dự đoán. Dùng explicit size/weight bound để kiểm soát retention.

## 17. Cache local và cache phân tán

Local in-memory cache có latency thấp nhưng chỉ tồn tại trong process. Mỗi instance có thể giữ một phiên bản khác nhau của cùng key.

Distributed cache chia sẻ dữ liệu giữa nhiều instance nhưng có network latency, serialization, connection pool và failure mode riêng.

| Thuộc tính | Local cache | Distributed cache |
|---|---|---|
| Latency | Rất thấp | Có network hop |
| Scope | Một process | Nhiều process/instance |
| Memory | Heap hoặc native memory của service | Memory của cache cluster |
| Invalidation | Local event hoặc write path | Cần broadcast/version/event |
| Failure | Process restart làm mất cache | Network/cluster outage |
| Consistency | Dễ bị lệch giữa instances | Phụ thuộc protocol và topology |
| Resource cost | Heap/GC của application | Connection, serialization và remote quota |

Một hệ thống có thể dùng local L1 và distributed L2. Khi đó cần định nghĩa TTL ở mỗi tầng, invalidation propagation và versioning để tránh L1 giữ dữ liệu cũ sau khi L2 đã cập nhật.

## 18. Eviction không thay thế invalidation

Eviction thường là quyết định capacity hoặc policy; nó không có nghĩa dữ liệu đã thay đổi ở nguồn. Invalidation là quyết định correctness.

Ví dụ, một user bị revoke permission. Đợi cache eviction theo LRU hoặc TTL có thể để quyền cũ tồn tại quá lâu. Cần invalidate key hoặc dùng version/authorization check tại thời điểm quyết định.

Ngược lại, invalidation không kiểm soát memory nếu cache liên tục nhận key mới. Cần cả hai:

- Invalidation/TTL để quản lý freshness.
- Size/weight eviction để quản lý capacity.

## 19. Observability cho TTL và eviction

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| cache_size | Số entry hiện có |
| cache_estimated_weight | Tổng weight theo weigher |
| cache_hit_total | Số lần hit |
| cache_miss_total | Số lần miss |
| cache_hit_rate | Tỷ lệ hit |
| cache_eviction_total | Số entry bị eviction |
| cache_expiration_total | Số entry hết hạn |
| cache_load_success_total | Số lần load thành công |
| cache_load_failure_total | Số lần load thất bại |
| cache_load_duration | Thời gian load |
| cache_refresh_total | Số lần refresh |
| cache_refresh_failure_total | Refresh thất bại |
| cache_invalidation_total | Số lần explicit invalidation |
| cache_load_inflight | Số loader đang chạy |
| cache_stale_served_total | Số lần stale value được phục vụ nếu có policy đó |

Caffeine có recordStats để cung cấp các thống kê cache cơ bản. Các metric về stale serving, business expiration hoặc version mismatch thường cần instrument ở tầng ứng dụng.

Không dùng cache key, user ID hoặc URL đầy đủ làm metric label. Dùng tên cache, data class và bounded operation type để tránh cardinality explosion.

### 19.1. Đọc metric cùng nhau

- Hit rate cao nhưng heap tăng liên tục: có thể entry quá lớn hoặc cache thiếu weight bound.
- Miss tăng cùng load duration: nguồn dữ liệu chậm hoặc TTL quá ngắn.
- Eviction tăng mạnh nhưng cache size luôn sát max: capacity có thể quá nhỏ hoặc workload có scan pollution.
- Expiration tăng theo đợt: TTL đồng loạt hoặc batch warm-up.
- Load failure tăng và in-flight load cao: downstream có thể đang quá tải.
- Hit rate thấp nhưng eviction cao: policy không phù hợp hoặc key locality thấp.

Hit rate cao không tự chứng minh cache hiệu quả. Cần tính cả memory cost, stale-data risk và chi phí load.

## 20. Kiểm thử thời gian và eviction

Không nên dùng Thread.sleep dài để test TTL vì test chậm và phụ thuộc scheduler của máy.

Với Caffeine, có thể dùng Ticker tùy chỉnh trong test để tiến thời gian giả lập. Điều này cho phép kiểm tra expire-after-write và expire-after-access một cách xác định. Sau khi tiến thời gian, gọi maintenance theo API phù hợp nếu test cần xác minh physical cleanup.

Các ca nên kiểm tra:

1. Entry chưa hết TTL vẫn được trả.
2. Entry hết expire-after-write không còn được trả.
3. Read kéo dài idle expiration nhưng không kéo dài write TTL.
4. Entry hết idle timeout bị loại dù TTL tổng chưa hết.
5. Size/weight vượt giới hạn gây eviction.
6. Explicit invalidation loại đúng key.
7. Loader lỗi không lưu giá trị lỗi như success.
8. Nhiều request cùng key không tạo load storm ngoài policy.
9. Refresh failure không ghi đè giá trị tốt bằng dữ liệu lỗi.
10. Scheduler hoặc executor do ứng dụng sở hữu được shutdown theo đúng owner khi service kết thúc.

Test business expiration riêng với cache TTL. Một entry có thể còn nằm trong cache nhưng đã quá hạn nghiệp vụ.
## 21. Ví dụ cấu hình cache theo freshness và memory budget

Ví dụ tổng hợp:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> value.length)
    .expireAfterWrite(Duration.ofMinutes(10))
    .expireAfterAccess(Duration.ofMinutes(2))
    .recordStats()
    .build();
~~~

Cách đọc policy:

- Payload không sống quá 10 phút kể từ lần ghi.
- Payload không được giữ nếu idle quá 2 phút.
- Tổng weight của payload bị giới hạn theo 64 MiB.
- Stats được bật để quan sát hit/miss/eviction/load.

Weight chỉ là payload byte; heap thực tế sẽ cao hơn vì key, array header, cache metadata và các object khác. Cần đặt budget thấp hơn giới hạn memory thực tế và đo trong môi trường tải đại diện.

Không áp dụng cùng policy cho mọi cache. Cache session, product catalog, authorization decision và binary payload có freshness, security và size distribution khác nhau.

## 22. Những sai lầm thường gặp

- **Chỉ đặt TTL:** cache vẫn có thể vượt memory budget khi key liên tục thay đổi.
- **Chỉ đặt maximumSize:** dữ liệu có thể tồn tại quá lâu và stale.
- **Dùng expire-after-access cho hard expiration:** entry được đọc liên tục có thể sống vô hạn.
- **Dùng expire-after-write cho idle cleanup:** entry ít được dùng vẫn giữ chỗ tới hết TTL.
- **Coi logical expiration là physical cleanup tức thì:** reference có thể còn tới maintenance/GC.
- **Dùng maximumSize cho value rất khác kích thước:** số entry không phản ánh byte retention.
- **Dùng SoftReference làm capacity policy:** thời điểm GC thu hồi không xác định.
- **TTL quá ngắn:** miss và tải nguồn tăng, dễ gây stampede.
- **TTL quá dài:** dữ liệu stale tồn tại lâu hơn business budget.
- **Refresh được hiểu là background scheduler cho mọi key:** refresh-after-write thường cần access để trigger.
- **Không có single-flight:** nhiều request cùng miss tạo nhiều load trùng.
- **Không có jitter:** nhiều entry hết hạn cùng lúc.
- **Cache key thiếu tenant/locale/version:** trả nhầm hoặc rò dữ liệu giữa scope.
- **Chỉ dựa vào eviction để xử lý revoke:** dữ liệu nhạy cảm vẫn có thể được dùng sau khi quyền thay đổi.
- **Không quan sát loader và eviction:** không biết cache giảm tải hay chỉ chuyển bottleneck sang memory.

## 23. Checklist thiết kế TTL và eviction

- [ ] Xác định freshness/staleness budget cho từng loại dữ liệu.
- [ ] Dùng expire-after-write khi cần giới hạn tuổi tối đa.
- [ ] Dùng expire-after-access khi cần loại entry idle.
- [ ] Kết hợp TTL và idle timeout nếu cả hai điều kiện đều có ý nghĩa.
- [ ] Dùng business expiration riêng cho token/quyền/voucher có hard deadline.
- [ ] Đặt maximumSize hoặc maximumWeight để giới hạn retention.
- [ ] Ước lượng overhead ngoài payload và để headroom cho heap/GC.
- [ ] Chọn eviction/admission policy theo workload và scan pattern.
- [ ] Có explicit invalidation cho thay đổi nguồn cần phản ánh sớm.
- [ ] Có single-flight, timeout và concurrency bound cho loader.
- [ ] Thêm TTL jitter nếu nhiều entry có nguy cơ hết hạn đồng loạt.
- [ ] Phân biệt refresh, expiration và invalidation.
- [ ] Không dùng weak/soft references thay cho capacity bound.
- [ ] Kiểm soát key scope theo tenant, locale, permission và version.
- [ ] Theo dõi hit/miss, load, eviction, expiration, weight và stale serving.
- [ ] Test thời gian bằng clock/ticker giả lập thay vì sleep dài.
- [ ] Kiểm thử stampede, invalidation, refresh failure và memory plateau.

## 24. Nguyên tắc áp dụng

TTL giới hạn tuổi dữ liệu kể từ lần ghi; idle expiration giới hạn thời gian không được truy cập; eviction theo size/weight giữ cache trong ngân sách bộ nhớ. Ba cơ chế bổ sung cho nhau và không thay thế explicit invalidation khi correctness yêu cầu cập nhật sớm.

Hãy chọn TTL theo freshness budget, idle timeout theo pattern truy cập, capacity theo memory budget và eviction policy theo workload. Sau đó kiểm chứng bằng hit/miss, load latency, eviction, memory profile và test thời gian có thể kiểm soát. Cache chỉ an toàn khi dữ liệu được giữ đúng thời hạn, đúng phạm vi key và trong giới hạn tài nguyên mà service có thể chịu được.
