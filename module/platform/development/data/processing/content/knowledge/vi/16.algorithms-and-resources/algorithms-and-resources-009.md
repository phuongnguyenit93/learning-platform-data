# Đánh đổi phép tính chính xác với cấu trúc xấp xỉ

Một pipeline dữ liệu có thể nhận hàng trăm triệu sự kiện mỗi ngày. Người vận hành muốn biết có bao nhiêu khách hàng khác nhau, mã sản phẩm nào xuất hiện nhiều, tỷ lệ truy cập bất thường và độ trễ p99. Lưu mọi ID, mọi bản ghi và mọi giá trị trong bộ nhớ để tính **chính xác tuyệt đối** có thể vượt giới hạn RAM, kéo dài checkpoint hoặc gây backpressure. Ngược lại, chỉ giữ vài bộ đếm xấp xỉ sẽ tiết kiệm tài nguyên nhưng có thể trả kết quả sai lệch. Sai số ấy có chấp nhận được hay không phụ thuộc mục đích của phép tính.

Trong chương **Thuật toán và tài nguyên** của module **DATA_PROCESSING**, bài học tập trung vào cách quyết định giữa **cấu trúc chính xác** (exact data structures) và **cấu trúc xấp xỉ/xác suất** (approximate/probabilistic data structures). Những lựa chọn này ảnh hưởng trực tiếp đến pipeline chuẩn hóa, lọc, biến đổi, khử trùng lặp, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, cũng như batch, streaming, phân tán, state, cửa sổ thời gian, retry và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kết quả chính xác**, **ước lượng xấp xỉ**, **xác suất sai** và **giới hạn sai số**.
2. Nhận diện trường hợp bắt buộc chính xác (tiền, quyền truy cập, số tồn kho, khóa chống ghi trùng) và trường hợp có thể ước lượng (dashboard, phát hiện xu hướng, telemetry).
3. So sánh `HashSet`, `HashMap`, sorting/heap với **Bloom filter**, **Count-Min Sketch**, **HyperLogLog**, **quantile sketch** và **reservoir sampling**.
4. Giải thích false positive/false negative, overestimation, sai số tương đối/tuyệt đối và khả năng hợp nhất sketch.
5. Ước lượng RAM theo số khóa phân biệt, lượng dữ liệu và tham số sai số trước khi chọn thuật toán.
6. Viết Java 17 minh họa đếm tần suất chính xác và gần đúng, kiểm tra bảo đảm một phía của Count-Min Sketch và kiểm tra thành viên bằng Bloom filter.
7. Quyết định cách áp dụng trong batch, streaming và hệ phân tán với window, watermark, state TTL, merge và checkpoint.
8. Lập kế hoạch kiểm chứng bằng đối chiếu với kết quả chính xác trên tập mẫu đại diện và cảnh báo khi sai số vượt ngân sách.

## 2. Chính xác và xấp xỉ là hai loại hợp đồng khác nhau

Giả sử hệ thống nhận các danh mục:

```text
PHONE, LAPTOP, PHONE, BOOK, PHONE, TABLET, LAPTOP, PHONE
```

Kết quả **chính xác**:

| Chỉ số | Giá trị |
|---|---:|
| Số sự kiện | 8 |
| Số danh mục khác nhau | 4 |
| `frequency(PHONE)` | 4 |
| `frequency(LAPTOP)` | 2 |
| `frequency(BOOK)` | 1 |
| `frequency(TABLET)` | 1 |

Nếu lưu `Map<String, Long>`, ta có thể đếm chính xác từng danh mục trong phạm vi dữ liệu đã xử lý. Nhưng khi khóa nhóm là `customerId` có hàng chục triệu giá trị khác nhau, mỗi khóa mới tạo thêm một entry, dẫn đến state lớn.

Một cấu trúc xấp xỉ có thể dùng **kích thước cố định hoặc tăng rất chậm**, nhưng chỉ cung cấp một loại truy vấn với bảo đảm cụ thể. Ví dụ, Count-Min Sketch có thể ước lượng `frequency(PHONE)` và có nguy cơ **đếm cao hơn** thực tế; HyperLogLog ước lượng **số khóa phân biệt**, nhưng **không trả danh sách khóa**.

### 2.1. Bốn câu hỏi phải trả lời trước khi tối ưu

1. **Cần trả lời chính xác câu hỏi gì?** Số phần tử khác nhau, số lần xuất hiện của một khóa, top-k, phân vị p99, hay xác nhận một ID đã xử lý?
2. **Sai như thế nào thì còn dùng được?** Tuyệt đối không được sai, được sai ±1%, hay chỉ cần phát hiện xu hướng?
3. **Sai số có hậu quả gì?** Chỉ biểu đồ hơi lệch, hay làm thiếu tiền thanh toán, chặn giao dịch hợp lệ hoặc cấp quyền sai?
4. **Có cần khôi phục, hợp nhất và cập nhật ngược?** Chạy song song nhiều worker, late event, sửa/xóa bản ghi, replay và đổi phiên bản dữ liệu có thể làm một sketch không còn phù hợp.

**Quy tắc thực tế:** chọn hợp đồng độ chính xác **trước**, rồi chọn thuật toán có thể đáp ứng. Không hạ độ chính xác chỉ vì dữ liệu lớn nếu tác động sai số không được nghiệp vụ chấp nhận.

## 3. Chi phí của cấu trúc chính xác

Java Collections giúp triển khai những phép tính chính xác quen thuộc:

| Bài toán | Cấu trúc/cách làm | Kết quả | Tài nguyên chính |
|---|---|---|---|
| Đếm từng khóa | `HashMap<K, Long>` | Tần suất từng khóa | Bộ nhớ tăng theo số khóa phân biệt `U` |
| Kiểm tra ID đã thấy | `HashSet<K>` | Membership chính xác theo các ID đang lưu | Bộ nhớ `O(U)` |
| Đếm distinct | `HashSet<K>.size()` | Số phần tử khác nhau | Phải giữ tập khóa hoặc dựa vào storage/index khác |
| Sắp xếp toàn bộ | `List.sort()`, `Stream.sorted()` | Thứ tự chính xác theo comparator | Thời gian thường `O(N log N)` |
| Top-k | `PriorityQueue` giới hạn k | Top-k chính xác với comparator và tập đầu vào hợp lệ | Thường `O(k)` bộ nhớ phụ |
| Phân vị chính xác | Sắp toàn bộ hoặc cấu trúc lựa chọn thích hợp | Phân vị theo định nghĩa đã chọn | Có thể cần giữ nhiều giá trị hoặc dùng external sort |

