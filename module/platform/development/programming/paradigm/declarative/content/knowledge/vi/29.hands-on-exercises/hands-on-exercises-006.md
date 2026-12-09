# Thiết kế kiểm tra dữ liệu nhiều trường và trả về danh sách vi phạm

## Mục tiêu

Trong bài thực hành này, bạn sẽ xây dựng một bộ kiểm tra dữ liệu cho yêu cầu tạo đơn hàng. Validator nhận một bản ghi, kiểm tra nhiều field độc lập và các quy tắc phụ thuộc lẫn nhau, sau đó trả về toàn bộ danh sách vi phạm trong một lần gọi.

Sau khi hoàn thành, bạn có thể:

- Chuyển yêu cầu nghiệp vụ thành các rule có điều kiện rõ ràng.
- Phân biệt validation một field với validation nhiều field.
- Thiết kế kết quả vi phạm có field path, error code và message ổn định.
- Tổ chức các rule theo hướng khai báo và kết hợp chúng trong một validator.
- Thu thập mọi vi phạm độc lập thay vì dừng ở lỗi đầu tiên.
- Xử lý rule phụ thuộc mà không tạo ra lỗi dây chuyền gây hiểu nhầm.
- Kiểm soát thời gian bằng Clock để test có thể tái lập.
- Kiểm thử boundary, cross-field rule, thứ tự kết quả và tính bất biến.
- Xác định phần validation thuộc application layer và phần invariant cần được bảo vệ ở database.

## 1. Bối cảnh bài tập

Một hệ thống thương mại điện tử nhận yêu cầu tạo đơn hàng từ API. Dữ liệu đến từ client bên ngoài nên có thể thiếu field, sai kiểu miền, không nhất quán hoặc vi phạm quy tắc nghiệp vụ.

Nếu validator dừng ngay ở lỗi đầu tiên, người dùng phải sửa và gửi lại nhiều lần. Bài tập yêu cầu validator kiểm tra tất cả quy tắc có thể đánh giá an toàn và trả về một danh sách vi phạm.

Luồng xử lý mong muốn:

~~~text
Order request
     |
     v
Parse request
     |
     v
Validate fields and relationships
     |
     +---- No violations ----> Create order
     |
     +---- Violations -------> Return all violations
~~~

Validator chỉ kiểm tra dữ liệu và trả kết quả. Nó không tự sửa request, ghi database, gửi message hoặc tạo đơn hàng. Tách validation khỏi side effect giúp kết quả dễ kiểm thử và không tạo dữ liệu dở dang khi request không hợp lệ.

### 1.1. Dữ liệu đầu vào

Dùng model đơn giản sau:

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;

record OrderDraft(
    String orderId,
    String customerEmail,
    BigDecimal total,
    String currency,
    Integer itemCount,
    LocalDate orderDate,
    LocalDate requestedDeliveryDate,
    String status,
    String paymentReference
) {}
~~~

Các field cố ý dùng kiểu wrapper hoặc reference có thể null vì dữ liệu từ API có thể thiếu. Sau bước validation, application có thể chuyển dữ liệu hợp lệ sang domain model chặt chẽ hơn.

### 1.2. Hợp đồng kết quả

Mỗi vi phạm cần xác định:

- Field hoặc path bị lỗi.
- Error code ổn định để client hoặc UI xử lý.
- Message có thể hiển thị cho người dùng.
- Có thể bổ sung severity hoặc metadata nếu sản phẩm cần.

Model:

~~~java
record Violation(
    String field,
    String code,
    String message
) {}
~~~

Ví dụ:

~~~json
{
  "field": "total",
  "code": "NEGATIVE",
  "message": "Tổng tiền phải lớn hơn hoặc bằng 0"
}
~~~

Không nên dùng message làm định danh lỗi vì message có thể được dịch hoặc chỉnh sửa. Client nên dựa vào code và field.

## 2. Đọc yêu cầu và lập bảng rule

Trước khi viết code, chuyển yêu cầu thành bảng rule. Bảng này là contract của validator và là cơ sở để thiết kế test.

| Field | Điều kiện | Error code |
|---|---|---|
| orderId | Bắt buộc, không rỗng hoặc chỉ có whitespace | REQUIRED |
| customerEmail | Bắt buộc, đúng định dạng đơn giản của bài tập | REQUIRED / INVALID_FORMAT |
| total | Bắt buộc, không âm, tối đa 2 chữ số thập phân có ý nghĩa | REQUIRED / NEGATIVE / SCALE_EXCEEDED |
| currency | Bắt buộc, thuộc allowlist cấu hình | REQUIRED / UNSUPPORTED |
| itemCount | Bắt buộc, lớn hơn 0 | REQUIRED / MUST_BE_POSITIVE |
| orderDate | Bắt buộc, không nằm trong tương lai theo business timezone | REQUIRED / FUTURE_DATE |
| requestedDeliveryDate | Nếu có, không trước orderDate và không vượt quá 90 ngày sau orderDate | BEFORE_ORDER_DATE / TOO_FAR |
| status | Bắt buộc, thuộc NEW, PAID hoặc CANCELLED | REQUIRED / UNSUPPORTED |
| paymentReference | Bắt buộc khi status là PAID | REQUIRED |

