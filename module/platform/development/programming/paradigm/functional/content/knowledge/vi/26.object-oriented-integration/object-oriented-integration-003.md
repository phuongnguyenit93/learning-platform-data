# Strategy bằng đối tượng và bằng hàm có tham số

**Strategy** là một cách thiết kế phần mềm cho phép **thay đổi thuật toán hoặc chính sách xử lý mà không phải sửa phần điều phối chính**. Trong lập trình hướng đối tượng (OOP), ta thường tạo một interface rồi viết nhiều class triển khai interface đó. Trong phong cách lập trình hàm, ta có thể truyền **một hàm** — thường là lambda hoặc method reference trong Java — làm chiến lược. Nếu thuật toán cần thêm chính sách, tỷ lệ, cấu hình hoặc dữ liệu ngữ cảnh, những phụ thuộc ấy có thể được biểu diễn bằng **tham số của hàm**, thay vì luôn lưu bên trong đối tượng.

Hai cách tiếp cận **không đối lập**: một functional interface trong Java vừa là **interface hướng đối tượng**, vừa là **kiểu đích của lambda**. Câu hỏi thiết kế cốt lõi không phải “interface hay lambda hiện đại hơn”, mà là: **đâu là hành vi cần thay thế, dữ liệu nào phải được truyền tường minh, trạng thái nào được giữ lại và ai chịu trách nhiệm về tác dụng phụ?**

Bài học thuộc chương **Tích hợp hướng đối tượng** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ kết nối nguyên tắc hàm thuần khiết, dữ liệu bất biến, hàm bậc cao, hợp thành và kiểm soát tác dụng phụ với mẫu thiết kế Strategy trong Java. Trọng tâm là **Strategy bằng đối tượng và bằng hàm có tham số**, các khác biệt về cấu hình, vòng đời, kiểm thử, mở rộng API và đánh đổi khi sử dụng.

Các ví dụ dùng **Java 8 trở lên**; ví dụ đầy đủ đầu tiên có thể đặt trong một file `StrategyDemo.java` để chạy độc lập. Các ví dụ sau có thể sử dụng lại các kiểu đã giới thiệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả các thành phần **Context – Strategy interface – Concrete Strategy** trong mẫu Strategy OOP.
2. Thay một lớp Strategy đơn giản bằng lambda hoặc method reference mà **không làm thay đổi hợp đồng hành vi**.
3. Thiết kế chiến lược có tham số tường minh dạng `(Input, Config) → Output` hoặc `(Input, Context) → Result`.
4. Phân biệt **cấu hình lưu trong object**, **cấu hình được closure capture**, và **cấu hình truyền vào mỗi lần gọi**.
5. Chọn `Function`, `BiFunction`, `ToLongBiFunction` hoặc một **functional interface nghiệp vụ** phù hợp.
6. Xây ranh giới **functional core / imperative shell** để phần tính toán dễ kiểm thử và I/O được cô lập.
7. Kiểm tra các điều kiện về **tính thuần khiết**, trạng thái mutable, kiểm soát lỗi, đồng thời và khả năng hợp thành.
8. Nhận biết khi nào Strategy dạng class vẫn tốt hơn một lambda hoặc một hàm dài khó đọc.

## 1. Bài toán: thay đổi chính sách tính giảm giá

Giả sử ứng dụng bán hàng cần tính số tiền phải trả:

\[
\text{amountDue} = \text{subtotal} - \text{discount}.
\]

Các cách tính giảm giá có thể khác nhau:

- **Không giảm:** số tiền giảm bằng 0.
- **Giảm cố định:** trừ một số tiền đã cấu hình, nhưng không vượt tổng tiền.
- **Giảm theo tỷ lệ:** tính theo basis points (điểm phần mười nghìn), có thể kèm ngưỡng và mức giảm tối đa.

Một cách viết nhanh nhưng khó mở rộng:

```java
long discountCents(Order order, String mode) {
    if ("NONE".equals(mode)) {
        return 0L;
    }
    if ("FIXED".equals(mode)) {
        return Math.min(2_500L, order.subtotalCents());
    }
    if ("RATE".equals(mode)) {
        return Math.multiplyExact(
                order.subtotalCents(), 1_000L
        ) / 10_000L;
    }
    throw new IllegalArgumentException("Unknown mode");
}
```

Đoạn mã minh họa giả định lớp `Order` có phương thức `subtotalCents()`. Nếu số chính sách tăng, phần điều phối có nguy cơ trở thành một chuỗi điều kiện dài; mỗi lần thay thuật toán phải sửa cùng phương thức này.

**Strategy** tách **điều gì cần tính** khỏi **thuật toán cụ thể được chọn**:

```text
     Checkout
        |
        | dùng một chiến lược tính discount
        v
  DiscountStrategy
    /     |      \
   /      |       \
NoDiscount Fixed  Percentage
```

Trong kiến trúc hàm, ta giữ cùng ý tưởng thay thế hành vi nhưng có thể biểu diễn chiến lược như **một giá trị hàm**:

```text
checkout(order, rules, selectedDiscountFunction)
                            |
                            v
                  (Order, Rules) -> long
```

Chỉ **chiến lược** thay đổi; phần kiểm tra số tiền và quyết định cuối của Checkout không phải nhân bản theo từng chính sách.

## 2. Strategy theo OOP: object thực thi interface

Hình thức kinh điển của GoF Strategy gồm:

1. **Strategy interface** xác định hành vi có thể thay thế.
2. **Concrete Strategy** cài đặt những thuật toán khác nhau.
3. **Context** giữ hoặc nhận một Strategy và gọi nó khi cần.

Ví dụ:

```java
@FunctionalInterface
interface DiscountStrategy {
    long discountCents(Order order);
}
```

Một class giữ mức giảm cố định:

```java
final class FixedDiscount implements DiscountStrategy {
    private final long amountCents;

    FixedDiscount(long amountCents) {
        if (amountCents < 0) {
            throw new IllegalArgumentException("Giảm giá không được âm");
        }
        this.amountCents = amountCents;
    }

    @Override
    public long discountCents(Order order) {
        return Math.min(amountCents, order.subtotalCents());
    }
}
```

Một class khác tính theo tỷ lệ:

```java
final class PercentageDiscount implements DiscountStrategy {
    private final int basisPoints;

    PercentageDiscount(int basisPoints) {
        if (basisPoints < 0 || basisPoints > 10_000) {
            throw new IllegalArgumentException("Tỷ lệ không hợp lệ");
        }
        this.basisPoints = basisPoints;
    }

    @Override
    public long discountCents(Order order) {
        // Math.multiplyExact báo lỗi nếu tích vượt miền long.
        return Math.multiplyExact(
                order.subtotalCents(),
                (long) basisPoints
        ) / 10_000L;
    }
}
```

**Cấu hình** (`amountCents`, `basisPoints`) nằm trong mỗi đối tượng chiến lược dưới dạng trường `final`. Context không cần biết class cụ thể:

```java
final class Checkout {
    private final DiscountStrategy discountStrategy;

    Checkout(DiscountStrategy discountStrategy) {
        this.discountStrategy = java.util.Objects.requireNonNull(
                discountStrategy
        );
    }

    long amountDueCents(Order order) {
        long discount = discountStrategy.discountCents(order);

        if (discount < 0 || discount > order.subtotalCents()) {
            throw new IllegalArgumentException(
                    "Giá trị giảm giá vượt miền hợp lệ"
            );
        }

        return Math.subtractExact(order.subtotalCents(), discount);
    }
}
```

Lưu ý: `Order` nên có giá trị tổng tiền không âm và ổn định. Kiểm tra tại Checkout là **hàng rào hợp đồng** ngay cả khi các strategy đang dùng đều hợp lệ. Nó không loại bỏ nhu cầu kiểm thử từng implementation.

### 2.1. Điểm mạnh của object Strategy

