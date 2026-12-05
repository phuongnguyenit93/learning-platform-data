# Chọn dữ liệu đặt ở mỗi tầng theo kích thước và tần suất

Một kiến trúc cache nhiều tầng thường có **Caffeine trong từng JVM (L1)**, **Redis dùng chung giữa các instance (L2)** và **cơ sở dữ liệu có thẩm quyền** phía sau. Đôi khi còn có CDN, edge cache hoặc object storage cho dữ liệu phù hợp. Mỗi tầng có đặc tính khác nhau về độ trễ, mạng, bộ nhớ, phạm vi chia sẻ và độ mới. Vì vậy, **không nên cho mọi dữ liệu đi vào mọi tầng theo cùng một quy tắc**.

Ví dụ, một sản phẩm đang được đọc 5.000 lần/giây với bản tóm tắt 3 KiB rất phù hợp để giữ trong Caffeine: chỉ một vài bản sao nhỏ có thể tiết kiệm hàng nghìn lượt GET Redis. Nhưng một báo cáo 10 MiB chỉ được xem hai lần mỗi ngày không nên được nhân bản trong heap của 20 API instance. Một giá trị khoảng 100 KiB được đọc vài lần mỗi phút có thể hợp lý ở Redis mà không cần giữ tại L1.

Bài thuộc chương **Cache nhiều tầng** của module **DATA_CACHING**. Trọng tâm là **chọn dữ liệu đặt ở mỗi tầng theo kích thước và tần suất**, kết hợp chi phí tái tạo, độ mới, dung lượng và hành vi tải thực tế. Ta sẽ áp dụng cache key, TTL, eviction, invalidation, chống cache stampede và những đặc tính của **Caffeine, Redis, Spring Cache**; sau đó đánh giá bằng số liệu để cache thực sự **giảm độ trễ và tải nguồn** mà vẫn giữ **tính đúng đắn và độ mới**.

## 1. Ba câu hỏi trước khi đặt một giá trị vào cache

Với mỗi loại dữ liệu hoặc mỗi nhóm key, hãy trả lời:

1. **Giá trị lớn bao nhiêu?** Cần đo byte sau serialization, RAM khi giải mã, overhead key và số bản sao giữa các instance.
2. **Giá trị được đọc lại thường xuyên đến đâu?** Một key nóng khác một key xuất hiện một lần rồi không bao giờ được truy cập lại.
3. **Một cache miss tốn bao nhiêu?** Đọc PostgreSQL 3 ms khác với ghép báo cáo 2 giây từ nhiều bảng hoặc gọi một dịch vụ ngoài.

Sau đó mới hỏi tiếp: dữ liệu có **được phép cũ trong bao lâu**, có chứa thông tin riêng của tenant/actor, có thay đổi quá thường xuyên và các tầng có thể **cùng giữ nó mà vẫn invalidation đúng** hay không?

**Quy tắc xuất phát:** cache là tài nguyên hữu hạn. Chỉ nên giữ dữ liệu nếu **lợi ích tái sử dụng kỳ vọng** lớn hơn chi phí chiếm bộ nhớ, truyền tải, làm mới và bảo đảm tính đúng đắn.

## 2. Các tầng có nhiệm vụ và chi phí khác nhau

```mermaid
flowchart LR
    U[API request] --> L1{Caffeine L1 - JVM local}
    L1 -->|Hit| R[Trả kết quả]
    L1 -->|Miss| L2{Redis L2 - shared}
    L2 -->|Hit| P[Cân nhắc nạp vào L1]
    P --> R
    L2 -->|Miss| DB[(Nguồn có thẩm quyền)]
    DB --> AD[Admission: kích thước, tần suất, độ mới]
    AD -->|Đủ điều kiện| L2
    AD -->|Đủ điều kiện L1| L1
    AD -->|Bypass cache| R
```

| Thành phần | Đặc tính mạnh | Giới hạn cần nhớ | Loại dữ liệu thường phù hợp |
| --- | --- | --- | --- |
| **Caffeine L1** | Truy cập bộ nhớ trong JVM, rất ít round-trip | Heap và GC từng instance; nhiều bản sao; invalidation giữa node không tự đồng bộ | Value **nhỏ, nóng**, đã giới hạn độ mới |
| **Redis L2** | Dùng chung, có TTL, giải phóng tải nguồn cho mọi instance | Network, serialization, bộ nhớ/eviction, hot shard, sự cố cụm | Value **nhỏ đến vừa**, được đọc lại ở nhiều node |
| **CDN/edge** khi phù hợp | Đưa nội dung công khai gần client | Kiểm soát purge, phân vùng quyền, TTL và nhất quán | Asset tĩnh, dữ liệu công khai, snapshot phù hợp |
| **Object storage** | Lưu/stream blob lớn, có version và chi phí lưu trữ phù hợp | Không là cache truy cập object trong JVM; cần cơ chế URL/quyền/metadata | Ảnh, file xuất báo cáo, dữ liệu lớn ít sửa |
| **DB/dịch vụ nguồn** | Tính đúng đắn và dữ liệu có thẩm quyền | Thường đắt hơn cache khi đọc lặp lại | Giao dịch cuối, fallback, dữ liệu không đáng cache |

**L1 không phải lúc nào cũng phải tồn tại.** Một dịch vụ có lưu lượng thấp hoặc yêu cầu invalidation rất chặt có thể dùng Redis trực tiếp. Một dịch vụ khác có bộ dữ liệu nhỏ, không cần chia sẻ cache giữa instance, có thể dùng Caffeine mà chưa cần Redis. Nhiều tầng có ích khi **lợi ích giảm mạng và giảm tải nguồn** bù được chi phí nhất quán và vận hành tăng thêm.

### Cache-through hay cache-aside?

Trong mô hình cache-aside thường gặp:

- API kiểm tra L1.
- Miss L1 mới kiểm tra L2.
- Miss L2 mới đọc nguồn.
- Chỉ **ghi vào tầng được phép** dựa trên loại value, kích thước và tần suất.

Không phải giá trị đọc được từ L2 **đương nhiên phải nạp vào L1**. Tương tự, không phải mọi kết quả đọc từ DB đều đáng lưu vào Redis.

## 3. Phân loại theo kích thước và độ nóng

Có thể bắt đầu bằng một ma trận đơn giản, rồi hiệu chỉnh từ metrics.

| Nhóm key | Kích thước | Tần suất đọc lại | Hướng lưu ban đầu |
| --- | --- | --- | --- |
| **Nhỏ và rất nóng** | Vài trăm byte đến vài KiB | Hàng chục/hàng nghìn GET/s | **L1 + L2** nếu freshness và phân quyền cho phép |
| **Nhỏ nhưng lạnh** | Vài KiB | Hiếm khi đọc lại | **L2 có chọn lọc** hoặc bỏ cache |
| **Vừa và đủ nóng** | Vài chục đến hàng trăm KiB | Có truy cập lặp | **L2**, có thể L1 cho nhóm đặc biệt nếu có ngân sách |
| **Lớn nhưng hiếm đọc** | Nhiều MiB | Rất ít GET | **Bỏ L1**, cân nhắc nguồn/object storage |
| **Lớn và rất nóng** | Nhiều MiB | Nhiều GET | **Đổi representation**: projection, pagination, CDN/object storage, cache metadata |
| **Cập nhật cực thường xuyên** | Bất kỳ | Có thể nóng | Xem xét invalidation/refresh cost và mức stale trước khi cache |

