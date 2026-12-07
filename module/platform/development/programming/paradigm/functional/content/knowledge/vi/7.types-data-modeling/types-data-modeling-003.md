# Kiểu tổng (sum type) để biểu diễn các lựa chọn loại trừ nhau

Một luồng nghiệp vụ thường có nhiều kết quả **không thể cùng xảy ra trong một lần xử lý**. Ví dụ, một yêu cầu xem trước thanh toán có thể:

- **Sẵn sàng**: dữ liệu hợp lệ và có thể tiếp tục sang bước đặt hàng.
- **Bị từ chối**: dữ liệu hoặc quy tắc nghiệp vụ không thỏa.
- **Cần xem xét thêm**: dữ liệu hợp lệ nhưng cần bước đánh giá rủi ro.

Đó không phải ba thuộc tính boolean độc lập. Đây là **ba trường hợp thay thế nhau**: tại một thời điểm, giá trị kết quả thuộc **đúng một** trường hợp.

Một mô hình dễ sai:

```java
final class CheckoutStatus {
    boolean ready;
    boolean rejected;
    boolean needsReview;

    Quote quote;
    String reason;
}
```

Nó cho phép `ready=true` **và** `rejected=true`, hoặc cả ba là `false`; thậm chí `ready=true` nhưng `quote=null`. Những trạng thái không có nghĩa xuất hiện chỉ vì kiểu dữ liệu cho phép.

Một **kiểu tổng** (*sum type*, còn gọi là *tagged union* hoặc *variant type* ở một số ngôn ngữ) mô tả trực tiếp:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

Dấu `|` có nghĩa **“một trong các phương án”**, không phải phép OR giữa ba cờ có thể bật đồng thời. Nếu mô hình và cách xây dựng được thiết kế chặt chẽ, một `CheckoutDecision` hợp lệ chứa **một payload phù hợp với đúng nhánh đang chọn**.

Bài thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu chung là hiểu tư duy lập trình hàm ở mức mô hình ngôn ngữ: hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và suy luận về tác dụng phụ. Kiểu tổng là nền tảng để diễn đạt các nhánh dữ liệu có kiểu như `Option`, `Either`, `Result`, trạng thái workflow, command và event; chúng có thể kết hợp tự nhiên với `map`, `flatMap`, pattern matching và các quy tắc nghiệp vụ thuần.

**Phiên bản sử dụng:** chương trình thực hành chính dùng **Java 8+**, không cần thư viện thứ ba. Java 8 chưa có `sealed class`, `record` hay pattern matching trong `switch`, nên ví dụ chạy độc lập dùng một lớp cơ sở đóng phạm vi xây dựng và **Visitor**. Ví dụ riêng về `sealed` dùng Java 17+, còn `switch` pattern matching hoàn chỉnh dùng Java 21+. Các đoạn ngắn khác được ghi rõ là pseudocode hoặc cần đặt vào ngữ cảnh có các kiểu minh họa.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kiểu tổng** (*sum type*) với **kiểu tích** (*product type*).
2. Đọc biểu thức `T = A | B | C` như một tập các **nhánh lựa chọn loại trừ nhau**.
3. Giải thích phép cộng và phép nhân số trường hợp của kiểu dữ liệu hữu hạn.
4. Nhận biết thiết kế dùng nhiều boolean/nullable field tạo ra **trạng thái vô nghĩa**.
5. Thiết kế một kiểu tổng có **tag/biến thể và payload riêng cho từng biến thể**.
6. Phân biệt `enum` không payload với sum type có payload khác kiểu.
7. Cài một kiểu tổng Java 8 bằng hierarchy + Visitor để xử lý đủ các nhánh.
8. Đặt invariants trong constructor/factory và giữ value object bất biến.
9. Nêu giới hạn của Java 8 so với Java 17 `sealed` và Java 21 pattern switch.
10. Phân biệt `Option<T>`, `Either<E,T>`, `Result<T,E>` là những trường hợp đặc biệt của tư duy kiểu tổng.
11. Viết hàm thuần nhận kiểu tổng và xử lý **theo nhánh**, không dựa vào `null` hay cờ chéo.
12. Thiết kế các chuyển trạng thái nghiệp vụ và lỗi có cấu trúc bằng kiểu tổng.
13. Kiểm tra tính **đầy đủ nhánh** (*exhaustiveness*) và phát hiện nhánh bị bỏ quên khi mở rộng hệ thống.
14. Nhận biết các giới hạn do serialization, versioning, Java generics và môi trường ngoài.
15. Cân nhắc tính dễ đọc, độ phức tạp loại kiểu, hiệu năng và ranh giới I/O trước khi chọn abstraction.

## 1. Hai cách ghép kiểu dữ liệu: “và” và “hoặc”

Trong mô hình dữ liệu đại số (*algebraic data types*, ADT), hai phép ghép cơ bản là:

- **Product type**: một giá trị gồm **các thành phần cùng tồn tại**. Viết `A × B`.
- **Sum type**: một giá trị là **một trong các phương án thay thế**. Viết `A + B`.

Ví dụ kiểu tích:

```text
Point = Double × Double

Một Point gồm:
  x: Double
  y: Double
```

Java:

```java
final class Point {
    final double x;
    final double y;

    Point(double x, double y) {
        this.x = x;
        this.y = y;
    }
}
```

Một `Point` có **cả** `x` và `y`; không có câu hỏi “hoặc x hoặc y”.

Ví dụ kiểu tổng:

```text
SearchOutcome
  = Found(Document)
  | NotFound(Query)
  | Failed(SearchError)
```

Ở đây chỉ có **một** nhánh kết quả cho mỗi lời gọi tìm kiếm. Nhánh `Found` mang `Document`, nhánh `NotFound` mang dữ liệu `Query`, nhánh `Failed` mang lỗi. Các nhánh **không có cùng payload**.

### Tại sao tên “sum” và “product”?

Với những kiểu hữu hạn, số giá trị có thể có được tính bằng:

\[
|A \times B| = |A| \times |B|
\]

\[
|A + B| = |A| + |B|
\]

Tức là “và” tạo **tổ hợp**; “hoặc” tạo **lựa chọn**. Đây là ý nghĩa đại số của tên gọi, không phải lời khuyên dùng phép cộng số học cho dữ liệu sản phẩm.

## 2. Phép đếm giúp phát hiện trạng thái không mong muốn

Giả sử:

```text
Boolean = False | True
```

Nếu `Boolean` có 2 giá trị, ba boolean độc lập có:

\[
2 \times 2 \times 2 = 8
\]

tổ hợp.

Một trạng thái nghiệp vụ chỉ cần ba trường hợp:

```text
Ready | Rejected | NeedsReview
```

có **3** lựa chọn, không phải 8. Chênh lệch 5 tổ hợp là dấu hiệu thiết kế `boolean ready, rejected, needsReview` đã tạo ra những trạng thái không có nghĩa.

| ready | rejected | needsReview | Ý nghĩa |
| --- | --- | --- | --- |
| true | false | false | Sẵn sàng |
| false | true | false | Bị từ chối |
| false | false | true | Cần xem xét |
| false | false | false | Không xác định |
| true | true | false | Mâu thuẫn |
| true | false | true | Mâu thuẫn |
| false | true | true | Mâu thuẫn |
| true | true | true | Mâu thuẫn |

Kiểu tổng với ba nhánh biểu diễn thẳng **ba hàng hợp lệ**, không cần một hàm `validateFlags()` chạy ở mọi nơi.

**Lưu ý:** chỉ thay ba cờ thành `enum` đã đủ nếu không cần payload khác nhau. Nếu mỗi trường hợp cần dữ liệu riêng, cần mô hình **sum of products**, không chỉ `enum`.

## 3. Cộng số trường hợp khi mỗi nhánh có payload

Nếu `Result<A,E>` được mô tả là:

```text
Result<A,E> = Ok(A) | Err(E)
```

và giả sử `A` có 4 giá trị, `E` có 3 giá trị, thì số giá trị dạng tagged của Result là:

\[
|Result<A,E>| = |A| + |E| = 4 + 3 = 7
\]

Vì `Ok(x)` và `Err(x)` là **hai nhánh khác nhau**, nên ngay cả khi nội dung payload trông giống nhau, hai giá trị vẫn khác ở **nhãn nhánh**.

Một nhánh có nhiều field là một **product type** bên trong sum:

```text
OrderEvent
  = Created(orderId: Id, at: Time)
  | Paid(orderId: Id, paymentId: Id, at: Time)
  | Cancelled(orderId: Id, reason: Reason)
```

Số trường hợp, nếu các thành phần hữu hạn, là:

\[
|OrderEvent| =
|Id|\cdot|Time|
+ |Id|\cdot|Id|\cdot|Time|
+ |Id|\cdot|Reason|
\]

Đây là **tổng của các tích**, nguồn gốc tên “algebraic data type”.

### Không áp dụng đếm một cách ngây thơ cho dữ liệu vô hạn

`String` trong mô hình trừu tượng có thể có số giá trị rất lớn hoặc vô hạn tùy đặc tả. Ta không cần đếm chính xác để hiểu cấu trúc tổng/tích. Công thức về cardinality giúp suy luận **hình dạng tập giá trị** và phát hiện kiểu dữ liệu biểu diễn nhiều trạng thái hơn nghiệp vụ cần.

## 4. “Làm trạng thái sai không biểu diễn được” nghĩa là gì?

Một mục tiêu nổi tiếng của thiết kế kiểu dữ liệu là:

> Thiết kế sao cho những trạng thái trái nghĩa hoặc thiếu dữ liệu bắt buộc khó được tạo ra.

Với kiểu tổng:

```text
ApprovalResult
  = Approved(receipt)
  | Rejected(rejection)
```

`Approved` không cần field `rejection=null`; `Rejected` không cần field `receipt=null`. Một nhánh chỉ chứa **dữ liệu có ý nghĩa với nhánh đó**.

So với:

```java
final class ApprovalResult {
    boolean approved;
    Receipt receipt;       // Null khi rejected?
    Rejection rejection;   // Null khi approved?
}
```

mã sau phải tự duy trì các invariant:

```text
approved == true  => receipt != null && rejection == null
approved == false => receipt == null && rejection != null
```

Nếu việc tạo object mở cho mọi caller, có thể xuất hiện:

```text
approved = true
receipt = null
rejection = null
```

Kiểu tổng giảm **số trạng thái phải cấm bằng runtime checks**.

### Giới hạn thực tế

Một kiểu tổng không bảo đảm mọi nội dung đều hợp lệ: `Approved(receipt)` vẫn có thể chứa receipt sai cấu trúc nếu constructor của `Receipt` không validate. Constructor và value object phải giữ invariant nội bộ; ở boundary còn cần validation dữ liệu ngoài, authorization và kiểm tra nghiệp vụ.

**“Không biểu diễn được” được hiểu trong phạm vi API được đóng và giá trị hợp lệ**, không phải chống lại reflection, dữ liệu JSON tùy ý hay mã thiếu kiểm soát dùng `null`/cast.

## 5. So sánh với kiểu có nhiều trường nullable

