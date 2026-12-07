# Đặt tên cho các phép biến đổi theo ngữ nghĩa nghiệp vụ

Trong một chương trình theo phong cách hàm, ta thường mô tả công việc bằng chuỗi phép biến đổi: **nhận dữ liệu → kiểm tra → chuẩn hóa → tính toán → tổng hợp → trả kết quả**. Cú pháp `map`, `filter`, `flatMap`, `reduce` và `collect` giúp diễn đạt *cách* kết hợp các bước, nhưng không tự cho người đọc biết **vì sao** những bước ấy tồn tại trong nghiệp vụ.

Ví dụ:

~~~java
var result = rows.stream()
    .map(this::f)
    .filter(this::p)
    .map(this::g)
    .toList();
~~~

Đoạn trên có cấu trúc hợp lệ nhưng không thể đọc như một quy tắc nghiệp vụ. Đổi `f`, `p`, `g` thành những tên nói lên **ngữ nghĩa và hợp đồng** có thể tạo khác biệt lớn:

~~~java
var result = rows.stream()
    .map(this::parseImportedOrderLine)
    .filter(this::isEligibleForDiscount)
    .map(this::calculateDiscountedLine)
    .toList();
~~~

Người đọc lập tức nhận thấy đây là **nhập dòng đơn hàng → lọc dòng đủ điều kiện → tính dòng sau chiết khấu**. Tuy vậy, tên rõ chỉ là điểm khởi đầu: nếu `parseImportedOrderLine` bí mật ghi database, hay `calculateDiscountedLine` thay đổi đối tượng đầu vào, tên gọi có thể đánh lừa người bảo trì. **Một tên tốt phải khớp hành vi thực, kiểu dữ liệu, bất biến và ranh giới tác dụng phụ.**

Bài học thuộc chương **Gỡ lỗi và khả năng đọc** của module **FUNCTIONAL_PROGRAMMING**. Ta vận dụng tư duy *pure function*, dữ liệu bất biến, hàm bậc cao, hợp thành và kiểm soát side effect để thiết kế tên hàm giúp **đọc hiểu, suy luận, debug, kiểm thử và thay đổi phần mềm**. Ví dụ sử dụng **Java 17**, gồm Java Streams, records, Optional và các functional interface chuẩn.

Các đoạn mã ngắn minh họa từng ý tưởng trong ngữ cảnh riêng; đoạn nào cần kiểu/dịch vụ đã giới thiệu ở mục trước sẽ nêu rõ. Khi ghép thành chương trình độc lập, chỉ giữ một định nghĩa cho mỗi kiểu và bổ sung các import/class bao quanh tương ứng.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

- Đặt tên phép biến đổi theo **hành động và khái niệm miền**, thay vì chỉ dựa vào toán tử `map`/`filter`.
- Phân biệt ý nghĩa các từ **parse, normalize, validate, qualify, derive, calculate, enrich, project, aggregate, format**.
- Dùng **kiểu đầu vào/đầu ra** và tên record để biểu diễn các trạng thái đã đi qua pipeline.
- Đặt tên predicate, reducer và policy để đọc được điều kiện nghiệp vụ.
- Viết pipeline với **hàm thuần có tên** và xác định nơi có I/O, thời gian, ngẫu nhiên hoặc trạng thái mutable.
- Phân biệt **không tìm thấy**, **không hợp lệ**, **lỗi hạ tầng** và **đang chờ xử lý** qua tên và kiểu.
- Biết khi nào dùng lambda ngay tại chỗ, method reference, helper có tên hoặc functional interface miền.
- Tái cấu trúc một pipeline khó đọc thành các bước dễ test mà không phá thứ tự và ngữ nghĩa.
- Sử dụng tên hàm/biến, checkpoint và kiểm thử để khoanh vùng lỗi thay vì ghi log tùy tiện trong `map`.
- Tránh đặt tên quá dài, quá cụ thể theo công nghệ hoặc hứa điều mà hàm không bảo đảm.

## 2. Tên hàm trả lời ba câu hỏi

Một tên phép biến đổi hữu ích nên giúp suy ra:

1. **Đầu vào đang có nghĩa gì?** Một bản ghi thô từ hệ ngoài, mã khách hàng hợp lệ, số tiền đã tính?
2. **Đầu ra thay đổi điều gì?** Đã parse kiểu dữ liệu, đã chuẩn hóa định dạng, đã qua kiểm tra miền, đã cộng tổng?
3. **Hàm có làm gì ngoài biến đổi giá trị không?** Đọc database, gửi thông báo, sửa trạng thái, lấy thời gian hiện tại?

Ví dụ những tên khác nhau cho những hợp đồng khác nhau:

| Tên | Ý nghĩa hợp lý người đọc kỳ vọng |
| --- | --- |
| `parseQuantity` | Chuyển dữ liệu chữ thành số hoặc báo lỗi cú pháp |
| `validateQuantity` | Kiểm tra số theo quy tắc miền, ví dụ phải dương |
| `normalizeSku` | Đưa mã SKU về dạng chuẩn đã thống nhất |
| `calculateLineSubtotal` | Tính tiền dòng từ số lượng và đơn giá |
| `applyDiscountPolicy` | Tính kết quả sau chính sách giảm giá |
| `loadCustomerById` | Có thể thực hiện I/O để lấy dữ liệu |
| `toCustomerView` | Chiếu dữ liệu miền thành dạng hiển thị |
| `sumPayableCents` | Tổng hợp số tiền phải thanh toán theo đơn vị cent |
| `saveOrder` | Có một tác dụng phụ lưu dữ liệu |

Tên không thay thế chữ ký hàm. `calculateLineSubtotal` tốt hơn khi trả kiểu `Money` hoặc `long` được đặt tên đơn vị cụ thể, thay vì `Object`. Ngược lại, kiểu mạnh không cứu được tên chung chung như `processData` khi toàn bộ nghiệp vụ nằm trong một phương thức lớn.

## 3. Phân biệt từ vựng thuật toán với từ vựng nghiệp vụ

Đọc:

~~~java
items.stream()
    .map(...)
    .filter(...)
    .reduce(...);
~~~

ta biết về **hình dạng tính toán** nhưng chưa biết **mục đích kinh doanh**. Từ vựng thuật toán và từ vựng miền nên bổ sung cho nhau:

| Từ vựng thuật toán | Câu hỏi nó trả lời | Tên miền có thể dùng |
| --- | --- | --- |
| `map` | Biến mỗi phần tử thành gì? | `toOrderSummary`, `calculateTax` |
| `filter` | Giữ phần tử nào? | `isActiveSubscription`, `isPaymentOverdue` |
| `flatMap` | Mở rộng/làm phẳng phần tử nào? | `lineItemsOfOrder`, `validationErrorsFor` |
| `reduce`/`fold` | Kết hợp các phần tử ra sao? | `sumPayableCents`, `combineInventoryTotals` |
| `collect` | Tạo cấu trúc kết quả nào? | `groupOrdersByCustomerId` |
| `sort` | Thứ tự nào? | `sortInvoicesByDueDate` |
| `anyMatch` | Điều kiện tồn tại nào? | `hasOverdueInvoice` |

Một tên như `mapProducts` vẫn chủ yếu nói **toán tử**, không nói phép biến đổi cụ thể. `toProductCard` cho biết *đầu ra*; `calculatePriceAfterPromotion` cho biết *quy tắc*. Tuy nhiên, không cần buộc mọi lambda nhỏ thành phương thức riêng nếu câu lệnh vốn đã rõ:

~~~java
orders.stream()
    .map(Order::id)
    .toList();
~~~

`Order::id` đã diễn đạt chính xác việc lấy mã đơn hàng. Đặt tên thêm `extractOrderId` chỉ có ích nếu nơi đó cần một hợp đồng/kiểm tra bổ sung hoặc được tái sử dụng có ý nghĩa.

## 4. Bảng động từ theo ngữ nghĩa nghiệp vụ

Các nhóm từ sau **không phải chuẩn bắt buộc** của Java; đây là quy ước làm việc giúp nhóm thống nhất ý nghĩa:

| Động từ | Kỳ vọng | Ví dụ |
| --- | --- | --- |
| **parse** | Chuyển cú pháp/representation sang kiểu cấu trúc | `parseQuantityText` |
| **normalize** | Đưa cùng một ý nghĩa về biểu diễn chuẩn | `normalizeSku` |
| **validate** | Kiểm tra điều kiện miền, có thể trả lỗi | `validateOrderLine` |
| **qualify** | Xác định có đáp ứng tiêu chí/chính sách hay không | `qualifyForPromotion` |
| **derive** | Suy ra dữ liệu mới từ thông tin đã có | `deriveBillingPeriod` |
| **calculate** | Tính đại lượng theo quy tắc | `calculateSubtotalCents` |
| **apply** | Áp dụng một chính sách/quy tắc vào giá trị | `applyLoyaltyDiscount` |
| **project / to** | Chọn/đổi hình dạng dữ liệu đầu ra | `toInvoiceSummary` |
| **aggregate / sum / count** | Gộp nhiều giá trị thành kết quả | `sumPaidCents` |
| **group** | Nhóm theo một khóa có nghĩa | `groupOrdersByRegion` |
| **format** | Tạo biểu diễn dành cho người đọc/hiển thị | `formatMoneyForLocale` |
| **enrich** | Bổ sung thông tin từ nguồn khác | `enrichOrderWithCustomer` |
| **load / fetch** | Lấy dữ liệu, thường có I/O | `loadOrderById` |
| **persist / save / publish** | Gây tác dụng phụ ra hệ thống | `persistValidatedOrder` |

### Ranh giới giữa các từ rất quan trọng

`parseAmount("12.50")` có thể chuyển chữ thành `BigDecimal`; `validatePositiveAmount` kiểm tra có dương hay không; `calculateTax` dùng amount đã hợp lệ; `formatAmountForDisplay` tạo chuỗi. Nếu gom tất cả thành `convertAmount`, ta khó biết lỗi xảy ra ở cú pháp, điều kiện nghiệp vụ, tính thuế hay hiển thị.

**Không sử dụng từ “normalize” để che một phép đổi nghĩa.** Ví dụ đổi giá từ VND sang USD theo tỷ giá hiện tại không chỉ là chuẩn hóa biểu diễn: đó là **chuyển đổi đơn vị với phụ thuộc tỷ giá và thời điểm**, cần được đặt tên tường minh.

## 5. Một ví dụ xuyên suốt: từ dòng đơn hàng nhập vào đến tiền phải trả

Giả sử hệ thống nhập dữ liệu dòng đơn hàng qua CSV/API. Đầu vào có `sku`, số lượng và đơn giá ở dạng chuỗi. Nghiệp vụ quy định:

- SKU không rỗng, **không phân biệt chữ hoa/thường** và lưu dạng chữ hoa.
- Số lượng là số nguyên dương.
- Đơn giá được cung cấp **bằng cent** và không được âm.
- Tổng tiền dòng bằng số lượng nhân đơn giá, kiểm tra tràn `long`.
- Dòng có tổng trước giảm giá từ **100.000 cent** được giảm **10%**, phép chia số nguyên làm tròn xuống đến cent gần nhất.
- Phải giữ nguyên SKU và số lượng đã xác thực, không ghi dữ liệu ra ngoài trong bước tính.

Đây là **chính sách giả định của ví dụ**. Trong dự án thật, mã sản phẩm có thể phân biệt hoa/thường; không được tự chuyển `"abc"` thành `"ABC"` nếu hợp đồng không cho phép.