Đây là **phân loại định tính**, không phải ngưỡng kỹ thuật cố định. Một value 64 KiB có thể nhỏ với một service nhiều RAM nhưng quá lớn nếu nhân trên hàng trăm instance. Một value 2 MiB không chắc vô giá trị để cache: nếu tái tạo tốn 10 giây, có thể hợp lý ở một vùng được cấp ngân sách riêng hoặc trong một hệ thống phân phối file, chứ không nhất thiết trong Caffeine của mọi API.

### Bốn ví dụ đối chiếu

Giả sử hệ thống quan sát được:

| Key/nhóm dữ liệu | Payload sau serialize | Số lần đọc | Chi phí miss | Quyết định thử nghiệm |
| --- | ---: | ---: | ---: | --- |
| Product card phổ biến | 4 KiB | 300 GET/s | 30 ms | L1 + L2 |
| Chi tiết bài viết dài | 80 KiB | 12 GET/s | 200 ms | L2; L1 chỉ nếu có lý do rõ |
| Báo cáo xuất dữ liệu | 2 MiB | 0,1 GET/s | 3 s để tạo | Snapshot/object storage; cache metadata |
| Tài liệu ít dùng | 1 KiB | 0,02 GET/s | 2 ms | Thường bỏ qua cache |

Dữ liệu minh họa cho thấy **kích thước không phải yếu tố duy nhất**: báo cáo 2 MiB có miss rất đắt, nên giải pháp có thể là **tạo sẵn snapshot có version** thay vì nạp lại mỗi lần và nhân bản trên mọi JVM.

## 4. Cần đo “kích thước” ở đúng tầng

Một object có thể chiếm các mức dung lượng rất khác nhau:

```text
ProductView trong Java:
   các object, String, Collection, header, reference -> heap footprint

ProductView serialize JSON:
   byte[] UTF-8 -> serialized payload

Redis:
   key + payload + cấu trúc nội bộ + allocator overhead

Truyền mạng:
   protocol framing + payload + TLS (nếu có)
```

Không nên dùng `value.toString().length()` hoặc độ dài chuỗi Java làm số byte. Giá trị UTF-8 có ký tự tiếng Việt có thể dùng nhiều byte/ký tự; JSON có thể thêm escape/type metadata. **Đo sau serialization đúng codec** tại đường ghi Redis, còn Caffeine cần ước lượng **heap footprint** chứ không giả định heap bằng số byte JSON.

### Số bản sao làm thay đổi quyết định L1

Ví dụ, có **12 API instance** và **30.000 mục**, mỗi mục có 6 KiB payload:

\[
30.000\times6\text{ KiB}\approx175{,}8\text{ MiB mỗi instance}
\]

\[
175{,}8\times12\approx2.109{,}4\text{ MiB}
\]

Chỉ tính payload đã xấp xỉ **2,06 GiB trên cả cụm**, chưa kể object overhead, key, metadata, GC và bản sao tạm. Nếu cache đó không được đọc lại nhiều ở từng node, việc nhân bản L1 có thể lãng phí hơn giá trị giảm Redis GET.

**Memory budget L1 phải tính theo từng instance và toàn cụm**, không chỉ nhìn tổng dung lượng Redis. Khi autoscale tăng số instance, tổng số bản sao L1 cũng có thể tăng.

## 5. Tần suất truy cập không đồng nghĩa với khả năng tái sử dụng

Tổng QPS của endpoint không trực tiếp cho biết **mỗi key** được đọc lại bao nhiêu lần. Một endpoint 10.000 request/s có thể nhận:

- 9.000 request/s vào 10 key rất nóng.
- 1.000 request/s vào 1.000 key mỗi giây, hầu như không lặp lại.

Nhóm đầu phù hợp L1; nhóm sau có thể khiến L1 bị **cache pollution** nếu cứ nạp mọi result vào cache.

Hãy đo ít nhất:

- **Request/key trong một cửa sổ** như 1 giây, 1 phút và 15 phút.
- **Reuse distance**: bao nhiêu key khác được truy cập trước khi một key quay lại.
- **Tỷ lệ chỉ đọc một lần** trong thời gian TTL.
- **Top-K key theo request/byte**, có sampling/ẩn danh và giới hạn cardinality.
- **Tỷ lệ key được đọc lại tại cùng instance**, khác với việc chỉ lặp trên toàn cụm.
- **Tần suất cập nhật và invalidation** của từng nhóm key.

Ví dụ, sản phẩm có 1.200 GET/s toàn cụm với 12 instance phân phối tương đối đều vẫn là khoảng 100 GET/s/instance, rất hấp dẫn cho L1. Ngược lại, 120 GET/s đến 120 ID khác nhau và không lặp lại có thể tạo rất ít cache hit.

### Độ nóng thay đổi theo thời gian

Một sản phẩm có thể là hot key lúc mở flash sale rồi trở lại bình thường sau 20 phút. Nếu chính sách admission được cố định mãi theo danh sách “sản phẩm nóng” từ tháng trước, L1 sẽ chứa các mục không còn đáng giữ.

Cần cơ chế đánh giá lại theo **cửa sổ thời gian**, rolling statistics hoặc chính sách admission/eviction thích ứng. Tuy nhiên, tránh tính top-K bằng một bảng đếm không giới hạn trong heap; với tập key lớn, dùng sampling hoặc cấu trúc dữ liệu có bộ nhớ giới hạn.

## 6. Tính lợi ích trên mỗi byte thay vì đếm hit đơn thuần

Một mô hình định hướng quyết định, **không phải công thức tối ưu chính xác**, là:

\[
\text{BenefitRate}_i
\approx
\lambda_i\times p_{\text{reused},i}\times
\Delta L_i
\]

Trong đó:

- \(\lambda_i\): lượt đọc/giây của key \(i\).
- \(p_{\text{reused},i}\): xác suất một lượt đọc có thể tái sử dụng mục trong tầng dự định, xét TTL, eviction, thay đổi và traffic.
- \(\Delta L_i\): độ trễ/chi phí tiết kiệm được trên mỗi hit, ví dụ L1 thay cho Redis L2 hoặc L2 thay cho DB.

Để cân nhắc dung lượng:

\[
\text{BenefitPerByte}_i
\approx
\frac{\lambda_i\times p_{\text{reused},i}\times\Delta L_i}
{\text{residentBytes}_i\times \text{numberOfCopies}_i}
\]

Đây là **điểm so sánh tương đối**. Nó không tính mọi phụ thuộc như tải network, GC không tuyến tính, cache contention, chi phí cập nhật/invalidation và thay đổi phân bố traffic. Không nên dùng số này làm luật cứng mà không kiểm nghiệm.

### Ví dụ hai giá trị cùng tạo 100 hit/giây

- **Key A**: 4 KiB, mỗi L1 hit tiết kiệm khoảng 0,8 ms so với Redis.
- **Key B**: 400 KiB, mỗi L1 hit tiết kiệm khoảng 1 ms nhưng tốn nhiều heap và CPU deserialize.

Với cùng số hit:

```text
Key A: 100 × 0,8 ms = 80 ms latency tích lũy được tránh mỗi giây
       4 KiB resident (chưa tính overhead)

Key B: 100 × 1 ms = 100 ms latency tích lũy được tránh mỗi giây
       400 KiB resident (chưa tính overhead)
```