### 2.1. Quy tắc nhiều field

Ngoài kiểm tra từng field, có các quy tắc liên quan đến nhiều field:

- requestedDeliveryDate được so sánh với orderDate.
- Khoảng giao hàng tối đa được tính từ orderDate.
- paymentReference chỉ bắt buộc khi status là PAID.

Các quy tắc này là cross-field validation. Chúng không thể được đánh giá đầy đủ chỉ bằng annotation trên một field riêng lẻ.

### 2.2. Giả định nghiệp vụ

Bài tập sử dụng các giả định sau:

- Currency được so sánh không phân biệt chữ hoa/thường sau khi trim.
- Email được kiểm tra theo cú pháp đơn giản phù hợp ví dụ, không nhằm thay thế xác minh email hoặc toàn bộ RFC.
- Total dùng BigDecimal; giá trị âm và số lẻ quá hai chữ số có ý nghĩa là không hợp lệ.
- Ngày nghiệp vụ được đánh giá theo một ZoneId được cấu hình rõ.
- requestedDeliveryDate có thể để trống.
- Nếu orderDate thiếu, validator bỏ qua phép so sánh delivery date với orderDate để tránh tạo lỗi dây chuyền; lỗi orderDate REQUIRED đã mô tả nguyên nhân gốc.

Nếu thay đổi một giả định, cần cập nhật cả rule table và tests.

## 3. Phân loại rule độc lập và rule phụ thuộc

Một validator thu thập tất cả lỗi cần phân biệt hai loại rule.

**Rule độc lập** có thể đánh giá mà không cần kết quả của rule khác. Ví dụ orderId rỗng và currency không được hỗ trợ có thể được báo cùng lúc.

**Rule phụ thuộc** chỉ có ý nghĩa khi dữ liệu đầu vào cần thiết tồn tại và hợp lệ. Ví dụ so sánh requestedDeliveryDate với orderDate cần orderDate.

Không nên tạo thêm lỗi gây nhiễu. Nếu orderDate bị thiếu, có thể báo orderDate REQUIRED và bỏ qua phép so sánh ngày giao hàng. Nếu status không thuộc tập cho phép, không nên kết luận paymentReference thiếu dựa trên một status chưa được hiểu.

### 3.1. Bảng phụ thuộc

| Rule | Phụ thuộc | Khi dependency không hợp lệ |
|---|---|---|
| orderId required | Không | Luôn kiểm tra |
| total non-negative | total có giá trị | Báo REQUIRED nếu null |
| delivery date range | orderDate và requestedDeliveryDate | Bỏ qua so sánh nếu orderDate null |
| payment reference required | status đã được nhận diện là PAID | Bỏ qua nếu status thiếu hoặc không hỗ trợ |

Quy tắc này làm cho danh sách vi phạm hữu ích: nó cho biết lỗi thật sự có thể kết luận từ dữ liệu hiện có.

## 4. Thiết kế ValidationContext

Một số rule cần dữ liệu ngoài request, ví dụ ngày hiện tại, timezone nghiệp vụ và danh sách currency được hỗ trợ. Đưa các dependency này vào context thay vì đọc global state bên trong validator.

~~~java
import java.time.Clock;
import java.time.ZoneId;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

record ValidationContext(
    Clock clock,
    ZoneId businessZone,
    Set<String> allowedCurrencies,
    long maxDeliveryDays
) {
    ValidationContext {
        Objects.requireNonNull(clock, "clock");
        Objects.requireNonNull(businessZone, "businessZone");
        Objects.requireNonNull(allowedCurrencies, "allowedCurrencies");

        allowedCurrencies = allowedCurrencies.stream()
            .map(code -> code.trim().toUpperCase(Locale.ROOT))
            .collect(Collectors.toUnmodifiableSet());

        if (maxDeliveryDays < 0) {
            throw new IllegalArgumentException(
                "maxDeliveryDays must be non-negative"
            );
        }
    }
}
~~~

Context được chuẩn hóa và giữ immutable. Điều này tránh việc một thread khác sửa allowlist trong lúc validation đang chạy.

