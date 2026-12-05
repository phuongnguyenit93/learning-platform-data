# Giới hạn cache theo số phần tử và trọng lượng dữ liệu

## 1. Vì sao cache cần giới hạn cả số phần tử lẫn trọng lượng?

Cache giữ dữ liệu trong bộ nhớ để giảm latency, tránh truy vấn lặp lại và giảm tải cho database hoặc dịch vụ downstream. Nhưng dữ liệu trong cache thường tồn tại lâu hơn một request. Nếu không có giới hạn, cache có thể giữ object graph tăng theo số key đã từng truy cập và chiếm dần heap hoặc native memory.

Chỉ giới hạn số phần tử chưa đủ. Một cache có 10.000 phần tử nhỏ có thể chỉ dùng vài megabyte, trong khi 10.000 phần tử chứa JSON, ảnh thu nhỏ hoặc danh sách lớn có thể chiếm hàng gigabyte. Ngược lại, chỉ giới hạn tổng trọng lượng cũng có thể cho phép quá nhiều entry rất nhỏ, làm tăng object header, hash table metadata, key, node, listener và chi phí GC.

Một cache có ngân sách tốt cần xem xét ít nhất hai chiều:

- **Entry count:** số key/value đang được cache giữ.
- **Weight:** trọng lượng ước lượng của từng entry, thường dùng byte hoặc đơn vị gần với chi phí memory.

Ngoài ra còn cần giới hạn thời gian lưu, kích thước tối đa của một entry, số lần load đồng thời và ngân sách theo tenant hoặc nhóm dữ liệu. Các giới hạn này giải quyết những rủi ro khác nhau; TTL không thay thế size bound, và size bound không thay thế admission control.

## 2. Cache giữ object graph, không chỉ payload nhìn thấy

Khi cache một object, JVM giữ object đó và mọi object còn có thể truy cập thông qua các reference mạnh từ object graph. Trọng lượng thực tế có thể gồm:

- Key và value object.
- String backing storage, byte array, primitive array.
- Collection, map, list node và phần tử bên trong.
- Object wrapper, reference, header và alignment.
- Cấu trúc nội bộ của cache: hash table, node, queue, policy metadata.
- Object dùng chung được tham chiếu từ nhiều entry.

Ví dụ một value chứa `List<Product>` gồm 500 sản phẩm. Đếm một entry là một object hoặc đếm riêng kích thước JSON gốc sẽ đánh giá thấp lượng heap được giữ. Ngược lại, nếu nhiều entry cùng tham chiếu một immutable dictionary lớn, cộng toàn bộ dictionary vào từng entry có thể đếm trùng.

### 2.1. Shallow size và retained size

- **Shallow size** là kích thước trực tiếp của một object, không tính các object mà nó tham chiếu.
- **Retained size** là lượng bộ nhớ có thể được giải phóng nếu object đó và những object chỉ còn được giữ bởi nó không còn reachable.

Retained size phụ thuộc toàn bộ reference graph và có thể thay đổi khi object được chia sẻ giữa cache, request và component khác. Vì vậy, không có phép cộng đơn giản từ `object.getClass()` hoặc số field để tính chính xác memory của một entry.

Trong vận hành, cache thường dùng **weight ước lượng** để áp đặt ngân sách nhất quán. Hãy xem weight như đơn vị admission/eviction do ứng dụng định nghĩa, không phải số byte JVM đo chính xác.

## 3. Giới hạn theo số phần tử (`maximumSize`)

Giới hạn số entry phù hợp khi:

- Các value có kích thước tương đối đồng đều.
- Cardinality của key là rủi ro chính.
- Cần một giới hạn dễ hiểu và ít tốn chi phí ước lượng.
- Memory metadata trên mỗi entry là phần đáng kể.

Ví dụ, cache kết quả tra cứu mã quốc gia hoặc cấu hình nhỏ có thể dùng giới hạn số phần tử. Nếu mỗi entry có kích thước gần tương đương, số entry là proxy đủ hữu ích cho memory.

