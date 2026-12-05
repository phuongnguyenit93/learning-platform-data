# Xử lý mục có kích thước vượt giới hạn

Một cache có thể phục vụ hàng triệu giá trị nhỏ rất hiệu quả nhưng gặp vấn đề nghiêm trọng khi **một giá trị riêng lẻ quá lớn**. Ví dụ, endpoint trả một báo cáo 8 MiB có thể vô tình đưa toàn bộ JSON vào Redis; Caffeine ở mỗi instance lại giữ thêm một bản trong heap. Vài trăm bản như vậy có thể chiếm phần lớn bộ nhớ, đẩy những key được đọc thường xuyên ra khỏi cache, tăng độ trễ serialize/deserialize và làm bùng nổ tải khi nhiều yêu cầu cùng gặp cache miss.

Bài thuộc chương **Dung lượng và loại bỏ** của module **DATA_CACHING**. Ta sẽ xác định thế nào là **mục cache quá kích thước**, cách đo giới hạn đúng đơn vị, cơ chế từ chối nạp (*admission control*), các chiến lược xử lý như **bypass cache, rút gọn dữ liệu, phân trang, chia mảnh hoặc nén**, và cách kết hợp Caffeine, Redis, Spring Cache. Mục tiêu của module vẫn là **giảm độ trễ và tải nguồn dữ liệu** trong khi bảo đảm **tính đúng đắn, độ mới, dung lượng**, cùng các chính sách cache key, TTL, eviction, invalidation và chống cache stampede.

## 1. Thế nào là một mục cache quá lớn?

**Mục cache (cache entry)** là một cặp **key–value** cùng metadata quản lý như TTL, thời điểm nạp, cấu trúc nội bộ hoặc thống kê truy cập. Giá trị có thể là một object Java trong Caffeine hoặc chuỗi byte đã serialize trong Redis.

“Mục quá lớn” có thể mang nhiều nghĩa; cần ghi rõ đang áp ngưỡng nào:

| Loại giới hạn | Ví dụ giả định | Hậu quả khi vượt |
| --- | --- | --- |
| **Giới hạn payload trên một key** | Không nạp giá trị JSON lớn hơn 128 KiB | Bỏ qua cache cho giá trị đó hoặc chọn dạng biểu diễn khác |
| **Giới hạn bộ nhớ cache tổng thể** | Vùng L1 được phép giữ tối đa 256 MiB | Eviction, áp lực heap hoặc OOM nếu không kiểm soát đúng |
| **Giới hạn dung lượng Redis** | Redis được cấp ngân sách bộ nhớ cho các ứng dụng | Có thể eviction hoặc từ chối ghi tùy chính sách và tình trạng bộ nhớ |
| **Giới hạn kích thước phản hồi API** | API chỉ trả một trang tối đa 100 phần tử | Tránh tạo một object cực lớn ngay từ nguồn |
| **Giới hạn thời gian/mạng/CPU** | Một lần giải mã cache phải hoàn thành trong ngân sách latency | Một payload không quá RAM vẫn có thể quá chậm để đọc |
| **Giới hạn theo tenant/loại dữ liệu** | Mỗi tenant có hạn mức hoặc bị rate limit để tránh lấn át | Ngăn một tenant tiêu tốn phần lớn cache của các tenant khác |

**Giới hạn dung lượng tổng không tự tạo giới hạn trên từng mục.** Một cache 1 GiB vẫn có thể hoạt động rất kém khi nhận một mục 200 MiB. Ngược lại, áp một trần 128 KiB cho mỗi value chưa bảo đảm tổng số key sẽ không làm đầy bộ nhớ.

### Ví dụ về hiệu ứng của ngoại lệ kích thước

Giả sử một cache có:

```text
10.000 mục thông thường × 8 KiB/mục  ≈   78 MiB payload
500 mục bất thường × 2 MiB/mục      ≈ 1.000 MiB payload
```

Dù nhóm bất thường chỉ có 500 key so với 10.000 key thông thường, chúng đã chiếm khoảng **0,98 GiB payload**, chưa kể key, cấu trúc dữ liệu, serializer, replication, fragmentation hoặc bản sao L1 ở nhiều JVM.

Do đó, **p50 kích thước value không đủ để đặt ngưỡng**. Cần xem phân phối p95, p99, giá trị lớn nhất và tỷ lệ lưu lượng/bộ nhớ do nhóm giá trị lớn gây ra.

## 2. Đo đúng cái gì trước khi đặt ngưỡng?

Cùng một giá trị có nhiều kích thước khác nhau:

- **Serialized bytes:** số byte đưa vào cache bằng JSON, CBOR, Protobuf hoặc định dạng khác.
- **On-wire bytes:** số byte truyền qua mạng, có thể bao gồm framing, TLS, mã hóa, nén hoặc metadata giao thức.
- **Redis memory footprint:** ngoài value còn có key, object header, cấu trúc bảng băm, allocator và overhead quản lý.
- **Java heap footprint:** object graph, tham chiếu, alignment, collection, chuỗi và cả những bản sao tạm khi serialize/deserialize.
- **Uncompressed bytes:** kích thước khi giải nén; rất quan trọng khi dùng cache chứa dữ liệu nén.

Ví dụ, JSON 120 KiB trên wire không có nghĩa object Java chỉ dùng 120 KiB heap. Một object chứa nhiều chuỗi và collection có thể tốn RAM nhiều hơn. Ngược lại, nén JSON 1 MiB xuống 80 KiB không làm kích thước dữ liệu **sau giải nén** nhỏ đi.

### Chọn ngân sách theo từng lớp

Một cấu hình giả định cho API trả thông tin sản phẩm:

