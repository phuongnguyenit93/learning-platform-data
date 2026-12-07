# Chuyển đổi dần mã mệnh lệnh và bảo toàn hành vi có thể quan sát

Một hệ thống chạy ổn định nhiều năm có thể chứa những đoạn mã mệnh lệnh khó đọc: vòng lặp, biến accumulator, nhiều nhánh `if`, truy cập database, ghi audit và xử lý exception xen kẽ. Chuyển thẳng chúng thành một chuỗi `stream().map().filter().collect()` trông gọn hơn **không bảo đảm giữ nguyên hành vi**. Có khi kết quả số vẫn đúng nhưng thứ tự thông báo bị đảo, một callback chạy thêm lần, một exception bị nuốt, hoặc một thao tác ghi xảy ra sớm hơn dự kiến.

Bài này trình bày cách **chuyển đổi từng bước (*incremental refactoring*) mã mệnh lệnh sang phong cách hàm**, trong khi liên tục xác nhận **tính tương đương về hành vi có thể quan sát** (*observational equivalence*). Trọng tâm không phải loại bỏ mọi vòng lặp, mà là **tách phần tính toán thuần, giữ hiệu ứng ở đúng ranh giới và chỉ thay một giả định mỗi lần**.

Ví dụ định hướng:

```java
// Mã cũ: quyết định nghiệp vụ, tích lũy kết quả và
// ghi audit nằm xen trong cùng một vòng lặp.
for (RawLine line : requestLines) {
    audit.record("start:" + line.id);
    if (line.sku == null) {
        audit.record("reject:" + line.id + ":SKU");
        continue;
    }
    // ... parse, lookup, validate, calculate, accumulate ...
}
```

Một thiết kế đã tách vùng thuần có thể giữ vòng lặp ở tầng điều phối:

```java
for (RawLine line : requestLines) {
    audit.record("start:" + line.id);
    LineDecision decision = decideLine(line, catalog);
    audit.record(decision.auditEvent);
    // ... tích lũy theo đúng hợp đồng cũ ...
}
```

**Điểm khác biệt:** `decideLine` có thể kiểm thử độc lập trên dữ liệu bất biến; nhưng vòng lặp vẫn có thể cần thiết để giữ **thứ tự ghi audit, xử lý từng bản ghi và kết thúc sớm khi lỗi**. Một phép refactor tốt **không bắt buộc phải biến toàn bộ chương trình thành một expression**.

Bài thuộc chương **Đánh giá thiết kế** của module **FUNCTIONAL_PROGRAMMING**, tiếp nối tư duy *pure function*, bất biến, hàm bậc cao, hợp thành, lazy evaluation, quản lý side effect và các luật Functor/Monad. Những công cụ này giúp suy luận và tái cấu trúc, nhưng khi áp dụng vào Java thực tế phải xét cả ngoại lệ, aliasing, I/O, transaction, concurrency, object identity, overflow và hợp đồng của thư viện.

**Phiên bản:** các ví dụ và chương trình đầy đủ dùng Java 8+; những API mới hơn sẽ được chú thích nếu nhắc đến. Chương trình đầy đủ không yêu cầu thư viện ngoài. Đây là tài liệu về **chiến lược chuyển đổi và đánh giá thiết kế**; không coi một lần test xanh là chứng minh toán học toàn hệ thống.

## Mục tiêu học tập

Sau bài, người học có thể:

1. Phát biểu chính xác “**giữ hành vi có thể quan sát**” theo nhóm người dùng và hợp đồng hệ thống.
2. Liệt kê những quan sát cần giữ: output, lỗi, mutation, thứ tự/số lần I/O, trạng thái cuối và hành vi giao tiếp.
3. Phân biệt **refactoring bảo toàn hành vi** với **thay đổi quy tắc nghiệp vụ có chủ đích**.
4. Xây **characterization tests** và *golden-master/differential tests* để làm đường cơ sở cho mã cũ.
5. Thực hiện quy trình **mở seam → tách pure function → đưa dữ liệu thành value object → hợp thành → đo/đối chiếu**.
6. Biết khi nào `map`, `filter`, `flatMap`, `reduce` và `collect` giữ được ngữ nghĩa, khi nào không.
7. Bảo toàn short-circuit, thứ tự đánh giá, thứ tự tác dụng phụ và exception precedence.
8. Nhận diện sai lệch khi đổi loop sang Stream, eager sang lazy, mutable sang immutable hoặc tuần tự sang song song.
9. Phân tích rủi ro khi chuẩn hóa `null`, thay exception bằng `Result`, sửa overflow hay đổi `equals`/reference identity.
10. Dùng một ví dụ Java 8 chạy độc lập để so sánh **phiên bản cũ và mới trên cùng đầu vào**.
11. Tổ chức migration theo lát nhỏ, có phép đo rollback, giao ước API và khả năng quan sát production.
12. Đánh giá trade-off giữa khả năng đọc, độ đúng, hiệu năng, cấp phát, vòng đời tài nguyên và độ phức tạp của abstraction.

## 1. Chuyển đổi dần không phải là viết lại mọi thứ

Ba công việc rất dễ bị trộn lẫn:

| Loại thay đổi | Mục tiêu | Điều cần xác minh |
| --- | --- | --- |
| Refactor bảo toàn hành vi | Đổi cấu trúc code, giữ contract | Các quan sát đã định nghĩa không đổi |
| Thay đổi yêu cầu | Cố ý đổi kết quả/chính sách lỗi | Test và tài liệu contract mới |
| Tối ưu hóa | Giảm CPU/memory/I/O hoặc latency | Kết quả đúng **và** đo chi phí |
| Sửa bug | Bỏ một hành vi cũ sai | Ca lỗi cũ và hành vi sửa được ghi rõ |
| Di chuyển kiến trúc | Tách core khỏi adapter | Cả contract nghiệp vụ và contract hiệu ứng |

Một patch có thể kết hợp các mục trên, nhưng khi có lỗi regression sẽ **khó truy nguyên** vì nhiều giả định thay đổi cùng lúc.

**Nguyên tắc của bài:** trong mỗi bước refactor, giữ phạm vi nhỏ và nêu riêng những gì được phép thay đổi. Ví dụ, “tách parser thành hàm thuần mà không đổi cách xử lý input `null`” là một mục tiêu dễ kiểm chứng hơn “chuyển toàn bộ xử lý đơn hàng sang functional”.

### Vì sao không viết lại một lần?

Một chương trình mệnh lệnh thường chứa **quy tắc ngầm**: chạy kiểm tra A trước B, log cho cả bản ghi bị loại, bỏ bản ghi lỗi nhưng tiếp tục lô, hoặc ném exception ngay khi vượt giới hạn số. Một phiên bản “sạch” mới có thể vô tình xóa quy tắc ấy.

**Bảo toàn hành vi** bắt đầu bằng việc **tìm hiểu contract thực tế** chứ không phải chọn thư viện/kiểu dữ liệu trước.

## 2. Tương đương quan sát: xác định cái gì được phép nhìn thấy

Cho hai chương trình `P` và `Q`, một cách nói ở mức mô hình là:

\[
P \simeq_{\mathcal{O}} Q
\]

Trong đó \(\mathcal{O}\) là **tập quan sát được chọn**. Hai chương trình tương đương nếu các quan sát trong phạm vi hợp đồng giống nhau ở những điều kiện được chấp nhận.

Một biểu diễn thực dụng của phép quan sát:

\[
Obs(P,x) =
(\text{result},\ \text{error},\ \text{effectTrace},\
\text{finalState})
\]

Ở đây `x` là một input (bao gồm snapshot môi trường cần thiết), `effectTrace` là chuỗi sự kiện có thể quan sát như audit, I/O hoặc callback; `finalState` gồm những thay đổi trạng thái liên quan.

Ví dụ:

```text
P("BOOK-1", "2")
  result      = total 2000
  error       = none
  effectTrace = ["start:A", "accept:A"]
  finalState  = unchanged

Q("BOOK-1", "2")
  result      = total 2000
  error       = none
  effectTrace = ["accept:A", "start:A"]
  finalState  = unchanged
```

Nếu audit order là một phần contract, **P và Q không tương đương** dù tổng tiền bằng nhau.

### Không phải mọi thứ quan sát được đều cần giữ bit-for-bit

Phải viết rõ quan sát nào là **contract** và quan sát nào là chi tiết triển khai có thể đổi. Thời gian thực thi có thể được phép cải thiện hoặc thay đổi trong một giới hạn SLA; địa chỉ object có thể không quan trọng nếu API cam kết **value semantics**; log debug có thể không có hợp đồng thứ tự. Ngược lại, audit trail, transaction và output giao tiếp thường có yêu cầu mạnh.

**Không thể tuyên bố “hai chương trình giống hệt trong mọi ngữ cảnh Java”** chỉ vì `equals` trên giá trị trả về là `true`.

## 3. Ma trận quan sát cần thống nhất trước khi refactor

| Nhóm | Câu hỏi trước khi sửa | Ví dụ regression |
| --- | --- | --- |
| Kết quả | Cùng giá trị/định dạng/thứ tự? | List bị đảo thứ tự |
| Lỗi | Cùng loại, mã, thời điểm thất bại? | `NumberFormatException` thành `null` |
| Hiệu ứng | Cùng số lần và thứ tự? | Audit ghi sau khi gửi email |
| Trạng thái | Đối tượng đầu vào/cơ sở dữ liệu có cùng trạng thái cuối? | Thay đổi list người gọi |
| Resource | Stream/file/socket có được đóng đúng? | Quên đóng `Files.lines` |
| Identity | Caller có quan sát `==` hoặc aliasing? | Trả object mới thay object cũ |
| Thứ tự | Có phải encounter order/first-match? | `findAny` thay `findFirst` |
| Concurrency | Contract tuần tự, thread-safe, idempotent? | `parallelStream` làm race |
| Thời gian | Có timeout, deadline, backpressure? | Lazy làm lỗi xuất hiện quá muộn |
| Số học | Overflow, rounding, NaN, BigDecimal scale? | `double` khác sau đổi nhóm |
| Bảo mật | Có kiểm tra quyền ở cùng boundary? | Bỏ qua authorization |
| Giao thức | Mã HTTP, nội dung response, sự kiện? | Đổi `404` thành `500` |

Một ma trận thực tế nên có cột **“bắt buộc giữ / được phép đổi / sẽ thay đổi có chủ đích”** cho từng loại quan sát. Không cần giả định mọi hệ thống có cùng contract.

### Tương đương ở miền nào?

Nếu chương trình cũ ném lỗi với `quantityText = null`, còn chương trình mới trả một lỗi nghiệp vụ `INVALID_QUANTITY`, đó là **sửa hành vi** ngay cả khi chính sách mới dễ dùng hơn. Muốn làm đúng, cần **tách commit/refactor** hoặc cập nhật đặc tả và test riêng.

## 4. Lập đường cơ sở với characterization tests