Một cách mô tả ba kết quả:

```java
final class Response {
    Quote quote;            // Chỉ có khi ready.
    Rejection error;        // Chỉ có khi rejected.
    ReviewCase reviewCase;  // Chỉ có khi needsReview.
}
```

Mỗi field có hai tình trạng **vắng/có**; riêng sự kết hợp đã tạo nhiều trạng thái không hợp lệ:

```text
quote != null
error != null

quote == null
error == null
reviewCase == null
```

Ngay cả khi có constructor kiểm tra “đúng một field khác null”, caller vẫn phải liên tục giải mã bằng null-check, và compiler ít hỗ trợ buộc xử lý nhánh mới.

Kiểu tổng:

```text
CheckoutDecision =
    Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

mang **discriminator/tag** rõ. Một biến `CheckoutDecision` có một variant cụ thể; caller chọn cách xử lý theo variant.

| Yếu tố | Nhiều field nullable | Sum type có variant |
| --- | --- | --- |
| Nhánh hợp lệ | Invariant nằm trong quy ước/runtime | Biến thể mô tả trực tiếp |
| Payload | Dồn vào một object chung | Riêng cho từng nhánh |
| Trạng thái mâu thuẫn | Dễ tạo nếu thiếu check | Khó tạo qua factory đóng |
| Mở rộng nhánh | Dễ quên sửa null-check | Có thể được compiler nhắc qua visitor/sealed switch |
| Đọc code | Nhiều `if (x != null)` | `match`/`switch`/visitor |
| Tương tác dữ liệu ngoài | Vẫn cần validation | Vẫn cần validation |

## 6. `enum` là kiểu tổng chỉ có nhãn, không phải luôn đủ

Một `enum` Java:

```java
enum State {
    READY,
    REJECTED,
    NEEDS_REVIEW
}
```

chính là mô hình **ba lựa chọn loại trừ nhau**, nếu không cần payload riêng.

Nhưng một nhánh `READY` thường cần `Quote`, `REJECTED` cần mã lỗi và field, `NEEDS_REVIEW` cần dữ liệu chuyển sang hàng đợi duyệt. Nếu chỉ giữ enum, ta phải bổ sung các field nullable ở nơi khác.

Có thể mô tả dữ liệu chung bằng:

```text
CheckoutStatus = READY | REJECTED | NEEDS_REVIEW
```

nhưng **kết quả đầy đủ** cần:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

### Khi nào enum là lựa chọn tốt?

- Một trạng thái hoặc phân loại thuần nhãn.
- Payload giống nhau giữa các nhánh và invariant đơn giản.
- Không cần mỗi trường hợp mang dữ liệu riêng.
- Không có rủi ro trạng thái phi nghĩa do field nullable.

**Đừng xây hierarchy ba mươi class cho một tập nhãn đơn giản.** Sum type có payload là công cụ để mô hình hóa khác biệt thật sự giữa các trường hợp.

## 7. Biến thể và payload riêng

Ví dụ:

```text
Ready(Quote)
Rejected(Rejection)
NeedsReview(ReviewCase)
```

Ta nên đặt những thông tin khác nhau vào từng payload:

```text
Quote:
  sku
  quantity
  totalCents

Rejection:
  code
  field

ReviewCase:
  quote
  reviewReason
```

Với `Ready`, caller không phải đoán `quote` có null không; với `Rejected`, caller nhận một lỗi có cấu trúc; với `NeedsReview`, caller nhận ngữ cảnh của quyết định cần duyệt.

### Variant identity là một phần dữ liệu

`Ready(Quote(total=7000))` và `NeedsReview(Quote(total=7000))` không phải cùng trạng thái. Payload giá có thể bằng nhau, nhưng **tag khác** làm thay đổi điều mà workflow được phép thực hiện.

Điều này giải thích vì sao không nên chỉ trả `Quote` rồi để caller tự suy trạng thái từ `totalCents`; chính sách review có thể thay đổi và quyết định phải có nhánh riêng.

## 8. Kiểu tổng diễn đạt kết quả chứ không tự thực hiện side effect

Một hàm thuần:

```text
decide(request, catalogSnapshot, riskPolicy)
    -> CheckoutDecision
```

chỉ tạo **quyết định**. Nó **không tự gửi tiền, giữ tồn kho, ghi database hoặc gửi email**.

Sau đó shell:

```text
CheckoutDecision
  -> Ready(Quote)         -> cho phép bước xác nhận đơn
  -> Rejected(Rejection) -> trả lỗi phù hợp
  -> NeedsReview(Case)   -> tạo yêu cầu review theo policy
```

Ở bản thực tế, việc ghi đơn hàng còn cần transaction, inventory version và authorization, dù hàm ra quyết định thuần đã tính đúng theo snapshot.

**Kiểu tổng mô tả các khả năng, không phải cơ chế transaction/rollback.** Tư duy FP hỗ trợ tách *“quyết định gì”* khỏi *“thực hiện hiệu ứng như thế nào”*.

## 9. Phần chung và phần riêng của các nhánh

Một câu hỏi thiết kế: ID yêu cầu thuộc mọi nhánh hay chỉ một nhánh?

Nếu mọi nhánh đều có cùng `requestId`, có thể chọn:

```text
DecisionEnvelope =
    requestId × CheckoutDecision
```

Đây là **product chứa một sum**. Một loại envelope giúp không lặp `requestId` trong mọi variant.

Ngược lại, nếu mỗi trạng thái cần một định danh khác nhau, hãy để nó trong payload tương ứng:

```text
Ready(quoteId, quote)
Rejected(errorCode, field)
NeedsReview(caseId, draftQuote)
```

Không có một cấu trúc duy nhất luôn tốt. Hãy nhìn invariant và trách nhiệm người dùng kiểu:

- Caller có luôn cần `requestId` không?
- Có trạng thái nào chưa có `quoteId` không?
- Một `ReviewCase` có cần `reviewTicket` riêng không?
- Có phải dữ liệu chỉ có ở nhánh thành công bị nhét vào các nhánh thất bại dưới dạng null không?

**Tổng và tích là hai phép ghép bổ sung nhau.** Một model thực tế thường là cây gồm cả hai.

## 10. Thiết kế API kiểu tổng trong Java 8

Java 8 chưa có từ khóa `sealed` và pattern switch. Một cách mô phỏng lựa chọn khép kín là:

1. Một abstract base class có constructor private, định nghĩa trong cùng outer class với các variant.
2. Mỗi variant là lớp con `final`, chứa payload riêng.
3. Chỉ cho tạo qua static factory, không công khai subclass tùy ý.
4. Khai báo một Visitor có **một method cho mỗi nhánh**.
5. Mỗi variant gọi đúng method tương ứng khi xử lý.

Ý tưởng:

```java
abstract class CheckoutDecision {
    abstract <R> R match(Cases<R> cases);

    interface Cases<R> {
        R ready(Quote quote);
        R rejected(Rejection rejection);
        R needsReview(ReviewCase reviewCase);
    }
}
```

Đây chỉ là phác thảo; nếu muốn đóng subclass trong Java 8, cần tổ chức constructor và variant phù hợp. **Chương trình đầy đủ ở mục 11** dùng nested classes và constructor private để làm điều đó, không dùng sealed keyword.

### Visitor giúp gì?

Một caller muốn biến quyết định thành `String` có thể cung cấp **đầy đủ ba nhánh** trong một object cài `Cases<String>`. Nếu hợp đồng Visitor thêm method mới và người viết code cập nhật API, compiler có thể nhắc những visitor chưa cài method tương ứng.

**Giới hạn:** Java 8 không kiểm chứng hệ kiểu tổng mạnh như pattern switch exhaustiveness ở Java 21; Visitor là một **quy ước thiết kế có compiler hỗ trợ**, không phải tính năng sealed sum type có sẵn. Cũng không thể ép mọi vị trí code dùng Visitor: caller có thể dùng `instanceof`, cast hoặc API escape hatch kém an toàn nếu thiết kế mở quá nhiều.

## 11. Chương trình Java 8 hoàn chỉnh: `SumTypeCheckoutDemo.java`

Bài lab xây một hàm thuần **xem trước quyết định** dựa trên snapshot dữ liệu, không đặt hàng thật. Nó có đúng ba lựa chọn:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

Luồng xử lý:

```mermaid
flowchart TD
    A["CheckoutRequest + CatalogSnapshot + RiskPolicy"] --> B["Chuẩn hóa SKU"]
    B --> C{"SKU hợp lệ?"}
    C -->|Không| X["Rejected"]
    C -->|Có| D["Kiểm tra quantity"]
    D --> E{"Quantity hợp lệ?"}
    E -->|Không| X
    E -->|Có| F["Tra sản phẩm trong snapshot"]
    F --> G{"Có và đủ tồn kho?"}
    G -->|Không| X
    G -->|Có| H["Nhân giá và số lượng an toàn"]
    H --> I{"Có tràn số?"}
    I -->|Có| X
    I -->|Không| J{"Total vượt ngưỡng review?"}
    J -->|Không| K["Ready(Quote)"]
    J -->|Có| L["NeedsReview(ReviewCase)"]