### 4.1. Vì sao inject Clock?

Nếu validator gọi LocalDate.now() trực tiếp, cùng input có thể hợp lệ vào hôm nay nhưng không hợp lệ vào ngày mai. Unit test cũng phụ thuộc thời điểm thực tế.

Inject Clock cho phép test cố định thời gian:

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-12-09T10:00:00Z"),
    ZoneOffset.UTC
);

ValidationContext context = new ValidationContext(
    clock,
    ZoneId.of("Asia/Ho_Chi_Minh"),
    Set.of("VND", "USD", "EUR"),
    90
);
~~~

Ngày nghiệp vụ được lấy bằng:

~~~java
LocalDate today = LocalDate.now(
    context.clock().withZone(context.businessZone())
);
~~~

Không dựa vào timezone mặc định của máy chạy test.

## 5. Thiết kế rule theo hướng khai báo

Một rule nhận OrderDraft và ValidationContext rồi trả về danh sách vi phạm. Rule không trực tiếp sửa dữ liệu.

~~~java
@FunctionalInterface
interface ValidationRule {
    List<Violation> validate(
        OrderDraft order,
        ValidationContext context
    );
}
~~~

Validator giữ một danh sách rule theo thứ tự xác định:

~~~java
final class OrderValidator {
    private final List<ValidationRule> rules;

    OrderValidator(List<ValidationRule> rules) {
        this.rules = List.copyOf(rules);
    }

    List<Violation> validate(
            OrderDraft order,
            ValidationContext context) {

        Objects.requireNonNull(context, "context");

        if (order == null) {
            return List.of(new Violation(
                "$",
                "REQUIRED",
                "Thông tin đơn hàng là bắt buộc"
            ));
        }

        return rules.stream()
            .flatMap(rule -> rule.validate(order, context).stream())
            .toList();
    }
}
~~~

Cấu trúc này thể hiện rõ ý định: chạy từng rule trên cùng input và kết hợp tất cả vi phạm thành một kết quả. Không có rule nào dừng toàn bộ pipeline khi phát hiện lỗi.

### 5.1. Tạo các rule

Có thể tạo rule bằng method reference hoặc lambda:

~~~java
List<ValidationRule> rules = List.of(
    OrderRules::validateOrderId,
    OrderRules::validateEmail,
    OrderRules::validateTotal,
    OrderRules::validateCurrency,
    OrderRules::validateItemCount,
    OrderRules::validateOrderDate,
    OrderRules::validateDeliveryDate,
    OrderRules::validateStatusAndPayment
);

OrderValidator validator = new OrderValidator(rules);
~~~

Mỗi method kiểm tra một trách nhiệm. Khi thêm rule mới, có thể bổ sung vào danh sách mà không viết lại vòng lặp kết hợp kết quả.

Thứ tự danh sách là thứ tự output. Giữ thứ tự ổn định giúp API, test và UI có kết quả dễ dự đoán.

## 6. Cài đặt các rule mẫu

Tạo class chứa các rule. Các code block từ 6.1 đến 6.8 là những thành viên cần đặt bên trong class này:

~~~java
final class OrderRules {
    private OrderRules() {}

    // Đặt các static rule methods ở những phần tiếp theo tại đây.
}
~~~

Mỗi method trả List.of() khi không có lỗi và một hoặc nhiều Violation khi phát hiện lỗi.

### 6.1. Kiểm tra field bắt buộc

~~~java
static List<Violation> validateOrderId(
        OrderDraft order,
        ValidationContext context) {

    if (order.orderId() == null || order.orderId().isBlank()) {
        return List.of(new Violation(
            "orderId",
            "REQUIRED",
            "Mã đơn hàng là bắt buộc"
        ));
    }

    return List.of();
}
~~~

isBlank xử lý cả chuỗi rỗng và chuỗi chỉ có whitespace. Nếu contract cho phép trim rồi lưu lại, bước normalization nên được thiết kế riêng thay vì âm thầm sửa input trong validator.

### 6.2. Kiểm tra email ở mức bài tập

~~~java
static List<Violation> validateEmail(
        OrderDraft order,
        ValidationContext context) {

    String email = order.customerEmail();

    if (email == null || email.isBlank()) {
        return List.of(new Violation(
            "customerEmail",
            "REQUIRED",
            "Email khách hàng là bắt buộc"
        ));
    }

    if (!looksLikeEmail(email)) {
        return List.of(new Violation(
            "customerEmail",
            "INVALID_FORMAT",
            "Email không đúng định dạng được hỗ trợ"
        ));
    }

    return List.of();
}

