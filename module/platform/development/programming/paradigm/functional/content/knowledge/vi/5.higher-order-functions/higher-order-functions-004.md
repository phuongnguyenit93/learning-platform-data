# Trả về hàm để chuyên biệt hóa một hành vi

## 1. Một bài toán: cùng thuật toán, nhiều chính sách

Hãy tưởng tượng một hệ thống bán hàng có nhiều loại báo giá: khách thường, khách thân thiết, kênh bán buôn, chiến dịch đặc biệt. Cách tính tiền gồm những bước giống nhau — cộng thành tiền, áp dụng chiết khấu, tính thuế, tạo báo giá — nhưng **tham số chính sách** thay đổi theo tình huống.

Một cách viết trực tiếp:

```java
Quote quote(
    Order order,
    int discountBasisPoints,
    int taxBasisPoints
) {
    // Tính theo chính sách.
}
```

Mỗi chỗ gọi phải mang theo hai tham số. Khi xử lý một danh sách đơn hàng theo *cùng* chính sách, chúng ta lặp lại phần cấu hình:

```java
orders.stream()
    .map(order -> quote(order, 1000, 800))
    .toList();
```

Có thể tách hai giai đoạn:

1. **Chọn và cố định chính sách.**
2. **Áp dụng hành vi đã chuyên biệt hóa cho nhiều đầu vào.**

```java
Function<Order, Quote> standard =
    pricingFor(new PricingConfig(1000, 800));

List<Quote> quotes = orders.stream()
    .map(standard)
    .toList();
```

Ở đây `pricingFor` là một **hàm bậc cao** vì nó **trả về một hàm**. Hàm trả về là một giá trị mang hành vi: nó đã ghi nhớ chính sách, nhưng vẫn nhận `Order` khi được gọi.

Bài thuộc chương **Hàm bậc cao**, module **FUNCTIONAL_PROGRAMMING**. Module hướng tới tư duy lập trình hàm ở mức mô hình ngôn ngữ: *pure function*, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy và lazy evaluation; đồng thời giúp suy luận về tác dụng phụ, Functor/Monad và đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm.

Bài sử dụng **Java 17**, tập trung vào cơ chế **trả về hàm để chuyên biệt hóa hành vi** (*function factories, partial application, closures*). Phần Functor/Monad, luồng dữ liệu và thiết kế OOP chỉ được dùng để kết nối ý tưởng với chương trình thực tế.

### Mục tiêu sau bài

1. Giải thích vì sao một hàm nhận/trả hàm là **higher-order function**.
2. Phân biệt **tạo hành vi** với **thực thi hành vi**.
3. Viết factory trả `Function<T,R>`, `Predicate<T>`, `Comparator<T>` và `UnaryOperator<T>`.
4. Hiểu closure giữ biến từ phạm vi ngoài như thế nào.
5. Phân biệt **partial application** và **currying**, khi nào mỗi cách hợp lý.
6. Hợp thành các hàm được chuyên biệt hóa bằng `compose` và `andThen`.
7. Thiết kế immutable configuration để hành vi có thể dự đoán.
8. Nhận diện các rủi ro về mutable capture, side effects, concurrency và memory retention.
9. Kiểm thử hành vi được trả về như một giá trị: output, luật, lỗi, thứ tự và điều kiện biên.
10. Quyết định khi nào nên dùng function factory, OOP Strategy, một hàm thường hay một bảng tra cứu.

## 2. Hàm bậc cao: nhận hàm hoặc trả hàm

Một **hàm bậc cao** (*higher-order function*, HOF) là hàm có ít nhất một trong hai đặc điểm:

- **Nhận một hàm làm tham số**, ví dụ `Stream.map(mapper)` hoặc `List.removeIf(predicate)`.
- **Trả về một hàm như kết quả**, ví dụ `startsWith("FP")` trả `Predicate<String>`.

```text
Hàm bậc cao nhận hàm:

    map : (A → B) × List<A> → List<B>

Hàm bậc cao trả hàm:

    startsWith : String → (String → Boolean)

Hàm thường:

    length : String → Integer
```

Từ “bậc cao” mô tả **kiểu đầu vào/đầu ra của hàm**, không có nghĩa thuật toán phức tạp hay hiệu năng tốt hơn.

### 2.1. Hàm được đối xử như một giá trị

Trong Java, interface hàm như `Function` hoặc `Predicate` cho phép ta:

```java
Function<String, Integer> length = String::length;

int n = length.apply("functional");
// n == 10
```

Có thể lưu hàm trong biến, đưa vào collection, truyền qua method và **trả hàm từ method**. Điều này không biến Java thành một ngôn ngữ hoàn toàn functional; nó cho phép biểu diễn **một phần hành vi dưới dạng giá trị có kiểu**.

### 2.2. Hai thời điểm khác nhau

```java
Function<String, Boolean> matcher =
    startsWithPrefix("FP"); // Tạo hành vi.

boolean accepted = matcher.apply("FP Java");
// Bây giờ mới gọi hành vi.
```

Nếu factory là hàm thuần và không thực hiện việc kiểm tra string đầu vào ngay, lời gọi factory **không áp dụng matcher cho bất kỳ chuỗi nào**. Điều này giúp phân tách **cấu hình** khỏi **dữ liệu được xử lý**.

## 3. Bắt đầu với một function factory nhỏ

Viết factory trả `Predicate<String>`:

```java
import java.util.Objects;
import java.util.function.Predicate;

static Predicate<String> startsWithPrefix(String prefix) {
    Objects.requireNonNull(prefix, "prefix");

    return text ->
        text != null && text.startsWith(prefix);
}
```

Sử dụng:

```java
Predicate<String> startsWithJava =
    startsWithPrefix("Java");

Predicate<String> startsWithFP =
    startsWithPrefix("FP");

startsWithJava.test("Java 17"); // true
startsWithJava.test("FP");      // false
startsWithFP.test("FP");        // true
startsWithFP.test(null);        // false
```

Ta đã biến một ý tưởng tổng quát:

```text
startsWith(text, prefix)
```

thành một nhóm hành vi có tên:

```text
startsWithJava(text)
startsWithFP(text)
```

mà không phải sao chép thuật toán `String.startsWith`.

### 3.1. Sơ đồ luồng dữ liệu

```text
                       prefix = "Java"
                              │
                              ▼
                   startsWithPrefix(prefix)
                              │
                              ▼
                 Predicate<String> p
                              │
           ┌──────────────────┼──────────────────┐
           ▼                  ▼                  ▼
       p.test("A")      p.test("Java 17")   p.test("FP")
           │                  │                  │
           ▼                  ▼                  ▼
         false               true               false
```

**Factory chọn tham số cố định. Hàm trả về tiếp tục nhận tham số thay đổi.**

## 4. Kiểu hàm là một phần quan trọng của thiết kế

Với:

```java
static Predicate<String> startsWithPrefix(
    String prefix
);
```

kiểu toán học tương đương:

```text
String → (String → Boolean)
```

Đọc từ trái qua phải:

- Nhận một `String` làm prefix.
- Trả về một hàm nhận `String` khác.
- Hàm được trả trả kết quả `boolean`.

Một dạng tổng quát:

```text
configure : Config → (Input → Output)
```

Ví dụ:

| Factory | Tham số cố định | Hàm trả về |
| --- | --- | --- |
| `startsWithPrefix(prefix)` | Tiền tố | `Predicate<String>` |
| `minimumAge(age)` | Tuổi tối thiểu | `Predicate<Person>` |
| `normalizeFor(locale)` | Locale | `UnaryOperator<String>` |
| `pricingFor(policy)` | Chính sách giá | `Function<Order, Quote>` |
| `orderBy(field)` | Quy tắc so sánh | `Comparator<Product>` |
| `formatMoney(currency)` | Tiền tệ | `Function<Long,String>` |

Sự chuyên biệt hóa **không làm mất tính tổng quát** của thuật toán ban đầu; nó chuyển một số tham số từ **thời điểm gọi mỗi lần** sang **thời điểm cấu hình**.

### 4.1. Đừng nhầm `Function<T,R>` với `Supplier<R>`

`Function<T,R>` vẫn cần một đầu vào `T`:

```java
Function<Integer, Integer> addTen =
    number -> number + 10;

addTen.apply(5); // 15
```

`Supplier<R>` không nhận đối số khi gọi:

```java
Supplier<Integer> answer =
    () -> 42;

answer.get(); // 42
```

Nếu chuyên biệt hóa **mọi đối số** của một phép tính, ta có thể trả Supplier. Nếu vẫn còn dữ liệu đầu vào biến đổi, `Function`/`Predicate`/`UnaryOperator`/`BiFunction` là lựa chọn phù hợp hơn.

## 5. Closure: hàm trả về “mang theo” dữ liệu ở phạm vi ngoài

Ví dụ:

```java
static Function<Integer, Integer> plus(int offset) {
    return value -> Math.addExact(value, offset);
}

Function<Integer, Integer> plusFive = plus(5);

plusFive.apply(10); // 15
plusFive.apply(-2); // 3
```

Biến `offset` là tham số của lời gọi `plus`. Sau khi `plus` trả về, lambda vẫn dùng được `offset`. Cơ chế kết hợp **mã hành vi** với các giá trị/tham chiếu từ môi trường là **closure**.

```text
call plus(5)
     │
     ▼
capture offset=5
     │
     ▼
Function<Integer,Integer> ─── apply(10) ──> 15
                      └────── apply(20) ──> 25
```

### 5.1. Java capture giá trị gì?

Với kiểu primitive như `int offset`, closure lưu giá trị được capture theo ngữ nghĩa tương ứng. Với kiểu tham chiếu, closure giữ **tham chiếu tới object** — không tự deep-copy object.

```java
static Predicate<String> among(List<String> values) {
    return values::contains;
}
```

Nếu `values` là ArrayList mutable và caller vẫn có tham chiếu đến nó, hàm trả về có thể phản ánh thay đổi của List sau này. Đây là một rủi ro quan trọng khi chuyên biệt hóa.

### 5.2. Closure có thể tồn tại lâu hơn scope đã tạo nó

Trong Java, biến local của method đã kết thúc không cần “còn stack frame” để lambda dùng được giá trị capture. Runtime bảo đảm closure có đủ thông tin để áp dụng về sau, miễn lambda còn reachable. Điều này cũng có nghĩa closure có thể **giữ sống những object được capture** lâu hơn dự kiến.

## 6. “Effectively final” trong Java 17

Java chỉ cho phép lambda capture biến local/tham số nếu biến đó là `final` hoặc **effectively final** — không được gán lại sau khởi tạo.

```java
int threshold = 18;

Predicate<Integer> adult =
    age -> age >= threshold;
```

Đoạn này hợp lệ dù `threshold` không ghi từ khóa `final`, bởi nó không được gán lại.

Không hợp lệ:

```java
int threshold = 18;

Predicate<Integer> adult =
    age -> age >= threshold;

// threshold = 21; // Nếu mở dòng này: lỗi biên dịch.
```

