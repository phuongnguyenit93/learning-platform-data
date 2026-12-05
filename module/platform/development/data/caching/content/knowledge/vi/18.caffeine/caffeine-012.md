# Đánh giá lựa chọn cấu hình theo đặc tính dữ liệu

> **Module:** DATA_CACHING · **Chương:** Caffeine
>
> Caffeine giúp xây cache tốc độ cao trong JVM, nhưng **không tồn tại một cấu hình TTL, dung lượng và refresh tối ưu cho mọi dữ liệu**. Một cache danh mục ít thay đổi, cache tồn kho cập nhật liên tục, kết quả phân tích tốn CPU và cache không tìm thấy đều có cách sử dụng khác nhau. Bài này xây dựng phương pháp đánh giá trước khi chọn `maximumSize`, `maximumWeight`, `expireAfterWrite`, `expireAfterAccess`, `refreshAfterWrite`, loader đồng bộ/bất đồng bộ và các chính sách khác. Mục tiêu của DATA_CACHING vẫn là **giảm độ trễ và tải nguồn mà kiểm soát tính đúng đắn, độ mới, dung lượng và khả năng vận hành**.

## 1. Mục tiêu học tập và câu hỏi trung tâm

Sau bài học, bạn có thể:

1. Mô tả workload cache bằng **read/write ratio, tập key hoạt động, phân bố độ nóng, kích thước value, chi phí miss, yêu cầu độ mới và mô hình lỗi nguồn**.
2. Phân biệt giới hạn **dung lượng** (`maximumSize` / `maximumWeight`), **thời gian tồn tại** (`expireAfterWrite` / `expireAfterAccess` / custom expiry), và **refresh** (`refreshAfterWrite`).
3. Chọn `Cache`, `LoadingCache` hoặc `AsyncLoadingCache` dựa trên đường nạp và khả năng chịu chờ của request.
4. Nhận diện vì sao TTL ngắn không tự bảo đảm consistency; TTL dài không tự bảo đảm hit rate; cache hit cao không tự chứng minh hệ thống tốt.
5. Đánh giá negative caching, key phân vùng tenant, tính bất biến của value và các lựa chọn weak/soft references theo yêu cầu thực tế.
6. Lập các **phương án cấu hình có thể kiểm chứng**, đo hiệu quả dưới tải đại diện, kiểm thử concurrency/failure và chọn theo SLO.
7. Biết lúc nào **không nên cache bằng Caffeine**, lúc nào cần Redis L2 hoặc kiểm tra trực tiếp tại nguồn có thẩm quyền.

Điểm xuất phát: trước khi viết builder, cần trả lời **đang lưu kết quả gì, thay đổi nhanh đến đâu, xuất hiện lại thường xuyên không, tốn bao nhiêu RAM và việc trả bản cũ có gây hại không?**

## 2. Caffeine là cache nội bộ JVM, không phải kho dữ liệu có thẩm quyền

Một kiến trúc điển hình:

~~~mermaid
flowchart TD
    A["Request"] --> B["Auth + key chuẩn hóa"]
    B --> C["Caffeine L1 trong JVM"]
    C -->|"Hit còn hợp lệ"| D["Trả dữ liệu"]
    C -->|"Miss / expired / evicted"| E["Redis L2 nếu được thiết kế"]
    E -->|"L2 hit hợp lệ"| F["Populate L1"]
    E -->|"L2 miss"| G["DB / API nguồn"]
    G --> H["Có thể cache? Quyền, revision, TTL"]
    H --> I["Lưu value vào L1/L2 theo policy"]
    F --> D
    I --> D
~~~

Một `Cache<K,V>` Caffeine là bản sao trong heap của **một process**. 20 pod là 20 vùng cache độc lập; restart JVM sẽ làm cache local lạnh. `invalidate(key)` ở pod A không tự làm pod B xóa key tương ứng. Cache value không tự trở nên đúng sau khi nguồn commit.

**Bốn nhóm quyết định khác nhau:**

| Câu hỏi | Nhóm cấu hình/thiết kế |
| --- | --- |
| Được giữ tối đa bao nhiêu? | `maximumSize`, `maximumWeight`, admission/eviction, memory budget |
| Value được coi là còn hợp lệ bao lâu? | `expireAfterWrite`, `expireAfterAccess`, custom `Expiry`, nguồn revision |
| Khi sắp cũ thì nạp lại thế nào? | `LoadingCache`, `AsyncLoadingCache`, `refreshAfterWrite`, timeout, source concurrency |
| Khi nguồn thay đổi hoặc có lỗi thì sao? | Invalidation sau commit, version/epoch, negative cache, fallback, SLO freshness |

Builder không thể tự trả lời những câu hỏi nghiệp vụ: ai được phép xem value, nguồn nào có thẩm quyền, một giá trị cũ có an toàn hay không, và cách cập nhật đồng thời với DB.

## 3. Thu thập đặc tính dữ liệu trước khi chọn tham số

Một phiếu đo ban đầu nên có ít nhất:

| Thuộc tính | Câu hỏi thực tế | Ảnh hưởng tới cấu hình |
| --- | --- | --- |
| **Số lần đọc/ghi** | 10.000 GET/s nhưng chỉ 10 update/s, hay ghi nhiều hơn đọc? | Cache có cơ hội tái sử dụng không; invalidation thường xuyên đến mức nào? |
| **Độ nóng và phân bố key** | Top 1% key chiếm 80% đọc, hay hầu hết key chỉ xuất hiện một lần? | Capacity, admission và hiệu quả của Caffeine |
| **Working set** | Bao nhiêu key được dùng lại trong cửa sổ 30 s/5 phút? | Ước lượng số entry nên giữ thay vì lấy tổng số row trong DB |
| **Kích thước value** | DTO 500 B, 5 KB hay blob 2 MB? Phân bố p99? | `maximumSize` hay `maximumWeight`; GC và heap |
| **Chi phí miss** | DB lookup 3 ms, remote API 300 ms, tính toán CPU 2 s? | Loading/refresh/single-flight và source timeout |
| **Tần suất thay đổi** | Dữ liệu bất biến, đổi mỗi phút, hay biến đổi liên tục? | TTL, invalidation và revision guard |
| **Freshness contract** | Cho stale 30 giây hay phải thấy ghi ngay? | Có nên cache; dùng source-only cho quyết định mạnh |
| **NotFound/permission** | ID âm lặp nhiều? Kết quả có khác theo tenant/principal? | Negative TTL, key scope, authorization |
| **Scale-out** | Một JVM hay vài chục pod, burst sau deploy? | Nhân bản RAM, cache cold, Redis L2, đồng bộ invalidation |
| **Độ tin cậy nguồn** | Nguồn thường timeout, giới hạn QPS hoặc read replica lag? | Retry budget, bounded loader, fallback, stale policy |

### 3.1. Đo mẫu truy cập thay vì đoán

Ví dụ hệ thống có 2 triệu sản phẩm nhưng mỗi 10 phút chỉ **12.000 key** được hỏi; trong đó 500 key rất nóng. Cấu hình `maximumSize(2_000_000)` chỉ vì bảng DB có 2 triệu row thường lãng phí. Một cache cỡ vài nghìn đến vài chục nghìn entry có thể đủ cho working set, nhưng phải thử nghiệm vì số key hoạt động, chuỗi truy cập và giá trị lớn/nhỏ không đồng đều.

Ngược lại, nếu 80% key chỉ được đọc một lần, giữ tất cả entry với TTL dài có thể làm **cache pollution**: nhiều entry ít có khả năng tái sử dụng chiếm RAM và đẩy key nóng ra ngoài. Caffeine có cơ chế admission/eviction theo thông tin truy cập, nhưng vẫn cần cấu hình capacity và quan sát workload thực.

### 3.2. Định nghĩa độ mới theo nghiệp vụ

Một bản mô tả sản phẩm có thể cho phép stale 60 giây. Số dư tài khoản hoặc quyền truy cập vừa thu hồi có thể **không** chấp nhận quyết định từ bản cache cũ. Với dữ liệu cần đọc ngay sau ghi, có thể phải dùng minimum revision token, invalidate phiên bản theo commit hoặc đọc primary; **TTL 1 giây cũng không tạo giao dịch nguyên tử giữa DB và cache**.

Đừng sử dụng cùng `expireAfterWrite(5 phút)` cho danh mục, chính sách quyền, tồn kho và giá cuối của thanh toán chỉ vì chúng đều là DTO Java.

## 4. Trước hết: khi nào không nên cache?

Cache chỉ có ích khi giảm chi phí đủ lớn so với RAM, maintenance, invalidation và rủi ro stale.

