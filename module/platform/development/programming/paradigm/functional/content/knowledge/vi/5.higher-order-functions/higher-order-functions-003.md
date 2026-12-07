# Truyền hành vi qua tham số thay cho nhánh điều kiện cố định

Một phương thức xử lý đơn hàng thường bắt đầu rất đơn giản: nếu khách thuộc nhóm thường thì tính giá này; nếu là thành viên thì giảm một tỷ lệ; nếu là đối tác thì dùng một chính sách khác. Sau vài lần thay đổi nghiệp vụ, phương thức có thể chứa một chuỗi `if/else` hoặc `switch` dài, đồng thời nhiều nơi phải sửa mỗi khi xuất hiện một quy tắc mới.

**Hàm bậc cao** (*higher-order function*) cung cấp một cách thiết kế khác: **truyền hành vi tính toán dưới dạng tham số**. Thay vì buộc một hàm phải biết mọi loại chính sách, ta tách phần **quy trình ổn định** khỏi phần **quy tắc có thể thay đổi**. Với Java, hành vi được biểu diễn bằng lambda, method reference hoặc đối tượng triển khai một *functional interface*.

Ví dụ, `quote(cart, discountRule, shippingRule)` có thể tính báo giá bằng **một thuật toán cố định** nhưng nhận **hai chính sách linh hoạt**. Một lời gọi có thể dùng giảm giá 10% và miễn vận chuyển từ 300.000 VND; lời gọi khác dùng không giảm giá và vận chuyển cố định. Lõi tính toán không cần chứa những nhánh liệt kê tất cả loại khách.

Đây là bài trong chương **Hàm bậc cao** của module **`FUNCTIONAL_PROGRAMMING`**. Bài tiếp nối tư duy pure function, dữ liệu bất biến, hợp thành hàm và cách suy luận về tác dụng phụ. Mục tiêu là hiểu **khi nào truyền hành vi có ích, khi nào chỉ làm code phức tạp hơn và cách kiểm thử hợp đồng của callback**.

Ví dụ sử dụng **Java 17**. Những API chuẩn như `Function`, `Predicate`, `Supplier`, `Consumer`, `Comparator` và các functional interface tự định nghĩa được trình bày từ cơ bản đến một chương trình báo giá hoàn chỉnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **hàm bậc cao** và chỉ ra sự khác nhau giữa **truyền giá trị cấu hình** với **truyền hành vi**.
- Refactor một chuỗi nhánh `if/else` hoặc `switch` cố định thành một hàm nhận callback khi có lý do thực tế.
- Chọn đúng `Function<T,R>`, `Predicate<T>`, `Supplier<T>`, `Consumer<T>`, `UnaryOperator<T>`, `BinaryOperator<T>` hoặc một interface miền nghiệp vụ.
- Truyền lambda, method reference và một đối tượng chiến lược (*strategy*) cho cùng một tham số hành vi.
- Hiểu cách `Function.andThen`/`compose` và `Predicate.and`/`or`/`negate` hợp thành quy tắc.
- Đánh giá **tính thuần** của một hàm bậc cao theo **các callback thực sự được truyền vào**, không chỉ nhìn chữ ký.
- Nhận ra bẫy **closure bắt tham chiếu mutable**, side effect ẩn, fallback eager và quy tắc phụ thuộc trạng thái ngoài.
- Thiết kế các interface chuyên biệt khi kiểu `Function<Object,Object>` làm mất ý nghĩa nghiệp vụ.
- Kiểm thử cả **quy trình ổn định**, **từng chính sách** và **điểm phối hợp giữa các chính sách**.
- Biết khi nào **không cần hàm bậc cao**: tập nhánh đóng, một điều kiện ngắn hoặc biến thể chưa thật sự tồn tại.

## 2. Bắt đầu từ một nhánh điều kiện cố định

Giả sử hệ thống có các chế độ giảm giá:

```java
enum DiscountMode {
    NONE,
    MEMBER,
    PARTNER
}

static long discountedSubtotal(
        long subtotalVnd,
        DiscountMode mode
) {
    return switch (mode) {
        case NONE -> subtotalVnd;
        case MEMBER -> subtotalVnd - subtotalVnd / 10;
        case PARTNER -> subtotalVnd - subtotalVnd / 5;
    };
}
```

Quy tắc hiện tại:

| Chế độ | Giảm giá | Tổng sau giảm với 200.000 VND |
| --- | ---: | ---: |
| `NONE` | 0% | 200.000 |
| `MEMBER` | 10% | 180.000 |
| `PARTNER` | 20% | 160.000 |

Code ngắn, dễ đọc và **không tự động sai**. Thậm chí, nếu hệ thống chỉ cho phép đúng ba chế độ đã được phê duyệt, `switch` trên enum có thể là lựa chọn tốt.

Vấn đề xuất hiện khi:

- Mỗi chương trình con lại có một `switch` khác về cùng chính sách.
- Các chế độ tăng liên tục theo chiến dịch, khu vực hoặc khách hàng.
- Một chế độ chỉ áp dụng khi số lượng sản phẩm vượt ngưỡng.
- Có các tổ hợp như “ưu đãi thành viên + phí giao hàng theo khu vực”.
- Unit test một thuật toán tổng quát phải đi qua nhiều nhánh không liên quan.

Khi đó, ta muốn **một thuật toán không phải biết tất cả tên chế độ**.

### 2.1. Thêm nhánh không chỉ là thêm một case

Một use case thực tế có thể có:

```java
// Phác họa một thiết kế dễ phình to.
if (customerType == MEMBER) {
    // giảm 10%
} else if (customerType == PARTNER) {
    // giảm 20%
} else if (customerType == VIP && holiday) {
    // giảm theo ngày
} else if (customerType == WHOLESALE && quantity >= 10) {
    // ưu đãi theo số lượng
}
```

Nếu phí vận chuyển cũng có các nhánh riêng, số đường thực thi cần xem xét tăng theo **tổ hợp chính sách**. Truyền hành vi giúp tách **hai chiều biến thể**: giảm giá và vận chuyển, thay vì buộc một phương thức liệt kê mọi tổ hợp.

Không nên đưa ngày lễ hay quyền khách hàng vào một lambda **đọc môi trường ẩn**. Giá trị thời gian, khu vực và nhóm khách nên được quyết định/truyền rõ ở ranh giới, rồi tạo ra một policy có hợp đồng xác định.

## 3. Hàm bậc cao thực sự là gì?

Một hàm là **bậc cao** khi nó:

1. **Nhận một hoặc nhiều hàm/hành vi như tham số**, hoặc
2. **Trả về một hàm/hành vi để dùng sau**.

Ví dụ nhận hàm:

```java
import java.util.function.LongUnaryOperator;

static long applyRule(
        long amountVnd,
        LongUnaryOperator rule
) {
    return rule.applyAsLong(amountVnd);
}
```

Gọi:

```java
long unchanged = applyRule(200_000L, x -> x);
long tenPercentOff = applyRule(
        200_000L,
        x -> x - x / 10
);

System.out.println(unchanged);     // 200000
System.out.println(tenPercentOff); // 180000
```

`applyRule` không biết tên `NONE` hay `MEMBER`. Nó nhận một **hành vi biến đổi số tiền** và gọi hành vi đó.

Ví dụ trả về hàm:

```java
static LongUnaryOperator percentageDiscount(
        int percent
) {
    if (percent < 0 || percent > 100) {
        throw new IllegalArgumentException(
                "Discount must be between 0 and 100"
        );
    }

    return amount -> {
        if (amount < 0L) {
            throw new IllegalArgumentException(
                    "Amount must not be negative"
            );
        }

        // Minh họa có kiểm tra overflow.
        java.math.BigInteger discount =
                java.math.BigInteger.valueOf(amount)
                        .multiply(java.math.BigInteger.valueOf(percent))
                        .divide(java.math.BigInteger.valueOf(100));

        long discountVnd = discount.longValueExact();
        return Math.subtractExact(amount, discountVnd);
    };
}
```

Dùng:

```java
LongUnaryOperator memberDiscount = percentageDiscount(10);

System.out.println(
        memberDiscount.applyAsLong(200_000L)
); // 180000
```

`percentageDiscount(10)` **tạo một hành vi đã cố định tỷ lệ**. Phần `percent` được *capture* vào lambda.

### 3.1. Truyền một hàm khác truyền một giá trị

Hai chữ ký:

```java
long calculate(long amountVnd, int discountPercent);
```

và:

```java
long calculate(
        long amountVnd,
        LongUnaryOperator pricingRule
);
```

giải quyết hai mức biến thể khác nhau.

- **Truyền giá trị** phù hợp khi mọi biến thể có **cùng một công thức**, khác tham số như tỷ lệ phần trăm.
- **Truyền hành vi** phù hợp khi có **nhiều công thức hoặc cách ra quyết định khác nhau**: giảm theo tỷ lệ, giảm cố định, ưu đãi theo số lượng, miễn phí theo điều kiện, chính sách từ đối tác.

**Không nên nâng một con số thành callback nếu chỉ cần một con số.** Truyền hành vi hữu ích khi **bản thân thuật toán của bước đó thay đổi**.

## 4. Sơ đồ: giữ quy trình, thay chính sách

```mermaid
flowchart TD
    A["Basket bất biến"] --> B["Tính subtotal"]
    B --> C["Gọi DiscountRule được truyền vào"]
    C --> D["Kiểm tra mức giảm hợp lệ"]
    D --> E["Tổng sau giảm"]
    E --> F["Gọi ShippingRule được truyền vào"]
    F --> G["Kiểm tra phí hợp lệ"]
    G --> H["Quote bất biến"]
    I["Không giảm"] -. "Thay thế hành vi" .-> C
    J["Giảm theo phần trăm"] -. "Thay thế hành vi" .-> C
    K["Miễn phí theo ngưỡng"] -. "Thay thế hành vi" .-> F
    L["Phí giao hàng cố định"] -. "Thay thế hành vi" .-> F
```

Lợi ích:

- **Đường xử lý chung** chỉ được viết một lần.
- Chính sách khác nhau có thể kiểm thử độc lập.
- Những phần không thay đổi không phải biết tên từng biến thể.
- Quyết định chính sách nào được dùng nằm **ngoài hàm tính**, nơi có thông tin khách hàng/cấu hình và quyền truy cập.

Tuy vậy, kết quả cuối còn phụ thuộc **callback có thực sự tuân thủ hợp đồng hay không**. Nếu callback đọc cơ sở dữ liệu hoặc thay biến toàn cục, hàm bậc cao không còn là một phép tính thuần chỉ từ các giá trị truyền vào.

## 5. Những functional interface chuẩn trong Java

