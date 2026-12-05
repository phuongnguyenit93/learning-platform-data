# Đo hit rate cùng chi phí heap và chi phí tải lại

Cache giữ dữ liệu đã được đọc hoặc tính toán để request sau có thể lấy nhanh hơn. Một cache có hit rate cao chưa chắc có lợi: nó có thể giữ hàng triệu object trong heap, làm tăng GC, eviction và chi phí đồng bộ, trong khi dữ liệu được cache vốn rất rẻ để tải lại. Ngược lại, cache có hit rate thấp vẫn có thể đem lại giá trị lớn nếu các lần hit tránh được truy vấn database đắt, lời gọi service chậm hoặc phép tính CPU nặng.

Đánh giá cache cần đặt ba nhóm số liệu cạnh nhau: **hiệu quả truy cập**, **chi phí giữ dữ liệu trong bộ nhớ** và **chi phí tải lại khi miss**. Hit rate cho biết bao nhiêu lần lookup được phục vụ từ cache; heap footprint cho biết dữ liệu và metadata đang chiếm bao nhiêu bộ nhớ; reload cost cho biết miss làm tiêu tốn bao nhiêu thời gian, CPU, I/O, connection và năng lực backend. Cần thêm độ tươi của dữ liệu và tác động lên latency để tránh tối ưu một chỉ số trong khi làm hệ thống xấu đi.

Bài học này hướng dẫn định nghĩa hit/miss đúng, đo hit rate theo request/byte/chi phí, ước lượng retained heap, đo load penalty, phân tích eviction và cache churn, rồi quyết định cache có đáng giữ hay cần thay đổi kích thước, TTL, admission policy hoặc cách tải dữ liệu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa hit, miss, bypass, negative hit và load failure.
- Tính request hit rate, byte hit ratio và reload-cost-weighted hit ratio.
- Phân biệt hit rate tích lũy với hit rate trong từng khoảng thời gian.
- Đo heap footprint và retained size của cache.
- Hiểu vì sao shallow size của entry không bằng chi phí heap thực tế.
- Theo dõi allocation rate, live set, GC và eviction.
- Đo thời gian, CPU, I/O và backend resource tiêu tốn cho mỗi lần tải lại.
- Phân biệt cache miss với backend load thực tế khi có request coalescing.
- Nhận diện cache stampede, churn, pollution và cold-start behavior.
- Đánh giá trade-off giữa memory budget, reload cost và freshness.
- Dùng metrics/JMX/JFR/heap dump để xác minh lợi ích của cache.
- Thiết kế benchmark và canary để quyết định cache size, TTL và admission policy.

## 1. Cache làm gì trong vòng đời request?

Một cache ánh xạ key sang value. Khi request cần dữ liệu, ứng dụng tra key:

1. Nếu entry còn hợp lệ và có trong cache, ứng dụng trả value từ cache.
2. Nếu không có entry, ứng dụng tải hoặc tính dữ liệu từ nguồn gốc.
3. Ứng dụng có thể lưu kết quả vào cache theo policy.
4. Entry bị thay thế, hết hạn hoặc invalidation khi không còn phù hợp.

~~~mermaid
flowchart TD
    A[Request needs value] --> B[Cache lookup]
    B --> C{Valid entry found?}
    C -- Yes --> D[Cache hit]
    D --> E[Return cached value]
    C -- No --> F[Cache miss]
    F --> G[Load from source]
    G --> H{Load succeeded?}
    H -- No --> I[Report load failure]
    H -- Yes --> J[Admit value if policy allows]
    J --> K[Return loaded value]
~~~

Cache không nhất thiết lưu mọi kết quả miss. Admission policy có thể từ chối entry quá lớn, ít được dùng hoặc có giá trị tái sử dụng thấp. Khi đó request vẫn được phục vụ nhưng không tạo entry lâu dài.

### Các thành phần cần đo

| Thành phần | Ý nghĩa | Số liệu liên quan |
|---|---|---|
| Key | Định danh dữ liệu | Cardinality, kích thước key, phân bố truy cập |
| Value | Dữ liệu được giữ | Retained bytes, object count, tuổi entry |
| Lookup | Một lần kiểm tra cache | Hit, miss, bypass, lookup latency |
| Loader | Hàm tải/tính dữ liệu khi miss | Load count, success/failure, load latency |
| Admission | Quyết định đưa value vào cache | Admission/rejection count |
| Eviction | Loại entry do giới hạn dung lượng | Eviction count, evicted weight |
| Expiration | Loại entry theo TTL/idle time | Expiration count, entry age |
| Invalidation | Loại entry do dữ liệu thay đổi | Invalidation count và propagation delay |

Đếm lookup, load và entry lifecycle riêng giúp giải thích vì sao một cache có hit rate như vậy và đang tiêu tốn tài nguyên ở đâu.

## 2. Định nghĩa hit rate đúng

Hit rate theo số lần lookup:

\[
HitRate = \frac{Hits}{Hits + Misses}
\]

Miss rate:

\[
MissRate = \frac{Misses}{Hits + Misses} = 1 - HitRate
\]

Ví dụ trong một khoảng đo có 900.000 hit và 100.000 miss:

- Tổng lookup hợp lệ: 1.000.000.
- Hit rate: 90%.
- Miss rate: 10%.

Hit rate phải dùng cùng một định nghĩa cho mọi cache và mọi khoảng đo. Nếu một cache tính bypass như miss còn cache khác loại bypass ra khỏi mẫu số, hai con số không thể so sánh trực tiếp.

### Hit, miss và bypass

- **Hit:** cache tìm thấy entry hợp lệ và trả được value.
- **Miss:** lookup đủ điều kiện nhưng không có entry hợp lệ.
- **Bypass:** ứng dụng chủ động bỏ qua cache, ví dụ request yêu cầu dữ liệu mới nhất hoặc cache đang bị tắt.
- **Load success:** loader tải được value sau miss.
- **Load failure:** loader thất bại; không đồng nghĩa cache lookup là hit.
- **Admission rejection:** value được tải thành công nhưng policy không lưu vào cache.

Một request bypass không nên tự động được cộng vào miss nếu mục tiêu là đo hiệu quả của cache lookup. Hãy báo riêng bypass count và nêu rõ mẫu số.

### Negative cache hit

Cache có thể lưu kết quả âm như “không tồn tại”, “không có quyền” hoặc “không tìm thấy cấu hình”. Lookup sau đó có thể là hit dù value biểu diễn trạng thái không có dữ liệu.

