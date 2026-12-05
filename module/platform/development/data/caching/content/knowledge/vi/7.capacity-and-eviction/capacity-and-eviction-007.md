# Chính sách tiếp nhận dữ liệu và chống ô nhiễm cache

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **chính sách tiếp nhận** (*cache admission*) với **chính sách loại bỏ** (*cache eviction*), TTL và invalidation.
- Giải thích vì sao lưu mọi kết quả đọc được có thể làm giảm hit ratio, tăng độ trễ và tạo thêm tải cho nguồn dữ liệu.
- Nhận diện **cache pollution** từ truy cập chỉ một lần, quét dữ liệu tuần tự, truy vấn có cardinality cao, value lớn, negative caching và một tenant chiếm quá nhiều dung lượng.
- Đề xuất cách tiếp nhận dựa trên khả năng tái sử dụng, chi phí tải nguồn, kích thước entry, tần suất truy cập và rủi ro dữ liệu cũ.
- Thiết kế cache Caffeine, Redis và Spring Cache với hạn mức, TTL, admission và quan sát hiệu quả phù hợp.
- Kiểm thử cache bằng workload có key nóng, key lạnh, scan và thay đổi phân bố truy cập; đọc được các chỉ số để điều chỉnh chính sách.

## 1. Vấn đề: không phải mọi dữ liệu đọc được đều đáng giữ

Mục tiêu của hệ thống **DATA_CACHING** là giảm độ trễ và số lần truy cập nguồn dữ liệu, đồng thời bảo đảm tính đúng đắn, độ mới và dung lượng phù hợp. Một phương án đơn giản là: mỗi khi cache miss thì đọc database rồi lưu kết quả vào cache. Phương án này hữu ích cho dữ liệu được đọc lặp lại nhưng có thể tốn kém nếu ứng dụng nhận rất nhiều request **không lặp lại**.

Giả sử một cache giữ được 100.000 entry. Phần lớn lưu lượng thực tế thường đọc 80.000 sản phẩm phổ biến. Một tác vụ xuất dữ liệu hoặc crawler bất ngờ truy cập tuần tự 300.000 sản phẩm khác, mỗi sản phẩm chỉ đọc một lần. Nếu mọi miss đều được nạp và chính sách chỉ giữ entry truy cập gần đây:

1. Những sản phẩm được quét chiếm dần dung lượng của cache.
2. Nhiều entry nóng trước đó bị đẩy ra dù chúng vẫn có nhu cầu đọc cao.
3. Khi người dùng tiếp tục đọc sản phẩm phổ biến, hệ thống lại phải truy vấn database.
4. Cache hit ratio giảm, database QPS và p95/p99 latency có thể tăng; những entry vừa nạp do quét lại ít được tái sử dụng.

Đây là một kiểu **ô nhiễm cache** (*cache pollution*): tập dữ liệu được giữ trong cache không còn tương xứng với tập dữ liệu đem lại nhiều lợi ích nhất cho các lượt đọc sắp tới.

```mermaid
flowchart LR
    A[Request đọc] --> B{Cache hit?}
    B -->|Có| H[Trả giá trị cache]
    B -->|Không| C[Đọc nguồn chuẩn]
    C --> D{Đủ điều kiện admission?}
    D -->|Không| E[Trả dữ liệu, không cache]
    D -->|Có| F[Đưa ứng viên vào cache]
    F --> G{Dung lượng / chính sách eviction}
    G -->|Giữ ứng viên| J[Entry có thể được dùng lại]
    G -->|Từ chối hoặc loại entry khác| K[Không vượt ngân sách giữ dữ liệu]
    E --> Z[Trả kết quả cho client]
    J --> Z
    K --> Z
```

Lưu ý: việc **không cache** không có nghĩa trả lỗi. Dữ liệu vẫn được trả từ nguồn bình thường; hệ thống chỉ không giữ thêm bản sao để phục vụ những request sau.

## 2. Admission, eviction, expiration và invalidation là bốn quyết định khác nhau

| Cơ chế | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Admission** | Kết quả vừa tải có đáng chiếm dung lượng cache không? | Bỏ qua tìm kiếm một lần, value quá lớn hoặc key có xác suất tái sử dụng rất thấp |
| **Eviction** | Khi ngân sách đầy, entry nào nên bị loại? | Ưu tiên giữ key được đọc thường xuyên hơn key chỉ vừa xuất hiện |
| **Expiration (TTL)** | Entry còn hợp lệ về thời gian theo chính sách cache không? | Hết hạn sau 5 phút kể từ lúc ghi thành công |
| **Invalidation** | Nguồn chuẩn đã đổi: bản sao nào phải bị xóa/làm mới? | Pricing đổi giá, xóa key giá liên quan sau commit |

**Admission quyết định có nhận ứng viên; eviction quyết định hy sinh entry nào khi giữ ứng viên.** Một hệ thống có thể dùng cả hai. Nếu chỉ có eviction theo kiểu “đầy mới đuổi”, một luồng key lạnh vẫn có thể cạnh tranh và làm mất key nóng.

TTL giới hạn vòng đời entry nhưng không giới hạn số key duy nhất có thể xuất hiện trong cửa sổ TTL. Invalidation bảo vệ độ mới khi nguồn thay đổi; nó không tự bảo vệ dung lượng khi request tạo quá nhiều key. Tương tự, admission tốt không bảo đảm dữ liệu còn đúng: bản sao của key nóng vẫn phải bị invalidation khi nguồn cập nhật.

### Ba lớp quyết định khi cache miss

Một đường nạp có thể tách thành:

1. **Tầng nghiệp vụ:** kết quả này có được phép lưu không, có phụ thuộc tenant/quyền truy cập không, có được dùng stale không?
2. **Tầng ngân sách ứng dụng:** value có vượt hạn mức byte, danh sách có quá dài, truy vấn có khả năng lặp lại, namespace/tenant có vượt quota không?
3. **Tầng provider:** khi cần chỗ, cache áp dụng thuật toán giữ/loại entry và TTL, ví dụ Caffeine hoặc Redis.

Không nên dùng thuật toán eviction để thay cho hai tầng đầu: dù Redis hay Caffeine có thể loại entry khi đầy, ứng dụng vẫn có trách nhiệm tránh sinh khóa sai, lưu dữ liệu bí mật không phù hợp hoặc đưa một response khổng lồ vào cache.

## 3. Các nguồn gây ô nhiễm cache thường gặp

| Dạng ô nhiễm | Tình huống | Vì sao gây hại | Hướng xử lý |
| --- | --- | --- | --- |
| **One-hit wonder** | Một key chỉ được hỏi một lần rồi không bao giờ được đọc lại | Tốn một lần ghi và một khoảng RAM nhưng không mang lại hit tương lai | Admission dựa trên tái sử dụng; có thể không nhận ngay lần đầu |
| **Scan pollution** | Job quét 500.000 record tuần tự | Key vừa truy cập đẩy key nóng ra khỏi cache | Cô lập workload quét, cache bypass, chính sách chống scan |
| **Cardinality bùng nổ** | Truy vấn tìm kiếm có vô hạn filter, sort, page hoặc requestId | Tạo nhiều key khác nhau cho nội dung ít lặp | Chuẩn hóa key, giới hạn tổ hợp, quota và admission |
| **Value quá lớn** | Cache cả file export hoặc trang kết quả 30 MiB | Một entry chiếm nhiều RAM/mạng, đẩy nhiều entry nhỏ | Hạn mức byte/entry, projection hoặc chỉ cache kết quả nhỏ |
| **Negative cache quá rộng** | Bot thử liên tục ID không tồn tại | Hàng triệu key NOT_FOUND không được hỏi lại | TTL ngắn, giới hạn số key âm tính, rate limit, lọc input |
| **Noisy neighbor** | Một tenant gửi nhiều query độc nhất | Chèn ép ngân sách cache dùng chung | Quota logic, admission theo tenant, tách cache khi cần |
| **Prefetch thiếu chọn lọc** | Warm-up mọi sản phẩm dù người dùng chỉ xem 1% | Dữ liệu ít giá trị lấn chiếm working set thực | Chỉ warm-up key có nhu cầu dự báo cao, đặt giới hạn |
| **Key không chuẩn hóa** | Cùng bộ lọc nhưng thứ tự tham số khác nhau | Nhiều key giữ cùng một nội dung | Canonicalize tham số có ảnh hưởng kết quả |

**Cache pollution** trong bài này là sự suy giảm hiệu quả sử dụng dung lượng vì nhận các bản sao ít hữu ích. Nó cần được phân biệt với **cache poisoning** trong bảo mật, khi bên tấn công khiến cache phục vụ nội dung sai hoặc độc hại. Một hệ thống vẫn cần kiểm soát đầu vào, phân quyền và định danh tenant để tránh cả hai loại rủi ro.

## 4. Giá trị của một entry không chỉ là tần suất truy cập

Một key đáng giữ khi nó có khả năng được đọc lại, tiết kiệm nhiều chi phí nguồn và vừa với ngân sách. Những yếu tố cần cân nhắc:

- **Recency:** key có được đọc gần đây không?
- **Frequency:** key đã được đọc lặp lại bao nhiêu lần trong khoảng quan sát?
- **Cost to recompute:** mỗi miss tốn bao nhiêu thời gian, CPU hoặc truy vấn database?
- **Value size:** entry chiếm bao nhiêu byte trong RAM và trên mạng?
- **Freshness constraint:** dữ liệu có thay đổi nhanh, phải invalidation nhiều hay không?
- **Tenant/workload priority:** key thuộc nhóm API quan trọng hay một tác vụ export nền?

Một khái niệm trực quan là:

\[
\text{Lợi ích kỳ vọng} \approx
\text{số hit tương lai kỳ vọng}
\times \text{chi phí tiết kiệm mỗi hit}
\]

Trong khi chi phí giữ entry gồm dung lượng RAM theo thời gian, ghi/đọc cache, serialization, CPU và tải do invalidation. Đây là **mô hình tư duy**, không phải công thức chính xác để mọi provider tự động tối ưu. Số hit trong tương lai không biết chắc; thuật toán admission phải ước lượng từ mẫu truy cập hoặc quy tắc nghiệp vụ.

### Ví dụ so sánh hai ứng viên

Giả sử có hai value:

| Đặc tính | A: Product summary | B: Báo cáo tùy chỉnh |
| --- | ---: | ---: |
| Kích thước entry ước tính | 2 KiB | 1 MiB |
| Dự kiến lượt truy cập lại trong thời gian lưu | 100 | 1 |
| Thời gian đọc nguồn mỗi lần | 10 ms | 100 ms |
| Tổng chi phí nguồn có thể tiết kiệm (minh họa) | ~1.000 ms | ~100 ms |

B chiếm bộ nhớ tương đương khoảng 512 entry loại A nhưng đem lại lợi ích dự kiến thấp hơn. Một admission policy xem xét **chi phí trên mỗi byte** có thể ưu tiên A. Tuy nhiên nếu B phải tính toán cực đắt và được nhiều người đọc lại, quyết định có thể ngược lại. Chọn giới hạn theo số liệu của chính workload.

Không được nhầm “đắt để đọc lại” với “nên cache mọi thứ”: một response chứa dữ liệu cá nhân không được phép chia sẻ hoặc có yêu cầu nhất quán mạnh có thể **không đủ điều kiện cache**, bất kể chi phí tính toán.