| Lớp | Ngưỡng minh họa | Lý do |
| --- | --- | --- |
| **Caffeine L1** | Chỉ cache value ước lượng không quá 64 KiB heap/entry | Bảo vệ heap của từng instance |
| **Redis L2** | Chỉ ghi payload đã serialize không quá 128 KiB/entry | Giảm lượng bộ nhớ và băng thông khi lấy qua mạng |
| **Ứng dụng/API** | Giới hạn số mục trả về bằng pagination | Không tạo payload quá lớn dù cache có đủ chỗ |
| **Đường tải dữ liệu lớn** | Dùng truy vấn có phân trang, streaming hoặc object storage | Tránh cố đưa báo cáo/tệp lớn vào một key |

Các con số **chỉ là mẫu thiết kế để thảo luận**, không phải khuyến nghị mặc định. Ngưỡng phù hợp phụ thuộc RAM, phân phối kích thước, tần suất đọc, chi phí nạp lại và SLO latency.

**Đừng lấy trần kích thước tối đa mà Redis hỗ trợ làm ngưỡng cache ứng dụng.** Giới hạn kỹ thuật của kiểu dữ liệu và giới hạn vận hành an toàn là hai bài toán khác nhau; một giá trị hợp lệ về mặt giao thức vẫn có thể quá lớn đối với RAM, mạng, client hoặc mục tiêu độ trễ.

## 3. Chính sách mặc định: từ chối nạp giá trị quá lớn

Đối với cache có thể tái tạo từ nguồn, lựa chọn an toàn thường là:

1. **Đọc nguồn có thẩm quyền** và xây dựng kết quả hợp lệ.
2. **Đo kích thước** theo quy ước đã chọn.
3. Nếu không vượt ngưỡng, ghi cache với key/TTL phù hợp.
4. Nếu vượt ngưỡng, **trả kết quả cho người gọi nhưng bỏ qua bước nạp cache**.
5. Ghi số liệu `cache_admission_rejected_total{reason="oversize"}` và kích thước có kiểm soát.
6. Áp chính sách xử lý khi nhiều lượt đọc tiếp theo cùng truy cập key không được cache.

Luồng này gọi là **admission control**: quyết định có chấp nhận một mục vào cache hay không, khác với **eviction** vốn loại mục đã được nhận vào vùng nhớ.

```mermaid
flowchart TD
    A[Nhận yêu cầu đọc hợp lệ] --> B{Cache hit còn hợp lệ?}
    B -->|Có| C[Trả giá trị]
    B -->|Không| D[Đọc nguồn có thẩm quyền]
    D --> E[Kiểm tra/serialize giá trị]
    E --> F{Kích thước trong ngân sách?}
    F -->|Có| G[Ghi cache với TTL và key đúng]
    G --> H[Trả giá trị]
    F -->|Không| I[Bỏ qua ghi cache; ghi metric oversize]
    I --> H
```

**Không biến một giá trị quá lớn thành `NOT_FOUND` hoặc một cache miss trả về lỗi nghiệp vụ.** “Không cache được” không đồng nghĩa “không có dữ liệu”. Nếu API được phép phục vụ phản hồi lớn, nó vẫn phải trả đúng nội dung hoặc áp một giới hạn API độc lập có thông báo rõ ràng.

Khi Redis gặp lỗi ghi, cũng cần phân biệt **lỗi cache** với **lỗi nguồn dữ liệu**. Với dữ liệu chỉ dùng cache để tăng tốc, có thể trả kết quả vừa đọc từ nguồn nếu hợp đồng nghiệp vụ cho phép, đồng thời ghi metric và giới hạn retry; không để một lần `SET` thất bại biến kết quả nguồn hợp lệ thành “không tồn tại”.

### Khi nào nên bỏ qua cache hoàn toàn?

Các trường hợp thường phù hợp:

- Giá trị quá lớn nhưng **hiếm khi được đọc lại**.
- Tệp, bản xuất dữ liệu hoặc báo cáo dài có sẵn đường **download/streaming** riêng.
- Kết quả của một truy vấn tùy ý với tổ hợp filter sinh vô số key; cardinality cao hơn nhiều so với số lần tái sử dụng.
- Phản hồi phụ thuộc mạnh vào người đang xem hoặc quyền hiện tại, khó dùng chung an toàn.
- Giá trị thay đổi thường xuyên đến mức chi phí invalidation và tái tạo vượt lợi ích hit.

**Nhược điểm:** vì key không được giữ trong cache, yêu cầu nào cũng có thể tạo cache miss. Với key quá lớn nhưng lại **cực nóng**, phải xem thêm phân trang/projection, cache thành phần nhỏ, đồng bộ nạp hoặc đường lưu trữ chuyên dụng để tránh tải nguồn lặp lại.

## 4. Tránh nhầm giới hạn một mục với cơ chế eviction

Một cache có `maximumSize=10_000` chỉ giới hạn **số lượng mục**, không phải số byte. Nếu mỗi value từ 1 KiB đến 8 MiB, 10.000 mục không phải một ngân sách RAM đáng tin cậy.

Các thuật ngữ:

| Cơ chế | Quyết định | Giới hạn |
| --- | --- | --- |
| **Admission control** | Có chấp nhận ghi mục này vào cache không? | Có thể đặt trần tuyệt đối cho mỗi payload |
| **Size-based eviction** | Khi số mục vượt ngưỡng, loại mục nào? | Không phản ánh value lớn hay nhỏ |
| **Weight-based eviction** | Khi tổng trọng số vượt ngưỡng, loại mục nào? | Cần một hàm cân đúng và dữ liệu gần như bất biến |
| **TTL expiration** | Mục được sử dụng trong bao lâu? | Không bảo vệ khỏi một giá trị quá lớn ngay lúc nạp |
| **LRU/LFU hoặc chính sách admission thay thế** | Mục nào nên được giữ khi bộ nhớ bị cạnh tranh? | Không thay cho quy tắc trần kích thước từng entry |

