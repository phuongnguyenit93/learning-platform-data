# Biểu diễn phép biến đổi bằng Function, Predicate và các kiểu hàm

Trong Java, một bước xử lý dataflow có thể được biểu diễn như một giá trị: một hàm nhận dữ liệu đầu vào và trả về dữ liệu đã biến đổi, một điều kiện quyết định record có được đi tiếp hay không, hoặc một hành động tiêu thụ dữ liệu. Khi các phép xử lý được biểu diễn bằng object hàm, chương trình có thể ghép chúng, truyền chúng vào component khác, cấu hình pipeline và kiểm thử riêng từng bước.

Ví dụ, pipeline đơn hàng có thể gồm các bước: chuẩn hóa mã khách hàng, kiểm tra đơn đã thanh toán, chuyển đơn thành dòng dữ liệu doanh thu và tính tổng theo khách hàng. Ta có thể biểu diễn từng phép biến đổi bằng `Function<T, R>`, điều kiện bằng `Predicate<T>`, rồi kết hợp chúng với Stream API hoặc một dataflow runtime.

Bài này thuộc chương **Dataflow trong Java** của module `DATAFLOW_PROGRAMMING`. Trọng tâm là `java.util.function`, đặc biệt `Function` và `Predicate`, cùng các kiểu hàm liên quan, cách composition, cách đưa chúng vào pipeline, và những hợp đồng cần giữ khi có exception, side effect hoặc xử lý song song.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích functional interface và vai trò của lambda/method reference trong Java dataflow.
2. Dùng `Function<T, R>` để biểu diễn phép biến đổi và `Predicate<T>` để biểu diễn điều kiện lọc.
3. Ghép function bằng `compose`/`andThen`, ghép predicate bằng `and`/`or`/`negate`.
4. Chọn `Consumer`, `Supplier`, `UnaryOperator`, `BinaryOperator` và `BiFunction` đúng mục đích.
5. Tận dụng primitive functional interfaces để giảm boxing/unboxing.
6. Kết hợp các kiểu hàm với `Stream.map`, `filter`, `flatMap` và terminal operation.
7. Thiết kế function dễ kiểm thử, deterministic và an toàn khi pipeline chạy song song.
8. Xử lý exception và side effect ở ranh giới phù hợp của pipeline.

## 1. Functional interface là gì?

Functional interface là interface có đúng một abstract method. Nó có thể có default method và static method, nhưng chỉ một abstract method để lambda expression hoặc method reference có thể cung cấp implementation.

Ví dụ:

```java
@FunctionalInterface
interface Transformer<T, R> {
    R transform(T input);
}

Transformer<String, Integer> length = text -> text.length();
int result = length.transform("dataflow"); // 8
```

`@FunctionalInterface` không bắt buộc để tạo functional interface, nhưng compiler sẽ kiểm tra interface vẫn thỏa quy tắc một abstract method. Annotation giúp phát hiện thay đổi vô tình làm interface không còn phù hợp với lambda.

Java cung cấp sẵn nhiều functional interface trong `java.util.function`. Dùng các kiểu chuẩn giúp API dễ kết hợp với Stream API và thư viện Java hơn so với tự tạo interface cho mọi phép biến đổi.

### Lambda và method reference

Một lambda biểu diễn implementation của abstract method:

```java
Function<String, Integer> parse = text -> Integer.parseInt(text);
Predicate<String> nonEmpty = text -> !text.isEmpty();
```

Method reference dùng một method có sẵn làm implementation:

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Order, Long> amount = Order::amount;
Predicate<String> nonEmpty = text -> !text.isEmpty();
```

Lambda thường phù hợp khi cần biểu thức ngắn hoặc kết hợp logic tại chỗ. Method reference hữu ích khi phép xử lý đã có tên rõ ràng và chữ ký tương thích.

### Function object là dữ liệu mô tả phép xử lý

Một `Function<T, R>` có thể được lưu trong biến, truyền làm tham số, trả về từ method hoặc cấu hình trong một registry. Việc tạo function object chưa nhất thiết thực thi phép biến đổi; lời gọi `apply` mới chạy phần thân hàm.

```mermaid
flowchart LR
    A["Input value T"] --> F["Function<T, R>"]
    F --> B["Output value R"]
    P["Predicate<T>"] --> D{"test(input)?"}
    A --> D
    D -->|"true"| N["Continue pipeline"]
    D -->|"false"| X["Filter out"]