Negative caching có ích khi kết quả âm đắt để xác nhận và ít thay đổi. Nhưng cần TTL ngắn hoặc invalidation phù hợp để một bản ghi mới tạo không bị che bởi negative entry cũ.

Nên phân biệt positive hit và negative hit nếu chúng có freshness policy hoặc giá trị nghiệp vụ khác nhau.

### Không có request không có nghĩa hit rate 100%

Nếu tổng lookup bằng 0, hit rate không xác định. Một số thư viện có thể trả giá trị mặc định 1.0 khi chưa có request; dashboard nên hiển thị N/A hoặc “chưa có mẫu” thay vì coi đó là cache hoàn hảo.

## 3. Đo hit rate theo khoảng thời gian

Nhiều cache library cung cấp hit/miss counters tích lũy từ lúc cache được tạo. Tỷ lệ tích lũy có thể che giấu sự thay đổi gần đây.

Ví dụ:

- Từ khi khởi động: 9 triệu hit, 1 triệu miss → 90%.
- Trong 5 phút gần nhất: 20.000 hit, 30.000 miss → 40%.

Cache đang suy giảm trong workload hiện tại dù con số tích lũy vẫn là 90%.

Với counter tích lũy, tính delta giữa hai lần scrape:

\[
IntervalHitRate =
\frac{\Delta Hits}{\Delta Hits + \Delta Misses}
\]

Trong đó:

\[
\Delta Hits = Hits_{now} - Hits_{previous}
\]

Cần xử lý counter reset khi process restart, cache được recreate hoặc metrics exporter đổi series. Nếu counter giảm, bắt đầu một cửa sổ mới thay vì tính delta âm.

### Cửa sổ đo

Chọn cửa sổ đủ dài để có mẫu đại diện nhưng đủ ngắn để phát hiện thay đổi:

- 1 phút: hữu ích cho alert nhanh nhưng dễ dao động khi traffic thấp.
- 5–15 phút: phù hợp dashboard vận hành thông thường.
- 1 giờ hoặc 1 ngày: hữu ích cho chu kỳ traffic và workload có giờ cao điểm.

Không so sánh cache warm-up 30 giây với steady state cả ngày. Ghi rõ thời gian warm-up, cửa sổ đo và số lookup trong mẫu.

## 4. Hit rate theo request không kể toàn bộ câu chuyện

Một hit cho object cấu hình 200 byte và một hit cho object catalog 2 MiB đều được tính là một hit. Nhưng lượng dữ liệu và công việc được tránh rất khác nhau.

### Request hit rate

\[
RequestHitRate =
\frac{Số\ lookup\ hit}{Tổng\ lookup\ đủ\ điều\ kiện}
\]

Chỉ số này phù hợp khi các lookup có chi phí và kích thước tương đối giống nhau.

### Byte hit ratio

Nếu cache phục vụ dữ liệu có kích thước khác nhau, có thể đo:

\[
ByteHitRatio =
\frac{Bytes\ served\ from\ cache}
{Bytes\ requested\ from\ cache}
\]

Byte hit ratio cho biết bao nhiêu byte được phục vụ từ cache thay vì nguồn gốc. Cần định nghĩa byte theo payload logic, byte đã giải nén hay byte truyền qua network; không trộn các đơn vị.

### Reload-cost-weighted hit ratio

Để đánh giá công việc được tránh, gán chi phí tải lại ước lượng cho từng loại key hoặc workload:

\[
WeightedHitRate =
\frac{\sum_{i \in Hits} ReloadCost_i}
{\sum_{i \in AllLookups} ReloadCost_i}
\]

ReloadCost có thể là CPU time, database service time, remote-call cost hoặc điểm chi phí quy đổi nhất quán. Không cộng trực tiếp milliseconds, bytes và CPU cycles nếu chưa có mô hình quy đổi.

Ví dụ:

- 90% lookup hit nhưng các key hit chủ yếu tải lại rất rẻ.
- 10% lookup miss rơi vào dữ liệu lớn cần truy vấn phức tạp.
- Request hit rate có thể là 90%, nhưng weighted hit rate thấp hơn nhiều.

Đây là lý do không nên chọn cache chỉ bằng request hit rate.

## 5. Phân tích theo loại key và nhóm workload

Một con số toàn cache có thể che giấu nhóm key đang hoạt động kém. Phân tích theo nhóm ổn định:

- Cache name hoặc domain.
- Endpoint/operation group.
- Tenant tier hoặc workload class nếu cardinality được kiểm soát.
- Positive/negative result.
- Data size class.
- Loader/source type.
- Hot key/cold key category.
- Read path hoặc consistency mode.

Ví dụ bảng:

| Nhóm | Lookups | Hit rate | Avg reload cost | Ý nghĩa |
|---|---:|---:|---:|---|
| Static configuration | 100.000 | 99% | 2 ms | Hit cao nhưng reload rẻ |
| Product metadata | 500.000 | 92% | 18 ms | Có thể tiết kiệm backend đáng kể |
| Permission lookup | 200.000 | 70% | 4 ms | Cần xem consistency và freshness |
| Large report fragment | 20.000 | 35% | 250 ms | Hit thấp nhưng miss đắt |

Không gắn raw cache key, user ID, session ID hoặc request ID làm label metrics. Cardinality cao có thể khiến chính hệ thống metrics tiêu tốn bộ nhớ và CPU. Dùng nhóm key hoặc query fingerprint đã chuẩn hóa.

## 6. Đo chi phí heap của cache

Một cache giữ reference đến key và value. Chi phí heap không chỉ là kích thước payload mà còn gồm object header, reference, entry node, hash table bucket, metadata TTL/eviction, listener, statistics và object graph được giữ sống qua reference.

Một cache entry có thể giữ cả cây object lớn. Nếu value giữ reference đến parent, collection, class loader hoặc payload khác, toàn bộ object graph reachable đó có thể còn sống dù caller không còn dùng.

### Shallow size và retained size

- **Shallow size:** bộ nhớ trực tiếp của một object, không tính object khác mà nó tham chiếu.
- **Retained size:** lượng bộ nhớ có thể được giải phóng nếu object đó và các object chỉ được nó giữ tham chiếu không còn reachable từ root khác.

Retained size hữu ích hơn khi tìm cache đang giữ heap. Nhưng nếu nhiều cache hoặc component cùng tham chiếu một object, không được cộng retained size của từng root một cách máy móc vì có thể đếm trùng.

### Ví dụ object graph

~~~mermaid
flowchart TD
    A[Cache map] --> B[Entry node]
    B --> C[Key object]
    B --> D[Value object]
    D --> E[Array / collection]
    D --> F[Nested objects]
    F --> G[Shared reference]
