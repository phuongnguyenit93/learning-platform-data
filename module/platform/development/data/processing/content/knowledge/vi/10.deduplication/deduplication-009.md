# Đánh đổi bộ nhớ với phạm vi phát hiện trùng

> **Chương:** Khử trùng lặp  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Chọn lượng trạng thái cần giữ để phát hiện sự kiện trùng, xác định khoảng thời gian và phạm vi mà kết quả khử trùng lặp còn đúng, đồng thời định nghĩa cách xử lý khi dữ liệu phát lại vượt quá khả năng ghi nhớ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao khử trùng lặp (**deduplication**) cần ghi nhớ những khóa đã xuất hiện và vì sao trạng thái có thể tăng theo lượng dữ liệu.
2. Phân biệt **khử trùng lặp chính xác trên toàn bộ tập**, **giới hạn theo thời gian/TTL**, **theo cửa sổ**, **theo phiên bản/checkpoint** và **cấu trúc xác suất** như Bloom filter.
3. Ước lượng quy mô bộ nhớ từ **tốc độ xuất hiện khóa duy nhất**, **thời gian lưu**, kích thước khóa và chi phí cấu trúc dữ liệu.
4. Nhận diện các đánh đổi về **bản ghi trùng đến muộn**, false positive, false negative theo phạm vi đã hứa, truy vết xung đột và khả năng khôi phục khi lỗi.
5. Viết một ví dụ **Java 17 dùng Collections và Stream API** để so sánh bộ nhớ vô hạn theo batch với trạng thái TTL có giới hạn.
6. Đề xuất hợp đồng và kiểm thử cho batch, streaming và xử lý phân tán, có xét trạng thái bền vững, window, backpressure, retry, sink và tính đúng đắn.

## 1. Khử trùng lặp không đơn thuần là gọi `distinct()`

Trong **DATA_PROCESSING**, các sự kiện có thể được đọc từ tệp, API hoặc broker rồi đi qua các bước **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp**. Trong thực tế, một sự kiện có thể xuất hiện nhiều lần vì:

- Producer thử gửi lại khi không nhận được xác nhận.
- Consumer khởi động lại và đọc lại cùng offset hoặc một đoạn dữ liệu.
- Batch lịch sử được nhập lại khi backfill.
- Nguồn có nhiều đường truyền dẫn tới cùng một bản ghi xuất hiện ở nhiều nhánh.
- Hệ thống dùng cơ chế giao nhận **at-least-once**, chấp nhận replay để giảm nguy cơ mất dữ liệu.

Ví dụ, nguồn bán hàng phát sự kiện `E-01` với giá trị **10.000 VND** hai lần. Nếu pipeline tính doanh thu bằng cách cộng mọi bản ghi:

\[
\text{doanhThu}=10000+10000=20000\ \text{VND}
\]

Trong khi chỉ có **một sự kiện bán**, tổng đúng phải là **10.000 VND**.

Để biết lần nhận thứ hai có phải replay không, pipeline cần nhớ ít nhất **khóa định danh sự kiện đã được xử lý**. Càng muốn nhận diện replay sau một khoảng thời gian dài, càng cần lưu **nhiều trạng thái**, trừ khi tận dụng được một nguồn dữ liệu/đích ghi khác có khả năng kiểm tra trùng bền vững.

**Thông điệp chính:** Không thể chỉ hỏi *“Làm thế nào lọc trùng nhanh nhất?”*. Phải hỏi thêm: *“Muốn phát hiện bản ghi trùng trong phạm vi nào, lâu bao nhiêu, với xác suất sai bao nhiêu và cần chứng minh điều gì khi khởi động lại?”*

## 2. Phải xác định “trùng” có nghĩa là gì

Hai bản ghi giống nhau về bytes chưa chắc là cùng một sự kiện; ngược lại một sự kiện được phát lại có thể có `receivedAt` khác dù ý nghĩa nghiệp vụ không thay đổi.

| Trường hợp | Ví dụ | Có nên coi là trùng? |
| --- | --- | --- |
| Replay nguyên vẹn | Cùng `eventId`, cùng payload nghiệp vụ | **Có**, nếu hợp đồng xác nhận ID ổn định |
| Cùng ID, khác thời điểm nhận | `E-01` nhận lúc 10:00 và 10:03 | **Có thể có**, nếu `receivedAt` chỉ là metadata giao nhận |
| Cùng ID, khác số tiền | `E-01` là 10.000 rồi 15.000 VND | **Xung đột hoặc bản sửa**, không tự coi là replay bình thường |
| Hai sự kiện có số tiền bằng nhau | `E-01` và `E-02` đều 10.000 VND | **Không**, nếu chúng là hai giao dịch độc lập |
| ID trùng giữa hai nguồn | WEB `E-01` và STORE `E-01` | Phụ thuộc namespace của ID |
| Cùng đơn hàng, khác dòng bán | `orderId=O-01`, hai `eventId` khác nhau | Không được loại bỏ chỉ vì `orderId` giống nhau |

Một hợp đồng khử trùng lặp phải xác định:

1. **Đơn vị:** lần nhận, sự kiện, đơn hàng hay bản cập nhật phiên bản?
2. **Khóa dedup:** `eventId`, `(source,eventId)` hoặc `(entityId,version)`.
3. **Chuẩn hóa:** cắt khoảng trắng, có phân biệt chữ hoa/thường không?
4. **Phạm vi duy nhất:** trong file, batch, partition, ngày, cửa sổ hay toàn hệ thống?
5. **Replay tương đương:** trường nào quyết định cùng payload nghiệp vụ?
6. **Xung đột:** cùng khóa nhưng khác payload xử lý thế nào?
7. **Thời gian nhớ khóa:** giữ tới lúc nào và sau khi hết hạn thì bảo đảm gì?

Trong bài này, ví dụ chính dùng khóa ghép **`(source,eventId)`**. Nếu một sự kiện được nhận lại với cùng khóa và cùng giá trị nghiệp vụ thì coi là replay. Nếu cùng khóa nhưng số tiền khác, phải ghi nhận **`CONFLICT`**, không tự chọn bản đến trước hay sau như một quy tắc nghiệp vụ chung.

## 3. Vì sao phạm vi phát hiện trùng quyết định lượng bộ nhớ?

Giả sử một nguồn có các sự kiện theo thời gian:

~~~text
10:00:00  E-01 (mới)
10:00:01  E-02 (mới)
10:00:02  E-01 (replay sớm)
10:00:04  E-03 (mới)
10:00:06  E-01 (replay muộn)
~~~

Nếu muốn nhận diện `E-01` ở giây thứ 6 là duplicate, hệ thống phải còn giữ đủ thông tin về `E-01` hoặc có thể kiểm tra một kho bền vững biết sự kiện ấy đã được áp dụng.

| Phạm vi | Trạng thái phải nhớ | Replay có thể bị nhận như mới khi nào? |
| --- | --- | --- |
| **Toàn bộ batch hữu hạn** | Khóa của tất cả sự kiện duy nhất trong batch | Khi sang batch khác nếu không lưu state chung |
| **Toàn bộ lịch sử** | Khóa hoặc chứng cứ bền vững của mọi sự kiện đã xử lý | Khi dữ liệu trạng thái bị mất/không còn truy vấn được |
| **Theo TTL kể từ lần nhận đầu** | Khóa còn nằm trong khoảng lưu | Sau khi TTL hết hạn |
| **Theo cửa sổ event time** | Khóa gắn window, state và chính sách lateness | Khi đóng window hoặc state bị loại |
| **Theo entity/version** | Version cuối, tập version hoặc lịch sử tùy hợp đồng | Khi một version cũ vượt phạm vi còn nhớ |
| **Xác suất (Bloom filter)** | Bộ bit và các tham số hash | Có thể báo “đã thấy” dù khóa chưa từng có |