**Characterization testing** ghi lại hệ thống *đang làm gì* trước khi khẳng định nó *nên làm gì*. Đây là công cụ quan trọng với mã cũ mà tài liệu hoặc test có thể chưa đầy đủ.

Ví dụ bảng đường cơ sở:

| Đầu vào | Kết quả hiện tại | Trace hiện tại |
| --- | --- | --- |
| SKU hợp lệ, quantity `2` | `Ok` | `start`, `accept` |
| SKU rỗng | bỏ bản ghi | `start`, `reject:SKU` |
| Số lượng `"abc"` | bỏ bản ghi | `start`, `reject:QTY` |
| SKU không có | bỏ bản ghi | `start`, `reject:NOT_FOUND` |
| Tồn kho thiếu | bỏ bản ghi | `start`, `reject:STOCK` |
| Giá tràn khi nhân | `ArithmeticException` | `start` trước khi lỗi |
| Nhiều dòng | giữ thứ tự dòng được nhận | trace theo thứ tự nhập |

**Cẩn thận:** characterization test không hợp thức hóa mọi bug của mã cũ. Nó chỉ **làm lộ hành vi hiện hữu** để nhóm quyết định cái gì giữ, cái gì sửa riêng.

### Ba nhóm test nền

- **Ví dụ có chủ đích:** `null`, rỗng, âm, chuỗi số hợp lệ/không hợp lệ, tràn, trùng ID.
- **Differential/golden-master:** chạy cả hai phiên bản trên input giống nhau, so *result + trace + error*.
- **Property/metamorphic tests:** kiểm tra invariant, thứ tự, không mutate, tính hợp thành, giá trị tính từ dữ liệu.

Một bản golden master có thể chứa sai sót cũ; hãy bổ sung **review contract và kiểm thử biên** thay vì mù quáng chấp nhận mọi snapshot.

## 5. Đường chuyển đổi từng lát nhỏ

```mermaid
flowchart TD
    A["Mã mệnh lệnh đang chạy"] --> B["Ghi hợp đồng quan sát"]
    B --> C["Characterization tests"]
    C --> D["Tạo seam, tách dependency"]
    D --> E["Tách 1 hàm pure trên dữ liệu"]
    E --> F["Differential tests"]
    F --> G{"Giữ quan sát?"}
    G -->|Không| H["Hoàn tác/sửa một thay đổi"]
    H --> E
    G -->|Có| I["Tách tiếp 1 bước"]
    I --> J["So sánh lại và đo hiệu năng"]
    J --> K["Triển khai có giám sát"]
```

Gợi ý trình tự an toàn:

1. Tạo **test harness** đo hành vi cũ.
2. Ghi rõ dữ liệu đầu vào và dependency được phép dùng.
3. Tách việc chuẩn hóa, parse, validation hoặc tính toán thành **hàm có tên**.
4. **Giữ vòng lặp và hiệu ứng tại chỗ** trong giai đoạn đầu.
5. Dùng một `Decision`/`Result` để thay **một cụm nhánh** khi đã hiểu error precedence.
6. Sau khi kiểm tra tương đương, mới cân nhắc Stream/hợp thành sâu hơn.
7. Tách I/O khỏi lõi theo **ranh giới transaction thực tế**.
8. Đo hiệu năng và rủi ro concurrency riêng; không đồng nhất “ít dòng code” với “nhanh hơn”.

**Mỗi bước phải có đường quay lại:** patch nhỏ, test tái lập được và mô tả thay đổi rõ.

## 6. Seam: tách phụ thuộc trước khi đổi hình thức tính

Một **seam** là điểm có thể thay một phụ thuộc thực bằng bản kiểm thử mà không sửa quy tắc nghiệp vụ.

Mã phụ thuộc trực tiếp vào môi trường:

```java
static boolean isExpired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

Muốn test theo thời điểm cố định, tách:

```java
static boolean isExpired(Instant deadline, Instant now) {
    return now.isAfter(deadline);
}
```

Caller ở boundary:

```java
Instant now = clock.instant();
boolean expired = isExpired(deadline, now);
```

`clock` là `Clock` do caller cung cấp. Hai lần gọi `Instant.now()` ở những thời điểm khác nhau **không tương đương** với dùng một `now` snapshot cho cả lô nếu yêu cầu cũ muốn thời gian “sống”. Vì vậy cách tách này chỉ bảo toàn hành vi khi **hợp đồng về thời điểm đọc** phù hợp hoặc được cập nhật có chủ đích.

Tương tự với database:

```text
Mã cũ: lookup(x) ngay trong từng vòng lặp
Mã mới: snapshot toàn bảng rồi xử lý
```

Hai cách **không mặc định tương đương** nếu có cập nhật đồng thời giữa các lần lookup. Snapshot là một quyết định **nhất quán dữ liệu**, không chỉ kỹ thuật làm sạch mã.

## 7. Tách pure function trước khi bỏ vòng lặp

Giả sử phần xử lý một phần tử chứa:

```java
String sku = raw.sku == null
    ? ""
    : raw.sku.trim().toUpperCase(Locale.ROOT);

if (sku.isEmpty()) {
    audit.record("reject:" + raw.id + ":SKU");
    continue;
}
```

Bước refactor ít rủi ro:

```java
static String normalizeSku(String raw) {
    return raw == null
        ? ""
        : raw.trim().toUpperCase(Locale.ROOT);
}
```

Sau đó tại caller:

```java
String sku = normalizeSku(raw.sku);
if (sku.isEmpty()) {
    audit.record("reject:" + raw.id + ":SKU");
    continue;
}
```

Đây là **extract method**: output và thứ tự audit chưa đổi, nhưng phép chuẩn hóa được kiểm thử độc lập với dữ liệu:

```text
normalizeSku(null)       = ""
normalizeSku("   ")      = ""
normalizeSku(" book-1 ") = "BOOK-1"
```

Nếu phiên bản mới dùng `Objects.requireNonNull(raw)`, nghĩa là đã đổi **chính sách null**; không nên gọi đó là refactor giữ hành vi một cách vô điều kiện.

## 8. Đưa những nhánh nghiệp vụ thành `Decision`

Từ nhiều `continue`, có thể tạo một kiểu kết quả nội bộ:

```text
LineDecision =
    Accepted(AcceptedLine, "accept:<id>")
  | Rejected(reason, "reject:<id>:<reason>")
```

Trong Java 8 (không có sealed class/record chuẩn):

```java
final class Decision {
    final AcceptedLine accepted; // null nghĩa là rejected, chỉ trong ví dụ
    final String event;

    Decision(AcceptedLine accepted, String event) {
        this.accepted = accepted;
        this.event = event;
    }
}
```

Đây là một cách **đóng gói quyết định và nội dung audit dự kiến thành dữ liệu**. Nó chưa trực tiếp gọi `audit.record`.

**Giữ nguyên vòng lặp bên ngoài** có lợi: mỗi dòng vẫn tạo `start` trước khi đánh giá, rồi một sự kiện quyết định sau khi tính. Khi một phép toán ném exception, ứng dụng giữ đúng **phần audit đã ghi trước đó**.

Với thư viện/thiết kế lớn hơn, có thể dùng `Result<AcceptedLine,RejectReason>` hoặc một sum type chặt hơn thay vì field nullable. Nhưng khi chuyển đổi lần đầu, thêm một abstraction quá phức tạp có thể làm **tăng rủi ro**.

## 9. Sự khác nhau giữa kết quả thuần và hiệu ứng thật

Một function:

```java
Decision decideLine(RawLine line, Map<String, Product> catalog);
```

chỉ tạo một giá trị kết quả trong mô hình giả định. Còn:

```java
audit.record(decision.event);
```

là **tác dụng phụ** cần có chủ sở hữu và thứ tự rõ.

Đừng chuyển toàn bộ vòng lặp sang:

```java
List<Decision> decisions = lines.stream()
    .map(line -> decideLine(line, catalog))
    .collect(Collectors.toList());

for (Decision decision : decisions) {
    audit.record(decision.event);
}
```

mà không kiểm tra contract. Khi có exception ở dòng sau, cách mới có thể **chưa ghi bất kỳ audit nào**, trong khi cách cũ đã ghi audit cho những dòng trước. Nó cũng có thể gom toàn bộ kết quả vào bộ nhớ trước khi ghi, thay vì xử lý tuần tự từng dòng.

**Đúng về giá trị cuối không đồng nghĩa đúng về *prefix effect trace* khi thất bại.**

## 10. Dấu vết quan sát gồm cả thứ tự và số lần

Với các sự kiện:

```text
["start:A", "accept:A", "start:B", "reject:B:QTY"]
```

Không thể chỉ so **tập hợp**:

```text
set(eventsOld) == set(eventsNew)
```

nếu contract đòi **thứ tự và số lần**. Dùng danh sách/chuỗi sự kiện:

```java
oldTrace.equals(newTrace);
```

để kiểm tra theo thứ tự. Với những hệ thống không bảo đảm tổng thứ tự nhưng có **partial order**, cần kiểm tra những ràng buộc quan trọng như “authorization trước write”, “commit trước publish” thay vì so nguyên danh sách sự kiện liên thread.

### Một thuật ngữ quan trọng: linearization point

Nếu một API đồng thời cam kết mỗi lệnh có vẻ xảy ra tại một thời điểm logic duy nhất, thay đổi đường thực thi có thể đổi **linearization point** hoặc phá tính tuyến tính hóa. Việc chạy cùng đầu vào một lần không chứng minh đúng hợp đồng concurrency. Bài không triển khai chứng minh linearizability; hãy xem đây là một **ranh giới phải đánh giá riêng** trước khi song song hóa hoặc dời transaction.

## 11. Lỗi và kết thúc sớm cũng là hành vi

Một refactor có thể giữ giá trị với input hợp lệ nhưng đổi trường hợp lỗi:

```java
// Mã cũ:
int n = Integer.parseInt(text);