Tuy nhiên, `maximumSize=10_000` không có nghĩa cache dùng một lượng byte cố định. Khi value thay đổi từ 1 KiB lên 2 MiB, cùng số entry có thể làm memory tăng rất lớn.

## 4. Giới hạn theo trọng lượng (`maximumWeight`)

Với dữ liệu có kích thước biến thiên, nên gán weight cho mỗi entry và giới hạn tổng weight. Weight có thể dựa trên:

- Số byte của payload đã serialize hoặc encoded.
- Dung lượng backing array/buffer.
- Số phần tử con nhân với hệ số đo được.
- Ước lượng object graph cộng overhead trung bình.
- Một đơn vị chi phí tùy chỉnh phản ánh memory hoặc chi phí load.

Ví dụ: cache ảnh thumbnail có thể tính weight theo `width × height × bytesPerPixel`; cache response JSON có thể dùng độ dài byte của payload cộng overhead ước lượng cho object đã parse.

Không nên dùng một công thức duy nhất cho mọi loại value. Cache nhiều loại dữ liệu nên dùng type-specific estimator hoặc tách thành cache riêng để weight có ý nghĩa.

## 5. Dùng Caffeine với maximumSize hoặc maximumWeight

Caffeine là thư viện cache cho Java hỗ trợ giới hạn theo số entry hoặc trọng lượng. Ví dụ cache có value nhỏ, tương đối đồng đều:

```java
Cache<String, Country> countries = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterAccess(Duration.ofMinutes(30))
        .recordStats()
        .build();
```

Với value có kích thước khác nhau, có thể dùng `maximumWeight` và `Weigher`:

```java
Cache<String, ImageData> thumbnails = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ImageData value) ->
                estimateImageWeight(value))
        .expireAfterAccess(Duration.ofMinutes(10))
        .recordStats()
        .build();
```

Trong ví dụ, weight được tính theo byte ước lượng và cache có mục tiêu giữ tổng weight không vượt khoảng 64 MiB theo policy của Caffeine. Đây không phải cam kết rằng heap retained size chính xác luôn bằng hoặc thấp hơn 64 MiB; cache metadata, object dùng chung, allocation tạm và các vùng nhớ ngoài cache vẫn tiêu thụ memory.

`maximumSize` và `maximumWeight` là hai chế độ giới hạn thay thế nhau trong Caffeine builder; không cấu hình đồng thời cả hai trên cùng cache. Nếu cần hai giới hạn độc lập, phải thiết kế admission/policy nhiều chiều hoặc chọn weight có mức tối thiểu cho mỗi entry để phản ánh cả chi phí slot và payload.

### 5.1. Weigher phải nhanh và ổn định

`Weigher<K,V>` được gọi khi entry được thêm hoặc cập nhật. Hàm này nên:

- Tính toán nhanh, không block.
- Không gọi database, HTTP service hoặc đọc file.
- Không thay đổi value hoặc cache state.
- Trả về weight không âm theo contract thư viện.
- Dùng cùng một đơn vị cho mọi entry trong cache.
- Không phụ thuộc trạng thái mutable có thể thay đổi mà không ghi lại cache.

Trong Caffeine, `Weigher` trả về `int`, trong khi `maximumWeight` nhận `long`. Một entry có weight lớn hơn phạm vi biểu diễn của `int` cần được từ chối hoặc xử lý bằng cache/storage phù hợp; không âm thầm ép kiểu làm weight bị tràn.

## 6. Ước lượng weight cho từng loại dữ liệu

Weight nên bao gồm phần payload và overhead ước lượng. Ví dụ:

```java
static int estimateImageWeight(ImageData image) {
    long pixels = (long) image.width() * image.height();
    long pixelBytes = pixels * image.bytesPerPixel();
    long metadataBytes = 256; // Ước lượng cho object/metadata.
    long total = pixelBytes + metadataBytes;

    if (total > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Image is too large for this cache");
    }
    return (int) Math.max(1L, total);
}
```

