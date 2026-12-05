# Giới hạn theo maximumSize và maximumWeight

## 1. Vì sao cache nhanh nhưng không thể lớn lên vô hạn?

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và tải lên nguồn dữ liệu chuẩn. Tuy nhiên, cache chỉ thực sự hữu ích khi cân bằng được **hit rate**, **mức tiêu thụ bộ nhớ**, **độ mới** và **tính đúng đắn**. Nếu một cache giữ mọi key từng được yêu cầu, ứng dụng có thể bị thiếu heap, garbage collection (GC) tăng, thời gian phản hồi p99 xấu đi hoặc cuối cùng gặp `OutOfMemoryError`.

Với **Caffeine**, hai công cụ quan trọng để đặt **ngân sách dung lượng** cho cache trong JVM là:

- `maximumSize(long)`: ngân sách theo **số entry** mà cache được phép giữ xấp xỉ.
- `maximumWeight(long)` kết hợp `weigher(...)`: ngân sách theo **tổng trọng số do ứng dụng định nghĩa** cho các entry.

Cả hai là **cơ chế giới hạn do eviction**, không phải TTL, không phải giới hạn heap chính xác và cũng không thay thế việc chọn cache key, invalidation hay đo hiệu quả hoạt động.

**Câu hỏi trực tiếp của bài:** nên chọn `maximumSize` hay `maximumWeight` khi dữ liệu có kích thước khác nhau, trọng số được tính thế nào, và tại sao không được coi giá trị cấu hình là số byte Java heap được bảo đảm?

Bối cảnh thực tế: một API sản phẩm dùng Caffeine L1 trên các Spring Boot instance và Redis L2 dùng chung. Cùng một cache có thể giữ bản ghi sản phẩm vài trăm byte, mô tả giàu nội dung vài chục KiB và danh sách tìm kiếm hàng trăm KiB. Nếu mỗi entry được tính là “1”, ngân sách 10.000 entry **không cho biết** heap cần bao nhiêu. Nếu dùng trọng số, việc chọn đơn vị và xử lý các trường hợp đặc biệt lại trở thành trách nhiệm của ứng dụng.

## 2. Hình dung giới hạn theo số entry và theo trọng số

~~~mermaid
flowchart LR
    W["Luồng đọc/ghi cache"] --> A{"Chọn một chính sách dung lượng"}
    A -->|"maximumSize(4)"| S["Tối đa xấp xỉ 4 entry được giữ"]
    A -->|"maximumWeight(12) + weigher"| G["Tổng weight được giữ xấp xỉ không quá 12"]
    S --> E["Eviction theo chính sách Caffeine"]
    G --> E
    E --> H["Hit rate, heap và độ trễ cần đo"]
~~~

Giả sử các entry có trọng số do ứng dụng đặt:

| Entry | Trọng số quy ước |
| --- | ---: |
| A | 1 |
| B | 2 |
| C | 6 |
| D | 8 |

Với `maximumSize(3)`, cache có thể giữ xấp xỉ **ba entry** dù tổng trọng số chúng là 9, 11 hoặc 16. Với `maximumWeight(10)` và một `weigher` phù hợp, cache cần giữ **tổng trọng số** trong ngân sách xấp xỉ 10, bất kể đó là 2 hay 4 entry.

**Không được suy ra chính xác entry nào bị loại chỉ từ bảng.** Caffeine sử dụng chính sách admission/eviction có xem xét lịch sử truy cập, không đơn giản xóa entry lớn nhất hoặc cũ nhất trong mọi trường hợp. Tính toán ở đây mô tả **ràng buộc dung lượng**, không mô phỏng toàn bộ thuật toán chọn nạn nhân.

## 3. Bảng so sánh cốt lõi

| Tiêu chí | `maximumSize` | `maximumWeight` + `weigher` |
| --- | --- | --- |
| Đơn vị ngân sách | Số entry | Tổng số **đơn vị trọng số** ứng dụng gán |
| Cần định nghĩa trọng số? | Không | **Có**, cung cấp `Weigher<K,V>` |
| Phù hợp khi | Entry có chi phí bộ nhớ tương đương; muốn đơn giản | Entry rất khác nhau về byte hoặc chi phí lưu |
| Một entry lớn chiếm bao nhiêu ngân sách? | Vẫn tính 1 entry | Theo kết quả weigher |
| Weight có phải byte heap thật? | Không áp dụng | **Không mặc định**; chỉ khi ước lượng được định nghĩa/kiểm chứng |
| Kích thước bị ràng buộc tuyệt đối tại mọi nanosecond? | Không | Không |
| Giá trị bị mutate sau khi đã put? | Vẫn là 1 entry | Weight cũ có thể không phản ánh nội dung mới |
| Chi phí cấu hình | Thấp | Phải thiết kế, kiểm thử và hiệu chỉnh estimator |
| Kết hợp với TTL? | Có thể | Có thể |
| Được cấu hình cùng nhau cho một cache? | **Không** | **Không** |

**`maximumSize` và `maximumWeight` là hai cách cấu hình giới hạn thay thế nhau**, không phải hai điều kiện độc lập để cùng thêm vào một builder. Khi cần kiểm soát đồng thời số entry và byte thực, phải thiết kế thêm admission hoặc quản lý ở tầng khác; không giả định có thể cấu hình cả hai giới hạn trên cùng một cache.

Một quy tắc ban đầu: bắt đầu bằng `maximumSize` nếu value khá đồng nhất và đo được heap ổn định. Chuyển sang `maximumWeight` khi phân bố kích thước quá lệch khiến số entry không còn là đại diện tốt cho chi phí giữ dữ liệu.

## 4. Ví dụ Caffeine với maximumSize

Đoạn Java dưới đây lưu các sản phẩm đã được đọc nhiều lần:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> products = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();

ProductView result = products.getIfPresent("product:v3:t7:42");

if (result == null) {
    // Ứng dụng cần quyết định cách đọc nguồn và populate cache.
}
~~~

Ý nghĩa của từng lựa chọn:

- `maximumSize(10_000)`: giới hạn tổng số entry được giữ **xấp xỉ** tới 10.000 theo cơ chế eviction; không phải 10.000 byte.
- `expireAfterWrite(3 phút)`: entry đủ điều kiện hết hạn sau một khoảng kể từ lần ghi/cập nhật phù hợp với policy. Đây là **giới hạn thời gian**, không phải ngân sách dung lượng.
- `recordStats()`: bật thống kê để đo hit, miss, load và eviction; có chi phí theo dõi nhỏ cần đánh giá ở tải rất cao.
- `getIfPresent`: trả `null` khi không có entry; nếu không phân biệt negative result, cache miss có thể tiếp tục chạm nguồn.

Caffeine có cơ chế eviction/admission điều chỉnh theo truy cập, thường được mô tả bằng **Window TinyLFU** trong các cấu hình kích thước có giới hạn. Không nên viết logic nghiệp vụ dựa trên giả định “luôn xóa entry được thêm sớm nhất” hoặc “luôn là LRU thuần”.

### Không dùng maximumSize như một giới hạn heap cứng