Key B tiết kiệm latency tích lũy nhỉnh hơn nhưng dùng khoảng **100 lần payload**. Nếu L1 bị giới hạn bộ nhớ, việc giữ B có thể đẩy nhiều key A ra ngoài. Quyết định dựa trên **hiệu quả biên và tác động eviction**, không chỉ hit tuyệt đối.

### Khi nào cache value lớn vẫn hợp lý?

Nếu tải nguồn rất đắt, value lớn được đọc nhiều và ngân sách memory cho phép, có thể cache ở **một tầng chuyên dụng**. Hãy tránh kết luận đơn giản “value lớn thì không cache”. Câu hỏi đúng là: **ở tầng nào, cho những reader nào và với ngân sách nào?**

## 7. Ước lượng hit/miss nhiều tầng để thấy lợi ích thật

Giả sử tổng lưu lượng request là 10.000 req/s:

- **L1 hit rate** trên tất cả request = 85%.
- Trong **15% request miss L1**, **L2 hit rate có điều kiện** = 90%.
- Phần còn lại cần đọc PostgreSQL, bỏ qua các nhánh lỗi/bypass/refresh để đơn giản hóa.

Khi đó:

\[
Q_{\text{L2}}=10.000\times(1-0{,}85)=1.500\text{ req/s}
\]

\[
Q_{\text{DB}}=1.500\times(1-0{,}90)=150\text{ req/s}
\]

Tỷ lệ request được giải quyết trước DB:

\[
H_{\text{end-to-end}}
=0{,}85+0{,}15\times0{,}90=98{,}5\%
\]

| Đường trả kết quả | Tỷ lệ tổng request | Số request/giây |
| --- | ---: | ---: |
| Hit Caffeine L1 | 85,0% | 8.500 |
| Miss L1, hit Redis L2 | 13,5% | 1.350 |
| Miss cả L1 và L2 | 1,5% | 150 |

**Không cộng trực tiếp 85% + 90%.** Hit rate L2 ở ví dụ được đo **chỉ trên các lượt tới L2**; phải nhân theo điều kiện. Cũng không suy ra chính xác DB QPS nếu một miss tạo nhiều truy vấn, có single-flight, batch, retry hoặc refresh nền.

### Ước lượng latency trung bình

Nếu giả định latency trọn đường theo nhánh:

```text
L1 hit:                 0,2 ms
L1 miss -> Redis hit:   2,0 ms
L1+L2 miss -> DB:      50,0 ms
```

thì:

\[
E[L]\approx
0{,}85\times0{,}2+
0{,}135\times2+
0{,}015\times50
=1{,}19\text{ ms}
\]

Đây chỉ là **kỳ vọng trung bình giả định**. Không thể tính p95/p99 toàn hệ thống bằng cách cộng các p95/p99 của nhánh. Khi DB bị quá tải, độ trễ miss có thể tăng mạnh, làm mô hình tĩnh không còn đúng.

## 8. Admission control: quyết định ở mỗi tầng

**Admission** là quyết định **có ghi một entry vào tầng cache hay không**. Nó khác với eviction: eviction lựa chọn mục để bỏ khi cache đã chịu áp lực dung lượng.

Ví dụ một policy ban đầu:

```text
L1 (Caffeine):
  chỉ giữ ProductSummary <= 32 KiB ước lượng heap
  đã chứng minh có truy cập lặp lại ở instance
  không chứa dữ liệu phải kiểm tra lại ngay khi GET
  maximumWeight + expireAfterWrite

L2 (Redis):
  chỉ giữ payload serialized <= 256 KiB
  có cơ hội tái sử dụng trên toàn cụm
  có TTL, namespace, version và invalidation rõ

Lớn hơn 256 KiB:
  dùng projection/pagination/snapshot/object storage
  hoặc bypass cache khi không phù hợp
```

Các ngưỡng 32 KiB và 256 KiB là **giả định để thử nghiệm**, không phải giá trị mặc định cho Caffeine/Redis.

### Quy trình ghi có chọn lọc

```mermaid
flowchart TD
    A[Cache miss: có dữ liệu từ nguồn] --> B[Kiểm tra quyền, trạng thái, revision]
    B --> C[Ước lượng heap và đo serialized bytes]
    C --> D{L2 có lợi và trong ngưỡng?}
    D -->|Có| E[Ghi Redis L2 với TTL và version guard]
    D -->|Không| F[Bỏ ghi Redis]
    E --> G{L1 nhỏ, nóng, hợp lệ?}
    F --> G
    G -->|Có| H[Ghi Caffeine L1 theo ngân sách]
    G -->|Không| I[Bỏ ghi L1]
    H --> J[Trả kết quả nghiệp vụ]
    I --> J
```

L1 và L2 có thể có **quyết định admission khác nhau**. Ví dụ L1 bypass nhưng L2 vẫn giữ; hoặc một giá trị cực nóng và nhỏ được giữ L1 dù L2 tạm lỗi, theo chính sách sự cố. Quan trọng là các quyết định **không làm mất tính đúng đắn của phản hồi**.

**Bypass cache không đồng nghĩa NOT_FOUND.** Giá trị vẫn hợp lệ ở nguồn. Nếu kết quả quá lớn để cache nhưng API được phép trả, hãy trả dữ liệu hoặc dùng pagination/streaming phù hợp; không biến nó thành một negative cache entry.

## 9. Caffeine L1: ưu tiên nhỏ, nóng và hạn chế heap

Caffeine có thể giới hạn **số entry** bằng `maximumSize` hoặc **tổng trọng số** bằng `maximumWeight` và `weigher`. Với kích thước value biến động, trọng số giúp ước lượng dung lượng tốt hơn đếm entry.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record LocalEntry(
    ProductSummary payload,
    long sourceRevision,
    long estimatedHeapBytes,
    java.time.Instant hardExpiresAt
) {}

Cache<String, LocalEntry> l1 = Caffeine.newBuilder()
    .maximumWeight(128L * 1024 * 1024)
    .weigher((String key, LocalEntry entry) ->
        (int) Math.max(1, Math.min(Integer.MAX_VALUE,
                                  entry.estimatedHeapBytes())))
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();
```

Đoạn trên là **mẫu chính sách**, cần các kiểu và hàm khác trong ứng dụng. `estimatedHeapBytes` cần được đo/hiệu chỉnh bằng workload thực tế; **không mặc định byte JSON = heap byte**.

Trước khi `put`:

```java
final long MAX_L1_ENTRY_BYTES = 32L * 1024;

