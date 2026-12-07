# Thiết kế giao diện hàm nghiệp vụ khi kiểu có sẵn chưa diễn đạt rõ ý nghĩa

Java cung cấp nhiều **functional interface** trong gói `java.util.function`: `Function<T,R>`, `Predicate<T>`, `Consumer<T>`, `Supplier<T>`, `BiFunction<T,U,R>` và những biến thể chuyên biệt. Chúng là công cụ đủ tốt cho phần lớn phép biến đổi hoặc callback đơn giản. Tuy nhiên, khi chương trình phát triển, kiểu `Function<Order, Boolean>` hoặc `Predicate<Customer>` đôi khi **không cho người đọc biết hành vi ấy đại diện cho quy tắc nghiệp vụ nào**, có cần một hợp đồng lỗi đặc biệt hay có được phép thực hiện tác dụng phụ không.

Khi đó, một **giao diện hàm nghiệp vụ** (*domain-specific functional interface*) có thể giúp diễn đạt rõ ý định: `OrderEligibilityRule`, `PaymentAuthorizer`, `CustomerLookup` hoặc `ShippingQuoteCalculator`. Mỗi tên trở thành một phần của ngôn ngữ dùng chung trong dự án. Java vẫn cho phép dùng **lambda** và **method reference**, nhưng kiểu đích giờ đây nói rõ trách nhiệm và ràng buộc thay vì chỉ nêu hình dạng toán học của hàm.

Bài học nằm trong chương **Giao diện hàm Java** của module **Functional Programming**. Trọng tâm không phải tạo càng nhiều interface càng tốt, mà là biết **khi nào các interface có sẵn đã đủ, khi nào một kiểu riêng thực sự tạo giá trị**, và làm sao thiết kế nó để vẫn giữ các nguyên tắc hàm thuần khiết, dữ liệu bất biến, hợp thành có luật và ranh giới tác dụng phụ rõ ràng.

Các ví dụ ưu tiên **Java 8** để giải thích nền tảng. Mỗi đoạn mã trình bày một phần của ví dụ; các tên lớp và interface được giới thiệu trong đoạn trước có thể được dùng lại ở đoạn sau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện trường hợp `Function`, `Predicate`, `Consumer` và các interface chuẩn là đủ; phân tích trường hợp cần **tên kiểu nghiệp vụ riêng**.
2. Thiết kế một interface có **một phương thức trừu tượng** (*single abstract method*, SAM) và dùng `@FunctionalInterface` để kiểm tra hợp đồng.
3. Đặt tên interface, phương thức SAM, tham số, kiểu trả về và ngoại lệ sao cho phản ánh **ý nghĩa thật** của phép tính.
4. Phân biệt một **quy tắc boolean**, một **quyết định có lý do**, một **tác vụ I/O**, và trường hợp cần chuyển lỗi thành dữ liệu.
5. Thêm `default`/`static` method để hợp thành khi có luật rõ ràng, tránh làm biến dạng ngữ nghĩa nghiệp vụ.
6. Tránh bẫy của **overload**, **generic**, **boxing**, **capture**, tác dụng phụ và checked exception.
7. Kiểm thử giao diện hàm ở cả mức chức năng, hợp đồng nghiệp vụ và khả năng thay thế hiện thực.

## 1. Vì sao một kiểu hàm đúng chữ ký vẫn có thể thiếu ý nghĩa?

Xét hai callback:

```java
import java.util.function.Predicate;

Predicate<Order> canReceiveCoupon;
Predicate<Order> canBeShipped;
```

Cả hai đều có kiểu `Predicate<Order>`, nghĩa là nhận `Order` và trả `boolean`. Nhưng chúng mô tả **hai câu hỏi nghiệp vụ khác nhau**. Nếu một phương thức nhận một `Predicate<Order>` chung chung, ta có thể vô tình chuyển quy tắc vận chuyển vào nơi cần quy tắc ưu đãi. Trình biên dịch vẫn chấp nhận vì hình dạng kiểu hoàn toàn giống nhau.

Một cách cải thiện là đặt **tên tham số và phương thức** thật rõ:

```java
void calculateCoupon(
        Order order,
        Predicate<Order> couponEligibility
) {
    // Sử dụng điều kiện couponEligibility.test(order).
}
```

Cách này có thể **đủ tốt** với API nhỏ, nơi mọi người đều hiểu trách nhiệm của `Predicate`. Nhưng nếu quy tắc được lưu trữ, chuyển qua nhiều lớp, có nhiều hiện thực, cần thêm hợp đồng hoặc xuất hiện nhiều lần ở ranh giới module, kiểu chuyên biệt sẽ có giá trị.

Ví dụ:

```java
@FunctionalInterface
interface CouponEligibility {
    boolean permits(Order order);
}

@FunctionalInterface
interface ShippingEligibility {
    boolean permits(Order order);
}
```

Hai interface có **cùng hình dạng SAM**, nhưng là **hai kiểu danh nghĩa khác nhau** (*nominal types*). Java không tự coi `CouponEligibility` và `ShippingEligibility` là thay thế được cho nhau. Điều đó giảm khả năng truyền nhầm quy tắc, đồng thời giúp chữ ký công khai thể hiện đúng ngôn ngữ nghiệp vụ.

> Kiểu nghiệp vụ riêng không tự chứng minh một lambda tuân thủ quy tắc. Nó làm rõ **điều đang được yêu cầu** và tạo điểm đặt tài liệu, kiểm thử, quy ước về ngoại lệ hoặc cách hợp thành. Tính đúng đắn vẫn phụ thuộc vào hiện thực.

## 2. Trước khi tạo interface mới, hãy xem loại có sẵn đã đủ chưa

Một số interface chuẩn rất phổ biến:

| Interface chuẩn | Phương thức trừu tượng | Vai trò điển hình |
|---|---|---|
| `Function<T,R>` | `R apply(T value)` | Biến đổi `T → R` |
| `Predicate<T>` | `boolean test(T value)` | Kiểm tra điều kiện |
| `Consumer<T>` | `void accept(T value)` | Thực hiện hành động nhận `T` |
| `Supplier<T>` | `T get()` | Cung cấp giá trị không cần tham số |
| `UnaryOperator<T>` | `T apply(T value)` | Biến đổi `T → T` |
| `BinaryOperator<T>` | `T apply(T left,T right)` | Kết hợp hai `T` thành một `T` |
| `BiFunction<T,U,R>` | `R apply(T left,U right)` | Biến đổi hai giá trị |
| `Comparator<T>` | `int compare(T a,T b)` | Xác định quan hệ thứ tự |

Ví dụ, nếu một phép tính đơn giản chỉ chuyển tên người dùng thành chữ thường, không cần tạo `UserNameLowercaser` riêng chỉ để thay `Function<String,String>`:

```java
import java.util.Locale;
import java.util.function.UnaryOperator;

UnaryOperator<String> lowercase =
        value -> value.toLowerCase(Locale.ROOT);
```

Trong một pipeline thuần khiết, kiểu và tên biến đã đủ diễn đạt hành vi. Tạo thêm interface có thể khiến mã dài và khó khám phá hơn.

### 2.1. Dấu hiệu nên tiếp tục dùng interface chuẩn

- Callback là **phép biến đổi kỹ thuật tổng quát**, không mang quy tắc nghiệp vụ riêng.
- Hàm được dùng **cục bộ**, chỉ một hoặc vài dòng, và tên biến/tham số đã thể hiện đủ mục đích.
- Người dùng API quen với quy ước `map` nhận `Function`, `filter` nhận `Predicate`.
- Không cần hợp đồng ngoại lệ khác, ràng buộc vòng đời đặc biệt hoặc phương thức hợp thành mang ý nghĩa miền dữ liệu.
- Interface chuẩn cung cấp sẵn `and`/`or`, `compose`/`andThen` hoặc biến thể primitive đáp ứng được nhu cầu.

### 2.2. Dấu hiệu nên cân nhắc interface nghiệp vụ riêng

- Nhiều hành vi **cùng chữ ký nhưng không được phép nhầm lẫn**.
- Cần một **tên kiểu ổn định** xuất hiện trong API công khai hoặc tài liệu nghiệp vụ.
- Kết quả không chỉ là `boolean`/`void` mà là quyết định hoặc thông tin lỗi đặc thù.
- Hợp đồng có **checked exception**, quyền hủy hoặc điều kiện tiền đề riêng.
- Nhiều hiện thực cần cùng lời hứa về **tính thuần khiết**, giới hạn tác dụng phụ, thứ tự và cách xử lý trường hợp biên.
- Muốn cung cấp **default method** để hợp thành hoặc **static factory** mang quy tắc rõ ràng.

**Câu hỏi quyết định:** interface riêng có tạo ra thông tin và khả năng ngăn lỗi **vượt quá** những gì một tên biến `Predicate<Order>` đã cung cấp không?

## 3. Quy tắc SAM và `@FunctionalInterface`

Java chấp nhận lambda làm hiện thực của một **functional interface**: interface mà các phương thức trừu tượng của nó, sau khi áp dụng các quy tắc về kế thừa và các phương thức tương ứng `Object`, có thể được biểu diễn bằng **một phương thức chức năng**.

```java
@FunctionalInterface
interface OrderEligibilityRule {
    boolean allows(Order order);
}

OrderEligibilityRule minimumAmount =
        order -> order.getTotalCents() >= 100_000L;
```

Annotation `@FunctionalInterface` khiến **trình biên dịch kiểm tra** interface đáp ứng hợp đồng này. Annotation không bắt buộc về mặt cú pháp, nhưng rất nên dùng vì nó phát hiện việc vô ý thêm một phương thức trừu tượng thứ hai.

### 3.1. `default` và `static` không làm mất tính chất SAM

```java
import java.util.Objects;

final class Customer {
    private final String id;
    private final boolean active;

    Customer(String id, boolean active) {
        this.id = Objects.requireNonNull(id, "id");
        this.active = active;
    }

    String getId() {
        return id;
    }

    boolean isActive() {
        return active;
    }
}

@FunctionalInterface
interface CustomerRule {
    boolean accepts(Customer customer);

    default CustomerRule negate() {
        return customer -> !this.accepts(customer);
    }

    static CustomerRule acceptAll() {
        return customer -> true;
    }
}
```

`accepts` là phương thức trừu tượng duy nhất. `negate` là phương thức `default` có thân; `acceptAll` là phương thức `static` có thân. Vì vậy interface vẫn là functional interface.

Các interface còn có thể chứa phương thức `private` hỗ trợ hiện thực trong những phiên bản Java phù hợp (từ Java 9), nhưng điều đó không làm thay đổi tiêu chí SAM.

### 3.2. Thêm phương thức trừu tượng thứ hai sẽ phá hợp đồng

```java
// KHÔNG hợp lệ dưới annotation @FunctionalInterface:
// @FunctionalInterface
// interface BrokenRule {
//     boolean accepts(Customer customer);
//     String describe(Customer customer);
// }
```

Một lambda không thể đồng thời xác định hai hành vi không có hiện thực. Nếu muốn thêm mô tả, hãy cân nhắc **dữ liệu metadata riêng**, một phương thức `default` có ý nghĩa hợp lệ, hoặc một **đối tượng chiến lược đầy đủ** không nhất thiết phải là functional interface.

### 3.3. Tên phương thức SAM nên diễn đạt nhiệm vụ

So sánh:

```java
@FunctionalInterface
interface CustomerEligibility {
    boolean isEligible(Customer customer);
}

@FunctionalInterface
interface CustomerFormatter {
    String format(Customer customer);
}
```

`isEligible` và `format` giúp người đọc hiểu cách gọi. Khi một loại callback mang ý nghĩa miền dữ liệu, đừng mặc định phải đặt tên `apply` hay `accept` chỉ để giống `Function`.

Tuy vậy, một tên như `validate` cần gắn với kiểu kết quả đúng: nếu chỉ trả `boolean`, người dùng không nhận được **lý do thất bại**. Nếu nghiệp vụ cần giải thích, thiết kế trả `Decision` hoặc `Result` thay vì chỉ đổi tên phương thức.

## 4. Ví dụ xuyên suốt: quy tắc duyệt đơn hàng

Giả sử hệ thống cần xét một đơn hàng có được đi tiếp tới bước đóng gói không. Ta dùng lớp dữ liệu bất biến ở mức tham chiếu và thuộc tính đơn giản, tương thích Java 8:

```java
final class Order {
    private final long totalCents;
    private final boolean customerActive;
    private final int itemCount;

    Order(long totalCents, boolean customerActive, int itemCount) {
        if (totalCents < 0 || itemCount < 0) {
            throw new IllegalArgumentException("Dữ liệu đơn hàng âm");
        }
        this.totalCents = totalCents;
        this.customerActive = customerActive;
        this.itemCount = itemCount;
    }

    long getTotalCents() {
        return totalCents;
    }

    boolean isCustomerActive() {
        return customerActive;
    }

    int getItemCount() {
        return itemCount;
    }
}
```

Vì các trường là `final` và chứa các kiểu nguyên thủy, lớp này không cho phép thay đổi trạng thái qua API đã khai báo. Nếu các trường chứa `List` hoặc các đối tượng mutable, còn cần bản sao phòng vệ hoặc cấu trúc bất biến phù hợp.

### 4.1. Lựa chọn đầu tiên: `Predicate<Order>`

