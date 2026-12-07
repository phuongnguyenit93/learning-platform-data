# Pattern matching và switch khi xử lý các biến thể dữ liệu

## Mục tiêu học tập

Khi thiết kế phần mềm theo tư duy **lập trình hàm** (Functional Programming), một giá trị có thể thuộc **một trong nhiều biến thể**: thanh toán được chấp nhận, bị từ chối hoặc đang chờ xác nhận; phép phân tích cú pháp trả dữ liệu hợp lệ hoặc lỗi; yêu cầu giao hàng có thể được giao tận nơi hoặc nhận tại điểm lấy hàng. Thay vì biểu diễn các trường hợp bằng chuỗi trạng thái và nhiều trường có thể `null`, Java hiện đại cho phép mô hình hóa chúng bằng **sealed interface**, **record** và xử lý bằng **pattern matching cho `switch`**.

Điểm mạnh không chỉ là ít mã `instanceof` và ép kiểu hơn. Khi kết hợp mô hình dữ liệu có kiểu với **switch expression bao phủ đầy đủ các nhánh**, ta có thể biến việc xử lý biến thể thành các hàm rõ đầu vào–đầu ra, dễ kiểm tra tính đầy đủ và dễ mở rộng có kiểm soát.

Sau bài học, người học có thể:

- Phân biệt **kiểu tích** (*product type*) và **kiểu tổng** (*sum type*, hay biến thể dữ liệu).
- Dùng `record` và `sealed interface` để mô tả các trạng thái loại trừ nhau bằng kiểu Java.
- Viết `switch expression` với **type pattern**, **record pattern**, nhánh có điều kiện `when` và `yield`.
- Giải thích **exhaustiveness** (bao phủ đầy đủ), **dominance** (nhánh bị che khuất), phạm vi biến pattern và cách xử lý `null`.
- Đọc và viết các phép biến đổi thuần từ biến thể dữ liệu sang kết quả, đồng thời đặt I/O ở ranh giới phù hợp.
- Nêu đúng giới hạn về phiên bản Java, generic type erasure, dữ liệu có thể thay đổi và những trường hợp chưa thể xử lý chỉ bằng pattern matching.
- Kiểm thử các nhánh nghiệp vụ và nhận biết khi nào cần trả `Result`/`Either` thay vì chỉ `boolean`.

> **Phiên bản:** Các ví dụ dùng **Java 21 trở lên**, nơi *pattern matching for switch* (JEP 441) và *record patterns* (JEP 440) đã là tính năng chính thức. `switch expression` có từ Java 14; `record` chính thức từ Java 16; `sealed` và pattern matching cho `instanceof` chính thức từ Java 17/16 tương ứng. Nếu đang chạy Java 17, không sao chép nguyên ví dụ `case Type x ->` hoặc `case Record(...) ->` của bài này mà kỳ vọng biên dịch bằng chế độ thông thường.

## 1. Bài toán: khi một giá trị có nhiều hình dạng hợp lệ

Giả sử hệ thống xử lý thanh toán và có ba kết quả:

1. **Thành công**: có mã đơn và số tiền đã chấp nhận.
2. **Từ chối**: có lý do để thông báo.
3. **Đang chờ**: có mã tra cứu để kiểm tra tiếp.

Một mô hình dùng chung một class với nhiều trường tùy chọn có thể trông như sau:

```java
final class PaymentResponse {
    String status;         // "approved", "declined", "pending"
    String orderId;        // Có thể null.
    Long amountCents;      // Có thể null.
    String rejectionCode;  // Có thể null.
    String ticketId;       // Có thể null.
}
```

Hệ thống phải tự bảo đảm rằng khi `status = "approved"` thì `orderId` và `amountCents` có dữ liệu, còn `rejectionCode` và `ticketId` không mang giá trị sai. Kiểu Java ở trên **không biểu diễn các ràng buộc ấy**, vì mọi kết hợp trường vẫn có thể được tạo.

Ví dụ trạng thái không hợp lý:

```text
status = "approved"
orderId = null
amountCents = null
rejectionCode = "CARD_EXPIRED"
ticketId = "t-123"
```

Một hướng tốt hơn là để mỗi biến thể có **đúng dữ liệu nó cần**, và để kiểu ngôn ngữ hỗ trợ việc kiểm tra đủ nhánh khi xử lý:

```text
PaymentResult
    ├── Approved(orderId, amountCents)
    ├── Declined(reason)
    └── Pending(ticketId)
```

Tư duy này gắn với **algebraic data types**: kiểu tổng biểu diễn lựa chọn giữa các trường hợp; mỗi trường hợp có thể chứa một kiểu tích gồm nhiều thành phần.

### 1.1. Kiểu tích và kiểu tổng

- **Kiểu tích:** một giá trị có đồng thời nhiều thành phần, ví dụ `Address(street, city)` hoặc `Approved(orderId, amountCents)`.
- **Kiểu tổng:** một giá trị thuộc **một trong nhiều biến thể**, ví dụ `Approved | Declined | Pending`.
- **Lồng ghép:** một biến thể của kiểu tổng thường chứa một record, và record lại có thể chứa các biến thể khác.

Java không có cú pháp kiểu tổng giống nhau ở mọi ngôn ngữ FP, nhưng kết hợp **sealed hierarchy + record** giúp mô phỏng cách biểu diễn này một cách tự nhiên.

## 2. Java 21 cung cấp những mảnh ghép nào?

Trước khi viết ví dụ lớn, hãy phân biệt các công cụ:

| Công cụ | Vai trò | Ví dụ |
| --- | --- | --- |
| `record` | Nhóm các trường thành một giá trị dữ liệu có constructor, accessors, `equals`, `hashCode`, `toString` | `record Point(int x, int y) {}` |
| `sealed interface/class` | Giới hạn các kiểu trực tiếp được phép kế thừa/triển khai | `sealed interface Result permits Ok, Err {}` |
| `instanceof` pattern | Kiểm tra kiểu và khai báo biến cùng lúc | `if (x instanceof String s) ...` |
| `switch expression` | Trả một giá trị từ các nhánh, có thể bắt compiler kiểm tra tính đầy đủ | `return switch(x) { ... };` |
| Type pattern trong `switch` | Chọn nhánh theo kiểu runtime, rồi dùng biến đã thu hẹp | `case Approved a -> ...` |
| Record pattern trong `switch` | Tháo cấu trúc record trực tiếp | `case Approved(String id, long amount) -> ...` |
| Guard `when` | Thêm điều kiện vào một nhánh pattern | `case Approved a when a.amountCents() > 0 -> ...` |

`record` là cách ngắn gọn để khai báo class mang dữ liệu, nhưng không có nghĩa toàn bộ đồ thị object tự động bất biến sâu. Một record chứa `List` mutable vẫn có thể thấy danh sách bị sửa thông qua tham chiếu.

`sealed` cũng không tự bảo đảm một chương trình chỉ có vài object. Nó kiểm soát **những class/record nào được phép triển khai trực tiếp** một kiểu, giúp compiler biết phạm vi các biến thể đã khai báo.

### 2.1. Biểu thức thay vì chuỗi câu lệnh ép kiểu

Cách cũ thường yêu cầu:

```java
if (result instanceof Approved) {
    Approved approved = (Approved) result;
    return approved.orderId();
} else if (result instanceof Declined) {
    return "Từ chối";
} else {
    return "Đang chờ";
}
```

Pattern matching cho `instanceof` giảm việc ép kiểu:

```java
if (result instanceof Approved approved) {
    return approved.orderId();
}
```

Pattern matching cho `switch` cho phép diễn đạt **toàn bộ phép phân loại** bằng một biểu thức trả giá trị, thay vì tự ghép nhiều `if`.

## 3. Mô hình hóa kiểu tổng bằng sealed interface và record

Ví dụ sau dùng ba biến thể rõ nghĩa:

```java
enum RejectReason {
    OUT_OF_STOCK,
    INVALID_PAYMENT,
    EXPIRED
}

sealed interface PaymentResult
    permits Approved, Declined, Pending {
}

record Approved(
    String orderId,
    long amountCents
) implements PaymentResult {
}

record Declined(
    RejectReason reason
) implements PaymentResult {
}

record Pending(
    String ticketId
) implements PaymentResult {
}
```

Mỗi giá trị `PaymentResult` hợp lệ ở mức kiểu phải thuộc một trong các class được phép (hoặc biến thể con do một nhánh `sealed`/`non-sealed` mở tiếp, nếu thiết kế hierarchy như vậy). Trong mẫu này, cả ba record đều là `final` ngầm định, nên tập nhánh được đóng.

Giả sử:

```java
PaymentResult first = new Approved("ord-100", 125_000L);
PaymentResult second = new Declined(RejectReason.EXPIRED);
PaymentResult third = new Pending("ticket-9");
```

Không thể đọc `amountCents()` trực tiếp từ `PaymentResult` vì không phải mọi biến thể đều có trường đó. Đây là **giới hạn đúng đắn do kiểu áp đặt**: mã phải xác định biến thể trước.

### 3.1. record là mô hình dữ liệu, không phải quy tắc xác thực hoàn chỉnh

Record sinh constructor và accessor, nhưng các giá trị như `new Approved(null, -1)` vẫn có thể được tạo nếu không bổ sung kiểm tra. Có thể dùng *compact constructor*:

```java
record Approved(
    String orderId,
    long amountCents
) implements PaymentResult {
    Approved {
        java.util.Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("orderId rỗng");
        }
        if (amountCents < 0) {
            throw new IllegalArgumentException("amountCents âm");
        }
    }
}
```

Đoạn trên là **phiên bản thay thế** cho khai báo `Approved` ban đầu, không phải khai báo thứ hai dùng đồng thời trong cùng tệp.

Trong hệ thống cần mô hình hóa lỗi đầu vào bằng `Result/Validation`, có thể dùng factory kiểm tra và trả biến thể thành công/thất bại, thay vì để exception lan ra ngoài. Record chỉ giúp biểu diễn dữ liệu, không tự quyết định chính sách lỗi.

### 3.2. Sealed không có nghĩa mọi biến thể đều là record

Một loại trực tiếp triển khai sealed interface phải tuân thủ các quy tắc `final`, `sealed` hoặc `non-sealed` tùy kiểu khai báo. Ví dụ:

```java
sealed interface Event permits SimpleEvent, ExtensibleEvent {}

final class SimpleEvent implements Event {}

non-sealed class ExtensibleEvent implements Event {}
```

Với `ExtensibleEvent` là `non-sealed`, những subclass khác có thể tồn tại. Compiler có thể coi một case bao phủ toàn bộ `ExtensibleEvent`, nhưng **không thể liệt kê mọi subclass cụ thể của nó** nếu miền đã được mở.

Để dùng switch exhaustive theo những trường hợp nghiệp vụ đóng rõ ràng, sealed hierarchy với các nhánh cuối `final`/record thường dễ suy luận hơn.

## 4. Switch expression: biến một lựa chọn thành một giá trị

Một `switch expression` có **giá trị kết quả**, nên đặc biệt phù hợp cho hàm thuần `PaymentResult → String`:

```java
static String summary(PaymentResult result) {
    return switch (result) {
        case Approved a ->
            "Duyệt: " + a.orderId();

        case Declined d ->
            "Từ chối: " + d.reason();

        case Pending p ->
            "Đang xử lý: " + p.ticketId();
    };
}
```

Khi gọi:

```java
summary(new Approved("ord-100", 125_000L));
// "Duyệt: ord-100"

summary(new Declined(RejectReason.EXPIRED));
// "Từ chối: EXPIRED"
```

Ở mỗi nhánh, `a`, `d` hoặc `p` là **biến pattern đã được compiler thu hẹp kiểu**. Ta không cần ép kiểu thủ công.

Lưu ý `return switch (...) { ... };` có cả:

- `return` để trả kết quả của phương thức.
- `switch` là **một biểu thức** dùng để tính giá trị.
- Dấu `;` kết thúc biểu thức Java.

### 4.1. Exhaustiveness: vì sao không cần default?

Trong ví dụ trên, `PaymentResult` là sealed interface với chính ba implementation cuối cùng `Approved`, `Declined` và `Pending`. Compiler biết rằng ba nhánh kiểu này bao phủ tất cả biến thể **khác null** của tập được khai báo. Vì vậy, `switch expression` có thể biên dịch **không cần `default`**.

Khi thêm một loại `Refunded` và khai báo nó trong `permits`, những switch chưa xử lý loại mới thường sẽ **báo lỗi biên dịch** trong một lần build lại tương thích. Đây là lợi ích lớn khi phát triển một mô hình miền.

Không nên coi tính đầy đủ của switch là bằng chứng dữ liệu đã hợp lệ về mặt nghiệp vụ: `Approved` vẫn có thể mang số tiền sai nếu không xác thực; switch chỉ phân loại **biến thể kiểu**, không kiểm tra mọi invariant.

### 4.2. Vì sao default đôi khi làm mất một tín hiệu quan trọng?

```java
static String message(PaymentResult result) {
    return switch (result) {
        case Approved a -> "Thành công";
        case Declined d -> "Từ chối";
        default -> "Không xác định";
    };
}
```

Đoạn này có thể chạy với `Pending`, nhưng nếu về sau thêm một biến thể mới, nhánh `default` cũng âm thầm nuốt trường hợp đó. Khi yêu cầu của ứng dụng là **xử lý tường minh mỗi biến thể**, tránh `default` trên hierarchy đóng để compiler giúp phát hiện chỗ chưa cập nhật.

Không có quy tắc cấm `default` tuyệt đối. Nếu đầu vào thật sự là `Object` hoặc miền kiểu mở, default có thể là một quyết định đúng, miễn được thiết kế và kiểm thử có chủ đích.

### 4.3. Exhaustiveness ở runtime vẫn có giới hạn tiến hóa binary

Nếu class/hierarchy ở runtime bị thay đổi không tương thích với giả định của mã đã biên dịch (chẳng hạn một biến thể mới xuất hiện do phối hợp các phiên bản thư viện khác nhau), switch exhaustive cũ có thể không khớp bất kỳ nhánh nào và phát sinh ngoại lệ runtime như `MatchException`. Do đó, vẫn cần quản lý tương thích binary, version và việc triển khai đồng bộ; **compiler không bảo đảm môi trường runtime không bao giờ đổi**.