Luồng khái niệm:

~~~text
RawLine
   │ parseRawLine
   ▼
ParsedLine
   │ normalizeSku
   ▼
ParsedLine (SKU ở dạng chuẩn)
   │ validateOrderLine
   ▼
ValidatedLine
   │ calculatePricedLine
   ▼
PricedLine
   │ sumPayableCents
   ▼
long tổng số cent
~~~

Tên mỗi mũi tên mô tả **một lời hứa nhỏ**. Khi một test cho kết quả sai, ta biết cần kiểm tra quy tắc nhập số, chuẩn hóa SKU, validation, công thức giảm giá hay phép tổng hợp.

## 6. Mô hình dữ liệu bằng record làm lộ các giai đoạn

~~~java
record RawLine(
    String sku,
    String quantityText,
    String unitPriceCentsText
) {}

record ParsedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

record ValidatedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    ValidatedLine {
        if (sku == null || sku.isBlank() ||
            quantity <= 0 || unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "invalid validated order line"
            );
        }
    }
}

record PricedLine(
    String sku,
    long subtotalCents,
    long discountCents,
    long payableCents
) {}
~~~

`RawLine` và `ParsedLine` không tự cam kết đã qua quy tắc miền. `ValidatedLine` có compact constructor duy trì một số bất biến, nên **không thể tạo một `ValidatedLine` có SKU rỗng hoặc số lượng âm** bằng constructor thông thường. `PricedLine` mang những số tiền đã tính, không phải bản ghi cho phép tùy ý đổi giá.

### Tên kiểu là một phần của tên phép biến đổi

Xem hai chữ ký:

~~~java
Object process(Object data);

ValidatedLine validateOrderLine(ParsedLine line);
~~~

Chữ ký thứ hai bộc lộ **trạng thái trước/sau phép biến đổi**. Nó giúp trình biên dịch kiểm tra việc gọi đúng bước, giúp IDE hiển thị kiểu và giúp test viết assert rõ ràng.

**Lưu ý:** `ValidatedLine` trong ví dụ mới kiểm tra nonblank, số lượng và đơn giá. Nó **chưa** kiểm tra SKU đã uppercase theo chính sách. Nếu kiểu phải bảo đảm *cả chuẩn hóa*, có thể thêm invariant vào constructor hoặc tạo một `NormalizedSku` riêng để không ai bỏ qua bước chuẩn hóa. Tên kiểu chỉ hữu ích nếu bất biến thực sự được thực thi.

## 7. Viết từng phép biến đổi thuần có tên

Ví dụ dưới đây dùng những record ở mục 6:

~~~java
import java.util.Locale;
import java.util.Objects;

final class OrderLineTransforms {
    private OrderLineTransforms() {}

    static ParsedLine parseRawLine(RawLine raw) {
        Objects.requireNonNull(raw, "raw");

        int quantity = Integer.parseInt(
            Objects.requireNonNull(
                raw.quantityText(), "quantityText"
            ).trim()
        );

        long unitPriceCents = Long.parseLong(
            Objects.requireNonNull(
                raw.unitPriceCentsText(), "unitPriceCentsText"
            ).trim()
        );

        return new ParsedLine(
            raw.sku(),
            quantity,
            unitPriceCents
        );
    }

    static ParsedLine normalizeSku(ParsedLine line) {
        Objects.requireNonNull(line, "line");

        String sku = Objects.requireNonNull(
            line.sku(), "sku"
        ).strip().toUpperCase(Locale.ROOT);

        return new ParsedLine(
            sku,
            line.quantity(),
            line.unitPriceCents()
        );
    }

    static ValidatedLine validateOrderLine(
        ParsedLine line
    ) {
        Objects.requireNonNull(line, "line");
        return new ValidatedLine(
            line.sku(),
            line.quantity(),
            line.unitPriceCents()
        );
    }

    static PricedLine calculatePricedLine(
        ValidatedLine line
    ) {
        Objects.requireNonNull(line, "line");

        long subtotal = Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        );

        long discount = subtotal >= 100_000L
            ? subtotal / 10L
            : 0L;

        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new PricedLine(
            line.sku(),
            subtotal,
            discount,
            payable
        );
    }

    static long sumPayableCents(
        java.util.List<PricedLine> lines
    ) {
        Objects.requireNonNull(lines, "lines");
        return lines.stream()
            .mapToLong(PricedLine::payableCents)
            .reduce(0L, Math::addExact);
    }
}
~~~

Ở các bước trên, **không có ghi log, HTTP, database, đọc đồng hồ hay sửa dữ liệu đầu vào**. Với cùng input, hàm trả cùng giá trị hoặc cùng loại lỗi theo Java 17. Việc ném exception từ input không hợp lệ là một hợp đồng lỗi xác định; nó không biến `validateOrderLine` thành một thao tác ghi ngoài hệ thống.

### Tên nói chính xác điều thực hiện

| Tên hàm | Input | Output/ý nghĩa |
| --- | --- | --- |
| `parseRawLine` | `RawLine` | `ParsedLine`, trường số đã parse |
| `normalizeSku` | `ParsedLine` | `ParsedLine` có SKU dạng chuẩn theo chính sách |
| `validateOrderLine` | `ParsedLine` | `ValidatedLine` hoặc lỗi miền |
| `calculatePricedLine` | `ValidatedLine` | `PricedLine` với tiền trước/sau chiết khấu |
| `sumPayableCents` | Danh sách `PricedLine` | Tổng tiền phải trả, đơn vị cent |

**Tên không được “hứa quá”.** `parseRawLine` chưa xác minh SKU hợp lệ. `normalizeSku` không kiểm tra số lượng. `validateOrderLine` không làm phép tính tiền. `calculatePricedLine` không lưu đơn hàng.

### Kiểm tra tràn số ở cả tính dòng và tính tổng

`Math.multiplyExact` và `Math.addExact` ném `ArithmeticException` nếu vượt miền `long`. Đây là một chính sách lỗi có chủ đích cho ví dụ; trong hệ thống tiền tệ phức tạp, cần xác định rõ kiểu tiền, làm tròn, giới hạn và có thể sử dụng `BigDecimal`/value object có tên.

## 8. Ghép pipeline theo tên nghiệp vụ

~~~java
import java.util.List;

List<RawLine> rawLines = List.of(
    new RawLine(" sku-1 ", "2", "60000"),
    new RawLine("sku-2", "1", "10000")
);

List<PricedLine> priced = rawLines.stream()
    .map(OrderLineTransforms::parseRawLine)
    .map(OrderLineTransforms::normalizeSku)
    .map(OrderLineTransforms::validateOrderLine)
    .map(OrderLineTransforms::calculatePricedLine)
    .toList();

long payableTotal =
    OrderLineTransforms.sumPayableCents(priced);

System.out.println(payableTotal); // 118000
~~~

Tính nhẩm:

- `SKU-1`: `2 × 60.000 = 120.000` cent, giảm 10% = `12.000`, phải trả `108.000`.
- `SKU-2`: `1 × 10.000 = 10.000` cent, không giảm, phải trả `10.000`.
- Tổng: `118.000` cent.

Tên `priced` và `payableTotal` giúp phân biệt **danh sách dòng đã tính giá** với **tổng phải trả**. Không gọi danh sách `data2` hay tổng `result` khi có thuật ngữ rõ hơn.

### Vì sao method reference phù hợp?

Các hàm là phép biến đổi một đối số, ví dụ:

\[
\operatorname{parseRawLine}: RawLine\rightarrow ParsedLine
\]
\[
\operatorname{validateOrderLine}: ParsedLine\rightarrow ValidatedLine
\]
\[
\operatorname{calculatePricedLine}:
ValidatedLine\rightarrow PricedLine
\]

`Stream.map` nhận một `Function<T,R>` tương ứng, nên method reference làm pipeline đọc như một chuỗi **những bước đã đặt tên**. Không bắt buộc biến tất cả thành class con hoặc tạo một framework pipeline riêng.

## 9. Đặt tên khi cần hợp thành bằng Function

Không phải lúc nào ta cũng cần `Stream`. Hàm bậc cao cho phép hợp thành các phép biến đổi trên **một giá trị**:

~~~java
import java.util.function.Function;

Function<RawLine, PricedLine> priceImportedLine =
    ((Function<RawLine, ParsedLine>)
        OrderLineTransforms::parseRawLine)
    .andThen(OrderLineTransforms::normalizeSku)
    .andThen(OrderLineTransforms::validateOrderLine)
    .andThen(OrderLineTransforms::calculatePricedLine);

PricedLine line = priceImportedLine.apply(
    new RawLine("sku-1", "2", "60000")
);
~~~

Tên `priceImportedLine` cho biết **mục tiêu toàn bộ phép hợp thành**, các tên thành phần cho biết **từng bước xử lý**. Kiểu `Function<RawLine,PricedLine>` định nghĩa hợp đồng cấp ngoài.

### Khi nào không cần biến thành Function?

Nếu cùng pipeline chỉ được gọi một lần và việc khởi tạo `Function` làm khó đọc, có thể dùng một hàm thường:

~~~java
static PricedLine priceImportedLine(RawLine raw) {
    ParsedLine parsed =
        OrderLineTransforms.parseRawLine(raw);

    ParsedLine normalized =
        OrderLineTransforms.normalizeSku(parsed);

    ValidatedLine valid =
        OrderLineTransforms.validateOrderLine(normalized);

    return OrderLineTransforms.calculatePricedLine(valid);
}
~~~

Hàm thường cũng là một abstraction tốt. **Lập trình hàm không bắt buộc mọi phép biến đổi phải được cất trong biến `Function`**; điều quan trọng là tách hành vi rõ nghĩa, phụ thuộc tường minh và tránh tác dụng phụ không cần thiết.

## 10. `parse`, `normalize`, `validate` không phải ba từ đồng nghĩa

Giả sử nhập `" 00012 "` cho số lượng và `" sku-7 "` cho SKU.

**Parse** chuyển biểu diễn sang kiểu:

~~~java
int quantity = Integer.parseInt(" 00012 ".trim()); // 12
~~~

**Normalize** chọn biểu diễn chuẩn cho cùng ý nghĩa:

~~~java
String sku = " sku-7 "
    .strip()
    .toUpperCase(java.util.Locale.ROOT); // SKU-7
~~~

**Validate** kiểm tra dữ liệu có đáp ứng miền không:

~~~java
static int requirePositiveQuantity(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "quantity must be positive"
        );
    }
    return quantity;
}
~~~

Tên `parseAndValidateAndSave` cho một hàm duy nhất có thể đúng theo mô tả thô, nhưng thường là dấu hiệu **nhiều trách nhiệm đang bị gộp**. Khi parse thất bại, lỗi cú pháp cần phân biệt với vi phạm số lượng dương; khi save thất bại, đó là lỗi I/O khác.

### Những bất biến khác nhau theo thứ tự

Một số điều kiện cần kiểm tra **sau** chuẩn hóa. Ví dụ SKU `"  "` sau `strip` thành rỗng, rồi `validate` từ chối. Nếu validate ký tự trước và normalize sau, hai phiên bản có thể khác kết quả.

**Đặt tên bước rõ làm lộ thứ tự nghiệp vụ**, chứ không cho phép hoán đổi các bước tùy ý.

## 11. Normalization nên có quy tắc ổn định, thường mang tính idempotent