- **Không hoặc rất ít tái sử dụng**: kết quả chứa nonce hoặc request ID duy nhất, mỗi key chỉ xuất hiện một lần.
- **Giá trị quá lớn**: một vài blob ảnh/video có thể làm heap và GC chịu tải; CDN/object storage thường phù hợp hơn.
- **Dữ liệu thay đổi gần như mỗi lần đọc**: cache liên tục miss/evict/invalidate, gây chi phí lớn mà ít hit.
- **Quyết định cần tính đúng tại commit**: giá thanh toán, giữ tồn kho, hạn mức, quyền cấp phép; dùng kiểm tra/conditional update tại nguồn, có thể cache chỉ để hiển thị.
- **Khóa không có scope rõ**: không cache dữ liệu đa tenant hoặc theo quyền trước khi định nghĩa key và authorization; rò dữ liệu không được đổi lấy hit rate.
- **Nguồn vốn đã rất rẻ**: nếu lookup rẻ và working set khổng lồ, cache có thể làm chi phí/độ phức tạp tăng hơn lợi ích.

Khi không cache, bạn vẫn cần tối ưu truy vấn và giới hạn tải nguồn. “Không cache được” không có nghĩa được phép gọi DB vô hạn mỗi request.

## 5. Chọn chính sách dung lượng: maximumSize hay maximumWeight?

### 5.1. maximumSize: số entry phù hợp khi payload tương đối đồng đều

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductCard> cards = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();
~~~

`maximumSize(20_000)` là số lượng entry theo chính sách eviction của Caffeine, **không phải byte**. Việc bảo trì/thu hồi có thể diễn ra khi truy cập hoặc maintenance, nên `estimatedSize()` không nhất thiết là số value còn hiệu lực tại một thời điểm chính xác.

Đây là lựa chọn dễ bắt đầu khi key/value nhỏ, có kích thước không quá chênh lệch: thẻ sản phẩm, mã chuyển đổi ít field, DTO danh mục.

### 5.2. maximumWeight: kiểm soát theo chi phí lưu giữ logic

~~~java
Cache<ProductKey, ProductCard> weighted = Caffeine.newBuilder()
        .maximumWeight(2_000_000)
        .weigher((ProductKey k, ProductCard v) ->
                Math.max(1, v.title().length()))
        .build();
~~~

Ví dụ này định nghĩa “weight” là **số ký tự của title**, không phải số byte trong heap; `maximumWeight(2_000_000)` vì vậy không đồng nghĩa 2 MB RAM. Một weigher trong thực tế có thể ước tính bytes của serialized value hoặc số phần tử nội bộ, nhưng cần cân nhắc key, object header, references, JVM layout và giá tính weight.

**Chọn thế nào?**

| Đặc tính | Hướng lựa chọn | Vì sao |
| --- | --- | --- |
| Các DTO gần bằng nhau về size | `maximumSize` | Dễ cấu hình và kiểm thử |
| Giá trị có chênh lệch 100 lần về size | `maximumWeight` + weigher | Một value quá lớn không được tính tương đương một value nhỏ |
| Value có object graph không rõ RAM | Đo heap và chọn approximation cẩn thận | “1 entry” có thể chứa rất nhiều object |
| Cache chỉ vài trăm entry | `maximumSize` thường đủ | Đừng phức tạp hóa chưa cần |
| Dữ liệu blob lớn, hàng MB/value | Cân nhắc không giữ trong JVM | GC, heap amplification theo pod và eviction đột biến |

Một `weigher` thường được tính lúc tạo/cập nhật entry, **không tự phản ánh mọi thay đổi sâu bên trong mutable value**. Để weight/freshness ổn định, ưu tiên value bất biến.

### 5.3. Caffeine không phải LRU đơn giản

Caffeine sử dụng chính sách quản lý/admission tối ưu cho hiệu quả cache, thường được mô tả bằng các biến thể **Window TinyLFU**, chứ không nên giả định nó là một `LinkedHashMap` LRU chính xác. Không dự đoán rằng “key ít được dùng nhất một cách tuyệt đối chắc chắn bị đuổi tiếp theo”. Hãy đánh giá **hit rate và eviction dưới trace truy cập thực** thay vì suy đoán nạn nhân từng key.

## 6. Ước tính budget heap và sự nhân bản theo pod

Một công thức thô để đặt giả thuyết ban đầu:

\[
M_{\text{cache/JVM}}\approx N_{\text{entry}}\times
(\overline{M}_{\text{key}}+\overline{M}_{\text{value}}+
\overline{M}_{\text{metadata}})
\]

Ví dụ giả định 20.000 entry, mỗi entry tốn trung bình 2 KB bao gồm key/value/overhead ước lượng:

~~~text
20.000 × 2 KB = khoảng 40 MB mỗi JVM (theo đơn vị ước lượng)
20 pods × 40 MB = khoảng 800 MB tổng cache giữ trên toàn cụm
~~~

Đây **không phải phép đo heap chính xác**. GC, object alignment, string encoding, object graph, references, tạm thời đồng tồn tại key cũ/mới, class metadata và JVM overhead làm số thực tế khác. Cần đo live heap, allocation rate, GC pause và `OutOfMemoryError` risk bằng workload đại diện.

Đừng cấp hết heap cho cache: request buffers, DB clients, thread stacks, transient allocations, GC headroom và framework cũng cần dung lượng. Khi Caffeine L1 hiện diện trên nhiều pod, cache hot giống nhau bị **nhân bản**, dù Redis L2 giữ một bản chung.

## 7. Chọn chính sách thời gian: expireAfterWrite hay expireAfterAccess?

### 7.1. expireAfterWrite: khi tuổi của bản sao phải có giới hạn

~~~java
Cache<ProductKey, ProductCard> cards = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build();
~~~

`expireAfterWrite` tính thời gian hết hạn từ lúc tạo/cập nhật entry trong cache, **không reset chỉ vì đọc**. Một key rất nóng vẫn hết hạn theo chính sách, sau đó request tiếp theo miss và phải nạp lại.

Ưu điểm: có giới hạn rõ cho **tuổi tính từ lần ghi cache** khi value không bị ghi lại; dễ giải thích và kiểm thử. Nhược điểm: các entry nạp cùng thời điểm có thể hết TTL đồng loạt, tạo cache miss burst. Hơn nữa, nếu source loader đọc replica trễ hoặc cứ nạp lại snapshot cũ, “ghi cache mới” vẫn không đồng nghĩa **dữ liệu nghiệp vụ mới**.

### 7.2. expireAfterAccess: loại entry không còn được dùng

~~~java
Cache<ProductKey, ProductCard> recentlyUsed = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterAccess(Duration.ofMinutes(10))
        .build();
~~~

`expireAfterAccess` hữu ích khi muốn giữ working set nóng mà loại key không được dùng nữa. Ví dụ cache bộ dữ liệu immutable theo ID hoặc template đã được version hóa rõ: key hot được truy cập thường xuyên nên có thể ở lại dài.

**Rủi ro lớn:** nếu value thay đổi ở nguồn nhưng ứng dụng chỉ dùng `expireAfterAccess` và không invalidation, một key được gọi mỗi giây có thể tiếp tục giữ **bản cũ rất lâu**. Vì vậy `expireAfterAccess` **không phải** lựa chọn chính để giới hạn độ cũ nghiệp vụ của dữ liệu mutable.

### 7.3. Có thể kết hợp cả hai

~~~java
Cache<ProductKey, ProductCard> bounded = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterAccess(Duration.ofMinutes(10))
        .expireAfterWrite(Duration.ofSeconds(60))
        .build();
~~~

Entry có thể hết hạn vì **một trong các ràng buộc**: quá lâu từ lần ghi hoặc không được dùng trong một thời gian. Kết hợp thích hợp khi muốn giới hạn hard age theo lần ghi **và** loại entry lạnh sớm hơn.

| Dữ liệu | Gợi ý ban đầu | Điều kiện để an toàn |
| --- | --- | --- |
| Metadata sản phẩm đổi vài lần/ngày | `expireAfterWrite` vài chục giây/phút theo stale budget | Invalidation sau commit và quan sát revision |
| Bảng mã quốc gia phiên bản bất biến | `expireAfterAccess` hoặc TTL dài, capacity bound | Version/key không bị đổi nội dung ngầm |
| Session/permission | Không dùng cache cũ làm quyết định mạnh; nếu cache thì TTL/invalidation chặt | Revocation có hiệu lực theo hợp đồng |
| Search result theo tham số | TTL ngắn + size/admission | Key cardinality và index lag được kiểm soát |
| Báo cáo tốn CPU và chỉ đổi theo version | Cache theo version/epoch, có thể TTL dài | Hàm deterministic theo toàn bộ input/version |

**Các số giây/phút là ví dụ thiết kế, không phải default khuyến nghị**. Chọn chúng bằng yêu cầu nghiệp vụ và dữ liệu đo được.

### 7.4. Hết hạn logic khác với giải phóng vật lý

Khi TTL qua ngưỡng, cache không được phục vụ entry hết hạn theo policy, nhưng đối tượng có thể còn trong cấu trúc nội bộ cho đến hoạt động maintenance. `estimatedSize()` có thể tạm bao gồm entry đã quá hạn; GC cũng chỉ thu hồi khi không còn reference. Dùng `cache.cleanUp()` trong test để kích hoạt maintenance khi cần, **không nên gọi sau mỗi request** trong production.