## 5. Type pattern: xử lý từng biến thể và tự thu hẹp kiểu

Pattern matching trong switch hoạt động rõ nhất khi biến thể có dữ liệu riêng:

```java
static long approvedAmountOrZero(PaymentResult result) {
    return switch (result) {
        case Approved approved -> approved.amountCents();
        case Declined ignored -> 0L;
        case Pending ignored -> 0L;
    };
}
```

Thay vì kiểm tra `instanceof` rồi ép kiểu, mỗi nhánh giữ biến có kiểu chính xác. `approved` chỉ được dùng trong nhánh `Approved` của nó; không thể truy cập ngoài phạm vi phù hợp.

### 5.1. Kiểu pattern so với kiểu khai báo

```java
PaymentResult result =
    new Approved("ord-7", 50_000L);
```

Biến `result` có **kiểu khai báo** `PaymentResult`, nhưng runtime giữ một instance `Approved`. Pattern:

```java
case Approved approved -> ...
```

thực hiện kiểm tra kiểu runtime tương ứng và đặt tên cho đối tượng đã khớp. Nó không tạo một `Approved` mới và không tự sao chép object.

### 5.2. Phân loại dữ liệu khi kiểu đầu vào mở

Nếu đầu vào là `Object`, ta không thể biết hết mọi loại class có thể xuất hiện. Khi đó `default` thường hợp lý:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "Thiếu giá trị";
        case String text -> "Chuỗi: " + text;
        case Integer number -> "Số nguyên: " + number;
        default -> "Loại khác";
    };
}
```

`case String text` và `case Integer number` là type patterns; `default` thu nhận những instance khác như `Double`, `List`, object tùy ý.

**Lưu ý:** pattern matching không thay thế việc xác thực dữ liệu từ JSON hay API. Nó chỉ kiểm tra hình dạng lớp Java tại một mức, còn nội dung trường vẫn có thể không thỏa điều kiện nghiệp vụ.

## 6. Guard `when`: kết hợp kiểm tra kiểu với điều kiện

Đôi khi **cùng một biến thể** cần được phân loại sâu hơn theo dữ liệu của nó. Java 21 hỗ trợ **guarded pattern** với `when`:

```java
static String categorize(PaymentResult result) {
    return switch (result) {
        case Approved a when a.amountCents() >= 1_000_000L ->
            "Thanh toán lớn";

        case Approved a ->
            "Thanh toán thường";

        case Declined d ->
            "Bị từ chối: " + d.reason();

        case Pending p ->
            "Đang chờ: " + p.ticketId();
    };
}
```

Đọc nhánh thứ nhất:

1. Kiểm tra `result` có là `Approved` không.
2. Gắn biến pattern `a` cho đối tượng đã khớp.
3. Kiểm tra `a.amountCents() >= 1_000_000L`.
4. Nếu cả hai đúng, chọn nhánh `"Thanh toán lớn"`.

Nếu biến thể là `Approved` nhưng không đủ điều kiện guard, chương trình xét tiếp nhánh `case Approved a` không có guard.

### 6.1. Nhánh đặc biệt phải đứng trước nhánh tổng quát

```java
return switch (result) {
    case Approved a when a.amountCents() > 0 -> "Số tiền dương";
    case Approved a -> "Số tiền bằng 0 hoặc dữ liệu cần xem lại";
    case Declined d -> "Từ chối";
    case Pending p -> "Đang chờ";
};
```

Đặt `case Approved a` trước nhánh có guard thì nhánh guard không còn cơ hội nhận giá trị nào và compiler có thể báo lỗi **dominated case**.

Một nguyên tắc ngắn gọn: **nhánh cụ thể/được guard trước, nhánh bao quát sau**.

### 6.2. Guard có thể gây tác dụng phụ

```java
case Approved a when externalService.isPreferred(a.orderId()) -> ...
```

Dù cú pháp hợp lệ nếu kiểu và ngữ cảnh phù hợp, gọi service trong guard làm việc phân nhánh phụ thuộc I/O, có thể ném lỗi và gây độ trễ. Đặc biệt, việc sắp xếp lại nhánh làm thay đổi **có gọi service hay không**.

Trong functional core, thường tốt hơn khi **truyền dữ liệu đã được lấy ở lớp ngoài** vào một hàm quyết định, rồi dùng guard chỉ thực hiện điều kiện thuần trên dữ liệu đó.

## 7. Dominance: nhánh nào che khuất nhánh nào?

Switch pattern phải có các nhánh khả đạt. Một pattern bao quát hơn, đứng trước, có thể **che khuất** pattern phía sau.

Ví dụ không hợp lệ:

```java
// Không biên dịch: nhánh String bị che khuất bởi Object.
static String wrong(Object value) {
    return switch (value) {
        case Object anything -> "Một object";
        case String text -> "Chuỗi: " + text;
    };
}
```

`String` là một `Object`, nên mọi chuỗi đã khớp với `case Object anything` trước đó. Compiler không chấp nhận nhánh `case String text` không thể được chọn.

Đổi thứ tự:

```java
static String classifyNonNull(Object value) {
    return switch (value) {
        case String text -> "Chuỗi: " + text;
        case Object anything -> "Object khác";
    };
}
```

Với đầu vào không null, phiên bản này hợp lý. Tuy nhiên, nếu truyền `null` thì cần xét rõ chính sách `null` của switch (xem mục sau).

### 7.1. Với guard, compiler không chứng minh mọi biểu thức logic

```java
case String s when s.isBlank() -> "Rỗng hoặc khoảng trắng";
case String s -> "Chuỗi còn lại";
```

Đây là thứ tự đúng và diễn đạt rõ. Nhưng nếu viết nhiều guard có điều kiện phức tạp, compiler không phải một bộ chứng minh định lý nghiệp vụ tổng quát để kết luận mọi guard có phủ nhau hay không. Đừng dựa vào compiler để phát hiện tất cả điều kiện thừa hoặc mâu thuẫn; hãy viết test cho những điểm giao và mốc biên.

### 7.2. Quy tắc sắp xếp nhánh hữu ích

- Kiểm tra các pattern **cụ thể** trước pattern kiểu tổng quát hơn.
- Với cùng type pattern, nhánh **có `when`** thường đứng trước nhánh không guard.
- Với các pattern phân biệt rõ kiểu trong một sealed hierarchy, chọn thứ tự giúp người đọc hiểu các kết quả nghiệp vụ.
- Đưa `default` ở cuối khi miền không thể hoặc không muốn liệt kê hết.

## 8. `null` không tự được bao phủ bởi các biến thể non-null

Một câu hỏi rất quan trọng: nếu switch có đủ ba biến thể `Approved`, `Declined` và `Pending`, truyền `null` thì sao?

Theo quy tắc thông thường của pattern matching switch trong Java 21, nếu không có nhánh `case null` phù hợp, switch trên `null` **ném `NullPointerException`**. Exhaustiveness với sealed hierarchy nói về các biến thể của giá trị **khác null**; không có nghĩa `null` là một biến thể tự động được xử lý.

Có thể xử lý rõ:

```java
static String safeSummary(PaymentResult result) {
    return switch (result) {
        case null -> "Chưa có kết quả thanh toán";
        case Approved a -> "Đã duyệt " + a.orderId();
        case Declined d -> "Bị từ chối: " + d.reason();
        case Pending p -> "Đang chờ: " + p.ticketId();
    };
}
```

Nếu hợp đồng chương trình **không cho phép null**, cách khác là kiểm tra sớm:

```java
static String nonNullSummary(PaymentResult result) {
    java.util.Objects.requireNonNull(result, "result");

    return switch (result) {
        case Approved a -> "Đã duyệt";
        case Declined d -> "Từ chối";
        case Pending p -> "Đang chờ";
    };
}
```

### 8.1. `default` không mặc nhiên xử lý `null` như một biến thể bình thường

Một sai lầm là nghĩ `default` tự làm mọi trường hợp `null` an toàn. Với các switch thông thường, khi không có case null, đầu vào `null` vẫn có thể gây `NullPointerException` trước khi thực hiện một nhánh mặc định. Hãy dùng `case null` nếu null là giá trị hợp lệ phải xử lý, hoặc từ chối null rõ ràng ở ranh giới.

### 8.2. null có thể có ý nghĩa nghiệp vụ, nhưng không phải lựa chọn duy nhất

Nếu cần phân biệt **chưa có kết quả**, **đang xử lý**, và **đã có kết quả**, thiết kế một biến thể dữ liệu riêng thường rõ hơn việc âm thầm dùng `null`:

```java
record NotRequested() implements PaymentResult {}
```

Muốn thêm biến thể này phải sửa khai báo `permits`, điều chỉnh `switch` tương ứng và xác định rõ nghiệp vụ. Đoạn trên **chỉ là phác thảo một biến thể bổ sung**, không ghép vào chương trình ví dụ ba biến thể mà chưa sửa hierarchy.

## 9. Record pattern: tháo cấu trúc dữ liệu ngay tại nhánh

Record pattern giúp lấy **các thành phần của record** mà không cần gọi từng accessor sau khi khớp.

Thay vì:

```java
case Approved approved ->
    approved.orderId() + ": " + approved.amountCents()