~~~

Entry node và map metadata là overhead của cache. Value có thể giữ mảng, collection hoặc object lồng nhau. Shared reference có thể còn được component khác giữ nên không thể quy toàn bộ retained graph cho một cache.

### Heap footprint không bằng số entry nhân payload trung bình

Ước lượng đơn giản:

\[
EstimatedHeap \approx
EntryCount \times (KeyBytes + ValueBytes + EntryOverhead)
\]

Đây chỉ là mô hình sơ bộ. Nó có thể bỏ sót:

- Hash table capacity và unused buckets.
- Object alignment và compressed references.
- Collection backing arrays.
- Shared objects và duplicate references.
- TTL/eviction metadata.
- Listener, callback và stats state.
- String representation, char/byte arrays.
- Object graph giữ qua value.
- Allocation tạm thời trong loader và serialization.

Dùng estimator để lập budget ban đầu, rồi xác minh bằng heap profile/dump.

## 7. Đo cache footprint trên JVM

Nên kết hợp nhiều nguồn:

### Heap usage

Dùng MemoryMXBean hoặc JMX để theo dõi heap used, committed và max. Với mỗi memory pool, theo dõi old generation/tenured usage nếu collector expose.

Heap used toàn JVM không chỉ là cache. Nó còn chứa request state, thread stacks nằm ngoài heap, framework, class metadata, temporary allocations và các object khác.

### Live set sau GC

So sánh heap usage sau các chu kỳ GC tương đương hoặc dùng live-set analysis. Nếu cache được warm lên, live set sau GC có thể tăng và giữ ở mức cao.

Không chủ động gọi System.gc() trong production chỉ để đo cache. GC có thể bị disable, chỉ là hint và làm sai lệch latency.

### Allocation rate

Cache lookup có thể tránh load nhưng bản thân key construction, wrapper, metric tagging, deserialization và copy vẫn tạo allocation. Đo bytes allocated per operation và allocation rate để biết cache có thực sự giảm allocation hay chỉ chuyển nơi cấp phát.

### Heap dump và dominator tree

Heap dump giúp xác định object nào giữ cache entry và value graph:

- Tìm cache map/segment/root.
- Xem dominator tree.
- Kiểm tra retained size.
- So sánh key/value class counts.
- Tìm listener hoặc reference ngoài dự kiến.
- Kiểm tra entry đã hết hạn nhưng vẫn reachable do cleanup chưa chạy hoặc cache reference khác.

Heap dump có thể chứa dữ liệu nhạy cảm; chỉ thu thập, lưu và chia sẻ theo quy trình bảo mật.

### JFR

Java Flight Recorder có thể giúp quan sát allocation, GC, object statistics và latency trong một khoảng chạy. JFR phù hợp để xác định allocation hotspots và tác động của cache warm-up, nhưng không phải lúc nào cũng cung cấp retained size chính xác cho từng cache.

## 8. Cache size, weight và giới hạn heap

Một cache cần giới hạn rõ ràng. Có hai kiểu thường gặp:

- **Maximum size:** giới hạn số entry.
- **Maximum weight:** giới hạn tổng weight do ứng dụng ước lượng.

Maximum size phù hợp khi entry có kích thước tương đối đồng đều. Maximum weight hữu ích khi value có kích thước rất khác nhau.

Weight không tự động bằng heap retained size thật. Weigher thường là hàm ước lượng theo key/value; overhead của map, entry node, alignment và object graph có thể không được tính đầy đủ.

### Ví dụ dùng Caffeine

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, Profile> cache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, Profile value) ->
        estimateBytes(key, value))
    .recordStats()
    .build();
~~~

Ví dụ minh họa cache có budget weight 64 MiB. Hàm estimateBytes cần trả về một số nguyên không âm theo cùng đơn vị weight, ở đây là byte ước lượng. Đây không phải cam kết cache chỉ chiếm đúng 64 MiB heap; cần dành thêm headroom cho metadata và object graph.

Weigher là phép ước lượng tại thời điểm entry được thêm hoặc cập nhật. Nếu value bị mutate tại chỗ sau khi đưa vào cache, weight không tự tính lại chỉ vì object lớn lên hoặc nhỏ đi. Ưu tiên immutable value hoặc thay entry bằng value mới để cache cập nhật weight. Kiểm tra contract và version của thư viện đang dùng.

Nếu entry rất lớn, kiểm tra giới hạn kiểu int của weight từng entry và xác định policy cho entry vượt budget. Không để estimator overflow hoặc trả weight âm.

### Đặt cache budget từ heap budget

Không cấp toàn bộ heap cho cache. Một cách lập kế hoạch:

\[
CacheBudget =
HeapBudget - BaselineLiveSet - RequestHeadroom - SafetyMargin
\]

Trong đó:

- HeapBudget: phần heap ứng dụng có thể sử dụng theo cấu hình.
- BaselineLiveSet: dữ liệu sống cần thiết khi cache nhỏ hoặc tắt.
- RequestHeadroom: bộ nhớ cần cho peak request/concurrency.
- SafetyMargin: khoảng an toàn cho burst, GC và sai số ước lượng.

Đây là mô hình budget, không phải phép tính sizing chính xác. Xác minh bằng tải thực tế và heap profile.

### Nhiều cache phải chia sẻ một budget

Nếu mỗi team đặt maxWeight độc lập, tổng cache có thể vượt heap budget. Quản lý tổng ngân sách theo process và phân bổ cho từng cache:

| Cache | Budget weight | Lý do |
|---|---:|---|
| Configuration | 8 MiB | Entry nhỏ, reload rẻ |
| Product metadata | 64 MiB | Tái sử dụng cao |
| Authorization | 16 MiB | Cần freshness chặt |
| Report fragments | 96 MiB | Entry lớn, miss đắt |
| Tổng | 184 MiB | Cần xác minh overhead và live set |

Số liệu chỉ là ví dụ. Budget từng cache cần được điều chỉnh theo retained heap, hit value, reload cost và consistency requirement.

Budget trên thường là budget của một process/instance. Nếu service chạy 8 replica và mỗi replica giữ cache local 184 MiB, tổng footprint cache trong cluster có thể gần 8 lần con số đó, chưa tính overhead và chênh lệch warm-up. Theo dõi cả footprint mỗi instance lẫn tổng số replica để dự báo backend và memory capacity.

## 9. TTL, expiration và eviction ảnh hưởng hit rate ra sao?