- **Đa hình:** Checkout chỉ phụ thuộc interface, không phụ thuộc implementation.
- **Đóng gói cấu hình:** đối tượng có thể kiểm tra hợp lệ ngay tại constructor rồi tái sử dụng.
- **Tên rõ:** `PercentageDiscount` nói rõ trách nhiệm và dễ tìm trong codebase.
- **Tiêm phụ thuộc:** một framework DI có thể cung cấp các strategy cùng những dịch vụ liên quan.
- **Vòng đời:** có thể cấu hình một đối tượng để dùng trong nhiều lần tính toán.
- **Mở rộng hợp đồng:** class có thể chứa các phương thức hỗ trợ riêng, tài liệu, metadata hoặc implementation phức tạp.

### 2.2. Điểm cần cân nhắc

Nếu hành vi chỉ là một biểu thức nhỏ, việc tạo một class riêng, constructor và trường chỉ để cài đặt một SAM có thể khá nhiều mã. Một số codebase còn tạo quá nhiều class trừu tượng làm cho việc đọc hành vi thực tế khó hơn.

**Đối tượng có thể có trạng thái mutable**. Việc dùng class không tự bảo đảm rằng Strategy thuần khiết hoặc an toàn đồng thời; một class có trường đếm lần gọi hoặc cache không đồng bộ có thể tạo ra kết quả phụ thuộc lịch thực thi.

## 3. Chiến lược là hàm: cùng interface, không cần class riêng

Vì `DiscountStrategy` có đúng **một phương thức trừu tượng** (SAM), nó là một **functional interface**. Java có thể tạo giá trị `DiscountStrategy` từ lambda:

```java
DiscountStrategy noDiscount = order -> 0L;

DiscountStrategy fixed = order ->
        Math.min(2_500L, order.subtotalCents());

Checkout checkout = new Checkout(fixed);
```

Không cần class `NoDiscount` hoặc `FixedDiscount` cho những trường hợp tại chỗ. Cùng `Checkout` ở phần 2 vẫn hoạt động:

```java
long due = checkout.amountDueCents(
        new Order(20_000L)
);

// due == 17_500L
```

### 3.1. Vì sao đây vẫn là OOP?

Java không có kiểu hàm tự do theo cùng cách một số ngôn ngữ hàm thuần túy biểu diễn `T → R`. Lambda vẫn được kiểm tra theo **target type** là functional interface, và người gọi vẫn dùng một phương thức như `discountCents(order)`.

Nói cách khác:

```text
Java lambda  --->  implementation của functional interface
                        |
                        v
               Strategy theo hợp đồng OOP
```

Thay class bằng lambda là thay **cách biểu diễn hành vi**, không phải xóa bỏ lập trình hướng đối tượng khỏi Java.

### 3.2. Method reference cho phương thức đã có

Giả sử quy tắc được đặt tên:

```java
final class DiscountFunctions {
    private DiscountFunctions() {}

    static long none(Order order) {
        return 0L;
    }
}

DiscountStrategy strategy = DiscountFunctions::none;
```

Method reference phù hợp khi ta chỉ chuyển tiếp lời gọi một phương thức. Lambda lại dễ đọc hơn khi cần thêm tham số cố định hoặc tính toán nhỏ ngay tại nơi dùng.

### 3.3. Không phải cứ dùng lambda là thuần khiết

```java
java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

DiscountStrategy withSideEffect = order -> {
    calls.incrementAndGet();
    return 0L;
};
```

Lambda trên sửa trạng thái ngoài. Dù hợp đồng kiểu vẫn là `DiscountStrategy`, kết quả quan sát được của một lần gọi bao gồm cả việc tăng bộ đếm. Cần tách các hành vi đo đạc/ghi log nếu muốn phần tính toán được đánh giá như **pure function**.

## 4. Strategy bằng **hàm có tham số**: đưa cấu hình vào lời gọi

Với object Strategy, tỷ lệ giảm thường nằm trong trường của đối tượng. Với **hàm có tham số**, ta có thể nhận cả **đơn hàng** lẫn **chính sách**:

```java
@FunctionalInterface
interface DiscountPolicy {
    long discountCents(Order order, DiscountRules rules);
}
```

Chữ ký tương ứng về mặt mô hình:

\[
\mathrm{DiscountPolicy}:
(\mathrm{Order},\mathrm{DiscountRules})\longrightarrow\mathrm{long}.
\]

Trong đó `DiscountRules` là dữ liệu đầu vào **tường minh**, không phải trạng thái ẩn đọc từ biến static, session hoặc service locator.

Ví dụ cấu hình:

```java
final class DiscountRules {
    private final int basisPoints;
    private final long minimumSubtotalCents;
    private final long maximumDiscountCents;

    DiscountRules(
            int basisPoints,
            long minimumSubtotalCents,
            long maximumDiscountCents
    ) {
        if (basisPoints < 0 || basisPoints > 10_000
                || minimumSubtotalCents < 0
                || maximumDiscountCents < 0) {
            throw new IllegalArgumentException(
                    "Cấu hình giảm giá không hợp lệ"
            );
        }

        this.basisPoints = basisPoints;
        this.minimumSubtotalCents = minimumSubtotalCents;
        this.maximumDiscountCents = maximumDiscountCents;
    }

    int basisPoints() { return basisPoints; }
    long minimumSubtotalCents() { return minimumSubtotalCents; }
    long maximumDiscountCents() { return maximumDiscountCents; }
}
```

Một hàm thuần khiết (trong giới hạn các kiểu dữ liệu ví dụ) có thể tính giảm giá theo cấu hình:

```java
static long percentageWithRules(
        Order order,
        DiscountRules rules
) {
    if (order.subtotalCents() < rules.minimumSubtotalCents()) {
        return 0L;
    }

    long raw = Math.multiplyExact(
            order.subtotalCents(),
            (long) rules.basisPoints()
    ) / 10_000L;

    return Math.min(raw, rules.maximumDiscountCents());
}
```

Một `DiscountPolicy` có thể là method reference:

```java
DiscountPolicy policy = PricingFunctions::percentageWithRules;

long discount = policy.discountCents(
        new Order(20_000L),
        new DiscountRules(1_000, 10_000L, 5_000L)
);

// discount == 2_000L
```

Ở đây `PricingFunctions` là tên lớp giả định chứa phương thức `static percentageWithRules`. Trong một lớp khác, ta có thể gọi method reference tới tên lớp đang định nghĩa phương thức ấy; quan trọng là **số lượng và kiểu tham số khớp với SAM**.

### 4.1. Tại sao tham số cấu hình có ích?

- **Phụ thuộc hiện ra trong chữ ký:** người đọc biết kết quả phụ thuộc `Order` và `DiscountRules`.
- **Kiểm thử theo dữ liệu:** cùng một hàm được dùng với nhiều cấu hình mà không phải tạo nhiều class.
- **Không giữ trạng thái ẩn:** tránh vô tình đọc “mức ưu đãi hiện tại” từ một biến mutable bên ngoài.
- **Đổi chính sách tại điểm gọi:** caller quyết định dùng cấu hình nào cho từng đơn hàng.
- **Hợp thành dễ hơn:** một hàm bậc cao có thể nhận hoặc sinh các `DiscountPolicy` khác.

Nhưng thêm mọi thứ vào một danh sách tham số dài cũng có thể làm giảm khả năng đọc. Nên gom các tham số thuộc một khái niệm ổn định vào **value object** như `DiscountRules`.

### 4.2. Không truyền một “context tổng quát” thiếu hợp đồng

```java
// Phản ví dụ về thiết kế:
// long discount(Order order, Map<String,Object> context);
```

Một `Map<String,Object>` bất kỳ khiến compiler khó kiểm tra `basisPoints` có thật hay không, đúng kiểu hay không, và có giá trị hợp lệ không. Nếu đầu vào có cấu trúc biết trước, **kiểu dữ liệu nghiệp vụ có trường rõ ràng** thường tốt hơn một túi tham số không kiểu.

