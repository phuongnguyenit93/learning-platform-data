# Ước lượng kích thước đối tượng và chi phí siêu dữ liệu

> **Chương:** Dung lượng và loại bỏ  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Tính toán ngân sách bộ nhớ thực tế cho cache, bao gồm dữ liệu, khóa, cấu trúc lưu trữ, metadata, các bản sao và chi phí vận hành trước khi quyết định TTL, admission và eviction.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kích thước payload**, **kích thước đối tượng trong JVM**, **bộ nhớ được cache cấp phát** và **bộ nhớ vật lý của tiến trình**.
2. Tách từng thành phần tiêu thụ dung lượng: key, value, metadata entry, cấu trúc chỉ mục, expire, serializer, buffer và các bản sao.
3. Ước lượng capacity dựa trên **số key đồng thời**, phân bố kích thước giá trị, dung lượng mỗi entry và hệ số dự phòng; không chỉ lấy kích thước JSON nhân tổng request.
4. Đo và kiểm chứng ước lượng trên Caffeine, Redis và hệ thống dùng Spring Cache.
5. Lựa chọn giữa giới hạn số entry, giới hạn trọng lượng và eviction theo ngân sách; nhận diện tác động của TTL và key cardinality.
6. Thiết kế thử nghiệm đo hit rate, memory, p95 latency, GC, tải nguồn và xử lý cache khi gần đầy.

Một cache giúp giảm độ trễ đọc và tải cơ sở dữ liệu, nhưng bộ nhớ cache là tài nguyên hữu hạn. Để kiểm soát dung lượng và tránh eviction gây giảm hit rate, trước tiên phải trả lời câu hỏi: **một entry thực sự chiếm bao nhiêu bộ nhớ, và sẽ có bao nhiêu entry cùng tồn tại?**

## 1. Payload size không đồng nghĩa memory footprint

Giả sử API trả về JSON dài 1.000 byte. Không thể kết luận 100.000 entry chiếm đúng 100 MB bộ nhớ:

- **Key** cũng chiếm dung lượng.
- Backend phải lưu **metadata** để tìm, hết hạn hoặc loại bỏ entry.
- Value trong JVM có thể là **đồ thị nhiều object**, không phải byte JSON.
- Redis lưu key/value theo **cấu trúc nội bộ** có overhead; allocator có thể phân mảnh.
- Có thể tồn tại **nhiều bản sao** giữa replica Redis và cache Caffeine ở từng instance.
- Bộ nhớ còn phục vụ thread, connection, buffer, persistence, runtime và GC.

Cần phân biệt các đại lượng sau:

| Đại lượng | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Logical data size** | Kích thước thông tin nghiệp vụ theo cách mô tả | Một DTO gồm tên, giá, trạng thái |
| **Serialized payload size** | Số byte sau khi encode cho cache/network | JSON UTF-8 1.000 B, Protobuf 640 B |
| **Key size** | Byte của định danh cache | Key Redis UTF-8 dài 72 B |
| **Entry footprint** | Key, value và chi phí gắn với entry trong cache | Nội dung cộng node/expire/index metadata |
| **Cache dataset size** | Tổng footprint của các entry đang lưu | 100.000 entry × footprint trung bình |
| **Process memory** | Bộ nhớ phục vụ toàn tiến trình | Redis used memory/RSS hoặc JVM heap + native |
| **Fleet memory** | Tổng tài nguyên các replica/tầng cache | Redis primary + replica + Caffeine của các JVM |

Những con số trên **không thay thế cho nhau**. Kích thước JSON là một phép đo hữu ích, nhưng chỉ phản ánh đúng loại value được lưu nếu cache thực tế cũng sử dụng biểu diễn JSON tương ứng.

## 2. Mô hình tính sơ bộ theo từng entry

Có thể bắt đầu bằng công thức:

\[
M_{\text{data}} \approx \sum_{i=1}^{K}
\left(B_{\text{key},i}+B_{\text{value},i}+B_{\text{entry-overhead},i}\right)
\]

Trong đó:

- `K` là số **entry cùng tồn tại**, không phải số lượt đọc mỗi ngày.
- `B_key` là dung lượng thực tế dành cho key.
- `B_value` là dung lượng value theo biểu diễn mà provider lưu.
- `B_entry-overhead` gồm metadata, chỉ mục, expiry hoặc cấu trúc cache liên quan.

Sau đó thêm chi phí ở mức cache/tiến trình và dự phòng:

\[
M_{\text{planned}}
\approx
M_{\text{data}} \times F_{\text{allocator/runtime}}
+ M_{\text{global-overhead}}
+ M_{\text{temporary-headroom}}
\]

Hệ số `F` chỉ là **giả định ban đầu** để dự trù; phải hiệu chỉnh bằng đo đạc. Không có một hệ số chung đúng cho mọi Redis version, JVM, kiểu dữ liệu hay mức phân mảnh.

Nếu các tầng/cache replica giữ bản sao độc lập, tính theo từng nơi:

\[
M_{\text{fleet}}
\approx \sum_{\text{instances}} M_{\text{cache instance}}
\]

Không lấy một con số `maxmemory` hoặc một heap size rồi coi đó là tổng chi phí của cả hệ thống.

### Điều cần ghi rõ trong mọi phép tính

1. Đơn vị: byte (B), KiB, MiB, GiB hay KB, MB, GB?
2. Số lượng entry **đồng thời** và phân bố theo tenant/loại dữ liệu.
3. Cách lưu giá trị: Java object, serialized bytes, JSON, Redis hash, string, v.v.
4. Có metadata expiry, version, checksum, timestamp hoặc wrapper riêng không?
5. Có bao nhiêu replica và tầng cache chứa cùng dữ liệu?
6. Giá trị dự phòng là giả định hay được đo từ production?

## 3. Phân biệt đơn vị thập phân và nhị phân

