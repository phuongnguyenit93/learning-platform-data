# Chính sách theo thứ tự vào và chọn ngẫu nhiên

## Mục tiêu học tập

Trong chương **Dung lượng và loại bỏ** của module **DATA_CACHING**, bài này tập trung vào hai cách chọn mục cache cần loại khi không còn đủ dung lượng: **FIFO (First In, First Out)** và **Random eviction**. Sau khi học, bạn có thể:

- Giải thích khác biệt giữa **eviction**, **expiration** theo TTL, **invalidation** và **admission**.
- Mô phỏng FIFO và Random khi cache đầy, phân biệt thứ tự nạp với thời điểm truy cập gần nhất.
- Đánh giá ưu, nhược điểm của mỗi chính sách dựa trên phân bố lượt đọc, hot key, kích thước value và ngân sách bộ nhớ.
- Phân biệt FIFO và Random với LRU, LFU; nhận biết vì sao chính sách đơn giản vẫn có thể gây nhiều cache miss.
- Hiểu khả năng cấu hình thực tế của **Redis, Caffeine và Spring Cache** để tránh giả định mọi provider đều hỗ trợ cùng một thuật toán.
- Thiết kế thử nghiệm, đo hit ratio, độ trễ p95/p99, tải nguồn, số lần eviction và chi phí vận hành.

## 1. Vì sao cache phải chọn entry để loại bỏ?

Cache giữ bản sao dữ liệu để giảm số lần truy vấn database, API hoặc thực hiện phép tính tốn kém. Nhưng RAM và ngân sách chi phí luôn hữu hạn. Khi cache đạt giới hạn, hệ thống thường phải chọn **entry nào sẽ rời cache** để có chỗ cho dữ liệu mới.

Giả sử cache chỉ giữ được **ba key**. Sau khi nạp `A`, `B`, `C`, hệ thống nhận yêu cầu đưa `D` vào:

```text
Dung lượng tối đa: 3 entry

Trước: [ A | B | C ]
Yêu cầu nạp: D

Cần quyết định:
- Có chấp nhận D vào cache không?
- Nếu chấp nhận, nên loại A, B hay C?
```

Hai quyết định liên quan nhưng khác nhau:

1. **Admission (quyết định nạp):** có đáng cho entry mới chiếm tài nguyên cache?
2. **Eviction (quyết định loại):** nếu cần chỗ, entry nào đang lưu nên bị loại?

Nhiều ví dụ nhập môn giả định **mọi entry mới đều được nạp**. Trong hệ thống thật, một chính sách admission có thể từ chối một kết quả chỉ được đọc một lần để bảo vệ hot set. FIFO và Random trong bài này chủ yếu trả lời **câu hỏi eviction**.

### 1.1. Eviction khác expiration và invalidation

| Khái niệm | Tác nhân | Ví dụ | Điều nó **không** bảo đảm |
| --- | --- | --- | --- |
| **Eviction** | Chính sách dung lượng/nhà cung cấp cache | Cache đủ 3 entry, nạp D nên loại một entry | Entry bị loại không nhất thiết đã cũ hoặc không còn đúng |
| **Expiration (TTL)** | Thời hạn đã đặt | A sống tối đa 5 phút từ lúc ghi | Không xác nhận A vẫn khớp database trong 5 phút |
| **Invalidation** | Logic ứng dụng/sự kiện cập nhật | Xóa A ngay sau khi database cập nhật A | Không giải quyết tự động dung lượng cache |
| **Admission** | Chính sách quyết định có lưu | Không cache kết quả ít khả năng dùng lại | Không thay cho invalidation hay TTL |

Một entry có thể bị eviction **trước TTL** dù dữ liệu còn hợp lệ. Ngược lại, một entry hết TTL có thể bị bỏ khi truy cập hoặc được dọn nền tùy provider; nó không cần đợi cache đầy. **Chính sách eviction không phải chính sách đảm bảo độ mới.**

### 1.2. Giới hạn theo số entry và theo byte

Hai giới hạn không tương đương:

- **Entry count:** tối đa 10.000 key/value, bất kể value lớn hay nhỏ.
- **Memory/weight budget:** giới hạn chi phí bộ nhớ hoặc trọng số ước tính, có thể khiến một entry lớn đẩy ra nhiều entry nhỏ.

Ví dụ, 100.000 value có kích thước dữ liệu thuần trung bình **2 KiB** cần khoảng:

```text
100.000 × 2 KiB = 200.000 KiB ≈ 195,3 MiB
```

Đây mới là **dữ liệu thuần**. Bộ nhớ thực tế còn có key, metadata, cấu trúc cache, đối tượng Java/serialization, bộ cấp phát, biến thiên kích thước và phần dự phòng. Vì vậy cần đo dung lượng thực thay vì chỉ nhân số entry với một kích thước giả định.

## 2. FIFO: vào trước thì bị loại trước