## 8. Refresh khác expiry: chọn theo chi phí miss và hợp đồng stale

`refreshAfterWrite` không có nghĩa một timer tự chạy reload đúng sau N giây bất kể có request hay không. Khi dùng với `LoadingCache` có loader phù hợp, entry đủ tuổi refresh sẽ **đủ điều kiện làm mới khi có truy cập**; việc reload có thể xảy ra bất đồng bộ và request có thể tiếp tục nhận value cũ trong lúc refresh.

~~~java
import com.github.benmanes.caffeine.cache.LoadingCache;

LoadingCache<ProductKey, ProductCard> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(30))
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build(key -> repository.loadFromPrimary(key));
~~~

Ví dụ chỉ hợp lý nếu repository trả kết quả hợp lệ và xử lý NotFound/error đúng chính sách. Không được mặc định sau 30 giây request đầu tiên **chắc chắn** có dữ liệu mới; nếu refresh đang chạy hoặc lỗi, bản cũ có thể còn được dùng **trong giới hạn expiry**. Nếu loader không có timeout, khả năng chịu tải vẫn bị ảnh hưởng.

### 8.1. Khi nào dùng refreshAfterWrite?

- Key **hot**, ít thay đổi, source tương đối ổn định nhưng nạp lại mất nhiều thời gian.
- Hợp đồng hiển thị cho phép phục vụ bản cũ ngắn hạn trong khi đang refresh.
- Muốn tránh nhiều request đồng loạt phải chờ source khi entry chạm mốc cần làm mới.

Không coi refresh là phương thức đạt strong consistency cho số dư, quyền bị thu hồi hoặc giá giao dịch. Một refresh chưa hoàn thành có thể tiếp tục trả bản cũ; cần đường đọc nguồn có thẩm quyền khi nghiệp vụ đòi dữ liệu mới.

### 8.2. Hai mốc thời gian phải được thiết kế cùng nhau

~~~text
refreshAfterWrite = 30 giây:
  entry đủ tuổi để thử refresh khi có truy cập.

expireAfterWrite  = 180 giây:
  entry quá hạn để phục vụ theo expiry policy nếu chưa được làm mới.

Không có truy cập trong khoảng dài:
  refresh không tự luôn xảy ra; entry có thể expire.
~~~

Khi một lần refresh thành công cập nhật entry, tuổi expiry được tính theo lần ghi mới. Nhưng nếu loader đọc snapshot cũ từ replica lag, “tuổi cache mới” vẫn không bằng “tuổi dữ liệu tại nguồn”.

### 8.3. Refresh lỗi và tính sẵn sàng

Thiết kế phải xem xét timeout ở nguồn, retry budget, nguồn down kéo dài, lượng refresh đồng thời trên nhiều key và số thread/executor. Caffeine có xử lý lỗi refresh theo cơ chế loading/refresh, nhưng ứng dụng **không được bỏ giám sát** hoặc giả định stale được phép vô hạn.

| Tình huống | Câu hỏi cần trả lời |
| --- | --- |
| Refresh bị timeout | Có vẫn được trả value cũ không, trong bao lâu? |
| Source báo NotFound | Có được xóa Found cũ ngay? Negative TTL? |
| Refresh đọc replica rev 7 trong khi L1 rev 8 | Có ngăn regression không? |
| 100 hot keys tới mốc refresh cùng lúc | Tổng concurrent source loads có được giới hạn không? |
| L1 có nhiều pod | Mỗi pod tự refresh cùng key; DB chịu nổi không? |

**Lưu ý về error semantics:** “Refresh thất bại” không giống “nguồn xác nhận đối tượng đã xóa”. Không chuyển mọi exception thành `null` rồi ghi NotFound. Nếu DELETE/permission cần phản ứng nhanh, dùng invalidation/versioned key hoặc kiểm tra nguồn phù hợp.

## 9. TTL khác nhau theo loại value: custom Expiry hay hai cache riêng

Cùng một API có thể trả `Found` hoặc `NotFound`. Thường nên giữ bản dương lâu hơn bản âm:

~~~text
ProductCard tồn tại, ít đổi: positive TTL ví dụ 120 giây
ID hợp lệ nhưng không có: negative TTL ví dụ 10 giây
Source 500/timeout: không cache là NotFound
~~~

Các lựa chọn:

1. **Hai cache riêng**: `positiveCards` dùng TTL dài và `negativeCards` TTL ngắn; phải tránh tình huống cả hai entry trái ngược cùng được coi hợp lệ sau CREATE/DELETE. Có thể gắn revision/epoch để giảm stale repopulation.
2. **Một cache typed result** như `Found(value) | Missing` và custom expiry theo value; hợp khi muốn một key chỉ có một outcome tại một thời điểm.
3. **Không cache kết quả âm** khi NotFound ít lặp, quyền/visibility quá nhạy hoặc invalidation khó chứng minh đúng.

Caffeine hỗ trợ `expireAfter(Expiry)` cho chính sách theo entry. Pseudocode ngữ nghĩa:

~~~java
// Ý tưởng policy, không phải một class Expiry hoàn chỉnh:
long ttlFor(LookupResult result) {
    if (result instanceof LookupResult.Missing) {
        return Duration.ofSeconds(10).toNanos();
    }
    return Duration.ofMinutes(2).toNanos();
}

// expireAfterCreate: trả TTL theo value.
// expireAfterUpdate: quyết định TTL cho value mới.
// expireAfterRead: giữ lại thời hạn hiện tại nếu không muốn gia hạn.
~~~

Khi triển khai `Expiry` thật, phải kiểm tra contract của `expireAfterCreate`, `expireAfterUpdate` và `expireAfterRead`, đơn vị **nanosecond**, hành vi khi update và giới hạn TTL hợp lệ; test bằng fake ticker. Pseudocode chỉ mô tả policy, tránh để người học tưởng Caffeine tự nhận diện một hàm `ttlFor`.

**Bẫy consistency:** Một Missing từ read replica chưa theo kịp không phải authoritative NotFound. Đường read-after-create có thể cần bypass negative cache hoặc minimum revision token; chỉ giảm TTL âm không bảo đảm nhìn thấy object ngay sau commit.

## 10. Chọn loader đồng bộ, bất đồng bộ hay manual cache

| Kiểu | Ví dụ API | Phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Manual Cache** | `Cache.getIfPresent`; `Cache.get(key, fn)` | Cache-aside tùy chỉnh, có thể gọi Redis L2 | Ứng dụng quản lý loader/fallback |
| **LoadingCache** | `build(loader)`; `get(key)` | Quy tắc nạp cố định cho mọi key | Loader đồng bộ có thể block request khi miss |
| **AsyncLoadingCache** | `buildAsync(loader)`; `get(key)` trả future | I/O nhiều, request async, không muốn block caller | Quản lý executor, future, timeout, cancellation và nguồn |
| **AsyncCache** | `get(key, asyncMappingFunction)` | Nạp theo luồng async do service cung cấp | Không tự làm DB non-blocking nếu mapping thực chất block |

### 10.1. Manual get khi dùng thêm Redis L2

~~~java
Cache<ProductKey, ProductCard> l1 =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build();

ProductCard result = l1.get(key, k -> {
    // Pseudocode: l2.get(k) đã kiểm tra scope/revision/TTL.
    ProductCard fromL2 = l2.get(k);
    if (fromL2 != null) return fromL2;
    ProductCard fromPrimary = repository.loadFromPrimary(k);
    l2.putWithTtl(k, fromPrimary);
    return fromPrimary;
});
~~~

Ở đây `l2` và `repository` là dependency giả định, không phải API Caffeine. `Cache.get(k, loader)` có thể coalesce miss cùng key trong JVM, nhưng không tự làm bản đọc Redis hợp lệ với DB. Nếu L2 có replica lag, Caffeine có thể nạp snapshot cũ rồi giữ TTL mới.

### 10.2. AsyncLoadingCache: khi nhiều request chờ I/O

~~~java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

AsyncLoadingCache<ProductKey, ProductCard> async =
        Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .buildAsync((ProductKey k, Executor executor) ->
                        CompletableFuture.supplyAsync(
                                () -> repository.loadFromPrimary(k),
                                executor));

CompletableFuture<ProductCard> future = async.get(key);
// Caller dùng future theo request lifecycle; không join mù quáng.
~~~

`buildAsync` giúp chia sẻ future khi cùng key đang được nạp trong một cache; ví dụ **vẫn gọi repository đồng bộ trên executor**. Nó không biến JDBC query thành non-blocking I/O. Nếu executor không giới hạn, rất nhiều key khác nhau có thể dội tải DB. Trong production cần cấu hình executor/bulkhead, query timeout, số task chờ, release resources và truyền lỗi. Không dựa vào `CompletableFuture.cancel(true)` để chắc chắn dừng DB query đã gửi.

### 10.3. Chọn theo workload