// Mã mới:
int n;
try {
    n = Integer.parseInt(text);
} catch (NumberFormatException ex) {
    n = 0;
}
```

Đây là **thay đổi hành vi** với input sai định dạng, không phải phép thế bảo toàn. Ngược lại:

```java
// Giữ nguyên exception nếu contract yêu cầu:
static int parseQuantity(String text) {
    return Integer.parseInt(text);
}
```

Lưu ý cả **error precedence**: nếu SKU sai và quantity sai, mã cũ kiểm tra SKU trước thì không được tự đảo thành parse quantity trước chỉ vì pipeline mới “đẹp” hơn.

**Không có stack trace cũng chưa chắc đúng:** một refactor dùng `.filter(...)` để bỏ bản ghi lỗi có thể **mất thông tin reject** mà không ném exception.

## 12. Bất biến hỗ trợ suy luận, nhưng copy là một thay đổi có giá

Các bước hàm thường dễ kiểm tra hơn khi nhận snapshot bất biến. Ví dụ:

```java
List<RawLine> snapshot = Collections.unmodifiableList(
    new ArrayList<>(input)
);
```

Điều này tạo **bản sao cấu trúc List**; nếu `RawLine` là object mutable, các phần tử vẫn có thể thay đổi. Nếu thời điểm copy khác thời điểm xử lý cũ, kết quả có thể khác khi caller sửa nguồn đồng thời.

Ba trường hợp cần phân biệt:

1. **Cũ đã có input bất biến theo hợp đồng** → chuyển sang dùng snapshot có thể không đổi giá trị, nhưng tăng allocation.
2. **Cũ quan sát thay đổi động của input** → snapshot thay đổi semantics.
3. **Cũ truy cập dữ liệu không đồng bộ thiếu bảo đảm** → “giữ nguyên race” không phải mục tiêu tốt; việc sửa race là một thay đổi contract cần đánh giá và test riêng.

Một object có field `final` nhưng chứa `List` mutable **không tự bất biến sâu**. Khi chuyển đổi, hãy xem **đồ thị object**, không chỉ keyword `final`.

## 13. Chương trình Java 8 hoàn chỉnh: hai cách xử lý, một hợp đồng

Bài lab sau minh họa một chuyển đổi **có chủ đích giới hạn phạm vi**. Một xử lý đơn hàng nhận danh sách `RawLine`, catalog đọc từ một `Map` ổn định và một `AuditSink` ghi sự kiện theo thứ tự.

**Hợp đồng cần bảo toàn trong demo:**

- Duyệt dòng theo **thứ tự input**.
- Ghi `start:<id>` **trước khi xử lý** mỗi dòng.
- Khi dữ liệu không hợp lệ, ghi một sự kiện `reject:<id>:<reason>` rồi **tiếp tục dòng sau**.
- Khi hợp lệ, ghi `accept:<id>` và thêm `AcceptedLine` vào báo cáo.
- Kiểm tra các lỗi theo thứ tự `SKU → QTY → NOT_FOUND → STOCK → tính tiền`.
- Nếu phép nhân/cộng `long` tràn, **ném `ArithmeticException`**, không tự đổi thành lỗi nghiệp vụ.
- Kết quả và thứ tự sự kiện phải giống nhau với cả dữ liệu thành công lẫn dữ liệu lỗi.
- Input mẫu dùng các value object không bị sửa và một Map ổn định trong suốt lần chạy.

Phiên bản `Legacy` sử dụng vòng lặp với nhiều `continue`. Phiên bản `Refactored` vẫn **giữ vòng lặp ghi audit** nhưng chuyển logic quyết định vào `decideLine` thuần.

Lưu đoạn sau thành `GradualRefactorDemo.java`:

```text
javac GradualRefactorDemo.java
java GradualRefactorDemo
```

Chương trình không cần JUnit hay một thư viện FP ngoài Java 8.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Random;

public final class GradualRefactorDemo {

    static final class RawLine {
        final String id;
        final String sku;
        final String quantityText;

        RawLine(String id, String sku, String quantityText) {
            this.id = Objects.requireNonNull(id, "id");
            this.sku = sku;                  // Có thể null từ dữ liệu nguồn.
            this.quantityText = quantityText; // Có thể null.
        }
    }

    static final class Product {
        final String sku;
        final long priceCents;
        final int available;

        Product(String sku, long priceCents, int available) {
            this.sku = Objects.requireNonNull(sku);
            if (priceCents < 0 || available < 0) {
                throw new IllegalArgumentException("Invalid catalog");
            }
            this.priceCents = priceCents;
            this.available = available;
        }
    }

    static final class AcceptedLine {
        final String id;
        final String sku;
        final int quantity;
        final long subtotalCents;

        AcceptedLine(
            String id, String sku, int quantity, long subtotalCents
        ) {
            this.id = id;
            this.sku = sku;
            this.quantity = quantity;
            this.subtotalCents = subtotalCents;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof AcceptedLine)) return false;
            AcceptedLine x = (AcceptedLine) other;
            return quantity == x.quantity
                && subtotalCents == x.subtotalCents
                && Objects.equals(id, x.id)
                && Objects.equals(sku, x.sku);
        }

        @Override
        public int hashCode() {
            return Objects.hash(id, sku, quantity, subtotalCents);
        }

        @Override
        public String toString() {
            return id + ":" + sku + "×" + quantity
                + "=" + subtotalCents;
        }
    }

    static final class Report {
        final List<AcceptedLine> accepted;
        final long totalCents;

        Report(List<AcceptedLine> accepted, long totalCents) {
            this.accepted = Collections.unmodifiableList(
                new ArrayList<>(accepted)
            );
            this.totalCents = totalCents;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Report)) return false;
            Report x = (Report) other;
            return totalCents == x.totalCents
                && accepted.equals(x.accepted);
        }

        @Override
        public int hashCode() {
            return Objects.hash(accepted, totalCents);
        }

        @Override
        public String toString() {
            return "Report{accepted=" + accepted
                + ", totalCents=" + totalCents + "}";
        }
    }

    interface AuditSink {
        void record(String event);
    }

    static final class Trace implements AuditSink {
        private final List<String> events = new ArrayList<>();

        @Override
        public void record(String event) {
            events.add(event);
        }

        List<String> snapshot() {
            return Collections.unmodifiableList(
                new ArrayList<>(events)
            );
        }
    }

    // Đường xử lý cũ: điều kiện và effect nằm trong loop.
    static final class Legacy {
        static Report process(
            List<RawLine> input,
            Map<String, Product> catalog,
            AuditSink audit
        ) {
            List<AcceptedLine> accepted = new ArrayList<>();
            long total = 0;

            for (RawLine line : input) {
                audit.record("start:" + line.id);

                String sku = line.sku == null
                    ? ""
                    : line.sku.trim().toUpperCase(Locale.ROOT);

                if (sku.isEmpty()) {
                    audit.record("reject:" + line.id + ":SKU");
                    continue;
                }

                final int quantity;
                try {
                    quantity = Integer.parseInt(
                        line.quantityText
                    );
                } catch (NumberFormatException ex) {
                    audit.record("reject:" + line.id + ":QTY");
                    continue;
                }

                if (quantity <= 0 || quantity > 1000) {
                    audit.record("reject:" + line.id + ":QTY");
                    continue;
                }

                Product product = catalog.get(sku);
                if (product == null) {
                    audit.record(
                        "reject:" + line.id + ":NOT_FOUND"
                    );
                    continue;
                }

                if (quantity > product.available) {
                    audit.record("reject:" + line.id + ":STOCK");
                    continue;
                }

                long subtotal = Math.multiplyExact(
                    product.priceCents,
                    (long) quantity
                );

                accepted.add(new AcceptedLine(
                    line.id, sku, quantity, subtotal
                ));
                audit.record("accept:" + line.id);
                total = Math.addExact(total, subtotal);
            }

            return new Report(accepted, total);
        }
    }

    // Value object mô tả quyết định, chưa ghi audit.
    static final class Decision {
        final AcceptedLine accepted; // null nếu từ chối.
        final String auditEvent;

        private Decision(
            AcceptedLine accepted, String auditEvent
        ) {
            this.accepted = accepted;
            this.auditEvent = auditEvent;
        }

        static Decision accept(AcceptedLine line) {
            return new Decision(
                line,
                "accept:" + line.id
            );
        }

        static Decision reject(String id, String reason) {
            return new Decision(
                null,
                "reject:" + id + ":" + reason
            );
        }
    }

    // Hai phép biến đổi nhỏ, tách khỏi side effect.
    static String normalizeSku(String input) {
        return input == null
            ? ""
            : input.trim().toUpperCase(Locale.ROOT);
    }

    // Không dùng Result trong lát refactor đầu: giữ chính sách
    // mọi lỗi parse/range được coi là QTY, cùng như mã cũ.
    static Integer parseQuantityOrNull(String raw) {
        final int value;
        try {
            value = Integer.parseInt(raw);
        } catch (NumberFormatException ex) {
            return null;
        }
        return value > 0 && value <= 1000
            ? Integer.valueOf(value)
            : null;
    }

    // Functional core: quyết định theo hai đầu vào ổn định.
    static Decision decideLine(
        RawLine line,
        Map<String, Product> catalog
    ) {
        String sku = normalizeSku(line.sku);
        if (sku.isEmpty()) {
            return Decision.reject(line.id, "SKU");
        }

        Integer quantity = parseQuantityOrNull(
            line.quantityText
        );
        if (quantity == null) {
            return Decision.reject(line.id, "QTY");
        }

        Product product = catalog.get(sku);
        if (product == null) {
            return Decision.reject(line.id, "NOT_FOUND");
        }

        if (quantity > product.available) {
            return Decision.reject(line.id, "STOCK");
        }

        long subtotal = Math.multiplyExact(
            product.priceCents,
            (long) quantity
        );

        return Decision.accept(new AcceptedLine(
            line.id, sku, quantity, subtotal
        ));
    }

    // Đường xử lý mới: effect được giữ đúng vị trí.
    static final class Refactored {
        static Report process(
            List<RawLine> input,
            Map<String, Product> catalog,
            AuditSink audit
        ) {
            List<AcceptedLine> accepted = new ArrayList<>();
            long total = 0;

            for (RawLine line : input) {
                audit.record("start:" + line.id);

                Decision decision = decideLine(line, catalog);

                if (decision.accepted != null) {
                    accepted.add(decision.accepted);
                }

                audit.record(decision.auditEvent);

                if (decision.accepted != null) {
                    total = Math.addExact(
                        total,
                        decision.accepted.subtotalCents
                    );
                }
            }

            return new Report(accepted, total);
        }
    }

    // Đo những quan sát đã chọn trong cùng môi trường test.
    static final class Observation {
        final Report report;
        final RuntimeException exception;
        final List<String> auditTrace;

        Observation(
            Report report,
            RuntimeException exception,
            List<String> auditTrace
        ) {
            this.report = report;
            this.exception = exception;
            this.auditTrace = auditTrace;
        }

        boolean equivalentTo(Observation other) {
            Class<?> leftError = exception == null
                ? null
                : exception.getClass();
            Class<?> rightError = other.exception == null
                ? null
                : other.exception.getClass();

            return Objects.equals(report, other.report)
                && Objects.equals(leftError, rightError)
                && auditTrace.equals(other.auditTrace);
        }

        @Override
        public String toString() {
            return "Observation{report=" + report
                + ", error=" + (
                    exception == null
                        ? "none"
                        : exception.getClass().getSimpleName()
                )
                + ", trace=" + auditTrace + "}";
        }
    }

    static Observation observe(
        List<RawLine> input,
        Map<String, Product> catalog,
        boolean newVersion
    ) {
        Trace trace = new Trace();
        Report report = null;
        RuntimeException exception = null;

        try {
            report = newVersion
                ? Refactored.process(input, catalog, trace)
                : Legacy.process(input, catalog, trace);
        } catch (RuntimeException ex) {
            exception = ex;
        }

        return new Observation(
            report,
            exception,
            trace.snapshot()
        );
    }

    static int testCount = 0;

    static void equivalent(
        String name,
        List<RawLine> input,
        Map<String, Product> catalog
    ) {
        Observation oldRun = observe(
            input, catalog, false
        );
        Observation newRun = observe(
            input, catalog, true
        );

        if (!oldRun.equivalentTo(newRun)) {
            throw new AssertionError(
                name + " differs"
                    + "\nOLD " + oldRun
                    + "\nNEW " + newRun
            );
        }
        testCount++;
    }

    static RawLine row(
        String id,
        String sku,
        String quantity
    ) {
        return new RawLine(id, sku, quantity);
    }

    static Map<String, Product> catalog() {
        Map<String, Product> map = new HashMap<>();
        map.put("BOOK-1", new Product(
            "BOOK-1", 1000L, 5
        ));
        map.put("PEN", new Product(
            "PEN", 250L, 30
        ));
        map.put("HUGE", new Product(
            "HUGE", Long.MAX_VALUE, 2
        ));
        return Collections.unmodifiableMap(map);
    }

    // Sinh input xác định để so sánh qua nhiều tổ hợp.
    static List<RawLine> randomBatch(
        Random random,
        int batchNumber
    ) {
        String[] skus = {
            " BOOK-1 ", "PEN", "MISSING", "", null, "HUGE"
        };
        String[] quantities = {
            "1", "2", "0", "-1", "abc", "6", null, "1001"
        };

        int size = random.nextInt(8);
        List<RawLine> rows = new ArrayList<>();

        for (int i = 0; i < size; i++) {
            rows.add(row(
                "B" + batchNumber + "-" + i,
                skus[random.nextInt(skus.length)],
                quantities[random.nextInt(quantities.length)]
            ));
        }

        return rows;
    }

    public static void main(String[] args) {
        Map<String, Product> products = catalog();

        List<RawLine> sample = Arrays.asList(
            row("A", " book-1 ", "2"),
            row("B", "BOOK-1", "abc"),
            row("C", "PEN", "3"),
            row("D", "MISSING", "1"),
            row("E", "", "1"),
            row("F", "BOOK-1", "6")
        );

        equivalent("sample", sample, products);
        equivalent("empty", Collections.<RawLine>emptyList(),
            products);
        equivalent("null-fields", Arrays.asList(
            row("NULL1", null, "2"),
            row("NULL2", "PEN", null)
        ), products);
        equivalent("duplicate-id", Arrays.asList(
            row("DUP", "PEN", "1"),
            row("DUP", "PEN", "2")
        ), products);
        equivalent("overflow", Arrays.asList(
            row("GOOD", "PEN", "1"),
            row("BIG", "HUGE", "2")
        ), products);

        Random random = new Random(20261207L);
        for (int i = 0; i < 200; i++) {
            equivalent(
                "generated-" + i,
                randomBatch(random, i),
                products
            );
        }

        Observation demo = observe(sample, products, true);
        System.out.println(demo);
        System.out.println(
            "PASS " + testCount + " differential checks"
        );
    }
}
```