private static boolean looksLikeEmail(String value) {
    if (value.chars().anyMatch(Character::isWhitespace)) {
        return false;
    }

    int at = value.indexOf('@');

    if (at <= 0 || at != value.lastIndexOf('@')
            || at == value.length() - 1) {
        return false;
    }

    String domain = value.substring(at + 1);

    return domain.contains(".")
        && !domain.startsWith(".")
        && !domain.endsWith(".");
}
~~~

Đây chỉ là kiểm tra hình dạng đơn giản để phục vụ bài tập. Hệ thống production cần policy email rõ hơn và xác minh địa chỉ bằng quy trình phù hợp. Không nên dùng một regex phức tạp tự chế để tuyên bố đã xác thực toàn bộ địa chỉ email.

### 6.3. Kiểm tra total

~~~java
static List<Violation> validateTotal(
        OrderDraft order,
        ValidationContext context) {

    BigDecimal total = order.total();

    if (total == null) {
        return List.of(new Violation(
            "total",
            "REQUIRED",
            "Tổng tiền là bắt buộc"
        ));
    }

    List<Violation> violations = new ArrayList<>();

    if (total.signum() < 0) {
        violations.add(new Violation(
            "total",
            "NEGATIVE",
            "Tổng tiền phải lớn hơn hoặc bằng 0"
        ));
    }

    if (total.stripTrailingZeros().scale() > 2) {
        violations.add(new Violation(
            "total",
            "SCALE_EXCEEDED",
            "Tổng tiền không được có quá 2 chữ số thập phân có ý nghĩa"
        ));
    }

    return List.copyOf(violations);
}
~~~

Dùng signum để kiểm tra dấu. Dùng stripTrailingZeros().scale() để không từ chối 10.000 chỉ vì giá trị được biểu diễn với nhiều số 0 cuối. Ví dụ 10.001 vẫn vượt độ chính xác hai chữ số.

Trong hệ thống đa tiền tệ, số chữ số thập phân nên lấy từ metadata của currency thay vì cố định hai chữ số cho mọi loại tiền. Bài tập cố định hai chữ số để tập trung vào cách tổ chức rule.

### 6.4. Kiểm tra currency

~~~java
static List<Violation> validateCurrency(
        OrderDraft order,
        ValidationContext context) {

    String currency = order.currency();

    if (currency == null || currency.isBlank()) {
        return List.of(new Violation(
            "currency",
            "REQUIRED",
            "Loại tiền là bắt buộc"
        ));
    }

    String normalized = currency.trim().toUpperCase(Locale.ROOT);

    if (!context.allowedCurrencies().contains(normalized)) {
        return List.of(new Violation(
            "currency",
            "UNSUPPORTED",
            "Loại tiền không được hỗ trợ"
        ));
    }

    return List.of();
}
~~~

Locale.ROOT giúp chuẩn hóa không phụ thuộc locale của máy. Rule chỉ kiểm tra giá trị; nếu cần ghi lại normalized currency, thực hiện trong bước mapping riêng sau validation.

### 6.5. Kiểm tra số lượng

~~~java
static List<Violation> validateItemCount(
        OrderDraft order,
        ValidationContext context) {

    Integer count = order.itemCount();

    if (count == null) {
        return List.of(new Violation(
            "itemCount",
            "REQUIRED",
            "Số lượng sản phẩm là bắt buộc"
        ));
    }

    if (count <= 0) {
        return List.of(new Violation(
            "itemCount",
            "MUST_BE_POSITIVE",
            "Số lượng sản phẩm phải lớn hơn 0"
        ));
    }

    return List.of();
}
~~~

### 6.6. Kiểm tra ngày đặt hàng

~~~java
static List<Violation> validateOrderDate(
        OrderDraft order,
        ValidationContext context) {

    LocalDate orderDate = order.orderDate();

    if (orderDate == null) {
        return List.of(new Violation(
            "orderDate",
            "REQUIRED",
            "Ngày đặt hàng là bắt buộc"
        ));
    }

    LocalDate today = LocalDate.now(
        context.clock().withZone(context.businessZone())
    );

    if (orderDate.isAfter(today)) {
        return List.of(new Violation(
            "orderDate",
            "FUTURE_DATE",
            "Ngày đặt hàng không được nằm trong tương lai"
        ));
    }

    return List.of();
}
~~~

Ngày đặt hàng đúng bằng today được chấp nhận. Đây là quy tắc boundary cần có test riêng.

### 6.7. Kiểm tra ngày giao hàng phụ thuộc ngày đặt hàng