- **Nạp nhanh, ít miss**: manual `Cache.get(key, loader)` hoặc `LoadingCache` thường đủ.
- **Hot key miss đồng thời**: ưu tiên API coalescing theo key, test số source loads thật.
- **Nạp I/O chậm, ứng dụng async/reactive**: cân nhắc `AsyncLoadingCache` nhưng kiểm tra loader/executor thực sự phù hợp.
- **Cần đi L1 → Redis L2 → DB**: viết orchestration rõ ràng với revision/fallback; không chỉ gọi một `get` đơn giản.
- **Cần snapshot giao dịch đa key**: kiểu loader không giải quyết được; cần cơ chế nguồn.

## 11. Cấu hình mẫu cho cache danh mục có giá trị nhỏ, đọc nhiều

Một ví dụ đầy đủ hơn: thẻ sản phẩm có title ngắn, ít thay đổi, hàng nghìn request/giây, được phép stale tối đa một khoảng ngắn trong UI. Đặt giả định **công bố trước**: cần bảo vệ tenant/locale, nguồn là DB primary, invalidation sau commit và có giới hạn source QPS. Cấu hình sau là **điểm bắt đầu để benchmark**, không phải giá trị tối ưu mặc định.

~~~java
// ProductKey.java
public record ProductKey(
        long tenantId,
        long productId,
        String locale
) {}
~~~

~~~java
// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        String locale,
        long dataRevision,
        String title
) {}
~~~

~~~java
// ProductCardRepository.java
import java.util.Optional;

public interface ProductCardRepository {
    // empty: chỉ khi nguồn có thẩm quyền xác nhận NotFound.
    // DB timeout/500 phải throw, không được biến thành empty.
    Optional<ProductCard> findFromPrimary(ProductKey key);
}
~~~

~~~java
// CatalogCardCache.java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;
import java.util.Optional;

public final class CatalogCardCache {
    private final ProductCardRepository repository;
    private final Cache<ProductKey, ProductCard> cards;

    public CatalogCardCache(ProductCardRepository repository) {
        this.repository = repository;
        this.cards = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats()
                .build();
    }

    public Optional<ProductCard> get(ProductKey key) {
        validate(key);
        // Authorization phải chạy trước lời gọi này.
        // Cache.get phối hợp tải cùng key trong JVM.
        ProductCard value = cards.get(key, k ->
                repository.findFromPrimary(k)
                        .map(found -> {
                            verifyIdentity(k, found);
                            return found;
                        })
                        .orElse(null));
        return Optional.ofNullable(value);
    }

    public void putVerified(ProductKey key, ProductCard card) {
        validate(key);
        verifyIdentity(key, card);
        cards.put(key, card);
    }

    public void invalidateAfterCommit(ProductKey key) {
        cards.invalidate(key); // Chỉ trong cache instance này.
    }

    public CacheStats stats() {
        return cards.stats();
    }

    private static void validate(ProductKey key) {
        if (key == null
                || key.tenantId() <= 0
                || key.productId() <= 0
                || key.locale() == null
                || key.locale().isBlank()) {
            throw new IllegalArgumentException("Invalid ProductKey");
        }
    }

    private static void verifyIdentity(
            ProductKey key, ProductCard value) {
        if (value.tenantId() != key.tenantId()
                || value.productId() != key.productId()
                || !key.locale().equals(value.locale())) {
            throw new IllegalStateException("Source/cache scope mismatch");
        }
    }
}
~~~

### 11.1. Giải thích các quyết định cấu hình

| Quyết định | Vì sao tạm chọn | Khi nào phải xét lại |
| --- | --- | --- |
| `maximumSize(20_000)` | Working set giả định là hàng chục nghìn DTO nhỏ | Khi có key cardinality khác, eviction tăng, heap không đủ |
| `expireAfterWrite(45s)` | UI chấp nhận stale ngắn; cần cận tuổi theo lần ghi | Nếu source thay đổi nhanh, outbox chậm hoặc DB QPS tăng đỉnh |
| `Cache.get(key, loader)` | Giảm tải trùng khi hot key cùng miss trong một JVM | Khi source I/O chậm, nhiều pod, cần async/timeout/bulkhead |
| `recordStats()` | Cần so sánh hit/miss/load/eviction | Khi cần thêm request-level metrics và đo nguồn riêng |
| Không negative-cache trong ví dụ | Chưa xác định chi phí NotFound/tỷ lệ lặp | Nếu miss âm lặp nhiều, bổ sung typed Missing TTL ngắn |
| Không refresh trong ví dụ | Ưu tiên cơ chế đơn giản, baseline đo được | Nếu tải nguồn tăng khi expire và stale trong lúc refresh được phép |

**Giới hạn học thuật:** `get` có thể trả một snapshot đã cũ trước khi writer kịp invalidate. Một reader nạp revision 7 có thể hoàn tất sau writer commit revision 8, rồi ghi lại revision 7 dù `invalidateAfterCommit` đã chạy. Muốn không cho value cũ được công bố trái hợp đồng cần revision fence/versioned key hoặc nguồn kiểm tra mạnh hơn. `Cache.get` chỉ gộp công việc cùng key, không tự tạo giao dịch DB–cache.

### 11.2. Tùy biến theo kích thước thay vì chép nguyên mẫu

Nếu title chỉ 50 ký tự nhưng một số DTO chứa hàng nghìn tag hoặc ảnh nhúng, `maximumSize` không còn phản ánh memory đều nhau. Đánh giá `maximumWeight` và tách blob khỏi DTO. Nếu chỉ 300 hot keys, `maximumSize(20_000)` có thể lớn hơn nhu cầu; giảm capacity để dành heap cho request/GC. Nếu cache hit thấp, đừng tăng TTL mà chưa biết **key có được đọc lại không**.

## 12. Đặc tính key và value ảnh hưởng hiệu quả cache

### 12.1. Key phải biểu diễn danh tính ngữ nghĩa

~~~text
Không đủ: product:982
Hợp lý hơn: product-card:v3:tenant:42:id:982:locale:vi
~~~

Chỉ đưa vào key các chiều thật sự thay đổi kết quả. Nếu `productId` được dùng lại ở các tenant, thiếu tenant có thể làm rò dữ liệu. Nếu giá trị phụ thuộc locale, currency hoặc visibility thì phải phản ánh điều đó trong key/logic cache; quyền truy cập vẫn cần kiểm tra trên mỗi request.

Không đưa raw user token, current timestamp hay request UUID vào key nếu không ảnh hưởng value: chúng làm **mỗi request tạo key mới**, đánh mất reuse và tăng RAM. Trong cùng JVM, record key bất biến thường phù hợp; object key mutable có `hashCode` thay đổi sau khi put có thể làm lookup sai.

### 12.2. Value nên bất biến để tránh shared mutable state

Caffeine giữ **reference tới object**, không tự clone khi `get`. Một caller sửa một `List` bên trong DTO đang cache có thể khiến request khác nhận dữ liệu bị sửa không qua source. `record` chỉ bất biến ở field reference; nếu field là `List` mutable, cần defensive copy.

~~~java
public record SearchSummary(
        long tenantId,
        java.util.List<Long> productIds
) {
    public SearchSummary {
        productIds = java.util.List.copyOf(productIds);
    }
}
~~~

Không cache request-scoped state, ORM entity còn lazy relation liên quan session, stream cần đóng hoặc object giữ reference tới context nhạy cảm. Với object graph lớn, vấn đề GC/reference retention quan trọng không kém TTL.

### 12.3. Weak/soft references không thay thế sizing có chủ đích

Caffeine hỗ trợ một số chính sách reference như `weakKeys`, `weakValues` và `softValues`. Chúng làm vòng đời entry phụ thuộc GC, nên **hit rate có thể khó dự đoán** và không nên dùng thay `maximumSize`/`maximumWeight` chỉ vì muốn tránh OOM.

| Policy | Điểm cần hiểu | Khi nào cân nhắc |
| --- | --- | --- |
| Strong references (mặc định) | Cache giữ key/value đến expiry/eviction/invalidation | Thường là baseline dễ đo nhất |
| `weakKeys` | Key có thể biến mất khi không còn strong reference; so sánh key theo identity thay vì equals | Chỉ khi vòng đời object key và identity thực sự phù hợp |
| `weakValues` | Value có thể bị GC thu hồi, thường dùng identity semantics; hit rate phụ thuộc GC | Trường hợp rất đặc biệt, sau khi đã thử sizing |
| `softValues` | Độ sẵn có phụ thuộc memory pressure/GC, khó dự đoán; không thay hard limit | Thường tránh cho cache cần độ trễ/hit ổn định |

Nếu key được tạo mới mỗi request nhưng `weakKeys` so sánh theo identity, hai record key có field bằng nhau có thể **không cùng một entry**. Dùng weak reference như một cấu hình “tối ưu RAM” mà không hiểu equality có thể khiến cache gần như luôn miss.

## 13. Tần suất ghi và consistency quyết định TTL/invalidation