Ký hiệu `N` là tổng số record được xét, `U` là số khóa khác nhau. Một `HashMap` có thể cập nhật trung bình gần `O(1)` cho mỗi record, nhưng **bộ nhớ không cố định**: ngoài giá trị khóa còn có object, bucket, con trỏ, bộ đếm và overhead của JVM. Không ước lượng RAM chỉ bằng số byte của `eventId` nhân `U`.

### Chính xác không nhất thiết có nghĩa mọi thứ nằm trên heap

Một bài toán có thể tính chính xác bằng **external sort**, bảng có unique index, key-value store bền vững hoặc state backend trên đĩa. Những cách đó chuyển gánh nặng từ RAM sang I/O, network hoặc latency. Vì vậy, lựa chọn không chỉ là “HashSet trên heap” đối lập “Bloom filter trong RAM”; còn có **thiết kế chính xác dùng lưu trữ ngoài**.

Trong hệ thống tài chính hoặc đối soát, chi phí lưu ID và khóa duy nhất có thể cần được chấp nhận để bảo đảm không làm mất dữ liệu.

## 4. Các dạng sai số cần phân biệt

| Loại sai số | Ý nghĩa | Ví dụ |
|---|---|---|
| **False positive** | Báo “có/đã thấy” trong khi thực tế chưa có | Bloom filter có thể nhận nhầm ID mới là ID cũ |
| **False negative** | Báo “không có” trong khi thực tế đã có | Bloom chuẩn không có false negative với phần tử đã thêm, **nếu** state không bị xóa/mất và hash nhất quán |
| **Overestimation** | Ước lượng cao hơn giá trị thật | Count-Min Sketch cộng nhiễu do đụng bucket |
| **Underestimation** | Ước lượng thấp hơn giá trị thật | Một số cấu trúc ước lượng có thể cho kết quả thấp |
| **Sai số tuyệt đối** | `abs(estimate - truth)` | Đếm cao hơn 200 lượt |
| **Sai số tương đối** | `abs(estimate - truth) / abs(truth)` khi mẫu số khác 0 | Ước lượng 10.100 thay vì 10.000: 1% |
| **Sai số thứ hạng** | Ước lượng rank của phân vị lệch | Giá trị ước lượng p99 thực nằm quanh rank 98,8% |
| **Xác suất vi phạm** | Xác suất một bảo đảm thống kê không còn đúng | Tham số `δ` của một số sketch |

Không đồng nhất một con số “±1%” ở mọi thuật toán. **Bloom filter** thường được cấu hình theo **tỷ lệ false positive dự kiến** tại một mức tải. **HyperLogLog** thường được mô tả bằng độ lệch chuẩn của ước lượng cardinality. **Count-Min Sketch** có thể bảo đảm một phía về sai số **tần suất tuyệt đối theo tổng số cập nhật** với điều kiện hash phù hợp. **Quantile sketch** thường nói đến sai số rank, không phải sai số số mili-giây của p99.

Một yêu cầu như “p99 latency sai số không quá 1 ms” **khác** với “rank error không quá 1%” và cần được kiểm tra theo cấu trúc, phân bố dữ liệu và thư viện cụ thể.

## 5. Bloom filter: kiểm tra khả năng tồn tại

**Bloom filter** là một mảng bit cùng `k` hàm băm. Khi thêm một khóa, đặt `k` bit tương ứng bằng 1. Khi hỏi khóa đã tồn tại hay chưa, kiểm tra những bit ấy:

- Nếu **ít nhất một bit bằng 0**, khóa chắc chắn **chưa từng được thêm** vào filter này theo mô hình chuẩn và trạng thái nguyên vẹn.
- Nếu **tất cả bit bằng 1**, khóa **có thể** đã được thêm, nhưng cũng có thể là false positive do những khóa khác đã đặt các bit đó.

```text
Mảng bit ban đầu:    0000000000000000
Thêm khóa "A":       đặt các bit theo h1(A), h2(A), h3(A)
Hỏi khóa "B":
  Có bit còn 0      -> DEFINITELY NOT PRESENT
  Tất cả bit đã là 1 -> POSSIBLY PRESENT
```

### 5.1. Khi nào hữu ích?

- Tiền kiểm trước khi hỏi key-value store hoặc database: **chắc chắn không có** thì bỏ lookup tốn kém; **có thể có** thì truy vấn nguồn chính xác để xác nhận.
- Giảm số lần truy cập đĩa/network khi nhiều lookup chắc chắn không khớp.
- Kiểm tra thành viên xấp xỉ trong cache hoặc pipeline phân tích chấp nhận rủi ro false positive.

**Không dùng Bloom filter làm nơi phán quyết duy nhất để bỏ giao dịch trùng** nếu việc bỏ nhầm một giao dịch hợp lệ là không chấp nhận được. Với dedup thanh toán, false positive có thể khiến giao dịch mới bị bỏ.

### 5.2. Dung lượng và false positive

Với `n` khóa dự kiến được thêm, `m` bit và `k` lần băm, xác suất false positive xấp xỉ trong mô hình băm lý tưởng:

```text
p ≈ (1 - exp(-k × n / m))^k

k tối ưu xấp xỉ (m / n) × ln(2)
m cần thiết xấp xỉ -n × ln(p) / (ln(2))²
```

Ví dụ với `n = 1.000.000` khóa, mục tiêu false positive `p ≈ 1%`:

```text
m ≈ 9,6 triệu bit ≈ 1,2 MB cho riêng mảng bit
k ≈ 6,6 -> chọn số hàm băm nguyên phù hợp (thường 7)
```

Đây là ước lượng lý thuyết cho **mảng bit**, chưa tính đối tượng Java, serialization và metadata. Khi số khóa thực vượt mức dự kiến, bit 1 ngày càng nhiều và false positive tăng. Bloom filter thường **không hỗ trợ xóa từng phần tử** vì xóa một bit có thể làm ảnh hưởng các phần tử khác; counting Bloom filter dùng bộ đếm và yêu cầu xử lý overflow/underflow riêng.

**Lưu ý thời gian:** một Bloom filter tồn tại mãi và được thêm liên tục sẽ dần bão hòa. Nếu dedup theo cửa sổ, có thể dùng filter riêng cho mỗi bucket thời gian và chỉ dọn khi bucket hết hiệu lực, nhưng phải kiểm soát xử lý trùng xuyên ranh giới và late event.

## 6. Count-Min Sketch: ước lượng tần suất theo khóa