~~~java
static List<Violation> validateDeliveryDate(
        OrderDraft order,
        ValidationContext context) {

    LocalDate deliveryDate = order.requestedDeliveryDate();
    LocalDate orderDate = order.orderDate();

    if (deliveryDate == null || orderDate == null) {
        return List.of();
    }

    if (deliveryDate.isBefore(orderDate)) {
        return List.of(new Violation(
            "requestedDeliveryDate",
            "BEFORE_ORDER_DATE",
            "Ngày giao hàng không được trước ngày đặt hàng"
        ));
    }

    if (deliveryDate.isAfter(
            orderDate.plusDays(context.maxDeliveryDays()))) {
        return List.of(new Violation(
            "requestedDeliveryDate",
            "TOO_FAR",
            "Ngày giao hàng vượt quá khoảng thời gian cho phép"
        ));
    }

    return List.of();
}
~~~

Nếu orderDate null, rule này bỏ qua vì không có mốc để so sánh. Validator đã báo orderDate REQUIRED. Không tạo thêm một lỗi kiểu BEFORE_ORDER_DATE khi không có dữ liệu để chứng minh điều đó.

### 6.8. Kiểm tra status và payment reference

~~~java
static List<Violation> validateStatusAndPayment(
        OrderDraft order,
        ValidationContext context) {

    String status = order.status();

    if (status == null || status.isBlank()) {
        return List.of(new Violation(
            "status",
            "REQUIRED",
            "Trạng thái đơn hàng là bắt buộc"
        ));
    }

    String normalized = status.trim().toUpperCase(Locale.ROOT);

    if (!Set.of("NEW", "PAID", "CANCELLED").contains(normalized)) {
        return List.of(new Violation(
            "status",
            "UNSUPPORTED",
            "Trạng thái đơn hàng không được hỗ trợ"
        ));
    }

    if ("PAID".equals(normalized)
            && (order.paymentReference() == null
                || order.paymentReference().isBlank())) {
        return List.of(new Violation(
            "paymentReference",
            "REQUIRED",
            "Đơn hàng đã thanh toán phải có mã tham chiếu thanh toán"
        ));
    }

    return List.of();
}
~~~

Rule này kiểm tra status trước rồi mới áp dụng điều kiện phụ thuộc. Nếu status không được nhận diện, không suy luận paymentReference là bắt buộc.

### 6.9. Imports cần có

Các snippet trên sử dụng các kiểu Java standard library sau:

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;
~~~

Có thể tách các record, interface và class thành file riêng trong project. Ví dụ dùng record và Stream.toList nên phù hợp với Java 17 trở lên.

## 7. Ghép validator hoàn chỉnh

Sau khi định nghĩa các method trong OrderRules, tạo danh sách:

~~~java
List<ValidationRule> rules = List.of(
    OrderRules::validateOrderId,
    OrderRules::validateEmail,
    OrderRules::validateTotal,
    OrderRules::validateCurrency,
    OrderRules::validateItemCount,
    OrderRules::validateOrderDate,
    OrderRules::validateDeliveryDate,
    OrderRules::validateStatusAndPayment
);

OrderValidator validator = new OrderValidator(rules);
~~~

Gọi validation:

~~~java
List<Violation> violations = validator.validate(order, context);

if (violations.isEmpty()) {
    // Map OrderDraft thành domain command và tiếp tục xử lý.
} else {
    // Trả toàn bộ violations cho API caller.
}
~~~

Không tạo order trước khi kiểm tra hoàn tất. Nếu validation thành công, application mới thực hiện bước persistence hoặc phát command.

### 7.1. Tại sao trả List thay vì boolean?

Boolean chỉ cho biết hợp lệ hay không. List cho biết:

- Có bao nhiêu lỗi.
- Field nào sai.
- Lỗi thuộc loại nào.
- UI cần hiển thị hoặc focus field nào.
- Client có thể sửa nhiều field trong một lần.

Có thể tạo helper:

~~~java
boolean isValid(List<Violation> violations) {
    return violations.isEmpty();
}
~~~

Nhưng danh sách vi phạm vẫn là kết quả chính.

## 8. Dữ liệu thực hành và kết quả mong đợi

Dùng context có thời gian cố định:

~~~java
ValidationContext context = new ValidationContext(
    Clock.fixed(
        Instant.parse("2026-12-09T10:00:00Z"),
        ZoneOffset.UTC
    ),
    ZoneId.of("Asia/Ho_Chi_Minh"),
    Set.of("VND", "USD", "EUR"),
    90
);
~~~

Tạo một request có nhiều lỗi độc lập:

~~~java
OrderDraft invalidOrder = new OrderDraft(
    " ",
    "buyer@@example",
    new BigDecimal("-12.345"),
    "XYZ",
    0,
    LocalDate.of(2026, 12, 10),
    LocalDate.of(2026, 11, 1),
    "PAID",
    " "
);
~~~