Đây chỉ là ví dụ estimator. Nếu `ImageData` giữ cả encoded bytes, decoded pixel array và object metadata, phải tính các vùng nhớ thực sự được giữ; không cộng `width × height × bytesPerPixel` nếu value chỉ giữ compressed bytes. Ngược lại, nếu decoder tạo thêm pixel array thì chỉ tính encoded size sẽ đánh giá thấp.

Ví dụ khác:

| Loại value | Cách ước lượng có thể dùng | Rủi ro khi ước lượng |
|---|---|---|
| `byte[]` | `array.length` cộng overhead object | Chưa tính wrapper và cache node |
| `String` | Số byte backing storage ước lượng theo JDK/encoding | Compact Strings, coder và object layout thay đổi theo runtime |
| JSON đã parse | Payload byte cộng hệ số đo từ heap profiling | Object graph có thể lớn hơn payload nhiều lần |
| Danh sách | Số phần tử × average retained cost | Phần tử có thể chia sẻ object hoặc có kích thước khác nhau |
| Ảnh | Pixel count × bytes per pixel, cộng encoded/metadata nếu cùng được giữ | Có thể giữ đồng thời compressed và decoded data |
| Buffer | `capacity()` hoặc allocator charge | `remaining()` không phải backing memory |
| Kết quả truy vấn | Số row × average row/object cost | Row có thể chứa blob hoặc collection lồng nhau |

Hãy đo bằng heap profiler/JOL hoặc heap dump trên representative data để hiệu chỉnh estimator. Không cần đo retained size chính xác cho từng entry trong đường request nóng; thường dùng mẫu đại diện và hệ số bảo thủ.

## 7. Kết hợp count và weight khi cần hai giới hạn

Nếu cache cần cả giới hạn số entry lẫn tổng memory, có một số lựa chọn:

1. Dùng cache hỗ trợ trực tiếp cả hai giới hạn.
2. Dùng weighted cache với mức weight tối thiểu cho mỗi entry để tổng weight vừa phản ánh payload vừa đặt trần cardinality.
3. Tách dữ liệu thành nhiều cache có policy và ngân sách riêng.
4. Dùng một admission controller nhiều chiều bao quanh cache, đồng bộ với mọi đường insert, update, eviction và invalidate.

Không nên chỉ thêm một `AtomicInteger` tăng khi put và giảm trong eviction listener mà không xử lý race. Entry có thể bị thay thế, eviction bất đồng bộ hoặc invalidate đồng thời; bộ đếm riêng có thể lệch khỏi số entry thực tế.

### 7.1. Kết hợp bằng minimum weight

Giả sử memory budget là `M` byte và số entry tối đa mong muốn là `N`. Đặt mức weight tối thiểu cho mỗi entry:

\[
W_{min} = \left\lceil \frac{M}{N} \right\rceil
\]

Mỗi entry được tính:

\[
W_i = \max(EstimatedBytes_i, W_{min})
\]

Nếu tổng weight không vượt `M`, tổng estimated bytes cũng không vượt `M`; đồng thời số entry không thể vượt `N` vì mỗi entry tiêu thụ ít nhất `W_min`. Cách này bảo vệ cả hai chiều nhưng có thể dùng memory kém hiệu quả khi nhiều entry rất nhỏ, vì mỗi entry bị tính ít nhất một slot charge.

Đây là cách mã hóa hai giới hạn vào một weighted budget, không phải hai metric độc lập. Nếu cần count limit chính xác và tận dụng memory tối đa, nên dùng cache/policy có hỗ trợ hai dimension hoặc một admission controller được kiểm thử kỹ.

## 8. Không nhầm TTL với memory bound

TTL (`expireAfterWrite`, `expireAfterAccess`) giới hạn tuổi hoặc thời gian idle của entry. Nó không đặt giới hạn tổng memory.