**FIFO (First In, First Out)** lựa chọn entry được **đưa vào cache sớm nhất trong những entry còn lưu** làm ứng viên eviction tiếp theo.

Ý tưởng hàng đợi:

```text
Đầu hàng đợi (cũ nhất)                Cuối hàng đợi (mới nhất)
        A                 B                      C

Khi thêm D và cache đầy:
- Loại A.
- Giữ B, C.
- Đưa D vào cuối.

Kết quả: B -> C -> D
```

FIFO theo **thứ tự nạp**, không theo mức độ phổ biến hoặc lần truy cập gần nhất. Một entry được đọc liên tục vẫn có thể bị loại nếu nó là entry lâu nhất trong hàng đợi.

### 2.1. Mô phỏng từng bước

Cache có sức chứa ba entry, ban đầu trống. Chuỗi request là:

```text
A, B, C, A, D, A
```

Giả định: mỗi cache miss thành công đều nạp key mới; không có TTL, invalidation hay từ chối admission; thứ tự hiển thị từ **cũ nhất → mới nhất**.

| Bước | Request | Hit/Miss | Cache FIFO sau bước | Bị loại |
| ---: | --- | --- | --- | --- |
| 1 | A | Miss | A | — |
| 2 | B | Miss | A, B | — |
| 3 | C | Miss | A, B, C | — |
| 4 | A | **Hit** | A, B, C | — |
| 5 | D | Miss | B, C, D | **A** |
| 6 | A | Miss | C, D, A | **B** |

FIFO có **1 hit trên 6 request**, tức hit ratio `1/6 ≈ 16,7%`. Lượt đọc `A` ở bước 4 không chuyển A xuống cuối hàng đợi, nên A vẫn là entry cũ nhất và bị loại ở bước 5.

### 2.2. Thao tác nào thay đổi thứ tự FIFO?

Cần ghi rõ trong hợp đồng cache:

| Thao tác | FIFO chuẩn theo thứ tự nạp |
| --- | --- |
| Đọc một key đang tồn tại (hit) | **Không** thay vị trí |
| Nạp một key chưa có | Đặt key ở cuối |
| Nạp khi đầy | Loại entry ở đầu rồi thêm key mới |
| Chủ động xóa/invalidate key | Bỏ entry khỏi hàng đợi |
| Key hết TTL | Loại khỏi tập entry hợp lệ theo chính sách TTL |
| Ghi đè value của key đã có | Phải **quy định rõ** có giữ vị trí hay coi là nạp lại |

Một triển khai FIFO bằng cấu trúc duy trì **insertion order** thường giữ vị trí khi thay thế value của key đang có; nếu xóa rồi chèn lại, key sẽ được coi như một lần nạp mới. Không để những khác biệt này thành hành vi bất ngờ khi nâng cấp thư viện.

### 2.3. Ưu điểm của FIFO

- **Dễ hiểu, dễ mô phỏng:** thứ tự nạp là quy tắc lựa chọn rõ ràng.
- **Metadata ít:** không cần cập nhật vị trí khi mỗi lần đọc hit.
- **Dễ kiểm soát chi phí truy cập:** hàng đợi liên kết hoặc cấu trúc tương đương cho phép loại entry cũ nhất hiệu quả khi giới hạn theo số key.
- **Phù hợp cho yêu cầu đơn giản:** nhiều entry có giá trị tương đương và được dùng lại ít sau khi nạp; không cần thuật toán nhận diện độ nóng phức tạp.

**Hạn chế chính:** FIFO không biết entry nào vẫn được truy cập thường xuyên. Nó có thể loại một hot key chỉ vì key đó được nạp từ lâu, tạo miss lặp lại, tăng tải nguồn và có thể kích hoạt stampede.

## 3. Random eviction: chọn ngẫu nhiên entry cần loại

**Random eviction** chọn một entry từ tập **đủ điều kiện bị loại** bằng một cơ chế ngẫu nhiên, thay vì dựa vào thứ tự nạp hoặc lịch sử sử dụng.

Với cache đang có `A, B, C` và cần nạp `D`, trong mô hình lý tưởng chọn **đều** từ ba entry:

```text
P(loại A) = 1/3
P(loại B) = 1/3
P(loại C) = 1/3
```

Một lần chạy có thể loại B, lần khác loại A. **Không thể khẳng định chính xác entry nào sẽ rời cache trong một lần chạy** nếu không biết kết quả chọn ngẫu nhiên.

### 3.1. Mô phỏng cùng chuỗi truy cập

Vẫn với `A, B, C, A, D, A` và sức chứa ba entry:

1. A, B, C là ba miss đầu, cache có A, B, C.
2. Lần đọc A ở bước 4 là hit.
3. Khi nạp D ở bước 5, Random chọn một trong A, B, C.
4. Nếu Random loại **A** (xác suất `1/3`), bước 6 sẽ miss.
5. Nếu Random loại **B hoặc C** (xác suất `2/3`), bước 6 sẽ hit.