## 5. LRU, LFU và cơ chế chống scan

### 5.1. LRU: ưu tiên tính gần đây

**Least Recently Used (LRU)** loại key ít được truy cập gần đây nhất khi cần chỗ. LRU hiệu quả nếu những gì vừa truy cập có khả năng được đọc lại.

Điểm yếu: một luồng scan nhiều key độc nhất làm chúng trở thành các key “mới truy cập”, có thể đẩy những key nóng nhưng tạm thời không được hỏi ra khỏi cache. Với cache 100.000 entry, quét liên tục nhiều hơn 100.000 key mới có thể thay thế phần lớn tập key cũ dưới **LRU thuần**, nếu tất cả key đều được nhận.

### 5.2. LFU: ưu tiên tần suất

**Least Frequently Used (LFU)** ưu tiên giữ key được truy cập nhiều lần. Một key vừa xuất hiện một lần thường có tần suất thấp hơn key nóng, nên LFU có thể chống scan tốt hơn LRU trong nhiều tình huống.

Nhưng LFU cũng có đánh đổi: key từng rất nổi tiếng có thể tồn tại quá lâu khi xu hướng thay đổi, nếu không có cơ chế **aging/decay** giảm dần ảnh hưởng của quá khứ. Các hiện thực LFU thực tế thường dùng bộ đếm xấp xỉ và/hoặc cơ chế làm già số liệu, không phải bảng đếm tuyệt đối không giới hạn.

### 5.3. TinyLFU và Window TinyLFU

**TinyLFU** là cách ước lượng tần suất bằng cấu trúc gọn để giúp quyết định một ứng viên mới có xứng đáng thay thế entry đang được giữ hay không. **Window TinyLFU (W-TinyLFU)** kết hợp một vùng cho phép dữ liệu mới có cơ hội được truy cập lặp lại với cơ chế admission dựa trên tần suất cho vùng lưu lâu hơn.

Một cách hiểu đơn giản:

```text
Request mới
    |
    v
Vùng tiếp nhận gần đây (window)
    |
    v
Ứng viên muốn vào vùng lưu chính
    |
    v
So sánh ước lượng tần suất với entry có nguy cơ bị loại
    |
    +--> Ứng viên hữu ích hơn: cho vào, loại victim
    |
    +--> Ứng viên kém hữu ích: từ chối ứng viên, giữ victim
```

Thiết kế này giúp cache thích nghi khi có key mới trở nên nóng, trong khi vẫn hạn chế tác động của one-hit wonder và scan. Đây là **mô hình khái niệm**: thuật toán thực tế còn có chi tiết về window, probation/protected, thống kê tần suất xấp xỉ và cách bảo trì bộ đếm.

**Caffeine** sử dụng chính sách eviction/admission dựa trên tần suất, thường được mô tả với W-TinyLFU, cho cache có giới hạn dung lượng. Điều này giúp chống ô nhiễm do key mới tốt hơn LRU thuần trong nhiều workload, **không phải bảo đảm không bao giờ loại key nóng**. Phân bố truy cập thay đổi, value có kích thước khác nhau và cấu hình giới hạn vẫn quyết định kết quả.

## 6. Các quy tắc tiếp nhận ở cấp ứng dụng

Thuật toán của provider nên đi cùng các **guardrail rõ ràng**:

| Quy tắc | Trường hợp áp dụng | Đánh đổi |
| --- | --- | --- |
| Bỏ qua value quá lớn | Response vượt ngưỡng byte/entry | Request tiếp theo phải đọc nguồn, nhưng không đẩy nhiều key nhỏ |
| Cache theo loại endpoint | Không cache job export một lần; cache API chi tiết sản phẩm | Cần phân loại đúng, không cứng nhắc với workload thay đổi |
| Admission theo số lượt lặp | Chỉ cache sau khi có dấu hiệu key được hỏi lại | Lần truy cập thứ hai vẫn có thể miss, cần bộ đếm nhỏ gọn |
| Giới hạn search page/filter | Query tự do rất ít trùng | Một số query phổ biến mới hình thành có thể bị bỏ qua |
| Negative caching có hạn mức | ID không tồn tại, tải nguồn để xác nhận tốn kém | Tránh giữ lâu một NOT_FOUND khi đối tượng vừa được tạo |
| Quota theo namespace hoặc tenant | Cache nhiều nhóm dữ liệu dùng chung | Cần theo dõi, thực thi quota hoặc tách pool/cache |
| TTL theo nhóm dữ liệu | Entry nhanh thay đổi hay ít có khả năng tái sử dụng | TTL ngắn tạo nhiều miss; TTL dài tăng nhu cầu invalidation |
| Bypass theo ngữ cảnh truy cập | Scan, export và job định kỳ | Nếu job cũng đọc key nóng, bỏ qua cache có thể tăng tải nguồn |

### 6.1. Vì sao không nên luôn “cache từ lần đọc thứ hai”?

Chính sách nhận sau hai lần thấy key sẽ loại nhiều one-hit wonder, nhưng một key **mới vừa trở nên cực nóng** vẫn bị miss ở lần đầu (và có thể lần tiếp theo). Nếu dùng một map đếm tần suất không giới hạn, chính bộ đếm ấy có thể bị ô nhiễm bởi hàng triệu key lạnh.

Các cách giảm chi phí metadata gồm **bộ đếm xấp xỉ có giới hạn**, aging định kỳ hoặc cấu trúc Bloom/doorkeeper cho lần truy cập đầu tiên. Các cấu trúc xác suất có thể false positive và không thay thế chính sách kiểm soát kích thước hay tính đúng của cache key.

