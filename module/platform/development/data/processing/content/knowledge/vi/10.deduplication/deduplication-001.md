# Định nghĩa hai bản ghi trùng theo dữ liệu hoặc theo nghiệp vụ

> **Khử trùng lặp · DATA_PROCESSING** — “Hai bản ghi trùng nhau” là một phát biểu **chưa đủ rõ** để thiết kế pipeline. Trùng **dữ liệu thô**, trùng **dữ liệu sau chuẩn hóa**, trùng **thông điệp được gửi lại** và trùng **thực thể nghiệp vụ** là các quan hệ khác nhau. Xác định sai loại trùng có thể làm doanh thu bị cộng hai lần, bỏ mất giao dịch hợp lệ hoặc chọn nhầm phiên bản của đơn hàng. Bài học này xây dựng hợp đồng khử trùng phù hợp với Java Collections và Stream API, rồi liên hệ đến batch, streaming, xử lý phân tán, state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trùng nguyên văn**, **trùng theo giá trị đã chuẩn hóa**, **trùng theo khóa nghiệp vụ**, **trùng thông điệp** và **bản cập nhật hợp lệ**.
2. Quy định **miền so sánh**, **khóa định danh**, **phạm vi thời gian/snapshot**, **cách xử lý `null`**, **xung đột** và **chính sách chọn hoặc cách ly**.
3. Hiểu vì sao `distinct()`, `Set`, `Map.putIfAbsent` và `Collectors.toMap` cho kết quả khác nhau khi tiêu chí bằng nhau khác nhau.
4. Xây dựng pipeline Java 17 chuẩn hóa → xác minh → chống lặp sự kiện → chống lặp phiên bản nghiệp vụ → chọn phiên bản hiện hành → lọc, join và tổng hợp.
5. Đối soát số bản ghi trước/sau từng bước để biết những bản ghi bị loại là **lặp thực sự**, **xung đột**, **cập nhật**, hay **không đạt điều kiện báo cáo**.
6. Thiết kế chính sách idempotency, state và thời gian lưu phù hợp cho batch, streaming và hệ thống xử lý phân tán.

## 2. “Trùng” là một quan hệ phải định nghĩa trên tập dữ liệu

Hãy tưởng tượng dữ liệu từ hệ thống đơn hàng:

| Dòng nguồn | eventId | orderId | version | amount | Ý nghĩa giả định |
|---:|---|---|---:|---:|---|
| 1 | E01 | O01 | 1 | 100000 | Trạng thái đơn ở phiên bản 1 |
| 2 | E01 | O01 | 1 | 100000 | **Phát lại đúng sự kiện E01** |
| 3 | E02 | `" o01 "` | 1 | 100000.00 | Sự kiện ID khác nhưng cùng phiên bản nghiệp vụ sau chuẩn hóa |
| 4 | E03 | O01 | 2 | 120000 | **Phiên bản mới** của đơn O01 |
| 5 | E04 | O02 | 1 | 90000 | Bản ghi đầu của phiên bản O02/v1 |
| 6 | E05 | O02 | 1 | 95000 | **Xung đột**: cùng phiên bản nhưng tiền khác |

Không nên gộp cả sáu dòng theo `orderId`. Làm vậy sẽ bỏ phiên bản `O01/v2` hợp lệ và che giấu việc `O02/v1` có số tiền mâu thuẫn. Đồng thời, chỉ gọi `distinct()` trên toàn bộ đối tượng chưa chắc loại được dòng 3, bởi `eventId` của nó khác dòng 1.

**Quy tắc trùng luôn gắn với câu hỏi nghiệp vụ**:

- Đang muốn đếm **số thông điệp được phát**? Dòng 1 và 2 có thể vẫn cần được ghi nhận là hai lần nhận.
- Đang muốn xử lý mỗi **sự kiện** đúng một lần? Dòng 2 là bản sao theo `eventId`.
- Đang muốn lưu mỗi **phiên bản đơn hàng** một lần? Dòng 3 có thể là bản gửi lặp của `(orderId=O01, version=1)`.
- Đang muốn tính **trạng thái hiện hành của đơn**? `O01/v2` là trạng thái mới nhất; `O01/v1` là lịch sử, không phải dữ liệu cần xóa mù quáng.
- Đang muốn điều tra dữ liệu sai? Dòng 5 và 6 có cùng khóa phiên bản nhưng tiền khác; **không nên gọi chúng là hai bản sao y hệt**.

Nói ngắn gọn: **không có một khái niệm trùng lặp phổ quát cho mọi pipeline**.

## 3. Các mức độ so sánh hai bản ghi

### 3.1. Trùng byte hoặc trùng nguyên văn

Hai payload trùng nguyên văn nếu chúng có cùng dãy byte (khi nói về byte), hoặc cùng chuỗi ký tự đã nhận theo một quy ước so sánh cụ thể. Ví dụ:

```text
A = {"id":"O01","amount":"100000"}
B = {"id":"O01","amount":"100000"}
C = {"amount":"100000","id":"O01"}
```

`A` và `B` giống chuỗi nguyên văn; `C` có cùng cặp khóa–giá trị nhưng thứ tự thuộc tính JSON khác. Vì vậy, **so sánh byte** có thể coi `A != C` dù về mặt dữ liệu JSON object, chúng biểu đạt tương tự trong điều kiện các trường có cùng ý nghĩa.

Trùng byte hữu ích khi kiểm tra truyền lại một payload nguyên dạng, kiểm tra hash của file hoặc so sánh chữ ký. Nhưng nó **không đủ** khi nguồn có khác biệt vô hại về khoảng trắng, thứ tự trường, định dạng số và cách mã hóa.

### 3.2. Trùng toàn bộ thuộc tính đã parse

Sau khi parse thành đối tượng Java, ta có thể so sánh theo các thành phần dữ liệu:

```java
record Payment(String eventId, String orderId,
               BigDecimal amount, String status) {}

Payment a = new Payment("E01", "O01",
    new BigDecimal("100000"), "PAID");
Payment b = new Payment("E01", "O01",
    new BigDecimal("100000"), "PAID");

boolean same = a.equals(b); // true
```

Java `record` tạo `equals/hashCode` dựa trên **toàn bộ thành phần** của record. Điều này tiện dụng, nhưng cần cẩn thận:

- Nếu `eventId` khác, `a.equals(b)` trả `false` dù cùng phiên bản nghiệp vụ.
- `BigDecimal.equals` còn xét `scale`: `100000.0` và `100000.00` không nhất thiết bằng nhau theo `equals`, dù `compareTo` cho biết chúng bằng nhau về số học.
- Nếu record chứa `List`, `Map` hoặc các object mutable, cách so sánh và độ ổn định phụ thuộc cấu trúc phần tử; việc đối tượng bị sửa sau khi đưa vào `HashSet` có thể làm sai khả năng tra cứu.
- Hai bản ghi cùng nội dung nhưng khác `receivedAt` hoặc metadata vận chuyển có thể không `equals`; metadata nào được so sánh phải do hợp đồng quy định.

Tức là “trùng toàn bộ record” vẫn đòi hỏi xác định **record gồm những trường nào và các kiểu so sánh ra sao**.

### 3.3. Trùng sau chuẩn hóa (*canonical equivalence*)

Ta có thể chuẩn hóa các trường được phép, chẳng hạn:

```text
orderId: " o01 "   → "O01"
status:  " paid "  → "PAID"
amount:  "100000.00" → BigDecimal có giá trị số học 100000
```

Sau chuẩn hóa, hai bản ghi khác chuỗi nguồn có thể cùng giá trị nghiệp vụ. Đây có thể là điều mong muốn, nhưng phải công bố chính xác quy tắc:

- ID có phân biệt chữ hoa/thường trong hệ thống nguồn không?
- `trim`/`strip` có làm gộp nhầm các ID khác nhau không?
- Đồng tiền và đơn vị giá trị có thống nhất không? `100 USD` **không trùng giá trị tiền** với `100 VND`.
- Timestamps có được chuyển về `Instant` cùng độ chính xác không?
- `null`, trường vắng mặt, chuỗi rỗng có được coi là giống nhau không?
- Có chấp nhận hai bản ghi `amount` bằng nhau về số học nhưng khác cách viết không?

Hợp đồng chuẩn hóa là **một phần của hợp đồng khử trùng**. Khi đổi thuật toán chuẩn hóa, kết quả trùng lặp có thể thay đổi, vì vậy nên gắn phiên bản cho quy tắc.

### 3.4. Trùng theo khóa nghiệp vụ

Thông thường doanh nghiệp định nghĩa một **business key**:

| Loại dữ liệu | Khóa gợi ý | Phạm vi duy nhất cần công bố |
|---|---|---|
| Thực thể đơn hàng hiện hành | `(sourceSystem, orderId)` | Một trạng thái hiện hành cho mỗi đơn trong nguồn |
| Phiên bản đơn hàng | `(sourceSystem, orderId, version)` | Một payload được chấp nhận cho một phiên bản |
| Thông điệp sự kiện | `(sourceSystem, eventId)` | Một sự kiện logic có thể được giao nhiều lần |
| Dòng sản phẩm | `(orderId, lineId)` | `lineId` có thể chỉ duy nhất trong từng đơn |
| Giao dịch kế toán | `(ledgerId, transactionId)` | Hai bút toán khác ID có thể đều hợp lệ dù cùng số tiền |
| Báo cáo tổng hợp | `(snapshotId, businessDate, region)` | Một nhóm cho mỗi ảnh chụp và khóa báo cáo |

Đây là **ví dụ**, không phải khóa bắt buộc cho mọi sản phẩm. Nếu đơn hàng có thể dùng chung `orderId` giữa hai nguồn, khóa chỉ gồm `orderId` là không đủ; nếu nguồn không có `version`, cần thiết kế cơ chế xác định lần cập nhật riêng.

### 3.5. Gần giống nhau không tự động là bản trùng

Hai tên người, địa chỉ hoặc tiêu đề gần giống nhau có thể thuộc cùng thực thể, nhưng cũng có thể chỉ là **hai thực thể khác nhau**. `Levenshtein distance`, token similarity hoặc thuật toán fuzzy matching cho điểm tương đồng, **không phải bằng chứng xác định** để xóa một bản ghi.

Nếu dùng gần trùng để hợp nhất thực thể (*entity resolution*), cần có ngưỡng, phương án kiểm tra thủ công, xử lý cặp nhập nhằng và lưu nguồn quyết định. Đối với tiền hoặc đơn hàng, việc tự động hợp nhất chỉ vì số tiền/ngày giống nhau đặc biệt nguy hiểm: hai khách hoàn toàn có thể mua cùng sản phẩm với cùng giá.

## 4. Phân biệt gửi lại, bản cập nhật và xung đột

Bộ phân loại có thể dùng hai cấp ID: **`eventId`** cho thông điệp, sau đó **`(orderId,version)`** cho trạng thái nghiệp vụ.

```mermaid
flowchart TB
    R["Bản ghi nhận từ nguồn"] --> N["Parse + chuẩn hóa + validate"]
    N --> E{"eventId đã thấy?"}
    E -->|"Có, cùng nội dung"| ED["Ghi nhận bản gửi lại"]
    E -->|"Có, nội dung khác"| EC["Xung đột eventId: chặn/cách ly"]
    E -->|"Chưa"| B{"Khóa (orderId, version) đã thấy?"}
    B -->|"Chưa"| A["Chấp nhận phiên bản"]
    B -->|"Có, cùng payload nghiệp vụ"| BD["Ghi nhận bản gửi lại theo nghiệp vụ"]
    B -->|"Có, payload khác"| BC["Cách ly phiên bản xung đột"]
    A --> L["Xác định phiên bản hiện hành theo từng đơn"]
    L --> F["Lọc → join → nhóm → tổng hợp"]
```

| Tình huống | So sánh | Hành động minh họa |
|---|---|---|
| Cùng `eventId`, nội dung giống nhau | Trùng sự kiện | Chỉ xử lý nghiệp vụ một lần, tăng bộ đếm giao lại |
| Cùng `eventId`, nội dung khác nhau | ID xung đột | Dừng công bố hoặc cách ly để điều tra |
| `eventId` khác, cùng `(orderId,version)` và cùng nội dung nghiệp vụ | Trùng phiên bản nghiệp vụ | Giữ một phiên bản, ghi nhận bản gửi lặp |
| `eventId` khác, cùng `(orderId,version)` nhưng khác nội dung | Phiên bản xung đột | **Không chọn tùy tiện**; cách ly/giữ để giải quyết |
| Cùng `orderId`, `version` khác và diễn tiến hợp lệ | **Bản cập nhật**, không phải trùng | Giữ lịch sử; chọn trạng thái hiện hành theo version |
| Khác `orderId`, cùng số tiền/ngày/khách | Hai đơn có thể hợp lệ | Không gộp chỉ vì nội dung giống |
| Cùng `orderId`, có bản `PAID` và sau đó `REFUNDED` | Thay đổi nghiệp vụ | Tính trạng thái/ledger theo hợp đồng, không `distinct` mù quáng |