Không có lựa chọn nào tốt nhất trong mọi hoàn cảnh. Giữ khóa mãi có thể tốn bộ nhớ hoặc dung lượng đĩa rất lớn. Xóa sớm giảm chi phí nhưng thu hẹp **cam kết phát hiện replay**.

### 3.1. Trạng thái tăng theo số khóa duy nhất, không đơn thuần theo số bản ghi

Với bộ dedup chính xác dựa trên `HashSet<Key>` hoặc `HashMap<Key,Payload>`, lượng trạng thái trong bộ nhớ phụ thuộc số **khóa khác nhau còn được lưu**:

\[
M \approx N_{\text{keys-retained}}\times B_{\text{per-key}}
     + M_{\text{index/overhead}}
\]

Ở đây:

- \(N_{\text{keys-retained}}\): số khóa duy nhất đang giữ;
- \(B_{\text{per-key}}\): byte cần cho khóa, giá trị/phần dấu vân tay và đối tượng liên quan;
- \(M_{\text{index/overhead}}\): phần phụ trội của bảng băm, mảng, bộ nhớ cấp phát, GC và metadata.

Nếu tốc độ tạo khóa duy nhất tương đối ổn định là \(r\) khóa/giây và giữ mỗi khóa trong \(T\) giây, ta có **ước lượng trạng thái ở trạng thái ổn định**:

\[
N_{\text{keys-retained}}\approx rT
\]

Ước lượng này giả định khóa được giữ trong TTL xấp xỉ \(T\), tốc độ tương đối đều, không có dồn đột biến và dọn dẹp kịp thời. Khi nguồn thay đổi mạnh, cần dùng phân vị tải hoặc mô phỏng, không chỉ dùng trung bình.

### 3.2. Ví dụ tính ngân sách bộ nhớ

Giả sử:

- Trung bình **50.000 khóa mới/giây**.
- Thời gian ghi nhớ **10 phút = 600 giây**.
- Ước tính sơ bộ **80 byte/khóa**, bao gồm khóa và phần metadata theo một cách cài đặt **giả định**, không phải kích thước cố định của Java.

Khi đó:

\[
N\approx 50000\times600=30000000\ \text{khóa}
\]

\[
M\approx 30000000\times80=2400000000\ \text{byte}
 \approx 2{,}4\ \text{GB}
\]

Đây mới là **ước lượng đầu tiên**, chưa cộng bộ đệm, đối tượng tạm, bộ nhớ cho GC, watermark, checkpoint, replica và các công đoạn khác. Nếu mức trần heap chỉ 2 GB, lựa chọn giữ trạng thái như trên **không khả thi** nếu không đổi TTL, cấu trúc lưu, phân vùng hoặc chuyển một phần state sang bộ lưu trữ khác.

**Không ghi con số 80 byte như một định luật.** Kích thước thực của `HashSet`, `HashMap`, `String`, đối tượng key và bucket phụ thuộc JDK/JVM, nén con trỏ, kích thước chuỗi, load factor và cách tạo đối tượng. Phải đo trên workload và cấu trúc thực tế.

## 4. Khử trùng lặp chính xác bằng `Set` và `Map`

### 4.1. `HashSet` đủ trong trường hợp nào?

Khi chỉ cần biết khóa đã xuất hiện hay chưa:

~~~java
Set<String> seen = new HashSet<>();
for (String eventId : ids) {
    if (seen.add(eventId)) {
        // Lan dau thay key trong pham vi tap seen.
    } else {
        // Key da ton tai trong pham vi tap seen.
    }
}
~~~

`Set.add` trả `true` khi thêm một phần tử mới. Với dữ liệu hữu hạn trong một batch, đây là cách đơn giản để khử trùng lặp **chính xác theo cách triển khai `equals/hashCode` của khóa**.

Tuy nhiên:

- Set chỉ nhớ **khóa**, không tự phân biệt **replay nguyên vẹn** với **cùng ID nhưng payload mâu thuẫn**.
- Nếu chỉ giữ `eventId`, hai hệ nguồn có ID trùng có thể bị gộp sai.
- Nếu chạy mỗi batch với một Set mới, replay ở **batch khác** không bị phát hiện.
- Nếu trạng thái ở RAM mất khi restart, không thể coi dedup là bền vững qua lỗi.
- Với luồng vô hạn, Set giữ tất cả khóa sẽ tăng liên tục, trừ khi có chiến lược loại bỏ hoặc lưu bên ngoài.

### 4.2. `Map<Key,Payload>` giúp kiểm tra xung đột

Khi cần phân biệt **duplicate** và **conflict**, nên lưu thông tin đủ để so sánh:

~~~java
record EventKey(String source, String eventId) {}
record BusinessPayload(long amountVnd) {}

Map<EventKey, BusinessPayload> seen = new HashMap<>();

EventKey key = new EventKey("POS", "E-01");
BusinessPayload value = new BusinessPayload(10_000);
BusinessPayload first = seen.putIfAbsent(key, value);

if (first == null) {
    // NEW.
} else if (first.equals(value)) {
    // DUPLICATE.
} else {
    // CONFLICT: cung key nhung khac noi dung nghiep vu.
}
~~~

Ở đây **khóa định danh** và **nội dung nghiệp vụ** là hai khái niệm riêng. Nếu chỉ lưu dấu vân tay ngắn của payload để tiết kiệm bộ nhớ, phải xét khả năng **va chạm hash** và mức độ chấp nhận sai. Với dữ liệu tài chính yêu cầu phát hiện xung đột chính xác, chỉ dựa vào dấu vân tay có va chạm không phải bảo đảm tuyệt đối.

### 4.3. `Stream.distinct()` không giải quyết mọi bài toán

~~~java
List<Event> deduped = events.stream()
    .distinct()
    .toList();
~~~

`distinct()` dựa trên `equals()`/`hashCode()` của **toàn bộ đối tượng**; với Java `record`, mọi thành phần của record tham gia so sánh theo định nghĩa sinh tự động. Nếu record chứa `receivedAt`, cùng sự kiện replay nhưng đến vào hai thời điểm khác nhau có thể **không bằng nhau**.

Ngoài ra, `distinct()` trên một stream có trạng thái cần nhớ phần tử đã gặp; nó không tự cung cấp TTL, checkpoint, xử lý xung đột theo ID hoặc khả năng dedup giữa các job. Trong một pipeline xử lý dữ liệu, hãy đặt rõ **khóa và phạm vi** trước khi chọn API.

## 5. Giới hạn bộ nhớ bằng TTL: được gì và mất gì?

**TTL (Time To Live)** đặt thời hạn giữ thông tin đã thấy. Ví dụ giữ khóa trong **5 giây kể từ lần nhận đầu tiên**:

~~~mermaid
flowchart TD
    A["Sự kiện mới đến"] --> B["Dọn trạng thái đã hết TTL"]
    B --> C{"Khóa còn trong state?"}
    C -->|Không| D["NEW: ghi key + firstSeen"]
    C -->|Có| E{"Payload tương đương?"}
    E -->|Có| F["DUPLICATE: không áp dụng lại"]
    E -->|Không| G["CONFLICT: cách ly"]
    D --> H["Cho phép đi vào xử lý nghiệp vụ"]
~~~

### 5.1. Hai ngữ nghĩa TTL thường gặp

| Chính sách | Cách tính hạn | Hệ quả |
| --- | --- | --- |
| **TTL cố định từ lần thấy đầu (fixed TTL)** | `expiresAt = firstSeenAt + TTL` | Replay không kéo dài hạn; bản ghi đến sau TTL có thể được coi như mới |
| **TTL trượt theo lần thấy gần nhất (sliding TTL)** | Gia hạn mỗi lần thấy lại khóa | Hữu ích khi muốn nhớ khóa còn hoạt động, nhưng một chuỗi replay liên tục có thể giữ state rất lâu |

Không nên để thư viện hoặc store tự chọn ngầm cách cập nhật TTL. Với cùng dữ liệu, hai chính sách có thể cho **kết quả khác nhau**. Nếu TTL được làm mới cả khi có replay, ngân sách nhớ theo công thức \(rT\) có thể không chính xác vì một số khóa sống lâu hơn nhiều.

### 5.2. Một replay vượt TTL sẽ ra sao?

Giả sử khóa `E-01` được ghi nhận lúc 10:00:00; TTL cố định 5 giây:

| Thời điểm nhận | Trạng thái của E-01 | Phân loại |
| --- | --- | --- |
| 10:00:00 | Chưa có | `NEW` |
| 10:00:02 | Còn trong state | `DUPLICATE` |
| 10:00:05 | **Hết hạn tại đúng mốc 5 giây** | Có thể `NEW` nếu không có lớp bảo vệ khác |
| 10:00:06 | Đã hết hạn | Có thể `NEW` |

Với TTL 5 giây, pipeline **không thể cam kết chống trùng trong 24 giờ** chỉ bằng bảng trạng thái ấy.

Nếu muốn giữ tính đúng đắn lâu dài cho việc cộng tiền hoặc trừ tồn kho, có thể kết hợp TTL ngắn ở tầng xử lý với **khóa duy nhất/idempotency ở sink**, kho lịch sử bền vững hoặc cơ chế xử lý theo phiên bản. TTL trong RAM giúp giảm chi phí kiểm tra thường xuyên nhưng không phải lớp bảo vệ duy nhất.

### 5.3. TTL dựa trên thời gian nào?

| Cơ sở | Ý nghĩa | Điểm cần lưu ý |
| --- | --- | --- |
| **Processing/observed time** | Tuổi khóa tính từ khi hệ thống thấy và ghi nhận khóa | Phụ thuộc thời gian chạy/recovery; cần quy tắc khi clock thay đổi |
| **Event time** | Trạng thái gắn với thời gian sự kiện và cửa sổ nghiệp vụ | Cần watermark, lateness và chính sách dữ liệu đến sai thứ tự |
| **Source offset/version** | Giữ tới một mốc tiến độ của nguồn hoặc phiên bản | Không trực tiếp tương đương một TTL theo phút |

Lọc trùng theo event-time window cần biết **sự kiện thuộc cửa sổ nào**, watermark tiến đến đâu và liệu dữ liệu muộn còn được chấp nhận không. **Watermark không chứng minh tuyệt đối rằng mọi sự kiện cũ đã đến.** Nếu loại state khi cửa sổ đóng mà còn replay được chấp nhận, hệ thống cần cơ chế sửa/đối soát bổ sung.

### 5.4. Chọn TTL theo giả định nào?

Đừng chọn TTL chỉ vì “RAM đang đầy”. Cần xác định:

1. Retry của producer có thể kéo dài tối đa bao lâu?
2. Consumer có thể replay từ checkpoint cũ nhất nào sau sự cố?
3. Batch backfill có thể đưa dữ liệu lịch sử trở lại không?
4. Có sự kiện đến muộn hoặc tắc nghẽn nhiều giờ không?
5. Có sink/idempotency bền vững ở bên dưới không?
6. Nếu replay ngoài TTL được xem là `NEW`, hậu quả nghiệp vụ là gì?

Một TTL ngắn hơn **horizon replay thực tế** có thể vẫn hữu ích nếu hợp đồng ghi rõ phạm vi và có **lớp đối soát an toàn khác**. Nếu không, kết quả có nguy cơ bị tính hai lần.

## 6. Dùng cấu trúc xác suất để giảm bộ nhớ

Một hướng khác là dùng **bộ lọc xác suất**, điển hình là **Bloom filter**. Bloom filter biểu diễn tập khóa bằng một mảng bit và nhiều hàm băm.

### 6.1. Bloom filter trả lời câu hỏi gì?

Bloom filter chuẩn có hai kiểu kết quả:

- **Chắc chắn chưa thấy** (*definitely not present*), với điều kiện bộ lọc được xây dựng và duy trì đúng.
- **Có thể đã thấy** (*possibly present*): khóa có thể có thật **hoặc false positive**.

Với Bloom filter thông thường **không xóa phần tử**, khi thêm khóa đúng quy tắc:

- Không có false negative đối với khóa đã thêm, trong các giả định kỹ thuật của cấu trúc.
- Có thể có **false positive**: khóa chưa từng được thêm nhưng vẫn được báo “có thể có”.
- Không lưu payload nghiệp vụ nên không thể phân biệt **duplicate nguyên vẹn** với **conflict cùng khóa**.
- Không thể xóa riêng một khóa bằng cách tắt bit tùy tiện, vì các khóa khác có thể dùng chung bit.

Nếu dùng kết quả “possibly present” để **bỏ ngay một giao dịch**, một false positive sẽ làm mất giao dịch hợp lệ. Vì vậy **Bloom filter không thể thay thế trực tiếp lớp khử trùng lặp chính xác** khi nghiệp vụ không chấp nhận bỏ sót sự kiện mới.

### 6.2. Bloom filter tiết kiệm bao nhiêu?

Với \(n\) khóa dự kiến và xác suất false positive mục tiêu \(p\), số bit xấp xỉ tối ưu:

\[
m \approx -\frac{n\ln p}{(\ln 2)^2}
\]

Số hàm băm gần tối ưu:

\[
k \approx \frac{m}{n}\ln 2
\]

Ví dụ **1.000.000 khóa**, mục tiêu false positive **1%**:

- \(m \approx 9{,}59\) triệu bit, tức khoảng **1,20 MB** bộ bit (theo MB thập phân).
- \(k \approx 6{,}64\), thường làm tròn thành **7 vị trí băm**.

Đây là kích thước **bit array lý thuyết**, chưa gồm metadata, công việc hash, đồng bộ, phân vùng và cách cài đặt. Nếu số khóa thực tế vượt xa \(n\) thiết kế, false positive có thể tăng đáng kể.

**Lựa chọn an toàn phổ biến:** dùng Bloom filter làm bước **kiểm tra sơ bộ**:

~~~text
Nếu Bloom nói "chưa thấy":
    có thể áp dụng đường đi nhanh phù hợp,
    nhưng vẫn phải ghi nhận key vào lớp chính xác/sink theo hợp đồng