Một phép chuẩn hóa lý tưởng thường thỏa:

\[
\operatorname{normalize}(\operatorname{normalize}(x))
= \operatorname{normalize}(x)
\]

Đó là tính **idempotence**: chuẩn hóa lần thứ hai không thay đổi giá trị đã ở dạng chuẩn.

Ví dụ:

~~~java
import java.util.Locale;

static String normalizeSkuText(String raw) {
    return java.util.Objects.requireNonNull(raw)
        .strip()
        .toUpperCase(Locale.ROOT);
}

String first = normalizeSkuText(" sku-7 ");
String second = normalizeSkuText(first);

System.out.println(first.equals(second)); // true
~~~

Trong miền đã quy định SKU không phân biệt hoa/thường, phép này có nghĩa. Nhưng `normalizeCustomerName` có thể phải bảo tồn dấu, khoảng trắng và cách viết đặc thù; ép chữ hoa toàn bộ tên người có thể **làm mất thông tin**, không còn là normalization được chấp nhận.

### Đặt tên theo thứ được chuẩn hóa

- `normalizeSkuText`: tên rõ cho chuỗi SKU.
- `normalizePhoneNumberToE164`: chỉ dùng khi implementation thực sự đáp ứng quy tắc E.164.
- `canonicalizeEmailDomain`: nếu chỉ chuẩn hóa phần domain thì không được gọi `normalizeEmailAddress` theo nghĩa rộng mà chưa ghi hợp đồng.
- `normalizeInvoiceStatus`: cần xác định các giá trị cũ và mapping hợp lệ.

Tên càng mang một tiêu chuẩn cụ thể, **test càng phải kiểm tra tiêu chuẩn đó**. Một hàm mới chỉ `trim()` không nên được gọi `toE164PhoneNumber`.

### Khi quy tắc có version

Chính sách normalize hoặc phân loại dữ liệu có thể thay theo thời gian. Có thể đặt tên tham số/cấu hình rõ:

~~~java
record SkuNormalizationPolicy(
    boolean caseInsensitive
) {}
~~~

Nếu quy tắc thực sự có nhiều phiên bản nghiệp vụ, hãy diễn đạt **policy** hoặc **version** ở dữ liệu và test; tránh tạo hàng loạt hậu tố `V2`, `New`, `Final` không giải thích khác biệt.

## 12. Predicate phải đọc như một câu hỏi đúng/sai

Tên predicate nên phản ánh rằng kết quả là boolean, thường dùng:

- `is...` — một đặc tính hoặc trạng thái.
- `has...` — sự tồn tại của một thuộc tính.
- `can...` — quyền/khả năng theo quy tắc.
- `should...` — quyết định chính sách.
- `matches...` — thỏa một mẫu/điều kiện.

Ví dụ:

~~~java
record Invoice(
    String id,
    long outstandingCents,
    boolean cancelled
) {}

static boolean isCollectible(Invoice invoice) {
    return !invoice.cancelled()
        && invoice.outstandingCents() > 0L;
}

long count = invoices.stream()
    .filter(InvoiceRules::isCollectible)
    .count();
~~~

`InvoiceRules` và `invoices` đại diện class/danh sách được định nghĩa tại chỗ sử dụng. Đặt `isCollectible` có nghĩa hơn `checkInvoice`, bởi nó nêu **quy tắc lựa chọn**. Cần ghi rõ rằng *collectible* trong ví dụ là “chưa hủy và còn tiền phải thu”; nếu miền yêu cầu xét ngày đến hạn, danh sách chặn hoặc quyền thu nợ, tên vẫn có thể giữ nhưng **implementation phải đáp ứng đủ hợp đồng**.

### Phân biệt `isValid` với `isEligible`

- `isValidOrderLine`: dữ liệu đáp ứng ràng buộc cơ bản để tiếp tục xử lý.
- `isEligibleForPromotion`: dữ liệu hợp lệ **có đủ điều kiện hưởng ưu đãi** không.

Một đơn hàng có thể **hợp lệ nhưng không được khuyến mại**. Nếu dùng chung `valid` cho cả hai ý nghĩa, test và người đọc dễ bỏ qua bước kiểm tra quan trọng.

### Boolean đôi khi chưa đủ

~~~java
boolean eligible = isEligibleForPromotion(order);
~~~

Nếu nghiệp vụ cần nêu **lý do từ chối**, một kiểu kết quả có tên (chẳng hạn `EligibilityDecision` chứa mã lý do) có thể tốt hơn boolean. Khi đó `evaluatePromotionEligibility` diễn đạt rằng hàm **tạo quyết định có thông tin**, không chỉ trả true/false.

## 13. Tên phủ định và điều kiện kết hợp: giảm gánh nặng đọc

So sánh:

~~~java
if (!isNotAllowed(order)) {
    // Hai tầng phủ định gây khó đọc.
}
~~~

với:

~~~java
if (canSubmitOrder(order)) {
    // Điều kiện khẳng định rõ hơn.
}
~~~

Hạn chế tên phủ định kép như `isNotInvalid`. Nếu thuật ngữ miền thật sự là dạng phủ định (ví dụ `isNonRefundable` theo quy định), hãy ưu tiên thuật ngữ chuẩn của nhóm và viết test cho cả hai nhánh.

### Ghép predicate bằng hàm bậc cao

~~~java
import java.util.function.Predicate;

Predicate<Invoice> hasOutstandingBalance =
    invoice -> invoice.outstandingCents() > 0L;

Predicate<Invoice> isNotCancelled =
    invoice -> !invoice.cancelled();

Predicate<Invoice> isCollectible =
    hasOutstandingBalance.and(isNotCancelled);
~~~

`Predicate.and` biểu diễn **short-circuit** theo thứ tự: chỉ gọi predicate sau khi predicate đầu trả true. Với predicate thuần, điều này chủ yếu ảnh hưởng chi phí; với predicate có log, network hoặc sửa state, **thời điểm và số lần hiệu ứng** có thể khác.

Không dùng `Predicate` để thực hiện một hành động nghiệp vụ chỉ vì hàm phải trả boolean. Ví dụ `isPaymentProcessed` không nên **lặng lẽ gửi yêu cầu xử lý thanh toán** khi người đọc mong một phép kiểm tra trạng thái.

## 14. `map` đổi giá trị; `flatMap` bỏ một tầng ngữ cảnh

Trong Java, hai thao tác trông gần nhau nhưng khác hợp đồng:

~~~java
import java.util.Optional;

record CustomerWithNickname(
    String id,
    Optional<String> nickname
) {}

CustomerWithNickname customer = new CustomerWithNickname(
    "c-1",
    Optional.of("An")
);

Optional<Optional<String>> nested =
    Optional.of(customer).map(CustomerWithNickname::nickname);

Optional<String> flat =
    Optional.of(customer).flatMap(CustomerWithNickname::nickname);
~~~

`map` giữ cấu trúc của giá trị trả về, nên có thể tạo `Optional<Optional<String>>`. `flatMap` làm phẳng khi mapper đã trả Optional.

### Tên phương thức phải báo đúng kiểu ngữ cảnh

~~~java
static Optional<Customer> findCustomerById(String id) {
    // Truy vấn qua repository được cung cấp tại tầng tích hợp.
    throw new UnsupportedOperationException("illustrative");
}
~~~

Nếu không tìm thấy là tình huống bình thường, tên `find...` thường phù hợp với `Optional<Customer>`. Nếu thiếu là lỗi bắt buộc, `requireCustomerById` có thể phù hợp với hợp đồng trả `Customer` hoặc ném lỗi có ngữ nghĩa.

Tuy nhiên, **động từ không tạo ra hợp đồng chuẩn của Java**: các nhóm có thể dùng `get...` với Optional hoặc `find...` để ném exception. Điều cần làm là **nhất quán trong codebase và công bố rõ hành vi**.

### Dùng `flatMap` để mở quan hệ có thể vắng

~~~java
import java.util.Optional;

record UserProfile(Optional<String> displayName) {}

static Optional<String> displayNameOf(
    Optional<UserProfile> profile
) {
    return profile.flatMap(UserProfile::displayName)
        .filter(name -> !name.isBlank());
}
~~~

Tên `displayNameOf` mô tả giá trị lấy ra từ profile, còn kiểu `Optional<String>` thể hiện có thể thiếu. Không gọi nó `requireDisplayName` vì thực tế **không báo lỗi khi không có tên**.

## 15. Phân biệt thiếu dữ liệu, dữ liệu lỗi và lỗi I/O

Ba tình huống có thể làm pipeline không tạo được `Customer`:

1. Không có bản ghi tương ứng.
2. Có bản ghi nhưng dữ liệu bị lỗi định dạng.
3. Nguồn dữ liệu không kết nối được.

Nếu một phương thức:

~~~java
Optional<Customer> loadCustomer(String id);
~~~

trả `Optional.empty()` cho cả ba, caller không biết **không tìm thấy** hay **hệ thống hỏng**. Đặt tên riêng như `findCustomerById` giúp diễn đạt absence, nhưng **chữ ký/exception policy** phải làm rõ hai loại lỗi còn lại.

### Dùng kiểu lỗi có tên khi cần

~~~java
sealed interface CustomerLookupResult
    permits CustomerLookupResult.Found,
            CustomerLookupResult.NotFound,
            CustomerLookupResult.Failed {

    record Found(Customer customer)
        implements CustomerLookupResult {}

    record NotFound(String requestedId)
        implements CustomerLookupResult {}

    record Failed(String errorCode)
        implements CustomerLookupResult {}
}
~~~

Một hàm đặt tên `lookupCustomer` trả `CustomerLookupResult` giúp caller phân nhánh rõ ràng. Nhưng tên `Failed` không cho biết lỗi thuộc **dữ liệu** hay **hạ tầng**; nếu cần phân biệt, dùng các biến thể `InvalidData` và `Unavailable` hoặc mã lỗi có kiểu.

### Tránh kiểu `Result` quá tổng quát

`Result<Object,String>` có thể làm giảm khả năng tự giải thích của hệ thống nếu mọi lỗi chỉ là chuỗi tùy ý. Một `CustomerLookupResult` với các biến thể có tên giúp compiler và IDE tham gia kiểm tra những khả năng có thể xảy ra.

Trong **Functional Programming**, giá trị thiếu và lỗi được xem là một phần mô hình dữ liệu khi thích hợp. **Tên + kiểu** phải cùng truyền đạt chính sách; tên tốt không che được kiểu trả về quá mơ hồ.

## 16. Đặt tên phép tổng hợp theo đơn vị và quy luật gộp

`reduce`/`fold` là một mẫu tính toán, không phải tên nghiệp vụ:

~~~java
long result = pricedLines.stream()
    .mapToLong(PricedLine::payableCents)
    .sum();
~~~

Tên `result` chưa cho biết đang tổng hợp gì. Khi kết quả được dùng ở nhiều nơi, ta có thể đặt:

~~~java
long payableCents = pricedLines.stream()
    .mapToLong(PricedLine::payableCents)
    .reduce(0L, Math::addExact);
~~~

Hoặc trích xuất thành:

~~~java
static long sumPayableCents(
    java.util.List<PricedLine> lines
) {
    return lines.stream()
        .mapToLong(PricedLine::payableCents)
        .reduce(0L, Math::addExact);
}
~~~

`sumPayableCents` tốt hơn `reduceLines` vì tên ghi rõ **phép tổng hợp** và **đơn vị**.