Một số dữ liệu rất đắt để tải và chắc chắn được đọc lặp lại (ví dụ cấu hình dùng chung tại khởi động) có thể được nhận ngay lần đầu. Ngược lại, truy vấn export chỉ một lần nên bypass mặc dù kết quả lấy từ database rất tốn kém. **Admission nên được chọn theo tính chất workload**, không theo một ngưỡng tần suất cố định cho mọi key.

### 6.2. Chuẩn hóa key trước khi đánh giá khả năng tái sử dụng

Hai request:

```text
search?category=book&sort=price&page=1
search?sort=price&page=1&category=book
```

Nếu nghiệp vụ coi chúng tương đương nhưng ứng dụng tạo hai key khác nhau, cache sẽ ghi nhận hai key lạnh dù thực tế đây là cùng một truy vấn phổ biến. Cần **canonicalize** tham số có ảnh hưởng kết quả, dùng namespace/schema version và bao gồm tenant, quyền, locale hoặc tiền tệ khi chúng làm kết quả khác nhau.

Loại requestId, trackingId khỏi key **chỉ nếu chúng không ảnh hưởng kết quả**. Không đơn giản hóa key bằng cách bỏ tenant hoặc ngữ cảnh phân quyền. Cũng không đưa access token, mật khẩu hay dữ liệu cá nhân không cần thiết vào key. Một key đúng là nền tảng để đo tần suất và phân biệt dữ liệu; admission không thể sửa lỗi cache key sai.

## 7. Caffeine: giới hạn RAM và sử dụng admission có nhận thức tần suất

Caffeine thường lưu cache **trong process Java**, nên mỗi instance có ngân sách riêng. Một cache chỉ được giới hạn số entry:

```java
Cache<String, ProductSummary> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();
```

Trong ví dụ này:

- `maximumSize(50_000)` kiểm soát số lượng entry theo chính sách của Caffeine; **không phải ngân sách byte**.
- `expireAfterWrite(5 phút)` là expiration; không biết database đã đổi hay chưa.
- `recordStats()` cho phép theo dõi hit, miss và eviction; không tự đo được toàn bộ chi phí nguồn hoặc mọi lần application từ chối cache.
- Caffeine chọn entry giữ lại khi ngân sách chật, sử dụng chính sách admission/eviction có nhận thức tần suất. Không nên suy diễn rằng một lệnh `put` chắc chắn làm key tồn tại đến hết TTL.

### Khi value có kích thước rất khác nhau

Nếu có value 1 KiB và 1 MiB trong cùng cache, `maximumSize` có thể khiến một entry lớn chiếm bộ nhớ tương đương hàng trăm entry nhỏ. Hãy cân nhắc `maximumWeight` và `weigher`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;

record ProductKey(String tenantId, long productId) {}

Cache<ProductKey, byte[]> summaryCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024) // 64 MiB trọng số ước lượng
    .weigher((ProductKey key, byte[] payload) -> {
        long estimatedBytes =
            96L  // overhead giả định, phải hiệu chỉnh khi đo heap
            + key.tenantId().getBytes(StandardCharsets.UTF_8).length
            + Long.BYTES
            + payload.length;
        return (int) Math.min(estimatedBytes, Integer.MAX_VALUE);
    })
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

void cacheIfEligible(ProductKey key, byte[] serializedValue) {
    int maxValueBytes = 64 * 1024; // chính sách ví dụ, không phải mặc định
    if (serializedValue == null || serializedValue.length > maxValueBytes) {
        return;
    }
    // Sao chép nếu caller có thể tiếp tục sửa mảng; tránh sửa tại chỗ.
    summaryCache.put(key, Arrays.copyOf(serializedValue, serializedValue.length));
}
```

**Giới hạn của ví dụ:** 64 MiB là trọng số tính toán, không phải lượng heap chính xác. Trọng số có thể không tính mọi cấu trúc nội bộ và GC; `weigher` không đo lại value nếu đối tượng bị sửa tại chỗ. Không sử dụng cả `maximumSize` và `maximumWeight` trên cùng builder. Ngưỡng 64 KiB/entry là quyết định riêng của ứng dụng; response lớn hơn vẫn có thể trả cho client bình thường mà không được cache.

Để tránh ô nhiễm do scan, có thể thêm điều kiện ở service rằng job export **không gọi cacheIfEligible** sau khi truy vấn nguồn. Đường đọc phục vụ khách vẫn dùng cache, nhưng chỉ nạp khi dữ liệu đáp ứng chính sách. Một cách làm khác là tách hẳn đường export khỏi pool cache tương tác để không tạo thêm entry hoặc làm mất key nóng.

### Không nhầm cache admission của provider với giới hạn từng value

Caffeine có chính sách cân nhắc giữ entry dựa trên lịch sử truy cập, nhưng không biết request có phải dữ liệu nhạy cảm, API xuất file một lần, tenant vượt quota hay response không được phép stale. Các quy tắc ấy vẫn phải thực thi ở lớp nghiệp vụ/admission của ứng dụng.

## 8. Redis: eviction policy giúp giữ RAM, admission phải thiết kế thêm

Redis thường được dùng làm cache chia sẻ giữa nhiều instance. Redis hỗ trợ giới hạn tổng bộ nhớ và eviction:

```ini
# redis.conf — ví dụ cho một instance chuyên làm cache
maxmemory 512mb
maxmemory-policy allkeys-lfu
```

**`maxmemory` là ngưỡng trên một Redis instance**, không phải tổng quota cho một cụm. `allkeys-lfu` ưu tiên eviction theo tần suất truy cập xấp xỉ; `allkeys-lru` dựa trên độ gần đây xấp xỉ. Các chính sách `volatile-*` chỉ chọn từ tập key có expiration. Nếu dùng `noeviction`, lệnh ghi cần thêm bộ nhớ có thể bị từ chối khi hết ngưỡng.

| Cấu hình hoặc cơ chế | Nó thực sự làm gì | Điều nó không tự làm |
| --- | --- | --- |
| `allkeys-lru` | Ưu tiên loại key ít dùng gần đây (xấp xỉ) | Không tránh mọi đợt quét key lạnh |
| `allkeys-lfu` | Ưu tiên giữ key có tần suất cao hơn (xấp xỉ, có aging) | Không biết giá trị nghiệp vụ hay byte cost của mỗi key |
| `volatile-ttl` | Chỉ eviction trong số key có TTL, ưu tiên key sắp hết hạn | Không thể eviction key không có TTL |
| `maxmemory` | Giới hạn bộ nhớ phục vụ cơ chế eviction theo cấu hình | Không đặt hạn mức từng value hoặc quota tự động theo tenant |
| `SET ... EX` | Đặt TTL khi ghi một key | Không quyết định key ấy đáng cache hay không |
| Policy ở ứng dụng | Có thể từ chối một kết quả trước khi gửi `SET` | Cần tự định nghĩa và đo quyết định admission |

Redis **không cung cấp mặc định một cơ chế admission nghiệp vụ** để kiểm tra “query này có lặp lại đủ hay không” trước mỗi `SET`. Việc chọn cache key, giới hạn value, bỏ qua query một lần và quota theo tenant thường cần lớp ứng dụng, phân vùng cache hoặc cơ chế bổ sung.

Ví dụ đường đọc cache-aside có chặn entry lớn:

```text
read(key):
    value = redis.GET(key)
    if value tồn tại và hợp lệ:
        return deserialize(value)

    result = source.load(key)
    payload = serialize(result)
    if policy.isCacheable(key, result)
       and len(payload) <= MAX_VALUE_BYTES:
        redis.SET(key, payload, EX=ttlFor(key))
    return result
