# Hàm tạo hàm và cấu hình hành vi theo từng ngữ cảnh

Trong một hệ thống phần mềm, cùng một phép xử lý có thể cần hành vi khác nhau theo **khách hàng**, **kênh bán hàng**, **môi trường**, **đơn vị tiền tệ**, **chính sách giảm giá** hoặc **quyền truy cập**. Nếu mọi hàm đều đọc biến toàn cục như `currentTenant` hay `System.getenv(...)` rồi dùng một chuỗi `if/else` dài, kết quả khó suy luận và khó kiểm thử. Một cách khác là dùng **hàm bậc cao để tạo ra một hàm đã được cấu hình**:

```java
import java.util.function.IntUnaryOperator;

// Hàm tạo hàm: nhận cấu hình, trả về hành vi.
static IntUnaryOperator multiplyBy(int factor) {
    return value -> Math.multiplyExact(value, factor);
}

IntUnaryOperator doubleIt = multiplyBy(2);
IntUnaryOperator tripleIt = multiplyBy(3);

System.out.println(doubleIt.applyAsInt(7)); // 14
System.out.println(tripleIt.applyAsInt(7)); // 21
```

`multiplyBy` không thực hiện nhân với một dữ liệu cụ thể ngay khi được gọi. Nó **trả về một hàm**; hàm trả về ghi nhớ `factor` và chỉ thực hiện phép nhân khi caller truyền `value`. Mẫu này được gọi là **function factory** (*hàm tạo hàm*) và gắn chặt với **closure** (*bao đóng từ vựng*), **partial application** (*áp dụng một phần tham số*) và **cấu hình hành vi bằng giá trị**.

Bài thuộc chương **Hàm bậc cao** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ liên hệ function factory với hàm thuần, tính bất biến, hợp thành, side effect, Functor/Monad ở mức thích hợp và những đánh đổi khi áp dụng phong cách hàm vào thiết kế Java. Trọng tâm không phải tạo lambda ở mọi nơi, mà là **làm cấu hình của hành vi tường minh, ổn định và kiểm thử được**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **hàm bậc cao**, **hàm tạo hàm** và closure mà không nhầm chúng với lời gọi hàm thông thường.
2. Phân biệt **tạo hành vi** với **thực thi hành vi** và nhận biết side effect ở cả hai thời điểm.
3. Viết function factory trả về `Function<T,R>`, `Predicate<T>`, `UnaryOperator<T>` hoặc `Comparator<T>`.
4. Áp dụng một phần tham số và biểu diễn currying bằng `Function<A,Function<B,R>>` trong Java.
5. Chụp các giá trị cấu hình immutable bằng lambda thay vì đọc state ngoài mỗi lần xử lý.
6. Nhận biết rủi ro khi closure capture `List`, `Map`, bean mutable, clock, repository hoặc service có I/O.
7. Thiết kế các quy tắc theo tenant, môi trường và chính sách mà không gắn mọi nhánh vào một phương thức khổng lồ.
8. Hợp thành hàm đã cấu hình bằng `compose`, `andThen` và các toán tử của `Predicate`.
9. Phân biệt **snapshot configuration** với **dynamic configuration** và xác định rõ thời điểm cần refresh.
10. Sử dụng `Function` như một giá trị có thể truyền cho `Stream`/`Optional` mà không ngầm giả định callback thuần.
11. Viết Java 17+ runnable demo: nhà máy hàm định giá trên nhiều chính sách, bảo đảm số học và nguồn dữ liệu không bị sửa.
12. Viết kiểm thử JUnit 5 cho tính độc lập giữa các cấu hình, kết quả theo giá trị và hợp đồng lỗi.
13. Đánh giá khi nào function factory phù hợp hơn interface strategy, class service hay dependency injection.
14. Tránh những bẫy về allocation, lifecycle, concurrency, caching, serialization và quyền sở hữu.

## 2. Khái niệm nền: hàm bậc cao là gì?

Một **hàm bậc cao** (*higher-order function*) là hàm đáp ứng ít nhất một điều kiện:

- **Nhận hàm làm đối số**, hoặc
- **Trả hàm làm kết quả**.

Ví dụ nhận hàm:

```java
import java.util.function.IntUnaryOperator;

static int calculate(
        int input,
        IntUnaryOperator operation) {
    return operation.applyAsInt(input);
}

int result = calculate(5, n -> n * n);
System.out.println(result); // 25
```

Ví dụ trả hàm:

```java
static IntUnaryOperator addAmount(int amount) {
    return n -> Math.addExact(n, amount);
}

IntUnaryOperator addTen = addAmount(10);
System.out.println(addTen.applyAsInt(5)); // 15
```

Java không có cú pháp khai báo hàm tự do với kiểu giá trị hàm như một số ngôn ngữ chức năng, nhưng **functional interface** và lambda cho phép biểu diễn hành vi dưới dạng đối tượng có thể truyền, giữ lại và gọi sau.

### Công thức mô hình

Một hàm tạo hàm có thể biểu diễn như:

\[
factory : Config \rightarrow (Input \rightarrow Output)
\]

Thay vì:

\[
process : (Config,Input)\rightarrow Output,
\]

ta **cố định cấu hình trước**, rồi dùng hàm kết quả cho nhiều input.

Cả hai biểu diễn có thể cùng nghĩa giá trị nếu implementation thuần. Sự khác biệt chủ yếu là **thời điểm cung cấp tham số** và **cách chia sẻ, kiểm thử, tái sử dụng một hành vi đã cấu hình**.

## 3. Function factory không phải factory tạo dữ liệu thông thường

Một factory thông thường tạo **giá trị**:

```java
record Label(String text) {}

static Label labelFor(String text) {
    return new Label(text);
}
```

Một function factory tạo **hành vi**:

```java
import java.util.function.Function;

static Function<String, Label> labelPrefix(String prefix) {
    return value -> new Label(prefix + value);
}
```

Khi gọi:

```java
Function<String, Label> warning = labelPrefix("WARN: ");

Label first = warning.apply("Disk nearly full");
Label second = warning.apply("Retry failed");
```

`warning` là **hàm đã được cấu hình**. Nó có thể áp dụng cho nhiều giá trị mà không phải truyền lại `"WARN: "` ở mỗi lần.

| Thuộc tính | Factory tạo dữ liệu | Factory tạo hàm |
| --- | --- | --- |
| Trả về | Một giá trị hoặc object | Một hành vi callable |
| Ví dụ | `new Label("A")` | `Function<String,Label>` |
| Khi nào xử lý input thực? | Thường ngay khi tạo | Khi gọi hàm được trả về |
| Mục tiêu | Khởi tạo trạng thái/giá trị | Cố định policy để dùng lại |
| Cần quan tâm | Invariant của object | Capture, purity, thread/lifecycle |

Một function factory **cũng có thể có side effect** trong lúc tạo. Việc trả về `Function` không tự bảo đảm nó thuần.

## 4. Closure: hàm ghi nhớ môi trường từ vựng

```java
import java.util.function.Predicate;

static Predicate<Integer> atLeast(int minimum) {
    return value -> value >= minimum;
}

Predicate<Integer> passScore = atLeast(70);
Predicate<Integer> excellentScore = atLeast(90);

System.out.println(passScore.test(80));      // true
System.out.println(excellentScore.test(80)); // false
```

Lambda `value -> value >= minimum` sử dụng `minimum`, vốn được khai báo bên ngoài thân lambda. Giá trị được giữ trong môi trường capture của hàm trả về.

```mermaid
flowchart LR
  C["minimum = 70"] --> F["factory: atLeast(70)"]
  F --> P["Predicate<Integer> passScore"]
  P --> A["test(80)"]
  A --> R["true"]
```

Trong Java, biến local được lambda capture phải là **final hoặc effectively final**, tức là không bị gán lại sau phép gán ban đầu. `int minimum` là primitive; giá trị cấu hình được cố định cho closure.

### Mỗi lần gọi factory có thể tạo policy riêng

```java
Predicate<Integer> basic = atLeast(60);
Predicate<Integer> advanced = atLeast(85);
```

Hai predicate không cần truy cập biến global để biết ngưỡng của mình. Việc dùng nhiều cấu hình đồng thời trở nên dễ suy luận.

**Lưu ý về identity:** Java không cam kết mỗi lần tạo lambda nhất thiết tạo một object với identity mới. Đừng dùng `==` của lambda làm cơ sở logic; hãy so **hành vi** trên dữ liệu và hợp đồng đầu vào.

## 5. Hai thời điểm: cấu hình hành vi và thực thi hành vi

Với:

```java
import java.util.function.Function;

static Function<Integer, Integer> addConfigured(int offset) {
    System.out.println("Creating function");
    return value -> {
        System.out.println("Applying function");
        return Math.addExact(value, offset);
    };
}

Function<Integer, Integer> addFive = addConfigured(5);
int result = addFive.apply(10);
```

Chuỗi quan sát:

```text
Creating function
Applying function
```

- **Factory time:** gọi `addConfigured(5)`. Câu lệnh `println` đầu chạy ngay.
- **Invocation time:** gọi `addFive.apply(10)`. Câu lệnh `println` trong thân lambda chỉ chạy lúc đó.

Do có logging, cả factory và callback trong ví dụ **đều không thuần**.

### Bẫy lazy evaluation

```java
var pipeline = java.util.stream.Stream.of(1, 2, 3)
    .map(addFive);
```

Lúc xây pipeline, `map` chỉ đăng ký callback; nó thường chưa chạy trên phần tử. Khi terminal operation kích hoạt pipeline, callback mới được sử dụng, và một số terminal có thể dừng sớm hoặc tối ưu bỏ callback trong trường hợp thích hợp.

**Thiết kế đúng:** không dựa vào số lần gọi của callback trong `map`/`peek` để ghi audit hay thực hiện tác vụ bắt buộc. Cấu hình và thực thi phải có hợp đồng về tác dụng phụ riêng.

## 6. Closure capture primitive và value immutable

Một factory chỉ giữ những giá trị ổn định thường dễ coi là **tạo hành vi thuần theo giá trị**:

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.function.UnaryOperator;

static UnaryOperator<BigDecimal> addTaxRate(
        BigDecimal rate) {
    Objects.requireNonNull(rate, "rate");
    if (rate.signum() < 0) {
        throw new IllegalArgumentException("Negative rate");
    }

    return amount -> {
        Objects.requireNonNull(amount, "amount");
        return amount.multiply(
            BigDecimal.ONE.add(rate)
        );
    };
}
```

`BigDecimal` immutable. Closure giữ chính giá trị tỷ lệ; việc caller tạo biến khác hay gán lại một biến chứa `BigDecimal` không thay nội dung của `rate` đã capture.

Tuy nhiên, ứng dụng tiền thật cần quyết định **đơn vị tiền, scale, rounding mode, thuế và chính sách precision**. Ví dụ này chỉ diễn đạt phép nhân số học, không phải một bộ tính thuế sản xuất đã hoàn chỉnh.

### Bất biến là thuộc tính của dữ liệu capture

Nhận `final List<MutableRule>` không bảo đảm dữ liệu đã bất biến. Dù biến không gán lại, các rule có thể bị sửa qua alias. Phải xét **toàn bộ đồ thị dữ liệu mà callback đọc**.

## 7. Bẫy capture một List mutable

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

static Predicate<String> allowedBy(List<String> allowed) {
    return allowed::contains;
}

List<String> source =
    new ArrayList<>(List.of("A"));

Predicate<String> rule = allowedBy(source);

System.out.println(rule.test("B")); // false
source.add("B");
System.out.println(rule.test("B")); // true
```