```java
import java.util.function.Predicate;

Predicate<Order> customerActive = Order::isCustomerActive;
Predicate<Order> hasItems = order -> order.getItemCount() > 0;
Predicate<Order> meetsMinimum =
        order -> order.getTotalCents() >= 100_000L;

Predicate<Order> canPack =
        customerActive.and(hasItems).and(meetsMinimum);

Order example = new Order(150_000L, true, 2);
boolean allowed = canPack.test(example); // true
```

Nếu quy tắc chỉ dùng trong một phương thức cục bộ, cách này **rõ và đủ**. `Predicate.and` đã có phép kết hợp theo logic AND, giúp tránh tự cài đặt những quy tắc phổ biến.

### 4.2. Khi quy tắc trở thành hợp đồng liên module

Giả sử quy tắc được chuyển giữa tầng chính sách đơn hàng, điều phối đóng gói và thư viện kiểm thử. Ta có thể đặt tên riêng:

```java
@FunctionalInterface
interface PackingEligibility {
    boolean allows(Order order);
}

@FunctionalInterface
interface CouponEligibility {
    boolean allows(Order order);
}

final class PackingService {
    boolean check(Order order, PackingEligibility rule) {
        return rule.allows(order);
    }
}
```

Giờ một biến kiểu `CouponEligibility` **không tự động** được chấp nhận ở tham số kiểu `PackingEligibility`, dù cả hai đều nhận `Order` và trả `boolean`. Hệ thống kiểu danh nghĩa của Java buộc người gọi sử dụng đúng khái niệm.

```java
PackingEligibility activeAndNonEmpty =
        order -> order.isCustomerActive()
                && order.getItemCount() > 0;

PackingService service = new PackingService();
boolean result = service.check(
        new Order(40_000L, true, 3),
        activeAndNonEmpty
); // true
```

Lợi ích không nằm ở việc thêm ký hiệu cú pháp mà ở **hợp đồng giữa các module**: đó là một quy tắc về *đóng gói*, không phải một điều kiện bất kỳ.

## 5. Khi boolean không đủ: trả quyết định có lý do

Một yêu cầu mới xuất hiện: nếu đơn hàng không được duyệt, giao diện phải cho biết lý do. `boolean` không mang đủ thông tin; tiếp tục dùng `Predicate<Order>` rồi tìm lý do ở nơi khác dễ làm tính toán bị lặp hoặc kết quả mâu thuẫn.

Ta chuyển sang một kiểu kết quả có ý nghĩa:

```java
final class Decision {
    private final boolean allowed;
    private final String reason;

    private Decision(boolean allowed, String reason) {
        this.allowed = allowed;
        this.reason = reason;
    }

    static Decision allow() {
        return new Decision(true, "");
    }

    static Decision reject(String reason) {
        if (reason == null || reason.trim().isEmpty()) {
            throw new IllegalArgumentException("Thiếu lý do từ chối");
        }
        return new Decision(false, reason);
    }

    boolean isAllowed() {
        return allowed;
    }

    String getReason() {
        return reason;
    }
}

@FunctionalInterface
interface PackingPolicy {
    Decision evaluate(Order order);
}
```

Một lambda giờ trả **quyết định có lý do**:

```java
PackingPolicy policy = order -> {
    if (!order.isCustomerActive()) {
        return Decision.reject("Khách hàng không hoạt động");
    }
    if (order.getItemCount() == 0) {
        return Decision.reject("Đơn hàng không có sản phẩm");
    }
    return Decision.allow();
};

Decision outcome = policy.evaluate(
        new Order(200_000L, false, 2)
);

// outcome.isAllowed() == false
// outcome.getReason() là lý do từ chối.
```

**Điểm thiết kế quan trọng:** dùng `PackingPolicy` không phải chỉ đổi tên `Predicate`. Nó **đổi miền giá trị trả về** để diễn đạt hợp đồng thật: “đánh giá đơn hàng và trả một quyết định”.

### 5.1. Khi nào không nên tự động kết hợp hai `Decision`?

Với boolean, quy tắc `A && B` khá rõ. Với `Decision`, cần trả lời thêm:

- Nếu cả hai quy tắc từ chối, **chỉ giữ lý do đầu tiên** hay **gom tất cả lý do**?
- Nếu một quy tắc có tính ưu tiên cao, có cần bỏ qua quy tắc sau?
- Những quy tắc này có thuần khiết và độc lập hay có I/O?
- Thứ tự đánh giá có ảnh hưởng tới thông báo hoặc phí tính toán không?

Không nên thêm `default PackingPolicy and(PackingPolicy other)` khi chưa định nghĩa rõ những điều đó. Các luật hợp thành có ý nghĩa là một phần **ngữ nghĩa nghiệp vụ**, không phải chỉ là cách gọi ngắn hơn.

## 6. Default method để hợp thành quy tắc có luật rõ ràng

Với **quy tắc thuần khiết trả boolean**, ta có thể xây một interface hỗ trợ phép kết hợp:

```java
import java.util.Objects;

@FunctionalInterface
interface OrderRule {
    boolean accepts(Order order);

    default OrderRule and(OrderRule other) {
        Objects.requireNonNull(other, "other");
        return order -> this.accepts(order)
                && other.accepts(order);
    }

    default OrderRule or(OrderRule other) {
        Objects.requireNonNull(other, "other");
        return order -> this.accepts(order)
                || other.accepts(order);
    }

    default OrderRule negate() {
        return order -> !this.accepts(order);
    }

    static OrderRule allowAll() {
        return order -> true;
    }

    static OrderRule denyAll() {
        return order -> false;
    }
}
```

Định nghĩa này vẫn là **functional interface** vì chỉ có một phương thức trừu tượng `accepts`. Những phương thức `and`, `or` và `negate` trả về **OrderRule**, nhờ đó phép hợp thành vẫn nằm trong kiểu miền dữ liệu thay vì bị hạ thành `Predicate<Order>`.

```java
OrderRule active = Order::isCustomerActive;
OrderRule nonEmpty = order -> order.getItemCount() > 0;
OrderRule affordable =
        order -> order.getTotalCents() <= 500_000L;

OrderRule eligible = active.and(nonEmpty).and(affordable);

boolean accepted = eligible.accepts(
        new Order(120_000L, true, 2)
); // true
```

### 6.1. Các luật nên giữ khi hàm thuần khiết

Với mọi đơn hàng `x` hợp lệ, nếu `a`, `b` và `c` là các quy tắc boolean thuần khiết, ta mong đợi:

\[
\begin{aligned}
(a\land b)(x) &= a(x)\land b(x),\\
((a\land b)\land c)(x) &= (a\land(b\land c))(x),\\
(a\land\mathrm{allowAll})(x) &= a(x).
\end{aligned}
\]