```

Pseudocode trên không giải quyết race giữa đọc/ghi, cache stampede, timeout và các lỗi sau commit. Nếu key thuộc nhóm dữ liệu nhạy cảm, logic `policy.isCacheable` phải bao gồm cả điều kiện an toàn về ngữ cảnh, TTL và nghiệp vụ. Nếu Redis không nhận `SET` do vượt ngân sách hoặc lỗi mạng, ứng dụng có thể trả kết quả nguồn theo hợp đồng, đồng thời ghi metric cache-write-failure.

### Quan sát Redis thay vì đoán

```redis
INFO memory
INFO stats
MEMORY USAGE product:v2:tenant-9:42
```

Các chỉ số cần xem gồm `used_memory`, `maxmemory`, fragmentation, `evicted_keys`, `keyspace_hits`, `keyspace_misses`, độ trễ Redis và tải tới database. `MEMORY USAGE` giúp lấy mẫu byte của một key thực tế; không nên chạy quét toàn bộ key một cách thiếu kiểm soát hoặc dùng `KEYS *` trên instance production lớn.

Nếu Redis Cluster, cần kiểm tra dung lượng/eviction **theo shard**. Một namespace hoặc tenant tạo nhiều key có thể khiến một shard bị đầy hoặc bị traffic hotspot dù toàn cụm còn tài nguyên. Replica và các buffer/persistence cũng phải có ngân sách bộ nhớ phù hợp; tổng payload không bằng tổng RAM thực tế.

## 9. Spring Cache: phân biệt điều kiện trước và sau khi có kết quả

Với Spring Cache, `@Cacheable` đưa **kết quả của lời gọi method** vào cache theo key. Hai thuộc tính thường hữu ích cho admission:

- **`condition`:** kiểm tra trước khi method được thực thi, dựa trên tham số đã biết. Nếu điều kiện false, bỏ qua cơ chế cache của lời gọi này.
- **`unless`:** kiểm tra sau khi method trả kết quả; có thể dựa trên `#result` để quyết định **không lưu** kết quả vào cache.

Ví dụ một API tìm kiếm có tham số đã được canonicalize và một danh sách kết quả nhỏ:

```java
@Cacheable(
    cacheNames = "searchPage",
    key = "#tenantId + ':' + #query.canonicalHash()",
    condition = "#query.cacheable()",
    unless = "#result == null || #result.size() > 50"
)
public List<ProductView> search(
        String tenantId, SearchQuery query) {
    return searchRepository.search(tenantId, query);
}
```

Giả định `SearchQuery` có accessor `cacheable()` và `canonicalHash()` đúng với kết quả nghiệp vụ; hash phải bao gồm mọi tham số ảnh hưởng kết quả, trong khi tenant phân biệt dữ liệu. Đây chỉ là **ví dụ admission theo loại truy vấn và số phần tử**. Danh sách 50 object vẫn có thể quá lớn nếu mỗi object chứa nhiều dữ liệu; nếu cần giới hạn byte, phải đo hoặc ước lượng kích thước theo serializer thực tế.

**Không nhầm `unless` với không truy cập nguồn:** khi cache miss, method vẫn phải chạy và lấy dữ liệu rồi mới có `#result` để xét. `unless` chỉ ngăn đưa kết quả không đủ điều kiện vào cache. Ngoài ra, gọi method trực tiếp trong cùng bean có thể bỏ qua cache advice do Spring proxy, nên phải kiểm tra đường gọi thực tế.

Spring Cache không tự đặt `maximumSize` cho Caffeine hoặc `maxmemory` cho Redis. Provider vẫn cần cấu hình dung lượng/eviction và TTL. Với nhiều cache name, nên có ngân sách và SLO riêng thay vì dùng cùng một ngưỡng cho mọi loại dữ liệu.

## 10. Điều chỉnh admission theo loại workload

