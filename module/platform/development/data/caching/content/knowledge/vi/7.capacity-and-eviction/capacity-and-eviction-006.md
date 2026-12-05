# Kết hợp độ mới truy cập với tần suất sử dụng

## 1. Vì sao cache phải quyết định giữ mục nào?

Trong chương **Dung lượng và loại bỏ** của module **DATA_CACHING**, vấn đề không chỉ là đặt TTL cho từng cache key, mà còn là lựa chọn **mục nào đáng giữ khi dung lượng có hạn**. Một key vừa được truy cập gần đây có thể chỉ xuất hiện một lần; một key được truy cập hàng nghìn lần hôm qua có thể không còn ai dùng hôm nay. Nếu chỉ quan tâm một trong hai tín hiệu, cache dễ giữ sai dữ liệu và làm tăng số lần phải đọc nguồn.

Hai tín hiệu cốt lõi:

- **Recency – độ mới của lần truy cập:** key được đọc hoặc sử dụng gần đây đến mức nào?
- **Frequency – tần suất sử dụng:** key được truy cập nhiều hay ít trong một khoảng quan sát?

**Độ mới truy cập không phải độ mới dữ liệu.** Một snapshot sản phẩm đã cũ vẫn có thể vừa được đọc cách đây một mili-giây. Ngược lại, một snapshot vừa nạp từ nguồn nhưng chưa được hỏi lại có thể có recency thấp. Recency/frequency phục vụ **quyết định giữ hay loại mục**, còn freshness/TTL/invalidation phục vụ **tính hợp lệ của nội dung**.

Giả sử bộ nhớ cache chỉ đủ ba sản phẩm:

- Sản phẩm A được truy cập liên tục trong buổi sáng nhưng vài phút gần đây không còn request.
- Sản phẩm B vừa có một request duy nhất do bot quét catalog.
- Sản phẩm C được hỏi đều đặn suốt ngày.

Khi D được yêu cầu, nên bỏ mục nào? Nếu bỏ A vì lâu không đọc, có thể hợp lý khi nhu cầu đã chuyển. Nếu bỏ C vì B vừa mới được đọc, dễ mất một mục có tần suất sử dụng cao. **Kết hợp recency và frequency giúp bảo vệ tập key thực sự có khả năng tái sử dụng**.

Sau bài này, bạn có thể:

1. Đọc được ưu/nhược điểm của **LRU, LFU và các cơ chế kết hợp**, đặc biệt W-TinyLFU.
2. Phân biệt **admission** (có nên đưa mục mới vào) với **eviction** (nên bỏ mục nào).
3. Hiểu chính sách loại bỏ của Caffeine và Redis, giới hạn của abstraction Spring Cache.
4. Chọn giới hạn dung lượng theo số mục hoặc trọng số, xử lý key nóng, quét tuần tự và thay đổi workload.
5. Đo **hit ratio, byte hit ratio, miss cost, latency, memory, eviction và tải nguồn** để điều chỉnh.
6. Giữ ranh giới rõ giữa eviction, TTL, invalidation, chống cache stampede và tính đúng đắn nghiệp vụ.

## 2. Bản đồ quyết định: còn chỗ, nhận mục mới hay phải loại mục?

Mỗi lần đọc cache dẫn tới một trong các nhánh:

~~~mermaid
flowchart TD
    A["Request tới key K"] --> B{"K có bản sao<br/>hợp lệ?"}
    B -->|Có| C["Cache hit: trả value"]
    C --> D["Cập nhật tín hiệu truy cập<br/>theo policy"]
    B -->|Không| E["Cache miss: nạp từ nguồn"]
    E --> F{"Có nên giữ<br/>K trong cache?"}
    F -->|Không| G["Trả kết quả nhưng<br/>không giữ K"]
    F -->|Có| H{"Có đủ chỗ?"}
    H -->|Có| I["Đưa snapshot K vào cache"]
    H -->|Không| J["Chọn mục để loại<br/>theo eviction policy"]
    J --> I
~~~

Đây là **sơ đồ khái niệm**. Mỗi provider hiện thực admission và eviction khác nhau: có provider đưa mục mới vào trước rồi loại mục khác; có provider dùng ước lượng lợi ích để quyết định có nhận mục mới hay không. Không nên xem mỗi mũi tên là lệnh API thực thi riêng.

Ba cơ chế thường bị nhầm:

| Cơ chế | Sự kiện khởi phát | Tiêu chí chính | Hệ quả |
| --- | --- | --- | --- |
| **Expiration** | Entry quá hạn TTL hoặc điều kiện thời gian | Thời gian kể từ ghi/truy cập theo cấu hình | Không còn là bản sao dùng được |
| **Eviction** | Cache phải giải phóng dung lượng hoặc thực thi chính sách loại bỏ | Recency, frequency, kích thước, tập ứng viên, policy | Có thể loại **trước khi TTL hết** |
| **Invalidation** | Dữ liệu nguồn được biết đã đổi, hoặc phải thu hồi bản sao | Sự kiện nghiệp vụ, version, thao tác evict chủ động | Bản cũ không nên tiếp tục được dùng |

Nếu cache mất một key vì eviction, lượt đọc kế tiếp có thể làm phát sinh một truy vấn database dù dữ liệu nguồn **chưa thay đổi**. Nếu key hết TTL, nguyên nhân là freshness policy; nếu bị invalidation, nguyên nhân là thay đổi nghiệp vụ. Để tối ưu đúng vấn đề, metrics phải cho biết miss đến từ đâu khi provider cho phép quan sát.

## 3. LRU: giữ các mục mới được dùng

**Least Recently Used (LRU)** ưu tiên loại mục có lần truy cập hợp lệ xa hiện tại nhất. Recency là một dự đoán về **tính cục bộ theo thời gian**: thứ vừa dùng có thể sớm được dùng lại.