Nếu Bloom nói "có thể đã thấy":
    kiểm tra lại ở kho khóa chính xác hoặc sink có unique constraint
    rồi mới quyết định DUPLICATE, CONFLICT hoặc NEW
~~~

Khi ứng dụng cần idempotency nghiêm ngặt, **bước xác nhận chính xác** mới là nguồn quyết định cuối cùng. Việc bỏ qua kiểm tra chính xác ở nhánh Bloom âm tính cũng cần xét race condition và giao dịch: hai worker có thể đồng thời thấy “chưa có” rồi cùng ghi nếu sink không áp dụng điều kiện nguyên tử.

### 6.3. So sánh các hướng giảm trạng thái

| Chiến lược | Chi phí nhớ | Bảo đảm phát hiện | Hạn chế |
| --- | --- | --- | --- |
| `HashSet/HashMap` không hết hạn | Tăng theo số khóa từng thấy | Chính xác trong phạm vi state còn tồn tại | Không giới hạn với luồng vô hạn |
| `HashMap` + TTL | Xấp xỉ số khóa còn trong thời hạn | Chính xác **trong horizon TTL** nếu không mất state | Replay sau TTL có thể lọt |
| State bền vững trên đĩa/DB | Bớt áp lực heap, tăng chi phí I/O và lưu trữ | Phụ thuộc độ bền, giao dịch, retention và khóa | Độ trễ, disk, compaction, vận hành |
| Bloom filter | Rất tiết kiệm bit/khóa | Có thể báo false positive | Không thể coi “possibly present” là trùng chắc chắn |
| Counting Bloom / bộ lọc có xóa | Thêm chi phí cho bộ đếm/metadata | Tùy cấu trúc, thiết kế và giới hạn tải | Counter overflow, xóa nhầm hoặc false positive nếu dùng sai |
| Sink có khóa duy nhất/idempotent write | Chi phí chuyển sang tầng sink | Chống ghi trùng theo key/phạm vi sink | Phải xử lý đồng thời, version, conflict và lỗi sau commit |

Không có cấu trúc nào biến bài toán dedup chính xác vô hạn thành **không cần ghi nhớ hoặc kiểm chứng trạng thái ở bất kỳ đâu**.

## 7. Java 17: so sánh dedup toàn batch với dedup TTL 5 giây

Ví dụ dưới đây cố ý dùng cùng một tập sự kiện để thấy **đánh đổi đúng đắn** khi giới hạn thời gian lưu:

- **ExactDeduper:** giữ mọi khóa đã thấy trong suốt batch.
- **TtlDeduper:** dùng `LinkedHashMap` giữ khóa tối đa **5 giây kể từ lần thấy đầu**, dọn trước khi đánh giá bản ghi mới.
- Cả hai cùng phân biệt `NEW`, `DUPLICATE` và `CONFLICT`.
- Tổng tiền trong chương trình chỉ cộng những sự kiện bị phân loại `NEW` để minh họa hậu quả của replay ngoài TTL.

**Giả định:** danh sách đầu vào đã được decode/parse/validate; `source` và `eventId` không rỗng, `amountVnd` dương; thời điểm `receivedAt` trong ví dụ là **đồng hồ quan sát đơn điệu được đưa vào để kiểm thử**, không phải event time; các bản ghi được duyệt theo thời gian nhận không giảm.

### 7.1. Bộ sự kiện

| Lần nhận | Thời điểm so với mốc đầu | `eventId` | Số tiền | Ý nghĩa |
| ---: | ---: | --- | ---: | --- |
| 1 | 0 giây | E-01 | 10.000 VND | Sự kiện mới |
| 2 | 1 giây | E-02 | 20.000 VND | Sự kiện mới |
| 3 | 2 giây | E-01 | 10.000 VND | Replay sớm, còn trong TTL |
| 4 | 3 giây | E-02 | 25.000 VND | **Xung đột**: cùng ID, khác tiền |
| 5 | 4 giây | E-03 | 30.000 VND | Sự kiện mới |
| 6 | 6 giây | E-01 | 10.000 VND | Replay muộn, quá TTL kể từ lần thấy đầu |

Kết quả mong đợi:

| Chỉ số | Giữ khóa cả batch | TTL 5 giây |
| --- | ---: | ---: |
| Số lần nhận | 6 | 6 |
| `NEW` | 3 | **4** |
| `DUPLICATE` | **2** | 1 |
| `CONFLICT` | 1 | 1 |
| Tổng tiền nếu chỉ cộng `NEW` | **60.000 VND** | **70.000 VND** |
| Số khóa còn nhớ ở cuối ví dụ | 3 | 2 |

**TTL 5 giây không “sai thuật toán” khi nó chọn E-01 ở giây thứ 6 như một khóa mới:** nó thực hiện đúng **phạm vi ghi nhớ đã định**. Nhưng nếu nghiệp vụ yêu cầu tổng doanh thu chính xác cho toàn batch, việc sử dụng TTL ấy **một mình** là thiết kế không đáp ứng hợp đồng.

### 7.2. Mã chương trình hoàn chỉnh