Java dùng interface có **một abstract method** làm target type cho lambda và method reference. `@FunctionalInterface` giúp compiler kiểm tra ý định đó.

| Interface | Phép toán chính | Khi nào dùng |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T value)` | Chuyển từ kiểu `T` sang `R` |
| `UnaryOperator<T>` | `T apply(T value)` | Biến đổi nhưng giữ cùng kiểu |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Quy tắc cần hai đầu vào |
| `BinaryOperator<T>` | `T apply(T,T)` | Kết hợp hai giá trị cùng kiểu |
| `Predicate<T>` | `boolean test(T)` | Kiểm tra điều kiện |
| `BiPredicate<T,U>` | `boolean test(T,U)` | Điều kiện trên hai đầu vào |
| `Supplier<T>` | `T get()` | Cung cấp giá trị khi được gọi |
| `Consumer<T>` | `void accept(T)` | Thực hiện hành động, thường tại shell |
| `Comparator<T>` | `int compare(T,T)` | Quy tắc sắp xếp |
| `LongUnaryOperator` | `long applyAsLong(long)` | Biến đổi `long` không boxing |
| `LongPredicate` | `boolean test(long)` | Điều kiện trên `long` |
| `LongBinaryOperator` | `long applyAsLong(long,long)` | Phép gộp trên `long` |

Các interface trong bảng thuộc `java.util.function`, trừ `Comparator` ở `java.util`.

### 5.1. Lựa chọn theo ý nghĩa, không chỉ kiểu

Nếu đang viết:

```java
Function<Order, Boolean> canShip;
```

thì `Predicate<Order> canShip` thường tự mô tả hơn. Nó biểu diễn rõ **một câu hỏi đúng/sai** và có `and`, `or`, `negate`.

Nếu đang viết:

```java
Function<String, String> normalizeSku;
```

thì `UnaryOperator<String>` có thể thích hợp vì đầu vào/đầu ra cùng kiểu.

Nếu đang viết:

```java
Function<Long, Long> discount;
```

mà logic liên quan `long` lớn và được gọi nhiều, có thể chọn `LongUnaryOperator` để tránh boxing. Tuy nhiên **không nên hy sinh tên miền nghiệp vụ chỉ vì tối ưu vi mô**.

### 5.2. Interface chuẩn không tự mang bất biến

`LongUnaryOperator` cho phép trả số âm hoặc số lớn hơn đầu vào, ngay cả khi ứng dụng gọi nó là “giảm giá”. Do đó, lớp sử dụng phải:

- Kiểm tra kết quả theo quy tắc tiền tệ.
- Hoặc dùng một interface miền chuyên biệt có tài liệu/invariant rõ.
- Hoặc dùng kiểu giá trị như `MoneyVnd` nếu domain đủ phức tạp.

Trong ví dụ hoàn chỉnh, chúng ta tạo **`DiscountRule`** và **`ShippingRule`** để tên gọi không bị nhập nhằng.

## 6. `Function<T,R>`: truyền phép biến đổi

Một ví dụ tổng quát:

```java
import java.util.List;
import java.util.function.Function;

static <T,R> List<R> transformAll(
        List<T> source,
        Function<? super T, ? extends R> mapper
) {
    return source.stream()
            .map(mapper)
            .toList();
}
```

Dùng với nhiều hành vi:

```java
List<String> codes = List.of("book", "pen");

List<String> normalized = transformAll(
        codes,
        code -> code.toUpperCase(java.util.Locale.ROOT)
);

List<Integer> lengths = transformAll(
        codes,
        String::length
);
```

`transformAll` là hàm bậc cao vì **nhận mapper**, còn mapper quyết định dữ liệu thay đổi ra sao. Không cần tạo hai method `uppercaseAll` và `lengthsOfAll` chỉ vì hai cách biến đổi khác nhau.

**Nhưng:** Java Stream đã có `map`. Nếu một helper chỉ chuyển tiếp mà không thêm invariant, tên miền hoặc xử lý chung thực sự, có thể gọi `source.stream().map(mapper).toList()` trực tiếp. Học hàm bậc cao không có nghĩa phải bọc mọi API sẵn có.

### 6.1. Các ràng buộc của kiểu generic

Chữ ký:

```java
Function<? super T, ? extends R>
```

giúp nhận mapper có thể xử lý một **kiểu cha của T** và trả một **kiểu con của R**. Đây là cách tạo API linh hoạt khi thực sự cần generic.

Nếu một hàm chỉ dùng để xử lý `CartLine`, chữ ký theo nghiệp vụ thường dễ đọc hơn:

```java
List<PricedLine> priceLines(
        List<CartLine> lines,
        PriceRule priceRule
);
```

Đừng tổng quát hóa thành hàng loạt type parameter rồi làm mất các đơn vị tiền, điều kiện lỗi hoặc ý nghĩa nghiệp vụ.

## 7. `Predicate<T>`: truyền quy tắc quyết định

Một bộ lọc không cần biết trước mọi điều kiện lựa chọn:

```java
import java.util.List;
import java.util.function.Predicate;

static <T> List<T> select(
        List<T> source,
        Predicate<? super T> condition
) {
    return source.stream()
            .filter(condition)
            .toList();
}
```

Sử dụng:

```java
record Item(String sku, long priceVnd) {}

List<Item> items = List.of(
        new Item("BOOK", 100_000L),
        new Item("PEN", 40_000L),
        new Item("BAG", 300_000L)
);

Predicate<Item> affordable =
        item -> item.priceVnd() <= 100_000L;

Predicate<Item> notPen =
        item -> !item.sku().equals("PEN");

List<Item> selected = select(
        items,
        affordable.and(notPen)
);

// Chỉ còn BOOK.
```

Ở đây **phép duyệt danh sách** không thay đổi; **quy tắc chọn** được truyền vào. Việc tạo danh sách kết quả bằng `Stream.toList()` cũng không làm sửa `items`.

### 7.1. Kết hợp quy tắc bằng `and`, `or` và `negate`

```java
Predicate<Item> cheap =
        item -> item.priceVnd() < 150_000L;

Predicate<Item> isBook =
        item -> item.sku().equals("BOOK");

Predicate<Item> cheapBook =
        cheap.and(isBook);

Predicate<Item> cheapOrBook =
        cheap.or(isBook);

Predicate<Item> expensive =
        cheap.negate();
```

- `and`: cả hai điều kiện đúng.
- `or`: ít nhất một điều kiện đúng.
- `negate`: phủ định kết quả.

Các phép kết hợp có ý nghĩa đặc biệt khi predicate **thuần**. Ta có thể suy luận qua đại số boolean mà không phải xét callback đã ghi log hay thay trạng thái.

### 7.2. Short-circuit là một phần hợp đồng

`Predicate.and` và `Predicate.or` đánh giá theo kiểu **short-circuit**:

- `a.and(b)` chỉ gọi `b` khi `a` trả `true`.
- `a.or(b)` chỉ gọi `b` khi `a` trả `false`.

Ví dụ:

```java
Predicate<String> notNull =
        java.util.Objects::nonNull;

Predicate<String> nonBlank =
        text -> !text.isBlank();

Predicate<String> valid =
        notNull.and(nonBlank);

System.out.println(valid.test(null));  // false
System.out.println(valid.test("   ")); // false
System.out.println(valid.test("ok"));  // true
```

Đổi thứ tự thành `nonBlank.and(notNull)` sẽ khiến `nonBlank` có thể được gọi với `null` và ném `NullPointerException`. **Thứ tự kết hợp có thể ảnh hưởng hành vi trong Java**, ngay cả khi biểu thức boolean trông tương đương trong logic trừu tượng.

Nếu predicate có side effect, việc short-circuit còn làm số lần effect thay đổi. Vì thế, khi cần đếm hoặc ghi audit bắt buộc, không đặt chúng trong predicate.

## 8. `Comparator<T>`: truyền hành vi sắp xếp

Một hàm sắp xếp không cần hard-code tiêu chí:

```java
import java.util.Comparator;
import java.util.List;

record Product(
        String sku,
        long unitPriceVnd,
        int stock
) {}

List<Product> products = List.of(
        new Product("BOOK", 100_000L, 12),
        new Product("PEN", 40_000L, 50),
        new Product("BAG", 200_000L, 5)
);

List<Product> byPrice = products.stream()
        .sorted(Comparator.comparingLong(Product::unitPriceVnd))
        .toList();

List<Product> byStockDescending = products.stream()
        .sorted(Comparator.comparingInt(Product::stock).reversed())
        .toList();
```

Trong cả hai trường hợp, **thuật toán duyệt/sắp xếp** không phải viết lại; chỉ thay `Comparator`.

Có thể kết hợp tiêu chí:

```java
Comparator<Product> byPriceThenSku =
        Comparator.comparingLong(Product::unitPriceVnd)
                .thenComparing(Product::sku);
```

Điều kiện để comparator hoạt động đúng:

- Phải tuân theo hợp đồng so sánh, đặc biệt **phản đối xứng**, **bắc cầu** và tính nhất quán khi cùng dữ liệu.
- Không được đọc giá trị mutable thay đổi ngay giữa quá trình sắp xếp.
- Không tạo comparator bằng phép trừ có thể overflow như `(a,b) -> (int)(a.price() - b.price())`.

**Comparator là một dạng truyền chính sách**, nhưng vì JDK đã có API mạnh, thông thường nên dùng `Comparator` thay vì tự tạo một interface `SortingPolicy` không mang thêm ý nghĩa.

## 9. `Supplier<T>`: truyền hành vi cung cấp giá trị

`Supplier<T>` biểu diễn một phép tính có thể được gọi sau:

```java
import java.util.Optional;
import java.util.function.Supplier;

static String displayName(
        Optional<String> nickname,
        Supplier<String> fallback
) {
    return nickname.orElseGet(fallback);
}
```

Nếu nickname có giá trị, supplier **không được gọi**:

```java
String name = displayName(
        Optional.of("Minh"),
        () -> "Anonymous"
);
```

Nếu nickname empty, supplier được gọi để tạo fallback:

```java
String name = displayName(
        Optional.empty(),
        () -> "Anonymous"
);
```

Đây là một hàm bậc cao theo nghĩa **nhận hành vi cung cấp giá trị**, thay vì tính fallback cố định trong thân hàm.

### 9.1. `orElse` và `orElseGet` không tương đương khi fallback đắt

```java
String first = nickname.orElse(expensiveFallback());
String second = nickname.orElseGet(
        () -> expensiveFallback()
);
```

Với `orElse`, biểu thức `expensiveFallback()` được Java tính **trước khi gọi** `orElse`, ngay cả khi nickname present. Với `orElseGet`, supplier chỉ được gọi khi empty.

Nếu fallback có I/O, việc trì hoãn có ích về tài nguyên, nhưng **không làm toàn bộ biểu thức thành hàm thuần**. Nó chỉ kiểm soát **thời điểm effect có thể xảy ra**.

### 9.2. Supplier không có nghĩa memoized

```java
Supplier<Long> clock =
        System::currentTimeMillis;