Đây là các luật về **giá trị boolean**. Với Java, `&&` là phép AND **ngắn mạch**: nếu vế trái trả `false`, vế phải không được gọi. Phép đổi nhóm `a.and(b).and(c)` thành `a.and(b.and(c))` vẫn đánh giá các quy tắc theo thứ tự `a`, `b`, `c` với ngữ nghĩa `and` đã định nghĩa. Tuy nhiên, nếu một `OrderRule` ghi log, đọc đồng hồ hay sửa dữ liệu, việc **đổi thứ tự quy tắc**, bỏ một lượt gọi hoặc nhân đôi lượt gọi có thể tạo khác biệt về tác dụng phụ dù kết quả boolean cuối giống nhau.

Vì vậy, API nên ghi rõ **hợp đồng thuần khiết** nếu muốn người dùng áp dụng các phép biến đổi đại số. Không được suy luận rằng việc dùng `@FunctionalInterface` tự mang lại tính thuần khiết.

### 6.2. Vì sao không đơn giản `extends Predicate<Order>`?

Có thể viết:

```java
@FunctionalInterface
interface QuickOrderRule extends java.util.function.Predicate<Order> {
}
```

Đây vẫn là functional interface vì thừa kế `test(Order)` làm SAM. Tuy nhiên, phương thức `Predicate.and(...)` trả về **`Predicate<Order>`**, không phải `QuickOrderRule`. Một số pipeline sẽ mất kiểu miền dữ liệu chuyên biệt sau khi hợp thành.

Nếu cần API luôn trả kiểu riêng, có thể tự định nghĩa phương thức hợp thành (như `OrderRule.and` ở trên) hoặc thêm các phương thức thích nghi có tên rõ. Việc thừa kế interface chuẩn giúp tái sử dụng, nhưng cần xem xét kỹ **kiểu trả về**, **điều kiện tương thích**, và chuyện người dùng có thể dùng mọi `Predicate<Order>` ở đâu.

## 7. Checked exception: lý do thực tế để định nghĩa SAM riêng

`Function<T,R>.apply` không khai báo checked exception. Một callback tải dữ liệu có thể ném `IOException` không thể được truyền trực tiếp vào `Function` nếu không bắt, chuyển đổi hoặc bọc lỗi.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// Nếu dùng Java 11+:
// Function<Path, String> reader = Files::readString;
// KHÔNG hợp lệ trực tiếp vì Files.readString có thể ném IOException.
```

Một interface chuyên biệt có thể làm hợp đồng lỗi tường minh:

```java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface TextFileReader {
    String read(Path path) throws IOException;
}

// Java 11+:
// TextFileReader reader = java.nio.file.Files::readString;
```

`throws IOException` nói rõ **một hình thức thất bại kỹ thuật** mà người gọi có trách nhiệm xử lý hoặc truyền tiếp. Nó không làm việc đọc tệp trở thành phép tính thuần khiết; I/O vẫn là tác dụng phụ.

### 7.1. Interface generic cho lỗi được kiểm tra

Nếu cùng kiểu hành vi xuất hiện ở nhiều ranh giới:

```java
@FunctionalInterface
interface CheckedFunction<T, R, E extends Exception> {
    R apply(T input) throws E;
}
```

Kiểu `CheckedFunction<Path,String,IOException>` có thể diễn đạt cùng khả năng đọc tệp. Nhưng nó lại **ít nói về nghiệp vụ** hơn `TextFileReader`. Tùy API, ta cần cân bằng:

| Thiết kế | Ưu điểm | Hạn chế |
|---|---|---|
| `Function<Path,String>` | Chuẩn, dùng trực tiếp với Stream | Không thể trực tiếp ném checked `IOException` |
| `CheckedFunction<Path,String,IOException>` | Tái sử dụng nhiều nơi, kiểu lỗi tường minh | Tên tổng quát, callback không dùng trực tiếp ở mọi API chuẩn |
| `TextFileReader` | Nêu rõ hành vi và ngoại lệ | Tăng số kiểu phải quản lý |

### 7.2. Không dùng `throws Exception` một cách tùy tiện

`throws Exception` ở mọi giao diện có thể khiến người gọi khó phân biệt lỗi dữ liệu, lỗi mạng và lỗi do lập trình. Khi hợp đồng biết loại lỗi dự kiến, nên khai báo **loại cụ thể** hoặc dùng **kết quả có kiểu** như `Result<Data,ReadError>`.

Nếu lỗi dữ liệu như “khách hàng không tồn tại” là trạng thái bình thường, `Optional<Customer>` có thể phù hợp. Nếu cần lý do thất bại gồm nhiều trường hợp, một kiểu kết quả `Result` hoặc `Either` sẽ rõ hơn ném ngoại lệ cho mọi nhánh.

## 8. Đặt tên để tránh hiểu nhầm hàm tính toán với tác vụ I/O

Tên interface nên cho biết nó mô tả **phép tính dữ liệu** hay **thao tác tương tác với môi trường**:

```java
@FunctionalInterface
interface ShippingCostCalculator {
    long calculateCents(Order order);
}

@FunctionalInterface
interface ShippingLabelPublisher {
    void publish(Order order) throws java.io.IOException;
}
```

`calculateCents` gợi ý một phép tính trên dữ liệu đầu vào; `publish` gợi ý hành động gửi hoặc ghi nhãn vận chuyển ra hệ thống bên ngoài. Hai SAM có thể được hiện thực bằng lambda, nhưng **hợp đồng tác dụng phụ khác nhau**.

### 8.1. Không cam kết “thuần khiết” chỉ bằng tên

```java
ShippingCostCalculator badCalculator = order -> {
    long externalRate = System.currentTimeMillis() % 100;
    return order.getItemCount() * externalRate;
};
```

Đoạn mã hợp lệ nhưng phụ thuộc đồng hồ. Cùng đơn hàng tại hai thời điểm khác nhau có thể cho giá khác. Nếu cần một tỷ lệ vận chuyển đang thay đổi, hãy **đọc cấu hình tại ranh giới** rồi truyền nó thành dữ liệu:

```java
@FunctionalInterface
interface ShippingQuoteCalculator {
    long calculateCents(Order order, long pricePerItemCents);
}

ShippingQuoteCalculator pureCalculator =
        (order, pricePerItemCents) ->
                order.getItemCount() * pricePerItemCents;
```

Trong ví dụ, cần thêm ràng buộc về số tiền và kiểm tra tràn `long` khi sử dụng thực tế. Mục tiêu của chữ ký mới là làm **phụ thuộc vào tỷ lệ** trở thành tham số, thay vì trạng thái ẩn.

Nếu tỷ lệ không đổi trong cả phiên xử lý, có thể tạo một phép tính chuyên biệt hóa:

```java
static ShippingCostCalculator calculatorFor(long centsPerItem) {
    return order -> order.getItemCount() * centsPerItem;
}