```

Sự tách biệt giữa mô tả và thực thi giúp tạo pipeline có thể cấu hình. Tuy nhiên, không phải mọi runtime đều trì hoãn thực thi: gọi trực tiếp `function.apply(value)` là thực thi ngay; Stream intermediate operations có cơ chế lazy riêng.

## 2. Function<T, R>: biểu diễn phép biến đổi

`Function<T, R>` là functional interface biểu diễn phép biến đổi từ kiểu `T` sang kiểu `R`. Abstract method của nó là `R apply(T input)`.

```java
Function<String, Integer> length = String::length;
int count = length.apply("dataflow"); // 8
```

`Function` phù hợp cho parse, normalize, projection, enrichment, map và chuyển domain object sang DTO.

### Function.identity() và composition
`Function.identity()` tạo function trả lại đúng input. Nó hữu ích khi API cần một function nhưng bước đó không cần đổi dữ liệu.

```java
Function<Order, Order> unchanged = Function.identity();
Order sameOrder = unchanged.apply(order);
```

`andThen` chạy function hiện tại trước rồi chạy function kế tiếp. `compose` chạy function được truyền vào trước rồi mới chạy function hiện tại.

```java
Function<String, String> trim = String::trim;
Function<String, String> uppercase = value -> value.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;
Function<String, Integer> pipeline = trim.andThen(uppercase).andThen(length);
int size = pipeline.apply("  dataflow  "); // 8
```
Với `f.andThen(g)`, thứ tự tương đương `g(f(x))`; với `f.compose(g)`, thứ tự tương đương `f(g(x))`. Kiểu generic giúp compiler kiểm tra kiểu đầu ra của bước trước tương thích với kiểu đầu vào của bước sau.

```java
Function<String, Integer> parse = Integer::parseInt;
Function<Integer, Integer> doubleValue = value -> value * 2;
Function<String, Integer> parseThenDouble = doubleValue.compose(parse);
int answer = parseThenDouble.apply("21"); // 42
```

Nếu một bước ném exception, các bước sau không chạy và exception truyền ra caller, trừ khi được xử lý bên trong function hoặc lớp điều phối. Composition không tự chuyển exception thành kết quả lỗi có kiểu.

## 3. Predicate<T>: biểu diễn điều kiện

`Predicate<T>` biểu diễn một điều kiện nhận giá trị kiểu `T` và trả về `boolean`. Abstract method của nó là `boolean test(T value)`. Predicate thường dùng cho filter, validation, routing và guard condition.

```java
Predicate<Order> isPaid = order -> order.status() == Status.PAID;
Predicate<Order> positiveAmount = order -> order.amount() > 0;
boolean accepted = isPaid.test(order) && positiveAmount.test(order);
```

### Kết hợp predicate

- `and(other)`: cả hai predicate phải true; có short-circuit.
- `or(other)`: ít nhất một predicate true; có short-circuit.
- `negate()`: đảo kết quả true/false.
- `Predicate.not(predicate)`: static helper từ Java 11 để tạo predicate phủ định.

```java
Predicate<Order> paid = order -> order.status() == Status.PAID;
Predicate<Order> highValue = order -> order.amount() >= 1_000_000;
Predicate<Order> eligible = paid.and(highValue);
Predicate<Order> notPaid = paid.negate();
Predicate<String> nonEmpty = Predicate.not(String::isEmpty);
```

Với `and`, nếu predicate bên trái trả về false thì predicate bên phải không được gọi. Với `or`, nếu bên trái true thì bên phải không được gọi. Vì vậy, predicate nên thuần và không dựa vào side effect hoặc giả định rằng mọi nhánh đều được thực thi.

### Predicate.isEqual

`Predicate.isEqual(target)` tạo predicate so sánh input với target bằng `Objects.equals`, do đó xử lý null theo semantics của `Objects.equals`:

```java
Predicate<String> isReady = Predicate.isEqual("READY");
boolean ready = isReady.test(status);
```

Predicate chỉ trả true/false. Nếu cần giải thích vì sao dữ liệu không hợp lệ, hãy dùng validation function trả về kiểu kết quả giàu thông tin như `ValidationResult`, hoặc tách bước lọc khỏi bước tạo rejection reason.

## 4. Các functional interface thường dùng

Package `java.util.function` có nhiều kiểu hàm chuẩn. Chọn interface theo hình dạng input/output giúp API diễn đạt đúng vai trò và tránh tự định nghĩa type không cần thiết.

| Interface | Abstract method | Vai trò dataflow | Ví dụ |
| --- | --- | --- | --- |
| `Function<T,R>` | `R apply(T)` | Một input, một output khác kiểu | Parse string thành integer. |
| `Predicate<T>` | `boolean test(T)` | Kiểm tra/route/filter | Đơn hàng đã thanh toán. |
| `Consumer<T>` | `void accept(T)` | Tiêu thụ input, không trả output | Ghi log hoặc gửi tới sink. |
| `Supplier<T>` | `T get()` | Cung cấp giá trị khi được gọi | Tạo batch ID hoặc đọc cấu hình. |
| `UnaryOperator<T>` | `T apply(T)` | Biến đổi cùng kiểu | Chuẩn hóa chuỗi. |
| `BiFunction<T,U,R>` | `R apply(T,U)` | Hai input, một output | Kết hợp hai record. |
| `BiPredicate<T,U>` | `boolean test(T,U)` | Điều kiện trên hai input | So khớp hai key. |
| `BiConsumer<T,U>` | `void accept(T,U)` | Tiêu thụ hai input | Ghi key/value. |
| `BinaryOperator<T>` | `T apply(T,T)` | Gộp hai giá trị cùng kiểu | Sum/merge hai aggregate. |

### UnaryOperator và BinaryOperator

`UnaryOperator<T>` là specialization của `Function<T,T>`; kiểu đầu vào và đầu ra giống nhau. `BinaryOperator<T>` là specialization của `BiFunction<T,T,T>`; hai input và output cùng kiểu.

```java
UnaryOperator<String> normalize = value -> value.trim().toLowerCase(Locale.ROOT);
BinaryOperator<Long> add = Math::addExact;