### 6.1. Vì sao giới hạn này không đồng nghĩa closure “bất biến sâu”?

```java
List<String> allowed = new ArrayList<>(
    List.of("A")
);

Predicate<String> checker = allowed::contains;

allowed.add("B");

checker.test("B"); // true
```

Biến local `allowed` không được gán lại, nên effectively final. Nhưng **đối tượng ArrayList mà tham chiếu trỏ tới vẫn bị sửa**.

Đây là hai tầng khác nhau:

- **Không gán lại biến**: luật capture của Java.
- **Không thay trạng thái object**: thuộc tính bất biến của dữ liệu.

Không suy luận tính thuần chỉ từ `final`.

## 7. Chuyên biệt hóa với dữ liệu bất biến: cố định cả ngữ nghĩa

Nếu ý định là một tập điều kiện **ổn định tại thời điểm tạo**, hãy snapshot đầu vào:

```java
static Predicate<String> amongSnapshot(
    Collection<String> source
) {
    Set<String> allowed = Set.copyOf(source);
    return allowed::contains;
}
```

Sử dụng:

```java
List<String> source = new ArrayList<>(
    List.of("A")
);

Predicate<String> checker =
    amongSnapshot(source);

source.add("B");

checker.test("A"); // true
checker.test("B"); // false
```

`Set.copyOf` tạo Set không cho sửa cấu trúc và tách khỏi collection nguồn mutable. Nếu phần tử là `String` bất biến, bộ điều kiện có ý nghĩa ổn định.

### 7.1. Không thay List bằng Set vô điều kiện

Ở ví dụ membership, việc loại duplicate và không quan tâm thứ tự là hợp lý. Nhưng nếu hành vi có xét thứ tự ưu tiên, số lần xuất hiện hoặc chọn phần tử đầu tiên, dùng Set có thể **làm thay đổi ngữ nghĩa**.

Hãy chọn snapshot:

```java
List<Rule> orderedRules =
    List.copyOf(sourceRules);
```

nếu **thứ tự** là một phần của hợp đồng. Tính bất biến không có nghĩa phải mất thứ tự/duplicate.

### 7.2. Phần tử mutable vẫn là vấn đề

`Set.copyOf(Collection<MutableRule>)` không đóng băng nội dung từng Rule. Nếu `Rule` có setter hoặc `equals/hashCode` phụ thuộc trạng thái mutable, hành vi kiểm tra có thể đổi. Với closure cần ổn định lâu dài, dùng **immutable rule value object** và snapshot có chủ đích.

## 8. Partial application: gắn cố định một phần đối số

Giả sử một phép tính nhận hai tham số:

```java
static long multiply(long a, long b) {
    return Math.multiplyExact(a, b);
}
```

Ta muốn cố định `a = 5` để có hàm nhân năm:

```java
static LongUnaryOperator multiplyBy(long factor) {
    return value -> Math.multiplyExact(factor, value);
}

LongUnaryOperator timesFive = multiplyBy(5L);

timesFive.applyAsLong(7L); // 35
```

Đây là **partial application**: một hàm nhiều đối số được chuyên biệt hóa bằng cách cố định một số đối số, tạo một hàm nhận các đối số còn lại.

### 8.1. Vì sao đáng làm?

Nếu một tham số mang ý nghĩa **chính sách** còn tham số kia mang ý nghĩa **dữ liệu**, partial application tạo ranh giới dễ đọc:

```text
general:
    calculate(order, policy)

specialized:
    calculateWithPolicy(policy) -> (order -> result)
```

Caller xử lý từng order không cần mang lại toàn bộ policy ở mỗi lời gọi.

### 8.2. Partial application không nhất thiết là caching

```java
Function<Order, Quote> pricer =
    pricingFor(config);
```

`pricer` lưu policy. **Nó không tự lưu Quote** của các Order đã xử lý. Mỗi `pricer.apply(order)` thường tính lại kết quả. Nếu cần memoization, đó là **một cơ chế khác**, cần hợp đồng cache và vòng đời rõ ràng.

## 9. Currying và partial application: gần nhau nhưng không trùng nhau

**Currying** chuyển một hàm nhận nhiều đối số thành một chuỗi các hàm nhận một đối số:

```text
f : (A, B) → C

curry(f) : A → (B → C)
```

**Partial application** là thao tác cố định một hoặc nhiều đối số để nhận một hàm còn thiếu tham số.

Trong Java:

```java
BiFunction<Integer, Integer, Integer> sum =
    Integer::sum;

Function<Integer,
         Function<Integer, Integer>> curried =
    first -> second -> sum.apply(first, second);

Function<Integer, Integer> plusTen =
    curried.apply(10);

plusTen.apply(5); // 15
```

Ở đây:

- `curried` biểu diễn lại cấu trúc của hàm hai đối số.
- `curried.apply(10)` thực hiện **partial application** cho đối số đầu.
- `plusTen.apply(5)` thực thi kết quả.

### 9.1. Một phép curry tổng quát

```java
static <A, B, R> Function<A, Function<B, R>> curry(
    BiFunction<? super A, ? super B, ? extends R> f
) {
    Objects.requireNonNull(f, "f");

    return a -> b -> f.apply(a, b);
}
```

Sử dụng:

```java
Function<Integer, Function<Integer, Integer>> add =
    curry(Integer::sum);

int result = add.apply(10).apply(5);
// 15
```

### 9.2. Một phép bind tổng quát thường dễ đọc hơn

Nếu nhu cầu chỉ là gắn đối số thứ nhất:

```java
static <A, B, R> Function<B, R> bindFirst(
    BiFunction<? super A, ? super B, ? extends R> f,
    A fixed
) {
    Objects.requireNonNull(f, "f");

    return varying -> f.apply(fixed, varying);
}
```

Với nhiều dự án Java, `bindFirst`/một method chuyên ngành như `pricingFor` dễ đọc hơn chuỗi `Function<A,Function<B,R>>` quá dài.

## 10. Gắn tham số thứ hai: thứ tự tham số có ý nghĩa

Nếu hàm tổng quát nhận `Input` trước và `Config` sau:

```java
static Quote calculate(
    Order order,
    PricingConfig config
) {
    // ...
}
```

ta muốn giữ `config` cố định, để hàm mới nhận `order`:

```java
static <A, B, R> Function<A, R> bindSecond(
    BiFunction<? super A, ? super B, ? extends R> f,
    B fixed
) {
    Objects.requireNonNull(f, "f");

    return varying -> f.apply(varying, fixed);
}
```

Sử dụng:

```java
Function<Order, Quote> pricer =
    bindSecond(
        Pricing::calculate,
        selectedConfig
    );
```

`Pricing` là lớp minh họa chứa `calculate`. Không nên giả định `bindFirst` và `bindSecond` cho cùng kết quả khi hàm **không giao hoán**:

```java
BiFunction<Integer, Integer, Integer> subtract =
    (a, b) -> a - b;

Function<Integer, Integer> tenMinus =
    bindFirst(subtract, 10);     // 10 - x

Function<Integer, Integer> minusTen =
    bindSecond(subtract, 10);    // x - 10

tenMinus.apply(3); // 7
minusTen.apply(3); // -7
```

Việc chuyên biệt hóa là một phần của **hợp đồng tham số**, không chỉ là mẹo cú pháp.

## 11. Cách đọc chữ ký phức tạp mà không bị rối

Những chữ ký sau đều hợp lệ về ý tưởng:

```java
Function<String, Integer> parse;
Predicate<Person> isEligible;
UnaryOperator<String> normalize;
Comparator<Product> compare;
Function<Config, Function<Order, Quote>> factory;
```

Đọc theo từng tầng:

```text
Function<Config, Function<Order, Quote>>

       Config
         │ apply
         ▼
 Function<Order, Quote>
         │ apply(Order)
         ▼
        Quote
```

Có thể tách kiểu bằng tên miền thay vì lồng generic quá sâu:

```java
@FunctionalInterface
interface OrderPricer {
    Quote quote(Order order);
}
```

Một interface có ý nghĩa nghiệp vụ giúp:

- Tên method rõ hơn `apply`.
- Có thể thêm tài liệu contract hoặc các default method hợp lý.
- Hạn chế nhầm kiểu giữa các `Function` cùng chữ ký nhưng khác ý nghĩa.
- Hữu ích ở điểm ranh giới public API lớn.

Đổi lại, nó thêm một abstraction cần duy trì. Với code cục bộ, `Function<Order,Quote>` thường đủ.

## 12. Một function factory cho predicate lọc dữ liệu

Giả sử cần lọc đơn hàng có tổng tối thiểu:

```java
static Predicate<Order> atLeast(long minimumCents) {
    if (minimumCents < 0L) {
        throw new IllegalArgumentException(
            "minimum must not be negative"
        );
    }

    return order -> subtotal(order) >= minimumCents;
}
```

`subtotal` là phép tính thuần minh họa nhận `Order`. Sau đó:

```java
Predicate<Order> largeOrder =
    atLeast(100_000L);

List<Order> selected = orders.stream()
    .filter(largeOrder)
    .toList();
```

Đọc `filter(largeOrder)` dễ hơn lặp biểu thức ngưỡng ở nhiều pipeline.

### 12.1. Kiểm tra config một lần ở factory

`atLeast(-1)` có thể bị từ chối **ngay khi xây hành vi**, trước khi xử lý đơn hàng nào. Đây là ưu thế của tách cấu hình: lỗi cấu hình được phát hiện ở ranh giới rõ.

### 12.2. Check đầu vào khi áp dụng nếu cần

Nếu `order` là null, `subtotal(order)` có thể ném `NullPointerException` theo hợp đồng. Cần quyết định: null có phải input được phép không? Nếu có, return false hay Result.Err? Không nên để những chính sách null khó đoán chỉ vì viết lambda ngắn.

## 13. Kết hợp predicate được chuyên biệt hóa

`Predicate<T>` có `and`, `or` và `negate`:

```java
Predicate<String> startsJava =
    startsWithPrefix("Java");

Predicate<String> longEnough =
    text -> text != null && text.length() >= 6;

Predicate<String> javaAndLong =
    startsJava.and(longEnough);

javaAndLong.test("Java 17"); // true
javaAndLong.test("Java");    // false
```

### 13.1. Logic theo giá trị và thứ tự thực thi

`and` và `or` có ngữ nghĩa **short-circuit**: nếu không cần vế sau để quyết định Boolean, vế sau không được gọi.

```text
p.and(q):
    p(x) == false → false, không cần q(x)
    p(x) == true  → q(x)
```

Về logic Boolean thuần, `p && q` và `q && p` có cùng giá trị. Nhưng nếu predicate có side effect, ném exception, chậm hoặc có miền input khác nhau, việc **đổi thứ tự predicate** có thể làm thay số lần gọi, thời điểm lỗi và latency.

### 13.2. Chuyên biệt hóa không cho phép bỏ qua tính thuần

```java
Predicate<Order> eligible = order -> {
    externalService.charge(order);
    return true;
};
```