Trong **mô hình chọn đều và chuỗi đã cho**, số hit kỳ vọng:

```text
Hit chắc chắn ở bước 4 = 1
Hit kỳ vọng ở bước 6 = 2/3

Tổng hit kỳ vọng = 1 + 2/3 = 5/3
Hit ratio kỳ vọng = (5/3) / 6 = 5/18 ≈ 27,8%
```

Đây là **kỳ vọng xác suất trên ví dụ cụ thể**, không phải kết quả bảo đảm hay chứng minh Random luôn tốt hơn FIFO. Một lần chạy Random có thể tốt hơn, bằng hoặc kém một chính sách khác tùy trace và lựa chọn entry.

### 3.2. Ưu điểm và hạn chế

| Khía cạnh | Nhận xét |
| --- | --- |
| Đơn giản về tiêu chí | Không cần lưu tần suất và thời điểm truy cập của mọi entry |
| Không phụ thuộc thứ tự nạp | Một entry cũ không tự động là nạn nhân tiếp theo |
| Phù hợp làm baseline | Hữu ích khi so sánh một policy phức tạp có thật sự tốt hơn cách chọn đơn giản không |
| Khó dự báo một lần eviction | Kết quả thay đổi giữa các lần chạy nếu seed/tập key thay đổi |
| Không bảo vệ hot key | Entry rất phổ biến vẫn có xác suất bị chọn |
| Không tính kích thước/chi phí nạp | Một entry nhỏ và entry lớn có thể có xác suất tương đương nếu chọn đều theo key |
| Cần quy tắc chọn đúng tập ứng viên | Không nên chọn nhầm entry đang pinned hoặc key không thuộc phạm vi được phép loại |

**Random không đồng nghĩa chọn một byte ngẫu nhiên trong bộ nhớ**. Một policy chọn đều theo key có xác suất như nhau cho các entry đủ điều kiện; nhà cung cấp cache có thể triển khai chi tiết khác, nên cần kiểm tra semantics thực tế.

### 3.3. Rủi ro với hot set

Giả sử cache có 100 key, trong đó **3 key rất nóng**. Nếu Random chọn đều một key trong số 100 entry làm nạn nhân, xác suất loại **bất kỳ hot key nào trong một lần eviction** là:

```text
P(loại một hot key) = 3 / 100 = 3%
```

Con số 3% là **xác suất trong mô hình giả định**. Nếu có nhiều lần eviction, xác suất ít nhất một hot key bị loại sẽ tăng, nhưng các lần chọn không độc lập đơn giản khi tập entry thay đổi. Nếu một hot key bị loại, request kế tiếp tới key đó có thể miss và gây tải lớn lên nguồn.

Chọn ngẫu nhiên không tự trở thành một chính sách chống cache stampede. Cần thêm single-flight/điều phối nạp, giới hạn số request tới nguồn, TTL hoặc refresh phù hợp.

## 4. So sánh FIFO, Random, LRU và LFU

FIFO và Random thường được giới thiệu như hai baseline đơn giản. Trong thực tế còn có **LRU** (Least Recently Used) và **LFU** (Least Frequently Used), cũng như các thuật toán kết hợp lịch sử truy cập và admission.

| Chính sách | Ưu tiên loại | Có theo dõi lượt đọc để quyết định? | Rủi ro điển hình |
| --- | --- | --- | --- |
| **FIFO** | Entry vào cache lâu nhất | Không cần | Loại hot key cũ dù vừa được đọc |
| **Random** | Một entry chọn ngẫu nhiên trong tập đủ điều kiện | Không cần | Vô tình loại key rất nóng |
| **LRU** | Entry ít được dùng gần đây nhất | Có, theo recency | Scan dữ liệu lớn có thể đẩy hot set nếu không có admission phù hợp |
| **LFU** | Entry có tần suất sử dụng thấp | Có, theo frequency | Dữ liệu từng nóng có thể giữ vị trí lâu nếu không suy giảm/trừ dần lịch sử |

**LRU khác FIFO:** cùng trace `A, B, C, A, D, A` với cache ba entry, LRU sẽ xem lần hit A ở bước 4 là sử dụng gần đây nên khi nạp D nó loại B, giữ A. Trên ví dụ đó LRU có **2 hit/6 request = 33,3%**. Điều này chứng minh sự khác nhau của cơ chế, **không chứng minh LRU luôn thắng FIFO/Random**.

### 4.1. Chính sách tốt phụ thuộc workload

Không có một chính sách thắng trên mọi chuỗi truy cập:

- Nếu có **tính cục bộ theo thời gian** (những key vừa được đọc có khả năng sớm được đọc lại), recency có thể hữu ích.
- Nếu có **hot set ổn định**, thông tin tần suất hoặc admission theo frequency có thể giúp bảo vệ entry thường được dùng.
- Nếu các key được truy cập khá đồng đều và không có hot set rõ, FIFO/Random có thể đủ dùng với chi phí quản lý đơn giản.
- Nếu tải là **quét một lượt** qua nhiều key mới, cache mọi kết quả có thể gây ô nhiễm; chỉ đổi FIFO thành Random chưa giải quyết tận gốc.
- Nếu có một key chiếm phần lớn request nhưng value rất lớn, phải cân nhắc hit ratio, byte hit ratio và chi phí nạp; chỉ đếm số lượt đọc là chưa đủ.

Cần đo từ trace hoặc workload thực, không chọn thuật toán chỉ theo tên gọi.

## 5. FIFO và Random trong hệ thống có giới hạn theo byte

Một lỗi thiết kế là giả định mỗi key chiếm cùng lượng bộ nhớ. Với value có kích thước rất khác nhau, một lần eviction có thể không đủ để nạp một entry mới.

Ví dụ:

```text
Giới hạn dữ liệu thuần: 10 MiB
Đang dùng: 9 MiB
Value mới: 4 MiB

Cần giải phóng ít nhất: 9 + 4 - 10 = 3 MiB
```

Nếu FIFO loại entry đầu chỉ có 100 KiB, hệ thống vẫn chưa đủ chỗ; có thể cần **loại tiếp các entry cũ** cho đến khi đáp ứng budget. Random cũng có thể phải chọn **nhiều nạn nhân**, và một cách chọn đều theo key không nhất thiết tối ưu lượng RAM giải phóng.

Trong hệ thống thực tế còn có memory fragmentation, overhead của key/metadata và cấu trúc nội bộ. **Dung lượng nạp có giới hạn** phải được kiểm chứng qua bộ nhớ mà provider quản lý, không chỉ tổng kích thước JSON thô.

### 5.1. Entry quá lớn so với budget

Nếu giá trị đơn lẻ lớn hơn toàn bộ ngân sách cho phép, hệ thống phải có chính sách rõ:

- Không nhận entry vào cache và đọc trực tiếp từ nguồn khi cần.
- Trả kết quả bình thường cho request hiện tại nhưng không giữ bản sao.
- Phân chia cache theo loại/chi phí dữ liệu nếu thật sự hợp lý.
- Không evict tất cả hot entry chỉ để cố chứa một value có lợi ích thấp.

Quy tắc admission có thể quan trọng **hơn** lựa chọn FIFO hay Random trong tình huống này.

### 5.2. Nhiều tenant chia sẻ cache

Giả sử một tenant tạo hàng trăm nghìn key có tỷ lệ tái sử dụng thấp. Với cache chung, các key mới có thể liên tục đẩy entry của tenant khác ra theo FIFO hoặc Random. Prefix như `tenant-42:` giúp phân biệt key nhưng **không tự cấp hạn mức RAM**.

Khi cần cô lập công bằng, có thể cân nhắc phân vùng ngân sách theo tenant/domain, cache object riêng hoặc hạ tầng riêng theo mức độ rủi ro. Đồng thời đo hit ratio và eviction theo từng nhóm có cardinality thấp để tránh tenant lớn che khuất sự cố của nhóm khác.

## 6. FIFO và Random tương tác với TTL như thế nào?

FIFO và Random chọn entry bị loại **vì sức chứa**; TTL xác định entry **hết hạn theo thời gian**.

Ví dụ:

```text
A: nạp lúc 10:00, TTL 30 phút
B: nạp lúc 10:01, TTL 10 giây
C: nạp lúc 10:02, TTL 5 phút
```

Vào 10:02:30, B đã hết TTL trong mô hình TTL cố định. Nếu cache dọn entry đã hết hạn trước khi xét eviction, nó có thể nạp D **mà không cần loại A hay C vì sức chứa**. Ngược lại, nếu B chưa được dọn vật lý, provider vẫn phải bảo đảm không phục vụ B như một entry còn hợp lệ.

**Không coi FIFO là “entry có TTL còn ít nhất sẽ bị loại”**. FIFO chọn theo thứ tự nạp; muốn chọn theo thời điểm hết hạn cần chính sách khác.

| Sự kiện | FIFO/Random | TTL/freshness |
| --- | --- | --- |
| Key được đọc rất nhiều | FIFO không đổi thứ tự; Random không quan tâm | Có thể vẫn còn TTL hoặc đã stale |
| Key hết TTL | Entry không còn hợp lệ để phục vụ | Chính sách expiration quyết định |
| Database sửa bản ghi | Policy eviction không tự biết | Cần invalidation/revalidation |
| Cache đầy khi nạp key mới | Eviction chọn nạn nhân | Nạn nhân có thể vẫn còn TTL |
| L1 Caffeine và L2 Redis | Có thể có policy/budget khác nhau | TTL và invalidation phải được phối hợp |