**Quy tắc chọn bản ghi khi xung đột là quyết định nghiệp vụ.** “Bản đầu tiên thắng” dễ viết bằng `putIfAbsent` nhưng phụ thuộc thứ tự đọc; “bản cuối thắng” còn rủi ro hơn nếu sự kiện đến sai thứ tự. “Phiên bản lớn nhất thắng” chỉ đúng khi version có ý nghĩa, đơn điệu và được phát hành đáng tin cậy; **hai payload khác nhau trong cùng một version** vẫn là lỗi cần giải quyết.

## 5. Xác định phạm vi duy nhất trước khi dùng `distinct`

Một khóa được coi là duy nhất trong **phạm vi nào**?

- **Trong một trang dữ liệu:** trùng giữa hai trang có thể không được phát hiện.
- **Trong một lô (`runId`):** phát lại ở lô sau vẫn có thể bị tính lần nữa.
- **Trong một snapshot xác định:** phù hợp với batch báo cáo một thời điểm, nhưng khác với lịch sử đa phiên bản.
- **Trong khoảng thời gian của sự kiện:** cần nêu sự kiện đến muộn bao lâu vẫn được chống trùng.
- **Trong toàn bộ vòng đời thực thể:** yêu cầu lưu khóa lâu dài hoặc một bảng/upsert có ràng buộc.
- **Trong từng partition:** chưa đủ nếu cùng business key có thể xuất hiện ở nhiều partition.

Ví dụ, `Set<String> seenEventIds` tồn tại trong RAM chỉ biết những ID **của lần chạy hiện tại**. Nó không nhận diện được bản gửi lặp sau khi tiến trình khởi động lại nếu state không được khôi phục.

Cũng cần phân biệt **tính duy nhất của khóa** và **giá trị bằng nhau**. Hai bút toán khác `transactionId` có cùng số tiền và cùng ngày chưa chắc trùng. Ngược lại, một event có ID trùng nhưng amount thay đổi cần được báo cáo xung đột, không nên âm thầm gộp.

## 6. Các công cụ Java và giới hạn của chúng

### 6.1. `Stream.distinct()`

`distinct()` loại các phần tử bằng nhau theo `Object.equals`/`hashCode`. Với record bất biến, nó hữu ích để loại **trùng toàn bộ giá trị**:

```java
record Item(String sku, int quantity) {}

List<Item> items = List.of(
    new Item("PEN", 2),
    new Item("PEN", 2),
    new Item("PEN", 3)
);

List<Item> unique = items.stream().distinct().toList();
// [Item("PEN",2), Item("PEN",3)]
```

Nhưng `distinct()` **không hỗ trợ tham số “chỉ so sánh orderId”** và không tự phát hiện xung đột phiên bản. Nếu làm `map(Order::orderId).distinct()`, kết quả chỉ còn **các ID**, mất bản ghi và thông tin về version.

`distinct()` cần lưu những khóa đã thấy trong lúc duyệt; với nguồn rất lớn hoặc nhiều khóa duy nhất, state có thể tốn nhiều bộ nhớ. Trên ordered stream, semantics giữ phần tử đầu tiên theo encounter order; nhưng chính sách “đầu tiên” vẫn phải được đánh giá nếu dữ liệu đến hoặc thứ tự partition thay đổi.

### 6.2. `Set`/`Map` theo khóa

`Set<Key>` cho phép kiểm tra liệu khóa đã xuất hiện; `Map<Key,Record>` vừa lưu khóa vừa giữ bản ghi đại diện. Ví dụ:

```java
record BusinessKey(String orderId, int version) {}

Map<BusinessKey, Order> byVersion = new HashMap<>();
Order previous = byVersion.putIfAbsent(
    new BusinessKey(order.orderId(), order.version()),
    order
);

if (previous != null) {
    // Chưa đủ thông tin để bỏ qua:
    // so sánh payload; nếu khác phải xử lý xung đột.
}
```

**Đừng nhầm** `putIfAbsent` với “chống trùng đúng nghiệp vụ”. Nó chỉ thực hiện một thao tác trên map; quy tắc chọn bản nào, xử lý bản cập nhật và cảnh báo xung đột đều do bạn thiết kế.

### 6.3. `Collectors.toMap` và merge function

`Collectors.toMap(keyMapper, valueMapper)` sẽ lỗi khi gặp **khóa trùng** nếu không cung cấp quy tắc hợp nhất. Đây có thể là biện pháp hữu ích để phát hiện dữ liệu nguồn không thỏa kỳ vọng về tính duy nhất. Nếu dùng merge:

```java
Map<String, Order> byOrder = orders.stream().collect(
    Collectors.toMap(
        Order::orderId,
        Function.identity(),
        (first, next) -> first
    )
);
```

Thì chính sách đang là **giữ bản gặp đầu tiên**. Với parallel stream, nguồn không có thứ tự hoặc dữ liệu thay đổi, điều này dễ không phù hợp cho nghiệp vụ. Ngoài ra, nó **không báo** khi hai bản cùng khóa nhưng tiền khác nhau.

Nếu cần chính sách xác định như `max(version)`, phải bảo đảm quy tắc hợp nhất có tính kết hợp, xử lý trường hợp hòa và không làm mất bản ghi xung đột. Với yêu cầu kiểm toán, cách ly và thống kê các key có xung đột thường rõ ràng hơn việc âm thầm chọn một giá trị.

### 6.4. Một hàm kiểm tra không nên có tác dụng phụ

Đừng biến `filter` thành nơi gọi API hoặc cập nhật database để hỏi “đã thấy ID này chưa” trên mỗi bản ghi. Thao tác I/O trên mỗi phần tử làm pipeline chậm, khó retry và dễ không nhất quán.

Một thiết kế dễ kiểm thử hơn là:

1. Adapter đọc dữ liệu và snapshot khóa tham chiếu cần thiết.
2. Hàm chuẩn hóa/kiểm tra tạo giá trị có kiểu và mã lỗi.
3. Bộ khử trùng áp dụng khóa và chính sách xung đột tường minh.
4. Sau đó mới lọc, join và tổng hợp.
5. Adapter ghi kết quả cùng trạng thái idempotent và số liệu đối soát.

Trong streaming, bộ xử lý có thể cần truy cập state store do engine quản lý thay vì tạo toàn bộ `Map` trong RAM, nhưng logic so sánh và xung đột vẫn có thể viết thành các hàm kiểm thử độc lập.