| Đơn vị | Số byte |
| --- | ---: |
| 1 KB | 1.000 B |
| 1 MB | 1.000.000 B |
| 1 GB | 1.000.000.000 B |
| 1 KiB | 1.024 B |
| 1 MiB | 1.048.576 B |
| 1 GiB | 1.073.741.824 B |

Ví dụ, 100.000 entry × 1.024 B = 102.400.000 B, tức **102,4 MB** hoặc xấp xỉ **97,66 MiB**. Khi bàn luận giới hạn heap hoặc Redis memory, phải thống nhất đơn vị để tránh thiếu ngân sách ngay từ bước lập kế hoạch.

**Lưu ý về byte và ký tự:** độ dài chuỗi Java `String.length()` tính số đơn vị UTF-16, không phải số byte UTF-8 của key trên Redis hoặc payload JSON. Một ký tự Unicode có thể tốn nhiều byte khác nhau tùy encoding. Không dùng số ký tự nhân một hệ số cố định để dự đoán kích thước key đa ngôn ngữ.

## 4. Đếm key đồng thời, không lấy tổng request làm số entry

Giả sử hệ thống nhận 1 triệu request/ngày:

- Nếu 90% request đọc lặp 1.000 key nóng, cache có thể phục vụ phần lớn request với working set nhỏ.
- Nếu gần như mỗi request dùng tổ hợp filter/user khác nhau, có thể tạo gần 1 triệu key dù số lượt đọc tương đương.

Khi tính dung lượng cần đo:

- **Distinct keys trong cửa sổ TTL** và số entry thực sự tồn tại tại cùng một thời điểm.
- Tốc độ key mới được thêm vào, tốc độ hết hạn/evict và số lần truy cập lại.
- Đỉnh số entry khi tải tăng, warm-up, job chạy theo lô hoặc phát hành version mới.
- Phân bố theo tenant, locale, phiên bản thuật toán, phân trang và bộ lọc.
- Entry âm (negative caching), placeholder và tombstone, nếu hệ thống giữ chúng.

Với tần suất tạo key mới xấp xỉ `λ` key/giây và TTL cố định `T` giây, trong tình huống lý tưởng **không eviction và hầu như không có key trùng**, có thể ước lượng:

\[
K_{\text{active}} \approx \lambda \times T
\]

Ví dụ 100 key mới/giây × 600 giây ≈ 60.000 entry. Công thức chỉ để lập giả thuyết: key trùng, refresh, eviction, expire-after-access, giờ cao điểm và giới hạn memory làm số thực khác đáng kể.

TTL 10 phút không có nghĩa bộ nhớ chỉ chứa “10 phút request”. Phải xét **tập key độc nhất trong 10 phút** và cách provider xử lý những entry đã hết hạn nhưng chưa được thu dọn vật lý.

## 5. Phân bố kích thước: vì sao không dùng một mẫu nhỏ rồi nhân lên?

Value thường không có cùng kích thước. Danh sách sản phẩm của tenant lớn có thể gấp hàng trăm lần tenant nhỏ; một báo cáo JSON có thể nhiều trường hơn kết quả tìm kiếm thông thường.

Ví dụ nhóm dữ liệu có:

- 90% entry có payload 1 KiB.
- 10% entry có payload 16 KiB.

Payload trung bình theo **số entry** là:

\[
0{,}9 \times 1 + 0{,}1 \times 16 = 2{,}5\ \text{KiB}
\]

Trong khi median/p50 chỉ 1 KiB. Nếu dùng `p50 × số entry`, phần payload bị ước lượng thiếu khoảng **2,5 lần** trong ví dụ này.

Nên thu thập:

| Thống kê | Ý nghĩa |
| --- | --- |
| Số key/entry | Quy mô thực của tập đang lưu |
| Mean/average bytes per entry | Dùng trong phép tính tổng dung lượng |
| p50/p95/p99 | Nhận diện entry lớn bất thường và biến thiên kích thước |
| Max / top-N lớn nhất | Tìm object gây áp lực bộ nhớ hoặc GC |
| Phân bố theo nhóm/tenant | Tránh gộp dữ liệu rất khác nhau thành một trung bình |
| Serialized size và resident footprint | Tách ảnh hưởng serializer khỏi cache/runtime overhead |

**Đừng dùng p95 như giá trị trung bình**: nhân tất cả key với p95 sẽ thường tạo ước lượng quá cao. Hãy dùng mean từ mẫu đại diện hoặc tổng kích thước đo trực tiếp; dùng p95/p99 để thiết kế giới hạn riêng cho entry lớn.

Lưu ý lấy mẫu theo **lượt đọc** sẽ thiên về hot key; lấy mẫu theo **key đang tồn tại** mới phản ánh tốt hơn dung lượng chiếm giữ. Nếu chọn mẫu theo request, phải nhận biết và hiệu chỉnh thiên lệch đó.

## 6. Key cũng tiêu thụ bộ nhớ và ảnh hưởng thiết kế

Một key logic:

```text
product:v3:tenant-42:product-17:vi-VN
```

Có thể chỉ vài chục byte khi encode UTF-8. Nhưng nếu chứa toàn bộ bộ lọc, danh sách ID, query string và timestamp chưa chuẩn hóa, key có thể dài hàng kilobyte.

Hai kiểu key thường gặp:

| Kiểu | Điểm mạnh | Chi phí cần quan sát |
| --- | --- | --- |
| **Direct key**: prefix + tenant + ID + locale | Dễ debug và invalidate theo ID | Độ dài tăng theo các thành phần |
| **Hashed key**: prefix + SHA-256/HMAC digest | Độ dài gần cố định với input dài | Chi phí canonicalization/hash; khó debug và có rủi ro nếu mã hóa input thiếu nghĩa |

Hash key có thể giảm **kích thước tên key** nhưng không giảm số lượng giá trị cache khi mỗi request vẫn mang đầu vào khác nhau. Nếu có 1 triệu bộ lọc khác nhau, digest của chúng vẫn có thể tạo 1 triệu entry.