### 10.1. Cache thông tin sản phẩm được đọc lặp lại

Với endpoint đọc chi tiết sản phẩm, thường có một nhóm key nóng. Cho phép nạp khi miss có thể mang lại hit trong nhiều request tiếp theo. Nếu bị scan thường xuyên, dùng policy bảo vệ key nóng, hoặc tách traffic export ra khỏi cache tương tác.

### 10.2. Cache kết quả tìm kiếm có tổ hợp gần như vô hạn

Một tìm kiếm có filter/locale/sort/page tự do có thể tạo hàng triệu key. Hướng tiếp cận:

1. Canonicalize các tham số làm thay đổi kết quả.
2. Đặt giới hạn page, số filter và kích thước kết quả.
3. Không cache truy vấn chứa tham số không ổn định hoặc kết quả ít có khả năng tái sử dụng.
4. Có thể cache projection sản phẩm riêng theo ID để tái sử dụng giữa nhiều trang; đánh đổi chi phí ghép response.
5. Tách namespace tìm kiếm khỏi cache giá, tồn kho hoặc cấu hình quan trọng.

### 10.3. Negative caching và request không hợp lệ

Không tồn tại trong database **khác với** lỗi nguồn. Có thể dùng một sentinel `NOT_FOUND` với TTL ngắn để giảm lặp truy vấn ID không tồn tại, nhưng phải:

- Định nghĩa rõ mã kết quả xác nhận “không tồn tại”, tránh cache timeout hoặc lỗi 5xx thành NOT_FOUND.
- Invalidating negative key khi đối tượng mới được tạo hoặc thay đổi trạng thái.
- Giới hạn số entry âm tính/tenant hoặc rate limit nếu request ngẫu nhiên có thể tạo vô số key.
- Không cache nhầm phản hồi “không có quyền” dưới key được chia sẻ cho mọi người dùng; dữ liệu phụ thuộc quyền cần key/kiểm tra quyền phù hợp.

### 10.4. Batch import, export và prefetch

Một batch quét toàn bộ dữ liệu có nhu cầu đọc khác hẳn trang tương tác. Nếu job chỉ xem mỗi bản ghi một lần, bỏ qua cache có thể bảo vệ working set nóng và tiết kiệm memory. Tuy nhiên, **cache bypass không đồng nghĩa query nguồn là miễn phí**: cần batch query, rate limit và phân bổ năng lực nguồn để job không làm chậm API trực tuyến.

Prefetch có chọn lọc chỉ nên nạp những key được dự đoán sẽ được đọc nhiều, có số lượng giới hạn và không lấn chiếm ngân sách của traffic thực tế.

## 11. Admission và dung lượng phải được thiết kế cùng nhau

Một ngân sách xấp xỉ cho cache:

\[
M \approx N \times (B_\text{key} + B_\text{value} + B_\text{overhead})
\]

Trong đó `N` là số entry đồng thời, còn các thành phần byte cần được đo ở lớp lưu thực tế. Đây là phép tính sơ bộ vì Redis và JVM có overhead, fragmentation và cấu trúc quản lý riêng.

Ví dụ cache có 80.000 key nóng, mỗi entry tổng cộng 1,5 KiB:

\[
80.000 \times 1{,}5\ \text{KiB}
= 120.000\ \text{KiB}
\approx 117{,}2\ \text{MiB}
\]

Nếu chỉ cấp 100 MiB trên mỗi instance, không thể giữ toàn bộ working set nóng theo giả thiết. Dù admission tốt đến đâu, cache vẫn phải chọn key ưu tiên hoặc tăng ngân sách sau khi đo. Ngược lại, cấp 512 MiB không tự giải quyết ô nhiễm nếu ứng dụng liên tục nhận key không bao giờ được đọc lại.

**Giới hạn số entry** và **giới hạn trọng số/byte** cũng không thay thế nhau. Nếu các value chênh lệch lớn, một entry lớn có thể chiếm nhiều RAM hơn hàng trăm entry nhỏ. Với cache đa tenant hoặc đa namespace, bổ sung quota và tách tài nguyên khi cần; Redis `maxmemory` không tự cung cấp quota theo prefix.

Một admission policy có thể là:

```text
candidate = result_of_source_load

if not authorized_to_cache(candidate):
    return result_without_caching
if serialized_size(candidate) > MAX_ENTRY_BYTES:
    return result_without_caching
if query_is_one_off_export or query_cardinality_unbounded:
    return result_without_caching
if namespace_or_tenant_over_budget:
    return result_without_caching

cache.put(key, candidate)  # Provider có thể tiếp tục chọn giữ/loại.
return result
```

Đoạn pseudocode không yêu cầu **mọi** ứng dụng đều triển khai cùng bốn điều kiện. Quy tắc cần xuất phát từ hợp đồng dữ liệu, đặc điểm workload và khả năng của provider. Nếu chọn ngưỡng quá chặt, nhiều key thực sự nóng sẽ bị từ chối và database có thể chịu tải lớn hơn.

## 12. Đo cache pollution bằng những metric nào?

**Hit ratio cao không phải mục tiêu duy nhất**. Cần quan sát chi phí phía sau:

| Metric | Phát hiện điều gì |
| --- | --- |
| `cache_hit_ratio` và `miss_ratio` theo cache name | Có giảm số lần truy cập nguồn hay không? |
| **Byte hit ratio** | Các lần hit có tiết kiệm dữ liệu lớn hay chỉ hit các value nhỏ? |
| `unique_keys_seen_per_window` | Cardinality đang tăng bất thường? |
| `one_hit_key_estimate` / histogram tần suất | Bao nhiêu key chỉ đọc một lần? |
| `admission_accepted/rejected` theo lý do | Tỷ lệ kết quả bị bỏ qua do quá lớn, một lần hoặc vượt quota? |
| `eviction_count` và tốc độ eviction | Có churn do cache liên tục đầy và thay key? |
| `origin_qps`, `origin_latency_p95/p99` | Ô nhiễm cache có chuyển tải sang database? |
| `api_latency_p95/p99` | Người dùng có nhận phản hồi nhanh hơn? |
| `value_size_bytes_p50/p95/p99` | Có value ngoại lệ làm mất nhiều dung lượng? |
| `cache_memory_used`, `jvm_heap_gc` | Cache có gây áp lực bộ nhớ/GC? |
| `invalidation_lag`, `stale_read_rate` | Tối ưu admission có vô tình giữ dữ liệu sai hay không? |

**Byte hit ratio** nên có định nghĩa rõ, ví dụ số byte payload trả từ cache chia cho tổng byte payload tương ứng của các lần đọc đủ điều kiện. Mục tiêu đo không phải lúc nào cũng giống network byte thực tế hoặc RAM saved; hãy ghi cách tính và duy trì nhất quán giữa các lần benchmark.

Số lần một key được nhìn thấy cũng cần bộ đếm có giới hạn và window phù hợp; không nên đưa **mỗi key đầy đủ** làm nhãn metric vì sẽ làm bùng nổ cardinality của chính hệ thống giám sát. Có thể dùng sampling, sketch, histogram và nhóm theo namespace/tenant.

### Các dấu hiệu điển hình

- **Miss tăng, eviction tăng, origin QPS tăng** sau một đợt export: nghi ngờ scan pollution.
- **Memory tăng nhanh nhưng hit ratio không cải thiện**: nghi ngờ nhiều one-hit wonder, value lớn hoặc key không chuẩn hóa.
- **Admission reject tăng, origin QPS cũng tăng**: chính sách có thể quá chặt hoặc workload thay đổi.
- **Hit ratio cao nhưng stale read cao**: vấn đề invalidation/độ mới, không thể giải quyết bằng admission.
- **Một tenant chiếm đa số RAM**: cần kiểm soát noisy neighbor và quota.

## 13. Thực nghiệm: so sánh giữ tất cả và admission có chọn lọc

### Thiết lập

Giả sử cache có chỗ cho **100.000 entry cùng kích thước**, đang chứa 80.000 key nóng. Workload thử nghiệm gồm:

1. Giai đoạn A: đọc lặp 80.000 key nóng với phân bố không đều để làm ấm cache.
2. Giai đoạn B: job quét 300.000 key mới, mỗi key chỉ xuất hiện một lần.
3. Giai đoạn C: quay lại đọc lặp nhóm 80.000 key nóng với phân bố giống giai đoạn A.

So sánh tối thiểu ba phương án:

| Phương án | Cách hoạt động | Dự đoán cần kiểm chứng |
| --- | --- | --- |
| **LRU thuần + nhận mọi miss** | Key mới đẩy key cũ theo recency khi đầy | Dễ chịu tác động của scan dài |
| **Frequency-aware admission/eviction** | Tận dụng lịch sử truy cập để ưu tiên key có khả năng lặp lại | Có thể giữ lại nhiều hot keys, nhưng không được đảm bảo tuyệt đối |
| **Bypass có chọn lọc cho export** | Job export đọc nguồn nhưng không ghi vào cache tương tác | Có thể bảo vệ working set, nhưng export vẫn tạo tải nguồn |

Để so sánh công bằng, giữ nguyên giới hạn memory, TTL, độ lớn value, thứ tự workload và điều kiện nguồn. Chạy thử khi cache vừa được warm-up và sau khi policy đã học được phân bố truy cập. Ghi nhận **p95/p99 API latency, hit ratio theo giai đoạn, eviction, origin QPS và memory**. Không kết luận từ hit ratio chung gộp cả giai đoạn scan, vì một lượt scan không lặp lại có nhiều miss là điều không tránh khỏi.

### Phân tích kỳ vọng

Với **LRU thuần và nhận mọi miss**, 300.000 key độc nhất dài hơn sức chứa 100.000 entry nên cuối giai đoạn quét, phần lớn entry giữ lại có thể thuộc scan, làm mất nhóm key nóng. Trong khi đó, một policy dựa trên tần suất hoặc bypass export **có thể** giữ nhiều key nóng hơn. Kết quả thật vẫn phụ thuộc cách triển khai policy, cách aging frequency, kích thước value và thời điểm các key nóng tiếp tục được đọc.

**Lưu ý đo độ trễ:** nếu export bị bypass cache nhưng vẫn truy vấn database, traffic export cần được giới hạn. Không được tuyên bố nguồn nhẹ hơn chỉ vì cache ít pollution; lợi ích thường thể hiện rõ khi người dùng đọc lại nhóm key nóng trong giai đoạn C.

## 14. Những kiểm thử dễ phát hiện sai chính sách

