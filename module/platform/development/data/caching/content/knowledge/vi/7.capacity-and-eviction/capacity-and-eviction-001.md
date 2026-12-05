# Phân biệt hết hạn với loại bỏ do thiếu dung lượng

> **Module:** DATA_CACHING · **Chương:** Dung lượng và loại bỏ
>
> Cache giúp giảm độ trễ và tải nguồn dữ liệu bằng cách giữ lại những kết quả được sử dụng nhiều lần. Tuy nhiên, một mục cache có thể biến mất vì **đã hết thời gian sống (expiration)** hoặc vì **cache cần giải phóng dung lượng (capacity eviction)**. Hai sự kiện thường đều dẫn đến cache miss, nhưng có nguyên nhân, chỉ số và cách xử lý khác nhau. Trong module DATA_CACHING, phân biệt chúng là điều kiện để chọn TTL, eviction policy, kích thước cache và cơ chế invalidation, chống cache stampede; từ đó triển khai Caffeine, Redis và Spring Cache với tính đúng đắn, độ mới và chi phí được kiểm soát.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **expiration**, **capacity eviction**, **invalidation** và **thay thế giá trị**.
2. Dự đoán hành vi của một key theo thời gian, TTL, giới hạn số mục/bộ nhớ và chính sách chọn nạn nhân bị loại bỏ.
3. Hiểu vì sao key có TTL còn hạn vẫn có thể bị eviction, và vì sao key đã hết hạn đôi khi chưa được giải phóng vật lý ngay.
4. Cấu hình và quan sát hành vi với Caffeine, Redis; hiểu vai trò của Spring Cache trong việc áp dụng chính sách của cache provider.
5. Chẩn đoán hit rate thấp, eviction quá nhiều, cache stampede và tải nguồn tăng bằng số đo phù hợp.

## 2. Hai cơ chế khác mục đích

**Expiration (hết hạn)** là việc một mục không còn được phép dùng sau một điều kiện thời gian, ví dụ sau 5 phút kể từ lúc ghi. Mục đích chính là **giới hạn tuổi hoặc thời gian lưu dữ liệu**, góp phần kiểm soát độ mới và vòng đời bản sao.

**Capacity eviction (loại bỏ do thiếu dung lượng)** là việc một mục bị chọn loại khỏi cache để tuân thủ giới hạn như số lượng mục, tổng trọng số hoặc bộ nhớ. Mục đích chính là **bảo vệ tài nguyên và ưu tiên dữ liệu hữu ích** khi không thể giữ mọi giá trị.

| Khía cạnh | Expiration | Capacity eviction |
| --- | --- | --- |
| Nguyên nhân | Hết hạn thời gian theo TTL hay expiry policy | Đụng giới hạn bộ nhớ/số mục/trọng số, cần chỗ cho dữ liệu khác |
| Câu hỏi chính | “Giá trị này còn được phép dùng tại thời điểm hiện tại không?” | “Giá trị nào nên nhường chỗ khi dung lượng có hạn?” |
| Key có thể bị loại dù vẫn còn TTL? | Không phải vì expiration trước hạn | **Có** |
| Key có thể bị loại dù cache còn nhiều chỗ? | **Có**, khi hết hạn | Không cần vì sức ép dung lượng |
| Điều chỉnh điển hình | TTL, expire-after-write, expire-after-access, cơ chế refresh/invalidation | Capacity, kích thước value, max weight, LRU/LFU hoặc thuật toán thay thế |
| Liên hệ tính đúng đắn | TTL có thể giới hạn mức stale theo giả định phù hợp | Eviction thường tạo miss và nạp lại; không chứng minh giá trị cũ là sai |
| Tác động khi key biến mất | Lần đọc sau phải nạp lại hoặc trả fallback được phép | Tương tự, nhưng nguyên nhân là thiếu chỗ giữ |

**Invalidation** là một hành động riêng: chủ động loại hoặc đánh dấu một mục không hợp lệ, thường vì nguồn dữ liệu đã thay đổi. Ví dụ, sau khi quản trị viên sửa mô tả sản phẩm, ứng dụng xóa key liên quan. **Replacement/update** là ghi đè một value bằng value mới; không nên tự động coi đó là expiration hoặc eviction.

Điều quan trọng là **một cache miss không cho biết nguyên nhân**. Key có thể chưa từng được nạp, đã hết hạn, đã bị eviction, bị invalidation hoặc mất khi tiến trình khởi động lại.

## 3. Sơ đồ vòng đời của một mục cache

~~~mermaid
flowchart TD
    A["Ứng dụng nạp và ghi K vào cache"] --> B["K tồn tại, được phép trả"]
    B --> C{"Sự kiện xảy ra?"}
    C -->|"TTL hết / điều kiện expiry đạt"| D["Hết hạn: không dùng K nữa"]
    C -->|"Cache cần giải phóng dung lượng"| E["Capacity eviction: loại K trước TTL"]
    C -->|"Nguồn cập nhật / lệnh invalidate"| F["Chủ động vô hiệu K"]
    C -->|"Giữ nguyên"| G["Cache hit"]
    G --> B
    D --> H["Lần đọc tiếp theo miss"]
    E --> H
    F --> H
    H --> I["Tải lại từ nguồn nếu phù hợp"]
    I --> A