Dù là `Predicate<Order>`, callback này có hiệu ứng thanh toán. Dùng nó trong `filter`, đặc biệt với `parallelStream` hoặc terminal dừng sớm, là thiết kế nguy hiểm. **Kiểu hàm không chứng minh callback thuần**.

## 14. Factory tạo `Comparator` cho tiêu chí sắp xếp

Một ví dụ được dùng thường xuyên là chuyên biệt hóa chiến lược so sánh.

```java
record Product(
    String sku,
    long priceCents,
    String name
) {}

static Comparator<Product> productOrder(
    boolean expensiveFirst
) {
    Comparator<Product> byPrice =
        Comparator.comparingLong(
            Product::priceCents
        );

    if (expensiveFirst) {
        byPrice = byPrice.reversed();
    }

    return byPrice.thenComparing(Product::sku);
}
```

Áp dụng:

```java
List<Product> sorted = products.stream()
    .sorted(productOrder(false))
    .toList();
```

### 14.1. Cẩn thận cách đảo tiêu chí và tie-breaking

Ở code trên, `reversed()` áp dụng cho **price comparator trước khi thêm tiêu chí sku**. Vì vậy:

- Giá tăng/giảm theo `expensiveFirst`.
- Khi bằng giá, SKU luôn tăng dần.

Nếu viết:

```java
return Comparator
    .comparingLong(Product::priceCents)
    .thenComparing(Product::sku)
    .reversed();
```

cả **price và SKU** cùng đảo chiều. Hai cách mang **quy tắc nghiệp vụ khác nhau**.

### 14.2. Comparator có luật riêng

Comparator cần nhất quán về quan hệ dấu, phản đối xứng theo dấu, tính bắc cầu và những điều kiện liên quan tới equality khi dùng trong collection dựa vào comparator.

Nếu `priceCents` hoặc `sku` đổi trong quá trình sort, việc so sánh có thể bất ổn. Hàm comparator nên dựa trên dữ liệu ổn định; factory chỉ giúp gói chính sách, không sửa vấn đề mutable state.

## 15. Factory chuẩn hóa dữ liệu dựa vào `Locale`

Một phép chuyên biệt hóa khác là tạo bộ chuẩn hóa theo ngôn ngữ:

```java
static UnaryOperator<String> normalizerFor(
    Locale locale
) {
    Objects.requireNonNull(locale, "locale");

    return text -> Objects
        .requireNonNull(text, "text")
        .strip()
        .toLowerCase(locale);
}
```

`Locale` trong Java là giá trị ổn định phù hợp để capture trong trường hợp này.

```java
UnaryOperator<String> normalizeRoot =
    normalizerFor(Locale.ROOT);

UnaryOperator<String> normalizeVietnamese =
    normalizerFor(Locale.forLanguageTag("vi"));

String result = normalizeRoot.apply("  JAVA  ");
// "java"
```

### 15.1. Không phải mọi phép chuẩn hóa là tương đương

Chuyển thành lowercase có thể khác nhau giữa locale. Unicode case folding, xử lý dấu, chuẩn hóa canonical và các quy tắc tìm kiếm không đồng nhất với `String.toLowerCase`.

Chọn factory theo **ngữ nghĩa dữ liệu** (ví dụ khóa định danh, hiển thị hay tìm kiếm), không chỉ vì một API tiện dùng.

## 16. Factory chuyên biệt hóa định dạng thông điệp

Giả sử hệ thống hiển thị số lượng kèm nhãn:

```java
static Function<Integer, String> labelWith(
    String unit
) {
    Objects.requireNonNull(unit, "unit");

    return amount -> amount + " " + unit;
}
```

Dùng:

```java
Function<Integer, String> kilograms =
    labelWith("kg");

Function<Integer, String> pieces =
    labelWith("items");

kilograms.apply(12); // "12 kg"
pieces.apply(3);     // "3 items"
```

Đây là ví dụ hàm trả về rất đơn giản, nhưng nó thể hiện ý tưởng: **một tham số cấu hình được “đóng vào” closure để tạo hàm nghiệp vụ có tên**.

### 16.1. Tránh lẫn dữ liệu đã format với dữ liệu định lượng

Một `Function<Long,String>` để format tiền không nên trở thành đầu vào tính toán. Hãy giữ số tiền là giá trị miền như `long cents` hoặc `BigDecimal`, chỉ format ở tầng hiển thị. Factory định dạng là một **điểm chuyển sang trình bày**, không phải nơi quyết định thuế/chiết khấu.

## 17. `compose` và `andThen`: hợp thành hàm được chuyên biệt hóa

Java `Function<T,R>` cung cấp:

```java
f.andThen(g)
```

nghĩa là **thực hiện f trước, rồi g**:

```text
f : A → B
g : B → C

f.andThen(g) : A → C
result = g(f(input))
```

Ví dụ:

```java
Function<String, String> strip =
    String::strip;

Function<String, Integer> length =
    String::length;

Function<String, Integer> lengthAfterStrip =
    strip.andThen(length);

lengthAfterStrip.apply("  Java  ");
// 4
```

Ngược lại:

```java
length.compose(strip)
```

là **chạy strip trước, rồi length**, cho cùng chuỗi tính trên kiểu phù hợp.

### 17.1. Thứ tự rất quan trọng

```java
Function<String, String> addPrefix =
    s -> "X" + s;

Function<String, String> makeUpper =
    s -> s.toUpperCase(Locale.ROOT);
```

`addPrefix.andThen(makeUpper)` cho `"XABC"` với input `"abc"`, còn `makeUpper.andThen(addPrefix)` cho `"XABC"` cũng có thể trùng trong ví dụ này; hãy dùng prefix thường để thấy khác biệt:

```java
Function<String, String> addLowerPrefix =
    s -> "x" + s;

addLowerPrefix.andThen(makeUpper).apply("abc");
// "XABC"

makeUpper.andThen(addLowerPrefix).apply("abc");
// "xABC"
```

Do đó hợp thành không giao hoán nói chung.

### 17.2. Hợp thành không tự loại tác dụng phụ

Nếu `f` ghi log hoặc đọc DB, `f.andThen(g)` vẫn có những hiệu ứng đó. Tư duy functional có ích nhất khi các hàm core có ngữ nghĩa thuần rõ ràng.

## 18. Luật hợp thành hàm: identity và associativity

Với các hàm thuần, tổng trên miền định nghĩa:

**Identity**

```text
identity.andThen(f) ≡ f
f.andThen(identity) ≡ f
```

**Associativity**

```text
(f.andThen(g)).andThen(h)
    ≡
f.andThen(g.andThen(h))
```

Đây là các luật về **giá trị trả về** dưới các tiền điều kiện thích hợp. Không được suy thành “mọi hành vi timing, logging, exception và thread đều bất biến” nếu callback có side effect hoặc dữ liệu ngoài không ổn định.

### 18.1. Vì sao những luật này hữu ích?

Ta có thể nhóm các pipeline xử lý theo giai đoạn mà không đổi kết quả:

```text
(input → normalized) → validated → displayed
```

Những nhóm:

```text
(normalize rồi validate) rồi display

normalize rồi (validate rồi display)
```

trả kết quả tương đương khi từng hàm thuần và kiểu/miền đầu vào phù hợp.

### 18.2. Không nhầm với phép toán giao hoán

Associativity đổi **dấu ngoặc**, không đổi **thứ tự** các hàm. Không được tùy tiện chuyển `validate` lên trước `normalize` nếu validate phụ thuộc dữ liệu đã chuẩn hóa.

## 19. Function factory và Stream API: tạo một lần, áp dụng nhiều phần tử

```java
Function<String, String> normalize =
    normalizerFor(Locale.ROOT);

List<String> cleaned = names.stream()
    .map(normalize)
    .toList();
```

Đây là cách dùng tự nhiên:

- Factory nhận cấu hình (Locale).
- `map` nhận một hàm đã cấu hình.
- Mỗi phần tử được chuyển thành một kết quả mới.
- Stream giữ pipeline với intermediate operation `map` cho tới khi có terminal operation.

### 19.1. Factory không làm Stream tự memoize

Nếu tạo Stream khác:

```java
List<String> a = names.stream()
    .map(normalize)
    .toList();

List<String> b = names.stream()
    .map(normalize)
    .toList();
```

các phép biến đổi được thực hiện ở hai pipeline khác nhau khi tiêu thụ. Hàm `normalize` được **tái sử dụng như một giá trị hành vi**, không có nghĩa các **kết quả per-element** được cache.

### 19.2. Không dùng lại một Stream đã tiêu thụ

```java
Stream<String> stream = names.stream()
    .map(normalize);

List<String> once = stream.toList();

// stream.count(); // Stream đã bị tiêu thụ.
```

Nếu cần một nguồn có thể duyệt lại, tạo Stream mới từ collection ổn định hoặc materialize kết quả phù hợp. Không cache một Stream đã dùng chỉ vì muốn dùng lại cùng hàm.

## 20. Function factory và Optional: trường hợp có/không có giá trị

Giả sử input là `Optional<String>`:

```java
Optional<String> raw =
    Optional.of("  JAVA  ");

UnaryOperator<String> normalize =
    normalizerFor(Locale.ROOT);

Optional<String> cleaned =
    raw.map(normalize);

// Optional["java"]
```

Khác với Stream, `Optional.map` gọi mapper **ngay tại lời gọi map** nếu Optional có giá trị; nó không tạo pipeline lazy cần terminal operation.

### 20.1. Cần phân biệt pure mapping và validation thất bại

`Optional.empty()` nghĩa là thiếu giá trị; nó không chứa thông tin vì sao input sai. Nếu muốn nhiều lỗi hoặc mã lỗi, nên dùng `Result`/`Validation` có cấu trúc, không cố dùng một `Function` trả null rồi biến mọi lỗi thành Optional.empty().

### 20.2. Chuyên biệt hóa bằng cách lift vào Optional

```java
static <A, B> Function<Optional<A>, Optional<B>>
liftOptional(Function<? super A, ? extends B> f) {
    Objects.requireNonNull(f, "f");

    return maybe -> maybe.map(f);
}
```

`liftOptional(normalize)` trả hàm nhận một `Optional<String>` và trả `Optional<String>` đã được map. Đây là một ví dụ **hàm trả về hàm**, kết nối với Functor: ta nâng một phép biến đổi giá trị thành phép biến đổi trong ngữ cảnh Optional.

## 21. Hàm trả về hàm với nhiều giai đoạn cấu hình

Có thể tạo một chuỗi factory:

```java
static Function<Locale,
                Function<String, String>>
normalizerFactory() {
    return locale -> text ->
        text.strip().toLowerCase(locale);
}
```

Sử dụng:

```java
Function<Locale, Function<String, String>> f =
    normalizerFactory();

Function<String, String> english =
    f.apply(Locale.ENGLISH);

String value = english.apply("  HELLO  ");
```

Nhưng càng nhiều `Function<..., Function<..., ...>>`, code Java càng có thể khó đọc. Không cần “curry mọi thứ” để đạt phong cách hàm.

### 21.1. Một factory có tên miền thường tốt hơn