1. **One-hit wonder:** gửi 100.000 key mới chỉ đọc một lần; quan sát số entry được nhận, eviction và hit ratio sau đó.
2. **Scan + hot set:** quét dữ liệu sau khi làm ấm cache; xác nhận key nóng vẫn có xác suất hit tốt theo mục tiêu.
3. **Hot key mới xuất hiện:** một key mới được đọc liên tục; kiểm tra admission có thích nghi, không khóa cứng key mới.
4. **Value rất lớn:** nguồn trả response 20 MiB; API trả kết quả bình thường nhưng không gây eviction hàng loạt theo chính sách.
5. **Key tương đương:** đổi thứ tự filter không làm tạo hai cache key khác nhau nếu kết quả nghiệp vụ giống hệt.
6. **Tenant tấn công cardinality:** một tenant tạo nhiều query mới; namespace/tenant khác không bị phá ngân sách nghiêm trọng.
7. **Negative caching:** nhiều ID không tồn tại; kiểm tra TTL, quota và không cache lỗi 5xx thành NOT_FOUND.
8. **Lỗi nguồn:** sau khi từ chối cache một key, request kế tiếp vẫn nhận đúng hành vi lỗi/fallback; admission không che giấu lỗi nguồn.
9. **Invalidation:** key đã được giữ vì nóng vẫn bị xóa đúng khi nguồn commit dữ liệu mới.
10. **Multi-instance:** Caffeine trên nhiều process không đồng bộ mặc định; Redis Cluster có thể phân bố key/traffic không đều.
11. **TTL đồng loạt:** key nóng hết hạn cùng lúc; xác nhận single-flight, jitter và giới hạn tải chống cache stampede.
12. **Thay đổi workload:** xu hướng sản phẩm đổi theo chiến dịch; chính sách tần suất phải thích nghi với key nóng mới.

## 15. Bài tập thực hành

Một Product API dùng Caffeine L1 ở mỗi instance và Redis L2 dùng chung. Cache có hai nhóm: `productDetail` (key nóng, value nhỏ) và `searchPage` (query đa dạng, value lớn). Một chiến dịch marketing làm lưu lượng tìm kiếm tăng mạnh, trong đó 70% query chỉ xuất hiện một lần. Dung lượng Redis có hạn, còn database đang tăng QPS.

**Yêu cầu:**

1. Chỉ ra ít nhất bốn nguyên nhân cache pollution có thể xuất hiện trong hệ thống này.
2. Phân biệt đâu là quyết định **admission**, đâu là **eviction**, đâu là **TTL**, và đâu là **invalidation** khi Catalog đổi tên sản phẩm.
3. Đề xuất cách canonicalize key tìm kiếm, điều kiện loại query khỏi cache và giới hạn byte/entry.
4. Chọn chính sách Caffeine (`maximumSize` hoặc `maximumWeight`) theo cách đo kích thước value, và một chính sách Redis phù hợp khi Redis chỉ chứa dữ liệu cache có thể tái nạp.
5. Thiết kế cách bảo vệ cache `productDetail` khỏi một đợt `searchPage` quá lớn: tách ngân sách, quota logic, admission hay tách Redis instance.
6. Lập thử nghiệm ba giai đoạn hot–scan–hot, liệt kê ít nhất sáu metric và xác định dấu hiệu cải thiện thực chất.
7. Giải thích vì sao một admission policy giảm eviction nhưng làm origin QPS tăng liên tục có thể chưa phải lựa chọn tốt.
8. Với dữ liệu bị chỉnh sửa ở nguồn, tại sao key được giữ vì tần suất cao vẫn cần invalidation và không thể chỉ trông vào TTL?

**Gợi ý trả lời:** Đừng nhận tất cả kết quả tìm kiếm chỉ vì Redis còn chỗ; dùng key chuẩn hóa, hạn mức value, quy tắc bỏ qua query ít tái sử dụng và phân ngân sách theo nhóm. Đồng thời kiểm tra admission không quá khắt khe với truy vấn mới bắt đầu trở nên phổ biến. Bảo vệ cache không có nghĩa bỏ bảo vệ nguồn: job export, crawl và query không cache phải được rate limit hoặc batch hợp lý.

## 16. Checklist trước khi đưa vào production

- [ ] Đã xác định tập key nóng, key lạnh và request chỉ xuất hiện một lần theo từng nhóm workload.
- [ ] Đã phân biệt admission, eviction, expiration và invalidation trong thiết kế.
- [ ] Cache key được canonicalize và chứa đủ tenant, quyền, locale, tham số làm kết quả khác nhau.
- [ ] Có chính sách không cache value quá lớn, query cardinality cao hoặc dữ liệu không được phép lưu.
- [ ] Có giới hạn số entry/trọng số, TTL và admission phù hợp với đặc tính từng namespace.
- [ ] Đã hiểu chính sách Caffeine theo tần suất, không giả định `put` sẽ giữ entry đến hết TTL.
- [ ] Đã cấu hình Redis `maxmemory`/eviction và kiểm tra theo từng node/shard; không dựa vào `maxmemory` làm quota theo tenant.
- [ ] Với Spring Cache, đã phân biệt `condition` trước gọi method và `unless` sau khi có kết quả.
- [ ] Đã đánh giá negative caching, scan, prefetch, tenant gây quá tải và response size bất thường.
- [ ] Đã kiểm tra eviction/TTL không thay thế invalidation khi nguồn thay đổi.
- [ ] Đã đo hit ratio theo giai đoạn, byte hit, admission rejection, eviction, origin QPS, p95/p99 latency, RAM và dữ liệu stale.
- [ ] Đã thử chính sách với hot set mới, crash/cache loss, multi-instance và cache stampede.

## Kết luận

**Chống ô nhiễm cache bắt đầu từ quyết định nhận dữ liệu nào, không chỉ từ quyết định đuổi key nào khi đầy.** Một cache hiệu quả giữ được bản sao có khả năng được đọc lại và đem lại lợi ích lớn so với dung lượng, trong khi hạn chế one-hit wonder, scan, truy vấn sinh key vô hạn và value khổng lồ. Caffeine cung cấp eviction/admission có nhận thức tần suất; Redis cho phép kiểm soát bộ nhớ và chính sách eviction; Spring Cache giúp biểu đạt điều kiện cache tại lớp ứng dụng. Việc kết hợp các cơ chế này với key chuẩn, TTL, invalidation, giới hạn tải nguồn và phép đo theo workload thực tế giúp cache giảm độ trễ mà vẫn kiểm soát tính đúng, độ mới và dung lượng.