TTL quy định thời gian một entry được xem là hợp lệ theo policy. Expiration có thể xảy ra theo thời gian từ lúc write hoặc theo idle access tùy cache library.

Eviction xảy ra khi cache cần giải phóng capacity hoặc theo policy thay thế. Một entry có thể bị eviction trước TTL nếu cache chạm giới hạn size/weight.

Các nguyên nhân miss phổ biến:

- Key chưa từng được cache.
- Entry đã hết TTL.
- Entry bị eviction vì capacity.
- Invalidation do dữ liệu thay đổi.
- Cache bị restart hoặc cold start.
- Admission policy từ chối lưu value.
- Key khác nhau do normalization không nhất quán.
- Value bị loại sau validation failure.

Đo miss reason nếu library expose; nếu không, có thể instrument các path chính ở application layer. Không suy ra mọi miss đều do cache quá nhỏ.

### TTL dài và TTL ngắn

TTL dài có thể tăng hit rate nhưng tăng nguy cơ stale data và giữ entry lâu. TTL ngắn cải thiện freshness nhưng tăng reload cost và churn.

TTL nên dựa trên:

- Tần suất dữ liệu thay đổi.
- Mức chấp nhận stale.
- Cơ chế invalidation.
- Chi phí reload.
- Số lượng key và memory budget.
- Khả năng refresh nền.

### Expiration không nhất thiết giải phóng heap ngay tại đúng thời điểm

Một số cache thực hiện cleanup expiration theo access, scheduler hoặc maintenance pass. Entry đã hết hạn theo semantics có thể chưa được dọn vật lý ngay lập tức. Đo estimated size, expired count và heap footprint riêng; không giả định TTL hết là heap giảm tức thì.

## 10. Eviction policy và admission policy

Eviction quyết định entry nào rời cache khi cần capacity. Admission quyết định entry mới có được lưu hay không.

Các policy thường gặp:

- **LRU:** loại entry ít được truy cập gần đây.
- **LFU:** ưu tiên giữ entry được truy cập thường xuyên.
- **TinyLFU/W-TinyLFU:** dùng thông tin tần suất để quyết định admission/eviction và chống scan pollution.
- **FIFO/segmented policies:** chọn theo thứ tự hoặc phân vùng lifecycle.
- **Size/weight-aware:** tính cả kích thước entry thay vì chỉ số lượng.

Không có policy tốt nhất cho mọi workload. LRU phù hợp một số locality patterns nhưng có thể bị scan tuần tự làm đẩy hot entries. LFU có thể giữ key từng hot nhưng đã hết nhu cầu. Admission policy giúp tránh cache mọi dữ liệu chỉ xuất hiện một lần.

### Cache pollution

Một workload scan qua hàng triệu key một lần có thể đẩy các key thường xuyên ra khỏi cache. Hit rate sau scan giảm dù dung lượng cache không đổi.

Để phát hiện:

- Theo dõi eviction rate.
- Theo dõi hit rate của nhóm hot keys.
- Quan sát key frequency distribution.
- So sánh cache size với working set.
- Thử admission policy hoặc segmented cache.

Không log từng key để phân tích nếu cardinality lớn; dùng sampling hoặc sketch/frequency histogram.

### Cache churn

Churn xảy ra khi entry bị thêm và loại liên tục:

- Entry count ổn định nhưng eviction và load rate cao.
- Cùng key bị tải lại nhiều lần.
- Cache giữ nhiều entry ít được dùng.
- TTL/size policy không phù hợp working set.

Hit rate có thể thấp do churn. Nhưng eviction rate cao chưa tự động là lỗi: cache bounded cần eviction khi capacity đầy. Hãy xem giá trị reload bị tránh và memory cost.

## 11. Đo chi phí tải lại khi miss

Reload cost không chỉ là thời gian của câu lệnh loader. Nó có thể gồm:

- Chờ connection pool.
- Database execution và fetch.
- Remote API latency.
- Network transfer.
- CPU computation.
- Deserialization/decompression.
- File/object storage I/O.
- Lock hoặc queue wait.
- Retry/backoff.
- Authentication và TLS.
- Mapping/copy vào object model.

Đo riêng các thành phần quan trọng để biết cache đang tránh chi phí nào.

### Các metric loader

| Metric | Ý nghĩa |
|---|---|
| load attempts | Số lần loader thực sự được gọi |
| load success | Số lần tải thành công |
| load failure | Số lần tải thất bại |
| load duration | Thời gian từ bắt đầu đến hoàn tất |
| loader CPU time | CPU time tiêu thụ nếu đo được |
| backend wait | Thời gian chờ DB/API/connection pool |
| bytes loaded | Payload đọc từ nguồn gốc |
| retries per load | Số lần retry trong một load |
| load concurrency | Số loader đang chạy đồng thời |
| load queue wait | Thời gian chờ trước khi loader bắt đầu |

Đo p50/p95/p99 và phân bố, không chỉ average. Một nhóm key hiếm nhưng có miss penalty cực lớn có thể quyết định giá trị cache.

### Miss không luôn bằng backend load

Khi nhiều request đồng thời miss cùng một key, cache có thể coalesce/single-flight các load:

- 100 request lookup cùng key.
- 100 lookup miss theo quan sát của caller hoặc chỉ 1 loader tùy implementation.
- Một backend load có thể phục vụ cả 100 request.

Định nghĩa counters rõ ràng:

- Lookup misses: số lần cache lookup không có entry.
- Loader invocations: số lần thực sự gọi nguồn gốc.
- Coalesced waiters: số request chờ kết quả load đang chạy.
- Load successes/failures: kết quả của loader.

Không dùng loader invocation count làm mẫu số hit rate nếu cache library định nghĩa hit/miss theo lookup.

## 12. Chi phí được tránh nhờ cache

Với mỗi nhóm key i:

\[
AvoidedReloadCost_i \approx HitCount_i \times AverageReloadCost_i
\]

Tổng chi phí reload được tránh:

\[
AvoidedReloadCost \approx \sum_i AvoidedReloadCost_i
\]

Đây là ước lượng. Nếu các lần load có concurrency, shared work hoặc cache coalescing, không thể cộng wall-clock latency rồi gọi đó là CPU time tiết kiệm.

AverageReloadCost_i cần được ước lượng cho workload của key group đó. Average loader cost chỉ đo trên các miss hiện tại có thể bị lệch vì key hot thường ít xuất hiện trong tập miss, còn miss quan sát được thường nghiêng về key cold. Có thể dùng baseline khi cache tắt, replay có kiểm soát hoặc sample loader cost theo nhóm để ước lượng phản thực tế. Nếu nhiều lookup vốn được coalesce thành một backend load, không nhân mọi hit với một load độc lập rồi coi đó là backend work thực sự đã tránh.

