# Ghép các phép biến đổi khi kiểu đầu ra khớp kiểu đầu vào

Trong lập trình khai báo, một đặc tả thường được tạo từ nhiều phép biến đổi nhỏ. Một phép đọc chuỗi có thể tạo ra ngày tháng; phép tiếp theo tính số ngày còn lại; phép cuối phân loại kết quả. Ta có thể ghép các phép đó thành một pipeline nếu kiểu đầu ra của bước trước tương thích với kiểu đầu vào của bước sau.

Đây là **hợp thành hàm** (*function composition*). Nếu `f` biến đổi `A` thành `B`, còn `g` biến đổi `B` thành `C`, ta có thể ghép chúng thành một phép biến đổi từ `A` sang `C`. Kiểu dữ liệu giúp kiểm tra kết nối giữa các bước, còn hợp đồng ngữ nghĩa xác định giá trị đầu ra có thực sự đáp ứng điều kiện mà bước sau cần hay không.

Khả năng ghép nối này xuất hiện trong Java Function và Stream, chuỗi truy vấn SQL/CTE, pipeline xử lý dữ liệu, DSL và các đặc tả validation. Mô tả từng phép nhỏ với đầu vào, đầu ra và điều kiện rõ ràng giúp hệ thống dễ đọc, kiểm thử, tái sử dụng và tối ưu.

## 1. Mô hình cơ bản: đầu ra của bước trước là đầu vào của bước sau

Giả sử có hai hàm:

\[
f: A \rightarrow B
\]

\[
g: B \rightarrow C
\]

Đầu ra của `f` có kiểu `B`, đúng với kiểu đầu vào mà `g` yêu cầu. Ta có thể tạo hàm hợp thành:

\[
(g \circ f): A \rightarrow C
\]

Khi gọi hàm hợp thành với giá trị `a`, hệ thống tính `f(a)` trước rồi đưa kết quả đó vào `g`:

\[
(g \circ f)(a) = g(f(a))
\]

```text
       A                 B                 C
       |                 |                 |
       v                 v                 v
   +-------+         +-------+         +-------+
   |   f   | ------> |   g   | ------> | result|
   +-------+         +-------+         +-------+
    A -> B            B -> C             A -> C
```

Điều kiện nối cơ bản là kiểu `B` mà `f` trả về phải tương thích với kiểu `B` mà `g` nhận vào. Khi điều kiện đó được đáp ứng, compiler hoặc hệ thống kiểu có thể kiểm tra pipeline trước khi chạy.

### 1.1. Ví dụ gần gũi

Một pipeline xử lý số tiền có thể gồm:

1. Đọc chuỗi đầu vào và phân tích thành `BigDecimal`.
2. Kết hợp số tiền với mã tiền tệ để tạo `Money`.
3. Chuyển `Money` thành chuỗi hiển thị.

Kiểu của từng bước:

```text
String -> BigDecimal -> Money -> String
```

Đầu ra mỗi bước khớp với đầu vào bước tiếp theo, vì vậy các phép biến đổi có thể ghép thành một pipeline.

### 1.2. Thứ tự hợp thành

Ký hiệu `g ∘ f` có nghĩa là thực hiện `f` trước, sau đó thực hiện `g`. Ký hiệu được viết từ phải sang trái theo quy ước toán học.

Trong code, API như `andThen` thường đọc theo thứ tự thực hiện từ trái sang phải. Cần phân biệt quy ước ký hiệu với tên method để tránh đảo bước.

## 2. Ví dụ Java với `Function`

Java cung cấp `Function<T, R>` để biểu diễn phép biến đổi nhận `T` và trả về `R`.

```java
record Money(BigDecimal amount, Currency currency) {}

Function<String, BigDecimal> parseAmount =
    text -> new BigDecimal(text);

Function<BigDecimal, Money> attachCurrency =
    amount -> new Money(amount, Currency.getInstance("VND"));

Function<Money, String> formatMoney =
    money -> money.amount() + " " + money.currency().getCurrencyCode();
```

Các chữ ký kiểu là:

```text
parseAmount:     String    -> BigDecimal
attachCurrency:  BigDecimal -> Money
formatMoney:     Money     -> String
```

Có thể ghép chúng:

```java
Function<String, String> displayAmount =
    parseAmount
        .andThen(attachCurrency)
        .andThen(formatMoney);

String display = displayAmount.apply("125000.50");
```

`andThen` nhận hàm chạy sau hàm hiện tại. Vì vậy, `parseAmount.andThen(attachCurrency)` có kiểu `Function<String, Money>`; tiếp tục `andThen(formatMoney)` tạo `Function<String, String>`.

### 2.1. `andThen` và `compose`

Hai method biểu diễn cùng ý tưởng ghép hàm nhưng hướng đọc khác nhau.