## 5. Ví dụ Java 8 hoàn chỉnh, chạy được

Ví dụ sau thể hiện **hai cách Strategy trong cùng chương trình**. Đặt toàn bộ mã vào `StrategyDemo.java`, biên dịch với Java 8 trở lên. Dữ liệu dùng **cent** (đơn vị tiền nguyên nhỏ nhất), tỷ lệ dùng **basis points** (`10_000 = 100%`), để tránh dùng `double` trực tiếp cho các phép tính tiền.

```java
import java.util.Objects;

public final class StrategyDemo {
    private StrategyDemo() {}

    static final class Order {
        private final long subtotalCents;

        Order(long subtotalCents) {
            if (subtotalCents < 0) {
                throw new IllegalArgumentException("Subtotal must be >= 0");
            }
            this.subtotalCents = subtotalCents;
        }

        long subtotalCents() {
            return subtotalCents;
        }
    }

    static final class DiscountRules {
        private final int basisPoints;
        private final long minimumSubtotalCents;
        private final long maximumDiscountCents;

        DiscountRules(int bps, long minCents, long capCents) {
            if (bps < 0 || bps > 10_000
                    || minCents < 0 || capCents < 0) {
                throw new IllegalArgumentException("Invalid rules");
            }
            this.basisPoints = bps;
            this.minimumSubtotalCents = minCents;
            this.maximumDiscountCents = capCents;
        }

        int basisPoints() { return basisPoints; }
        long minimumSubtotalCents() { return minimumSubtotalCents; }
        long maximumDiscountCents() { return maximumDiscountCents; }
    }

    // Cách 1: interface hướng đối tượng, dữ liệu cấu hình
    // có thể được giữ trong class triển khai.
    @FunctionalInterface
    interface DiscountStrategy {
        long discountCents(Order order);
    }

    static final class FixedDiscount implements DiscountStrategy {
        private final long cents;

        FixedDiscount(long cents) {
            if (cents < 0) {
                throw new IllegalArgumentException("Negative discount");
            }
            this.cents = cents;
        }

        @Override
        public long discountCents(Order order) {
            return Math.min(cents, order.subtotalCents());
        }
    }

    static final class PercentageDiscount implements DiscountStrategy {
        private final int basisPoints;

        PercentageDiscount(int bps) {
            if (bps < 0 || bps > 10_000) {
                throw new IllegalArgumentException("Invalid rate");
            }
            this.basisPoints = bps;
        }

        @Override
        public long discountCents(Order order) {
            return Math.multiplyExact(
                    order.subtotalCents(), (long) basisPoints
            ) / 10_000L;
        }
    }

    // Cách 2: interface hàm có tham số dữ liệu rõ ràng.
    @FunctionalInterface
    interface DiscountPolicy {
        long discountCents(Order order, DiscountRules rules);
    }

    static long percentageWithRules(
            Order order, DiscountRules rules
    ) {
        if (order.subtotalCents() < rules.minimumSubtotalCents()) {
            return 0L;
        }
        long raw = Math.multiplyExact(
                order.subtotalCents(),
                (long) rules.basisPoints()
        ) / 10_000L;
        return Math.min(raw, rules.maximumDiscountCents());
    }

    // Kiểm tra tính hợp lệ tại ranh giới điều phối.
    static long amountDueCents(Order order, long discountCents) {
        Objects.requireNonNull(order, "order");
        if (discountCents < 0
                || discountCents > order.subtotalCents()) {
            throw new IllegalArgumentException("Invalid discount");
        }
        return Math.subtractExact(
                order.subtotalCents(), discountCents
        );
    }

    static long checkoutWithObject(
            Order order, DiscountStrategy strategy
    ) {
        Objects.requireNonNull(strategy, "strategy");
        return amountDueCents(
                order, strategy.discountCents(order)
        );
    }

    static long checkoutWithFunction(
            Order order, DiscountRules rules, DiscountPolicy policy
    ) {
        Objects.requireNonNull(rules, "rules");
        Objects.requireNonNull(policy, "policy");
        return amountDueCents(
                order, policy.discountCents(order, rules)
        );
    }

    // Cố định cấu hình, trả chiến lược một tham số.
    static DiscountStrategy bind(
            DiscountPolicy policy, DiscountRules rules
    ) {
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(rules, "rules");
        return order -> policy.discountCents(order, rules);
    }

    public static void main(String[] args) {
        Order order = new Order(20_000L);

        DiscountStrategy object = new FixedDiscount(2_500L);
        System.out.println(checkoutWithObject(order, object));
        // 17500

        DiscountStrategy lambda = o ->
                Math.min(2_500L, o.subtotalCents());
        System.out.println(checkoutWithObject(order, lambda));
        // 17500

        DiscountRules rules = new DiscountRules(
                1_000, 10_000L, 5_000L
        );
        DiscountPolicy function = StrategyDemo::percentageWithRules;

        System.out.println(
                checkoutWithFunction(order, rules, function)
        ); // 18000

        DiscountStrategy bound = bind(function, rules);
        System.out.println(checkoutWithObject(order, bound));
        // 18000

        DiscountStrategy percentageObject =
                new PercentageDiscount(1_000);
        System.out.println(
                checkoutWithObject(order, percentageObject)
        ); // 18000
    }
}
```

### 5.1. Cùng một cơ chế thay hành vi, khác nơi chứa dữ liệu

| Phiên bản | Hành vi | Cấu hình | Cách gọi |
|---|---|---|---|
| `FixedDiscount` class | Phương thức của object | Trường `cents` đã kiểm tra tại constructor | `strategy.discountCents(order)` |
| `DiscountStrategy` lambda | Lambda | Có thể là hằng hoặc capture giá trị | `strategy.discountCents(order)` |
| `DiscountPolicy` hai tham số | Hàm/lambda/method reference | `DiscountRules` truyền ở mỗi lần gọi | `policy.discountCents(order, rules)` |
| `bind(policy,rules)` | Lambda được tạo từ hàm hai tham số | Closure giữ `rules` | `bound.discountCents(order)` |

Cả bốn cách đều có thể đúng. Điều cần chọn là **dữ liệu nào ổn định cho cả vòng đời đối tượng**, dữ liệu nào thay đổi **theo từng yêu cầu**, và điều gì cần hiện diện trong chữ ký.

### 5.2. Phạm vi của ví dụ tiền tệ

Ví dụ cố ý dùng phép `Math.multiplyExact` để báo tràn ở phép nhân trung gian. Với giá trị tiền rất lớn, tích `subtotal × basisPoints` có thể tràn dù thương chia `10_000` lẽ ra vẫn nằm trong `long`. Ứng dụng thật có thể dùng `BigInteger` hoặc `BigDecimal`, chính sách làm tròn và kiểm tra miền dữ liệu rõ ràng. Điều quan trọng ở bài này là **cấu trúc Strategy và tính tường minh của tham số**, không phải một thư viện tiền tệ hoàn chỉnh.

## 6. Ba nơi có thể đặt cấu hình: field, closure và tham số

Đây là điểm khác biệt thực tế lớn nhất giữa các cách biểu diễn Strategy.

### 6.1. Cấu hình nằm trong field của object

```java
DiscountStrategy strategy = new PercentageDiscount(1_000);
```

Constructor nhận tỷ lệ rồi lưu vào trường `final`. Mỗi lần `discountCents(order)` chạy, strategy dùng tỷ lệ đã cấu hình.

Phù hợp khi:

- Một đối tượng chiến lược được tạo **một lần** và dùng cho nhiều lần gọi.
- Cấu hình có một vòng đời riêng, cần validation tại constructor.
- Class có nhiều phương thức hỗ trợ hoặc metadata liên quan.

### 6.2. Cấu hình được closure capture

```java
int basisPoints = 1_000;

DiscountStrategy strategy = order ->
        Math.multiplyExact(
                order.subtotalCents(), (long) basisPoints
        ) / 10_000L;
```