Chọn `expireAfterWrite` dựa trên “mỗi phút có bao nhiêu update?” vẫn chưa đủ. Quan trọng hơn là **một update đến khi nào phải được nhìn thấy ở đường đọc**, và chuyện gì xảy ra nếu event invalidation bị mất.

### 13.1. Invalidation sau commit

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as DB Primary
    participant E as Event/Outbox
    participant C as Caffeine L1
    participant R as Reader
    W->>D: UPDATE -> COMMIT revision 42
    D-->>W: Commit OK
    W->>E: Phát ý định invalidation rev 42
    E->>C: invalidate(key)
    R->>C: get(key)
    C-->>R: miss
    R->>D: Load revision 42
~~~

Đây là **luồng lý tưởng**, không phải giao dịch nguyên tử DB–JVM. Nếu process crash sau commit và trước event, Caffeine có thể tiếp tục giữ bản cũ. Transactional outbox có thể ghi ý định event cùng transaction nguồn để phục hồi, nhưng event consumer vẫn có độ trễ, retry và khả năng xảy ra duplicate/out-of-order.

Nếu cache chỉ dùng trong một pod, invalidation trực tiếp sau commit có thể tạm đủ với stale tolerance cho phép. Nếu có nhiều pod, **mỗi cache local** cần nhận invalidate hoặc dùng revision/epoch/hard TTL để giới hạn cửa sổ cũ. Redis L2 được xóa không tự xóa L1 trên pod khác.

### 13.2. Race reader ghi bản cũ sau invalidation

~~~text
t0 Reader A cache miss, SELECT primary -> revision 41
t1 Writer B UPDATE primary -> COMMIT revision 42
t2 Writer B cache.invalidate(K)
t3 Reader A cache.put(K, revision 41)
t4 Reader C đọc cache -> revision 41
~~~

`invalidate` **không phải hàng rào** bảo đảm một loader chậm không ghi lại snapshot cũ. Với dữ liệu hiển thị eventual, TTL và detection có thể giới hạn ảnh hưởng; với mức chặt hơn, cần versioned key, revision fence/epoch không mất cùng data key, hoặc kiểm tra nguồn có thẩm quyền. `cache.asMap().compute` có thể thực hiện so sánh/ghi **nguyên tử trên map local**, nhưng không atomically ghép vào DB transaction hay ngăn regression nếu revision mới đã bị xóa cùng data entry.

### 13.3. Replica lag có thể kéo dài stale khi nạp lại

~~~text
10:00:00 DB primary commit rev 42
10:00:01 read replica vẫn rev 41
10:00:01 Caffeine miss -> loader đọc replica rev 41
10:00:01 cache.put(rev 41) với TTL 60s
10:00:03 replica bắt kịp rev 42
~~~

Đến 10:00:03, nguồn replica đã mới nhưng Caffeine vẫn có thể phục vụ rev 41 đến TTL/invalidation. **TTL không phải cận tuyệt đối tính từ DB commit** khi loader có thể đọc replica cũ; cần ràng buộc read preference/revision nếu SLA đòi dữ liệu mới.

### 13.4. Không dùng cache để quyết định giao dịch

Một kết quả hit có thể phù hợp để hiển thị tên sản phẩm nhưng không phù hợp để trừ tồn kho hoặc xác nhận thanh toán. Các quyết định kiểu “chỉ bán nếu còn đủ”, “người này còn quyền thao tác?” cần kiểm tra và cập nhật tại nguồn với transaction/conditional update phù hợp. Caffeine có thể hỗ trợ **đường đọc UI**, không thay thế khóa/giao dịch nghiệp vụ.

## 14. Spring Cache với Caffeine: chọn policy theo cache name

Spring Cache là lớp abstraction cho `@Cacheable`, `@CachePut`, `@CacheEvict`. Nó không tự chọn TTL theo dữ liệu: **CaffeineCacheManager** và từng cache instance mới quyết định capacity/expiry.

### 14.1. Cấu hình một nhóm cache có cùng chính sách

~~~java
// CatalogCachingConfig.java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CatalogCachingConfig {
    @Bean
    CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productCards");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(45))
                .recordStats());
        return manager;
    }
}
~~~

~~~java
// CatalogCacheAdapter.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogCacheAdapter {
    private final ProductCardRepository repository;

    public CatalogCacheAdapter(ProductCardRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCards",
        key = "#p0.tenantId() + ':' + #p0.productId() + ':' + #p0.locale()",
        sync = true
    )
    public ProductCard load(ProductKey key) {
        return repository.findFromPrimary(key).orElse(null);
    }
}
~~~

Ví dụ trên cho một **cache local** với TTL 45 giây; phương thức adapter có thể được skip khi có cache hit do Spring proxy. Do đó **authorization/validation cần nằm ở boundary được chạy cho mọi request**, và key phải chứa đúng scope. `sync=true` đề nghị provider đồng bộ việc nạp theo key trong phạm vi nó hỗ trợ; với Caffeine là JVM local, không phải distributed lock.

### 14.2. Tại sao không dùng chung một policy cho mọi cache name?

`productCards` có thể có TTL 45 giây và 20.000 entries, nhưng `countryCodes` có thể dùng TTL dài và 200 entries; `negativeProductLookups` có thể chỉ giữ 10 giây. Nếu một `CaffeineCacheManager` nhận cùng builder cho mọi tên, chúng có thể bị áp **cùng một cấu hình** không phù hợp. Khi cần policy khác nhau, có thể đăng ký các `CaffeineCache` được cấu hình riêng, dùng nhiều manager có mapping rõ, hoặc thao tác Caffeine API trực tiếp ở service phù hợp.

Không giả định mọi phiên bản Spring và provider hỗ trợ per-entry TTL qua annotation `@Cacheable`. Kiểm tra semantics với framework/provider đang dùng, nhất là null caching, `Optional.empty` và `sync=true`.

### 14.3. Self-invocation và thời điểm evict

Trong chế độ proxy-based Spring Cache, một method trong cùng bean gọi trực tiếp method có `@Cacheable` của chính bean thường **bỏ qua advice**. Nếu method có `@CacheEvict` chạy trước DB commit hoặc trong transaction rồi rollback, thứ tự cũng có thể khác ý định. Cần thiết kế bean boundary, transaction-aware operations hoặc event **sau commit**, đồng thời thử đúng đường gọi thực.

Spring `@Transactional` không làm cache JVM trở thành thành phần atomic của DB transaction. Với yêu cầu invalidation bền qua crash, cần retry/outbox và monitor; không chỉ thêm một annotation rồi coi stale race đã biến mất.

### 14.4. Đa instance và Redis L2

Nếu dùng Caffeine làm L1 và Redis làm L2, mỗi tầng có TTL, dung lượng, serializer và invalidation riêng. L1 hit **không hỏi Redis**, vì vậy L2 đã có value mới vẫn có thể bị che bởi L1 cũ. Chỉ chọn hai tầng khi số đo cho thấy lợi ích latency/tải nguồn vượt chi phí coherence, và đã định nghĩa freshness contract.

## 15. Ma trận lựa chọn cấu hình theo loại dữ liệu

Ma trận dưới đây là **giả thuyết ban đầu để thử nghiệm**, không phải thông số copy nguyên sang production. Mỗi lựa chọn cần được kiểm tra bằng nguồn dữ liệu thật, phân bố key, nguồn tải và freshness SLO.

| Loại dữ liệu | Đặc tính nổi bật | Cấu hình/kiến trúc khởi đầu | Điều phải bảo vệ |
| --- | --- | --- | --- |
| **ProductCard công khai** | Read-heavy, value nhỏ, độ nóng lệch, đổi không liên tục | `maximumSize` + `expireAfterWrite`; `Cache.get` coalescing; stats | Invalidation sau publish/update; không trộn locale/tenant |
| **CountryCode/lookup bất biến theo version** | Ít key, ít hoặc không đổi trong một version | TTL dài hoặc `expireAfterAccess`, size nhỏ, key theo version | Khi đổi bộ dữ liệu, đổi key/epoch; không mutate value |
| **Kết quả tìm kiếm đa filter** | Key cardinality rất lớn, payload thay đổi, nhiều key một lần | TTL ngắn, capacity/admission chặt, có thể bỏ cache query hiếm | Nổ RAM do filter tổ hợp; index lag và invalidation |
| **Báo cáo tổng hợp tốn CPU** | Miss rất đắt, version theo ngày/kỳ, giá trị lớn | Key theo kỳ/snapshot, `maximumWeight`/size; loader coalescing/async | Timeout/bulkhead, key đầy đủ tham số, không ghi snapshot cũ lên mới |
| **Giá hiển thị** | Thay đổi thường xuyên, có thể stale trong UI rất ngắn | TTL ngắn + invalidation/revision, source read khi cần | Không dùng giá cached để xác nhận giao dịch |
| **Số lượng tồn kho dùng cho quyết định** | Write-heavy, tranh chấp, yêu cầu chính xác tại commit | Có thể cache chỉ để hiển thị; xác nhận tại DB/nguồn | Không bán vượt kho vì Caffeine hit |
| **Quyền truy cập bị thu hồi** | Nhạy bảo mật, có thể thay đổi tức thì | Không cache quyết định quyền lâu; check nguồn/version mạnh | Revocation phải có hiệu lực đúng cam kết |
| **NotFound của ID hợp lệ** | Có thể lặp lại, nhưng một ID mới có thể xuất hiện | Typed Missing, TTL âm ngắn, bounded admission | Không cache DB error/403 thành Missing; invalidate sau CREATE |
| **Dữ liệu cá nhân theo user/tenant** | Key cần scope, có yêu cầu xóa dữ liệu | Cache theo scope và policy riêng hoặc không cache | Rò rỉ dữ liệu, stale sau xóa/thu hồi quyền |
| **Blob lớn / media** | Memory cost cao, thường ít reuse ở JVM | Cân nhắc CDN/object store; cache metadata nhỏ | Heap/GC và memory amplification theo pod |
| **Tỉ giá dùng để hiển thị** | Cập nhật theo nguồn ngoài, độ mới có quy định | TTL theo tần suất nguồn + refresh/fallback | Không nhầm stale quote với giá giao dịch được bảo đảm |