```java
Function<String, Money> first =
    parseAmount.andThen(attachCurrency);

Function<String, Money> same =
    attachCurrency.compose(parseAmount);
```

- `f.andThen(g)`: chạy `f` rồi chạy `g`.
- `g.compose(f)`: chạy `f` trước để tạo đầu vào cho `g`.

Cả hai ví dụ đều tạo hàm `String -> Money`.

### 2.2. Hàm đồng nhất (identity)

Hàm đồng nhất nhận một giá trị và trả lại chính giá trị đó:

\[
id_A: A \rightarrow A
\]

Trong Java:

```java
Function<String, String> identity = Function.identity();
```

Về mặt hợp thành, `id` không làm thay đổi pipeline:

\[
f \circ id_A = f
\]

\[
id_B \circ f = f
\]

Hàm identity hữu ích khi xây dựng pipeline có bước tùy chọn hoặc khi cần một giá trị mặc định cùng kiểu.

## 3. Kiểu tương thích là điều kiện nối, không phải toàn bộ hợp đồng

Compiler có thể xác nhận một hàm trả `int` và hàm tiếp theo nhận `int`. Nhưng kiểu `int` không cho biết giá trị có dương, nằm trong hạn mức hay phù hợp với chính sách hay không.

Ví dụ:

```java
Function<String, Integer> parseQuantity = Integer::parseInt;
Function<Integer, String> describeQuantity =
    quantity -> "Quantity: " + quantity;

Function<String, String> pipeline =
    parseQuantity.andThen(describeQuantity);
```

Hai hàm ghép được về kiểu. Tuy nhiên, `parseQuantity` vẫn có thể nhận chuỗi biểu diễn số âm. Nếu bước sau yêu cầu số lượng dương, kiểu `Integer` chưa diễn đạt đủ điều kiện.

Có thể làm rõ hợp đồng bằng value object:

```java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}

Function<String, PositiveQuantity> parsePositiveQuantity =
    text -> new PositiveQuantity(Integer.parseInt(text));

Function<PositiveQuantity, String> describePositiveQuantity =
    quantity -> "Quantity: " + quantity.value();

Function<String, String> safeDescription =
    parsePositiveQuantity.andThen(describePositiveQuantity);
```

Kiểu `PositiveQuantity` mang invariant rõ hơn. Dù vậy, việc parse vẫn có thể thất bại nếu chuỗi không phải số nguyên; pipeline cần một hợp đồng lỗi thích hợp nếu dữ liệu không đáng tin cậy.

### 3.1. Preconditions và postconditions

Mỗi phép biến đổi nên nêu rõ:

- **Precondition:** điều kiện đầu vào cần thỏa mãn.
- **Postcondition:** điều kiện đầu ra được bảo đảm khi phép biến đổi thành công.
- **Effect:** ngoại lệ, I/O hoặc thay đổi trạng thái có thể xảy ra.

Ví dụ:

```text
parsePositiveQuantity:
  input: String
  precondition: chuỗi biểu diễn số nguyên
  output: PositiveQuantity
  postcondition: value > 0
  effect: có thể trả lỗi parse hoặc lỗi miền giá trị
```

Hai hàm có thể nối được về kiểu nhưng không nối được về ngữ nghĩa nếu postcondition của hàm trước không thỏa precondition của hàm sau. Khi đó cần validator, adapter hoặc một kiểu đầu ra giàu thông tin hơn.

## 4. Khi kiểu đầu ra không khớp, cần adapter rõ ràng

Giả sử bước đầu trả `String`, còn bước sau nhận `LocalDate`:

```text
String -> ? -> LocalDate -> Integer
```

Không thể ghép trực tiếp hai bước nếu kiểu không tương thích. Cần một phép chuyển đổi ở giữa:

```java
Function<String, LocalDate> parseDate = LocalDate::parse;
Function<LocalDate, Integer> dayOfMonth = LocalDate::getDayOfMonth;

Function<String, Integer> pipeline = parseDate.andThen(dayOfMonth);
```

Adapter không nên chỉ được thêm để làm compiler hết báo lỗi. Nó cần thể hiện chuyển đổi có ý nghĩa và có thể làm mất thông tin.

### 4.1. Chuyển đổi đơn vị

Một hàm trả nhiệt độ Celsius không nên nối trực tiếp với hàm nhận Fahrenheit nếu cả hai đều được biểu diễn bằng `double`. Compiler thấy kiểu tương thích, nhưng ngữ nghĩa đơn vị khác nhau.

Có thể tạo kiểu riêng:

```java
record Celsius(double value) {}
record Fahrenheit(double value) {}

Function<Celsius, Fahrenheit> toFahrenheit =
    c -> new Fahrenheit(c.value() * 9.0 / 5.0 + 32.0);
```