Biến cục bộ `basisPoints` được lambda capture phải là `final` hoặc **effectively final**. Nó không bị gán lại trong phạm vi của phương thức chứa lambda.

Ở đây không cần một class cụ thể, nhưng **cấu hình vẫn tồn tại**: lambda tham chiếu đến giá trị đã capture. Không nên nhầm “không có field tự khai báo” với “hàm không có phụ thuộc”.

### 6.3. Cấu hình được truyền tường minh

```java
DiscountPolicy policy = (order, rules) -> {
    long raw = Math.multiplyExact(
            order.subtotalCents(),
            (long) rules.basisPoints()
    ) / 10_000L;
    return Math.min(raw, rules.maximumDiscountCents());
};
```

Tại điểm gọi, `rules` là một phần **đầu vào của phép tính**. Đây là cách dễ suy luận khi cấu hình thay đổi cho từng khách hàng, đợt khuyến mại hoặc vùng địa lý.

### 6.4. Cấu hình thay đổi về sau: khác biệt có chủ đích

```java
final class MutableSettings {
    volatile int basisPoints = 1_000;
}

MutableSettings settings = new MutableSettings();

DiscountStrategy dynamic = order ->
        Math.multiplyExact(
                order.subtotalCents(),
                (long) settings.basisPoints
        ) / 10_000L;

settings.basisPoints = 2_000;
```

Lambda capture **tham chiếu `settings`**, không phải một bản sao bất biến của mọi trường bên trong nó. Lần gọi sau có thể thấy tỷ lệ mới. Nếu kết quả phụ thuộc trạng thái thay đổi, lambda này **không thuần khiết** theo đầu vào `Order` đơn lẻ.

Ngược lại, truyền một `DiscountRules` bất biến vào `DiscountPolicy` cho mỗi lần tính sẽ làm rõ **phiên bản cấu hình dùng cho đơn hàng**. Để bảo đảm nhất quán trong một request, ranh giới điều phối nên chụp/đọc cấu hình một lần, rồi truyền cùng giá trị cho các bước tính toán.

### 6.5. Bảng đối chiếu

| Tiêu chí | Object giữ field | Lambda capture | Hàm nhận cấu hình |
|---|---|---|---|
| Nơi dữ liệu sống | Thuộc đối tượng Strategy | Phạm vi closure | Tham số lời gọi |
| Thay đổi theo request | Cần tạo/thay object hoặc đọc trạng thái biến thiên | Cần tạo lambda mới hoặc capture mutable | Truyền rules tương ứng |
| Nhìn thấy phụ thuộc ở chữ ký SAM | Không nhất thiết | Không nhất thiết | **Có** |
| Validation cấu hình | Constructor | Lúc tạo closure hoặc trong lambda | Constructor của value object / biên gọi |
| Kiểm thử nhiều cấu hình | Tạo nhiều instance | Tạo nhiều closure | Gọi cùng một hàm với nhiều dữ liệu |
| Purity | Có thể đạt được | Có thể đạt được | Dễ thấy phụ thuộc hơn, nhưng không tự bảo đảm |

**Không phải thêm tham số luôn tốt hơn.** Khi một tỷ lệ là đặc tính ổn định của strategy đã được đặt tên, field `final` có thể biểu đạt tốt hơn việc buộc mọi caller truyền lại cùng một giá trị.

## 7. Partial application: từ hàm hai tham số về Strategy một tham số

Ta có một hàm:

\[
f : (Order,Rules) \rightarrow Money.
\]

Nếu đã biết `rules`, ta muốn một hàm nhận duy nhất `Order`:

\[
g(order)=f(order,rules).
\]

Trong Java, có thể dùng lambda để **cố định một đối số**:

```java
static DiscountStrategy configure(
        DiscountPolicy policy,
        DiscountRules rules
) {
    return order -> policy.discountCents(order, rules);
}
```

Đây là **partial application**: tạo một hàm mới từ hàm nhiều tham số bằng cách cung cấp trước một số đối số. Nó liên quan đến currying nhưng **không phải** cứ dùng lambda là đã chuyển hoàn toàn một hàm nhiều tham số thành chuỗi hàm một tham số.

Ví dụ sử dụng:

```java
DiscountRules holiday = new DiscountRules(
        1_500, 25_000L, 7_000L
);

DiscountPolicy percentage = StrategyDemo::percentageWithRules;

DiscountStrategy holidayStrategy = configure(
        percentage, holiday
);

long discount = holidayStrategy.discountCents(
        new Order(40_000L)
);

// discount == 6_000L
```

`holidayStrategy` được tạo từ một hàm hai tham số nhưng có thể truyền vào những API cũ chỉ nhận `DiscountStrategy`. Đây là **cầu nối thực tế giữa thiết kế OOP và các hàm có tham số**.

### 7.1. Điều kiện quan trọng với dữ liệu được capture

Nếu `rules` là **value object bất biến**, phép cố định cấu hình có thể giúp tạo một strategy có hành vi ổn định. Nếu `rules` chứa danh sách mutable hoặc được phép cập nhật qua setter, lần gọi sau vẫn có thể khác lần trước. Capture tham chiếu **không đồng nghĩa snapshot sâu**.

## 8. Chọn interface chuẩn hay functional interface nghiệp vụ?

Java có thể biểu diễn chiến lược hai tham số bằng interface chuẩn:

```java
import java.util.function.BiFunction;
import java.util.function.ToLongBiFunction;

BiFunction<Order, DiscountRules, Long> boxed =
        (order, rules) -> 0L;

ToLongBiFunction<Order, DiscountRules> primitive =
        (order, rules) -> 0L;

long amount = primitive.applyAsLong(
        new Order(20_000L),
        new DiscountRules(1_000, 0L, 5_000L)
);
```

`BiFunction<Order,DiscountRules,Long>` dùng `Long` nên có boxing/unboxing; `ToLongBiFunction<Order,DiscountRules>` trả `long` trực tiếp. Nếu chỉ là một phép biến đổi kỹ thuật nhỏ, chúng có thể **đủ dùng**.

Nhưng chữ ký:

```java
long checkout(
        Order order,
        DiscountRules rules,
        ToLongBiFunction<Order, DiscountRules> f
);
```

chưa nói rõ `f` là **tỷ lệ giảm**, **phí vận chuyển** hay **thuế**. Một interface nghiệp vụ:

```java
@FunctionalInterface
interface DiscountPolicy {
    long discountCents(Order order, DiscountRules rules);
}
```

có thể giúp ngăn người gọi truyền nhầm **biến chiến lược đã có kiểu khác** và tạo nơi đặt tài liệu về đơn vị, miền giá trị, luật tính và lỗi.

### 8.1. Không tạo kiểu mới chỉ để đổi tên `apply`

Nếu một interface riêng chỉ là:

```java
@FunctionalInterface
interface MyBiFunction<A, B, R> {
    R call(A a, B b);
}
```

mà không có ý nghĩa miền dữ liệu, nó có thể chỉ lặp lại `BiFunction`. Nên tạo interface riêng khi **tên hoặc hợp đồng thực sự thêm thông tin**.

### 8.2. Tránh overload hai SAM cùng hình dạng

```java
@FunctionalInterface
interface TaxPolicy {
    long taxCents(Order order, DiscountRules rules);
}

void use(DiscountPolicy discount) {}
void use(TaxPolicy tax) {}

// Có thể nhập nhằng ở nơi gọi:
// use((order, rules) -> 0L);
```

Cả hai SAM có cùng số lượng và kiểu tham số, cùng kiểu kết quả. Một lambda viết trực tiếp không luôn giúp compiler chọn overload. API dễ dùng hơn khi có **hai tên phương thức rõ ràng**, chẳng hạn `useDiscountPolicy` và `useTaxPolicy`, hoặc người gọi khai báo biến có kiểu đích trước.

## 9. Chọn chiến lược ở ranh giới, không lặp điều kiện trong lõi