Với ngày nghiệp vụ 2026-12-09, kết quả cần có các vi phạm:

| Field | Code | Lý do |
|---|---|---|
| orderId | REQUIRED | Chỉ chứa whitespace |
| customerEmail | INVALID_FORMAT | Có nhiều ký tự @ |
| total | NEGATIVE | Tổng tiền âm |
| total | SCALE_EXCEEDED | Có hơn 2 chữ số thập phân có ý nghĩa |
| currency | UNSUPPORTED | XYZ không nằm trong allowlist |
| itemCount | MUST_BE_POSITIVE | Số lượng bằng 0 |
| orderDate | FUTURE_DATE | Ngày đặt hàng sau ngày hiện tại |
| requestedDeliveryDate | BEFORE_ORDER_DATE | Ngày giao hàng trước ngày đặt hàng |
| paymentReference | REQUIRED | Status PAID nhưng mã tham chiếu trống |

Có 9 vi phạm. Thứ tự kết quả theo thứ tự rule đã đăng ký. Hai vi phạm của total có thể cùng tồn tại vì chúng kiểm tra hai điều kiện độc lập.

### 8.1. Kiểm tra kết quả không bị dừng sớm

Nếu validator chỉ trả một lỗi đầu tiên, test trên sẽ chỉ nhận được một Violation. Yêu cầu bài tập là thu thập toàn bộ 9 lỗi có thể xác định từ input.

### 8.2. Không tạo lỗi dây chuyền

Thử input có orderDate null và requestedDeliveryDate có giá trị. Kết quả cần có orderDate REQUIRED. Rule delivery date bỏ qua phép so sánh vì thiếu mốc tham chiếu; không tự tạo lỗi BEFORE_ORDER_DATE.

## 9. Các bài tập cần hoàn thành

### Bài 1 — Cài đặt field-level rules

Hoàn thiện các rule:

- orderId bắt buộc.
- customerEmail bắt buộc và có định dạng đơn giản.
- total không null, không âm và có tối đa hai chữ số thập phân có ý nghĩa.
- currency thuộc allowlist.
- itemCount lớn hơn 0.
- orderDate không nằm trong tương lai.

**Đầu ra:** các rule độc lập trả về List<Violation>, không sửa OrderDraft.

### Bài 2 — Cài đặt cross-field rules

Hoàn thiện:

- requestedDeliveryDate không trước orderDate.
- requestedDeliveryDate không vượt quá maxDeliveryDays kể từ orderDate.
- paymentReference bắt buộc khi status là PAID.

**Đầu ra:** rule phụ thuộc bỏ qua phép kiểm tra khi dữ liệu cần thiết chưa hợp lệ, tránh báo lỗi suy diễn.

### Bài 3 — Kết hợp rule

Tạo OrderValidator nhận danh sách ValidationRule. Validator phải chạy toàn bộ rule theo thứ tự đăng ký và nối danh sách vi phạm.

**Đầu ra:** một request có nhiều lỗi trả đủ lỗi trong một lần gọi.

### Bài 4 — Giữ kết quả ổn định

Đảm bảo:

- Thứ tự rule không thay đổi giữa các lần chạy.
- Mỗi Violation có field, code và message không rỗng.
- Danh sách kết quả không thể bị caller sửa.
- Validator không mutate OrderDraft.
- Cùng input và context cố định tạo cùng danh sách vi phạm.

**Đầu ra:** test xác minh determinism và immutability.

### Bài 5 — Viết test boundary

Kiểm tra:

- orderDate đúng hôm nay được chấp nhận.
- orderDate ngày mai bị từ chối.
- deliveryDate bằng orderDate được chấp nhận.
- deliveryDate đúng orderDate + maxDeliveryDays được chấp nhận.
- deliveryDate lớn hơn giới hạn một ngày bị từ chối.
- total bằng 0 được chấp nhận.
- total bằng 10.00 được chấp nhận.
- total bằng 10.001 bị từ chối.
- itemCount bằng 1 được chấp nhận, bằng 0 bị từ chối.

**Đầu ra:** boundary test không dùng sleep hoặc thời gian hệ thống.

### Bài 6 — Thiết kế API response

Chuyển danh sách Violation thành response có cấu trúc:

~~~json
{
  "valid": false,
  "violations": [
    {
      "field": "total",
      "code": "NEGATIVE",
      "message": "Tổng tiền phải lớn hơn hoặc bằng 0"
    },
    {
      "field": "currency",
      "code": "UNSUPPORTED",
      "message": "Loại tiền không được hỗ trợ"
    }
  ]
}
~~~

**Đầu ra:** client có thể hiển thị nhiều lỗi và xử lý theo code mà không phải phân tích message.