```java
static UnaryOperator<String> forLocale(
    Locale locale
) {
    return text -> text.strip().toLowerCase(locale);
}
```

Hai cách có cùng ý tưởng chuyên biệt hóa. Chọn dạng có API rõ, ít lồng generic, dễ đọc với nhóm phát triển.

## 22. Khi nào nên trả `Predicate`, `Function` hay `Comparator`?

| Hành vi trả về | Kiểu Java thường dùng | Cách gọi |
| --- | --- | --- |
| Quy tắc đúng/sai | `Predicate<T>` | `test(T)` |
| Biến đổi kiểu T → R | `Function<T,R>` | `apply(T)` |
| Biến đổi cùng kiểu T → T | `UnaryOperator<T>` | `apply(T)` |
| Thực thi không có output | `Consumer<T>` | `accept(T)` |
| Tạo giá trị không có input khi gọi | `Supplier<R>` | `get()` |
| So sánh hai giá trị | `Comparator<T>` | `compare(T,T)` |
| Biến đổi primitive int → int | `IntUnaryOperator` | `applyAsInt(int)` |
| Kiểm tra primitive long | `LongPredicate` | `test(long)` |
| Hàm nhận hai đối số | `BiFunction<A,B,R>` | `apply(A,B)` |

Dùng interface có nghĩa gần với hợp đồng để tận dụng combinator và tránh boxing không cần thiết trên đường nóng.

### 22.1. `Consumer` có side effect không phải mặc định “không tốt”

Một factory trả Consumer có thể hợp lý ở **imperative shell**:

```java
static Consumer<Event> writerFor(
    EventRepository repo
) {
    return repo::save;
}
```

Đây là hành vi có tác dụng phụ. Điều quan trọng là **định danh và quản lý rõ ranh giới I/O**, không giả vờ rằng nó thuần vì trả về một lambda.

## 23. Những lỗi dễ gặp khi dùng method reference

Một method reference có thể ngắn:

```java
Function<String, Integer> size =
    String::length;
```

Nhưng có sự khác biệt giữa:

- `ClassName::staticMethod`: tham chiếu tới hàm static.
- `object::instanceMethod`: có **receiver object được cố định**.
- `ClassName::instanceMethod`: receiver có thể trở thành đối số của functional interface.

Ví dụ:

```java
List<String> allowed = new ArrayList<>();
Predicate<String> isAllowed = allowed::contains;
```

`isAllowed` giữ tham chiếu tới `allowed`. Nếu List mutable, hành vi đổi theo List. Method reference **không tự đảm bảo closure “đã chụp snapshot”**.

### 23.1. Capture receiver lớn

```java
final class Service {
    private final byte[] index =
        new byte[10_000_000];

    int indexSize() {
        return index.length;
    }

    Supplier<Integer> deferSize() {
        return this::indexSize;
    }
}
```

`deferSize` trả một Supplier có receiver `this`, có thể giữ sống cả object `Service` và mảng `index`. Nếu chỉ cần một snapshot của độ dài:

```java
Supplier<Integer> sizeSnapshot() {
    int size = index.length;
    return () -> size;
}
```

Nhưng điều này thay **thời điểm đọc** từ lúc gọi Supplier sang lúc tạo; nếu giá trị có thể đổi, cần xác định semantics mong muốn.

## 24. Một ví dụ ứng dụng: chính sách tính giá

Ta sẽ xây một factory:

```text
pricingFor : PricingConfig → (Order → Quote)
```

Trong đó:

- `PricingConfig` xác định tỷ lệ chiết khấu và thuế theo **basis points** (1 basis point = 0,01%).
- `Order` chứa danh sách dòng hàng bất biến.
- `Quote` chứa các bước tiền rõ ràng, đủ để test.
- Factory trả `Function<Order, Quote>`.
- Không gọi DB, đọc clock, random hay sửa Order trong core.

### 24.1. Vì sao dùng basis points?

Biểu diễn 10% thành `1000` và 8% thành `800` giúp tránh biểu diễn `double` cho tỷ lệ. Tuy nhiên phép tính `amount * bps / 10_000` vẫn cần **chính sách làm tròn** và **overflow**. Trong bài dùng **phép chia nguyên cắt phần lẻ đối với giá trị không âm** và `Math.multiplyExact` để báo overflow.

Các hệ thống tài chính thực tế có thể cần `BigDecimal`, scale, rounding mode hoặc chính sách phân bổ đồng xu; đây là bài về **hàm bậc cao**, không phải chuẩn tài chính đầy đủ.

## 25. Chương trình Java 17 hoàn chỉnh: factory trả `Function<Order,Quote>`

Đặt mã dưới đây vào **`HigherOrderPricingDemo.java`** trong một dự án Java 17 riêng để thử nghiệm.

```java
import java.util.List;
import java.util.Objects;
import java.util.ArrayList;
import java.util.function.Function;

public final class HigherOrderPricingDemo {

    private HigherOrderPricingDemo() {}

    public record Line(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "sku must not be blank"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "price must not be negative"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
        }
    }

    public record Order(List<Line> lines) {
        public Order {
            lines = List.copyOf(lines);
        }
    }

    public record PricingConfig(
        int discountBps,
        int taxBps
    ) {
        public PricingConfig {
            if (discountBps < 0 ||
                discountBps > 10_000) {
                throw new IllegalArgumentException(
                    "invalid discount"
                );
            }

            if (taxBps < 0 ||
                taxBps > 10_000) {
                throw new IllegalArgumentException(
                    "invalid tax"
                );
            }
        }
    }

    public record Quote(
        long subtotalCents,
        long discountCents,
        long netCents,
        long taxCents,
        long totalCents
    ) {}

    public static long subtotal(Order order) {
        Objects.requireNonNull(order, "order");

        long result = 0L;

        for (Line line : order.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );

            result = Math.addExact(
                result,
                lineTotal
            );
        }

        return result;
    }

    public static long fraction(
        long amountCents,
        int basisPoints
    ) {
        if (amountCents < 0L ||
            basisPoints < 0 ||
            basisPoints > 10_000) {
            throw new IllegalArgumentException(
                "invalid fraction arguments"
            );
        }

        return Math.multiplyExact(
            amountCents,
            (long) basisPoints
        ) / 10_000L;
    }

    public static Quote calculate(
        Order order,
        PricingConfig config
    ) {
        Objects.requireNonNull(config, "config");

        long subtotalCents = subtotal(order);

        long discountCents = fraction(
            subtotalCents,
            config.discountBps()
        );

        long netCents = Math.subtractExact(
            subtotalCents,
            discountCents
        );

        long taxCents = fraction(
            netCents,
            config.taxBps()
        );

        long totalCents = Math.addExact(
            netCents,
            taxCents
        );

        return new Quote(
            subtotalCents,
            discountCents,
            netCents,
            taxCents,
            totalCents
        );
    }

    public static Function<Order, Quote> pricingFor(
        PricingConfig config
    ) {
        PricingConfig snapshot =
            Objects.requireNonNull(config, "config");

        return order -> calculate(order, snapshot);
    }

    public static void main(String[] args) {
        Order order = new Order(
            List.of(
                new Line("A", 10_000L, 2),
                new Line("B", 5_000L, 1)
            )
        );

        PricingConfig config =
            new PricingConfig(1_000, 800);

        Function<Order, Quote> standard =
            pricingFor(config);

        Quote quote = standard.apply(order);

        if (quote.subtotalCents() != 25_000L ||
            quote.discountCents() != 2_500L ||
            quote.netCents() != 22_500L ||
            quote.taxCents() != 1_800L ||
            quote.totalCents() != 24_300L) {
            throw new AssertionError(
                "unexpected quote"
            );
        }

        List<Order> orders = List.of(order, order);

        List<Quote> quotes = orders.stream()
            .map(standard)
            .toList();

        System.out.println("single=" +
            quote.totalCents());

        System.out.println("count=" +
            quotes.size());
    }
}
```

Kết quả minh họa:

```text
single=24300
count=2
```

### 25.1. Các bước tính bằng tay

```text
Line A: 10.000 × 2 = 20.000 cents
Line B:  5.000 × 1 =  5.000 cents
Subtotal           = 25.000 cents

Discount 10%       =  2.500 cents
Net                = 22.500 cents
Tax 8% of net      =  1.800 cents
Total              = 24.300 cents
```

Hãy kiểm tra xem code thực thi có ra đúng số này trước khi thay đổi factory.

### 25.2. Bất biến dữ liệu làm closure dễ suy luận

`PricingConfig` là record chỉ chứa primitive, được xác thực trong constructor. `Order` có `List.copyOf` và `Line` gồm String/primitive. Vì không có tham chiếu mutable tham gia ý nghĩa của giá trị, closure có thể dùng config nhiều lần mà không lo một caller sửa policy qua alias.

### 25.3. Kiểm tra một lần hay mỗi lần?

Factory `pricingFor` từ chối `null` khi tạo hành vi. Constructor `PricingConfig` từ chối tỷ lệ ngoài miền ngay khi tạo config. Nhưng việc xác thực `Order` và tính toán vẫn diễn ra ở mỗi `apply`.

Đây là một ranh giới hữu ích:

```text
configuration errors → factory/constructor

per-order errors → apply(order)
```

### 25.4. Hàm trả về không tính trước Quote

```java
Function<Order, Quote> standard =
    pricingFor(config);
```

Câu lệnh này **không tạo Quote** và không cộng tiền của đơn nào. Lời gọi `standard.apply(order)` mới tính giá. Đó là chuyên biệt hóa hành vi, không phải eager computation toàn bộ kết quả.

## 26. Dùng hai cấu hình để tạo hai hành vi độc lập

```java
var standardConfig =
    new HigherOrderPricingDemo.PricingConfig(
        1_000, 800
    );

var loyaltyConfig =
    new HigherOrderPricingDemo.PricingConfig(
        1_500, 800
    );

Function<HigherOrderPricingDemo.Order,
         HigherOrderPricingDemo.Quote> standard =
    HigherOrderPricingDemo.pricingFor(
        standardConfig
    );

Function<HigherOrderPricingDemo.Order,
         HigherOrderPricingDemo.Quote> loyalty =
    HigherOrderPricingDemo.pricingFor(
        loyaltyConfig
    );
```

Cả hai function cùng dùng thuật toán `calculate`, chỉ khác cấu hình đã đóng vào closure.

### 26.1. Không nhất thiết tạo class con cho mỗi chính sách

Thiết kế OOP có thể dùng:

```text
StandardPricingStrategy
LoyaltyPricingStrategy
WholesalePricingStrategy
CampaignPricingStrategy
...
```

Nếu các chiến lược chỉ khác vài thông số, factory trả `Function` thường giảm số class cần quản lý. Nhưng nếu từng chiến lược có state/lifecycle/I/O riêng hoặc public contract lớn, một interface/class chuyên biệt có thể phù hợp hơn.

### 26.2. Không tạo chính sách từ dữ liệu không được tin cậy một cách im lặng

