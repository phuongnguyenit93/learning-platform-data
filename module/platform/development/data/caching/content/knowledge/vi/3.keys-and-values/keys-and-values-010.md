# Giới hạn kích thước khóa, giá trị và số lượng mục cache

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt ba giới hạn khác nhau: **độ dài của cache key**, **dung lượng mỗi value** và **số lượng entry** có thể lưu.
- Ước lượng ngân sách bộ nhớ từ kích thước dữ liệu, số entry, metadata, overhead và dự phòng vận hành.
- Thiết kế key ngắn, ổn định, đủ ngữ cảnh và tránh làm tăng số lượng key không kiểm soát.
- Chọn cơ chế giới hạn theo số entry hoặc trọng số, thời gian sống (TTL), eviction và chính sách chấp nhận giá trị vào cache.
- Áp dụng các giới hạn thực tế với **Caffeine**, **Redis** và **Spring Cache**; theo dõi hiệu quả bằng dữ liệu đo được.

## 1. Vì sao phải giới hạn cache ngay từ khi thiết kế?

Trong hệ thống DATA_CACHING, cache giúp giảm độ trễ và tải lên nguồn dữ liệu. Đổi lại, cache tiêu tốn RAM, CPU cho serialization, băng thông mạng, công quản lý TTL và chi phí giữ các bản sao đúng, đủ mới. Bộ nhớ cache là hữu hạn; tốc độ truy xuất không còn có lợi nếu hệ thống bắt đầu thường xuyên eviction, tràn heap hoặc tạo nhiều truy vấn bù vào database.

Một entry có thể được biểu diễn đơn giản là:

```text
cache entry
  key: "product:v2:tenant-9:42"
  value: { id: 42, name: "Bình nước", price: 125000, ... }
  metadata: TTL, thông tin quản lý, cấu trúc nội bộ...
```

Ba câu hỏi cần tách riêng:

| Giới hạn | Đơn vị đo | Rủi ro nếu bỏ qua | Ví dụ chính sách do ứng dụng tự đặt |
| --- | --- | --- | --- |
| **Kích thước key** | Byte UTF-8/byte key thực tế | Tốn bộ nhớ, tăng chi phí so sánh, khó quan sát, có thể chứa dữ liệu nhạy cảm | Không nhận key dài quá 256 byte |
| **Kích thước value** | Byte sau serialization và dung lượng trong bộ nhớ | Một entry khổng lồ chiếm RAM, tạo độ trễ mạng và thời gian GC | Không cache kết quả JSON lớn quá 64 KiB |
| **Số lượng entry** (*cardinality*) | Số key riêng biệt, theo thời điểm và phạm vi | Nhiều giá trị nhỏ cộng lại thành lượng RAM lớn | Chỉ giữ tối đa khoảng 100.000 entry trên mỗi instance local |

Các con số 256 byte, 64 KiB và 100.000 entry trong bảng **chỉ là ví dụ về chính sách của một ứng dụng**, không phải giới hạn mặc định hoặc khuyến nghị cố định cho mọi hệ thống Redis/Caffeine. Hãy chọn theo dữ liệu, độ trễ và tài nguyên thực tế.

**TTL không thay thế giới hạn dung lượng:** một triệu key có TTL 5 phút vẫn có thể tiêu tốn bộ nhớ rất lớn trong 5 phút đó. Ngược lại, giới hạn bộ nhớ có thể khiến một key bị đuổi khỏi cache trước khi TTL hết.

## 2. Thiết kế key: ngắn nhưng phải đúng danh tính dữ liệu

Key là địa chỉ của một bản sao. Key tốt cần **xác định duy nhất nội dung cần đọc** và giữ ổn định cho các request tương đương. Cắt key thật ngắn bằng cách bỏ thông tin quan trọng có thể gây trả sai dữ liệu, đặc biệt ở hệ thống nhiều tenant.

### 2.1. Đừng đưa cả payload hoặc truy vấn tự do vào key

Ví dụ key dài, biến thiên cao:

```text
search:tenant-9:query=ao-khoac-nam-mua-dong-size-L:filter=...
  :sort=price_asc:page=4:trackingId=550e8400-e29b-41d4-a716-446655440000
```

Nếu `trackingId` thay đổi ở mọi request nhưng không ảnh hưởng kết quả, mỗi request sẽ tạo một key mới. Cache gần như không có hit, trong khi số entry và dung lượng tiếp tục tăng.

Cách thiết kế:

1. Chỉ giữ **tham số làm thay đổi kết quả**: tenant, quyền/phân khúc được phép, bộ lọc, sort, page, ngôn ngữ, tiền tệ...
2. **Chuẩn hóa** các tham số tương đương trước khi tạo key: sort các trường filter theo thứ tự ổn định; áp dụng default thống nhất; canonicalize cách biểu diễn số, khoảng trắng hoặc chữ hoa/chữ thường *chỉ khi nghiệp vụ coi chúng tương đương*.
3. Với truy vấn dài, tạo chuỗi canonical rồi tính **hash ổn định** (ví dụ SHA-256); dùng namespace và version để xác định ý nghĩa schema.
4. Đặt giới hạn chiều dài key theo **số byte mã hóa**, không chỉ đếm ký tự Unicode.

Ví dụ định danh:

```text
search:v3:tenant-9:4d51d...<64 ký tự hex SHA-256>
```

Trong ví dụ, phần hash lấy từ **toàn bộ** nội dung tìm kiếm đã chuẩn hóa, gồm cả những trường ảnh hưởng kết quả. Dùng SHA-256 làm xác suất va chạm rất thấp, nhưng không biến nội dung thành bí mật và **không giảm số lượng truy vấn khác nhau**: một triệu tổ hợp bộ lọc vẫn có thể tạo một triệu key. Không ghi access token, mật khẩu hoặc thông tin cá nhân không cần thiết trực tiếp trong key; hash cũng không phải biện pháp kiểm soát truy cập.

Lưu ý phân biệt `tenantId` trong key với kiểm tra phân quyền: key có tenant không có nghĩa request đã được phép truy cập tenant đó.

### 2.2. Tính kích thước key bằng byte

Với một chuỗi UTF-8, độ dài theo byte có thể lớn hơn số ký tự. Ví dụ ký tự tiếng Việt có dấu thường cần nhiều byte hơn ký tự ASCII. Khi kiểm tra giới hạn của Redis key, cần đo chính xác dữ liệu byte thực sự gửi cho Redis.

```java
import java.nio.charset.StandardCharsets;

String key = "product:v2:tenant-9:42";
int keyBytes = key.getBytes(StandardCharsets.UTF_8).length;

if (keyBytes > 256) {
    throw new IllegalArgumentException("Cache key exceeds app byte budget");
}
```

Giới hạn 256 byte ở trên là **quy tắc ví dụ của ứng dụng**, không phải giới hạn kỹ thuật của Redis. Nếu có nhiều nhóm key, nên xác định ngưỡng riêng theo cấu trúc, khả năng định danh và nhu cầu debug. Đưa version vào namespace (chẳng hạn `product:v2`) giúp tránh dùng nhầm dữ liệu cũ khi schema value đổi, nhưng cũng tạo thêm key trong giai đoạn chuyển đổi; phải tính chi phí ấy.

## 3. Giới hạn value: một entry quá lớn cũng có thể phá ngân sách

Giá trị trong cache có thể là chuỗi JSON, mảng byte, object Java hoặc cấu trúc Redis Hash. Kích thước của chúng **không giống nhau**:

- **Serialized size:** số byte truyền qua mạng hoặc lưu trong Redis sau khi mã hóa.
- **In-memory footprint:** RAM thật sự của object, key, cấu trúc bảng băm, bộ cấp phát và metadata. Với Caffeine lưu object Java, footprint có thể lớn hơn nhiều so với JSON tương đương.
- **Network/CPU cost:** lượng byte phải truyền, serialize/deserialize hoặc nén/giải nén trong mỗi lần hit/miss.

Một response chỉ cần vài trường nhưng cache nguyên kết quả gồm 10.000 sản phẩm sẽ chiếm nhiều bộ nhớ và làm tăng latency do truyền dữ liệu. Nếu value đã có kích thước khoảng 2 KiB, lưu 10.000 phần tử vào một value tương đương khoảng **20 MiB payload thô**, chưa kể metadata, mã hóa và các bản sao tạm thời.

### 3.1. Chọn độ hạt dữ liệu phù hợp

| Phương án | Phù hợp khi | Điểm phải đánh đổi |
| --- | --- | --- |
| Cache cả object | Dữ liệu nhỏ, đọc gần như toàn bộ | Sửa một trường có thể vô hiệu hóa toàn bộ object |
| Cache một phần/projection | API chỉ cần vài trường ổn định | Nhiều key hoặc lượt truy vấn nếu cần nhiều projection |
| Cache từng trang danh sách | Request lặp lại cùng trang, sort/filter | Số tổ hợp trang/filter có thể tăng không giới hạn |
| Cache dữ liệu tổng hợp | Tính toán tốn kém, đầu vào tương đối ổn định | Nhiều nguồn thay đổi làm invalidation khó |
| Không cache kết quả quá lớn/ít đọc lại | Kết quả xuất một lần, trả dữ liệu streaming | Lần đọc sau vẫn phải truy vấn nguồn |