### Đọc kết quả

Với `sample`:

```text
start:A -> accept:A
start:B -> reject:B:QTY
start:C -> accept:C
start:D -> reject:D:NOT_FOUND
start:E -> reject:E:SKU
start:F -> reject:F:STOCK
```

Các dòng được nhận là A và C, lần lượt có `subtotal` là `2000` và `750` cent; `totalCents` là `2750`. Chương trình in `Observation` của phiên bản refactored và báo số **205 phép đối chiếu**: 5 case viết tay và 200 case sinh có seed cố định.

**Điều được kiểm chứng:** với những input đã chạy, hai phiên bản có cùng `Report` theo `equals`, cùng **loại runtime exception** nếu thất bại và cùng **chuỗi audit trace**. Không so sánh nguyên văn stack trace vì file/dòng nguồn thay đổi là điều tất yếu khi refactor; không so thời gian/memory vì các giá trị ấy cần phép đo riêng.

**Giới hạn:** chương trình này **không tự biên dịch/chạy trong tài liệu** và không tuyên bố chứng minh hai implementation đúng cho mọi input. `AuditSink` trong demo là recorder bộ nhớ; I/O thật có thể có lỗi hoặc timing khác. Các test lỗi `ArithmeticException` và trace prefix minh họa một phần quan sát chứ không bao quát transaction, cancellation và concurrency của hệ thống thực.

## 14. Vì sao phiên bản mới vẫn giữ `for`?

So sánh phần điều phối:

```java
for (RawLine line : input) {
    audit.record("start:" + line.id);
    Decision decision = decideLine(line, catalog);

    if (decision.accepted != null) {
        accepted.add(decision.accepted);
    }
    audit.record(decision.auditEvent);

    if (decision.accepted != null) {
        total = Math.addExact(
            total, decision.accepted.subtotalCents
        );
    }
}
```

Vòng lặp đóng vai trò **imperative shell**:

- Ghi sự kiện thật ở thời điểm quy định.
- Tích lũy kết quả trong phạm vi cục bộ.
- Quy định thứ tự và đường đi khi exception phát sinh.
- Không yêu cầu dựng toàn bộ `Decision` trước khi xử lý.

`decideLine` là **functional core**: nhận một dòng và catalog ổn định, trả dữ liệu quyết định hoặc ném đúng lỗi số học đã được contract chấp nhận.

Ở giai đoạn chuyển đổi đầu, việc giữ vòng `for` có thể **an toàn và dễ đọc hơn** một pipeline Stream với `peek` để ghi audit.

### Có phải vùng shell dùng mutation thì “sai FP”?

Không. Mục tiêu là **kiểm soát mutation**. Một `ArrayList` dùng như accumulator cục bộ, không bị chia sẻ giữa thread và không lộ trước khi hoàn tất, có thể là chi tiết triển khai hợp lý. Điều quan trọng là **không làm trạng thái dùng chung tràn sang phần quy tắc nghiệp vụ**.

## 15. Kiểm tra hiệu ứng khi có exception giữa lô

Xét input:

```text
1. PEN, quantity=1
2. HUGE, quantity=2
3. BOOK-1, quantity=1
```

`HUGE` có giá `Long.MAX_VALUE` và quantity `2`, nên `Math.multiplyExact` ném `ArithmeticException`.

Trên cả hai phiên bản demo:

```text
start:1
accept:1
start:2
<ArithmeticException>
```

Không có `accept:2`, cũng không có `start:3`. Điều này **giữ prefix trace** trước thất bại.

Nếu refactor bằng `input.stream().map(GradualRefactorDemo::decideLine).collect(toList())` rồi **sau đó** ghi audit, những sự kiện `start`/`accept` trước lỗi có thể bị mất. Đó là một thay đổi thực sự về thời điểm hiệu ứng.

### Vì sao so lỗi theo class chưa đủ cho mọi hệ thống?

Trong demo, phép đối chiếu chỉ so exception class, vì đây là một **phần hợp đồng đã chọn**. Ở hệ thống khác có thể phải so:

- Error code.
- `getCause()` và lỗi được bọc.
- Mã HTTP hoặc response body.
- Lỗi được ghi nhận vào audit.
- Phạm vi giao dịch rollback hoặc commit.
- Những trạng thái bền vững đã bị thay đổi.

**Luôn mở rộng phép quan sát theo hợp đồng thật**, không sao chép mù quáng comparator của ví dụ.

## 16. Phân biệt “giữ nguyên đúng” và “cố ý sửa sai”

Giả sử người dùng muốn đổi việc gặp SKU rỗng từ:

```text
reject:SKU và tiếp tục xử lý lô
```

sang:

```text
Err(INVALID_SKU) và dừng toàn bộ lô
```

Đây là một **đổi chính sách fail-fast**, không còn tương đương với mã cũ trên trường hợp SKU rỗng.

Cách làm nên tách:

1. **Refactor A:** tách `normalizeSku` và `decideLine`, vẫn ghi `reject` và tiếp tục.
2. **Thay đổi nghiệp vụ B:** dừng lô ngay khi SKU sai, cập nhật đặc tả và test.
3. **Thay đổi kỹ thuật C:** cân nhắc `Result<T,E>` để biểu diễn lỗi rõ hơn.
4. **Triển khai D:** theo dõi các mã lỗi/mức reject thay đổi theo dự kiến.

Việc trộn cả A+B+C vào một thay đổi lớn làm khó biết lỗi regression là do **cú pháp, mô hình lỗi hay chính sách mới**.

## 17. Đối chiếu theo lớp: giá trị, hiệu ứng, trạng thái

Một phép kiểm thử tốt có thể tách ba oracle:

```text
Value oracle:
  reportOld == reportNew theo value semantics

Effect oracle:
  auditTraceOld == auditTraceNew theo thứ tự

State oracle:
  input/cấu hình bên ngoài sau xử lý giống nhau
```

Với một API ghi database, state oracle có thể kiểm tra **bản ghi thực sự được thêm/sửa**, số lần ghi, version và trạng thái giao dịch (trong test isolation). Với một API gửi message, cần đo **số lần publish và thứ tự tương quan** khi có hợp đồng.

Không nên dùng một mock với `verify(any())` cho mọi hành vi: nó xác nhận có lời gọi nhưng có thể bỏ qua **thứ tự và số lần**. Cần chọn phép quan sát theo contract, không làm test quá ràng buộc vào chi tiết triển khai không quan trọng.

## 18. Refactor nhỏ trước, property-based sau

Trong `main`, nhóm ca viết tay giữ:

- Lô rỗng.
- SKU và số lượng null.
- Số lượng sai định dạng.
- SKU trùng ID (không tự được phép merge).
- Tồn kho thiếu.
- Tràn số.
- Nhiều dòng có thứ tự.

Phần sinh dữ liệu có seed cố định thử thêm các tổ hợp. Nó giúp tìm phản ví dụ mà bộ test nhỏ có thể bỏ sót, nhưng vẫn là **kiểm thử hữu hạn**.

Khi có lỗi khác biệt, nên **thu nhỏ phản ví dụ** (*shrinking*) xuống một hoặc hai dòng, giảm SKU/quantity tới ca biên và ghi lại input + seed. Thêm ca phản ví dụ đó vào bộ test viết tay để nó không biến mất nếu generator thay đổi.

**Không dùng dữ liệu ngẫu nhiên có trạng thái môi trường thay đổi** để kết luận hai phiên bản không tương đương, trừ khi chính sự thay đổi môi trường là đối tượng kiểm thử. Differential tests hữu ích nhất khi **cả hai phiên bản nhận cùng snapshot và điều kiện**.

## 19. Đổi vòng `for` thành Stream: không chỉ đổi cú pháp

So sánh vòng lặp tuần tự:

```java
List<Integer> squares = new ArrayList<>();
for (int number : numbers) {
    if (number > 0) {
        squares.add(number * number);
    }
}
```

với pipeline:

```java
List<Integer> squares = numbers.stream()
    .filter(n -> n > 0)
    .map(n -> n * n)
    .collect(Collectors.toList());
```