long a = clock.get();
long b = clock.get();
```

Mỗi lần `get()` có thể lấy giá trị khác. `Supplier` không bảo đảm:

- Hàm chỉ chạy một lần.
- Giá trị được cache.
- Kết quả ổn định.
- Không có side effect.
- An toàn khi nhiều thread cùng gọi.

Nếu muốn snapshot thời gian ổn định cho một use case, đọc thời gian ở shell **một lần** rồi truyền giá trị `Instant` vào lõi.

## 10. `Consumer<T>`: hành vi có hiệu ứng cần đặt đúng chỗ

`Consumer<T>` biểu diễn một thao tác trả `void`:

```java
import java.util.function.Consumer;

static void forEachQuote(
        List<Quote> quotes,
        Consumer<? super Quote> action
) {
    for (Quote quote : quotes) {
        action.accept(quote);
    }
}
```

Đoạn này là phác họa với `Quote` là kiểu nghiệp vụ do ứng dụng định nghĩa. Có thể truyền `quote -> printer.print(quote)` hoặc `quote -> audit.record(quote)`.

**Lưu ý quan trọng:** Consumer thường có tác dụng phụ. Vì vậy một hàm nhận Consumer và gọi nó **không được mặc nhiên xem là pure**. Truyền hành vi chỉ làm **hiệu ứng trở thành một dependency có tên**; không làm hiệu ứng biến mất.

Thay vì nhét I/O trong mapper:

```java
// Không khuyến nghị khi send là hiệu ứng nghiệp vụ.
items.stream()
        .map(item -> {
            notificationService.send(item);
            return normalize(item);
        })
        .toList();
```

hãy tách:

```java
List<NotificationCommand> commands =
        buildCommands(items); // Lõi tạo lệnh dưới dạng giá trị.

for (NotificationCommand command : commands) {
    notificationGateway.send(command); // Shell thực thi.
}
```

Đây là phác họa với các kiểu/hàm do ứng dụng định nghĩa. Shell phải còn quản lý **lỗi, retry, idempotency, thứ tự và transaction**, không được dựa vào số lần gọi của một `Stream.map` lazy để làm hành động bắt buộc.

## 11. Truyền hành vi bằng interface riêng của domain

Một phép giảm giá có nhiều điều kiện nghiệp vụ hơn phép `LongUnaryOperator` tổng quát. Ta có thể định nghĩa:

```java
@FunctionalInterface
interface DiscountRule {
    long discountVnd(long subtotalVnd);
}
```

Và:

```java
@FunctionalInterface
interface ShippingRule {
    long feeVnd(long afterDiscountVnd, long units);
}
```

Hai interface này:

- Gọi tên rõ ý định **trả mức giảm** và **trả mức phí**, thay vì trả “một số long bất kỳ”.
- Ghi rõ **đơn vị VND**.
- Cho phép lambda, method reference hoặc class cụ thể.
- Giúp một nhóm phát triển thảo luận hợp đồng kiểm tra mức giảm không vượt subtotal và phí không âm.

### 11.1. Vì sao không luôn dùng `BiFunction<Long,Long,Long>`?

Một chữ ký:

```java
BiFunction<Long, Long, Long> shipping;
```

không nói rõ tham số thứ nhất là **tiền sau giảm**, tham số thứ hai là **số lượng đơn vị** và kết quả là **phí giao hàng**. Hơn nữa, primitive `long` sẽ được boxing trong generic interface.

Với logic đơn giản và ngắn, `BiFunction` có thể đủ. Với một API được dùng rộng rãi, interface miền làm **đơn vị và thứ tự tham số** rõ hơn.

### 11.2. Interface không tự ngăn callback xấu

Ngay cả với `DiscountRule`:

```java
AtomicInteger calls = new AtomicInteger();

DiscountRule impure = subtotal -> {
    calls.incrementAndGet();
    return subtotal / 10L;
};
```

Kiểu interface không tự bảo đảm callback thuần. Code review, kiểm thử và ranh giới kiến trúc vẫn phải xác định:

- Có đọc clock/database/config ẩn không?
- Có sửa trạng thái chia sẻ không?
- Có trả mức giảm trong miền hợp lệ không?
- Có phụ thuộc số lần/thứ tự gọi không?

Khi contract của thuật toán yêu cầu callback thuần, hãy **nêu điều kiện ấy công khai**.

## 12. Chương trình Java 17 hoàn chỉnh: báo giá với chính sách thay thế được

Bài toán:

1. Giỏ hàng gồm SKU, giá đơn vị VND và số lượng.
2. Tính **subtotal** bằng cộng `đơn giá × số lượng`.
3. Gọi một `DiscountRule` được truyền vào để tính **mức giảm**.
4. Kiểm tra `0 <= discount <= subtotal`.
5. Tính tiền **sau giảm**.
6. Gọi `ShippingRule` với tiền sau giảm và tổng số đơn vị hàng.
7. Kiểm tra phí không âm.
8. Trả một `Quote` bất biến, không ghi log hay truy vấn dữ liệu ngoài.

Có hai chính sách minh họa:

- **Thành viên:** giảm 10% bằng phép chia nguyên (lấy phần nguyên VND).
- **Miễn phí giao hàng từ 300.000 VND** theo số tiền **sau giảm**, nếu chưa đạt ngưỡng thu 30.000 VND.

Với giỏ hai BOOK giá 100.000 VND và một PEN giá 40.000 VND:

```text
Subtotal:        2 × 100000 + 1 × 40000 = 240000
Discount (10%):  240000 / 10             = 24000
After discount:  240000 - 24000          = 216000
Shipping:        216000 < 300000         = 30000
Quote total:     216000 + 30000          = 246000
```

### 12.1. Mã nguồn chạy độc lập

Lưu chương trình sau thành `HigherOrderPricingDemo.java` và chạy với **Java 17 trở lên**.

```java
import java.util.List;
import java.util.Objects;

public final class HigherOrderPricingDemo {

    private HigherOrderPricingDemo() {}

    // Dữ liệu đầu vào được xác thực, không mang I/O.
    public record Line(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid line"
                );
            }
        }

        public long amountVnd() {
            return Math.multiplyExact(
                    unitPriceVnd, (long) quantity
            );
        }
    }

    // Copy container để nguồn mutable của caller
    // không đổi cấu trúc giỏ đã tạo.
    public record Basket(List<Line> lines) {
        public Basket {
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);

            if (lines.isEmpty()) {
                throw new IllegalArgumentException(
                        "Basket must not be empty"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long discountVnd,
            long shippingVnd,
            long totalVnd
    ) {}

    // Callback 1: cung cấp MỨC GIẢM, không phải
    // số tiền cuối sau khi giảm.
    @FunctionalInterface
    public interface DiscountRule {
        long discountVnd(long subtotalVnd);
    }

    // Callback 2: phí giao hàng dựa vào số tiền
    // SAU GIẢM và tổng số đơn vị.
    @FunctionalInterface
    public interface ShippingRule {
        long feeVnd(long afterDiscountVnd, long units);
    }

    // HOF: thuật toán ổn định, hai hành vi
    // được truyền vào và phải tuân thủ contract.
    public static Quote quote(
            Basket basket,
            DiscountRule discountRule,
            ShippingRule shippingRule
    ) {
        Objects.requireNonNull(basket, "basket");
        Objects.requireNonNull(
                discountRule, "discountRule"
        );
        Objects.requireNonNull(
                shippingRule, "shippingRule"
        );

        long subtotal = 0L;
        long units = 0L;

        for (Line line : basket.lines()) {
            subtotal = Math.addExact(
                    subtotal,
                    line.amountVnd()
            );

            units = Math.addExact(
                    units,
                    (long) line.quantity()
            );
        }

        long discount =
                discountRule.discountVnd(subtotal);

        if (discount < 0L || discount > subtotal) {
            throw new IllegalArgumentException(
                    "Discount exceeds allowed range"
            );
        }

        long afterDiscount = Math.subtractExact(
                subtotal, discount
        );

        long shipping =
                shippingRule.feeVnd(afterDiscount, units);

        if (shipping < 0L) {
            throw new IllegalArgumentException(
                    "Shipping fee must not be negative"
            );
        }

        long total = Math.addExact(
                afterDiscount, shipping
        );

        return new Quote(
                subtotal,
                discount,
                shipping,
                total
        );
    }

    // Một chính sách có tên, có thể truyền
    // bằng method reference.
    public static long tenPercentDiscount(
            long subtotalVnd
    ) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "Negative subtotal"
            );
        }
        // Chính sách làm tròn xuống theo VND.
        return subtotalVnd / 10L;
    }

    // Factory trả về một hành vi có cấu hình.
    public static ShippingRule freeFrom(
            long thresholdVnd,
            long standardFeeVnd
    ) {
        if (thresholdVnd < 0L ||
                standardFeeVnd < 0L) {
            throw new IllegalArgumentException(
                    "Invalid shipping settings"
            );
        }

        // Capture hai GIÁ TRỊ primitive bất biến.
        return (afterDiscount, units) ->
                afterDiscount >= thresholdVnd
                        ? 0L
                        : standardFeeVnd;
    }

    public static void main(String[] args) {
        Basket basket = new Basket(List.of(
                new Line("BOOK", 100_000L, 2),
                new Line("PEN", 40_000L, 1)
        ));

        DiscountRule member =
                HigherOrderPricingDemo::tenPercentDiscount;

        DiscountRule noDiscount =
                subtotal -> 0L;

        ShippingRule shipping =
                freeFrom(300_000L, 30_000L);

        Quote memberQuote = quote(
                basket, member, shipping
        );

        Quote regularQuote = quote(
                basket, noDiscount, shipping
        );

        System.out.println(memberQuote);
        // Quote[subtotalVnd=240000,
        // discountVnd=24000,
        // shippingVnd=30000, totalVnd=246000]

        System.out.println(regularQuote);
        // Quote[subtotalVnd=240000,
        // discountVnd=0,
        // shippingVnd=30000, totalVnd=270000]

        Basket biggerBasket = new Basket(List.of(
                new Line("BOOK", 100_000L, 3),
                new Line("PEN", 40_000L, 1)
        ));

        Quote bigMemberQuote = quote(
                biggerBasket, member, shipping
        );

        System.out.println(bigMemberQuote);
        // Quote[subtotalVnd=340000,
        // discountVnd=34000,
        // shippingVnd=0, totalVnd=306000]

        // Một hành vi vận chuyển khác mà KHÔNG
        // sửa thuật toán quote().
        ShippingRule fixedShipping =
                (afterDiscount, units) -> 15_000L;

        Quote fixedFeeQuote = quote(
                basket, member, fixedShipping
        );

        System.out.println(fixedFeeQuote.totalVnd());
        // 231000
    }
}
```

### 12.2. Tại sao `quote` là hàm bậc cao?

`quote` nhận **hai tham số có khả năng được gọi như hàm**:

```java
DiscountRule discountRule
ShippingRule shippingRule
```

Nó không biết người dùng tên gì, phương thức vận chuyển nào đang chạy hoặc các chiến dịch hiện tại. Nó chỉ biết **hợp đồng**:

```text
discountRule(subtotal) -> amountDiscount
shippingRule(afterDiscount, units) -> shippingFee
```

Khi tạo chính sách mới:

```java
DiscountRule twentyPercent =
        subtotal -> subtotal / 5L;