Dùng đúng đơn vị:

- CPU milliseconds avoided.
- Database service time avoided.
- Remote bytes avoided.
- Backend request count avoided.
- Estimated monetary/API cost avoided.
- Request latency impact measured separately.

### Chi phí cache cũng cần tính

Cache tạo ra chi phí:

- Lookup/hash/locking.
- Object allocation cho key/wrapper/metrics.
- Heap retained size.
- GC scanning và collection.
- Refresh/invalidation traffic.
- Serialization/copy.
- Synchronization giữa thread.
- Operational complexity và stale-data risk.

Một mô hình lợi ích:

\[
NetBenefit \approx AvoidedReloadCost
- CacheLookupCost
- MaintenanceCost
- MemoryPressureCost
\]

Freshness risk và consistency violation thường là ràng buộc correctness, không nên tùy tiện quy thành một khoản cost nhỏ để đánh đổi.

Không trừ bytes trực tiếp khỏi milliseconds. Nếu muốn một điểm số tổng hợp, cần quy đổi các thành phần sang đơn vị kinh doanh hoặc resource cost đã định nghĩa.

## 13. Ví dụ tính hit rate và reload cost

Giả sử trong 15 phút:

- 1.000.000 cache lookups.
- 820.000 hits.
- 180.000 misses.
- 150.000 loader invocations vì một số miss được coalesce.
- Loader service time trung bình 12 ms.
- Cache lookup latency p95 là 0,2 ms.

Request hit rate:

\[
820{,}000 / 1{,}000{,}000 = 82\%
\]

Miss rate là 18%.

Nếu 820.000 hit tương ứng với những lần tải lại trung bình 12 ms có thể tránh được, mô hình đơn giản ước lượng 9.840 giây backend service time tránh được. Con số này chỉ có ý nghĩa nếu 12 ms là chi phí service additive có thể gán cho các lookup hit; không coi nó là 9.840 giây latency người dùng được cộng dồn.

Cần kiểm tra thêm:

- 150.000 loader invocation so với 180.000 miss: có coalescing hay admission behavior nào?
- Miss load failure bao nhiêu?
- Loader CPU time bao nhiêu?
- Database wait time bao nhiêu?
- Heap retained size tăng bao nhiêu?
- GC pause/CPU có tăng không?
- Dữ liệu cache có stale không?
- p95/p99 request latency cải thiện không?

82% hit rate một mình chưa đủ để quyết định giữ cache.

## 14. So sánh hai cache có hit rate khác nhau

Giả sử:

| Chỉ số | Cache A | Cache B |
|---|---:|---:|
| Request hit rate | 95% | 55% |
| Avg reload cost | 1 ms | 80 ms |
| Estimated heap | 500 MiB | 80 MiB |
| Lookup volume | 1 triệu | 200.000 |
| Freshness requirement | 5 phút | 1 giờ |

Cache A có hit rate cao nhưng mỗi miss rất rẻ và giữ nhiều heap. Cache B có hit rate thấp hơn nhưng miss đắt hơn nhiều và footprint nhỏ.

Để đánh giá, tính tổng backend work được tránh theo đơn vị phù hợp, sau đó đối chiếu với heap/GC cost, freshness và SLO. Cache B có thể đáng giữ hơn dù hit rate thấp hơn. Cache A có thể cần giảm size, bỏ một số key hoặc thay bằng lookup rẻ hơn.

## 15. Cache stampede và chi phí tải lại đột biến

Cache stampede xảy ra khi nhiều request cùng miss một key hoặc một nhóm key tại cùng thời điểm, dẫn đến nhiều loader chạy đồng thời.

Nguyên nhân:

- TTL của nhiều entry trùng nhau.
- Cache restart/cold start.
- Một hot key hết hạn.
- Invalidation hàng loạt.
- Backend chậm làm load kéo dài.
- Nhiều instance không chia sẻ cache.
- Retry đồng loạt sau outage.

Hậu quả:

- Backend request spike.
- DB/API connection pool cạn.
- Thread và queue tăng.
- Heap tăng do nhiều bản sao dữ liệu tạm.
- Request latency và error rate tăng.

### Single-flight hoặc request coalescing

Với một key, chỉ một loader được chạy; request khác chờ cùng kết quả. Điều này giảm backend load nhưng waiter vẫn tiêu thụ request state và có thể giữ thread/queue.

Cần giới hạn số waiter và thời gian chờ. Nếu loader thất bại, tránh để mọi waiter lập tức retry độc lập và tạo storm mới.

### TTL jitter

Thêm jitter vào expiration time để các entry không đồng loạt hết hạn:

~~~text
effective_ttl = base_ttl + random(-jitter, +jitter)
~~~

Chọn jitter phù hợp freshness requirement; không để TTL cộng jitter vượt maximum stale age được phép.

### Stale-while-revalidate

Một số hệ thống có thể trả entry cũ trong một khoảng stale grace period trong khi refresh nền. Chỉ dùng nếu nghiệp vụ chấp nhận stale data và có giới hạn tuổi rõ ràng. Với authorization, balance hoặc dữ liệu có consistency nghiêm ngặt, stale serving có thể không phù hợp.

## 16. Cache warm-up và cold-start behavior

Cache thường bắt đầu rỗng sau deploy hoặc restart. Trong giai đoạn warm-up:

- Hit rate thấp.
- Miss/load rate cao.
- Backend có thể bị dồn tải.
- Heap tăng nhanh khi entry được admit.
- GC và allocation rate có thể cao hơn steady state.

Không dùng warm-up interval để kết luận steady-state hit rate, nhưng cũng không bỏ qua nó: cold-start là sự kiện production thực tế.

Các chiến lược:

- Preload chỉ nhóm key có giá trị cao và được biết trước.
- Warm theo tốc độ giới hạn.
- Chia tải warm-up giữa instance.
- Giới hạn loader concurrency.
- Giữ cache cũ qua deploy nếu kiến trúc hỗ trợ an toàn.
- Tránh preload toàn bộ dataset nếu phần lớn không được truy cập.

Đo thời gian đạt hit rate mục tiêu, backend load peak và heap growth trong warm-up.

## 17. Freshness và chi phí của stale hit

Cache hit chỉ có giá trị nếu dữ liệu vẫn đáp ứng yêu cầu freshness. Một entry stale vẫn có thể được tính là hit theo thư viện cache, nhưng về nghiệp vụ đó có thể là kết quả sai.