Giả sử cache có ba ô, tất cả key cùng kích thước và ban đầu rỗng:

~~~text
Lượt truy cập:   A   B   C   A   D
Sau A:          [A]
Sau B:          [A, B]
Sau C:          [A, B, C]
Sau A:          [B, C, A]    # A mới được dùng nhất
Sau D:          [C, A, D]    # B ít được dùng gần đây nhất -> bị loại
~~~

Thứ tự trong ngoặc là từ **ít mới** đến **mới nhất**. LRU đơn giản, dễ giải thích và thường tốt khi working set có tính cục bộ theo thời gian.

### 3.1. Điểm mạnh

- Tự thích ứng khá nhanh nếu người dùng chuyển sang bộ key mới.
- Không cần giữ bộ đếm truy cập dài hạn cho mỗi key trong mô hình lý thuyết.
- Có tính trực giác cao: các mục chưa được sử dụng gần đây được ưu tiên nhường chỗ.

### 3.2. Điểm yếu: quét tuần tự làm trôi working set

Giả sử cache ba ô hiện giữ A, B, C; cả ba thường được hỏi trong hoạt động bình thường. Một báo cáo tuần tự đọc D, E, F, G – mỗi key chỉ dùng **một lần**:

~~~text
Trước quét:       A B C
Quét D -> E -> F -> G
Sau quét LRU:     E F G    # minh họa một LRU thuần túy
~~~

Khi request A, B, C quay lại, cả ba miss dù trước đó chúng có giá trị tái sử dụng cao. Đây là dạng **scan pollution**: dòng mục ít được dùng tái lấp đầy cache và đẩy hot set ra.

LRU cũng có thể loại một mục rất phổ biến nếu mục đó tạm thời không được truy cập trong cửa sổ gần nhất. Vì vậy, chỉ nhìn recency chưa đủ cho các hệ có cả **hot keys** và **one-off keys**.

## 4. LFU: bảo vệ các mục được sử dụng thường xuyên

**Least Frequently Used (LFU)** ưu tiên loại mục có số lượt sử dụng thấp theo cơ chế đếm của policy. Một mô hình LFU lý thuyết giữ bộ đếm nguyên cho mỗi key.

Giả sử bộ nhớ chứa A, B, C và lịch sử truy cập:

~~~text
Key:                A     B     C
Số lượt truy cập:  100     3     2

Key D mới được đọc một lần.
~~~

Một LFU lý tưởng thường ưu tiên giữ A vì nó được đọc nhiều hơn hẳn, trong khi LRU có thể bỏ A nếu nhiều request mới đến B, C, D gần đây.

### 4.1. Điểm mạnh

- Giữ những mục có bằng chứng tái sử dụng mạnh.
- Có thể chống tác động của một lượt quét tuần tự gồm các key chỉ đọc một lần.
- Phù hợp khi phân bố truy cập lệch: một số ít key chiếm phần lớn request.

### 4.2. Điểm yếu: lịch sử cũ có thể chi phối hiện tại

Giả sử A được hỏi 10.000 lần tuần trước, nhưng hôm nay tính năng liên quan đã ngừng sử dụng. Nếu bộ đếm tăng mãi mà không giảm hoặc quên lịch sử, A có thể tiếp tục thắng mọi mục mới vừa trở nên nóng. Đây là **cache pollution do lịch sử**.

Một policy LFU thực tế cần xem xét:

- **Frequency decay / aging:** giảm ảnh hưởng của các lượt truy cập quá xa trong quá khứ.
- **Thời gian cửa sổ đo:** đếm một giờ gần đây khác với đếm toàn bộ vòng đời key.
- **Tie-breaking:** khi tần suất bằng nhau, nên cân nhắc recency hoặc quy tắc khác.
- **Chi phí metadata:** các bộ đếm và cấu trúc theo dõi cũng chiếm bộ nhớ/CPU.

Không thể hiểu “LFU” là một thuật toán duy nhất bất biến giữa mọi thư viện: Redis dùng ước lượng tần suất có suy giảm; Caffeine phối hợp recency và ước lượng tần suất trong chính sách riêng.

## 5. Ghép recency và frequency: giữ mục có khả năng được dùng lại

### 5.1. Hai tín hiệu bổ sung cho nhau

| Trạng thái key | Recency | Frequency | Diễn giải thường gặp |
| --- | --- | --- | --- |
| Vừa được đọc một lần | Cao | Thấp | Có thể là key mới hoặc quét một lần |
| Được đọc đều trong ngày | Cao | Cao | Ứng viên đáng giữ |
| Từng rất nóng nhưng lâu không đọc | Thấp | Cao theo lịch sử | Có nguy cơ không còn phù hợp; cần aging |
| Hiếm và lâu không đọc | Thấp | Thấp | Ứng viên dễ bị loại |

Hệ thống không nhất thiết tính một điểm số tuyến tính kiểu `score = recency + frequency`. Thực tế thường dùng **nhiều vùng lưu trữ, admission policy, ước lượng tần suất và quy tắc thay thế** để cân bằng hai tín hiệu. Một điểm số cộng đơn giản cũng cần định nghĩa đơn vị, chuẩn hóa, hệ số và tuổi lịch sử nên không nên tự gắn nó cho Caffeine hay Redis.

### 5.2. Admission khác eviction như thế nào?

Giả sử cache đang đầy bởi A, B, C – các key này được dùng lặp lại. Request mới hỏi D đúng một lần.

- Chính sách **eviction** quyết định mục nào sẽ bị loại nếu cần chỗ cho D.
- Chính sách **admission** quyết định D có xứng đáng cạnh tranh chỗ với các mục hiện có hay không.