```

không phải sửa nội dung `quote`. Lời gọi quyết định ghép chính sách nào với chính sách nào.

### 12.3. Vì sao phần tính báo giá có thể thuần?

Theo hợp đồng của ví dụ:

- `Basket` đã phòng vệ danh sách; `Line` chỉ chứa `String` và primitive.
- `quote` không ghi dữ liệu hoặc truy cập môi trường.
- `tenPercentDiscount` chỉ tính từ `subtotal`.
- `freeFrom` capture hai giá trị primitive, không đọc clock hoặc cấu hình toàn cục.
- `Quote` chỉ chứa giá trị primitive và bất biến.

Do đó, với **cùng giỏ và hai callback thuần tuân thủ hợp đồng**, kết quả có cùng giá trị.

**Điều kiện quan trọng:** `quote` có thể bị sử dụng với một callback **không thuần**, ví dụ callback đọc tỷ giá động hoặc tăng bộ đếm. Vì thế ta không được phát biểu tuyệt đối rằng “`quote` luôn thuần bất kể callback nào được truyền vào”.

### 12.4. Sao chép phòng vệ và quyền sở hữu

`Basket` dùng `List.copyOf` để tạo danh sách không thể sửa từ caller và từ chối phần tử `null`. Vì `Line` là kiểu giá trị bất biến, không có alias mutable ở bên trong các phần tử.

Tuy nhiên, nếu caller sửa list gốc **đồng thời với lúc tạo Basket**, `List.copyOf` không tự đảm bảo snapshot nguyên tử. Đầu vào mutable dùng chung phải được quản lý quyền sở hữu/đồng bộ trước khi xây mô hình giá trị.

### 12.5. Ý nghĩa số tiền và tràn số

- Phép cộng/nhân dùng `Math.addExact`/`Math.multiplyExact` để phát hiện overflow.
- Chính sách 10% của demo chia nguyên `long`, tương đương **lấy phần nguyên VND**.
- Tổng tiền sau giảm có thể bằng 0, nhưng không âm theo invariant.
- Chi phí vận chuyển có thể làm tổng `long` overflow, nên vẫn dùng `Math.addExact`.
- Ví dụ chưa xử lý thuế, giảm giá chồng nhau, đa tiền tệ, đối soát catalog, hay quy tắc làm tròn phức tạp.

Một logic thuần vẫn có thể **sai nghiệp vụ** nếu dùng subtotal trước giảm để xét miễn phí vận chuyển trong khi yêu cầu xét sau giảm. Vì vậy hợp đồng phải nói rõ **thứ tự áp dụng chính sách**.

## 13. Nhiều cách truyền cùng một hành vi

Với `DiscountRule`:

### 13.1. Lambda

```java
DiscountRule noDiscount =
        subtotal -> 0L;
```

Dùng khi hành vi ngắn, rõ ngay tại chỗ.

### 13.2. Method reference

```java
DiscountRule member =
        HigherOrderPricingDemo::tenPercentDiscount;
```

Dùng khi hành vi đã có **method có tên rõ**, thuận lợi cho test, stack trace và tái sử dụng.

### 13.3. Một class chiến lược

```java
final class FixedAmountDiscount
        implements HigherOrderPricingDemo.DiscountRule {

    private final long amountVnd;

    FixedAmountDiscount(long amountVnd) {
        if (amountVnd < 0L) {
            throw new IllegalArgumentException(
                    "Negative discount"
            );
        }

        this.amountVnd = amountVnd;
    }

    @Override
    public long discountVnd(long subtotalVnd) {
        return Math.min(subtotalVnd, amountVnd);
    }
}
```

Sử dụng:

```java
DiscountRule voucher = new FixedAmountDiscount(25_000L);
```

Class có tên phù hợp khi chính sách:

- Có nhiều dữ liệu cấu hình được xác thực.
- Được tái sử dụng ở nhiều nơi.
- Cần tài liệu/hợp đồng riêng.
- Có biến thể do dependency injection cung cấp.

**Đối tượng strategy và higher-order function không đối lập.** Java truyền đối tượng của functional interface như tham số; lambda và class chỉ là các cách hiện thực hành vi.

### 13.4. Factory tạo hàm

```java
ShippingRule threshold =
        HigherOrderPricingDemo.freeFrom(
                300_000L, 30_000L
        );
```

Factory là một hàm bậc cao vì nó **trả về hành vi**. Những giá trị cấu hình được kiểm tra một lần trước khi callback được dùng nhiều lần.

## 14. Hợp thành hành vi thay vì tạo nhánh mới

Giả sử chuẩn hóa mã SKU qua hai bước:

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> strip =
        String::strip;

Function<String, String> uppercase =
        s -> s.toUpperCase(Locale.ROOT);

Function<String, String> normalize =
        strip.andThen(uppercase);

System.out.println(normalize.apply(" book ")); // BOOK
```

`andThen` cho phép ghép nhiều phép biến đổi:

\[
(g \circ f)(x)=g(f(x))
\]

Ở trên, `normalize = uppercase ∘ strip`.

### 14.1. `andThen` khác `compose` ở thứ tự

```java
Function<String, String> first =
        strip.andThen(uppercase);

Function<String, String> second =
        uppercase.compose(strip);
```

Cả hai cùng thực hiện `strip` rồi `uppercase`. Nhưng:

```java
Function<String, String> wrongOrder =
        uppercase.andThen(strip);
```

với một số phép biến đổi, việc đổi thứ tự có thể cho kết quả khác. Đừng giả định mọi hàm đều giao hoán.

### 14.2. Thành phần phải khớp kiểu

Nếu:

```java
Function<String, Integer> length =
        String::length;

Function<Integer, Boolean> even =
        n -> n % 2 == 0;
```

thì:

```java
Function<String, Boolean> evenLength =
        length.andThen(even);
```

Một phép biến đổi tạo `Integer` và phép tiếp theo nhận `Integer`, nên hợp thành hợp lệ.

Không phải mọi callback có thể ghép bằng `Function.andThen`; ví dụ `Predicate<T>` có các phép kết hợp boolean chuyên biệt, còn `Consumer<T>` có `andThen` để chạy hai action theo thứ tự.

### 14.3. Luật hợp thành chỉ dễ suy luận với callback thuần

Nếu `f` và `g` là các hàm thuần trên miền đầu vào và **không làm thay đổi môi trường**, ta dễ kiểm tra:

```text
identity.andThen(f)  ~ f
f.andThen(identity)  ~ f
f.andThen(g).andThen(h) ~ f.andThen(g.andThen(h))
```

Dấu `~` ở đây chỉ **tương đương về giá trị trong miền hợp lệ**. Trong Java thật, ngoại lệ, đối tượng mutable và side effect có thể khiến cách quan sát khác đi. Một phép đo hiệu năng hoặc test về stack trace cũng không nhất thiết giống nhau nếu tạo thêm lớp callback.

Hãy dùng **quy luật đại số để hướng dẫn thiết kế**, không tự động coi mọi refactor đều bảo toàn toàn bộ hành vi của chương trình bất kỳ.

## 15. Callback có thể phụ thuộc dữ liệu ngữ cảnh

Một hành vi giảm giá theo số lượng có thể cần **hơn một đầu vào**:

```java
@FunctionalInterface
interface DiscountByUnits {
    long discountVnd(long subtotalVnd, long units);
}
```

Lúc này, không nên ép số lượng vào một biến global để giữ chữ ký một tham số:

```java
// Phác họa không khuyến nghị:
DiscountRule impure =
        subtotal -> currentCart.totalUnits() >= 10
                ? subtotal / 10
                : 0;
```

Nếu `currentCart` có thể đổi, cùng subtotal có thể dẫn tới kết quả khác. Hơn nữa, người đọc không thấy phụ thuộc số lượng trong chữ ký.

Có hai giải pháp hợp lý:

1. **Mở rộng callback để nhận dữ liệu cần thiết**.
2. **Tạo policy từ một snapshot cấu hình** nếu điều kiện không thay đổi trong vòng đời callback.

Ví dụ:

```java
DiscountByUnits bulkDiscount =
        (subtotal, units) ->
                units >= 10L ? subtotal / 10L : 0L;
```

Đây là một callback thuần từ hai giá trị. Nếu ứng dụng cần ngày, khu vực hay loại khách, cân nhắc một `PricingContext` bất biến thay vì thêm quá nhiều tham số primitive rời rạc.

### 15.1. Đừng capture cả đối tượng mutable chỉ vì lambda cho phép

```java
final class MutablePolicy {
    int discountPercent;
}

MutablePolicy policy = new MutablePolicy();
policy.discountPercent = 10;

DiscountRule captured = subtotal ->
        subtotal * policy.discountPercent / 100L;

policy.discountPercent = 30;

// captured giờ dùng 30%, dù không hề thay biến 'captured'.
```

Biến `policy` là tham chiếu *effectively final*, nhưng **đối tượng mà nó trỏ tới vẫn mutable**. Java chỉ cấm việc lambda capture một biến local bị gán lại trái quy tắc, không biến **trạng thái bên trong object** thành bất biến.

Nếu cần cố định chính sách:

```java
int percentSnapshot = policy.discountPercent;

DiscountRule stable =
        subtotal -> java.math.BigInteger
                .valueOf(subtotal)
                .multiply(java.math.BigInteger.valueOf(percentSnapshot))
                .divide(java.math.BigInteger.valueOf(100))
                .longValueExact();
```

Đoạn này minh họa việc capture một giá trị primitive. Cần xác thực `percentSnapshot` trong `[0,100]` và subtotal không âm theo domain trước khi dùng ở sản phẩm thật.