## 7. Ví dụ Java 17: chống trùng theo hai cấp mà không nuốt xung đột

Ví dụ này xây dựng báo cáo **doanh thu hiện hành của các đơn ở trạng thái `PAID` theo khu vực**. Có hai loại trùng được nhận diện riêng:

1. **Trùng event**: cùng `eventId` và cùng nội dung chuẩn hóa.
2. **Trùng business version**: khác `eventId` nhưng cùng `(orderId, version)` và nội dung nghiệp vụ tương đương.

Nếu hai bản cùng `(orderId,version)` nhưng nội dung khác nhau, ví dụ chọn **cách ly toàn bộ phiên bản xung đột**, không giữ bản nào để cộng doanh thu. Lưu ý: trong mô hình tài chính thật, việc cách ly một phiên bản có thể cần **chặn công bố báo cáo chính thức** cho đến khi được giải quyết, thay vì công bố kết quả thiếu; trong bài này ta hiển thị kết quả còn lại **chỉ để kiểm chứng đường đi dữ liệu**.

### 7.1. Dữ liệu mẫu và hợp đồng

Nguồn có **9 lần nhận**:

| Dòng | eventId | orderId | version | customerId | status | amount (VND) | Dự kiến |
|---:|---|---|---:|---|---|---:|---|
| 1 | E01 | O01 | 1 | C01 | PAID | 100000 | Phiên bản hợp lệ |
| 2 | E01 | O01 | 1 | C01 | PAID | 100000 | Giao lại `E01` |
| 3 | E02 | `" o01 "` | 1 | C01 | PAID | 100000.00 | Trùng nghiệp vụ phiên bản 1 sau chuẩn hóa |
| 4 | E03 | O01 | 2 | C01 | PAID | 120000 | **Bản cập nhật hợp lệ** |
| 5 | E04 | O02 | 1 | C02 | PAID | 90000 | Cùng version với dòng 6 |
| 6 | E05 | O02 | 1 | C02 | PAID | 95000 | **Xung đột**, cách ly cả hai dòng 5/6 |
| 7 | E06 | O03 | 1 | C01 | CANCELLED | 50000 | Hợp lệ nhưng không tính doanh thu |
| 8 | E07 | O04 | 1 | C99 | PAID | 70000 | Thiếu thông tin khu vực khi join |
| 9 | E08 | O05 | 1 | C02 | PAID | 80000 | Hợp lệ |

Bảng tham chiếu khách hàng: `C01 → Bắc`, `C02 → Nam`; không có `C99`. Quy tắc:

- `eventId` duy nhất trong một nguồn; cùng ID với payload khác phải báo lỗi nghiêm trọng.
- Chuẩn hóa ID/status bằng `strip()` và `Locale.ROOT`; so sánh amount theo **giá trị số học**, không theo cách viết thập phân.
- Một phiên bản nghiệp vụ là `(orderId,version)`; trong ví dụ chỉ có **một nguồn**, nên không cần thêm `sourceSystem` vào khóa.
- Phiên bản hiện hành là version lớn nhất **trong các phiên bản hợp lệ, không xung đột**. Nếu nghiệp vụ bắt buộc không có xung đột nào trước khi công bố, báo cáo phải chặn ở ranh giới xuất.
- Chỉ tính đơn hiện hành `PAID`; inner join theo khách hàng có khóa duy nhất; đơn không khớp được ghi nhận riêng.
- Không có sự kiện hoàn tiền hoặc trạng thái đa bước phức tạp; `version` đại diện trạng thái đầy đủ của mỗi đơn, không phải bút toán tăng giảm.

### 7.2. Chương trình Java 17

```java
import java.math.BigDecimal;
import java.util.*;
import java.util.stream.Collectors;

public class DeduplicationDemo {
    record RawEvent(
        String eventId, String orderId, int version,
        String customerId, String status, BigDecimal amount
    ) {}

    record Event(
        String eventId, String orderId, int version,
        String customerId, String status, BigDecimal amount
    ) {}

    record BusinessKey(String orderId, int version) {}
    record Sale(String region, BigDecimal amount) {}
    record Totals(long count, BigDecimal revenue) {}

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    // Demo: bản ghi sai hợp đồng là lỗi đầu vào.
    static Event validateAndNormalize(RawEvent raw) {
        Objects.requireNonNull(raw, "raw");
        String eventId = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.status());

        if (eventId == null || eventId.isBlank()
                || orderId == null || orderId.isBlank()
                || customerId == null || customerId.isBlank()
                || raw.version() < 1
                || !("PAID".equals(status) || "CANCELLED".equals(status))
                || raw.amount() == null
                || raw.amount().signum() <= 0) {
            throw new IllegalArgumentException("INVALID_EVENT");
        }

        // Gộp cách viết 100000 và 100000.00 về cùng biểu diễn số học.
        return new Event(
            eventId, orderId, raw.version(), customerId,
            status, raw.amount().stripTrailingZeros());
    }

    static BusinessKey keyOf(Event event) {
        return new BusinessKey(event.orderId(), event.version());
    }

    static boolean sameBusinessPayload(Event a, Event b) {
        return a.orderId().equals(b.orderId())
            && a.version() == b.version()
            && a.customerId().equals(b.customerId())
            && a.status().equals(b.status())
            && a.amount().compareTo(b.amount()) == 0;
    }

    static RawEvent row(
        String eventId, String orderId, int version,
        String customerId, String status, String amount
    ) {
        return new RawEvent(
            eventId, orderId, version, customerId,
            status, new BigDecimal(amount));
    }

    public static void main(String[] args) {
        List<RawEvent> raw = List.of(
            row("E01", "O01", 1, "C01", "PAID", "100000"),
            row("E01", "O01", 1, "C01", "PAID", "100000"),
            row("E02", " o01 ", 1, "C01", " paid ", "100000.00"),
            row("E03", "O01", 2, "C01", "PAID", "120000"),
            row("E04", "O02", 1, "C02", "PAID", "90000"),
            row("E05", "O02", 1, "C02", "PAID", "95000"),
            row("E06", "O03", 1, "C01", "CANCELLED", "50000"),
            row("E07", "O04", 1, "C99", "PAID", "70000"),
            row("E08", "O05", 1, "C02", "PAID", "80000")
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );

        // Cấp 1: trùng theo eventId.
        Map<String, Event> byEvent = new LinkedHashMap<>();
        int eventDuplicates = 0;
        for (RawEvent input : raw) {
            Event event = validateAndNormalize(input);
            Event previous = byEvent.putIfAbsent(event.eventId(), event);
            if (previous == null) continue;
            if (!previous.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID: " + event.eventId());
            }
            eventDuplicates++;
        }

        // Cấp 2: trùng theo khóa phiên bản nghiệp vụ.
        // Khi hai payload cùng phiên bản xung đột, loại cả hai.
        Map<BusinessKey, Event> byVersion = new LinkedHashMap<>();
        Set<BusinessKey> conflictingKeys = new LinkedHashSet<>();
        int businessDuplicates = 0;

        for (Event event : byEvent.values()) {
            BusinessKey key = keyOf(event);
            if (conflictingKeys.contains(key)) continue;

            Event previous = byVersion.putIfAbsent(key, event);
            if (previous == null) continue;

            if (sameBusinessPayload(previous, event)) {
                businessDuplicates++;
            } else {
                conflictingKeys.add(key);
                byVersion.remove(key);
            }
        }

        // Chọn version cao nhất trong các phiên bản còn hợp lệ.
        Map<String, Event> currentByOrder = new HashMap<>();
        for (Event event : byVersion.values()) {
            currentByOrder.merge(
                event.orderId(), event,
                (old, candidate) -> candidate.version() > old.version()
                    ? candidate : old
            );
        }

        List<Event> paid = currentByOrder.values().stream()
            .filter(e -> "PAID".equals(e.status()))
            .toList();

        List<Event> unmatched = paid.stream()
            .filter(e -> !regionByCustomer.containsKey(e.customerId()))
            .toList();

        List<Sale> matched = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    regionByCustomer.get(e.customerId()))
                .map(region -> new Sale(region, e.amount()))
                .stream())
            .toList();

        Map<String, Totals> totals = matched.stream().collect(
            Collectors.groupingBy(
                Sale::region,
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    sale -> new Totals(1L, sale.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "raw=%d uniqueEvents=%d eventDuplicates=%d " +
            "businessDuplicates=%d conflictingKeys=%d " +
            "acceptedVersions=%d currentOrders=%d paid=%d " +
            "matched=%d unmatched=%d groups=%d%n",
            raw.size(), byEvent.size(), eventDuplicates,
            businessDuplicates, conflictingKeys.size(),
            byVersion.size(), currentByOrder.size(),
            paid.size(), matched.size(), unmatched.size(), totals.size()
        );

        totals.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                "%s | orders=%d | revenue=%s%n",
                entry.getKey(),
                entry.getValue().count(),
                entry.getValue().revenue().toPlainString()
            ));

        conflictingKeys.forEach(key -> System.out.printf(
            "CONFLICT orderId=%s version=%d%n",
            key.orderId(), key.version()
        ));

        unmatched.forEach(event -> System.out.println(
            "UNMATCHED " + event.orderId()));
    }
}
```