```

Giả định:

- `BOOK-1` có giá `1_000` cent và `10` sản phẩm sẵn có.
- `HUGE` có giá `Long.MAX_VALUE` cent, dùng để kiểm tra tràn số.
- Số lượng hợp lệ nằm trong đoạn `[1,1000]`.
- Ngưỡng xem xét rủi ro là **trên 5_000 cent**; đúng 5_000 vẫn là `Ready`.
- Dữ liệu snapshot được copy ở constructor, các `Product` là value object bất biến.
- `Ready` chỉ có nghĩa **đủ điều kiện theo snapshot để tiếp tục**, không tự trừ kho hoặc xác nhận thanh toán.
- Các trường hợp đầu vào sai được biểu diễn bằng `Rejected`, còn lỗi lập trình hoặc tạo policy sai có thể ném exception ở boundary. Đây là **chính sách riêng của ví dụ**.

Lưu thành file `SumTypeCheckoutDemo.java`, dùng JDK 8+:

```text
javac SumTypeCheckoutDemo.java
java SumTypeCheckoutDemo
```

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class SumTypeCheckoutDemo {

    // Các kiểu payload của từng biến thể.
    static final class Quote {
        final String sku;
        final int quantity;
        final long totalCents;

        Quote(String sku, int quantity, long totalCents) {
            this.sku = Objects.requireNonNull(sku, "sku");
            if (sku.isEmpty() || quantity <= 0 || totalCents < 0L) {
                throw new IllegalArgumentException("Invalid Quote");
            }
            this.quantity = quantity;
            this.totalCents = totalCents;
        }

        @Override
        public String toString() {
            return sku + " x " + quantity
                + " = " + totalCents + " cent";
        }
    }

    enum RejectionCode {
        INVALID_SKU,
        INVALID_QUANTITY,
        UNKNOWN_SKU,
        INSUFFICIENT_STOCK,
        AMOUNT_OVERFLOW
    }

    static final class Rejection {
        final RejectionCode code;
        final String field;

        Rejection(RejectionCode code, String field) {
            this.code = Objects.requireNonNull(code, "code");
            this.field = Objects.requireNonNull(field, "field");
        }

        @Override
        public String toString() {
            return code + "[field=" + field + "]";
        }
    }

    enum ReviewReason {
        HIGH_VALUE
    }

    static final class ReviewCase {
        final Quote quote;
        final ReviewReason reason;

        ReviewCase(Quote quote, ReviewReason reason) {
            this.quote = Objects.requireNonNull(quote, "quote");
            this.reason = Objects.requireNonNull(reason, "reason");
        }
    }

    // KIỂU TỔNG: chỉ các subclass private dưới đây
    // được xây qua các static factory.
    static abstract class CheckoutDecision {
        private CheckoutDecision() { }

        interface Cases<R> {
            R ready(Quote quote);
            R rejected(Rejection rejection);
            R needsReview(ReviewCase reviewCase);
        }

        abstract <R> R match(Cases<R> cases);

        static CheckoutDecision ready(Quote quote) {
            return new Ready(Objects.requireNonNull(quote));
        }

        static CheckoutDecision rejected(Rejection error) {
            return new Rejected(Objects.requireNonNull(error));
        }

        static CheckoutDecision needsReview(ReviewCase info) {
            return new NeedsReview(Objects.requireNonNull(info));
        }

        private static final class Ready
                extends CheckoutDecision {
            private final Quote quote;

            private Ready(Quote quote) {
                this.quote = quote;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return Objects.requireNonNull(cases)
                    .ready(quote);
            }
        }

        private static final class Rejected
                extends CheckoutDecision {
            private final Rejection rejection;

            private Rejected(Rejection rejection) {
                this.rejection = rejection;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return Objects.requireNonNull(cases)
                    .rejected(rejection);
            }
        }

        private static final class NeedsReview
                extends CheckoutDecision {
            private final ReviewCase reviewCase;

            private NeedsReview(ReviewCase reviewCase) {
                this.reviewCase = reviewCase;
            }

            @Override
            <R> R match(Cases<R> cases) {
                return Objects.requireNonNull(cases)
                    .needsReview(reviewCase);
            }
        }
    }

    // Input được phép chứa rawSku null, để domain
    // decision trả một nhánh Rejected có tên.
    static final class CheckoutRequest {
        final String rawSku;
        final int quantity;

        CheckoutRequest(String rawSku, int quantity) {
            this.rawSku = rawSku;
            this.quantity = quantity;
        }
    }

    // Product snapshot bất biến (chỉ field immutable).
    static final class Product {
        final String sku;
        final long unitPriceCents;
        final int available;

        Product(
            String sku,
            long unitPriceCents,
            int available
        ) {
            this.sku = Objects.requireNonNull(sku, "sku");

            if (sku.isEmpty()
                    || unitPriceCents < 0L
                    || available < 0) {
                throw new IllegalArgumentException(
                    "Invalid Product"
                );
            }

            this.unitPriceCents = unitPriceCents;
            this.available = available;
        }
    }

    static final class CatalogSnapshot {
        private final Map<String, Product> products;

        CatalogSnapshot(Map<String, Product> source) {
            Objects.requireNonNull(source, "source");
            Map<String, Product> copy = new HashMap<>();

            for (Map.Entry<String, Product> entry
                    : source.entrySet()) {
                String key = Objects.requireNonNull(
                    entry.getKey(), "catalog key"
                );
                Product product = Objects.requireNonNull(
                    entry.getValue(), "catalog product"
                );

                if (!key.equals(product.sku)) {
                    throw new IllegalArgumentException(
                        "Catalog key does not match SKU"
                    );
                }

                copy.put(key, product);
            }

            this.products =
                Collections.unmodifiableMap(copy);
        }

        Product find(String sku) {
            return products.get(sku);
        }
    }

    // Chính sách được truyền như một value object.
    static final class RiskPolicy {
        final long reviewAboveCents;

        RiskPolicy(long reviewAboveCents) {
            if (reviewAboveCents <= 0L) {
                throw new IllegalArgumentException(
                    "reviewAboveCents must be positive"
                );
            }
            this.reviewAboveCents = reviewAboveCents;
        }
    }

    static CheckoutDecision reject(
        RejectionCode code,
        String field
    ) {
        return CheckoutDecision.rejected(
            new Rejection(code, field)
        );
    }

    // Functional core: không đọc clock, DB,
    // không ghi audit, không mutate input.
    static CheckoutDecision decide(
        CheckoutRequest request,
        CatalogSnapshot catalog,
        RiskPolicy policy
    ) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(policy, "policy");

        String sku = request.rawSku == null
            ? ""
            : request.rawSku.trim()
                .toUpperCase(Locale.ROOT);

        if (sku.isEmpty()) {
            return reject(RejectionCode.INVALID_SKU, "sku");
        }

        if (request.quantity <= 0
                || request.quantity > 1000) {
            return reject(
                RejectionCode.INVALID_QUANTITY,
                "quantity"
            );
        }

        Product product = catalog.find(sku);

        if (product == null) {
            return reject(RejectionCode.UNKNOWN_SKU, "sku");
        }

        if (request.quantity > product.available) {
            return reject(
                RejectionCode.INSUFFICIENT_STOCK,
                "quantity"
            );
        }

        final long total;
        try {
            total = Math.multiplyExact(
                product.unitPriceCents,
                (long) request.quantity
            );
        } catch (ArithmeticException ex) {
            return reject(
                RejectionCode.AMOUNT_OVERFLOW,
                "total"
            );
        }

        Quote quote = new Quote(
            product.sku,
            request.quantity,
            total
        );

        if (total > policy.reviewAboveCents) {
            return CheckoutDecision.needsReview(
                new ReviewCase(
                    quote,
                    ReviewReason.HIGH_VALUE
                )
            );
        }

        return CheckoutDecision.ready(quote);
    }

    // Visitor biến ba nhánh thành một kiểu String.
    static String summarize(CheckoutDecision decision) {
        return decision.match(
            new CheckoutDecision.Cases<String>() {
                @Override
                public String ready(Quote quote) {
                    return "READY:" + quote.sku
                        + ":" + quote.totalCents;
                }

                @Override
                public String rejected(Rejection error) {
                    return "REJECTED:" + error.code
                        + ":" + error.field;
                }

                @Override
                public String needsReview(
                    ReviewCase info
                ) {
                    return "REVIEW:" + info.quote.sku
                        + ":" + info.quote.totalCents
                        + ":" + info.reason;
                }
            }
        );
    }

    static void assertEquals(
        String expected,
        String actual
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        Map<String, Product> products = new HashMap<>();

        products.put("BOOK-1",
            new Product("BOOK-1", 1_000L, 10));

        products.put("HUGE",
            new Product("HUGE", Long.MAX_VALUE, 5));

        CatalogSnapshot snapshot =
            new CatalogSnapshot(products);

        // Caller sửa map gốc sau khi snapshot đã tạo:
        // quyết định vẫn dùng bản đã chụp.
        products.put("BOOK-1",
            new Product("BOOK-1", 1_000L, 0));

        RiskPolicy policy = new RiskPolicy(5_000L);

        CheckoutDecision ready = decide(
            new CheckoutRequest(" book-1 ", 3),
            snapshot,
            policy
        );

        CheckoutDecision review = decide(
            new CheckoutRequest("BOOK-1", 7),
            snapshot,
            policy
        );

        CheckoutDecision rejectedStock = decide(
            new CheckoutRequest("BOOK-1", 11),
            snapshot,
            policy
        );

        CheckoutDecision rejectedInput = decide(
            new CheckoutRequest("BOOK-1", 0),
            snapshot,
            policy
        );

        CheckoutDecision rejectedSku = decide(
            new CheckoutRequest(null, 3),
            snapshot,
            policy
        );

        CheckoutDecision rejectedUnknown = decide(
            new CheckoutRequest("UNKNOWN", 3),
            snapshot,
            policy
        );

        CheckoutDecision rejectedOverflow = decide(
            new CheckoutRequest("HUGE", 2),
            snapshot,
            policy
        );

        CheckoutDecision thresholdBoundary = decide(
            new CheckoutRequest("BOOK-1", 5),
            snapshot,
            policy
        );

        assertEquals(
            "READY:BOOK-1:3000",
            summarize(ready)
        );

        assertEquals(
            "REVIEW:BOOK-1:7000:HIGH_VALUE",
            summarize(review)
        );

        assertEquals(
            "REJECTED:INSUFFICIENT_STOCK:quantity",
            summarize(rejectedStock)
        );

        assertEquals(
            "REJECTED:INVALID_QUANTITY:quantity",
            summarize(rejectedInput)
        );

        assertEquals(
            "REJECTED:INVALID_SKU:sku",
            summarize(rejectedSku)
        );

        assertEquals(
            "REJECTED:UNKNOWN_SKU:sku",
            summarize(rejectedUnknown)
        );

        assertEquals(
            "REJECTED:AMOUNT_OVERFLOW:total",
            summarize(rejectedOverflow)
        );

        assertEquals(
            "READY:BOOK-1:5000",
            summarize(thresholdBoundary)
        );

        System.out.println(summarize(ready));
        System.out.println(summarize(review));
        System.out.println(summarize(rejectedStock));
        System.out.println("All 8 checks passed");
    }
}
```

**Kết quả dự kiến:**

```text
READY:BOOK-1:3000
REVIEW:BOOK-1:7000:HIGH_VALUE
REJECTED:INSUFFICIENT_STOCK:quantity
All 8 checks passed
```

Chương trình gồm một kiểu tổng **đóng về mặt thiết kế**, ba lớp nhánh `private final`, Visitor có ba phương thức, logic quyết định thuần và tám phép kiểm tra theo những trạng thái thành công, lỗi, cần duyệt và trường hợp biên.

### Phạm vi của tính bất biến

Các object `Product`, `Quote`, `Rejection`, `ReviewCase` có field `final` và chỉ chứa các kiểu bất biến hoặc giá trị nguyên thủy; `CatalogSnapshot` copy cấu trúc Map. Vì vậy, trong **model cụ thể của ví dụ**, snapshot không bị thay đổi khi caller sửa Map gốc. Nếu `Product` có `List` mutable hoặc trả reference có thể sửa, phải thiết kế bất biến sâu riêng.

### Chương trình chưa làm gì?

Nó không đặt đơn hàng, giữ hàng, thu tiền hoặc ghi database. `Ready` chỉ là **kết quả phân tích trên snapshot**. Việc thực thi giao dịch, kiểm tra xung đột và bảo mật là trách nhiệm của tầng ngoài.

## 12. Lần theo nhánh `Ready`

Đầu vào:

```java
new CheckoutRequest(" book-1 ", 3)
```

Các bước:

| Bước | Thông tin | Kết quả |
| --- | --- | --- |
| Chuẩn hóa | `" book-1 "` | `"BOOK-1"` |
| Số lượng | `3` | Hợp lệ |
| Lookup | `"BOOK-1"` | Product giá 1000, tồn 10 |
| Kiểm tồn | `3 <= 10` | Đủ theo snapshot |
| Tính tiền | `1000 × 3` | `3000` cent |
| So ngưỡng | `3000 > 5000` | Sai |
| Dựng nhánh | `Ready(Quote)` | Một quyết định |