~~~

### Ví dụ theo dòng thời gian

Giả định cache lưu mỗi value với **TTL 5 phút kể từ lúc ghi** và có giới hạn **hai key**:

| Thời điểm | Diễn biến | Kết quả |
| --- | --- | --- |
| 10:00 | Ghi A và B, cả hai có TTL đến 10:05 | A và B đều có thể hit |
| 10:01 | Ghi thêm C trong khi chỉ được giữ hai mục | Một mục trong A/B/C có thể bị loại theo eviction policy dù TTL vẫn còn |
| 10:02 | Request đọc mục vừa bị loại | **Miss do thiếu dung lượng**, không phải hết hạn |
| 10:05 | Mục còn lại được ghi lúc 10:00 chưa được gia hạn và đến TTL | **Expiration** dù không có thêm sức ép dung lượng |

Không suy ra chắc chắn A hay B sẽ bị loại trước khi biết thuật toán chọn nạn nhân và truy cập gần đây. LRU/LFU thực tế có thể dùng thuật toán gần đúng hoặc chính sách admission; việc đặt giới hạn cũng có thể được thực thi theo chu kỳ bảo trì.

Một key có thể bị capacity eviction ở **10:01** dù về mặt TTL nó chỉ dự kiến hết hạn **10:05**. Do đó, TTL **không bảo đảm key tồn tại đến đủ năm phút**. Nó là giới hạn thời gian sử dụng, không phải lời hứa về thời gian lưu tối thiểu.

## 4. TTL quy định độ tuổi, không đặt chỗ trong RAM

### 4.1. Expire-after-write và expire-after-access

Hai chính sách có ý nghĩa khác nhau:

- **Expire-after-write:** mục hết hạn sau khoảng thời gian tính từ lúc ghi/cập nhật theo định nghĩa của provider. Các lần đọc hit thường **không kéo dài tuổi** theo chính sách này.
- **Expire-after-access:** thời hạn tính từ lần truy cập phù hợp gần nhất, nên lượt đọc hit có thể gia hạn thời gian tồn tại của mục.

Ví dụ một bản mô tả sản phẩm cập nhật ở nguồn lúc 09:00 và được nạp cache lúc 09:01. Nếu nghiệp vụ chấp nhận giá trị cũ tối đa năm phút kể từ khi nạp, expire-after-write 5 phút có thể là một phần giải pháp. Nếu chỉ dùng expire-after-access 5 phút và có người đọc liên tục, key nóng có thể được gia hạn mãi dù nội dung nguồn đã thay đổi: **hit rate tốt nhưng độ mới kém**.

Lưu ý: TTL tính từ thời điểm cache ghi **không tự chứng minh snapshot vừa đọc là mới**. Nếu nguồn tải lại là replica lag hoặc upstream cache cũ, bạn có thể ghi một value đã stale với TTL mới. Với quy tắc độ mới chặt, cần kết hợp source revision, thời điểm dữ liệu được xác nhận hoặc cơ chế invalidation đúng phạm vi.

### 4.2. Hết hạn về mặt logic và giải phóng bộ nhớ có thể lệch thời điểm

Một value đã hết hạn **không được trả như một hit hợp lệ**, nhưng việc xóa hẳn nó khỏi cấu trúc lưu trữ có thể xảy ra khi đọc lại hoặc khi tiến trình maintenance chạy. Chẳng hạn:

- Trong Caffeine, các thao tác đọc/ghi và maintenance giúp dọn mục hết hạn. Không nên kỳ vọng callback removal chạy chính xác tại thời điểm đồng hồ vượt TTL nếu không có hoạt động/bộ lịch liên quan.
- Trong Redis, expiration có cả kiểm tra khi truy cập (*passive/lazy expiration*) và cơ chế quét nền (*active expiration*). Một key đã quá hạn có thể chưa lập tức được thu hồi vật lý trong mọi tình huống.

Điều này ảnh hưởng đến việc đo **số key còn lưu, used memory và thời điểm sự kiện expired được ghi nhận**, nhưng không có nghĩa ứng dụng được phép sử dụng value hết hạn như bản còn hợp lệ. Không dùng số lượng key vật lý tại một thời điểm để suy luận rằng các bản đã hết hạn vẫn được trả.

### 4.3. TTL không thay thế invalidation

Nếu giá hiển thị được cache 10 phút nhưng giá thực tế đổi sau một phút, TTL chỉ giới hạn thời gian tối đa của bản sao theo chính sách, không đẩy cập nhật mới ra ngay. Nếu yêu cầu dữ liệu mới sau xuất bản, cần **invalidation sau commit**, key có version hoặc cơ chế làm mới được thiết kế rõ.