```

Java 21 cho phép:

```java
case Approved(String id, long amount) ->
    id + ": " + amount
```

Một hàm đầy đủ:

```java
static String details(PaymentResult result) {
    return switch (result) {
        case Approved(String id, long amount) ->
            "Đã duyệt " + id + ", " + amount + " xu";

        case Declined(RejectReason reason) ->
            "Không duyệt: " + reason;

        case Pending(String ticket) ->
            "Đang xử lý: " + ticket;
    };
}
```

Ở nhánh `Approved(String id, long amount)`, Java kiểm tra input thuộc record `Approved` rồi **phân rã** các thành phần theo vị trí và kiểu.

### 9.1. So sánh type pattern và record pattern

| Type pattern | Record pattern | Đánh đổi |
| --- | --- | --- |
| `case Approved a` | `case Approved(String id, long amount)` | Type pattern giữ cả object; record pattern lấy trực tiếp thành phần |
| `a.orderId()` | `id` | Bớt accessor trong nhánh |
| Có thể gọi mọi phương thức của `a` | Thường chỉ dùng biến đã phân rã | Chọn theo nhu cầu thao tác |
| Giúp nhánh ngắn khi cần cả object | Giúp nhánh ngắn khi chủ yếu đọc các trường | Không có cú pháp nào luôn tốt hơn |

Đừng cố dùng record pattern nếu biểu thức trở nên dài hoặc khó hiểu. Với record nhiều trường, `case Approved a` và accessor có tên có thể rõ hơn việc đưa hàng loạt thành phần vào phần đầu nhánh.

### 9.2. Record pattern không thay đổi dữ liệu

Phân rã record không tạo ra một object miền mới và không sửa dữ liệu. Nó chỉ đưa các giá trị thành phần ra thành biến để dùng trong phạm vi nhánh. Tuy nhiên, nếu thành phần là một object mutable, biến nhận được vẫn có thể tham chiếu đến object đó.

### 9.3. Record pattern có thể có quy tắc khớp theo giá trị thành phần

Một record pattern với các kiểu thành phần cụ thể có thể **không khớp** nếu một thành phần tham chiếu là `null` và pattern lồng nhau yêu cầu một kiểu object. Vì vậy, khi dùng pattern lồng sâu, cần cân nhắc nhánh dự phòng cho biến thể record chưa đáp ứng hình dạng mong đợi.

## 10. Record pattern lồng nhau: xử lý cấu trúc dữ liệu sâu

Giả sử yêu cầu giao hàng có thể là giao tận nhà hoặc lấy tại cửa hàng. Giao tận nhà chứa người nhận; người nhận chứa địa chỉ.

```java
record Address(String city, String country) {}

record Recipient(String name, Address address) {}

sealed interface Delivery
    permits HomeDelivery, StorePickup {}

record HomeDelivery(Recipient recipient) implements Delivery {}

record StorePickup(String storeCode) implements Delivery {}
```

Ta có thể phân loại trực tiếp theo cấu trúc:

```java
static String deliveryLabel(Delivery delivery) {
    return switch (delivery) {
        case HomeDelivery(
            Recipient(String name, Address(String city, String country))
        ) when "VN".equals(country) ->
            "Giao tại " + city + " cho " + name;

        case HomeDelivery home ->
            "Giao tận nơi (cần kiểm tra địa chỉ)";

        case StorePickup(String storeCode) ->
            "Nhận tại cửa hàng " + storeCode;
    };
}
```

Giải thích:

1. Nhánh đầu chỉ khớp khi đó là `HomeDelivery`, bên trong có `Recipient` và `Address` phù hợp với record patterns, đồng thời guard `country.equals("VN")` đúng.
2. Nhánh thứ hai xử lý **mọi HomeDelivery còn lại**, kể cả dữ liệu lồng không khớp pattern đầu.
3. Nhánh cuối xử lý `StorePickup`.

### 10.1. Cẩn trọng với thành phần null trong record pattern

Trong pattern `Address(String city, String country)`, `String country` là một **type pattern**. Nếu thành phần `country` bằng `null`, pattern lồng đó **không khớp**; guard sẽ không được đánh giá và nhánh `case HomeDelivery home` phía sau sẽ xử lý giá trị. Điều này khác với việc trực tiếp gọi `country.equals("VN")` trên một biến có thể null bên ngoài pattern.

Ví dụ phía trên viết `"VN".equals(country)` để biểu đạt phép so sánh an toàn theo giá trị hằng. Tuy nhiên, điều thực sự giúp nhánh đầu không xử lý một `country` null là **quy tắc khớp của type pattern**, không phải riêng phép `equals`. Nếu muốn loại trừ null ngay từ lúc tạo dữ liệu, có thể kiểm tra bằng compact constructor của `Address`.

Record pattern chỉ phân rã cấu trúc đã khớp; việc xác thực đầy đủ địa chỉ (mã quốc gia, thành phố, ký tự hợp lệ) vẫn là quy tắc nghiệp vụ riêng.

### 10.2. Lồng sâu không đồng nghĩa thiết kế tốt hơn

Khi một nhánh có quá nhiều record pattern lồng nhau, khả năng đọc có thể giảm. Có thể giữ type pattern ở ngoài và chuyển điều kiện sâu sang một **pure function có tên**, chẳng hạn `isDomesticDelivery(HomeDelivery)`. Bản chất của FP là tách phép tính dễ suy luận, không phải tối đa hóa độ phức tạp của một biểu thức `switch`.

## 11. Dùng switch để viết phép biến đổi thuần

Một ứng dụng quan trọng của kiểu tổng và pattern matching là xây các **hàm xử lý từng biến thể**:

```text
render    : PaymentResult → String
auditData : PaymentResult → AuditEvent
isFinal   : PaymentResult → boolean
```

Nếu đầu vào đã có, các hàm này có thể hoàn toàn thuần: không cần database, HTTP, đồng hồ hay nguồn ngẫu nhiên.

### 11.1. Biến thể thành dữ liệu trình bày

```java
record PaymentView(
    String headline,
    String detail
) {}