### Hợp đồng kết hợp còn quan trọng khi song song hóa

Đối với phép cộng số nguyên Java, cách nhóm kết quả có thể ảnh hưởng chính sách overflow nếu dùng `Math.addExact`; nếu mọi phép cộng/tổng trung gian ở miền hợp lệ thì kết quả không đổi. `double` có sai khác làm tròn theo thứ tự nhóm, vì phép cộng dấu phẩy động không kết hợp tuyệt đối.

Một tên như `calculateAveragePrice` phải quy định có tính trọng số theo số lượng hay không:

\[
\operatorname{weightedAverage}
=
\frac{\sum_i quantity_i \times unitPrice_i}
     {\sum_i quantity_i}
\]

Khác với trung bình cộng đơn giản của các đơn giá. Nếu business yêu cầu bình quân gia quyền, tên `calculateWeightedUnitPrice` chính xác hơn `averagePrice`.

### Giữ identity và lỗi miền rõ ràng

Với danh sách rỗng, `sumPayableCents` trả `0L` theo identity của phép cộng. Đối với phép trung bình của danh sách rỗng, không thể chọn `0` như một giá trị mặc định nếu hợp đồng không cho phép; có thể trả `OptionalDouble.empty()` hoặc lỗi có kiểu.

## 17. Tên cho grouping, sorting và các phép chọn dữ liệu

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Order(String orderId, String customerId, long totalCents) {}

static Map<String, List<Order>> groupOrdersByCustomerId(
    List<Order> orders
) {
    return orders.stream().collect(
        Collectors.groupingBy(Order::customerId)
    );
}
~~~

Tên chỉ ra **khóa nhóm**. Một phương thức `groupOrders` không cho biết theo khách hàng, trạng thái, quốc gia hay ngày.

### Thứ tự là một phần hợp đồng?

~~~java
import java.util.Comparator;
import java.util.List;

static List<Order> sortOrdersByTotalAscending(
    List<Order> orders
) {
    return orders.stream()
        .sorted(Comparator.comparingLong(Order::totalCents))
        .toList();
}
~~~

Tên `sortOrdersByTotalAscending` giúp hiểu cả trường và chiều sắp. Nếu muốn sắp ổn định khi hai tổng bằng nhau, có thể thêm tie-breaker:

~~~java
.sorted(
    Comparator.comparingLong(Order::totalCents)
        .thenComparing(Order::orderId)
)
~~~

Đoạn này là **phần thay thế cho lời gọi `sorted(...)`** ở ví dụ trước, không phải câu lệnh độc lập. Nếu nghiệp vụ yêu cầu tất cả tổng bằng nhau phải sắp theo ID tăng, hãy đặt tên thể hiện thứ tự thứ cấp hoặc ghi trong hợp đồng/test.

### Tên theo mục đích thay vì công nghệ

`getTopTenOrdersByValue` có thể rõ hơn `sortOrdersThenLimit` khi **“top 10”** là ngôn ngữ nghiệp vụ. Nhưng định nghĩa “top” phải nói rõ thứ tự giảm dần, tiêu chí đồng hạng và có loại đơn bị hủy hay không. Một tên ngắn không thay lời mô tả quy tắc.

## 18. Dùng tên biến trung gian để khoanh vùng lỗi

Không nhất thiết mọi pipeline đều phải là một biểu thức nhiều dòng.

~~~java
List<ParsedLine> parsed = rawLines.stream()
    .map(OrderLineTransforms::parseRawLine)
    .toList();

List<ParsedLine> normalized = parsed.stream()
    .map(OrderLineTransforms::normalizeSku)
    .toList();

List<ValidatedLine> validated = normalized.stream()
    .map(OrderLineTransforms::validateOrderLine)
    .toList();

List<PricedLine> priced = validated.stream()
    .map(OrderLineTransforms::calculatePricedLine)
    .toList();
~~~

Trong một chuỗi đơn giản, cách này tạo nhiều collection trung gian có thể không cần thiết. Nhưng khi **điều tra một bug** về SKU hoặc giảm giá, các biến `parsed`, `normalized`, `validated`, `priced` có thể dùng làm **checkpoint logic** để so từng kết quả.

**Lựa chọn là đánh đổi**, không phải một quy tắc tuyệt đối:

- **Production pipeline ngắn, rõ:** ghép thẳng để giảm boilerplate.
- **Luồng nghiệp vụ nhiều quy tắc quan trọng:** chia hàm/đặt tên từng bước có thể dễ đọc hơn.
- **Trong test/debug:** tách checkpoint giúp xác định bước nào sai.
- **Khi workload lớn:** cân nhắc chi phí tạo collection trung gian; đo khi quan trọng.

### Tên biến phải chỉ trạng thái đã đạt được

`validated` chỉ đúng nếu bước validation **đã chạy thành công** trên mọi phần tử. Không dùng tên `validatedOrders` cho dữ liệu thô chỉ vì “sẽ được validate ở bước sau”.

Nếu validation trả tập hợp các lỗi thay vì ném exception, cần biến kết quả thành `ValidationReport` hoặc `List<ValidationResult>`, không đặt `validated` khi vẫn có nhiều record invalid bên trong.

## 19. Các phép chiếu dữ liệu nên nói rõ mục đích đầu ra

Một phép chuyển từ domain sang view/DTO có thể có tên:

~~~java
record OrderSummary(
    String orderId,
    long totalCents
) {}

static OrderSummary toOrderSummary(Order order) {
    return new OrderSummary(
        order.orderId(),
        order.totalCents()
    );
}
~~~

`toOrderSummary` làm lộ rằng đây là **phép chiếu dữ liệu**; không tạo side effect và không cập nhật order. Một tên như `convertOrder` có ít thông tin hơn vì không nói chuyển **sang dạng gì**.

### Phân biệt mapping và hành động xuất bản

~~~java
OrderSummary view = toOrderSummary(order);
publisher.publishOrderSummary(view);
~~~

Hai bước khác nhau:

1. `toOrderSummary`: thuần, trả dữ liệu.
2. `publishOrderSummary`: gây hiệu ứng gửi thông điệp.

Không đặt tên `toOrderSummary` cho một phương thức vừa ánh xạ vừa gửi message, vì người đọc sẽ không chờ đợi tác dụng phụ từ động từ `to`.

### Không lạm dụng tên mang công nghệ

Nếu cùng một phép chiếu dùng ở nhiều nơi, `toOrderSummary` có thể ổn định hơn `toKafkaOrderMessage`. Nhưng nếu schema dành riêng cho Kafka và version hóa độc lập với domain, tên `toOrderCreatedEventV1` có thể chính xác hơn.

Đặt tên theo **hợp đồng dữ liệu thực**, không theo framework một cách máy móc.

## 20. Phân biệt `enrich`, `derive` và `load`

Ba việc có thể đều “bổ sung dữ liệu” nhưng có chi phí và phụ thuộc khác nhau:

~~~java
record Customer(String id, String tier) {}
record OrderWithCustomer(Order order, Customer customer) {}
~~~

**Derive**: tính từ những gì đã có.

~~~java
static boolean isPriorityCustomer(Customer customer) {
    return "GOLD".equals(customer.tier());
}
~~~

**Enrich**: ghép dữ liệu từ nhiều nguồn **đã có trong tay**, có thể thuần:

~~~java
static OrderWithCustomer enrichOrderWithCustomer(
    Order order,
    Customer customer
) {
    return new OrderWithCustomer(order, customer);
}
~~~

**Load**: lấy dữ liệu từ nguồn ngoài, thường có I/O:

~~~java
interface CustomerRepository {
    java.util.Optional<Customer> findById(String id);
}
~~~

Nếu `enrichOrderWithCustomer` tự gọi repository, tên không nhất thiết sai trong mọi codebase, nhưng làm mờ nguồn I/O; có thể dùng `loadAndAttachCustomer` hoặc tách rõ hai lời gọi:

~~~java
Customer customer = repository.findById(order.customerId())
    .orElseThrow(() ->
        new IllegalArgumentException("customer not found")
    );

OrderWithCustomer enriched =
    enrichOrderWithCustomer(order, customer);
~~~

`repository` ở đây là implementation được tiêm từ ngoài; việc đặt tên `load...`/`find...` là **quy ước dự án**. Tách I/O khỏi phép ghép dữ liệu giúp kiểm thử transformation mà không cần database.

### Nhiệm vụ nặng vẫn có thể thuần

Một hàm tính ma trận lớn từ input có thể tốn nhiều CPU nhưng vẫn thuần. Một hàm tra cache chỉ vài microsecond có thể không thuần vì phụ thuộc state mutable. **Chi phí không phải tiêu chí xác định tính thuần**; tên nên cho thấy phụ thuộc/hiệu ứng khi chúng quan trọng.

## 21. Tên phải làm lộ ranh giới tác dụng phụ

So sánh:

~~~java
Invoice result = processInvoice(invoice);
~~~

`processInvoice` quá chung: có thể chỉ tính số tiền, có thể cập nhật trạng thái hoặc gửi email. Nếu hành vi thực là **trừ tồn kho và ghi hóa đơn**, nên thể hiện bằng API có tên rõ:

~~~java
InvoiceDecision decision = calculateInvoiceDecision(invoice);
invoiceRepository.save(decision.invoice());
eventPublisher.publish(decision.event());
~~~

`InvoiceDecision`, `invoiceRepository` và `eventPublisher` là các kiểu/đối tượng minh họa ở tầng ứng dụng. Điều quan trọng là làm rõ **chỗ tính toán** và **chỗ ghi ra ngoài**.

### Đừng cho tên `calculate` che một lời gọi ghi

~~~java
// Phản ví dụ:
static long calculateBalance(Account account) {
    account.setBalance(account.getBalance() - 100L);
    return account.getBalance();
}
~~~

Phương thức `calculateBalance` **đột biến** account; caller có thể nghĩ chỉ lấy một giá trị mà không làm thay đổi account. Nếu nghiệp vụ thật sự cần cập nhật, tên `debitAccount` hoặc `applyDebit` sẽ sát hành vi hơn, đồng thời nên xem xét bất biến, transaction và quyền sở hữu trạng thái.

### Command–query separation như một quy ước đọc mã

| Nhóm | Ví dụ | Quan sát kỳ vọng |
| --- | --- | --- |
| **Query** | `findInvoiceById`, `getAvailableBalance` | Đọc/trả dữ liệu; không tự ý sửa nghiệp vụ |
| **Pure transformation** | `calculateDueCents`, `toInvoiceView` | Input → output; không I/O |
| **Command** | `persistInvoice`, `publishPaymentEvent` | Có hiệu ứng lên hệ thống ngoài |

Một query như `findInvoiceById` **vẫn có thể đọc database**, nên không phải pure function. “Query” không có nghĩa “không dùng I/O”; nó chủ yếu hàm ý **không tạo thay đổi nghiệp vụ** theo hợp đồng.

Tên rõ giúp gỡ lỗi: nếu số dư bị sửa ngoài ý muốn, ta có thể kiểm tra các command; nếu số tiền tính sai, ưu tiên các hàm calculation.

## 22. Thời gian và ngẫu nhiên: đặt tên gắn với giá trị được truyền vào

Một hàm đặt tên `isExpired` có thể đọc đồng hồ hệ thống:

~~~java
static boolean isExpired(java.time.Instant expiresAt) {
    return java.time.Instant.now().isAfter(expiresAt);
}
~~~