String normalized = normalize.apply("  JAVA  "); // java
long total = add.apply(10L, 20L);                 // 30
```

`BinaryOperator` thường xuất hiện trong reduce/aggregate. Với phép gộp chạy phân tán hoặc song song, toán tử nên associative; nếu runtime có thể đổi thứ tự gộp, commutativity cũng có thể cần thiết để kết quả không phụ thuộc thứ tự.

### Consumer và Supplier

```java
Consumer<Order> audit = order -> System.out.println(order.id());
Supplier<String> requestId = () -> UUID.randomUUID().toString();

audit.accept(order);
String id = requestId.get();
```

`Consumer` thường biểu diễn effect ở cuối pipeline hoặc callback. `Supplier` biểu diễn giá trị được tạo/đọc khi gọi; nếu supplier có side effect hoặc trả giá trị thay đổi mỗi lần gọi, không được giả định nó deterministic hay chỉ chạy một lần.

### BiFunction và kết hợp hai luồng dữ liệu

`BiFunction<T,U,R>` hữu ích khi operator nhận hai input, ví dụ join hai record đã match hoặc kết hợp partial aggregate:

```java
BiFunction<Order, Customer, EnrichedOrder> enrich =
        (order, customer) -> new EnrichedOrder(order.id(), customer.segment(), order.amount());
```

Interface này chỉ mô tả hàm kết hợp hai giá trị. Việc đồng bộ hai stream, join key, buffering, window và xử lý record không match thuộc trách nhiệm của operator/runtime.

## 5. Primitive functional interfaces và boxing

Các kiểu generic như `Function<Integer, Integer>` dùng object wrapper. Khi xử lý số lượng lớn giá trị primitive, boxing/unboxing có thể tạo allocation hoặc overhead không cần thiết. Java cung cấp các functional interface chuyên biệt cho primitive.

| Interface | Chữ ký | Ví dụ |
| --- | --- | --- |
| `IntFunction<R>` | `R apply(int)` | Chuyển int thành DTO/string. |
| `ToIntFunction<T>` | `int applyAsInt(T)` | Lấy số lượng từ record. |
| `IntUnaryOperator` | `int applyAsInt(int)` | Chuẩn hóa/tăng int. |
| `IntPredicate` | `boolean test(int)` | Lọc số dương. |
| `IntConsumer` | `void accept(int)` | Ghi hoặc cộng một int. |
| `IntSupplier` | `int getAsInt()` | Sinh giá trị int. |
| `LongUnaryOperator` | `long applyAsLong(long)` | Biến đổi long. |
| `LongBinaryOperator` | `long applyAsLong(long,long)` | Gộp hai long. |
| `ToLongFunction<T>` | `long applyAsLong(T)` | Trích xuất amount từ record. |

Ví dụ dùng `mapToLong` để chuyển stream object sang primitive stream:

```java
ToLongFunction<Order> amount = Order::amount;
long total = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .mapToLong(amount)
        .sum();
```

Primitive specialization không phải lúc nào cũng cần. Với dữ liệu nhỏ hoặc khi API downstream yêu cầu object, khác biệt có thể không đáng kể. Hãy ưu tiên đúng kiểu dữ liệu và đo allocation/throughput trên workload thực tế.

## 6. Kết hợp function với Stream API

Stream API cung cấp pipeline dataflow hữu hạn hoặc vô hạn gồm source, intermediate operations và terminal operation. Functional interface định nghĩa logic cho từng bước:

| Stream operation | Functional interface thường nhận | Ý nghĩa |
| --- | --- | --- |
| `map` | `Function<T,R>` | Biến đổi từng phần tử. |
| `filter` | `Predicate<T>` | Giữ phần tử thỏa điều kiện. |
| `flatMap` | `Function<T, Stream<R>>` | Một phần tử tạo ra zero hoặc nhiều phần tử. |
| `peek` | `Consumer<T>` | Quan sát phần tử; không nên dùng cho business side effect. |
| `reduce` | `BinaryOperator<T>` hoặc accumulator khác | Gộp nhiều phần tử thành kết quả. |
| `forEach` | `Consumer<T>` | Tiêu thụ phần tử ở terminal stage. |

Ví dụ:

```java
List<String> customerIds = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .map(Order::customerId)
        .map(String::trim)
        .distinct()
        .toList();
```

Trong pipeline này, `filter` dùng predicate; mỗi `map` dùng function. `distinct` là stateful intermediate operation; `toList` là terminal operation thu kết quả.

### Lazy evaluation

Intermediate operations như `filter`, `map` và `flatMap` thường lazy: chúng mô tả pipeline nhưng chưa duyệt source. Terminal operation như `toList`, `collect`, `count`, `reduce` hoặc `forEach` mới kích hoạt traversal.

```java
Stream<Order> pipeline = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .map(this::enrich);

// Chưa duyệt orders chỉ vì pipeline được khai báo.
List<EnrichedOrder> result = pipeline.toList(); // bắt đầu thực thi
```

Một Stream chỉ được tiêu thụ một lần. Không thể gọi hai terminal operation trên cùng một stream đã dùng; nếu cần hai kết quả, tạo stream mới từ source có thể đọc lại hoặc materialize/copy dữ liệu có chủ đích.

### flatMap: một input thành nhiều output

`map` tạo một output cho mỗi input. `flatMap` dùng khi một input có thể tạo zero hoặc nhiều output, ví dụ một đơn hàng chứa nhiều dòng hàng:

```java
List<OrderLine> lines = orders.stream()
        .flatMap(order -> order.lines().stream())
        .toList();