ShippingCostCalculator localPolicy = calculatorFor(2_000L);
```

Đây là **partial application bằng closure**: cố định cấu hình rồi trả một hàm nhận đơn hàng. Cách này phù hợp với tư duy hàm bậc cao, nhưng `centsPerItem` phải là dữ liệu hợp lệ và được giữ ổn định theo hợp đồng.

## 9. Phân biệt nhiều callback cùng hình dạng

Giả sử một phương thức nhận **hai quy tắc khác nhau** đều có chữ ký `Order → boolean`:

```java
import java.util.function.Predicate;

static boolean prepareOrder(
        Order order,
        Predicate<Order> canPack,
        Predicate<Order> canReceiveCoupon
) {
    return canPack.test(order)
            && canReceiveCoupon.test(order);
}
```

Chỉ cần đảo vị trí hai `Predicate<Order>`, mã vẫn biên dịch nhưng ý nghĩa thay đổi. Nếu cả hai quy tắc thật sự đóng vai trò khác nhau, interface riêng sẽ làm lỗi đó rõ hơn:

```java
static boolean prepareOrderSafely(
        Order order,
        PackingEligibility packing,
        CouponEligibility coupon
) {
    return packing.allows(order)
            && coupon.allows(order);
}
```

Lời gọi:

```java
PackingEligibility pack = order -> order.getItemCount() > 0;
CouponEligibility coupon =
        order -> order.getTotalCents() >= 100_000L;

boolean result = prepareOrderSafely(
        new Order(120_000L, true, 1),
        pack,
        coupon
);
```

Nếu truyền một **biến đã có kiểu** `CouponEligibility` vào vị trí `PackingEligibility`, trình biên dịch báo lỗi không tương thích. Đây là lợi ích của **nominal typing**.

**Giới hạn quan trọng:** khi viết lambda trực tiếp ở nơi gọi, người dùng vẫn có thể gắn **logic sai nghiệp vụ** vào tham số kiểu đúng:

```java
prepareOrderSafely(
        new Order(50_000L, true, 1),
        order -> order.getTotalCents() > 0, // Hợp kiểu PackingEligibility.
        order -> order.getItemCount() > 0    // Hợp kiểu CouponEligibility.
);
```

Java không thể biết hai biểu thức boolean trên có đúng tên nghiệp vụ hay không. Interface riêng giúp ngăn một **nhóm nhầm lẫn về kiểu**, không thể thay thế tài liệu và kiểm thử logic.

## 10. Target typing và overload: kiểu miền dữ liệu cũng có bẫy

Lambda trong Java không có kiểu đứng độc lập; **kiểu đích** (*target type*) được xác định từ biến, tham số hoặc phép ép kiểu.

```java
PackingEligibility packing = order -> order.getItemCount() > 0;
CouponEligibility coupon = order -> order.getItemCount() > 0;
```

Hai lambda trông giống hệt nhưng được biên dịch theo **hai functional interface khác nhau**. Một biểu thức lambda chưa gán kiểu không tự động được coi là `Predicate<Order>` hoặc bất kỳ kiểu hàm nào.

### 10.1. Đừng overload chỉ bằng hai SAM có chữ ký giống nhau

```java
class PolicyRegistry {
    void register(PackingEligibility rule) {}
    void register(CouponEligibility rule) {}

    void example() {
        // Nhập nhằng: cả hai overload đều nhận Order -> boolean.
        // register(order -> order.getItemCount() > 0);
    }
}
```

Sự tồn tại của **hai kiểu nghiệp vụ khác nhau** không có nghĩa một lambda tại chỗ luôn đủ thông tin để trình biên dịch chọn đúng overload.

Các giải pháp thường rõ hơn:

```java
class ClearPolicyRegistry {
    void registerPackingRule(PackingEligibility rule) {}
    void registerCouponRule(CouponEligibility rule) {}
}

ClearPolicyRegistry registry = new ClearPolicyRegistry();
registry.registerPackingRule(
        order -> order.getItemCount() > 0
);
```

Hoặc giữ overload nhưng truyền **biến đã có kiểu** rõ ràng; khi đó kiểu của đối số giúp chọn overload. Với API công khai, tên phương thức phân biệt nhiệm vụ thường dễ sử dụng hơn việc bắt người dùng ép kiểu lambda.

### 10.2. Một interface không nên mở rộng SAM một cách tùy tiện

Nếu một thư viện đã công bố `PackingEligibility` là functional interface, việc thêm **phương thức trừu tượng thứ hai** sẽ phá khả năng dùng lambda và có thể làm mã của người dùng lỗi khi biên dịch. Có thể bổ sung một `default` method khi ngữ nghĩa và tương thích phù hợp, nhưng thêm API vẫn phải xem xét xung đột tên, hành vi và kế hoạch phiên bản.

Hãy coi chữ ký SAM như **hợp đồng ổn định của thư viện**, không phải chỗ để thêm mọi chức năng mới khi xuất hiện nhu cầu.

## 11. Generic interface, kiểu nguyên thủy và chi phí boxing

Một giao diện hàm tổng quát:

```java
@FunctionalInterface
interface Transformer<A, B> {
    B transform(A value);
}
```

Về mặt hình dạng, nó gần giống `Function<A,B>`. Nếu không thêm ý nghĩa miền dữ liệu, luật, ngoại lệ hay cách sử dụng riêng, kiểu mới này có thể chỉ là **bản sao của API chuẩn**.

### 11.1. Hạn chế tạo generic interface chỉ để đổi tên

Ví dụ, `Mapper<T,R>` chứa `R map(T value)` mà không có hợp đồng khác thường làm người dùng khó chọn giữa `Mapper`, `Function` và `UnaryOperator`. Tên kiểu nghiệp vụ nên làm rõ điều **thật sự khác biệt**, không chỉ đổi `apply` thành `map`.

### 11.2. Khi làm việc với kiểu nguyên thủy

`Function<Integer,Integer>` liên quan tới **boxing/unboxing**, trong khi `IntUnaryOperator` trực tiếp nhận và trả `int`:

```java
import java.util.function.Function;
import java.util.function.IntUnaryOperator;

Function<Integer, Integer> boxed = n -> n + 1;
IntUnaryOperator primitive = n -> n + 1;

int a = boxed.apply(5);
int b = primitive.applyAsInt(5);
```

Trong vòng lặp xử lý số lượng rất lớn, các interface primitive như `IntPredicate`, `LongUnaryOperator` hay `ToIntFunction<T>` có thể tránh boxing không cần thiết. Nhưng **không tự tạo** `InvoiceCentsOperator` ở mọi nơi chỉ vì muốn tối ưu: hãy đo hiệu năng, cân nhắc ý nghĩa miền dữ liệu và giới hạn kiểu số.

Nếu `long` vừa đại diện tiền, vừa đại diện thời gian hoặc ID, việc dùng wrapper có ý nghĩa như `Money` hay `Duration` có thể quan trọng hơn tránh boxing. Đây là **đánh đổi giữa an toàn miền dữ liệu và chi phí thực thi**.

### 11.3. Hai tham số có thể nên thành một đối tượng đầu vào

Thay vì tăng số tham số của SAM liên tục:

```java
@FunctionalInterface
interface TaxFunction {
    long calculate(long subtotalCents, int taxBasisPoints);
}
```

có thể tạo một đối tượng dữ liệu rõ ràng nếu đầu vào cần được dùng như một khái niệm:

```java
final class TaxInput {
    final long subtotalCents;
    final int basisPoints;