Theo dõi:

- Entry age khi được hit.
- Tỷ lệ hit có age vượt soft TTL.
- Tỷ lệ response dùng stale data.
- Invalidation propagation delay.
- Refresh success/failure.
- Version mismatch.
- Maximum stale age.
- Số lần fallback về nguồn gốc.

### TTL và invalidation

TTL là giới hạn thời gian; invalidation phản ứng với thay đổi dữ liệu. Nếu hệ thống cần cập nhật gần tức thì, chỉ TTL dài có thể không đáp ứng.

Một mô hình:

- Fresh TTL: entry được coi là mới.
- Stale grace: có thể được phục vụ tạm nếu nghiệp vụ cho phép.
- Hard expiration: không được phục vụ nữa; phải tải lại hoặc báo lỗi.

Không phục vụ stale vô thời hạn khi loader lỗi. Cần policy rõ ràng cho từng loại dữ liệu.

### Cache key correctness

Hit rate cao không chứng minh cache key đúng. Nếu key bỏ sót tenant, locale, permission scope, version hoặc filter quan trọng, cache có thể trả nhầm dữ liệu.

Đưa mọi chiều ảnh hưởng kết quả vào key hoặc thiết kế partitioning phù hợp. Kiểm thử cross-tenant và authorization isolation; correctness luôn quan trọng hơn hit rate.

## 18. Đo memory pressure và GC cost

Cache giữ object lâu có thể làm tăng tỷ lệ object sống qua nhiều young GC và được promote sang old generation. Heap lớn hơn có thể làm GC scan nhiều object hơn và tăng pause hoặc concurrent GC CPU tùy collector.

Theo dõi cùng lúc:

- Heap used/committed/max.
- Old-generation occupancy.
- Live set sau GC tương đương.
- Allocation rate.
- Promotion rate.
- GC pause p95/p99.
- Concurrent GC CPU.
- Full GC count/time.
- Eviction và expiration rate.
- Cache retained heap estimate.

Một cache hit nhanh hơn nhưng làm p99 GC pause tăng có thể làm request p99 xấu đi.

### Heap headroom

Để cache gần hết Xmx làm giảm headroom cho request burst, deserialization, temporary buffer và deployment warm-up. Chừa đủ khoảng trống cho workload đỉnh và biến động live set.

Không đặt maxWeight chỉ dựa trên heap snapshot ở lúc idle. Chạy load test với request concurrency, payload và GC behavior gần production.

### Heap và off-heap

Cache có thể giữ heap objects, direct buffers hoặc native resource. Heap metrics không bao gồm toàn bộ native/off-heap memory. Nếu value tham chiếu direct buffer, phải theo dõi cả BufferPoolMXBean, process RSS và container memory theo phạm vi phù hợp.

Không kết luận “heap còn dư” nghĩa process còn nhiều memory; native memory, thread stack, metaspace và socket buffers vẫn tiêu thụ giới hạn container.

## 19. Theo dõi cache bằng Caffeine statistics

Caffeine có thể bật statistics bằng recordStats():

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;

Cache<String, Profile> cache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .recordStats()
    .build();

Profile profile = cache.get(key, this::loadProfile);

CacheStats stats = cache.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
long loadSuccess = stats.loadSuccessCount();
long loadFailure = stats.loadFailureCount();
long totalLoadNanos = stats.totalLoadTime();
long evictions = stats.evictionCount();
double cumulativeHitRate = stats.hitRate();
double averageLoadPenaltyNanos = stats.averageLoadPenalty();
~~~

Các API trên là ví dụ với Caffeine. recordStats() bật collection statistics; nếu không bật, số liệu có thể không được thu thập như mong đợi.

Thu thập statistics có chi phí instrumentation. Đo overhead khi bật recordStats() dưới tải đại diện, nhất là cache có lookup rate rất cao; nếu overhead đáng kể, cân nhắc sampling hoặc metrics ở lớp application phù hợp.

CacheStats là snapshot tích lũy. Dùng delta giữa các snapshot để tính interval rate và interval load duration. averageLoadPenalty là trung bình thời gian load theo đơn vị nanosecond của thư viện; xác minh API version đang dùng.

### Hit rate tích lũy

stats.hitRate() phản ánh counters tích lũy từ lúc cache được tạo. Không dùng nó thay cho interval hit rate nếu muốn phát hiện thay đổi gần đây.

Nếu chưa có lookup, một số API có thể trả giá trị mặc định cho hit rate. Dashboard cần kiểm tra requestCount trước khi hiển thị phần trăm.

### Eviction count không phải memory leak

Eviction tăng có thể là hành vi bình thường khi cache đạt giới hạn. Cần xem eviction rate cùng hit rate sau eviction, load count, weight và reload cost. Nếu eviction cao và cùng key bị tải lại nhiều lần, cache có thể quá nhỏ hoặc admission/TTL không phù hợp.

### Estimated size

estimatedSize() của cache là ước lượng số entry, không phải số byte heap chính xác. Dùng heap profile hoặc weight estimator để đánh giá footprint.

## 20. Instrumentation cho cache tự xây

Nếu cache tự quản lý, cần cập nhật counters tại đúng điểm quyết định lookup. Ví dụ đơn giản:

~~~java
V value = map.get(key);

if (value != null) {
    hits.increment();
    return value;
}

misses.increment();
return loadAndMaybeStore(key);
~~~

Đoạn code này chỉ minh họa instrumentation; nó không xử lý null value, expiration, concurrent load hoặc cache stampede. Nếu nhiều thread cùng miss một key, loadAndMaybeStore cần cơ chế coalescing hoặc compute atomic phù hợp.

Không tăng hit counter trước khi xác minh entry còn hợp lệ. Nếu TTL đã hết hoặc validation fail, đó là miss theo policy.

### Counter và timer

Tối thiểu:

- lookup_total{result=hit|miss|bypass|negative_hit}
- loader_invocations_total{source}
- loader_failures_total{reason_class}
- loader_duration
- cache_entry_count
- cache_weight_estimate
- cache_evictions_total
- cache_expirations_total
- cache_invalidations_total
- cache_load_waiters
- cache_entry_age
- stale_served_total

Metric names và labels cần ổn định. Không tạo series theo raw key.

### Metrics không nên làm chậm lookup

Counter increment thường rẻ nhưng metric label động, histogram quá nhiều bucket hoặc lock contention có thể tăng lookup cost. Benchmark instrumentation bật và tắt để đo overhead.

## 21. Dashboard kết hợp hit rate, heap và reload cost