Một thiết kế tốt **chọn chính sách trước** rồi chuyển nó vào nơi tính:

```java
enum DiscountMode {
    NONE, FIXED, RATE
}

static DiscountStrategy choose(
        DiscountMode mode,
        long fixedCents,
        int basisPoints
) {
    switch (mode) {
        case NONE:
            return order -> 0L;
        case FIXED:
            return new FixedDiscount(fixedCents);
        case RATE:
            return new PercentageDiscount(basisPoints);
        default:
            throw new IllegalArgumentException("Unknown discount mode");
    }
}
```

Hàm `choose` trên là đoạn minh họa trong cùng phạm vi với các kiểu `DiscountStrategy`, `FixedDiscount` và `PercentageDiscount` đã định nghĩa. Ứng dụng có thể dùng switch ở **ranh giới chọn chiến lược**; điều quan trọng là không phải rải cùng switch vào mọi bước tính giá, xuất báo cáo hoặc xử lý đơn.

### 9.1. Vì sao không phải loại bỏ mọi `if` và `switch`?

Trong OOP và FP, một lựa chọn giữa các trạng thái vẫn phải được diễn đạt ở đâu đó. Strategy giúp **cô lập điểm chọn** và làm phần còn lại chỉ phụ thuộc vào hợp đồng hành vi.

Nếu chỉ có hai chế độ và chúng gần như không thay đổi, một `if` rõ ràng đôi khi đơn giản hơn một hệ thống Strategy phức tạp. Mẫu thiết kế phải giải quyết **biến thể thực sự**, không phải được áp dụng chỉ để không thấy câu lệnh điều kiện.

### 9.2. Đọc cấu hình từ ngoài đúng một lần

Giả sử tỷ lệ nằm trong config server hoặc database. Một luồng xử lý hợp lý:

```text
HTTP request
     |
     v
Đọc dữ liệu Order + Policy Config
     |
     v
Xác thực -> tạo value objects bất biến
     |
     v
Chọn DiscountPolicy / DiscountStrategy
     |
     v
Tính tiền bằng pure core
     |
     v
Ghi kết quả / gọi thanh toán (I/O boundary)
```

Đọc chính sách từ môi trường là **tác dụng phụ**, nên đặt gần ranh giới. Phần tính được viết như hàm nhận dữ liệu rõ ràng sẽ dễ lặp lại trong kiểm thử và audit.

## 10. Functional core, imperative shell và Dependency Injection

**Functional core / imperative shell** là một cách tổ chức phù hợp khi tích hợp OOP và FP:

- **Functional core:** chứa các phép tính nhận giá trị và trả giá trị, không sửa dữ liệu ngoài, không tự lấy thời gian hay đọc mạng.
- **Imperative shell:** quản lý I/O, transaction, retry, logging, đọc cấu hình và gọi các hàm nghiệp vụ.

Một service có thể giữ chính sách được tiêm:

```java
final class PricingService {
    private final DiscountPolicy policy;

    PricingService(DiscountPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }

    long amountDue(Order order, DiscountRules rules) {
        long discount = policy.discountCents(order, rules);
        return StrategyDemo.amountDueCents(order, discount);
    }
}
```

Tầng điều phối chịu trách nhiệm:

```java
DiscountPolicy policy = StrategyDemo::percentageWithRules;
PricingService service = new PricingService(policy);

Order order = new Order(20_000L);
DiscountRules rules = new DiscountRules(
        1_000, 10_000L, 5_000L
);

long due = service.amountDue(order, rules); // 18_000
```

`PricingService` là một **đối tượng hướng đối tượng** giữ **giá trị hàm**. Đây là ví dụ hai cách tiếp cận kết hợp với nhau:

- Dùng class để biểu diễn **vai trò của một thành phần ứng dụng**.
- Dùng function để biểu diễn **thuật toán biến đổi dữ liệu**.
- Dùng value object để biểu diễn **cấu hình nghiệp vụ**.

### 10.1. DI không bắt buộc là một container lớn

Trong ví dụ, dependency được truyền qua constructor. Đó đã là **dependency injection**. Một framework DI có thể hỗ trợ quản lý vòng đời, nhưng không cần thiết để có nguyên tắc này. Đối với một công cụ nhỏ hoặc một module dễ đọc, truyền đối số ở constructor/method có thể rõ ràng hơn thiết lập annotation phức tạp.

### 10.2. Tính thuần khiết phụ thuộc implementation

`PricingService` nhận một `DiscountPolicy` bất kỳ. Không có gì ngăn người gọi truyền:

```java
DiscountPolicy unstable = (order, rules) ->
        System.currentTimeMillis() % 100L;
```

Hàm này phụ thuộc đồng hồ, không thuần khiết theo `(order,rules)`. **Functional interface chỉ kiểm tra hình dạng kiểu**, không tự kiểm tra purity, determinism, an toàn đồng thời hay luật nghiệp vụ. Nếu các thuộc tính đó quan trọng, cần ghi hợp đồng, review và kiểm thử phù hợp.

## 11. Hợp thành nhiều Strategy: khi nào có luật rõ?

Hàm là giá trị nên có thể được **nhận, chọn và hợp thành**. Nhưng hợp thành không chỉ đơn giản là cộng kết quả của hai chính sách.

Giả sử yêu cầu: “chọn mức giảm lớn hơn giữa hai chính sách”, không phải cộng chồng hai ưu đãi. Ta có thể xây một hàm bậc cao:

```java
static DiscountPolicy bestOf(
        DiscountPolicy first,
        DiscountPolicy second
) {
    java.util.Objects.requireNonNull(first);
    java.util.Objects.requireNonNull(second);

    return (order, rules) -> Math.max(
            first.discountCents(order, rules),
            second.discountCents(order, rules)
    );
}
```

Cách dùng:

```java
DiscountPolicy noDiscount = (order, rules) -> 0L;

DiscountPolicy fixedDiscount = (order, rules) ->
        Math.min(1_500L, order.subtotalCents());

DiscountPolicy percentage =
        StrategyDemo::percentageWithRules;

DiscountPolicy best = bestOf(fixedDiscount, percentage);

long discount = best.discountCents(
        new Order(20_000L),
        new DiscountRules(1_000, 0L, 5_000L)
);

// discount == 2_000L
```

### 11.1. Các luật khi các Strategy thuần khiết và hợp lệ

Với hàm trả số tiền giảm không âm và có hành vi thuần khiết, `bestOf` là phép lấy `max` trên các kết quả:

\[
\begin{aligned}
\max(\max(a,b),c) &= \max(a,\max(b,c)),\\
\max(a,b) &= \max(b,a),\\
\max(a,a) &= a.
\end{aligned}
\]

Vì vậy phép chọn lớn hơn có tính kết hợp, giao hoán và lũy đẳng theo **giá trị kết quả**. Chiến lược trả `0` là phần tử đơn vị trên miền **giảm giá không âm**:

\[
\max(a,0)=a \quad\text{khi }a\ge0.
\]

Những luật ấy **không đủ** để tái cấu trúc một cách vô điều kiện nếu mỗi Strategy đọc thời gian, gọi API hay sửa trạng thái: đổi thứ tự hoặc số lần gọi có thể làm thay đổi điều quan sát được, ngay cả khi kết quả cuối cùng có cùng giá trị.

### 11.2. Không tùy tiện “gộp” hai giảm giá bằng phép cộng

```java
DiscountPolicy dangerousStack = (order, rules) ->
        first.discountCents(order, rules)
        + second.discountCents(order, rules);
```

Đoạn này minh họa ý tưởng, với `first` và `second` là hai policy trong phạm vi gọi. Nếu cộng hai số giảm:

- Tổng có thể **vượt tổng tiền đơn hàng**.
- Phép cộng `long` có thể tràn.
- Nghiệp vụ có thể không cho phép hai chương trình ưu đãi cộng dồn.
- Có chính sách tính phần trăm trên **số tiền sau giảm lần thứ nhất**, không phải trên subtotal gốc.