**Count-Min Sketch (CMS)** lưu ma trận `d` hàng và `w` cột bộ đếm. Mỗi hàng có hàm băm riêng ánh xạ khóa vào một cột. Khi nhận một khóa:

1. Tính chỉ số cột của khóa ở từng hàng.
2. Tăng bộ đếm của các ô tương ứng.
3. Để ước lượng tần suất khóa, lấy **giá trị nhỏ nhất** giữa các ô của khóa trên mọi hàng.

```text
Sự kiện: PHONE, LAPTOP, PHONE, BOOK, PHONE

Hàng 1: bucket(PHONE) = 3 + nhiễu từ khóa đụng bucket
Hàng 2: bucket(PHONE) = 3 + nhiễu khác
Hàng 3: bucket(PHONE) = 3 + nhiễu khác

estimate(PHONE) = min(các bucket tương ứng)
```

Với bộ đếm **chỉ tăng không âm**, không overflow và update/query nhất quán, CMS **không đánh giá thấp** tần suất thực của khóa: các va chạm chỉ cộng thêm. Nhưng nó có thể **đếm cao hơn**.

### 6.1. Tham số sai số

Với họ băm phù hợp theo giả định của phân tích thuật toán, đặt:

```text
w = ceil(e / ε)
d = ceil(ln(1 / δ))
```

Thì với **một khóa truy vấn xác định**, thường có bảo đảm xác suất ít nhất `1 - δ`:

```text
trueFrequency(key) <= estimate(key)
estimate(key) <= trueFrequency(key) + ε × N
```

Trong đó `N` là tổng trọng số các cập nhật **không âm**. Đây là sai số **tuyệt đối gắn với tổng dữ liệu**, không phải “ước lượng mỗi khóa luôn sai tối đa ε% của chính nó”. Khi `N` lớn và khóa hiếm, giới hạn `εN` có thể quá thô để dùng cho quyết định nghiệp vụ.

Ví dụ `N = 1.000.000`, `ε = 0,01` thì biên sai số theo bảo đảm là tới `10.000` lượt cho một khóa. Nếu khóa hiếm chỉ xuất hiện 100 lần, một đáp án cao hơn hàng nghìn lượt có thể không hữu ích. Cần điều chỉnh `ε`, chọn mục tiêu đo và thử trên phân bố khóa thật.

### 6.2. Tính chất và giới hạn

| Khía cạnh | Count-Min Sketch |
|---|---|
| Cần giữ chuỗi mọi khóa? | Không; lưu ma trận đếm |
| Truy vấn tần suất một khóa đã biết | Có; ước lượng không thấp hơn nếu chỉ cập nhật không âm |
| Trả danh sách tất cả khóa? | Không |
| Trả top-k trực tiếp? | Không; cần bộ theo dõi candidate hoặc thuật toán heavy hitter kết hợp |
| Merge nhiều worker? | Có thể cộng ma trận **cùng cấu hình, cùng hàm băm/seed** và dữ liệu không trùng |
| Hỗ trợ xóa/correction bằng phép trừ tùy ý? | Không nên coi CMS không âm chuẩn là giải pháp chung; phải dùng biến thể hoặc rebuild |
| Khi số sự kiện tăng | Sai số có thể tăng theo `N`; bộ nhớ ma trận vẫn cố định |

CMS rất phù hợp với các phép thống kê tần suất **chấp nhận ước lượng**. Nếu cần số lượng chính xác cho hóa đơn, mức tồn kho hoặc hạn mức, phải duy trì nguồn dữ liệu chính xác.

## 7. HyperLogLog: ước lượng số lượng khóa khác nhau

**HyperLogLog (HLL)** ước lượng cardinality `COUNT(DISTINCT key)` bằng cách băm khóa và lưu thông tin rút gọn về các mẫu bit trong một số thanh ghi (*registers*). Không cần giữ từng `customerId`.

Ví dụ câu hỏi: “Trong cửa sổ 10:00–10:05, có bao nhiêu khách hàng phân biệt truy cập website?” Với hàng triệu khách hàng, `HashSet<String>` phải giữ rất nhiều khóa; HLL giữ số thanh ghi được chọn theo mức chính xác.

Một công thức tham khảo cho độ lệch chuẩn tương đối của HLL cổ điển là:

```text
relativeStandardError ≈ 1,04 / sqrt(m)
```

Trong đó `m` là số thanh ghi. Với `m = 16.384`, giá trị tham khảo xấp xỉ **0,81%**. Đây là **độ lệch chuẩn lý thuyết gần đúng**, **không** phải cam kết mọi lần chạy sai số không quá 0,81%; đặc tính ở cardinality nhỏ/lớn phụ thuộc thuật toán, correction và triển khai cụ thể.

### HLL phù hợp và không phù hợp

- Phù hợp: số khách hàng phân biệt, số mã sản phẩm đã xem, số thiết bị khác nhau trong một cửa sổ hoặc một nhóm.
- Các HLL tương thích thường có thể **merge theo register-wise max** để ước lượng union giữa nhiều partition.
- Không trả lại danh sách ID hoặc trả lời đáng tin cậy “ID X có nằm trong tập không?”.
- Không thể cộng hai kết quả HLL theo số học để suy ra cardinality union nếu hai tập có giao nhau. Phải merge **trạng thái HLL tương thích**, không cộng số đã estimate.
- Xóa một khách hàng khỏi tập hoặc xử lý correction không đơn giản vì một thanh ghi có thể được cập nhật bởi nhiều ID; thường cần rebuild, kỹ thuật bổ trợ hoặc loại cấu trúc khác.
- Cần thống nhất cách chuẩn hóa khóa, hàm băm, precision và phiên bản thư viện trước khi merge.

Nếu một khách xuất hiện ở cả Hà Nội và TP.HCM, cộng `distinctCustomers(Hà Nội) + distinctCustomers(TP.HCM)` sẽ đếm khách đó hai lần. Merge HLL tương thích ước lượng cardinality của **hợp hai tập**, đáp ứng đúng loại câu hỏi hơn.

## 8. Phân vị gần đúng và lấy mẫu

### 8.1. Quantile sketch

Để tính p95/p99 độ trễ chính xác, có thể phải lưu hoặc sắp xếp rất nhiều giá trị. Các cấu trúc như **KLL sketch** và **t-digest** được thiết kế để tóm tắt phân bố bằng state nhỏ hơn.