void maybeCacheL1(String key, LocalEntry entry, boolean locallyHot) {
    if (!locallyHot) {
        return;
    }
    if (entry.estimatedHeapBytes() <= 0
            || entry.estimatedHeapBytes() > MAX_L1_ENTRY_BYTES) {
        return;
    }
    if (!entry.hardExpiresAt().isAfter(java.time.Instant.now())) {
        return;
    }
    l1.put(key, entry);
}
```

Trong mã thực tế cần bảo đảm `l1` thuộc đúng service, xử lý clock và **không ghi đè một bản mới hơn** bằng kết quả đến muộn. Có thể dùng atomic version-aware `compute` thay vì `put` khi có writer đồng thời.

**Một vài giới hạn quan trọng:**

- `maximumWeight` quản lý **trọng số** mà `weigher` trả về, không đo chính xác RAM thật. Overhead cấu trúc, key và bản sao tạm vẫn tồn tại.
- Weigher được tính khi ghi/cập nhật; một object mutable phình ra sau khi vào cache khiến trọng số cũ **không phản ánh dung lượng mới**. Ưu tiên DTO **bất biến**.
- `maximumSize` hoặc `maximumWeight` **không thay** bộ kiểm tra trần từng entry. Một mục quá lớn có thể gây chi phí tạo/serialize trước khi bị loại.
- `expireAfterWrite` ở L1 giới hạn thời hạn kể từ **lần ghi tại L1**, không tự bảo đảm tuổi từ lần xác nhận nguồn.
- `recordStats()` cho biết số liệu của **instance này**, không tự đo được tải Redis/DB toàn cụm.
- `cache.get(key, loader)` có thể gộp nạp trùng cùng key trong một instance, nhưng nếu loader trả object lớn nó vẫn có thể bị lưu; cần chính sách admission phù hợp.

### Vì sao không giữ mọi thứ ở L1?

Giả sử một bản chi tiết 200 KiB có 2 GET/phút mỗi instance. Giữ nó 10 phút trong L1 tốn heap nhưng chỉ tránh được vài Redis GET. Trong khi đó, 200 KiB có thể chứa hàng chục bản tóm tắt nóng được đọc hàng trăm lần/giây. **Độ hữu dụng trên mỗi byte** thường nghiêng về nhóm nhỏ và nóng.

## 10. Redis L2: ưu tiên dữ liệu tái sử dụng trên toàn cụm

Redis dùng chung giúp một instance tải dữ liệu từ DB và các instance khác tận dụng lại. L2 thường phù hợp với những value có **cơ hội tái sử dụng toàn cụm**, kể cả khi từng instance hiếm khi đọc lại.

Một mẫu ghi với TTL:

```redis
SET catalog:prod:productSummary:v3:t:A:id:p-42 "{\"revision\":48,\"name\":\"Balo\"}" EX 60
TTL catalog:prod:productSummary:v3:t:A:id:p-42
PTTL catalog:prod:productSummary:v3:t:A:id:p-42
```

- `EX 60` tạo thời hạn 60 giây tại Redis từ thao tác `SET`.
- `TTL`, `PTTL` cho biết thời hạn còn lại.
- `GET` không tự làm mới TTL trong cấu hình Redis thông thường.
- `SET key value` mới không kèm thời hạn có thể làm **mất TTL trước đó**, trừ khi dùng tùy chọn như `KEEPTTL` đúng cách.
- Key có thể bị **evict trước TTL** nếu cấu hình memory policy và áp lực RAM dẫn tới eviction.

### Đo kích thước trước ghi

```java
byte[] encoded = objectMapper.writeValueAsBytes(versionedValue);
final int MAX_L2_PAYLOAD_BYTES = 256 * 1024;

if (encoded.length <= MAX_L2_PAYLOAD_BYTES && reusableAcrossNodes) {
    // RedisTemplate<String, byte[]> phải dùng serializer byte[] phù hợp.
    redisTemplate.opsForValue()
        .set(redisKey, encoded, Duration.ofSeconds(60));
}
```

Đây là khung minh họa, không đủ để biên dịch nếu thiếu biến/type/config. Trường hợp cần kiểm tra version, **không ghi `SET` vô điều kiện**; dùng adapter có CAS/fencing phù hợp và ghi TTL trong cùng thao tác nguyên tử. Các lệnh `SET` ở đây chỉ minh họa ngưỡng byte và thời hạn.

**Tránh đếm byte sai:** đo value sau **serializer thực tế** mà Redis client sử dụng, không chỉ `String.length()`. Và remember Redis memory usage lớn hơn `encoded.length` do key, data structure và allocator overhead.

### Tổng memory và eviction vẫn phải kiểm soát

Một value dưới 256 KiB không có nghĩa toàn bộ cache vừa ngân sách. Nếu 100.000 key × 100 KiB, payload đã xấp xỉ **9,54 GiB**, chưa kể overhead. Cần phối hợp:

- `maxmemory`/memory budget của Redis.
- Chính sách eviction được chọn và trạng thái `evicted_keys`.
- TTL theo loại giá trị.
- Cardinality của key, filter và phân trang.
- Quota/giới hạn cho tenant hoặc vùng cache nếu cần.
- Theo dõi network/CPU của shard và hot key.

## 11. Tầng ngoài cache: CDN, object storage và dữ liệu quá lớn

Với một file báo cáo 20 MiB, cách giải quyết không phải luôn là tăng `MAX_L2_PAYLOAD_BYTES` lên 20 MiB hoặc nhân bản file trong từng JVM.

Một hướng:

```text
Nguồn tạo báo cáo -> object storage lưu snapshot rev=84
                                |
                                +--> metadata nhỏ trong Redis:
                                     reportId, revision,
                                     size, status, objectReference

Client -> API kiểm tra quyền -> nhận đường tải/stream phù hợp
```

Ưu điểm:

- Không giữ blob lớn trong heap của mọi API instance.
- Tránh chuyển toàn bộ file qua Redis ở mỗi lần GET.
- Có thể tận dụng versioned object và streaming/range request.
- Redis chỉ giữ metadata nhỏ, thường xuyên được tra cứu.

**Không đưa URL tải dữ liệu riêng tư vào cache công khai**, và không coi việc biết object reference là quyền đọc. Với pre-signed URL, cần xác định TTL, quyền, phạm vi và quy tắc không để lộ URL; việc cấp URL phải tuân theo authorization hiện hành. CDN phù hợp chủ yếu với dữ liệu công khai hoặc đã có cơ chế cache-key/vary/authorization rõ ràng.

Nếu dữ liệu 20 MiB thường chỉ cần 50 dòng trên màn hình, **projection/pagination** có thể là biện pháp tốt hơn nén/chunking. Việc chia một blob lớn thành hàng trăm Redis key không tự giảm tổng byte truyền và còn tăng chi phí metadata, ghép mảnh, TTL cùng revision.

## 12. Spring Cache: nhiều CacheManager không tự thành L1 → L2

Spring Cache cho phép dùng `@Cacheable`, `@CachePut`, `@CacheEvict` với nhiều provider. Nhưng **cấu hình cả CaffeineCacheManager và RedisCacheManager không tự động tạo một cache nhiều tầng có thứ tự fallback, promotion và admission theo kích thước/tần suất**.

Đây là một điểm thường nhầm:

- **CompositeCacheManager** có thể tìm cache theo thứ tự các manager và trả về cache từ manager phù hợp, nhưng điều đó **không đồng nghĩa** một lần đọc sẽ thử Caffeine, rồi Redis, rồi DB với quy tắc promote dữ liệu như thiết kế ở bài.
- `@Cacheable(cacheNames="...")` được xử lý theo cấu hình CacheManager/cache resolver; nếu yêu cầu tiering thực sự, cần một **Cache adapter nhiều tầng** hoặc lớp service rõ ràng.
- `@Cacheable(sync=true)` có thể giúp phối hợp cùng key theo khả năng cache provider nhưng **không tạo distributed single-flight** toàn cụm.
- TTL trong Spring Cache thường thuộc provider/region, không phải một tham số TTL tiêu chuẩn cho từng lần gọi annotation.
- `@CacheEvict` không tự lan tới mọi Caffeine instance khi một Redis key bị xóa.

### Mẫu kiến trúc service tách các tầng

```java
public interface MultiTierProductCache {
    Optional<VersionedProduct> readL1(ProductKey key);
    Optional<VersionedProduct> readL2(ProductKey key);