### 15.1. Không chọn chỉ bằng tên miền dữ liệu

“Giá” ở trang danh mục và “giá” trong transaction thanh toán có thể là **hai đường đọc khác nhau** với freshness contract khác nhau. Tương tự, “quyền” dùng để gợi ý chức năng UI không thay thế phép kiểm tra quyền thực thi. Vì vậy ma trận trên phải được cụ thể hóa theo **đường sử dụng kết quả**, không chỉ theo tên table/DTO.

### 15.2. Sự kiện UPDATE và DELETE có thể cần những policy khác nhau

- **UPDATE title:** giá trị cũ có thể gây thông tin hiển thị không mới, tùy stale budget.
- **DELETE sản phẩm:** giá trị cũ có thể làm lộ item đã gỡ; cần invalidation/revision phù hợp.
- **DELETE dữ liệu cá nhân hoặc thu hồi quyền:** có thể có yêu cầu bảo mật và thời điểm hiệu lực nghiêm ngặt, không chấp nhận “đợi TTL tự hết”.
- **CREATE sau NotFound:** negative entry có thể che khuất entity mới, cần invalidation và read-your-writes policy.

Không dùng một `expireAfterWrite` duy nhất như lời giải cho tất cả bốn loại biến động.

## 16. Ra quyết định bằng phương án so sánh có đo lường

Thay vì tranh luận “TTL 30 hay 60 giây sẽ tốt hơn?”, tạo các cấu hình ứng viên **dựa trên giả thuyết** và đo cùng workload.

### 16.1. Ví dụ ba ứng viên cho ProductCard

| Ứng viên | Chính sách | Giả thuyết | Rủi ro |
| --- | --- | --- | --- |
| A | `maximumSize(5_000)`, write TTL 15s, không refresh | Ít RAM, giảm stale age | Miss và source QPS cao |
| B | `maximumSize(20_000)`, write TTL 45s, invalidation sau commit | Cân bằng RAM và reuse | Nếu invalidation chậm có stale; cần test burst |
| C | `maximumSize(20_000)`, refresh 30s, expire 180s, source bulkhead | Giảm wait khi key nóng tới mốc cũ | Cho phép stale trong refresh, I/O nền tăng |

Chạy trên một bộ trace/request distribution tương đương, giữ cố định số pod, bản dữ liệu, nguồn và tỷ lệ UPDATE/DELETE. Nếu dùng cache warm, cần làm rõ thời điểm đo warmup và steady-state. Một cấu hình “tốt” ở workload 99% hit có thể tệ ở cold start sau deploy.

### 16.2. Đánh giá theo nhiều mục tiêu, không tối đa hit rate đơn lẻ

Hệ thống phải đáp ứng đồng thời:

~~~text
API p95/p99 latency       <= SLO được công bố
DB/API source QPS         <= giới hạn an toàn của nguồn
Live heap / GC pause      <= ngân sách JVM
Stale reads              <= ngân sách freshness nghiệp vụ
Error/timeout            <= SLO reliability
Cross-tenant access      = không được phép xảy ra
~~~

Các ràng buộc trên không nên biến thành một “điểm tổng hợp” che khuất lỗi tính đúng đắn. Một ứng viên có p99 thấp nhưng trả dữ liệu chéo tenant hoặc quyết định từ quyền đã thu hồi phải bị loại **dù hit rate rất cao**.

### 16.3. Một công thức latency thô để đặt giả thuyết

Giả sử thời gian cache hit trung bình 0,1 ms, miss đến source mất 20 ms và hit rate 80%. Bỏ qua overhead/queuing:

\[
E[L]\approx 0{,}8\cdot 0{,}1+0{,}2\cdot20=4{,}08\text{ ms}
\]

Đây là **ước lượng lý tưởng**, không phải dự đoán p99. Khi 20% miss đến đồng thời, source pool có thể quá tải và latency miss tăng nhiều lần; cache refresh hoặc TTL alignment có thể tạo burst. Người dùng cảm nhận p95/p99, không chỉ latency trung bình.

### 16.4. Đo đúng hiệu quả giảm tải nguồn

~~~text
Cache hit ratio        = hitCount / (hitCount + missCount)
Source load ratio      = actualSourceLoads / applicationRequests
Source load reduction  = 1 - sourceLoadsWithCache / baselineSourceLoads
~~~

Chỉ so sánh hai lượt chạy có workload tương đương. `missCount` không luôn bằng `sourceLoads`: các request miss cùng key có thể chia sẻ một loader; với L1 + Redis L2, L1 miss có thể hit L2 mà không đụng DB. Ngược lại, retry hoặc refresh nền có thể tăng số source attempts mà cache hit/miss count không nói hết.

### 16.5. Tần suất ghi quyết định chi phí invalidation

Một workload cập nhật 10 lần/phút khác hẳn cập nhật 10.000 lần/giây. Đo số invalidation/s, unique keys bị ảnh hưởng, số bản sao L1 trên các pod, event lag, số miss sau invalidation và peak source QPS. Với dữ liệu write-heavy mà không được stale, lưu trong cache có thể **không tạo đủ reuse để đáng duy trì**.

## 17. Metrics vận hành và các dấu hiệu cấu hình sai

| Triệu chứng | Nguyên nhân có thể | Điều cần đo/điều chỉnh |
| --- | --- | --- |
| Hit rate thấp, eviction nhiều | `maximumSize` nhỏ hoặc key cardinality quá cao | Working set theo cửa sổ, key reuse, memory; admission/size |
| Hit rate thấp, eviction gần 0 | TTL quá ngắn hoặc key không lặp | Expiration, key cardinality, source load; cân nhắc không cache |
| Hit rate cao nhưng dữ liệu cũ | TTL quá dài, expire-after-access cho mutable data, invalidation hỏng | Commit-to-visible, revision gap, event lag; sửa consistency |
| Heap/GC tăng mạnh | Value lớn, quá nhiều entry, object graph bị giữ | Live heap, allocation, value size, weight, max bounds |
| P99 spike mỗi phút | Nhiều key hết hạn cùng thời điểm | TTL alignment, miss burst, DB pool; jitter/refresh/source limit |
| Loader error nhiều | Source chậm, timeout quá gắt, retry không giới hạn | Error type, load duration, executor queue, circuit breaker |
| Refresh QPS lớn nhưng ít cải thiện | Hot keys refresh quá thường xuyên | Refresh rate, DB QPS, phiên bản thay đổi, stale SLO |
| Pod mới gây DB QPS cao | Caffeine L1 cold, các pod đồng thời miss | Warmup, single-flight, source concurrency/Redis L2 |
| NotFound chiếm phần lớn entry | Bot/random ID hoặc TTL âm quá dài | Negative reuse, RAM, validation, rate limit |
| Weak key cache gần như không hit | Key mới được tạo mỗi request và so sánh identity | Kiểm tra weakKeys/equality; trở về strong keys |
| L1 và L2 trả revision khác | Invalidation chậm, TTL độc lập, replica lag | Version/epoch và từng tầng riêng, không chỉ hit rate |

### 17.1. Caffeine stats và nguồn metrics cần tách riêng

~~~java
// Cache được tạo với recordStats().
var snapshot = cards.stats();
System.out.println("hits=" + snapshot.hitCount());
System.out.println("misses=" + snapshot.missCount());
System.out.println("loadSuccess=" + snapshot.loadSuccessCount());
System.out.println("loadFailure=" + snapshot.loadFailureCount());
System.out.println("evictions=" + snapshot.evictionCount());
System.out.println("estimateSize=" + cards.estimatedSize());
~~~

`stats()` cho biết những phép đo **Caffeine quan sát được theo API cache**, không phải mọi truy vấn DB trong ứng dụng. Nếu service tự gọi repository rồi `cache.put`, Caffeine không tự biết đó là một source read để tăng load count như khi dùng loader API. Phải instrument repository/DB, API latency, GC và invalidation event riêng.