static PaymentView toView(PaymentResult result) {
    return switch (result) {
        case Approved a ->
            new PaymentView(
                "Thanh toán thành công",
                "Mã đơn: " + a.orderId()
            );

        case Declined d ->
            new PaymentView(
                "Thanh toán bị từ chối",
                "Lý do: " + d.reason()
            );

        case Pending p ->
            new PaymentView(
                "Thanh toán đang chờ",
                "Mã tra cứu: " + p.ticketId()
            );
    };
}
```

Hàm trả một record trình bày; **không tự hiển thị UI, gửi email hay ghi log**. Tầng bên ngoài có thể dùng `PaymentView` cho CLI, web hoặc API, và đảm nhận I/O riêng.

### 11.2. Biến thể thành lệnh được mô tả bằng dữ liệu

```java
sealed interface FollowUp
    permits ShowReceipt, DisplayError, ScheduleCheck {}

record ShowReceipt(String orderId) implements FollowUp {}

record DisplayError(RejectReason reason) implements FollowUp {}

record ScheduleCheck(String ticketId) implements FollowUp {}
```

Hàm quyết định:

```java
static FollowUp nextAction(PaymentResult result) {
    return switch (result) {
        case Approved a ->
            new ShowReceipt(a.orderId());

        case Declined d ->
            new DisplayError(d.reason());

        case Pending p ->
            new ScheduleCheck(p.ticketId());
    };
}
```

`ScheduleCheck` là **một mô tả cần kiểm tra lại**, chưa hề tạo scheduler task; `ShowReceipt` chỉ là dữ liệu yêu cầu hiển thị biên nhận, chưa in gì cả. Đây là cách tách **functional core** khỏi **imperative shell**.

### 11.3. Thực thi nằm ở ranh giới

Một lớp ngoài có thể đọc kết quả từ API, chuyển sang `PaymentResult` đã xác thực, gọi `nextAction`, rồi diễn giải `FollowUp` qua các adapter hạ tầng. Điều cần lưu ý:

- Bộ giải mã mạng vẫn có thể thất bại.
- Lệnh được mô tả chưa chắc được thực thi thành công.
- Việc lưu, gửi, retry, bảo đảm idempotency vẫn là trách nhiệm lớp thực thi.
- Pattern matching không tự biến code có side effect thành code thuần.

## 12. Guard, nhánh mặc định và quy luật nghiệp vụ

Một switch dùng pattern có thể biểu diễn một chuỗi luật nghiệp vụ khá rõ:

```java
static String riskLabel(PaymentResult result) {
    return switch (result) {
        case Approved a when a.amountCents() > 10_000_000L ->
            "Cần kiểm tra giao dịch lớn";

        case Approved a ->
            "Mức thông thường";

        case Declined d when d.reason() == RejectReason.INVALID_PAYMENT ->
            "Rủi ro thanh toán";

        case Declined d ->
            "Từ chối vì lý do khác";

        case Pending p ->
            "Chưa đủ thông tin";
    };
}
```

Một số quyết định thiết kế:

- **Mốc ngưỡng:** cần thống nhất `>` hay `>=` và đơn vị tiền.
- **Thứ tự nhánh:** guard đặc biệt trước type pattern tổng quát.
- **Lỗi có kiểu:** lý do từ chối là `enum RejectReason`, không phải so sánh chuỗi thông báo.
- **Tính đầy đủ:** cả ba biến thể đều được bao phủ.
- **Tính thuần:** nội dung của guard và kết quả chỉ phụ thuộc dữ liệu đã truyền.

Nếu điều kiện trở thành một chính sách phức tạp, nên tách thành hàm thuần hoặc bảng quyết định có kiểm thử, thay vì nối thêm hàng chục nhánh trong cùng một switch.

## 13. Switch expression, switch statement và `yield`

Java có **switch statement** dùng để điều khiển luồng, và **switch expression** dùng để tạo một giá trị. Đây là khác biệt quan trọng khi thiết kế một hàm biến đổi.

### 13.1. Switch expression với nhánh mũi tên

```java
static int severity(PaymentResult result) {
    return switch (result) {
        case Approved a -> 0;
        case Pending p -> 1;
        case Declined d -> 2;
    };
}
```

Mỗi nhánh sinh một `int`; compiler kiểm tra switch expression có đường tạo kết quả đầy đủ.

### 13.2. Dùng `yield` khi nhánh có nhiều câu lệnh

```java
static String detailedMessage(PaymentResult result) {
    return switch (result) {
        case Approved a -> {
            String id = a.orderId().toUpperCase(
                java.util.Locale.ROOT
            );
            yield "Đơn đã duyệt: " + id;
        }

        case Declined d ->
            "Từ chối: " + d.reason();

        case Pending p ->
            "Đang chờ: " + p.ticketId();
    };
}
```

Trong nhánh block của **switch expression**, `yield` cung cấp giá trị cho biểu thức `switch`. Nó khác `return`, vốn kết thúc phương thức đang chạy.

### 13.3. Switch statement khi mục tiêu là hiệu ứng

```java
static void printStatus(PaymentResult result) {
    switch (result) {
        case Approved a ->
            System.out.println("Approved: " + a.orderId());

        case Declined d ->
            System.out.println("Declined: " + d.reason());

        case Pending p ->
            System.out.println("Pending: " + p.ticketId());
    }
}
```

Đây là switch statement có **tác dụng phụ in ra console**. Nó không sai, nhưng trong ứng dụng theo FP, thường nên để phần lõi tạo `String` hoặc `PaymentView`, rồi để lớp ngoài thực sự in hoặc gửi kết quả.

### 13.4. Fall-through: vì sao cú pháp `->` dễ suy luận?

Nhánh mũi tên `case ... ->` không tự rơi xuống thực thi nhánh tiếp theo như các dạng switch statement cổ điển dùng nhãn `case:` thiếu `break`. Điều này làm phép phân loại biến thể dễ đọc hơn và giảm nguy cơ chạy nhầm nhiều nhánh.

Khi xem code cũ, cần phân biệt `case:` truyền thống với `case ->` hiện đại; không nên tự động giả định mọi switch statement đều có hành vi fall-through.

## 14. Pattern matching và kiểu generic: giới hạn của type erasure

Trong Java, generics chủ yếu dùng **type erasure**. Không thể dùng pattern runtime tùy ý cho mọi kiểu generic cụ thể.

Ví dụ sai:

```java
// Không hợp lệ:
static String wrongGeneric(Object value) {
    return switch (value) {
        case java.util.List<String> names -> "Danh sách tên";
        default -> "Khác";
    };
}
```

Vì runtime không giữ đầy đủ tham số kiểu `String` của `List<String>`, một pattern như vậy không thể dùng để kiểm tra đáng tin cậy kiểu phần tử.

Có thể kiểm tra theo kiểu wildcard:

```java
static String listSummary(Object value) {
    return switch (value) {
        case java.util.List<?> items ->
            "Danh sách " + items.size() + " phần tử";

        case null ->
            "Không có dữ liệu";

        default ->
            "Không phải List";
    };
}
```

Nếu cần xác thực “mọi phần tử đều là String”, phải kiểm tra nội dung danh sách hoặc dùng một kiểu miền có ràng buộc mạnh hơn:

```java
static boolean allStrings(java.util.List<?> items) {
    return items.stream().allMatch(
        item -> item instanceof String
    );
}
```

Lưu ý `allMatch` trên danh sách rỗng trả true theo logic tập rỗng; nếu danh sách phải **không rỗng**, hãy kiểm tra riêng.

### 14.1. Pattern trong hierarchy generic có điều kiện về kiểu

Với sealed hierarchy generic, compiler có thể suy luận tính đầy đủ dựa trên **kiểu tham số mà giá trị switch có thể mang**, không đơn thuần đếm tên subclass. Một số nhánh có thể không tương thích với một thể hiện generic nhất định, và một số type pattern không thể kiểm tra tham số kiểu sau erasure.

Vì vậy, khi thiết kế generic ADT:

- Dùng kiểu đích rõ ràng khi cần.
- Tránh giả định có thể match trực tiếp một kiểu tham số hóa không reifiable.
- Biên dịch và kiểm thử bằng phiên bản Java thực tế của dự án.
- Ưu tiên các biến thể đơn giản và kết quả không bị lẫn trách nhiệm runtime typing với xác thực dữ liệu.

## 15. So sánh với enum, if/else và polymorphism

Không phải mọi tình huống đều cần sealed interface và record pattern.

| Cách biểu diễn | Khi phù hợp | Giới hạn đáng chú ý |
| --- | --- | --- |
| `enum` + switch | Một tập nhãn hữu hạn **không cần payload riêng** | Muốn dữ liệu khác nhau cho từng nhãn phải thiết kế thêm |
| `sealed interface` + record | Các trường hợp có payload khác nhau, cần exhaustive xử lý | Thêm biến thể có thể yêu cầu cập nhật nhiều consumer |
| `if/else` + `instanceof` | Ít nhánh, cần hỗ trợ Java cũ hoặc điều kiện đơn giản | Dễ quên nhánh, lặp kiểm tra/ép kiểu |
| Đa hình bằng phương thức ảo | Mỗi biến thể tự cung cấp một hành vi gắn với nó | Thêm một phép xử lý mới có thể đòi sửa nhiều class |
| Visitor pattern | Cần mở rộng cách xử lý qua interface, đặc biệt với phiên bản Java cũ | Nhiều boilerplate, phải tổ chức rõ khả năng mở rộng |

### 15.1. Enum khi không có dữ liệu riêng

```java
enum JobState {
    CREATED, RUNNING, DONE
}