### 7.3. Kết quả dự kiến và cách diễn giải

```text
raw=9 uniqueEvents=8 eventDuplicates=1 businessDuplicates=1 conflictingKeys=1 acceptedVersions=5 currentOrders=4 paid=3 matched=2 unmatched=1 groups=2
Bắc | orders=1 | revenue=120000
Nam | orders=1 | revenue=80000
CONFLICT orderId=O02 version=1
UNMATCHED O04
```

**Giải thích từng chặng:**

1. **9 lần nhận** từ nguồn.
2. `E01` xuất hiện hai lần giống nhau → `eventDuplicates=1`; còn **8 sự kiện logic có eventId khác nhau**.
3. `E02` có eventId mới, nhưng trùng nghiệp vụ với `O01/v1` sau chuẩn hóa → `businessDuplicates=1`.
4. `O02/v1` có hai payload số tiền `90000` và `95000` → **một khóa xung đột**; cả hai bản ghi ở phiên bản này bị loại khỏi tập được chấp nhận.
5. `byVersion` còn **5 phiên bản hợp lệ**: `O01/v1`, `O01/v2`, `O03/v1`, `O04/v1`, `O05/v1`.
6. Chọn trạng thái hiện hành còn **4 đơn**; `O01/v2` thay thế `O01/v1`. Đây là **cập nhật**, không phải bản gửi trùng.
7. Có **3 đơn hiện hành PAID**: `O01`, `O04`, `O05`; `O03` là `CANCELLED`.
8. `O04` không tìm được `C99` nên không vào báo cáo theo khu vực; **2 đơn** được tổng hợp: `O01=120000` vào Bắc, `O05=80000` vào Nam.

Báo cáo trong ví dụ được xem là **báo cáo thử nghiệm có ghi chú chưa hoàn chỉnh** vì `O02` bị cách ly do xung đột. Nếu cần số liệu tài chính chính thức, lớp ghi kết quả phải dừng công bố hoặc gắn trạng thái `BLOCKED` cho đến khi xử lý được `O02/v1` và bản ghi không khớp `O04` theo chính sách.

### 7.4. Đối soát không nhầm “trùng” với “bị loại”

Nhờ thứ tự xử lý rõ ràng, có thể đối soát:

```text
raw_count = event_duplicate_count + unique_event_count
          = 1 + 8 = 9

unique_event_count
  = business_duplicate_count
  + records_in_conflicting_business_key
  + accepted_version_count
  = 1 + 2 + 5 = 8

accepted_version_count
  = superseded_valid_version_count + current_order_count
  = 1 + 4 = 5

current_order_count = business_filtered_count + paid_count
                    = 1 + 3 = 4

paid_count = unmatched_count + matched_count
           = 1 + 2 = 3

SUM(report.orderCount) = matched_count = 2
SUM(report.revenue) = 120000 + 80000 = 200000 VND

SUM(current_paid_amount_before_join) = 120000 + 70000 + 80000
                                     = 270000 VND
270000 - 200000 = 70000 VND (O04 thiếu tham chiếu)
```

Các đẳng thức này không phải công thức chung cho mọi pipeline: nếu bản ghi có nhiều lỗi, có join một-nhiều, hoặc có bút toán bù trừ, phải thiết kế lại nhánh đối soát. Quan trọng là **mọi dòng bị giảm phải có lý do**, và sự kiện cập nhật hợp lệ không được tính như “bản sao cần xóa”.

### 7.5. Giới hạn của ví dụ Java