Nếu `discountBps` đến từ HTTP request của người dùng, không nên cho người dùng tự chọn mức chiết khấu bất kỳ. Factory chỉ kiểm tra **miền kỹ thuật 0..10000**, không thay thế authorization về **ai được áp dụng chính sách nào**. Chọn policy từ cấu hình/permission hợp lệ ở imperative shell rồi đưa snapshot vào core.

## 27. Hợp thành chuyên biệt hóa với bước trình bày

Giả sử UI chỉ cần tổng tiền ở dạng text:

```java
Function<HigherOrderPricingDemo.Quote, String>
    displayTotal =
    quote -> quote.totalCents() + " cents";
```

Có thể dùng `andThen`:

```java
Function<HigherOrderPricingDemo.Order, String>
    quoteLine =
    standard.andThen(displayTotal);

String displayed = quoteLine.apply(order);
```

Sơ đồ:

```text
PricingConfig
     │
     ▼
pricingFor
     │
     ▼
Order ── standard.apply ──> Quote
                                │
                                ▼
                          displayTotal
                                │
                                ▼
                              String
```

### 27.1. Ranh giới nghiệp vụ và UI

Thay `displayTotal` bằng một chức năng lưu database hoặc gửi email sẽ làm toàn bộ hàm hợp thành có effect. Được phép trong một số thiết kế, nhưng không còn **functional core** thuần; cần quản lý lỗi, retry và transaction riêng.

## 28. Một factory trả hành vi có thể được test độc lập

JUnit Jupiter 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class HigherOrderPricingDemoTest {

    private static HigherOrderPricingDemo.Order order() {
        return new HigherOrderPricingDemo.Order(
            List.of(
                new HigherOrderPricingDemo.Line(
                    "A", 10_000L, 2
                ),
                new HigherOrderPricingDemo.Line(
                    "B", 5_000L, 1
                )
            )
        );
    }

    @Test
    void policyIsAppliedToTheOrder() {
        var policy =
            new HigherOrderPricingDemo.PricingConfig(
                1_000, 800
            );

        Function<HigherOrderPricingDemo.Order,
                 HigherOrderPricingDemo.Quote> pricer =
            HigherOrderPricingDemo.pricingFor(policy);

        var quote = pricer.apply(order());

        assertEquals(25_000L, quote.subtotalCents());
        assertEquals(2_500L, quote.discountCents());
        assertEquals(22_500L, quote.netCents());
        assertEquals(1_800L, quote.taxCents());
        assertEquals(24_300L, quote.totalCents());
    }

    @Test
    void configurationIsRejectedUpFront() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new HigherOrderPricingDemo
                .PricingConfig(-1, 800)
        );

        assertThrows(
            NullPointerException.class,
            () -> HigherOrderPricingDemo
                .pricingFor(null)
        );
    }

    @Test
    void repeatedApplicationIsDeterministic() {
        var policy =
            new HigherOrderPricingDemo.PricingConfig(
                1_000, 800
            );

        var pricer =
            HigherOrderPricingDemo.pricingFor(policy);

        var order = order();

        assertEquals(
            pricer.apply(order),
            pricer.apply(order)
        );
    }
}
```

Điểm quan trọng: không cần **so sánh identity của hai lambda**. Ta kiểm tra **hợp đồng của hành vi** do factory trả về.

### 28.1. Tránh test implementation quá chặt

Không assert tên lớp lambda runtime, bytecode, số object closure được tạo hoặc `pricer1 == pricer2`. Java không bảo đảm cách biểu diễn instance lambda theo dạng public contract. Test kết quả, lỗi, thứ tự và effect theo những gì API đã cam kết.

## 29. Test chính sách khác nhau cho cùng input

```java
@Test
void twoPoliciesProduceDifferentQuotes() {
    var order = order();

    var standard = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            1_000, 800
        )
    );

    var loyalty = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            1_500, 800
        )
    );

    var first = standard.apply(order);
    var second = loyalty.apply(order);

    assertEquals(
        24_300L,
        first.totalCents()
    );

    assertEquals(
        22_950L,
        second.totalCents()
    );

    assertEquals(
        25_000L,
        first.subtotalCents()
    );

    assertEquals(
        25_000L,
        second.subtotalCents()
    );
}
```

**Cách tính độc lập:** Với chiết khấu 15%, `discount = 3.750`, `net = 21.250`, `tax = 1.700`, `total = 22.950` cents. Giá trị expected trong test được xác định từ phép tính này, không suy ra từ implementation.

### 29.1. Vì sao phải tính expected độc lập?

Một kỹ năng cốt lõi là **expected value phải được tính từ đặc tả, độc lập với implementation**. Nếu expected bị viết sai, hãy sửa test theo phép tính đã xác minh thay vì sửa thuật toán để khớp con số không có cơ sở. Test nên khóa hợp đồng nghiệp vụ, không sao chép kết quả của chính hàm đang được kiểm tra.

## 30. Test tính bất biến và tách trách nhiệm

Một thử nghiệm:

```java
@Test
void makingQuotesDoesNotModifyOrder() {
    var source = new java.util.ArrayList<>(
        List.of(
            new HigherOrderPricingDemo.Line(
                "A", 10_000L, 2
            )
        )
    );

    var order =
        new HigherOrderPricingDemo.Order(source);

    var pricer = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            1_000, 800
        )
    );

    var before = List.copyOf(order.lines());

    pricer.apply(order);
    pricer.apply(order);

    assertEquals(before, order.lines());

    source.add(
        new HigherOrderPricingDemo.Line(
            "B", 5_000L, 1
        )
    );

    assertEquals(before, order.lines());
}
```

Đây là hai hợp đồng khác nhau:

- Hàm giá không mutate Order.
- Order snapshot trong constructor không bị source mutable làm thay đổi về sau.

Giữ cả hai giúp kiểm tra **tính thuần** của behavior và **tính bất biến** của dữ liệu.

## 31. Test lỗi biên và overflow của phép tính

```java
@Test
void invalidPriceConfigurationIsRejected() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new HigherOrderPricingDemo
            .PricingConfig(10_001, 0)
    );
}

@Test
void arithmeticOverflowIsNotSilentlyWrapped() {
    var input = new HigherOrderPricingDemo.Order(
        List.of(
            new HigherOrderPricingDemo.Line(
                "A", Long.MAX_VALUE, 2
            )
        )
    );

    var pricer = HigherOrderPricingDemo.pricingFor(
        new HigherOrderPricingDemo.PricingConfig(
            0, 0
        )
    );

    assertThrows(
        ArithmeticException.class,
        () -> pricer.apply(input)
    );
}
```

Nếu domain yêu cầu tổng toán học lớn hơn `long`, phải đổi representation (ví dụ `BigInteger`) hoặc policy. Không được bỏ `Math.multiplyExact` chỉ để benchmark nhìn nhanh mà làm phép tính tiền bị wraparound.

### 31.1. Một chính sách làm tròn phải được ghi rõ

`Math.multiplyExact(amount, bps) / 10_000L` làm tròn về zero do phép chia nguyên; với dữ liệu dương là bỏ phần lẻ dưới 1 cent. Nếu ứng dụng muốn “round half up” hoặc round ở từng dòng thay vì tổng đơn hàng, đó là **một công thức khác**. Lập trình hàm không tự chọn đúng rounding policy.

## 32. Một factory trả hàm có thể thay thế nhánh điều kiện lặp đi lặp lại

Ví dụ cũ:

```java
static String normalize(
    String input,
    String region
) {
    if ("VN".equals(region)) {
        return input.strip()
            .toLowerCase(Locale.forLanguageTag("vi"));
    }

    if ("TR".equals(region)) {
        return input.strip()
            .toLowerCase(Locale.forLanguageTag("tr"));
    }

    return input.strip()
        .toLowerCase(Locale.ROOT);
}
```

Khi một request xử lý hàng nghìn input cùng region, việc chọn chiến lược một lần có thể làm code rõ hơn:

```java
static UnaryOperator<String> normalizeForRegion(
    String region
) {
    Locale locale = switch (region) {
        case "VN" -> Locale.forLanguageTag("vi");
        case "TR" -> Locale.forLanguageTag("tr");
        default -> Locale.ROOT;
    };

    return normalizerFor(locale);
}
```

Sau đó:

```java
UnaryOperator<String> normalize =
    normalizeForRegion(region);

List<String> result = values.stream()
    .map(normalize)
    .toList();
```

Việc này không bảo đảm **nhanh hơn**. JIT có thể tối ưu cả phiên bản cũ; factory cũng tạo/giữ lambda. Lợi ích chắc chắn nhất là **tách chính sách khỏi xử lý dữ liệu**, sau đó mới đo hiệu năng nếu cần.

## 33. Tránh xây factory bằng một cây `if` quá lớn

Function factory rất có ích khi mỗi nhánh thể hiện **một biến thể nhỏ của hành vi chung**. Nhưng nếu thêm hàng chục điều kiện chồng nhau:

```java
Function<Order, Quote> forCustomer(
    Customer customer,
    Campaign campaign,
    Region region,
    Channel channel,
    ...
) {
    // Nhiều nhánh liên quan nhau.
}
```

một factory có thể trở thành nơi chứa **toàn bộ nghiệp vụ**, khó kiểm thử và bảo trì.

Cải tiến thường là:

1. Chuyển các chính sách thành **immutable configuration** có tên.
2. Tách các phép biến đổi thuần thành những hàm nhỏ.
3. Chọn chính sách ở một boundary.
4. Dùng composition hoặc một **Strategy interface** có ý nghĩa miền khi biến thể phức tạp.
5. Tách I/O khỏi phần tính toán.

Không nên trừu tượng hóa chỉ để “mọi hàm đều trả hàm”. **Khả năng đọc và contract là tiêu chí thiết kế chính**.

## 34. Function factory và Strategy Pattern của OOP

Một Strategy interface:

```java
@FunctionalInterface
interface DiscountRule {
    long discount(long subtotalCents);
}
```

Factory:

```java
static DiscountRule fixedRate(int bps) {
    if (bps < 0 || bps > 10_000) {
        throw new IllegalArgumentException(
            "invalid discount"
        );
    }

    return amount ->
        Math.multiplyExact(amount, bps) / 10_000L;
}
```

Một method nhận Strategy:

```java
static long discountedTotal(
    long subtotal,
    DiscountRule rule
) {
    return Math.subtractExact(
        subtotal,
        rule.discount(subtotal)
    );
}
```

Cấu trúc này tương đương về ý tưởng với `Function<Long,Long>` nhưng tên `DiscountRule` và `discount` mô tả miền rõ hơn.

### 34.1. Khi nào dùng class riêng?

Một class có thể thích hợp nếu hành vi:

- Có nhiều method liên quan hoặc nhiều outcome.
- Cần versioning/public extension API dài hạn.
- Mang state với lifecycle riêng.
- Có dependency injection, metrics, retry hoặc transaction.
- Phải triển khai nhiều chiến lược phức tạp, không chỉ một callback.

Lambda phù hợp khi **một hành vi nhỏ** và context capture đơn giản, không cần mở rộng thành một object contract nhiều phương thức.

## 35. Chuyên biệt hóa hành vi dựa trên một môi trường (*Reader-style*)

Một cách nhìn khác:

```text
ServiceFunction : Environment → (Request → Response)
```

Ví dụ:

```java
record Environment(
    int maxLength,
    String prefix
) {
    Environment {
        if (maxLength < 0) {
            throw new IllegalArgumentException();
        }

        Objects.requireNonNull(prefix);
    }
}