```

Function truyền vào `flatMap` trả về một stream con; runtime nối các stream con thành một luồng phẳng. Cần chú ý lifecycle nếu stream con được tạo từ I/O; không mở stream/file mà không có quy tắc đóng tài nguyên rõ ràng.

### reduce và BinaryOperator

`reduce` kết hợp các phần tử để tạo một kết quả. Khi dùng parallel stream, combiner phải tuân thủ quy tắc kết hợp; phép toán không associative có thể cho kết quả khác khi runtime thay đổi cách nhóm.

```java
long total = amounts.stream().reduce(0L, Math::addExact);
```

Với phép cộng số nguyên có overflow, `Math.addExact` ném exception khi vượt miền `long`. Với floating-point, thứ tự cộng có thể làm thay đổi sai số vì phép cộng dấu phẩy động không associative tuyệt đối.

### Không dùng peek làm sink

`peek` chủ yếu phục vụ quan sát/debug. Vì Stream lazy và có thể tối ưu traversal, không nên dựa vào `peek` để thực hiện side effect nghiệp vụ như ghi database hoặc gửi message. Đặt side effect ở terminal operation/sink có semantics rõ ràng.

## 7. Thiết kế pipeline bằng các function có tên

Khi pipeline có nhiều bước, nên tách phép biến đổi thành function nhỏ có tên theo ý nghĩa nghiệp vụ. Điều này giúp đọc plan, test từng bước và tái sử dụng logic:

```java
Function<String, String> normalizeCustomerId =
        raw -> raw == null ? "" : raw.trim().toUpperCase(Locale.ROOT);

Predicate<Order> isPaid = order -> order.status() == Status.PAID;

Function<Order, OrderView> toView = order ->
        new OrderView(normalizeCustomerId.apply(order.customerId()), order.amount());

Function<Order, OrderView> paidOrderToView =
        order -> isPaid.test(order) ? toView.apply(order) : null;
```

Đoạn cuối trả `null` cho record không hợp lệ nên thường không phải thiết kế tốt cho Stream pipeline. Hãy tách điều kiện thành `filter` và phép biến đổi thành `map` để output type không nullable do control flow:

```java
List<OrderView> views = orders.stream()
        .filter(isPaid)
        .map(toView)
        .toList();
```

### Composition thành một function có thể tái sử dụng

```java
Function<String, String> normalize =
        raw -> raw == null ? "" : raw.trim().toUpperCase(Locale.ROOT);
Function<Order, String> customerKey = Order::customerId;
Function<Order, String> normalizedCustomerKey = customerKey.andThen(normalize);
```

Khi normalize trả về chuỗi rỗng cho null, đó là một quyết định nghiệp vụ cần ghi rõ. Nếu null là input không hợp lệ, có thể chọn reject/Optional/ValidationResult thay vì âm thầm biến thành chuỗi rỗng.

### Function có generic variance

Khi viết API nhận function, có thể dùng wildcard để cho phép function nhận kiểu cha của input và trả về kiểu con của output:

```java
static <T, R> List<R> transform(
        List<T> input, Function<? super T, ? extends R> mapper) {
    return input.stream().map(mapper).toList();
}
```

`? super T` cho phép mapper nhận `T` hoặc kiểu cha của `T`; `? extends R` cho phép mapper trả về `R` hoặc kiểu con của `R`. Đây là nguyên tắc consumer/producer giúp API linh hoạt mà vẫn type-safe.

## 8. Pure function, state và side effect

Functional interface chỉ quy định hình dạng method; nó không bảo đảm function là pure, stateless hoặc thread-safe.

### Pure function

Một pure function có cùng input thì cho cùng output và không tạo side effect quan sát được. Pure function dễ test, cache, retry và chạy song song vì không phụ thuộc thứ tự gọi hoặc state bên ngoài.

```java
Function<String, String> normalize =
        value -> value.trim().toLowerCase(Locale.ROOT);
```

### Function có captured state

Lambda có thể capture biến từ scope bên ngoài nếu biến đó final hoặc effectively final. Nhưng object được capture vẫn có thể mutable:

```java
AtomicLong counter = new AtomicLong();
Function<Order, Long> numberOrder = order -> counter.incrementAndGet();
```

Function trên không deterministic: cùng order có thể nhận sequence khác nhau tùy lịch thực thi. `AtomicLong` bảo vệ phép tăng khỏi data race, nhưng không làm kết quả deterministic. Nếu pipeline cần sequence ổn định, hãy cấp sequence ở một ranh giới có ordering rõ.

### Stateless và non-interfering trong Stream

Stream API yêu cầu behavioral parameter nhìn chung không can thiệp vào source và không thay đổi state dùng chung theo cách gây race. Với parallel stream, lambda có thể được gọi đồng thời trên nhiều thread. Tránh cập nhật `ArrayList` hoặc `HashMap` dùng chung từ `map`/`filter`; dùng collector/reduction phù hợp.

```java
// Không an toàn: ArrayList dùng chung bị sửa từ nhiều worker.
List<Long> totals = new ArrayList<>();
orders.parallelStream().forEach(order -> totals.add(order.amount()));

// An toàn hơn: để Stream thu kết quả bằng terminal operation.
List<Long> collected = orders.parallelStream()
        .map(Order::amount)
        .toList();