- Dữ liệu đều đã có kiểu hợp lệ; `validateAndNormalize` ném lỗi khi gặp bản ghi không hợp lệ. Hệ thống thực tế thường phân loại vào **luồng cách ly** có mã lỗi và vị trí nguồn, thay vì làm mất cả lô.
- Mẫu dùng `Map` trong một JVM và một lần chạy; chưa giải quyết state, checkpoint, đồng thời nhiều consumer hoặc replay sau restart.
- Khi phát hiện xung đột business key, code giữ **khóa xung đột**, không giữ payload đầy đủ của cả hai bản ghi. Trong hệ thống kiểm toán cần lưu chúng một cách an toàn để truy nguyên và xử lý lại.
- Bản ghi `RawEvent` đại diện **snapshot trạng thái đã gắn version**. Nếu nguồn là **ledger** hay luồng giao dịch tăng/giảm, không dùng “chọn phiên bản lớn nhất” để thay cho phép cộng bút toán.
- So sánh cùng `eventId` dùng `Event.equals` sau chuẩn hóa; nếu nguồn coi hai payload nguyên văn khác nhau là lỗi ngay cả khi tương đương theo nghiệp vụ, phải đổi hợp đồng so sánh của bước này.
- `BigDecimal.stripTrailingZeros()` trong ví dụ giúp so sánh giá trị theo cùng biểu diễn, không dùng để phục hồi cách viết số tiền ở nguồn.

## 8. Chọn khóa và chính sách không được phá hợp đồng join, group và aggregate

Khử trùng là một phần của **quy trình xử lý dữ liệu**, không phải một bước có thể chèn ngẫu nhiên:

```text
đầu vào thô
  → parse/chuẩn hóa/validate
  → nhận diện trùng eventId
  → kiểm tra trùng/xung đột theo khóa nghiệp vụ
  → chọn snapshot hoặc bản hiện hành
  → lọc trạng thái, phạm vi ngày
  → join tham chiếu
  → gom nhóm, tổng hợp
  → đối soát và ghi kết quả
```

Một số sai khác về thứ tự có thể làm đổi kết quả:

- **Chống trùng trước chuẩn hóa:** `" o01 "` và `"O01"` không được nhận diện là cùng khóa.
- **Gom nhóm trước chống trùng:** thông điệp `E01` lặp làm doanh thu tăng sai.
- **Chỉ dùng `distinct()` toàn record:** `E02` không bị loại dù cùng phiên bản đơn `O01/v1`.
- **Chống trùng theo `orderId` rồi mới chọn version:** loại `O01/v2` và giữ trạng thái cũ.
- **Join với bảng khách hàng có khóa trùng:** doanh thu có thể bị nhân lên mặc dù dedup đầu vào đúng.
- **Khử trùng sau khi bỏ `eventId`/`version`:** thiếu thông tin để phân biệt gửi lại với cập nhật.
- **Lấy `receivedAt` mới nhất thay cho version:** thứ tự mạng không luôn trùng thứ tự nghiệp vụ; sự kiện đến muộn có thể ghi đè trạng thái mới bằng trạng thái cũ.

Với báo cáo theo `(day,region)`, cần bảo đảm `day` lấy từ một trường thời gian có quy tắc múi giờ rõ ràng, không suy từ thời gian xử lý một cách ngầm định. Nếu cùng order có nhiều phiên bản qua các ngày, hợp đồng còn phải chỉ rõ báo cáo **trạng thái hiện hành**, **đơn phát sinh trong kỳ** hay **dòng giao dịch thực tế**.

## 9. Batch: trùng trong lô, giữa các lô và lúc chạy lại

Batch xử lý một tập hữu hạn, thường theo `runId` hoặc snapshot. Các câu hỏi quan trọng:

1. Đơn vị khử trùng là **dòng file**, **sự kiện**, **phiên bản thực thể** hay **thực thể hiện hành**?
2. Các trang/tệp khác nhau của cùng lô có thể chứa cùng ID không? Nếu có, phải so sánh trên **toàn bộ phạm vi cần duy nhất**, không chỉ từng chunk.
3. Có thể đọc lại **cùng snapshot** và dùng **cùng version hợp đồng** không?
4. Bản sao từ **lô trước** có thể đến lại không? Nếu có, state dedup ngoài phạm vi lô lưu ở đâu?
5. Khi job thất bại sau khi ghi kết quả một phần, chạy lại có nhân đôi dữ liệu đích không?

Ví dụ, với file 100 GB, không nhất thiết nạp tất cả bản ghi vào `List` chỉ để khử trùng. Có thể dùng công cụ xử lý trên database, external sort, partition theo khóa, hoặc state store có lưu bền vững. Nhưng **phân vùng theo khóa** phải khiến các bản ghi cùng business key được kiểm tra với nhau; nếu cắt file tùy ý thành nhiều mảnh rồi dedup độc lập, vẫn có thể sót trùng giữa các mảnh.

**Idempotent sink** là một hợp đồng riêng: dùng khóa đầu ra như `(snapshotId, businessDate, region)` với `UPSERT`/ghi đè có kiểm soát, thay vì `INSERT` mới mỗi lần retry. Khử trùng nguồn tốt vẫn chưa đủ nếu bước ghi báo cáo có thể bị lặp.

## 10. Streaming: khóa trùng, cửa sổ thời gian và state

Với luồng sự kiện, không tồn tại điểm “đọc xong toàn bộ nguồn” mặc định. Hệ thống phải giữ bằng chứng về ID hoặc phiên bản đã thấy qua nhiều lần cập nhật. Điều này đặt thêm yêu cầu:

### 10.1. `eventId`, offset và business key không phải một

**Offset** thường là vị trí thông điệp trong một partition của log; nó hữu ích để tiếp tục đọc nhưng không nhất thiết là ID nghiệp vụ. Một cùng sự kiện có thể bị publish **hai lần tại hai offset khác nhau**. Vì vậy:

- `(topic, partition, offset)` là định danh vị trí một bản ghi trong log cụ thể.
- `eventId` định danh sự kiện logic nếu bên phát bảo đảm tính duy nhất.
- `(orderId,version)` định danh một phiên bản nghiệp vụ khi hợp đồng công bố như vậy.

Không dùng offset để thay thế mặc định cho business key hoặc `eventId`.

### 10.2. Dữ liệu đến muộn và phạm vi chống trùng

Một sự kiện xảy ra lúc `09:59` nhưng đến consumer sau `10:07`. Nếu dedup dựa vào **cửa sổ event time**, phải quyết định:

- Event thuộc cửa sổ nào và được nhận tới khi nào?
- Khi state của cửa sổ đã bị dọn, một bản phát lại cũ có thể xuất hiện không?
- Watermark và chính sách *allowed lateness* có cho phép cập nhật kết quả đã công bố không?
- Nếu ID từng thấy nhưng đã hết retention, hệ thống xử lý nó ra sao?