Đây là phép kiểm có kết quả phụ thuộc thời gian gọi, không thuần theo tham số `expiresAt`. Muốn dễ suy luận và test:

~~~java
import java.time.Instant;

static boolean isExpiredAt(
    Instant expiresAt,
    Instant checkedAt
) {
    return !checkedAt.isBefore(expiresAt);
}
~~~

Tên `isExpiredAt` và tham số `checkedAt` làm rõ **mốc thời gian**. Chính sách ở đây coi token hết hạn **ngay tại `checkedAt == expiresAt`**.

~~~java
import java.time.Instant;

Instant expiresAt =
    Instant.parse("2026-01-01T12:00:00Z");

System.out.println(isExpiredAt(
    expiresAt,
    Instant.parse("2026-01-01T11:59:59Z")
)); // false

System.out.println(isExpiredAt(
    expiresAt,
    Instant.parse("2026-01-01T12:00:00Z")
)); // true
~~~

Ở tầng điều phối, có thể lấy `Instant now = clock.instant()` rồi truyền vào lõi thuần. `clock` thuộc dependency được cung cấp, không tự xuất hiện bên trong `isExpiredAt`.

### Ngẫu nhiên cũng là một phụ thuộc

Một hàm `generateOrderId` đọc bộ sinh ngẫu nhiên không hoàn toàn xác định theo input. Có thể tách:

~~~java
static String formatOrderId(long sequenceNumber) {
    return "ORD-" + sequenceNumber;
}
~~~

`formatOrderId` chỉ chuyển một giá trị có sẵn thành chuỗi. Việc tạo sequence an toàn giữa nhiều request là **một trách nhiệm khác**, thường nằm ở repository/ID service.

**Đừng chỉ đổi tên `randomOrderId` thành `pureOrderId` để biến nó thành thuần**. Tính thuần đến từ cách dùng dữ liệu, không phải nhãn.

## 23. Đơn vị và chính sách làm tròn phải hiện trong tên/kiểu

Biến:

~~~java
long amount = 1000L;
~~~

không nói 1000 **cent, đồng, USD, giây hay mili-giây**. Trong miền tiền tệ, nên dùng value object hoặc tên biến/field cụ thể:

~~~java
record MoneyCents(long amountCents) {
    MoneyCents {
        if (amountCents < 0L) {
            throw new IllegalArgumentException(
                "negative amount"
            );
        }
    }
}

MoneyCents shippingFee = new MoneyCents(500L);
~~~

Nếu làm việc với nhiều loại tiền tệ, một record chỉ có `long amountCents` còn thiếu **currency**. Có thể dùng kiểu chứa `Currency` và quy tắc minor units; không được giả định mọi đồng tiền có hai chữ số thập phân.

### Tên hàm phải nêu kiểu làm tròn khi đó là chính sách quan trọng

~~~java
static long calculateTenPercentDiscountRoundedDown(
    long subtotalCents
) {
    if (subtotalCents < 0L) {
        throw new IllegalArgumentException("negative subtotal");
    }
    return subtotalCents / 10L;
}
~~~

`calculateTenPercentDiscountRoundedDown` khá dài, nhưng ở một domain có nhiều chính sách làm tròn, nó mô tả điều thiết yếu. Nếu toàn hệ thống đã định nghĩa rõ `DiscountPolicy.STANDARD` với hợp đồng làm tròn, tên `calculateDiscountCents` cộng với một policy có tên có thể dễ bảo trì hơn.

### Tránh tên đánh đồng tổng trước và sau giảm giá

| Tên mơ hồ | Tên cụ thể hơn |
| --- | --- |
| `price` | `unitPriceCents` |
| `total` | `subtotalCents` hoặc `payableCents` |
| `discount` | `discountCents` hoặc `discountRate` |
| `time` | `issuedAt`, `expiresAt`, `processingDurationMillis` |
| `count` | `eligibleOrderCount` |
| `rate` | `taxRate`, `exchangeRateAtSettlement` |

Chú ý `discountRate` có thể là số thập phân như `0.10`, còn `discountCents` là tiền tuyệt đối. Tên rõ giảm nguy cơ **nhân nhầm tỷ lệ hoặc trừ nhầm hai lần**.

## 24. Hàm bậc cao và chính sách miền: tên một đối tượng hành vi

Khi nhiều nơi dùng chung một chính sách, có thể định nghĩa functional interface:

~~~java
@FunctionalInterface
interface DiscountPolicy {
    long calculateDiscountCents(long subtotalCents);
}
~~~

Đặt tên `DiscountPolicy` và `calculateDiscountCents` giàu ngữ nghĩa hơn `Function<Long,Long>` trong một miền có nhiều loại số `long`. Bản cài:

~~~java
DiscountPolicy tenPercentIfEligible = subtotalCents ->
    subtotalCents >= 100_000L
        ? subtotalCents / 10L
        : 0L;

DiscountPolicy noDiscount = subtotalCents -> 0L;
~~~

Một hàm bậc cao sử dụng policy:

~~~java
static long calculatePayableCents(
    long subtotalCents,
    DiscountPolicy policy
) {
    long discount = policy.calculateDiscountCents(subtotalCents);

    if (discount < 0L || discount > subtotalCents) {
        throw new IllegalArgumentException(
            "discount is outside allowed range"
        );
    }

    return Math.subtractExact(subtotalCents, discount);
}
~~~

`calculatePayableCents` không cần biết policy tính theo mức hội viên, mã khuyến mại hay ngưỡng số tiền. Nó chỉ giữ bất biến: **discount không âm và không vượt subtotal**.

### Đặt tên policy theo điều kiện thật

`tenPercentIfEligible` vẫn có phần mơ hồ: *eligible* dựa trên gì? Nếu threshold là cố định theo miền, `tenPercentForSubtotalsAtLeast100000Cents` có thể chính xác hơn nhưng dài. Một lựa chọn cân bằng là:

~~~java
DiscountPolicy highValueOrderDiscount = subtotalCents ->
    subtotalCents >= 100_000L
        ? subtotalCents / 10L
        : 0L;
~~~

và định nghĩa `highValue` trong tài liệu/policy test. Khi threshold là cấu hình, đặt tên dữ liệu như `minimumEligibleSubtotalCents`.

**Không cần viết class `HighValueOrderDiscountPolicyImpl` nếu một lambda có tên và hợp đồng rõ đã đủ.** Nhưng nếu policy có vòng đời, bộ nhớ trạng thái, nhiều chức năng hoặc yêu cầu DI/phân quyền, class/interface phong phú có thể hợp lý.

## 25. Tên hàm và thông báo lỗi phải thống nhất

Một lỗi:

~~~text
Exception in thread "main":
  java.lang.IllegalArgumentException: invalid data
~~~

không chỉ ra bước nào và trường nào hỏng. Tên hàm rõ đã giúp stack trace, nhưng lỗi cũng nên truyền thông tin **đúng mức cần thiết**:

~~~java
static int parseQuantityText(String text) {
    try {
        return Integer.parseInt(
            java.util.Objects.requireNonNull(text).trim()
        );
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(
            "quantityText must be an integer", ex
        );
    }
}
~~~

Tên `parseQuantityText` khớp lỗi cú pháp. Hàm này **chưa** kiểm tra số dương; lỗi `quantity <= 0` thuộc `validatePositiveQuantity`.

### Error code nên có tên ổn định

Trong hệ thống có API, UI hoặc nhiều ngôn ngữ, một lỗi miền có thể dùng:

~~~java
enum OrderLineErrorCode {
    INVALID_QUANTITY_FORMAT,
    QUANTITY_NOT_POSITIVE,
    NEGATIVE_UNIT_PRICE,
    INVALID_SKU,
    SUBTOTAL_OVERFLOW
}
~~~

Mã lỗi ổn định hữu ích hơn việc caller phải parse chuỗi message. `NumberFormatException` và `ArithmeticException` có thể được chuyển thành loại lỗi miền ở **ranh giới phù hợp**, không nhất thiết bắt mọi exception trong từng lambda nhỏ.

### Tránh ghi dữ liệu nhạy cảm vào thông báo

Không nên đưa mật khẩu, access token, số thẻ hoặc toàn bộ request người dùng vào message/log. Tên hàm và error code thường đủ để xác định **loại thất bại**; chi tiết nhạy cảm cần được redacted theo chính sách hệ thống.

## 26. Dùng tên để gỡ lỗi mà không biến `Stream.map` thành logger

Đôi khi người viết thêm:

~~~java
stream.peek(System.out::println)
    .map(this::calculatePrice)
    .toList();
~~~

`peek` có thể hữu ích để quan sát tạm trong một số hoàn cảnh, nhưng không phù hợp làm **cơ chế audit hoặc logging bắt buộc**. Stream là lazy; terminal operation có thể short-circuit hoặc tối ưu một số bước, và pipeline song song có thể chạy callback khác thứ tự.

### Đừng dùng `peek` để giữ một bất biến nghiệp vụ

~~~java
long count = java.util.stream.Stream.of("A", "B", "C")
    .peek(value -> audit(value))
    .count();
~~~

Đoạn này là **phản ví dụ** với `audit` minh họa. Với một nguồn Stream đã biết kích thước và một số tổ hợp thao tác, implementation được phép tối ưu `count` mà không duyệt toàn bộ phần tử; không được dựa vào `peek` để khẳng định đã gọi audit ba lần.

Thay vào đó, một pipeline thuần trả giá trị/command, rồi **imperative shell** xử lý logging/audit theo hợp đồng rõ.

### Log ở ranh giới mà có thể định danh nghiệp vụ

~~~java
PricedLine priced = priceImportedLine(raw);

logger.debug(
    "priced order line, sku={}, payableCents={}",
    priced.sku(),
    priced.payableCents()
);
~~~

`logger` ở ví dụ là dependency của tầng điều phối, không phải một field bí mật trong `OrderLineTransforms`. Log giúp biết **đã hoàn thành bước tính giá**, trong khi các test thuần xác minh kết quả.

Nếu giá hoặc SKU là dữ liệu nhạy cảm trong một hệ thống cụ thể, cần thay bằng mã correlation/identifier phù hợp và redaction; không mặc nhiên cho rằng mọi trường nghiệp vụ đều được phép log.

## 27. Checkpoint kiểm thử đáng tin hơn log ngẫu nhiên

Một cách gỡ lỗi có hệ thống là viết test cho **mỗi phép biến đổi có tên**:

~~~java
RawLine raw = new RawLine(" sku-1 ", "2", "60000");

ParsedLine parsed = OrderLineTransforms.parseRawLine(raw);
if (parsed.quantity() != 2) {
    throw new AssertionError("parse quantity");
}

ParsedLine normalized =
    OrderLineTransforms.normalizeSku(parsed);
if (!"SKU-1".equals(normalized.sku())) {
    throw new AssertionError("SKU normalization");
}

ValidatedLine validated =
    OrderLineTransforms.validateOrderLine(normalized);

PricedLine priced =
    OrderLineTransforms.calculatePricedLine(validated);

if (priced.subtotalCents() != 120_000L ||
    priced.discountCents() != 12_000L ||
    priced.payableCents() != 108_000L) {
    throw new AssertionError("pricing policy");
}
~~~

Test trên có khả năng chỉ ra **bước cụ thể** sai. Nếu test parse fail, không cần đoán lỗi ở database; nếu giá sai, xem `calculatePricedLine`.

### Tên bài test nên nói tình huống và kết quả