| Thuật toán/nhóm | Câu hỏi thường giải quyết | Đặc trưng cần kiểm chứng |
|---|---|---|
| Exact sort / selection | Phân vị chính xác theo định nghĩa | Chi phí thời gian và lưu trữ nhiều hơn |
| KLL sketch | Phân vị xấp xỉ theo thứ hạng | Có phân tích sai số rank với tham số thích hợp |
| t-digest | Phân vị gần đúng, nhất là ở vùng đuôi trong nhiều ứng dụng | Chất lượng phụ thuộc dữ liệu, compression và thư viện; không tự hứa sai số giá trị tuyệt đối |
| Fixed histogram | Phân bố theo các khoảng đã định nghĩa | Mất chi tiết bên trong bucket |

Một cấu trúc có sai số rank rất nhỏ vẫn có thể sai lệch **giá trị milliseconds lớn** khi phân bố có bước nhảy mạnh ở p99. Ví dụ 99% request mất 10 ms nhưng 1% còn lại mất 10 giây: một khác biệt nhỏ về rank quanh ngưỡng có thể khiến giá trị ước lượng thay đổi rất mạnh.

### 8.2. Reservoir sampling

**Reservoir sampling** giữ một mẫu kích thước `k` khi dòng dữ liệu dài hoặc chưa biết trước `N`. Với thuật toán chuẩn cho stream độc lập có thứ tự duyệt, mỗi phần tử trong `N` phần tử có xác suất `k/N` được chọn vào mẫu cuối, nếu `N >= k`.

Ứng dụng: lưu mẫu request để kiểm thử hoặc xem phân bố sơ bộ, thay vì lưu toàn bộ log. Nhưng một mẫu ngẫu nhiên nhỏ có thể bỏ qua sự kiện rất hiếm; không nên dùng nó để chứng minh **không tồn tại** gian lận, dữ liệu lỗi hoặc outlier quan trọng. Khi dữ liệu được partition/song song, cần thuật toán kết hợp mẫu đúng trọng số thay vì chỉ nối các reservoir rồi lấy ngẫu nhiên đơn giản.

## 9. Bảng lựa chọn nhanh theo câu hỏi nghiệp vụ

| Câu hỏi | Lựa chọn chính xác | Lựa chọn xấp xỉ | Có chấp nhận mất thông tin không? |
|---|---|---|---|
| “ID thanh toán đã được ghi chưa?” | Unique index / exact set / idempotency table | Bloom làm **bộ lọc trước** exact store | **Không** nếu false positive dẫn đến bỏ giao dịch |
| “Có bao nhiêu khách hàng phân biệt?” | `HashSet`, exact SQL DISTINCT | HLL | Có thể, nếu dashboard cho phép sai số |
| “Mã sản phẩm A được xem bao nhiêu lần?” | `Map<Key, Long>` | Count-Min Sketch | Tùy mục đích theo dõi |
| “Top-20 danh mục được truy vấn?” | Bảng đếm chính xác + heap | CMS + candidate tracker, Space-Saving | Có thể khi chỉ phân tích xu hướng |
| “p99 latency là bao nhiêu?” | Sắp xếp/selection đủ dữ liệu | KLL, t-digest, histogram | Tùy SLO và ngân sách sai số |
| “Tổng doanh thu USD cần thanh toán?” | Integer minor units / `BigDecimal`, định danh và đối soát | Không dùng sketch để thay số tiền gốc | **Không** |
| “Request có thể có trong cache không?” | Exact lookup | Bloom filter trước lookup | Có thể false positive vì còn exact check |
| “Tỷ lệ bản ghi lỗi?” | Đếm exact `errorCount/totalCount` | Sampling để ước lượng | Có thể cho giám sát sơ bộ, không dùng thay audit |

**Chỉ số phân tích** và **quyết định tác động trực tiếp đến một giao dịch** nên dùng tiêu chuẩn khác nhau. Một tỷ lệ sai số phù hợp với chart tổng quan chưa chắc phù hợp với chặn tài khoản hoặc thanh toán.

## 10. Java 17: exact HashMap so với Count-Min Sketch và Bloom filter

Ví dụ hoàn chỉnh sau:

1. Đếm tần suất danh mục **chính xác** bằng `Collectors.groupingBy`.
2. Tạo CMS đơn giản có ma trận `long[][]` để ước lượng tần suất và so với đáp án chính xác.
3. Dùng Bloom filter để minh họa hai kết quả “chắc chắn chưa có” và “có thể đã có”.
4. Giữ cấu hình và hàm băm cố định trong cùng chương trình; không dùng các ước lượng làm cơ sở thanh toán hoặc xóa dữ liệu.