    void maybePutL1(ProductKey key, VersionedProduct value);
    void maybePutL2(ProductKey key, VersionedProduct value);

    void invalidateAfterCommit(ProductKey key, long revision);
}
```

Đường đọc có thể điều phối như sau:

```text
readProduct(actor, tenantId, productId):
    authorize(actor, tenantId, productId)
    key = normalizedKey(tenantId, productId)

    l1 = cache.readL1(key)
    if usableByFreshnessPolicy(l1):
        return l1.payload

    l2 = cache.readL2(key)
    if usableByFreshnessPolicy(l2):
        if eligibleForL1(l2, estimatedHeapSize, observedLocalHeat):
            cache.maybePutL1IfFresh(key, l2)
        return l2.payload

    value = loadFromAppropriateAuthoritativeSource(key)
    if eligibleForL2(value):
        cache.maybePutL2IfFresh(key, value)
    if eligibleForL1(value):
        cache.maybePutL1IfFresh(key, value)

    return value.payload
```

Đây là **pseudocode kiến trúc**, không phải cách triển khai mặc định của Spring. Cần thêm timeout, retry, schema validation, phân quyền, version guard, xử lý negative result và single-flight khi tải nguồn. Nếu đọc cache không còn đủ mới, việc bypass không được trả bản cũ như dữ liệu có thẩm quyền.

### Vì sao cần một lớp điều phối riêng?

Admission L1/L2 có thể khác nhau, và một entry cần mang metadata `sourceRevision`/`hardExpiresAt`. Nếu dùng một annotation đơn giản cho toàn bộ đường đọc, rất khó kiểm soát:

- L2 hit có được nạp lên L1 hay không?
- Value 128 KiB có bị copy vào heap mọi instance không?
- TTL L1 có gia hạn tuổi nguồn không?
- Invalidation sau commit có lan tới cả hai tầng?
- Khi Redis lỗi, chính sách fallback nào được phép?

Lớp điều phối giúp những quyết định này **được viết, kiểm thử và đo lường rõ ràng**.

## 13. Không reset độ mới khi đưa value từ L2 lên L1

Một lỗi tinh vi khi dùng nhiều tầng:

```text
T=0s   PostgreSQL -> Redis L2: rev=17, TTL 60s
T=55s  Một API miss L1, lấy rev=17 từ Redis, ghi vào Caffeine TTL 20s
T=60s  Redis L2 hết hạn
T=70s  Caffeine L1 vẫn hit rev=17
T=75s  Caffeine mới hết hạn
```

Khi đó, tuổi của rev 17 đã lên tới 70 giây dù Redis L2 chỉ có TTL 60 giây. Vì vậy, **không lấy min(TTL_L1, TTL_L2) làm giới hạn stale toàn hệ thống**.

### Chuyển tiếp hard deadline theo nguồn

Giữ cùng một envelope khi đi qua các tầng:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {"id":"p-42","name":"Balo"}
}
```

Nếu tại T=55s L1 muốn nạp entry, hạn sử dụng cuối vẫn là **T=60s**, không phải T=75s. Có thể:

1. **Kiểm tra `hardExpiresAt` ở mọi L1 hit**; nếu quá hạn thì coi là miss dù object còn trong RAM.
2. Đặt TTL thực tế cho L1 bằng **min(TTL của L1, thời hạn còn lại tới hard deadline)** và vẫn giữ metadata để phòng sai lệch đồng hồ/lỗi nhánh khác.
3. Sử dụng expiration policy theo entry nếu cần, với độ dài TTL được tính an toàn.

Một lần copy từ Redis **không phải một lần đọc nguồn có thẩm quyền**. Chỉ reset `validatedAt` khi có bằng chứng một lần xác minh nguồn **đủ mới theo consistency contract**.

### Clock giữa các node

- Trong một JVM, có thể dùng clock/ticker đơn điệu cho thời lượng TTL.
- Khi truyền `hardExpiresAt` giữa JVM/Redis, cần timestamp có cùng quy ước và tính đến **clock skew**.
- Không so trực tiếp `System.nanoTime()` của JVM A với JVM B.
- Với yêu cầu giới hạn cứng, dùng biên an toàn hoặc một cơ chế xác minh mạnh hơn chỉ timestamp không đáng tin.

**Tuổi entry không đồng nghĩa độ mới nguồn.** Nếu PostgreSQL replica chậm, một value vừa nạp vào Redis có tuổi 0 nhưng vẫn cũ hơn phiên bản primary. Source revision và đường đọc phù hợp vẫn cần thiết.

## 14. Invalidation: càng nhiều tầng càng nhiều điểm có thể stale

Giả sử sản phẩm đang được giữ ở 12 Caffeine instance và một Redis L2. Writer cập nhật giá trong PostgreSQL và xóa key Redis.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant R as Redis L2
    participant A as Caffeine L1-A
    participant B as Caffeine L1-B
    W->>DB: UPDATE rev 17 -> rev 18; COMMIT
    W->>R: Invalidate product key
    Note over A,B: L1 vẫn có thể giữ rev 17
    A->>A: GET rev 17 từ local cache
    B->>B: GET rev 17 từ local cache