Không đặt token, dữ liệu cá nhân hoặc thông tin bí mật vào tên key chỉ vì cache “nội bộ”. Redis key có thể xuất hiện trong log, công cụ debug hoặc backup. Khi cần ẩn input dễ đoán, cân nhắc HMAC và quản lý secret phù hợp; hash thường không phải là phương pháp bảo vệ thông tin nhạy cảm.

## 7. JVM: một object có thể lớn hơn dữ liệu logic nhiều lần

Với Caffeine hoặc một local cache trong JVM, value thường là object graph. Dung lượng thực phụ thuộc:

- **Object header** và alignment của JVM.
- **Reference/pointer** tới object khác, array, string.
- Các trường primitive, boxing như `Integer`/`Long`, wrapper và đối tượng lồng nhau.
- Bản sao của string/byte array, map/list nodes, array capacity còn trống.
- Kiểu JVM, cấu hình compressed references, độ rộng con trỏ và phiên bản JDK.
- Đối tượng khác còn tham chiếu tới cùng dữ liệu, dẫn đến chia sẻ thay vì nhân bản.

Ví dụ class có ba field trông rất nhỏ:

```java
record ProductDto(
    String id,
    String name,
    java.util.Map<String, String> labels
) {}
```

Nhưng giá trị giữ trong cache có thể tham chiếu:

```text
ProductDto
  +-- String id
  |     +-- byte[] / internal string storage
  +-- String name
  |     +-- byte[] / internal string storage
  +-- Map labels
        +-- internal table / entries
              +-- String key / String value
                    +-- storage arrays
```

Không thể suy total heap chỉ từ độ dài JSON hoặc số field khai báo.

### Shallow size, graph size và retained size

- **Shallow size:** kích thước trực tiếp của object, chưa tính object được tham chiếu.
- **Object graph size:** tổng các object có thể tới được từ root theo quy tắc đo, có thể gồm dữ liệu chia sẻ với nơi khác.
- **Retained size:** phần heap có thể được giải phóng khi bỏ một root/tham chiếu, tùy các đường tham chiếu khác.

Các khái niệm này khác nhau. Nếu 20.000 entry cùng trỏ tới một bảng từ điển bất biến dùng chung, không được lấy graph size của từng entry rồi cộng để kết luận toàn bộ từ điển được nhân 20.000 lần.

### String và bộ nhớ mã hóa

Trong các JDK hiện đại có **Compact Strings**, nhiều string dùng một byte cho mỗi ký tự thuộc tập Latin-1, trong khi string chứa ký tự khác có thể dùng biểu diễn hai byte/đơn vị UTF-16 bên trong. Nhưng Redis key/JSON UTF-8 dùng quy tắc byte khác. Vì vậy:

```java
String text = "Bàn gỗ";
int utf16Units = text.length();
int utf8Bytes = text.getBytes(
    java.nio.charset.StandardCharsets.UTF_8
).length;
```

Hai kết quả không nhất thiết bằng nhau, và **cả hai đều không phải kích thước heap đầy đủ của String**. Khi ước lượng, phải đo đúng nơi value được lưu.

## 8. Metadata trong cache là gì?

Một entry cần thông tin để tìm kiếm, quyết định hết hạn và eviction. Tùy provider và cấu hình, overhead có thể gồm:

1. **Chỉ mục:** hash table bucket, node, con trỏ/reference hoặc cấu trúc quản lý.
2. **Thông tin expiry:** thời hạn hoặc thời điểm cuối truy cập/ghi, và metadata liên quan.
3. **Eviction/admission:** cấu trúc duy trì thứ tự, thống kê truy cập, tần suất hoặc phân loại entry.
4. **Đồng bộ:** metadata cho quản lý concurrency, loader hay refresh.
5. **Version/projection:** revision, schema version, etag, tombstone, checksum do ứng dụng thêm.
6. **Allocator:** làm tròn kích thước block cấp phát và phân mảnh.
7. **Serializer:** type header, tên field, byte phân cách hoặc wrapper theo định dạng lưu.

Không phải mỗi backend đều có đúng **một object metadata** riêng cho mỗi mục. Một số cấu trúc chia sẻ overhead giữa nhiều entry, một số chỉ được cấp phát khi bật tính năng nhất định. Vì vậy nên đo **chi phí biên khi số entry tăng** cùng với kích thước của từng key.

### Ví dụ kích thước tăng theo số entry

Giả sử metadata và indexing tương đương trung bình 160 B/entry. Với 1.000 entry, phần đó chỉ khoảng 160 KB; với 1 triệu entry, nó đã là 160 MB **trước khi tính key và value**. Con số 160 B hoàn toàn là giả định minh họa, không phải thông số cam kết của Caffeine/Redis.

Ở các entry rất nhỏ, tỷ lệ metadata có thể vượt payload. Chẳng hạn value 40 B, key 50 B, overhead 160 B thì tổng 250 B: payload chỉ chiếm **16%** ước lượng mỗi entry.

## 9. Serializing một object: JSON, binary, nén và chi phí ẩn

Một Java DTO có thể được lưu trong Redis dưới dạng:

- JSON UTF-8.
- String hoặc byte array có encoding tự định nghĩa.
- Protobuf/MessagePack hoặc định dạng nhị phân khác.
- Hash với nhiều field Redis.
- Dữ liệu có nén.

Kích thước sẽ khác nhau ngay khi nội dung nghiệp vụ giống nhau. Ví dụ JSON lặp tên field, còn định dạng nhị phân thường giảm overhead cho cấu trúc lặp; tuy nhiên kết quả thực phụ thuộc schema và dữ liệu.

### Đo kích thước serialized payload bằng Java

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
ProductDto dto = loadRepresentativeProduct();

byte[] bytes = mapper.writeValueAsBytes(dto);
long serializedBytes = bytes.length;