Riêng **giá tại lúc thanh toán, số tồn kho để xác nhận đơn và quyền truy cập cần thu hồi ngay** không được quyết định chỉ dựa trên snapshot cache còn TTL. Những thao tác này phải sử dụng nguồn có thẩm quyền và cơ chế nhất quán phù hợp.

## 5. Eviction: khi không thể giữ mọi thứ

Giả sử API tìm kiếm có một triệu tổ hợp bộ lọc nhưng chỉ vài nghìn tổ hợp được gọi nhiều lần. Nếu cache tất cả đến khi TTL dài hết, bộ nhớ sẽ tăng nhanh. Một giới hạn dung lượng giúp bảo vệ hệ thống, nhưng lựa chọn **key nào giữ lại** ảnh hưởng trực tiếp đến hit rate.

### 5.1. Các hướng chọn mục để loại bỏ

| Ý tưởng | Nguyên tắc | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **LRU** (Least Recently Used) | Ưu tiên loại mục ít được truy cập gần đây | Hợp khi độ gần đây phản ánh khả năng truy cập lại | Một đợt quét tuần tự có thể đẩy các key vốn hữu ích; nhiều sản phẩm dùng LRU gần đúng |
| **LFU** (Least Frequently Used) | Ưu tiên giữ mục được dùng thường xuyên | Hợp khi tập key nóng có tần suất ổn định | Key mới có thể khó cạnh tranh; thường cần ước lượng/giảm ảnh hưởng lịch sử cũ |
| **Random** | Loại ngẫu nhiên trong tập ứng viên | Đơn giản | Có thể loại key rất nóng |
| **TTL-based eviction** trong chính sách dung lượng | Ưu tiên mục có thời hạn sống gần kết thúc | Có thể hợp khi nhiều key có TTL tương đối ý nghĩa | Không phản ánh trực tiếp mức độ được truy cập; **khác expiration tại TTL** |
| **Admission + eviction có xét tần suất và độ gần đây** | Chọn cả mục nào đáng được nhận và mục nào đáng giữ | Có thể cải thiện hit rate trước các scan lớn | Cần đo với access pattern cụ thể; không có thuật toán tốt nhất cho mọi workload |

Đừng đồng nhất thuật toán ở mọi thư viện. Caffeine dùng cơ chế quản lý tần suất/độ gần đây có tối ưu riêng (ví dụ chính sách admission liên quan TinyLFU trong size-based eviction), còn Redis có nhiều cấu hình eviction khác nhau. Chúng không bảo đảm chọn chính xác cùng một “nạn nhân” cho cùng chuỗi truy cập.

### 5.2. Capacity không chỉ là số key

Hai triệu key nhỏ có thể rẻ hơn vài nghìn value cực lớn; ngược lại, nhiều key rất ngắn vẫn có overhead đáng kể. Khi thiết kế giới hạn:

- **Số mục:** phù hợp khi kích thước value tương đối đồng đều, ví dụ Caffeine `maximumSize`.
- **Trọng số/ước lượng byte:** phù hợp khi kích thước value khác biệt lớn, ví dụ Caffeine `maximumWeight` kèm `weigher`.
- **Giới hạn bộ nhớ của hệ cache:** ví dụ Redis `maxmemory` và `maxmemory-policy`.
- **Giới hạn theo tenant/loại truy vấn:** cần đánh giá để một nhóm không chiếm hết dung lượng dùng chung.

Nếu cache lưu cả mô tả vài trăm byte và báo cáo vài MiB, giới hạn chỉ theo số key có thể không dự đoán tốt mức RAM sử dụng. Tuy nhiên **trọng số ước lượng** cũng không thay thế số đo heap/RSS thật: còn metadata, object header, serializer, cấu trúc quản lý và fragmentation.

## 6. Caffeine: cấu hình TTL và capacity đồng thời

Ví dụ cache cục bộ trong một ứng dụng Java. `ProductCard` và `ProductRepository` là các kiểu nghiệp vụ giả định.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

public final class ProductCardLookup {
    private final ProductRepository repository;

    private final Cache<String, ProductCard> cache = Caffeine.newBuilder()
            .maximumSize(20_000)                      // Giới hạn sức chứa.
            .expireAfterWrite(Duration.ofMinutes(4))  // Giới hạn tuổi value.
            .recordStats()
            .build();