Do đó, trước khi định nghĩa phép hợp thành, phải xác định **ngữ nghĩa nghiệp vụ**, thứ tự, quy tắc giới hạn và lỗi. Không nên lấy một toán tử quen thuộc làm mặc định chỉ vì hàm dễ hợp thành.

### 11.3. “Chiến lược” và “pipeline” không hoàn toàn giống nhau

Một Strategy thường là **một lựa chọn thay thế thuật toán**. Một pipeline là **chuỗi bước thực hiện lần lượt**. Một hàm bậc cao có thể dùng Strategy bên trong pipeline, nhưng không có lý do mọi pipeline phải được đóng gói thành một Strategy, hay mọi Strategy phải tổ chức thành một chuỗi bước.

## 12. Xử lý lỗi: phân biệt dữ liệu thiếu, từ chối và lỗi kỹ thuật

Một Strategy tính giá có nhiều kiểu thất bại:

1. **Dữ liệu đầu vào không hợp lệ**: subtotal âm, tỷ lệ ngoài miền.
2. **Không áp dụng ưu đãi**: giảm 0, nhưng phép tính hợp lệ.
3. **Lỗi tính toán**: phép nhân vượt miền `long`.
4. **Lỗi kỹ thuật** nếu Strategy tương tác với môi trường: mạng lỗi, cấu hình không đọc được.

Các trường hợp **không nên bị gộp nhầm**:

```java
// Không đúng về ý nghĩa nếu lỗi nào cũng thành giảm 0:
DiscountPolicy hideErrors = (order, rules) -> {
    try {
        return StrategyDemo.percentageWithRules(order, rules);
    } catch (RuntimeException ex) {
        return 0L;
    }
};
```

Ở đây giảm 0 có thể bị hiểu là “không đủ điều kiện”, trong khi thực tế là lỗi tính toán. Nếu số tiền là nghiệp vụ quan trọng, việc che lỗi có thể khiến giá không nhất quán và khó điều tra.

### 12.1. Optional khi chiến lược có thể không trả giá trị

Nếu chiến lược là “tìm mức giá đề xuất nếu có”, một kiểu:

```java
@FunctionalInterface
interface OptionalQuotePolicy {
    java.util.Optional<Long> quoteCents(
            Order order, DiscountRules rules
    );
}
```

có thể phù hợp khi **không có báo giá** là tình huống thông thường. Nhưng `Optional.empty()` không giải thích **vì sao**; nếu cần phân biệt thiếu dữ liệu, không đủ điều kiện và lỗi hạ tầng, hãy dùng kiểu kết quả có lỗi như `Result<Quote,QuoteError>` hoặc một đối tượng kết quả nghiệp vụ cụ thể.

### 12.2. Checked exception từ Strategy có I/O

```java
@FunctionalInterface
interface RemoteQuoteStrategy {
    long quoteCents(Order order)
            throws java.io.IOException;
}
```

Đây vẫn là một SAM hợp lệ và có thể dùng lambda hoặc method reference phù hợp. Nhưng `Function<Order,Long>` tiêu chuẩn **không khai báo `IOException`**, nên không thể tùy tiện thay thế hai interface.

Khi một Strategy gọi hệ thống ngoài, hãy rõ ràng về retry, timeout, hủy và idempotency. Không gọi một hàm phụ thuộc I/O là pure function chỉ vì nó được truyền như lambda.

## 13. Trạng thái, vòng đời và an toàn đồng thời

### 13.1. Object Strategy có thể giữ trạng thái

```java
final class CountingDiscount implements DiscountStrategy {
    private int calls;

    @Override
    public long discountCents(Order order) {
        calls++;
        return 0L;
    }

    int calls() { return calls; }
}
```

`CountingDiscount` không an toàn khi nhiều luồng cùng cập nhật `calls` mà không có đồng bộ. Ngay cả khi chỉ dùng một luồng, hành vi quan sát được của chiến lược phụ thuộc số lần gọi. Nếu việc đếm là yêu cầu vận hành, có thể tách bộ đếm khỏi phép tính hoặc thiết kế một wrapper đo lường có trách nhiệm riêng.

### 13.2. Closure cũng có thể capture trạng thái mutable

```java
java.util.List<String> audit = new java.util.ArrayList<>();

DiscountStrategy auditStrategy = order -> {
    audit.add("discount requested");
    return 0L;
};
```

Biến `audit` có thể là *effectively final* nhưng đối tượng `ArrayList` vẫn mutable. Không được suy luận rằng “lambda chỉ capture biến final” nên mọi dữ liệu nó dùng đều bất biến. Trong concurrent context, ví dụ trên có thể còn gây race.

### 13.3. Hàm có tham số cũng chưa chắc thuần khiết

```java
DiscountPolicy mutateAndCalculate = (order, rules) -> {
    sharedCounter.incrementAndGet(); // Trạng thái ngoài giả định.
    return 0L;
};
```

Việc truyền rõ `rules` không cấm callback đọc một service ẩn hoặc sửa `static` field. Để có phần lõi thuần khiết, cần một **quy tắc thiết kế**: phụ thuộc dữ liệu đi qua tham số hoặc value object đã chụp, còn I/O nằm ở ranh giới.

### 13.4. Stateless object và closure cố định đều có thể chia sẻ

Một instance class chỉ chứa trường `final` trỏ tới dữ liệu bất biến, hoặc một closure capture các giá trị bất biến, **có thể** an toàn để dùng lại giữa nhiều luồng, miễn các helper được gọi cũng thỏa hợp đồng phù hợp. Không nên chọn lambda chỉ để có thread safety, hay chọn class chỉ vì nghĩ object luôn giữ trạng thái.

## 14. Kiểm thử: cùng một hợp đồng cho nhiều cách biểu diễn

Một lợi ích của Strategy là **kiểm thử phần điều phối độc lập với thuật toán**, đồng thời kiểm thử từng thuật toán riêng.

### 14.1. Kiểm thử Strategy bằng object

```java
Order order = new Order(20_000L);
DiscountStrategy fixed = new FixedDiscount(2_500L);

long due = StrategyDemo.checkoutWithObject(order, fixed);

if (due != 17_500L) {
    throw new AssertionError("Fixed discount sai");
}
```

### 14.2. Kiểm thử hàm có tham số bằng dữ liệu

```java
DiscountPolicy policy = StrategyDemo::percentageWithRules;

DiscountRules rules = new DiscountRules(
        1_000, 10_000L, 5_000L
);

long due = StrategyDemo.checkoutWithFunction(
        new Order(20_000L), rules, policy
);

if (due != 18_000L) {
    throw new AssertionError("Percentage discount sai");
}
```

Thay `rules` để kiểm tra:

- **Dưới ngưỡng:** `new Order(5_000L)` với min `10_000L` phải không giảm.
- **Giới hạn trần:** subtotal lớn và cap thấp thì giảm không vượt cap.
- **Biên tỷ lệ:** 0 và `10_000` basis points.
- **Rounding:** kết quả chia nguyên theo chính sách đã chọn.
- **Tràn:** `Math.multiplyExact` báo lỗi khi tích không biểu diễn được.

### 14.3. Tiêm fake strategy để kiểm thử điều phối

```java
DiscountPolicy alwaysFiveHundred =
        (order, rules) -> 500L;

long due = StrategyDemo.checkoutWithFunction(
        new Order(2_000L),
        new DiscountRules(0, 0L, 0L),
        alwaysFiveHundred
);

if (due != 1_500L) {
    throw new AssertionError("Checkout sai");
}
```

Fake ở đây không cần class, không cần mock framework. Nó cho phép kiểm thử **hợp đồng Checkout**: nhận số tiền giảm hợp lệ rồi trừ khỏi subtotal. Nếu muốn kiểm tra Checkout từ chối strategy trả số âm hoặc vượt subtotal, chỉ cần truyền các lambda tương ứng.