static String label(JobState state) {
    return switch (state) {
        case CREATED -> "Mới tạo";
        case RUNNING -> "Đang chạy";
        case DONE -> "Hoàn tất";
    };
}
```

Với ba nhãn đơn giản, `enum` dễ hiểu hơn một sealed hierarchy ba record rỗng. Khi từng trạng thái có **dữ liệu riêng** — ví dụ `Running(progress)` hay `Done(result)` — kiểu tổng dùng record có thể diễn đạt tốt hơn.

### 15.2. Đa hình so với switch bên ngoài

Nếu mọi biến thể phải có phương thức `render()`, có thể đặt vào interface rồi override ở từng class. Nhưng nếu ứng dụng cần nhiều cách diễn giải (UI, logging, CSV, analytics, audit), việc gom logic trình bày vào lớp miền có thể tạo phụ thuộc khó bảo trì.

Pattern switch cho phép giữ dữ liệu miền nhỏ, rồi viết **nhiều hàm giải mã/biến đổi từ bên ngoài**:

```text
toView(result)
toAuditEvent(result)
toCsvRow(result)
toMetricLabel(result)
```

Đánh đổi của mô hình này: **thêm biến thể** cần cập nhật các hàm xử lý exhaustive. Đổi lại, **thêm phép xử lý mới** thường chỉ cần viết một hàm mới. Chọn hướng phù hợp với loại thay đổi thường xảy ra trong dự án.

## 16. Kiểm thử tính đầy đủ và các bất biến

Compiler giúp phát hiện **thiếu biến thể** khi dùng sealed hierarchy và switch expression, nhưng bài kiểm thử vẫn cần kiểm tra **đúng giá trị** cho từng nhánh.

### 16.1. Bài kiểm thử độc lập bằng assertion

Giả sử các kiểu `PaymentResult` và hàm `summary` ở trên đã có:

```java
static void check(
    boolean condition,
    String message
) {
    if (!condition) throw new AssertionError(message);
}

static void testSummary() {
    check(
        summary(new Approved("o-1", 500L))
            .equals("Duyệt: o-1"),
        "Nhánh Approved"
    );

    check(
        summary(new Declined(RejectReason.EXPIRED))
            .equals("Từ chối: EXPIRED"),
        "Nhánh Declined"
    );

    check(
        summary(new Pending("t-9"))
            .equals("Đang xử lý: t-9"),
        "Nhánh Pending"
    );
}
```

Đây là **kiểm thử ba biến thể đại diện**, chưa chứng minh đúng mọi giá trị payload. Nên bổ sung kiểm tra mốc số tiền, mã rỗng, các lý do từ chối, ký tự Unicode và dữ liệu null theo hợp đồng.

### 16.2. Kiểm tra guard tại mốc biên

Với luật `amountCents >= 1_000_000L`, các ca nên gồm:

| Số tiền | Kỳ vọng |
| ---: | --- |
| `999_999` | Nhánh thông thường |
| `1_000_000` | Nhánh thanh toán lớn |
| `1_000_001` | Nhánh thanh toán lớn |

Nếu code dùng `>` thay vì `>=`, ca đúng bằng ngưỡng sẽ phát hiện sai khác. Đồng thời cần xác định đầu vào âm hoặc vượt giới hạn có được phép tạo `Approved` hay không.

### 16.3. Đảm bảo không làm thay đổi dữ liệu đầu vào

`record` giúp khuyến khích cấu trúc dữ liệu bất biến về tham chiếu thành phần, nhưng không bảo đảm bất biến sâu. Với record chứa collection mutable:

```java
record Cart(java.util.List<String> items) {}

java.util.List<String> source =
    new java.util.ArrayList<>();
source.add("A");

Cart cart = new Cart(source);
source.add("B");