Giả sử cache giữ tối đa 10.000 entry, nhưng mỗi value có thể dao động từ **0,5 KiB đến 400 KiB**. Chỉ phần payload lý tưởng đã có khoảng dao động rất lớn:

\[
10{,}000\times0.5\ \mathrm{KiB}\approx4.9\ \mathrm{MiB}
\]

đến

\[
10{,}000\times400\ \mathrm{KiB}\approx3.8\ \mathrm{GiB}.
\]

Đó là hai cực trị minh họa, không phải phân bố thực; chưa tính Java object headers, string, key, bảng nội bộ và các bản sao tạm thời. **Giới hạn số entry không bảo vệ heap khỏi value quá lớn**.

## 5. maximumWeight: trọng số là chính sách do ứng dụng tự định nghĩa

Đối với value khác kích thước, Caffeine cho phép:

~~~java
Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedWeightBytes())
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();
~~~

Ở đây `64L * 1024 * 1024` là một ngân sách **64 MiB theo đơn vị trọng số** *nếu và chỉ nếu* `estimatedWeightBytes()` trả số nguyên biểu diễn ước lượng byte. Nếu weigher trả “số điểm độ phức tạp” thì `maximumWeight(64 * 1024 * 1024)` chỉ là **64 triệu điểm**, không phải MiB.

### Bảo đảm gì và không bảo đảm gì?

- Cache theo dõi tổng weight và dùng budget đó để kích hoạt eviction.
- **Weight được tính khi entry được tạo hoặc cập nhật theo API cache**, rồi dùng như giá trị tĩnh cho entry cho tới lần cập nhật kế tiếp.
- **Weight không tự được tính lại** sau khi object được lấy ra và mutate tại chỗ.
- **Weight không phải độ ưu tiên eviction**. Caffeine không mặc nhiên chọn value nặng nhất để loại trước; lựa chọn nạn nhân dựa trên chính sách cache, còn tổng weight là ràng buộc dung lượng.
- Giới hạn là mục tiêu duy trì sau công việc maintenance; cập nhật đồng thời và việc eviction được xử lý trễ có thể gây **vượt ngưỡng tạm thời**.
- Cache cũng không tự đo kích thước object graph hay lượng byte ở native memory/off-heap chỉ từ tên `maximumWeight`.

Một key duy nhất có weight lớn hơn toàn bộ ngân sách thường **không phải ứng viên đáng giữ**; hành vi lưu/từ chối và thời điểm eviction cần được kiểm tra với phiên bản Caffeine đang sử dụng. Dù thế nào cũng không dựa vào kết quả `put` mà mặc định nó sẽ còn HIT ở lượt tiếp theo nếu item quá nặng.

## 6. Thiết kế Weigher rõ đơn vị, ổn định và không âm

`Weigher<K,V>` là hàm trả một giá trị nguyên `int` cho một key/value. Trọng số phải **không âm**; âm là cấu hình không hợp lệ. Trọng số bằng **0** về mặt ngân sách có nghĩa entry không đóng góp vào tổng weight, dễ dẫn đến hàng loạt entry gần như “miễn phí” nếu không chủ động kiểm soát.

Với một cache lưu DTO, có thể định nghĩa **ước lượng chi phí giữ dữ liệu**:

~~~java
public record ProductSnapshot(
        long id,
        String name,
        int serializedPayloadBytes) {
    public ProductSnapshot {
        if (serializedPayloadBytes < 0) {
            throw new IllegalArgumentException("payload bytes must be non-negative");
        }
    }

    public int estimatedWeightBytes() {
        // Ví dụ mô hình: metadata 96 byte + kích thước payload đã đo.
        long estimate = 96L + serializedPayloadBytes;
        // Weigher trả int; tránh overflow khi cộng hoặc ép kiểu.
        return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, estimate));
    }
}
~~~

Trong cấu trúc này, `serializedPayloadBytes` có thể được tính trước tại thời điểm tạo **immutable snapshot**, chẳng hạn sau khi serialize trong một luồng có kiểm soát. Con số 96 byte chỉ là **hệ số giả định để minh họa**, không phải kích thước đối tượng Java chuẩn cho mọi JVM.

**Hướng thiết kế weigher:**

1. Đặt tên theo đơn vị thật: `estimatedBytes`, `weightPoints`, `rowCount`...; đừng âm thầm đổi đơn vị khi refactor.
2. Dùng phép tính `long` trước khi ép về `int`, tránh overflow thành số âm hoặc quá nhỏ.
3. Trả trọng số dương tối thiểu (ví dụ **1**) cho entry hợp lệ, để key/metadata cũng tiêu tốn ngân sách.
4. Tính đủ nhanh và có tính quyết định từ key/value; tránh network/DB lookup hoặc phép đo object graph đắt đỏ ngay trong `weigher`.
5. Nếu một entry quá lớn khiến estimate không biểu diễn được, có thể **không nhận cache entry đó** thay vì cố nhồi vào ngân sách.
6. Coi giá trị được cache là **bất biến**; khi payload thay đổi, tạo một value mới và `put` để weight được tính lại.
7. Kiểm tra sự tương quan giữa weight và chi phí heap thật qua profile/benchmark; không chọn hệ số chỉ vì giá trị trông hợp lý.

Ví dụ estimate ước tính byte của **JSON serialized** có thể khác xa heap retention nếu DTO giữ nhiều `String`, danh sách object, `Map` và tham chiếu. Ngược lại, nếu value là một mảng `byte[]` riêng, trọng số theo độ dài mảng có thể gần với dung lượng payload hơn, nhưng vẫn có overhead và object alignment.

## 7. Cạm bẫy quan trọng: mutate object nhưng weight không đổi

Giả sử Caffeine lưu `UserFeed` giữ một `List<Item>` có thể thay đổi:

~~~java
UserFeed feed = new UserFeed(new ArrayList<>());
cache.put("feed:t7:u42", feed);  // weight được tính khi put.
feed.items().addAll(loadAnotherTenThousandItems());
// Cache vẫn giữ cùng tham chiếu và weight cũ.
~~~

Nếu `weigher` ban đầu thấy list trống, weight có thể rất nhỏ. Sau `addAll`, heap tăng mạnh nhưng Caffeine **không có tín hiệu tự động** rằng object graph đã đổi. Caffeine không biết phải gọi lại `weigher`, và việc mutate data structure còn có rủi ro thread safety/tính nhất quán đối với các reader.

Cách phù hợp hơn là dùng **immutable snapshot**:

~~~java
List<Item> nextItems = List.copyOf(loadedItems);
UserFeed next = new UserFeed(nextItems, estimatePayloadBytes(nextItems));
cache.put("feed:t7:u42", next);  // Giá trị mới được cân lại.
~~~

Nếu `UserFeed` và các item con có tham chiếu mutable, chỉ copy list chưa làm toàn bộ object graph bất biến; cần mô hình snapshot hoàn chỉnh theo nghiệp vụ. Không mutate `byte[]` hoặc `List` chia sẻ qua nhiều thread khi không có đồng bộ phù hợp.

### Giá trị update qua API phải có semantics rõ