Nên đo phân bố kích thước value theo **p50, p95, p99 và giá trị lớn nhất**, vì trung bình có thể che giấu một số value cực lớn.

### 3.2. Admission: không phải mọi kết quả đều xứng đáng được cache

Một chính sách có thể là: không cache value trên 64 KiB; chỉ cache tối đa 100 phần tử cho một trang; không cache truy vấn có số tổ hợp quá lớn hoặc rất ít được lặp lại. Khi từ chối cache, request vẫn có thể được trả dữ liệu đúng từ nguồn; chỉ mất lợi ích của lần hit tiếp theo.

Nén JSON lớn trước khi đưa vào Redis có thể tiết kiệm RAM/băng thông, nhưng tốn CPU, thêm độ trễ và làm khó quan sát nội dung. Với value nhỏ, nén thậm chí có thể làm tăng kích thước. Cần đo ở ngưỡng phù hợp; đừng coi nén là cách chữa tất cả các value quá lớn.

Nếu dùng Caffeine cache object thay vì byte array, tránh sửa object sau khi đã đưa vào cache khi nhiều request cùng truy cập. Đối tượng thay đổi tại chỗ dễ gây sai nội dung và khiến cách ước lượng trọng số khi ghi cache không còn phù hợp.

## 4. Số lượng entry phụ thuộc cardinality của key

Một cache có thể chứa value nhỏ mà vẫn vượt ngân sách khi có quá nhiều key phân biệt.

Giả sử giá hiển thị được cache theo:

```text
displayPrice:{tenantId}:{productId}:{market}:{currency}
```

Nếu về lý thuyết có **100 tenant × 4.000 sản phẩm × 4 thị trường × 2 loại tiền**, không gian tổ hợp là:

\[
100 \times 4{,}000 \times 4 \times 2 = 3{,}200{,}000\ \text{key}
\]

Không nhất thiết cả 3,2 triệu key đều tồn tại cùng lúc: **working set** là phần được truy cập và còn sống trong khoảng quan sát. Tuy nhiên 3,2 triệu key với payload trung bình 1 KiB sẽ tương đương khoảng 3,05 GiB **chỉ tính payload**, chưa có key, metadata, memory overhead hoặc replication.

Các nguyên nhân làm tăng cardinality cần chú ý:

- Dùng `timestamp`/requestId/random ID trong key dù giá trị phản hồi không phụ thuộc chúng.
- Cache kết quả tìm kiếm với tổ hợp filter, sort, page, locale không giới hạn.
- Dùng userId cho dữ liệu thực ra giống nhau với tất cả người dùng, khiến mỗi user giữ một bản sao riêng.
- Cache cả các lần **not found** (*negative caching*) với vô số ID do bot hoặc request lỗi tạo ra.
- Thay schema nhưng không dọn key version cũ, hoặc tạo các key mới trước khi các key cũ hết TTL.
- Có nhiều tenant dùng chung tài nguyên nhưng không giới hạn mức sử dụng của một tenant.

Một ước lượng thô với request luôn tạo key mới:

\[
N_{\text{active}} \approx \lambda_{\text{new keys}} \times TTL
\]

Nếu có 500 key mới/giây và TTL 300 giây, số key có thể đạt gần **150.000 entry** (giả sử không eviction và tốc độ ổn định). Nếu mỗi entry có tổng chi phí trung bình 2 KiB, đó đã là gần 293 MiB RAM trước các nguồn overhead ngoài giả thiết. Công thức không áp dụng nguyên xi khi key bị ghi lại, hết hạn trễ, cache chủ động làm mới hoặc có giới hạn dung lượng; hãy dùng nó để đánh giá tốc độ tăng cardinality, rồi kiểm tra bằng số liệu thật.

## 5. Tính ngân sách bộ nhớ: dữ liệu thực tế lớn hơn tổng value

Để lập kế hoạch, có thể ước lượng:

\[
M_{\text{ước lượng}} = N \times (B_{\text{key}} + B_{\text{value}} + B_{\text{entry-overhead}})
\]

Trong đó:

- `N`: số entry đồng thời cần giữ (working set);
- `B_key`: kích thước key trung bình bằng byte;
- `B_value`: kích thước value tại lớp lưu cache;
- `B_entry-overhead`: ước lượng metadata/cấu trúc dữ liệu, bộ cấp phát và một phần chi phí quản lý.

Ví dụ cho **1.000.000 entry**:

| Thành phần | Giả định mỗi entry | Tổng |
| --- | ---: | ---: |
| Key | 60 byte | 60 MB |
| Value đã mã hóa | 700 byte | 700 MB |
| Metadata và overhead | 120 byte | 120 MB |
| **Cộng** | **880 byte** | **880 MB (khoảng 839 MiB)** |

Nếu dự phòng thêm **30%** cho dao động dữ liệu và một phần chi phí bộ nhớ, kế hoạch ban đầu cần khoảng **1,144 GB (khoảng 1,07 GiB)** cho bản sao này. Đây là **ví dụ tính toán**, không phải phép đo chính xác của Redis hoặc Caffeine: overhead thay đổi theo kiểu dữ liệu, JVM, kiến trúc, allocator, fragment bộ nhớ và cách lưu trữ.

Nếu dữ liệu được lưu trên **một Redis primary và một replica**, hệ thống phải dành bộ nhớ cho **hai bản sao**, tức khoảng 2,288 GB cho tổng ngân sách minh họa, chưa kể các bộ đệm và overhead riêng của replication. Không nên lấy tổng dung lượng RAM của cả cụm làm ngân sách khả dụng trên **mỗi node**. Với Redis Cluster, kiểm tra dung lượng, phân bố key và eviction **trên từng shard/node**.

### Ngân sách phải tính cả giai đoạn cao điểm

Dung lượng tăng không chỉ do số entry. Hãy xét thêm:

- Việc triển khai schema mới khiến version cũ và mới cùng tồn tại cho đến khi TTL cũ hết.
- Giai đoạn warm-up hoặc cache miss hàng loạt tăng tải database và lượng dữ liệu nạp lại.
- Phân bố value có đuôi dài: p99 lớn hơn trung bình nhiều lần.
- Redis có độ phân mảnh bộ nhớ và các buffer riêng; JVM có object header, tham chiếu, cấu trúc quản lý và GC.
- Replica, backup, persistence và networking tạo áp lực tài nguyên khác với chỉ số payload.

Nên coi ngân sách bộ nhớ là **một giả thuyết cần xác minh bằng workload thực**; bổ sung headroom dựa trên số liệu sau khi chạy thử.

## 6. TTL, eviction và giới hạn kích thước giải quyết những vấn đề khác nhau

| Cơ chế | Điều nó kiểm soát | Điều nó không bảo đảm |
| --- | --- | --- |
| **TTL / expireAfterWrite** | Entry không được phục vụ sau thời hạn hiệu lực theo chính sách | Không giới hạn chắc chắn số key được tạo trước khi hết hạn |
| **Giới hạn số entry** | Giữ quy mô cache quanh một số lượng mục | Không ngăn một value riêng lẻ rất lớn |
| **Giới hạn trọng số/byte** | Giữ tổng trọng số được ước lượng trong ngân sách | Không mặc nhiên biết toàn bộ RAM thật sự |
| **Giới hạn từng value** | Tránh một entry chiếm quá nhiều RAM/mạng | Không giới hạn tổng số entry nhỏ |
| **Eviction policy** | Chọn entry bị loại khi đầy hoặc theo điều kiện cụ thể | Không thay thế invalidation khi dữ liệu nguồn thay đổi |
| **Admission policy** | Quyết định có lưu một kết quả hay không | Không sửa được cách xác định danh tính key sai |

Hai cách loại bỏ entry khác nhau:

- **Expiration:** key hết thời gian hiệu lực theo TTL. Tùy provider, việc thu hồi bộ nhớ có thể thực hiện khi truy cập hoặc khi tiến trình quét/duy trì dọn dẹp.
- **Eviction:** loại entry do giới hạn dung lượng hoặc thuật toán chọn phần tử nên giữ. Key bị eviction có thể vẫn chưa hết TTL.

Eviction làm cache miss tăng và có thể gây **cache stampede** nếu nhiều request cùng tải lại một key nóng. Vì thế phải kết hợp giới hạn dung lượng với single-flight/đồng bộ lượt tải, TTL jitter hoặc nạp lại có kiểm soát khi cần, thay vì chỉ tăng bộ nhớ.

## 7. Áp dụng giới hạn với Caffeine local cache

Trong Java, Caffeine thường chạy **trong process** của một instance ứng dụng. Nếu có bốn instance và mỗi instance được phép dùng 256 MiB cache, tổng mức giữ bản sao trên nhiều instance có thể lên tới khoảng 1 GiB, chưa tính overhead và các vùng nhớ khác. Ngân sách cache phải nằm trong hạn mức heap/điều kiện GC của **từng instance**.

Caffeine có hai lựa chọn giới hạn phổ biến:

- `maximumSize(n)`: giới hạn theo **số entry**. Phù hợp nếu value có kích thước khá tương đồng.
- `maximumWeight(w)` cùng `weigher(...)`: giới hạn theo **trọng số tự định nghĩa** cho mỗi entry. Thích hợp khi value lệch kích thước nhiều; trọng số có thể xấp xỉ byte.

Hai giới hạn trên không được dùng cùng nhau cho một builder; hãy chọn theo mục tiêu. Caffeine dùng cơ chế thống kê truy cập/frequency-aware admission và eviction để ưu tiên key hữu ích. Cả giới hạn size/weight lẫn thống kê cần hiểu theo cơ chế duy trì của thư viện, **không nên xem như khóa cứng từng byte RAM JVM tại mọi thời điểm**.

Ví dụ cache byte array với giới hạn trọng số xấp xỉ 64 MiB và TTL 5 phút:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

Cache<String, byte[]> productCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, byte[] value) -> {
        // Giả định overhead 96 byte/entry, chỉ để lập ngân sách.
        long estimated = 96L
            + key.getBytes(StandardCharsets.UTF_8).length
            + value.length;
        return (int) Math.min(estimated, Integer.MAX_VALUE);
    })
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

void putIfSmall(String key, byte[] payload) {
    int maxValueBytes = 64 * 1024; // Chính sách ví dụ của ứng dụng.
    if (payload.length > maxValueBytes) {
        return; // Trả dữ liệu cho request nhưng không đưa vào cache.
    }
    productCache.put(key, payload);
}
```

Điểm cần đọc đúng trong ví dụ:

- 64 MiB là **giới hạn trọng số ước lượng**, không phải phép đo chính xác heap.
- `weigher` được dùng khi entry được ghi hoặc cập nhật; nếu sửa nội dung của byte array trong cache tại chỗ, trọng số có thể không còn phản ánh kích thước/ý nghĩa dữ liệu.
- Giới hạn từng value 64 KiB là **bộ lọc riêng** của ứng dụng, giúp tránh một entry quá lớn. Với dữ liệu lớn hơn vẫn có thể trả về bình thường từ nguồn.
- `recordStats()` hỗ trợ quan sát hit/miss và eviction; vẫn cần đo heap/GC và độ trễ thật của API.

Nếu value là object Java, có thể cân nhắc chuyển sang DTO gọn, giới hạn theo số phần tử hoặc dùng cách ước lượng kích thước object phù hợp. Không được mặc định `JSON byte length == Java heap footprint`.

## 8. Áp dụng giới hạn với Redis distributed cache

Với Redis, dung lượng phải được tính cho **mỗi instance/node Redis**. Có thể cấu hình giới hạn `maxmemory` và chính sách `maxmemory-policy`. Ví dụ định hướng cho một Redis instance **chỉ dùng làm cache và dữ liệu gốc lưu ở nơi khác**:

```ini
# redis.conf - giá trị minh họa, cần sizing theo RAM và workload thật
maxmemory 512mb
maxmemory-policy allkeys-lfu
```

Các lựa chọn cần hiểu:

| Chính sách Redis | Ý nghĩa | Khi nào cân nhắc |
| --- | --- | --- |
| `allkeys-lru` | Ưu tiên đuổi các key ít được dùng gần đây (xấp xỉ LRU) | Cache đa mục đích, tải dựa trên truy cập gần đây |
| `allkeys-lfu` | Ưu tiên giữ key được truy cập thường xuyên (LFU xấp xỉ) | Có tập key nóng được đọc lặp lại |
| `volatile-lru` / `volatile-ttl` | Chỉ chọn key **có expiration** để eviction | Khi có cơ sở rõ ràng về key nào được phép bị đuổi |
| `noeviction` | Không chủ động eviction theo giới hạn bộ nhớ | Tránh mất key, nhưng lệnh ghi cần thêm bộ nhớ có thể bị từ chối |

Redis không dùng eviction LRU/LFU hoàn toàn chính xác theo mọi lần truy cập; đó là thuật toán thực tế có lấy mẫu/ước lượng. Với chính sách `volatile-*`, nếu ít key có TTL thì **có thể không đủ key để đuổi**, dẫn đến lỗi ghi khi hết dung lượng. Nếu Redis vừa chứa cache có thể mất vừa chứa dữ liệu không được phép mất, việc chọn `allkeys-*` có thể gây hậu quả sai; cần tách vai trò hoặc xác định rõ khả năng eviction trước khi triển khai.

Một số lệnh quan sát được dùng theo phạm vi có kiểm soát:

```redis
MEMORY USAGE product:v2:tenant-9:42
INFO memory
INFO stats
```

`MEMORY USAGE` hữu ích để lấy mẫu một key cụ thể. `INFO memory` giúp theo dõi bộ nhớ sử dụng và `INFO stats` cung cấp chỉ số phục vụ đánh giá hit/miss và eviction. Các lệnh chỉ mang tính minh họa; thao tác khảo sát diện rộng, kể cả `SCAN`, vẫn gây thêm tải. Tránh chạy `KEYS *` để thống kê toàn bộ key trên production lớn.

Lưu ý thực tế:

- `maxmemory` áp dụng theo **Redis instance**. Một số vùng overhead/buffer không được tính vào phần bộ nhớ dùng để quyết định eviction theo cách giống nhau, nên RAM thực tế vẫn cần headroom ngoài ngưỡng cấu hình.
- Redis giữ dữ liệu trong bộ nhớ với metadata và cấu trúc nội bộ; tổng payload value không phải toàn bộ `used_memory`.
- Khi dùng replication, mỗi replica cũng phải có ngân sách phù hợp; khi dùng Redis Cluster, phải kiểm tra từng shard vì key có thể phân bố lệch.
- TTL ngắn hoặc nhiều eviction cùng lúc có thể đẩy miss sang database. Cần giới hạn concurrent loads và quan sát tải nguồn.
- Không đặt giới hạn byte cho **từng value** chỉ bằng `maxmemory`: đó là ngưỡng tổng bộ nhớ, nên ứng dụng vẫn cần kiểm tra payload lớn bất thường.

## 9. Spring Cache: annotation không tự tạo ngân sách

`@Cacheable` mô tả cách lấy/đưa kết quả vào cache, nhưng **không tự đặt giới hạn số entry, trọng số, TTL hay dung lượng từng value**. Hành vi thật do `CacheManager` và provider như Caffeine hoặc Redis quyết định.

Ví dụ đọc một bản tóm tắt sản phẩm:

```java
@Cacheable(cacheNames = "productSummary",
           key = "#tenantId + ':' + #productId")