Lưu thành **DedupMemoryTradeoffDemo.java**, dùng **Java 17 trở lên**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class DedupMemoryTradeoffDemo {
    record Event(
        String source, String eventId,
        long amountVnd, Instant receivedAt
    ) {}

    record Key(String source, String eventId) {}
    record Remembered(long amountVnd, Instant firstSeenAt) {}

    enum Decision { NEW, DUPLICATE, CONFLICT }

    static Key key(Event event) {
        if (event == null || event.source() == null
            || event.source().isBlank()
            || event.eventId() == null || event.eventId().isBlank()
            || event.amountVnd() <= 0 || event.receivedAt() == null) {
            throw new IllegalArgumentException("INVALID_EVENT");
        }
        return new Key(event.source(), event.eventId());
    }

    // Chinh xac trong pham vi mot batch, khong loai bo key.
    static final class ExactDeduper {
        private final Map<Key, Long> firstAmounts = new HashMap<>();

        Decision classify(Event event) {
            Long first = firstAmounts.putIfAbsent(
                key(event), event.amountVnd());
            if (first == null) return Decision.NEW;
            return first.longValue() == event.amountVnd()
                ? Decision.DUPLICATE
                : Decision.CONFLICT;
        }

        int stateKeys() {
            return firstAmounts.size();
        }
    }

    // TTL co dinh tu firstSeen; duyet theo observed/received time tang.
    static final class TtlDeduper {
        private final Duration ttl;
        private final LinkedHashMap<Key, Remembered> state =
            new LinkedHashMap<>(); // insertion order, khong access-order
        private Instant lastObserved;

        TtlDeduper(Duration ttl) {
            if (ttl.isZero() || ttl.isNegative()) {
                throw new IllegalArgumentException("TTL_MUST_BE_POSITIVE");
            }
            this.ttl = ttl;
        }

        Decision classify(Event event) {
            Key k = key(event);
            if (lastObserved != null
                && event.receivedAt().isBefore(lastObserved)) {
                throw new IllegalArgumentException(
                    "RECEIVED_TIME_NOT_MONOTONIC");
            }
            lastObserved = event.receivedAt();
            evictExpired(event.receivedAt());

            Remembered first = state.get(k);
            if (first == null) {
                state.put(k, new Remembered(
                    event.amountVnd(), event.receivedAt()));
                return Decision.NEW;
            }
            return first.amountVnd() == event.amountVnd()
                ? Decision.DUPLICATE
                : Decision.CONFLICT;
        }

        private void evictExpired(Instant now) {
            Iterator<Map.Entry<Key, Remembered>> it =
                state.entrySet().iterator();
            while (it.hasNext()) {
                Remembered first = it.next().getValue();
                Duration age = Duration.between(
                    first.firstSeenAt(), now);
                if (age.compareTo(ttl) >= 0) {
                    it.remove();
                } else {
                    // State sap theo thoi diem them vao.
                    // Khi observed time khong giam, key tiep theo tre hon.
                    break;
                }
            }
        }

        int stateKeys() {
            return state.size();
        }
    }

    static final class Counts {
        int accepted;
        int duplicates;
        int conflicts;
        long totalVnd;

        void add(Decision decision, Event event) {
            switch (decision) {
                case NEW -> {
                    accepted++;
                    totalVnd = Math.addExact(
                        totalVnd, event.amountVnd());
                }
                case DUPLICATE -> duplicates++;
                case CONFLICT -> conflicts++;
            }
        }

        int totalDecisions() {
            return accepted + duplicates + conflicts;
        }
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-01T10:00:00Z");
        List<Event> events = List.of(
            new Event("POS", "E-01", 10_000, t0),
            new Event("POS", "E-02", 20_000, t0.plusSeconds(1)),
            new Event("POS", "E-01", 10_000, t0.plusSeconds(2)),
            new Event("POS", "E-02", 25_000, t0.plusSeconds(3)),
            new Event("POS", "E-03", 30_000, t0.plusSeconds(4)),
            new Event("POS", "E-01", 10_000, t0.plusSeconds(6))
        );

        ExactDeduper exact = new ExactDeduper();
        TtlDeduper ttl5 = new TtlDeduper(Duration.ofSeconds(5));
        Counts exactCounts = new Counts();
        Counts ttlCounts = new Counts();

        List<Event> exactAccepted = new ArrayList<>();
        for (Event event : events) {
            Decision exactDecision = exact.classify(event);
            Decision ttlDecision = ttl5.classify(event);

            exactCounts.add(exactDecision, event);
            ttlCounts.add(ttlDecision, event);
            if (exactDecision == Decision.NEW) {
                exactAccepted.add(event);
            }
        }

        // Su dung Stream API chi tren su kien unique duoc exact chap nhan.
        Map<String, Long> revenueBySource = exactAccepted.stream()
            .collect(Collectors.toMap(
                Event::source,
                Event::amountVnd,
                Math::addExact,
                TreeMap::new
            ));

        if (exactCounts.totalDecisions() != events.size()
            || ttlCounts.totalDecisions() != events.size()
            || exactCounts.accepted != 3
            || exactCounts.duplicates != 2
            || exactCounts.conflicts != 1
            || exactCounts.totalVnd != 60_000
            || ttlCounts.accepted != 4
            || ttlCounts.duplicates != 1
            || ttlCounts.conflicts != 1
            || ttlCounts.totalVnd != 70_000
            || exact.stateKeys() != 3
            || ttl5.stateKeys() != 2
            || !Long.valueOf(60_000).equals(
                revenueBySource.get("POS"))) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "exact accepted=%d duplicate=%d conflict=%d"
                + " totalVnd=%d stateKeys=%d%n",
            exactCounts.accepted, exactCounts.duplicates,
            exactCounts.conflicts, exactCounts.totalVnd,
            exact.stateKeys());
        System.out.printf(Locale.ROOT,
            "ttl5s accepted=%d duplicate=%d conflict=%d"
                + " totalVnd=%d stateKeys=%d%n",
            ttlCounts.accepted, ttlCounts.duplicates,
            ttlCounts.conflicts, ttlCounts.totalVnd,
            ttl5.stateKeys());
        System.out.println("revenueBySource=" + revenueBySource);
    }
}
~~~

Chạy:

~~~bash
javac DedupMemoryTradeoffDemo.java
java DedupMemoryTradeoffDemo
~~~

Đầu ra dự kiến:

~~~text
exact accepted=3 duplicate=2 conflict=1 totalVnd=60000 stateKeys=3
ttl5s accepted=4 duplicate=1 conflict=1 totalVnd=70000 stateKeys=2
revenueBySource={POS=60000}
~~~

### 7.3. Giải thích hành vi và giới hạn

**Với `ExactDeduper`:**

- E-01 lần đầu được nhận như `NEW`; lần hai và lần ba là `DUPLICATE`.
- E-02 lần đầu là `NEW`, lần có số tiền khác là `CONFLICT`.
- E-03 là `NEW`.
- Trong batch có **3 ID duy nhất đã chấp nhận**, tổng **60.000 VND**.

**Với `TtlDeduper`:**

- E-01 lần đầu có `firstSeenAt=10:00:00`, hết hạn khi thời gian quan sát **đạt 10:00:05**.
- E-01 nhận ở 10:00:02 còn nằm trong state, nên là `DUPLICATE`.
- Khi sự kiện 10:00:06 đến, state cũ E-01 và E-02 đã hết TTL nên bị xóa.
- E-01 lúc 10:00:06 được nhận lại như `NEW`; tổng minh họa thành **70.000 VND**.

**Cẩn trọng về cấu trúc `LinkedHashMap`:** ví dụ sử dụng **insertion order** và dòng dữ liệu `receivedAt` không giảm. Vì không làm mới TTL khi replay, các entry được thêm vào theo thời gian tăng, nên vòng lặp có thể dừng ở entry đầu tiên chưa hết hạn. Nếu xử lý event time đến sai thứ tự, dùng access-order hoặc đổi chính sách TTL, giả định này không còn đúng và cần cơ chế hết hạn khác, chẳng hạn priority queue/ordered state store.

**Giới hạn kỹ thuật:** chương trình minh họa thuật toán trong một batch, chưa cung cấp trạng thái bền vững, giao dịch với sink, quarantine thực tế, rollback, xử lý nhiều worker, kiểm soát đồng hồ thực và memory benchmark. Việc tính 70.000 VND cho TTL là **cảnh báo mất bảo đảm dedup ngoài hạn**, không phải kết quả được phép công bố ở nghiệp vụ yêu cầu chính xác.

## 8. Từ thuật toán trong bộ nhớ đến state bền vững

Khử trùng lặp ở RAM có thể đúng trong một tiến trình đang sống nhưng vẫn sai khi khởi động lại:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    participant S as Sink
    P->>C: E-01
    C->>S: Ghi 10.000 VND
    S-->>C: Đã ghi thành công
    Note over C: Crash trước checkpoint/ack
    P->>C: Phát lại E-01
    Note over C: State RAM đã mất
    C->>S: Có thể ghi 10.000 VND lần nữa
~~~

Một hệ thống đáng tin cậy cần phối hợp **trạng thái dedup, tiến độ đọc và sink**. Các chiến lược:

| Chiến lược | Ý tưởng | Điều phải bảo đảm |
| --- | --- | --- |
| **Checkpoint state** | Lưu key đã thấy cùng tiến độ nguồn | Replay sau restart không vượt khỏi vùng state khôi phục |
| **Sink idempotent / unique key** | Ghi theo khóa duy nhất, không cộng lặp | Giao dịch/ghi có điều kiện là nguyên tử trước race |
| **Versioned update** | Mỗi entity lưu version cuối | Không áp dụng bản cũ khi version thấp hơn |
| **Dedup state trên DB/kv store** | Tra cứu khóa từ kho bền vững | Retention, consistency, latency, capacity và transaction |
| **Event log + tái tính** | Rebuild aggregate từ nguồn chuẩn và chính sách dedup | Nguồn đủ lịch sử, phiên bản rule rõ và không bỏ dữ liệu |

**Không đồng nhất “state đã checkpoint” với “sink chắc chắn ghi đúng một lần”.** Cần xét thứ tự checkpoint, commit nguồn và commit kết quả. Nếu một tác động đã ghi vào sink nhưng checkpoint chưa ghi, replay vẫn có thể xảy ra; lúc đó sink phải chống trùng hoặc hệ thống phải có giao dịch phù hợp.

### 8.1. Khóa nguồn và điều kiện ghi nguyên tử

Giả sử hai worker cùng nhận `E-01`:

~~~text
Worker A: tra cứu key -> chưa thấy
Worker B: tra cứu key -> chưa thấy
Worker A: ghi doanh thu +10.000
Worker B: ghi doanh thu +10.000
~~~

Chỉ **đọc rồi ghi** không đủ bảo đảm nếu thao tác không nguyên tử. Cần cơ chế như:

- Thêm khóa idempotency bằng thao tác `insert-if-absent` có ràng buộc duy nhất.
- Ghi trạng thái đã áp dụng và tác động tài chính **trong một transaction** khi hệ thống hỗ trợ.
- Hoặc dùng consumer theo khóa + state/checkpoint + sink có cơ chế đảm bảo tương ứng.

Việc lưu khóa ở cache có TTL vẫn có thể phục vụ đường nhanh, nhưng **nguồn sự thật cuối** về một giao dịch đã ghi nên có chính sách bền vững rõ ràng.

### 8.2. Khóa nào cần trạng thái lâu dài?

Không phải lúc nào cũng cần nhớ **mọi event ID**. Nếu cập nhật trạng thái nghiệp vụ có **version tăng liên tục theo entity**, có thể lưu `lastAppliedVersion` để từ chối version thấp hơn. Tuy nhiên:

- Điều kiện này chỉ đúng nếu nguồn có **hợp đồng version đáng tin**, quy tắc xử lý gap và không cần phát hiện xung đột phiên bản cũ riêng biệt.
- Một phép cộng thuần túy của các sự kiện độc lập không thể suy ra tất cả ID đã xử lý chỉ từ một version toàn hệ thống nếu nguồn có nhiều nhánh.
- Nếu cần tái lập lịch sử hoặc sửa giao dịch, có thể vẫn cần giữ log và khóa chi tiết.

Chọn cách rút gọn trạng thái phải dựa vào **bất biến nghiệp vụ**, không chỉ mục tiêu tiết kiệm RAM.

## 9. Batch, streaming và phân tán: các lựa chọn khác nhau

### 9.1. Batch hữu hạn

Với một batch đã cố định:

1. Xác nhận định dạng, schema và khóa dedup.
2. Chuẩn hóa/validate trước khi so sánh khóa nghiệp vụ.
3. Chọn phạm vi: chỉ trong batch, trong ngày hay trên toàn bộ lịch sử.
4. Dùng `Set/Map` trong RAM khi kích thước cho phép; nếu không, cân nhắc sort/external merge, DB hoặc lưu state trên đĩa.
5. Tách bản ghi `NEW`, `DUPLICATE`, `CONFLICT`, `INVALID`; giữ chỉ số đối soát.
6. Chỉ join và aggregate trên sự kiện đã chấp nhận.

**Đánh đổi thời gian:** sort dữ liệu có thể tốn \(O(N\log N)\) thời gian nhưng hỗ trợ xử lý theo lô với bộ nhớ có giới hạn nếu dùng external sort; hash lookup thường gần \(O(1)\) trung bình nhưng cần bảng trạng thái đủ lớn và có thể gây áp lực GC.

Nếu mỗi batch có Set riêng, **không được tuyên bố chống trùng xuyên batch**. Để có bảo đảm đó cần một kho khóa chung hoặc một quy trình đối soát lịch sử.

### 9.2. Streaming vô hạn

Trong streaming, không thể giữ mọi khóa của nguồn vô hạn trong heap mãi mãi. Cần thiết kế:

| Quyết định | Câu hỏi cần trả lời |
| --- | --- |
| **Retention/TTL** | Giữ khóa bao lâu, dựa vào thời gian nào? |
| **Replay horizon** | Producer/consumer có thể phát lại dữ liệu cũ nhất bao lâu? |
| **Windowing** | Khóa dedup nằm theo event-time window hay toàn luồng? |
| **Late events** | Bản ghi rất muộn được chấp nhận, cách ly hay tái tính? |
| **Key skew** | Có khóa nóng làm state một worker hoặc partition phình to? |
| **State backend** | RAM, local disk, DB hay phân tầng? |
| **Checkpoint** | Khôi phục state và source offset nhất quán ra sao? |
| **Backpressure** | Khi state store chậm hoặc checkpoint lớn, nguồn có bị điều tiết? |
| **Sink** | Đầu ra ngăn ghi trùng vượt TTL và qua restart bằng gì? |

Không nên nhầm **TTL hết hạn** với **nghiệp vụ chấp nhận ghi sự kiện lần nữa**. TTL chỉ quy định khả năng ghi nhớ ở một tầng; quyền áp dụng tác động vào hệ thống kết quả có thể được kiểm soát bởi lớp bền vững hơn.

### 9.3. Xử lý phân tán

Ở hệ thống nhiều worker, trạng thái còn phải nhất quán theo **phân vùng và khóa**:

- Cùng khóa nghiệp vụ phải được định tuyến tới vùng trạng thái phù hợp hoặc truy vấn một kho chung có giao dịch.
- Nếu thay đổi số partition, cần chuyển/migrate state an toàn; mất state có thể làm replay thành `NEW`.
- Không được suy từ `HashSet` cục bộ ở mỗi worker thành khử trùng lặp toàn hệ thống.
- Khi làm fan-in kết quả tổng hợp, cần phân biệt **sự kiện duy nhất** với **lần nhận**, không cộng trùng qua các nhánh.
- Dữ liệu nóng hoặc retry dồn dập có thể làm tăng CPU/heap, I/O checkpoint, network và độ trễ.
- Nếu dùng Bloom filter phân tán, phải định nghĩa cơ chế đồng bộ hoặc phạm vi lọc theo partition; bộ lọc cục bộ không tự biết khóa trên partition khác.

### 9.4. Mối quan hệ với trạng thái, window và độ mới dữ liệu

Một event-time window **[10:00, 10:05)** có thể được tính rồi phát kết quả tạm. Nếu sự kiện 10:04 đến lúc 10:08, nó vẫn có thể thuộc cửa sổ 10:00–10:05. Pipeline cần:

1. Phân sự kiện vào window theo event time được xác minh.
2. Áp dụng chính sách watermark và allowed lateness.
3. Dedup theo khóa trong đúng phạm vi, kể cả khi cửa sổ được cập nhật lại.
4. Khi đóng state, công bố rõ liệu replay/late event sau đó bị bỏ, cách ly hay đẩy vào backfill.