Caller không truyền thêm đầu vào mới cho `rule.test("B")`, nhưng kết quả đổi vì closure đọc **List mutable được capture**.

### Snapshot cấu trúc trước khi tạo hàm

```java
static Predicate<String> allowedBy(List<String> allowed) {
    List<String> stable = List.copyOf(allowed);
    return stable::contains;
}
```

Với phần tử là `String` immutable, factory chụp một tập điều kiện ổn định theo giá trị. Nếu caller sửa `source` sau khi tạo, rule cũ không bị ảnh hưởng.

### Giới hạn của copy

`List.copyOf` chỉ bảo vệ cấu trúc List. Nếu phần tử là JavaBean mutable, cần ánh xạ mỗi phần tử thành value object hoặc thiết lập ownership rõ. Đồng thời, việc chụp snapshot trong khi caller/thread khác **đang sửa List** cần một ranh giới đọc nhất quán — `copyOf` không phải transaction đa luồng.

## 8. Cấu hình như record bất biến

Thay vì truyền nhiều tham số nguyên thủy, ta có thể dùng một value object có invariant:

```java
record ScoreRule(
        int minimum,
        int maximum,
        boolean inclusive) {

    ScoreRule {
        if (minimum < 0 || maximum > 100
                || minimum > maximum) {
            throw new IllegalArgumentException(
                "Invalid score range"
            );
        }
    }
}
```

Tạo rule:

```java
import java.util.function.Predicate;

static Predicate<Integer> scoresIn(ScoreRule rule) {
    java.util.Objects.requireNonNull(rule, "rule");

    if (rule.inclusive()) {
        return n -> n >= rule.minimum()
                 && n <= rule.maximum();
    }

    return n -> n > rule.minimum()
             && n < rule.maximum();
}
```

Một `ScoreRule` record chỉ chứa primitive là giá trị ổn định. Dùng record còn giúp lưu, truyền và log **thông số cấu hình** mà không phải serialize code của lambda.

### Phân biệt lưu policy với lưu function

Một `Predicate` là object có hành vi nhưng **không phải representation cấu hình thuận tiện để lưu DB, xuất JSON hoặc hiển thị cho người dùng**. Thường nên lưu `ScoreRule`, rồi tạo lại predicate ở boundary khi cần.

## 9. Predicate factory cho điều kiện kinh doanh

Một màn hình có thể yêu cầu:

- Giá từ `min` đến `max`.
- Chỉ hàng có tồn kho.
- Bắt buộc có một tập tag.

Ta có thể tạo từng predicate:

```java
record Product(
    String sku,
    long priceCents,
    int stock,
    java.util.Set<String> tags) {}

static java.util.function.Predicate<Product>
        priceBetween(long min, long max) {
    if (min < 0 || max < min) {
        throw new IllegalArgumentException("Invalid price range");
    }
    return product -> product.priceCents() >= min
                   && product.priceCents() <= max;
}

static java.util.function.Predicate<Product> inStock() {
    return product -> product.stock() > 0;
}

static java.util.function.Predicate<Product>
        hasAllTags(java.util.Set<String> required) {
    java.util.Set<String> stable =
        java.util.Set.copyOf(required);
    return product -> product.tags().containsAll(stable);
}
```

Những đoạn này là **mẫu logic**, chưa có validation và defensive copy cho `Product.tags`; trong hệ thống thật phải làm `Product` thành value model đúng contract trước khi coi toàn bộ predicate là thuần.

Ghép rule:

```java
var selectedRule = priceBetween(1000L, 5000L)
    .and(inStock())
    .and(hasAllTags(java.util.Set.of("java")));
```

Không cần phương thức `filterProducts` có nhiều tham số và một loạt nhánh lồng nhau.

## 10. Hợp thành `and`, `or` và `negate` đúng nghĩa

Với predicate đã cấu hình:

```java
import java.util.function.Predicate;

Predicate<Integer> atLeast70 = atLeast(70);
Predicate<Integer> atLeast90 = atLeast(90);
Predicate<Integer> below70 = atLeast70.negate();
```

Ta có thể tổ chức logic nhiều nhóm:

```java
Predicate<Integer> passOrSpecial =
    atLeast70.or(n -> n == 42);

Predicate<Integer> excludeSpecial =
    passOrSpecial.and(n -> n != 42);
```

### Dấu ngoặc là một phần của chính sách

Hai logic khác nhau:

\[
a\land(b\lor c)
\]

và:

\[
(a\land b)\lor c.
\]

Nếu muốn mọi ứng viên đều có quyền truy cập `a` và đồng thời đạt `b` hoặc `c`, phải viết:

```java
Predicate<Candidate> authorized =
    Candidate::authorized;

Predicate<Candidate> eligible =
    Candidate::eligible;

Predicate<Candidate> exceptional =
    Candidate::exceptional;

Predicate<Candidate> rule =
    authorized.and(eligible.or(exceptional));
```

`Candidate` ở đây là kiểu minh họa có các accessor tương ứng, không phải class Java SE.

### Short-circuit

`and` không gọi predicate sau nếu predicate trước trả `false`; `or` không gọi nhánh sau khi nhánh trước đã trả `true`. Đừng giấu side effect như đếm, logging hay nạp DB trong các predicate và kỳ vọng nó chạy mỗi lần.

## 11. `Function<T,R>` factory: cấu hình phép biến đổi

Predicate chỉ trả boolean; function factory còn có thể tạo phép biến đổi giá trị:

```java
import java.util.Locale;
import java.util.function.UnaryOperator;

static UnaryOperator<String> normalizeWith(
        Locale locale) {
    java.util.Objects.requireNonNull(locale, "locale");

    return input -> input
        .strip()
        .toLowerCase(locale);
}

UnaryOperator<String> stableKey =
    normalizeWith(Locale.ROOT);

System.out.println(stableKey.apply("  JAVA  ")); // java
```

`Locale` là object theo hợp đồng giá trị ổn định; dùng `Locale.ROOT` biểu đạt chính sách chuẩn hóa key không phụ thuộc locale mặc định của môi trường.

**Cần phân biệt:** chuẩn hóa tag/key kỹ thuật khác so với sắp tên người theo ngôn ngữ cụ thể. `toLowerCase(Locale.ROOT)` không tự giải quyết mọi quy tắc Unicode/collation.

### Khi nào nên tạo function?

- Một cấu hình được dùng trên nhiều dữ liệu.
- Muốn thay thế chính sách trong test.
- Muốn tránh truyền đi truyền lại 3–5 tham số không đổi.
- Muốn cấp cho layer dưới một phép biến đổi **có phạm vi quyền hạn hẹp hơn** thay vì cả service object.

## 12. Comparator factory: cấu hình thứ tự sắp xếp

Một function factory có thể trả một `Comparator`:

```java
import java.util.Comparator;

record Student(
    long id,
    String name,
    int score,
    int yearsExperience) {}

enum SortMode {
    SCORE_DESC,
    EXPERIENCE_DESC,
    NAME_ASC
}

static Comparator<Student> studentOrderFor(SortMode mode) {
    return switch (mode) {
        case SCORE_DESC ->
            Comparator.comparingInt(Student::score)
                .reversed()
                .thenComparingLong(Student::id);

        case EXPERIENCE_DESC ->
            Comparator.comparingInt(
                Student::yearsExperience
            ).reversed()
             .thenComparingLong(Student::id);

        case NAME_ASC ->
            Comparator.comparing(
                Student::name,
                String.CASE_INSENSITIVE_ORDER
            ).thenComparingLong(Student::id);
    };
}
```

`SortMode` là **dữ liệu policy**; `Comparator` là **hành vi đã được tạo từ policy**.

### Phạm vi `reversed()`

`reversed` đảo **toàn bộ comparator tính đến nơi gọi**, không chỉ một khóa tùy ý. Muốn điểm giảm và kinh nghiệm giảm, hãy đảo riêng comparator của từng khóa trước khi ghép:

```java
Comparator<Student> bothDescending =
    Comparator.comparingInt(Student::score)
        .reversed()
        .thenComparing(
            Comparator.comparingInt(
                Student::yearsExperience
            ).reversed()
        )
        .thenComparingLong(Student::id);
```

Comparator cần nhất quán, có tính bắc cầu và không đọc trạng thái biến động làm thay đổi thứ tự giữa các lần so sánh. Tạo comparator từ immutable configuration giúp giữ luật này, **nhưng không tự bảo đảm** dữ liệu `Student` cũng immutable nếu implementation có field mutable.

## 13. `UnaryOperator<T>` và `BinaryOperator<T>`

Hai functional interface này đặc biệt thuận tiện khi kiểu đầu vào và đầu ra cùng loại:

- `UnaryOperator<T>`: \(T \rightarrow T\).
- `BinaryOperator<T>`: \((T,T)\rightarrow T\).

Ví dụ factory tạo phép dịch số:

```java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator translateBy(int delta) {
    return x -> Math.addExact(x, delta);
}
```

Hoặc factory tạo phép gộp có ngưỡng bão hòa:

```java
import java.util.function.BinaryOperator;

static BinaryOperator<Long> cappedSum(long cap) {
    if (cap < 0) {
        throw new IllegalArgumentException("Negative cap");
    }

    return (a, b) -> {
        if (a < 0 || b < 0) {
            throw new IllegalArgumentException("Negative input");
        }
        long sum = Math.addExact(a, b);
        return Math.min(sum, cap);
    };
}
```

**Giới hạn cần hiểu:** phép `cappedSum` không được dùng tùy tiện với giá trị vượt miền hay reduction có identity không phù hợp. Nếu muốn dùng làm phép gộp song song, cần kiểm tra tính kết hợp, phần tử đơn vị, overflow và yêu cầu accumulator theo đúng miền giá trị.

### Primitive specialized interfaces

Trong Java, `IntUnaryOperator`, `LongUnaryOperator` và `DoubleUnaryOperator` có thể giúp tránh boxing so với `Function<Integer,Integer>` khi biến đổi primitive nhiều lần.

## 14. Partial application: cố định trước một số tham số

Một hàm có hai tham số:

```java
static long discountedPrice(
        long originalPriceCents,
        int discountPercent) {
    if (originalPriceCents < 0
            || discountPercent < 0
            || discountPercent > 100) {
        throw new IllegalArgumentException("Invalid input");
    }

    long discount = Math.multiplyExact(
        originalPriceCents,
        discountPercent
    ) / 100L;

    return Math.subtractExact(
        originalPriceCents,
        discount
    );
}
```

Muốn dùng một mức giảm cố định nhiều lần, ta tạo:

```java
import java.util.function.LongUnaryOperator;

static LongUnaryOperator discountBy(int percent) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid percent");
    }

    return price -> discountedPrice(price, percent);
}

LongUnaryOperator memberDiscount = discountBy(10);
```

**Partial application** nghĩa là cung cấp trước một phần tham số, nhận về hàm còn chờ phần tham số còn lại.

### Khác gì closure?

Closure là cơ chế **giữ môi trường từ vựng**. Partial application là **cách dùng** cơ chế ấy để cố định một số đối số. Không phải mọi closure đều là partial application theo nghĩa nghiêm ngặt; một closure có thể kết hợp nhiều giá trị cấu hình để tạo logic mới.

### Cẩn thận overflow

Công thức phần trăm với `Math.multiplyExact` sẽ từ chối khi tích trung gian tràn `long` dù kết quả sau chia có thể còn nằm trong miền. Nếu cần hỗ trợ mọi giá trị `long` không âm, có thể tính trung gian bằng `BigInteger` hoặc kiểu tiền tệ thích hợp. Chương trình cuối bài sẽ minh họa cách này.

## 15. Currying: biểu diễn hàm nhiều tham số thành các hàm một tham số

Về mặt kiểu:

\[
f : (A,B)\rightarrow C
\]

có thể biểu diễn dạng curried:

\[
curry(f):A\rightarrow(B\rightarrow C).
\]

Trong Java:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> add =
    Math::addExact;

Function<Integer, Function<Integer, Integer>> curriedAdd =
    a -> b -> Math.addExact(a, b);

int direct = add.apply(2, 3);
int curried = curriedAdd.apply(2).apply(3);

System.out.println(direct);  // 5
System.out.println(curried); // 5
```

Hàm `curriedAdd.apply(2)` trả một hàm mới chờ tham số `b`. Đây là một **hàm tạo hàm**.

### Khi nào currying hữu ích?

- Thứ tự cung cấp tham số tách tự nhiên theo ngữ cảnh.
- Muốn hợp thành các hàm một tham số.
- Muốn trả một bước cấu hình ban đầu.
- Muốn xây DSL rule bằng những giá trị hàm.

### Khi nào không nên ép currying?

Trong Java, `Function<A,Function<B,R>>` có thể khó đọc hơn một method có 2–3 tham số rõ tên. Nó cũng có thể tạo nhiều object hàm trung gian. Hãy chọn cách viết diễn đạt **hợp đồng nghiệp vụ** tốt nhất, không chọn currying chỉ vì tên gọi “functional”.

## 16. BiFunction và partial application có tên

Thay vì tự dùng lambda hai tầng ở mọi nơi, có thể viết helper:

```java
import java.util.function.BiFunction;
import java.util.function.Function;

static <A, B, R> Function<B, R> bindFirst(
        BiFunction<A, B, R> function,
        A fixed) {
    java.util.Objects.requireNonNull(function);

    return value -> function.apply(fixed, value);
}

BiFunction<String, String, String> join =
    (prefix, text) -> prefix + text;

Function<String, String> errorTag =
    bindFirst(join, "ERROR: ");

System.out.println(errorTag.apply("Timeout"));
// ERROR: Timeout
```

Helper này giúp nhìn rõ **đối số nào được cố định**. Nhưng nó không tự tạo an toàn về null, deep immutability hay thread safety của `fixed`.

### Cố định tham số thứ hai

```java
static <A, B, R> Function<A, R> bindSecond(
        BiFunction<A, B, R> function,
        B fixed) {
    java.util.Objects.requireNonNull(function);

    return value -> function.apply(value, fixed);
}
```

Lưu ý thứ tự tham số khi so sánh `bindFirst` và `bindSecond`: chúng tương đương về hình thức nhưng giữ các vị trí khác nhau của `BiFunction`. Với nghiệp vụ nhiều tham số cùng kiểu, tên tham số và unit tests rất quan trọng để tránh đảo nhầm nghĩa.

## 17. Compose và andThen: cấu hình từng bước

Với:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C,
\]

ta có thể hợp thành \(g \circ f\):

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::strip;
Function<String, String> upper =
    s -> s.toUpperCase(Locale.ROOT);

Function<String, String> pipeline =
    trim.andThen(upper);

System.out.println(pipeline.apply("  java  ")); // JAVA
```

`f.andThen(g)` nghĩa là chạy `f` trước, rồi `g`. Ngược lại, `g.compose(f)` cũng là `g(f(x))`.

### Hợp thành sau khi tạo hàm theo cấu hình

```java
Function<String, String> normalized =
    normalizeWith(Locale.ROOT);

Function<String, Integer> lengthAfterNormalize =
    normalized.andThen(String::length);

System.out.println(
    lengthAfterNormalize.apply("  JAVA  ")
); // 4
```

Vì các bước nhận và trả `String` bất biến, việc hợp thành tương đối dễ kiểm thử. Tuy nhiên, một hàm dùng logging, network hoặc mutable state ở giữa vẫn có side effect; `andThen` không chuyển nó thành pure function.

### Luật identity và associativity

Với các hàm thuần và miền hợp lệ, phép hợp thành có identity và tính kết hợp về kết quả:

\[
id\circ f=f=f\circ id
\]

\[
h\circ(g\circ f)=(h\circ g)\circ f.
\]

Với callback có side effect, thay đổi thứ tự/số lần đánh giá có thể thay nghĩa quan sát được. Luật giá trị không phải giấy phép tùy tiện dời I/O sang bước khác.

## 18. Cấu hình theo tenant bằng dữ liệu, không phải state global

Một ứng dụng nhiều tenant có thể áp dụng policy khác nhau. Thiết kế nguy hiểm là callback đọc biến static có thể đổi:

```java
// Anti-pattern: không dùng global mutable tenant policy.
static int currentDiscountPercent = 0;

static long discount(long price) {
    return price * (100 - currentDiscountPercent) / 100;
}
```

Nếu request A và B chạy đồng thời cho hai tenant khác nhau, trạng thái global có thể bị thay đổi giữa lúc xử lý.

Thay bằng:

```java
record TenantPolicy(
    String tenantId,
    int discountPercent) {

    TenantPolicy {
        if (tenantId == null || tenantId.isBlank()
                || discountPercent < 0
                || discountPercent > 100) {
            throw new IllegalArgumentException("Invalid tenant policy");
        }
    }
}

static java.util.function.LongUnaryOperator forTenant(
        TenantPolicy policy) {
    java.util.Objects.requireNonNull(policy, "policy");

    return price -> discountedPrice(
        price, policy.discountPercent()
    );
}
```

Mỗi caller dùng `forTenant(policyA)` hoặc `forTenant(policyB)` để nhận hành vi theo ngữ cảnh. Các request không cần sửa một biến `currentDiscountPercent` chung.

### Đọc policy nằm ở đâu?

Nếu policy được tải từ database hoặc config service, **bước tải đó có I/O**. Function factory chỉ thuần theo giá trị khi nhận một `TenantPolicy` đã xác định; tầng application service nên load/validate/capture policy ở boundary.

## 19. Snapshot configuration và dynamic configuration là hai hợp đồng khác nhau

Function factory tạo rule từ một policy immutable thường có nghĩa **chính sách được cố định tại thời điểm tạo hàm**:

```java
record RetryPolicy(int maxAttempts) {
    RetryPolicy {
        if (maxAttempts <= 0) {
            throw new IllegalArgumentException("Invalid attempts");
        }
    }
}

static java.util.function.IntPredicate withinAttempts(
        RetryPolicy policy) {
    return attempt -> attempt >= 1
                   && attempt <= policy.maxAttempts();
}
```

Nếu lần đầu tạo `withinAttempts(new RetryPolicy(3))`, rule ấy giữ ngưỡng 3. Khi người quản trị đổi cấu hình thành 5, **rule cũ không tự đổi**.

### Hai chiến lược có chủ ý

| Cách | Ý nghĩa | Ưu điểm | Điều phải xử lý |
| --- | --- | --- | --- |
| **Snapshot policy** | Hàm giữ policy tại lúc tạo | Tái lập, dễ test, không đổi giữa request | Refresh/tạo lại khi config mới |
| **Dynamic policy** | Hàm đọc policy hiện hành khi thực thi | Có thể phản ánh cập nhật nhanh | Race, consistency, latency, I/O |
| **Request-scoped snapshot** | Mỗi request đọc policy rồi tạo rule riêng | Nhất quán trong một request | Chi phí load/validation |
| **Versioned policy** | Function đi kèm version | Có thể audit/reconcile | Quản lý cache và vòng đời version |

Thiết kế tốt không khẳng định snapshot luôn tốt hơn; nó xác định rõ **lúc nào thay đổi config được phép có hiệu lực** và làm sao caller kiểm tra version.

### Một yêu cầu nghiệp vụ minh họa

Giá phải được quyết định bằng **một policy nhất quán cho toàn bộ đơn hàng**. Đọc policy tại mỗi dòng hàng có thể tạo kết quả pha trộn giữa hai phiên bản. Khi đó, lấy một snapshot trước rồi truyền cùng rule cho toàn bộ phép tính là lựa chọn dễ kiểm soát hơn.

## 20. Đừng capture một capability rồi gọi nó là hàm thuần

Một factory có thể trả về hàm gọi repository:

```java
interface PriceGateway {
    long currentPriceCents(String sku);
}

static java.util.function.ToLongFunction<String>
        livePriceWith(PriceGateway gateway) {
    return gateway::currentPriceCents;
}
```

`PriceGateway` là port minh họa, có thể gọi DB, network hoặc đọc cache mutable. Function được trả về **không thuần** chỉ vì `gateway` được truyền vào thay vì lấy từ biến global.

Cần phân biệt:

1. **Dependency rõ:** có port trong chữ ký nên dễ nhìn nguồn hiệu ứng hơn.
2. **Purity:** kết quả không phụ thuộc state ẩn và callback không có side effect.

Dependency injection cải thiện (1), không tự chứng minh (2).

### Tách capability khỏi pure core

```text
Application shell:
   [R] gateway.loadPrices(skus)
           |
           v
   [V] PriceSnapshot(version, prices)
           |
           v
Pure core:
   quoteWith(policy).apply(cartWithPrices)
           |
           v
   [V] Quote
           |
           v
Application shell:
   [W] Save / send / audit
```

Với dữ liệu giá bất biến và policy snapshot đã được kiểm tra, pure core có thể tính một kết quả xác định. Khi giá có thể thay đổi ở DB, phần ghi vẫn cần version/transaction phù hợp.