static Function<String, String> transformerFor(
    Environment env
) {
    Objects.requireNonNull(env, "env");

    return text -> {
        String normalized = text.strip();

        if (normalized.length() > env.maxLength()) {
            throw new IllegalArgumentException(
                "too long"
            );
        }

        return env.prefix() + normalized;
    };
}
```

Đây là một dạng **environment-passing**: các tham số ổn định của môi trường được truyền vào factory thay vì đọc từ global singleton ở từng lời gọi.

### 35.1. Liên hệ Reader Monad

Trong một số thư viện functional, `Reader<Env,A>` mô hình hóa một phép tính phụ thuộc môi trường, và `map/flatMap` cho phép hợp thành các phép tính đọc cùng môi trường. Bài này chỉ dùng hàm Java `Env → (Input → Output)`, **không cần thư viện Monad**. Không nên gắn nhãn mọi function factory là Reader Monad theo nghĩa đầy đủ nếu chưa định nghĩa các operation và luật của abstraction đó.

## 36. Các giá trị “cố định” vẫn có thể là dữ liệu sống

```java
static Function<Order, Long> priceUsing(
    AtomicLong currentRate
) {
    return order -> Math.multiplyExact(
        subtotal(order),
        currentRate.get()
    );
}
```

Factory capture một `AtomicLong`. Đối tượng `AtomicLong` không bị gán lại, nhưng **giá trị bên trong có thể đổi**.

```text
t0: currentRate=2
    f(order) = 2 × subtotal

t1: currentRate=3
    f(order) = 3 × subtotal
```

Nếu hành vi cần đọc “giá mới nhất khi áp dụng”, đây có thể là yêu cầu. Nếu cần báo giá ổn định, đó là một thiết kế không phù hợp.

### 36.1. Snapshot giá trị khi tạo

```java
static Function<Order, Long> priceUsingSnapshot(
    AtomicLong source
) {
    long rate = source.get();

    return order -> Math.multiplyExact(
        subtotal(order),
        rate
    );
}
```

Bây giờ cùng một Order cho kết quả ổn định theo `rate` đã capture, nhưng **thời điểm đọc rate** đã đổi. Cần xác định chính sách với yêu cầu nghiệp vụ.

### 36.2. “Thread-safe” không có nghĩa “pure”

`AtomicLong` có các operation thread-safe, nhưng gọi `currentRate.get()` vẫn phụ thuộc **trạng thái có thể thay đổi**. Các bảo đảm về an toàn đồng thời khác với tính xác định theo input.

## 37. Factory trả hàm có state: ví dụ cần tránh trong functional core

Một factory trả bộ đếm:

```java
static IntSupplier newCounter() {
    AtomicInteger counter = new AtomicInteger();

    return counter::incrementAndGet;
}
```

Mỗi lần gọi `newCounter` tạo một bộ đếm mới:

```java
IntSupplier first = newCounter();
IntSupplier second = newCounter();

first.getAsInt();  // 1
first.getAsInt();  // 2
second.getAsInt(); // 1
```

Đây là **hàm bậc cao trả hàm có trạng thái**. Nó không thuần: cùng một `getAsInt()` trên cùng Supplier cho kết quả khác nhau qua thời gian.

### 37.1. Khi nào nó có thể hợp lý?

Một stateful generator cục bộ dùng trong imperative shell có thể hữu ích. Nhưng nếu đưa vào `Stream.map` và mong song song hóa, mỗi callback cập nhật counter sẽ làm kết quả phụ thuộc thứ tự thực thi; phải xác định contract và thread safety riêng.

**Bài học:** “Hàm trả về hàm” là một kỹ thuật tổ chức chương trình, **không mặc định biến mọi callback thành pure function**.

## 38. Thread safety của các hàm được trả về

Nếu factory capture **immutable configuration** và callback chỉ dùng input ổn định, cùng một Function có thể được chia sẻ đọc giữa thread mà không cần shared mutable state do chính callback tạo.

```java
Function<Order, Quote> pricer =
    pricingFor(immutableConfig);

List<Quote> quotes = orders.parallelStream()
    .map(pricer)
    .toList();
```

Trong ví dụ chương trình mục 25, tính toán không ghi trạng thái dùng chung, còn `Order`/`PricingConfig` là immutable theo cấu trúc đã thiết kế. Với miền số và nguồn hợp lệ, callback phù hợp để chạy song song **về mặt dữ liệu**.

Tuy nhiên:

- `Function` **không bảo đảm thread safety cho mọi implementation**.
- Capture một List mutable, DB connection hoặc mutable formatter có thể khiến cùng Function không an toàn.
- Source và các phần tử phải ổn định trong khi pipeline chạy.
- Một function có side effect ngoài core cần các quy tắc khác.
- Song song hóa có overhead và có thể chậm hơn khi công việc nhỏ.

### 38.1. Không suy từ “không gán lại biến” thành an toàn đồng thời

```java
final List<String> cache = new ArrayList<>();
Function<String, Boolean> check = cache::contains;
```

Tham chiếu `cache` là `final` nhưng ArrayList vẫn mutable; nếu một thread sửa cache khi thread khác gọi checker, chưa có bảo đảm từ `final` rằng truy cập là an toàn.

## 39. Closure giữ tham chiếu: một chi phí khó nhìn thấy

Xét:

```java
static Predicate<String> permittedBy(
    List<String> largeConfig
) {
    return largeConfig::contains;
}
```

Nếu Function được lưu trong một registry lâu dài, nó có thể giữ `largeConfig` và mọi object reachable từ đó. Một lambda nhỏ về cú pháp vẫn có thể giữ cả đồ thị dữ liệu lớn.

### 39.1. Thu nhỏ phần capture khi có thể

Nếu chỉ cần kiểm tra vài mã:

```java
static Predicate<String> allowedForCurrentScope(
    List<String> allCodes
) {
    Set<String> needed =
        Set.copyOf(
            allCodes.stream()
                .filter(code -> code.startsWith("PUBLIC_"))
                .toList()
        );

    return needed::contains;
}
```

Hàm trả về chỉ giữ tập snapshot đã rút gọn, không cần giữ toàn bộ danh sách lớn của caller. Nhưng nếu requirement muốn thấy **cập nhật live**, snapshot sẽ đổi semantics. Cần xác nhận ranh giới dữ liệu trước khi tối ưu memory.

### 39.2. Cẩn thận với `this::method`

Method reference có receiver capture `this` có thể giữ cả object service, cache lớn hoặc resource liên quan. Nếu chỉ cần một cấu hình nhỏ, hãy trích projection immutable cần thiết trước khi tạo lambda.

### 39.3. Một closure còn sống không tự động là memory leak

Nếu behavior đó còn cần sử dụng và dữ liệu capture vẫn là dependency hợp lệ, retention là chi phí có chủ đích. Leak xuất hiện khi owner giữ closure/dữ liệu **lâu hơn vòng đời nghiệp vụ thực sự**, không chỉ vì heap profiler thấy một lambda trỏ đến List.

## 40. Tính lười của hàm trả về không giống memoization

```java
static Supplier<Integer> delayedSum(
    List<Integer> values
) {
    return () -> values.stream()
        .mapToInt(Integer::intValue)
        .sum();
}
```

Lời gọi `delayedSum(values)` chỉ tạo Supplier, chưa tính sum. Nhưng:

```java
Supplier<Integer> deferred =
    delayedSum(values);

int a = deferred.get();
int b = deferred.get();
```

**Hai lời gọi `get` thường tính lại hai lần**. Và Supplier giữ tham chiếu tới `values`, nên cũng có thể khiến dữ liệu nguồn sống lâu hơn.

Nếu mục tiêu là **giữ một giá trị đã tính**, có thể dùng kết quả eager:

```java
int snapshotSum = values.stream()
    .mapToInt(Integer::intValue)
    .sum();

Supplier<Integer> fixed =
    () -> snapshotSum;
```

Nhưng đây là thay đổi **thời điểm tính** và **khả năng thấy cập nhật dữ liệu**. Nếu cần lazy + memoization, phải xây abstraction có cache và xác định null/exception/concurrency/invalidation riêng.

## 41. Lỗi ở factory và lỗi ở function được trả về

Hai tầng có thể thất bại ở hai thời điểm:

```java
Function<Order, Quote> pricer =
    pricingFor(config); // Có thể lỗi cấu hình.

Quote quote =
    pricer.apply(order); // Có thể lỗi dữ liệu/phép tính.
```

Trong thiết kế tốt:

- Factory kiểm tra những tham số **cố định**, ví dụ tỷ lệ âm, null, thiếu thông tin.
- Hàm được trả kiểm tra/ xử lý những đầu vào **thay đổi**, ví dụ Order null, overflow.
- Lỗi hạ tầng được xử lý ở boundary I/O, không ngụy trang thành lỗi dữ liệu trong core.

### 41.1. `Function.apply` và checked exception

`java.util.function.Function.apply` không khai báo checked exception. Nếu một operation đọc file hoặc truy vấn mạng ném `IOException`, không thể truyền trực tiếp vào Function mà không có chính sách adapter/try-catch.

Không nên âm thầm nuốt ngoại lệ rồi trả null để “vừa kiểu Function”. Nếu effect cần xử lý có cấu trúc, cân nhắc interface chuyên dụng khai báo exception, hoặc Result/Future abstraction rõ ràng.

## 42. Function factory và kiểu `Result`/`Validation`

Một factory không bắt buộc luôn trả function thẳng. Nếu **cấu hình có thể sai** và muốn mô hình lỗi bằng dữ liệu:

```text
makePolicy : RawConfig
    → Result<Function<Order, Quote>, ConfigError>
```

Khi thành công, ứng dụng nhận một **hành vi hợp lệ**. Khi cấu hình sai, ứng dụng nhận error mà chưa cần gọi hàm lên Order.

Một mô hình:

```text
RawConfig
    │ validate
    ▼
Ok(Policy)
    │ specialize
    ▼
Ok(Function<Order,Quote>)
    │ apply(order) khi cần
    ▼
Quote
```

Nếu kiểm tra nhiều field cấu hình độc lập, `Validation` kiểu Applicative có thể **tích lũy nhiều lỗi cấu hình** trước khi xây function. Nếu kiểm tra bước sau phụ thuộc giá trị bước trước, dùng nối kiểu `flatMap/andThen`.

### 42.1. Không làm rối bài toán bằng generic phức tạp khi không cần

Một API đơn giản ném `IllegalArgumentException` cho cấu hình bất hợp lệ là chấp nhận được nếu đó là hợp đồng của tầng internal. Kiểu Result có ích khi lỗi cấu hình **là một phần dòng điều khiển bình thường** và caller cần xử lý không qua exception.

## 43. Kiểm thử luật cho factory và các hàm được trả về

Có thể kiểm tra những tính chất thay vì chỉ một test happy path.

### 43.1. Cùng config và input cho cùng giá trị

Với config immutable, Order immutable và không có side effect:

```text
pricingFor(c).apply(o)
    =