## 16. Chọn giữa truyền cấu hình và truyền chiến lược

Một decision table:

| Bài toán | API thường đủ rõ | Lý do |
| --- | --- | --- |
| Giảm theo một tỷ lệ duy nhất | `discount(amount, percent)` | Công thức không thay đổi |
| Chọn nhiều cách tính giảm | `discount(amount, DiscountRule)` | Bản thân thuật toán thay đổi |
| Lọc danh sách theo điều kiện | `filter(source, Predicate)` | Luật chọn là hành vi |
| Sắp xếp nhiều tiêu chí | `sorted(Comparator)` | JDK đã có abstraction |
| Đọc fallback khi thiếu | `orElseGet(Supplier)` | Trì hoãn một phép tính |
| Ghi thông báo sau xử lý | `Consumer/NotificationPort` tại shell | Đây là hiệu ứng, không phải mapper thuần |
| Phân nhánh đúng ba loại cố định | `switch(enum)` | Tập trường hợp đóng, dễ kiểm soát |
| Nhiều trạng thái nghiệp vụ cần exhaustiveness | `sealed interface` + `switch/if` | Loại biến thể có thể quan trọng hơn callback |
| Một biến thể duy nhất không có kế hoạch mở rộng | Phép tính trực tiếp | Tránh abstraction sớm |

**Hàm bậc cao là công cụ phân tách biến thể, không phải lệnh cấm `if`.**

### 16.1. Khi một `switch` tốt hơn

Nếu hệ thống phải bảo đảm chỉ có ba phương thức thanh toán đã được kiểm duyệt, enum và `switch` có thể:

- Dễ audit toàn bộ trường hợp.
- Hạn chế caller tự đưa thuật toán tùy ý.
- Giúp compiler hỗ trợ kiểm tra đầy đủ nhánh.
- Khiến chính sách an ninh/tài chính tập trung tại một chỗ.

Chuyển sang `Function<Payment,Boolean>` chỉ vì “open for extension” có thể làm **mất khả năng kiểm soát ai được thay đổi hành vi**.

Giải pháp thực dụng là **chọn một strategy từ danh sách được cho phép ở boundary**, sau đó truyền strategy ấy vào lõi.

## 17. Biến một `switch` thành strategy có kiểm soát

Ví dụ vẫn giữ enum làm **đầu vào chọn chính sách**:

```java
enum MemberTier {
    REGULAR,
    SILVER,
    GOLD
}

static HigherOrderPricingDemo.DiscountRule ruleFor(
        MemberTier tier
) {
    return switch (tier) {
        case REGULAR -> subtotal -> 0L;
        case SILVER -> subtotal -> subtotal / 20L;
        case GOLD -> subtotal -> subtotal / 10L;
    };
}
```

Sau đó:

```java
Quote result = HigherOrderPricingDemo.quote(
        basket,
        ruleFor(tier),
        shippingRule
);
```

Đây là phác họa nơi `Quote`, `basket`, `tier` và `shippingRule` là kiểu/giá trị từ ví dụ chính.

**Điều gì được cải thiện?**

- `switch` chỉ nằm ở **điểm chọn hành vi**.
- `quote` không phải chứa nhánh loại thành viên.
- Dễ kiểm thử `ruleFor` theo từng tier và kiểm thử `quote` với callback giả lập.

**Điều gì không biến mất?** Hệ thống vẫn cần một cơ chế đáng tin để biết tier hợp lệ. Nếu tier là thông tin phân quyền/ưu đãi, không được tin giá trị do client tự khai.

### 17.1. Strategy registry

Một registry có thể ánh xạ tên chính sách đã được chấp thuận sang strategy:

```java
Map<MemberTier, DiscountRule> rules = Map.of(
        MemberTier.REGULAR, subtotal -> 0L,
        MemberTier.SILVER, subtotal -> subtotal / 20L,
        MemberTier.GOLD, subtotal -> subtotal / 10L
);
```

Dùng `rules.get(tier)` phải xử lý trường hợp thiếu khóa rõ ràng; không dùng `null` như một chính sách hợp lệ.

Cần đặc biệt lưu ý **không nhận mã Java hoặc biểu thức tùy ý từ người dùng rồi thực thi nó thành lambda**. Strategy là **mã có quyền thực thi trong ứng dụng**; chọn từ một tập đã được xây dựng/kiểm duyệt, không coi nó là dữ liệu text vô hại.

## 18. Callback là một dependency: tính thuần mang tính điều kiện

Một higher-order function có thể có thân rất sạch:

```java
static long apply(
        long amount,
        LongUnaryOperator rule
) {
    return rule.applyAsLong(amount);
}
```

Nhưng nếu caller truyền:

```java
AtomicInteger calls = new AtomicInteger();

LongUnaryOperator withSideEffect = amount -> {
    calls.incrementAndGet();
    return amount / 10L;
};
```

thì mỗi lời gọi `apply` cũng gây effect thông qua callback.

Điều đó có ba hệ quả:

1. **Độ thuần của HOF phụ thuộc callback** nếu HOF thực sự gọi callback.
2. **Không được dựa vào số lần gọi callback để làm nghiệp vụ phụ** trừ khi hợp đồng công khai bảo đảm điều đó.
3. **Tối ưu hóa như memoization/parallelism/retry** chỉ an toàn về hiệu ứng khi chính sách và cách gọi callback được thiết kế tương ứng.

### 18.1. Không đưa I/O vào callback chỉ để tránh tham số dữ liệu

Ví dụ không nên:

```java
DiscountRule fromDatabase = subtotal -> {
    int percent = repository.currentDiscountPercent();
    return subtotal * percent / 100L;
};
```

Đây là phác họa với `repository` do ứng dụng cung cấp. Lõi báo giá giờ âm thầm phụ thuộc database và thời điểm tra cứu. Nếu hệ thống retry hoặc test chạy lại, kết quả có thể thay đổi theo trạng thái ngoài.

Tốt hơn:

```java
int percent = repository.currentDiscountPercent();
DiscountRule rule = validatedPercentageRule(percent);

Quote quote = HigherOrderPricingDemo.quote(
        basket, rule, shippingRule
);
```

Đoạn này là phác họa: `validatedPercentageRule` do ứng dụng tự định nghĩa, cần kiểm tra tỷ lệ và tránh overflow. **Lấy dữ liệu bên ngoài ở shell, dựng hành vi thuần từ snapshot**.

## 19. Hợp đồng lỗi và kiểm soát kết quả của callback

Một callback do caller cung cấp có thể trả một mức giảm không hợp lệ:

```java
DiscountRule invalid =
        subtotal -> subtotal + 1L;
```

Nếu `quote` tin kết quả mù quáng, tổng sau giảm có thể âm, phát sinh sai dữ liệu.

Vì vậy ví dụ chính kiểm tra:

```java
if (discount < 0L || discount > subtotal) {
    throw new IllegalArgumentException(...);
}
```

Tương tự, một `ShippingRule` có thể trả phí âm. Lõi chịu trách nhiệm **bảo vệ bất biến của giá trị kết quả**, dù caller đã cung cấp strategy.

### 19.1. Callback có thể ném exception

```java
DiscountRule failing =
        subtotal -> {
            throw new IllegalStateException(
                    "Rule not configured"
            );
        };
```

HOF gọi callback sẽ gặp exception đó. Cần xác định:

- Exception có được lan truyền?
- Có cần chuyển thành một kiểu lỗi nghiệp vụ có tên?
- Có cần rollback effect nào đã xảy ra trước đó?
- Có cần retry không?

Với **pure core**, thường không nên `catch (Exception)` rồi trả `0` hay một khoản giảm mặc định, vì như thế có thể che lỗi cấu hình thành kết quả thành công giả.

### 19.2. Checked exception trong functional interface chuẩn

`Function.apply`, `Predicate.test` và `Supplier.get` trong JDK không khai báo checked exception. Nếu callback cần `IOException`, phải xử lý tại ranh giới, hoặc định nghĩa một interface chuyên biệt khai báo throws nếu phù hợp.

Không nên biến mọi lỗi đọc network thành `Optional.empty()` chỉ để ép cho vừa `Function<T,R>`. Điều đó làm mất phân biệt giữa **không tìm thấy** và **hạ tầng thất bại**.

## 20. Hợp thành nhiều chính sách giảm giá: cần quy tắc rõ

Một mong muốn là kết hợp hai mức giảm theo thứ tự:

```java
DiscountRule first =
        subtotal -> subtotal / 10L;

DiscountRule second =
        subtotal -> subtotal / 20L;
```

**Không thể** chỉ cộng hai callback mà mặc định đã đúng nghiệp vụ. Có nhiều nghĩa khác nhau:

- Cộng hai mức giảm tính trên **subtotal ban đầu**.
- Áp dụng lần lượt: giảm 10% rồi giảm 5% trên **giá trị còn lại**.
- Chỉ chọn **mức giảm lớn nhất**.
- Giới hạn tổng mức giảm bằng một ngưỡng hoặc voucher.

Hai cách “10% + 5%” và “10% rồi 5%” cho kết quả khác:

```text
Subtotal 100000

Cộng trên subtotal ban đầu:
  10000 + 5000 = 15000  → còn 85000

Áp dụng lần lượt:
  giảm 10000 → còn 90000
  giảm tiếp 4500 → còn 85500
```

Chỉ khi **hợp đồng business định nghĩa rõ** cách kết hợp mới nên xây một higher-order composer cho discount.

### 20.1. Một composer có tên rõ và kiểm tra giới hạn

```java
static DiscountRule maxOf(
        DiscountRule a,
        DiscountRule b
) {
    Objects.requireNonNull(a, "a");
    Objects.requireNonNull(b, "b");

    return subtotal -> {
        long left = a.discountVnd(subtotal);
        long right = b.discountVnd(subtotal);

        if (left < 0 || left > subtotal ||
                right < 0 || right > subtotal) {
            throw new IllegalArgumentException(
                    "Invalid discount result"
            );
        }

        return Math.max(left, right);
    };
}
```

Đây là đoạn có `DiscountRule` và `Objects` từ ví dụ chính. Nó trả **một hành vi mới** thực hiện hai chính sách rồi chọn mức giảm lớn hơn.

Không phải mọi tình huống đều nên gọi cả hai callback. Nếu callback có tác dụng phụ hoặc chi phí I/O, composer này có hành vi khác một cơ chế short-circuit. Khi yêu cầu pure policy, việc gọi cả hai là dễ suy luận hơn.

## 21. Kiểm thử một HOF theo hai lớp

Cần hai loại test:

1. **Test quy trình chung**: với policy có kết quả xác định, hàm tính subtotal, validate, áp dụng discount, fee và total đúng.
2. **Test chính sách**: với những đầu vào cụ thể, từng callback trả mức giảm/phí đúng và không phụ thuộc trạng thái ẩn.

### 21.1. Test quy trình không cần biết mọi tier

Nếu `quote` dùng `DiscountRule`, ta có thể kiểm tra bằng một callback đơn giản:

```java
DiscountRule fixed = subtotal -> 10_000L;
```

Với giỏ 200.000 VND, ta biết chính xác mức giảm. Không cần tạo user VIP hoặc cấu hình kỳ nghỉ chỉ để kiểm thử phép trừ.

### 21.2. Test chính sách độc lập

```java
assertEquals(
        24_000L,
        HigherOrderPricingDemo.tenPercentDiscount(
                240_000L
        )
);
```

Với `ShippingRule` tạo từ `freeFrom(300_000, 30_000)`, kiểm tra đúng ranh giới:

```text
afterDiscount = 299999 → fee = 30000
afterDiscount = 300000 → fee = 0
afterDiscount = 300001 → fee = 0
```

Cách tách này làm phản ví dụ nhỏ hơn và giúp phân biệt lỗi trong **công thức policy** với lỗi trong **luồng áp dụng policy**.

## 22. Bộ kiểm thử JUnit 5 đầy đủ