Ví dụ cache TTL 1 giờ có thể nhận hàng triệu key trong 10 phút đầu và giữ chúng đến khi hết hạn. Nếu dữ liệu đến nhanh, cache vẫn có thể chiếm hết heap trước khi TTL có tác dụng.

Các cơ chế khác nhau:

| Cơ chế | Kiểm soát | Không bảo đảm |
|---|---|---|
| Maximum size | Số entry | Tổng byte thực tế |
| Maximum weight | Tổng weight ước lượng | Retained heap chính xác |
| Expire after write | Tuổi kể từ lần ghi | Memory tối đa |
| Expire after access | Thời gian không được truy cập | Cardinality tối đa khi traffic liên tục |
| Weak/soft reference | Khả năng giữ object phụ thuộc GC/reference strength | Ngân sách memory xác định và ổn định |
| Manual invalidate | Xóa entry theo sự kiện nghiệp vụ | Tự động giới hạn khi có key mới liên tục |

Một cache production thường kết hợp size/weight bound với expiration để vừa kiểm soát dung lượng vừa giới hạn dữ liệu cũ.

## 9. Eviction và admission là hai quyết định khác nhau

Khi cache đầy, **eviction** chọn entry hiện có để loại bỏ. **Admission** quyết định entry mới có nên được đưa vào cache hay không.

Nếu một key chỉ được đọc một lần trong batch scan lớn, đưa tất cả vào cache có thể đẩy dữ liệu nóng ra ngoài. Admission policy có thể từ chối những entry ít có khả năng được dùng lại. Caffeine dùng policy admission/eviction kết hợp để giảm cache pollution trong nhiều workload.

Eviction không phải lỗi nghiệp vụ nếu cache là bản sao có thể tái tạo từ source of truth. Caller phải chấp nhận cache miss và tải lại dữ liệu. Không dùng cache eviction để xóa dữ liệu bền vững hoặc thay thế transaction database.

## 10. Entry quá lớn cần policy riêng

Một entry đơn lẻ có thể chiếm gần hết cache budget. Trước khi insert, hãy so sánh weight ước lượng với giới hạn:

- Từ chối cache entry quá lớn nhưng vẫn trả kết quả cho caller.
- Chỉ cache metadata/summary thay vì payload đầy đủ.
- Lưu payload lớn ở object storage/disk và cache reference nhỏ.
- Dùng cache riêng với quota riêng cho nhóm dữ liệu lớn.
- Chia dữ liệu thành chunk nếu truy cập thường xuyên theo phần.

Không để một response 200 MiB chiếm phần lớn cache chỉ vì nó được truy cập một lần. Cache chỉ nên giữ dữ liệu mà chi phí giữ thấp hơn lợi ích tái sử dụng.

## 11. Cập nhật value mutable có thể làm weight sai

Weigher thường được tính khi entry được thêm hoặc cập nhật. Nếu value mutable thay đổi sau khi cache đã lưu, cache không tự biết weight mới.

Ví dụ:

```java
MutableDocument document = new MutableDocument();
cache.put("doc-1", document); // Weight được tính tại thời điểm put.

document.addLargeSection(section); // Cache không tự tính lại weight.
```

Cache có thể giữ một object lớn hơn nhiều so với weight đã ghi nhận. Cách an toàn:

- Ưu tiên immutable value.
- Tạo value mới rồi `put()` lại để tính weight mới.
- Nếu cần mutate tại chỗ, phải có cơ chế cập nhật weight đồng bộ với cache policy.
- Không cho nhiều thread thay đổi value mà không có ownership/locking rõ ràng.

Immutable value cũng giúp tránh một request thay đổi dữ liệu mà request khác đang đọc từ cache.

## 12. Key cũng tiêu thụ memory

Cache thường tập trung tính weight của value và quên key. Nhưng key có thể là String dài, composite key, object chứa nhiều field hoặc tenant-specific metadata.