pricingFor(c).apply(o)
```

Đây là quan hệ về **equality của Quote**, không yêu cầu hai function instance là cùng object.

### 43.2. Chuyên biệt hóa tương đương lời gọi tổng quát

```text
pricingFor(c).apply(o)
    =
calculate(o,c)
```

Test này bắt lỗi factory capture sai config hoặc đổi thứ tự đối số.

### 43.3. Identity cho hàm hậu xử lý

```java
Function<Quote, Quote> identity =
    Function.identity();

Quote direct = pricer.apply(order);

Quote viaIdentity =
    pricer.andThen(identity).apply(order);

assertEquals(direct, viaIdentity);
```

### 43.4. Tính độc lập giữa hai config

```text
pricingFor(c1).apply(o)
    không đổi khi tạo hoặc dùng pricingFor(c2)
```

Một factory vô tình ghi config mới nhất vào **static mutable field** có thể phá tính chất này.

### 43.5. Input không bị sửa

Chụp giá trị đầu vào trước và sau `apply`, kiểm tra không có mutation. Với value object immutable như chương trình mẫu, kiểm tra chính sách ở constructor và không lộ mutable reference.

## 44. Một anti-pattern: factory dùng biến global mutable

```java
static PricingConfig activeConfig;

static Function<Order, Quote> brokenFactory(
    PricingConfig config
) {
    activeConfig = config;

    return order -> calculate(
        order,
        activeConfig
    );
}
```

Nếu gọi:

```java
Function<Order, Quote> first =
    brokenFactory(configA);

Function<Order, Quote> second =
    brokenFactory(configB);
```

`first` có thể dùng `configB` vì nó đọc `activeConfig` mỗi lần gọi, thay vì capture `configA`. Hai function vô tình **phụ thuộc vào trạng thái dùng chung**.

### 44.1. Sửa bằng capture trực tiếp

```java
static Function<Order, Quote> correctFactory(
    PricingConfig config
) {
    PricingConfig fixed =
        Objects.requireNonNull(config);

    return order -> calculate(order, fixed);
}
```

Tất nhiên, nếu `PricingConfig` là object mutable, vẫn phải tạo immutable snapshot của các field quan trọng; chỉ capture reference không đủ.

## 45. Một anti-pattern khác: tạo hàm chuyên biệt hóa quá sớm

Giả sử chính sách được đổi theo phiên bản cấu hình tại runtime:

```java
Function<Order, Quote> pricer =
    pricingFor(currentConfig);
```

Nếu giữ `pricer` trong singleton suốt nhiều ngày, nó sẽ tiếp tục dùng **config tại thời điểm tạo** (trong mô hình immutable config). Điều này có thể đúng cho một **campaign cố định**, nhưng sai nếu yêu cầu “giá theo cấu hình mới nhất”.

Ba chính sách khả dĩ:

1. **Snapshot:** tạo function mới mỗi khi có config version mới.
2. **Live:** function đọc một provider ở mỗi `apply`, nhưng phải xử lý đồng thời và consistency.
3. **Scoped:** tạo function một lần cho một request/batch rồi bỏ, đảm bảo kết quả nhất quán trong scope.

Không có chính sách nào luôn tốt nhất. Hãy đặt tên rõ, ví dụ `pricingForSnapshot` hoặc `currentPricingService`, để người đọc không hiểu nhầm thời điểm áp dụng policy.

## 46. Khi nào function factory tạo code khó đọc hơn?

Một ví dụ lồng nhiều tầng:

```java
Function<A, Function<B, Function<C, R>>> f;
```

Nếu người dùng cuối phải gọi:

```java
f.apply(a).apply(b).apply(c);
```

trong rất nhiều chỗ mà chẳng có giai đoạn chuyên biệt hóa tái sử dụng, code Java có thể khó hiểu hơn một method:

```java
R calculate(A a, B b, C c);
```

Chỉ trừu tượng hóa khi có **lợi ích thực**:

- Một nhóm tham số được cố định và dùng lại.
- Hành vi phải truyền vào API HOF (`map`, `filter`, `sort`).
- Muốn thử nghiệm nhiều policy cùng một thuật toán.
- Muốn thay toàn bộ một chiến lược bằng injection.
- Muốn tách config validation và per-input calculation.

Đừng biến mọi method thành nested Function chỉ để mô phỏng cú pháp Haskell trong Java.

## 47. Đặt tên function factory theo ý nghĩa miền

So sánh:

```java
Function<Order, Quote> f =
    make(config);
```

với:

```java
Function<Order, Quote> seasonalPricing =
    pricingFor(seasonalConfig);
```

Phiên bản thứ hai nêu:

- **Hành vi:** Pricing.
- **Chuyên biệt hóa bởi:** Config.
- **Kết quả:** Function áp dụng cho Order.
- **Ngữ nghĩa thời gian:** Config được cố định khi tạo nếu immutable.

Tên gợi ý:

| Tình huống | Tên rõ |
| --- | --- |
| Lọc theo ngưỡng | `minimumValueAtLeast(x)` |
| Tạo phép ánh xạ theo locale | `normalizerFor(locale)` |
| Tạo comparator theo rule | `orderBy(rule)` |
| Tạo bộ báo giá | `pricingFor(config)` |
| Tạo formatter theo đơn vị | `formatAs(unit)` |
| Gắn một dependency | `handlerUsing(dependency)` |

Một factory trả Function có ý nghĩa tốt khi người đọc **hiểu được cái gì được cố định** và **cái gì tiếp tục thay đổi**.

## 48. Hiệu năng: lambda factory có miễn phí không?

Không có bảo đảm mọi lambda là một object mới hoặc không có allocation. JVM có thể:

- Dùng lại instance cho một số lambda **không capture**.
- Tạo một instance cho lambda có capture, tùy biểu diễn/runtime.
- Inline hoặc tối ưu lời gọi functional interface.
- Loại bỏ một số allocation bằng escape analysis trong trường hợp phù hợp.
- Tối ưu vòng lặp trực tiếp tốt hơn một tầng abstraction ở những workload khác.

Không được suy ra hiệu năng chỉ bằng việc “code ngắn hơn”.

### 48.1. Những chi phí cần cân nhắc

- **Creation:** số lần tạo factory/function mỗi request.
- **Capture:** dữ liệu được giữ sống bởi closure.
- **Call:** khả năng inline, boxing/unboxing.
- **Allocation:** giá trị trung gian và kết quả.
- **Consistency:** giữ config cũ trong bao lâu.
- **Concurrency:** callback có dùng shared mutable state không.

### 48.2. Cách chọn hợp lý

Nếu xử lý 1 triệu đơn theo một policy, tạo function một lần rồi dùng lại có thể giúp biểu đạt rõ và tránh dựng policy mỗi phần tử. Nhưng không nên coi đây là bằng chứng CPU sẽ giảm; so sánh bằng profiler/JMH với dữ liệu đại diện và giữ kết quả được tiêu thụ thật.

## 49. Factory trả function không đồng nghĩa song song hóa tự động

```java
Function<Order, Quote> pricer =
    pricingFor(config);
```

chỉ tạo một function. Việc:

```java
orders.parallelStream().map(pricer).toList();
```

yêu cầu những điều kiện khác:

- Callback **stateless/non-interfering**.
- Nguồn ổn định, không bị sửa trong lúc duyệt.
- Biến đổi không dựa vào thứ tự effect.
- Có kế hoạch lỗi/overflow cho mỗi phần tử.
- Dữ liệu được kết hợp/thứ tự theo hợp đồng Stream.
- Kích thước công việc đủ lớn để đáng trả overhead song song.

Nếu `pricer` ghi trạng thái global, việc capture nó một lần không tự làm thread-safe.

## 50. Tư duy thiết kế: functional core và imperative shell

Mô hình nhiều hệ thống:

```text
Imperative shell:
  nhận request, chọn người dùng, đọc policy,
  kiểm tra quyền, lấy dữ liệu nhất quán
                  │
                  ▼
          Immutable Config
                  │
                  ▼
         pricingFor(config)
                  │
                  ▼
      Function<Order, Quote>
                  │
      pure transformations over orders
                  │
                  ▼
                 Quote
                  │
                  ▼
Imperative shell:
  lưu, kiểm tra tồn kho, giao dịch, gửi event