Kiểu riêng giúp ngăn ghép nhầm hai giá trị cùng kiểu primitive nhưng khác ý nghĩa.

### 4.2. Chuyển đổi múi giờ

`LocalDateTime` không chứa múi giờ hoặc offset. `Instant` biểu diễn một thời điểm trên trục thời gian. Chuyển đổi giữa chúng cần một `ZoneId` hoặc quy tắc offset.

Không nên tự chọn múi giờ mặc định ngầm khi adapter có thể làm thay đổi thời điểm thực tế. Hãy đưa ngữ cảnh cần thiết vào đầu vào hoặc cấu hình rõ ràng.

### 4.3. Adapter có thể thất bại

Parse, chuyển đổi tiền tệ hoặc xác minh mã có thể không tạo được kết quả. Nếu adapter có thể thất bại, kiểu đầu ra nên phản ánh điều đó, ví dụ `Optional<B>`, `Result<B, E>` hoặc một kiểu lỗi tương đương.

Không nên ép lỗi thành giá trị mặc định như 0 hoặc chuỗi rỗng nếu điều đó làm mất ý nghĩa của lỗi.

## 5. Ghép các phép kiểm tra khác với ghép phép biến đổi

Một phép biến đổi có kiểu `A -> B`. Một predicate là phép kiểm tra một giá trị `A` có thỏa điều kiện hay không:

\[
p: A \rightarrow Boolean
\]

Hai predicate cùng nhận `A` có thể kết hợp bằng AND hoặc OR:

```java
Predicate<String> notBlank = value -> !value.isBlank();
Predicate<String> shortEnough = value -> value.length() <= 80;

Predicate<String> validName = notBlank.and(shortEnough);
```

Đây là **kết hợp điều kiện** trên cùng một đầu vào, khác với hợp thành hàm nơi đầu ra của phép trước trở thành đầu vào phép sau.

| Cơ chế | Kiểu | Ý nghĩa |
| --- | --- | --- |
| Function composition | `A -> B`, `B -> C` | Ghép hai phép biến đổi thành `A -> C`. |
| Predicate conjunction | `A -> Boolean`, `A -> Boolean` | Cả hai điều kiện phải đúng với cùng một `A`. |
| Predicate disjunction | `A -> Boolean`, `A -> Boolean` | Ít nhất một điều kiện đúng với cùng một `A`. |
| Product/tuple | `(A, B) -> C` | Kết hợp nhiều đầu vào thành một phép tính. |

### 5.1. Kết hợp validation

Một request có thể cần kiểm tra tên, email và tuổi. Có thể kết hợp predicate nếu mọi điều kiện chỉ đọc cùng một object:

```java
Predicate<Registration> hasName =
    request -> !request.name().isBlank();

Predicate<Registration> hasValidAge =
    request -> request.age() >= 18;

Predicate<Registration> accepted = hasName.and(hasValidAge);
```

Nếu cần thu thập tất cả lỗi thay vì dừng ở điều kiện đầu tiên, Boolean predicate có thể không đủ. Khi đó nên dùng validator trả về danh sách lỗi hoặc kiểu kết quả giàu thông tin hơn.

## 6. Ghép nhiều đầu vào bằng tuple hoặc kiểu trung gian

Hợp thành cơ bản giả định bước sau nhận đúng một giá trị đầu ra của bước trước. Nhưng nhiều nghiệp vụ cần nhiều đầu vào.

Ví dụ tính phí giao hàng cần cả đơn hàng và vùng giao:

```text
Order + DeliveryZone -> ShippingFee
```

Có thể biểu diễn bằng record:

```java
record ShippingContext(Order order, DeliveryZone zone) {}

Function<ShippingContext, ShippingFee> calculateFee = context ->
    feePolicy.calculate(context.order(), context.zone());
```

Nếu hai phép biến đổi độc lập tạo ra hai giá trị, có thể kết hợp chúng thành một tuple trước khi gọi bước tiếp theo:

```text
Request -> Customer
Request -> OrderDraft
Customer + OrderDraft -> Order
```

Hai nhánh đầu có thể chạy độc lập nếu không có phụ thuộc hoặc side effect. Bước tạo `Order` cần cả hai kết quả.

### 6.1. Currying

Currying biến hàm nhiều tham số thành chuỗi hàm một tham số:

```text
(A, B) -> C
```

có thể được biểu diễn thành:

```text
A -> (B -> C)
```

Ví dụ khái niệm trong Java:

```java
Function<DeliveryZone, Function<Order, ShippingFee>> feeForZone =
    zone -> order -> feePolicy.calculate(order, zone);
```

Khi cung cấp `DeliveryZone`, ta nhận được một hàm còn chờ `Order`. Kỹ thuật này hữu ích khi cố định một phần cấu hình rồi tái sử dụng phép biến đổi.