Trong `Ready`, caller có thể xử lý `Quote` mà **không cần kiểm tra field lỗi hoặc reviewCase có null không**. Lý do: các payload đó không nằm trong cấu trúc của nhánh `Ready` ngay từ đầu.

Đây là lợi ích lớn hơn việc giảm vài câu `if`: **model làm rõ những thông tin nào tồn tại ở từng trạng thái**.

## 13. Lần theo nhánh `Rejected`

Với:

```java
new CheckoutRequest("BOOK-1", 11)
```

catalog có `available=10`, nên:

```text
Rejected(
    Rejection(
        INSUFFICIENT_STOCK,
        field="quantity"
    )
)
```

Nếu SKU trống, kết quả là `Rejected(INVALID_SKU)`. Nếu SKU không tồn tại, kết quả là `Rejected(UNKNOWN_SKU)`. Vì mỗi lần quyết định trả **một nhánh**, không có sự mâu thuẫn `ready=true` mà đồng thời chứa lỗi.

### Thứ tự lỗi là một quy tắc

Với request vừa có SKU rỗng vừa có quantity không hợp lệ, code kiểm tra **SKU trước**. Vì vậy lỗi quan sát được là `INVALID_SKU`, không phải `INVALID_QUANTITY`. Kiểu tổng diễn đạt kết quả nhưng **không tự xác định error precedence**; thứ tự kiểm tra nằm trong hàm `decide`.

Nếu sản phẩm cần **trả tất cả lỗi độc lập**, chiến lược `Validation` tích lũy lỗi hoặc một kiểu tổng payload nhiều lỗi có thể phù hợp hơn một nhánh `Rejected` chứa lỗi đầu tiên. Đừng nhầm “lỗi được biểu diễn rõ” với “đã thu mọi lỗi”.

## 14. Lần theo nhánh `NeedsReview`

Với:

```java
new CheckoutRequest("BOOK-1", 7)
```

cùng snapshot, giá trị `totalCents` bằng `7000`, lớn hơn ngưỡng `5000`. Lúc đó:

```text
NeedsReview(
    ReviewCase(
        quote = Quote(BOOK-1, 7, 7000),
        reason = HIGH_VALUE
    )
)
```

Nó khác `Rejected`: dữ liệu và phép tính có thể đã hợp lệ, nhưng **chính sách yêu cầu một bước bổ sung**. Nó cũng khác `Ready`: chưa có quyền tiếp tục qua kiểm duyệt theo workflow.

Một model dùng `boolean isRejected` có thể nhầm “chưa sẵn sàng vì cần duyệt” với “bị từ chối”; sum type buộc đặt **tên nhánh riêng**.

## 15. Visitor xử lý đủ các phương án trong Java 8

Một `CheckoutDecision` cung cấp:

```java
<R> R match(Cases<R> cases);
```

`Cases<R>` yêu cầu ba handler:

```java
interface Cases<R> {
    R ready(Quote quote);
    R rejected(Rejection error);
    R needsReview(ReviewCase reviewCase);
}
```

Trong code:

```java
String status = decision.match(
    new CheckoutDecision.Cases<String>() {
        public String ready(Quote quote) {
            return "READY";
        }

        public String rejected(Rejection error) {
            return "REJECTED";
        }

        public String needsReview(ReviewCase info) {
            return "REVIEW";
        }
    }
);
```

Một object anonymous class chưa cài đủ các method abstract của `Cases` **sẽ không biên dịch**. Điều này giảm rủi ro bỏ sót nhánh ở những vị trí đã lựa chọn xử lý qua Visitor.

### Vì sao dùng `<R>`?

Cùng một quyết định có thể được xử lý thành các kiểu kết quả khác nhau:

```text
CheckoutDecision -> String
CheckoutDecision -> HttpResponse
CheckoutDecision -> NextAction
CheckoutDecision -> AuditEvent
```

Đây là một **higher-order operation** theo nghĩa caller truyền hành vi xử lý từng nhánh. Tuy nhiên, trong chương trình thật `HttpResponse`, `NextAction`, `AuditEvent` là kiểu do ứng dụng tự định nghĩa; `match` không tự tạo side effect và cũng không ngăn callback gây side effect.

### Kiểm tra nhánh không đồng nghĩa chuyển tiền

Một visitor có thể trả quyết định tiếp theo mà không thực thi:

```text
Ready(Quote)          -> ProceedToConfirmation(Quote)
Rejected(Rejection)  -> ShowProblem(Rejection)
NeedsReview(Case)    -> CreateReviewRequest(Case)
```

Lưu ý ở đây `CreateReviewRequest` là **giá trị mô tả tác vụ**, không mặc định đã gửi yêu cầu tới hệ thống ngoài. Boundary quyết định có và lúc nào thực hiện nó.

## 16. Mỗi nhánh có một đường xử lý rõ ràng

```mermaid
flowchart LR
    D["CheckoutDecision"] --> R["Ready(Quote)"]
    D --> E["Rejected(Rejection)"]
    D --> V["NeedsReview(ReviewCase)"]
    R --> A["Proceed to confirmation"]
    E --> B["Render business error"]
    V --> C["Schedule review by shell"]
```

Một `CheckoutDecision` không thể là cả ba nhánh cùng lúc **qua các factory hợp lệ của ví dụ**. Chương trình không dựa vào các field như `decision.quote != null` để nhận dạng tag.

**Không lạm dụng `instanceof` nếu API đã có `match`.** Visitor gom các nhánh xử lý tại một nơi. Với Java 17/21, sealed type và exhaustive pattern matching có thể làm code ít boilerplate hơn.

## 17. Exhaustiveness: xử lý đủ mọi trường hợp hợp lệ

Trong một kiểu tổng **đóng** có ba nhánh, mọi giá trị hợp lệ thuộc một trong ba nhánh ấy. Vì thế, một hàm xử lý đầy đủ có thể được mô tả:

```text
handle(Ready(...))       = ...
handle(Rejected(...))    = ...
handle(NeedsReview(...)) = ...
```

**Exhaustiveness** nghĩa là không bỏ sót một phương án nào trong không gian nhánh đã định nghĩa.

### Vì sao quan trọng khi bảo trì?

Hôm nay chỉ có ba nhánh. Sau này nghiệp vụ thêm:

```text
Cancelled(Cancellation)
```

Nếu code cũ có:

```java
if (status == READY) { ... }
else if (status == REJECTED) { ... }
else { ... } // Ngầm coi mọi thứ khác là NEEDS_REVIEW.
```

thì trạng thái `CANCELLED` có thể bị xử lý sai như cần review. Thêm một nhánh phải đi kèm **quyết định mới tại tất cả điểm xử lý**.

Với Visitor, khi cập nhật `Cases<R>` thành bốn method, các implementation không có method `cancelled(...)` cần được cập nhật để biên dịch. Với sealed pattern switch không `default` của Java 21, compiler có thể cảnh báo/lỗi thiếu nhánh theo hierarchy được permit.

### Giới hạn của exhaustiveness

Tính đầy đủ theo kiểu **không bảo đảm logic nghiệp vụ của từng nhánh đúng**. Ví dụ `ready()` có thể trả `false` thay vì `true` dù mọi nhánh đều được xử lý. Vẫn cần unit tests và review policy.

Nếu object bị tạo trái phép qua deserialization không hợp lệ, hoặc có `null` tại boundary, công việc **xác thực dữ liệu ngoài** cũng chưa biến mất.

## 18. Java 17: sealed interface và record

Từ **Java 17**, Java có `sealed` để giới hạn những lớp hoặc interface được phép mở rộng/triển khai. `record` (chuẩn từ Java 16) giúp mô tả **product type** ngắn gọn.

Ví dụ Java 17 độc lập với chương trình Java 8:

```java
public final class DeliveryDemo {
    sealed interface DeliveryOutcome
            permits Delivered, Undeliverable, InTransit {
    }

    record Delivered(String receiptId)
            implements DeliveryOutcome {
    }

    record Undeliverable(String reason)
            implements DeliveryOutcome {
    }

    record InTransit(String trackingId)
            implements DeliveryOutcome {
    }

    static String describe(DeliveryOutcome outcome) {
        if (outcome instanceof Delivered) {
            Delivered value = (Delivered) outcome;
            return "Delivered:" + value.receiptId();
        }

        if (outcome instanceof Undeliverable) {
            Undeliverable value = (Undeliverable) outcome;
            return "Undeliverable:" + value.reason();
        }

        InTransit value = (InTransit) outcome;
        return "InTransit:" + value.trackingId();
    }
}
```

Đây là một kiểu tổng được mô tả bằng `sealed interface`, với ba `record` làm payload variants. Phần `describe` dùng `instanceof` để tránh phụ thuộc vào cú pháp pattern switch chưa chuẩn hóa ở Java 17.

**Lưu ý học thuật:** nhánh cuối trong ví dụ ép sang `InTransit` sau hai lần kiểm tra thủ công, nên nếu `outcome==null` hoặc code kiểm tra không đúng, lỗi runtime vẫn có thể xảy ra. Java 17 `sealed` giúp giới hạn lớp con, nhưng `if/else` tự viết **không phải exhaustive switch** ở mức cú pháp. Với Java 17, có thể dùng Visitor, hoặc các cấu trúc khác theo phiên bản JDK và tính năng được cho phép.

### Record không tự bất biến sâu

`record Address(String city, List<String> tags)` có field final theo record contract, nhưng `tags` có thể là mutable list mà caller vẫn giữ reference. Cần defensive copy và invariant nếu muốn giá trị thực sự bất biến sâu.

**`sealed` giới hạn nhánh; `record` mô tả payload.** Hai tính năng bổ sung nhau, không thay thế nhau.

## 19. Java 21: pattern matching trong `switch`

Pattern matching for `switch` được chuẩn hóa trong **Java 21**. Với hierarchy `sealed`, compiler có thể xem xét đầy đủ các nhánh.

Ví dụ Java 21:

```java
public final class NotificationDemo {

    sealed interface Notification permits Email, Sms {
    }

    record Email(String address) implements Notification {
    }

    record Sms(String phoneNumber) implements Notification {
    }

    static String channel(Notification notification) {
        return switch (notification) {
            case Email email ->
                "EMAIL:" + email.address();

            case Sms sms ->
                "SMS:" + sms.phoneNumber();
        };
    }

    public static void main(String[] args) {
        System.out.println(
            channel(new Email("user@example.com"))
        );
        System.out.println(
            channel(new Sms("000000"))
        );
    }
}
```

**Không cần nhánh `default`** vì hai biến thể hiện tại bao phủ hierarchy được khai báo. Nếu sau này thêm `Push` vào `permits`, cần cập nhật switch để xử lý `Push` khi biên dịch lại.

Nếu `notification` là `null`, switch không có `case null` có thể ném `NullPointerException`; Java pattern switch **không làm dữ liệu null tự hợp lệ**.