## 21. Factory đọc clock và factory nhận thời điểm là hai thiết kế khác nhau

Thiết kế đọc thời gian ở factory:

```java
import java.time.Instant;
import java.util.function.Predicate;

static Predicate<Instant> expiredRelativeToCreation() {
    Instant capturedNow = Instant.now(); // Đọc môi trường.
    return deadline -> capturedNow.isAfter(deadline);
}
```

Hàm trả về có thể ổn định theo thời điểm đã capture, nhưng **factory không thuần** vì đọc clock.

Thiết kế nhận thời điểm như giá trị:

```java
static Predicate<Instant> expiredAt(Instant now) {
    java.util.Objects.requireNonNull(now, "now");
    return deadline -> now.isAfter(deadline);
}

Instant now = Instant.parse("2026-12-07T00:00:00Z");
Predicate<Instant> expired = expiredAt(now);
```

`expiredAt` tạo hành vi dựa vào `Instant` immutable. Caller chọn thời điểm chụp, có thể test mà không phụ thuộc đồng hồ hệ thống.

### Quy tắc thời gian có ý nghĩa khác nhau

- **Expired at request start:** lấy `now` một lần khi nhận request.
- **Expired at every check:** cần lấy đồng hồ tại mỗi lần kiểm tra.
- **Expired at commit:** phải đối chiếu với thời gian/điều kiện ở ranh giới ghi.

Không thay một yêu cầu “kiểm tra thời gian thực” bằng snapshot cố định mà không xem nghiệp vụ. Mục tiêu là **làm dependency thời gian tường minh**, không phải xóa mọi thao tác đọc thời gian.

## 22. Randomness: seed, generator và giá trị đầu vào

Tương tự clock, một factory có thể capture `Random` mutable:

```java
import java.util.Random;
import java.util.function.IntSupplier;

static IntSupplier randomInRange(Random rng, int bound) {
    if (bound <= 0) {
        throw new IllegalArgumentException("Invalid bound");
    }
    return () -> rng.nextInt(bound);
}
```

`IntSupplier` được trả về có stateful behavior: mỗi lần `getAsInt` làm generator tiến trạng thái. Dù `rng` được cấp một seed cố định, cùng lời gọi không đối số có thể cho kết quả khác nhau theo lượt.

### Cách giữ pure core theo giá trị

```java
static String formatCode(int randomValue) {
    if (randomValue < 0 || randomValue > 9999) {
        throw new IllegalArgumentException("Out of range");
    }
    return "C-" + randomValue;
}
```

Tầng shell tạo số ngẫu nhiên rồi gọi `formatCode(randomValue)`. Nếu cần tái lập sinh số ngẫu nhiên, có thể mô hình hóa **trạng thái PRNG được truyền tường minh** và nhận cả state mới trong kết quả, nhưng đó là một mô hình nâng cao; việc chỉ tiêm một object `Random` mutable không đủ để gọi callback là pure.

## 23. Reader-style: cấu hình được truyền thay vì giữ global state

Trong lập trình hàm, **Reader** thường mô tả một phép tính nhận **môi trường**:

\[
Reader<Env,A> \sim Env \rightarrow A.
\]

Trong Java, có thể biểu diễn đơn giản bằng `Function<Env,A>`:

```java
import java.util.function.Function;

record AppEnvironment(
    String region,
    int minimumScore) {}

Function<AppEnvironment, Boolean> ruleForScore75 =
    env -> 75 >= env.minimumScore();

boolean result = ruleForScore75.apply(
    new AppEnvironment("VN", 70)
);
```

Ở đây môi trường chỉ chứa **giá trị ổn định**, nên callback có thể thuần. Nếu môi trường chứa repository, clock hoặc logger, `Function<Env,A>` chỉ là wrapper của capability, **không tự loại bỏ tác dụng phụ**.

### Factory và Reader là hai chiều của cùng ý tưởng

Function factory:

```java
Function<Integer, Boolean> configured =
    threshold -> threshold >= 70;
```

Factory nhận `Env` trước có thể trả hàm xử lý:

\[
Env \rightarrow (Input\rightarrow Output).
\]

Reader giữ `Env` là đối số cho đến khi chạy:

\[
Input \rightarrow (Env\rightarrow Output)
\]

hoặc một dạng tổ chức thích hợp khác. Cả hai làm ngữ cảnh hiển lộ, nhưng khác **thời điểm cấp Env**. Reader/Monad không tự đảm bảo các function bên trong thuần; điều đó vẫn phụ thuộc môi trường và callback.

## 24. Function factory và strategy pattern

Với OOP, ta có thể biểu diễn policy qua một interface:

```java
interface DiscountStrategy {
    long apply(long originalCents);
}

final class FixedPercentStrategy
        implements DiscountStrategy {
    private final int percent;

    FixedPercentStrategy(int percent) {
        this.percent = percent;
    }

    @Override
    public long apply(long price) {
        return discountedPrice(price, percent);
    }
}
```

Với functional interface:

```java
java.util.function.LongUnaryOperator tenPercent =
    discountBy(10);
```

Cả hai đều có thể biểu diễn **Strategy**. Sự khác biệt:

| Yếu tố | Class/interface strategy | Function factory |
| --- | --- | --- |
| Biểu diễn | Kiểu riêng có tên | Functional interface và closure |
| Nhiều phương thức | Thuận tiện | Thường cần thêm wrapper/record |
| Hợp thành hàm | Có thể làm thủ công | `compose`/`andThen` thuận tiện |
| Khả năng quan sát metadata | Có thể qua field/method | Lambda không tự mô tả cấu hình |
| Framework DI | Dễ cấu hình bằng bean | Cũng có thể inject functional interface |
| Debugging | Class có tên, breakpoint rõ | Lambda có thể khó truy nguồn hơn |
| Thread safety | Phụ thuộc state implementation | Phụ thuộc dữ liệu capture và callback |

Không có quy tắc “lambda tốt hơn class” trong mọi trường hợp. Nếu chiến lược có nhiều trạng thái, lifecycle, logging và nhiều operation liên quan, class rõ trách nhiệm có thể dễ bảo trì hơn. Nếu hành vi nhỏ, thuần, nhận một giá trị và trả một giá trị, function factory thường ngắn gọn.

## 25. Function factory và dependency injection bổ sung nhau

Một cách triển khai tốt là tầng cấu hình ứng dụng tạo các hàm rồi đưa cho service:

```java
import java.util.function.Function;

final class OrderPresenter {
    private final Function<String, String> normalizeName;

    OrderPresenter(Function<String, String> normalizeName) {
        this.normalizeName = normalizeName;
    }

    String display(String raw) {
        return normalizeName.apply(raw);
    }
}
```

Tầng wiring:

```java
OrderPresenter presenter =
    new OrderPresenter(normalizeWith(
        java.util.Locale.ROOT
    ));
```

`OrderPresenter` không cần biết cụ thể hàm có dùng `Locale.ROOT` hay locale khác. Khi unit test, có thể truyền `String::strip` hoặc một rule xác định.

### Hợp đồng của injection vẫn quan trọng

Nếu inject `input -> repository.lookup(input)`, method `display` có I/O mặc dù nhận `Function`. Cần đặt tên và hợp đồng rõ, chẳng hạn một port `NameLookup` nếu nó thực sự truy cập mạng.

**Function-as-dependency** phù hợp khi behavior là một phép biến đổi nhỏ. Đừng dùng `Function<Object,Object>` để che mọi kiểu và hợp đồng hạ tầng.

## 26. Error handling: kiểm tra cấu hình lúc tạo, dữ liệu lúc gọi

Xét một factory tính giảm giá:

```java
static java.util.function.LongUnaryOperator validDiscount(
        int percent) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException(
            "Discount percent must be 0..100"
        );
    }

    return price -> {
        if (price < 0) {
            throw new IllegalArgumentException(
                "Negative price"
            );
        }
        return discountedPrice(price, percent);
    };
}
```

Hai tầng lỗi khác nhau:

- **Factory error:** policy không hợp lệ, ví dụ `percent=150`. Phát hiện một lần tại biên tạo rule.
- **Invocation error:** input cụ thể không hợp lệ, ví dụ `price=-1`. Phát hiện khi xử lý dữ liệu.
- **Infrastructure error:** nếu callback gọi DB/HTTP, nó có thể gặp timeout, authentication failure... Đây là loại lỗi khác, không nên nhập với validation error.

### Khi lỗi là dữ liệu thay vì exception

Nếu yêu cầu người dùng nhập cấu hình không hợp lệ thường xuyên, có thể dùng `Result/Either` hoặc `sealed interface` để biểu diễn thành công/thất bại bằng giá trị thay vì exception.

```java
sealed interface RuleBuildResult {
    record Ready(java.util.function.IntPredicate rule)
        implements RuleBuildResult {}

    record Invalid(String reason)
        implements RuleBuildResult {}
}
```

Đây là một ví dụ về **kiểu kết quả** trong Java 17. Một rule chứa function phù hợp để dùng **trong runtime**, nhưng nếu cần serialize policy, nên lưu dữ liệu cấu hình đã xác thực thay vì cố serialize lambda.

## 27. Cấu hình động và AtomicReference

Trong ứng dụng dài hạn, một chính sách có thể được thay khi hệ thống đang chạy. Một cách là giữ **immutable policy snapshot** trong `AtomicReference`:

```java
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.LongUnaryOperator;

AtomicReference<TenantPolicy> current =
    new AtomicReference<>(
        new TenantPolicy("A", 10)
    );

long first = forTenant(current.get()).applyAsLong(1000L);
// 900

current.set(new TenantPolicy("A", 20));

long second = forTenant(current.get()).applyAsLong(1000L);
// 800
```

Mỗi lần `current.get()` trả một policy reference theo cơ chế bộ nhớ của `AtomicReference`. Tạo function từ **một snapshot** giúp tính toán của lượt đó dùng cùng rule.

### Cẩn thận với cập nhật nhiều cấu hình liên quan

Nếu cần policy, exchange rate và threshold nhất quán với nhau, việc lưu ba `AtomicReference` độc lập có thể khiến một request đọc **ba version khác nhau**. Cân nhắc gộp chúng vào **một record snapshot** được công bố nguyên tử theo reference, hoặc sử dụng cơ chế consistency phù hợp của nơi lưu trữ.

### Có nên cache function?

Có thể giữ cache từ policy version tới function đã cấu hình để tránh tạo lại mỗi request. Nhưng phải xác định:

- Key có chứa mọi thông số ảnh hưởng hành vi không?
- Khi policy đổi, cache có được invalidated không?
- Giá trị function có giữ reference tới object lớn/connection/tenant context không?
- Cache có giới hạn kích thước và được bảo vệ khi truy cập đa luồng không?