Weight estimator nên tính cả key nếu key có kích thước biến thiên đáng kể. Cũng cần giới hạn cardinality của key space: cache theo URL tùy ý, query string, user ID hoặc request ID có thể tạo ra số lượng key lớn mà không có reuse.

Chuẩn hóa key để tránh nhiều representation của cùng một dữ liệu, ví dụ URL có query parameter không liên quan, chữ hoa/thường hoặc whitespace. Tuy nhiên, canonicalization phải tuân thủ semantics nghiệp vụ và không được gộp hai resource khác nhau.

## 13. Cache theo tenant và công bằng tài nguyên

Một cache dùng chung có thể bị một tenant có traffic lớn chiếm phần lớn capacity. Nếu cần cô lập, có thể:

- Tách cache theo tenant tier hoặc workload class.
- Dành quota tối thiểu cho nhóm quan trọng.
- Đặt per-tenant maximum entries/weight.
- Dùng admission policy có tính đến tenant và mức độ truy cập.
- Giới hạn số tenant cache được tạo để tránh cache-of-caches không giới hạn.

Per-tenant cache riêng có overhead metadata và có thể tạo nhiều pool nhỏ kém hiệu quả. Nếu tenant cardinality rất lớn, dùng một cache chung với key namespace và admission budget có giới hạn thường dễ quản lý hơn.

## 14. Cache loading và cache stampede

Khi nhiều request cùng miss một key đắt tiền, chúng có thể đồng thời tải dữ liệu từ database hoặc HTTP service. Hiện tượng này gọi là cache stampede. Nó vừa làm tăng tải downstream vừa làm tăng số task, response và buffer tạm.

Các biện pháp:

- Dùng loading cache hoặc single-flight theo key để gộp các lần load đồng thời.
- Giới hạn số load đang chạy và số waiter.
- Đặt timeout/deadline cho loader.
- Không giữ cache lock trong lúc gọi network lâu nếu thư viện không thiết kế cho việc đó.
- Có stale-while-revalidate khi nghiệp vụ cho phép.
- Dùng jitter cho refresh/expiration để tránh nhiều key hết hạn cùng lúc.
- Giới hạn negative caching để lỗi tạm thời không bị giữ quá lâu.

Single-flight theo key không thay thế giới hạn concurrency tổng: nhiều key khác nhau vẫn có thể miss cùng lúc. Cần admission control cho loader ở cấp cache/downstream.

## 15. Cache refresh và dữ liệu đang được sử dụng

Eviction khỏi cache không có nghĩa object lập tức biến mất khỏi heap. Một request có thể đang giữ reference tới value đã bị evict; object chỉ có thể được GC khi không còn strong reference nào.

Điều này bình thường và cần được tính trong peak memory. Cache weight mô tả dữ liệu cache đang quản lý, nhưng không nhất thiết bao gồm mọi bản sao đang được request sử dụng sau khi lấy value ra.

Nếu value chứa resource phải đóng như stream, file handle, native buffer hoặc client session, eviction cần phối hợp ownership. Không xóa/close resource ngay khi evict nếu borrower còn đang sử dụng. Thông thường, cache nên giữ dữ liệu immutable có thể tái tạo, không giữ resource có lifecycle phức tạp trừ khi có reference/lease protocol riêng.

## 16. Cache không phải nơi lưu dữ liệu cần bảo đảm bền vững

Entry có thể bị evict bất kỳ lúc nào theo policy, hết TTL, invalidate hoặc restart process. Do đó:

- Source of truth phải nằm ở database hoặc storage bền vững.
- Cache miss phải có đường đọc lại.
- Không dùng cache làm hàng đợi bền vững hoặc nơi duy nhất lưu trạng thái giao dịch.
- Không dựa vào thứ tự eviction để thực hiện nghiệp vụ.
- Không dùng cache local để bảo đảm uniqueness toàn cluster.

Nếu dữ liệu cần tồn tại sau restart, dùng persistent store và cache chỉ là lớp tăng tốc.