System.out.println(cart.items()); // [A, B]
```

Nếu cần snapshot bất biến, có thể tạo **bản sao không sửa được**:

```java
record SafeCart(java.util.List<String> items) {
    SafeCart {
        items = java.util.List.copyOf(items);
    }
}
```

`List.copyOf` tạo một list không thể chỉnh sửa qua API chuẩn và không chứa phần tử `null`; nhưng **không tự copy sâu** các object mutable trong list. Đây là một quyết định hợp đồng dữ liệu riêng, không phải thuộc tính của `switch`.

## 17. Ví dụ tổng hợp Java 21 có thể chạy

Đặt toàn bộ mã sau trong tệp `PaymentSwitchDemo.java`, biên dịch/chạy trên JDK 21 trở lên.

```java
import java.util.Objects;

enum RejectReason {
    OUT_OF_STOCK, INVALID_PAYMENT, EXPIRED
}

sealed interface PaymentResult
    permits Approved, Declined, Pending {
}

record Approved(
    String orderId,
    long amountCents
) implements PaymentResult {
    Approved {
        Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank() || amountCents < 0) {
            throw new IllegalArgumentException(
                "Dữ liệu Approved không hợp lệ"
            );
        }
    }
}

record Declined(
    RejectReason reason
) implements PaymentResult {
    Declined {
        Objects.requireNonNull(reason, "reason");
    }
}

record Pending(
    String ticketId
) implements PaymentResult {
    Pending {
        Objects.requireNonNull(ticketId, "ticketId");
        if (ticketId.isBlank()) {
            throw new IllegalArgumentException(
                "ticketId rỗng"
            );
        }
    }
}

public class PaymentSwitchDemo {

    static String toMessage(PaymentResult result) {
        return switch (result) {
            case null -> "Chưa có kết quả";

            case Approved(String id, long cents)
                    when cents >= 1_000_000L ->
                "Thanh toán lớn: " + id;

            case Approved(String id, long cents) ->
                "Thành công: " + id + " (" + cents + " xu)";

            case Declined(RejectReason reason) ->
                switch (reason) {
                    case OUT_OF_STOCK -> "Hết hàng";
                    case INVALID_PAYMENT -> "Thanh toán không hợp lệ";
                    case EXPIRED -> "Yêu cầu đã hết hạn";
                };

            case Pending(String ticket) ->
                "Đang xác nhận: " + ticket;
        };
    }

    public static void main(String[] args) {
        PaymentResult success =
            new Approved("ord-101", 1_500_000L);
        PaymentResult refused =
            new Declined(RejectReason.EXPIRED);
        PaymentResult pending =
            new Pending("ticket-4");

        System.out.println(toMessage(success));
        System.out.println(toMessage(refused));
        System.out.println(toMessage(pending));
        System.out.println(toMessage(null));

        // Thanh toán lớn: ord-101
        // Yêu cầu đã hết hạn
        // Đang xác nhận: ticket-4
        // Chưa có kết quả
    }
}
```

Trong ví dụ:

- `PaymentResult` là kiểu tổng có ba biến thể đóng.
- `Approved`, `Declined`, `Pending` là các kiểu dữ liệu record.
- `toMessage` là hàm **thuần trong phạm vi đầu vào hợp lệ**: nó không đọc môi trường và không ghi ra ngoài.
- `main` là lớp ngoài có tác dụng phụ `System.out.println`.
- `case Approved(...) when ...` xử lý ngoại lệ nghiệp vụ theo **ngưỡng** trước.
- Các nhánh còn lại bao phủ đầy đủ các biến thể, và `case null` xử lý null tường minh.
- `switch(reason)` trên enum cũng liệt kê toàn bộ nhãn; khi thêm giá trị enum mới, compiler có thể yêu cầu cập nhật biểu thức.

### 17.1. Dòng dữ liệu qua mô hình

```mermaid
flowchart TD
    A["PaymentResult"] --> S["switch expression"]
    S --> B["Approved(id, cents)"]
    S --> C["Declined(reason)"]
    S --> D["Pending(ticket)"]
    B --> G{"cents >= ngưỡng?"}
    G -->|Có| E["Thông báo giao dịch lớn"]
    G -->|Không| F["Thông báo thành công"]
    C --> H["Thông báo lỗi cụ thể"]
    D --> I["Thông báo đang chờ"]