Sự kiện đến muộn **không mặc nhiên là duplicate**. Một `eventId` mới với event time cũ là **sự kiện hợp lệ đến muộn**, trừ khi vi phạm chính sách cửa sổ. Một sự kiện cùng ID đã thấy là câu chuyện dedup khác; hai quy tắc phải được áp dụng độc lập.

## 10. Cách chọn giải pháp theo yêu cầu nghiệp vụ

| Mục tiêu | Giải pháp phù hợp để cân nhắc | Điều kiện kèm theo |
| --- | --- | --- |
| Phân tích một file nhỏ | `HashSet`/`HashMap` trong RAM | Chỉ cam kết trong file hoặc batch |
| Tổng hợp lô lớn, RAM giới hạn | External sort hoặc state store trên đĩa | Kế hoạch I/O và khả năng khôi phục |
| Loại replay ngắn hạn để giảm tải | Dedup TTL | Phạm vi TTL rõ; sink vẫn chống tác động trùng nếu cần |
| Dashboard streaming có dữ liệu muộn | Dedup theo window + state TTL | Event time, watermark, allowed lateness, revision |
| Giao dịch tài chính không được nhân đôi | Khóa idempotency/transaction bền vững | Kết hợp với trạng thái xử lý và đối soát |
| Giảm số lượt tra cứu DB | Bloom filter làm prefilter | “Có thể có” phải được xác minh chính xác |
| Cập nhật state có sequence theo entity | `lastAppliedVersion` + quy tắc gap/version | Nguồn cam kết version và xử lý conflict đúng |
| Hệ thống rất lớn nhiều worker | State backend phân vùng + checkpoint | State migration, key routing, sink idempotency |

**Không lấy số byte tiết kiệm được làm tiêu chí duy nhất.** Cần đánh đổi đồng thời:

- **Tính đúng đắn:** có chấp nhận replay lọt qua, false positive hoặc conflict không?
- **Độ trễ:** truy vấn DB và checkpoint có tăng thời gian hoàn tất không?
- **Thông lượng:** mỗi giây cần kiểm tra bao nhiêu khóa?
- **Tài nguyên:** RAM, GC, disk, I/O, network, metadata, state compaction.
- **Vận hành:** restart, backfill, chuyển partition, làm sạch trạng thái, xử lý sự cố.

## 11. Đối soát và kiểm thử khi thay đổi phạm vi dedup

### 11.1. Phân loại bản ghi một cách nhất quán

Với một lần chạy có đầu vào đã validate và một cách phân loại `NEW/DUPLICATE/CONFLICT` đầy đủ:

\[
N_{\text{validInput}} =
N_{\text{new}} +
N_{\text{duplicate}} +
N_{\text{conflict}}
\]

Nếu có lỗi schema/kiểu dữ liệu, mở rộng thành:

\[
N_{\text{input}} =
N_{\text{invalid}} +
N_{\text{new}} +
N_{\text{duplicate}} +
N_{\text{conflict}} +
N_{\text{pending}}
\]

Trong đó các nhóm phải **không chồng lấn**, và số liệu cần cùng phạm vi thời gian/snapshot. `NEW` ở tầng TTL **không đồng nghĩa** là sự kiện nghiệp vụ chưa từng được ghi vào sink.

### 11.2. Bộ tình huống kiểm thử

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Một khóa mới | Được phân loại `NEW` trong phạm vi dedup |
| Replay nguyên vẹn trước TTL | `DUPLICATE`, không cập nhật tiền lần hai |
| Replay tại đúng thời điểm TTL hết hạn | Hành vi theo biên `>= TTL` đã ghi trong hợp đồng |
| Replay sau TTL | Có thể `NEW` ở bộ TTL; sink vẫn phải an toàn nếu nghiệp vụ yêu cầu |
| Cùng khóa, payload khác khi còn state | `CONFLICT`, không âm thầm chọn |
| Cùng khóa, payload khác sau khi hết state | Cần lớp kiểm tra lịch sử nếu hợp đồng đòi nhận diện |
| ID giống ở hai nguồn độc lập | Không loại nhầm nếu khóa có namespace |
| Đổi thứ tự nhận trong batch | Kết quả đúng theo quy tắc conflict và đơn vị chọn |
| Tạo spike tăng số khóa mới | Không vượt ngân sách heap/state store không kiểm soát |
| Khởi động lại sau checkpoint | Replay không gây tác động trùng ở sink |
| Hai worker nhận cùng khóa đồng thời | Chỉ một tác động nghiệp vụ được commit |
| Thay partition/scale worker | Không mất state khiến khóa cũ thành mới trái hợp đồng |
| Late event ngoài cửa sổ | Tuân thủ chính sách window/backfill |
| Bloom filter báo “có thể có” cho khóa mới | Kiểm tra chính xác, không bỏ sót nghiệp vụ |
| Tổng tiền hoặc số đếm overflow | Không công bố kết quả sai âm thầm |

### 11.3. Chỉ số nên đo

| Chỉ số | Ý nghĩa |
| --- | --- |
| `unique_keys_retained` | Số khóa còn trong state, cơ sở ước lượng bộ nhớ |
| `state_memory_bytes`, `state_disk_bytes` | Chi phí thực tế của backend |
| `state_eviction_count`, `expired_key_count` | Mức độ state bị loại do TTL/retention |
| `duplicate_count`, `conflict_count` | Replay thường và xung đột dữ liệu |
| `late_duplicate_after_ttl_count` | Nếu có lớp đối soát chính xác, biết bao nhiêu replay vượt TTL |
| `dedup_lookup_latency_p95/p99` | Chi phí tra cứu ảnh hưởng độ trễ |
| `input_rate`, `new_key_rate`, `consumer_lag` | Tải và khả năng theo kịp nguồn |
| `checkpoint_duration`, `recovery_time` | Chi phí lưu/khôi phục trạng thái |
| `bloom_positive_rate`, `bloom_false_positive_rate` | Theo dõi hiệu quả bộ lọc nếu có xác minh từ kho chính xác |
| `sink_idempotency_conflict_count` | Số lần ghi lặp/xung đột được sink ngăn |
| `reconciliation_mismatch_count` | Phát hiện bản ghi không có trạng thái hoặc tổng bị lệch |

Không thể đo **tỷ lệ false positive thật** của Bloom filter chỉ từ kết quả “possibly present”; cần đối chiếu với một **nguồn quyết định chính xác** trên cùng tập kiểm tra.