## 17. Metrics để xác nhận cache đang nằm trong ngân sách

Theo dõi số entry và weight cùng lúc:

| Metric | Ý nghĩa |
|---|---|
| `cache_estimated_entries` | Số entry cache đang giữ |
| `cache_estimated_weight` | Tổng weight theo đơn vị weigher |
| `cache_max_entries` | Giới hạn entry count nếu có |
| `cache_max_weight` | Giới hạn tổng weight |
| `cache_hit_total` / `cache_miss_total` | Số hit và miss |
| `cache_eviction_total` | Số entry bị eviction |
| `cache_eviction_weight` | Tổng weight bị loại bỏ |
| `cache_load_total` | Số lần loader chạy |
| `cache_load_duration` | Thời gian tải dữ liệu |
| `cache_load_failure_total` | Số lần load thất bại |
| `cache_load_in_flight` | Số load đang chạy |
| `cache_refresh_total` | Số lần refresh |
| `cache_oversize_rejected_total` | Số entry bị từ chối do quá lớn |
| `cache_tenant_weight` | Weight theo tenant/tier nếu cardinality được giới hạn |

Đối chiếu cache metrics với heap used/committed, allocation rate, GC pause, old-generation occupancy và process/container RSS. Nếu weight cache ổn định nhưng heap vẫn tăng, có thể memory nằm ở request đang sử dụng value, cache khác, queue, buffer hoặc object graph không được tính trong estimator.

Với Caffeine, `recordStats()` bật thống kê hit/miss/load/eviction; cần expose qua metrics framework. Một số size/weight API là ước lượng và maintenance có thể cập nhật theo hoạt động cache, vì vậy không xem một lần đọc `estimatedSize()` là phép đo heap chính xác.

## 18. Chọn policy theo loại cache

| Loại cache | Giới hạn phù hợp | Gợi ý |
|---|---|---|
| Lookup nhỏ, đồng đều | Maximum size | Giới hạn key cardinality và TTL |
| JSON/API response biến thiên | Maximum weight | Ước lượng payload cộng object overhead |
| Thumbnail/ảnh | Maximum weight theo pixel/decoded bytes | Từ chối ảnh quá lớn, tách size class |
| Query result | Weight theo row count và average row size | Giới hạn số row, không cache result không giới hạn |
| Metadata theo tenant | Count + quota theo tenant | Tránh một tenant chiếm hết cache |
| Negative cache | Maximum size/weight + TTL ngắn | Không giữ lỗi tạm thời lâu |
| Object có resource lifecycle | Thường tránh cache trực tiếp | Dùng lease/ref-count và cleanup riêng nếu bắt buộc |

## 19. Kiểm thử giới hạn cache

Một bộ kiểm thử cần bao phủ dữ liệu nhỏ, lớn và thay đổi theo thời gian:

1. Thêm nhiều entry nhỏ và xác nhận count/weight không vượt policy.
2. Thêm một entry lớn và xác nhận eviction hoặc rejection phù hợp.
3. Thêm nhiều entry có kích thước biến thiên và so sánh estimated weight với profiler sample.
4. Cập nhật value lớn hơn và xác nhận weight được tính lại.
5. Kiểm tra mutable value không âm thầm làm weight stale.
6. Đưa nhiều key không lặp vào cache để mô phỏng scan pollution.
7. Cho nhiều request cùng miss một key và xác nhận single-flight/load limit.
8. Cho nhiều key miss đồng thời và xác nhận global loader concurrency có giới hạn.
9. Kiểm tra expiration và maintenance không được dùng thay cho size bound.
10. Kiểm tra eviction khi request vẫn giữ reference tới value.
11. Kiểm tra tenant lớn không chiếm toàn bộ quota nếu có per-tenant policy.
12. Chạy soak test để xác nhận heap/weight ổn định sau nhiều chu kỳ load, refresh và eviction.