## 7. Hợp thành có kiểu trong Java Stream

Stream mô tả một chuỗi phép biến đổi trên các phần tử. Mỗi thao tác có quan hệ kiểu rõ ràng.

```java
List<String> customerNames = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customer)
    .map(Customer::name)
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .toList();
```

Theo từng bước:

```text
Stream<Order>
  filter: Order -> boolean
Stream<Order>
  map: Order -> Customer
Stream<Customer>
  map: Customer -> String
Stream<String>
  map: String -> String
Stream<String>
  filter: String -> boolean
Stream<String>
  toList: -> List<String>
```

`filter` giữ nguyên kiểu phần tử `T`; `map` có thể đổi kiểu từ `T` sang `R`; `flatMap` biến mỗi `T` thành một stream con rồi làm phẳng thành `Stream<R>`.

### 7.1. `map`: một đầu vào tạo một đầu ra

```java
Stream<String> names = customers.stream()
    .map(Customer::name);
```

Hàm `Customer -> String` khớp với kiểu phần tử `Customer` của stream. Đầu ra là `Stream<String>`.

### 7.2. `flatMap`: một đầu vào tạo nhiều đầu ra

```java
Stream<OrderItem> items = orders.stream()
    .flatMap(order -> order.items().stream());
```

Hàm được truyền vào có dạng `Order -> Stream<OrderItem>`. `flatMap` làm phẳng các stream con thành một stream chung.

Nếu dùng `map` thay cho `flatMap`, kết quả sẽ là `Stream<Stream<OrderItem>>`, một cấu trúc lồng nhau khác kiểu và khác ý nghĩa.

### 7.3. `filter` là predicate, không phải mapper

```java
orders.stream()
    .filter(order -> order.total().signum() > 0)
```

Predicate nhận `Order` và trả `boolean`. Nó chọn giữ hoặc loại phần tử, nhưng không đổi kiểu phần tử trong stream.

## 8. Ghép truy vấn SQL và CTE qua lược đồ quan hệ

Trong SQL, một truy vấn có thể tạo ra một quan hệ trung gian với các cột và kiểu xác định. Truy vấn tiếp theo sử dụng quan hệ đó như đầu vào.

```sql
WITH paid_orders AS (
    SELECT customer_id, amount
    FROM orders
    WHERE status = 'PAID'
), customer_totals AS (
    SELECT customer_id, SUM(amount) AS total_amount
    FROM paid_orders
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM customer_totals
WHERE total_amount >= 1000000;
```

Quan hệ kiểu:

```text
orders
  | select + filter
  v
paid_orders(customer_id, amount)
  | group + aggregate
  v
customer_totals(customer_id, total_amount)
  | filter
  v
result(customer_id, total_amount)
```

CTE `paid_orders` cung cấp các cột `customer_id` và `amount`; CTE `customer_totals` tiêu thụ chúng và tạo ra `total_amount`. Cột đầu ra và kiểu SQL của chúng phải phù hợp với biểu thức phía sau.

### 8.1. Schema quan hệ là hợp đồng giữa các bước

Nếu một CTE đổi tên cột hoặc thay kiểu, các truy vấn tiêu thụ có thể không còn hợp lệ. Khi thiết kế chuỗi CTE dài, hãy đặt tên cột rõ ràng và chỉ chọn những cột cần thiết.

### 8.2. CTE không nhất thiết là materialization

CTE giúp đặt tên cho một phần đặc tả truy vấn. Database optimizer có thể inline, materialize hoặc biến đổi CTE tùy engine và ngữ nghĩa truy vấn. Không nên mặc định mỗi CTE luôn tạo một bảng tạm vật lý hoặc luôn chạy đúng thứ tự văn bản.

### 8.3. Phép nối quan hệ có thể thay đổi cardinality

Một join có thể tạo nhiều dòng cho mỗi dòng đầu vào. Vì vậy, cần hiểu quan hệ đầu ra có thể là một-một, một-nhiều hoặc nhiều-nhiều. Kiểu cột có thể vẫn đúng nhưng số lượng và tính duy nhất của dòng thay đổi.

## 9. Ghép các đặc tả trong DSL và cấu hình

Một DSL thường cung cấp các biểu thức có kiểu hoặc các khối cấu hình được nối với nhau theo hợp đồng.

Ví dụ một pipeline xử lý tài liệu có thể mô tả:

```text
source("orders.json")
  |> parseJson(Order)
  |> validate(OrderSchema)
  |> selectPaidOrders()
  |> aggregateByCustomer()
  |> write("customer-totals.csv")
```

Mỗi stage có đầu vào và đầu ra:

| Stage | Đầu vào | Đầu ra |
| --- | --- | --- |
| `source` | Đường dẫn | Byte hoặc text stream |
| `parseJson` | Text | `Order` hoặc collection `Order` |
| `validate` | `Order` | `Validated<Order>` hoặc lỗi |
| `selectPaidOrders` | `Validated<Order>` | Tập đơn đã thanh toán |
| `aggregateByCustomer` | Tập đơn | Tập tổng hợp theo khách hàng |
| `write` | Tập tổng hợp | Tác dụng phụ ghi file |

DSL tốt làm rõ kiểu và effect của từng stage. Nếu `validate` trả `Result<Order, Errors>`, stage tiếp theo phải biết cách xử lý lỗi hoặc chỉ nhận giá trị đã xác thực.

## 10. Ghép hàm có thể có lỗi: `Optional`, `Result` và `Either`

Các hàm thực tế không phải lúc nào cũng trả về một giá trị `B`. Parse có thể thất bại; tìm kiếm có thể không thấy dữ liệu; validation có thể trả nhiều lỗi.

Thay vì giấu lỗi bằng giá trị mặc định, có thể biểu diễn kết quả bằng kiểu bao ngoài:

```text
String -> Optional<Integer>
Integer -> String
```

`Optional.map` áp dụng phép biến đổi khi có giá trị và giữ trạng thái rỗng khi không có:

```java
Optional<String> raw = Optional.of("42");

Optional<String> label = raw
    .map(Integer::parseInt)
    .map(number -> "Value=" + number);
```

Trong ví dụ này, `map` đầu tiên áp dụng hàm `String -> Integer`, bước sau áp dụng `Integer -> String`.

### 10.1. `map` và `flatMap` khác nhau khi hàm đã trả wrapper

Giả sử parser trả `Optional<Integer>`:

```java
Function<String, Optional<Integer>> parseOptional = text -> {
    try {
        return Optional.of(Integer.parseInt(text));
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
};
```

Nếu dùng `map` trên `Optional<String>`, kết quả có thể thành `Optional<Optional<Integer>>`. Dùng `flatMap` để tránh lồng wrapper:

```java
Optional<Integer> parsed = Optional.of("42")
    .flatMap(parseOptional);
```

`flatMap` ghép phép biến đổi mà kết quả đã nằm trong cùng abstraction `Optional`.

### 10.2. `Result` hoặc `Either` giữ thông tin lỗi

Trong các thư viện hoặc ngôn ngữ có kiểu `Result<T, E>`/`Either<E, T>`, một phép biến đổi có thể trả thành công hoặc lỗi. Các thao tác `map`/`flatMap` thường truyền tiếp nhánh thành công và giữ nguyên lỗi.

Điều này cho phép pipeline thể hiện rõ:

```text
String
  -> Result<PositiveQuantity, ParseOrValidationError>
  -> Result<OrderItem, DomainError>
  -> Result<Order, DomainError>
```

Ngữ nghĩa chính xác của `Result` phụ thuộc thư viện, nhưng mục tiêu là giữ lỗi trong kiểu dữ liệu thay vì làm pipeline thất bại theo cách khó quan sát.

## 11. Ghép bất đồng bộ: `thenApply` và `thenCompose`

Với `CompletableFuture`, một hàm có thể trả về kết quả bất đồng bộ:

```text
A -> CompletableFuture<B>
```

Nếu bước tiếp theo nhận `B` và trả `C`, dùng `thenApply`:

```java
CompletableFuture<String> label =
    loadCustomer(customerId)
        .thenApply(Customer::name);
```

Nếu bước tiếp theo cũng trả `CompletableFuture<C>`, dùng `thenCompose` để làm phẳng future lồng nhau:

```java
CompletableFuture<OrderHistory> history =
    loadCustomer(customerId)
        .thenCompose(customer -> loadHistory(customer.id()));
```

Nếu dùng `thenApply` trong trường hợp thứ hai, kết quả sẽ là `CompletableFuture<CompletableFuture<OrderHistory>>`.

Việc ghép bất đồng bộ còn liên quan đến executor, cancellation, timeout, exception propagation và thứ tự hoàn thành. Kiểu tương thích giúp nối pipeline, nhưng không tự xác định các chính sách vận hành đó.

## 12. Hợp thành không đồng nghĩa với thực thi ngay lập tức

Một pipeline có thể chỉ mô tả công việc cho đến khi có terminal operation hoặc engine thực thi.

Ví dụ Java Stream:

```java
Stream<String> names = customers.stream()
    .filter(Customer::active)
    .map(Customer::name);
```

Các intermediate operation thường lazy. Chưa có terminal operation thì pipeline chưa duyệt nguồn.

Trong SQL, truy vấn cũng mô tả kết quả. Database lập kế hoạch và thực thi khi truy vấn được gửi. Optimizer có thể thay đổi execution plan miễn giữ ngữ nghĩa được bảo đảm.