Trong điều kiện `numbers` có thứ tự, không bị sửa trong lúc xử lý, callback không có tác dụng phụ, kết quả được xem như **danh sách giá trị theo encounter order**, hai cách có thể tương đương.

Tuy nhiên phải đặt thêm câu hỏi:

- Vòng lặp cũ có **ghi log/metrics/callback** trong từng nhánh không?
- Bộ tích lũy có được chia sẻ với caller không?
- Nếu `numbers` null hoặc chứa null, exception có giống không?
- Có gọi `break` hoặc `continue` ở vị trí khác với `filter` mới không?
- Phép nhân có tràn và contract muốn **wrap** hay **throw**?
- `numbers` có bị một thread khác sửa không?
- Caller có yêu cầu **cùng loại collection, cùng tính mutable, cùng reference** không?

**Ví dụ không bảo toàn hành vi:**

```java
for (int n : numbers) {
    if (n <= 0) {
        audit.record("ignored:" + n);
        continue;
    }
    output.add(n * n);
}
```

Refactor thành `.filter(n -> n > 0).map(...)` **xóa các sự kiện `ignored`**. Nếu audit là contract, không thể gọi đây là phép thế đúng.

### `peek` không phải bản sao đáng tin cậy của một bước audit

```java
numbers.stream()
    .peek(n -> audit.record("seen:" + n))
    .filter(n -> n > 0)
    .count();
```

Một số Stream pipeline và terminal operation có thể tối ưu dựa trên kích thước nguồn hoặc short-circuit; callback có side effect trong `peek`/`map` **không nên là nơi lưu sự kiện nghiệp vụ bắt buộc**. Với kiểm toán quan trọng, giữ tầng điều phối sở hữu hiệu ứng.

## 20. Thứ tự `filter` và `map` không được đổi tùy ý

Hai pipeline:

```java
values.stream()
    .map(Integer::parseInt)
    .filter(n -> n > 0)
    .collect(Collectors.toList());
```

và:

```java
values.stream()
    .filter(s -> !s.isEmpty())
    .map(Integer::parseInt)
    .collect(Collectors.toList());
```

không tự tương đương: `filter` ở một bên kiểm tra **số sau parse**, ở bên kia kiểm tra **chuỗi trước parse**. Chỉ cần input `"-3"` hoặc `"N/A"` đã có khác biệt.

Một trường hợp khác với các hàm thuần:

```java
stream.map(f).filter(p);
```

không nói chung tương đương với:

```java
stream.filter(p).map(f);
```

vì predicate `p` phải nhận **kiểu và ý nghĩa phù hợp**; nếu ép chuyển thành predicate trên input, cần dựng đúng `p(f(x))`, việc này có thể tính `f` hai lần hoặc đổi thời điểm lỗi.

### Dừng sớm là một phần hành vi

Với:

```java
List<String> raw = Arrays.asList("10", "N/A");

Optional<Integer> first = raw.stream()
    .map(Integer::parseInt)
    .findFirst();
```

đối với Stream tuần tự có encounter order, `findFirst` có thể trả `10` mà không parse `"N/A"`. Thay bằng `.collect(toList()).get(0)` **bắt buộc vật hóa toàn bộ List** và có thể gặp `NumberFormatException` ở `"N/A"`.

Không thể chỉ so kết quả trong **những case thành công** rồi kết luận hai cách luôn tương đương.

## 21. Collector và tính bất biến của kết quả

Vòng lặp có thể trả một `ArrayList` sửa được:

```java
List<String> result = new ArrayList<>();
result.add("A");
return result;
```

Trong khi kiểu mới có thể trả một view không sửa được:

```java
return Collections.unmodifiableList(
    new ArrayList<>(result)
);
```

Cùng nội dung ban đầu nhưng:

```java
returned.add("B");
```

có hành vi **khác nhau**: một bên thành công, bên kia ném `UnsupportedOperationException`. Nếu caller được phép sửa kết quả theo contract cũ, đó là thay đổi API.

### Đừng suy luận độ mutable từ tên collector

```java
.collect(Collectors.toList())
```

trong Java 8 **không hứa** một loại List cụ thể hoặc độ mutable, serializable, thread-safety. Đừng viết contract “chắc chắn trả ArrayList mutable” chỉ vì một JDK hiện cho kết quả như vậy.

Nếu thật sự cần `ArrayList`:

```java
.collect(Collectors.toCollection(ArrayList::new))
```

Nếu thật sự cần snapshot không sửa được:

```java
List<String> tmp = stream.collect(Collectors.toList());
return Collections.unmodifiableList(
    new ArrayList<>(tmp)
);
```

Việc đổi từ một contract mutable sang immutable **có thể là cải tiến thiết kế**, nhưng phải công bố và test đó là thay đổi giao diện, không tự gắn nhãn refactor thuần túy.

### Duplicate key của `toMap`

```java
Map<String, User> byEmail = users.stream()
    .collect(Collectors.toMap(
        User::email,
        Function.identity()
    ));
```

Nếu email trùng, collector không có merge function **có thể ném `IllegalStateException`**. Mã mệnh lệnh cũ:

```java
for (User u : users) {
    map.put(u.email(), u);
}
```

lại **giữ bản ghi cuối** với cùng key. Hai cách **không tương đương** với input có duplicate.

Nếu muốn giữ chính sách **last-wins** cho một luồng tuần tự có encounter order rõ và dữ liệu không đồng thời:

```java
.collect(Collectors.toMap(
    User::email,
    Function.identity(),
    (first, second) -> second
))
```

Nhưng phải kiểm tra các giả định khi đổi sang parallel/unordered hoặc `toConcurrentMap`. Một cách rõ ràng hơn trong ứng dụng nhạy với thứ tự có thể là giữ vòng lặp và đặc tả merge.

## 22. `reduce` chỉ an toàn khi luật gộp phù hợp

Một cách cộng:

```java
int sum = numbers.stream().reduce(0, Integer::sum);
```

Một phép reduce muốn dùng an toàn với cách nhóm khác nhau cần **identity** và **associativity** phù hợp.

Ký hiệu:

\[
e \oplus x = x = x \oplus e
\]

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

Ví dụ, lấy phép trừ:

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

không thỏa những điều kiện đó; kết quả có thể thay đổi theo cách chia nhóm. Việc “hàm có thể chạy song song” không có nghĩa phép gộp **đúng về toán học hay nghiệp vụ**.

### Mutation trong accumulator

Đừng thay:

```java
List<Integer> out = new ArrayList<>();
for (Integer n : numbers) {
    out.add(n);
}
```

bằng một `reduce` dùng **một List mutable chia sẻ/tái sử dụng** như identity rồi sửa nó khi chạy parallel.

Thay bằng Collector được thiết kế đúng:

```java
List<Integer> out = numbers.parallelStream()
    .collect(Collectors.toList());
```

Với Collector hợp lệ, Stream quản lý accumulator theo hợp đồng. Nếu cần gom lỗi, vừa duy trì thứ tự, vừa giữ metadata, hãy kiểm tra khả năng của collector và **không đoán rằng mọi collector là concurrent**.

### Overflow và grouping

Phép cộng `int` tràn theo ngữ nghĩa modulo \(2^{32}\), còn `Math.addExact` có thể ném exception. Nếu mã cũ dùng:

```java
total = Math.addExact(total, amount);
```

đổi cách nhóm trong `reduce` có thể khiến **exception xuất hiện ở một nhóm khác** hoặc ngay cả khi kết quả cuối theo số học chính xác có thể biểu diễn. Việc bảo toàn **hành vi lỗi** cần được xét riêng, không chỉ dựa trên tính kết hợp của số nguyên toán học.

## 23. Đổi exception sang `Result` là thay đổi contract nếu chưa chuẩn hóa

Một API cũ:

```java
int parse(String text) {
    return Integer.parseInt(text);
}
```

ném `NumberFormatException` cho input sai.

API mới:

```java
Result<Integer, ParseError> parse(String text);
```

trả `Err(INVALID_NUMBER)` thay vì ném lỗi. Điều này có thể làm **call site tốt hơn** nhưng thay đổi:

- Kiểu trả về và code gọi.
- Exception class/message/stack.
- Cách callback xử lý thất bại.
- Error precedence và số bước đã thực thi.
- Cách lỗi đi qua ranh giới HTTP hoặc job.

Cần **hai giai đoạn** nếu muốn giảm rủi ro:

1. Giữ API cũ, tách phần phân tích đầu vào thành **pure helper** mà vẫn ném như cũ.
2. Tạo API `Result` mới và cập nhật **contract/test/caller** riêng khi đã quyết định đổi mô hình lỗi.

### Không đồng nhất lỗi dữ liệu và lỗi hạ tầng

```text
Sku không tồn tại => Err(NOT_FOUND)
DB mất kết nối    => không tự biến thành Err(NOT_FOUND)
```

Một adapter có thể ánh xạ `SQLException` thành một nhánh lỗi hạ tầng có cấu trúc, giữ `cause` theo chính sách. Đừng bắt mọi `Exception` rồi biến thành `Optional.empty()` để pipeline “không bao giờ ném”.

### Error precedence khi dùng flatMap

```text
normalize SKU
  -> parse quantity
  -> lookup product
  -> ensure stock
```

Đảo thứ tự `parse quantity` và `lookup product` có thể đổi lỗi trả về khi **cả hai trường đều sai**, dù riêng từng hàm thuần và đúng. `flatMap` có luật kết hợp nhưng **không giao hoán** các bước phụ thuộc.

## 24. `Optional`, `null` và lazy fallback có thể đổi nghĩa

Khi chuyển code null-check:

```java
String name = storedName != null
    ? storedName
    : computeFallback();
```

sang:

```java
String name = Optional.ofNullable(storedName)
    .orElse(computeFallback());
```

`orElse` được truyền đối số đã tính, nên `computeFallback()` **chạy ngay cả khi `storedName` có giá trị**.

Nếu fallback tốn chi phí hoặc có I/O, hai cách khác nhau về **thời điểm và số lần hiệu ứng**. Muốn giữ việc chỉ tính khi không có giá trị:

```java
String name = Optional.ofNullable(storedName)
    .orElseGet(() -> computeFallback());
```

`orElseGet` trì hoãn fallback, nhưng **không tự cache** giữa các lần gọi.

### `Optional.map` không tương đương mọi cách hợp thành hàm cho phép `null`

Trong Java 8:

```java
Function<String, String> f = x -> null;
Function<String, String> g =
    x -> x == null ? "DEFAULT" : x;
```

Khi `Optional.map(f)` nhận `null`, nó chuyển thành `empty`; `map(f.andThen(g))` có thể nhận lại `"DEFAULT"`. Vì vậy không nên áp các luật Functor **vô điều kiện** với callback trả `null` nếu muốn giữ ngữ nghĩa Java Optional.

**Hợp đồng phải quyết định** `null` là vắng mặt hợp lệ, lỗi dữ liệu hay vi phạm invariant; đừng để một phép refactor quyết định thay sản phẩm.