Ví dụ với JUnit (phần tên phương thức minh họa):

~~~java
// @Test
// void normalizeSku_removesSurroundingWhitespaceAndUppercases() { ... }
//
// @Test
// void validateOrderLine_rejectsNonPositiveQuantity() { ... }
//
// @Test
// void calculatePricedLine_appliesTenPercentAboveThreshold() { ... }
//
// @Test
// void sumPayableCents_rejectsOverflow() { ... }
~~~

Không nên đặt mọi test `test1`, `test2` hoặc `shouldWork`. Khi CI báo một test fail, tên test phải cho nhóm biết **lời hứa nào vừa bị phá**.

### Đọc test cũng là đọc định nghĩa nghiệp vụ

Nếu yêu cầu “đạt ngưỡng từ 100.000 cent” thì các ca **99.999, 100.000 và 100.001** phải được kiểm tra. Một test chỉ dùng 120.000 có thể bỏ sót lỗi điều kiện `>` vs `>=`.

## 28. Property-based thinking: kiểm tra quy luật chứ không chỉ ví dụ

Những hàm đã đặt tên cho phép định nghĩa **luật kiểm thử**:

### Luật 1 — chuẩn hóa idempotent

\[
\forall s,\quad normalizeSkuText(normalizeSkuText(s))
= normalizeSkuText(s)
\]

(trên tập đầu vào được phép bởi hợp đồng).

### Luật 2 — tổng bằng giá trị trước giảm trừ phần giảm

\[
payableCents = subtotalCents - discountCents
\]

với `0 ≤ discountCents ≤ subtotalCents`.

### Luật 3 — không âm

\[
quantity>0,\ unitPriceCents\geq0
\Longrightarrow
subtotalCents\geq0
\]

trong điều kiện phép nhân **không tràn** `long`.

### Luật 4 — cộng các dòng độc lập

Nếu các tổng dòng ở miền hợp lệ và không tràn:

\[
sumPayableCents(A\mathbin{+\!\!+}B)
= sumPayableCents(A)+sumPayableCents(B)
\]

với `+\!\!+` là phép nối danh sách.

Các luật này không có nghĩa một phép cộng `long` dùng `Math.addExact` luôn cho cùng kết quả nếu trung gian bị tràn: **tiền đề không tràn phải được nêu rõ**.

### Một kiểm tra bằng Java thuần

~~~java
import java.util.List;

static void verifyPricingInvariants() {
    List<RawLine> samples = List.of(
        new RawLine(" a ", "1", "99999"),
        new RawLine("b", "1", "100000"),
        new RawLine("c", "3", "50000")
    );

    for (RawLine raw : samples) {
        PricedLine line = priceImportedLine(raw);

        if (line.payableCents() !=
            line.subtotalCents() - line.discountCents()) {
            throw new AssertionError("payable invariant");
        }

        if (line.discountCents() < 0L ||
            line.discountCents() > line.subtotalCents()) {
            throw new AssertionError("discount invariant");
        }
    }
}
~~~

Đây là kiểm tra trên một tập mẫu, không tự thành framework property-based testing. Một công cụ như jqwik có thể sinh nhiều trường hợp và thu nhỏ phản ví dụ, nhưng **quy luật thuộc hợp đồng nghiệp vụ** vẫn phải do người viết xác định.

## 29. Tái cấu trúc một pipeline khó đọc mà không đổi ngữ nghĩa

Một đoạn mã ban đầu:

~~~java
List<PricedLine> priced = rawLines.stream()
    .map(x -> {
        int q = Integer.parseInt(x.quantityText().trim());
        long p = Long.parseLong(x.unitPriceCentsText().trim());
        String s = x.sku().strip().toUpperCase(
            java.util.Locale.ROOT
        );

        if (s.isBlank() || q <= 0 || p < 0) {
            throw new IllegalArgumentException("invalid");
        }

        long t = Math.multiplyExact((long) q, p);
        long d = t >= 100_000L ? t / 10L : 0L;
        return new PricedLine(s, t, d, t - d);
    })
    .toList();
~~~

Nó có thể đúng trong phạm vi dữ liệu ví dụ, nhưng một lambda lớn làm người đọc phải:

- Tự suy ý nghĩa `q`, `p`, `s`, `t`, `d`.
- Tìm nơi kết thúc bước parse và nơi bắt đầu điều kiện miền.
- Phát hiện quy tắc uppercase SKU.
- Nhận ra threshold và cách làm tròn của chiết khấu.
- Kiểm tra overflow và các lỗi `NumberFormatException`, `NullPointerException`, `IllegalArgumentException`.

Một bản chia các bước đã có:

~~~java
List<PricedLine> priced = rawLines.stream()
    .map(OrderLineTransforms::parseRawLine)
    .map(OrderLineTransforms::normalizeSku)
    .map(OrderLineTransforms::validateOrderLine)
    .map(OrderLineTransforms::calculatePricedLine)
    .toList();
~~~

### Đổi tên không có nghĩa được đổi hành vi

Hai phiên bản **cần kiểm thử tương đương** trên dữ liệu hợp lệ, lỗi và các giá trị biên. Có thể xuất hiện khác biệt:

- Vị trí/loại exception khi một input có nhiều lỗi.
- Cách xử lý SKU null.
- Kiểm tra overflow của phép trừ (bản refactor dùng `Math.subtractExact`).
- Thời điểm các callback được gọi khi terminal operation hoặc pipeline thay đổi.
- Chính sách trim/strip, Unicode hoặc uppercase.

Tách bước là cơ hội **làm rõ hợp đồng**, không phải quyền tự động thay yêu cầu. Khi behavior cũ không rõ, hãy viết tests mô tả hành vi có chủ ý trước, rồi thống nhất thay đổi nào là **bug fix** và thay đổi nào chỉ là **refactor**.

### Trình tự refactor an toàn

1. **Chụp hợp đồng hiện có** bằng test giá trị, lỗi và thứ tự hiệu ứng quan trọng.
2. **Đặt tên biến tạm** theo đơn vị/khái niệm để dễ đọc ngay.
3. **Trích xuất helper thuần** đầu tiên, không trộn I/O.
4. **Tách parse, normalize, validate, calculate** nếu đó là các trách nhiệm khác nhau.
5. **Đặt tên record cho trạng thái dữ liệu** và kiểm tra bất biến tại ranh giới.
6. **Ghép lại pipeline** bằng method references hoặc hàm điều phối có tên.
7. **So lại correctness** trên ca thông thường, ca biên và ca lỗi.
8. **Đo hiệu năng** nếu thay đổi tạo thêm copy/boxing hoặc nằm trên đường chạy nóng.

Không nên đổi thêm SQL, cache, retry hoặc business rules trong cùng một thay đổi chỉ để “đơn giản hóa” việc review.

## 30. Tên hàm và tên kiểu phải nhất quán ở các tầng

Một hệ thống thường có:

~~~text
HTTP/CSV input
    │
    ▼
RawOrderLineDto
    │ parseOrderLineDto
    ▼
ParsedOrderLine
    │ normalizeOrderLine
    ▼
NormalizedOrderLine
    │ validateOrderLine
    ▼
ValidatedOrderLine
    │ calculateOrderLinePrice
    ▼
PricedOrderLine
    │ toOrderLineResponse
    ▼
OrderLineResponse
~~~

Tên record có thể dài, nhưng nó bộc lộ trạng thái **trước/sau**. Không nhất thiết hệ thống nhỏ phải tạo bảy record; chỉ tạo khi việc phân biệt trạng thái giúp ngăn lỗi thật sự hoặc cải thiện API.

### Một số tên đặc biệt dễ nhầm

| Tên | Cần hỏi gì trước khi dùng? |
| --- | --- |
| `Order` | Order đang draft, pending, paid hay cancelled? |
| `Price` | Đơn giá, giá sau giảm, tổng dòng hay tổng đơn? |
| `Balance` | Số dư hiện tại, khả dụng hay đã giữ chỗ? |
| `User` | Dữ liệu auth identity, hồ sơ người dùng hay bản ghi DB? |
| `Status` | Trạng thái từ provider hay trạng thái nghiệp vụ đã chuẩn hóa? |
| `Result` | Giá trị thành công, lỗi, hay report nhiều dòng? |
| `Date` | Ngày theo múi giờ nào hay một thời điểm tuyệt đối? |
| `Count` | Số phần tử input, số hợp lệ hay số đã xử lý? |

Ví dụ, một pipeline xử lý thanh toán có thể cần:

~~~java
record PaymentRequested(String requestId, long amountCents) {}
record PaymentAuthorized(String authorizationId) {}
record PaymentCaptured(String captureId) {}
~~~

Những tên này bộc lộ **trạng thái nghiệp vụ khác nhau**, không phải ba nhãn tùy ý cho cùng một object. Nếu một hàm `authorizePayment` trả `PaymentCaptured`, đó là dấu hiệu hợp đồng có thể sai hoặc tên hàm không phản ánh đúng hành động.

### Không “kiểu hóa” bằng cast để thay validation

Viết `(ValidatedOrderLine) data` hoặc dùng một constructor public không có kiểm tra để “đổi tên trạng thái” không khiến dữ liệu được kiểm tra thực sự. **Bất biến phải được thiết lập bởi hành vi** chứ không chỉ bằng tên kiểu.

## 31. Giữ một từ điển nghiệp vụ chung trong nhóm

Đặt tên có giá trị khi **những người bảo trì hiểu cùng một nghĩa**. Điều này gắn với khái niệm *ubiquitous language* trong Domain-Driven Design: thuật ngữ trong code, test, tài liệu và trao đổi với chuyên gia nghiệp vụ nên nhất quán.

Ví dụ nhóm cần thống nhất:

| Thuật ngữ | Định nghĩa trong miền ví dụ |
| --- | --- |
| **Subtotal** | Tổng trước khi trừ khuyến mại |
| **Discount** | Khoản tiền giảm, tính theo cent |
| **Payable** | Số tiền phải thanh toán sau giảm giá |
| **Eligible** | Đủ điều kiện nhận một chính sách |
| **Validated** | Đã đạt các ràng buộc đầu vào đã định nghĩa |
| **Normalized** | Đã về dạng chuẩn; không nhất thiết là valid |
| **Committed** | Trạng thái đã được lưu/ghi nhận theo policy |
| **Published** | Thông điệp đã được gửi/ghi nhận theo hợp đồng publisher |

Một dự án có thể dùng `netAmount` thay `payableCents`, nhưng phải có định nghĩa rõ: trong kế toán, “net” có thể mang nhiều nghĩa tùy thuế/phí/khuyến mại.

### Tên cũng là một hợp đồng cần review

Khi một requirement thay đổi từ “giảm 10% trên subtotal” sang “giảm 10% sau thuế”, người review nên kiểm tra những tên như `calculateDiscountCents` hoặc `applyPromotionBeforeTax` có còn đúng không. Một tên không còn khớp implementation làm tăng nguy cơ **debug theo hiểu nhầm**.

### Không cần Việt hóa mọi identifier

Bài giảng dùng tiếng Việt, code Java có thể dùng tiếng Anh theo thói quen nhóm. Vấn đề không phải tiếng Anh hay tiếng Việt, mà là **một thuật ngữ có một nghĩa ổn định**. Tránh nơi gọi `customer`, nơi gọi `client`, nơi gọi `member` nếu cả ba thực ra chỉ một thực thể mà không có phân biệt nghiệp vụ.