```java
import java.nio.charset.StandardCharsets;
import java.util.BitSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ExactVsApproximateDemo {
    private static final long STEP = 0x9E3779B97F4A7C15L;

    // Hash FNV-1a 64-bit minh họa để có hành vi tái lập.
    // Không phải hash mật mã, cũng không bảo đảm các giả định
    // độc lập cần cho mọi định lý sai số của sketch.
    static long hash64(String text) {
        Objects.requireNonNull(text, "text");
        long h = 0xcbf29ce484222325L;
        for (byte b : text.getBytes(StandardCharsets.UTF_8)) {
            h ^= (b & 0xffL);
            h *= 0x100000001b3L;
        }
        return h;
    }

    // Băm trộn cho mỗi hàng/hàm (chỉ dùng trong demo).
    static long mix64(long z) {
        z ^= (z >>> 33);
        z *= 0xff51afd7ed558ccdL;
        z ^= (z >>> 33);
        z *= 0xc4ceb9fe1a85ec53L;
        z ^= (z >>> 33);
        return z;
    }

    static int bucket(String key, int salt, int width) {
        long z = mix64(hash64(key) + STEP * (salt + 1L));
        return (int) Math.floorMod(z, (long) width);
    }

    static final class CountMinSketch {
        private final long[][] counters;
        private final int width;

        CountMinSketch(int width, int depth) {
            if (width <= 0 || depth <= 0) {
                throw new IllegalArgumentException("Kích thước sai");
            }
            this.width = width;
            counters = new long[depth][width];
        }

        void add(String key, long weight) {
            if (weight <= 0) {
                throw new IllegalArgumentException(
                        "CMS demo chỉ nhận trọng số dương");
            }
            // Nếu có overflow, ném exception thay vì wrap số.
            // Production cần bảo vệ cập nhật đồng thời và batch atomic.
            for (int row = 0; row < counters.length; row++) {
                int column = bucket(key, row, width);
                counters[row][column] =
                        Math.addExact(counters[row][column], weight);
            }
        }

        long estimate(String key) {
            long min = Long.MAX_VALUE;
            for (int row = 0; row < counters.length; row++) {
                min = Math.min(min,
                        counters[row][bucket(key, row, width)]);
            }
            return min;
        }
    }

    static final class Bloom {
        private final BitSet bits;
        private final int bitCount;
        private final int hashCount;

        Bloom(int bitCount, int hashCount) {
            if (bitCount <= 0 || hashCount <= 0) {
                throw new IllegalArgumentException("Cấu hình sai");
            }
            this.bitCount = bitCount;
            this.hashCount = hashCount;
            this.bits = new BitSet(bitCount);
        }

        void add(String key) {
            for (int i = 0; i < hashCount; i++) {
                bits.set(bucket(key, i, bitCount));
            }
        }

        boolean mightContain(String key) {
            for (int i = 0; i < hashCount; i++) {
                if (!bits.get(bucket(key, i, bitCount))) {
                    return false; // Chắc chắn chưa được thêm.
                }
            }
            return true; // Có thể là false positive.
        }
    }

    public static void main(String[] args) {
        List<String> categories = List.of(
                "PHONE", "LAPTOP", "PHONE", "BOOK",
                "PHONE", "TABLET", "LAPTOP", "PHONE"
        );

        Map<String, Long> exact = categories.stream().collect(
                Collectors.groupingBy(
                        Function.identity(),
                        TreeMap::new,
                        Collectors.counting()
                )
        );

        CountMinSketch cms = new CountMinSketch(64, 4);
        for (String category : categories) {
            cms.add(category, 1L);
        }

        for (var entry : exact.entrySet()) {
            long estimate = cms.estimate(entry.getKey());
            if (estimate < entry.getValue()) {
                throw new AssertionError(
                        "CMS đếm thấp hơn giá trị thật");
            }
            System.out.println(
                    entry.getKey() + " exact=" + entry.getValue()
                    + " estimated=" + estimate);
        }

        Bloom bloom = new Bloom(128, 3);
        System.out.println(
                "alice trước khi thêm: "
                + bloom.mightContain("alice")); // false
        bloom.add("alice");
        System.out.println(
                "alice sau khi thêm: "
                + bloom.mightContain("alice")); // true
        // Với một khóa khác, true KHÔNG chứng minh đã thêm.
        System.out.println(
                "bob có thể đã thêm: "
                + bloom.mightContain("bob"));
    }
}
```

**Kết quả chắc chắn có thể kiểm tra:**

- `exact` trả `PHONE=4`, `LAPTOP=2`, `BOOK=1`, `TABLET=1`.
- `cms.estimate(key) >= exact.get(key)` đối với mọi khóa đã thống kê, với trọng số chỉ tăng và không overflow.
- Bloom rỗng trả `false` khi hỏi `alice`; sau khi thêm `alice` phải trả `true`. Truy vấn `bob` **có thể** trả `false` hoặc `true` tùy các bit.
- Các giá trị estimate của CMS **có thể bằng** đáp án chính xác trên tập nhỏ dù thuật toán là xấp xỉ. Chạy một lần cho kết quả đúng không chứng minh mọi dữ liệu khác cũng đúng.

### Giới hạn của đoạn mã minh họa

Đây là **demo thuật toán**, chưa phải triển khai production:

1. Hàm băm tự viết không được chứng minh độc lập theo giả định của các bảo đảm `ε/δ`. Muốn công bố sai số có cơ sở, chọn thư viện sketch được kiểm nghiệm và kiểm tra hợp đồng hàm băm/seed.
2. Java `long[][]` là các bộ đếm 64-bit; cần giới hạn số phần tử và kiểm soát overflow. Ứng dụng lớn có thể dùng cấu trúc bộ nhớ/serializer khác.
3. CMS `add()` cập nhật từng hàng; nếu giữa các hàng phát sinh exception hoặc crash thì state có thể cập nhật dở. Hệ thống thực cần cơ chế update/checkpoint phù hợp.
4. `CountMinSketch` và `Bloom` không hỗ trợ ghi đồng thời từ nhiều thread trong demo; không dùng chung instance với `parallelStream()` nếu không có đồng bộ hoặc phân vùng đúng.
5. Snapshot/merge của sketch phải lưu **cấu hình, thuật toán hash, seed và version**. Hai cấu trúc cùng kích thước nhưng dùng hash khác nhau không thể merge bằng cách cộng/OR mảng một cách hợp lệ.
6. Mã demo không giải quyết xóa, correction, cửa sổ event time, persistence hay tác dụng phụ ở sink.
7. Bloom chỉ được dùng để **tiền kiểm**. Ví dụ không bỏ record nào dựa trên câu trả lời `mightContain()`.

## 11. Ước lượng tài nguyên và quyết định bằng số liệu

Giả sử job cần theo dõi 1 triệu khóa sản phẩm khác nhau và tổng cộng 100 triệu lượt truy cập. Có ba cách tiếp cận:

| Cách | Bộ nhớ lý thuyết/thực tế cần xét | Điều nhận được |
|---|---|---|
| `HashMap<productId, count>` | `O(U)` entry, mỗi entry gồm key, value và overhead | Tần suất chính xác của mọi khóa |
| Count-Min Sketch | `w × d × sizeof(counter)`; cùng cấu hình bất kể `U` | Ước lượng tần suất của một khóa được hỏi |
| HLL cho `COUNT(DISTINCT)` | Số register quyết định theo độ chính xác | Ước lượng **U**, không trả tần suất từng khóa |

Ví dụ CMS với `ε = 0,01`, `δ = 0,01`, chọn `w = 272` và `d = 5` theo công thức lý tưởng. Dùng `long` 8 byte/bộ đếm:

```text
272 × 5 × 8 byte = 10.880 byte ≈ 10,6 KiB raw counters
```

Nhưng với `N = 100.000.000` update, giới hạn sai số một phía là tới `εN = 1.000.000` lượt cho một truy vấn theo mô hình lý thuyết. RAM nhỏ **không đồng nghĩa** kết quả đủ hữu ích. Có thể phải giảm `ε` hoặc chỉ dùng sketch để lọc các khóa phổ biến rồi xác nhận top candidate bằng phép tính chính xác.

### Những thông số cần đo

- `N` (tổng record), `U` (số khóa phân biệt), phân bố tần suất và số khóa nóng.
- Dung lượng key, kích thước object/entry và GC pressure khi dùng cấu trúc chính xác.
- Kích thước sketch thực tế, thời gian update/query và chi phí serialization/checkpoint.
- False-positive rate đo được của Bloom khi kiểm tra **khóa thật sự chưa có**.
- Sai số tương đối/tuyệt đối của CMS/HLL trên tập có ground truth.
- Độ chính xác top-k/precision@k và recall@k nếu cần danh sách khóa nổi bật.
- Sai số rank và sai số giá trị của p95/p99 trên dữ liệu đại diện.
- Hiệu ứng khi tăng n, thay đổi cardinality, skew, số partition, late event và retry.