### Khi `default` có thể che giấu lỗi mở rộng

Nếu code luôn viết:

```java
return switch (notification) {
    case Email email -> "email";
    default -> "other";
};
```

việc thêm biến thể `Sms`/`Push` mới có thể không gây cảnh báo thiếu nhánh tại code này. Với closed sum type, **tránh default bao trùm khi muốn compiler buộc quyết định về từng variant**.

Trường hợp parse JSON từ đối tác ngoài khác: dữ liệu có thể chứa tag không biết, nên boundary phải có nhánh **xử lý tag không hỗ trợ**, chứ không chuyển âm thầm sang nhánh hợp lệ khác.

## 20. So sánh lựa chọn triển khai theo phiên bản Java

| Tiêu chí | Java 8 hierarchy + Visitor | Java 17 sealed + record | Java 21 sealed + pattern switch |
| --- | --- | --- | --- |
| Kiểu tổng có payload | Có, tự xây | Có, ngôn ngữ hỗ trợ giới hạn nhánh | Có |
| Giới hạn subclass | Constructor/private nesting | `sealed`/`permits` | `sealed`/`permits` |
| Boilerplate | Tương đối nhiều | Ít hơn nhờ record | Xử lý nhánh ngắn |
| Exhaustive handler | Visitor theo interface `Cases` | Visitor hoặc thiết kế thủ công | Exhaustive pattern switch |
| Xử lý `null` | Phải tự quản lý | Phải tự quản lý | Phải tự quản lý |
| Bất biến sâu tự động | Không | Không | Không |
| Có trong JDK 8 | Có | Không | Không |

Một team đang dùng Java 8 **không cần đợi Java 21** mới hưởng lợi từ mô hình sum type. Có thể dùng Visitor, thư viện ADT được chọn hoặc một hierarchy đóng chặt. Khi nâng cấp JDK, có thể giảm boilerplate nhưng vẫn cần giữ contract.

## 21. `Option<T>` là tổng của “không có” và “có”

Về mặt cấu trúc:

```text
Option<T> = None | Some(T)
```

Nếu `T` có \(n\) giá trị hợp lệ, `Option<T>` có:

\[
|Option<T>| = 1 + |T|
\]

`None` có đúng một tình trạng vắng mặt. `Some(T)` mang một giá trị `T`.

Trong Java 8, `Optional<T>` dùng cho mô hình **giá trị có hoặc vắng mặt**:

```java
Optional<String> customerEmail =
    Optional.of("user@example.com");

Optional<String> missing =
    Optional.empty();
```

`Optional` là API thư viện, không có cú pháp `None | Some` như các ngôn ngữ có native ADT; nhưng **ý nghĩa lựa chọn thay thế** là tương tự.

### `Optional.ofNullable` không phải nhánh lỗi chi tiết

```java
Optional<String> value =
    Optional.ofNullable(input);
```

Nếu `input==null`, ta có `empty`. Caller không biết vắng mặt vì `NOT_FOUND`, `NOT_AUTHORIZED`, `TIMEOUT` hay `INVALID_INPUT`.

Nếu caller cần lý do, hãy dùng `Result<T,E>` hoặc một kiểu tổng miền phù hợp. Đừng buộc mọi trường hợp “vắng” thành lỗi nếu nghiệp vụ chỉ cần optional.

### Java Optional và `null`

Trong Java, `Optional.of(null)` ném `NullPointerException`; `Optional.ofNullable(null)` trả `empty`. Một phép `Optional.map` trả `null` cũng tạo `empty`. Những đặc điểm này quan trọng khi suy luận về các luật functor và `null`; không khẳng định mọi callback Java là hàm thuần hoặc total function.

## 22. `Either<L,R>` là kiểu tổng hai payload

Mô hình:

```text
Either<L,R> = Left(L) | Right(R)
```

Khác với `Option`, **cả hai nhánh đều có payload**. Ví dụ:

```text
parseQuantity(text)
    -> Either<ParseError,Integer>
```

Một quy ước thường gặp là:

```text
Left(error)
Right(value)
```

nhưng **Left và Right tự thân không có nghĩa lỗi/thành công bắt buộc**. Có thể dùng `Either` cho hai loại kết quả ngang hàng như:

```text
Contact = EmailContact(Email) | PhoneContact(Phone)
```

Khi tên nhánh có nghĩa nghiệp vụ rõ hơn `Left`/`Right`, một sum type riêng có thể dễ đọc hơn.

### Kiểu generic giữ thông tin hai nhánh

Một `Either<Error,User>` không phải một `Object` có thể tùy tiện chứa hai loại. Caller phải xem nhánh qua API của `Either`, Visitor hoặc pattern matching, và compiler nắm được payload thích hợp cho nhánh đang xử lý.

**Tránh ép kiểu bằng cast từ `Object` rồi dựa vào chuỗi tag thủ công** khi có thể mô hình hóa bằng kiểu tổng chặt chẽ.

## 23. `Result<T,E>` là một Either có nhãn nghiệp vụ

Mô hình:

```text
Result<T,E> = Ok(T) | Err(E)
```

Khi một phép tính **có thể thất bại theo hợp đồng**, `Result` làm thất bại thành **dữ liệu**, thay vì chỉ dựa vào exception.

Ví dụ:

```text
parseQuantity : String -> Result<Integer,ParseError>

Ok(3)
Err(INVALID_FORMAT)
Err(NON_POSITIVE)
```

Ở đây các nhánh `Err` có thể phân biệt tiếp qua một `ParseError` có mã và thông tin vị trí; đây là **sum type lồng trong payload lỗi**.

### `map` và `flatMap` trên Result

Giả sử API tự xây hoặc thư viện cung cấp:

```text
map : Result<T,E> × (T -> U)
   -> Result<U,E>

flatMap : Result<T,E> × (T -> Result<U,E>)
       -> Result<U,E>
```

Quy tắc thường dùng:

```text
Ok(value).map(f)      = Ok(f(value))
Err(error).map(f)     = Err(error)

Ok(value).flatMap(f)  = f(value)
Err(error).flatMap(f) = Err(error)
```

Kiểu tổng giúp mỗi lời gọi nằm trong **một nhánh duy nhất**. Vì nhánh lỗi giữ error và bỏ qua callback của phần thành công, code có thể nối những phép tính phụ thuộc theo lối *fail-fast*.

**Không phải mọi sum type tự động là Monad.** `Result` có cách `flatMap` thông dụng; một kiểu như `CheckoutDecision` với ba nhánh không mặc định có phép `flatMap` hợp lý cho mọi thao tác. Muốn có Functor/Monad phải thiết kế operations và kiểm tra các luật phù hợp.

### Không nhầm `Err` với catch toàn bộ exception

Một callback `flatMap` ném exception có thể vẫn ném ra ngoài; tên `Result` không tự bảo đảm bắt mọi `Throwable`. Chọn lỗi dữ liệu dự kiến để chuyển thành `Err`; giữ ranh giới xử lý lỗi hạ tầng và bug rõ ràng.

## 24. Tổng trong tổng, tích của tổng: giải đúng ý nghĩa vắng mặt và lỗi

Xét:

```text
Result<Option<User>, LookupError>
```

Nó có ba tình trạng quan trọng:

```text
Err(LookupError)           -> tra cứu thất bại
Ok(None)                  -> tra cứu thành công, không có user
Ok(Some(User))            -> tra cứu thành công, tìm thấy user
```

Nếu trả `Optional<User>` đơn thuần, `Err` và `Ok(None)` dễ bị đánh đồng nếu exception bị nuốt. Nếu trả `Result<User,Error>` nhưng không định nghĩa lỗi `NOT_FOUND`, caller có thể không biết absence có phải lỗi hay không.

Một mô hình khác:

```text
LookupResult =
    Found(User)
  | NotFound
  | Failed(LookupError)
```

Cả hai cách có thể mô tả cùng ba loại quan sát. Lựa chọn phụ thuộc vào API và cách ứng dụng muốn hợp thành các phép tính.

### `List<Option<T>>` khác `Option<List<T>>`

| Kiểu | Câu hỏi |
| --- | --- |
| `List<Option<T>>` | Mỗi phần tử trong danh sách có thể thiếu? |
| `Option<List<T>>` | Cả danh sách có thể vắng mặt? |
| `List<T>` rỗng | Có danh sách, nhưng hiện không có phần tử? |
| `Result<List<T>,E>` | Tạo danh sách thành công hoặc có lỗi? |

Sắp xếp các phép tổng/tích khác nhau **đổi mô hình dữ liệu và contract**, không chỉ đổi cú pháp generic.

## 25. `null` là một trạng thái kỹ thuật, không tự là nhánh miền rõ nghĩa

Nếu API Java cho phép:

```java
CheckoutDecision decision = null;
```

thì code phải xử lý input ngoài hợp đồng kiểu tổng. Điều đó không làm sum type “sai”, nhưng cho thấy Java reference types vẫn có khả năng chứa `null` nếu không có kiểm soát.

Chương trình mẫu giảm khả năng tạo nhánh thiếu payload qua:

```java
static CheckoutDecision ready(Quote quote) {
    return new Ready(Objects.requireNonNull(quote));
}
```

Nó **không** làm Java biến thành ngôn ngữ có non-null types được kiểm chứng toàn cục. Caller vẫn có thể truyền `null` làm cả `CheckoutDecision` cho một method nếu signature không được ràng buộc thêm.

Các biện pháp phối hợp:

- Constructor/factory validate payload.
- Annotation nullability và static analysis theo toolchain.
- API kiểm tra input ở ranh giới public.
- Không encode một trạng thái “Unknown” bằng `null` nếu nó là **trạng thái nghiệp vụ thực**; thêm một variant có tên nếu cần.
- Test deserialization, config và DB mapping trước khi dựng value.

**Kiểu tổng giúp loại bỏ các tổ hợp field vô nghĩa, nhưng không tự giải quyết mọi vấn đề an toàn null của Java.**

## 26. Mô hình hóa vòng đời nghiệp vụ bằng các trạng thái loại trừ nhau

Một đơn hàng có thể:

```text
OrderState
  = Draft(DraftData)
  | Submitted(SubmissionData)
  | Paid(PaymentReceipt)
  | Cancelled(CancellationReason)
```

Không nên mô hình hóa đơn giản bằng:

```java
boolean draft;
boolean submitted;
boolean paid;
boolean cancelled;
```

nếu nghiệp vụ chỉ cho phép **một trạng thái tại một thời điểm**.

### Mỗi nhánh sở hữu dữ liệu đúng giai đoạn

| Trạng thái | Dữ liệu có ý nghĩa | Dữ liệu chưa nên có |
| --- | --- | --- |
| `Draft` | Giỏ hàng, bản nháp giao hàng | `paymentReceipt` |
| `Submitted` | Order ID, thời điểm gửi, version | Receipt của thanh toán chưa diễn ra |
| `Paid` | Receipt, payment ID | Lý do hủy khi chưa hủy |
| `Cancelled` | Reason, thời điểm hủy | Giả định thanh toán thành công |