Một mục 16 MiB với TTL chỉ **2 giây** vẫn có thể gây đột biến CPU, mạng, heap và áp lực bộ nhớ trong 2 giây đó. **Giảm TTL không phải cách chữa một payload quá lớn.**

### Hiệu ứng cache pollution

Giả sử cache 256 MiB chứa các key nóng thường dùng. Một request mới nạp một báo cáo 100 MiB, nhưng báo cáo đó chỉ được đọc một lần. Nếu không có chính sách admission, cache có thể phải eviction nhiều mục nóng để nhường chỗ, làm **hit rate giảm** và **QPS nguồn tăng** trong nhiều phút sau đó.

Như vậy, một giá trị lớn có thể làm chậm cả các yêu cầu **không liên quan**. Điều cần tối ưu là **lợi ích tái sử dụng so với dung lượng chiếm giữ và chi phí nạp**, không đơn thuần “nạp được thì nạp”.

## 5. Caffeine: phối hợp giới hạn trọng số và chặn mục quá lớn

Caffeine thường lưu object ngay trong JVM; vì vậy phải cân nhắc **heap của từng instance**, GC và số bản sao dữ liệu nếu nhiều instance cùng cache một object lớn.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record Snapshot(ProductView value, int estimatedHeapBytes) {}

final int MAX_ENTRY_BYTES = 64 * 1024;

Cache<String, Snapshot> localCache = Caffeine.newBuilder()
    .maximumWeight(256L * 1024 * 1024)
    .weigher((String key, Snapshot snapshot) -> snapshot.estimatedHeapBytes())
    .expireAfterWrite(Duration.ofSeconds(45))
    .recordStats()
    .build();

// value đã được xây dựng và có ước lượng memory footprint.
Snapshot snapshot = estimateSnapshot(productView);
if (snapshot.estimatedHeapBytes() > 0
        && snapshot.estimatedHeapBytes() <= MAX_ENTRY_BYTES) {
    localCache.put(cacheKey, snapshot);
} else {
    recordOversizeRejection("caffeine");
}
// Vẫn trả productView cho người gọi dù không cache được.
```

Đây là **mã minh họa**, cần định nghĩa `ProductView`, `estimateSnapshot` và `recordOversizeRejection`. `estimatedHeapBytes()` chỉ là ước lượng; có thể được hiệu chỉnh bằng profiler/JFR/JOL hoặc đo trong môi trường đại diện. Không nên giả định kích thước JSON bằng chính xác kích thước heap.

**Lưu ý kỹ thuật của Caffeine:**

- `maximumWeight` kiểm soát **tổng trọng số theo hàm weigher** nhưng **không tự là chính sách nghiệp vụ** “cấm mọi mục lớn hơn X byte”. Nếu cần trần từng mục, vẫn kiểm tra trước khi `put`.
- Hàm `weigher` được tính khi mục được ghi/cập nhật; nếu object mutable tiếp tục phình ra sau khi cache, trọng số cũ có thể không phản ánh dung lượng thật. **Ưu tiên snapshot bất biến**.
- Nếu ước lượng quá thấp, cache vẫn có thể vượt **ngân sách heap thực**; thêm biên an toàn và metrics về heap/GC.
- `maximumSize` chỉ giới hạn số entry; muốn kiểm soát tổng khối lượng nên dùng `maximumWeight` khi có ước lượng phù hợp.
- Một giá trị oversize có thể được loader trả cho request hiện tại **mà không nên giữ lại**. Nếu dùng `Cache.get(key, loader)` và loader trực tiếp trả object lớn, cần kiểm tra chiến lược admission vì loader có thể khiến cache lưu kết quả; có thể chọn đường `getIfPresent` → load có single-flight → kiểm tra size → `put` có điều kiện.
- Một Caffeine ở instance A không chia sẻ cache hoặc eviction với instance B; 8 JVM có thể giữ **8 bản riêng** của một object lớn nếu không có giới hạn.

### Khi nên chỉ giữ một biểu diễn nhỏ ở L1

Giả sử object đầy đủ 400 KiB nhưng trang danh sách chỉ cần ID, tên và trạng thái 3 KiB. Có thể cache `ProductSummary` ở L1 và chỉ tra cứu chi tiết từ Redis/nguồn khi người dùng mở trang chi tiết. Không nên cache bản đầy đủ ở L1 chỉ vì một phương thức tiện dụng đang trả cả entity.

## 6. Redis: giới hạn payload trước `SET`

Trong Redis, một giá trị đã serialize thành byte array là đơn vị tự nhiên để kiểm tra ngưỡng **kích thước payload**. Giả sử chính sách giới hạn payload Redis là **128 KiB**:

```java
// Khung minh họa; cấu hình RedisTemplate<String, byte[]> dùng serializer
// phù hợp để giữ nguyên nội dung byte[], không tự thêm JSON wrapping.
static final int MAX_REDIS_VALUE_BYTES = 128 * 1024;

ProductView value = authoritativeSource.read(tenantId, productId);
byte[] payload = objectMapper.writeValueAsBytes(value);

if (payload.length <= MAX_REDIS_VALUE_BYTES) {
    redisTemplate.opsForValue()
        .set(cacheKey, payload, Duration.ofSeconds(60));
} else {
    metrics.increment("cache_admission_rejected_total", "reason", "oversize");
}