```

Function factory rất hữu ích tại **ranh giới giữa lựa chọn chính sách và xử lý dữ liệu**. Nó giúp chia công việc:

- Shell chọn policy và cung cấp dữ liệu phù hợp.
- Core tính toán bằng các hàm thuần.
- Shell thực hiện hiệu ứng ngoài hệ thống.

Đây là một cách áp dụng FP trong Java/OOP mà không phải viết lại toàn bộ ứng dụng.

## 51. Nhiệm vụ thực hành từng bước

### Chặng A — Trả một predicate chuyên biệt

Viết `startsWithPrefix(prefix)` trả `Predicate<String>`. Tạo hai function cho `"Java"` và `"FP"`. Test trường hợp khớp, không khớp, chuỗi rỗng và null theo policy đã chọn.

**Tiêu chí đạt:** mỗi predicate giữ đúng prefix được tạo, không lệ thuộc một biến static global.

### Chặng B — Từ BiFunction sang Function

Viết `bindFirst` và `bindSecond`. Dùng phép trừ để chứng minh hai thứ khác nhau. Sau đó dùng `curry` để tạo `add.apply(10).apply(5)`.

**Tiêu chí đạt:** test ít nhất một phép toán không giao hoán, không chỉ phép cộng.

### Chặng C — Lọc và so sánh

Viết `atLeast(amount)` trả Predicate<Order> và `productOrder(expensiveFirst)` trả Comparator<Product>. Test cả hai chiều sort và tie-breaking SKU.

**Tiêu chí đạt:** thay cấu hình có thể tạo hành vi mới mà không sửa các class dữ liệu.

### Chặng D — Chính sách giá

Xây `PricingConfig`, `Order`, `Line` và `Quote` bất biến. Viết `calculate` và `pricingFor`, kiểm thử ví dụ `24_300` cents.

**Tiêu chí đạt:** không có mutable global config, không có I/O trong core.

### Chặng E — Hợp thành và kiểm thử

Kết hợp `pricingFor(config).andThen(formatter)`. Kiểm thử identity, sự độc lập giữa hai policy và lỗi cấu hình.

**Tiêu chí đạt:** các thay đổi chỉ về trình bày không làm sửa phép tính tiền bên trong.

## 52. Bài tập mở rộng

### Bài 1 — Predicate kiểm tra độ dài

Viết `lengthBetween(min,max)` trả `Predicate<String>`. Validate `min >= 0` và `max >= min` ngay khi tạo. Kiểm thử biên và null theo chính sách.

### Bài 2 — Function cộng độ lệch

Viết `plus(offset)` trả `IntUnaryOperator` dùng `Math.addExact`. Test giá trị thường và overflow.

### Bài 3 — Chọn chiến lược format

Viết `labelWith(unit)` rồi tạo `kilograms` và `pieces`. Hợp thành với một hàm kiểm tra đầu vào để từ chối số âm.

### Bài 4 — Currying

Curry một `BiFunction<String,String,String>` nối hai chuỗi theo thứ tự, tạo các hành vi thêm prefix. Giải thích vì sao partial application với đối số đầu và đối số sau cho kết quả khác nhau.

### Bài 5 — Bind second

Viết `bindSecond` tổng quát. Dùng phép chia số nguyên với mẫu số cố định và kiểm tra chia cho zero tại thời điểm tạo nếu policy muốn fail-fast.

### Bài 6 — Chính sách membership snapshot

Tạo một List allowed mutable, dựng hai checker: live (`list::contains`) và snapshot (`Set.copyOf(list)::contains`). Sửa nguồn, so hành vi. Nêu khi nào mỗi contract là đúng.

### Bài 7 — Tạo comparator theo trường

Thiết kế factory sort Product theo giá hoặc tên, có tie-break SKU. Test equal keys, ascending và descending mà không đổi ngữ nghĩa tie-break ngoài ý muốn.

### Bài 8 — Hợp thành function

Tạo `strip`, `normalizeRoot`, `length`. So `strip.andThen(normalizeRoot).andThen(length)` với một biểu thức lambda tương đương. Nêu tiền điều kiện về null.

### Bài 9 — Giai đoạn cấu hình

Chọn chính sách tại request boundary, tạo function một lần và xử lý danh sách Order. Ghi rõ trường hợp config thay đổi giữa các request.

### Bài 10 — Lỗi cấu hình

Đổi `pricingFor` thành API trả `Result<Function<Order,Quote>,ConfigError>`. Khi cấu hình sai, không trả function có thể áp dụng; khi đúng, test Quote.

### Bài 11 — Tác dụng phụ trong function

Viết một factory trả Consumer<Event> ghi vào fake repository. Chứng minh đây là higher-order function nhưng không pure. Kiểm tra số lần ghi ở boundary.

### Bài 12 — Stateful closure

Viết `newCounter()` trả IntSupplier. Tạo hai counter độc lập, kiểm tra trạng thái khác nhau. Phân biệt statefulness và thread safety.

### Bài 13 — Concurrent capture

Tạo checker capture `ArrayList` mutable và kiểm tra rủi ro khi chạy `parallelStream` trong khi List bị sửa. Thay bằng snapshot immutable và giải thích bảo đảm thay đổi.

### Bài 14 — Memory retention

Một function giữ tham chiếu tới service có cache lớn qua `this::method`. Vẽ đường GC root và đề xuất capture một value object nhỏ hơn, nêu điều kiện để giữ behavior.

### Bài 15 — Tính lười và memoization

Viết factory trả `Supplier<Long>` tính tổng danh sách. Test hai lần `get` có thể tính lại. Tạo bản eager snapshot và so thời điểm đọc dữ liệu.

### Bài 16 — Hợp đồng số học

Đưa input có giá trị lớn gây overflow vào `HigherOrderPricingDemo`. Giải thích chính sách throw thay vì wraparound và cách chuyển sang BigInteger/BigDecimal nếu cần.

### Bài 17 — Kiểm tra loyalty

Dùng config loyalty 15% giảm và 8% thuế, tính expected **22_950** cents bằng tay. Viết thêm test độc lập cho giá trị này và giải thích vì sao expected không được tính bằng chính hàm cần kiểm tra.

### Bài 18 — Abstract với Strategy

Thay `Function<Order,Quote>` bằng `OrderPricer` có method `quote`. So lợi ích và chi phí cho một public API lớn so với logic cục bộ dùng lambda.

### Bài 19 — Test luật

Viết test `pricingFor(config).apply(order) == calculate(order,config)` cho nhiều config và order, kiểm tra identity của `andThen` và no mutation.

### Bài 20 — Refactor một function factory rối

Tìm một factory có nhiều nhánh `if`. Tách validation policy, immutable config và pure transformation. Viết test để đảm bảo kết quả/exception không đổi, rồi đo hiệu năng nếu có nhu cầu.

## 53. Câu hỏi tự đánh giá

1. Hàm bậc cao có thể nhận/trả những kiểu gì?
2. Vì sao `startsWithPrefix` là HOF?
3. Kiểu toán học của `Config → (Input → Output)` là gì?
4. Khi gọi factory, đã nhất thiết thực thi hành vi trên Input chưa?
5. Closure giữ dữ liệu gì từ phạm vi ngoài?
6. Capture primitive khác capture tham chiếu object như thế nào?
7. “Effectively final” nghĩa là gì trong Java lambda?
8. Biến effectively final có làm object được capture bất biến không?
9. Vì sao một `List` mutable được capture có thể làm behavior thay đổi?
10. Khi nào cần `List.copyOf` hoặc `Set.copyOf` trước khi trả function?
11. Khi nào không nên đổi List sang Set khi snapshot?
12. Partial application khác currying ra sao?
13. `bindFirst` và `bindSecond` khác nhau thế nào?
14. Vì sao phép trừ giúp kiểm tra đúng thứ tự bind?
15. `Function<T,R>` khác `Supplier<R>` ở chỗ nào?
16. `Predicate<T>` khác `Function<T,Boolean>` về intent và combinator nào?
17. `UnaryOperator<T>` là trường hợp đặc biệt của kiểu gì?
18. `Comparator<T>` được dùng để chuyên biệt hóa điều gì?
19. Vì sao `comparator.reversed()` trước/sau `thenComparing` cho chính sách khác?
20. `f.andThen(g)` thực hiện hàm nào trước?
21. `f.compose(g)` thực hiện hàm nào trước?
22. Tính kết hợp của function composition thay đổi điều gì?
23. Function composition có giao hoán nói chung không?
24. Vì sao callback có side effect ảnh hưởng luật hợp thành?
25. Function được truyền cho `Stream.map` có được tự động memoize không?
26. `Optional.map` đánh giá callback khi nào?
27. `Stream.map` thường được đánh giá khi nào?
28. Hàm `liftOptional` trả về kiểu gì?
29. Chuyên biệt hóa theo Locale có những rủi ro ngữ nghĩa nào?
30. Vì sao config nên là immutable value?
31. Factory kiểm tra lỗi gì và `apply` kiểm tra lỗi gì trong bài giá?
32. “Basis points” là gì và cách tính tỷ lệ của ví dụ?
33. Vì sao dùng `Math.multiplyExact`?
34. Chính sách làm tròn của phép chia nguyên trong ví dụ là gì?
35. Vì sao `pricingFor(config)` không tính Quote trước?
36. Cùng config và Order, khi nào có thể kỳ vọng cùng Quote?
37. Tại sao không assert hai lambda cùng reference?
38. Hàm factory đọc static mutable config có vấn đề gì?
39. AtomicLong được capture có đảm bảo hàm thuần không?
40. Có thể trả hàm có state từ HOF không? Nó còn pure không?
41. Những điều kiện nào cần để dùng function được trả về trên parallel Stream?
42. Closure có thể gây memory retention ra sao?
43. Tính lười khác memoization thế nào?
44. Nếu config thay đổi ở runtime, chọn snapshot/live/scoped behavior khác gì?
45. Khi nào một Strategy interface rõ hơn `Function<T,R>`?
46. Vì sao function factory có thể trở nên khó đọc khi lồng nhiều Function?
47. Khi nào nên dùng primitive functional interface để tránh boxing?
48. Vì sao kiểm thử expected phải tính độc lập với implementation?
49. Vì sao một hàm nhận/trả function không tự động loại tác dụng phụ?
50. Một thay đổi “chỉ refactor” cần giữ những hợp đồng nào về giá trị, lỗi, order và side effects?

## 54. Checklist thiết kế function factory trước khi đưa vào hệ thống

| Câu hỏi | Hướng kiểm tra |
| --- | --- |
| Hàm được trả dùng để làm gì? | Tên, input, output có rõ không? |
| Tham số nào được cố định? | Config hay dữ liệu theo request? |
| Tham số cố định có bất biến không? | Defensive copy/immutable value object |
| Lỗi cấu hình phát hiện lúc nào? | Factory hoặc Result tại boundary |
| Hàm được trả có gọi I/O không? | Tách core/shell nếu có thể |
| Có giữ state mutable không? | Phân biệt thread safety và purity |
| Callback có chia sẻ giữa thread không? | Statelesness, non-interference |
| Có bắt closure giữ graph lớn không? | Retention, vòng đời cache/registry |
| Thay config mới như thế nào? | Snapshot/live/scoped, invalidation |
| Có cần memoization không? | Chính sách key, lỗi, null, concurrency |
| Có dùng Stream/Optional không? | Khác nhau về thời điểm đánh giá |
| Có đổi chính sách số học không? | Overflow, rounding, đơn vị |
| Có test nhiều policy không? | Expected độc lập, lỗi và trường hợp biên |
| Có abstraction thừa không? | So với method thường/Strategy |
| Đã đo hiệu năng chưa? | Chỉ tối ưu nếu workload cho thấy lợi ích |

## 55. Kết luận: cố định chính sách, để dữ liệu tiếp tục biến đổi

Một hàm trả về hàm cho phép biến hành vi tổng quát thành một hành vi **đã cấu hình sẵn**, mà vẫn nhận được đầu vào ở các lần áp dụng sau.

```text
Generic algorithm
     │
     ├── fixed policy/config
     │
     ▼
Function factory
     │
     ▼
Specialized function
     │
     ├── input 1 → result 1
     ├── input 2 → result 2
     └── input N → result N
```

Ghi nhớ bốn ý:

1. **Higher-order function** có thể trả một hàm; đó là cách tái sử dụng hành vi, không cần copy code cho từng chính sách.
2. **Closure** giữ tham số đã capture, nhưng không tự deep-copy hay làm mutable state thành immutable.
3. **Partial application** gắn cố định một phần đối số; **currying** chuyển cấu trúc hàm nhiều đối số thành chuỗi hàm một đối số; hai khái niệm liên quan nhưng không đồng nhất.
4. **Function factory không tự đảm bảo tính thuần, an toàn đồng thời, caching hay hiệu năng**. Những đặc tính đó đến từ model dữ liệu, hợp đồng, xử lý effect và kiểm thử.

Trong Java 17, dùng `Function`, `Predicate`, `Comparator` hoặc interface miền khi chúng giúp người đọc trả lời nhanh: **cái gì được cố định, cái gì còn thay đổi, thời điểm nào công việc thực sự chạy?** Khi câu trả lời rõ ràng, function factory trở thành công cụ thiết kế rất hiệu quả để nối lập trình hàm với cấu trúc ứng dụng OOP hiện có.