### 17.2. Giảm cardinality và tránh lộ dữ liệu trong metrics

Không gắn raw key, userId, tenant ID không giới hạn, token hoặc query string nhạy cảm vào nhãn Prometheus/Micrometer; chúng gây nổ số time series và nguy cơ lộ dữ liệu. Dùng cache name, operation, outcome, layer, loại loader error và nhóm kích thước. Với hot-key investigation, dùng tracing có sampling, hash/ẩn danh và phân quyền.

## 18. Kiểm thử lựa chọn cấu hình: thời gian, dung lượng, concurrency và lỗi

Một policy cache không được chứng minh chỉ bằng một unit test “get trả đúng value”. Cần test cả **tính hợp lệ của entry**, **tải nguồn thực tế** và **ứng xử khi các sự kiện xảy ra cạnh tranh**.

### 18.1. Test TTL bằng fake ticker thay vì sleep

~~~java
// CaffeinePolicyTest.java - JUnit 5
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeinePolicyTest {
    @Test
    void expireAfterWriteDoesNotResetOnRead() {
        AtomicLong nanos = new AtomicLong();
        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .build();

        cache.put("k", "rev7");
        nanos.addAndGet(Duration.ofSeconds(9).toNanos());
        assertEquals("rev7", cache.getIfPresent("k"));

        // Dù vừa đọc tại giây 9, write TTL vẫn tới hạn giây 10.
        nanos.addAndGet(Duration.ofSeconds(1).toNanos());
        assertNull(cache.getIfPresent("k"));
    }

    @Test
    void expireAfterAccessResetsOnAccess() {
        AtomicLong nanos = new AtomicLong();
        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nanos::get)
                .expireAfterAccess(Duration.ofSeconds(10))
                .build();

        cache.put("k", "rev7");
        nanos.addAndGet(Duration.ofSeconds(9).toNanos());
        assertEquals("rev7", cache.getIfPresent("k"));

        nanos.addAndGet(Duration.ofSeconds(9).toNanos());
        assertEquals("rev7", cache.getIfPresent("k"));

        nanos.addAndGet(Duration.ofSeconds(10).toNanos());
        assertNull(cache.getIfPresent("k"));
    }
}
~~~

Test dùng `AtomicLong` như đồng hồ thời gian đơn điệu cho Caffeine; không cần `Thread.sleep` nên không phụ thuộc tốc độ máy. Hai test chỉ phân biệt policy **expiry**, không chứng minh bản rev 7 còn đúng sau nguồn commit.

### 18.2. Test capacity nhưng đừng giả định thứ tự LRU tuyệt đối

~~~java
@Test
void capacityIsBoundedAfterMaintenance() {
    Cache<Integer, String> cache = Caffeine.newBuilder()
            .maximumSize(2)
            .build();

    cache.put(1, "A");
    cache.put(2, "B");
    cache.put(3, "C");
    cache.cleanUp();

    assertTrue(cache.estimatedSize() <= 2);
    // Không assert chính xác key bị đuổi: policy không phải LRU tuyệt đối.
}
~~~

Trong source thật, test capacity cần thêm payload size, `maximumWeight` và heap metrics. Một unit test ba entry không dự đoán được W-TinyLFU admission dưới traffic hàng triệu key.

### 18.3. Test coalescing cùng key và key khác nhau