System.out.println("Payload UTF-8 bytes: " + serializedBytes);
```

Các kiểu/hàm `ProductDto` và `loadRepresentativeProduct()` là giả định. Ví dụ đo **đầu ra từ ObjectMapper trong cấu hình cụ thể**, không đo toàn bộ Redis allocation hoặc footprint của object trong JVM.

Nếu cache provider dùng serializer khác, phải đo **đúng serializer đó** với các cấu hình type metadata, null handling, ngày giờ và compression thực tế.

### Compression có luôn tiết kiệm không?

Nén thường giảm số byte payload lớn, nhưng phát sinh CPU và allocation cho nén/giải nén, có thể tăng p95 latency hoặc làm tăng số buffer tạm. Với payload chỉ vài chục byte, header nén có thể làm giá trị **lớn hơn**.

Nên thử với phân bố payload thật và một ngưỡng nén phù hợp; so sánh:

- Số byte sau nén.
- CPU/latency encode và decode.
- Bộ nhớ buffer tạm khi traffic cao.
- Mức hit và số lần phải giải nén.
- Khả năng thay đổi schema và tương thích serializer.

Nén không giải quyết vấn đề **quá nhiều key ít được đọc lại**.

## 10. Caffeine: maximumSize khác maximumWeight

Caffeine cung cấp giới hạn theo **số entry** hoặc **trọng lượng đã định nghĩa**:

- `maximumSize(n)`: giới hạn về số entry, hữu ích khi kích thước value tương đối đồng đều.
- `maximumWeight(w)` kết hợp `weigher`: giới hạn theo một đại lượng do ứng dụng tính, thường là ước lượng số byte.
- `expireAfterWrite`/`expireAfterAccess`: giới hạn tuổi hoặc thời gian idle, **không thay thế** ngân sách dung lượng.

Nếu một entry nặng 100 KiB và một entry chỉ 100 B, giới hạn 10.000 entry không làm cho tổng dung lượng có thể dự đoán tốt.

### Ví dụ weight theo ước lượng byte

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;

long maxWeightBytes = 64L * 1024 * 1024;

Cache<String, byte[]> cache = Caffeine.newBuilder()
    .maximumWeight(maxWeightBytes)
    .weigher((String key, byte[] value) -> {
        long estimated =
            128L + // giả định overhead trung bình cho entry/key
            key.getBytes(StandardCharsets.UTF_8).length +
            value.length;

        // Weigher trả int; nên từ chối giá trị quá lớn trước khi cache.
        return Math.toIntExact(estimated);
    })
    .recordStats()
    .build();
```

**Quan trọng khi triển khai:**

1. `128L` chỉ là giả định để minh họa, cần hiệu chỉnh bằng đo heap.
2. `maximumWeight` giới hạn **tổng weight ước lượng**, không tự giới hạn chính xác tổng heap thực dùng. Caffeine còn có bộ nhớ quản lý, root references và overhead runtime.
3. Weight được tính khi entry được tạo/cập nhật theo cơ chế cache; nếu value là mảng hoặc object **bị sửa nội dung sau khi put**, weight không tự được điều chỉnh. Tránh mutable cached values hoặc copy khi cần.
4. Một value vượt giới hạn kiểu `int` của weigher hoặc quá lớn so với ngân sách nên được **không đưa vào cache** theo policy rõ ràng, thay vì trông chờ `Math.toIntExact` trong đường request.
5. Trọng lượng phải phản ánh byte giữ trong **heap cache**, không mặc định lấy số byte serialized của một DTO object mà không cộng chi phí object graph.
6. Caffeine dùng chính sách admission/eviction tối ưu theo tần suất/tính gần đây; `maximumSize` và `maximumWeight` không nên được diễn giải như một LRU thuần có dung lượng byte tuyệt đối chính xác từng thời điểm.

Giới hạn heap của cache phải nằm trong **ngân sách heap còn lại sau ứng dụng**, GC headroom và các buffer khác, không dùng toàn bộ `-Xmx` chỉ cho entry cache.

## 11. Đo heap JVM thay vì ước lượng mù

Đối với cache giữ Java objects, có thể dùng công cụ phân tích object layout như **Java Object Layout (JOL)** trong môi trường kiểm thử.

Ví dụ minh họa:

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

ProductDto dto = loadRepresentativeProduct();