Đặt `HigherOrderPricingDemo.java` trong nguồn chính và mã sau vào `HigherOrderPricingDemoTest.java` thuộc nguồn test có JUnit Jupiter.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class HigherOrderPricingDemoTest {

    private static HigherOrderPricingDemo.Basket smallBasket() {
        return new HigherOrderPricingDemo.Basket(List.of(
                new HigherOrderPricingDemo.Line(
                        "BOOK", 100_000L, 2
                ),
                new HigherOrderPricingDemo.Line(
                        "PEN", 40_000L, 1
                )
        ));
    }

    private static final HigherOrderPricingDemo.ShippingRule
            STANDARD_SHIPPING =
                    HigherOrderPricingDemo.freeFrom(
                            300_000L, 30_000L
                    );

    @Test
    void memberDiscountAndShippingAreApplied() {
        var quote = HigherOrderPricingDemo.quote(
                smallBasket(),
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        assertEquals(
                new HigherOrderPricingDemo.Quote(
                        240_000L, 24_000L,
                        30_000L, 246_000L
                ),
                quote
        );
    }

    @Test
    void differentPolicyChangesResultNotAlgorithm() {
        var member = HigherOrderPricingDemo.quote(
                smallBasket(),
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        var regular = HigherOrderPricingDemo.quote(
                smallBasket(),
                subtotal -> 0L,
                STANDARD_SHIPPING
        );

        assertEquals(246_000L, member.totalVnd());
        assertEquals(270_000L, regular.totalVnd());
    }

    @Test
    void shippingUsesAmountAfterDiscount() {
        var basket = new HigherOrderPricingDemo.Basket(
                List.of(
                        new HigherOrderPricingDemo.Line(
                                "BAG", 100_000L, 3
                        )
                )
        );

        // Subtotal đạt 300000, nhưng sau giảm chỉ còn 270000.
        var quote = HigherOrderPricingDemo.quote(
                basket,
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        assertEquals(300_000L, quote.subtotalVnd());
        assertEquals(30_000L, quote.discountVnd());
        assertEquals(30_000L, quote.shippingVnd());
        assertEquals(300_000L, quote.totalVnd());
    }

    @Test
    void freeShippingIncludesExactThreshold() {
        var policy =
                HigherOrderPricingDemo.freeFrom(
                        300_000L, 30_000L
                );

        assertEquals(30_000L, policy.feeVnd(299_999L, 1L));
        assertEquals(0L, policy.feeVnd(300_000L, 1L));
        assertEquals(0L, policy.feeVnd(300_001L, 1L));
    }

    @Test
    void policiesAreReplaceableByLambdas() {
        HigherOrderPricingDemo.DiscountRule fixed =
                subtotal -> 10_000L;

        HigherOrderPricingDemo.ShippingRule flatFee =
                (afterDiscount, units) -> 5_000L;

        var quote = HigherOrderPricingDemo.quote(
                smallBasket(),
                fixed,
                flatFee
        );

        assertEquals(
                new HigherOrderPricingDemo.Quote(
                        240_000L, 10_000L,
                        5_000L, 235_000L
                ),
                quote
        );
    }

    @Test
    void invalidDiscountIsRejected() {
        var basket = smallBasket();

        assertThrows(
                IllegalArgumentException.class,
                () -> HigherOrderPricingDemo.quote(
                        basket,
                        subtotal -> subtotal + 1L,
                        STANDARD_SHIPPING
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> HigherOrderPricingDemo.quote(
                        basket,
                        subtotal -> -1L,
                        STANDARD_SHIPPING
                )
        );
    }

    @Test
    void negativeShippingIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> HigherOrderPricingDemo.quote(
                        smallBasket(),
                        subtotal -> 0L,
                        (afterDiscount, units) -> -1L
                )
        );
    }

    @Test
    void basketCopiesMutableInputContainer() {
        List<HigherOrderPricingDemo.Line> source =
                new ArrayList<>();

        source.add(new HigherOrderPricingDemo.Line(
                "BOOK", 100_000L, 2
        ));

        var basket =
                new HigherOrderPricingDemo.Basket(source);

        var before = HigherOrderPricingDemo.quote(
                basket,
                subtotal -> 0L,
                STANDARD_SHIPPING
        );

        source.add(new HigherOrderPricingDemo.Line(
                "PEN", 40_000L, 1
        ));

        var after = HigherOrderPricingDemo.quote(
                basket,
                subtotal -> 0L,
                STANDARD_SHIPPING
        );

        assertEquals(before, after);
        assertEquals(1, basket.lines().size());
    }

    @Test
    void multiplicationOverflowIsNotSilenced() {
        var basket = new HigherOrderPricingDemo.Basket(
                List.of(
                        new HigherOrderPricingDemo.Line(
                                "BIG", Long.MAX_VALUE, 2
                        )
                )
        );

        assertThrows(
                ArithmeticException.class,
                () -> HigherOrderPricingDemo.quote(
                        basket,
                        subtotal -> 0L,
                        STANDARD_SHIPPING
                )
        );
    }

    @Test
    void sameInputAndPurePoliciesGiveSameQuote() {
        var basket = smallBasket();

        var first = HigherOrderPricingDemo.quote(
                basket,
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        var second = HigherOrderPricingDemo.quote(
                basket,
                HigherOrderPricingDemo::tenPercentDiscount,
                STANDARD_SHIPPING
        );

        assertEquals(first, second);
    }
}
```

### 22.1. Bộ test này bao phủ điều gì?

- **Hành vi cố định:** cùng giỏ, cùng policy thuần thì cùng quote.
- **Khả năng thay thế:** đổi discount hoặc shipping không sửa `quote`.
- **Thứ tự nghiệp vụ:** xét miễn phí vận chuyển trên **after-discount**.
- **Ranh giới:** đúng 300.000 VND được miễn phí.
- **Bất biến:** callback không được trả giảm giá vượt subtotal hoặc phí âm.
- **Ownership:** list nguồn không làm đổi `Basket` đã tạo.
- **Số học:** lỗi overflow được phát hiện, không trả kết quả sai âm thầm.

### 22.2. Điều gì chưa được chứng minh?

Test không tự động bảo đảm:

- Mọi callback bên ngoài đều thuần.
- Mọi giảm giá được áp dụng đúng quyền lợi người dùng.
- Catalog hoặc chính sách lấy từ database luôn mới.
- Các callback không có phụ thuộc mutable bí mật.
- Thời gian chạy và chi phí heap đáp ứng sản lượng thật.
- Thứ tự side effect đúng nếu sau này thêm logging hoặc gửi thông báo vào callback.

Cần kết hợp **thiết kế API, code review và integration test tại boundary**.

## 23. Kiểm thử thuộc tính của chính sách

Ngoài các ví dụ có đáp số, một chính sách có thể có **quy luật**:

Với giảm giá 10% và subtotal không âm:

\[
0 \leq discount(s) \leq s
\]

Với miễn phí từ ngưỡng `T`:

\[
s \geq T \Rightarrow shipping(s)=0
\]

Nếu không xét số lượng:

\[
shipping(s,units)=shipping(s,otherUnits)
\]

Quy luật cuối **chỉ đúng cho policy của demo**, không đúng cho một policy thu phí theo trọng lượng/số kiện. Do đó, luôn chỉ ra **tiền đề và miền áp dụng**.

Một test tạo nhiều giá trị:

```java
@Test
void tenPercentDiscountStaysInRange() {
    for (long subtotal = 0L;
         subtotal <= 100_000L;
         subtotal += 997L) {

        long discount =
                HigherOrderPricingDemo.tenPercentDiscount(
                        subtotal
                );

        assertTrue(discount >= 0L);
        assertTrue(discount <= subtotal);
    }
}
```

Đây là ví dụ cho tư duy property test, không phải chứng minh với **mọi** số `long`. Muốn property-based testing có shrinking và dữ liệu sinh đa dạng, có thể dùng một framework phù hợp, nhưng bài này không buộc thêm dependency.

### 23.1. Tính thuần hỗ trợ test nhiều chính sách độc lập

Khi có ba discount và hai shipping rules, ta có thể kiểm tra:

- Từng discount với nhiều subtotal.
- Từng shipping rule với các ngưỡng.
- Một số tổ hợp quan trọng tại `quote`.

Không nhất thiết copy-paste toàn bộ thuật toán báo giá cho **6 tổ hợp** chỉ để test. Phần logic chung chỉ cần kiểm thử một lần ở cấp contract, còn mỗi policy kiểm thử riêng theo đặc tả.

## 24. Kiểm soát chính sách từ phía người dùng

Truyền hành vi không có nghĩa cho người dùng cuối truyền mã nguồn tùy ý vào server.

Một boundary hợp lệ:

```text
HTTP request
    ↓
Xác thực và phân quyền
    ↓
Tải tier/chính sách được cấp từ nguồn tin cậy
    ↓
ruleFor(approvedTier)
    ↓
quote(basket, approvedDiscount, approvedShipping)
    ↓
Ghi kết quả/phản hồi
```

**Chọn callback là một quyết định quyền lực.** Nếu client tự chọn chiến lược “giảm 100%” mà không được server kiểm tra quyền, hệ thống đã chuyển lỗ hổng phân quyền thành một API rất linh hoạt.

Với doanh thu hoặc quyền lợi quan trọng:

- Chỉ chọn rule từ tập đã kiểm duyệt.
- Kiểm tra dữ liệu cấu hình ở nơi tạo policy.
- Kiểm tra giá trị kết quả ở core.
- Theo dõi phiên bản chính sách đã dùng nếu báo giá cần audit/replay.
- Không nhúng I/O lạ trong rule chỉ để callback “linh hoạt”.

### 24.1. Policy snapshot và tính tái hiện

Nếu policy thay theo thời gian, một báo giá có thể cần:

```text
QuoteInput:
    pricedBasketSnapshot
    approvedDiscountVersion
    approvedShippingVersion
    evaluatedAt
```

Đây là cấu trúc khái niệm. Để tái hiện một báo giá cũ, không đủ gọi `ruleFor(currentTier)` nếu chính sách hôm nay đã khác chính sách lúc ấy. Cần lưu **giá trị chính sách hoặc mã phiên bản chính sách đã được chốt**, tùy kiến trúc.

HOF chỉ giúp tách hành vi khỏi pipeline; nó không tự giải quyết audit, quản lý phiên bản hoặc lưu dữ liệu ngoài hệ thống.

## 25. Hiệu năng và tài nguyên

Truyền một lambda có thể tạo thêm một lời gọi gián tiếp, nhưng JVM có khả năng tối ưu hóa nhiều trường hợp qua JIT. **Không nên đoán rằng lambda chậm hơn `if` hay nhanh hơn class strategy trong mọi ứng dụng**.

Những yếu tố thường đáng quan tâm hơn:

- Chi phí thật của policy, nhất là I/O hoặc truy vấn.
- Tần suất tạo closure mới trong vòng lặp.
- Phép tính có boxing/unboxing không?
- Số lần lặp qua collection.
- Phép tính có tạo snapshot quá lớn không?
- Có dùng parallel stream gây overhead lớn hơn công việc?
- Có cần cache policy cấu hình bất biến không?

### 25.1. Primitive functional interfaces giảm boxing

`Function<Long,Long>` làm việc với `Long` đối tượng ở mức generic, còn `LongUnaryOperator` làm việc với `long`. Với đoạn tính toán rất nóng, điều này có thể ảnh hưởng allocation/overhead, nhưng cần đo trong workload thật.

Nếu ứng dụng cần domain type `MoneyVnd` để bảo vệ đơn vị tiền và invariant, **đừng bỏ kiểu miền chỉ để tiết kiệm một phép boxing mà chưa có bằng chứng hiệu năng**.

### 25.2. Không tạo policy có trạng thái ẩn để tiết kiệm cấp phát

Một lập trình viên có thể chọn singleton `DiscountRule` giữ một biến mutable `currentPercent`. Khi nhiều request chạy đồng thời, callback dùng chính sách không nhất quán.

Tốt hơn là **immutable policy configuration** và tạo/chọn strategy phù hợp tại ranh giới. Đo allocation trước khi tối ưu. **Tính đúng và khả năng suy luận** là các yêu cầu, không phải chi phí có thể bỏ qua.

## 26. Các nhầm lẫn thường gặp

**“Hàm bậc cao là hàm có nhiều tham số.”** Không. Nó nhận/trả **hàm hoặc hành vi callable**, bất kể số tham số.

**“Truyền một enum là truyền hành vi.”** Enum là **dữ liệu lựa chọn**; hành vi vẫn có thể hard-code trong `switch`. Truyền `DiscountRule` mới là truyền phép tính có thể gọi.

**“Mọi `switch` đều là code smell.”** Không. Tập biến thể đóng và yêu cầu exhaustive checking có thể phù hợp hơn strategy mở.

**“Chỉ cần truyền `int percent` cũng nên dùng `Function`.”** Không nếu công thức duy nhất và không thay đổi. Dữ liệu đơn giản thường rõ hơn.

**“Java lambda tự bảo đảm pure.”** Không. Lambda có thể đọc clock, ghi DB, sửa `AtomicInteger` hoặc capture đối tượng mutable.

**“Functional interface có `@FunctionalInterface` tức là không có side effect.”** Không. Annotation chỉ kiểm tra số abstract methods theo tiêu chí SAM, không kiểm tra tính thuần.

**“`Predicate.and` gọi cả hai predicate trong mọi trường hợp.”** Không. Nó short-circuit theo kết quả predicate đầu.

**“`Supplier` luôn lazy và được cache sau lần đầu.”** Không. `Supplier.get` chạy khi caller gọi và mỗi lần có thể tính lại; API dùng supplier quyết định **khi nào** gọi.

**“`orElse(expensive())` chỉ gọi expensive khi empty.”** Không. Đối số được tính trước; cần `orElseGet` nếu muốn trì hoãn.

**“`Consumer` là mapper thuần.”** Không. Consumer biểu diễn action `void`, thường được dùng ở ranh giới hiệu ứng.

**“Dùng `Function<Object,Object>` là linh hoạt tối đa nên luôn tốt.”** Không. Nó làm mất thông tin về đơn vị, đầu vào/đầu ra và invariant.

**“Lambda capture biến effectively final tức là object bên trong bất biến.”** Sai. Tham chiếu không bị gán lại không ngăn setter hoặc thay đổi collection.

**“Thêm policy vào quote khiến quote tự động thuần.”** Không nếu policy được truyền có side effect hoặc phụ thuộc ẩn.

**“Có thể bỏ mọi kiểm tra vì caller đã cung cấp callback.”** Không. Core vẫn phải bảo vệ hợp đồng về mức giảm và phí.

**“Có thể hợp thành hai giảm giá bằng `andThen` mà không nghĩ tới thứ tự.”** Không. Cần phân biệt mức giảm và số tiền còn lại, các quy tắc cộng/chồng giảm và làm tròn.

**“Một method reference luôn dễ hiểu hơn lambda.”** Không. Nếu tên method mơ hồ hoặc logic phụ thuộc trạng thái của receiver, method reference cũng có thể khó theo dấu.

**“Strategy pattern và HOF là hai mô hình loại trừ nhau.”** Không. Trong Java, strategy có thể được biểu diễn bằng functional interface và truyền như một hàm.

**“Truyền policy từ client nghĩa là client được quyền quyết định khuyến mãi.”** Không. Boundary phải kiểm soát quyền, nguồn cấu hình và policy nào được chấp nhận.

**“Hàm thuần nghĩa là luôn không cần xử lý lỗi.”** Không. Một phép tính thuần vẫn cần kiểm tra miền hợp lệ và overflow.

**“Càng nhiều callback càng tái sử dụng tốt.”** Không. Abstraction chỉ có giá trị khi giảm trùng lặp thật và làm hợp đồng rõ hơn.

## 27. Quy trình refactor từ nhánh cố định sang truyền hành vi

### Bước 1 — Xác định phần không đổi

Viết ra các bước chung:

```text
Validate basket
→ calculate subtotal
→ calculate discount
→ calculate after-discount
→ calculate shipping
→ build Quote
```

Không nên đưa từng dòng thành một callback riêng nếu chúng không phải điểm biến thể.

### Bước 2 — Xác định phần thực sự biến đổi

Tạo bảng:

| Bước | Biến thể thực tế | Có đáng nhận callback? |
| --- | --- | --- |
| Tính subtotal | Công thức chung | Thường không |
| Giảm giá | Không giảm, 10%, voucher | Có |
| Phí ship | Cố định, miễn phí theo ngưỡng | Có |
| Kiểm tra mức giảm hợp lệ | Hợp đồng chung | Không |
| Kiểm tra phí không âm | Hợp đồng chung | Không |
| Ghi audit log | Hiệu ứng cần điều phối | Ở shell, không phải discount callback |

Đây là cách tránh “dependency injection mọi toán tử”.

### Bước 3 — Đặt tên và chữ ký callback

```java
long discountVnd(long subtotalVnd);
long feeVnd(long afterDiscountVnd, long units);
```

Tên phải nói rõ **đơn vị và thời điểm**. Tránh `apply(x)` nếu người đọc không biết `x` là subtotal trước hay sau giảm.

### Bước 4 — Viết test đặc trưng hành vi cũ

Trước khi refactor `switch`, lưu những kết quả hiện tại và những trường hợp biên:

- Không giảm giá.
- Giảm theo từng tier.
- Tổng đúng ngưỡng.
- Tổng chưa/đã đạt ngưỡng.
- Giỏ rỗng.
- Giá trị tràn.
- Lỗi catalog không bị đổi thành vắng mặt.

Nếu behavior cũ có bug, phải xác định **thay đổi chủ đích** hay **giữ để refactor riêng**, tránh vô tình thay đổi cả chức năng và cấu trúc trong cùng một bước.

### Bước 5 — Chuyển một nhánh thành strategy

Ví dụ từ:

```java
switch (mode) { ... }
```

thành:

```java
DiscountRule selected = ruleFor(mode);
```

Giữ `switch` nhỏ tại điểm chọn policy; không cần xóa nó hoàn toàn.

### Bước 6 — Tách nguồn dữ liệu ngoài khỏi policy

Nếu rule cần phần trăm từ database, đọc một lần ở boundary, xác thực và tạo rule từ **giá trị snapshot**. Không nhúng repository/clock vào callback tính tiền.

### Bước 7 — Kiểm tra invariant và đường lỗi

Bảo đảm callback không trả giảm giá âm, giảm vượt subtotal hoặc phí âm. Nếu callback lỗi, không được biến lỗi hạ tầng thành một khoản giảm mặc định hợp lệ.

### Bước 8 — Đo độ rõ và chi phí

Sau refactor, người đọc có giải thích được:

- Chọn rule ở đâu?
- Rule nào được dùng?
- Giỏ và policy được xác thực ở đâu?
- Tác dụng phụ xảy ra khi nào?
- Có thể unit test quote mà không dựng database không?

Nếu câu trả lời rõ hơn và hành vi không bị thay đổi ngoài chủ đích, việc truyền hành vi đã mang lại giá trị.

## 28. Bài tập vận dụng

### Bài 1 — Nhận diện higher-order function

Cho các chữ ký:

```java
long apply(long amount, LongUnaryOperator rule);
long discount(long amount, int percent);
Predicate<String> nonBlankRule();
long sum(long a, long b);
```

Hàm nào bậc cao vì **nhận** hành vi? Hàm nào bậc cao vì **trả** hành vi? Giải thích vì sao `discount(amount, percent)` không phải HOF chỉ vì có hai tham số.

### Bài 2 — Refactor `switch` giảm giá

Từ `DiscountMode.NONE/MEMBER/PARTNER`, viết `ruleFor` trả `DiscountRule` tương ứng 0%, 10% và 20%. Viết test so sánh mức giảm cũ với mức giảm mới trên các subtotal hợp lệ, đặc biệt 0, 1 và 200.000 VND.

### Bài 3 — Truyền cấu hình hay hành vi?

Một chức năng chỉ hỗ trợ phí ship `baseFee + distanceKm × rate`, trong đó chỉ `rate` thay đổi. Bạn chọn một tham số `rate` hay `ShippingRule`? Nếu ngày mai có đối tác thu phí theo trọng lượng thay vì khoảng cách, điều gì thay đổi trong lựa chọn?

### Bài 4 — Predicate kết hợp

Tạo danh sách sản phẩm và chọn:

1. Giá không vượt 100.000 VND.
2. SKU không rỗng.
3. Còn hàng.

Viết các `Predicate<Product>` riêng rồi dùng `and` để kết hợp. Viết test với một sản phẩm không có SKU và giải thích thứ tự áp dụng nếu một predicate có thể ném exception khi giá trị null.

### Bài 5 — Comparator như strategy

Từ một danh sách `Product`, viết hai comparator: theo giá tăng dần và theo tồn kho giảm dần. Thêm `thenComparing(Product::sku)` để xử lý trường hợp bằng nhau. Giải thích vì sao comparator không nên đọc tồn kho mutable có thể đổi trong lúc sort.

### Bài 6 — Supplier fallback

Viết:

```java
String chooseName(
        Optional<String> nickname,
        Supplier<String> fallback
);
```

Dùng `orElseGet`. Tạo `AtomicInteger` để kiểm tra fallback không được gọi khi nickname present và được gọi một lần khi empty **trong implementation của hàm này**. Vì sao không nên suy ra mọi `Supplier` đều memoized?

### Bài 7 — Chọn interface phù hợp

Với các trường hợp sau, chọn một interface trong JDK hoặc interface miền:

- Chuyển `String` thành `Integer`.
- Kiểm tra SKU hợp lệ.
- Kết hợp hai số tiền.
- Sắp xếp hóa đơn.
- Gửi notification.
- Tính mức giảm với subtotal và units.

Giải thích khi nào dùng `Function` tổng quát và khi nào cần interface có tên miền.

### Bài 8 — Tính báo giá không giảm giá

Dùng `HigherOrderPricingDemo.quote` với `subtotal -> 0L` và `freeFrom(300_000L, 30_000L)`. Dự đoán báo giá giỏ hai BOOK và một PEN. Viết JUnit test kiểm tra toàn bộ record.

### Bài 9 — Đổi chỉ một chính sách

Giữ nguyên `Basket` và `DiscountRule` thành viên; thay `ShippingRule` từ miễn phí theo ngưỡng sang phí cố định 15.000 VND. Kiểm tra `subtotal` và `discount` không đổi, chỉ `shipping` và `total` đổi.

### Bài 10 — Bảo vệ invariant

Tạo `DiscountRule` trả:

1. `-1L`.
2. `subtotal + 1L`.
3. `0L`.
4. `subtotal`.

Dự đoán nhánh nào bị từ chối, nhánh nào thành công. Viết test cho `shippingRule` trả `-1L`. Vì sao không nên bỏ kiểm tra trong core?

### Bài 11 — Chính sách giảm theo số lượng

Viết interface `DiscountByUnits` nhận subtotal và units. Tạo rule giảm 10% khi units từ 10 trở lên. Giải thích vì sao capture một `MutableCart` dùng chung có thể làm kết quả không xác định theo input tường minh.

### Bài 12 — Closure và snapshot

Tạo một `MutablePolicy` chứa `discountPercent`. Tạo lambda capture object ấy, thay percent rồi gọi lại. So sánh với lambda capture `int percentSnapshot`. Phân tích điều gì được Java bảo đảm bởi *effectively final*, điều gì không được bảo đảm.

### Bài 13 — Hợp thành hàm chuỗi

Tạo ba phép:

```java
Function<String,String> trim;
Function<String,String> uppercase;
Function<String,Integer> length;
```

Ghép thành `Function<String,Integer>` theo thứ tự trim → uppercase → length. Viết lại một lần bằng `andThen`, một lần bằng `compose`. Kiểm tra đầu vào có khoảng trắng.

### Bài 14 — Thứ tự điều kiện

Tạo `notNull` và `notBlank`, kết hợp bằng `and`. Vì sao `notNull.and(notBlank)` an toàn với null nhưng `notBlank.and(notNull)` có thể ném exception? Từ đó rút ra điều kiện để thay đổi thứ tự predicate mà không đổi hành vi.

### Bài 15 — Khi nào giữ `switch`?

Một hệ thống chỉ cho phép ba loại chứng từ có ràng buộc pháp lý. Một đề xuất muốn chuyển thành `Function<Document,Boolean>` do client cung cấp. Hãy phản biện về security, exhaustive cases, audit và quyền quyết định policy. Đề xuất kết hợp **enum chọn rule ở boundary** với **callback nội bộ** nếu cần.

### Bài 16 — Callback gây side effect

Truyền một `DiscountRule` tăng `AtomicInteger` mỗi lần được gọi. Hàm báo giá có còn thuần theo các tham số giá trị không? Việc cache, retry hoặc chạy song song có thể gặp rủi ro gì? Viết lại thành một policy từ snapshot không có trạng thái ngoài.

### Bài 17 — Phối hợp hai mức giảm

Với subtotal 100.000 VND, tính:

- Giảm 10% cộng giảm 5% đều theo subtotal gốc.
- Giảm 10% rồi giảm 5% theo số tiền còn lại.
- Chọn mức giảm lớn nhất trong hai mức.

Viết tên hàm riêng cho từng chính sách và kiểm thử. Tại sao không thể đặt tên chung `combineDiscounts` mà không nói rõ quy tắc kết hợp?

### Bài 18 — Tìm lỗi sau refactor

Một phiên bản mới của `quote` dùng miễn phí vận chuyển theo subtotal **trước giảm**, còn bản cũ dùng số tiền **sau giảm**. Hãy chọn một giỏ có subtotal đúng ngưỡng và discount khác 0 để tạo regression test phát hiện sự khác nhau.

### Bài 19 — Thiết kế test ở hai tầng

Chọn ba `DiscountRule` và hai `ShippingRule`. Lập ma trận: test nào kiểm tra riêng từng policy, test nào kiểm tra quy trình `quote`, test nào cần integration test vì policy được tải từ database. Mục tiêu là tránh copy-paste toàn bộ thuật toán cho mọi tổ hợp.

### Bài 20 — Đánh giá API generic

So sánh:

```java
long quote(
        Object input,
        Function<Object,Object> discount,
        Function<Object,Object> shipping
);
```

với:

```java
Quote quote(
        Basket basket,
        DiscountRule discount,
        ShippingRule shipping
);
```

Giải thích lợi ích của kiểu miền về thứ tự tham số, đơn vị tiền, khả năng đọc, test và validation. Trường hợp nào một abstraction generic thật sự có ích?

### Bài 21 — Chính sách theo ngày

Một giảm giá chỉ có hiệu lực trước `expiresAt`. Thiết kế để **đọc `Instant.now()` ở shell** rồi truyền `Instant checkedAt` vào một hàm thuần hoặc tạo policy từ snapshot thời gian. Viết test đúng tại biên hết hạn mà không dùng sleep.

### Bài 22 — Thiết kế an toàn khi retry

Một HOF nhận callback có thể được gọi lại do CAS retry, ví dụ `AtomicReference.updateAndGet`. Tại sao callback không được gửi email hoặc trừ tiền? Thiết kế cách trả một **command mô tả hiệu ứng** từ phần tính toán và thực thi nó ở boundary có idempotency.

### Bài 23 — Lập kế hoạch refactor thực tế

Chọn một method có `if/else` theo nhiều hình thức giảm giá. Viết kế hoạch:

1. Xác định các bước chung.
2. Liệt kê phần biến đổi thực sự.
3. Viết characterization tests.
4. Đặt tên các callback có ý nghĩa.
5. Chuyển một nhánh sang strategy.
6. Tách I/O khỏi rule.
7. Kiểm tra lỗi và quyền chọn policy.
8. Đánh giá code sau thay đổi.

Không chỉ đếm số dòng giảm; hãy giải thích việc **thêm một chính sách hợp lệ mới** có thể thực hiện mà không sửa thuật toán chung như thế nào.

### Câu hỏi tự kiểm tra

**Có nên thay tất cả `if/else` bằng `Function` hoặc `Predicate` để đạt “functional programming” không?**

**Không.** HOF phù hợp khi một quy trình ổn định thực sự cần nhận các **biến thể hành vi** và caller có quyền chọn biến thể đó. Một tập nhánh đóng, một điều kiện ngắn hoặc một công thức chỉ khác giá trị cấu hình có thể diễn đạt bằng `if`, `switch` hoặc tham số dữ liệu đơn giản rõ hơn. Điều quan trọng là **ngữ nghĩa, ranh giới hiệu ứng, tính đúng và chi phí bảo trì**, không phải số lambda xuất hiện.

## 29. Tổng kết

**Truyền hành vi qua tham số** cho phép một hàm giữ lại phần thuật toán chung và nhận những quy tắc thay đổi từ bên ngoài:

1. **Tách phần ổn định và phần biến thể.** `quote` tính subtotal, kiểm tra invariant và dựng kết quả; `DiscountRule` và `ShippingRule` quyết định các công thức thay thế được.
2. **Dùng công cụ phù hợp với hợp đồng.** `Function`, `Predicate`, `Comparator`, `Supplier` và `Consumer` có những ý nghĩa khác nhau; khi đơn vị hoặc quy tắc miền quan trọng, tạo một functional interface có tên rõ.
3. **Giữ hành vi được truyền vào dễ suy luận.** Ưu tiên policy thuần từ dữ liệu bất biến, không capture đối tượng mutable hoặc nhúng database/clock/notification vào callback.
4. **Bảo vệ kết quả và các ranh giới.** Callback có thể sai; core phải kiểm tra mức giảm/phí, còn shell quản lý lựa chọn rule, phân quyền, I/O, lỗi và audit.
5. **Không trừu tượng hóa vô điều kiện.** `switch` vẫn tốt khi tập biến thể đóng hoặc cần kiểm soát đầy đủ; truyền một con số vẫn tốt khi chỉ khác cấu hình.

Giá trị của hàm bậc cao nằm ở việc **làm một quy tắc thay đổi được mà không phải làm toàn bộ luồng xử lý trở nên khó hiểu hoặc khó kiểm thử hơn**. Khi chọn đúng ranh giới, hành vi trở thành một thành phần có tên, có hợp đồng, có thể hợp thành và được kiểm chứng độc lập.