## 10. Test plan chi tiết

Dùng JUnit để kiểm tra các ví dụ cố định. Có thể bổ sung jqwik hoặc framework property-based testing tương đương cho invariant.

### 10.1. Example-based tests

| Scenario | Kết quả mong đợi |
|---|---|
| Request hợp lệ | Danh sách rỗng |
| orderId null | orderId REQUIRED |
| orderId chỉ whitespace | orderId REQUIRED |
| total âm | total NEGATIVE |
| total có 3 chữ số thập phân có ý nghĩa | total SCALE_EXCEEDED |
| Currency ngoài allowlist | currency UNSUPPORTED |
| itemCount bằng 0 | itemCount MUST_BE_POSITIVE |
| orderDate ngày mai | orderDate FUTURE_DATE |
| Delivery trước orderDate | BEFORE_ORDER_DATE |
| Delivery quá xa | TOO_FAR |
| PAID thiếu paymentReference | paymentReference REQUIRED |
| Status không hỗ trợ | status UNSUPPORTED |

### 10.2. Property-based tests

Một số property có thể kiểm tra trên dữ liệu được sinh:

- Nếu total không null và âm, kết quả phải có total/NEGATIVE.
- Nếu itemCount không null và nhỏ hơn hoặc bằng 0, kết quả phải có itemCount/MUST_BE_POSITIVE.
- Nếu status được chuẩn hóa thành PAID và paymentReference trống, kết quả phải có paymentReference/REQUIRED.
- Nếu OrderDraft hợp lệ theo mọi rule, kết quả phải rỗng.
- Validation không thay đổi các field của OrderDraft.
- Cùng input và fixed context luôn trả cùng danh sách.
- Mọi Violation đều có field và code không rỗng.

Generator cần tạo cả input hợp lệ và không hợp lệ. Nếu chỉ sinh dữ liệu hợp lệ, test sẽ không khám phá được các đường báo lỗi.

### 10.3. Kiểm thử thứ tự và multiplicity

Một field có thể có nhiều vi phạm, như total vừa âm vừa vượt scale. Contract cần cho phép nhiều Violation có cùng field nhưng code khác nhau.

Nếu API hoặc UI cần một lỗi duy nhất cho mỗi field, hãy tạo bước grouping/presentation riêng. Không loại bỏ vi phạm trong validator nếu chúng đại diện cho các điều kiện độc lập cần được sửa.

## 11. Các lỗi thiết kế thường gặp

**Dừng ngay ở lỗi đầu tiên.** Cách này không đáp ứng yêu cầu trả toàn bộ vi phạm và buộc client sửa nhiều vòng.

**Gộp mọi lỗi thành một message chung.** Client không biết field nào cần sửa và khó quốc tế hóa.

**Dùng message làm error code.** Message thay đổi theo ngôn ngữ và wording; code cần ổn định.

**Để rule tự sửa dữ liệu.** Validation và normalization có mục đích khác nhau. Sửa input trong lúc kiểm tra khiến caller khó biết dữ liệu gốc và có thể tạo side effect bất ngờ.

**Đọc LocalDate.now() trực tiếp.** Test phụ thuộc ngày chạy và timezone máy. Inject Clock cùng ZoneId.

**Dùng double cho tiền.** Sai số floating-point có thể làm kết quả so sánh không chính xác. Dùng BigDecimal hoặc kiểu Money phù hợp.

**So sánh BigDecimal bằng equals cho nghiệp vụ số học.** equals xét cả scale; compareTo phù hợp hơn khi so giá trị số. Quy tắc scale vẫn cần được kiểm tra riêng.

**Kiểm tra cross-field khi dependency thiếu.** Điều này tạo lỗi dây chuyền. Chỉ chạy rule phụ thuộc khi có đủ dữ liệu để kết luận.

**Dùng regex email phức tạp không giới hạn.** Regex không phải cách xác minh mailbox và pattern phức tạp có thể gây chi phí không cần thiết.

**Dựa hoàn toàn vào application validation.** Hai request đồng thời vẫn có thể vượt invariant ở database. Constraint quan trọng cần được bảo vệ ở tầng persistence.

**Trả danh sách mutable.** Caller có thể sửa kết quả sau khi validation hoàn tất. Dùng List.copyOf hoặc collection immutable.

## 12. Kết hợp validation với SQL constraint

Application validator giúp trả nhiều lỗi thân thiện trước khi ghi dữ liệu. Database constraint bảo vệ invariant quan trọng ngay cả khi có một đường ghi khác bỏ qua application.