## 32. Khi nào nên dùng lambda tại chỗ, khi nào nên trích xuất tên?

Tối ưu khả năng đọc không phải tạo thật nhiều phương thức nhỏ:

~~~java
// Rõ và ngắn, không nhất thiết cần helper:
orderIds.stream().map(String::trim).toList();
~~~

So với:

~~~java
// Trích xuất chỉ có ích nếu có thêm chính sách miền:
orderIds.stream()
    .map(OrderIds::normalizeExternalId)
    .toList();
~~~

Nếu `normalizeExternalId` chỉ gọi `trim` và dự án không có ý nghĩa đặc biệt cho việc chuẩn hóa, tên mới có thể tạo **indirection** không đáng có. Nhưng nếu quy tắc còn kiểm tra ký tự, chuẩn Unicode, case hoặc định dạng đối tác, một helper có tên trở nên rất hữu ích.

### Quy tắc thực dụng để trích xuất

Nên cân nhắc trích xuất khi:

1. Một biểu thức đại diện **quy tắc nghiệp vụ có tên**.
2. Cùng quy tắc xuất hiện ở nhiều nơi.
3. Có các ca lỗi/biên đáng kiểm thử độc lập.
4. Biểu thức có nhiều thao tác làm mất ý nghĩa chính của pipeline.
5. Tên mới làm rõ **hành vi, đơn vị hoặc phụ thuộc**.
6. Nhóm thường xuyên phải debug ở chính bước đó.

Không nhất thiết trích xuất chỉ vì lambda có hơn một dòng, hoặc vì một quy tắc “mọi method chỉ có một statement”. Điều cần tối ưu là **thời gian hiểu đúng và thay đổi an toàn**.

### Tránh tên mô tả lại toàn bộ câu lệnh

`addOneToIntegerAndReturnResult` không chắc tốt hơn `increment`. `filterListByNotCancelledAndPositiveOutstandingAmount` có thể quá dài nếu miền đã có khái niệm `collectibleInvoice`.

Một tên ngắn, đúng thuật ngữ miền và có test/hợp đồng rõ thường tốt hơn một câu tiếng Anh dài nhưng mơ hồ.

## 33. Khả năng đọc và hiệu năng không phải hai thái cực

Trong Java, trích xuất hàm thường không đồng nghĩa chắc chắn có thêm chi phí lời gọi đáng kể ở runtime: **JIT có thể inline** method nhỏ. Nhưng không nên lấy điều đó làm cam kết rằng mọi wrapper hoặc closure đều miễn phí.

Một số đánh đổi:

- **Một pipeline Stream liền mạch** có thể tránh tạo nhiều collection trung gian.
- **Các biến checkpoint dạng List** cải thiện quan sát nhưng có thể tăng allocation khi dữ liệu lớn.
- **Primitive streams** như `IntStream`/`LongStream` có thể giảm boxing so với `Stream<Integer>`.
- **Named functions** thường dễ profile hơn một lambda khổng lồ về mặt ngữ nghĩa, nhưng cách hiển thị method trong profiler vẫn phụ thuộc compiler/JIT.
- **Hàm thuần** có thể dễ parallel hóa hơn callback sửa state, song song hóa còn có overhead và giới hạn tài nguyên.
- **Giữ I/O ở biên** giúp phân biệt chậm do database với chậm do tính giá.

### Đặt tên để đo đúng đoạn code

~~~java
long subtotalCents = calculateSubtotalCents(validatedLine);
long discountCents = discountPolicy
    .calculateDiscountCents(subtotalCents);
long payableCents = Math.subtractExact(
    subtotalCents,
    discountCents
);
~~~

Đoạn này làm rõ **ba khâu**; khi metric cho thấy time-out ở repository, không nên tối ưu `calculateSubtotalCents` trước khi đo. Ngược lại, nếu profile chứng minh phép tính chạy hàng triệu lần và boxing chiếm đáng kể, có thể refactor giữ tên miền nhưng dùng API primitive.

Benchmark phải giữ **cùng kết quả và phụ thuộc** trước khi kết luận một phiên bản nhanh hơn. Tên giúp nhóm xác định *đang đo thao tác nào*, không phải chứng cứ tốc độ.

## 34. Ma trận chọn tên theo hợp đồng

| Câu hỏi | Cách diễn đạt tốt | Tránh |
| --- | --- | --- |
| Biểu diễn từ ngoài sang kiểu Java? | `parseImportedQuantity` | `fixData` |
| Đưa mã về dạng chuẩn? | `normalizeSku` | `cleanAll` |
| Kiểm tra bất biến? | `validateOrderLine` | `doCheck` |
| Chọn đối tượng đủ điều kiện? | `isEligibleForPromotion` | `flag` |
| Tính tiền của một dòng? | `calculateLineSubtotalCents` | `transformLine` |
| Gộp tiền nhiều dòng? | `sumPayableCents` | `reduceData` |
| Chiếu domain sang response? | `toOrderSummary` | `changeOrder` |
| Bổ sung dữ liệu đã biết? | `enrichOrderWithCustomer` | `updateOrder` nếu không sửa |
| Tải từ storage? | `findOrderById`/`loadOrderById` | `mapOrder` |
| Gửi message? | `publishOrderCreatedEvent` | `processOrder` |
| Kiểm tra thời hạn tại mốc? | `isExpiredAt` | `isExpired` có đồng hồ ẩn |
| Tính bằng một policy? | `calculateDiscountCents` | `applyFunc` |
| Trả lỗi có kiểu? | `lookupCustomer` → `CustomerLookupResult` | `getData` → `Object` |

Ma trận này là gợi ý cho **cách suy nghĩ**, không phải luật buộc mọi method phải có tiền tố. Đôi khi `Order::totalCents` đã đủ, đôi khi `convertTo...` là thuật ngữ nhóm đã thống nhất, và đôi khi một phép xử lý cần thêm thông tin về quyền/transaction trong contract.

## 35. Những lỗi đặt tên thường gặp

| Lỗi | Tại sao gây khó đọc/gỡ lỗi | Hướng sửa |
| --- | --- | --- |
| `process`, `handle`, `doWork` cho mọi bước | Không nói đầu ra hoặc tác dụng phụ | Đặt tên hành vi miền cụ thể |
| `f`, `g`, `x1`, `data2` trong logic dài | Người đọc phải suy ý nghĩa từ nội dung | Dùng `validated`, `priced`, `payableCents` |
| `mapOrders` khi thực tế gọi DB | Che I/O phía sau Stream | Tách `load...` và `to...` |
| `isValid` nhưng thực tế xét đủ điều kiện ưu đãi | Lẫn validation với eligibility | `isEligibleFor...` |
| `normalize` nhưng tự sửa tỷ giá hoặc giảm giá | Có thể đổi ý nghĩa dữ liệu | `convert...`/`apply...` với policy rõ |
| `parse` nhưng đồng thời ghi dữ liệu | Trộn cú pháp với tác dụng phụ | Tách `parse...` và `persist...` |
| `calculate` nhưng sửa input mutable | Kỳ vọng hàm thuần bị phá | Tạo giá trị mới hoặc đặt tên command rõ |
| `get`/`find` luôn được hiểu là thuần | Query có thể đọc hệ ngoài | Tài liệu hóa I/O và lỗi |
| `require...` trả Optional rỗng | Tên hứa có giá trị bắt buộc | Dùng `find...` hoặc đổi policy lỗi |
| `amount`, `total`, `duration` không đơn vị | Dễ tính/sắp sai | `amountCents`, `durationMillis` |
| `totalPrice` vừa subtotal vừa payable | Mơ hồ khi đổi ưu đãi | Phân biệt trước/sau giảm |
| `isNotInvalid` | Phủ định kép gây đọc nhầm | Dùng predicate khẳng định |
| `OrderV2NewFinal` | Không mô tả khác biệt hợp đồng | Tên trạng thái/schema/version có nghĩa |
| `calculateAverage` nhưng dùng mean có trọng số | Sai định nghĩa nghiệp vụ | `calculateWeightedAverage...` |
| `toDto` nhưng có gọi HTTP | Che I/O và lỗi hạ tầng | Tách mapping khỏi transport |
| `validated` cho dữ liệu chưa kiểm tra | Tên trạng thái sai sự thật | Chỉ đặt sau bước validate thành công |
| `enrich` bằng query N+1 không lộ chi phí | Khó phát hiện bottleneck | Thiết kế batch load, tách IO |
| Tên method quá dài nhưng vẫn mơ hồ | Tăng boilerplate, không thêm ý nghĩa | Chốt thuật ngữ trong glossary |
| Thay tên mà không cập nhật test/tài liệu | Các phần trong nhóm hiểu khác nhau | Review contract cùng code và tests |
| Dùng tên tốt để thay kiểm tra bất biến | Hàm vẫn có thể trả kết quả sai | Thêm type/validation/assert phù hợp |

**Không có bộ tiền tố nào tự động tạo ra code dễ hiểu.** Đặt tên chỉ thành công khi logic, kiểu dữ liệu và tác dụng phụ thực sự làm đúng lời hứa ấy.

## 36. Bài tập thực hành

Các bài tập dùng **Java 17**. Hãy bắt đầu bằng cách viết **hợp đồng đầu vào/đầu ra**, rồi mới chọn tên và triển khai. Nếu bài yêu cầu refactor, so kết quả trước/sau trên ca hợp lệ, biên và lỗi. Các đoạn mã ngắn trong bài là ví dụ **theo ngữ cảnh riêng**: những record hoặc method trùng tên ở các mục khác nhau thể hiện các phương án minh họa, không phải toàn bộ các đoạn đều được ghép nguyên xi vào một file Java duy nhất.

### Bài 1 — Đặt tên từ hành vi thật

Cho các hàm:

~~~java
int f(String text);
boolean check(Order order);
long run(List<PricedLine> lines);
OrderView convert(Order order);
~~~

Giả sử lần lượt chúng parse số lượng, kiểm tra đơn được khuyến mại, tính tổng tiền phải trả và chiếu sang DTO hiển thị. Đổi tên sao cho thấy **mục đích và đơn vị**. Nêu thông tin còn thiếu để có thể chọn một tên thật chính xác.

### Bài 2 — Tách ba trách nhiệm

Một hàm `fixSkuAndQuantity` nhận `RawLine`, trim/uppercase SKU, parse quantity và từ chối quantity không dương. Hãy tách thành **parse → normalize → validate**, đặt tên input/output và chọn nơi giữ invariant. So sánh hai bản trên SKU whitespace và số lượng `"0"`.

### Bài 3 — Khi chuẩn hóa làm thay đổi ý nghĩa

Một mã khách hàng phân biệt chữ hoa/thường: `"Ab1"` và `"ab1"` là **hai mã khác nhau**. Hãy đánh giá hàm `normalizeCustomerId` đang `toUpperCase(Locale.ROOT)`. Điều gì sai về hợp đồng? Nếu chỉ được xóa whitespace đầu/cuối, hãy đặt tên và viết test phù hợp.

### Bài 4 — Idempotence của normalization

Viết `normalizeSkuText` và kiểm tra:

~~~java
normalizeSkuText(normalizeSkuText(raw))
    .equals(normalizeSkuText(raw))
~~~

trên các input hợp lệ gồm chữ hoa/thường, dấu cách, Unicode và chuỗi đã chuẩn. Giải thích vì sao idempotence **không đủ** để chứng minh phép chuẩn hóa giữ đúng ý nghĩa miền.