return value; // Dữ liệu nghiệp vụ hợp lệ vẫn được trả.
```

**Đo sau khi serialize và trước khi gửi lên Redis.** Không tự lấy `value.toString().length()` hoặc `String.length()` làm số byte. Chuỗi UTF-8 với ký tự tiếng Việt có số byte khác số ký tự; serializer còn có escape, metadata hoặc wrapper. Nếu Redis client thêm một lớp serialize khác, phải tính cả định dạng thực tế của nó.

Trong trường hợp dùng serializer/config mặc định cho object, cần kiểm tra byte payload thực được ghi; ví dụ một serializer thêm type metadata có thể làm value lớn hơn JSON thuần.

### Giới hạn tổng bộ nhớ vẫn cần có

Redis có `maxmemory` và `maxmemory-policy` (tùy cấu hình). Khi thiếu bộ nhớ, Redis có thể thực hiện eviction theo chính sách, hoặc **từ chối một số thao tác ghi** nếu không thể/không được giải phóng đủ bộ nhớ. Không giả định cứ `SET` thành công thì dữ liệu chắc chắn được giữ đến hết TTL; một key có thể bị eviction trước hạn.

Các cảnh báo thường gặp:

- `MEMORY USAGE key` hữu ích để **kiểm tra mẫu** mức chiếm RAM của key; không phải phép đo admission giá rẻ nên gọi cho mỗi request, và không phản ánh mọi chi phí của client/mạng/replica.
- `INFO memory`, `used_memory`, `mem_fragmentation_ratio` và số `evicted_keys` giúp phát hiện áp lực RAM, nhưng cần quan sát theo thời gian và bối cảnh cấu hình.
- Số byte của value không bao gồm đầy đủ overhead key và cấu trúc nội bộ.
- Một lần `GET` cho value rất lớn có thể làm tăng **network bandwidth, client buffer, CPU giải mã và latency** dù cache hit.
- Redis chia sẻ nhiều ứng dụng hoặc nhiều tenant cần cách ly quyền truy cập và giới hạn tài nguyên; một key quá lớn có thể gây tác động lan rộng.
- Với Redis Cluster, phân bố tải theo slot có thể tạo hot spot; chia một giá trị lớn thành nhiều key không tự bảo đảm phân phối đều hoặc giảm tổng dung lượng.

**Không dùng Redis làm nơi lưu tệp lớn chỉ vì có thể ghi một chuỗi byte vào đó.** Với blob, bản xuất dữ liệu hoặc media, object storage/streaming thường phù hợp hơn; cache chỉ giữ metadata hoặc đường dẫn đã được phân quyền.

## 7. Spring Cache: tại sao `@Cacheable` chưa đủ?

Spring Cache định nghĩa cách tích hợp cache vào phương thức, nhưng **không có tùy chọn tiêu chuẩn trên `@Cacheable` để từ chối một entry khi kích thước serialized vượt N byte** cho mọi provider.

Ví dụ đơn giản:

```java
@Cacheable(
    cacheNames = "reportsV2",
    key = "#p0.toString()",
    unless = "#result == null"
)
public ReportView getReport(UUID reportId) {
    return reportRepository.load(reportId);
}
```

`unless = "#result == null"` chỉ tránh cache `null`, **không tránh lưu một báo cáo 20 MiB**. Có thể cấu hình `unless` dựa trên thuộc tính thích hợp của kết quả, nhưng đây không tự động là phép đo byte **sau serialization thực tế**; SpEL gọi phép serialize lặp còn có thể tốn CPU và tạo bản sao bộ nhớ.

Các lựa chọn:

1. **Lớp truy cập cache riêng:** đọc cache, tải nguồn, serialize/ước lượng rồi quyết định `put` — tách rõ admission khỏi logic nghiệp vụ.
2. **Trang bị metadata kích thước đáng tin cậy** cho DTO và dùng `unless` hoặc policy ở service, nếu biết cách tính tương ứng với provider.
3. **Wrapper tùy chỉnh cho `Cache`/`CacheManager`:** kiểm tra serialized bytes/weight trước `put`, áp dụng đồng nhất cho các cache region cần trần.
4. **Chia cache name theo đặc tính dữ liệu:** một vùng dành cho summary nhỏ với ngưỡng thấp, vùng khác cho chi tiết có ngưỡng khác, nếu có lý do hiệu năng.

Cần đảm bảo việc **kiểm tra phân quyền nằm ở ranh giới chạy cho cả hit và miss**. Với `@Cacheable`, thân phương thức có thể không chạy khi hit; đừng đặt kiểm tra quyền chỉ trong đó. Khóa cache cũng phải chứa `tenantId` và mọi chiều làm thay đổi giá trị, không chỉ report ID nếu ID có thể trùng giữa tenant.

### Sơ đồ quyết định dùng chung Spring/Redis/Caffeine

```text
GET report
  -> kiểm tra quyền
  -> đọc L1 (nếu thích hợp)
  -> đọc L2
  -> nếu miss: tải nguồn
  -> dùng projection / pagination nếu payload có xu hướng lớn
  -> đo kết quả theo ngưỡng từng tầng:
        nhỏ: cache L1 + L2
        vừa: bỏ L1, có thể cache L2
        lớn: bỏ cache cả hai, trả API hợp lệ
  -> ghi số liệu hit/miss/admission và latency