Một thuật toán chỉ biết eviction có thể nhận D rồi đẩy một hot key ra ngay. Chính sách có admission thông minh có thể giữ lại dữ liệu cũ hữu ích thay vì dành chỗ cho một key mới chưa có tín hiệu tái sử dụng. Tuy nhiên, nó vẫn cần cho key mới một cơ hội thể hiện mức độ nóng, nếu không ứng dụng sẽ kẹt mãi với working set cũ.

### 5.3. W-TinyLFU của Caffeine ở mức khái niệm

Caffeine kết hợp recency và frequency trong cơ chế loại bỏ theo kích thước, thường được mô tả bằng **Window TinyLFU**:

~~~mermaid
flowchart LR
    R["Key mới được truy cập"] --> W["Window: ưu tiên recency"]
    W --> A{"Đánh giá ứng viên<br/>bằng tần suất ước lượng"}
    A -->|Có lợi để giữ| M["Main space: phân vùng theo recency"]
    A -->|Kém ưu tiên| X["Bỏ ứng viên phù hợp chính sách"]
    M --> E["Eviction khi cần giới hạn dung lượng"]
~~~

Ở mức tư duy:

1. **Window** tạo cơ hội cho key mới và các thay đổi truy cập đột ngột, dựa nhiều vào recency.
2. **Bộ ước lượng tần suất** ghi nhận key nào được sử dụng lặp lại; một cấu trúc đếm gọn và cơ chế aging giúp tránh giữ lịch sử mãi mãi.
3. **Không gian chính** phối hợp admission theo frequency với thứ tự recency của các mục đang giữ, giúp giữ hot key mà vẫn thích nghi.
4. Khi vượt giới hạn, chính sách cân nhắc ứng viên và mục đang giữ để loại mục ít có lợi cho **workload gần đây**.

Đây là mô hình giáo dục, không phải sơ đồ ràng buộc mọi chi tiết triển khai, phân vùng hay thứ tự thao tác của từng phiên bản Caffeine. Với cache rất nhỏ hoặc dữ liệu có trọng số khác nhau, kết quả cụ thể cũng không được suy đoán chỉ từ sơ đồ.

**Điểm quan trọng:** Caffeine khi dùng giới hạn size/weight có cơ chế hiện đại nhằm kết hợp **recency + frequency**, không nên đơn giản mô tả là “một LRU chuẩn” hoặc “chỉ LFU”.

## 6. Bốn mẫu truy cập và chính sách phù hợp

### Mẫu A: hot set ổn định

Ví dụ 300 sản phẩm chiếm 70% request; ngoài ra có hàng chục nghìn sản phẩm hiếm.

**Nhận định:** frequency có ích để giữ 300 key nóng, recency hỗ trợ ưu tiên những key mới nổi. Caffeine dùng W-TinyLFU cho L1 local thường phù hợp để thử; Redis shared cache có thể cân nhắc policy thiên về LRU hoặc LFU theo dữ liệu vận hành.

### Mẫu B: quét danh mục theo trang

Một job đọc 50.000 key tuần tự mỗi đêm, mỗi key một lượt, trong khi API cần giữ 1.000 key phổ biến.

**Nhận định:** LRU thuần có thể bị ô nhiễm cache. Một policy có admission theo frequency, cách ly job hoặc **không cache đường quét** thường hiệu quả hơn. Đừng giả định mọi đường đọc database đều nên điền vào cùng cache người dùng.

### Mẫu C: hot set đổi theo chiến dịch

Trước 09:00, sản phẩm A nóng; sau 09:00, nhóm B–Z mới được truy cập dồn dập.

**Nhận định:** frequency lịch sử quá dài làm chậm thích nghi; recency và frequency aging giúp thay đổi working set. Có thể warmup một nhóm key được dự báo thật sự sẽ nóng, nhưng phải kiểm soát tải, TTL và số key nạp thừa.

### Mẫu D: giá trị lớn nhưng ít được dùng

Một entry báo cáo chiếm 5 MiB và chỉ có một request mỗi giờ; hàng nghìn entry nhỏ có cùng tổng byte nhưng được dùng thường xuyên.

**Nhận định:** giới hạn theo **entry count** có thể cho phép một mục lớn chiếm quá nhiều RAM. Cần chính sách weight, giới hạn kích thước value, phân cache riêng hoặc cân nhắc không lưu báo cáo lớn ở tầng local. Một eviction policy thông minh không bù được capacity sai đơn vị.

## 7. Đừng tối ưu tỷ lệ hit mà quên chi phí mỗi miss

Hai cache cùng có 90% hit có thể tiết kiệm tài nguyên rất khác nhau.

| Key | Chi phí nạp từ nguồn | Số lượt đọc sau nạp | Lợi ích nếu giữ |
| --- | ---: | ---: | --- |
| A | 2 ms | 100 | Tiết kiệm nhiều lượt nhỏ |
| B | 300 ms | 5 | Tránh được các truy vấn rất đắt |
| C | 10 ms | 1 | Lợi ích tái sử dụng thấp |

Nếu giữ A và B thay vì C, hệ thống có thể giảm tổng thời gian chờ nguồn dù C vừa được truy cập gần nhất. Nhưng phần lớn policy phổ biến không tự biết **chi phí nghiệp vụ của từng miss**; đó là thông tin bạn phải đo và có thể dùng để chia nhóm cache, precompute hoặc chọn admission.

Các thước đo bổ sung:

- **Request hit ratio:** `hits / (hits + misses)`, cho biết số request tránh được đường nạp.
- **Byte hit ratio:** tổng byte được phục vụ từ cache / tổng byte được yêu cầu trong điều kiện đo rõ ràng; hữu ích với nội dung kích thước khác nhau.
- **Miss penalty:** độ trễ và chi phí nguồn trên từng miss (DB query, CPU, network, external API).
- **Saved source load:** tổng lượt nạp nguồn thực tế tránh được trong cùng workload.
- **P95/p99 latency:** xác định miss hoặc cache thrashing có làm request chậm đột biến không.