Ví dụ SQL:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    customer_email VARCHAR(320) NOT NULL,
    total DECIMAL(18, 2) NOT NULL CHECK (total >= 0),
    currency CHAR(3) NOT NULL,
    item_count INTEGER NOT NULL CHECK (item_count > 0),
    order_date DATE NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    payment_reference VARCHAR(128),
    CONSTRAINT paid_requires_reference CHECK (
        status <> 'PAID'
        OR (payment_reference IS NOT NULL AND TRIM(payment_reference) <> '')
    )
);
~~~

Một số cross-field rule có thể dùng CHECK constraint nếu database hỗ trợ và rule phù hợp, ví dụ status PAID yêu cầu payment_reference không null hoặc không rỗng.

Tuy nhiên, kiểm tra ngày dựa trên clock và timezone nghiệp vụ có thể cần application/service layer hoặc database-specific expression. Không nên sao chép rule theo hai cách khác semantics.

### 12.1. Hai tầng bảo vệ có mục đích khác nhau

- Application validation: trả nhiều lỗi, field path và message dễ hiểu.
- Database constraint: bảo vệ dữ liệu trước race condition và đường ghi khác.
- Domain logic: thực hiện các quy tắc cần transaction hoặc thông tin nhiều aggregate.

Nếu database từ chối ghi do constraint, application cần ánh xạ lỗi persistence về response phù hợp mà không làm lộ SQL hoặc thông tin nội bộ.

## 13. Tiêu chí nghiệm thu

Bài thực hành được xem là hoàn thành khi:

- [ ] Có model OrderDraft với các field của đề bài.
- [ ] Có ValidationContext immutable và inject Clock.
- [ ] Có Violation gồm field, code và message.
- [ ] Rule độc lập được tách rõ.
- [ ] Cross-field rule được tách rõ.
- [ ] Validator chạy toàn bộ rule và trả danh sách kết quả.
- [ ] Request mẫu tạo đúng 9 vi phạm đã nêu.
- [ ] Rule phụ thuộc không tạo lỗi dây chuyền khi thiếu dependency.
- [ ] Thứ tự kết quả ổn định.
- [ ] Kết quả không thể bị caller sửa.
- [ ] Test có valid case, invalid case và boundary case.
- [ ] Có property test cho ít nhất ba invariant.
- [ ] Không có side effect trong validator.
- [ ] Có giải thích phần nào cần được bảo vệ thêm bằng database constraint.

## 14. Mở rộng bài tập

Sau khi hoàn thành yêu cầu chính, có thể mở rộng theo các hướng:

### 14.1. Rule có severity

Thêm severity ERROR hoặc WARNING. Một warning có thể được hiển thị nhưng không chặn tạo đơn hàng, trong khi error phải chặn.

### 14.2. Nested object và field path

Thêm danh sách OrderLine với productId, quantity và unitPrice. Field path có thể là:

~~~text
items[2].quantity
items[2].unitPrice
~~~

Kiểm tra tổng dòng hàng có khớp với total hay không. Cần định nghĩa rounding và currency trước khi so sánh.

### 14.3. Rule cấu hình từ metadata

Thay vì hard-code allowlist currency và maxDeliveryDays, tải chúng từ configuration có version. Test phải cố định configuration snapshot để kết quả có thể tái lập.

### 14.4. Async validation

Một số rule có thể cần kiểm tra customer tồn tại hoặc payment reference đã được sử dụng chưa. Không gọi network bên trong rule thuần mà không có timeout và cancellation. Tách synchronous validation khỏi asynchronous domain checks và xác định cách gom lỗi khi một dependency không khả dụng.

### 14.5. Internationalization

Giữ error code và message key trong Violation, sau đó render message theo locale ở tầng API. Không để validator phụ thuộc locale mặc định của server.

## Kết luận

Bài thực hành xây dựng validator cho một request có nhiều field và các quan hệ nghiệp vụ giữa chúng. Thiết kế dựa trên danh sách rule giúp mỗi điều kiện có trách nhiệm rõ, có thể kiểm tra độc lập và được kết hợp thành một danh sách vi phạm ổn định.

Điểm quan trọng là thu thập mọi lỗi có thể kết luận mà không tạo lỗi dây chuyền. Rule phụ thuộc phải kiểm tra dependency trước; thời gian phải được kiểm soát bằng Clock và ZoneId; tiền phải dùng kiểu số thập phân phù hợp; kết quả cần error code và field path ổn định.

Validation ở application giúp người dùng sửa dữ liệu thuận tiện, còn database constraint bảo vệ invariant trước các đường ghi khác và race condition. Khi hoàn thành, bạn có một pipeline khai báo có thể mở rộng, kiểm thử và giải thích được cho dữ liệu nhiều trường.