Khi dùng `cache.asMap().compute(...)` hoặc `put` để thay entry, Caffeine có thể cập nhật trọng số cho giá trị mới theo policy. **Không được tạo một side effect trong lambda cân nặng** để sửa luôn object được dùng bởi thread khác; `weigher` nên tính toán thuần và nhanh.

## 8. Không coi weight là chính sách giữ value “đáng tiền”

Một hiểu lầm là “entry càng nhẹ càng được giữ ưu tiên, entry càng nặng càng bị xóa”. Trọng số và chính sách chọn nạn nhân là **hai lớp logic khác nhau**:

- **Admission/eviction policy** dùng tín hiệu truy cập (frequency/recency và cấu trúc nội bộ) để quyết định ứng viên có giá trị tái sử dụng.
- **Weight budget** cho biết chi phí giữ các entry theo mô hình ứng dụng và khi nào cần dọn đủ trọng số.
- Kết quả cuối là sự cân bằng giữa lợi ích hit và ngân sách dung lượng; **không có bảo đảm tối ưu knapsack theo byte** hoặc luôn chọn entry có tỷ lệ hit/byte cao nhất.

Ví dụ một value rất lớn có thể rất nóng nhưng vẫn chiếm phần lớn weight budget. Nó có thể gây churn hoặc làm nhiều entry khác bị eviction. Một value nhỏ được đọc một lần cũng có thể không xứng đáng giữ lâu dù chi phí thấp.

Nếu cần quyết định cache theo **giá trị kinh tế hoặc độ đắt của việc load**, hãy thiết kế chiến lược admission bổ sung hoặc phân tách cache theo loại kết quả, rồi benchmark. Không biến `weigher` thành “điểm ưu tiên giữ” trừ khi đó thật sự là đơn vị ngân sách đã được định nghĩa.

## 9. Cấu hình nào được kết hợp, cấu hình nào thay thế?

| Cặp cấu hình | Có thể kết hợp? | Giải thích |
| --- | --- | --- |
| `maximumSize` + `expireAfterWrite` | **Có** | Giới hạn số entry và vòng đời |
| `maximumWeight` + `weigher` | **Có, cần đi cùng nhau** | Tổng ngân sách trọng số và cách tính |
| `maximumWeight` + `expireAfterWrite` | **Có** | Trọng số không thay TTL |
| `maximumWeight` + `recordStats` | **Có** | Đo hit, eviction và chi phí |
| `maximumSize` + `maximumWeight` | **Không** | Hai chính sách capacity thay thế nhau |
| `weigher` với một giới hạn `maximumSize` | **Không dùng để đặt trọng số hiệu lực** | Muốn weighted capacity phải chọn `maximumWeight` |
| `maximumSize` + `refreshAfterWrite` | **Có**, trong cấu hình cache phù hợp | Refresh không phải giới hạn dung lượng |
| TTL + invalidation từ nguồn | **Có, thường cần** | TTL là dự phòng giới hạn tuổi, invalidation giảm stale |

Một builder dùng weighted capacity rõ ràng:

~~~java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumWeight(128L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedWeightBytes())
        .expireAfterWrite(Duration.ofSeconds(45))
        .recordStats()
        .build();
~~~

Một builder dùng size budget rõ ràng:

~~~java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(30_000)
        .expireAfterWrite(Duration.ofSeconds(45))
        .recordStats()
        .build();
~~~

**Không chép hai builder thành một builder dùng cả `maximumSize` và `maximumWeight`.** Cấu hình mâu thuẫn không mang ý nghĩa “ít hơn của hai giới hạn”.

## 10. Caffeine bounded cache là gần đúng, không phải memory circuit breaker cứng

Trong môi trường nhiều thread, cache có thể cần maintenance để cập nhật eviction/expiration. Do đó không nên khẳng định:

- Chính xác tại mọi thời điểm `estimatedSize() <= maximumSize`.
- Chính xác tại mọi thời điểm tổng weight đang có `<= maximumWeight`.
- Heap Java không bao giờ vượt 128 MiB khi `maximumWeight(128 MiB)`.
- `cache.put` sẽ từ chối đồng bộ ngay một value lớn theo kiểu quota cứng.

**Caffeine là cache hiệu năng cao với giới hạn dung lượng xấp xỉ**, không phải một trình quản lý bộ nhớ cấp phát cứng theo byte. Khi cần ngăn heap vượt ngưỡng gây OOM, phải có **headroom**, kiểm soát kích thước value đầu vào, cơ chế bypass với payload quá lớn, giới hạn concurrency của loader và giám sát GC/heap.

### Nếu value quá lớn phải làm gì?

Giả sử một response 80 MiB đi vào cache có weight budget 64 MiB. Thay vì hy vọng Caffeine xử lý tốt mọi nhánh, hãy kiểm tra trước:

~~~java
ProductSnapshot snapshot = repository.loadSnapshot(id);

if (snapshot.estimatedWeightBytes() <= MAX_SINGLE_ENTRY_WEIGHT) {
    cache.put(key, snapshot);
}
return snapshot;
~~~

`MAX_SINGLE_ENTRY_WEIGHT` là **ngưỡng admission riêng** do ứng dụng định nghĩa dựa trên ngân sách và workload; không phải một API Caffeine. Một value quá lớn có thể trả trực tiếp cho người gọi hoặc chỉ giữ bản tóm tắt. Nếu load nguồn rất đắt, cân nhắc lưu tại Redis/object store phù hợp thay vì chiếm heap L1.

## 11. Các chính sách TTL không giải quyết được cùng bài toán với capacity

Giả sử cache giới hạn 10.000 entry nhưng tất cả có TTL 30 phút. Một đợt traffic tạo 100.000 key mới trong 30 giây: **eviction theo capacity** có thể xảy ra trước khi entry nào đủ tuổi hết hạn. Ngược lại, cache chỉ 50 entry nhưng chứa payload rất lớn vẫn có thể gây áp lực heap.

Các cơ chế và mục đích:

| Cơ chế | Nguyên nhân entry không còn phục vụ | Mục tiêu chính |
| --- | --- | --- |
| `maximumSize` | Số entry vượt ngân sách | Kiểm soát số entry |
| `maximumWeight` | Tổng weight vượt ngân sách | Kiểm soát trọng số |
| `expireAfterWrite` | Quá thời gian kể từ ghi/cập nhật | Đặt tuổi sống sau write |
| `expireAfterAccess` | Không truy cập trong một khoảng | Loại entry nhàn rỗi |
| `refreshAfterWrite` | Entry đủ điều kiện được làm mới khi truy cập, theo cache loại phù hợp | Đổi phiên bản mà có thể vẫn phục vụ bản trước lúc refresh |
| `invalidate(key)` | Ứng dụng yêu cầu xóa | Đồng bộ khi nguồn thay đổi |
| `invalidateAll()` | Xóa tập entry theo yêu cầu | Cleanup hoặc invalidation phạm vi rộng |

`refreshAfterWrite` **không đồng nghĩa entry bị xóa khi đủ thời gian refresh**; cơ chế refresh và expiration là khác nhau. Với một LoadingCache/AsyncLoadingCache, refresh có thể diễn ra khi truy cập sau mốc, trong khi caller nhận giá trị cũ theo semantics phù hợp. Refresh thất bại cũng không làm cơ chế giới hạn dung lượng biến mất.