**Tỷ lệ false positive của Bloom phải đo với tập truy vấn không có mặt**, không lấy số lần `mightContain == true` chia cho tổng query: số câu trả lời true còn gồm các khóa đã được thêm thật.

## 12. Sơ đồ chọn cấu trúc theo yêu cầu độ đúng

```mermaid
flowchart TD
    A[Định nghĩa câu hỏi và hậu quả của sai số] --> B{Có thể chấp nhận sai số?}
    B -->|Không| C[Exact set/map/index, sort hoặc state store]
    B -->|Có| D{Loại truy vấn chính?}
    D -->|Membership tiền kiểm| E[Bloom filter + exact confirmation khi cần]
    D -->|Tần suất khóa| F[Count-Min Sketch hoặc heavy-hitter algorithm]
    D -->|Số khóa phân biệt| G[HyperLogLog]
    D -->|Phân vị| H[KLL, t-digest hoặc histogram]
    D -->|Mẫu quan sát| I[Reservoir sampling]
    C --> J[Đo RAM, I/O, latency, checkpoint]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K[Đối chiếu ground truth và kiểm tra merge/late/retry]
    K --> L{Đạt ngân sách sai số và chi phí?}
    L -->|Có| M[Triển khai kèm metric và version]
    L -->|Không| N[Điều chỉnh tham số hoặc chọn cấu trúc khác]
```

Sơ đồ là quy trình định hướng, không thay thế phân tích quyền lợi và rủi ro nghiệp vụ. Một số hệ thống kết hợp **nhiều lớp**: Bloom giảm lookup, exact store giữ quyền quyết định, HLL chỉ phục vụ dashboard, còn tiền được tổng hợp chính xác bằng `BigDecimal` hoặc đơn vị tiền nguyên.

## 13. Batch: có thể đối chiếu chính xác trước khi dùng sketch

Batch có phạm vi hữu hạn nên thuận tiện để tạo một tập ground truth:

1. Chốt input snapshot, khóa, phiên bản chuẩn hóa và phạm vi dữ liệu.
2. Tính kết quả chính xác trên tập vừa RAM hoặc dùng external sort/DB.
3. Chạy sketch trên **cùng tập đầu vào** và cùng cách xử lý bản ghi lỗi/trùng.
4. So sai số theo nhóm, thời gian, tần suất và các ca dữ liệu biên.
5. Chỉ dùng bản xấp xỉ cho báo cáo đã cho phép sai số, ghi rõ độ chính xác/phương pháp.

Ví dụ đếm khách hàng khác nhau theo ngày: có thể so `COUNT(DISTINCT customer_id)` từ database với HLL trong giai đoạn thử. Không nên so với một nhóm khách hàng chọn mẫu rồi khẳng định sai số toàn hệ thống nếu mẫu không đại diện cho nguồn thực tế.

Nếu cần dựng lại số liệu lịch sử bằng logic mới, phiên bản hash, quy tắc chuẩn hóa ID hoặc tham số sketch **có thể thay đổi kết quả**. Lưu cấu hình/version và backfill theo cách có thể tái lập, không trộn sketch không tương thích.

## 14. Streaming: cửa sổ, TTL, late event và correction

Với stream vô hạn, một `HashSet` lưu tất cả ID đã thấy có thể tăng mãi; một CMS/Bloom có kích thước cố định tuy không tăng RAM nhưng **tích lũy ảnh hưởng của dữ liệu cũ**, đến lúc không còn phù hợp câu hỏi “trong 5 phút gần đây”.

### 14.1. State theo cửa sổ

Định nghĩa state theo `(windowStart, groupKey)` và tạo sketch riêng cho cửa sổ hoặc bucket thời gian:

```text
[10:00, 10:05) / region=HCM -> HLL distinct customers
[10:05, 10:10) / region=HCM -> HLL distinct customers
```

Khi cửa sổ đủ điều kiện chốt theo watermark và allowed lateness, framework có thể công bố kết quả và dọn state theo chính sách. **Dọn sớm** khiến late event đúng hợp đồng không được tính; **giữ mãi** khiến state tăng theo số cửa sổ.

Nếu cần truy vấn cửa sổ trượt, có thể giữ sketch theo bucket thời gian rồi merge các bucket còn thuộc khoảng truy vấn, **nếu** cấu trúc cho phép merge và quy tắc ranh giới bảo toàn ý nghĩa. Cửa sổ chồng nhau cũng có thể nhân số bản cập nhật; cần đo throughput và state.

### 14.2. Late event, update và delete

- **Late insert:** một record đến muộn nhưng còn được chấp nhận có thể được thêm vào sketch của cửa sổ cũ và làm thay đổi kết quả đã công bố; sink cần upsert hoặc phát bản cập nhật.
- **Update/correction:** nếu record cũ đổi category, việc cộng giá trị mới mà không rút đóng góp cũ có thể làm sketch/aggregate sai. Bloom/HLL và CMS chỉ tăng không hỗ trợ rút đóng góp tùy ý; cần lưu fact chính xác, dùng cấu trúc cho phép cập nhật hoặc rebuild cửa sổ bị ảnh hưởng.
- **Delete/GDPR hoặc thay đổi dữ liệu nguồn:** yêu cầu xóa dữ liệu có thể không được đáp ứng bằng một sketch tổng hợp chỉ có phép merge/add. Cần kiểm tra chính sách xử lý dữ liệu, nguồn sự thật và kế hoạch rebuild/expire.
- **Watermark:** là cơ chế tiến độ event time, không phải chứng cứ rằng mọi bản ghi cũ đã xuất hiện.

Không tự nâng một sketch thành “bảo đảm exactly-once”. Nếu một bản ghi bị replay và sketch được cập nhật thêm lần nữa, CMS có thể đếm cao, Bloom thường vẫn đánh dấu thành viên nhưng không giải quyết side effect, HLL union thường ít nhạy với duplicate ID khi hash ổn định nhưng vẫn cần kiểm soát đầu ra và ngữ nghĩa phiên bản.

### 14.3. Checkpoint và giới hạn trạng thái

Snapshot phải lưu đủ **ma trận/bitset/registers, tham số, seed, version, khóa nhóm, cửa sổ và tiến độ nguồn**. Khi restart, hash khác hoặc mất một phần state có thể làm kết quả sai lệch khó phát hiện.