```

Sơ đồ minh họa cách **kiểu dữ liệu điều khiển lựa chọn** và **dữ liệu trong record quyết định nội dung** của nhánh. Mọi nhánh cuối cùng trả một `String`; lớp ngoài có thể tự quyết định cách hiển thị.

## 18. Sai lầm thường gặp

1. **“Java 17 chạy được mọi `case Type x ->` mà không bật preview.”** Sai. Pattern matching for switch chính thức từ Java 21; Java 17 chỉ có các phiên bản preview riêng và không hỗ trợ toàn bộ cú pháp Java 21.
2. **“Dùng record là mọi dữ liệu bất biến sâu.”** Sai. Record có thể chứa tham chiếu mutable; constructor cần áp đặt invariant phù hợp.
3. **“Sealed interface tự bảo đảm payload hợp lệ.”** Sai. Nó giới hạn biến thể, không kiểm tra giá trị trường.
4. **“Exhaustive switch tự xử lý null.”** Sai. Cần `case null` hoặc chính sách không nhận null; nếu thiếu case null, đầu vào null có thể gây `NullPointerException`.
5. **“Mọi nhánh switch đều cần default.”** Sai. Với hierarchy sealed đóng, không dùng default giúp compiler báo khi thêm biến thể.
6. **“Thêm default luôn làm code an toàn hơn.”** Không nhất thiết; default có thể che giấu biến thể mới chưa được thiết kế cách xử lý.
7. **“Pattern matching tạo bản sao của object.”** Sai. Type pattern chỉ khớp kiểu, record pattern phân rã giá trị; không có yêu cầu clone.
8. **“Guard có thể đặt sau một pattern bao quát.”** Có thể bị dominance vì nhánh trước đã khớp mọi giá trị của type đó.
9. **“Guard tự làm điều kiện trở nên thuần.”** Sai. Guard có thể gọi I/O, đọc thời gian hoặc gây ngoại lệ.
10. **“`case Object o` trước `case String s` là hợp lệ.”** Sai: nhánh String đã bị che khuất.
11. **“switch expression và switch statement là như nhau.”** Sai: một cái tạo giá trị, một cái thực thi lệnh; nhánh block của expression có thể cần `yield`.
12. **“Có thể kiểm tra `List<String>` đầy đủ ở runtime bằng type pattern.”** Sai trong trường hợp thông thường vì generic type erasure.
13. **“Pattern matching thay thế mọi loại validation.”** Sai. Có thể khớp class nhưng các trường vẫn sai miền giá trị.
14. **“Mọi biến thể đều phải là record.”** Sai. Sealed hierarchy có thể bao gồm class `final`/`sealed`/`non-sealed` tùy thiết kế.
15. **“Thêm nhánh mới không ảnh hưởng consumer vì đã có sealed.”** Ngược lại, tính đóng giúp compiler yêu cầu cập nhật những phép xử lý exhaustive; đó là tín hiệu tốt nhưng cần kế hoạch tiến hóa API.
16. **“Một switch có nhiều pattern là mô hình FP dù có I/O trong từng nhánh.”** Không tự động. Tư duy FP nằm ở cách quản lý dữ liệu, tính thuần và ranh giới hiệu ứng.
17. **“Record pattern lồng sâu luôn tốt hơn chia nhỏ thành các hàm.”** Không. Ưu tiên tính dễ đọc, khả năng kiểm thử và tính đúng đắn.
18. **“Kiểu tổng loại bỏ mọi lỗi runtime.”** Sai. Null, malformed input, lỗi hạ tầng, dữ liệu từ class phiên bản khác hoặc dữ liệu mutable vẫn cần được xử lý.

## 19. Bài tập thực hành

**Bài 1 — Thiết kế biến thể.** Một yêu cầu đăng ký có thể thành công với `userId`, thất bại với `errorCode` hoặc đang xác minh với `verificationId`. Hãy định nghĩa sealed interface và ba record; giải thích vì sao mô hình tốt hơn một class có tất cả trường nullable.

**Bài 2 — Type pattern.** Với `PaymentResult` của bài, viết `boolean isFinal(PaymentResult result)` trả true cho `Approved` hoặc `Declined` và false cho `Pending`. Hãy dùng switch expression không có default.

**Bài 3 — Guard.** Thêm nhánh phân loại thanh toán lớn từ `1_000_000L` trở lên. Vì sao phải đặt nhánh guarded `Approved` trước nhánh `Approved` không có guard? Test với `999_999`, `1_000_000` và `1_000_001`.

**Bài 4 — Null.** Với `summary` ở mục 4, điều gì xảy ra khi gọi `summary(null)`? Viết một biến thể dùng `case null` để trả chuỗi `"Chưa có dữ liệu"`.

**Bài 5 — Record pattern.** Thay `case Approved a -> a.orderId() + ": " + a.amountCents()` bằng record pattern và nêu phạm vi của hai biến được khai báo.

**Bài 6 — Dominance.** Tại sao `case Object x` đứng trước `case String s` trong switch trên `Object` là sai? Hãy viết thứ tự đúng kèm một `default` hoặc giải thích khi nào `case Object x` có thể là nhánh bao quát cuối.

**Bài 7 — Switch và yield.** Viết switch expression trả một `String`; nhánh `Approved` tính một chuỗi trung gian trong block rồi dùng `yield`. Vì sao `return` trong nhánh block không có cùng vai trò?

**Bài 8 — Record lồng.** Với `HomeDelivery(Recipient(Address(...)))`, viết một record pattern có guard nhận giao hàng ở Việt Nam và nhánh fallback cho địa chỉ thiếu. Tránh gọi `country.equals(...)` khi `country` có thể null.

**Bài 9 — Generic.** Giải thích tại sao `case List<String> xs` không phải kiểm tra kiểu runtime hợp lệ thông thường. Hãy dùng `case List<?> xs` và một phép kiểm tra từng phần tử.

**Bài 10 — Lõi thuần.** Viết `PaymentResult → PaymentView` bằng switch. Đề xuất nơi thực hiện việc ghi log và gửi email, bảo đảm hàm biến đổi không tự gọi I/O.

**Bài 11 — Enum hay sealed?** Mô hình `CREATED/RUNNING/DONE` chỉ là ba nhãn. Khi nào dùng enum là đủ? Nếu `RUNNING` có tiến độ và `DONE` có kết quả, lựa chọn nào biểu diễn rõ hơn?

**Bài 12 — Kiểm thử exhaustive.** Thêm biến thể `Refunded` vào hierarchy. Dự đoán compiler báo ở những switch nào không có default và chưa xử lý `Refunded`. Nếu một switch có default, điều gì có thể bị che giấu?

### Gợi ý đáp án

- **Bài 1:** `sealed interface RegistrationOutcome permits Registered, RegistrationFailed, Verifying {}` và ba record chứa đúng payload của từng nhánh; loại bỏ tổ hợp các trường nullable không hợp lệ theo kiểu.
- **Bài 2:** `return switch (result) { case Approved a -> true; case Declined d -> true; case Pending p -> false; };`. Nếu null được phép, bổ sung `case null` với quy tắc nghiệp vụ cụ thể.
- **Bài 3:** Guarded case phải đứng trước để không bị case tổng quát che khuất. Ba giá trị lần lượt: thường, lớn, lớn.
- **Bài 4:** Nếu không có `case null`, switch ném `NullPointerException`; thêm nhánh `case null -> "Chưa có dữ liệu"`.
- **Bài 5:** `case Approved(String id, long cents) -> id + ": " + cents`; các biến có phạm vi trong nhánh tương ứng.
- **Bài 6:** `case Object x` bao phủ String nên case String phía sau không thể đến; đặt `case String s` trước, rồi nhánh Object hoặc default ở cuối theo ngữ nghĩa cần xử lý.
- **Bài 7:** `case Approved a -> { String msg = ...; yield msg; }`. `yield` cung cấp giá trị cho switch expression, `return` kết thúc phương thức bao ngoài.
- **Bài 8:** Dùng nested record pattern rồi guard `"VN".equals(country)`; thêm `case HomeDelivery home` để giữ tính đầy đủ khi cấu trúc sâu không khớp.
- **Bài 9:** Type erasure làm mất tham số kiểu cụ thể của List tại runtime. Dùng `case List<?> xs` rồi kiểm tra `xs.stream().allMatch(x -> x instanceof String)`.
- **Bài 10:** Trả record `PaymentView` từ lõi thuần; lớp ngoài nhận kết quả để ghi log hoặc gửi email qua adapter có kiểm soát.
- **Bài 11:** Enum đủ cho tập nhãn không payload; sealed+record phù hợp khi từng trạng thái có cấu trúc dữ liệu riêng.
- **Bài 12:** Những switch expression exhaustive phải thêm case mới khi biên dịch lại; default có thể tiếp nhận `Refunded` mà không buộc tác giả xem xét ý nghĩa của nó.

## Kết luận

**Pattern matching trong `switch` kết hợp với `sealed interface` và `record` giúp Java biểu diễn và xử lý dữ liệu nhiều biến thể một cách tường minh.** Sealed hierarchy mô tả những khả năng được phép; record mang payload cho từng trường hợp; type pattern và record pattern thu hẹp kiểu, tháo cấu trúc; `when` xử lý điều kiện riêng; switch expression biến toàn bộ phép phân loại thành một giá trị. Tính **exhaustive** hỗ trợ bảo trì khi mô hình thay đổi, còn **dominance** giúp tránh nhánh không thể đạt.

Trong tư duy lập trình hàm, cách kết hợp này đặc biệt hữu ích để tạo các phép biến đổi **thuần, có kiểu và dễ hợp thành** từ một biến thể đầu vào thành dữ liệu trình bày, lỗi hoặc mô tả hành động. Nó không tự thay thế xác thực, quản lý `null`, kiểm soát trạng thái mutable hay thực thi I/O. Hãy giữ hợp đồng dữ liệu rõ ràng, xác định phạm vi các biến thể và đặt tác dụng phụ ở ranh giới phù hợp để chương trình có thể suy luận và kiểm thử một cách đáng tin cậy.