Trong DSL, builder có thể tạo một specification hoặc plan; một engine riêng mới diễn giải và chạy nó. Vì vậy, cần phân biệt:

- **Composition:** ghép các đặc tả thành một đặc tả lớn hơn.
- **Evaluation:** tính kết quả cho một đầu vào cụ thể.
- **Execution:** thực hiện I/O hoặc thay đổi trạng thái theo kế hoạch.

## 13. Hợp thành hàm và thứ tự tác dụng phụ

Với hàm thuần (*pure function*), đầu ra chỉ phụ thuộc đầu vào và hàm không thay đổi trạng thái quan sát được bên ngoài. Hợp thành hàm thuần dễ suy luận vì mỗi bước chỉ truyền giá trị sang bước tiếp theo.

Ví dụ:

```java
Function<Integer, Integer> addTax = amount -> amount + amount / 10;
Function<Integer, String> format = amount -> amount + " VND";

Function<Integer, String> invoiceText = addTax.andThen(format);
```

Nếu các hàm có side effect, thứ tự gọi trở thành một phần của hành vi:

```java
Function<Order, Order> saveOrder = order -> {
    repository.save(order);
    return order;
};

Function<Order, Order> sendNotification = order -> {
    emailClient.send(order.customerEmail());
    return order;
};
```

Ghép `saveOrder.andThen(sendNotification)` nghĩa là lưu đơn trước rồi gửi thông báo. Đảo thứ tự có thể gửi email xác nhận trước khi dữ liệu được lưu.

### 13.1. Không che side effect trong phép biến đổi có vẻ thuần

Một hàm tên `calculateTotal` mà âm thầm ghi database sẽ làm người dùng khó hiểu tác động của pipeline. Hãy đặt tên và kiểu thể hiện effect, hoặc tách phép tính thuần khỏi command.

### 13.2. Hợp thành có thứ tự, không có nghĩa các bước giao hoán

Hợp thành `g ∘ f` xác định `f` chạy trước `g`. Không thể tự ý đổi thành `f ∘ g` chỉ vì kiểu vẫn nối được; hai thứ tự có thể cho kết quả khác.

### 13.3. Tách pipeline tính toán khỏi pipeline thực thi

Một thiết kế dễ kiểm soát thường có:

1. Pipeline parse và validate dữ liệu.
2. Pipeline tính toán quyết định hoặc kế hoạch thuần.
3. Command handler thực hiện transaction và side effect.
4. Event publisher gửi thông báo ngoài transaction bằng cơ chế phù hợp.

Nhờ đó, các phép tính có thể được ghép và tối ưu độc lập hơn, còn tác dụng phụ có ranh giới rõ.

## 14. Tính kết hợp của hợp thành và giới hạn của việc đổi thứ tự

Hợp thành hàm có tính kết hợp:

\[
h \circ (g \circ f) = (h \circ g) \circ f
\]

Điều đó có nghĩa có thể thay đổi cách nhóm các phép biến đổi mà không đổi thứ tự thực hiện logic:

```text
f -> g -> h
```

Có thể nhóm thành `(h ∘ g) ∘ f` hoặc `h ∘ (g ∘ f)`. Nhưng hợp thành **không có tính giao hoán nói chung**:

\[
g \circ f \ne f \circ g
\]

Ngay cả khi hai phía tình cờ có cùng kiểu đầu vào/đầu ra, thứ tự vẫn có thể thay đổi kết quả.

Ví dụ:

```text
f(x) = x + 2
g(x) = x * 3
```

Với `x = 4`:

- `g(f(4)) = (4 + 2) * 3 = 18`.
- `f(g(4)) = (4 * 3) + 2 = 14`.

Do đó, chỉ được nhóm lại theo tính kết hợp; không được đảo thứ tự nếu không có chứng minh về ngữ nghĩa.

Với hàm có exception hoặc side effect, việc nhóm biểu thức cũng cần giữ nguyên thứ tự đánh giá và cách truyền lỗi theo ngôn ngữ/runtime.

## 15. Kiểu generic và khả năng tái sử dụng phép biến đổi

Generic cho phép mô tả phép biến đổi mà không phải viết riêng cho từng kiểu cụ thể.

```java
Function<String, Integer> length = String::length;
Function<Integer, Boolean> positive = value -> value > 0;

Function<String, Boolean> nonEmpty = length.andThen(positive);
```

`Function<T, R>` biểu diễn một hàm từ `T` sang `R`. Khi ghép, compiler suy luận kiểu trung gian và kiểm tra tính tương thích.

### 15.1. Wildcard và variance trong API ghép hàm

Các API Java có thể dùng wildcard như `? super T` và `? extends R` để cho phép hàm nhận kiểu cha của `T` hoặc trả kiểu con của `R` trong một số ngữ cảnh.