Tách payload theo giai đoạn khiến API xử lý ít phải dựa vào `null` và những ràng buộc bằng văn bản.

### Kiểu tổng chưa đủ để bảo đảm mọi chuyển trạng thái hợp lệ

Một hàm nhận mọi trạng thái:

```text
cancel : OrderState -> OrderState
```

vẫn có thể bị gọi trên `Paid` nếu nghiệp vụ không cho phép hủy sau thanh toán.

Một chữ ký chặt hơn trong hệ kiểu phù hợp:

```text
submit : Draft -> Result<Submitted,SubmitError>
```

cho thấy **chỉ bản nháp** là đầu vào được phép theo type, và quá trình có thể trả lỗi có cấu trúc.

Một application service Java 8 có thể sử dụng Visitor để phân nhánh `OrderState`, hoặc tách những method có input cụ thể. Tuy nhiên, nếu update trạng thái bền vững trong database, cần kiểm soát optimistic locking/transaction/concurrency; **sum type không tự khóa trạng thái bên ngoài**.

## 27. Command và event cũng là sum type

Một API nhận **một trong các lệnh**:

```text
OrderCommand
  = CreateOrder(CreateData)
  | AddItem(AddItemData)
  | ApplyCoupon(CouponCode)
  | CancelOrder(CancelReason)
```

Đây là kiểu tổng của những **yêu cầu**. Một trình xử lý có thể `match` để chọn handler phù hợp.

Một log sự kiện miền:

```text
OrderEvent
  = OrderCreated(Id, Time)
  | ItemAdded(Id, Sku, Quantity)
  | CouponApplied(Id, Coupon)
  | OrderCancelled(Id, Reason)
```

cũng là kiểu tổng; nhưng event là **điều đã xảy ra**, command là **điều muốn yêu cầu xảy ra**. Đừng gọi nhầm `OrderCancelled` khi mới có `CancelOrder` chưa được chấp nhận.

### Tách quyết định thuần với thao tác phát event

```text
decide : (State, Command) -> Result<List<Event>, DomainError>
evolve : (State, Event)   -> State
```

Đây là một mô hình khái niệm; trong sản phẩm thật, tính đúng của `evolve`, sự kiện phát ra, versioning và lưu trữ là trách nhiệm bổ sung. Một `List<Event>` có thể chứa nhiều sự kiện vì một command có thể tạo nhiều thay đổi đã quyết định.

**Sum type giúp `decide`/`evolve` có thể xử lý từng loại command/event rõ ràng.** Nó không tự bảo đảm event được ghi đúng một lần, hay loại bỏ việc cần outbox/transaction.

## 28. Kiểu tổng cho lỗi miền dữ liệu

Lỗi thường có nhiều **hình dạng dữ liệu**:

```text
DomainError
  = InvalidField(field, code)
  | MissingEntity(entityType, id)
  | Conflict(expectedVersion, actualVersion)
  | InsufficientStock(sku, requested, available)
```

Nếu chỉ dùng một `String`, caller phải parse nội dung câu chữ để biết cách phản hồi. Một kiểu tổng lỗi có payload riêng cho phép:

```text
InvalidField       -> gắn lỗi vào field trong UI
MissingEntity      -> trả 404 theo policy
Conflict           -> yêu cầu reload/retry
InsufficientStock  -> đề xuất số lượng thấp hơn
```

Mã HTTP là **chính sách ở boundary**, không phải ý nghĩa tự động của `DomainError`.

### Không cần biến mọi lỗi thành variant

Một `IOException` do storage hỏng không nhất thiết là `MissingEntity`. Nếu system cần mô hình hóa lỗi hạ tầng, có thể có một tập `InfrastructureError` riêng, hoặc để exception lan lên tầng chịu trách nhiệm.

Một error sum type hữu ích khi các nhánh có **cách xử lý khác nhau**. Nếu 30 nhánh đều có cùng payload và cùng hành vi, có thể chỉ cần `enum ErrorCode` và một record/class lỗi chung.

### Giữ lỗi gốc khi ánh xạ qua boundary

```text
ParseError
  -> ValidationError
  -> ApiError
```

Có thể chuyển lỗi bằng các hàm thuần có tên. Khi cần, giữ mã gốc, field, correlation ID hoặc cause theo chính sách, tránh biến mọi thứ thành `UNKNOWN`.

## 29. Truyền kiểu tổng qua JSON hoặc thông điệp

Trong bộ nhớ, biến thể được phân biệt bởi **kiểu lớp/nhãn**. Khi serialize, cần đưa discriminator ra dạng dữ liệu.

Một ví dụ JSON:

```json
{
  "kind": "ready",
  "quote": {
    "sku": "BOOK-1",
    "quantity": 3,
    "totalCents": 3000
  }
}
```

Nhánh khác:

```json
{
  "kind": "rejected",
  "rejection": {
    "code": "INSUFFICIENT_STOCK",
    "field": "quantity"
  }
}
```

Các trường `"kind"` là **tag của sum type**. Caller phải xác thực:

- Tag là một giá trị được hỗ trợ.
- Payload tương ứng với tag có đủ field bắt buộc.
- Không có nội dung vô nghĩa như `"ready"` nhưng chỉ có `"rejection"`.
- Kiểu và miền giá trị hợp lệ (`quantity > 0`, `totalCents >= 0`...).
- Phiên bản schema phù hợp với producer/consumer.

### Tag không biết phải có chính sách lỗi

Một bên phát gửi:

```json
{"kind": "expired", "expiredAt": "2026-12-07T10:00:00Z"}
```

nếu consumer chỉ biết `ready/rejected/needs_review`, nó **không nên** tự ép `"expired"` thành `"rejected"` chỉ vì có `else` cuối. Boundary nên trả một kết quả decode có tên như:

```text
Err(UnknownVariant("expired"))
```

hoặc dùng một **nhánh `Unknown` ở tầng giao tiếp** nếu hợp đồng yêu cầu giữ dữ liệu thô. Không tùy tiện đưa giá trị chưa được validate thành một variant miền đã có invariant.

### Schema evolution là một vấn đề thiết kế

Thêm một variant mới có thể phá consumer cũ:

```text
v1 = Ready | Rejected | NeedsReview
v2 = Ready | Rejected | NeedsReview | Expired
```

Kế hoạch tương thích cần xét version, feature flags, unknown tags, fallback policy và cách rollout. **Tính đầy đủ nhánh khi compile không tự bảo đảm giao tiếp mạng giữa các phiên bản có thể hiểu nhau.**

## 30. Kiểu tổng đóng và hệ thống plugin mở

Sum type đóng phát huy lợi thế khi **tập trường hợp là một phần kiến thức miền tương đối ổn định**:

```text
PaymentResult = Approved | Declined | Pending
```

Nếu thiết kế API cần bên thứ ba tùy ý thêm implementation, một hierarchy `sealed` hoặc constructor private có thể **không phù hợp**. Ta phải chọn giữa:

- **Closed-world modeling**: biết trước danh sách variant, xử lý exhaustively.
- **Open-world extensibility**: người ngoài có thể thêm implementation, caller cần fallback hoặc cơ chế dispatch mở.

Không có cách nào luôn tốt hơn. Đóng giúp compiler kiểm tra nhiều hơn; mở giúp plugin mở rộng mà không sửa tất cả core types, nhưng làm exhaustive matching trên tập variant không thể biết trước khó hơn.

### Một phương án pha trộn

Giữ **core sum type đóng** cho nghiệp vụ chính, nhưng một nhánh mang dữ liệu từ extension có validation:

```text
Operation =
    Standard(StandardCommand)
  | Extension(PluginId, ValidatedPayload)
```

Cách này tạo một **ranh giới mở có kiểm soát**: core vẫn có hai nhánh để xử lý, còn logic plugin được ủy quyền cho registry có hợp đồng riêng. Không chỉ đặt mọi thứ vào `Object payload` rồi coi như an toàn kiểu.

## 31. Những trade-off khi dùng sum type

| Chủ đề | Lợi ích | Chi phí hoặc giới hạn |
| --- | --- | --- |
| Tính đúng trạng thái | Ít tổ hợp vô nghĩa | Phải thiết kế variant/invariant |
| Exhaustive handling | Dễ thấy nhánh chưa xử lý | Thêm nhánh có thể sửa nhiều nơi |
| Payload rõ | Tránh nullable fields chung | Có nhiều class/record hơn |
| Hàm thuần | Pattern matching làm quyết định dễ test | Side effect vẫn phải quản lý riêng |
| Serialization | Tag và payload rõ | Phải version schema |
| Java 8 | Dùng được Visitor | Boilerplate tương đối nhiều |
| Java 21 | Sealed + switch gọn | Cần nâng cấp JDK/toolchain |
| Hiệu năng | Có thể tối ưu theo nhánh | Allocation/dispatch có chi phí tùy workload |
| API plugin | Core nhánh đóng dễ kiểm tra | Khó mở rộng runtime tùy ý |

### Đừng khẳng định luôn nhanh/chậm hơn enum + fields

Một biến thể object có thể tạo allocation, visitor có thể tạo callback/anonymous class và virtual dispatch. Nhưng JIT có thể tối ưu mạnh trong trường hợp cụ thể. Ngược lại, `enum` + nullable fields có thể tiết kiệm class nhưng tăng check và nguy cơ bug.

**Chọn kiểu tổng trước hết vì nó mô tả đúng tập trạng thái.** Khi hiệu năng là tiêu chí quan trọng, đo benchmark trên workload thật, không đoán từ số lượng class hoặc dấu `|`.

## 32. Cách thiết kế một kiểu tổng từ yêu cầu nghiệp vụ

Quy trình thực hành:

1. **Liệt kê tình huống thật sự loại trừ nhau.** Dùng một câu hoàn chỉnh cho từng variant.
2. **Phân biệt dữ liệu chung và dữ liệu riêng.** Dữ liệu chung có thể nằm trong envelope/product, dữ liệu riêng nằm trong payload variant.
3. **Đặt tên variant theo ý nghĩa miền.** `Ready`, `Rejected`, `NeedsReview` rõ hơn `Type1`, `Type2`, `Other`.
4. **Tìm trạng thái bất khả thi.** Có `ready` và `rejected` cùng đúng không? Có nhánh hợp lệ nhưng thiếu receipt không?
5. **Đặt invariant trong payload constructors/factories.** Không chấp nhận `null` hoặc dữ liệu sai nếu miền cấm.
6. **Thiết kế cách match.** Java 8 Visitor, Java 21 sealed switch, hoặc API của thư viện đã chọn.
7. **Quyết định thứ tự lỗi và validation.** Sum type không tự quyết định lỗi nào ưu tiên.
8. **Tách quyết định thuần khỏi I/O.** Dùng snapshot và policy input khi phù hợp.
9. **Viết test bao phủ từng variant và từng ranh giới.**
10. **Thiết kế serialization/versioning** nếu kiểu đi qua network/storage.
11. **Đánh giá mở rộng.** Tập variant có thực sự đóng không? Có external plugin không?
12. **Giữ code đơn giản.** Với 2–3 nhãn không payload, enum có thể là đủ.