Đừng tổng hợp hit ratio nhiều tầng bằng cách cộng đơn giản. Ví dụ 80% request hit Caffeine; trong 20% còn lại, 90% hit Redis. Khi đó **tỷ lệ request được giải quyết bởi cache** là:

~~~text
L1 hit:             80% toàn bộ request
L1 miss -> L2 hit:  20% × 90% = 18%
Phải đến nguồn:     20% × 10% = 2%
Tổng hit hai tầng:  98% request
~~~

Tính toán giả định mọi request đi theo đúng đường L1 → L2 → nguồn và không có refresh nền, invalidate hay retry phụ. Trên thực tế phải đo QPS nguồn để xác nhận.

## 8. Dung lượng không chỉ là số key

### 8.1. Mô hình footprint

Một cache cần chỗ cho:

~~~text
Tổng bộ nhớ ≈
  dữ liệu key + dữ liệu value
  + metadata cache/allocator/collection
  + các bản sao/serialization
  + khoảng trống, phân mảnh và chi phí runtime
~~~

Với **Caffeine**, key/value là object trên heap JVM (hoặc cấu trúc tham chiếu tới object khác); số byte thực còn phụ thuộc object header, alignment, graph lồng nhau và GC. Với **Redis**, key/value đã serialize cùng metadata, allocator overhead và các cấu trúc nội bộ; payload JSON 1 KiB không có nghĩa footprint đúng 1 KiB.

Nếu mỗi instance Java giữ cùng 10.000 key L1, tổng footprint local tăng theo số instance. Redis L2 có footprint khác vì dữ liệu được chia sẻ trên network, nhưng vẫn có chi phí serialization, replication và hạ tầng.

### 8.2. Giới hạn theo count và weight

| Cách giới hạn | Ưu điểm | Nguy cơ |
| --- | --- | --- |
| **Maximum entry count** | Đơn giản, dễ đặt, tốt khi value cùng cỡ | Một vài value lớn làm heap tăng mạnh |
| **Maximum weight/size estimate** | Sát chi phí tài nguyên hơn khi value không đều | Weigher có thể không chính xác, tốn CPU; không phải phép đo heap tự động |
| **Giới hạn byte thật ở store** | Hữu ích với Redis server-level capacity | Cần trừ overhead, phân mảnh, persistence, replication và headroom |
| **Tách cache theo lớp dữ liệu/tenant** | Tránh workload lớn lấn át nhóm quan trọng | Tăng phức tạp cấu hình, cân đối quota và vận hành |

**TTL và capacity giải hai bài toán khác nhau:** TTL giới hạn thời gian tái sử dụng theo policy; eviction giải phóng chỗ khi cần. Value chưa hết TTL vẫn có thể bị evict. Value đã expire có thể chưa được dọn vật lý ngay, tùy provider; không dùng thời điểm dọn để khẳng định freshness.

### 8.3. Trọng số phải ổn định

Nếu một `ProductSnapshot` có một list 100 phần tử ở lúc cache, sau đó list bị thêm 1.000 phần tử bằng cách sửa object dùng chung, trọng số mà cache ghi nhận lúc put có thể **không tự cập nhật** theo object mới. Ngay cả khi chỉ quan tâm count, mutable value vẫn có thể khiến cache trả dữ liệu sai.

Nên dùng **immutable snapshot**, ước lượng trọng số khi put/update, và thay thế toàn bộ value khi thay đổi. Không biến value cache thành một tập mutable được nhiều thread thêm/xóa tùy ý.

## 9. Caffeine: kết hợp recency và frequency trong cache JVM

Caffeine hỗ trợ cache local hiệu năng cao cho Java; khi cấu hình giới hạn dung lượng, chính sách chọn mục được thiết kế để tận dụng thông tin recency và frequency. Nó phù hợp với hot keys của một instance, nhưng **không chia sẻ nội dung giữa các JVM**.

### 9.1. Bắt đầu bằng giới hạn số entry

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();

ProductSnapshot value = cache.get(
    "catalog:v3:tenant:42:product:123",
    key -> loadImmutableProductSnapshot(key)
);
~~~

`ProductSnapshot` và `loadImmutableProductSnapshot` là thành phần cần có trong ứng dụng. Đoạn code minh họa cache value **không thể sửa tại chỗ**; các tham số TTL và size chỉ là điểm bắt đầu để thử nghiệm.

- `maximumSize(20_000)` giới hạn kích thước cache theo số entry xấp xỉ; khi cần loại mục vì kích thước, Caffeine dùng policy tích hợp hướng tới giữ dữ liệu hữu ích.
- `expireAfterWrite` quản lý thời gian hợp lệ của value; không làm Caffeine trở thành LRU hoặc LFU đơn thuần.
- `recordStats` cho phép lấy các thống kê hit, miss, load và eviction; nên đưa dữ liệu lên hệ thống metrics.
- `Cache.get(key, loader)` hỗ trợ phối hợp nạp cho cùng key trong một cache instance, nhưng không ngăn mọi dạng stampede đa node.

Kết quả chính xác khi hai key cạnh tranh chỗ **không phải hợp đồng công khai “key nào luôn thắng”** để unit test cứng; nên kiểm tra hiệu quả dưới workload thực tế và các invariant như giới hạn tài nguyên, độ mới, dữ liệu đúng.

### 9.2. Khi value có kích thước rất khác nhau

~~~java
Cache<String, ProductSnapshot> weighted = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, ProductSnapshot snapshot) ->
        estimateEntryWeightBytes(key, snapshot))
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();
~~~