```

Đừng ghi dữ liệu lớn vào L1 chỉ vì **L2 cho phép**. Hai tầng có ngân sách khác nhau và đường đọc có thể lựa chọn chỉ cache ở L2.

## 8. Giải pháp 1: rút gọn dữ liệu theo nhu cầu sử dụng

Biện pháp thường có lợi nhất là **không tạo một object cache to như vậy ngay từ đầu**.

Giả sử endpoint danh sách sản phẩm dùng DTO:

```json
{
  "id": "p-42",
  "name": "Balo",
  "price": 250000,
  "description": "Văn bản rất dài...",
  "allReviews": ["... hàng nghìn đánh giá ..."],
  "allImages": ["... hàng nghìn ảnh ..."]
}
```

Nếu trang danh sách chỉ cần tên, giá và thumbnail, có thể chuyển sang:

```json
{
  "id": "p-42",
  "name": "Balo",
  "price": 250000,
  "thumbnailId": "img-1"
}
```

Đây là **projection**: chọn đúng các trường cần cho tác vụ. Lợi ích là giảm cả kích thước cache, payload mạng và công sức truy vấn/serialize. Cần tránh đưa trường bảo mật hoặc dữ liệu người dùng chưa được cấp quyền vào DTO “chung”.

### Tách “nhỏ và nóng” khỏi “lớn và lạnh”

| Loại giá trị | Gợi ý |
| --- | --- |
| Giá, tên và trạng thái phổ biến | Cache theo ID, TTL/invalidation rõ |
| Nội dung mô tả dài ít đọc | Tải theo nhu cầu hoặc vùng cache riêng |
| Danh sách hàng nghìn review | Cache metadata/bộ đếm, phân trang các review |
| Biểu đồ có nhiều điểm dữ liệu | Cache cửa sổ thời gian và độ phân giải cần hiển thị |
| Bản xuất báo cáo hàng chục MiB | Tạo file ở object storage; cache metadata và trạng thái tạo file |

**Không đơn giản cắt bớt byte sau serialization** để ép value vừa ngưỡng; JSON bị cắt có thể không hợp lệ hoặc thiếu dữ liệu nghiệp vụ. Nếu muốn trả bản tóm tắt, hãy định nghĩa **schema tóm tắt riêng** và ghi rõ endpoint nào trả giá trị nào.

## 9. Giải pháp 2: pagination, partition và cache theo mảnh

Với danh sách lớn, thay vì một key chứa 50.000 kết quả:

```text
Sai:  search:tenant-A:q:backpack -> [50.000 phần tử]
```

Có thể dùng phân trang có giới hạn:

```text
search:v3:t:tenant-A:q:backpack:sort:popular:page:1:size:50
search:v3:t:tenant-A:q:backpack:sort:popular:page:2:size:50
...
```

Cách này giảm kích thước mỗi value và chỉ cache các trang thực sự được đọc. Nhưng nó tạo thêm key, nên vẫn cần giới hạn **cardinality**, số trang, sort/filter và TTL. Phải chuẩn hóa bộ lọc, gắn tenant/quyền phù hợp, không cho truy vấn tùy ý tạo vô hạn key.

### Dữ liệu không thể phân trang mà phải chia mảnh

Một số payload lớn cần nhiều phần trong khi client yêu cầu toàn bộ. Có thể cân nhắc **chunking**:

```text
report:v4:t:A:id:r-9:manifest
report:v4:t:A:id:r-9:rev:18:chunk:000
report:v4:t:A:id:r-9:rev:18:chunk:001
report:v4:t:A:id:r-9:rev:18:chunk:002
```

Manifest chỉ được công bố **sau khi các chunk tương ứng đã sẵn sàng**. Nó nên chứa phiên bản/revision, số chunk và checksum/độ dài cần thiết. Reader phải kiểm tra đủ chunk và cùng revision trước khi ghép. Nếu thiếu/mismatch, **coi như cache miss và nạp từ nguồn**, không trả “nửa báo cáo” hoặc ghép mảnh của hai phiên bản.

```mermaid
flowchart TD
    A[Tạo báo cáo mới ở nguồn] --> B[Chia thành chunk theo revision]
    B --> C[Ghi đầy đủ các chunk]
    C --> D[Đăng manifest của revision mới]
    E[Reader] --> F[Đọc manifest]
    F --> G{Mọi chunk cùng revision, đủ và hợp lệ?}
    G -->|Có| H[Ghép dữ liệu, kiểm tra giới hạn rồi trả]
    G -->|Không| I[Cache miss; tải từ nguồn hoặc trả lỗi phù hợp]