### 6.1. Khi eviction xảy ra sớm hơn TTL

Một key đang có TTL 10 phút nhưng bị loại sau 15 giây vì cache thiếu dung lượng. Lần đọc tiếp theo thành **miss**, có thể gây thêm một truy vấn nguồn hoặc nạp từ L2. Vì vậy, dù đã đặt TTL dài, hit ratio vẫn thấp khi cache **không đủ sức giữ working set**.

### 6.2. Eviction có thể khuếch đại stampede

Nếu một hot key bị loại bất ngờ, hàng trăm request tới cùng key có thể miss ngay. Điều này xảy ra cả khi key bị FIFO loại vì cũ hoặc Random chọn trúng. Single-flight, giới hạn nạp đồng thời và khả năng chịu tải nguồn cần được tính vào thiết kế.

## 7. Mô phỏng FIFO đơn giản bằng Java

**Java `LinkedHashMap`** có thể duy trì **thứ tự nạp** (insertion order) và loại entry đầu khi vượt ngưỡng. Đoạn mã sau minh họa **cache FIFO theo số entry trong một tiến trình**, không bao gồm TTL, xử lý đồng thời hay phân tán.

```java
import java.util.LinkedHashMap;
import java.util.Map;

public final class FifoCache<K, V> {
    private final Map<K, V> values;

    public FifoCache(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be > 0");
        }

        values = new LinkedHashMap<K, V>(16, 0.75f, false) {
            @Override
            protected boolean removeEldestEntry(
                    Map.Entry<K, V> eldest) {
                return size() > capacity;
            }
        };
    }

    public V get(K key) {
        return values.get(key);
    }

    public void put(K key, V value) {
        values.put(key, value);
    }
}
```

Tham số cuối `false` trong constructor chọn **insertion order**, không phải access order. Vì vậy `get(A)` **không** chuyển A xuống cuối. Khi chèn key mới làm `size() > capacity`, `removeEldestEntry` loại entry có thứ tự nạp cũ nhất.

Ví dụ sử dụng:

```java
FifoCache<String, String> cache = new FifoCache<>(3);

cache.put("A", "a");
cache.put("B", "b");
cache.put("C", "c");
cache.get("A");      // A vẫn là entry cũ nhất
cache.put("D", "d"); // A bị loại
```

**Giới hạn cần ghi nhớ:**

- `LinkedHashMap` này **không thread-safe**. Dùng đồng thời cần khóa/đồng bộ phù hợp; chỉ thêm `synchronized` không giải quyết các bài toán TTL, nạp trùng hay scale đa instance.
- `put` cập nhật value của một key đã có thường **giữ vị trí insertion order**. Nếu ứng dụng muốn “ghi lại = mới nhất”, cần định nghĩa và hiện thực rõ hành vi xóa/chèn lại.
- `capacity` chỉ đếm số entry; kích thước byte và tải nguồn chưa được giới hạn.
- Code chỉ để giải thích FIFO; trong ứng dụng production nên ưu tiên provider cache được kiểm chứng về concurrency, expiration, metric và vận hành.

## 8. Mô phỏng Random eviction

Random cần lựa chọn một entry trong tập đủ điều kiện. Ví dụ mã giả, giả định việc truy cập/ghi vào các cấu trúc đã được đồng bộ:

```text
put(key, value):
    if key đã có:
        cập nhật value theo hợp đồng
        return

    if capacity == 0:
        không cache value
        return

    if cache đang đầy:
        victim = chọn ngẫu nhiên đều một key đang có
        xóa victim khỏi cache

    thêm key -> value

get(key):
    nếu key còn trong cache:
        trả value
    ngược lại:
        trả CACHE_MISS
```

Trong một bản triển khai đơn giản, có thể lưu:

- `Map<Key, Value>` để tra cứu O(1) trung bình.
- `List<Key>` để chọn một chỉ số ngẫu nhiên.
- `Map<Key, Index>` để biết vị trí key trong list và xóa bằng kỹ thuật **đổi với phần tử cuối**, nếu cần O(1) trung bình.

Nhưng phải giữ các cấu trúc nhất quán khi nhiều thread cùng đọc/ghi, cập nhật key có sẵn, xóa theo TTL hoặc invalidation. **Chỉ lấy một key ngẫu nhiên bằng cách duyệt toàn bộ map mỗi lần eviction** có thể tốn O(n) và làm giảm lợi ích cache khi lưu lượng lớn.

Nếu muốn kết quả thử nghiệm tái lập, một mô phỏng có thể dùng **seed cố định** cho RNG. Trong production, kết quả Random phụ thuộc trace và implementation; không dựa vào một lần chạy để kết luận chính sách tốt hơn.

## 9. Khả năng thực tế của Redis, Caffeine và Spring Cache

### 9.1. Redis: có chính sách Random khi thiếu bộ nhớ