```mermaid
flowchart TD
    A["Phân tích các kết quả nghiệp vụ"] --> B{"Các trạng thái loại trừ nhau?"}
    B -->|Không| C["Dùng product/collection hoặc phân tích lại"]
    B -->|Có| D["Liệt kê variant"]
    D --> E{"Các variant có payload khác nhau?"}
    E -->|Không| F["Enum có thể đủ"]
    E -->|Có| G["Sum type có payload"]
    G --> H["Đóng constructor + invariant"]
    H --> I["Visitor / sealed match"]
    I --> J["Test mỗi nhánh + boundary"]
    J --> K["Kiểm tra I/O và schema version"]
```

## 33. Các anti-pattern khi mô hình hóa lựa chọn

| Anti-pattern | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Ba boolean cho ba trạng thái duy nhất | Nhiều tổ hợp mâu thuẫn | Một sum type ba variant |
| `enum` cộng một payload nullable dùng chung | Field không có nghĩa ở nhiều tag | Variant có payload riêng |
| `null` làm trạng thái business | Không có nhãn, dễ NPE | `None`/`NotFound`/variant có tên |
| Dùng `Object` và cast | Mất kiểm tra kiểu và payload | Interface/variant hoặc tagged union |
| Một `default` xử lý mọi tag còn lại | Nhánh mới âm thầm xử lý sai | Exhaustive match, unknown tag riêng |
| “Ready” có thể có rejection | Invariant nhập nhằng | Chỉ `Ready(Quote)` |
| Một `Result` che mọi exception | Mất cause và phân biệt lỗi | Lỗi dự kiến có cấu trúc |
| Gộp `Pending` vào `Rejected` | Phá workflow review | Variant riêng |
| Thêm variant mà không version API | Consumer cũ không hiểu | Schema evolution |
| Public subclass mở khi muốn closed sum | Không thể giả định đủ variant | Sealed/private constructors |
| Constructor cho phép payload null | Trạng thái hợp lệ bị rỗng | Invariant tại factory |
| Callback `match` ghi DB tùy tiện | Side effect lẫn vào core | Shell sở hữu effect |
| Định nghĩa sum type có hàng trăm nhánh vô tổ chức | Khó hiểu, khó bảo trì | Nhóm thành nested sums và domain modules |
| Dùng Sum dù chỉ cần một enum | Boilerplate quá mức | Chọn abstraction vừa đủ |
| Dựa vào danh sách branch test thành công | Bỏ qua lỗi/edge | Variant coverage và boundary tests |
| Mặc định serialized tag mới là hợp lệ | Có thể tạo state sai | Decode thành `Result<Variant,DecodeError>` |

**Một thiết kế tốt không chỉ có đúng ba class con.** Nó có tên variant hợp lý, payload đúng miền, cách tạo kiểm soát được và đường xử lý đầy đủ.

## 34. Bài tập thực hành có lời giải

### Bài 1. Product hay sum?

Một `Point(x,y)` chứa cả hoành độ và tung độ. Đây là loại kiểu nào?

**Lời giải:** Product type, vì `x` và `y` cùng tồn tại trong mỗi `Point`: `Point = X × Y`.

### Bài 2. Tập lựa chọn của kết quả xác thực

Một lần xác thực trả một trong `Authorized`, `Denied`, `NeedsMfa`. Đây là loại kiểu nào?

**Lời giải:** Sum type ba biến thể. Mỗi lần gọi thuộc đúng một trường hợp trong ba trường hợp ấy.

### Bài 3. Đếm số trạng thái boolean

Một class có 4 cờ boolean độc lập. Có bao nhiêu tổ hợp?

**Lời giải:** \(2^4 = 16\). Nếu nghiệp vụ chỉ chấp nhận một trong bốn trạng thái, các cờ tạo ra nhiều tổ hợp không hợp lệ.

### Bài 4. Đếm cardinality kiểu tổng

Cho `A` có 3 giá trị, `B` có 5 giá trị. Có bao nhiêu giá trị trong `A + B` khi tag được phân biệt?

**Lời giải:** `3 + 5 = 8`.

### Bài 5. Đếm cardinality kiểu tích

Với cùng `A` và `B`, `A × B` có bao nhiêu giá trị?

**Lời giải:** `3 × 5 = 15`, vì mỗi `A` ghép với mọi `B`.

### Bài 6. Vì sao dùng `enum` không đủ cho mọi kết quả?

```text
ResultState = OK | ERROR
```

Nhưng OK cần `User`, ERROR cần `ErrorDetails`.

**Lời giải:** Enum chỉ biểu diễn nhãn; nếu tách payload ra một object chung dễ phải dùng nullable fields. Dùng `Ok(User) | Err(ErrorDetails)` để payload gắn đúng nhánh.

### Bài 7. Trạng thái mâu thuẫn của ba boolean

```text
ready=true, rejected=true, review=false
```

**Lời giải:** Nếu ba trạng thái loại trừ nhau, tổ hợp này vô nghĩa. Một sum type chỉ cho tạo một variant ở mỗi giá trị.

### Bài 8. Đặt tên cho các variant có payload riêng

Một job có thể kết thúc thành công kèm output, thất bại kèm error hoặc bị hủy kèm nguyên nhân.

**Lời giải:**

```text
JobOutcome =
    Succeeded(Output)
  | Failed(JobError)
  | Cancelled(CancelReason)
```

Không cần một class có ba flag và ba field nullable.

### Bài 9. Phân biệt `Ready` với `NeedsReview`

Hai nhánh đều có `Quote`, vì sao không gộp?

**Lời giải:** Nghĩa workflow khác nhau: `Ready` cho phép tiếp tục bước xác nhận, `NeedsReview` yêu cầu duyệt. Cùng loại payload không làm hai tag tương đương.

### Bài 10. Phải kiểm tra điều gì trong constructor?

`Ready` được xây bằng `Quote` nhận từ caller.

**Lời giải:** Nếu `Quote` là payload bắt buộc, factory phải cấm `null`. Bản thân `Quote` cũng phải giữ invariant như SKU hợp lệ, số lượng dương và tổng tiền không âm.

### Bài 11. Visitor trả kiểu gì?

`match(Cases<R>)` có thể trả `String` và `Boolean` không?

**Lời giải:** Có, theo từng lời gọi và implementation của `Cases<R>`. Generic `R` là kiểu kết quả của phép xử lý các nhánh, không phải một field bắt buộc của sum type.

### Bài 12. Tại sao Visitor giảm khả năng bỏ sót nhánh?

Một `Cases<R>` khai báo ba method abstract nhưng anonymous class chỉ cài hai.

**Lời giải:** Anonymous class không hoàn thành interface và sẽ không biên dịch. Khi API `Cases` được mở rộng có chủ đích, các implementation cần được cập nhật.

### Bài 13. Java 17 có exhaustive pattern switch chuẩn chưa?

**Lời giải:** Cú pháp `switch` pattern matching hoàn chỉnh được chuẩn hóa ở **Java 21**. Java 17 hỗ trợ `sealed`/`record`, nhưng không nên viết ví dụ pattern switch Java 21 rồi tuyên bố chạy không preview trên JDK 17.

### Bài 14. Tại sao thêm `default` đôi khi bất lợi?

Một sealed switch đang xử lý `Email` và `Sms`, rồi team thêm `Push`.

**Lời giải:** Một nhánh `default` tổng quát có thể che giấu việc thiếu handler `Push`. Nếu muốn xử lý exhaustive với tập variant đóng, để compiler nhắc nhánh mới khi có thể.

### Bài 15. Khi input JSON có tag lạ

```json
{"kind": "expired"}
```

Consumer chỉ biết `ready`, `rejected`, `needs_review`. Nên làm gì?

**Lời giải:** Trả lỗi decode có tên, hoặc giữ nhánh unknown ở tầng giao tiếp theo hợp đồng. Không tự coi tag chưa biết là một trạng thái nghiệp vụ đã biết.

### Bài 16. `Option<T>` có mấy dạng?

**Lời giải:** `None` hoặc `Some(T)`. Trong mô hình cardinality hữu hạn, có `1 + |T|` giá trị.

### Bài 17. `Either<L,R>` chỉ dùng cho lỗi?

**Lời giải:** Không. `Left`/`Right` là hai nhánh của một tổng, ý nghĩa lỗi/thành công chỉ là quy ước thường dùng. Với hai trường hợp miền ngang hàng, tên variant cụ thể có thể tốt hơn.

### Bài 18. `Result<Option<User>,Error>` có mấy kết quả ý nghĩa?

**Lời giải:** Ba: `Err(error)`, `Ok(None)`, `Ok(Some(user))`. Chúng phân biệt lỗi tra cứu với tra cứu hợp lệ nhưng không có user.

### Bài 19. `Option<List<T>>` và `List<Option<T>>` có giống không?

**Lời giải:** Không. Loại đầu nói **toàn bộ danh sách có thể vắng**, loại sau nói **mỗi vị trí trong danh sách có thể vắng**.

### Bài 20. `Result.flatMap` có tự bắt mọi exception không?

**Lời giải:** Không. Một callback ném exception vẫn có thể ném ra ngoài nếu implementation không bắt. Result dùng để mô hình hóa những lỗi được thiết kế, không đồng nghĩa `catch(Throwable)`.

### Bài 21. Kiểu tổng có đồng nghĩa Monad không?

**Lời giải:** Không. `Result` và `Option` có những phép `flatMap` quen thuộc, nhưng một kiểu tổng tùy ý chưa tự có phép `flatMap` có ý nghĩa và tuân luật Monad.

### Bài 22. Quyết định `Ready` có nghĩa đã giữ hàng không?

**Lời giải:** Không trong chương trình bài lab. Quyết định là giá trị tính trên catalog snapshot; đặt hàng và reserve stock cần transaction/adapter ở boundary.

### Bài 23. Error precedence

SKU rỗng và quantity bằng `0`. Nhánh lỗi đầu tiên trong `decide` là gì?

**Lời giải:** `Rejected(INVALID_SKU)`, vì code chuẩn hóa và kiểm tra SKU trước quantity. Kiểu tổng không tự sắp xếp lỗi.

### Bài 24. Kết quả ở ngưỡng chính xác

Giá `1000` cent, số lượng `5`, review threshold `5000`. Nhánh nào?

**Lời giải:** `Ready(Quote(total=5000))`, bởi chính sách của bài là review khi `total > 5000`, không phải `>=`.

### Bài 25. Tràn số

`Product.unitPriceCents = Long.MAX_VALUE`, quantity `2`. Kết quả gì?

**Lời giải:** `Math.multiplyExact` ném `ArithmeticException`, được `decide` chuyển riêng thành `Rejected(AMOUNT_OVERFLOW)`.

### Bài 26. `enum` hay sum type?

Trạng thái kết nối chỉ cần `CONNECTED`, `DISCONNECTED`, `CONNECTING`, không có payload riêng.

**Lời giải:** Một `enum` có thể đủ. Nếu `CONNECTED` bắt buộc có `Session`, `DISCONNECTED` có `DisconnectReason`, nên cân nhắc sum type có payload.