System.out.println(ClassLayout.parseInstance(dto).toPrintable());
System.out.println(GraphLayout.parseInstance(dto).totalSize());
```

Đoạn code cần dependency JOL và các kiểu của ứng dụng. `ClassLayout` cho thấy layout trực tiếp; `GraphLayout` đi qua các object có thể tới được, nên số đo không nhất thiết bằng **retained size thực** của entry trong ứng dụng sống, nhất là khi có object được dùng chung.

### Phương pháp đo đáng tin hơn

1. Dùng dữ liệu **đại diện theo phân bố** chứ không chỉ một DTO nhỏ.
2. Warm-up JVM, tạo cache baseline rồi nạp một số lượng entry lớn đủ rõ tín hiệu.
3. Quan sát heap used sau khi hệ thống ổn định, heap dump hoặc object histogram khi có thể; tránh suy từ một lần `Runtime.totalMemory()-freeMemory()` thiếu kiểm soát GC.
4. So sánh gia tăng bộ nhớ giữa cache trống và cache đã nạp; tính cả key và cấu trúc index.
5. Lặp với mức cardinality tăng dần và theo các loại value khác nhau.
6. Ghi JDK version, cấu hình heap, compressed references, GC và serializer để dễ tái lập.

Một phép đo trong test microbenchmark cũng không tự đại diện cho production khi có nhiều thread, cấu hình refresh hoặc shared reference khác. Kết hợp đo riêng từng entry với telemetry của toàn process.

## 12. Redis: payload nhỏ vẫn có thể tốn nhiều bộ nhớ

Redis giữ key/value trong cấu trúc dữ liệu nội bộ. Memory footprint thay đổi theo:

- Loại key/value (string, hash, list, set, sorted set).
- Độ dài key và encoded value.
- Encoding nội bộ phù hợp cho dữ liệu nhỏ/lớn, số field/member.
- Expiry metadata và các cấu trúc indexing.
- Allocation rounding, fragmentation và phiên bản Redis.
- Buffer của client, replication, persistence và nền hệ thống.

Không có một hằng số “Redis luôn thêm N byte trên mỗi key” đúng cho mọi trường hợp. Có thể đo:

```redis
MEMORY USAGE product:v3:t42:p17
PTTL product:v3:t42:p17
INFO memory
MEMORY STATS
```

Ý nghĩa:

- `MEMORY USAGE key` trả ước tính số byte do **key và value** chiếm theo cách Redis tính cho key đang tồn tại, bao gồm các overhead liên quan; đây không phải toàn bộ RSS hoặc chi phí replica.
- Với collection phức tạp, `MEMORY USAGE` có tham số `SAMPLES` kiểm soát cách lấy mẫu phần tử; `SAMPLES 0` có thể duyệt đầy đủ hơn nhưng tốn công trên key lớn.
- `INFO memory` giúp xem `used_memory`, `used_memory_rss`, giới hạn memory và chỉ số liên quan. RSS có thể cao hơn used memory do allocator, fragmentation và nhiều yếu tố khác.
- `MEMORY STATS` giúp phân tích cấu trúc bộ nhớ; tên field cụ thể tùy phiên bản.
- `PTTL` cho biết TTL còn lại theo mili giây, **không** cho biết footprint của key.

### Vì sao MEMORY USAGE không khớp RSS?

Giả sử tổng các key được sampling ước lượng 120 MiB nhưng process RSS là 220 MiB. Phần chênh lệch có thể đến từ allocator, memory fragmentation, client buffers, replication buffers, runtime và memory chưa hoàn trả OS.

Không cộng toàn bộ RSS vào chi phí mỗi key rồi đồng thời cộng thêm hệ số fragmentation lần nữa. Hãy tách:

- **Dataset:** ước lượng từ key/value và số lượng key.
- **Global overhead:** thông tin server, connection, replication, persistence.
- **Allocator/fragmentation:** quan sát theo metrics cấp process.
- **Headroom cho peak:** khi RDB fork, AOF/rewrite hoặc tăng traffic, có thể xuất hiện chi phí tạm và copy-on-write tùy cấu hình.

Khi đặt `maxmemory` phải hiểu policy eviction, những loại memory có/không được tính vào giới hạn theo phiên bản và buffer nào có thể tăng khi replica chậm. `maxmemory` không phải cam kết rằng RSS của process sẽ không bao giờ vượt giá trị đó.

## 13. Redis: kiểu lưu trữ làm thay đổi footprint

Cùng một sản phẩm có thể lưu như một JSON string:

```redis
SET product:v3:t42:p17 "{\"id\":\"p17\",\"name\":\"Desk\"}" EX 300
```

Hoặc như hash:

```redis
HSET product:v3:t42:p17 id p17 name Desk
EXPIRE product:v3:t42:p17 300
```

Không có kết luận cố định rằng hash luôn nhỏ hơn JSON string. Nội bộ Redis có nhiều encoding và ngưỡng chuyển encoding tùy cấu hình/phiên bản; số field nhỏ, độ dài field và việc sửa từng field ảnh hưởng kết quả.

Nên đo bằng **cùng bộ dữ liệu mẫu**:

1. Ghi N key với cấu trúc JSON string, ghi tổng `MEMORY USAGE` theo mẫu.
2. Ghi dữ liệu tương đương vào một namespace riêng dưới dạng hash, đo tương tự.
3. So sánh khả năng đọc/ghi, serialization, độ trễ, TTL, cập nhật theo field và chi phí công cụ.
4. Dọn dữ liệu kiểm thử và bảo đảm không làm quá tải Redis production.

Với sản phẩm nhỏ, metadata theo key có thể chiếm tỷ trọng lớn; gộp nhiều item vào một key lớn có thể tiết kiệm chi phí key nhưng làm phức tạp TTL/eviction theo từng item, invalidation, truy xuất đồng thời và rủi ro hot key. Không gộp dữ liệu chỉ dựa vào memory footprint.

## 14. Spring Cache: abstraction không quyết định bộ nhớ

Trong Spring Cache, `@Cacheable` chỉ mô tả cách cache lời gọi method; việc lưu trên heap hay Redis nằm ở `CacheManager` và provider được cấu hình.

```java
@Cacheable(cacheNames = "product-details", key = "#tenantId + ':' + #id")
public ProductDto getProduct(String tenantId, String id) {
    return repository.findProduct(tenantId, id);
}
```

Nếu cấu hình Caffeine, value có thể nằm dưới dạng object graph JVM. Nếu cấu hình Redis, value được serialized theo serializer đang dùng. Vì vậy cùng một method và cùng tập request có thể có footprint khác nhau đáng kể.

Bảng kiểm tra cần đi theo **implementation thật**:

| Điều cần biết | Caffeine CacheManager | Redis CacheManager |
| --- | --- | --- |
| Value được lưu như gì? | Object/references JVM | Bytes/serialized structure |
| Giới hạn capacity | maximumSize hoặc maximumWeight tùy cấu hình | maxmemory + eviction policy + TTL, topology |
| TTL | expireAfterWrite/Access hoặc chính sách khác | Entry TTL theo Redis cache configuration |
| Metadata/index | Java objects và cơ chế Caffeine | Redis internal structures, expire |
| Bản sao | Mỗi JVM có local state riêng | Primary/replica Redis, cộng các L1 nếu có |
| Chi phí ngoài giá trị | GC pressure và heap quản lý | Network/serialization, buffers, fragmentation |

Đừng suy luận “đã dùng Spring Cache nên chỉ cần `cache.max-size=10000`” nếu provider không có cấu hình giới hạn tương ứng. Cần kiểm tra tên cache, policy, serializer và metrics thực tế sau khi startup.

## 15. Tính ví dụ từ mẫu và giả định minh bạch

Giả sử đang ước lượng một Redis L2 phục vụ nhiều tenant. Các số liệu **minh họa**:

| Biến | Giá trị |
| --- | ---: |
| Entry đang tồn tại ở mức cao điểm | 100.000 |
| Payload serialized trung bình mỗi entry | 1.024 B |
| Key trung bình | 64 B |
| Overhead/index/expire ước lượng | 160 B/entry |
| Hệ số runtime/fragmentation giả định | 1,30 |
| Số bản Redis có lưu dataset này | 2 |
| Các cache L1 trong JVM | Ước lượng riêng |

**Bước 1 — Một entry trước dự phòng:**

\[
B_{\text{entry}} = 1024+64+160=1248\ \text{B}
\]

**Bước 2 — Dataset của một Redis instance:**

\[
100000\times1248
=124800000\ \text{B}\approx119{,}0\ \text{MiB}
\]

**Bước 3 — Áp hệ số minh họa 1,30:**

\[
124800000\times1{,}30
=162240000\ \text{B}\approx154{,}7\ \text{MiB}
\]

**Bước 4 — Hai bản sao Redis:**

\[
2\times154{,}7\approx309{,}4\ \text{MiB}
\]

Đây mới là **ước lượng tổng footprint dataset ở hai bản** sau một hệ số giả định, chưa tính chính xác chi phí connection, replication buffers, persistence, peak, memory của hệ điều hành hoặc các cache L1.

**Bước 5 — Caffeine L1:**

Giả sử có 4 JVM, mỗi JVM giữ tối đa 20.000 entry, tổng footprint theo phép đo heap khoảng 1.740 B/entry:

\[
4\times20000\times1740
=139200000\ \text{B}\approx132{,}8\ \text{MiB}
\]

Tổng phần ước lượng dataset của Redis và Caffeine khi đó xấp xỉ **442,2 MiB**, nhưng phân bổ ở **nhiều tiến trình và máy khác nhau**. Không nên lấy 442,2 MiB đặt làm `maxmemory` của một Redis node; Redis node cần tính riêng theo dataset, overhead và headroom của nó.

**Bước 6 — Kiểm chứng:** nạp dữ liệu đại diện và đo `MEMORY USAGE`, `INFO memory`, heap/JFR, lượng key thực tế, eviction và tải cao điểm. Cập nhật các giả định 160 B và 1,30 bằng số liệu đúng provider.

## 16. Không chỉ memory trung bình: cần ngân sách cho đỉnh và thay phiên bản

Bộ nhớ cao điểm có thể lớn hơn trạng thái ổn định vì:

- **Cold start/warm-up:** nhiều key đồng thời được nạp, loader giữ payload/buffer tạm.
- **Phát hành schema hoặc version key mới:** entry version cũ và mới cùng tồn tại đến khi TTL/eviction.
- **Rebuild index hoặc precompute:** nhiều kết quả được tạo trước khi người dùng đọc.
- **Ghi hàng loạt:** tăng số key hoặc mở rộng payload.
- **Cache stampede:** nhiều request miss có thể giữ các bản dữ liệu/tác vụ nạp tạm trong bộ nhớ.
- **Redis persistence/fork:** có thể phát sinh copy-on-write hoặc buffer tạm tùy cấu hình.
- **GC:** heap cần khoảng trống cho cấp phát và chu kỳ thu gom, không thể thiết kế sát ngưỡng tối đa.

Một công thức lập kế hoạch mang tính định hướng:

\[
M_{\text{budget}} =
M_{\text{steady}} +
M_{\text{peak-transient}} +
M_{\text{safety-headroom}}
\]

Phải tính trên **từng process/node**, theo dung lượng vật lý hoặc giới hạn container tương ứng. Tránh coi 100% `-Xmx` hay `maxmemory` là ngân sách an toàn cho value.

Nếu cần dự phòng 30% theo quy ước “sử dụng tối đa 70% ngân sách”, cách tính là:

\[
M_{\text{available for dataset}} = 0{,}7\times M_{\text{allocated}}
\]

và `M_allocated = M_dataset / 0,7`. Phép chia này khác với việc cộng 30% dataset (nhân 1,30). Chọn rõ **định nghĩa headroom** để không đánh giá thiếu.

## 17. TTL và eviction tác động đến dung lượng khác nhau

TTL quy định vòng đời theo thời gian; eviction giới hạn dữ liệu khi cache cần giải phóng tài nguyên.

| Hiện tượng | Có thể xảy ra trước TTL? | Điều cần đo |
| --- | --- | --- |
| Entry bị eviction do capacity | Có | Eviction count và size/weight, hit rate |
| Entry hết TTL nhưng chưa được dọn vật lý | Có thể còn trong memory trong thời gian ngắn | Expiration/cleanup và footprint thực |
| Entry được refresh, TTL có thể thay đổi | Tùy provider/chính sách | Entry age, refresh load, stale age |
| Entry mới bị từ chối admission hoặc nhanh chóng bị loại | Có | Mức tái sử dụng, size distribution |
| Cache stampede sau nhiều entry hết hạn | Có | DB QPS, pending load và p95 latency |

**Giảm TTL** thường làm giảm số entry tồn tại nhưng tăng miss và tải nguồn. **Tăng TTL** có thể tăng hit rate nhưng tốn memory và làm lớn cửa sổ stale nếu không có invalidation đúng. **Giảm capacity** làm eviction nhiều hơn, có thể đẩy tải trở lại DB ngay cả khi key chưa đến hạn TTL.

Với Redis, cần chọn `maxmemory-policy` theo nhu cầu. Một số policy có thể evict key theo cơ chế như approximated LRU/LFU, có policy chỉ xét key đặt expiry, và `noeviction` có thể khiến thao tác ghi cần thêm memory bị từ chối khi đến giới hạn. Không coi Redis mặc định sẽ tự evict bất kỳ key nào để bảo đảm mọi cache put đều thành công.

## 18. Sizing theo lợi ích thật: hit rate, độ trễ và tải nguồn

Một cache 500 MiB với hit rate cao có thể đáng giá nếu nó giảm hàng chục nghìn truy vấn DB mỗi giây; ngược lại cache 5 GiB mà mỗi entry chỉ đọc một lần có thể gây tốn memory/GC mà ít lợi ích.

Khi thử các mức ngân sách `64, 128, 256, 512 MiB`, nên đo theo **cùng workload**:

- Cache hit rate và miss rate **theo loại dữ liệu**.
- Số lần gọi DB/API/thuật toán tránh được.
- p50/p95/p99 latency end-to-end.
- CPU, heap used, GC pause/allocation rate hoặc Redis used memory/RSS.
- Số eviction, kích thước entry bị loại và hot-key retention.
- TTL/refresh/invalidation và độ mới của dữ liệu.
- Tốc độ tăng key, bộ nhớ tối đa trong giai đoạn deploy/peak.

Một đồ thị thực tế có thể có điểm bão hòa: tăng budget từ 64 lên 128 MiB giúp hit rate từ 60% lên 90%, nhưng từ 256 lên 512 MiB chỉ tăng từ 95% lên 95,2%. Những con số này là **ví dụ giả định**; cần dùng trace hoặc A/B thử nghiệm để tìm ngưỡng phù hợp.

Không dùng hit rate làm thước đo duy nhất: có thể đạt hit rate 99% nhờ giữ dữ liệu rất cũ. Chính sách dung lượng phải đi cùng độ mới và tính đúng đắn.

## 19. Những lỗi ước lượng phổ biến

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Lấy JSON length làm heap size | Thiếu object headers, references và collections | Đo object graph và heap delta |
| Lấy tổng request làm số entry | Phóng đại hoặc đánh giá sai working set | Đếm distinct active keys theo TTL |
| Chỉ dùng median kích thước | Bỏ sót đuôi entry lớn | Dùng mean và phân bố p95/p99 |
| Bỏ key/expiry/index metadata | Thiếu capacity cho nhiều entry nhỏ | Đo per-key overhead, Redis MEMORY USAGE |
| Bỏ qua serialization | Value trong Redis có thể lớn hơn DTO tưởng tượng | Đo byte từ serializer thực tế |
| Cộng graph size của object dùng chung nhiều lần | Ước lượng thừa heap | Kiểm tra shared references và retained size |
| Coi maximumWeight là chính xác số byte heap | Đặt ngân sách sát Xmx, gây GC pressure | Dùng weight hiệu chỉnh và headroom |
| Quên replica và các L1 | Tổng footprint cluster vượt kế hoạch | Tính theo từng instance/tầng |
| Coi maxmemory là giới hạn RSS | Hết memory container dù cache dataset chưa chạm mức dự kiến | Theo dõi used_memory, RSS, overhead/buffer |
| Không tính peak/deploy version | Tăng đột biến memory khi rollout | Peak scenario và safety headroom |
| Chỉ tối ưu nén | Tăng CPU/latency mà key cardinality vẫn cao | Đo kết quả toàn pipeline |
| Giảm capacity nhưng không đo miss | Đẩy tải sang DB gây lỗi dây chuyền | So sánh p95, source QPS và eviction |

## 20. Quy trình thực hành lập capacity budget

Với một nhóm cache cụ thể, thực hiện theo thứ tự:

1. **Xác định giá trị cache thực tế:** lưu object hay byte array/JSON/hash? Một value gồm các field nào, có metadata version/TTL riêng không?
2. **Chọn đơn vị key:** tenant, locale, entity, filter, version; ước lượng cardinality và điều kiện tăng đột biến.
3. **Thu thập mẫu đại diện:** đo byte length, trung bình, p50/p95/p99, entry lớn nhất; phân tầng theo tenant/loại dữ liệu.
4. **Đo provider:** dùng JOL/heap delta cho Caffeine; dùng `MEMORY USAGE`, `INFO memory` và các số đo cấu trúc tương đương cho Redis.
5. **Tính cho từng tầng/replica:** nguồn các entry có trùng nhau hay không, tỷ lệ L1/L2, bao nhiêu bản sao cùng dữ liệu.
6. **Dự phòng peak:** rollout song song schema, cache warm-up, TTL change, replication buffers, persistence, GC.
7. **Đặt policy capacity:** Caffeine `maximumSize/maximumWeight` phù hợp; Redis `maxmemory/maxmemory-policy`; giới hạn entry lớn, admission, TTL và invalidation.
8. **Chạy thử tải thực tế:** đo memory/RSS/heap, GC, eviction, hit rate, p95/p99 latency và DB QPS.
9. **Điều chỉnh và cảnh báo:** ghi nhận tăng trưởng key và oversized entries, đặt ngưỡng gần đầy theo từng instance và tenant khi cần.
10. **Kiểm tra tính đúng đắn:** capacity eviction không được làm lộ dữ liệu tenant khác; cache miss phải nạp lại đúng và invalidation vẫn hoạt động.

### Phiếu ước lượng tối thiểu

| Trường | Ví dụ cần điền |
| --- | --- |
| Cache name/nguồn dữ liệu | `product-details` / PostgreSQL |
| Dạng value | JSON UTF-8 trên Redis; DTO object trên Caffeine |
| Key format | `product:v3:{tenant}:{id}:{locale}` |
| Active key p95/peak | Số entry tồn tại đồng thời ở giờ cao điểm |
| Mean serialized payload | B/entry từ sample thực |
| Mean resident footprint | B/entry từ provider đo thực |
| Entry key + metadata overhead | B/entry hoặc hàm ước lượng được hiệu chỉnh |
| Số Redis copies | Primary/replicas dự kiến |
| Số JVM L1 | Số instance và working set mỗi instance |
| Peak multiplier/headroom | Định nghĩa và bằng chứng quan sát |
| TTL/eviction/admission | Cấu hình riêng từng nhóm |
| Chỉ số nghiệm thu | Hit/miss, DB QPS, p95, stale age, RSS/heap, GC |

## 21. Bài thực hành: số lượng lớn nhưng payload không đồng đều

Giả sử một nhóm cache có các thông số **giả định**:

- 50.000 entry đồng thời.
- 80% entry có payload 512 B, 20% có payload 8.192 B.
- Key dài trung bình 70 B.
- Metadata/index/expiry ước lượng 180 B mỗi entry.
- Hệ số overhead/fragmentation tạm dùng 1,25.
- Redis triển khai một primary và một replica lưu cùng dataset.
- Mỗi JVM còn có Caffeine L1, nhưng hiện chưa có số đo footprint L1.

**Câu hỏi:**

1. Payload trung bình mỗi entry là bao nhiêu byte? Vì sao không nên dùng p50 để nhân toàn bộ 50.000 entry?
2. Ước lượng dataset của **một** Redis instance trước hệ số 1,25 bằng byte và MiB.
3. Sau khi nhân hệ số, một Redis instance cần bao nhiêu MiB cho phần ước lượng này? Hai bản sao cộng lại bao nhiêu?
4. Có nên kết luận đó là lượng RAM cần cấp chính xác cho Redis không? Cần thêm những chi phí nào?
5. Bạn sẽ đo thêm gì trước khi đặt Caffeine maximumWeight và Redis maxmemory?
6. Nếu 20% entry lớn chỉ được đọc một lần trước khi hết hạn, bạn thay đổi chính sách admission/TTL như thế nào?

### Gợi ý đối chiếu

**Câu 1 — Mean payload:**

\[
0{,}8\times512+0{,}2\times8192=2048\ \text{B}
\]

Vì 20% entry lớn, median 512 B không phản ánh tổng dung lượng.

**Câu 2 — Một entry và một Redis dataset:**

\[
B_{\text{entry}}=2048+70+180=2298\ \text{B}
\]

\[
M_{\text{raw}}=50000\times2298=114900000\ \text{B}
\approx109{,}6\ \text{MiB}
\]

**Câu 3 — Thêm hệ số giả định:**

\[
M_{\text{estimated}}=114900000\times1{,}25
=143625000\ \text{B}\approx137{,}0\ \text{MiB}
\]

Hai bản sao: xấp xỉ **274,0 MiB**, phân bổ trên hai Redis instance trước các overhead bổ sung.

**Câu 4 — Không phải RAM cấp phát cuối cùng:** còn memory cho process, client/replication buffers, persistence/fork, đỉnh tải, fragmentation thay đổi và safety headroom. Phải đặt memory budget **cho từng instance**, không cộng hai bản sao vào cấu hình của một node.

**Câu 5 — Đo thêm:** `MEMORY USAGE` từ sample đại diện, `INFO memory`/RSS, số key peak, p95/p99 payload, L1 heap delta/JOL, policy eviction, DB latency và hit rate theo size bucket.

**Câu 6 — Điều chỉnh:** thử chỉ cache các nhóm được đọc lại, từ chối entry quá lớn hoặc đặt TTL ngắn có lý do; đo giảm memory so với hit rate và DB QPS. Không tự động cấm mọi entry lớn vì một số entry lớn nhưng cực nóng có thể tiết kiệm tải nguồn rất nhiều.

## 22. Checklist trước khi chốt dung lượng cache

- [ ] Có số liệu **active keys** theo thời gian, không chỉ lượt đọc/tổng request.
- [ ] Có mean và p50/p95/p99 kích thước payload theo các nhóm khác nhau.
- [ ] Đã tính byte của key, value, metadata, expire/index và serialization.
- [ ] Đã phân biệt byte trên wire, JVM graph, retained heap, Redis used memory và RSS.
- [ ] Đã đo provider thực tế, ghi rõ phiên bản JDK/Redis/serializer.
- [ ] Đã tính mỗi replica Redis và mỗi instance Caffeine L1 riêng.
- [ ] Đã cộng buffer, peak, deploy rollover, persistence và GC headroom.
- [ ] Giới hạn `maximumWeight` được hiệu chỉnh bằng heap measurement.
- [ ] Cấu hình Redis `maxmemory-policy` phù hợp, đã test khi bộ nhớ gần đầy.
- [ ] Đã phân tích entry lớn, key cardinality, tenant skew và cache stampede.
- [ ] Đã thử nhiều mức capacity và so sánh hit rate, latency, source QPS, GC/RSS.
- [ ] Đã xác nhận eviction/expiry không làm sai tính đúng đắn và freshness.
- [ ] Có metric và cảnh báo cho memory growth, eviction storm và oversized entries.

## Kết luận

Kích thước một entry cache bao gồm nhiều hơn nội dung nghiệp vụ: **key, value, metadata, chỉ mục, expiry, serializer, allocator và chi phí runtime**. Trong cache phân tán, phải cộng thêm các bản sao và các tầng lưu ở mỗi instance. Một phép tính `số entry × JSON bytes` chỉ phù hợp làm ước lượng phần payload, không đủ để ra quyết định capacity.

Hãy lấy mẫu phân bố value, đo trên đúng Caffeine/Redis provider, tính ngân sách theo từng instance và để headroom cho tải đỉnh. Kết hợp giới hạn dung lượng, TTL, eviction, admission và đo hit rate, tải nguồn, độ trễ cùng mức độ stale. Đó là cách thiết kế cache có lợi ích vận hành thật mà vẫn kiểm soát bộ nhớ và tính đúng đắn.