Điều này tăng tính linh hoạt nhưng cũng có thể làm chữ ký generic khó đọc. Khi thiết kế API nội bộ, hãy ưu tiên kiểu rõ ràng và dùng wildcard khi nó thực sự mở rộng khả năng sử dụng an toàn.

### 15.2. Không ép kiểu để che một hợp đồng không rõ

Nếu phải dùng cast liên tục để ghép các bước, có thể ranh giới kiểu chưa được mô hình hóa tốt. Hãy xem xét:

- Tạo value object hoặc interface chung.
- Viết adapter có kiểm tra.
- Biểu diễn nhiều loại kết quả bằng sealed hierarchy.
- Tách pipeline theo từng loại dữ liệu.

Ép kiểu không kiểm tra có thể làm lỗi xuất hiện muộn ở runtime và khiến đặc tả khó hiểu.

## 16. Thiết kế các stage có hợp đồng rõ ràng

Một stage trong pipeline nên có:

- Tên thể hiện mục đích.
- Kiểu đầu vào và đầu ra.
- Preconditions và postconditions.
- Quy tắc xử lý lỗi.
- Side effect nếu có.
- Chi phí hoặc đặc tính thực thi nếu quan trọng.

Ví dụ:

| Stage | Signature khái niệm | Hợp đồng |
| --- | --- | --- |
| Parse amount | `String -> Result<BigDecimal, ParseError>` | Chuỗi phải biểu diễn số thập phân hợp lệ. |
| Validate positive | `BigDecimal -> Result<PositiveMoney, ValidationError>` | Số tiền lớn hơn 0 và có currency. |
| Authorize | `Actor × Account -> Result<Permission, AccessError>` | Actor có quyền trên tài khoản. |
| Calculate fee | `Transfer × FeePolicy -> Money` | Dùng đúng phiên bản chính sách phí. |
| Persist transfer | `Transfer -> Result<PersistedTransfer, PersistenceError>` | Có transaction và bảo vệ invariant. |

Các stage đầu có thể thuần hoặc chỉ kiểm tra dữ liệu. Stage authorization phụ thuộc ngữ cảnh bảo mật. Stage persist có side effect và cần ranh giới thực thi rõ ràng.

## 17. Kiểm thử hợp thành

Không chỉ kiểm thử từng hàm riêng lẻ; cần kiểm thử cả cách chúng được nối.

### 17.1. Kiểm thử chữ ký kiểu

Compiler kiểm tra các kiểu đầu vào/đầu ra có khớp không. Với API generic hoặc DSL, có thể thêm compile test để xác nhận pipeline không chấp nhận cách nối sai.

### 17.2. Kiểm thử hợp đồng từng bước

- Đầu vào hợp lệ tạo đầu ra thỏa postcondition.
- Đầu vào sai được chuyển thành lỗi có kiểu.
- Adapter không làm mất thông tin ngoài dự kiến.
- Value object giữ invariant sau khi tạo.

### 17.3. Kiểm thử pipeline đầu-cuối

Với pipeline `String -> PositiveQuantity -> OrderItem`, kiểm tra:

- Chuỗi hợp lệ tạo `OrderItem` đúng.
- Chuỗi không phải số tạo parse error.
- Số 0 hoặc âm tạo validation error.
- Lỗi ở bước trước không bị biến thành giá trị mặc định sai nghĩa ở bước sau.

### 17.4. Kiểm thử tính chất (property-based testing)

Với hàm thuần, có thể kiểm tra các tính chất như:

- Parse rồi format bảo toàn giá trị trong miền hỗ trợ.
- Hàm identity không làm thay đổi đầu vào.
- Hợp thành giữ kết quả tương đương với gọi từng hàm theo thứ tự.
- Invariant đầu ra luôn đúng với mọi đầu vào hợp lệ.

Không nên giả định `format(parse(x)) == x` cho mọi chuỗi; có thể có chuẩn hóa whitespace, dấu thập phân hoặc biểu diễn tương đương. Hãy xác định miền và tiêu chí so sánh trước.

### 17.5. Kiểm thử effect và thứ tự

Nếu stage ghi database, phát event hoặc gọi HTTP, hãy kiểm tra:

- Thứ tự side effect theo hợp đồng.
- Transaction rollback/commit.
- Retry không tạo tác dụng phụ trùng.
- Pipeline không thực hiện I/O ngoài ý muốn khi chỉ tạo specification.
- Cancellation và timeout được truyền đúng trong pipeline bất đồng bộ.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Ghép hai hàm không tương thích kiểu | Compile error hoặc cast nguy hiểm | Thêm adapter có ý nghĩa hoặc đổi kiểu hợp đồng. |
| Kiểu khớp nhưng ý nghĩa không khớp | Dữ liệu sai đơn vị, currency hoặc timezone | Dùng value object/kiểu miền và precondition rõ. |
| Giấu lỗi parse bằng giá trị mặc định | Pipeline tiếp tục với dữ liệu sai | Dùng `Result`, `Either`, `Optional` hoặc lỗi có kiểu phù hợp. |
| Dùng `map` khi hàm đã trả wrapper | Tạo `Optional<Optional<T>>` hoặc `Future<Future<T>>` | Dùng `flatMap`/`thenCompose` khi cần làm phẳng. |
| Nhầm predicate với mapper | Dùng Boolean như dữ liệu biến đổi | Dùng `filter`/`and`/`or` theo đúng ý nghĩa. |
| Đảo thứ tự các hàm vì kiểu vẫn khớp | Thay đổi kết quả | Giữ thứ tự hợp thành; chỉ đổi khi có chứng minh. |
| Đưa side effect vào hàm tính toán | Khó tối ưu, retry và kiểm thử | Tách pure computation khỏi command. |
| Pipeline quá dài không có tên trung gian | Khó debug và khó đọc hợp đồng | Đặt tên stage hoặc tách hàm theo khái niệm. |
| Tạo quá nhiều kiểu wrapper không có ý nghĩa | Tăng độ phức tạp API | Chỉ tạo kiểu miền khi nó bảo vệ một khác biệt có giá trị. |

## 19. Quy trình ghép một đặc tả

Khi xây dựng pipeline khai báo, hãy đi theo các bước:

1. **Xác định đầu vào ban đầu:** dữ liệu đến từ đâu và có đáng tin cậy không?
2. **Chia thành phép biến đổi nhỏ:** mỗi phép có một trách nhiệm rõ.
3. **Ghi signature:** kiểu đầu vào và đầu ra của từng phép.
4. **Kiểm tra điểm nối:** đầu ra bước trước có tương thích với đầu vào bước sau không?
5. **Kiểm tra hợp đồng ngữ nghĩa:** postcondition của bước trước có thỏa precondition của bước sau không?
6. **Chọn kiểu lỗi:** lỗi parse, validation, domain hay I/O được biểu diễn thế nào?
7. **Đánh dấu side effect:** bước nào đọc/ghi database, file, cache hoặc mạng?
8. **Ghép theo thứ tự đúng:** không nhầm composition với phép kết hợp điều kiện hoặc phép đổi thứ tự.
9. **Xem xét lazy/parallel execution:** engine có thể trì hoãn hoặc chạy song song phần nào?
10. **Kiểm thử từng stage và toàn pipeline:** bao gồm boundary, lỗi, thứ tự và tác dụng phụ.

## 20. Tóm tắt các cách ghép thường gặp

| Môi trường | Cách ghép | Vai trò kiểu |
| --- | --- | --- |
| Java `Function` | `andThen`, `compose` | Đầu ra `R` của hàm trước khớp đầu vào `T` của hàm sau. |
| Java `Predicate` | `and`, `or`, `negate` | Các điều kiện cùng nhận một kiểu đầu vào. |
| Java Stream | `map`, `filter`, `flatMap` | Kiểu phần tử thay đổi hoặc được làm phẳng qua pipeline. |
| `Optional`/`Result` | `map`, `flatMap` | Ghép phép biến đổi có khả năng thiếu hoặc lỗi. |
| `CompletableFuture` | `thenApply`, `thenCompose` | Ghép phép biến đổi đồng bộ hoặc bất đồng bộ. |
| SQL/CTE | Query output làm relation input cho query tiếp theo | Schema cột và kiểu dữ liệu là hợp đồng giữa các bước. |
| DSL pipeline | Stage nối qua input/output contract | Engine kiểm tra hoặc diễn giải kiểu và effect theo DSL. |

## Kết luận

Hợp thành đặc tả cho phép ghép các phép biến đổi nhỏ thành pipeline lớn khi kiểu đầu ra của bước trước tương thích với kiểu đầu vào của bước sau. Với `f: A -> B` và `g: B -> C`, hợp thành tạo phép biến đổi `A -> C` theo thứ tự `f` rồi `g`. Java Function, Stream, Optional, CompletableFuture và các CTE trong SQL đều thể hiện những dạng ghép nối có hợp đồng kiểu.

Kiểu tương thích là điều kiện cần nhưng chưa đủ. Cần kiểm tra thêm precondition, postcondition, miền giá trị, cách biểu diễn lỗi và side effect. Khi các bước được mô tả rõ, pipeline dễ kiểm thử và tái sử dụng; engine cũng có thể đánh giá hoặc tối ưu trong phạm vi ngữ nghĩa được bảo đảm. Hãy giữ đúng thứ tự hợp thành, phân biệt nó với kết hợp predicate, và tách phép tính thuần khỏi hành động thay đổi trạng thái để đặc tả vừa rõ vừa an toàn.