Một dashboard tốt không gom tất cả thành một gauge. Hãy nhóm theo ba trục:

**Hiệu quả lookup**

- Interval request hit rate
- Byte hit ratio
- Weighted hit rate
- Hit/miss theo cache và workload
- Bypass và negative hit

**Chi phí bộ nhớ**

- Estimated cache weight
- Entry count và entry age
- Heap used/live set/old generation
- Allocation và GC pause
- Eviction/expiration/churn

**Chi phí tải lại**

- Loader invocation và failure
- Load latency p50/p95/p99
- Backend CPU/service time
- DB/API wait và bytes loaded
- Coalesced waiter và stampede

Đặt annotation cho deploy, cache clear, TTL/config change và backend incident. Nếu hit rate giảm cùng lúc với deploy, có thể là cold start. Nếu hit rate ổn định nhưng loader latency tăng, backend hoặc key distribution có thể thay đổi.

## 22. Cách chọn cache size bằng thử nghiệm

Một quy trình:

1. Đo baseline khi cache tắt hoặc ở size nhỏ.
2. Ghi request volume, latency, backend work, heap live set và GC.
3. Bật cache với size/weight nhỏ và TTL phù hợp.
4. Warm-up bằng workload đại diện.
5. Đo interval hit rate, weighted hit rate và reload work avoided.
6. Tăng size theo từng bước.
7. Ghi heap retained estimate và GC cost sau mỗi bước.
8. Theo dõi eviction, churn và stale rate.
9. Dừng tăng khi lợi ích reload giảm dần hoặc memory/GC cost tăng mạnh.
10. Chọn size có headroom dưới điểm bão hòa và kiểm tra khi traffic peak.

Đường cong thường có diminishing returns: tăng cache size ban đầu có thể tăng hit rate đáng kể, nhưng phần tăng thêm sau đó chỉ giữ các key hiếm.

~~~mermaid
flowchart TD
    A[Choose candidate cache size] --> B[Run representative workload]
    B --> C[Measure hit value, heap and reload cost]
    C --> D{Net benefit improves safely?}
    D -- Yes --> E[Increase size one step]
    E --> B
    D -- No --> F[Keep previous safe size]
    F --> G[Validate peak traffic and freshness]
~~~

Không dùng chỉ số hit rate tối đa làm tiêu chí dừng. Dừng khi phần lợi ích biên thấp hơn chi phí memory, GC, freshness và vận hành.

## 23. Benchmark phải đại diện workload thật

Một benchmark chỉ dùng uniform random keys có thể không phản ánh production. Cache thường có locality và skew:

- Zipf-like distribution: một số key được truy cập rất thường xuyên.
- Sequential scan: nhiều key chỉ truy cập một lần.
- Bursty hot key: một key tăng traffic đột ngột.
- Tenant skew: một tenant chiếm phần lớn traffic.
- Mixed value size: entry nhỏ và lớn xen kẽ.
- High cardinality: key mới liên tục.
- Cold start: cache rỗng sau restart.
- Expiration wave: nhiều entry hết hạn gần nhau.
- Backend degradation: loader chậm hoặc lỗi.

Benchmark nên tái tạo phân bố key, value size, concurrency, TTL, invalidation và request rate gần production.

### Warm và cold runs

Đo riêng:

- Cold start: cache rỗng.
- Warm-up: cache đang tích lũy working set.
- Steady state: hit/miss ổn định.
- Post-invalidation: dữ liệu bị xóa hoặc đổi version.
- Recovery: backend phục hồi sau outage.

### A/B và canary

So sánh instance có cache và không cache hoặc hai cấu hình cache trong cùng khoảng traffic tương đương. Kiểm soát khác biệt về node size, JVM flags, traffic mix và backend load.

Không kết luận từ một lần chạy ngắn. Lặp lại để giảm ảnh hưởng noise và xác nhận p95/p99.

## 24. Ví dụ: quyết định giảm cache size

Giả sử cache hiện tại:

- Weight budget: 512 MiB.
- Request hit rate: 94%.
- Weighted hit rate: 91%.
- Old-gen live set tăng 400 MiB so với cache tắt.
- GC CPU tăng 7 điểm phần trăm.
- p99 request latency cải thiện 4 ms.
- Eviction rate thấp.
- Một nửa entry chỉ được hit một lần.

Phân tích:

1. Kiểm tra retained heap để xác minh 400 MiB có thực sự do cache giữ.
2. Nhóm entry theo tần suất và reload cost.
3. Xem nhóm chỉ-hit-once có reload rẻ không.
4. Thử admission policy chống scan pollution.
5. Giảm budget từng bước và đo weighted hit rate.
6. Giữ các key hot hoặc reload đắt.
7. Kiểm tra freshness và p99 trong peak load.

Nếu giảm xuống 256 MiB mà weighted hit rate chỉ giảm 1 điểm, GC CPU giảm và p99 vẫn đạt SLO, cấu hình nhỏ hơn có thể hiệu quả hơn. Đây là ví dụ minh họa; quyết định thực tế phải dựa trên đo đạc.

## 25. Khi cache hit rate cao nhưng hệ thống vẫn chậm

Một số khả năng:

- Cache lookup có lock contention.
- Key hashing/normalization tốn CPU.
- Value deserialization/copy sau hit vẫn đắt.
- Hit trả object lớn gây allocation downstream.
- GC scan nhiều object cache.
- Hot key tạo contention.
- Response serialization vẫn tốn CPU.
- Network/client response chậm ở tầng sau.
- Cache hit trả dữ liệu stale rồi cần revalidation.
- Cache nằm ở remote tier nên hit vẫn có network round trip.

Đo lookup latency riêng, không suy ra cache hit luôn nhanh. Phân tích end-to-end request span để biết thời gian nằm ở cache, loader hay bước sau.

## 26. Khi heap cao nhưng hit rate thấp

Các nguyên nhân:

- Cache size quá lớn so với working set.
- Key cardinality quá cao.
- TTL quá dài.
- Admission policy lưu key chỉ dùng một lần.
- Value giữ object graph lớn.
- Entry hết hạn nhưng cleanup chưa chạy.
- Cache không invalidation/eviction đúng.
- Một reference ngoài cache còn giữ value.
- Cache có nhiều bản sao cho cùng dữ liệu.
- Cache key normalization tạo nhiều key gần giống nhau.

Điều tra bằng entry count, weight, heap dominator, key distribution và eviction/expiration. Không chỉ giảm Xmx hoặc ép GC; cần tìm root reference giữ object.