Estimator nên được hiệu chỉnh bằng dữ liệu đại diện từ production-like workload. Test chỉ dùng object rỗng hoặc payload nhỏ sẽ không phát hiện cache weight đánh giá thấp.

## 20. Những sai lầm thường gặp

- **Chỉ đặt maximumSize:** entry lớn có thể làm cache vượt memory budget. Dùng weight cho dữ liệu biến thiên.
- **Chỉ đặt maximumWeight:** nhiều entry rất nhỏ vẫn có thể tạo metadata/cardinality pressure. Có count bound hoặc minimum slot charge.
- **Coi weight là heap byte chính xác:** retained graph và shared object khó đo chính xác. Dùng estimator bảo thủ và đối chiếu profiler.
- **Dùng payload serialized làm retained size:** object sau parse có thể lớn hơn nhiều. Đo hệ số khuếch đại.
- **Quên tính key:** key dài hoặc composite key cũng giữ memory.
- **Coi TTL là memory limit:** traffic có thể tạo nhiều entry trước khi hết hạn. Kết hợp size/weight bound.
- **Mutate value sau put:** weight không tự cập nhật. Ưu tiên immutable hoặc put lại.
- **Weigher gọi I/O hoặc tính toán đắt:** làm chậm đường ghi cache. Dùng estimator nhanh, thuần và có dữ liệu sẵn.
- **Cache entry quá lớn:** một value có thể chiếm phần lớn ngân sách. Reject hoặc lưu payload ngoài cache.
- **Dùng soft reference thay cho size bound:** GC behavior không tạo quota dự đoán được. Đặt giới hạn rõ ràng.
- **Tạo cache riêng cho mọi tenant không giới hạn:** số cache và metadata cũng tăng. Giới hạn tenant cache hoặc dùng quota chung.
- **Đếm eviction là object đã được GC:** request khác có thể vẫn giữ reference. Theo dõi cache weight và heap riêng.
- **Cache resource phải close ngay khi evict:** borrower có thể vẫn đang sử dụng. Cần ownership/lease protocol hoặc không cache resource đó.

## 21. Checklist thiết kế

- Value trong cache có kích thước đồng đều hay biến thiên lớn?
- Đã chọn maximumSize hay maximumWeight dựa trên đặc tính dữ liệu chưa?
- Weight có tính key, payload, object graph và overhead phù hợp không?
- Estimator có nhanh, không block và không gây side effect không?
- Có giới hạn riêng cho một entry quá lớn không?
- Value có immutable hoặc được cập nhật lại cache khi weight thay đổi không?
- TTL có đi cùng size/weight bound không?
- Có admission policy chống scan pollution và cache stampede không?
- Loader concurrency và waiter có giới hạn không?
- Có per-tenant quota hoặc workload isolation khi cần không?
- Cache eviction có an toàn với borrower còn giữ reference không?
- Source of truth có nằm ngoài cache không?
- Metrics có theo dõi entry count, estimated weight, eviction, hit/miss và loader không?
- Đã đối chiếu weight với heap profiler và chạy soak test chưa?

## 22. Kết luận

Cache cần được giới hạn theo cả số phần tử và trọng lượng vì entry count phản ánh cardinality/metadata, còn weight phản ánh kích thước dữ liệu không đồng đều. `maximumSize` phù hợp với value nhỏ và tương đối đồng nhất; `maximumWeight` cùng `Weigher` phù hợp với payload biến thiên. Weight là ước lượng theo policy ứng dụng, không phải retained heap size chính xác.

Hãy tính cả key, object graph và overhead, từ chối entry quá lớn, ưu tiên immutable value, kết hợp expiration với size/weight bound và giới hạn cache loading. Khi cần hai giới hạn độc lập, dùng policy nhiều chiều được đồng bộ với mọi đường insert/update/eviction. Theo dõi count, weight, eviction, loader concurrency và heap/GC để xác nhận cache thực sự nằm trong ngân sách trong cả burst lẫn thời gian chạy dài.