```

**Một lệnh DEL ở Redis không tự xóa các bản sao Caffeine.** Nếu có consumer Kafka thuộc cùng một consumer group chạy trên mỗi instance, một event **không tự được broadcast tới mọi instance**; thông thường một record trong partition được xử lý bởi một consumer trong group.

Các cách phối hợp:

- **L1 TTL ngắn + L2 invalidation** khi nghiệp vụ chấp nhận độ trễ xác định.
- **Broadcast invalidation đến tất cả instance** hoặc kênh pub/sub, có xử lý reconnect/missed event.
- **Generation/version check** khi đọc L1 để biết bản cục bộ còn phù hợp.
- **Không dùng L1 cho dữ liệu cần phản ánh thay đổi tức thời** nếu chi phí bảo đảm nhất quán quá cao.
- **Đọc nguồn có thẩm quyền** ở đường quyết định quan trọng như chốt giá, giữ hàng hoặc kiểm tra quyền nhạy cảm.

### Stale fill sau khi xóa cache

Một request có thể đọc rev 17 trước commit, rồi ghi rev 17 vào Redis **sau khi** consumer đã xóa key vì rev 18. Nếu chỉ so với value hiện có, key đang trống không giúp phát hiện rev 17 đã cũ.

Nếu nghiệp vụ yêu cầu chặn race này, cần **version floor/tombstone/generation** cùng phép so–ghi nguyên tử phù hợp, không chỉ TTL hay `DEL`. Với Redis có thể dùng Lua hoặc CAS phù hợp; Caffeine `asMap().compute` chỉ bảo vệ trong từng instance. Event đến muộn và read replica lag vẫn phải được xử lý riêng.

## 15. Chính sách chọn dữ liệu cần tính cả chi phí cập nhật

Không chỉ đọc nhiều là nên cache ở mọi tầng. Một key có thể được đọc 100 lần/giây nhưng **ghi đổi 50 lần/giây**. Nếu mỗi lần đổi phải fan-out invalidation tới 40 API instance và prewarm lại, chi phí quản lý có thể vượt lợi ích giảm Redis GET.

Hãy thêm vào quyết định:

| Yếu tố | Tác động tới chọn tầng |
| --- | --- |
| **Read frequency cao** | Có lợi cho L1/L2 nếu có reuse thực |
| **Update frequency cao** | Làm giảm thời gian một version được tái sử dụng, tăng invalidation và miss |
| **Fan-out lớn** | Một cập nhật phải xử lý nhiều bản sao L1 |
| **Read replica lag** | Bản vừa được refill có thể vẫn stale dù TTL mới |
| **Payload lớn** | Tăng network, heap, GC và memory per copy |
| **TTL rất ngắn** | Key lạnh có ít cơ hội hit, refresh/load thường xuyên |
| **Độ nhạy dữ liệu** | Có thể không nên chia sẻ trong L2 hoặc cần key/authorization rất chặt |
| **Negative caching** | Đòi sentinel rõ, TTL ngắn và invalidation sau CREATE |

Một quyết định thực dụng:

- **Nóng + ít đổi + nhỏ:** ứng viên tốt cho cả L1 và L2.
- **Nóng + đổi thường xuyên:** L2 với invalidation nhanh, L1 rất ngắn hoặc version-aware; đôi khi bỏ L1.
- **Lạnh + lớn:** thường bỏ L1; cân nhắc snapshot/streaming.
- **Lạnh + rẻ để tạo:** có thể bỏ cả hai tầng.
- **Dữ liệu quyết định giao dịch:** chỉ dùng cache làm hint nếu đường chính phải xác minh tại nguồn.

## 16. Chọn TTL theo tầng mà không nhân đôi tuổi

Một policy minh họa:

```text
ProductSummary:
  Hard freshness age từ lần xác nhận nguồn: tối đa 60s
  Redis L2 physical TTL: tối đa 60s
  Caffeine L1 TTL: tối đa 10s và không vượt hardExpiresAt
  Invalidation: event sau commit khi product thay đổi
  Refresh: có điều phối theo key nóng, kiểm tra revision