    TaxInput(long subtotalCents, int basisPoints) {
        if (subtotalCents < 0
                || basisPoints < 0
                || basisPoints > 10_000) {
            throw new IllegalArgumentException("TaxInput không hợp lệ");
        }
        this.subtotalCents = subtotalCents;
        this.basisPoints = basisPoints;
    }
}

@FunctionalInterface
interface TaxCalculator {
    long calculateCents(TaxInput input);
}
```

Kiểu `TaxInput` diễn tả **hai dữ liệu luôn đi cùng nhau**. Trong sản xuất, vẫn cần quy định chính sách làm tròn, kiểm tra tràn và miền số học. Việc chuyển sang một tham số giúp API hợp thành thuận tiện hơn với các hàm một ngôi nhưng không phải lý do duy nhất để tạo đối tượng.

## 12. Bài toán đầy đủ: functional core và imperative shell

Giả sử dịch vụ muốn xử lý một đơn hàng theo hai giai đoạn:

1. **Đánh giá** quy tắc đóng gói bằng dữ liệu đã có.
2. Nếu được phép, **gửi yêu cầu** sang dịch vụ tạo nhãn.

Ta có thể tách hai trách nhiệm thành hai functional interface có ý nghĩa khác nhau:

```java
@FunctionalInterface
interface PackingPolicy {
    Decision evaluate(Order order);
}

@FunctionalInterface
interface LabelPublisher {
    void publish(Order order) throws java.io.IOException;
}
```

Trong một file Java thực, chỉ cần **một khai báo** `PackingPolicy`; đoạn này nhắc lại chữ ký để minh họa mối quan hệ, không yêu cầu khai báo trùng với phần trước.

Phần điều phối:

```java
import java.io.IOException;

final class PackingWorkflow {
    private final PackingPolicy policy;
    private final LabelPublisher publisher;

    PackingWorkflow(PackingPolicy policy, LabelPublisher publisher) {
        this.policy = java.util.Objects.requireNonNull(policy);
        this.publisher = java.util.Objects.requireNonNull(publisher);
    }

    Decision process(Order order) throws IOException {
        Decision decision = policy.evaluate(order);
        if (!decision.isAllowed()) {
            return decision;
        }

        publisher.publish(order);
        return decision;
    }
}
```

`PackingPolicy` có thể được thiết kế là **phép tính thuần khiết** (đầu vào đơn hàng, đầu ra quyết định), dễ kiểm thử. `LabelPublisher` lại là **ranh giới tác dụng phụ**: nó có thể tương tác với mạng và ném `IOException`. Việc tách tên, kiểu và quyền phụ trách khiến người dùng ít nhầm một thao tác I/O với một phép biến đổi dữ liệu.

### 12.1. Kiểm thử phần nghiệp vụ không cần mạng

```java
PackingPolicy simplePolicy = order ->
        order.getItemCount() > 0
                ? Decision.allow()
                : Decision.reject("Giỏ hàng trống");

Order empty = new Order(0L, true, 0);
Decision denied = simplePolicy.evaluate(empty);

if (denied.isAllowed()) {
    throw new AssertionError("Đơn rỗng phải bị từ chối");
}
```

Ta có thể chạy nhiều giá trị `Order` qua cùng một policy, xác nhận giá trị `Decision` mà **không mở kết nối**. Đây là cách kiểm thử phần lõi thuần khiết bằng đầu vào/đầu ra.

### 12.2. Kiểm thử orchestration bằng fake publisher

```java
final class FakePublisher implements LabelPublisher {
    int called = 0;

    @Override
    public void publish(Order order) {
        called++;
    }
}

FakePublisher fake = new FakePublisher();
PackingWorkflow workflow = new PackingWorkflow(simplePolicy, fake);

Decision deniedAgain = workflow.process(empty);

if (deniedAgain.isAllowed() || fake.called != 0) {
    throw new AssertionError("Không được xuất nhãn cho đơn rỗng");
}
```

Fake có trạng thái thay đổi **chỉ để ghi nhận lần gọi trong kiểm thử**. Điều đó không khiến phần nghiệp vụ trở thành bất biến, nhưng giúp xác nhận luồng điều phối không thực hiện tác dụng phụ khi đơn hàng bị từ chối. Với hệ thống thật, cần thêm kiểm thử đường đi `publish` ném `IOException` và việc không ghi nhãn trùng khi retry.

### 12.3. Interface nghiệp vụ không tự mang hợp đồng transaction

Một phương thức `publish` trả `void` không chứng minh nhãn đã được tạo **chính xác một lần** trong hệ thống ngoài. Nếu thao tác có khả năng lặp, hủy hoặc thất bại giữa chừng, hợp đồng nghiệp vụ có thể phải bổ sung **idempotency key**, kết quả có kiểu, retry có kiểm soát hoặc giao dịch bền vững.

Thiết kế functional interface cần vừa đủ diễn đạt hành vi, **không nên coi tên `publish` hay `@FunctionalInterface` như bảo đảm tính nguyên tử và độ tin cậy của I/O**.

## 13. Kiểm thử hợp đồng và khả năng thay thế hiện thực

Khi nhiều lambda, method reference và lớp hiện thực cùng dùng một giao diện hàm, người gọi mong đợi một **hợp đồng chung**. Bộ kiểm thử nên bao gồm:

| Hợp đồng | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| Kiểu đầu vào | Nhận giá trị nào và từ chối giá trị nào? | `Order` có tổng tiền không âm |
| Ý nghĩa kết quả | `true`/`false` hoặc `Decision` biểu thị gì? | Từ chối phải có lý do |
| Hàm thuần khiết | Cùng dữ liệu đầu vào có cho cùng kết quả? | Không đọc `currentTimeMillis` trong policy |
| Dữ liệu bất biến | Hiện thực có sửa `Order` không? | Không thay giỏ hàng |
| Ngoại lệ | Lỗi nào được phép vượt qua ranh giới? | `LabelPublisher` ném `IOException` |
| Cấu trúc hợp thành | `and`, `or` có ngắn mạch đúng quy ước? | Không đánh giá quy tắc phải nếu đã đủ kết luận |
| Tác dụng phụ | Điều gì xảy ra khi retry hoặc hủy? | Không tạo nhãn ngoài ý muốn |
| Khả năng thay thế | Các implementation có giữ hợp đồng giống nhau? | Fake và production publisher đều có cùng vai trò |

### 13.1. Ví dụ thử luật đơn vị của phép `and`

Với `OrderRule` ở phần 6:

```java
OrderRule hasItems = order -> order.getItemCount() > 0;
OrderRule unchanged = hasItems.and(OrderRule.allowAll());