~~~java
@Test
void concurrentGetLoadsOnceForSameKey() throws Exception {
    var cache = Caffeine.newBuilder().<String, String>build();
    var loads = new java.util.concurrent.atomic.AtomicInteger();
    var start = new java.util.concurrent.CountDownLatch(1);
    var loading = new java.util.concurrent.CountDownLatch(1);
    var release = new java.util.concurrent.CountDownLatch(1);
    var pool = java.util.concurrent.Executors.newFixedThreadPool(8);

    try {
        var futures = new java.util.ArrayList<
                java.util.concurrent.Future<String>>();
        for (int i = 0; i < 8; i++) {
            futures.add(pool.submit(() -> {
                start.await();
                return cache.get("hot", key -> {
                    loads.incrementAndGet();
                    loading.countDown();
                    try {
                        if (!release.await(
                                3, java.util.concurrent.TimeUnit.SECONDS)) {
                            throw new IllegalStateException("Load timeout");
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(interrupted);
                    }
                    return "ok";
                });
            }));
        }
        start.countDown();
        assertTrue(loading.await(3, java.util.concurrent.TimeUnit.SECONDS));
        release.countDown();
        for (var f : futures) {
            assertEquals("ok",
                    f.get(3, java.util.concurrent.TimeUnit.SECONDS));
        }
        assertEquals(1, loads.get());
    } finally {
        release.countDown();
        pool.shutdownNow();
    }
}
~~~

Method test này có thể đặt trong class `CaffeinePolicyTest` ở trên (cùng import) và yêu cầu Java 17+/JUnit 5. Nó minh họa một flight cùng key trong một JVM; cần test bổ sung 8 key khác nhau để bảo đảm không có global lock bottleneck, cũng như trường hợp loader exception, NotFound, timeout và người gọi hủy chờ.

### 18.4. Test refresh phải điều khiển cả lịch truy cập và loader

Với `refreshAfterWrite`, các bước test quan trọng là:

1. Nạp revision 7 lần đầu; quan sát một lần gọi nguồn.
2. Tăng fake ticker vượt refresh threshold **nhưng không truy cập**; kiểm chứng không mặc định đã reload.
3. Cho request truy cập, chặn loader rev 8 bằng latch; kiểm tra policy trả rev 7 trong khi refresh đang chạy nếu phù hợp.
4. Mở latch, chờ refresh hoàn thành, xác minh revision 8 và số source loads.
5. Buộc refresh ném exception; xác minh lỗi không bị biến thành Missing hay snapshot giả.
6. Tăng ticker tới `expireAfterWrite` khi chưa refresh thành công; kiểm tra policy hard expiry/fallback.

Không dùng `sleep(100)` để suy luận “refresh chắc chắn đã chạy”; cần test double/executor có kiểm soát, hoặc chờ một điều kiện có deadline rõ.

### 18.5. Ma trận test tính đúng đắn và thất bại

| Kịch bản | Kỳ vọng tối thiểu |
| --- | --- |
| Cùng productId ở hai tenant | Không dùng chung key/Found/Missing sai scope |
| Value locale khác key | Không đưa vào cache hoặc không trả value sai |
| DB timeout/500 | Không cache thành NotFound; lỗi/fallback đúng hợp đồng |
| NotFound được tạo thành Found sau CREATE | Negative entry bị xóa hoặc bypass theo revision/read-your-writes |
| Reader load rev 7, writer commit rev 8, rồi reader put | Race được phát hiện; stale không vượt hợp đồng |
| DB replica chậm | Không giả định `expireAfterWrite` mới nghĩa source revision mới |
| Redis L2 lỗi | Fallback trong ngân sách nguồn; L1 stale không được trả nếu policy không cho |
| Mỗi request một key duy nhất | Cache không tăng vô hạn/đẩy hot keys do pollution |
| Burst nhiều hot keys hết hạn cùng lúc | DB pool/QPS được bảo vệ bởi source limit |
| Nhiều pod cùng cold start | Không diễn giải một JVM coalescing thành toàn cụm |
| Weak key được tạo mới mỗi request | Test key equality/hit rate; không vô tình dùng identity sai |
| Value mutable được caller sửa | Có defensive copy/immutable value đúng kỳ vọng |
| Stats enabled/disabled | Số đo đúng với cách cache API được gọi |

Một benchmark cần tải đại diện, nhưng **test concurrency deterministic** cần barrier/latch; hai loại kiểm thử bổ sung cho nhau. Không thử flood nguồn production bằng dữ liệu người dùng thực.

## 19. Tình huống đánh giá cấu hình trong thực tế

### Tình huống A — Dùng expireAfterAccess cho thẻ sản phẩm

Product 982 được đọc mỗi giây. Cache có `expireAfterAccess(10 phút)` nhưng không invalidation. Admin sửa tên sản phẩm tại DB. Sau 30 phút, Caffeine vẫn trả tên cũ vì key hot không hề “nhàn rỗi” đủ 10 phút.

**Đánh giá:** Policy access TTL tối ưu retention của key nóng, không giới hạn độ cũ của value mutable. Nếu UI chỉ cho phép stale 60 giây, cân nhắc `expireAfterWrite` trong giới hạn phù hợp và invalidation theo commit; nếu yêu cầu chặt hơn, dùng revision/check nguồn. Đo commit-to-visible, không chỉ hit rate.

### Tình huống B — `maximumSize(100_000)` làm JVM bị GC dài

Mỗi value dao động từ 1 KB đến 3 MB. Một cache 100.000 entry cho các report giữ nhiều object lớn, dù số entry có vẻ không vượt limit.

**Đánh giá:** Size-based capacity không phản ánh chênh lệch payload. Thử `maximumWeight` với weigher ước lượng hợp lý, tách report lớn khỏi heap hoặc không cache các report hiếm. Đo live heap, p99 GC pause, value size p95/p99, tần suất eviction và lợi ích thực tế. Không cho rằng weight bằng bytes thật nếu chưa đo.

### Tình huống C — Negative cache khiến sản phẩm mới bị 404

ID 982 chưa có được lưu Missing TTL 5 phút. Một phút sau, writer CREATE thành công; L1 ở một pod vẫn trả Missing, mặc dù DB và Redis L2 đã có đối tượng.

**Đánh giá:** Chọn negative TTL theo mức stale sau CREATE; có invalidation đa pod, version token/read-your-writes hoặc bypass negative cache khi caller vừa tạo. Nếu Miss/NotFound đến từ replica lag, không nên cache như bằng chứng nguồn có thẩm quyền.

### Tình huống D — Refresh làm tăng source QPS

Đội chuyển từ write TTL 60 giây sang `refreshAfterWrite(5 giây)` cho 100.000 key; rất nhiều key được hỏi thường xuyên, và mỗi pod có riêng Caffeine. Redis/DB bắt đầu thấy nhiều reload hơn dù p99 API giảm đôi chút.

**Đánh giá:** Refresh giảm khả năng đợi ở đường đọc nhưng **không miễn phí**. Đếm source loads theo loại initial/refresh, refresh failure, executor queue, số pod và bandwidth. Có thể tăng khoảng refresh, chỉ dùng cho hot keys đủ giá trị, thêm source bulkhead hoặc quyết định không refresh. Không xóa hard-expiry policy khi stale budget cần cận.

### Tình huống E — WeakKeys làm hit rate gần 0

Mỗi request tạo mới `new ProductKey(42, 982, "vi")`. Hai record có `equals` bằng nhau nhưng cấu hình Caffeine `weakKeys()` khiến key equality dựa trên identity.

**Đánh giá:** Dùng strong key mặc định nếu kỳ vọng deduplicate key theo value/equals. `weakKeys` không phải tối ưu RAM an toàn áp dụng đại trà; test hit rate và vòng đời object trên workload có key mới. Đặt capacity/TTL rõ trước khi dùng reference policy đặc biệt.

### Tình huống F — Tỉ lệ hit cao nhưng quyền đã thu hồi vẫn hiệu lực

Cache một quyết định `canEdit(user, document)` với TTL 10 phút, hit rate 99,9%. Admin thu hồi quyền ngay, nhưng cache ở một pod vẫn trả true.

**Đánh giá:** Đây là lỗi an toàn, không phải một hit “thành công”. Cần quyết định quyền tại nguồn với hợp đồng revocation, hoặc version/invalidation đáng tin với fallback fail closed. Dữ liệu nhạy có thể không thích hợp cache theo cách này; không giảm độ tin cậy của phân quyền để cải thiện p99.

### Tình huống G — 1 triệu query tùy ý được cache với TTL 24 giờ

API search nhận nhiều tổ hợp filter, mỗi tổ hợp gần như không lặp. Cache `maximumSize(50_000)` và TTL dài, entry liên tục bị đuổi; key tìm kiếm hot thật lại miss.

**Đánh giá:** Vấn đề nằm ở **key cardinality và reuse thấp**. Giới hạn số filter/batch, normalize query, cân nhắc chỉ cache query phổ biến, đặt capacity/admission phù hợp và TTL ngắn. Caffeine có chính sách admission nhưng không thể tạo tái sử dụng cho key duy nhất. Tăng TTL không giải quyết gốc vấn đề.

### Tình huống H — Hai pod có version khác nhau dù Redis đã mới

Pod A có Caffeine rev 41, pod B rev 42, Redis L2 rev 42. Pod A vẫn hit cache cục bộ mà không hỏi L2.

**Đánh giá:** L1 và L2 có vòng đời độc lập. Cần TTL/hard age, invalidation event/epoch hoặc version check theo SLA. Đo stale/commit-to-visible trên từng pod và khả năng phục hồi khi event bị mất. Chỉ thêm Redis mà không thay đường đọc L1 không làm dữ liệu tự đồng bộ.

### Tình huống I — Cache toán học tốn CPU nhưng key sai

Một phép tính thống kê theo `period`, `tenant`, `currency` và `algorithmVersion` mất 2 giây. Developer cache theo mỗi `period` để dễ tái sử dụng, khiến hai tenant khác nhau có cùng cached result.

**Đánh giá:** Đây là **sai cache key**, không phải lỗi TTL. Key phải phản ánh mọi input làm thay đổi kết quả; đảm bảo permission của caller. Khi hàm deterministic theo version, dùng versioned key và TTL dài/weight bound có thể hiệu quả; kiểm soát nguồn CPU, async loader và duplicate load.

### Tình huống J — Bật refresh để tránh stampede nhưng DB vẫn quá tải sau deploy

20 pod mới có cache trống; các request đầu tiên đều miss. `refreshAfterWrite` chưa có entry nào để refresh, nên mỗi pod vẫn nạp cold key từ DB.

**Đánh giá:** Refresh tác động vào **entry đã tồn tại và đủ tuổi**, không biến cold misses thành hits. Dùng warmup chọn lọc, Redis L2 nếu lợi ích rõ, source concurrency limit và single-flight cho hot key mỗi JVM; distributed coordination chỉ khi có bằng chứng nhiều pod cùng gây quá tải.

## 20. Checklist lựa chọn cấu hình theo đặc tính dữ liệu

- [ ] Xác định source of truth, freshness SLO, data owner và khi nào không được dùng cache cho quyết định nghiệp vụ.
- [ ] Đã đo read/write ratio, key cardinality, hot-key skew, working set theo thời gian và request burst.
- [ ] Đã đo kích thước value, memory/GC và số bản sao L1 theo pod; không đánh đồng `maximumSize` với bytes.
- [ ] Chọn `maximumSize` cho value gần đồng đều hoặc `maximumWeight`/weigher phù hợp khi chênh lệch payload lớn.
- [ ] Hiểu rằng eviction/admission của Caffeine không phải LRU tuyệt đối; đã thử workload thực.
- [ ] Chọn `expireAfterWrite` khi cần giới hạn tuổi từ lần ghi; không chỉ dùng `expireAfterAccess` cho mutable value nếu không có invalidation.
- [ ] Nếu kết hợp write/access expiry, đã kiểm chứng điều kiện hết hạn và khả năng nguồn chịu miss.
- [ ] Nếu dùng `refreshAfterWrite`, đã hiểu refresh phụ thuộc truy cập, có thể trả stale trong lúc load và không tự định kỳ không điều kiện.
- [ ] Có timeout, executor/bulkhead, retry budget và quan sát refresh/initial loader riêng.
- [ ] Chọn manual `Cache`, `LoadingCache` hay `AsyncLoadingCache` theo đường nạp, không giả định async là non-blocking DB.
- [ ] Không cache NotFound từ lỗi nguồn, 403 hoặc replica lag; typed Missing có TTL âm ngắn và invalidation sau CREATE.
- [ ] Key ổn định, bất biến, đúng tenant/locale/projection/quyền; auth vẫn chạy với cache hit.
- [ ] Value an toàn khi chia sẻ reference, không giữ object mutable/session/stream nguy hiểm.
- [ ] Không bật weak/soft reference chỉ để tránh sizing; hiểu equality và GC-dependent eviction.
- [ ] Có chính sách invalidate/refresh sau DB commit, xét race reader ghi bản cũ sau invalidate.
- [ ] Nếu có nhiều pod/L2 Redis, đã thiết kế coherence L1, event lag, fallback và cold-start load.
- [ ] Với cache Spring, đã xác minh CacheManager theo cache name, proxy/self-invocation, `sync=true` và transaction boundary.
- [ ] Có metrics Caffeine hit/miss, load success/failure, eviction, source QPS, p95/p99, live heap, GC và stale violations.
- [ ] Test expiry bằng fake ticker; test loader đồng thời bằng barrier; test error, NotFound, invalidation, multi-tenant và cold start.
- [ ] So sánh ít nhất hai cấu hình với **cùng workload**, có canary/rollback; loại ứng viên vi phạm correctness dù tốc độ tốt.

**Ghi nhớ:** **Cấu hình Caffeine tốt là kết quả của đặc tính dữ liệu và mức chấp nhận stale, không phải vài con số TTL/size được sao chép.** Với dữ liệu nhỏ, đọc nhiều và ít đổi, hãy bắt đầu bằng capacity bound + expire-after-write và đo. Với value lớn, xem weight và heap. Với miss đắt, cân nhắc loader coalescing/refresh nhưng bảo vệ nguồn. Với dữ liệu cần chính xác ở commit hoặc quyền bị thu hồi, cache có thể chỉ hỗ trợ hiển thị hoặc không được dùng làm quyết định. Luôn đánh giá **độ trễ, tải nguồn, dung lượng và tính đúng đắn cùng nhau**.