### 14.4. Kiểm thử hàng rào bảo vệ ở Context

```java
boolean rejected = false;

try {
    StrategyDemo.checkoutWithObject(
            new Order(1_000L),
            order -> 2_000L
    );
} catch (IllegalArgumentException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("Không từ chối discount quá mức");
}
```

Điểm quan trọng: Context không nên mặc định mọi implementation đều hoàn hảo. **Kiểm tra đầu ra ở ranh giới** có thể làm hợp đồng toàn hệ thống vững chắc hơn khi số implementation tăng lên.

### 14.5. Các luật tính chất cho một Strategy thuần khiết

Ngoài ca mẫu, ta có thể phát biểu những tính chất cần kiểm tra:

\[
0 \le \operatorname{discount}(o,r) \le \operatorname{subtotal}(o).
\]

Với tỷ lệ cố định trong miền hợp lệ và một policy không có tác dụng phụ:

\[
\operatorname{discount}(o,r)
=\operatorname{discount}(o,r)
\]

cho cùng một cặp đầu vào và cùng quy tắc số học. Đây là tính **determinism** của kết quả theo đầu vào, không phải một phép thử “so sánh hàm với chính nó” theo nghĩa thực thi một lần. Kiểm thử tính chất (*property-based testing*) có thể tạo nhiều `Order` và `DiscountRules` rồi kiểm tra các bất biến, kết hợp với lập luận về tràn số và làm tròn.

## 15. Khi nào class Strategy tốt hơn lambda?

Đừng nhầm “hàm là giá trị” với “mọi class Strategy đều dư thừa”.

Class cụ thể thường phù hợp hơn khi:

- **Cấu hình nhiều trường** và constructor cần kiểm tra bất biến phức tạp.
- Implementation gồm **nhiều phương thức hỗ trợ** hoặc thuật toán dài đáng được đặt tên.
- Cần một **vai trò có vòng đời rõ**, chứa cache được thiết kế có chủ đích, tài nguyên hoặc metadata.
- Framework DI cần quản lý dependency, scope hay lifecycle.
- Chiến lược cần **nhiều hành vi liên quan**, và việc ép tất cả vào một SAM không còn đúng mô hình.
- Cần một điểm mở rộng ổn định cho nhiều module/nhóm phát triển.

Ngược lại, lambda/hàm có tham số thường phù hợp hơn khi:

- Hành vi là **một phép tính ngắn**, rõ và dễ kiểm thử tại chỗ.
- Muốn tạo một chiến lược bằng **partial application** từ hàm tổng quát.
- Cần truyền chính sách như một tham số của hàm bậc cao, **không cần tạo nhiều class nhỏ**.
- Dữ liệu cấu hình thay đổi theo mỗi request và nên được **truyền tường minh**.
- Có pipeline hoặc workflow mà mỗi bước chỉ cần một callback đơn giản.

### 15.1. Nếu chiến lược có nhiều hành vi, đừng cố tạo SAM giả

Giả sử một plugin vận chuyển phải:

1. Kiểm tra khả năng vận chuyển.
2. Tính phí.
3. Đặt lịch nhận hàng.
4. Hủy lịch khi lỗi.

Đây không còn hiển nhiên là một hành vi đơn lẻ `Order → Money`. Một **interface đối tượng nhiều phương thức** hoặc nhóm interface riêng có thể diễn đạt tốt hơn. Các thao tác đặt/hủy thường có I/O và hợp đồng vòng đời, không nên bị nhét vào một lambda lớn chỉ để giữ vẻ ngoài “functional”.

### 15.2. Tránh tạo “hệ thống Strategy” cho một phép kiểm tra đơn giản

Nếu chương trình chỉ cần:

```java
boolean qualifies(Order order) {
    return order.subtotalCents() >= 10_000L;
}
```

và không có nhu cầu thay chính sách, việc tạo nhiều interface, factory và registry có thể làm chương trình **khó đọc hơn**. Chỉ áp dụng Strategy khi hành vi thực sự có **nhiều biến thể** hoặc cần được truyền/tiêm linh hoạt.

## 16. Những sai lầm tích hợp OOP và FP thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Tạo class cho mọi lambda một dòng | Nhiều lớp nhỏ không thêm ý nghĩa | Giữ lambda cho hành vi ngắn |
| Đưa toàn bộ logic lớn vào một lambda dài | Khó đọc, khó kiểm thử | Tách phương thức có tên hoặc class Strategy |
| Bắt mọi callback dùng `Function<Object,Object>` | Mất thông tin kiểu miền dữ liệu | Dùng SAM chuyên biệt hoặc generic đúng kiểu |
| Dùng mutable global config trong mọi Strategy | Kết quả phụ thuộc thời điểm và môi trường | Truyền cấu hình/value object theo request |
| Giữ tham chiếu mutable rồi gọi đó là “immutable Strategy” | Dữ liệu được capture/field vẫn đổi | Defensive copy và hợp đồng bất biến |
| Chỉ đổi class thành lambda rồi khẳng định “pure” | Tác dụng phụ có thể giữ nguyên | Tách I/O và kiểm tra dependency |
| Kết hợp chính sách bằng phép cộng tùy ý | Vượt cap, tràn số, sai quy tắc | Định nghĩa ngữ nghĩa hợp thành riêng |
| Lạm dụng overload nhận nhiều functional interface giống nhau | Lambda call-site nhập nhằng | Dùng tên phương thức phân biệt trách nhiệm |
| Nuốt ngoại lệ trong Strategy và trả 0 | Che lỗi tính toán thành “không giảm” | Dùng chính sách lỗi có cấu trúc |
| Chỉ test implementation mà không test Context | Strategy sai vẫn có thể phá toàn hệ thống | Kiểm tra đầu ra ở ranh giới Checkout |

## 17. Quy trình ra quyết định trong thiết kế thật

Một nhóm phát triển có thể dùng quy trình sau:

1. **Xác định điểm biến thiên:** thuật toán nào thật sự cần thay thế theo cấu hình, người dùng hoặc môi trường?
2. **Viết hợp đồng đầu vào/đầu ra:** các đơn vị tiền, giá trị thiếu, miền hợp lệ, ngoại lệ và tác dụng phụ.
3. **Đưa dữ liệu cấu hình vào mô hình:** field của object, closure cố định hay tham số tường minh; cân nhắc vòng đời.
4. **Chọn hình dạng Strategy:** một SAM có tên hay nhiều hành vi liên quan? Có nên dùng `Function`/`BiFunction` chuẩn không?
5. **Định nghĩa Context:** phần điều phối chọn/gọi chiến lược mà không biết chi tiết thuật toán.
6. **Cô lập I/O:** đọc cấu hình, gửi thanh toán và ghi kết quả ngoài phần lõi tính toán khi phù hợp.
7. **Thiết kế phép hợp thành:** có cần “chọn tốt nhất”, “lần lượt”, “cộng chồng” hay “fallback”? Định nghĩa luật cụ thể.
8. **Kiểm thử:** thử mọi implementation, Context, dữ liệu biên, thay đổi cấu hình và các tình huống đồng thời.
9. **Đánh giá chi phí:** số class, độ phức tạp đọc code, cấp phát, boxing và nhu cầu DI framework; tối ưu dựa trên đo lường.
10. **Giữ API ổn định:** hạn chế thêm phương thức trừu tượng mới vào một interface đã được dùng như SAM vì sẽ phá các lambda hiện có.

**Kết quả tốt** là người gọi có thể thay chiến lược bằng một đối tượng hoặc một hàm phù hợp, hiểu rõ các dữ liệu ảnh hưởng phép tính, và không cần sửa phần điều phối mỗi khi có thêm một cách tính giá.

## 18. Bài tập tự kiểm tra

**Câu 1.** Trong GoF Strategy, Context, Strategy interface và Concrete Strategy có nhiệm vụ gì? Hãy liên hệ với ví dụ Checkout.