    public ProductCardLookup(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductCard read(String tenantId, long productId) {
        // tenantId phải xuất phát từ ngữ cảnh đã xác thực.
        // Ví dụ ghép key phù hợp khi các thành phần có format chặt chẽ.
        String key = tenantId + ":" + productId;
        return cache.get(key,
                ignored -> repository.loadCard(tenantId, productId));
    }

    public long estimatedEntries() {
        return cache.estimatedSize();
    }
}
~~~

Giải thích các cấu hình:

- `maximumSize(20_000)` giới hạn xấp xỉ số entry được giữ; khi cache chịu áp lực chứa, Caffeine có thể loại mục theo chính sách quản lý của nó.
- `expireAfterWrite(4 phút)` khiến một value hết hạn sau khi đã tồn tại đủ thời gian tính từ lần ghi/cập nhật, dù không có sức ép capacity.
- Hai điều kiện **đồng thời có hiệu lực**: mục có thể hết hạn hoặc bị loại sớm do capacity; số 20.000 và bốn phút chỉ minh họa, cần được chỉnh bằng dữ liệu đo.
- `cache.get(key, loader)` điều phối load cùng key trong phạm vi cache instance, hữu ích khi nhiều request cùng miss; nếu loader trả `null`, Caffeine không lưu giá trị null theo API này. Cần xử lý kết quả không tìm thấy riêng nếu muốn negative caching.
- `recordStats()` cung cấp hit/miss và eviction statistics, nhưng chỉ dùng tổng eviction count thì chưa đủ phân biệt chính xác hết hạn và loại do size. Cần thêm thống kê nguyên nhân removal nếu mục tiêu là tách hai loại.

Caffeine trong JVM khác có bản sao riêng; eviction hoặc invalidation ở instance A không tự xóa key tại B. `estimatedSize()` có thể tạm bao gồm mục hết hạn đang chờ maintenance; đây không phải một phép đo bộ nhớ heap chính xác.

### 6.1. Xác định nguyên nhân removal trong Caffeine

Caffeine cung cấp `RemovalCause`, trong đó các nguyên nhân như `EXPIRED`, `SIZE`, `EXPLICIT` và `REPLACED` giúp phân loại. Có thể gắn removal listener để ghi metrics theo **nguyên nhân**, thay vì suy từ một cache miss:

~~~java
Cache<String, ProductCard> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(4))
        .removalListener((key, value, cause) -> {
            if (cause == RemovalCause.EXPIRED) {
                // Tăng metric "cache.removal" với cause="expired".
            } else if (cause == RemovalCause.SIZE) {
                // Tăng metric "cache.removal" với cause="size".
            }
        })
        .build();
~~~

Ví dụ cần import `RemovalCause` cùng các kiểu DTO và thư viện phù hợp. Callback removal có thể được xử lý bất đồng bộ theo cơ chế provider; không thiết kế logic nghiệp vụ đòi hỏi callback chạy **đúng lúc** TTL hết hay chạy đồng bộ với request. Không dùng callback như nơi duy nhất lưu dữ liệu quan trọng.

Trong Caffeine, `maximumWeight` và `weigher` có ích khi value rất khác nhau về kích thước. Hệ thống cần định nghĩa trọng số ổn định, không âm, phản ánh chi phí tương đối. Trọng số thường được xác định khi entry được ghi/cập nhật; nếu object mutable phình ra sau đó, cache không tự biết số byte mới. Dùng DTO bất biến và đo RAM thực tế để tránh hiểu lầm rằng cân nặng là bộ giới hạn heap tuyệt đối.

## 7. Redis: TTL và maxmemory-policy hoạt động độc lập

Redis có thể giữ mỗi key với TTL và đồng thời phải tuân thủ `maxmemory` cùng `maxmemory-policy`. Ví dụ một môi trường **thử nghiệm**:

~~~conf
# redis.conf (ví dụ minh họa, không phải cấu hình áp dụng chung)
maxmemory 256mb
maxmemory-policy allkeys-lfu
~~~

Lệnh ghi có TTL:

~~~redis
SET catalog:product:v2:tenant:42:id:982 "{\"title\":\"Sổ tay\"}" EX 180
TTL catalog:product:v2:tenant:42:id:982
~~~

Nếu Redis cần giải phóng bộ nhớ trong khi key còn TTL, chính sách `allkeys-lfu` có thể chọn key để eviction sớm. Nếu không có sức ép bộ nhớ, key vẫn có thể expire sau 180 giây dù không có lượt ghi mới.

**Lưu ý về SET và TTL:** Trong Redis, một lệnh `SET` thông thường ghi đè key mà không chỉ định expiration có thể xóa TTL trước đó; cần ghi kèm `EX`/`PX` hoặc sử dụng `KEEPTTL` khi thực sự muốn giữ TTL hiện tại. Đừng tách thao tác SET và EXPIRE thành hai lệnh nếu việc lỗi ở giữa có thể để lại key không giới hạn thời gian sống.

### 7.1. Những eviction policy cần phân biệt