Redis có cấu hình `maxmemory` và `maxmemory-policy` để quyết định hành vi khi vượt giới hạn bộ nhớ áp dụng. Hai chính sách liên quan trực tiếp tới bài này:

| Chính sách Redis | Ý nghĩa |
| --- | --- |
| `allkeys-random` | Chọn ngẫu nhiên từ **mọi key đủ điều kiện của keyspace** |
| `volatile-random` | Chọn ngẫu nhiên từ **các key có đặt expiration** |

Ví dụ cấu hình minh họa:

```text
maxmemory 512mb
maxmemory-policy allkeys-random
```

Khi chạy Redis, có thể quan sát cấu hình và thống kê bằng các lệnh phù hợp quyền vận hành:

```text
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

`evicted_keys` trong thống kê Redis là một tín hiệu về số lần eviction; cần đọc cùng `used_memory`, tỷ lệ hit/miss, số key và độ trễ nguồn. Giá trị `evicted_keys` tăng chưa tự xác định thuật toán tốt hay xấu, vì nó phụ thuộc workload và mức áp lực bộ nhớ.

**Lưu ý quan trọng:**

- Redis **không có `allkeys-fifo` như một lựa chọn chuẩn trong bộ maxmemory policies**. Nếu bắt buộc FIFO, cần thiết kế lớp quản lý thứ tự riêng hoặc chọn một hệ thống phù hợp; đừng gán nhầm `allkeys-lru` thành FIFO.
- `volatile-random` chỉ có thể chọn trong nhóm key có TTL. Nếu không có key phù hợp và bộ nhớ đã đạt ngưỡng, các thao tác cần thêm bộ nhớ có thể không được phục vụ thành công theo hành vi của Redis/cấu hình.
- Namespace theo application/tenant là quy ước tên; chính sách `maxmemory` hoạt động ở phạm vi instance, không tự chia ngân sách theo prefix.
- Redis còn có các chính sách LRU/LFU/xét TTL và `noeviction`. Chọn policy phải xét loại workload, mức độ ổn định dữ liệu, trường hợp cache dùng chung và các key không được phép mất.
- Nếu Redis còn lưu dữ liệu phục vụ vai trò **queue/trạng thái cần bền vững**, không được mặc định eviction cache ngẫu nhiên là an toàn cho các key quan trọng đó. Nên tách vai trò/hạ tầng nếu yêu cầu đòi hỏi.

**Không nên thay `maxmemory-policy` production chỉ để thử nghiệm**. Thực hiện so sánh trong môi trường kiểm soát với workload và cấu hình tương đương trước khi quyết định.

### 9.2. Caffeine: provider có admission/eviction được tối ưu

Caffeine hỗ trợ các giới hạn như `maximumSize` và `maximumWeight`, cùng expiration theo thời gian. Cơ chế quản lý entry của Caffeine sử dụng thông tin truy cập/admission; **không có tùy chọn builder chuẩn để đơn giản chuyển policy thành FIFO hoặc Random** như hai policy lý thuyết ở trên.

Ví dụ cấu hình cache theo **số entry**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, Product> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

Ví dụ này **không tạo FIFO hay Random**; `maximumSize` chỉ đặt giới hạn số entry và Caffeine dùng chính sách nội bộ của provider. `recordStats()` hỗ trợ quan sát hit/miss/eviction theo API thống kê của cache.

Với value kích thước chênh lệch lớn, Caffeine có `maximumWeight` và `weigher` để ước lượng chi phí. Weigher cần định nghĩa nhất quán và hiệu quả; trọng số không phải phép đo heap tự động, nên phải kết hợp đo memory thực tế.

Không nên tự viết FIFO/Random chỉ để thay một provider production đã được tối ưu, trừ khi có yêu cầu và bằng chứng benchmark rõ ràng.

### 9.3. Spring Cache: lớp trừu tượng, không quyết định thuật toán eviction

Với Spring Cache:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#p0 + ':' + #p1"
)
public Product loadProduct(String tenantId, String sku) {
    return repository.findByTenantAndSku(tenantId, sku);
}
```

`@Cacheable` xác định điểm dùng cache trong luồng đọc. Nó **không chọn FIFO, Random, LRU hay LFU**. Eviction vì bộ nhớ thuộc khả năng và cấu hình **cache provider** phía dưới:

- Nếu Spring Cache dùng **Redis**, policy bộ nhớ đến từ cấu hình Redis instance/cluster và cơ chế phân bố key.
- Nếu Spring Cache dùng **Caffeine**, giới hạn số entry/trọng số và chính sách provider được cấu hình qua `CacheManager` hoặc cấu hình Caffeine.
- `@CacheEvict` chủ động xóa entry theo nghiệp vụ; nó **khác** eviction tự động khi cache thiếu dung lượng.

Khi đo, cần xác minh đúng `CacheManager` đang hoạt động, cấu hình provider và metrics thực tế, tránh suy diễn từ annotation.