## 27. Phân biệt cache retention với memory leak

Cache giữ object lâu có thể là hành vi dự kiến. Nó trở thành vấn đề khi:

- Entry không bị giới hạn hoặc policy không hoạt động.
- Key mới tăng không giới hạn.
- TTL/eviction không dọn entry như kỳ vọng.
- Listener, scheduled task hoặc closure giữ value sau eviction.
- Cache reference cũ không được thay thế khi reload cấu hình.
- ClassLoader hoặc application context cũ còn được cache giữ.
- Một cache local theo request vô tình trở thành static/global.

So sánh heap dump qua nhiều thời điểm. Nếu retained size của cache tăng theo cardinality và không đạt plateau, cần xem budget/admission. Nếu cache entry count giảm nhưng object vẫn sống, tìm reference bên ngoài cache.

### Eviction không đồng nghĩa object được GC ngay

Sau khi cache bỏ reference, object chỉ đủ điều kiện GC nếu không còn strong reference khác. GC cũng không chạy ngay tại thời điểm eviction. Heap used có thể chưa giảm dù cache size đã giảm.

Theo dõi entry count/weight và live set sau GC tương đương; hai chỉ số trả lời hai câu hỏi khác nhau.

## 28. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ nhìn request hit rate | Bỏ qua giá trị của từng miss | Đo byte và reload-cost-weighted hit |
| Dùng counter tích lũy cho alert ngắn hạn | Che giấu suy giảm gần đây | Tính delta theo cửa sổ |
| Coi bypass là miss | Làm sai mẫu số | Báo riêng bypass |
| Coi negative hit giống positive hit | Bỏ sót freshness khác nhau | Tách nhóm result |
| Dùng entry count làm heap size | Ước lượng thấp hoặc sai | Heap profile và retained size |
| Cộng retained size nhiều root | Đếm trùng object graph | Phân tích dominator/shared reference |
| Đặt maxWeight bằng heap thật | Vượt budget do overhead | Dành headroom và xác minh |
| Tăng TTL để tăng hit rate | Trả stale data | Freshness SLO và invalidation |
| Tăng cache size không đo reload cost | Giữ key ít giá trị | Đo lợi ích biên |
| Coi eviction là leak | Chẩn đoán sai | Đối chiếu size, load và churn |
| Bỏ qua warm-up | Backend spike khi deploy | Đo cold-start riêng |
| Không coalesce concurrent misses | Cache stampede | Single-flight và bounded waiters |
| Dùng raw key làm metric label | Cardinality bùng nổ | Nhóm key/operation ổn định |
| Chỉ đo average load latency | Bỏ sót tail | Theo dõi p50/p95/p99 |
| Dùng heap metrics để kết luận toàn bộ memory | Bỏ sót native/off-heap | Theo dõi RSS, direct buffer và container |
| Coi hit là dữ liệu đúng | Cache key sai hoặc stale | Test isolation, version và freshness |

## 29. Quy trình vận hành khi cache có dấu hiệu bất thường

Khi hit rate giảm hoặc heap tăng:

1. Xác định cache name, cửa sổ thời gian và request volume.
2. Kiểm tra counter reset, bypass và negative hit.
3. So sánh interval hit rate với baseline steady state.
4. Xem miss reason, load invocation và coalesced waiters.
5. Kiểm tra TTL, invalidation, deploy và cache warm-up.
6. Xem entry count, estimated weight và eviction/expiration.
7. Đối chiếu heap used, live set, old-gen và GC.
8. Dùng heap dump/JFR nếu retained graph hoặc allocation chưa rõ.
9. Đo reload duration, backend CPU, DB/API wait và bytes.
10. Kiểm tra freshness/stale serve và cache key correctness.
11. Thử giảm/tăng budget hoặc admission policy trên canary.
12. Xác minh request p95/p99, backend load và memory headroom sau thay đổi.

Nếu backend đang quá tải do stampede, giảm concurrency loader, bật coalescing và dùng backoff; không đồng loạt xóa cache vì có thể làm tình hình nặng hơn.

## 30. Checklist đánh giá một cache

- [ ] Hit, miss, bypass, negative hit và load failure được định nghĩa riêng.
- [ ] Hit rate được tính theo interval delta.
- [ ] Có request count để nhận biết mẫu quá nhỏ hoặc không có traffic.
- [ ] Có byte hit ratio nếu value size khác nhau đáng kể.
- [ ] Có weighted hit rate hoặc reload work avoided.
- [ ] Loader invocation được tách khỏi lookup miss.
- [ ] Load latency có p50/p95/p99.
- [ ] Có backend CPU/service time, wait và bytes loaded.
- [ ] Có entry count và weight estimate.
- [ ] Heap retained size được xác minh bằng profile/dump khi cần.
- [ ] Có heap live set, old-gen, allocation và GC metrics.
- [ ] Cache budget có headroom cho request và non-cache objects.
- [ ] TTL, invalidation và stale-serving policy rõ ràng.
- [ ] Có eviction/admission policy phù hợp workload.
- [ ] Có coalescing hoặc protection cho hot-key stampede.
- [ ] Metrics không gắn raw key hoặc label cardinality cao.
- [ ] Benchmark gồm cold, warm, steady, burst, scan và expiration.
- [ ] Có canary/A-B trước khi thay đổi size/TTL lớn.
- [ ] Quyết định dựa trên reload cost avoided và memory/GC cost.
- [ ] Cache key bảo đảm tenant, version và permission isolation.

## Kết luận

Hit rate cho biết cache phục vụ được bao nhiêu lookup, nhưng không nói đầy đủ cache đang tiết kiệm được bao nhiêu công việc. Hãy đo thêm byte hit ratio và reload-cost-weighted hit rate để phân biệt hit rẻ với hit tránh được truy vấn hoặc phép tính đắt.

Heap footprint phải được đánh giá theo retained object graph, metadata và GC impact. Entry count hoặc maximumWeight chỉ là ước lượng; dùng JMX, JFR và heap dump để xác minh khi cần. Đồng thời đo loader invocation, load duration, backend wait, CPU và bytes để hiểu chi phí thật của miss.

Cache tốt là cache đem lại lợi ích ròng trong memory budget và freshness requirement đã đặt ra. Chọn size, TTL, admission và refresh dựa trên workload đại diện; đo riêng cold start, steady state và peak traffic. Khi request hit rate, weighted benefit, retained heap, GC và reload cost được xem cùng nhau, cache có thể giảm tải backend mà không âm thầm làm cạn heap hoặc kéo dài thời gian phản hồi.