```

### Side effect ở boundary

Đặt side effect ở sink/terminal boundary giúp phân biệt transformation với effect. Nếu sink có thể retry, effect cần idempotency hoặc transaction. `Consumer<T>` biểu diễn hành động tiêu thụ, nhưng bản thân interface không cung cấp exactly-once, retry hoặc transaction.

## 9. Null, Optional và checked exception

### Null contract

`Function` không cấm input hoặc output null. Nhưng null truyền qua nhiều bước khiến pipeline khó đọc và dễ phát sinh `NullPointerException`. Hãy quyết định null là giá trị hợp lệ, giá trị thiếu hay input không hợp lệ.

Một số lựa chọn:

- Reject null ở source/validation boundary và phát error có lý do.
- Dùng `Optional<T>` khi một phép lookup có thể không có kết quả.
- Dùng kiểu kết quả như `ValidationResult<T>` khi cần nhiều lỗi hoặc rejection reason.
- Chỉ dùng giá trị mặc định nếu default có ý nghĩa nghiệp vụ rõ ràng.

Ví dụ với Optional:

```java
Function<String, Optional<Customer>> findCustomer =
        id -> repository.findById(id);

Optional<CustomerView> view = findCustomer.apply(customerId)
        .map(customer -> new CustomerView(customer.id(), customer.name()));