## 12. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Dùng `distinct()` là đã có exactly-once.” | `distinct()` chỉ là phép toán trong phạm vi stream/state của nó; sink và recovery là chuyện khác. |
| “Set càng lớn thì càng chính xác mọi trường hợp.” | Chỉ chính xác theo khóa và phạm vi còn nhớ; khóa sai vẫn tạo kết quả sai. |
| “TTL 5 phút nghĩa là không có replay sau 5 phút.” | TTL là thời gian **ta giữ khóa**, không phải cam kết từ nguồn. |
| “Replay sau TTL vẫn luôn bị phát hiện.” | Không nếu không có lớp trạng thái/lịch sử khác. |
| “Bloom báo có nghĩa khóa chắc chắn tồn tại.” | Có thể false positive; phải kiểm tra chính xác khi không được phép bỏ sót. |
| “Bloom filter cho phép xóa khóa bằng cách tắt bit.” | Bộ lọc chuẩn chia sẻ bit, tắt tùy tiện có thể gây false negative. |
| “100.000 event/giây nghĩa là 100.000 khóa mới/giây.” | Có thể rất nhiều replay; phải đo tốc độ **khóa duy nhất**. |
| “Đã checkpoint dedup state thì sink không bao giờ cộng hai lần.” | Cần phối hợp checkpoint, offset, giao dịch/ghi idempotent ở sink. |
| “Mỗi worker có HashSet riêng là dedup toàn cục.” | Cùng khóa ở hai worker có thể được chấp nhận hai lần. |
| “Cùng `eventId` luôn là duplicate bình thường.” | Cần so payload và phát hiện conflict/version theo hợp đồng. |
| “Sự kiện đến muộn là trùng.” | Late arrival và duplicate là hai khía cạnh khác nhau. |
| “Giảm RAM luôn tăng thông lượng.” | State store ngoài RAM có thể thêm I/O, network, contention và độ trễ. |

## 13. Tự kiểm tra

### Câu hỏi

1. Vì sao một `HashSet` giữ mọi `eventId` có thể tăng bộ nhớ liên tục trong streaming vô hạn?
2. Nguồn có 20.000 **khóa mới/giây**, TTL 120 giây. Ước lượng số khóa trong state ổn định là bao nhiêu?
3. Cùng `eventId=E-01` được nhận lúc 10:00:00, replay lúc 10:00:02 và 10:00:06; TTL cố định từ lần đầu là 5 giây. Bộ TTL sẽ phân loại lần nhận cuối ra sao?
4. Nếu muốn chống tính tiền hai lần ngay cả khi replay sau 30 ngày, bộ `HashMap` với TTL 10 phút có đủ không? Cần thêm điều gì?
5. Bloom filter báo một khóa **có thể đã xuất hiện**. Có được phép tự bỏ qua giao dịch mới ở hệ thống kế toán không?
6. Dữ liệu chỉ có 1 triệu khóa, false positive mục tiêu 1%. Bloom filter lý thuyết cần xấp xỉ bao nhiêu bit? Tại sao con số đó không phải toàn bộ RAM tiêu thụ?
7. Một nguồn có `eventId=E-02` giá 20.000 VND, sau đó cùng ID nhưng giá 25.000 VND. Đây là replay bình thường hay tình huống khác?
8. Hai worker nhận đồng thời cùng `eventId`. Vì sao thao tác `containsKey()` rồi `put()` ở cache riêng của từng worker không bảo đảm đúng một lần?
9. Nếu một pipeline có khả năng replay từ checkpoint cách hiện tại một giờ, cần đặt những câu hỏi gì trước khi chọn TTL 10 phút?
10. Tại sao `Stream.distinct()` dựa trên `record(eventId, receivedAt, amount)` có thể không loại được replay cùng sự kiện?
11. Trong ví dụ Java, tại sao `ExactDeduper` tổng hợp 60.000 VND nhưng `TtlDeduper` tổng hợp 70.000 VND?
12. Với 6 lần nhận và các trạng thái `NEW=3`, `DUPLICATE=2`, `CONFLICT=1`, bất biến đối soát là gì?
13. Nếu chỉ lưu `lastAppliedVersion` thay cho mọi ID, điều kiện nghiệp vụ và dữ liệu nguồn nào phải được xác nhận?

### Đáp án gợi ý

1. Vì mỗi **khóa mới** cần được ghi nhớ và không có chính sách loại bỏ; số khóa duy nhất tăng theo thời gian.
2. \(20000\times120=2400000\), tức khoảng **2,4 triệu khóa**, chưa tính metadata và sai lệch tải.
3. Lần đầu `NEW`, lần giây thứ 2 `DUPLICATE`, lần giây thứ 6 có thể **`NEW`** vì khóa gốc đã hết TTL.
4. **Không.** Cần lớp idempotency/unique key bền vững ở sink, lưu lịch sử đủ dài hoặc cơ chế nghiệp vụ có bảo đảm tương đương.
5. **Không**, nếu yêu cầu không bỏ sót sự kiện; phải xác minh ở lớp chính xác trước quyết định.
6. Khoảng **9,6 triệu bit**, tương đương khoảng 1,2 MB bit array; thực tế còn bộ đệm, metadata, hash và backend.
7. Là **xung đột hoặc bản sửa** cần hợp đồng version/correction; không được tự phân loại thành replay giống hệt.
8. Vì hai worker có thể đồng thời thấy “chưa có” rồi đều ghi; cần khóa duy nhất hoặc ghi có điều kiện nguyên tử và phối hợp với sink.
9. Xác định horizon replay thực tế, khôi phục state/checkpoint, khả năng lớp sink chống trùng, chính sách đối với replay vượt TTL và độ trễ/bộ nhớ cho phép.
10. Vì `receivedAt` khác làm record không bằng nhau dù `eventId` và payload nghiệp vụ giống nhau.
11. E-01 ở giây thứ 6 vẫn là duplicate đối với bộ nhớ cả batch, nhưng **bị xem là mới** sau TTL 5 giây, khiến 10.000 VND được cộng thêm.
12. **6 = 3 + 2 + 1**, với điều kiện mỗi lần nhận chỉ được gán đúng một trạng thái.
13. Cần nguồn cấp version đáng tin theo từng entity, quy tắc xử lý thứ tự/gap và cách phát hiện hoặc giải quyết conflict khi version cũ xuất hiện.

## Ghi nhớ

- **Dedup là bài toán về khóa, thời gian ghi nhớ và trạng thái**; trước khi chọn cấu trúc phải xác định đơn vị, namespace, phạm vi và hành vi với xung đột.
- **Giữ state càng lâu càng phát hiện replay xa hơn**, nhưng tốn bộ nhớ, đĩa, checkpoint và chi phí vận hành. TTL giảm chi phí bằng cách thu hẹp khả năng nhớ khóa.
- **Trạng thái TTL chỉ bảo đảm dedup trong khoảng còn nhớ**; replay ngoài TTL có thể lọt, nên nghiệp vụ nghiêm ngặt cần lớp idempotency bền vững khác.
- **Bloom filter tiết kiệm bộ nhớ nhưng có false positive**; không nên dùng quyết định “có thể đã thấy” để bỏ giao dịch mà không xác minh khi tính đúng đắn là bắt buộc.
- **Batch, streaming và phân tán** cần thiết kế thêm thứ tự/window, state backend, retention, checkpoint, nguồn replay, backpressure và sink consistency.
- **Đo lường và đối soát** phải bao gồm khóa mới, replay, conflict, state size, eviction, latency và tính đúng của kết quả đầu ra.

Trong **DATA_PROCESSING**, cách khử trùng lặp chỉ thật sự phù hợp khi nó bảo vệ được ngữ nghĩa của các công đoạn **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp**. Hãy ghi rõ **“Ta có thể nhớ một sự kiện trong bao lâu?”**, **“Sau khi quên khóa thì điều gì được phép xảy ra?”** và **“Lớp nào bảo đảm tác động nghiệp vụ không bị nhân đôi?”** trước khi tối ưu bộ nhớ.