## 10. Thiết kế thử nghiệm so sánh FIFO và Random

Muốn đánh giá có nên chọn FIFO, Random hay chính sách khác, trước hết cần một trace hoặc tải đại diện:

1. Thu thập **logical cache key** ở điểm đọc, phân biệt tenant, locale và các tham số ảnh hưởng kết quả.
2. Chọn nhiều cửa sổ thời gian: giờ bình thường, đỉnh tải, hot key đột biến và giai đoạn thay đổi hot set.
3. Giữ **cùng ngân sách dung lượng và cùng chính sách TTL/admission** khi so FIFO và Random. Nếu đổi cả ba thứ, không thể kết luận khác biệt đến từ eviction.
4. Mô phỏng cold start và giai đoạn cache ấm; với Random nên lặp nhiều seed để xem phân bố kết quả, không chỉ một lần chạy.
5. Nếu value có kích thước khác nhau, so theo **số byte/weight** và ghi lại tổng dung lượng đã chọn.
6. Đo trên workload thật hoặc replay với giới hạn tải nguồn, có tính đến concurrent misses và mức độ mới của dữ liệu.

### 10.1. Các chỉ số cần theo dõi

| Metric | Tác dụng |
| --- | --- |
| **Request hit ratio** | Phần trăm lookup được phục vụ bởi cache |
| **Byte hit ratio** | Tỷ lệ byte dữ liệu trả từ cache trên tổng byte phục vụ; hữu ích khi value khác kích thước |
| **Origin QPS** | Số lần tải lại từ database/API; phản ánh hiệu quả giảm tải |
| **Miss cost / saved origin cost** | Một số miss đắt hơn nhiều so với miss khác |
| **Eviction count/rate** | Mức độ thường xuyên phải loại entry vì sức chứa |
| **Evicted entry reuse** | Entry vừa bị loại có sớm được yêu cầu lại không? |
| **Entry count / used memory / weight** | Cache có nằm trong budget thực tế không? |
| **p50/p95/p99 latency** | Độ trễ cho cả hit và miss, nhất là đuôi phân bố |
| **Expiration vs eviction** | Bao nhiêu miss do TTL hết và bao nhiêu do thiếu dung lượng |
| **Stale data / invalidation lag** | Dữ liệu còn đúng và đủ mới không; eviction không tự bảo vệ freshness |
| **Hot-key duplicate loads** | Cache có phát sinh stampede khi một key bị loại không? |

Không tối ưu chỉ dựa trên hit ratio. Ví dụ cache có 95% hit nhưng 5% miss tập trung vào các request rất tốn thời gian vẫn có thể gây p99 xấu. Ngược lại, tăng hit ratio bằng cách kéo dài TTL quá mức có thể làm dữ liệu cũ và không chấp nhận được.

### 10.2. Ví dụ phân tích kết quả

Giả sử trong một phép thử có cùng request trace và dung lượng, nhận được:

| Chính sách | Hit ratio | Origin reads / 10.000 requests | Eviction | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| FIFO | 72% | 2.800 | 2.000 | Nhiều key cũ vẫn nóng bị loại |
| Random | 76% | 2.400 | 1.900 | Trung bình nhiều seed; có biến động theo lần chạy |
| LRU | 81% | 1.900 | 1.500 | Trace này có tính cục bộ theo thời gian |

**Số liệu trên là giả định minh họa**, không phải benchmark thật của Redis, Caffeine hay một hệ thống cụ thể. Chúng chỉ cho thấy cách đối chiếu. Nếu người dùng yêu cầu dữ liệu cũ tối đa 30 giây, mọi kịch bản phải có TTL/invalidation phù hợp trước khi so tốc độ.

Giả sử một lần đọc nguồn mất 50 ms còn hit mất 5 ms, có thể ước lượng độ trễ trung bình lý tưởng theo hit ratio. Nhưng cần ghi rõ **đường miss thường gồm cả lookup cache, truy vấn nguồn, xử lý và ghi cache**, nên không được dùng công thức đơn giản như kết quả đo production.

## 11. Khi nào nên chọn hoặc tránh từng chính sách?

| Điều kiện | FIFO | Random |
| --- | --- | --- |
| Cần cơ chế đơn giản và kết quả chọn nạn nhân dự đoán được | **Có thể phù hợp** | Chọn nạn nhân không dự đoán được |
| Có hot set bền vững, key cũ được đọc liên tục | **Dễ loại hot key** | Vẫn có xác suất loại hot key |
| Có nhiều key mới chỉ đọc một lần | Có thể làm trôi hot set theo thứ tự nạp | Có thể làm mất hot key ngẫu nhiên; cần admission |
| Muốn baseline benchmark chính sách phức tạp | Hữu ích | Hữu ích, nên thử nhiều seed |
| Muốn policy có sẵn trực tiếp trong Redis | Không có FIFO chuẩn như một `maxmemory-policy` | Có `allkeys-random` và `volatile-random` |
| Đang dùng Caffeine thông thường | Không phải mode builder chuẩn | Không phải mode builder chuẩn |
| Cần kiểm soát freshness | Cần TTL/invalidation độc lập | Cần TTL/invalidation độc lập |
| Nhiều tenant chia sẻ cùng budget | Có thể gây cạnh tranh tài nguyên | Có thể gây cạnh tranh tài nguyên |