Một sketch giới hạn byte **theo nhóm** vẫn có thể tạo state rất lớn nếu có hàng triệu nhóm hoặc nhiều cửa sổ mở:

```text
Tổng RAM state ≈ số (group × activeWindow)
                 × bytes/sketch
                 + metadata/serializer/buffer
```

Vì vậy, cần giới hạn cardinality nhóm, thời gian lưu state, số cửa sổ mở và checkpoint concurrency; quan sát backpressure khi downstream không theo kịp.

## 15. Phân tán: merge đúng cấu hình và đúng dữ liệu

Khi nhiều worker nhận các partition:

| Cấu trúc | Có thể merge như thế nào? | Điều kiện quan trọng |
|---|---|---|
| Exact count map | Cộng bộ đếm cùng khóa | Không đếm trùng phần dữ liệu giữa worker |
| Exact distinct set | Lấy hợp tập khóa | Dữ liệu và khóa chuẩn hóa thống nhất |
| Bloom filter | OR bitset | Cùng số bit, hash/seed và ngữ nghĩa phạm vi; false-positive rate có thể tăng |
| CMS | Cộng từng ô cùng vị trí | Cùng width, depth, hash/seed và không cập nhật trùng đầu vào |
| HLL | Merge register-wise max | Cùng precision, hash, version và quy tắc key |
| Quantile sketch | Dùng phép merge do thư viện định nghĩa | Tương thích định dạng/params; kết quả sai số cần kiểm chứng |
| Reservoir sample | Dùng thuật toán merge mẫu có xét trọng số | Không chỉ nối hai mẫu rồi coi là mẫu đồng đều |

**Không được cộng hai con số HLL đã estimate.** Cần hợp nhất state rồi estimate lại. **Không được cộng tần suất CMS giữa các bản sao của cùng input** nếu worker chạy retry không có cơ chế chống trùng, vì mỗi lần cộng tạo thêm đóng góp. **Không được merge** các sketch khác hash dù hai mảng có cùng kích thước.

### Skew và hot key

Một category phổ biến chiếm phần lớn sự kiện có thể là hot key của `groupBy`. Với exact count có thể làm partial aggregation theo shard rồi cộng tại coordinator. Với CMS, tải cập nhật có thể được phân chia giữa các worker và ma trận được merge, nhưng việc phát câu trả lời top-k vẫn cần **candidate set** và kiểm tra chất lượng ranking.

Nếu dữ liệu bị phân phối ngẫu nhiên và nhiều worker có cùng một sự kiện do retry, merge sketch vẫn phản ánh **tổng số lần đã cập nhật**, không nhất thiết bằng số sự kiện duy nhất được nghiệp vụ yêu cầu. Dữ liệu đầu vào phải có hợp đồng dedup trước khi tổng hợp.

## 16. Quy trình triển khai có kiểm chứng

### 16.1. Đặt ngân sách sai số

Một kế hoạch nên ghi:

| Hạng mục | Ví dụ câu hỏi |
|---|---|
| Mục tiêu | Ước lượng distinct user mỗi ngày hay chính xác số hóa đơn? |
| Giới hạn | RAM/partition, thời gian update/query, checkpoint byte và latency |
| Ngưỡng sai số | FP rate, absolute/relative error, rank error, recall@k |
| Xác suất | Bảo đảm áp dụng cho một truy vấn hay đồng thời nhiều truy vấn? |
| Dữ liệu | N, U, skew, phân bố theo thời gian, late/update/delete |
| Phân tán | Merge được không, có cần cùng hash seed/phiên bản không? |
| Phục hồi | Checkpoint, replay, idempotency, versioning và backfill |
| Điều kiện chấp nhận | Cách đo trên tập ground truth và phản ứng khi vượt ngưỡng |

Một câu “dùng HLL vì thường sai số 1%” không đủ. Cần biết bao nhiêu nhóm/cửa sổ, cách thống kê sai số và liệu sai số hiếm gặp có tác động tới quyết định của người dùng hay không.

### 16.2. Kiểm thử theo tầng

1. **Unit test:** cùng khóa hash ổn định; CMS đếm không thấp khi chỉ update dương; Bloom sau `add` luôn trả `mightContain=true`; cấu hình không hợp lệ bị từ chối.
2. **Reference test:** so exact count/distinct/quantile với sketch trên tập nhỏ có chủ đích va chạm, khóa hiếm và khóa nóng.
3. **Statistical test:** chạy nhiều bộ dữ liệu/seed/trial, đo phân bố sai số thay vì một lần chạy duy nhất.
4. **Distributed test:** chia input theo các partition, merge sketch rồi đối chiếu với sketch chạy một worker trên tập hợp tương đương.
5. **State test:** checkpoint/restore, version không tương thích, cửa sổ hết hạn, late event và correction.
6. **Failure test:** retry, task restart, duplicate input và sink idempotency để xác nhận sketch không bị cập nhật lặp ngoài hợp đồng.
7. **Performance test:** đo RAM, GC, CPU, checkpoint duration, lag và backpressure với cardinality thực tế.

### 16.3. Metric nên quan sát

- Kích thước sketch/state theo nhóm và số cửa sổ đang mở.
- Cardinality ước lượng, số update, số merge và version/seed đang dùng.
- Bloom bit saturation và false-positive rate đo được qua exact checks/mẫu ground truth.
- CMS estimated-vs-exact error trên cohort mẫu, mức skew và số khóa candidate.
- HLL estimated-vs-exact cardinality ở những nhóm có thể tính exact.
- Sai số phân vị ở tail, p95/p99 latency của chính pipeline, checkpoint bytes và thời gian restore.
- Lượng dữ liệu bị loại hoặc được chấp nhận vì **quyết định dùng sketch**, để kiểm soát tác động đến nghiệp vụ.

Không đặt `customerId` hoặc `eventId` làm nhãn metric vì cardinality quá cao. Truy vết bản ghi cụ thể bằng log/audit có kiểm soát thay vì tạo hàng triệu time series.

## 17. Sai lầm thường gặp