**TTL là công cụ freshness và lifecycle; capacity là công cụ kiểm soát không gian.** Cần dùng đúng cả hai theo SLA và chi phí bộ nhớ.

## 12. Weighted cache phải tôn trọng ngữ nghĩa của key và dữ liệu

Trong hệ thống nhiều tenant, giá trị cache có thể khác kích thước theo tenant, locale, projection và schema. Trước khi chọn ngân sách, key phải đại diện đúng kết quả:

~~~text
product:v3:tenant:t7:locale:vi-VN:id:42
product:v3:tenant:t8:locale:en-US:id:42
list:v2:tenant:t7:category:books:page:1:size:20
~~~

Nếu key thiếu tenant hoặc điều kiện lọc, hai người dùng có thể chia sẻ sai dữ liệu dù weighted eviction hoạt động hoàn hảo. **Một cache có dung lượng được giới hạn vẫn có thể gây lỗi quyền hoặc lỗi dữ liệu cũ** nếu key/invalidation sai.

Nếu một tenant “nặng” chiếm gần hết weight budget, tenant khác có thể chịu hit rate thấp hơn. Caffeine không tự cung cấp **quota heap per-tenant** chỉ vì key có tenant ID. Những lựa chọn khi cần fairness:

- Tách cache theo tenant/class dịch vụ với ngân sách có kiểm soát, tránh tạo không giới hạn số cache instance.
- Admission/bypass cho value quá lớn hoặc truy vấn ít tái sử dụng.
- Đặt budget riêng cho các loại DTO khác nhau (sản phẩm nhỏ, kết quả tìm kiếm lớn).
- Theo dõi `hit rate`, weight/entry count, eviction và p99 theo nhóm workload; không gắn từng user ID vào metric label.
- Phân quyền/authorization vẫn phải được kiểm tra theo đường nghiệp vụ, không phụ thuộc cache hit.

Khi Caffeine dùng làm **L1** trước **Redis L2**, việc giảm L1 budget có thể tăng Redis GET nhưng không nhất thiết tăng database QPS nếu Redis vẫn hit cao. Đánh giá trade-off cần đo theo từng tầng.

## 13. Chọn mức weight cho các kiểu value có độ lớn chênh lệch

Với `maximumSize`, một entry chứa JSON 1 KiB và một entry chứa JSON 512 KiB **đều được tính là một**. Nếu cache thường giữ nhiều response lớn, số entry không phản ánh tổng payload.

Giả sử một snapshot của working set có phân bố:

| Nhóm entry | Số lượng | Payload trung bình | Tổng payload xấp xỉ |
| --- | ---: | ---: | ---: |
| Sản phẩm nhỏ | 7.000 | 1 KiB | 6,84 MiB |
| Sản phẩm có mô tả dài | 800 | 32 KiB | 25 MiB |
| Kết quả/tài liệu lớn | 100 | 512 KiB | 50 MiB |
| **Tổng** | **7.900** | Khác nhau | **81,84 MiB** |

Một cache cấu hình `maximumSize(10_000)` có thể vẫn nằm dưới ngưỡng **7.900 entry** trong khi payload đã hơn **81 MiB**, chưa tính overhead heap. Nếu budget dự kiến của L1 chỉ khoảng **64 MiB**, `maximumWeight` với weight theo byte ước lượng phản ánh thực tế tốt hơn, dù vẫn không bảo đảm heap cứng.

### Chi phí/giá trị của một entry lớn

Một item 512 KiB được đọc 1 lần có thể không đáng chiếm chỗ của hàng trăm item 1 KiB được đọc liên tục. Có ba hướng:

1. Giữ item lớn ở **Redis L2** hoặc object storage và cho L1 bypass.
2. Cache một **projection ngắn** hoặc dữ liệu dẫn xuất nhỏ được truy cập nhiều lần.
3. Đặt `maximumWeight` và admission threshold để không cho một item đơn lẻ chiếm phần đáng kể ngân sách.

Lưu ý Caffeine không tự tối ưu số lượng *hit trên mỗi MiB* tuyệt đối; ứng dụng cần đo cả hit rate, kích thước response, chi phí tải nguồn và độ trễ để đánh giá policy. Dữ liệu lớn nhưng cực nóng có thể vẫn đáng lưu nếu tránh rất nhiều round trip, nhưng phải có bằng chứng.

## 14. Cache weight, heap used, retained size và serialized bytes khác nhau thế nào?

Các phép đo bộ nhớ thường bị nhầm:

| Khái niệm | Đo điều gì? | Có được `maximumWeight` tự tính không? |
| --- | --- | --- |
| **Serialized payload bytes** | Độ dài JSON/Protobuf hoặc `byte[]` khi truyền/lưu | Không; chỉ dùng nếu weigher tính và trả nó |
| **Shallow object size** | Kích thước một object Java không gồm những object nó tham chiếu | Không |
| **Retained heap size** | Heap được giữ sống bởi một object graph theo phương pháp phân tích cụ thể | Không |
| **Cache internal overhead** | Entry node, key, cấu trúc thống kê và quản lý | Không tự được cộng theo một công thức API phổ quát |
| **Temporary allocations** | Byte tạo trong loader/serialization/requests rồi được GC | Không phải weight cache; vẫn ảnh hưởng áp lực heap |
| **Direct/off-heap/native memory** | ByteBuffer trực tiếp hoặc bộ nhớ ngoài heap | Không được đo tự động bằng weight |
| **Weigher result** | Con số `int` do ứng dụng tự đặt lúc entry được cân | **Đây là thứ Caffeine thực sự dùng** |

Một DTO có payload JSON 20 KiB có thể giữ `String`, `List`, `Map`, các object con và metadata vượt đáng kể 20 KiB trên heap; đôi khi các object được chia sẻ nên phép cộng ước lượng riêng từng entry còn **đếm trùng**. Không có cách suy ra mọi Java object graph chính xác từ byte JSON mà không có ngữ cảnh JVM và dữ liệu.

**Cách thực dụng:**

- Dùng `maximumSize` khi entry tương đương và quan sát heap ổn định.
- Dùng weight theo **byte đã serialize hoặc byte ước lượng** khi value khác nhau lớn và cách ước lượng đủ tương quan với heap.
- Chạy **heap profile/benchmark có tải thật**, theo dõi retained heap, allocation rate và GC; hiệu chỉnh hằng số overhead.
- Chừa headroom cho request payload tạm thời, thread stacks, class metadata, database driver, connection buffers, JIT và các bộ phận khác của ứng dụng.
- Không dùng weight như một biện pháp duy nhất bảo vệ khỏi `OutOfMemoryError`.

## 15. Thống kê eviction: có bị giới hạn dung lượng hay do hết TTL?

Sau khi bật `recordStats()`:

~~~java
CacheStats stats = cache.stats();

double hitRate = stats.hitRate();
long misses = stats.missCount();
long evictedEntries = stats.evictionCount();
long evictedWeight = stats.evictionWeight();