### Bài 5 — Predicate nghiệp vụ

Cho hóa đơn có `cancelled`, `outstandingCents` và `dueAt`. Viết hai predicate riêng: `isUnpaid` và `isOverdueAt(invoice, checkedAt)`. Tạo `isCollectibleAt` theo policy do đề bài tự quy định. Vì sao không nên dùng chung `isValid` cho cả ba điều kiện?

### Bài 6 — Phủ định và short-circuit

So sánh `!isNotAllowed(order)` với `canSubmitOrder(order)`. Thiết kế predicate cần hai điều kiện: `hasValidAddress` và `isWithinCreditLimit`. Dùng `Predicate.and` trên callback thuần; sau đó cho callback thứ hai ghi log và mô tả **thứ tự/số lần gọi** có thể bị ảnh hưởng thế nào bởi short-circuit.

### Bài 7 — Tên và Optional

Thiết kế:

~~~java
Optional<Customer> findCustomerById(String id);
Customer requireCustomerById(String id);
~~~

Quy định rõ khi không tìm thấy, khi dữ liệu từ provider lỗi và khi provider timeout. Tại sao không nên cho mọi lỗi trở thành `Optional.empty()`? Đề xuất các kiểu lỗi hoặc sealed result có tên.

### Bài 8 — Map và flatMap

Cho `UserProfile(Optional<String> displayName)` và `Optional<UserProfile>`. Viết `displayNameOf` bằng `flatMap`. Giải thích kiểu kết quả khi thay bằng `map` và đặt tên rõ cho hàm trả một tên **bắt buộc** thay vì Optional.

### Bài 9 — Đặt tên cho tổng hợp

Cho danh sách `PricedLine`, viết `sumPayableCents` không bỏ qua overflow. Viết thêm `countDiscountedLines` và `groupPricedLinesBySku`. Chỉ ra lý do `aggregateData` là tên không đủ. Với danh sách rỗng, mỗi hàm trả gì?

### Bài 10 — Đơn vị và làm tròn

Một chương trình có `double rate`, `long amount` và `long total`. Thiết kế lại tên/kiểu để phân biệt `taxRate`, `subtotalCents` và `payableCents`. Quy định làm tròn tiền khi nhân tỷ lệ, viết test ở ngưỡng và giá trị không chia hết. Vì sao `calculateTotal` có thể quá mơ hồ?

### Bài 11 — Tách I/O và phép biến đổi

Cho một `CustomerRepository` và một `Order`. Thiết kế:

1. `findCustomerById` để đọc từ nguồn ngoài.
2. `enrichOrderWithCustomer` để tạo giá trị ghép dữ liệu.
3. `toOrderSummary` để tạo response.

Xác định bước nào **thuần**, bước nào có thể chặn I/O. Viết test cho bước thuần **không cần repository thật**.

### Bài 12 — Biến điều kiện thành policy có tên

Hệ thống có giảm giá 10% cho dòng hàng từ 100.000 cent. Định nghĩa `DiscountPolicy` bằng functional interface và một implementation lambda. Đặt tên chính sách cho biết điều kiện. Viết `calculatePayableCents` kiểm tra `0 ≤ discount ≤ subtotal`. Giải thích vì sao truyền `Function<Long,Long>` có thể kém rõ hơn trong miền chứa nhiều đại lượng tiền.

### Bài 13 — Tách phụ thuộc thời gian

Một hàm `isExpired(expiresAt)` gọi `Instant.now()` bên trong. Chuyển thành `isExpiredAt(expiresAt, checkedAt)` và viết test cho trước hạn, **đúng thời điểm hết hạn** và sau hạn. Tại sao việc đưa `Clock` vào tầng điều phối dễ test hơn việc dùng sleep để đợi thời gian trôi?

### Bài 14 — Gỡ lỗi bằng checkpoint

Cho pipeline nhập đơn dài với ba phép `map` không tên. Một lỗi làm giảm giá bị áp dụng **hai lần**. Hãy trích xuất các hàm `parseRawLine`, `normalizeSku`, `validateOrderLine`, `calculatePricedLine`, kiểm tra từng đầu ra và viết test ngưỡng 99.999/100.000/100.001 cent.

Đặt tên biến checkpoint giúp chỉ đúng giai đoạn có sai số. Sau khi sửa, quyết định có giữ collection trung gian trong production hay ghép pipeline lại.

### Bài 15 — Không dùng peek làm audit

Một pipeline dùng `peek(auditService::record)` và terminal `count()`. Giải thích vì sao không được kết luận audit luôn chạy cho mọi phần tử. Viết lại phần lõi thành phép biến đổi **trả command dạng dữ liệu**, rồi để service điều phối ghi audit với chính sách lỗi và idempotency rõ.

### Bài 16 — Refactor có kiểm soát hành vi

Một lambda `map` 25 dòng parse, normalize, validate và tính phí. Viết test characterization trước khi trích xuất; ghi lại các ca malformed input, null, overflow và chính sách chiết khấu. Sau đó thực hiện refactor theo từng commit, chỉ thay tên/hình dạng hàm mà không tự đổi business rule.

### Bài 17 — Chọn mức trừu tượng

Với hai cách:

~~~java
orders.stream().map(Order::id).toList();
orders.stream().map(OrderTransforms::extractOrderId).toList();
~~~

Hãy quyết định khi nào cần `extractOrderId`. Nếu hàm chỉ gọi `order.id()`, nó có thêm giá trị gì? Nếu business yêu cầu **normalize external ID** trước khi xuất, tên nào làm rõ trách nhiệm mới?

### Bài 18 — Từ điển nghiệp vụ

Một nhóm dùng ba từ `total`, `net` và `finalAmount` cho cùng một số; nhóm khác dùng `total` cho tiền **trước thuế**. Viết glossary ngắn định nghĩa `subtotalCents`, `taxCents`, `discountCents`, `payableCents`, đồng thời đặt tên các hàm chuyển giữa các giai đoạn. Lập kế hoạch sửa tên trong code, test và tài liệu để tránh breaking API ngoài ý muốn.

### Bài 19 — Tên, lỗi và bảo mật

Hàm `parsePaymentToken` ném exception chứa toàn bộ token nhập vào khi parse lỗi. Đặt lại tên nếu hàm thực chất **kiểm tra chữ ký**, phân biệt parse/validate/verify, và thay thông báo lỗi bằng error code không lộ secret. Viết test chứng minh thông báo lỗi không chứa token.

### Bài 20 — Review một pipeline thực tế

Cho đoạn mã sau:

~~~java
var result = rows.stream()
    .map(this::convert)
    .filter(this::check)
    .map(this::process)
    .peek(this::log)
    .collect(java.util.stream.Collectors.toList());
~~~

Hãy phỏng vấn tác giả theo **năm câu hỏi**: dữ liệu đầu vào là gì, thế nào là hợp lệ, `process` có I/O không, kết quả cuối là gì, `log` có bắt buộc không? Đề xuất tên mới, kiểu trung gian, ranh giới hiệu ứng và test cho ít nhất hai quy tắc. Nếu chưa đủ thông tin nghiệp vụ, **không tự bịa logic** để đổi tên.

## 37. Checklist trước khi đặt tên hoặc tái cấu trúc phép biến đổi

1. **Tên có nói ngữ nghĩa miền không?** Hay chỉ lặp từ `map`, `filter`, `process`?
2. **Input/Output đang ở giai đoạn nào?** Raw, parsed, normalized, validated, priced, persisted?
3. **Động từ có đúng hành vi không?** Parse, normalize, validate, calculate, project, enrich, save?
4. **Tên có hứa quá điều được kiểm chứng không?** Ví dụ `validated` khi dữ liệu chưa validate?
5. **Có phân biệt validation và eligibility không?** “Hợp lệ” khác “được hưởng chính sách”.
6. **Predicate có đọc như câu hỏi boolean không?** Tránh phủ định kép và tên chung chung.
7. **Có thông tin đơn vị, chiều và chính sách làm tròn không?** Cent, rate, thời gian, thứ tự?
8. **Có phụ thuộc thời gian/ngẫu nhiên ẩn không?** Nếu có, có thể truyền giá trị thời điểm hoặc generator?
9. **Hàm có sửa state hoặc I/O không?** Tên có làm lộ side effect và ranh giới ownership?
10. **Từng bước có bất biến được kiểm tra không?** Type/record/validation bảo vệ điều được tên hứa?
11. **Thiếu dữ liệu và lỗi được phân biệt thế nào?** Optional, Result hay exception với contract rõ?
12. **Tên aggregation mô tả phép gộp nào?** Sum, count, average có trọng số, group by khóa gì?
13. **Thứ tự pipeline có ý nghĩa không?** Normalize trước validate, discount trước/sau tax?
14. **Hàm có được kiểm thử độc lập không?** Có ca ngưỡng, lỗi và property cho mỗi tên?
15. **Có đang thêm abstraction không cần thiết không?** Lambda đơn giản đã tự giải thích chưa?
16. **Nếu tạo checkpoint List, có xét chi phí dữ liệu trung gian không?** Không tối ưu mù, đo khi cần.
17. **Có dùng Stream callback cho audit bắt buộc không?** Nên chuyển hiệu ứng ra tầng điều phối.
18. **Thuật ngữ có nhất quán trong codebase không?** Code, tests, docs và chuyên gia miền cùng nghĩa?
19. **Refactor có giữ hành vi quan sát được không?** Không trộn thay đổi quy tắc với đổi tên.
20. **Tên và kiểu có giúp debug đúng bước không?** Từ stack trace/test failure biết nên kiểm tra đâu?
21. **Có đảm bảo bảo mật khi đặt lỗi/log không?** Không lộ token, dữ liệu cá nhân hoặc thông tin nhạy cảm.
22. **Có tương thích API công khai không?** Đổi tên/schema ở biên có thể cần migration.

## 38. Ghi nhớ

**Tên phép biến đổi tốt nói lên một quy tắc nghiệp vụ và hợp đồng dữ liệu, không chỉ mô tả toán tử Java được sử dụng.** `parseRawLine`, `normalizeSku`, `validateOrderLine`, `calculatePricedLine` và `sumPayableCents` cho thấy **dữ liệu đang đi từ trạng thái nào sang trạng thái nào**, ở bước nào có thể có lỗi và ở bước nào cần kiểm tra một bất biến.

**Tên phải khớp hành vi thực**. Một phương thức `calculate` không nên âm thầm ghi database; `isValid` không được trộn với điều kiện khuyến mại; `normalize` không được tự ý đổi ý nghĩa dữ liệu; `find`/`require` phải có chính sách thiếu giá trị rõ ràng. Kiểu dữ liệu có tên, input tường minh, record bất biến, functional interface miền và test theo hợp đồng giúp lời hứa ấy có cơ sở.

Trong **FUNCTIONAL_PROGRAMMING**, các hàm thuần và phép hợp thành tạo cơ hội đặt tên từng bước như những **đơn vị suy luận**. Chúng giúp refactor pipeline dài, cô lập lỗi bằng checkpoint và test, đồng thời tách các tác dụng phụ như load/save/publish ra ranh giới được điều phối. Không cần viết helper cho mọi lambda hay xây framework chỉ để có nhiều tên: mục tiêu là **đủ rõ để người khác đọc đúng, debug nhanh, kiểm thử chính xác và thay đổi quy tắc an toàn**.