Trong đó `estimateEntryWeightBytes` phải là hàm ứng dụng trả về **`int` không âm** theo hợp đồng weigher, ví dụ ước lượng bytes của key + serialized snapshot và metadata. Phải xử lý value rất lớn để không tràn số nguyên, lựa chọn ước lượng bảo thủ và kiểm thử. Đây là **trọng số do ứng dụng tính**, không phải bộ đo heap thực tế và không nhất thiết khớp bytes trên JVM.

Lưu ý:

- `maximumSize` và `maximumWeight` là **hai lựa chọn thay thế nhau**, không cấu hình đồng thời cho cùng một cache.
- Weight được tính khi entry được tạo/cập nhật; không trông đợi việc sửa mutable value làm trọng số tự tăng.
- Mục có weight vượt khả năng cache có thể không được giữ; request vẫn cần kết quả từ nguồn.
- Weigher phải đủ nhanh vì nó nằm trên đường ghi; nếu serialize toàn object graph chỉ để tính weight mỗi lần put, có thể làm giảm lợi ích cache.

### 9.3. Đọc số liệu, tránh “tối ưu cảm giác”

~~~java
import com.github.benmanes.caffeine.cache.stats.CacheStats;

CacheStats stats = cache.stats();

double hitRate = stats.hitRate();
long misses = stats.missCount();
long evictions = stats.evictionCount();
long approximateEntries = cache.estimatedSize();
~~~

Đây là snapshot thống kê tích lũy. Khi so sánh trước/sau hoặc giữa những khoảng thời gian, cần lấy **delta** với cùng cách lấy mẫu; một `evictionCount` tích lũy tăng không tự chứng minh tình hình đang xấu hơn.

Caffeine có thể chọn chính sách kích thước tự động theo workload trong giới hạn cấu hình; không nên ép mô tả nó thành một hàng đợi LRU có thứ tự tuyệt đối rồi dự đoán nạn nhân cụ thể. Nếu cần quan sát một số trạng thái policy, dùng API hỗ trợ của phiên bản thư viện đang triển khai và kiểm tra tài liệu tương ứng.

## 10. Redis: chọn eviction policy ở mức máy chủ

Redis thường là cache dùng chung giữa nhiều instance; khi vượt giới hạn `maxmemory`, hành vi phụ thuộc **maxmemory-policy** đang cấu hình. Những policy phổ biến:

| Policy | Tập key có thể bị xét loại | Nguyên tắc chọn |
| --- | --- | --- |
| `allkeys-lru` | Mọi key | Gần đúng LRU bằng phương pháp lấy mẫu |
| `allkeys-lfu` | Mọi key | Dựa trên ước lượng tần suất có aging |
| `volatile-lru` | Chỉ key có expire | Gần đúng LRU trong tập key có TTL |
| `volatile-lfu` | Chỉ key có expire | Ước lượng LFU trong tập key có TTL |
| `volatile-ttl` | Chỉ key có expire | Ưu tiên key có thời hạn còn lại ngắn hơn |
| `allkeys-random` | Mọi key | Chọn ngẫu nhiên; không sử dụng recency/frequency |
| `noeviction` | Không loại key để giải phóng chỗ | Các thao tác ghi cần thêm bộ nhớ có thể trả lỗi khi đạt giới hạn |

Tùy phiên bản Redis còn có biến thể policy khác; kiểm tra phiên bản và khả năng hỗ trợ trước khi cấu hình. **LRU/LFU của Redis là phương pháp ước lượng**, không nên suy từ tên policy rằng nó giữ thứ tự hoặc bộ đếm chính xác tuyệt đối.

### 10.1. Chọn `allkeys-lru` hay `allkeys-lfu`?

**Có thể bắt đầu đánh giá `allkeys-lru`** khi working set thay đổi theo thời điểm và recency dự đoán tốt nhu cầu tương lai. **Có thể đánh giá `allkeys-lfu`** khi traffic lệch nhiều về một số hot key và có các lượt quét một lần làm ô nhiễm cache. LFU của Redis sử dụng bộ đếm gần đúng và cơ chế suy giảm tần suất theo thời gian; các tham số như `lfu-log-factor` và `lfu-decay-time` (khi được hỗ trợ) ảnh hưởng mức độ thích nghi.

Đừng khẳng định LFU luôn tốt hơn LRU. Workload đổi nhanh, key có vòng đời ngắn, dữ liệu nhiều tenant hoặc giá trị kích thước khác nhau có thể khiến kết quả đảo chiều. Chỉ so sánh bằng **trace/workload tương đương** và QPS nguồn, tail latency, memory thực tế.

### 10.2. Chọn `volatile-*` khi nào?

Nhóm `volatile-*` chỉ xét các key có expiration. Nếu phần lớn dung lượng nằm ở key **không có TTL**, chính sách này có ít ứng viên để loại; khi không có key đủ điều kiện, Redis có thể không giải phóng được bộ nhớ để nhận ghi mới.

Nếu Redis đồng thời giữ dữ liệu quan trọng không được phép bị eviction, cách ly loại dữ liệu theo deployment/instance hoặc thiết kế store phù hợp có thể an toàn hơn việc dùng chung một kho và tin rằng TTL sẽ bảo vệ mọi bất biến.

### 10.3. Quan sát cấu hình và mức sử dụng

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
INFO keyspace
~~~

Đây là các lệnh **đọc thông tin**. Chúng giúp quan sát giới hạn, policy, bộ nhớ, số lần eviction, thống kê hit/miss và phân bố key theo database. Tên/chỉ số chi tiết phụ thuộc phiên bản và môi trường quản lý.

Muốn thử policy mới trong production, ưu tiên cập nhật cấu hình theo cách quản trị triển khai, test trên canary và bảo đảm khả năng rollback; tránh thay đổi tùy tiện một Redis đang giữ dữ liệu dùng cho session, rate limiting hoặc chức năng không chịu được eviction.