long approximateEntries = cache.estimatedSize();
~~~

Bổ sung import `com.github.benmanes.caffeine.cache.stats.CacheStats` theo dự án. `evictionWeight()` thể hiện trọng số tích lũy của những eviction được thống kê theo semantics phiên bản Caffeine; đây **không phải tổng weight hiện có** trong cache.

Với cache có eviction policy, có thể tra cứu thêm:

~~~java
cache.policy().eviction().ifPresent(policy -> {
    long configuredMaximum = policy.getMaximum();
    OptionalLong currentWeight = policy.weightedSize();

    // currentWeight có thể rỗng khi không dùng weighted eviction;
    // đừng mặc định đây là bộ đếm byte heap thực.
});
~~~

`weightedSize()` là dữ liệu chính sách **khi được hỗ trợ**, không nên coi nó là số byte Java heap chính xác hoặc một phép đo nhất quán tuyệt đối dưới concurrency. `estimatedSize()` là ước lượng số entry, không là byte và có thể chưa phản ánh tức thời mọi công việc maintenance.

### Tách nguyên nhân loại entry

**Eviction do size/weight** khác với expiration theo TTL và xóa thủ công. Khi cần chẩn đoán, có thể dùng removal listener và `RemovalCause` theo semantics của thư viện:

~~~java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedWeightBytes())
        .removalListener((String key, ProductSnapshot value,
                          RemovalCause cause) -> {
            // Ghi metric gộp theo cause; không log raw key nhạy cảm.
            metrics.increment("cache.removal", cause.name());
        })
        .recordStats()
        .build();
~~~

Đoạn listener giả định `metrics` là thành phần ứng dụng đã có. **Removal listener có thể được thông báo bất đồng bộ theo cơ chế executor/maintenance**; không nên dùng listener để thực hiện nghiệp vụ bắt buộc xảy ra trước khi `put` trả về. `SIZE`, `EXPIRED`, `EXPLICIT` và `REPLACED` có ý nghĩa khác nhau; thống kê eviction và removal count không nhất thiết là cùng một số.

## 16. Cách xác định ngân sách phù hợp với JVM và số replica

Giả sử mỗi Spring Boot instance dùng heap tối đa **1 GiB**. Không nên tự động đặt `maximumWeight(1 GiB)` cho Caffeine: ứng dụng còn rất nhiều thành phần cần heap và `maximumWeight` chỉ phản ánh weight do weigher trả.

Một phương pháp thiết kế ngân sách:

1. **Đo baseline:** heap sau khởi động, live objects sau một chu kỳ GC, allocation rate dưới tải, p95/p99 GC pause và nhu cầu khi có request burst.
2. **Đo hot set:** key nào lặp lại nhiều, phân bố kích thước, số byte và chi phí load tương ứng.
3. **Tính headroom:** chừa chỗ cho peak request, serializer, thread pool, ORM và các cache nội bộ khác; thêm biên an toàn cho autoscaling/rollback.
4. **Chọn thử ngân sách:** ví dụ 32–128 MiB **theo đơn vị weight** nếu estimator đã được hiệu chuẩn, rồi thử với tải thực.
5. **Giới hạn per-entry:** tránh một response bất thường chiếm phần lớn L1.
6. **Đo lại:** so GC, heap, hit/miss, eviction, p99, Redis GET, DB QPS trước/sau; không chỉ chỉnh để hit rate cao nhất.
7. **Lập ngân sách toàn cụm:** mỗi JVM là một cache riêng; phải nhân theo số replica khi ước lượng chi phí hạ tầng.

### Nhân dung lượng khi autoscale

Nếu L1 giữ khoảng **64 MiB payload trọng số** mỗi JVM và hệ thống có **8 instance**, tổng payload có thể gần **512 MiB** theo estimator. Nếu tăng lên **20 instance**, có thể gần **1.280 MiB**. Đó chưa là tổng heap thực, và Redis L2 còn lưu bản sao khác.

Nếu thêm L1 khiến mỗi node tăng GC pause hoặc phải nâng RAM/container size, hãy tính cả **chi phí JVM**, chi phí mạng Redis được tiết kiệm và hệ quả khi traffic bị phân bố trên nhiều replica.

## 17. Vì sao hit rate tốt chưa chứng minh chính sách phù hợp?

Giả sử hai cấu hình:

- **A:** `maximumSize(20_000)` giữ rất nhiều entry, request hit rate 94%.
- **B:** `maximumWeight(64 MiB)` giữ ít entry lớn hơn, request hit rate 90%.

Không đủ dữ liệu để kết luận A tốt hơn. Có thể A tốn hơn 600 MiB heap, khiến GC pause và p99 tăng; B tiết kiệm heap, nhưng cũng có thể bỏ một entry lớn rất nóng làm DB chịu nhiều tải.

Các chỉ số cần đặt cạnh nhau:

| Nhóm | Metric cần theo dõi | Tại sao |
| --- | --- | --- |
| Tỷ lệ hit | Request hit/miss theo endpoint | L1 có giảm read Redis/DB không? |
| Byte/cache work | Hit bytes, miss bytes, bytes fetched từ nguồn | Một hit lớn có thể tiết kiệm nhiều network hơn hit nhỏ |
| Eviction | `evictionCount`, `evictionWeight`, removal cause | Có churn do capacity hay không? |
| Dung lượng | Weighted size, estimated entry count, heap live | Weight có phản ánh memory không? |
| JVM | Heap occupancy, allocation rate, GC duration | Cache có làm ứng dụng chậm hoặc OOM? |
| L2 | Redis GET/SET/DEL QPS, p95/p99, network | L1 giảm round trip bao nhiêu? |
| Nguồn chuẩn | DB lookup QPS, latency, connection pool | Eviction có đẩy tải xuống DB? |
| Độ mới | Stale-read rate, invalidation lag | TTL dài/hit rate cao có giữ sai dữ liệu? |
| Khả dụng | Timeout, fallback QPS, error rate | Cache miss có gây quá tải khi sự cố? |

**Request hit rate** trả lời bao nhiêu request được phục vụ từ L1; **byte hit rate** hoặc **saved load cost** trả lời lượng công việc tiết kiệm. Tối ưu một chỉ số mà làm xấu p99 hoặc correctness là tối ưu sai mục tiêu.

Tránh metric gắn nhãn cho từng key/user ID, vì cardinality lớn làm hệ thống quan sát bị quá tải. Có thể nhóm theo cache name, value-size bucket, endpoint và tenant class; giữ thông tin chi tiết trong trace/sampling có kiểm soát.

## 18. maximumSize/maximumWeight trong Spring Cache

Spring Boot có thể dùng Caffeine phía sau `@Cacheable`. Đơn giản hóa ví dụ:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    public CaffeineCacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productById");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats());
        return manager;
    }
}
~~~