Không tối ưu cache theo suy đoán; nhiều lambda/closure nhỏ rẻ hơn phần lớn I/O. Đo workload trước.

## 28. Function factory và concurrency

Một closure chỉ capture primitive/String/record bất biến và không dùng shared mutable state **thường dễ chia sẻ giữa nhiều thread**:

```java
java.util.function.IntPredicate pass = atLeast(80);

// Có thể gọi test đồng thời với các int khác nhau
// mà không cạnh tranh một counter mutable trong pass.
```

Ngược lại, một factory trả callback có counter nội bộ:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntUnaryOperator;

static IntUnaryOperator numbered() {
    AtomicInteger counter = new AtomicInteger();

    return n -> n + counter.incrementAndGet();
}
```

Mỗi lời gọi phụ thuộc lần gọi trước. `AtomicInteger` làm phép tăng thread-safe theo API, nhưng callback **không thuần**, không có kết quả cố định chỉ từ `n`.

### Một factory có thể tạo nhiều state riêng nhưng vẫn stateful

```java
IntUnaryOperator a = numbered();
IntUnaryOperator b = numbered();
```

`a` và `b` có bộ đếm riêng, nhưng từng hàm vẫn phụ thuộc trạng thái nội bộ. Không suy từ “factory tạo riêng cho mỗi request” rằng callback không có hiệu ứng.

### Safe publication

Khi chia sẻ function/closure cho thread khác, vẫn cần công bố reference và toàn bộ dữ liệu capture theo cơ chế memory model phù hợp. Closure capture dữ liệu immutable làm giảm rủi ro race trên giá trị, nhưng không thay mọi quy tắc happens-before hoặc bảo vệ những capability mutable được capture.

## 29. Function factory trong Stream và Optional

Một function đã được cấu hình thường được dùng trong pipeline:

```java
import java.util.List;
import java.util.Locale;
import java.util.function.UnaryOperator;

UnaryOperator<String> normalize =
    normalizeWith(Locale.ROOT);

List<String> normalized = List.of(
        "  Java  ", " KOTLIN", "Scala "
    ).stream()
    .map(normalize)
    .toList();

System.out.println(normalized);
// [java, kotlin, scala]
```

Nhờ các phần tử `String` bất biến và callback không có hiệu ứng ngoài, có thể dễ kiểm tra kết quả.

### Tạo rule trước hay trong pipeline?

```java
// Tạo một function được cấu hình một lần.
UnaryOperator<String> rule = normalizeWith(Locale.ROOT);
List<String> result = values.stream()
    .map(rule)
    .toList();
```

Nếu tạo rule ở mỗi phần tử:

```java
List<String> result2 = values.stream()
    .map(value -> normalizeWith(Locale.ROOT).apply(value))
    .toList();
```

thì vẫn có thể cho cùng giá trị, nhưng lặp lại việc tạo và validate cấu hình không cần thiết. Khi factory đắt hoặc stateful, hai cách còn có ý nghĩa thời điểm/hiệu ứng khác nhau.

### Optional

```java
java.util.Optional<String> maybe = 
    java.util.Optional.of("  JAVA  ");

var fixed = maybe.map(normalize);
```

`Optional.map` gọi callback khi Optional có giá trị; không có ngữ nghĩa lazy giống intermediate `Stream.map`. Dù hai API có tên `map`, thời điểm thực thi khác nhau. Với Functor-like composition, các luật theo giá trị chỉ áp dụng khi callback và miền dữ liệu tuân điều kiện tương ứng.

## 30. Chương trình Java 17+ hoàn chỉnh: nhà máy hàm định giá

Ta sẽ xây một bài lab **runnable** trên Java 17+ với hai ngữ cảnh:

- **Retail:** giảm 5%, phí giao hàng 3.000 cent nếu tổng sau giảm dưới 50.000 cent.
- **VIP:** giảm 15%, miễn phí giao hàng khi tổng sau giảm từ 30.000 cent trở lên; nếu chưa đạt thì phí 3.000 cent.

Lưu ý đơn vị **cent** chỉ là đơn vị nguyên trong ví dụ, không mặc định biểu diễn mọi đồng tiền trong sản xuất. Thuế, tỷ giá, quy tắc làm tròn, phí và hoàn tiền cần chính sách riêng.

### Hợp đồng thiết kế

1. `PricePolicy` là record immutable, chứa toàn bộ thông số.
2. `Cart` là record chứa List snapshot các `Line` bất biến.
3. `quoteWith(policy)` trả `Function<Cart,Quote>` đã capture một policy có giá trị ổn định.
4. `calculate` là phép biến đổi không I/O, không clock, không random và không sửa Cart.
5. Hàm tính discount theo basis points: \(10000\) bps = \(100\%\), quy tắc **làm tròn xuống cent** với số không âm.
6. `Math.*Exact` và `BigInteger` dùng để tránh tràn số âm thầm.
7. `withinBudget` và `formatWith` là những factory bổ sung có thể ghép vào pipeline.
8. Một function của Retail và một function của VIP có thể dùng đồng thời trên cùng Cart mà không ảnh hưởng nhau.

### Mã hoàn chỉnh

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.function.Function;
import java.util.function.Predicate;

public class PolicyFunctionFactoryLab {

    record Line(
            String sku,
            int quantity,
            long unitPriceCents) {

        Line {
            sku = Objects.requireNonNull(sku, "sku").strip();

            if (sku.isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid cart line"
                );
            }
        }

        Line withQuantity(int next) {
            return new Line(sku, next, unitPriceCents);
        }

        long amountCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    record Cart(String id, List<Line> lines) {
        Cart {
            id = Objects.requireNonNull(id, "id").strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("Blank id");
            }

            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );

            Set<String> seen = new HashSet<>();
            for (Line line : lines) {
                Objects.requireNonNull(line, "line");
                if (!seen.add(line.sku())) {
                    throw new IllegalArgumentException(
                        "Duplicate SKU: " + line.sku()
                    );
                }
            }
        }

        Cart withQuantity(String sku, int next) {
            Objects.requireNonNull(sku, "sku");

            ArrayList<Line> updated =
                new ArrayList<>(lines.size());

            boolean found = false;
            for (Line line : lines) {
                if (line.sku().equals(sku)) {
                    updated.add(line.withQuantity(next));
                    found = true;
                } else {
                    updated.add(line);
                }
            }

            if (!found) {
                throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
                );
            }

            return new Cart(id, updated);
        }

        long subtotalCents() {
            long sum = 0L;
            for (Line line : lines) {
                sum = Math.addExact(
                    sum,
                    line.amountCents()
                );
            }
            return sum;
        }
    }

    record PricePolicy(
            String name,
            int discountBps,
            long flatShippingCents,
            long freeShippingFromCents) {

        PricePolicy {
            name = Objects.requireNonNull(
                name, "policy name"
            ).strip();

            if (name.isEmpty()
                    || discountBps < 0
                    || discountBps > 10_000
                    || flatShippingCents < 0
                    || freeShippingFromCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid pricing policy"
                );
            }
        }
    }

    record Quote(
            String policyName,
            long subtotalCents,
            long discountCents,
            long shippingCents,
            long payableCents) {}

    // Factory: Config -> (Cart -> Quote).
    static Function<Cart, Quote> quoteWith(
            PricePolicy policy) {
        Objects.requireNonNull(policy, "policy");

        return cart -> calculate(cart, policy);
    }

    // Pure core: kết quả chỉ phụ thuộc Cart và PricePolicy.
    static Quote calculate(Cart cart, PricePolicy policy) {
        Objects.requireNonNull(cart, "cart");
        Objects.requireNonNull(policy, "policy");

        long subtotal = cart.subtotalCents();

        // Trung gian BigInteger để tránh overflow
        // khi subtotal * discountBps vượt long.
        long discount = BigInteger.valueOf(subtotal)
            .multiply(
                BigInteger.valueOf(policy.discountBps())
            )
            .divide(BigInteger.valueOf(10_000L))
            .longValueExact();

        long afterDiscount =
            Math.subtractExact(subtotal, discount);

        long shipping =
            afterDiscount >= policy.freeShippingFromCents()
                ? 0L
                : policy.flatShippingCents();

        long payable = Math.addExact(
            afterDiscount, shipping
        );

        return new Quote(
            policy.name(),
            subtotal,
            discount,
            shipping,
            payable
        );
    }

    // Factory tạo predicate từ giới hạn ngân sách.
    static Predicate<Quote> withinBudget(long maxCents) {
        if (maxCents < 0) {
            throw new IllegalArgumentException(
                "Negative budget"
            );
        }
        return quote ->
            quote.payableCents() <= maxCents;
    }

    // Factory tạo format rule theo đơn vị đã chọn.
    static Function<Quote, String> formatWith(String unit) {
        unit = Objects.requireNonNull(unit, "unit").strip();
        if (unit.isEmpty()) {
            throw new IllegalArgumentException("Blank unit");
        }

        // Biến unit đã được gán lại nên không effectively final.
        // Chụp một giá trị final trước khi capture.
        final String fixedUnit = unit;

        return quote ->
            quote.policyName() + ": "
            + quote.payableCents() + " " + fixedUnit;
    }

    static Cart sampleCart() {
        return new Cart(
            "C-1",
            List.of(
                new Line("BOOK", 2, 15_000L),
                new Line("PEN", 1, 10_000L)
            )
        );
    }

    public static void main(String[] args) {
        Cart cart = sampleCart();

        PricePolicy retail = new PricePolicy(
            "retail",
            500,     // Giảm 5%.
            3_000L,  // Phí giao hàng cơ bản.
            50_000L  // Miễn phí nếu sau giảm >= 50000.
        );

        PricePolicy vip = new PricePolicy(
            "vip",
            1_500,   // Giảm 15%.
            3_000L,
            30_000L
        );

        Function<Cart, Quote> retailQuote =
            quoteWith(retail);

        Function<Cart, Quote> vipQuote =
            quoteWith(vip);

        Quote standard = retailQuote.apply(cart);
        Quote priority = vipQuote.apply(cart);

        System.out.println(
            standard.payableCents()
        ); // 41000

        System.out.println(
            priority.payableCents()
        ); // 34000

        Predicate<Quote> maxBudget =
            withinBudget(40_000L);

        System.out.println(
            maxBudget.test(standard)
        ); // false

        System.out.println(
            maxBudget.test(priority)
        ); // true

        Function<Cart, String> presentRetail =
            retailQuote.andThen(formatWith("cents"));

        System.out.println(presentRetail.apply(cart));
        // retail: 41000 cents

        Cart changed = cart.withQuantity("BOOK", 3);

        System.out.println(cart.subtotalCents());
        // 40000

        System.out.println(changed.subtotalCents());
        // 55000

        System.out.println(
            retailQuote.apply(changed).payableCents()
        ); // 52250
    }
}
```

### Kết quả tính tay

Với Cart ban đầu:

\[
subtotal=2\cdot15000+1\cdot10000=40000.
\]