### 10.4. Redis có giới hạn byte, nhưng một value lớn vẫn có thể gây vấn đề

`maxmemory` xét bộ nhớ Redis dùng theo cơ chế quản lý của server, khác với số byte payload JSON. Khi cân đối dung lượng, phải để headroom cho allocator, phân mảnh, peak khi ghi, replication, persistence và overhead vận hành tùy kiến trúc. Một số thành phần bộ nhớ có thể có cách tính khác trong giới hạn eviction; cần quan sát số liệu thực thay vì lấy `maxmemory` bằng đúng RAM máy.

Policy LRU/LFU chọn theo **lượt dùng của key**, không mặc nhiên chọn theo chi phí nạp hay byte/value. Vì vậy, một cache có value rất không đồng đều có thể cần thêm giới hạn kích thước item ở application hoặc chia lớp dữ liệu.

## 11. Spring Cache: abstraction không thay chính sách của provider

Spring Cache cung cấp các annotation như `@Cacheable`, `@CachePut` và `@CacheEvict`. Chính sách giữ/loại entry đến từ **CacheManager và provider** thực tế.

Ví dụ ứng dụng Spring Boot dùng Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CachingConfiguration {
    @Bean
    CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummaries");
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats()
        );
        return manager;
    }
}
~~~

Ví dụ service sử dụng cache:

~~~java
@Service
class ProductQueryService {
    @Cacheable(
        cacheNames = "productSummaries",
        key = "'v3:tenant:' + #tenantId + ':product:' + #productId"
    )
    public ProductSnapshot summary(
        String tenantId, String productId
    ) {
        return repository.loadSummary(tenantId, productId);
    }
}
~~~

Đây là ví dụ khái niệm cần các thành phần `repository`, `ProductSnapshot`, imports và dependencies ứng dụng. Với Caffeine, mọi Spring bean trong **cùng JVM** dùng cache manager đó có thể chia sẻ cache local; các instance khác không tự nhìn thấy entry này.

Các điểm cần nhớ:

- `@Cacheable` giúp tránh gọi body method trên cache hit qua Spring proxy; **không đặt TTL hoặc LFU/LRU trên chính annotation**.
- `@CacheEvict` là invalidation theo key/namespace; không đồng nghĩa eviction vì thiếu dung lượng.
- `@CachePut` đưa value mới vào cache; value nên là immutable snapshot để tránh mutation ngoài ý muốn.
- Gọi method được annotate từ **cùng object** (self-invocation) thường không qua proxy, nên không kích hoạt interception như kỳ vọng.
- Nếu provider là Redis, eviction policy thuộc Redis server; cấu hình Caffeine ở ví dụ trên không tác động Redis.
- Hai CacheManager đặt cạnh nhau không tự tạo một cache nhiều tầng L1 Caffeine → L2 Redis. Hệ nhiều tầng cần được thiết kế và kiểm tra riêng.

## 12. Làm sao chọn policy cho nhiều tầng mà không tự tạo thêm tải?

Một luồng phổ biến:

~~~text
Client → API → Caffeine L1 → Redis L2 → Database
~~~

Một gợi ý phân vai:

| Tầng | Quyết định chủ yếu | Rủi ro |
| --- | --- | --- |
| Caffeine L1 theo instance | Giữ tập key đang nóng tại instance bằng policy recency/frequency, giới hạn heap | Các JVM có hot set khác nhau, bộ nhớ bị nhân bản |
| Redis L2 dùng chung | Giữ working set cấp cụm; policy LRU/LFU và maxmemory | Eviction đồng loạt làm miss về DB, key lớn lấn át dung lượng |
| Database | Nguồn chân lý, tạo snapshot và xử lý giao dịch | Miss tăng đột biến, truy vấn đắt, lock contention |

### Tình huống: L1 eviction không nhất thiết là lỗi

Một key bị loại khỏi L1 nhưng vẫn hit Redis. Request chỉ chịu thêm round trip mạng, **không phải truy vấn DB**. Nếu L1 hit ratio giảm từ 90% xuống 85% nhưng Redis vẫn giữ hot set và heap/GC cải thiện, tổng latency/tài nguyên có thể tốt hơn. Không nên cố nâng L1 size vô hạn để đưa hit ratio về 100%.

### Tình huống: L2 eviction có thể đẩy toàn bộ tải về DB

Nếu Redis loại một hot key, nhiều instance có thể cùng miss L1 rồi miss L2, tạo **cache stampede**. Giới hạn concurrency tại loader, single-flight theo key trong JVM và cơ chế phối hợp cấp cụm khi cần; đồng thời theo dõi nguồn, timeout và retry budget.

### Tình huống: TTL xuyên tầng

Recency cao giúp giữ một entry trong cache, **không làm nội dung ấy mới hơn**. Nếu Redis snapshot đã tồn tại 115 giây với hard deadline 120 giây, Caffeine không nên cấp lại TTL 60 giây rồi phục vụ đến 175 giây khi nghiệp vụ chỉ cho phép 120 giây. Cần carry `freshUntil` hoặc revision/absolute deadline và giới hạn TTL L1 bằng thời gian hợp lệ còn lại.

**Ba trục độc lập:** giữ đúng key bằng chính sách recency/frequency, giữ đúng tuổi bằng TTL/invalidation, giữ đúng nội dung bằng key scope và nguồn chân lý.

## 13. Bài toán đa tenant: key nóng của một nhóm có thể lấn át nhóm khác

Giả sử một Redis chung phục vụ tenant A có 90% traffic và tenant B có 10%. Một policy dựa trên frequency toàn kho có thể ưu tiên rất nhiều entry của A vì chúng được đọc nhiều hơn, làm B thường xuyên miss. Điều đó không nhất thiết sai với mục tiêu **tối ưu tổng số hit**, nhưng có thể vi phạm SLO hoặc phân bổ tài nguyên theo hợp đồng cho tenant B.