**TTL** giúp giới hạn kích thước state, nhưng không bảo đảm chống lặp mãi mãi. Bản sao đến sau TTL có thể bị nhận như sự kiện mới. Thiết kế TTL phải dựa trên **độ trễ nguồn, thời gian replay, SLA và tác động nghiệp vụ**. Với định danh bắt buộc duy nhất trọn đời, một bảng khóa bền vững hoặc sink có unique constraint có thể cần thiết, tùy kiến trúc.

### 10.3. Cập nhật/hủy và ý nghĩa “không đếm trùng”

Nếu hệ thống nhận `OrderPaid` rồi `OrderRefunded`, đó là **hai sự kiện khác nhau**, không phải gửi lại. Một báo cáo doanh thu có thể cần ghi bút toán âm hoặc **retraction** cho giá trị đã cộng. Việc chỉ dùng `distinct(orderId)` sẽ làm mất sự kiện hoàn tiền hợp lệ.

Tương tự, khi hai phiên bản `O01/v1` và `O01/v2` cùng đến, muốn báo cáo **trạng thái hiện hành**, hệ thống cần cập nhật đúng giá trị mới và loại ảnh hưởng của bản cũ. Nếu đang báo cáo trên **dòng giao dịch** thì logic có thể khác hoàn toàn. Chính sách dedup phải bám vào **mô hình dữ liệu: state snapshot hay event ledger**.

### 10.4. Checkpoint, replay và exactly-once

Khi consumer xử lý bản ghi rồi gặp sự cố trước khi lưu tiến độ, sự kiện có thể được đọc lại. Trong mô hình **at-least-once**, điều này là tình huống bình thường.

- **Checkpoint/state recovery** giúp khôi phục tiến độ và state theo khả năng của engine.
- **Idempotency key** giúp xử lý lại cùng tác động ghi mà không nhân bản kết quả.
- **Exactly-once** chỉ có bảo đảm trong phạm vi kết hợp source, state, sink và cấu hình cụ thể; không tự bảo đảm mọi API bên ngoài chỉ được gọi một lần.
- Nếu công việc ghi database và phát thông điệp ở hai hệ thống, phải có chiến lược transaction, outbox hoặc hòa giải phù hợp; dedup trong RAM không đủ.

Streaming engine có thể hỗ trợ state bền vững, nhưng cần kiểm tra cách partition state, phục hồi và giới hạn thời gian lưu trong chính sản phẩm được sử dụng.

## 11. Xử lý phân tán: trùng lặp vượt qua ranh giới máy

Với hàng triệu sự kiện, công việc thường được chia cho nhiều worker. Trùng lặp có thể bị bỏ sót nếu cùng khóa nằm trên hai worker khác nhau mà không có cơ chế phối hợp.

```mermaid
flowchart LR
    E["Các sự kiện từ nhiều partition"] --> K["Xác định business/event key"]
    K --> P["Partition/shuffle theo khóa"]
    P --> W1["Worker A: state khóa nhóm 1"]
    P --> W2["Worker B: state khóa nhóm 2"]
    W1 --> R["Bộ kết quả + số liệu đối soát"]
    W2 --> R
```

Các yêu cầu chính:

- **Cùng khóa đến đúng nơi kiểm tra** hoặc dùng kho ràng buộc duy nhất có tính nhất quán phù hợp.
- **Cùng thuật toán chuẩn hóa và version hợp đồng** trên tất cả worker.
- **Xử lý xung đột có tính xác định**; không dùng thứ tự mạng làm trọng tài khi có hai payload khác nhau.
- **Quản lý state** theo khóa và thời gian lưu; theo dõi số khóa, mức dùng bộ nhớ, checkpoint và disk spill.
- **Đo skews**: một khóa quá nóng có thể khiến worker riêng bị quá tải; cần chiến lược phân phối hoặc thiết kế lại phép tính.
- **Backpressure/điều tiết tải** khi tốc độ nguồn cao hơn khả năng validate, lưu state hoặc ghi sink; theo dõi consumer lag và retry.

Trong Java, `parallelStream()` chỉ tạo xử lý song song trong một JVM, không tự cung cấp phân phối state, giao thức kiểm tra khóa toàn cụm hoặc khả năng khôi phục sau lỗi nút. Đối với dedup bằng `HashSet` chia sẻ, mutate từ nhiều lambda có thể sinh race condition. Hãy dùng collector/hàm kết hợp phù hợp hoặc engine/state store có cơ chế đồng bộ cần thiết.

## 12. Chỉ số và phép kiểm chứng khử trùng

Một bộ chỉ số tối thiểu nên phân biệt rõ **bản ghi không hợp lệ**, **bản sao**, **xung đột**, **phiên bản bị thay thế**, **bản hợp lệ nhưng bị lọc theo nghiệp vụ** và **bản thiếu tham chiếu**.

| Chỉ số | Diễn giải | Giá trị ví dụ |
|---|---|---:|
| `raw_count` | Số lần nhận bản ghi | 9 |
| `invalid_count` | Dòng không đạt validation | 0 |
| `event_duplicate_count` | Bản gửi lại cùng `eventId`, cùng payload chuẩn hóa | 1 |
| `unique_event_count` | Sự kiện logic khác `eventId` | 8 |
| `business_duplicate_count` | Event khác ID nhưng trùng `(orderId,version)` và payload | 1 |
| `conflicting_business_key_count` | Số khóa phiên bản có payload xung đột | 1 |
| `records_in_conflict_count` | Số event bị cách ly thuộc các khóa xung đột | 2 |
| `accepted_version_count` | Phiên bản hợp lệ sau dedup | 5 |
| `superseded_version_count` | Phiên bản lịch sử bị thay bằng bản cao hơn trong ảnh hiện hành | 1 |
| `current_order_count` | Số đơn còn trạng thái hiện hành hợp lệ trong mô hình ví dụ | 4 |
| `business_filtered_count` | Đơn hiện hành không phải `PAID` | 1 |
| `unmatched_reference_count` | Đơn `PAID` không có khu vực | 1 |
| `included_order_count` | Đơn được tính doanh thu báo cáo | 2 |
| `report_revenue` | Tổng tiền theo hợp đồng báo cáo | 200000 |

**Đừng chỉ giám sát “đã bỏ N dòng trùng”.** Một tỷ lệ xung đột tăng mạnh có thể báo hiệu lỗi upstream, sai thuật toán version, eventId bị tái sử dụng hoặc định nghĩa business key sai. Các bản bị cách ly cần có mã lý do và đường dẫn tới dữ liệu gốc để điều tra.

### Kiểm thử cần có