## 25. Reference identity, aliasing và API trả object

Một method cũ:

```java
List<String> currentItems() {
    return backingList;
}
```

trả **cùng tham chiếu** với danh sách nội bộ. Method mới:

```java
List<String> currentItems() {
    return new ArrayList<>(backingList);
}
```

trả bản sao.

Với input hiện tại, hai List có thể `.equals()` nhau; nhưng sau đó:

```java
List<String> x = service.currentItems();
x.add("X");
```

một bên có thể sửa `backingList`, bên kia không. Trong Java, **aliasing là hành vi quan sát được** nếu caller có quyền mutate.

### Kể cả object không bị sửa, identity vẫn có thể quan sát

```java
Money a = calculatePrice(input);
Money b = calculatePrice(input);

boolean sameReference = a == b;
```

Nếu refactor biến hai object mới thành một instance cache, `sameReference` có thể đổi. Nếu contract công bố **value semantics** và caller không được dựa identity thì cache có thể hợp lệ ở mức quan sát đã chọn; nếu không, cần cân nhắc.

### Bất biến sâu và thời điểm snapshot

`Collections.unmodifiableList(original)` chỉ tạo **view không sửa qua wrapper**, nhưng nếu còn tham chiếu `original`, sửa `original` vẫn làm view thay đổi. Muốn snapshot cấu trúc, dùng `new ArrayList<>(original)` trước khi bọc. Tuy nhiên ngay cả snapshot cấu trúc cũng không deep-copy phần tử mutable.

**Đổi từ live view sang snapshot** là một thay đổi semantics khi nguồn có thể thay đổi.

## 26. Số học: đúng công thức chưa chắc tương đương bit-for-bit

Trong số thực toán học:

\[
(a+b)+c = a+(b+c)
\]

Nhưng trong Java `double`:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;  // 1.0
double right = a + (b + c); // 0.0
```

Đổi nhóm phép cộng có thể làm **kết quả khác** do làm tròn dấu phẩy động.

### Tiền tệ và làm tròn

Hai cách:

```text
round(unitPrice * quantity * rate)
```

và:

```text
round(unitPrice * rate) * quantity
```

không nhất thiết cho cùng giá trị. Điều này quan trọng với thuế, giảm giá, tiền lương và tính phí theo giao dịch.

Nếu mã cũ sử dụng `BigDecimal`, hãy xem:

- Scale và `RoundingMode`.
- `equals` so cả value và scale, còn `compareTo` xét thứ tự số.
- Vị trí làm tròn từng bước.
- Ranh giới đổi đơn vị và currency.

**Không vừa refactor sang stream/reduce vừa thay mô hình tính tiền** nếu chưa có bộ test đối chiếu chính sách làm tròn và boundary.

## 27. I/O và vòng đời resource không được đánh mất

Một đoạn cũ:

```java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
```

`processLine` ở đây là hàm giả định. Việc đóng reader xảy ra sau khối `try-with-resources`, kể cả khi xử lý ném exception.

Refactor sang Stream:

```java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(line -> processLine(line));
}
```

Trong Java 8, `Files.lines` trả Stream gắn với nguồn cần đóng; phải giữ **try-with-resources**, không để Stream đi ra khỏi phạm vi resource rồi tiếp tục dùng khi nó đã đóng.

Một refactor kiểu:

```java
Stream<String> lines = Files.lines(path);
return lines.filter(...);
```

có thể làm **caller không biết ai sở hữu việc đóng Stream**. Nếu nguồn không được đóng đúng, rò rỉ file descriptor hoặc lỗi ở thời điểm đánh giá lười có thể xảy ra.

### Tương đương cần xét cả lỗi đóng file

`try-with-resources` có thể giữ lỗi khi cleanup dưới dạng **suppressed exception** nếu xử lý và đóng đều thất bại. Chuyển sang cách quản lý thủ công có thể làm mất thông tin ấy. Đọc `Caused by`, `Suppressed` và đường đóng resource nếu ứng dụng phải giữ chi tiết lỗi.

## 28. Concurrency không phải bước refactor “miễn phí”

Mã tuần tự:

```java
List<Quote> quotes = requests.stream()
    .map(this::calculateQuote)
    .collect(Collectors.toList());
```

đổi sang:

```java
List<Quote> quotes = requests.parallelStream()
    .map(this::calculateQuote)
    .collect(Collectors.toList());
```

có thể khác về:

- Thread chạy callback.
- Thứ tự và thời điểm **side effect** của callback nếu có.
- Exception nào đến caller trước nếu nhiều tác vụ thất bại.
- CPU, memory, contention và GC pressure.
- Race khi callback giữ shared mutable state.
- Khả năng ràng buộc với thread-local transaction/security context.

Với những phép `calculateQuote` thực sự thuần, nhận input bất biến và trả value, parallelism có thể dễ cân nhắc hơn. Tuy vậy **không tự bảo đảm nhanh hơn**. Nên đo theo kích thước dữ liệu và chi phí mỗi phần tử.

### `forEach` và `forEachOrdered`

Trong parallel stream, `forEach` **không bảo đảm encounter order**. `forEachOrdered` duy trì thứ tự encounter khi nguồn có encounter order, nhưng vẫn không cho phép tùy tiện biến một callback ghi DB thành một transaction nguyên tử hoặc bỏ qua chi phí điều phối.

Nếu thứ tự ghi là contract quan trọng, một shell tuần tự rõ ràng có thể phù hợp hơn “đã sửa” bằng `forEachOrdered` trong khi dependency transaction vẫn chưa được quản lý.

### Rủi ro “chỉ chạy tốt trong test tuần tự”

Một code sử dụng `ArrayList` chung trong `parallelStream().forEach(list::add)` có thể âm thầm thiếu phần tử. Differential tests tuần tự **không đủ** để xác nhận an toàn đồng thời. Đây là một **trục test riêng**.

## 29. Lazy, Supplier và cache: số lần tính là vấn đề thiết kế

Một refactor eager:

```java
long total = expensivePureCalculation();
return total + total;
```

thành lazy:

```java
Supplier<Long> total =
    () -> expensivePureCalculation();
return total.get() + total.get();
```

có thể chạy phép tính **hai lần**. Với hàm thuần và không có lỗi, kết quả giá trị có thể giống; nhưng CPU/IO/exception timing có thể khác.

Ngược lại, nếu `expensivePureCalculation()` thực tế đọc DB hoặc sinh ID thì tính hai lần còn có thể đổi **hành vi nghiệp vụ**.

### Memoization không tự động đúng

Lưu kết quả tính lần đầu:

```java
// Khái niệm:
long computed = expensivePureCalculation();
Supplier<Long> cached = () -> computed;
```

đã đổi **thời điểm tính** thành eager. Muốn *lazy + memoized* cần thiết kế riêng, có hợp đồng concurrency, `null`, exception và vòng đời cache.

Một cache giữ object lâu dài có thể làm tăng **retained heap**. Một closure capture list lớn có thể giữ cả object graph đến khi task bị hủy hoặc giải phóng.

**Không lấy “callback thuần” làm bằng chứng rằng mọi thay đổi về memory, timing và resource lifecycle đều vô hại.**

## 30. Triển khai từng bước trên hệ thống đang chạy

Trong sản phẩm thực, bài toán còn có **rủi ro phát hành**, không chỉ test trên máy lập trình.

Một kế hoạch *strangler/refactor by slice* có thể gồm:

1. **Đo hành vi cũ:** tỷ lệ reject theo lý do, thời gian xử lý, số lỗi, thứ tự event theo contract.
2. **Tạo kiểm thử xác định:** lưu tập case hợp lệ và có lỗi, thông tin phiên bản rule và snapshot.
3. **Tách một nhóm logic nhỏ:** ví dụ chuẩn hóa SKU nhưng giữ vị trí audit.
4. **Đối chiếu offline/shadow trên dữ liệu được phép:** tính cả hai phiên bản, nhưng **không cho bản shadow ghi hiệu ứng thật**.
5. **Bật có kiểm soát** sau khi đã chứng minh với tập test/observability phù hợp.
6. **Theo dõi sai lệch:** output, error code, latency p95/p99, số lần gọi DB và mức reject.
7. **Có đường rollback**, giữ version, không làm hỏng schema hoặc dữ liệu persisted.
8. **Mở rộng phạm vi** sau từng đợt nếu kết quả phù hợp.

### Shadow execution cần tránh double effects

Không làm:

```java
legacy.placeOrder(request);
refactored.placeOrder(request);
```

nếu cả hai đều ghi database hoặc gửi email. Chạy “so sánh” như vậy có thể đặt hàng hai lần.

Cách phù hợp thường là:

```text
request + snapshot
    -> legacy pure decision (không commit)
    -> new pure decision (không commit)
    -> so value/error/trace dự kiến
    -> chỉ một đường thực thi hiệu ứng thật