**Retail** giảm \(500/10000=5\%\):

\[
discount=40000\cdot 500/10000=2000.
\]

Số tiền sau giảm là \(38000\), nhỏ hơn ngưỡng \(50000\), nên cộng phí giao hàng \(3000\):

\[
payable_{\text{retail}}=38000+3000=41000.
\]

**VIP** giảm \(1500/10000=15\%\):

\[
discount=40000\cdot1500/10000=6000.
\]

Số tiền sau giảm là \(34000\), đạt ngưỡng miễn phí \(30000\):

\[
payable_{\text{VIP}}=34000.
\]

Khi thay `BOOK` thành 3 cuốn, Cart mới có `subtotal=55000`. Retail giảm \(2750\), còn \(52250\), đạt ngưỡng miễn phí giao hàng, nên `payable=52250`. Cart cũ vẫn giữ tổng \(40000\).

### Điều bài lab chứng minh

- Hai function được tạo từ **hai PricePolicy immutable** không ảnh hưởng nhau.
- Function có thể được truyền như một giá trị, hợp thành với formatter, dùng kết quả với predicate.
- Không cần biến `currentPolicy` toàn cục hay giữ Cart mutable trong closure.
- `Cart.withQuantity` trả Cart mới, nên có thể áp cùng function cho các phiên bản khác nhau.
- Dùng `BigInteger` trong phép tính discount tránh tràn số trung gian; `Math.*Exact` phát hiện tràn khi nhân dòng hàng hoặc cộng tiền.
- Cấu hình là **dữ liệu có thể validate và lưu**, hành vi được tạo từ dữ liệu khi chạy.

**Giới hạn:** bài lab không mô phỏng DB, tax engine thực, giao dịch thanh toán, refund, hiệu ứng phân tán hay lịch sử policy. Nếu cần tái lập báo giá về sau, nên lưu cả policy version, dữ liệu giá đầu vào, rounding rule và thời điểm hiệu lực theo contract.

## 31. JUnit 5: kiểm thử function factory theo ngữ cảnh

JUnit 5 là thư viện kiểm thử bên ngoài Java SE. File test giả định cùng package với `PolicyFunctionFactoryLab` để truy cập các nested records/phương thức package-private.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class PolicyFunctionFactoryLabTest {

    private PolicyFunctionFactoryLab.PricePolicy retail() {
        return new PolicyFunctionFactoryLab.PricePolicy(
            "retail", 500, 3_000L, 50_000L
        );
    }

    private PolicyFunctionFactoryLab.PricePolicy vip() {
        return new PolicyFunctionFactoryLab.PricePolicy(
            "vip", 1_500, 3_000L, 30_000L
        );
    }

    @Test
    void differentPoliciesDoNotInterfere() {
        var cart = PolicyFunctionFactoryLab.sampleCart();

        Function<PolicyFunctionFactoryLab.Cart,
                 PolicyFunctionFactoryLab.Quote> retailQuote =
            PolicyFunctionFactoryLab.quoteWith(retail());

        var vipQuote =
            PolicyFunctionFactoryLab.quoteWith(vip());

        var r1 = retailQuote.apply(cart);
        var v1 = vipQuote.apply(cart);
        var r2 = retailQuote.apply(cart);

        assertEquals(41_000L, r1.payableCents());
        assertEquals(34_000L, v1.payableCents());
        assertEquals(r1, r2);
    }

    @Test
    void budgetPredicateIsConfiguredOnce() {
        var within =
            PolicyFunctionFactoryLab.withinBudget(40_000L);

        var cart = PolicyFunctionFactoryLab.sampleCart();

        assertFalse(
            within.test(
                PolicyFunctionFactoryLab.quoteWith(
                    retail()
                ).apply(cart)
            )
        );

        assertTrue(
            within.test(
                PolicyFunctionFactoryLab.quoteWith(
                    vip()
                ).apply(cart)
            )
        );
    }

    @Test
    void oldCartIsUnchangedAfterUpdate() {
        var before = PolicyFunctionFactoryLab.sampleCart();
        var after = before.withQuantity("BOOK", 3);

        assertEquals(40_000L, before.subtotalCents());
        assertEquals(55_000L, after.subtotalCents());
        assertEquals(2, before.lines().get(0).quantity());
        assertEquals(3, after.lines().get(0).quantity());

        var factory =
            PolicyFunctionFactoryLab.quoteWith(retail());

        assertEquals(
            52_250L,
            factory.apply(after).payableCents()
        );
    }

    @Test
    void sourceListMutationDoesNotChangeCart() {
        var input =
            new ArrayList<PolicyFunctionFactoryLab.Line>();

        input.add(
            new PolicyFunctionFactoryLab.Line(
                "A", 1, 100L
            )
        );

        var cart =
            new PolicyFunctionFactoryLab.Cart("C", input);

        input.clear();

        assertEquals(1, cart.lines().size());
        assertEquals(100L, cart.subtotalCents());
    }

    @Test
    void invalidConfigurationsAreRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new PolicyFunctionFactoryLab.PricePolicy(
                "bad", 10_001, 0L, 0L
            )
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> PolicyFunctionFactoryLab.withinBudget(-1L)
        );
    }

    @Test
    void tooLargeCartIsDetected() {
        var large = new PolicyFunctionFactoryLab.Cart(
            "C",
            List.of(
                new PolicyFunctionFactoryLab.Line(
                    "BIG", 2, Long.MAX_VALUE
                )
            )
        );

        var calculator =
            PolicyFunctionFactoryLab.quoteWith(retail());

        assertThrows(
            ArithmeticException.class,
            () -> calculator.apply(large)
        );
    }

    @Test
    void functionCompositionKeepsCorrectOrder() {
        var quote =
            PolicyFunctionFactoryLab.quoteWith(retail());
        var format =
            PolicyFunctionFactoryLab.formatWith("cents");

        var display = quote.andThen(format);

        assertEquals(
            "retail: 41000 cents",
            display.apply(PolicyFunctionFactoryLab.sampleCart())
        );
    }
}
```

### Kiểm thử cái gì, ngoài output?

- Chính sách A không làm kết quả B đổi.
- Hai lần gọi rule với **cùng giá trị Cart** trả Quote bằng nhau theo `equals`.
- Factory từ chối cấu hình sai tại lúc tạo policy/predicate.
- Callback từ chối input sai hoặc tràn số tại lúc áp dụng.
- Update Cart không sửa Cart cũ.
- Nguồn collection mutable sửa sau snapshot không ảnh hưởng Cart.
- Pipeline `quote.andThen(format)` chạy đúng thứ tự.

**Lưu ý:** so sánh output hai lần không chứng minh tự động không có logging/mutation ẩn. Cần đọc implementation, audit dependency và nếu có port I/O thì dùng fake/spy kiểm tra side effect ở boundary.

## 32. Property-based testing cho hàm đã cấu hình

Một function factory tốt tạo ra các phép biến đổi có thể kiểm tra bằng **luật chung**, không chỉ vài ví dụ.

### Luật cố định policy

Với policy bất biến `p` và cart bất biến `c`:

\[
quoteWith(p)(c)=calculate(c,p).
\]

Ta có thể sinh nhiều `p,c` hợp lệ rồi so kết quả theo equality của `Quote`.

### Luật identity khi không giảm và không tính phí

Với policy giảm 0 bps, phí 0:

\[
payable(c,policy_0)=subtotal(c).
\]

Các điều kiện phải được xác định, ví dụ không có thuế/khuyến mại bổ sung và không có phí tối thiểu khác.

### Luật giới hạn giảm giá

Với `0 ≤ discountBps ≤ 10000` và subtotal không âm:

\[
0 \le discount \le subtotal.
\]

Đây là một property dễ kiểm bằng nhiều số nguyên ở miền không tràn.

### Luật cập nhật Cart

Nếu thay quantity của một SKU, bản Cart cũ không thay đổi, còn tổng mới phản ánh quantity mới theo đơn giá cố định. Nếu price/currency/tax còn phụ thuộc biến động ngoài, luật cần được diễn đạt theo snapshot.

### Ví dụ JUnit kiểm tra nhiều policy mẫu

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DiscountPropertyTest {
    @Test
    void discountNeverExceedsSubtotalForValidBps() {
        var cart = PolicyFunctionFactoryLab.sampleCart();

        for (int bps = 0; bps <= 10_000; bps += 125) {
            var policy =
                new PolicyFunctionFactoryLab.PricePolicy(
                    "sample", bps, 0L, 0L
                );

            var quote =
                PolicyFunctionFactoryLab
                    .quoteWith(policy)
                    .apply(cart);

            assertTrue(quote.discountCents() >= 0L);
            assertTrue(
                quote.discountCents()
                    <= quote.subtotalCents()
            );
            assertEquals(
                quote.subtotalCents()
                    - quote.discountCents(),
                quote.payableCents()
            );
        }
    }
}
```

Đây là test theo một **tập giá trị hữu hạn có hệ thống**, không phải chứng minh toán học cho mọi `long`. Nếu dùng thư viện property-based như jqwik, sinh các cart hợp lệ với SKU duy nhất, số trong giới hạn, policy có bps hợp lệ; thêm kiểm thử riêng cho tràn số và input sai.

## 33. Error và Result khi tạo hàm động từ cấu hình bên ngoài

Khi policy đến từ UI, API hoặc file, thông số có thể sai:

```text
{ "discountBps": 15000, "shippingCents": -10 }
```

Không nên tạo một closure rồi chỉ phát hiện sai cấu hình sau khi đã xử lý nhiều cart. Một quy trình tốt:

```text
[Untrusted config]
      |
      v
[Parse + validate]
      |
      +--- invalid ---> [Validation errors]
      |
      v
[Immutable PricePolicy]
      |
      v
[Function factory: quoteWith(policy)]
      |
      v
[Function<Cart,Quote>]
```

### Nơi xử lý lỗi

- **Input parse error:** JSON sai kiểu, thiếu field, format lỗi.
- **Policy validation error:** percent/threshold không hợp lệ.
- **Cart validation error:** SKU trùng, quantity không dương.
- **Arithmetic error:** tổng/trung gian nằm ngoài miền kiểu.
- **Infrastructure error:** DB/API không thể cấp chính sách, transaction thất bại.

Những nhánh này có ý nghĩa khác nhau. `Optional.empty` không nên được dùng để gộp mọi loại lỗi thành “không có kết quả”.

Nếu lỗi cấu hình là tình huống thường gặp cần hiển thị rõ cho người dùng, có thể trả `Result<ConfiguredFunction,ValidationErrors>` bằng một sealed type thay vì dùng exception ở mọi nhánh. Điều này tương thích với tư duy **lỗi là giá trị**, nhưng không cần thiết đưa Monad vào chỉ để thay một lệnh `if` đơn giản.

## 34. Function factory và lifecycle: đừng giữ context quá lâu