public ProductSummary getSummary(String tenantId, long productId) {
    return productRepository.findSummary(tenantId, productId);
}
```

Nếu Spring Boot được cấu hình để dùng Caffeine, một cấu hình minh họa theo **số entry** có thể là:

```properties
spring.cache.type=caffeine
spring.cache.caffeine.spec=maximumSize=100000,expireAfterWrite=300s,recordStats
```

Trong ví dụ này, `maximumSize` là số mục tối đa theo chính sách provider, **không phải byte budget**. Muốn giới hạn trọng số theo byte, cần cấu hình Caffeine và `weigher` phù hợp, thường bằng một bean/configuration thay vì chỉ một annotation `@Cacheable`. Nếu cache nhiều loại dữ liệu rất khác nhau, mỗi cache name có thể cần ngân sách khác nhau thay vì áp cùng một `maximumSize` cho tất cả.

Khi Spring Cache dùng Redis, giới hạn tổng bộ nhớ và eviction được quản lý tại Redis; cấu hình TTL theo từng cache thường nằm ở `RedisCacheManager`. Bất kể provider nào, ứng dụng vẫn phải quyết định **kết quả nào được cache** và cách tránh tạo key không kiểm soát.

Một cách đơn giản để giới hạn bản ghi danh sách là điều kiện không lưu kết quả quá dài (chỉ minh họa cho phương thức thực sự trả về `List`):

```java
@Cacheable(
    cacheNames = "smallSearchPage",
    key = "#tenantId + ':' + #canonicalQueryHash",
    unless = "#result == null || #result.size() > 100"
)
public List<ProductView> getSearchPage(
        String tenantId, String canonicalQueryHash) {
    return searchClient.search(tenantId, canonicalQueryHash);
}
```

Giới hạn theo **số phần tử** không đảm bảo giới hạn theo byte nếu mỗi phần tử có kích thước khác nhau. Với payload lớn có thể kiểm tra kích thước sau serialization hoặc đặt admission policy riêng. Đoạn code giả định `canonicalQueryHash` được tính từ toàn bộ query và tham số phân biệt kết quả; không dùng chuỗi hash tùy ý chưa được chuẩn hóa do client gửi làm định danh tin cậy.

## 10. Phân chia ngân sách giữa namespace, tenant và nhóm dữ liệu

Một Redis chung có thể chứa nhiều loại dữ liệu. Nếu không phân ngân sách, namespace tìm kiếm có cardinality tăng liên tục có thể đẩy toàn bộ cache giá hoặc thông tin sản phẩm ra khỏi bộ nhớ.

Một bảng ngân sách thực tế có thể gồm:

| Nhóm cache | Mục tiêu | Chế độ giới hạn | Cách kiểm soát |
| --- | --- | --- | --- |
| Product detail | Đọc lặp cao, value nhỏ | TTL dài hơn, hạn mức entry/byte | Giới hạn số object, quan sát hot keys |
| Search page | Tổ hợp query lớn, hit khó đoán | TTL ngắn hơn, admission chặt | Giới hạn page/filter, bỏ qua query ít tái sử dụng |
| Display price | Độ mới nhạy cảm | TTL có điều kiện + invalidation | Theo dõi stale và source version |
| Negative cache | Tránh truy vấn lặp ID không tồn tại | TTL ngắn, quota số entry | Giới hạn ID không hợp lệ và tần suất miss |
| Per-tenant data | Tránh một tenant chiếm hết cache | Quota logic hoặc tách cache/pool | Đo cardinality và byte theo tenant |

Không phải provider nào cũng có sẵn quota **theo prefix key/tenant**. Có thể cần tách cache name, Redis instance, bộ nhớ/cluster hoặc thêm admission/rate-limit ở ứng dụng. Nếu nhiều lớp cache cùng giữ một dữ liệu, hãy cộng chi phí của **từng lớp**, bao gồm bản sao trên mỗi instance Java.

Trong Redis Cluster, key hotspot có thể dồn tải lên một shard dù tổng dung lượng toàn cụm còn dư. Thiết kế key và phân vùng phải xem cả **phân bố memory** lẫn **phân bố lưu lượng**.

## 11. Đo và điều chỉnh giới hạn bằng workload thực

Không nên chọn giới hạn chỉ theo cảm tính. Một vòng đo có thể theo trình tự:

1. **Lấy mẫu payload:** đo byte của key/value sau serialization; xem histogram p50/p95/p99, max và số lượng entry phát sinh theo từng nhóm key.
2. **Ước lượng working set:** đo số key duy nhất được dùng trong các cửa sổ tương ứng TTL và thời điểm cao điểm; tách theo tenant và namespace.
3. **Tính ngân sách:** ước lượng tổng dữ liệu + overhead + headroom; thêm các bản sao theo từng node/instance. Không xem ngân sách ví dụ như phép đo chính xác bộ nhớ.
4. **Đặt guardrail:** giới hạn key/value, admission, TTL, eviction và size/weight; quy định hành vi khi cache full hoặc fail.
5. **Kiểm thử tải:** đo hit/miss, database QPS, p95/p99 latency, GC/heap, Redis memory, eviction, timeout và số truy vấn phát sinh khi cache miss hàng loạt.
6. **Điều chỉnh:** nếu eviction quá cao làm hit ratio giảm và QPS nguồn tăng, xem lại cardinality, độ hạt value, TTL hoặc dung lượng; tăng RAM chỉ sau khi xác nhận working set có giá trị.

### Những chỉ số và câu hỏi theo dõi

| Nhóm | Metric | Câu hỏi |
| --- | --- | --- |
| Quy mô | Số entry/namespace, key mới mỗi giây | Có key không được tái sử dụng? |
| Kích thước | Key/value bytes p50/p95/p99/max | Có entry bất thường chiếm phần lớn RAM? |
| Bộ nhớ | Redis used/max memory, fragmentation, heap/GC | Còn headroom thật không? |
| Eviction | Evictions theo thời gian, loại key bị eviction | Chính sách đang đuổi những entry cần thiết? |
| Tốc độ | Hit ratio, miss ratio, API p95/p99, cache RTT | Cache có cải thiện trải nghiệm? |
| Tải nguồn | DB/cache-miss loads mỗi giây, timeout | Eviction/TTL có gây bão truy vấn? |
| Độ đúng | Thời gian stale, độ trễ invalidation, version mismatch | Giữ nhiều dữ liệu có đang làm khó đồng bộ? |

Ví dụ nếu hit ratio giảm sau khi tăng số tổ hợp tìm kiếm, vấn đề có thể nằm ở **key cardinality**, chứ không nhất thiết thiếu RAM. Ngược lại, nếu số entry thấp nhưng Redis memory tăng vọt, cần điều tra value quá lớn, cấu trúc dữ liệu hoặc overhead.

### Các tình huống nên kiểm thử

- Gửi nhiều request dùng cùng bộ lọc nhưng thứ tự tham số khác nhau: **chúng có dùng cùng key không?**
- Thêm một query parameter không ảnh hưởng kết quả: **cache có tạo entry mới vô ích không?**
- Tạo một response có value lớn hơn hạn mức: **API có trả kết quả đúng mà bỏ qua cache không?**
- Tăng số tenant và cardinality đột ngột: **namespace quan trọng khác có bị eviction quá mức không?**
- Cho nhiều key hết TTL đồng thời: **nguồn dữ liệu có bị cache stampede và tăng p99 không?**
- Thay schema value khi deploy: **key phiên bản cũ và mới cùng tồn tại bao lâu, cần bao nhiêu headroom?**
- Làm Redis unavailable: **ứng dụng degrade hợp lý và không retry dồn dập về nguồn không?**

## 12. Bài tập thực hành: chọn giới hạn cho cache giá sản phẩm

Một Product API sử dụng Redis làm cache đọc giá. Có 80 tenant, mỗi tenant trung bình 5.000 sản phẩm, mỗi sản phẩm có tối đa 3 thị trường; một số sản phẩm được đọc bằng hai loại tiền tệ. Dữ liệu cache mỗi giá ước tính 900 byte sau mã hóa, key trung bình 72 byte, overhead giả định 120 byte/entry. Trong giờ cao điểm, đo được **25% tổ hợp hợp lệ** nằm trong working set.

1. **Tính số entry dự kiến.** Giả sử tạm thời mọi sản phẩm có đầy đủ 3 thị trường và 2 loại tiền, số tổ hợp tối đa là 80 × 5.000 × 3 × 2 = 2.400.000; working set 25% tương đương **600.000 entry**.
2. **Tính kích thước ban đầu.** Chi phí giả định mỗi entry là 72 + 900 + 120 = **1.092 byte**; 600.000 entry ≈ **655,2 MB** (khoảng 625 MiB), chưa có headroom và replication.
3. **Tính dự phòng.** Nếu cộng 30% cho biến động/overhead chưa mô hình hóa thì được khoảng **851,76 MB** cho một bản sao. Nếu có thêm một replica, phải tính thêm ngân sách tại replica.
4. **Đề xuất hạn mức.** Chọn ngưỡng key/value theo byte, TTL, maxmemory phù hợp và chính sách eviction; nêu cách kiểm chứng từ histogram và p95/p99.
5. **Bảo vệ tính đúng.** Khi Pricing cập nhật giá, ai invalidation? Cách nào tránh dùng giá hiển thị stale khi chốt đơn? Giải thích vì sao giảm TTL hoặc tăng maxmemory không tự giải quyết câu hỏi này.

Đây chỉ là phép sizing có điều kiện. Khi đo được phân bố thực của các tổ hợp, bộ nhớ theo key, replication và tỷ lệ hit, hãy thay các giả định bằng số liệu thay vì giữ nguyên con số 851,76 MB.

## 13. Checklist thiết kế

- [ ] Key chứa đầy đủ ngữ cảnh phân biệt kết quả và đã được canonicalize.
- [ ] Đo key length **theo byte**, kiểm tra key bất thường và tránh dữ liệu bí mật.
- [ ] Có ngưỡng value byte/độ dài danh sách; từ chối cache kết quả quá lớn khi phù hợp.
- [ ] Biết cardinality theo nhóm key, tenant, filter và TTL; không tạo key duy nhất cho mỗi request vô cớ.
- [ ] Ước lượng ngân sách từ key + value + overhead + headroom, theo **từng node/instance**.
- [ ] Chọn `maximumSize` hoặc `maximumWeight` cho Caffeine; hiểu giới hạn của cách ước lượng.
- [ ] Đặt `maxmemory`/eviction policy phù hợp cho Redis cache và không trộn dữ liệu không được phép eviction.
- [ ] Tách bạch TTL (độ sống), eviction (quản lý dung lượng), invalidation (độ mới) và admission (quyết định lưu).
- [ ] Kiểm tra cảnh báo về memory, hit/miss, eviction, latency, tải nguồn và stale.
- [ ] Đã thử cao điểm, value ngoại lệ, hàng loạt key hết TTL và thay đổi schema trong triển khai.

## Kết luận

Một cache có hiệu quả không chỉ vì truy xuất nhanh, mà vì **tập dữ liệu đáng cache vừa với ngân sách và vẫn đáp ứng yêu cầu đúng, mới, ổn định**. Giới hạn key, value và số entry là ba lớp kiểm soát khác nhau: key phải nhận diện đúng dữ liệu, value không được quá lớn, và tổng cardinality phải được tính theo working set thực. Kết hợp admission, TTL, eviction, theo dõi tài nguyên và thiết kế invalidation giúp Caffeine, Redis và Spring Cache thực sự giảm độ trễ và tải nguồn trong điều kiện vận hành.