```

Nếu legacy code không tách được khỏi hiệu ứng, cần dùng **môi trường cách ly, mocks/fakes hoặc snapshot không có quyền ghi**. Không tự bật shadow trên production I/O thật mà chưa đánh giá rủi ro.

## 31. Đánh giá thiết kế: tốt hơn ở chiều nào?

Không nên đánh giá bản refactor bằng **số dòng code ngắn hơn**. Một bộ tiêu chí giúp thảo luận có bằng chứng:

| Tiêu chí | Câu hỏi | Chứng cứ phù hợp |
| --- | --- | --- |
| Bảo toàn hành vi | Result, lỗi và hiệu ứng có đúng contract? | Differential/characterization tests |
| Tính cục bộ | Quy tắc có tách khỏi I/O và trạng thái ẩn? | Dependency review, unit tests |
| Dễ đọc | Mỗi stage có tên/kiểu/hợp đồng rõ? | Code review, walkthrough lỗi |
| Khả năng kiểm thử | Có tái hiện lỗi bằng input nhỏ không? | Test case, shrink phản ví dụ |
| Hiệu năng | Latency, allocation, peak heap có chấp nhận? | Benchmark/profiler trên tải đại diện |
| Tài nguyên | I/O, stream, cache, thread pool được quản lý? | Resource tests, quan sát production |
| Khả năng thay đổi | Có thể mở rộng quy tắc mà ít đụng shell? | Change-impact review |
| Rủi ro vận hành | Có rollback, idempotency, telemetry? | Deployment plan, runbook |

**Cổng bắt buộc:** nếu chưa giữ được hành vi thuộc hợp đồng, điểm “dễ đọc” hoặc “hợp phong cách hàm” **không bù được** sai lệch đó. Khi một thay đổi hành vi được chấp thuận, cập nhật contract và đánh giá theo baseline mới.

### So sánh trước–sau có cấu trúc

Ví dụ:

| Hạng mục | Trước | Sau | Kết luận |
| --- | --- | --- | --- |
| Validation SKU | Trong vòng lặp | `normalizeSku` thuần | Dễ test hơn |
| Validation quantity | `try/catch` trong loop | `parseQuantityOrNull` | Giữ lỗi `QTY` |
| Audit | Ghi trong loop | Ghi trong shell | Giữ thứ tự |
| Kết quả | Mutable accumulator rồi `Report` | Như cũ | Giữ type/giá trị |
| Lỗi overflow | `ArithmeticException` | `ArithmeticException` | Giữ loại lỗi |
| Tài nguyên | Không có I/O trong demo | Không thêm I/O | Giữ phạm vi |
| Đồng thời | Tuần tự | Tuần tự | Không tự nhận song song |
| Khả năng unit test | Phải chạy cả loop | Test `decideLine` riêng | Cải thiện rõ |

Đánh giá nên ghi cả **mặt chưa cải thiện**. Ví dụ `Decision` trong chương trình minh họa vẫn có field nullable; nếu dự án cần sum type chặt hơn, đó có thể là **bước sau** với test bảo toàn hành vi riêng.

## 32. Ba tình huống cần quyết định giữ hay đổi contract

### Tình huống A — Import CSV cần báo mọi lỗi

Mã cũ dừng ở dòng lỗi đầu; product mới muốn nhận danh sách **tất cả dòng sai**. Dù dùng `Validation` có thể là thiết kế tốt, nó **không tương đương** với fail-fast cũ.

Kế hoạch hợp lý:

```text
Refactor A: tách parse/validate thành hàm thuần, giữ fail-fast.
Product change B: định nghĩa loại báo cáo lỗi nhiều dòng.
Refactor C: thêm Validation/traverse theo contract mới.
Release D: thông báo và kiểm tra client phụ thuộc error format.
```

Bài học: **đổi cơ chế hợp thành lỗi là thay đổi nghiệp vụ nếu client quan sát lỗi**.

### Tình huống B — Audit bắt buộc trước khi thay trạng thái

Mã cũ:

```text
authorize -> audit -> update -> publish
```

Một người muốn đưa audit và publish vào một pipeline “song song cho nhanh”. Nếu audit order, transaction hoặc bảo đảm publish sau commit là contract, thay đổi này cần **mô hình hóa thứ tự và khả năng lỗi**, không thể dựa vào tên `CompletableFuture` hay `parallelStream` để kết luận an toàn.

Thiết kế có thể tách:

```text
pure: decide(command, snapshot) -> Decision
shell: authorize -> persist/commit -> publish theo policy
```

Tuy nhiên **thứ tự shell cụ thể phải theo yêu cầu hệ thống**. Không tự di chuyển audit sang sau commit nếu hợp đồng cũ muốn ghi trước, trừ khi thay đổi được chấp thuận.

### Tình huống C — Chuyển code tính giá thành hàm thuần

Một hàm cũ:

```java
long quote(String sku, int quantity) {
    return db.findPrice(sku) * quantity;
}
```

(Đây là pseudocode bỏ qua null, transaction và overflow.)

Tách:

```java
long quote(long unitPriceCents, int quantity) {
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

giúp test quy tắc dễ hơn nhưng **không là phép thay thế nguyên trạng**:

- Hàm mới nhận **giá đã đọc**, nên ai đọc giá và đọc ở thời điểm nào?
- Phép nhân cũ `*` có thể tràn theo modulo, còn `Math.multiplyExact` ném lỗi.
- Có dùng cùng currency/rounding?
- Giá đọc ở cùng transaction/snapshot?
- Caller có quan sát lỗi DB không?

Muốn refactor thuần túy trước, giữ phép toán và thời điểm đọc cũ trong shell; **sửa overflow** là một thay đổi được đánh giá riêng.

## 33. Anti-pattern thường làm sai lệch hành vi

| Anti-pattern | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Đổi loop sang `forEach` có side effect mà không test thứ tự | Thay thứ tự hoặc thời điểm | Giữ shell tuần tự/kiểm tra contract |
| Dùng `peek` để ghi audit | Lazy/optimization gây không bảo đảm | Audit tại boundary rõ |
| `.map(f).collect(...)` rồi mới ghi event | Mất prefix effect khi lỗi giữa chừng | Giữ interleaving hoặc đổi contract |
| Chỉ so `equals` của result | Bỏ qua log, lỗi, DB state | Dùng observation tuple |
| `findAny` thay `findFirst` | Đổi phần tử chọn | Giữ encounter-order requirement |
| `HashSet` thay List để “lọc trùng” | Mất thứ tự và duplicate count | Định nghĩa chính sách duplicate |
| `toMap` không merge thay `Map.put` | Có thể ném duplicate exception | Chọn merge đúng contract |
| `reduce` với phép không kết hợp | Sai theo cách nhóm | Dùng operation lawful |
| Chuyển `*` sang `multiplyExact` trong cùng refactor | Đổi trường hợp overflow | Tách bug fix riêng |
| `orElse` thay nhánh lười | Fallback chạy sớm | `orElseGet` nếu cùng hợp đồng |
| `Result.err` thay exception mà không đổi API spec | Caller xử lý khác | Migration contract có phiên bản |
| Bọc mọi exception thành NOT_FOUND | Che lỗi hạ tầng | Phân loại lỗi và giữ cause |
| Snapshot toàn bộ dữ liệu khi trước đây đọc live | Đổi consistency semantics | Nêu thời điểm snapshot |
| Cache object theo identity | Có thể thay `==`/aliasing | Xác định value semantics |
| `parallelStream` để “tăng tốc” | Race/ordering/overhead | Benchmark + concurrency tests |
| Shadow chạy hai service có I/O | Ghi hiệu ứng hai lần | Shadow pure decision hoặc sandbox |
| Không rollback được | Tăng rủi ro triển khai | Feature flag/version/runbook |
| Bỏ test vì refactor “chỉ đổi cú pháp” | Bỏ sót nhánh biên | Characterization/differential |

**Không có một phong cách được chọn cho mọi tình huống.** Code tốt là code giữ đúng hợp đồng, khiến quy tắc rõ và giảm rủi ro tương lai. Nếu một `for` với mutation cục bộ rõ nghĩa hơn 7 tầng `flatMap`, có thể giữ `for` trong shell.

## 34. Bài tập thực hành kèm lời giải

### Bài 1. Xác định tương đương quan sát

Hai phiên bản đều trả `total = 500`, nhưng một phiên bản ghi audit theo thứ tự `start → accept`, còn bản kia `accept → start`.

**Lời giải:** Không tương đương nếu audit order thuộc contract. `total` bằng nhau chỉ kiểm chứng một thành phần của observation tuple.

### Bài 2. Characterization test khác test nghiệp vụ ở đâu?

Mã cũ coi quantity `"0"` là hợp lệ dù yêu cầu mới nói phải dương.

**Lời giải:** Characterization test ghi lại hiện trạng `"0"` được chấp nhận để biết phạm vi thay đổi. Test nghiệp vụ mới ghi `"0"` phải lỗi. Cần tách **refactor bảo toàn** và **bug fix thay contract**.

### Bài 3. Cắt một seam cho thời gian

```java
boolean expired(Instant deadline) {
    return Instant.now().isAfter(deadline);
}
```

**Lời giải:** Chuyển phần quyết định thành `expired(deadline, now)` và đọc `now` ở boundary. Kiểm tra contract có yêu cầu đọc giờ một lần hay tại từng item.

### Bài 4. Vì sao không gọi stream thuần hơn khi callback ghi DB?

```java
users.stream().map(u -> repository.save(u)).count();
```

**Lời giải:** `map` vẫn chứa I/O. Thậm chí một terminal như `count` có thể không cần duyệt mapper trong những điều kiện tối ưu phù hợp. Không dùng `map` side effect làm nơi ghi bắt buộc.

### Bài 5. Bảo toàn trace khi lỗi tràn

Mã cũ ghi `start:A`, `accept:A`, `start:B` rồi ném `ArithmeticException` cho B.

**Lời giải:** Bản mới phải giữ **prefix** này nếu contract quan sát audit trước lỗi. Không gom mọi decision rồi mới ghi audit.

### Bài 6. Vòng lặp đếm số phần tử dương

Cho List ổn định và predicate thuần, có thể thay vòng `for` đếm phần tử dương bằng `stream().filter(n -> n > 0).count()` không?

**Lời giải:** Có thể khi contract chỉ xét số đếm, không có hiệu ứng hay aliasing, và kiểu trả về được xử lý đúng (`count` là `long`). Nếu caller kỳ vọng `int`, cần xác định chính sách chuyển đổi/tràn.

### Bài 7. `filter` làm mất lỗi gì?

Mã cũ ghi `reject:QTY` cho số lượng sai. Bản mới dùng `.filter(q -> q > 0)` rồi thu phần tử còn lại.

**Lời giải:** Bản mới mất dấu sự kiện reject và có thể mất lý do, không tương đương về audit contract.

### Bài 8. `findFirst` khác `findAny` khi nào?

**Lời giải:** Nếu nguồn có encounter order và contract yêu cầu phần tử đầu theo thứ tự ấy, `findAny` không cam kết chọn phần tử đầu, nhất là khi parallel.

### Bài 9. `toMap` và duplicate key

Mã cũ dùng `map.put(email, user)`; bản mới dùng `Collectors.toMap(User::email, identity())` không merge.

**Lời giải:** Với duplicate email, mã cũ ghi đè, bản mới có thể ném `IllegalStateException`. Cần merge policy tương ứng và đánh giá ordering/concurrency.

### Bài 10. Trừ trong reduce có phù hợp với parallel không?

```java
numbers.parallelStream().reduce(0, (a, b) -> a - b);
```

**Lời giải:** Không. Phép trừ không kết hợp và `0` không là identity hai phía; kết quả có thể đổi theo nhóm phép tính.

### Bài 11. `Math.multiplyExact` có phải chỉ là “code sạch” hơn?

**Lời giải:** Không. Nó ném `ArithmeticException` khi tràn, còn phép `*` số nguyên `long` thông thường cho kết quả theo quy tắc tràn. Đây là thay đổi hành vi ngoài miền không tràn.

### Bài 12. Vì sao không đổi `orElseGet` sang `orElse` tùy tiện?

**Lời giải:** `orElse` đánh giá fallback trước lời gọi dù Optional có giá trị, có thể tăng chi phí/I/O/số lần gọi.

### Bài 13. Đổi exception sang Result

Mã cũ ném `NumberFormatException`, mã mới trả `Err(INVALID_NUMBER)`. Có gọi là refactor thuần túy không?

**Lời giải:** Không, vì **kiểu và đường xử lý lỗi** đổi. Có thể là cải tiến mong muốn nhưng cần thay đổi contract và test caller.

### Bài 14. Sửa aliasing có giữ semantics không?

Mã cũ trả `backingList`, mã mới trả `new ArrayList<>(backingList)`.

**Lời giải:** Không nếu caller được phép mutate list để làm thay đổi state của service. Nội dung ban đầu bằng nhau chưa đủ.

### Bài 15. `unmodifiableList(original)` là snapshot bất biến chứ?

**Lời giải:** Không. Đây là view không thể sửa qua wrapper, nhưng sửa `original` vẫn thay nội dung quan sát từ view. Muốn snapshot cấu trúc, copy trước; với phần tử mutable cần xem bất biến sâu.

### Bài 16. Tính kết hợp số thực

Với `a=1e16, b=-1e16, c=1.0`, hai nhóm `(a+b)+c` và `a+(b+c)` có bằng nhau không?

**Lời giải:** Không: thường là `1.0` và `0.0` trong IEEE 754 `double`. Đổi nhóm không phải một phép thế hợp lệ bit-for-bit.

### Bài 17. Không đóng `Files.lines` có rủi ro gì?

**Lời giải:** Stream này có nguồn gắn tài nguyên file. Cần dùng `try-with-resources` hoặc một API quản lý ownership tương đương, tránh bỏ sót đóng resource khi lỗi hoặc hoàn tất.

### Bài 18. `parallelStream` với shared ArrayList

```java
List<Integer> output = new ArrayList<>();
numbers.parallelStream().forEach(output::add);
```

**Lời giải:** Có race vì `ArrayList` không bảo đảm thêm phần tử từ nhiều thread không đồng bộ. Dùng `collect(Collectors.toList())` hoặc chiến lược tích lũy đúng hợp đồng.

### Bài 19. Shadow execution nào nguy hiểm?

Chạy cả legacy và refactored để **cùng gửi email thật**.

**Lời giải:** Có thể gửi hai email. Shadow chỉ nên so quyết định thuần hoặc chạy trong môi trường cách ly không phát sinh hiệu ứng thật.

### Bài 20. Tại sao tính kết quả một lần có thể khác hai lần?

Hàm `nextId()` cập nhật bộ đếm. Đổi hai lời gọi thành một rồi dùng lại kết quả.

**Lời giải:** Thay số lần mutation và ID trả về, nên không tương đương. CSE chỉ an toàn khi có chứng cứ về tính thuần và điều kiện quan sát.

### Bài 21. Snapshot catalog và tồn kho

`ensureStock` thuần kết luận còn đủ hàng trên snapshot. Có thể ghi đơn ngay mà không kiểm tra xung đột không?

**Lời giải:** Không. Tồn kho thật có thể đổi do giao dịch khác. Boundary cần transaction/conditional update/version và chính sách xử lý conflict.

### Bài 22. Các bước hợp thành thuần có đổi thứ tự được không?

`map(f).map(g)` có thể gộp thành `map(f.andThen(g))` theo luật khi callback hợp lệ, nhưng có thể đảo `g` trước `f` không?

**Lời giải:** Không nói chung. Functor composition giữ thứ tự `f` rồi `g`; nó không có tính giao hoán.

### Bài 23. Phân biệt value equality và reference identity

Hai object `Money(100)` khác tham chiếu có thể `equals` true. Một cache làm cả hai lời gọi trả cùng instance.

**Lời giải:** Value có thể giữ nguyên, nhưng `==` có thể khác; nếu identity thuộc contract thì phải kiểm tra hoặc không cache theo cách ấy.

### Bài 24. Thiết kế comparator của differential test

Hệ thống trả danh sách lỗi có thứ tự, ghi audit và ném lỗi có mã. Chỉ so số phần tử đầu ra có đủ không?

**Lời giải:** Không. Cần so nội dung/thứ tự đầu ra, lỗi theo hợp đồng và audit trace; có thể thêm trạng thái database nếu đó là quan sát của hệ thống.

### Bài 25. Khi lỗi xuất hiện trên production nhưng test cùng input không tái hiện?

**Lời giải:** Xác minh snapshot dữ liệu, cấu hình, thời điểm đọc, locale/timezone, concurrent updates, transaction và các dependency ẩn. “Cùng text input” chưa chắc là **cùng trạng thái môi trường**.

### Bài 26. Một refactor làm latency p99 tăng mạnh

Kết quả và trace vẫn bằng nhau. Có thể coi triển khai đạt yêu cầu không?

**Lời giải:** Phụ thuộc contract SLA và giới hạn tài nguyên. Tương đương giá trị không xóa yêu cầu hiệu năng; đo và đánh giá riêng với tải đại diện.

## 35. Ma trận chấp nhận cho bài lab

Với `GradualRefactorDemo`, catalog gồm `BOOK-1`, `PEN`, `HUGE`:

| ID | Input | Quan sát cần đối chiếu |
| --- | --- | --- |
| T01 | Lô rỗng | Báo cáo rỗng, total `0`, trace rỗng |
| T02 | `BOOK-1`, quantity `2` | Nhận dòng, subtotal `2000`, trace `start/accept` |
| T03 | SKU `null` | `reject:SKU` và tiếp tục |
| T04 | SKU chỉ khoảng trắng | `reject:SKU` |
| T05 | Quantity `null` | `reject:QTY` |
| T06 | Quantity `"abc"` | `reject:QTY` |
| T07 | Quantity `"0"` | `reject:QTY` |
| T08 | Quantity `"-1"` | `reject:QTY` |
| T09 | Quantity `"1001"` | `reject:QTY` |
| T10 | SKU không có trong catalog | `reject:NOT_FOUND` |
| T11 | `BOOK-1`, quantity `"6"` | `reject:STOCK` |
| T12 | `PEN`, quantity `"3"` | Nhận dòng, subtotal `750` |
| T13 | Hai dòng có cùng ID | Không tự khử trùng; giữ cả hai nếu hợp lệ |
| T14 | Một dòng hợp lệ rồi dòng tràn | Giữ prefix audit; cùng exception class |
| T15 | Nhiều lỗi trong cùng dòng | Chỉ báo lỗi đầu theo thứ tự kiểm tra |
| T16 | 200 lô sinh bằng seed cố định | Đối chiếu report/error/trace |

Đây là **test matrix cho ví dụ**, không thay thế kiểm thử transaction/database của sản phẩm thật. Khi đổi chính sách, phải cập nhật expected observations với lý do rõ ràng.

### Nếu test thất bại, nên làm gì?

1. Ghi **case tối thiểu, input và seed**.
2. So từng lớp: `Report`, `exception`, `auditTrace`.
3. Xác định đầu ra khác trước hay trace khác trước.
4. Tìm bước refactor gần nhất tạo khác biệt.
5. Sửa hoặc hoàn tác **một thay đổi**.
6. Bổ sung test hồi quy từ phản ví dụ.
7. Chỉ sau khi tương đương, mới tiếp tục đổi bước kế tiếp.

## 36. Checklist đánh giá trước khi chấp nhận refactor

1. **Đã phân biệt refactor, bug fix và thay đổi nghiệp vụ chưa?**
2. **Đã xác định miền input và snapshot môi trường chưa?**
3. **Hợp đồng giá trị/format/thứ tự có được ghi lại không?**
4. **Có ghi error class/code/cause cần giữ không?**
5. **Có xác định error precedence trong nhiều lỗi đồng thời không?**
6. **Có so thứ tự và số lần audit/I/O cần thiết không?**
7. **Có kiểm tra prefix trace khi exception xảy ra giữa lô không?**
8. **Có kiểm tra mutation của input/caller-visible state không?**
9. **Có người sở hữu transaction, DB connection và resource không?**
10. **Có giữ hợp đồng timeout/termination và cleanup không?**
11. **Có biết caller dựa reference identity hoặc mutable collection không?**
12. **Có kiểm tra null, rỗng, negative, duplicate và boundary không?**
13. **Có xét overflow, `Math.addExact`, `double`, rounding không?**
14. **Có giữ thứ tự stage và short-circuit tương ứng không?**
15. **Có tránh đổi `.orElseGet` thành `.orElse` sai ngữ nghĩa không?**
16. **Có hiểu `Stream` lười và terminal nào chạy callback không?**
17. **Có tránh dùng `peek`/`map` cho audit bắt buộc không?**
18. **Có bảo đảm `reduce` dùng identity và phép kết hợp hợp lệ không?**
19. **Có định nghĩa duplicate-key policy khi dùng collector không?**
20. **Có phân biệt snapshot, view và immutable deep object không?**
21. **Có tránh chạy song song callback có shared mutable state không?**
22. **Có test riêng các điều kiện concurrency nếu contract cần không?**
23. **Có đóng `Files.lines`/I/O bằng ownership rõ ràng không?**
24. **Có tách vùng tính thuần khỏi hiệu ứng khi khả thi không?**
25. **Có dùng tên hàm và value object để giảm logic ẩn không?**
26. **Có tránh abstraction quá phức tạp, lambda lồng sâu khó hiểu không?**
27. **Có characterization và differential tests với nhiều ca biên không?**
28. **Có property generator và shrinking cho case khó không?**
29. **Có chắc shadow execution không ghi hiệu ứng hai lần không?**
30. **Có đo latency/allocation/heap theo tải đại diện không?**
31. **Có giới hạn phạm vi thay đổi để dễ rollback không?**
32. **Có ghi các thay đổi contract được cố ý chấp thuận không?**
33. **Có theo dõi production và cảnh báo khi tỷ lệ lỗi đổi không?**
34. **Có test integration/transaction sau khi refactor thuần không?**
35. **Có thể giải thích vì sao bản mới tốt hơn ngoài “ít dòng code” không?**

## 37. Tổng kết: functional là một công cụ giảm rủi ro, không phải đích hình thức

Một chiến lược đáng nhớ:

```text
1. Đo hành vi cũ và viết contract.
2. Ghi characterization tests.
3. Tạo seam cho phụ thuộc ngoài.
4. Tách một pure decision nhỏ.
5. Giữ shell sở hữu audit, I/O và thứ tự.
6. Chạy differential tests trên cùng snapshot.
7. Mở rộng từng lát, đánh giá hiệu năng riêng.
8. Thay đổi nghiệp vụ có chủ đích trong một bước riêng.
```

**Điểm cốt lõi:** từ một đoạn mệnh lệnh dài, ta có thể tạo các hàm nhỏ, thuần, bất biến và dễ hợp thành mà **không đánh đổi tính đúng**. Nhưng **bảo toàn hành vi quan sát được** không chỉ là giữ return value. Nó còn gồm lỗi, thứ tự và số lần tác dụng phụ, trạng thái cuối, ownership của resource, ngữ nghĩa số học và những điều kiện đồng thời mà hệ thống hứa với người dùng.

Một `for` ở tầng điều phối có thể vẫn là lựa chọn tốt nếu nó giữ transaction và audit rõ ràng. `map`, `flatMap`, `collect`, immutable data và Result hữu ích khi chúng mô hình hóa đúng quy tắc và giúp kiểm thử dễ hơn, chứ không phải vì chúng có vẻ “functional” hơn. Khi biết **tách một phép tính thuần tại một thời điểm, dùng cùng dữ liệu để so cả giá trị lẫn hiệu ứng, và công bố riêng mọi thay đổi contract**, đội ngũ có thể hiện đại hóa mã mệnh lệnh theo hướng lập trình hàm một cách có kiểm soát, dễ đọc và có cơ sở kỹ thuật.