Một closure có thể **giữ tham chiếu mạnh** tới object mà nó capture. Ví dụ:

```java
final class RequestContext {
    final byte[] body;
    RequestContext(byte[] body) {
        this.body = body;
    }
}

static java.util.function.Supplier<Integer>
        lengthSupplier(RequestContext request) {
    return () -> request.body.length;
}
```

Nếu lưu `Supplier` vào singleton cache lâu dài, nó giữ `RequestContext` (và mảng body lớn) còn reachable, làm tăng retained heap.

Các rủi ro:

1. Giữ nguyên request/session/auth token ngoài vòng đời cho phép.
2. Giữ connection/ORM entity/proxy qua nhiều request.
3. Capture một object có thread affinity hoặc đã đóng.
4. Cache function theo tenant không có chính sách eviction.
5. Vô tình giữ dữ liệu nhạy cảm trong log/debug hoặc heap lâu dài.

### Chỉ capture dữ liệu thật sự cần

```java
static java.util.function.IntSupplier
        lengthValue(int knownLength) {
    return () -> knownLength;
}
```

Ở đây function không giữ toàn bộ request. Trong thiết kế thực tế, nếu chỉ cần một ngưỡng hoặc ID, hãy capture chính giá trị đã được validate/snapshot.

**Đừng giả định mọi lambda được serialize, inspect hoặc dispose tự động.** Mặc định Java lambda không phải một policy object có định dạng ổn định để lưu trữ lâu dài.

## 35. Hiệu năng: số closure, boxing và công việc bên trong

Việc tạo function và áp dụng function có các chi phí tiềm năng:

- Allocation hoặc tối ưu lambda ở JVM tùy implementation.
- Gọi qua functional interface thay vì inline method.
- Boxing/unboxing nếu dùng `Function<Integer,Integer>` thay vì `IntUnaryOperator`.
- Copy snapshot config/collection khi tạo rule.
- Công việc lặp lại trong callback (normalize, parse, truy vấn DB).
- Capture object lớn gây tăng retained heap.

### Quy tắc đo thực dụng

1. Tạo rule **một lần mỗi policy** nếu policy ổn định và được dùng lại.
2. Dùng primitive specialized interfaces ở vòng xử lý số nhiều khi profiling thấy boxing đáng kể.
3. Đưa các phép tiền xử lý config không đổi ra khỏi callback, ví dụ normalize `requiredTags` một lần lúc tạo factory.
4. Không đưa DB query hoặc network call vào mapper có thể chạy cho từng phần tử.
5. Dùng JMH hoặc công cụ đo phù hợp **khi có bottleneck thực**, với warm-up và điều kiện production gần đúng.
6. Không bỏ validation hay bất biến chỉ để đạt benchmark nhỏ hơn.

**Không có cam kết “function factory luôn nhanh hơn strategy class”**. Thường lợi ích chính là minh bạch policy, giảm phụ thuộc state ẩn và khả năng tái sử dụng logic.

## 36. Tiêu chí chọn function factory hay method thông thường

Một method nhiều tham số vẫn có thể rất tốt:

```java
static long calculatePrice(
        long base,
        int percent) {
    return discountedPrice(base, percent);
}
```

Nếu chỉ dùng một lần với hai đối số, việc tạo `Function` trung gian có thể không tăng độ rõ ràng.

Function factory đáng cân nhắc khi:

- Policy được dùng lại trên **nhiều giá trị input**.
- Có nhiều ngữ cảnh hoạt động đồng thời.
- Muốn truyền behavior đã được **giới hạn quyền hạn** cho một thành phần khác.
- Muốn ghép rule trong `Stream`, `Optional` hoặc validation pipeline.
- Muốn unit test từng policy và cả đường hợp thành mà không cần hạ tầng.
- Muốn đóng gói việc chuẩn hóa/validate cấu hình tại lúc tạo.

Method/service/class thông thường có thể tốt hơn khi:

- Cấu hình thay đổi liên tục và mỗi lần cần kết quả “mới nhất”.
- Logic cần nhiều operation có state/lifecycle riêng.
- Hành vi cần metadata, version, serialization, observability rõ.
- Callback có I/O dài, retry, timeout và transaction phức tạp.
- Closure tầng sâu làm code khó debug hơn một object có tên.

**Tiêu chí quyết định:** mô hình nào làm rõ đầu vào, hiệu ứng và trách nhiệm mà không tạo abstraction thừa.

## 37. Checklist đánh giá một function factory

### Cấu hình

- [ ] Policy có giá trị rõ ràng, đã validate, được version hóa khi cần?
- [ ] Factory cố định policy theo snapshot hay đọc động? Đã công bố semantics chưa?
- [ ] Các tham số có đơn vị/miền/rule làm tròn rõ ràng?
- [ ] Có trường nào là bean mutable, List/Map hoặc context sống cần snapshot?
- [ ] Có giữ alias tới cache, request, session hoặc ORM entity không?
- [ ] Khi policy đổi, function cũ có phải được thay không?

### Hành vi

- [ ] Callback có dùng input và policy captured, không đọc state ngoài ẩn?
- [ ] Có getter/method reference nào ngầm I/O hoặc cập nhật cache?
- [ ] Lỗi cấu hình được xử lý tại lúc tạo, lỗi input tại lúc gọi?
- [ ] Có side effect cần chạy đúng một lần bị giấu trong `map`/`peek`?
- [ ] `andThen`/`compose` và `and/or` có đúng thứ tự, dấu ngoặc?
- [ ] Có chia sẻ mutable accumulator khi chạy song song không?
- [ ] Dữ liệu nguồn và kết quả có được biểu diễn bất biến đúng mức không?

### Thiết kế và vận hành

- [ ] Function được tạo bao nhiêu lần và dùng lại bao nhiêu lần?
- [ ] Cần hiển thị/lưu policy dạng dữ liệu thay vì serialize function?
- [ ] Có retention của context lớn hoặc secret trong closure/cache?
- [ ] Có unit test cho hai policy đồng thời, biến động config, null và overflow?
- [ ] Có kiểm thử integration riêng cho load/save/timeout/retry nếu dùng I/O?
- [ ] Đã cân nhắc readability so với strategy class hay service được inject?
- [ ] Đã đo performance trước khi tối ưu lambda/boxing/caching?

## 38. Các lỗi và ngộ nhận phổ biến

| Ngộ nhận | Vì sao sai? | Cách xử lý |
| --- | --- | --- |
| “Trả lambda nghĩa là hàm bậc cao thuần” | Factory/callback có thể I/O hoặc mutate state | Xét hai thời điểm và dependency |
| “`final` capture nghĩa là object immutable” | List/bean vẫn có thể đổi | Snapshot hoặc value object |
| “Function có cùng input luôn cùng output” | Closure có thể đọc state mutable | Kiểm tra môi trường capture |
| “DI tự làm callback thuần” | Repository được inject vẫn đọc DB | Tách capability và value |
| “Function factory luôn tạo instance mới” | Java không cam kết identity lambda | Dựa vào hành vi/equality giá trị |
| “Tạo function trước thì callback chạy ngay” | Stream callback có thể lazy | Phân biệt create/apply/terminal |
| “Policy tự refresh khi config đổi” | Closure snapshot giữ policy cũ | Version/refresh factory rõ |
| “Dùng global tenant policy đơn giản hơn” | Concurrent requests có thể lẫn ngữ cảnh | Policy theo request/tenant |
| “Cache lambda không có chi phí” | Có thể giữ request, token, heap lớn | Retention/eviction policy |
| “Capture `Random(seed)` là thuần” | Random tiến trạng thái khi gọi | Truyền giá trị/state tường minh |
| “`Clock.fixed` làm mọi method dùng Clock thuần” | Clock là capability, dù fixed có thể cho giá trị ổn định | Tách lấy Instant khỏi core |
| “AtomicInteger làm callback pure” | Mutation thread-safe vẫn là mutation | Tách counter khỏi rule |
| “Retry callback an toàn vì function bất biến” | I/O có thể bị gọi nhiều lần | Idempotency/transaction |
| “`andThen` luôn bảo toàn luật với I/O” | Side effects có thứ tự quan sát được | Hợp thành pure core |
| “Tạo function trong mỗi phần tử luôn tối ưu” | Validate/copy policy lặp lại | Tạo một lần khi hợp đồng cho phép |
| “Curried function luôn dễ đọc hơn method” | Java generic type có thể dài khó theo dõi | Dùng khi tách tham số thật sự hữu ích |
| “Lambda chứa dữ liệu có thể serialize như policy” | Không có format ổn định mặc định | Lưu config và tái tạo function |
| “Strategy class lỗi thời” | Nhiều hành vi/lifecycle có thể hợp class hơn | Chọn theo contract |
| “Pure function không cần xử lý overflow” | Pure vẫn có thể sai số học | Validate miền, Math/BigInteger |
| “Function factory làm việc DB atomic” | Value policy không tự tạo transaction | Xác minh adapter/DB |
| “Cùng function có nghĩa cùng version policy mãi đúng” | Policy có thể stale | Kiểm tra thời điểm hiệu lực |

## 39. Bài tập thực hành

### Bài 1 — Nhận diện hàm bậc cao

Xét `static IntUnaryOperator addBy(int offset)` trả `n -> n+offset`. Vì sao đây là hàm bậc cao? Khi nào phép cộng được chạy?

### Bài 2 — Closure

Viết factory `atMost(int max)` trả `IntPredicate` kiểm tra `n <= max`. Tạo hai predicate cho 10 và 100 rồi áp dụng vào 25.

### Bài 3 — Capture mutable List

Một factory trả `value -> allowedList.contains(value)`. Caller sửa `allowedList` sau khi tạo function. Vì sao cùng input có thể cho kết quả khác?

### Bài 4 — Snapshot cấu hình

Sửa factory ở bài 3 để rule giữ một List ổn định chứa String. Điều kiện gì phải đúng với các phần tử?

### Bài 5 — Partial application

Từ `BiFunction<String,String,String> combine`, dùng `bindFirst` để tạo một hàm thêm tiền tố `"INFO: "`.

### Bài 6 — Currying

Viết kiểu Java cho hàm `String → (String → String)` ghép prefix và message. So sánh hai cách gọi direct/curried.

### Bài 7 — Thời điểm side effect

Factory ghi log khi được gọi; callback ghi log khi `apply`. Một Stream `map` nhận callback nhưng chưa có terminal. Log nào đã chạy?

### Bài 8 — Predicate composition

Biểu diễn yêu cầu: ứng viên đã được phân quyền **và** (điểm ít nhất 90 **hoặc** kinh nghiệm ít nhất 8 năm). Viết đúng nhóm `and/or`.

### Bài 9 — Comparator factory

Vì sao `Comparator.comparingInt(key).reversed().thenComparing(secondary).reversed()` không nhất thiết có nghĩa “cả hai khóa giảm dần”?