| Redis maxmemory-policy | Tập ứng viên bị loại khi thiếu dung lượng | Ý nghĩa và rủi ro |
| --- | --- | --- |
| `noeviction` | Không chủ động evict key vì maxmemory | Thao tác ghi cần thêm bộ nhớ có thể thất bại; không được mặc định mọi SET vẫn thành công |
| `allkeys-lru` | Mọi key phù hợp | Ưu tiên loại các key ít truy cập gần đây theo cơ chế gần đúng; TTL của key không làm key được miễn eviction |
| `allkeys-lfu` | Mọi key phù hợp | Ưu tiên giữ key có tần suất truy cập cao theo cơ chế LFU xấp xỉ |
| `allkeys-random` | Mọi key phù hợp | Chọn ngẫu nhiên; có thể loại key nóng |
| `volatile-lru` | Chỉ các key có expiration được cấu hình | Key không có TTL thường không nằm trong tập ứng viên; dễ gây áp lực nếu phần lớn key không có TTL |
| `volatile-lfu` | Chỉ key có expiration | Cần đảm bảo tập ứng viên đủ lớn; không có key phù hợp có thể dẫn đến lỗi ghi |
| `volatile-ttl` | Chỉ key có expiration | Có xu hướng chọn key sắp hết hạn, nhưng hành động diễn ra **trước lúc TTL hết** nên vẫn là capacity eviction |

Những thuật toán LRU/LFU của Redis được triển khai theo cơ chế phù hợp với hiệu quả vận hành, không cần hiểu là một hàng đợi LRU hay bộ đếm truy cập hoàn hảo. Policy khả dụng và hành vi chi tiết có thể phụ thuộc phiên bản Redis, cần kiểm tra cấu hình thực tế khi vận hành.

Nếu `volatile-*` không có đủ key có TTL để giải phóng, các thao tác cần thêm bộ nhớ có thể không thực hiện được. Nếu chỉ dùng Redis như cache tái tạo được từ DB, `allkeys-lru` hoặc `allkeys-lfu` thường là những ứng viên để thử; **không có policy nào đúng cho mọi workload**. Tránh để key quan trọng chỉ tồn tại trong cùng một Redis namespace được phép evict tùy ý.

### 7.2. Quan sát expired_keys và evicted_keys

Các lệnh đọc phục vụ chẩn đoán:

~~~redis
INFO stats
INFO memory
TTL catalog:product:v2:tenant:42:id:982
~~~

| Dữ liệu quan sát | Diễn giải |
| --- | --- |
| `expired_keys` trong `INFO stats` | Số key bị xóa bởi cơ chế expiration kể từ khi bộ đếm bắt đầu; thường là bộ đếm tích lũy |
| `evicted_keys` trong `INFO stats` | Số key bị eviction do áp lực bộ nhớ theo chính sách |
| `keyspace_hits` / `keyspace_misses` | Số lượt tra cứu thành công/thất bại theo thống kê Redis; cần đo theo khoảng thời gian |
| `used_memory`, `maxmemory` | Mức Redis đang cấp phát/giới hạn cấu hình, không phải RSS thực tế tuyệt đối |
| `TTL key` trả số dương | Key hiện còn hạn tính bằng giây |
| `TTL key` trả `-1` | Key tồn tại nhưng không có expiration |
| `TTL key` trả `-2` | Key hiện không tồn tại |

**Không thể suy nguyên nhân từ `TTL key = -2`.** Key không tồn tại có thể do expiration, eviction, DEL, restart, chưa được nạp hoặc thay namespace. Cũng **không thể lấy `expired_keys` chia `keyspace_misses` để biết tỷ lệ miss do TTL**: một key chỉ expire một lần nhưng có thể gây hàng nghìn request miss đồng thời; counter expiration có thể được cập nhật sau khi cơ chế dọn dẹp chạy.

Đo **delta theo thời gian** của các bộ đếm và ghép với lưu lượng GET/SET, hit rate, DB QPS, TTL policy, độ lớn value. Chỉ số `used_memory` chịu ảnh hưởng cấu trúc Redis, fragmentation và bộ nhớ phụ trợ; RSS thực có thể vượt giá trị `maxmemory` theo cách vận hành.

## 8. Spring Cache: cấu hình ở provider, không nằm trong @Cacheable

`@Cacheable` giúp Spring quản lý tra cứu và nạp kết quả. Nó không tự chọn TTL, giới hạn kích thước hoặc eviction policy. Những quy tắc này do Caffeine, Redis hay CacheManager tương ứng triển khai.

Ví dụ Spring Cache dùng Caffeine:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(4))
                .recordStats());
        return manager;
    }
}

@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard getCard(String tenantId, long productId) {
        return repository.loadCard(tenantId, productId);
    }
}
~~~

Ví dụ cần dependency/import Spring Cache, Spring Caffeine và DTO/repository tương ứng; các lớp `public` đặt trong file Java riêng. `sync = true` có thể giảm load trùng cùng key khi provider hỗ trợ trong một phạm vi cache; nó **không** tự biến cache Caffeine nhiều JVM thành một lock phân tán. Method phải được gọi qua Spring proxy; self-invocation trong cùng bean thường không kích hoạt caching advice.

Đối với RedisCacheManager, TTL và serialization phải được cấu hình rõ theo từng cache; còn `maxmemory` và eviction policy là **cấu hình vận hành Redis**. Nếu nhiều ứng dụng chia sẻ cùng một Redis instance, chính sách bộ nhớ có thể khiến chúng ảnh hưởng lẫn nhau. TTL trên một Spring cache name không đặt ngân sách RAM riêng cho cache đó.