Các import có thể gồm `org.springframework.cache.caffeine.CaffeineCacheManager`, `com.github.benmanes.caffeine.cache.Caffeine`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Configuration`, `org.springframework.cache.annotation.EnableCaching` và `java.time.Duration`.

Một service:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView findProduct(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

Khi mỗi replica có một CaffeineCacheManager local, **mỗi JVM có ngân sách `maximumSize(10_000)` riêng**. Với 10 replica, không có một ngân sách cluster-wide 10.000 entry; nhiều hot key có thể được nhân bản trên tất cả JVM.

### Muốn dùng maximumWeight trong Spring?

Có thể cung cấp builder Caffeine với `maximumWeight` và `weigher` đúng **kiểu value** cho cache cụ thể. Ví dụ thay thế dưới đây giả định cache chỉ chứa `ProductSnapshot` không null, thay vì dùng chung với service `ProductView` ở ví dụ `maximumSize` phía trên:

~~~java
@Bean
public CaffeineCacheManager weightedProductCacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager("productById");
    manager.setAllowNullValues(false);
    manager.setCaffeine(Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((Object key, Object value) -> {
                if (!(value instanceof ProductSnapshot snapshot)) {
                    throw new IllegalArgumentException("Unexpected cache value type");
                }
                return snapshot.estimatedWeightBytes();
            })
            .expireAfterWrite(Duration.ofSeconds(40))
            .recordStats());
    return manager;
}
~~~

**Cần kiểm tra kiểu value thực tế và chính sách cache null** khi dùng Spring Cache. `CaffeineCacheManager.setCaffeine` sử dụng builder nhận key/value kiểu `Object`, vì vậy đoạn ví dụ kiểm tra kiểu tại runtime trước khi cân. Với `setAllowNullValues(false)`, đường nạp không được trả null để cache; nếu cần biểu diễn không tồn tại, thiết kế một kiểu kết quả âm riêng và cân tương ứng thay vì ném lỗi ngoài ý muốn. Nếu cache manager tạo nhiều cache name có value khác loại, một `weigher` chỉ chấp nhận `ProductSnapshot` có thể không phù hợp. Thiết kế cache manager riêng, cấu hình per-cache hoặc adapter được kiểm chứng thay vì giả định một `weigher` áp dụng được mọi DTO.

Việc có cùng `RedisCacheManager` và `CaffeineCacheManager` không tự tạo một pipeline **Caffeine L1 → Redis L2 → DB**. `CompositeCacheManager` lựa chọn cache theo tên theo thứ tự manager, không mặc nhiên đọc L1 MISS thì tìm L2 và promote. Muốn đa tầng phải thiết kế đường đọc, TTL, invalidation và xử lý lỗi một cách rõ ràng.

### Chú ý proxy và self-invocation

Với Spring AOP thông dụng, lời gọi nội bộ cùng object có thể không đi qua proxy `@Cacheable`, dẫn đến phương thức được thực thi nhưng không hit cache; cấu hình dung lượng không thể sửa lỗi đó. Đo thực tế đường gọi trước khi kết luận policy `maximumSize` hoặc `maximumWeight` không hiệu quả.

## 19. Cache stampede: capacity eviction có thể tăng nạp trùng

Khi một hot key bị eviction do thiếu dung lượng, nhiều request có thể cùng MISS vào thời điểm nhạy cảm. Nếu dùng:

~~~java
ProductView product = cache.getIfPresent(key);
if (product == null) {
    product = repository.load(key);
    cache.put(key, product);
}
~~~

các thread có thể nạp cùng một key nhiều lần. Caffeine có API kết hợp:

~~~java
ProductView product = cache.get(key, repository::load);
~~~

`Cache.get(key, loader)` phối hợp việc nạp đồng thời theo key **trong cùng Caffeine cache instance**, tránh tự tạo global lock trong JVM. Nó không bảo đảm một lần nạp trên toàn cụm nếu có nhiều Spring Boot replica; Redis L2 hoặc phân tán thêm cơ chế load coordination khi cần phải được thiết kế riêng.

**Weight budget quá nhỏ** làm nhiều hot key bị đẩy ra, gây chuỗi MISS → loader → eviction → MISS. Single-flight giảm trùng lúc cùng miss nhưng không thay thế việc **cấp đủ capacity cho working set**. Cần đo `evictionCount`, loader latency, DB QPS, hit rate và p99 để tránh “chống stampede bằng lock” trong khi nguyên nhân gốc là cache liên tục thiếu chỗ.

## 20. Negative caching và các entry “không tồn tại”

Một ứng dụng có thể thường xuyên nhận key sai, ví dụ product ID không tồn tại. Nếu repository trả `null` và Caffeine không giữ kết quả đó, request lặp có thể gây **cache penetration**.

Một kiểu value phân biệt:

~~~java
public record LookupResult(boolean found, ProductSnapshot snapshot) {
    public static LookupResult missing() {
        return new LookupResult(false, null);
    }
    public static LookupResult present(ProductSnapshot p) {
        return new LookupResult(true, p);
    }
}
~~~

Khi cache `LookupResult.missing()` như **value không null**, cần weight cho entry âm:

~~~java
int weighLookup(String key, LookupResult value) {
    if (!value.found()) return 1;  // Có chi phí metadata; không dùng 0.
    return value.snapshot().estimatedWeightBytes();
}
~~~

Không nên dùng 0 cho mọi negative entry: nếu client sinh hàng triệu key sai khác nhau, chúng có thể tạo nhiều entry **không tiêu tốn weight**, làm tăng heap thực. Với `maximumWeight` theo byte, weight 1 cho negative entry cũng có thể đánh giá thấp key/metadata; hãy cân theo ngân sách và overhead ước lượng, cân nhắc **rate limiting**, admission hoặc cache âm riêng có `maximumSize`.

Khi bản ghi được tạo sau khi đã cache `NOT_FOUND`, phải invalidate giá trị âm ở các tầng liên quan. `maximumWeight` không làm negative cache tự cập nhật khi dữ liệu nguồn mới xuất hiện. Không biến timeout hoặc 403/404 do quyền thành negative result dùng chung.

## 21. Cache đa tầng: chọn weight cho L1 khác việc định cấu hình Redis maxmemory

~~~mermaid
flowchart LR
    Q["Request"] --> L1["Caffeine L1: maximumWeight"]
    L1 -->|"MISS"| L2["Redis L2: memory budget/eviction"]
    L2 -->|"MISS"| D[("Database / source")]
    D --> L2
    L2 --> L1
~~~

Caffeine L1 **trong heap JVM** và Redis L2 **ở server riêng** có hai ngân sách khác nhau:

- `maximumWeight` của Caffeine dùng tổng trọng số do `weigher` tính, theo từng JVM.
- `maxmemory` của Redis giới hạn tài nguyên ở phạm vi Redis theo cấu hình và có eviction policy riêng; nó không lấy weight từ Caffeine.
- TTL L1/L2 tính từ các thời điểm khác nhau; L1 có thể nạp lại một bản sao cũ từ L2 nếu invalidation hoặc logical expiry không đúng.
- Xóa entry Redis không tự xóa L1 của những JVM khác. Một local cache bị giới hạn dung lượng vẫn có thể trả **stale value**.
- Nếu L1 thiếu chỗ, request chuyển sang Redis; nếu Redis thiếu chỗ hoặc outage, request có thể dồn xuống DB.

Một mô hình QPS đơn giản: \(\lambda\) request/giây, \(h_1\) là tỷ lệ HIT L1, \(h_2\) là tỷ lệ HIT Redis **trong các request đã MISS L1**. Khi bỏ qua retry và coalescing:

\[
Q_{\mathrm{Redis}} \approx \lambda(1-h_1),
\qquad
Q_{\mathrm{DB}} \approx \lambda(1-h_1)(1-h_2).
\]

Giả sử \(\lambda=8{,}000\), \(h_1=0{,}75\), \(h_2=0{,}90\): khoảng **2.000 GET/s** tới Redis và **200 lookup/s** tới nguồn. Nếu giảm L1 budget làm \(h_1=0{,}50\), Redis GET có thể tăng lên **4.000/s**; DB load còn tùy conditional hit rate của L2. Không được lấy một hit rate Redis đo trên toàn bộ traffic cũ áp dụng máy móc cho tập miss mới.

### Độ mới là ràng buộc độc lập với dung lượng

Trong API chốt giá, tồn kho giữ hàng hoặc quyền truy cập, **không dùng kết quả cache để thay quyết định nguyên tử ở nguồn có thẩm quyền**. TTL, eviction hay weight chỉ chọn entry nào có khả năng được trả nhanh; chúng không chứng minh bản sao vẫn đúng khi nguồn thay đổi.

## 22. Kiểm thử: phải xác minh ngưỡng, cân nặng và hành vi người dùng

### A. maximumSize: giới hạn số entry, không giới hạn byte

1. Tạo cache `maximumSize(100)`, đưa vào những value có kích thước payload rất khác nhau.
2. Cho 1.000 key được đọc theo một phân bố nóng/lạnh có kiểm soát.
3. Dùng thống kê/maintenance phù hợp để quan sát cache giữ số entry gần ngân sách.
4. Đo heap và nhận xét số entry thấp không suy ra dùng ít byte.
5. Không viết test cứng rằng cache luôn chính xác 100 entry ở mọi thời điểm ngay sau `put` đồng thời.

### B. maximumWeight: nhiều entry nhỏ và vài entry lớn

1. Tạo cache có weight budget 10.000 đơn vị, `weigher` trả trọng số dựa trên payload.
2. Nạp nhiều item nhỏ và một vài item có trọng số bằng gần toàn bộ ngân sách.
3. Kiểm tra policy weighted size/evictions và điều gì còn được giữ sau khi maintenance hoàn tất.
4. Không assert cụ thể “entry lớn nhất luôn bị xóa trước” nếu chính sách không bảo đảm điều đó.
5. So cùng workload với `maximumSize`, đo hit rate, heap và số lượt load nguồn.

### C. Mutation sau put

1. Dùng một value mutable chứa list nhỏ, `weigher` dựa vào kích thước list.
2. `put` value, sau đó mutate list mà không gọi `put` lại.
3. Xác nhận weight đã ghi không tự theo sát kích thước nội dung mới.
4. Thay bằng immutable snapshot và `put` giá trị mới; quan sát weight được tính lại.
5. Thảo luận tác động tới thread safety và độ đúng của cache.

### D. Zero weight và kích thước quá lớn

1. Tạo weigher trả 0 cho mọi negative value.
2. Thử đưa rất nhiều key âm phân biệt; quan sát entry count/heap.
3. Thay bằng weight dương có overhead và policy admission/rate limit.
4. Thử một value lớn hơn toàn bộ ngân sách và ghi nhận retention/eviction theo provider.
5. Đảm bảo không diễn giải giới hạn weight thành giới hạn byte cứng.

### E. TTL và capacity cùng hoạt động

1. Nạp nhiều entry trong TTL dài nhưng vượt ngân sách; quan sát SIZE evictions.
2. Giữ ít entry hơn ngân sách nhưng cho TTL hết; quan sát expiration.
3. Tách removal cause thay vì gộp tất cả thành “hết TTL”.
4. Kiểm tra refresh không tự làm entry bất tử hoặc tăng ngân sách.

### F. Concurrency và loader

1. Cho 100 thread cùng MISS một hot key, dùng barrier điều khiển.
2. So `getIfPresent → load → put` với `cache.get(key, loader)`.
3. Đếm số lần repository được gọi, không chỉ kiểm tra kết quả cuối.
4. Lặp trên hai JVM nếu ứng dụng production nhiều replica; không giả định single-flight local là distributed.
5. Khi giảm capacity, kiểm tra số lần hot key bị eviction và source QPS.

### G. Spring Cache và nhiều instance

1. Chạy hai Spring Boot process dùng cùng cache name nhưng Caffeine local.
2. Chỉ warm key trên A; B vẫn MISS.
3. Kiểm tra `@Cacheable` có được intercept đúng và policy capacity có tác dụng.
4. Thêm Redis L2 nếu có, kiểm tra serializer, key prefix và invalidation.
5. Đo weighted heap theo JVM và hiệu ứng autoscale.

**Test phân biệt ba thứ:** việc ứng dụng trả dữ liệu đúng, chính sách capacity có giữ entry theo ngưỡng xấp xỉ, và hệ thống đạt mục tiêu latency/heap/source QPS. Một bài test chỉ nhìn `cache.estimatedSize()` không chứng minh cả ba.

## 23. Tình huống thiết kế: catalog có value từ 1 KiB tới 1 MiB

Một API catalog dùng **8 Spring Boot replica** với Caffeine L1, Redis L2 và database sản phẩm. DTO nhỏ có 1–4 KiB, bản mô tả lớn có thể 200 KiB, và kết quả tìm kiếm chứa nhiều sản phẩm có thể lên tới 1 MiB.

**Hiện trạng:** cache `maximumSize(20_000)`, hit rate cao lúc bình thường nhưng khi người dùng tìm kiếm nhiều, heap/GC tăng; vài Pod bị p99 chậm và có hiện tượng eviction của sản phẩm nóng sau khi quét dữ liệu.

**Phân tích:** giới hạn 20.000 entry không diễn tả chi phí của response 1 MiB. Việc dùng `maximumSize` không sai trong mọi ứng dụng, nhưng thiếu tương quan với byte của workload này. Tuy nhiên, chỉ chuyển sang `maximumWeight` cũng không tự chữa lỗi cache pollution hoặc dữ liệu stale.

**Phương án đề xuất để thử nghiệm:**

1. Phân loại key: **product summary**, **rich detail**, **search result**. Đo kích thước thực và tần suất tái sử dụng.
2. Dùng cache L1 riêng cho summary, cân nhắc `maximumSize` vì kích thước tương đối đồng nhất.
3. Với rich detail, dùng `maximumWeight` và estimator được hiệu chuẩn theo byte/heap; thêm giới hạn per-entry.
4. Cho search result lớn hoặc truy vấn chỉ dùng một lần **bypass L1** hoặc giữ ở L2 có điều kiện.
5. Tránh mutable value; `weigher` trả trọng số dương, tính nhanh, chống overflow.
6. Giữ TTL, invalidation sau commit, source version và chính sách negative result độc lập với capacity.
7. Từng JVM có budget riêng; tính khả năng autoscale từ 8 lên 20 replica.
8. Canary trên một phần traffic; so hit rate, evictedWeight, source QPS, Redis GET, heap, GC và p99, bao gồm đợt quét.
9. Kiểm tra cold start/Redis outage để không biến một cache L1 nhỏ thành đỉnh tải DB.
10. Chỉ mở rộng nếu lợi ích latency/chi phí vượt overhead code/monitoring và giữ được hợp đồng độ mới.

Không cam kết “dùng maximumWeight sẽ giảm RAM đúng 50%”: hiệu quả phụ thuộc cách ước lượng weight, admission, phân bố value, số replica và GC. Số liệu thực tế là điều kiện để chọn cấu hình.

## 24. Checklist chọn chính sách trước khi phát hành

~~~yaml
# Tài liệu mô tả thiết kế, không phải cấu hình Spring Boot chạy trực tiếp.
service: DATA_CACHING
cache: product-view-local
backend: caffeine-per-jvm
sourceOfTruth: product-service
keys:
  dimensions: [schemaVersion, tenantId, locale, productId]
values:
  immutableSnapshot: true
  weights:
    unit: estimated-payload-plus-overhead-bytes
    nonNegative: true
    zeroWeightAllowedByApplication: false
capacity:
  strategy: maximumWeight
  maxWeight: measured-from-memory-budget
  oversizedEntry: bypass-local-cache
  perReplica: true
lifecycle:
  ttl: bounded-by-freshness-contract
  invalidation: after-source-commit
  negativeResult: explicit-type-and-short-ttl
concurrency:
  localLoad: caffeine-get-with-loader
  distributedLoad: only-when-measured-necessary
observe:
  - estimated-entry-count
  - weighted-size
  - eviction-count-and-weight
  - removal-cause
  - heap-and-gc
  - request-p95-p99
  - redis-qps
  - source-qps
  - stale-read-rate
~~~

Câu hỏi rà soát:

1. **Value có kích thước đồng đều không?** Nếu có, `maximumSize` đủ đơn giản và hiệu quả?
2. **Weight là đơn vị gì?** Byte serialize, byte heap ước lượng hay điểm quy ước?
3. **Đã tính cả key/metadata và chống overflow chưa?** Có trường hợp weight bằng 0 hàng loạt không?
4. **Value có immutable không?** Nếu mutable, ai cập nhật lại weight và bảo vệ concurrent reads?
5. **Chính sách eviction có được hiểu đúng không?** Có tránh suy diễn “nặng nhất bị loại trước”?
6. **Ngưỡng có phải giới hạn cứng không?** Đã chừa heap headroom và admission threshold cho object lớn?
7. **TTL, invalidation và quyền truy cập có đúng không?** Size/weight không làm dữ liệu mới hơn.
8. **Mỗi JVM được bao nhiêu memory?** Đã nhân theo số instance và dự kiến autoscale?
9. **Có tránh cache pollution/batch scans không?** Cache hit có đáng chiếm memory?
10. **Đã đo trước/sau không?** Có benchmark hit, eviction, heap, GC, Redis QPS, DB QPS và p99?
11. **Caffeine có được dùng qua Spring Cache đúng không?** Cache manager, proxy, serializer, cache name, value type?
12. **Có failure test không?** JVM restart, cache miss dồn, nguồn lỗi, Redis outage và stale load?

## 25. Câu hỏi tự kiểm tra

1. `maximumSize(10_000)` thực chất giới hạn điều gì? Nó có bảo đảm heap không vượt một số byte không?
2. Vì sao 1.000 DTO nhỏ và 1.000 DTO lớn không nên được xem là có chi phí bộ nhớ giống nhau?
3. `maximumWeight` bắt buộc đi cùng thành phần nào, và kết quả của thành phần đó có nghĩa gì?
4. Có nên cấu hình cùng `maximumSize` và `maximumWeight` cho một Caffeine cache không?
5. Vì sao weight không nên được coi là “ưu tiên eviction”, hoặc là số byte heap đo tự động?
6. Một value đã `put` bị mutate làm list tăng từ 10 lên 10.000 phần tử. Weight sẽ thay đổi tự động không?
7. Tại sao `weigher` không nên trả 0 cho hàng triệu key NOT_FOUND mới?
8. Khi ước lượng byte bằng `int`, cần xử lý overflow bằng cách nào?
9. Sự khác biệt giữa `evictionCount`, `evictionWeight`, `estimatedSize()` và `weightedSize()` là gì?
10. TTL hết hạn và eviction do SIZE khác nhau ra sao? Có thể xảy ra cùng trong một cache không?
11. Vì sao `maximumWeight(64 MiB)` không đủ để kết luận heap cache luôn dưới 64 MiB?
12. Một Caffeine L1 theo từng JVM có được tính là budget toàn cụm chỉ một lần không?
13. Khi giảm `maximumWeight`, Redis GET và DB QPS có thể thay đổi thế nào?
14. Tại sao single-flight theo key giúp giảm load trùng nhưng không sửa được nguyên nhân cache quá nhỏ?
15. Trong Spring Cache, cùng cache name trên hai JVM có nghĩa dùng chung Caffeine data không?
16. Một danh sách search result 1 MiB chỉ được đọc một lần nên đi theo admission policy nào?
17. Hãy so hai cấu hình `maximumSize` và `maximumWeight` bằng workload có value nhỏ/lớn và giải thích metric chọn chiến thắng.

## 26. Kết luận: giới hạn đúng đơn vị, đo đúng hệ quả

**`maximumSize` và `maximumWeight` đều là cơ chế giới hạn dung lượng của Caffeine, nhưng bảo vệ những đại lượng khác nhau.** `maximumSize` phù hợp khi số lượng entry là đại diện đủ tốt cho mức tiêu thụ; `maximumWeight` hữu ích khi entry rất không đồng đều và ứng dụng có thể tính weight ổn định, nhanh, dương và tương quan với chi phí thật.

Điều quan trọng là **weight không phải heap byte được đo tự động**, không được tính lại khi value mutate tại chỗ và không phải thứ tự ưu tiên eviction. Các giới hạn là xấp xỉ trong môi trường concurrent, vì vậy cần headroom, per-entry admission, TTL, invalidation và đo GC/heap thực tế. Với ứng dụng nhiều replica, mỗi Caffeine instance giữ ngân sách riêng; Redis và Spring Cache chỉ bổ sung một tầng chia sẻ hoặc trừu tượng hóa, không tự đồng bộ các bản sao local.

Trong **DATA_CACHING**, hãy chọn giới hạn theo đặc điểm working set, rồi chứng minh hiệu quả qua **hit/miss, eviction, p95/p99, bộ nhớ, Redis QPS và DB QPS**. Một cache tốt không chỉ giúp request nhanh khi HIT mà còn phải tránh bùng bộ nhớ, duy trì độ mới, chịu được stampede và giữ đúng các bất biến nghiệp vụ.

**Chọn đúng đơn vị giới hạn và kiểm chứng nó bằng tải thực tế tốt hơn việc đặt một con số lớn rồi hy vọng Caffeine tự giải quyết mọi vấn đề dung lượng.**