### Bài 27. Cặp trạng thái nghiệp vụ

Một hồ sơ `Approved` đã có `approvalId`, nhưng `Draft` chưa có. Mô hình nào phù hợp?

**Lời giải:**

```text
DocumentState =
    Draft(DraftData)
  | Approved(ApprovalId, ApprovedData)
```

Không cần `approvalId` nullable trong một object chung. Việc chuyển trạng thái vẫn phải kiểm soát validation, quyền và concurrency.

### Bài 28. Lỗi khi mở rộng một enum

Team thêm trạng thái `ARCHIVED`, nhưng một `switch` cũ có `default -> ACTIVE`.

**Lời giải:** Nếu `ARCHIVED` không tương đương ACTIVE, default đã che nhánh chưa được xử lý. Cần test và sửa mọi handler có hợp đồng phân biệt `ARCHIVED`.

### Bài 29. “Closed world” có phù hợp plugin động?

Một API cho phép plugin bên ngoài định nghĩa bất kỳ loại command mới nào.

**Lời giải:** Một sum type đóng trực tiếp có thể quá hạn chế. Có thể chọn extension interface/open dispatch, hoặc một nhánh `Extension(pluginId,payload)` trong core sum với validation rõ.

### Bài 30. Vì sao không so mọi variant bằng `toString()`?

**Lời giải:** `toString()` là biểu diễn hiển thị, có thể thay đổi theo định dạng hoặc thiếu field. Test nên so tag, payload và invariant bằng value semantics hay visitor. Dùng summary string chỉ là phương tiện đơn giản trong demo.

### Bài 31. Dùng `null` cho trạng thái “chưa biết”

Một hệ thống có trạng thái thực sự `Unknown` do nguồn ngoài chưa phản hồi.

**Lời giải:** Nếu `Unknown` là một trường hợp nghiệp vụ có nghĩa, nên thêm variant `Unknown` hoặc `WaitingForSource`, không biểu diễn chỉ bằng `null` rồi ép caller đoán.

### Bài 32. Cách test đầy đủ nhánh

Mỗi variant có constructor riêng; cần kiểm tra gì?

**Lời giải:** Tạo ít nhất một giá trị hợp lệ của từng variant, chạy qua mỗi handler, kiểm tra output đúng và không có handler giả định field của nhánh khác. Thêm ca payload null/invalid, schema tag chưa biết và test mở rộng khi variant mới xuất hiện.

## 35. Ma trận kiểm thử chấp nhận

Với `SumTypeCheckoutDemo` và catalog đã nêu:

| ID | Request | Dự kiến |
| --- | --- | --- |
| T01 | SKU `" book-1 "`, quantity `3` | `Ready(total=3000)` |
| T02 | SKU `"BOOK-1"`, quantity `7` | `NeedsReview(total=7000,HIGH_VALUE)` |
| T03 | SKU `"BOOK-1"`, quantity `11` | `Rejected(INSUFFICIENT_STOCK)` |
| T04 | SKU `"BOOK-1"`, quantity `0` | `Rejected(INVALID_QUANTITY)` |
| T05 | SKU `null`, quantity `3` | `Rejected(INVALID_SKU)` |
| T06 | SKU `"UNKNOWN"`, quantity `3` | `Rejected(UNKNOWN_SKU)` |
| T07 | SKU `"HUGE"`, quantity `2` | `Rejected(AMOUNT_OVERFLOW)` |
| T08 | SKU `"BOOK-1"`, quantity `5` | `Ready(total=5000)` |
| T09 | SKU `"  "`, quantity `0` | `Rejected(INVALID_SKU)` do precedence |
| T10 | SKU `"BOOK-1"`, quantity `-1` | `Rejected(INVALID_QUANTITY)` |
| T11 | SKU `"BOOK-1"`, quantity `1001` | `Rejected(INVALID_QUANTITY)` |
| T12 | Thay Map gốc sau khi tạo snapshot | Quyết định vẫn dùng snapshot cũ |
| T13 | Factory `ready(null)` | Từ chối payload null |
| T14 | Constructor `Quote` có quantity `0` | Từ chối giá trị không hợp lệ |
| T15 | Visitor thiếu handler `needsReview` | Không biên dịch |
| T16 | Java 21 thêm variant nhưng quên case, không `default` | Compiler yêu cầu xem lại tính exhaustiveness |
| T17 | JSON tag `"expired"` không được hỗ trợ | Decode error theo policy |
| T18 | Cùng output payload nhưng tag khác nhau | Hai kết quả nghiệp vụ khác nhau |

T01–T08 có assertion trực tiếp trong chương trình đầy đủ. T09–T18 là **ca kiểm thử mở rộng hoặc ví dụ kiểm tra API/toolchain**, cần được bổ sung theo dự án thực tế. Không khẳng định tài liệu đã chạy bộ kiểm thử hoặc kiểm tra compiler thay cho người đọc.

### Property/invariant tests hữu ích

- Mọi decision do `decide` trả về thuộc **đúng một** variant.
- Trong `Ready`, `Quote` có SKU khác rỗng, quantity dương và total không âm.
- Trong `Rejected`, `RejectionCode` và field khác null.
- Trong `NeedsReview`, quote hợp lệ và reason khác null.
- Khi catalog và policy snapshot giống nhau, `decide` thuần cho kết quả giống nhau về **tag và payload**.
- Thêm/sửa Map nguồn **sau** khi tạo `CatalogSnapshot` không đổi kết quả dựa trên snapshot đó.
- Các visitor handler có thể phân biệt `Ready`, `Rejected`, `NeedsReview` mà không dựa vào null fields.

**Lưu ý:** code demo chưa triển khai `equals` theo giá trị cho tất cả decision/payload; test có thể so thông qua Visitor/field hoặc bổ sung `equals`/`hashCode` đúng hợp đồng. Không nên so `==` hai object quyết định độc lập để suy ra pure function sai.

## 36. Checklist thiết kế sum type trước khi dùng

1. Có thật sự nhiều trường hợp **loại trừ nhau** không?
2. Các trường hợp được liệt kê có đầy đủ theo contract không?
3. Có trạng thái “không có cờ nào” hoặc “nhiều cờ cùng bật” vô nghĩa trong model cũ không?
4. Kiểu tổng có tên phản ánh lĩnh vực nghiệp vụ không?
5. Tên mỗi variant có phân biệt ý nghĩa rõ không?
6. Có variant nào chỉ tồn tại để né `null` nhưng thiếu ý nghĩa không?
7. Payload từng nhánh có đúng những field cần thiết không?
8. Dữ liệu chung nên nằm trong envelope hay payload?
9. Có dùng product type cho những field cùng tồn tại không?
10. Constructor/factory có bảo vệ payload khỏi `null` khi không hợp lệ không?
11. Mỗi payload có invariant nghiệp vụ rõ không?
12. Dữ liệu có bất biến đủ sâu để chia sẻ an toàn không?
13. Có dùng enum khi chỉ cần trạng thái nhãn không payload không?
14. Java 8 có thiết kế Visitor hoặc cơ chế xử lý đủ nhánh không?
15. Với Java 17+, sealed hierarchy có liệt kê đúng variant không?
16. Với Java 21+, switch có exhaustive và tránh default che nhánh mới không?
17. Có chiến lược xử lý `null` ở boundary public không?
18. Có validation input ngoài trước khi dựng variant không?
19. `Result`/`Optional` có đang bị chọn sai khi cần nguyên nhân vắng mặt không?
20. Có phân biệt `Err` và `Ok(None)` không?
21. Có nhầm `Sum` với `Product` khi lồng collection/optional không?
22. Có làm rõ thứ tự kiểm tra và error precedence không?
23. Có trường hợp cần tích lũy nhiều lỗi thay vì fail-fast không?
24. Có tránh nuốt lỗi hạ tầng thành một mã nghiệp vụ giả không?
25. Có tách quyết định thuần khỏi database/transaction không?
26. Khi chuyển trạng thái, có bảo đảm source state hợp lệ không?
27. Có bảo vệ optimistic locking/version trước concurrent update không?
28. Có đưa discriminator tag vào dữ liệu serialize không?
29. Tag lạ hoặc payload sai schema có trả decode error rõ không?
30. Có chiến lược schema evolution khi thêm variant không?
31. API có cần plugin mở rộng động khiến closed type không phù hợp không?
32. Có test ít nhất một ca thành công/mỗi nhánh và các ca biên không?
33. Có test tính bất biến của snapshot và cách tạo payload không?
34. Có test handler/Visitor đủ nhánh khi variant được bổ sung không?
35. Có xem xét allocation, dispatch và latency nếu tải cao không?
36. Abstraction có làm code dễ hiểu hơn enum/null-check hiện tại không?

## 37. Tổng kết: mô tả điều có thể xảy ra bằng chính kiểu dữ liệu

Kiểu tích diễn đạt **“A và B cùng tồn tại”**:

\[
Product(A,B) = A \times B
\]

Kiểu tổng diễn đạt **“A hoặc B, đúng một lựa chọn”**:

\[
Sum(A,B) = A + B
\]

Trong thực tế, một kiểu tổng thường có **nhiều nhánh mang payload riêng**:

```text
CheckoutDecision
  = Ready(Quote)
  | Rejected(Rejection)
  | NeedsReview(ReviewCase)
```

Mô hình đó tránh các tổ hợp cờ mâu thuẫn, khiến dữ liệu từng trạng thái rõ ràng và cho phép caller viết một phép **match** xử lý đủ các lựa chọn. Java 8 có thể dùng Visitor và hierarchy được đóng cẩn thận; Java 17 có `sealed`/`record`; Java 21 hỗ trợ pattern switch với kiểm tra tính đầy đủ nhánh phù hợp.

Các kiểu `Option<T> = None | Some(T)`, `Either<L,R> = Left(L) | Right(R)` và `Result<T,E> = Ok(T) | Err(E)` là những ứng dụng nền tảng của tư duy sum type. Chúng làm trạng thái vắng mặt và lỗi trở thành **dữ liệu có kiểu**, hỗ trợ hợp thành hàm và suy luận theo trường hợp.

**Tuy nhiên, sum type không tự kiểm chứng mọi nghiệp vụ.** Constructor phải giữ invariant, boundary phải validate dữ liệu, serialization phải quản lý tag/version và side effect cần transaction/cancellation theo hợp đồng. Một nhánh `Ready` được tính thuần chỉ nói rằng **theo snapshot đầu vào** yêu cầu đủ điều kiện, không nói rằng tiền đã thu hoặc hàng đã được giữ.

**Kết luận:** dùng kiểu tổng khi nghiệp vụ có các lựa chọn loại trừ nhau và mỗi lựa chọn cần dữ liệu hoặc cách xử lý riêng. Kết hợp **sum type cho các phương án**, **product type cho các trường cùng tồn tại**, và **hàm thuần/Visitor/pattern matching** cho xử lý logic sẽ làm những trạng thái phi nghĩa khó biểu diễn, các nhánh dễ kiểm thử và thay đổi hệ thống dễ kiểm soát hơn.