## 9. Tại sao expiration và eviction đều gây miss nhưng cần cách sửa khác nhau?

Giả sử hit rate giảm từ 90% còn 55%, DB QPS tăng. Hai nguyên nhân đều có thể dẫn đến miss, nhưng giải pháp khác nhau:

| Quan sát | Giả thuyết | Kiểm tra tiếp | Hướng xử lý |
| --- | --- | --- | --- |
| `expired_keys` tăng mạnh; cache chưa đầy; cùng key được gọi lại ngay sau mỗi TTL | TTL quá ngắn so với khoảng giữa các lần đọc | Phân bố thời gian tái sử dụng, tuổi nguồn, yêu cầu độ mới | Cân nhắc tăng TTL **chỉ nếu** nghiệp vụ cho phép, hoặc refresh ahead |
| `evicted_keys` tăng mạnh; `used_memory` gần ngân sách | Dung lượng không đủ cho tập working set | Key cardinality, kích thước value, policy, hit rate theo nhóm | Giảm payload, tăng dung lượng phù hợp, điều chỉnh policy/chọn đối tượng cache |
| Nhiều key hết TTL cùng giây, DB QPS tăng đột biến | Cache stampede do expiration đồng nhịp | Miss burst, loader concurrency, TTL distribution | TTL jitter, single-flight, refresh có kiểm soát |
| Key nóng bị eviction dù TTL dài | Tập key lớn, admission/policy không hợp workload, hoặc value lớn lấn chỗ | Hot key, scan traffic, eviction theo nhóm | Đánh giá admission, tách loại value, policy LFU/LRU và capacity |
| `TTL key = -1` cho nhiều key lẽ ra phải hết hạn | Ghi không gắn TTL hoặc SET mới làm mất TTL | Đường write, serializer, Redis command | Ghi SET kèm EX/PX; kiểm thử mọi đường cập nhật |
| Cache vừa deploy/restart, số miss tăng, expired/evicted không tăng tương ứng | Cold start | Thời điểm restart, memory/cache size, DB load | Warmup chọn lọc và giới hạn tải nguồn |
| Sau cập nhật nguồn, key bị DEL và nạp lại nhiều lần | Invalidation chủ động | Event/commit, log invalidation, version | Đánh giá tần suất ghi và vòng đời cache, không tăng TTL mù quáng |

Thay đổi TTL để “sửa eviction vì thiếu RAM” có thể không có ích, và đôi khi còn làm nhiều key tồn tại lâu hơn nên tăng áp lực. Ngược lại, tăng RAM để “sửa stale data” không giúp bảo đảm độ mới; nhiều giá trị cũ còn được giữ lâu hơn nếu TTL không phù hợp.

## 10. Dung lượng, working set và hiệu quả bộ nhớ

**Working set** là nhóm key được truy cập đủ thường xuyên trong khoảng thời gian có ý nghĩa. Nếu working set lớn hơn khả năng lưu của cache, nhiều lượt đọc sẽ phải nạp lại dù TTL chưa hết. Nếu phần lớn key chỉ được hỏi một lần, tăng dung lượng cũng có thể không nâng hit rate đáng kể.

Một công thức ước lượng sơ bộ:

~~~text
RAM payload ≈ số entry tồn tại × kích thước value trung bình

RAM thực tế ≈ payload + key bytes + metadata + allocator/fragmentation
               + overhead vận hành theo loại cache
~~~

Ví dụ 100.000 value, mỗi value trung bình 10 KiB:

~~~text
100.000 × 10 KiB = 1.024.000.000 byte ≈ 0,954 GiB chỉ tính value
~~~

Con số **chưa tính** kích thước key, overhead Redis, các bản sao, JVM heap object header hoặc băng thông. Nếu payload có p99 lớn gấp nhiều lần trung bình, dùng giá trị trung bình để dự báo giới hạn có thể thiếu an toàn. Cần đo phân bố kích thước và giới hạn value bất thường.

Thiết kế hữu ích thường bắt đầu bằng cách chỉ cache phần dữ liệu thực sự cần dùng: DTO nhỏ thay vì toàn bộ entity ORM; giới hạn page size, chuẩn hóa query key để tránh cardinality giả; không lưu báo cáo rất lớn vào cùng nhóm với hàng nghìn key nhỏ khi chúng làm hỏng hit rate.

### Không mặc nhiên tăng dung lượng để giữ mọi key

Tăng RAM có chi phí và có thể che đi vấn đề cardinality. Nếu 95% truy vấn tìm kiếm chỉ xuất hiện một lần, giữ các kết quả đó trong cache gần như không giảm tải nguồn; chúng còn đẩy những key nóng ra ngoài. Admission policy hoặc chỉ cache các phép tính phụ dùng chung đôi khi hiệu quả hơn nhân đôi RAM.