Các giải pháp cần cân nhắc:

1. Đo hit/miss, bytes và DB QPS **theo nhóm tenant** bằng metrics có cardinality kiểm soát, không đưa thông tin nhạy cảm vào label.
2. Quy định mục tiêu tối ưu: **hit ratio tổng**, **p99 từng tenant**, **chi phí hạ tầng**, hay một mức công bằng tối thiểu.
3. Chia cache theo loại dữ liệu, instance hoặc namespace được quản trị phù hợp, kèm capacity budget/quota khi cần.
4. Hạn chế kích thước value cực lớn, long-tail key không có tái sử dụng và các job scan tác động tới shared cache.
5. Không đánh đổi việc cache nhầm quyền giữa tenant để tăng hit ratio: key phải phân vùng chính xác các dữ liệu riêng biệt.

Việc thêm prefix tenant vào key **không tự tạo quota dung lượng cho tenant đó**. Redis eviction policy nhìn vào key của cả deployment theo policy cấu hình; nếu cần cô lập dung lượng thật, phải thiết kế tầng quản trị hoặc kho tách biệt phù hợp.

## 14. Đo sự kết hợp recency/frequency bằng workload thật

### 14.1. Metrics cần theo dõi

| Metric | Ý nghĩa | Cách diễn giải thận trọng |
| --- | --- | --- |
| `hitRate`, `missCount` theo cache | Mức độ tái sử dụng | So sánh cùng traffic và thời gian; tránh đọc tổng tích lũy như tốc độ |
| `evictionCount`, eviction weight | Cache đang loại bao nhiêu mục vì capacity | Eviction tăng có thể bình thường khi workload lớn; xem tác động tới miss/DB |
| Expiration / invalidation events | Key rời cache vì freshness hay nghiệp vụ | Không quy mọi miss về “policy LRU tệ” |
| Redis `used_memory`, `maxmemory`, allocator fragmentation | Áp lực dung lượng | Key/value overhead và headroom có thể lớn hơn payload |
| JVM heap, GC pauses, cache estimated size | Chi phí local cache | Đừng tăng maximumSize chỉ dựa vào hit ratio |
| p50/p95/p99 của lookup/API | Trải nghiệm thực | Tail latency miss có thể tăng khi cache đầy |
| DB QPS, CPU và read latency | Tải nguồn sau cache | Mục tiêu quan trọng hơn một con số hit đơn lẻ |
| Byte hit ratio và value size distribution | Tác động entry lớn | Count hit cao có thể ít tiết kiệm byte hoặc ngược lại |
| Top keys, repeat reads, scan rate | Đặc tính recency/frequency | Thu thập mẫu/aggregate có kiểm soát; không log dữ liệu cá nhân |
| Staleness/revision mismatch | Tính đúng đắn dữ liệu | Chính sách eviction không thay được freshness |

### 14.2. Phép thử so sánh policy

Đối với Redis, để so sánh `allkeys-lru` và `allkeys-lfu` trong môi trường thử hoặc canary:

1. Giữ giống nhau giới hạn bộ nhớ, TTL, key/value schema, tập dữ liệu và đường nạp.
2. Phát cùng **trace truy cập** đã được lọc dữ liệu nhạy cảm hoặc chạy trên traffic tương đương, gồm cả giờ cao điểm.
3. Ghi riêng giai đoạn cache **cold/warm**, có thể xem sau warmup ổn định thay vì lấy luôn kết quả đầu tiên.
4. Đưa vào trace cả hot set, one-off scan, đổi hot set theo giờ và giá trị lớn/nhỏ.
5. So sánh p95/p99, DB QPS, hit/byte hit, eviction, memory, lỗi và tính đúng đắn.
6. Xác nhận một policy mới thực sự làm tốt hơn **mục tiêu tổng thể**; rollback khi latency hoặc fairness xấu đi.

**Tại sao cần trace gần thật?** LRU có thể thắng nếu hot set đổi rất nhanh, LFU có thể thắng khi nhiều scan một lần, nhưng workload hỗn hợp còn chịu tác động của byte/value, TTL và cách làm nóng cache. Không thể chọn bằng bảng ưu/nhược chung mà bỏ qua traffic thực.

### 14.3. Một tín hiệu của cache thrashing

Nếu mỗi lần request A → B → C → D đều gây miss vì cache chỉ chứa ba mục, cùng chuỗi lặp liên tục sẽ **đẩy chính những mục sắp cần lại** ra ngoài. Với LRU thuần:

~~~text
Capacity = 3
Trace = A B C D A B C D A B C D ...
Sau vòng đầu, nhiều truy cập tiếp theo tiếp tục miss.
~~~

Tăng capacity lên bốn mục có thể giúp rất nhiều nếu bốn key luôn được lặp lại. Nhưng nếu trace thực tế gồm hàng triệu key chỉ dùng một lần, tăng gấp đôi capacity có thể chỉ tốn RAM. Hãy phân tích working set size, reuse distance, kích thước value và phân bố lượt đọc trước khi mở rộng.