```

**Vì sao L1 thường có TTL ngắn hơn?** Nó giới hạn thời gian một bản sao cục bộ có thể không biết invalidation ở tầng chia sẻ. Nhưng **TTL ngắn ở L1 không bảo đảm người dùng thấy bản mới** nếu L1 liên tục nạp lại từ L2 đang cũ.

Chính sách thực sự gồm:

1. **Physical TTL** tại mỗi provider.
2. **Hard deadline** từ lần xác nhận nguồn đủ mới, truyền giữa các tầng.
3. **Invalidation** khi biết thay đổi.
4. **Version/revision policy** khi nhiều reader, refresher và consumer ghi đồng thời.
5. **Fallback khi nguồn/cache lỗi** với giới hạn stale riêng theo nghiệp vụ.

Nếu dùng stale-while-revalidate, phải định nghĩa **soft threshold** và **hard deadline**. Refresh chậm hoặc thất bại không được ngầm gia hạn hard deadline. Với dữ liệu không cho phép stale quá hạn, reader phải chờ bản mới trong giới hạn hoặc trả lỗi/degraded response thay vì phục vụ giá trị cũ.

## 17. Chống stampede khi nhiều tầng cùng miss

Một key nóng có thể được giữ ở Caffeine nhiều instance. Khi nguồn thay đổi, toàn bộ L1 và Redis bị invalidate, hàng nghìn request cùng rơi xuống DB.

```text
API node A: L1 miss -> L2 miss -> SELECT
API node B: L1 miss -> L2 miss -> SELECT
...
API node Z: L1 miss -> L2 miss -> SELECT
```

Các công cụ:

1. **Single-flight cục bộ:** gộp nhiều request cùng key trong một JVM.
2. **Distributed coalescing khi cần:** giảm load trùng giữa instance qua lock/coordinator có timeout và owner token.
3. **Version guard/fencing:** leader cũ không được ghi revision thấp sau leader mới, kể cả khi lock đã hết hạn.
4. **Refresh-ahead cho key nóng:** nạp trước hạn nếu nguồn/độ mới cho phép.
5. **TTL jitter:** phân tán expiration của **nhiều key**; không chữa overload một key đang hit.
6. **Backpressure:** giới hạn nguồn, queue hữu hạn, retry/backoff, circuit breaker.
7. **Lưu metadata nhỏ thay blob lớn:** tránh cache miss dẫn tới việc tái tạo file lớn nhiều lần.

**Distributed lock không tự giúp khi Redis đang nghẽn vì cache hit.** Khi đó giải pháp phù hợp hơn có thể là L1, giảm payload, đọc từ replica được phép hoặc CDN/edge cho nội dung phù hợp. Phải xác định **nút thắt thật** trước khi chọn biện pháp.

## 18. Bảo vệ phạm vi key và dữ liệu cá nhân hóa

Chọn vị trí đặt dữ liệu không chỉ là bài toán memory. Cả L1 và L2 đều có thể gây **rò rỉ dữ liệu** nếu key hoặc thời điểm kiểm tra quyền sai.

Ví dụ key không an toàn:

```text
userDashboard:user-42
```

Nếu có nhiều tenant với ID user trùng nhau hoặc dashboard phụ thuộc role/permission, key trên có thể không đủ phạm vi. Cần xác định mọi chiều ảnh hưởng giá trị:

```text
dashboard:v4:t:tenant-A:u:user-42:roleVersion:8
```

Nhưng không phải cứ thêm `roleVersion` là bỏ được authorization. **Kiểm tra quyền phải chạy cho mọi request** trong đường bắt buộc, vì cache hit của Spring `@Cacheable` có thể bỏ qua thân method. Một bản cache theo vai trò cũ có thể nguy hiểm nếu quyền đã bị thu hồi.

### Nguyên tắc lựa chọn tầng khi có dữ liệu nhạy cảm

- Không lưu payload cá nhân hóa dưới key công khai/chung.
- Không để nhiều tenant dùng chung namespace thiếu tenant.
- Không cache quyền nhạy cảm quá mức mà nghiệp vụ cho phép.
- Không cache thông tin có thể bị thu hồi ngay mà không có đường kiểm chứng phù hợp.
- Không đưa token, email hoặc PII thô vào key/metric/log nếu có cách định danh an toàn hơn.
- Với CDN/edge, chỉ cache dữ liệu công khai hoặc đã thiết kế đúng `Vary`, authorization và invalidation.

Một hot key chung có thể tạo hit rate rất cao nhưng nếu chứa dữ liệu của sai tenant thì đó là **lỗi bảo mật**, không phải thành công tối ưu.

## 19. Quan sát đúng các tầng và điều chỉnh admission

Các chỉ số cần đo không dừng ở cache hit rate tổng:

| Chỉ số | Câu hỏi nó trả lời |
| --- | --- |
| `l1_hit_rate` theo instance/region | Key được dùng lại ngay tại JVM bao nhiêu lần? |
| `l2_hit_rate` **trên số request đến L2** | Redis giải quyết được bao nhiêu L1 miss? |
| `l2_requests_per_second` | L1 có thực sự giảm network Redis không? |
| `source_query_qps` | Tổng miss nhiều tầng còn gây bao nhiêu tải DB? |
| `payload_serialized_bytes` p50/p95/p99/max | Những value nào tốn network và Redis memory? |
| `estimated_heap_bytes` và GC/heap | L1 có lấn bộ nhớ ứng dụng? |
| `cache_admission_accepted/rejected_total` | Bao nhiêu key bị bypass do size/heat/freshness? |
| `cache_evicted_total` và Redis `evicted_keys` | Hạn dung lượng làm rơi key nóng không? |
| `cache_expired_total` | Miss đến từ TTL hay từ eviction/invalidation? |
| `hot_key_topK_requests` và topK bytes có giới hạn | Key nào chiếm tài nguyên không cân đối? |
| `refresh_duration`/`refresh_failures` | Background refresh có gây tải nhưng không cải thiện freshness? |
| `commit_to_visible_lag` / stale-read sampling | Dữ liệu sau update thực sự mới khi nào? |
| `version_regression_rejected_total` | Có request/load cũ cố ghi đè bản mới không? |
| `redis_node_cpu/network/latency` | Có hot shard dù hit rate cao không? |
| `cache_failover_bypass_requests` | Khi Redis lỗi, backend có nguy cơ quá tải không? |

Với metrics theo key, **không tạo một label riêng cho mọi tenantId/productId**. Sử dụng top-K sampling, bucket theo loại value và log/tracing có phân quyền. Số liệu kích thước cũng cần đo ở các mức khác nhau: bytes serialized của L2 và ước lượng heap L1.

### Tránh kết luận từ một chỉ số

- **L1 hit 99%** không chứng minh giá trị đúng phiên bản.
- **Redis memory thấp** không chứng minh cache hiệu quả: có thể mọi request đều bypass và dồn lên DB.
- **L2 hit cao** nhưng Redis node nghẽn có thể do một hot key hoặc value lớn.
- **DB QPS giảm** nhưng memory/GC tăng mạnh có thể làm API chậm hơn.
- **p99 API tốt hơn** mà commit-to-visible xấu đi có thể vi phạm hợp đồng nghiệp vụ.

Chọn nơi đặt dữ liệu là **quyết định đa mục tiêu**, phải đo kết quả end-to-end.

## 20. Quy trình triển khai theo từng giai đoạn

### Giai đoạn A — phân nhóm dữ liệu

Chọn các cache region như `productSummary`, `productDetail`, `categoryPage`, `reportMetadata`. Với mỗi nhóm:

1. Đo p50/p95/p99 payload, serialized bytes và ước lượng heap.
2. Đo hit/miss, tần suất key xuất hiện lại và chi phí miss.
3. Ghi yêu cầu freshness, invalidation, tenant scope và tính nhạy cảm.
4. Xác định số instance, memory budget và network Redis có thể chịu.
5. Phân loại key nhỏ/nóng, vừa/lặp lại, lớn/lạnh, hoặc không phù hợp cache.

### Giai đoạn B — thử admission bảo thủ

- Cho **summary nhỏ và nóng** vào L1/L2.
- Cho **detail vừa có reuse** vào L2, chưa vội nhân vào L1.
- Bypass **báo cáo lớn/lạnh**, hoặc lưu snapshot ngoài cache.
- Chọn TTL và version metadata đúng.
- Đặt giới hạn `maximumWeight`/memory và trần kích thước mỗi entry.

### Giai đoạn C — đo trên traffic đại diện

So baseline và canary:

| Tiêu chí | Baseline (chưa có L1 hoặc admission cũ) | Canary policy mới |
| --- | --- | --- |
| API p50/p95/p99 | Đo thực | Đo thực |
| GET Redis/giây, network | Đo thực | Đo thực |
| DB QPS và p99 query | Đo thực | Đo thực |
| L1/L2 hit và miss theo region | Đo thực | Đo thực |
| Heap, GC, Redis used memory/eviction | Đo thực | Đo thực |
| Version mismatch, stale-read lag | Đo thực | Đo thực |
| Admitted/rejected bytes và key count | Đo thực | Đo thực |

**Canary không được làm nhiễu cùng một key Redis bằng hai TTL/serializer khác nhau** nếu các phiên bản đang ghi lên cùng namespace. Khi đổi schema/serializer, cần versioned key hoặc phối hợp rolling deployment để không giải mã sai.

### Giai đoạn D — điều chỉnh và rollback

- Nếu Redis GET giảm nhưng GC tăng, hạ ngưỡng L1 hoặc dùng projection nhỏ hơn.
- Nếu DB QPS tăng vì bypass nhiều key nóng vừa/lớn, xem lại admission L2 hoặc tạo snapshot.
- Nếu cache hit cao nhưng stale lag tăng, xem invalidation/fan-out/TTL và read replica.
- Nếu một shard nghẽn, xem hot key, bytes và placement trước khi chỉ thêm Redis node.
- Nếu Redis memory tăng, xem cardinality, eviction, TTL và key dẫn xuất.
- Đặt ngưỡng rollback theo **latency, tải nguồn, dung lượng và độ mới**, không chỉ theo hit rate.

## 21. Ma trận kiểm thử thiết kế nhiều tầng

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Value 4 KiB, đọc liên tục cùng key | Có thể vào L1 và L2; giảm rõ GET Redis |
| Value 200 KiB, hiếm khi đọc ở cùng instance | Có thể chỉ L2 hoặc bypass; không tự nạp L1 |
| Value lớn hơn trần của L2 | Trả dữ liệu đúng hoặc dùng đường tải khác; không biến thành `NOT_FOUND` |
| Hai tenant có cùng productId | Không lẫn key/payload, mọi đường đều kiểm tra quyền |
| Cùng key đổi kích thước sau thêm trường schema | Admission được tính lại, không làm tràn heap |
| Caffeine hit sau khi Redis hết TTL | Hard deadline từ nguồn không bị kéo dài |
| L1 nạp lại value cũ từ L2 trước hạn | Không reset `hardExpiresAt` của nguồn |
| Redis bị evict key trước TTL | Đường đọc xử lý L2 miss bình thường, không giả định DB đã xóa |
| 12 instance cùng giữ L1 value | Tổng memory/GC được đo và trong ngân sách |
| Writer commit UPDATE và chỉ xóa Redis | Chính sách L1 không giữ stale vượt SLO |
| Reader rev 17 fill sau invalidate rev 18 | Version guard/floor chặn khi yêu cầu nhất quán đòi hỏi |
| Key nóng expire đồng thời nhiều node | Single-flight/backpressure hạn chế lượt load DB |
| Redis lỗi hoàn toàn | Có degrade/timeout và giới hạn QPS xuống nguồn |
| Dữ liệu báo cáo chuyển sang object storage | Metadata cache đúng revision, quyền tải được kiểm tra |
| Read replica chậm nhưng cache entry vừa nạp | Không nhầm age nhỏ với dữ liệu mới nhất |
| Refresh nền chạy liên tục cho cold keys | Có thể ngừng refresh vì chi phí vượt lợi ích |
| Query filter tạo hàng triệu biến thể | Giới hạn key cardinality và tránh cache pollution |
| Spring dùng hai CacheManager | Kiểm thử thực tế L1→L2 và promote; không mặc định composite là tiered cache |
| Đổi policy từ chỉ Redis sang L1+L2 | Cùng key/version/TTL/invalidation đúng sau rollout |
| Metric label theo từng ID | Không phát sinh cardinality quá lớn |

Nên dựng các tình huống **cố ý gây race** bằng latch/barrier và kiểm soát thời gian cache, thay vì chỉ kiểm tra một request GET tuần tự. Với nhiều tầng, test phải chạy trên nhiều API instance thật hoặc môi trường mô phỏng phù hợp, không chỉ trên một instance dùng in-memory stub.

## 22. Bài tập thiết kế: catalog 12 instance và ba nhóm dữ liệu

Một API catalog có:

```text
12 API instance (JVM)
Caffeine L1: budget 128 MiB/instance
Redis L2: budget 4 GiB cho vùng catalog
PostgreSQL: nguồn có thẩm quyền