### Bài 10 — Locale

Một factory chuẩn hóa tên kỹ thuật bằng lowercase. Vì sao nên truyền `Locale` tường minh thay vì gọi `String.toLowerCase()` không đối số?

### Bài 11 — Clock

`factory()` gọi `Instant.now()` rồi capture nó. Factory có thuần không? Function trả về có thể ổn định theo input không?

### Bài 12 — Random

Một `IntSupplier` capture `Random` được seed. Vì sao gọi `getAsInt()` nhiều lần có thể ra khác nhau?

### Bài 13 — Tenant

Thiết kế hai hàm giảm giá riêng cho tenant A (5%) và tenant B (15%) mà không cần biến `currentTenant` global.

### Bài 14 — Snapshot config

Admin thay discount từ 5% thành 10%. Function đã tạo lúc 5% có tự đổi không? Muốn áp dụng 10% thì làm gì?

### Bài 15 — Budget predicate

Với Quote Retail = 41.000 và VIP = 34.000, `withinBudget(40_000)` sẽ trả gì?

### Bài 16 — Java lab

Vì sao tính discount bằng `BigInteger` trước khi chia 10.000 bps? Nếu dùng `long` nhân thẳng có thể xảy ra gì?

### Bài 17 — Numeric bound

Tạo Cart một dòng có quantity 2 và unitPriceCents = `Long.MAX_VALUE`. Khi gọi `quoteWith` kết quả thế nào theo lab?

### Bài 18 — Dynamic config

Một process dùng `AtomicReference<PricePolicy>`. Vì sao đọc policy một lần mỗi request phù hợp hơn đọc lại sau mỗi dòng hàng nếu muốn tổng đơn nhất quán?

### Bài 19 — Concurrency

Factory trả `n -> n + counter.incrementAndGet()`. `AtomicInteger` có làm callback thuần hoặc idempotent không?

### Bài 20 — Function versus strategy

Một rule có ba operation, nhiều metadata và lifecycle cần close connection. Nên ưu tiên chỉ một `Function` hay một class/service có hợp đồng rõ? Giải thích đánh đổi.

### Bài 21 — Retained memory

Một lambda lưu trong cache singleton capture một HTTP request chứa mảng lớn. Rủi ro là gì? Cách thiết kế lại?

### Bài 22 — Side effect trong pipeline

Một function factory tạo callback ghi audit rồi trả dữ liệu mới. Callback được dùng trong `stream.map(...).count()`. Có thể cam kết audit đúng N lần không?

### Bài 23 — Pure core và shell

Phân chia luồng “tải tỷ giá, tạo rule chuyển tiền, chuyển nhiều giá trị, ghi kết quả” thành các vùng P/R/W. Phân biệt logic tính toán và transaction.

### Bài 24 — Property

Nêu một property có thể kiểm tra cho `quoteWith(policy)` khi discount là 0 bps và phí giao hàng bằng 0.

## 40. Hướng dẫn giải bài tập

**Bài 1.** Đây là hàm bậc cao vì **trả một hàm**. Phép cộng bên trong chỉ thực hiện khi caller gọi `applyAsInt` trên hàm được trả về. Nếu factory có validation/log riêng, các thao tác đó có thể chạy ngay lúc tạo.

**Bài 2.** `static IntPredicate atMost(int max) { return n -> n <= max; }`. Với input 25: rule 10 trả `false`, rule 100 trả `true`.

**Bài 3.** Closure capture reference tới List mutable; thay List thay điều kiện kiểm tra của cùng input. `final`/effectively final không biến nội dung List thành immutable.

**Bài 4.** Tạo `List<String> snapshot = List.copyOf(allowedList); return snapshot::contains;`. Với String immutable, copy cấu trúc đủ; với phần tử bean mutable cần chuyển sâu hơn và đảm bảo đọc nhất quán khi copy.

**Bài 5.** `Function<String,String> info = bindFirst(combine, "INFO: ");`; gọi `info.apply("Ready")` cho `"INFO: Ready"`.

**Bài 6.** `Function<String,Function<String,String>> join = prefix -> value -> prefix + value;`. Direct có thể dùng `BiFunction.apply(prefix,value)`, curried dùng `join.apply(prefix).apply(value)`.

**Bài 7.** Log trong factory đã chạy khi tạo callback. Log trong body lambda chưa chạy chỉ vì đăng ký `Stream.map`; callback có thể chạy khi terminal được thực thi, trừ trường hợp tối ưu/short-circuit theo hợp đồng.

**Bài 8.** `authorized.and(highScore.or(veryExperienced))`. Đưa `authorized` vào ngoài nhóm OR để giữ yêu cầu bắt buộc.

**Bài 9.** `reversed()` cuối đảo **toàn bộ comparator đã ghép**, không chỉ tiêu chí secondary. Đảo riêng comparator phụ trước khi `thenComparing`.

**Bài 10.** `String.toLowerCase()` phụ thuộc default locale. Truyền `Locale.ROOT` cho key kỹ thuật hoặc locale xác định cho nghiệp vụ giúp ổn định và giải thích được policy, nhưng không thay mọi quy tắc Unicode/collation.

**Bài 11.** Factory không thuần vì đọc clock. Function trả về có thể ổn định theo giá trị `Instant` đã capture nếu không đọc state ngoài và không có side effect khi áp dụng.

**Bài 12.** `Random` có state và tiến state mỗi lần sinh. Seed cố định cho phép tái lập dãy trong điều kiện phù hợp, không làm từng lời gọi không đối số thành phép tính thuần.

**Bài 13.** Tạo `TenantPolicy("A",5)` và `TenantPolicy("B",15)`, gọi `forTenant` cho mỗi policy rồi giữ function riêng. Không dùng biến mutable `currentTenant`.

**Bài 14.** Không. Function snapshot vẫn giữ 5%. Load/validate policy mới rồi tạo function mới, hoặc chọn kiến trúc dynamic có hợp đồng refresh/version rõ.

**Bài 15.** Retail trả `false`, VIP trả `true` với ngưỡng 40.000 cent.

**Bài 16.** Tích `subtotal * discountBps` có thể vượt `Long.MAX_VALUE` trước khi chia dù kết quả cuối hợp lệ. `BigInteger` giữ trung gian chính xác; `longValueExact` đảm bảo đưa về long không âm thầm mất dữ liệu.

**Bài 17.** `Math.multiplyExact` khi tính tổng dòng hàng phát sinh `ArithmeticException` do overflow, thay vì trả giá tiền sai.

**Bài 18.** Nếu mỗi dòng đọc policy vào thời điểm khác nhau, có thể áp hai chính sách trong một Quote. Đọc snapshot/version một lần mỗi request (hoặc theo transaction) tạo quy tắc nhất quán cho toàn bộ phép tính.

**Bài 19.** Không. `AtomicInteger` hỗ trợ thao tác đếm thread-safe nhưng callback vẫn phụ thuộc số lần gọi và sửa state, không thuần theo `n` và không nhất thiết idempotent.

**Bài 20.** Một class/service/strategy có tên và contract rõ thường dễ biểu diễn nhiều operation, metadata và lifecycle hơn một `Function`. Function factory phù hợp cho một hành vi nhỏ, độc lập, không có lifecycle phức tạp.

**Bài 21.** Closure giữ request và mảng lớn còn reachable trong heap, có thể giữ PII/token quá lâu. Capture chỉ các giá trị cần thiết, tránh cache theo request và dùng policy eviction/lifecycle rõ.

**Bài 22.** Không. `Stream.count` có thể tối ưu bỏ mapper hoặc chỉ thực thi một phần pipeline trong các tình huống khác. Audit bắt buộc phải nằm ở ranh giới hiệu ứng với hợp đồng số lần/transaction riêng.

**Bài 23.** `[R]` tải tỷ giá và tạo snapshot; `[P]` tạo rule từ tỷ giá immutable và áp dụng lên số tiền immutable; `[W]` ghi kết quả. Việc ghi cần kiểm tra version/transaction thích hợp nếu dữ liệu bên ngoài thay đổi.

**Bài 24.** Với giảm 0 bps và phí 0, `quoteWith(policy).apply(cart).payableCents() == cart.subtotalCents()` trên miền Cart hợp lệ, không tràn số và không có thêm thuế/phí khác.

## 41. Tổng kết

**Hàm tạo hàm** là một dạng **hàm bậc cao** có kiểu mô hình \(Config \rightarrow (Input \rightarrow Output)\). Nó cho phép tạo một hành vi **đã cố định cấu hình** để sử dụng lại nhiều lần. Closure giữ những giá trị cấu hình từ môi trường từ vựng; partial application cố định một số đối số; currying biểu diễn hàm nhiều đối số thành chuỗi hàm một đối số. Trong Java, các ý tưởng ấy được thực hiện bằng lambda, method reference và các functional interface như `Function`, `Predicate`, `UnaryOperator`, `IntUnaryOperator` và `Comparator`.

Lợi ích chính không nằm ở cú pháp ngắn, mà ở **tách policy (dữ liệu) khỏi behavior (hành vi)**, tránh biến global dùng chung giữa ngữ cảnh, dễ thay thế rule trong test và dễ hợp thành. Một `PricePolicy` bất biến có thể được validate/lưu/version hóa; `quoteWith(policy)` tạo function dùng cùng policy cho nhiều Cart; `andThen`, `map` và `filter` cho phép hợp thành các phép biến đổi trên giá trị.

Tuy nhiên, **trả lambda không chứng minh purity**. Factory có thể đọc clock hoặc I/O khi tạo; callback có thể capture bean mutable, Random, service hoặc cache rồi gây hiệu ứng khi chạy. Snapshot configuration khác với dynamic configuration, và hai loại đó phải có chính sách thời điểm hiệu lực rõ. Function dùng trong Stream còn chịu lazy evaluation, short-circuit và khả năng tối ưu nên không được dùng để che audit hay ghi nhận bắt buộc.

Trong thiết kế Java thực tế, function factory phù hợp với **quy tắc nhỏ, thuần theo giá trị và được sử dụng lại**; strategy class, service hay DI có thể phù hợp hơn khi hành vi có nhiều phương thức, metadata, lifecycle và I/O phức tạp. Hãy kiểm soát dữ liệu capture, thời điểm tạo/gọi, xử lý lỗi, overflow, concurrency, memory retention và phiên bản policy.

**Nguyên tắc cốt lõi:** khi tạo một hàm cho một ngữ cảnh, hãy trả lời rõ **“Giá trị nào đã được cố định? Điều gì chỉ xảy ra khi gọi hàm? Có trạng thái ngoài nào bị đọc hoặc sửa? Cấu hình mới sẽ có hiệu lực khi nào?”**. Khi bốn câu hỏi đó có câu trả lời kiểm chứng được, function factory trở thành một công cụ mạnh để cấu hình hành vi rõ ràng, hợp thành tốt và dễ bảo trì.