1. **Sao y hệt:** gửi lại cùng `eventId` và payload → số bản xử lý nghiệp vụ không đổi, bộ đếm giao lại tăng.
2. **Trùng sau chuẩn hóa:** `" o01 "` và `"O01"` theo chính sách → kiểm tra đúng khóa.
3. **Cùng key, payload khác:** không được âm thầm lấy bản đầu/cuối; phải cách ly hoặc chặn công bố.
4. **Version hợp lệ:** `O01/v2` phải thay thế `O01/v1` khi tính trạng thái hiện hành.
5. **Hai đơn thật trùng số tiền:** khác `orderId` vẫn phải là hai đơn độc lập.
6. **Trùng giữa hai file, trang hoặc partition:** dedup phải nhận được trùng trên toàn bộ phạm vi đã công bố.
7. **Đổi thứ tự sự kiện:** khi có version/khóa hòa xác định, kết quả chính thức không đổi theo thứ tự nhận.
8. **Khôi phục:** dừng consumer sau khi cập nhật state nhưng trước khi lưu offset/sink; kiểm tra không nhân kết quả sau replay theo bảo đảm thiết kế.
9. **TTL:** gửi bản sao sau khi state hết hạn để xác minh hành vi dự kiến.
10. **Kết quả cuối:** đếm dòng sau join và tổng doanh thu phải khớp với các đơn hiện hành hợp lệ, đã qua chính sách xung đột.

### Lưu vết (*lineage*) và xử lý lại

Để lần chạy lại có thể giải thích, hãy giữ `sourceSystem`, `sourceRecordId` hoặc `eventId`, `orderId`, `version`, `schemaVersion`, `contractVersion`, mốc đọc, snapshot và thông tin nhận diện nhóm xung đột. Nếu phải tái tính từ raw, còn cần giữ đủ dữ liệu thô đúng thời gian lưu và bảo vệ thông tin nhạy cảm.

**Không nên xóa vĩnh viễn tất cả bản sao ngay khi phát hiện trùng** nếu hệ thống cần điều tra lỗi giao hàng lại hoặc chứng minh lịch sử nhận sự kiện. Thay vì cộng chúng vào báo cáo, có thể ghi một tập/metric kiểm toán theo chính sách retention phù hợp.

## 13. Sai lầm thường gặp

- **“Hai đơn cùng số tiền là hai bản trùng”**: có thể là hai giao dịch thật.
- **“Cùng orderId là trùng”**: phiên bản mới hoặc sự kiện hoàn tiền có thể hợp lệ.
- **“Khác eventId thì không trùng”**: một phiên bản nghiệp vụ có thể được phát lại bằng ID mới.
- **“Cùng eventId thì bỏ ngay”**: payload khác nhau phải được nhận diện là xung đột.
- **“`distinct()` là đủ”**: so sánh toàn record không thay thế khóa nghiệp vụ.
- **“`putIfAbsent` chọn đúng bản”**: bản đầu có thể không phải phiên bản hiện hành hay bản đúng.
- **“`BigDecimal.equals` luôn biểu đạt bằng nhau về tiền”**: scale có thể khác; cần hợp đồng so sánh số học và đơn vị.
- **“Giữ bản cuối luôn đúng”**: sự kiện đến sai thứ tự có thể khiến bản cũ ghi đè bản mới.
- **“Dedup được trong batch thì tự chống lặp streaming”**: state RAM không bền vững qua restart.
- **“Có checkpoint là đảm bảo mọi sink chỉ ghi một lần”**: phạm vi bảo đảm cần kiểm chứng.
- **“Có trùng thì xóa dòng”**: phải phân biệt giao lại, xung đột, dữ liệu sai và thay đổi nghiệp vụ.
- **“Chỉ cần đếm số dòng đầu ra”**: không biết liệu dòng bị mất do filter, join, conflict hay dedup.

## 14. Bài tập và câu hỏi tự kiểm tra

1. Nêu hai ví dụ **trùng nguyên văn** nhưng không thể kết luận là “một giao dịch cần bỏ”, và hai ví dụ **khác nguyên văn** nhưng trùng theo hợp đồng nghiệp vụ.
2. Với hai bản ghi có `orderId=O01`, `version=1` và `version=2`, vì sao `distinct` theo `orderId` có thể làm sai báo cáo trạng thái hiện hành?
3. Viết `record BusinessKey(String source, String orderId, int version)`. Giải thích khi nào bắt buộc có `source` trong khóa.
4. Tại sao `BigDecimal("100.0").equals(BigDecimal("100.00"))` có thể khác kết quả so sánh bằng `compareTo`? Điều đó ảnh hưởng thế nào tới dedup?
5. Thêm dòng `E09/O05/v2/PAID/90000` vào dữ liệu mẫu. Hãy dự đoán `currentOrderCount` và doanh thu Nam sau khi chọn phiên bản hiện hành.
6. Đổi `E05` thành cùng giá trị `90000` với `E04`. Tập `conflictingKeys`, bộ đếm `businessDuplicates` và số đơn được tổng hợp thay đổi thế nào?
7. Nếu nguồn có `eventId` được tái sử dụng ở các hệ thống khác nhau, tại sao phải chọn khóa tổng hợp như `(sourceSystem,eventId)` thay vì chỉ `eventId`?
8. Một sự kiện trùng đến muộn sau TTL của dedup state. Những kết quả sai nào có thể xảy ra và cần giới hạn/metric nào để phát hiện?
9. Trong distributed processing, cùng `orderId` nằm ở hai partition; cách xử lý độc lập `HashSet` ở từng partition có phát hiện trùng toàn cục không? Hãy nêu cách điều phối.
10. Hãy thiết kế bộ chỉ số có thể chứng minh **9 lần nhận = 1 trùng event + 1 trùng business version + 2 bản thuộc khóa xung đột + 5 phiên bản hợp lệ được giữ** mà không đếm lặp nguyên nhân.

**Ghi nhớ:** Trong `DATA_PROCESSING`, “trùng” chỉ có nghĩa khi đã quy định **mức so sánh (raw/canonical/business), khóa định danh, phạm vi duy nhất, phiên bản và chính sách xung đột**. `distinct`, `Set` và `Map` là công cụ thực thi, không thay thế hợp đồng nghiệp vụ. Hãy khử trùng trước khi join/gom nhóm/tổng hợp, nhưng **đừng xóa bản cập nhật hoặc bút toán hợp lệ**; đồng thời giữ đối soát, lineage, state, thời gian lưu, xử lý replay và idempotent sink để kết quả vẫn đúng trong batch, streaming và hệ thống phân tán.