## 15. Những sai lầm khi diễn giải recency và frequency

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “LRU luôn loại key ít giá trị nhất” | Key không đọc gần đây có thể từng rất nóng và sắp được dùng lại |
| “LFU luôn tối ưu hơn vì biết số lần truy cập” | Tần suất quá khứ có thể không còn phản ánh nhu cầu hiện tại; cần aging và phù hợp workload |
| “W-TinyLFU nghĩa là luôn giữ key có count cao nhất” | Caffeine phối hợp recency, frequency và admission; kết quả không tương đương LFU thuần |
| “Key vừa được đọc nên chắc chắn có dữ liệu mới” | Recency của truy cập khác freshness của bản sao; TTL/invalidation xử lý độ mới |
| “Cache có TTL nên không cần eviction” | Bộ nhớ có thể đầy trước khi mọi key hết hạn |
| “TTL ngắn giải quyết thiếu dung lượng” | Có thể giảm thời gian giữ, nhưng tăng miss và tải nguồn; cần capacity & policy phù hợp |
| “Redis `volatile-lru` sẽ loại được mọi key” | Chỉ xét key có TTL; không có đủ ứng viên thì write có thể thất bại |
| “Spring `@Cacheable` quyết định policy LRU/LFU” | Chính provider thực thi chính sách |
| “Hit ratio 99% luôn có nghĩa hệ thống tối ưu” | Cần đo miss penalty, p99, CPU/DB QPS, memory và dữ liệu stale |
| “Mỗi tenant có prefix key là đã có quota” | Prefix giúp cách ly tên và ngữ nghĩa; không tự tách dung lượng |

## 16. Bài thực hành: thiết kế cache danh mục chịu scan và hot set đổi theo giờ

Hệ thống Spring Boot có **6 API instances**, mỗi instance dùng Caffeine L1; Redis L2 dùng chung. Database là nguồn chân lý. Bạn nhận được số liệu giả định:

| Dữ liệu | Quy mô | Truy cập | Chi phí miss | Kích thước value |
| --- | ---: | --- | ---: | ---: |
| 500 sản phẩm phổ biến | 500 key | Chiếm 70% lượt xem | 30 ms DB | Trung bình 2 KiB |
| 100.000 sản phẩm ít phổ biến | 100.000 key | Mỗi key thỉnh thoảng được hỏi | 30 ms DB | Trung bình 2 KiB |
| Báo cáo phân tích | 800 key | Một job quét mỗi đêm | 300 ms DB | 0,5–5 MiB |
| Dữ liệu giá theo tenant | 30.000 key | Có giờ cao điểm riêng | 20 ms DB | 1–4 KiB |

Giả định L1 hiện dùng `maximumSize=10_000`, L2 có ngân sách memory hữu hạn. Sau khi job báo cáo chạy, tỷ lệ hit của catalog giảm, DB QPS tăng và API p99 xấu đi.

### Nhiệm vụ

1. Giải thích **vì sao một lượt quét** có thể đẩy hot keys ra nếu dùng LRU đơn giản; nêu cách frequency/admission có thể giúp.
2. Chọn nhóm nào nên dùng chung cache, nhóm nào nên tách cache hoặc không điền cache ở đường scan; giải thích bằng kích thước và tần suất tái sử dụng.
3. Đề xuất **Caffeine `maximumSize` hoặc `maximumWeight`** cho L1; nêu cách đo footprint thay vì lấy 2 KiB payload làm heap footprint tuyệt đối.
4. So sánh `allkeys-lru` và `allkeys-lfu` cho Redis dưới cùng bộ trace, bao gồm khung giờ hot set chuyển từ nhóm sản phẩm A sang nhóm B.
5. Thiết kế TTL, invalidation và revision cho giá theo tenant; chứng minh recency/frequency **không** bảo đảm giá mới hay quyền dùng chung.
6. Khi Redis evict một hot key và 6 instance cùng miss, đề xuất single-flight, bounded loading và fallback để không dồn request vào database.
7. Lập dashboard gồm hit/miss L1/L2, eviction, byte hit, p99, DB QPS, heap/GC, Redis memory, stale reads và metric theo tenant.

### Gợi ý kết quả cần kiểm tra

- Nếu job báo cáo đọc hàng trăm value cỡ MiB mà chúng gần như không được dùng lại, cache chung có thể bị lấn át dù job chạy hợp lệ. Cân nhắc **đường đọc không populate cache**, cache tách biệt hoặc capacity riêng cho báo cáo.
- Nếu hot set đổi theo sự kiện lúc 09:00, chỉ dựa vào count tích lũy của quá khứ sẽ chậm thích nghi. Đo sau thời điểm chuyển workload, chú ý frequency aging và khả năng tạo cơ hội cho key mới.
- Nếu tăng L1 lên rất lớn khiến GC xấu đi, hit rate cao hơn chưa chắc cải thiện latency tổng; có thể để một phần miss L1 hit Redis.
- Khi value có kích thước khác biệt lớn, đếm entry không phản ánh đúng áp lực bộ nhớ; cân nhắc weight hoặc phân vùng.

### Câu hỏi tự kiểm tra

1. Vì sao một key vừa được truy cập vẫn có thể bị loại, còn key ít mới hơn vẫn được giữ?
2. Khi nào recency hữu ích hơn frequency? Khi nào frequency giúp tránh scan pollution?
3. Admission và eviction khác nhau thế nào?
4. Vì sao W-TinyLFU không đồng nghĩa LRU hoặc LFU thuần?
5. `allkeys-lfu` và `volatile-lfu` của Redis khác nhau ở tập key nào được phép loại?
6. Tại sao thay `maximumSize` bằng `maximumWeight` mà không kiểm tra weigher và phân bố value có thể dẫn đến kết luận sai?
7. Vì sao policy eviction tốt vẫn không giải quyết được TTL/invalidation hoặc cache stampede?

**Tiêu chí hoàn thành:** bạn có thể dùng recency và frequency để **giải thích chính sách giữ mục có giá trị tái sử dụng**, phân biệt admission/eviction, chọn giới hạn dung lượng theo workload thực tế, triển khai và quan sát Caffeine/Redis qua Spring Cache, đồng thời kiểm soát freshness, invalidation và tải nguồn. Đó là cách cache tăng hiệu quả trong **DATA_CACHING** mà không đánh đổi tính đúng đắn hay dung lượng hệ thống.