Một thiết kế cache tốt đôi khi chọn **không cache một entry**, tách cache theo domain, tăng hoặc giảm ngân sách, điều chỉnh key/TTL, hay chống stampede trước khi nghĩ tới đổi FIFO và Random.

## 12. Bài tập tình huống

Một dịch vụ đọc giá sản phẩm có cache chứa tối đa **4 entry**. Dữ liệu được nạp theo chuỗi:

```text
A, B, C, D, A, E, A
```

Ban đầu cache trống; không có TTL hay invalidation trong bài mô phỏng; mọi miss đều nạp thành công.

**Câu hỏi:**

1. Sau bốn request đầu tiên, cache chứa những key nào và thứ tự FIFO ra sao?
2. Khi request thứ năm đọc A, FIFO có chuyển A xuống cuối hàng đợi không?
3. Khi nạp E ở request thứ sáu, FIFO loại key nào?
4. Với request thứ bảy đọc A, FIFO trả hit hay miss? Tổng số hit/miss theo FIFO trên 7 request là bao nhiêu?
5. Nếu Random chọn đều trong bốn entry khi cần nạp E, xác suất nó loại A là bao nhiêu? Xác suất request cuối tới A vẫn hit là bao nhiêu?
6. Giả sử E có kích thước 6 MiB còn budget theo byte chỉ trống 1 MiB. Vì sao “loại một key” chưa chắc đủ?
7. Nếu A là giá đang thay đổi theo chương trình khuyến mãi, FIFO hay Random có bảo đảm A luôn mới không?
8. Redis cấu hình `volatile-random` nhưng phần lớn key không có TTL. Điều gì phải được kiểm tra khi cache đầy?
9. Một ứng dụng Spring dùng Caffeine và có `@Cacheable`; làm sao xác nhận nó **không tự động trở thành FIFO** chỉ vì đặt `maximumSize`?
10. Nếu 70% lượt đọc dành cho 10 key nóng, bạn cần đo gì trước khi quyết định giữ FIFO hay Random?

**Gợi ý đối chiếu:**

- Sau bốn request: `A → B → C → D`.
- Request thứ năm là **hit A**, không đổi thứ tự FIFO.
- Nạp E loại **A** vì A vào sớm nhất. Sau bước sáu cache chứa `B → C → D → E`.
- Request cuối A là **miss**, làm FIFO loại B và thêm A; chuỗi có **1 hit và 6 miss**, hit ratio `1/7 ≈ 14,3%`.
- Random ở bước sáu có bốn ứng viên: xác suất loại A là `1/4 = 25%`; xác suất request cuối tới A còn hit là `3/4 = 75%`, giả định chọn đều.
- Cần tính byte/weight; có thể phải loại nhiều entry hoặc từ chối nạp E.
- FIFO/Random là cơ chế dung lượng, không thay TTL, invalidation hay kiểm chứng phiên bản.
- Với `volatile-random`, chỉ key có expiration là ứng viên; khi thiếu ứng viên phù hợp, các lệnh cần cấp thêm bộ nhớ có thể thất bại.
- Spring Cache là abstraction; xem `CacheManager` và provider thực tế. Caffeine `maximumSize` không cấu hình FIFO.
- Đo top-K, hit ratio, eviction và reuse sau eviction, origin QPS, p95/p99, budget byte, TTL và độ cũ trước khi đổi chính sách.

## Ghi nhớ

**FIFO loại entry được nạp sớm nhất; Random chọn một entry đủ điều kiện theo cơ chế ngẫu nhiên.** FIFO dễ mô phỏng và không cần cập nhật thứ tự sau mỗi cache hit nhưng có thể loại key cũ vẫn rất nóng. Random tránh phụ thuộc thứ tự nạp nhưng không bảo vệ hot key và cho kết quả khác nhau theo lần chạy. Cả hai chỉ là cách quản lý **dung lượng**: chúng không thay TTL, invalidation, quyền truy cập hay chiến lược chống cache stampede. Khi triển khai, cần biết Redis có lựa chọn Random theo cấu hình bộ nhớ, còn Caffeine và Spring Cache không có nút bật FIFO/Random tương đương trong API cache thông thường. Hãy đánh giá trên workload đại diện, cùng ngân sách và chính sách TTL, rồi kiểm chứng **độ trễ, tải nguồn, độ mới và bộ nhớ thực tế** trước khi chọn policy.