```

**Chi phí phải tính:** nhiều round-trip, nhiều key, metadata, chi phí ghép, concurrency, orphan chunk khi ghi lỗi, TTL không đồng bộ, invalidation và thay đổi revision. Nếu phải đọc **mọi chunk mỗi lần**, tổng băng thông và CPU có thể **không giảm**, chỉ tách áp lực một mục thành nhiều mục. Chunking chỉ phù hợp khi lợi ích vượt độ phức tạp.

Với snapshot bất biến, key có revision giúp tránh lẫn mảnh; manifest có thể trỏ tới revision mới. Cần kế hoạch dọn mảnh cũ sau TTL/retention. Nếu các chunk lớn vẫn thường được truy cập cùng nhau, cân nhắc object storage thay vì cache nhiều key.

## 10. Giải pháp 3: nén có kiểm soát

Nén có thể làm một giá trị JSON nhiều văn bản nhỏ hơn trước khi ghi Redis:

```text
Payload JSON không nén:  500 KiB
Payload nén (giả định):   90 KiB
Ngưỡng Redis:           128 KiB
=> Có thể qua ngưỡng on-wire / serialized storage
```

Nhưng nén **không xóa bỏ chi phí giải nén** hoặc kích thước object sau khi giải mã. Cần cân nhắc:

- **CPU:** nén/giải nén cho mỗi hit có thể làm latency cao hơn lợi ích giảm network.
- **Bộ nhớ đỉnh:** trong quá trình serialize → nén → gửi → nhận → giải nén → deserialize, có thể tồn tại nhiều bản sao tạm.
- **Giới hạn giải nén:** phải đặt trần kích thước đầu ra, tỉ lệ nén, thời gian xử lý và độ sâu cấu trúc để tránh payload nén nhỏ nhưng bung ra cực lớn.
- **Phiên bản và định dạng:** key/value phải biểu thị được codec, schema, version và thuật toán; reader không được nhầm byte nén với JSON thông thường.
- **Khả năng quan sát:** theo dõi kích thước trước và sau nén, thời gian nén/giải nén, lỗi checksum/codec và ngưỡng từ chối.
- **Bảo mật:** không giải nén dữ liệu không đáng tin với ngân sách vô hạn; tránh log toàn bộ payload khi parse lỗi.

**Nén không phải giải pháp mặc định.** Với 2 KiB JSON, overhead nén có thể lớn hơn lợi ích. Chỉ bật khi kích thước, tần suất hit, chi phí CPU và ngân sách latency chứng minh có ích.

## 11. Tránh cache stampede khi bỏ qua một key cực lớn

Trường hợp khó nhất không phải “mục quá lớn chỉ được đọc một lần”, mà là **mục quá lớn được đọc hàng trăm lần mỗi giây**.

```text
GET report:r-9  (payload 8 MiB)
Cache admission: từ chối mọi value >128 KiB
1.000 request/giây cùng gọi report:r-9
=> Nếu mọi request đều đi nguồn, có thể tạo 1.000 lần load/giây.
```

Bỏ qua cache bảo vệ RAM nhưng **có thể làm sập nguồn dữ liệu** nếu không có chính sách khác. Các lựa chọn bổ sung:

1. **Single-flight/coalescing:** gộp các request trùng key trong một khoảng ngắn thành một lần load, nhưng giới hạn số waiter, thời gian chờ và kích thước kết quả chia sẻ.
2. **Giới hạn số lần tính báo cáo:** rate limit theo tenant/actor hoặc queue có giới hạn.
3. **Tạo báo cáo một lần và lưu object storage:** trả ID/trạng thái hoặc URL tải được phân quyền, không tính lại cho mỗi request.
4. **Cache metadata nhỏ:** chỉ giữ trạng thái, revision, kích thước, ETag hoặc vị trí object được phép truy cập; **không cache cả blob**.
5. **Projection/pagination:** API cho phép client yêu cầu phần cần thiết thay vì toàn bộ báo cáo.
6. **Admission theo tần suất và kích thước:** với một số giá trị vừa phải và cực nóng, có thể xét vùng cache có ngân sách riêng nếu lợi ích đo được đủ cao.

**Chú ý:** single-flight có thể đồng bộ nhiều request ở **một instance**, không mặc nhiên gộp các instance khác nhau. Lock phân tán có thể giảm tải lặp nhưng cần xử lý timeout, crash, fencing và stale write; không tự xem lock là bảo đảm nhất quán.

### Có nên cache một dấu hiệu “quá lớn” thay cho value?

Đôi khi người ta lưu một **marker nhỏ** để tránh liên tục serialize cùng một payload lớn:

```json
{
  "kind": "BYPASS_CACHE",
  "revision": 18,
  "reason": "oversize"
}
```

Có thể có ích nếu xác định rõ marker chỉ là **gợi ý tối ưu**, có TTL hữu hạn và được làm mất hiệu lực khi revision/kích thước thay đổi. Tuy nhiên:

- **Không diễn giải marker thành `NOT_FOUND`**; tài nguyên vẫn tồn tại.
- Marker không thay thế dữ liệu thật hoặc kiểm tra quyền.
- Không để marker sống vô thời hạn: một báo cáo sau khi được rút gọn có thể đã phù hợp cache.
- Marker không giảm chi phí đọc nguồn nếu mọi request vẫn phải tải toàn bộ dữ liệu; cần thêm cơ chế phù hợp như object storage, single-flight hoặc request limit.

Chỉ nên dùng khi việc kiểm tra kích thước lặp lại là một chi phí đáng kể và có cách invalidation đúng.

## 12. Invalidation và TTL khi cache nhiều biểu diễn

Khi một giá trị lớn được chuyển thành **summary + pages + chunks**, thay đổi từ nguồn có thể ảnh hưởng nhiều key:

```text
productSummary:v3:t:tenant-A:id:p-42
productDetails:v3:t:tenant-A:id:p-42
productReviews:v2:t:tenant-A:id:p-42:page:1
productReviews:v2:t:tenant-A:id:p-42:page:2
```

Cần bản đồ phụ thuộc và chính sách cập nhật:

- **Sau commit:** phát invalidation hoặc cập nhật version cho các biểu diễn liên quan, không xóa trước commit rồi cho reader nạp lại dữ liệu cũ.
- **Sự kiện trùng/sai thứ tự:** dùng revision hoặc cơ chế thích hợp để tránh ghi đè phiên bản mới bằng bản cũ.
- **Stale fill:** request bắt đầu trước khi nguồn đổi có thể fill cache sau invalidation; TTL ngắn có thể hạn chế hậu quả, nhưng cam kết mạnh cần version/fencing hoặc đường đọc có thẩm quyền.
- **Nhiều tầng:** bỏ qua L1 nhưng giữ ở L2, hoặc có nhiều chunk ở L2, đều phải bảo toàn giới hạn độ mới; không reset hard deadline khi copy bản cũ.
- **Khi nguồn lỗi:** cache miss vì oversize không cho phép tự trả dữ liệu cũ vô hạn; fallback phụ thuộc hợp đồng nghiệp vụ.

**TTL không giải quyết bài toán kích thước ở thời điểm ghi.** Ngược lại, giới hạn kích thước không thay thế TTL và invalidation. Một summary 3 KiB vẫn có thể sai khi giá/đặc quyền thay đổi.

Nếu hệ thống đã dùng negative caching, hãy phân biệt `NOT_FOUND` (nguồn xác nhận không có), `BYPASS_CACHE` (giá trị có nhưng không phù hợp để lưu) và `CACHE_MISS` (không có mục hợp lệ). Nhầm ba trạng thái này có thể gây lỗi nghiệp vụ nghiêm trọng.

## 13. Quản lý dung lượng và công bằng giữa tenant

Một tenant có thể gửi những truy vấn làm phát sinh nhiều giá trị vừa dưới ngưỡng mỗi mục. Ví dụ, 100.000 key × 100 KiB vẫn xấp xỉ **9,54 GiB payload**, chưa tính overhead. Vì vậy, chỉ giới hạn **kích thước mỗi entry** là chưa đủ.

Các lớp kiểm soát cần kết hợp:

| Lớp | Biện pháp | Mục đích |
| --- | --- | --- |
| **Key cardinality** | Giới hạn số bộ lọc, trang và locale; chuẩn hóa query | Không tạo vô hạn key ít tái sử dụng |
| **Per-entry** | Admission control sau serialize, ngưỡng theo loại dữ liệu | Không cho một value quá lớn chiếm cache |
| **Per-region/per-instance** | Maximum weight, TTL, eviction và heap budget | Bảo vệ Caffeine/Redis vùng tương ứng |
| **Per-tenant** | Quota, rate limit, cách ly vùng hoặc cụm nếu cần | Hạn chế noisy neighbor |
| **Read path** | Single-flight, timeout, backpressure, giới hạn kết quả | Không quá tải nguồn khi key bị từ chối cache |
| **Operational** | Alert, canary và rollback cấu hình | Phát hiện tăng kích thước sau thay đổi schema |

**Phạm vi key vẫn phải đúng:** `tenantId`, ID tài nguyên, filter, version và quyền/actor nếu kết quả thực sự phụ thuộc chúng. Một key thiếu tenant có thể tạo rò rỉ dữ liệu ngay cả khi payload rất nhỏ. Với cache chứa dữ liệu nhạy cảm, kiểm tra quyền phải chạy cho cả cache hit và miss.

Nếu ghi metric theo tenant, tránh gắn hàng triệu tenant/user ID làm label có cardinality cao. Có thể theo dõi top tenant qua log/tracing có kiểm soát, hoặc phân nhóm theo gói dịch vụ với số label hữu hạn.

## 14. Đo đúng tác động của oversized entries

Một quyết định “128 KiB là vừa” chỉ có ý nghĩa sau khi đo. Nên thu thập các chỉ số sau:

| Chỉ số | Mục đích |
| --- | --- |
| `cache_value_serialized_bytes` theo phân phối | p50/p95/p99/max của value trước khi ghi; phát hiện tail lớn |
| `cache_admission_rejected_total{reason="oversize"}` | Đo số lần từ chối và xu hướng theo vùng cache |
| **Bytes bị từ chối** | Biết bao nhiêu byte dự kiến đã không đưa vào cache |
| **Hit/miss theo kích thước hoặc cache region** | Kiểm tra nhóm giá trị lớn có thật sự tái sử dụng |
| **Redis used memory, fragmentation, evicted keys** | Xác định áp lực dung lượng và eviction |
| **Caffeine weighted size, eviction count, heap/GC** | Quan sát bộ nhớ và pause trên từng instance |
| **Cache GET/SET latency, network throughput** | Phát hiện payload lớn làm chậm cache dù hit |
| **Serialization/deserialization/decompression latency** | Tách bottleneck CPU và phân bổ bộ nhớ |
| **DB QPS, p95/p99 source load time** | Đo chi phí bypass; tìm repeated miss/stampede |
| **Stale-read rate và invalidation lag** | Đảm bảo thay biểu diễn không làm sai độ mới |
| **Rejected-by-tenant tier / top offenders** | Nhận diện noisy neighbor không làm nổ cardinality metric |

### Phép thử chọn ngưỡng

Giả sử API có ba ứng viên giới hạn cho Redis L2: **64 KiB**, **128 KiB**, **256 KiB**. Trên cùng bộ traffic, hãy đo:

1. Tỷ lệ request có giá trị được nhận vào cache và tỷ lệ oversize.
2. Hit rate thực tế và số request phải đọc nguồn vì **bị từ chối cache**, không chỉ vì TTL.
3. Redis used memory, eviction và network bytes.
4. P95/P99 latency của API, cache GET và nạp nguồn.
5. Tail kích thước p99/max và các chu kỳ tải cao.
6. Mức thay đổi false negative hoặc stale read (nếu có cách chia representation khác), cùng tính đúng đắn của invalidation.

**Mục tiêu không nhất thiết là cache được nhiều key nhất.** Một ngưỡng nhỏ hơn có thể giảm hit rate nhưng cải thiện tổng latency do bớt GC, eviction và transfer khổng lồ; hoặc ngược lại làm DB quá tải nếu nhiều key lớn được đọc liên tục. Chọn mức đạt **freshness, latency, dung lượng và tải nguồn** trước khi tối ưu hit rate.

## 15. Các bài kiểm thử nên có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Payload đúng bằng ngưỡng | Quy tắc `<=`/`<` được xác định và áp dụng nhất quán |
| Payload lớn hơn ngưỡng một byte | Bypass cache, vẫn trả dữ liệu hợp lệ nếu API cho phép |
| DTO có ký tự Unicode nhiều byte | Đo **byte sau serialize**, không dùng số ký tự |
| Object có JSON nhỏ nhưng heap rất lớn | Giới hạn Caffeine theo trọng số/đo heap, không giả định JSON = RAM |
| Caffeine giới hạn `maximumSize` nhưng value cực lớn | Per-entry guard vẫn ngăn nạp |
| Redis `SET` lỗi vì tài nguyên | Không biến thành `NOT_FOUND`; fallback và metrics đúng |
| Một key oversize được đọc đồng thời bởi nhiều instance | Không tạo stampede không kiểm soát ở nguồn |
| Nén value nhỏ nhưng giải nén rất lớn | Có giới hạn đầu ra, bộ nhớ và thời gian; không crash/OOM |
| Chunk cuối ghi lỗi hoặc TTL khác phần còn lại | Reader không trả dữ liệu thiếu/khác revision |
| Một giá trị đổi từ lớn sang nhỏ sau UPDATE | Marker bypass hoặc dữ liệu cũ không ngăn cache giá trị mới |
| Update khi summary và page cache còn hạn | Invalidation đúng mọi representation phụ thuộc |
| Một tenant tạo hàng triệu key ngay dưới ngưỡng | Quota/cardinality/eviction bảo vệ tenant còn lại |
| Caffeine L1 bỏ qua, Redis L2 nhận | Đường đọc không vô tình cache lại ở L1 do cấu hình khác |
| Cache bị eviction do một đợt nạp dữ liệu | Hit rate của key nóng được theo dõi; chiến lược admission bảo vệ bộ nhớ |
| Đổi schema/serializer qua rolling deployment | Các phiên bản không giải mã sai hoặc hiểu nhầm payload |
| Mất nguồn khi cache bypass | Trả lỗi/degraded mode theo hợp đồng, không giả dữ liệu không tồn tại |

Đặc biệt nên thử **sau khi thay đổi schema**: một trường mới như `allReviews` hoặc `fullAuditTrail` có thể làm p99 payload tăng gấp nhiều lần mà số bản ghi và lưu lượng request không thay đổi. Bài kiểm thử giới hạn kích thước cần chạy trên dữ liệu phân phối đủ đa dạng, không chỉ một fixture nhỏ.

## 16. Bài tập thiết kế: báo cáo doanh số vượt ngân sách cache

Một hệ thống có:

```text
Redis L2:             ngân sách 2 GiB cho cache ứng dụng
Caffeine L1:          256 MiB mỗi instance, 6 instance
Payload report:       3 MiB JSON chưa nén
Tần suất đọc:         300 request/phút cho cùng report
Chi phí tạo từ DB:    1,2 giây/lần
Ngưỡng Redis dự kiến: 128 KiB/entry
Yêu cầu độ mới:       báo cáo chậm tối đa 5 phút
```

**Câu hỏi:**

1. Nếu chỉ bỏ qua cache cho report 3 MiB, bao nhiêu lượt đọc nguồn/phút có thể xảy ra trong trường hợp mỗi request đều tái tính báo cáo?
2. `maximumSize` của Caffeine có đủ để bảo vệ heap không? Nên dùng trần mỗi entry và weight thế nào?
3. Việc **nén report còn 100 KiB** có đủ để kết luận nên lưu Redis không? Cần đo những chi phí nào?
4. Nếu report được xem theo từng tháng và mỗi màn chỉ cần 50 dòng, có thể thay đổi API/cache key thành gì?
5. Nếu chuyển sang object storage, metadata nhỏ nào thích hợp cache, và xử lý phân quyền/download thế nào?
6. Khi report nguồn đổi, phải làm gì với manifest, các trang đã cache, bản nén và các marker bypass?
7. Làm sao bảo đảm thời gian stale 5 phút và tránh việc một lần nạp lại từ replica cũ đặt lại TTL sai?
8. Metric nào chứng minh giải pháp vừa không quá tải DB vừa giảm memory/GC và giữ p95/p99 latency?

**Gợi ý:** nếu toàn bộ 300 request/phút đều bypass cache và tái tính, nguồn có thể chịu **300 lần tính/phút**, vượt xa lợi ích của cache bỏ qua mà không có phương án khác. Có thể **tạo snapshot một lần**, lưu tại object storage, cache metadata và các trang/tóm tắt nhỏ; kết hợp single-flight, TTL và invalidation theo revision. Nếu dùng nén, phải tính kích thước giải nén 3 MiB và CPU mỗi lần đọc, không chỉ giá trị nén 100 KiB. Thực tế phải kiểm tra cả tính nhất quán và yêu cầu phân quyền trước khi trả URL tải.

### Checklist triển khai

- [ ] Xác định ngưỡng byte/entry, trọng số heap và ngân sách RAM tổng **theo từng tầng**.
- [ ] Đo kích thước **sau serialization** và xác định overhead cần dự phòng.
- [ ] Có nhánh **bypass cache nhưng vẫn trả dữ liệu đúng**, không nhầm với `NOT_FOUND`.
- [ ] Các key bị từ chối lặp lại đã có giải pháp tải nguồn/single-flight/rate limit.
- [ ] Đã đánh giá projection, pagination, object storage trước khi chia mảnh phức tạp.
- [ ] Nếu nén/chunking, có kiểm tra decompressed size, revision, checksum, completeness và cleanup.
- [ ] Kiểm soát TTL, invalidation và stale fill cho các representation mới.
- [ ] Có giới hạn cardinality, quota/tenant và eviction/weight để bảo vệ hot set.
- [ ] Đo p95/p99 size, hit/miss, admission rejection, DB QPS, memory, GC và latency.
- [ ] Có quy trình canary/rollback khi tăng schema payload hoặc thay ngưỡng.

## Kết luận

**Một giá trị quá lớn không nên được chấp nhận vào cache chỉ vì hệ thống còn đủ bộ nhớ tại thời điểm ghi.** Giới hạn từng mục (*admission control*), tổng dung lượng (*capacity/eviction*) và độ mới (*TTL/invalidation*) là các cơ chế khác nhau, cần phối hợp. Với các mục ít đọc, hãy **bỏ qua cache và trả dữ liệu từ nguồn**; với dữ liệu lớn được đọc thường xuyên, ưu tiên **projection, pagination, snapshot hoặc object storage**, chỉ dùng nén/chunking khi đã đo được lợi ích và kiểm soát tính nhất quán. Thiết lập chính sách riêng cho Caffeine L1, Redis L2 và Spring Cache, rồi đánh giá bằng memory, eviction, cache hit/miss, tải nguồn, latency và độ mới để cache thực sự tăng tốc mà không để vài key ngoại lệ làm suy giảm toàn hệ thống.