```

`Optional.map` chỉ chạy mapper khi có value. Nếu mapper trả null, Optional kết quả trở thành empty; vì vậy mapper nên trả object không null hoặc dùng `flatMap` nếu mapper đã trả `Optional`.

### Checked exception

Các method chuẩn như `Function.apply` và `Predicate.test` không khai báo checked exception. Vì vậy lambda không thể trực tiếp ném một checked exception chưa được xử lý:

```java
// Không biên dịch nếu readConfig() ném IOException:
// Function<Path, Config> load = path -> readConfig(path);
```

Có thể xử lý exception tại lambda và chuyển thành một kiểu kết quả, hoặc wrap thành unchecked exception để lớp điều phối xử lý ở boundary:

```java
Function<Path, Config> load = path -> {
    try {
        return readConfig(path);
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
};
```

Wrap exception giúp tương thích với API function nhưng không thay thế error contract. Cần giữ cause, phân loại retryable/permanent và quyết định lỗi đi ra caller, error side output hay làm fail toàn pipeline. Không nên wrap mọi exception thành một lỗi chung làm mất thông tin.

## 10. Ví dụ Java 17: pipeline đơn hàng

Ví dụ hoàn chỉnh dưới đây dùng `Predicate<Order>` để chọn đơn hợp lệ đã thanh toán, `Function<Order, OrderView>` để chuyển đổi record và `Consumer<OrderView>` làm sink minh họa. Các function được khai báo riêng nên có thể test độc lập và tái sử dụng.

```java
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class DataflowFunctionsDemo {
    enum Status { PAID, PENDING, CANCELLED }

    record Order(String id, String customerId, Status status, long amount) {}
    record OrderView(String orderId, String customerId, long amount) {}

    static final Function<String, String> trim = String::trim;
    static final Function<String, String> uppercase =
            value -> value.toUpperCase(Locale.ROOT);
    static final Function<String, String> normalizeCustomerId =
            trim.andThen(uppercase);

    static final Predicate<Order> validPaidOrder = order ->
            order != null
                    && order.status() == Status.PAID
                    && order.amount() > 0
                    && order.customerId() != null
                    && !order.customerId().isBlank();

    static final Function<Order, OrderView> toView = order ->
            new OrderView(order.id(),
                    normalizeCustomerId.apply(order.customerId()),
                    order.amount());

    public static void main(String[] args) {
        List<Order> source = List.of(
                new Order("O-1", " c01 ", Status.PAID, 120_000),
                new Order("O-2", "C02", Status.PENDING, 90_000),
                new Order("O-3", "C01", Status.PAID, 80_000),
                new Order("O-4", "C03", Status.CANCELLED, 50_000)
        );

        List<OrderView> accepted = source.stream()
                .filter(validPaidOrder)
                .map(toView)
                .toList();

        Map<String, Long> totalByCustomer = accepted.stream()
                .collect(Collectors.groupingBy(
                        OrderView::customerId,
                        Collectors.summingLong(OrderView::amount)));

        Consumer<OrderView> sink = System.out::println;
        accepted.forEach(sink);
        System.out.println(totalByCustomer);
    }
}
```

Kết quả chỉ gồm `O-1` và `O-3`; mã khách hàng được chuẩn hóa thành `C01`, tổng doanh thu theo khách hàng `C01` là `200000`. Pipeline phân tách rõ điều kiện, phép biến đổi, aggregate và sink.

### Đọc pipeline theo kiểu dữ liệu

```text
Stream<Order>
  -- filter(Predicate<Order>) --> Stream<Order>
  -- map(Function<Order, OrderView>) --> Stream<OrderView>
  -- collect(groupingBy(...)) --> Map<String, Long>
```

Mỗi bước có input/output type rõ ràng. Compiler kiểm tra rằng `validPaidOrder` nhận `Order`, `toView` nhận `Order` và trả `OrderView`; lỗi ghép sai kiểu thường được phát hiện lúc compile thay vì runtime.

## 11. Function trong CompletableFuture và dataflow bất đồng bộ

`CompletableFuture` dùng functional interface để mô tả bước tiếp theo khi một kết quả sẵn sàng:

| Method | Kiểu hàm thường dùng | Vai trò |
| --- | --- | --- |
| `supplyAsync` | `Supplier<T>` | Bắt đầu tác vụ tạo giá trị bất đồng bộ. |
| `thenApply` | `Function<T,R>` | Biến đổi kết quả khi future hoàn tất. |
| `thenCompose` | `Function<T, CompletionStage<R>>` | Nối một bước bất đồng bộ khác và làm phẳng stage lồng nhau. |
| `thenAccept` | `Consumer<T>` | Tiêu thụ kết quả, không tạo value mới. |
| `thenCombine` | `BiFunction<T,U,R>` | Kết hợp hai future đã hoàn tất. |
| `exceptionally` | `Function<Throwable, T>` | Chuyển lỗi thành giá trị fallback cùng kiểu. |
Ví dụ:

```java
CompletableFuture<Order> loaded = CompletableFuture.supplyAsync(
        () -> repository.load(orderId), executor);

CompletableFuture<OrderView> view = loaded
        .thenApply(toView)
        .thenApply(this::addDisplayLabel);

CompletableFuture<Void> written = view.thenAccept(viewSink::write);
```

`thenApply` nhận một function đồng bộ trên kết quả. Nếu bước tiếp theo tự trả về `CompletionStage`, dùng `thenCompose` để tránh `CompletableFuture<CompletableFuture<T>>`. `thenAccept` là điểm tiêu thụ; nếu `write` có side effect, cần quy định retry/idempotency ở sink.

### thenApply và thenCompose

```java
Function<Order, CompletionStage<Customer>> loadCustomer =
        order -> customerService.load(order.customerId());

CompletableFuture<CompletionStage<Customer>> nested =
        loaded.thenApply(loadCustomer);

CompletableFuture<Customer> flattened =
        loaded.thenCompose(loadCustomer);
```

`thenApply` giữ stage trả về bên trong, tạo future lồng nhau. `thenCompose` nối stage bên trong vào chuỗi hiện tại, tương tự `flatMap` trên một số abstraction khác.

### Chọn executor

Các overload async không nhận executor thường dùng common ForkJoinPool. Với I/O blocking, nên truyền executor phù hợp thay vì chiếm worker của pool dùng cho CPU tasks. Các continuation không có hậu tố `Async` có thể chạy trên thread hoàn tất future hoặc thread gọi tùy trạng thái; không nên dựa vào một thread cụ thể nếu API không cam kết.

## 12. Áp dụng với Flow API

Java Flow API (`java.util.concurrent.Flow`) định nghĩa `Publisher`, `Subscriber`, `Subscription` và `Processor` theo mô hình Reactive Streams. `Function` và `Predicate` không tự tạo publisher/processor, nhưng là các phép biến đổi có thể được gọi bên trong `Processor` hoặc operator adapter.

Một processor map về mặt khái niệm thực hiện:

```text
onNext(input):
    output = mapper.apply(input)
    downstream.onNext(output)
```

Processor filter thực hiện:

```text
onNext(input):
    if predicate.test(input):
        downstream.onNext(input)
    else:
        request replacement demand if protocol requires it
```

Trong triển khai thực tế, adapter phải tuân thủ subscription demand, không phát vượt số phần tử subscriber đã request, xử lý `onError`/`onComplete`, truyền cancellation và không gọi downstream vi phạm Reactive Streams protocol. Một `Function` hoặc `Predicate` thuần chỉ mô tả logic cho một item; nó không tự giải quyết backpressure hay lifecycle subscription.

## 13. Validation result và xử lý lỗi bất đồng bộ

Nếu chỉ cần quyết định giữ/bỏ record, `Predicate<T>` là đủ. Nếu cần lý do reject, có thể tạo kiểu kết quả rõ ràng:

```java
record Validation<T>(T value, List<String> errors) {
    boolean valid() { return errors.isEmpty(); }
}

Function<Order, Validation<Order>> validate = order -> {
    List<String> errors = new ArrayList<>();
    if (order.amount() <= 0) errors.add("amount must be positive");
    if (order.customerId() == null || order.customerId().isBlank()) {
        errors.add("customerId is required");
    }
    return new Validation<>(order, List.copyOf(errors));
};
```

Sau validation, pipeline có thể route `valid()` sang business path và route lỗi sang rejection/DLQ path. Kiểu kết quả giữ được context và nhiều lý do thay vì chỉ có boolean.

### Xử lý lỗi trong CompletableFuture chain

`exceptionally` nhận lỗi và trả về giá trị fallback; `handle` nhận cả kết quả lẫn lỗi và luôn tạo kết quả mới; `whenComplete` quan sát kết quả/lỗi mà không đổi giá trị hoàn tất ban đầu (nếu callback tự ném exception, stage phụ thuộc có thể thất bại).

```java
CompletableFuture<OrderView> recovered = loaded
        .thenApply(toView)
        .exceptionally(error -> fallbackView(error));

CompletableFuture<OrderView> inspected = loaded
        .thenApply(toView)
        .whenComplete((value, error) -> metrics.record(value, error));
```

Không dùng fallback giả để che giấu lỗi nếu consumer có thể hiểu nhầm là dữ liệu thật. Error contract nên phân biệt fallback hợp lệ, rejection và processing failure.

## 14. Kiểm thử function và pipeline

Vì function được biểu diễn thành giá trị, có thể kiểm thử riêng từng bước trước khi ghép pipeline.

### Unit test cho Function

Kiểm tra input/output, null contract, boundary value và exception:

```java
assertEquals("C01", normalizeCustomerId.apply(" c01 "));
assertEquals(42, parseThenDouble.apply("21"));
assertThrows(NumberFormatException.class, () -> parseThenDouble.apply("abc"));
```

### Unit test cho Predicate

Kiểm tra cả trường hợp true và false, đặc biệt các boundary như amount bằng 0, status không hợp lệ và field null:

```java
assertTrue(validPaidOrder.test(new Order("O-1", "C1", Status.PAID, 100)));
assertFalse(validPaidOrder.test(new Order("O-2", "C1", Status.PENDING, 100)));
assertFalse(validPaidOrder.test(new Order("O-3", "C1", Status.PAID, 0)));
```

### Test composition

Kiểm tra thứ tự function composition bằng một ví dụ mà đổi thứ tự sẽ đổi kết quả. Với `trim → uppercase → length`, input có khoảng trắng giúp phát hiện việc vô tình đặt `length` trước `trim`.

### Test parallel safety

Nếu function được dùng trong parallel stream hoặc nhiều worker, test với nhiều input đồng thời và kiểm tra:

- Không có shared mutable state gây race/lost update.
- Kết quả không phụ thuộc thứ tự scheduling nếu contract không yêu cầu order.
- Aggregate cho cùng kết quả theo semantics đã chọn.
- Side effect chỉ xuất hiện tại boundary đã xác định và có idempotency nếu retry.


### Property-based test

Có thể tạo nhiều chuỗi ngẫu nhiên để kiểm tra property:

```text
normalize(normalize(x)) == normalize(x)  // idempotent normalization
predicate(x) == expectedRule(x)
pipeline(x) == referenceImplementation(x)
```

Một normalization có tính idempotent nếu áp dụng nhiều lần không thay đổi kết quả sau lần đầu. Đây là property hữu ích để kiểm tra trim/case normalization.

## 15. Hiệu năng và lựa chọn kiểu hàm

Functional interface làm API linh hoạt, nhưng không tự động khiến code nhanh hơn hoặc chậm hơn. JIT có thể inline lambda/method reference khi call site đủ ổn định; allocation của lambda cũng có thể được tối ưu tùy implementation. Không nên giả định mỗi lambda luôn tạo một object mới cho mỗi record.

### Những yếu tố cần đo

- Boxing/unboxing khi dùng wrapper generic thay primitive specialization.
- Allocation của intermediate collections và object kết quả.
- Chi phí predicate/filter selectivity.
- Chi phí parse/lookup/I/O bên trong function.
- Stream sequential hay parallel và overhead chia/gộp task.
- Contention nếu lambda cập nhật shared state.


### Khi nào dùng parallel stream?

Parallel stream có thể hữu ích với workload CPU-bound, dữ liệu đủ lớn, phép xử lý độc lập và reduction có semantics đúng. Nó thường không phù hợp nếu:

- Công việc chủ yếu blocking I/O và dùng common pool không kiểm soát.
- Function có shared mutable state hoặc side effect phụ thuộc thứ tự.
- Dataset nhỏ, overhead chia task lớn hơn lợi ích.
- Cần backpressure, cancellation, retry hoặc resource limit theo từng subscription.


Nếu cần điều khiển concurrency, queue, retry, cancellation và backpressure, hãy dùng executor/CompletableFuture hoặc reactive/dataflow framework phù hợp thay vì kỳ vọng parallel stream cung cấp toàn bộ cơ chế vận hành.

### Không benchmark bằng một lần chạy

Dùng warm-up, nhiều lần chạy, cùng input/configuration và đo throughput, latency, allocation/GC. Profile trước khi thay `Function` bằng vòng lặp thủ công; compiler có thể đã tối ưu abstraction tốt.

## 16. Quy trình thiết kế pipeline bằng kiểu hàm

1. **Xác định input/output type:** mỗi bước nhận kiểu gì và trả kiểu gì?
2. **Tách transformation và condition:** dùng `Function` cho biến đổi, `Predicate` cho quyết định true/false.
3. **Đặt tên function theo nghiệp vụ:** `normalizeCustomerId`, `isEligible`, `toInvoiceLine` dễ hiểu hơn lambda dài tại chỗ.
4. **Ghép thứ tự rõ ràng:** dùng `andThen`/`compose`; dùng `filter` trước `map` khi phép map chỉ hợp lệ cho record đã qua điều kiện.
5. **Chọn interface đúng vai trò:** `Consumer` cho effect, `Supplier` cho nguồn giá trị, `UnaryOperator` cho cùng kiểu, `BinaryOperator` cho merge.
6. **Xác định null/error semantics:** reject, Optional, ValidationResult hoặc exception policy.
7. **Xác định purity/concurrency:** function có captured mutable state không; có chạy song song/retry không?
8. **Chọn execution model:** gọi trực tiếp, Stream, CompletableFuture hay Flow/reactive runtime.
9. **Đặt effect ở boundary:** sink, transaction và idempotency phải có hợp đồng rõ.
10. **Test và đo:** unit/property test cho function; integration/benchmark cho pipeline thực thi.


## 17. Lỗi thường gặp khi dùng Function và Predicate

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `Predicate` khi cần rejection reason | Mất thông tin vì sao record bị từ chối | Trả `ValidationResult` hoặc error type. |
| Đảo `compose` và `andThen` | Các bước chạy sai thứ tự | Viết rõ `f.andThen(g) = g(f(x))`. |
| Gọi side effect trong `map`/`filter` | Retry/parallel execution có thể tạo effect trùng hoặc sai thứ tự | Đưa effect về sink có transaction/idempotency. |
| Dùng shared mutable collection trong parallel stream | Race condition hoặc lost update | Dùng collector/reduction hoặc state partitioned. |
| Dùng generic wrapper cho hot numeric path mà không đo | Boxing/unboxing có thể tăng overhead | Cân nhắc primitive specialization và benchmark. |
| Trả null từ mapper không có contract | Downstream phát sinh NPE khó truy vết | Dùng Optional/validation hoặc reject sớm. |
| Wrap mọi exception thành một lỗi chung | Mất nguyên nhân và retry classification | Giữ cause, error code và retryability. |
| Dùng `peek` để ghi business data | Side effect phụ thuộc traversal/optimization | Dùng terminal sink rõ ràng. |
| Nghĩ Function tự cung cấp backpressure | Queue/in-flight data vẫn có thể tăng không giới hạn | Dùng reactive protocol/runtime có demand và bounded buffer. |

## 18. Bài tập tự kiểm tra

**Câu 1.** Khi nào nên dùng `Function<T,R>` và khi nào nên dùng `Predicate<T>`?

**Đáp án:** Dùng `Function` khi cần biến đổi input thành output; dùng `Predicate` khi cần quyết định true/false để lọc hoặc kiểm tra điều kiện.

**Câu 2.** `trim.andThen(uppercase)` thực hiện thứ tự nào?

**Đáp án:** Chạy `trim` trước, sau đó đưa kết quả vào `uppercase`.

**Câu 3.** `f.compose(g)` tương đương biểu thức nào?

**Đáp án:** `f(g(x))`; function `g` chạy trước rồi mới tới `f`.

**Câu 4.** Vì sao `Predicate.and` có thể không gọi predicate bên phải?

**Đáp án:** Nó dùng short-circuit. Nếu predicate bên trái false thì kết quả đã false, không cần đánh giá bên phải.

**Câu 5.** Interface nào phù hợp cho phép biến đổi `String → String`, và interface nào phù hợp để gộp hai `long` thành một `long`?

**Đáp án:** `UnaryOperator<String>` cho phép biến đổi cùng kiểu; `LongBinaryOperator` cho hai `long` thành một `long`.

**Câu 6.** Vì sao `Function<Integer, Integer>` có thể kém phù hợp hơn `IntUnaryOperator` ở hot path?

**Đáp án:** Generic dùng wrapper `Integer`, có thể phát sinh boxing/unboxing. `IntUnaryOperator` nhận/trả primitive `int`.

**Câu 7.** Vì sao không nên ghi database trong `map` của parallel stream?

**Đáp án:** `map` là transformation; parallel/retry/order có thể làm side effect chạy đồng thời hoặc lặp. Sink cần transaction/idempotency và semantics commit rõ.

**Câu 8.** Khi nào dùng `thenCompose` thay vì `thenApply`?

**Đáp án:** Khi function trả về một `CompletionStage` khác và muốn nối stage đó vào chain, tránh future lồng nhau.

**Câu 9.** `Function` và `Predicate` có tự đảm bảo backpressure cho publisher không?

**Đáp án:** Không. Chúng chỉ mô tả xử lý một giá trị. Backpressure thuộc protocol/runtime như Flow Subscription demand và bounded buffering.

## Ghi nhớ

- **Functional interface** có một abstract method; lambda và method reference cung cấp implementation.
- **`Function<T,R>`** mô tả biến đổi; **`Predicate<T>`** mô tả điều kiện boolean.
- **`andThen`** chạy function hiện tại trước; **`compose`** chạy function được truyền vào trước.
- **`Consumer`, `Supplier`, `UnaryOperator`, `BinaryOperator`, `BiFunction`** mô tả các hình dạng xử lý phổ biến khác.
- **Primitive functional interfaces** giảm boxing/unboxing khi xử lý primitive trong hot path.
- **Stream** kết hợp function/predicate qua `map`, `filter`, `flatMap`, `reduce`; intermediate operations lazy cho tới terminal operation.
- **Function interface không bảo đảm purity/thread-safety**; tránh shared mutable state và side effect trong transformation.
- **CompletableFuture** dùng function types để nối bước bất đồng bộ; **Flow** cần thêm subscription, demand, cancellation và backpressure protocol.
- **Null, exception, retry và sink effect** phải có hợp đồng riêng; composition không tự giải quyết các vấn đề đó.

Khi biểu diễn dataflow bằng Java, hãy bắt đầu bằng việc đặt đúng kiểu cho từng bước: **Function để biến đổi, Predicate để quyết định, Consumer để tiêu thụ và Supplier để cung cấp dữ liệu**. Ghép các bước bằng composition hoặc Stream API, sau đó xác định rõ execution model, error/effect boundary và concurrency contract để pipeline vừa dễ đọc vừa có thể kiểm chứng.