1. **Dùng Bloom để chặn giao dịch trùng mà không xác nhận bằng exact store.** False positive có thể làm mất giao dịch hợp lệ.
2. **Hiểu CMS “1% error” là 1% tần suất của từng khóa.** Thông thường giới hạn liên quan đến `ε × N`, có thể rất lớn với khóa hiếm.
3. **Coi HLL estimate là số tuyệt đối đúng hoặc cộng hai estimate để tính union.** Phải merge state tương thích, sai số vẫn tồn tại.
4. **Dùng sketch chỉ tăng để xử lý delete/correction như một cấu trúc có phép trừ chính xác.** Kết quả có thể không thể đảo ngược.
5. **Coi Bloom hỗ trợ xóa bằng cách đặt bit về 0.** Có thể gây false negative cho những khóa khác.
6. **Giữ một Bloom/CMS cho stream vô hạn mà không có window/TTL.** Thống kê trộn dữ liệu quá khứ, Bloom bão hòa.
7. **Không đồng nhất hash/seed khi merge.** Kết quả hợp nhất không còn ý nghĩa.
8. **Tin rằng sketch có byte cố định thì tổng RAM luôn cố định.** Số nhóm và cửa sổ vẫn có thể tăng vô hạn.
9. **Dùng mẫu ngẫu nhiên nhỏ để chứng minh không có sự kiện hiếm nguy hiểm.** Sampling có thể bỏ qua chúng.
10. **Không đo sai số trên dữ liệu có phân bố lệch.** Kết quả đẹp trên dữ liệu ngẫu nhiên đều có thể không đại diện.
11. **Lẫn lộn rank error với sai số giá trị p99 tính bằng mili-giây.** Phân bố đuôi có thể khiến hai chỉ tiêu chênh lệch lớn.
12. **Chỉ kiểm tra `count` của output mà quên bản ghi bị lặp do join/retry.** Sketch không sửa lỗi ngữ nghĩa từ các bước trước.
13. **Dùng approximate distinct cho kết quả cần thanh toán, kiểm kê hoặc kiểm toán.** Sai số không phù hợp hợp đồng.
14. **Đổi thư viện hoặc seed nhưng khôi phục state cũ như thể cùng định dạng.** Query/merge có thể sai mà không có exception.

## 18. Bài tập vận dụng

**Bài 1 — Chọn cấu trúc.** Pipeline cần (a) xác nhận một `paymentId` đã ghi để tránh thanh toán trùng, (b) distinct user theo ngày trên dashboard, (c) top-20 mã hàng được xem. Chọn cấu trúc và nêu nơi bắt buộc cần kiểm tra chính xác.

**Bài 2 — Bloom filter.** Có 1 triệu khóa và mục tiêu false-positive rate khoảng 1%. Ước lượng số bit và số lần băm. Tại sao sau 10 triệu khóa, cấu hình ban đầu không còn phù hợp?

**Bài 3 — CMS.** Có `N=2.000.000` lượt, `ε=0,005` và `δ=0,01`. Tính `w`, `d` và giới hạn sai số tuyệt đối theo `εN`. Vì sao kết quả xấp xỉ không nhất thiết có ích cho khóa xuất hiện 50 lần?

**Bài 4 — HLL.** Một khách hàng truy cập hai vùng trong cùng ngày. Vì sao cộng hai số distinct theo vùng có thể đếm trùng? Hãy mô tả cách tạo HLL hợp nhất đúng.

**Bài 5 — Quantile.** Một dịch vụ có hầu hết request 10 ms nhưng một tỷ lệ nhỏ mất vài giây. Tại sao quantile sketch có sai số rank nhỏ vẫn có thể ước lượng sai giá trị p99 nhiều mili-giây?

**Bài 6 — Streaming.** Muốn tính distinct user cho cửa sổ tumbling 5 phút, cho phép late event thêm 2 phút. Thiết kế khóa và vòng đời HLL state, checkpoint, cách cập nhật kết quả đã phát và xử lý event đến sau khi state hết hạn.

**Bài 7 — Correction.** Một event đã được tính vào category PHONE nay được sửa thành LAPTOP. Đề xuất hai phương án tính lại số đếm chính xác và xấp xỉ. Tại sao chỉ cộng vào CMS/LAPTOP chưa đủ?

**Bài 8 — Phân tán.** Hai worker chạy CMS cùng width/depth nhưng seed khác nhau. Có thể cộng hai ma trận không? Nêu cách khắc phục và cách xử lý retry để tránh đếm trùng.

**Bài 9 — Java.** Mở rộng ví dụ với một tập dữ liệu lớn hơn, so `estimate - exact` theo từng category; kiểm tra trường hợp nhiều khóa đụng cùng bucket và các phép bất biến sau khi update.

**Bài 10 — Quyết định nghiệp vụ.** Một dashboard quảng cáo cho phép sai số distinct user 1–2%, nhưng báo cáo hoàn tiền yêu cầu số tiền chính xác. Thiết kế hai đường xử lý dùng chung dữ liệu đã chuẩn hóa mà không để sai số sketch ảnh hưởng đường hoàn tiền.

### Gợi ý bài 3

Với công thức cấu hình CMS minh họa:

```text
w = ceil(e / 0,005) = 544
d = ceil(ln(1 / 0,01)) = 5
ε × N = 0,005 × 2.000.000 = 10.000
```

Giới hạn 10.000 lượt cho một khóa là **sai số tuyệt đối theo xác suất và giả định hash**, nên rất thô với khóa có tần suất thật chỉ 50. Việc tăng số hàng giúp giảm xác suất vượt giới hạn; muốn thu nhỏ biên tuyệt đối phải giảm `ε`, tức tăng số cột.

## 19. Ghi nhớ

**Chính xác hay xấp xỉ là một quyết định về hợp đồng dữ liệu**, không chỉ về tốc độ. `HashSet`, `HashMap` và exact storage giữ khả năng đối soát theo khóa nhưng có chi phí bộ nhớ/I/O tăng theo lượng dữ liệu. Bloom filter trả lời “chắc chắn không có” hoặc “có thể có”; Count-Min Sketch ước lượng tần suất có thể đếm cao; HyperLogLog ước lượng distinct; KLL/t-digest tóm tắt phân vị và reservoir sampling giữ một mẫu. Mỗi cấu trúc có **loại sai số, phép merge và giới hạn cập nhật** riêng.

Trong DATA_PROCESSING, hãy chọn cấu trúc theo hậu quả của sai số, mức RAM/latency/checkpoint cho phép và khả năng xử lý window, late event, retry, correction, phân tán. Luôn giữ tiền, quyền truy cập và các quyết định không được mất bản ghi ở đường xử lý **chính xác**; dùng sketch cho các thống kê được phép xấp xỉ và đo sai số trên ground truth đại diện. Một pipeline đáng tin cậy không phải pipeline dùng ít bộ nhớ nhất, mà là pipeline **đúng mức chính xác đã cam kết** với chi phí tài nguyên có thể kiểm soát.