Tổng traffic: 8.000 request/s

Nhóm A - ProductSummary:
  4 KiB/entry serialized
  500 sản phẩm nóng, tổng 6.000 request/s
  Miss nguồn 25 ms
  Thay đổi không thường xuyên

Nhóm B - ProductDetail:
  120 KiB/entry serialized
  10.000 sản phẩm, tổng 1.500 request/s
  Miss nguồn 120 ms
  Thay đổi một số trường mỗi vài phút

Nhóm C - ExportReport:
  8 MiB/entry
  300 báo cáo, tổng 500 request/s
  Tạo từ nguồn 2 giây/báo cáo
  Mỗi báo cáo có ít lượt đọc lại ở cùng instance

Yêu cầu:
  ProductSummary/Detail phải có invalidation sau UPDATE
  Dữ liệu hiển thị có giới hạn stale theo nghiệp vụ
  Chốt giá và giữ hàng cần xác minh tại nguồn có thẩm quyền
```

### Câu hỏi

1. Nhóm nào là ứng viên tốt nhất cho **L1 + L2**? Dựa vào số lượt đọc lại và kích thước, không chỉ tổng request.
2. Với nhóm A, nếu mỗi JVM giữ 500 entry × 4 KiB, payload xấp xỉ bao nhiêu KiB mỗi instance và bao nhiêu trên 12 instance, chưa tính heap overhead?
3. Nếu nhóm A đạt **98% L1 hit rate** trên 6.000 req/s, Redis sẽ tránh được khoảng bao nhiêu GET/s so với không có L1, bỏ qua refresh?
4. Với nhóm B, nếu giữ cả 10.000 value × 120 KiB trong mỗi JVM, chỉ riêng payload trên mỗi JVM đã bao nhiêu MiB? Có phù hợp budget 128 MiB không?
5. Nhóm C có miss 2 giây: vì sao chỉ bỏ cache mà không có giải pháp khác có thể khiến nguồn quá tải? Đề xuất snapshot/object storage hoặc pagination như thế nào?
6. Nếu một ProductDetail vừa được nạp từ Redis L2 lúc TTL gần hết, làm sao không kéo dài **hard age** khi cache lên Caffeine?
7. Khi UPDATE product rev=18, cần xử lý invalidation L1 và L2 thế nào? Vì sao chỉ DEL Redis chưa đủ?
8. Nếu reader rev=17 tới muộn sau invalidation rev=18, dùng cơ chế gì ngăn ghi lùi?
9. Những chỉ số nào chứng minh policy mới vừa tăng hiệu năng, vừa không làm tăng memory/GC hoặc stale lag?
10. Nếu autoscale từ 12 lên 24 instance, chi phí bản sao L1 và số refresh phân tán thay đổi ra sao?

### Gợi ý tính toán

- **Nhóm A:** \(500\times4\text{ KiB}=2.000\text{ KiB}\approx1{,}95\text{ MiB}\) payload/JVM. Trên 12 JVM ≈ **23,44 MiB** payload, chưa kể object/metadata.
- Với 98% L1 hit trên 6.000 req/s, chỉ còn \(6.000\times0{,}02=120\) GET/s tới Redis qua đường L1, thay vì ~6.000 GET/s; giảm danh nghĩa **5.880 GET/s**.
- **Nhóm B:** \(10.000\times120\text{ KiB}=1.200.000\text{ KiB}\approx1.171{,}88\text{ MiB}\) payload/JVM, **vượt rất xa** 128 MiB ngay cả khi chưa tính overhead. L2 hoặc admission chọn lọc phù hợp hơn việc sao chép tất cả vào L1.
- **Nhóm C:** vì 500 req/s mà mỗi lần tính báo cáo mất 2 giây, nếu không có reuse, snapshot hoặc single-flight, có thể gây tải nguồn rất lớn. Cần hiểu **số request/key** và khả năng chia sẻ snapshot, không chỉ tổng request.
- **Autoscale:** tăng instance có thể giảm tải/request trên từng JVM nhưng nhân đôi khả năng giữ các bản L1 và số tác vụ refresh nếu không phối hợp.

### Checklist chọn dữ liệu theo tầng

- [ ] Đã đo phân phối kích thước **sau serialization** và ước lượng heap, không chỉ số ký tự.
- [ ] Đã đo tần suất truy cập/key ở **mỗi instance** và trên **toàn cụm**.
- [ ] Biết chi phí miss, số lần đọc lại, tần suất cập nhật và độ mới chấp nhận.
- [ ] Có ngưỡng admission riêng cho Caffeine L1 và Redis L2.
- [ ] Có `maximumWeight`/memory limit, eviction, TTL và trần entry phù hợp.
- [ ] Không nhân bản blob lớn trên mọi JVM nếu có projection/streaming/object storage tốt hơn.
- [ ] L1 không kéo dài hard expiration khi nạp bản từ L2.
- [ ] Invalidation sau commit bao phủ các tầng và key dẫn xuất liên quan.
- [ ] Có version/fencing khi cần chặn stale fill và đọc từ replica cũ.
- [ ] Có single-flight/backpressure khi nhiều tầng cùng miss.
- [ ] Đã thử Spring Cache với adapter nhiều tầng thực, không giả định nhiều manager tự cascade.
- [ ] Metrics gồm L1/L2 hit, Redis QPS, DB QPS, p95/p99, memory/GC và freshness.
- [ ] Có canary/rollback và đánh giá lại khi key thay đổi độ nóng theo thời gian.

## Kết luận

**Dữ liệu nên được đặt ở tầng cache mang lại lợi ích tái sử dụng lớn nhất so với bộ nhớ và chi phí quản lý mà tầng đó phải gánh.** Những value **nhỏ, được đọc lặp lại trên từng JVM** thường là ứng viên tốt cho Caffeine L1; value **vừa, tái sử dụng giữa nhiều instance** phù hợp hơn với Redis L2; dữ liệu **lớn, ít tái sử dụng hoặc có đường phân phối riêng** nên được rút gọn, phân trang, lưu snapshot/object storage hoặc bỏ cache. Hãy kết hợp **kích thước, tần suất, chi phí miss, số bản sao, update frequency và freshness SLO**, thay vì chỉ chọn dựa trên hit rate.

Khi thêm tầng cache, phải bảo toàn **TTL từ lần xác nhận nguồn, invalidation sau commit, version guard và phân quyền**. Dùng admission/weight/eviction để kiểm soát dung lượng, single-flight để tránh dồn tải khi nhiều tầng miss, và đo **latency, Redis GET, DB QPS, heap/GC, độ mới** để biết lợi ích có thực sự lớn hơn chi phí hay không.