Order a = new Order(0L, true, 0);
Order b = new Order(20_000L, true, 2);

if (unchanged.accepts(a) != hasItems.accepts(a)) {
    throw new AssertionError("Sai luật với đơn rỗng");
}
if (unchanged.accepts(b) != hasItems.accepts(b)) {
    throw new AssertionError("Sai luật với đơn có hàng");
}
```

Các ca kiểm thử hữu hạn có thể phát hiện lỗi, nhưng không phải **chứng minh cho mọi giá trị**. Định nghĩa `and` sử dụng logic boolean thuần khiết cho phép lập luận tổng quát hơn. Nếu các quy tắc có tác dụng phụ, phải thêm kiểm thử về **thứ tự gọi** và xác định phép hợp thành có còn được phép tái cấu trúc hay không.

## 14. Những thiết kế kém hiệu quả cần tránh

### 14.1. Interface riêng chỉ là bản sao hình dạng của `Function`

```java
@FunctionalInterface
interface MyFunction<T, R> {
    R apply(T value);
}
```

Nếu không có ý nghĩa khác `Function<T,R>`, kiểu này làm API phức tạp hơn mà không giảm lỗi. Tên kiểu mới nên **mang thông tin miền dữ liệu hoặc hợp đồng** chứ không chỉ nhân đôi công cụ có sẵn.

### 14.2. Tạo quá nhiều loại policy gần như giống nhau

Nếu mỗi điều kiện nhỏ đều có một interface mới, số loại và phép chuyển đổi giữa chúng sẽ phình to. Hãy ưu tiên interface nghiệp vụ cho **khái niệm bền vững**, không phải mọi lambda một lần dùng. Phần logic cục bộ vẫn có thể dùng `Predicate`, `Function` và các hàm nhỏ có tên.

### 14.3. Interface tên một kiểu nhưng trả giá trị không tương ứng

`CustomerValidator` trả `boolean` có thể gây hiểu nhầm nếu người gọi cần danh sách lỗi. `PaymentProcessor` trả `String` không rõ đó là ID giao dịch, trạng thái hay thông báo. Hãy thiết kế **kiểu trả về trước** khi chốt tên interface.

### 14.4. Trộn phép tính thuần khiết và cập nhật trạng thái

```java
OrderRule unsafe = order -> {
    auditLog.add("checked"); // Tác dụng phụ ở ngoài phạm vi.
    return order.getItemCount() > 0;
};
```

Nếu `auditLog` là danh sách có thể thay đổi, hành vi của `unsafe` phụ thuộc vào môi trường và số lần gọi. Lúc dùng `and` ngắn mạch, các quy tắc phía sau có thể **không chạy**, khiến số lượng log thay đổi bất ngờ. Nếu audit bắt buộc, hãy tách nó khỏi một predicate có hợp đồng thuần khiết.

### 14.5. Không xác định việc xử lý `null` và lỗi

Một interface `CustomerLookup` trả `Customer` nhưng có thể trả `null` làm người dùng khó biết “không tìm thấy” là hợp lệ hay lỗi. Có thể cân nhắc:

```java
@FunctionalInterface
interface CustomerLookup {
    java.util.Optional<Customer> findById(String id);
}
```

`Optional<Customer>` diễn đạt **có/không có kết quả**. Nếu cần lý do thất bại về quyền hoặc mạng, chỉ `Optional` không đủ; có thể dùng loại lỗi có cấu trúc hoặc một API bất đồng bộ. Đồng thời, không nên dùng `Optional` để âm thầm che ngoại lệ hạ tầng.

### 14.6. Trông đợi annotation tự cưỡng chế quy tắc nghiệp vụ

`@FunctionalInterface` chỉ xác minh **hình dạng interface**, không kiểm tra lambda đã thuần khiết, không sửa dữ liệu, không gọi mạng hay không ném unchecked exception. Những cam kết đó cần tài liệu, review, kiểm thử và thiết kế ranh giới I/O phù hợp.

## 15. Quy trình thiết kế giao diện hàm nghiệp vụ

Một quy trình có thể áp dụng khi chuẩn bị công bố API:

1. **Viết tình huống sử dụng.** Ai truyền callback? Hàm được gọi khi nào? Giá trị nào từ miền nghiệp vụ đi vào và đi ra?
2. **Thử interface chuẩn trước.** Dùng `Predicate<Order>`, `Function<A,B>` hoặc `Consumer<T>` để xem liệu tên phương thức và tham số đã đủ rõ chưa.
3. **Xác định điểm thiếu.** Có rủi ro dùng nhầm hai callback cùng kiểu? Có checked exception, quyết định có lý do hoặc quy tắc hợp thành đặc thù?
4. **Đặt tên khái niệm.** Chọn `PackingPolicy` thay vì `OrderFunction` nếu đó là một quy tắc đóng gói.
5. **Định nghĩa SAM tối thiểu.** Phương thức như `evaluate(Order) -> Decision` nên mô tả đúng trách nhiệm và chỉ cần các tham số thật sự thuộc phép tính.
6. **Làm rõ lỗi và tác dụng phụ.** Trả `Optional`, `Result` hay khai báo `throws` theo ngữ nghĩa; không che hoạt động I/O trong một hàm trông như tính toán thuần khiết.
7. **Chỉ thêm default method có luật rõ.** Với predicate, `and`/`or` có thể phù hợp; với `Decision` nhiều lý do, phải quyết định chính sách tích lũy lỗi trước.
8. **Kiểm tra cú pháp nơi gọi.** Thử lambda, method reference, lớp hiện thực, trường hợp overload, cách đặt tên và khả năng suy luận kiểu.
9. **Kiểm thử hợp đồng và trường hợp biên.** Bao gồm cả lỗi dữ liệu, callback có tác dụng phụ, giá trị thiếu và thay thế implementation.
10. **Giữ khả năng phát triển.** Tránh thêm phương thức trừu tượng thứ hai và làm thay đổi chữ ký SAM khi API đã được dùng rộng rãi.

**Kết quả mong muốn** không phải có nhiều interface hơn, mà là **người đọc hiểu đúng trách nhiệm và trình biên dịch giúp ngăn những nhầm lẫn quan trọng**.

## 16. Bài tập tự kiểm tra

**Câu 1.** Khi nào `Predicate<Order>` là đủ và khi nào nên định nghĩa `PackingEligibility` riêng? Nêu hai lợi ích và một chi phí của kiểu riêng.

**Câu 2.** Viết interface `InvoiceApprover` có đúng một SAM nhận `Invoice` và trả `boolean`. Đặt tên phương thức sao cho thể hiện hành vi nghiệp vụ và dùng `@FunctionalInterface`.

**Câu 3.** Vì sao một interface có một phương thức trừu tượng, hai `default` method và một `static` method vẫn có thể là functional interface?

**Câu 4.** Một yêu cầu mới cần thông báo **lý do từ chối đơn hàng**. Nên tiếp tục trả `boolean` hay định nghĩa kiểu `Decision`/`Result`? Vì sao?

**Câu 5.** Viết một default method `negate` cho interface có SAM `boolean accepts(Order order)`. Khi nào tính thuần khiết của quy tắc trở nên quan trọng?

**Câu 6.** Tại sao `Function<Path,String>` không nhận trực tiếp `Files::readString` trong Java 11 nếu không xử lý thêm? Hãy nêu một chữ ký SAM riêng phù hợp.

**Câu 7.** Hai interface `PackingEligibility` và `CouponEligibility` đều có `boolean allows(Order order)`. Việc khai báo chúng có ngăn được mọi nhầm lẫn về logic nghiệp vụ không?

**Câu 8.** Vì sao hai overload `register(PackingEligibility)` và `register(CouponEligibility)` có thể khiến lời gọi `register(order -> true)` nhập nhằng? Đề xuất cách sửa API.

**Câu 9.** Interface `OrderRule extends Predicate<Order>` có lợi điểm nào và điểm cần cân nhắc nào khi gọi `and`?

**Câu 10.** Tại sao `ShippingCostCalculator` không nên đọc `System.currentTimeMillis()` để tính giá nếu được quảng bá như hàm thuần khiết? Nên thay đổi hợp đồng ra sao?

**Câu 11.** Giải thích vì sao `LabelPublisher` không thể chỉ cần tên kiểu là bảo đảm request không bị gửi hai lần khi retry.

**Câu 12.** Một dự án tạo `MyFunction<T,R>` chỉ để đổi tên `apply` thành `transform`, không thêm hợp đồng khác. Hãy đánh giá lựa chọn này.

**Câu 13.** Nếu dùng `OrderRule.and(...)` với callback ghi log vào danh sách bên ngoài, vì sao không được mặc định thay `a.and(b)` bằng `b.and(a)` hoặc rút gọn `a.and(a)` thành `a` chỉ vì giá trị boolean tương đương?

<details>
<summary>Đáp án gợi ý</summary>

1. `Predicate<Order>` đủ cho điều kiện kỹ thuật cục bộ. `PackingEligibility` hữu ích khi quy tắc là một hợp đồng liên module và cần ngăn dùng nhầm với callback khác cùng chữ ký. Đổi lại là chi phí quản lý thêm kiểu và adapter.
2. Ví dụ `@FunctionalInterface interface InvoiceApprover { boolean approves(Invoice invoice); }`.
3. Vì chỉ **một phương thức trừu tượng** cần được lambda cài đặt; `default` và `static` có hiện thực riêng, không làm tăng số SAM.
4. Nên dùng kiểu có cấu trúc `Decision` hoặc `Result` nếu người gọi cần lý do. `boolean` chỉ diễn đạt có/không, không chứa thông tin giải thích.
5. `default OrderRule negate() { return order -> !this.accepts(order); }`. Nếu callback có tác dụng phụ, việc áp dụng các luật logic và tái cấu trúc pipeline có thể thay đổi điều quan sát được.
6. `Files.readString` có thể ném checked `IOException`, còn `Function.apply` không khai báo. Ví dụ `@FunctionalInterface interface TextFileReader { String read(Path path) throws IOException; }`.
7. Không. Chúng giúp ngăn **truyền nhầm biến có kiểu** giữa hai vị trí, nhưng một lambda có logic không đúng vẫn có thể được gán cho bất kỳ interface nào có SAM tương thích.
8. Lambda chưa được gán kiểu có thể tương thích với cả hai SAM. Nên dùng hai tên `registerPackingRule` và `registerCouponRule` hoặc truyền biến đã khai báo kiểu tường minh.
9. Thừa kế giúp dùng các thao tác sẵn có của `Predicate`. Nhưng `Predicate.and` trả `Predicate<Order>`, có thể làm mất kiểu miền dữ liệu `OrderRule`.
10. Đọc đồng hồ khiến cùng đầu vào có thể cho kết quả khác. Nên đọc thời điểm hoặc tỷ lệ ở ranh giới và truyền nó thành dữ liệu/cấu hình cho phần tính toán.
11. Việc tạo nhãn là I/O; retry có thể gây tác dụng phụ trùng. Cần giao thức idempotency, lưu bền, chính sách retry và kiểm thử phù hợp với hệ thống ngoài.
12. Nếu không thêm ngữ nghĩa, nó chỉ nhân đôi `Function<T,R>` và tăng độ phức tạp. Nên dùng interface chuẩn trừ khi cần hợp đồng miền dữ liệu thực sự.
13. `a.and(b)` và `b.and(a)` có thể gọi callback theo **thứ tự khác nhau** và thậm chí đánh giá một nhánh khác vì ngắn mạch; `a.and(a)` có thể gọi `a` hai lần, còn `a` chỉ một lần. Log, trạng thái hoặc ngoại lệ vì vậy có thể khác. Nếu muốn áp dụng các luật đại số cho **hành vi quan sát được**, quy tắc nên thuần khiết và có hợp đồng rõ.

</details>

## Ghi nhớ

- **Ưu tiên `java.util.function` khi đủ rõ**: `Function`, `Predicate`, `Consumer` và các biến thể chuẩn giúp API ngắn, quen thuộc và dễ hợp thành.
- **Định nghĩa functional interface nghiệp vụ khi tên kiểu bổ sung hợp đồng thật**: ý nghĩa miền dữ liệu, chống nhầm callback cùng chữ ký, kiểu lỗi, I/O hoặc cách hợp thành riêng.
- **`@FunctionalInterface` kiểm tra hợp đồng SAM**, nhưng không tự bảo đảm tính thuần khiết, tính bất biến, an toàn song song hay xử lý lỗi.
- **Tên phương thức và kiểu trả về phải khớp ý định**: `boolean` cho điều kiện đơn giản; `Decision`/`Result` khi cần lý do và chính sách lỗi.
- **Default method** có thể hợp thành quy tắc nếu ngữ nghĩa rõ ràng; không tự tạo phép `and` cho quyết định phức tạp khi chưa quy định cách xử lý nhiều lý do.
- **Tránh over-engineering và overload nhập nhằng**: kiểu riêng chỉ có giá trị khi nó làm API dễ dùng và khó dùng sai hơn, không phải vì mọi lambda phải có interface tự viết.