**Câu 2.** Với `DiscountStrategy` có SAM `long discountCents(Order)`, hãy viết một lambda không giảm giá và một lambda giảm cố định 1.000 cent nhưng không vượt subtotal.

**Câu 3.** Nếu một `PercentageDiscount` class có trường `basisPoints` final, cấu hình sống ở đâu? So sánh với lambda capture biến cục bộ và với `DiscountPolicy.discountCents(order,rules)`.

**Câu 4.** Viết một functional interface có tên `TaxCalculator` nhận `Order` và `TaxRules`, trả `long`. Tại sao tên kiểu riêng có thể dễ đọc hơn `BiFunction<Order,TaxRules,Long>`?

**Câu 5.** Giải thích vì sao `configure(policy,rules)` từ hàm hai tham số sang hàm một tham số là **partial application**. Điều gì xảy ra nếu `rules` chứa trạng thái mutable?

**Câu 6.** Cho subtotal 20.000 cent, tỷ lệ 10% (1.000 bps), ngưỡng 10.000, cap 5.000. Tính giảm giá và số tiền phải trả.

**Câu 7.** Vì sao `Order` dùng subtotal kiểu `long` không tự bảo đảm toàn bộ phép tính tiền luôn chính xác? Nêu hai điều cần kiểm soát.

**Câu 8.** Một lambda đọc `System.currentTimeMillis()` để quyết định phần trăm giảm. Có thể gọi nó là pure function chỉ vì nó được gán vào functional interface không?

**Câu 9.** Khi nào nên giữ class Strategy thay vì dùng lambda? Hãy nêu ít nhất ba tình huống.

**Câu 10.** Hai interface `DiscountPolicy` và `TaxPolicy` đều có chữ ký `(Order,Rules) → long`. Vì sao hai overload có tên `use(...)` có thể nhập nhằng với lambda trực tiếp?

**Câu 11.** Nếu muốn chọn mức giảm lớn hơn giữa hai policy, viết một hàm bậc cao `bestOf`. Phép hợp thành này có những luật gì khi các policy thuần khiết và kết quả không âm?

**Câu 12.** Vì sao không nên mặc định cộng hai mức giảm rồi trừ khỏi subtotal? Có những lỗi nghiệp vụ hoặc số học nào?

**Câu 13.** Một Context được truyền Strategy trả `-100` hoặc `subtotal + 1`. Tầng nào cần kiểm tra và phản ứng ra sao?

**Câu 14.** Muốn kiểm thử Checkout không phụ thuộc cách tính giảm giá thực, có cần tạo mock class phức tạp không? Hãy đưa ra một fake bằng lambda.

**Câu 15.** Một service phải gọi mạng để lấy tỷ lệ trước khi tính. Hãy mô tả cách chia **functional core** và **imperative shell**.

**Câu 16.** Nếu Strategy vừa tính phí, vừa gửi HTTP request, vừa có logic retry, việc ép toàn bộ vào một `Function<Order,Long>` có nhược điểm gì? Đề xuất cách tổ chức rõ hơn.

<details>
<summary>Đáp án gợi ý</summary>

1. Context (`Checkout`) điều phối và gọi hợp đồng; Strategy interface (`DiscountStrategy`) mô tả thao tác tính giảm; Concrete Strategy (`FixedDiscount`, `PercentageDiscount`) hiện thực thuật toán. Context không cần biết class cụ thể.
2. `DiscountStrategy none = order -> 0L;` và `DiscountStrategy fixed = order -> Math.min(1_000L, order.subtotalCents());`.
3. Object giữ trong trường `final`. Lambda capture giá trị/tham chiếu từ scope ngoài; hàm có tham số nhận `rules` ở từng lần gọi. Cả ba có vòng đời và khả năng quan sát thay đổi khác nhau.
4. `@FunctionalInterface interface TaxCalculator { long taxCents(Order order, TaxRules rules); }`. Kiểu nghiệp vụ nói rõ đây là **tính thuế**, không phải một hàm số bất kỳ, và có thể mang hợp đồng đơn vị/lỗi.
5. Partial application cố định `rules` để tạo hàm mới chỉ nhận `order`. Nếu `rules` mutable, closure vẫn có thể thấy các sửa đổi sau, nên chưa bảo đảm snapshot bất biến.
6. Giảm `20_000 × 1_000 / 10_000 = 2_000` cent, không vượt cap; số phải trả `18_000` cent.
7. `long` có thể tràn trong phép nhân trung gian và phép chia nguyên làm tròn theo một chính sách; cần kiểm tra overflow và quy tắc rounding/miền dữ liệu.
8. Không. Nó phụ thuộc thời gian bên ngoài và có thể cho kết quả khác với cùng đầu vào; functional interface chỉ kiểm tra chữ ký.
9. Ví dụ cấu hình nhiều trường và validation phức tạp; implementation dài và có helper; quản lý lifecycle/tài nguyên; DI framework; giao diện cần nhiều phương thức có liên quan.
10. Cả hai SAM cùng hình dạng nên một lambda chưa gán kiểu có thể phù hợp cả hai. Dùng tên phương thức tách biệt hoặc biến có target type rõ.
11. `return (o,r) -> Math.max(a.discountCents(o,r), b.discountCents(o,r));`. Theo giá trị trên miền giảm giá không âm, phép max kết hợp, giao hoán, lũy đẳng, có 0 làm đơn vị.
12. Có thể vượt subtotal, gây tràn số, vi phạm quy tắc không cho cộng chồng, hoặc tính sai cơ sở áp tỷ lệ và giới hạn giảm.
13. Context/Checkout nên từ chối kết quả ngoài miền `0..subtotal` bằng lỗi tường minh, thay vì âm thầm chấp nhận giá âm hoặc số tiền phải trả âm.
14. Không. `DiscountPolicy fake = (o,r) -> 500L;` là đủ để kiểm thử Checkout khi đầu vào phù hợp; đồng thời thử fake trả giá trị sai miền.
15. Shell đọc tỷ lệ từ mạng và xử lý lỗi/timeout; tạo `DiscountRules` bất biến; core nhận `Order`, `rules` và Strategy rồi tính giá không gọi mạng; shell ghi kết quả hoặc gọi thanh toán.
16. Một callback duy nhất che nhiều trách nhiệm và không mô tả rõ hợp đồng I/O, lỗi, retry, idempotency. Có thể tách `QuoteCalculator` thuần khiết và một interface dịch vụ mạng riêng, rồi dùng service điều phối.

</details>

## Ghi nhớ

- **Strategy trong OOP** dùng đối tượng triển khai interface; **Strategy trong phong cách hàm** dùng lambda, method reference hoặc một hàm có tham số để thay đổi hành vi.
- Trong Java, hai cách **có thể dùng chung một functional interface**: class và lambda đều là implementation hợp lệ của hợp đồng SAM.
- **Dữ liệu cấu hình** có thể nằm trong field, closure hoặc tham số mỗi lần gọi; chọn theo vòng đời, tính minh bạch và nhu cầu kiểm thử, không theo sở thích cú pháp.
- **Partial application** cố định tham số của hàm rồi tạo một Strategy mới, là cầu nối hữu ích giữa hàm có tham số và API hướng đối tượng nhận một tham số.
- **Functional core / imperative shell** giúp kết hợp OOP với pure function: service điều phối I/O, còn quy tắc tính toán nhận dữ liệu tường minh và trả kết quả có thể kiểm thử.
- **Không có cú pháp nào tự bảo đảm purity, bất biến hay thread safety**. Luôn kiểm tra trạng thái bị capture, field mutable, ngoại lệ, luật hợp thành và ranh giới tác dụng phụ.
- **Chọn hình thức phục vụ khả năng đọc và hợp đồng**: class cho chiến lược có vòng đời/logic lớn; lambda cho hành vi ngắn; hàm có tham số cho phụ thuộc dữ liệu rõ ràng.