Ở hệ thống phân tán, mỗi instance Caffeine có working set khác nhau; tổng RAM tiêu thụ là tổng qua các JVM, không chỉ giá trị `maximumSize` của một process. Redis dùng chung qua mạng giảm số bản sao ở L2 nhưng chịu chi phí round trip/serialization và vẫn phải giới hạn số key.

## 11. Expiration hoặc eviction có thể kích hoạt cache stampede

Một key nóng còn trong cache phục vụ 3.000 lượt/giây. Khi hết TTL, 200 request đến gần cùng lúc đều miss; nếu mỗi request tự đi đọc nguồn, DB phải chịu 200 lần nạp trùng. Hiện tượng này là **cache stampede**.

Capacity eviction cũng có thể tạo stampede: một key nóng vừa bị đẩy ra vì thiếu chỗ rồi nhiều request cùng cần nó. Phương pháp xử lý có phần giống nhau nhưng cần xác định đúng nguyên nhân:

- **Single-flight/request coalescing:** chỉ một loader nạp cùng key trong phạm vi điều phối; Caffeine loading API có thể giúp trong một JVM, Redis nhiều instance có thể cần điều phối phân tán hoặc tầng coalescing.
- **TTL jitter:** tránh nhiều **key khác nhau** cùng hết hạn vào đúng một thời điểm, nhưng không ngăn nhiều request miss **cùng một key**.
- **Refresh ahead:** làm mới key thường dùng trước TTL nếu nghiệp vụ và ngân sách nguồn cho phép.
- **Stale-while-revalidate:** tạm dùng bản cũ trong cửa sổ có kiểm soát, **chỉ khi nghiệp vụ cho phép dữ liệu stale**.
- **Admission/capacity hợp lý:** với capacity churn, cần giữ key nóng thay vì cứ eviction rồi nạp lại; tăng TTL không xử lý gốc rễ của vấn đề này.
- **Rate limit, timeout và tải nguồn tối đa:** bảo vệ DB nếu cache lạnh hoặc mất kết nối.

Đừng dùng stale fallback cho quyết định cần trạng thái mới nhất như trừ tiền hoặc thu hồi quyền có hiệu lực ngay. Cache thường có thể mất toàn bộ; nguồn phải có đường phục hồi có kiểm soát thay vì bị dội tải vô hạn.

## 12. Thực hành đo và chẩn đoán

Một kế hoạch thử nghiệm nên tạo **hai điều kiện độc lập** trước khi thử kết hợp:

1. **Chỉ expiration:** dùng dung lượng lớn hơn working set, đặt TTL ngắn, ghi một mục rồi đọc sau TTL. Xác minh miss khi hết hạn, không gán nguyên nhân là thiếu RAM.
2. **Chỉ capacity:** đặt TTL dài, giới hạn size nhỏ, nạp nhiều key khác nhau vượt khả năng lưu. Xác minh một số key miss dù TTL ban đầu còn hạn, và có removal do size/counter evicted.
3. **Cả hai:** đặt TTL và giới hạn dung lượng thực tế, chạy workload đại diện để xem loại nào chiếm ưu thế.
4. **Cold start và sự cố:** restart cache, tạo burst truy cập, đo concurrent loader, DB QPS, p95/p99 và thời gian hệ thống hồi phục.
5. **Cập nhật nguồn:** thử invalidation sau commit; xác minh dữ liệu cũ không tồn tại quá mức cho phép trên mọi tầng cache.

| Chỉ số | Đọc kết quả thế nào? |
| --- | --- |
| Cache hit ratio = hits / (hits + misses) | Cho biết tái sử dụng trên những lượt thực sự tra cache; không chỉ ra nguyên nhân miss |
| Expired removal count/rate | Tăng khi các mục đến hạn và được cơ chế expiry dọn |
| Capacity eviction count/rate | Tăng khi cache loại mục do giới hạn dung lượng |
| Entry count, RAM/heap/RSS, value size p50/p95/p99 | Kiểm tra sức chứa và overhead |
| DB/source QPS, CPU, connection pool, p95/p99 request | Chứng minh cache có giảm tải hoặc làm hệ thống dễ quá tải khi miss |
| Stale age và invalidation lag | Kiểm tra tính đúng đắn của dữ liệu, không chỉ tỷ lệ hit |
| Concurrent loads per key, miss bursts | Phát hiện stampede sau TTL hoặc eviction |

Các bộ đếm thường tích lũy: phân tích **sai khác theo khoảng thời gian** và đối chiếu với traffic thay vì so sánh số tuyệt đối của hai instance có uptime khác nhau. Một lần expiration hay eviction là một sự kiện theo **key**, còn nhiều request có thể cùng miss key đó; không suy ra mọi miss là một sự kiện hết hạn riêng.

### Bài toán mô phỏng

Trong một phút, ứng dụng tra cache 10.000 lần và có 8.000 hit, 2.000 miss. Hit rate là **80%**. Redis ghi nhận 120 key expired và 450 key evicted trong cùng khoảng.

**Không thể nói 120 trong 2.000 miss do TTL và 450 trong 2.000 miss do thiếu RAM.** Một expired key có thể gây hàng trăm miss; một evicted key có thể không bao giờ được đọc lại; một số miss đến từ key mới. Cần bổ sung request tracing theo nhóm, removal cause, thử nghiệm có kiểm soát và phân bố key để quy nguyên nhân một cách có căn cứ.

## 13. Bốn tình huống luyện quyết định

### Tình huống A — TTL còn 9 phút nhưng key biến mất

Cache Redis có TTL 10 phút; vừa ghi một value một phút trước. Redis `maxmemory` gần đầy, policy `allkeys-lru`; key đột nhiên không còn.

**Phân tích:** Hoàn toàn có thể là capacity eviction, vì TTL là thời gian sống **tối đa**, không phải quyền được giữ đủ 10 phút. Kiểm tra delta `evicted_keys`, bộ nhớ và access pattern. Nếu capacity churn thường xuyên, cân nhắc giảm value/cardinality, thay đổi eviction policy theo workload hoặc tăng dung lượng có căn cứ.

### Tình huống B — Hit rate cao nhưng dữ liệu vẫn quá cũ

Ứng dụng dùng Caffeine expire-after-access 30 phút cho giá tham khảo. Một sản phẩm được đọc mỗi giây, nên key liên tục được gia hạn dù nguồn đã đổi.

**Phân tích:** Độ cũ có thể kéo dài quá lâu. Nếu nghiệp vụ cần giới hạn tuổi kể từ lần nạp, cân nhắc expire-after-write, invalidation theo cập nhật hoặc versioned key. Không dùng hit rate như bằng chứng tính đúng đắn.

### Tình huống C — RAM còn trống nhưng key hết hạn

Redis dùng chỉ 30% ngân sách RAM, nhưng key tạo từ 5 phút trước có TTL 60 giây. Khi đọc lại, hệ thống miss.

**Phân tích:** Expiration vẫn diễn ra dù chưa có sức ép memory; tăng `maxmemory` không giúp key sống qua TTL. Đánh giá TTL theo mức độ mới cho phép, tỷ lệ tái sử dụng và khả năng refresh.

### Tình huống D — Cache vừa tăng dung lượng nhưng DB vẫn bị quá tải

Nhóm nhân đôi RAM Redis nhưng mọi key đều có TTL đúng 60 giây và được warmup đồng loạt. Mỗi phút DB lại nhận một đợt truy vấn tăng đột biến.

**Phân tích:** Vấn đề chính có thể là hết hạn cùng nhịp và stampede, không phải thiếu capacity. Thử TTL jitter, refresh ahead, single-flight/distributed coordination và giới hạn loader. Đo lại số request nguồn, không chỉ lượng RAM còn trống.

## 14. Checklist trước khi đưa cache vào vận hành

- [ ] Đã phân biệt expiration, capacity eviction, explicit invalidation, replacement và cold start.
- [ ] TTL xuất phát từ **hợp đồng độ mới**; không kỳ vọng TTL giữ key tồn tại đến đủ thời gian.
- [ ] Đã quyết định expire-after-write hay expire-after-access theo ngữ nghĩa nghiệp vụ.
- [ ] Đã tính working set, key cardinality, phân bố kích thước value và giới hạn dung lượng.
- [ ] Đã chọn eviction policy dựa trên truy cập thực tế thay vì mặc định “LRU luôn tốt nhất”.
- [ ] Đã bảo đảm mọi đường ghi Redis cần TTL đều gắn TTL đúng cách, không vô tình làm mất expiration.
- [ ] Đã đo riêng expired và capacity eviction; không suy nguyên nhân chỉ từ cache miss.
- [ ] Đã theo dõi hit rate, RAM, p95/p99, DB QPS và độ mới/tuổi bản cache.
- [ ] Đã dự phòng cold start, stampede sau expiration/eviction và fallback giới hạn tải.
- [ ] Đã thiết kế invalidation khi nguồn đổi, xử lý phân tán Caffeine/Redis và nguồn có thẩm quyền khi giao dịch.
- [ ] Đã thử nghiệm TTL, capacity và sự cố **độc lập rồi kết hợp** trước khi tinh chỉnh cấu hình.

**Ghi nhớ:** **Expiration trả lời “bản cache còn được phép dùng đến lúc nào?”, còn capacity eviction trả lời “cache nên giữ bản nào khi không đủ chỗ?”**. Cả hai làm phát sinh miss, nhưng chúng không thay thế nhau và không đảm bảo tính đúng đắn của dữ liệu nguồn. Thiết kế tốt cần TTL phù hợp, ngân sách bộ nhớ thực tế, eviction theo access pattern và số đo để chứng minh vừa giảm độ trễ, vừa bảo vệ nguồn khi cache thay đổi hoặc biến mất.
