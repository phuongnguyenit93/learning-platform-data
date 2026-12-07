# Consumer, BiConsumer và tác dụng phụ không trả về giá trị

## 1. Vì sao cần một giao diện hàm chỉ thực hiện hành động?

Trong lập trình hàm (Functional Programming), ta thường viết hàm nhận dữ liệu và **trả kết quả mới**. Ví dụ `String → String` chuẩn hóa tên hoặc `Order → Invoice` tính hóa đơn. Nhưng ứng dụng Java cũng phải **làm điều gì đó** với kết quả: in báo cáo, gửi thông báo, lưu dữ liệu, ghi nhật ký hoặc cập nhật giao diện.

Java cung cấp hai functional interface chuyên diễn đạt một hành động nhận dữ liệu nhưng **không trả về giá trị**:

- `Consumer<T>` nhận **một** đối số kiểu `T`.
- `BiConsumer<T, U>` nhận **hai** đối số kiểu `T` và `U`.

Chúng nằm trong package `java.util.function`, xuất hiện từ Java 8, và thường dùng với lambda, method reference và các API như `Iterable.forEach`, `Map.forEach`, `Optional.ifPresent` hoặc `CompletableFuture.thenAccept`.

Ví dụ:

```java
import java.util.function.Consumer;

Consumer<String> display = message ->
    System.out.println("Message: " + message);

display.accept("Xin chào");
// In ra: Message: Xin chào
```

Biểu thức lambda này **có kết quả kiểu `void`**, dù nội bộ có gọi một phương thức có tác dụng phụ. Nó không sản sinh giá trị `String` mới để truyền tiếp qua `map`.

Trong module **FUNCTIONAL_PROGRAMMING**, bài học đặt `Consumer` và `BiConsumer` bên cạnh pure function, tính bất biến, hàm bậc cao, hợp thành và suy luận về side effect. Mục tiêu không phải tránh mọi `Consumer`, mà là **dùng chúng đúng nơi cần hành động**, và giữ phần lõi biến đổi dữ liệu ở dạng có thể kiểm thử độc lập.

### Mục tiêu cần đạt

Sau bài này bạn có thể:

1. Mô tả chữ ký và hành vi của `Consumer.accept`, `BiConsumer.accept` và `andThen`.
2. Phân biệt `Consumer` với `Function`, `Predicate`, `Supplier` và `BiFunction` dựa trên **số đối số và kiểu kết quả**.
3. Biết khi nào callback `void` là hợp lý, khi nào nên trả về **giá trị bất biến** thay vì sửa trạng thái.
4. Dự đoán thứ tự thực thi khi ghép các Consumer, cũng như điều gì xảy ra nếu một bước ném ngoại lệ.
5. Sử dụng đúng các API Java liên quan, đặc biệt `forEach`, `ifPresent` và `CompletableFuture`.
6. Nhận diện rủi ro do capture trạng thái mutable, Stream song song, lỗi I/O và retry.
7. Thiết kế một **functional core / imperative shell** có giao diện hiệu ứng rõ và kiểm thử được.

## 2. Chữ ký chính xác của hai functional interface

### 2.1. `Consumer<T>`

Khái niệm cốt lõi của giao diện:

```java
@FunctionalInterface
public interface Consumer<T> {
    void accept(T value);

    default Consumer<T> andThen(
        Consumer<? super T> after
    ) {
        // Mô tả: chạy this.accept(value), sau đó
        // chạy after.accept(value) khi bước trước thành công.
        throw new UnsupportedOperationException("illustration");
    }
}
```

Đây là **mô phỏng chữ ký và ý nghĩa**, không phải mã nguồn triển khai thực tế của JDK. `Consumer` thực có đúng một phương thức trừu tượng cần triển khai là `void accept(T t)`; `andThen` là phương thức mặc định nên không làm mất tính functional interface.

Ký hiệu:

```text
Consumer<T>
    accept : T → void

Một giá trị vào
    ──────> Hành động/hiệu ứng
    ──────> Không có giá trị kết quả để dùng tiếp
```

Ta viết lambda theo hai cách:

```java
Consumer<String> log1 = message ->
    System.out.println(message);

Consumer<String> log2 = message -> {
    System.out.println("BEGIN");
    System.out.println(message);
    System.out.println("END");
};
```

Đối với `Consumer`, một lambda dạng biểu thức như `message -> System.out.println(message)` hợp lệ vì lời gọi `println` là statement expression và trả `void`. Với body có nhiều câu lệnh, dùng khối `{ ... }`.

### 2.2. `BiConsumer<T, U>`

`BiConsumer` nhận **hai** giá trị đầu vào:

```java
import java.util.function.BiConsumer;

BiConsumer<String, Integer> printQuantity =
    (product, quantity) ->
        System.out.println(product + ": " + quantity);

printQuantity.accept("Sách", 3);
// In ra: Sách: 3
```

Chữ ký:

```text
BiConsumer<T, U>
    accept : (T, U) → void
```

`BiConsumer` cũng có phương thức mặc định `andThen`, nhưng callback phía sau phải nhận **cùng hai đối số** với kiểu tương thích.

### 2.3. “Hai đối số” không có nghĩa “hai kết quả”

```java
BiConsumer<String, Long> printPayment =
    (accountId, amountVnd) ->
        System.out.println(accountId + " paid " + amountVnd);
```

`String` và `Long` là **hai kiểu đầu vào**, không phải kiểu của hai kết quả. Mọi lời gọi `accept` trả `void`. Nếu muốn tính và trả cặp giá trị mới, hãy dùng `BiFunction<T,U,R>` hoặc một hàm trả record có hai trường.

## 3. Bảng phân biệt các functional interface quen thuộc

| Giao diện | Phương thức trừu tượng | Dạng hàm | Mục đích |
| --- | --- | --- | --- |
| `Supplier<T>` | `T get()` | `() → T` | Cung cấp giá trị |
| `Consumer<T>` | `void accept(T)` | `T → void` | Thực hiện hành động với một giá trị |
| `BiConsumer<T,U>` | `void accept(T,U)` | `(T,U) → void` | Thực hiện hành động với hai giá trị |
| `Function<T,R>` | `R apply(T)` | `T → R` | Biến đổi một giá trị |
| `BiFunction<T,U,R>` | `R apply(T,U)` | `(T,U) → R` | Biến đổi từ hai giá trị |
| `Predicate<T>` | `boolean test(T)` | `T → boolean` | Kiểm tra điều kiện |
| `UnaryOperator<T>` | `T apply(T)` | `T → T` | Biến đổi trong cùng kiểu |
| `Runnable` | `void run()` | `() → void` | Chạy hành động không nhận đối số |

So sánh trên một bài toán danh sách đơn hàng:

```java
import java.util.function.*;

record Order(String id, long amountVnd, boolean paid) {}

Function<Order, String> selectId = Order::id;

Predicate<Order> isPaid = Order::paid;

Consumer<Order> printOrder = order ->
    System.out.println(order.id());

BiFunction<Long, Long, Long> addAmounts =
    Long::sum;

BiConsumer<String, Long> printAmount =
    (id, amount) -> System.out.println(id + ": " + amount);
```

`selectId.apply(order)` tạo một `String`; `isPaid.test(order)` tạo `boolean`; `printOrder.accept(order)` chỉ thực hiện hành động.

**Không thể dùng `Consumer` làm nơi cần `Function`**. Chẳng hạn `Stream.map` yêu cầu phép biến đổi trả kết quả, nên một callback chỉ in ra màn hình không phải hàm `Order → String`.

## 4. `void` và tác dụng phụ: liên quan nhưng không đồng nhất

### 4.1. `void` nghĩa là không trả kết quả

Trong Java, `void` nói rằng lời gọi không có giá trị kết quả để gán hoặc truyền tiếp:

```java
Consumer<String> print = System.out::println;

print.accept("Hello");

// Không hợp lệ:
// String text = print.accept("Hello");
```

Nhưng chữ ký `void` **không chứng minh chắc chắn** callback đã tạo tác dụng phụ.

```java
Consumer<String> noOp = ignored -> {
    // Không làm gì.
};

noOp.accept("Hello");
```

Một Consumer có thể không làm gì cả. Vì vậy nên nói: `Consumer` **thường được dùng để mô tả hành động có hiệu ứng**, không phải “mọi Consumer chắc chắn có tác dụng phụ”.

### 4.2. Tác dụng phụ là điều có thể quan sát bên ngoài kết quả hàm

Ví dụ:

```java
Consumer<String> print = message ->
    System.out.println(message);        // I/O

Consumer<java.util.List<String>> clearList =
    list -> list.clear();                // Sửa đối tượng đầu vào
```

Cả hai đều thay đổi trạng thái hoặc phát sinh quan sát ngoài một giá trị trả về. Những ví dụ khác: ghi tệp, gửi HTTP, thay đổi GUI, ghi cơ sở dữ liệu, sửa bộ đếm dùng chung.

Trong FP, hàm thuần thường có:

- Kết quả xác định theo giá trị đầu vào.
- Không đọc trạng thái ẩn thay đổi theo thời gian.
- Không làm thay đổi dữ liệu do người khác sở hữu.
- Không có I/O hay hiệu ứng quan sát bên ngoài.

**Không nên đánh đồng “sử dụng lambda” với “hàm thuần”**. Lambda chỉ là một cú pháp biểu diễn hành vi đáp ứng functional interface.

### 4.3. `Consumer` có thể nằm ở ranh giới của một hệ thống dùng hàm thuần

Thay vì trộn ghi log vào tính toán, một lớp thiết kế tốt có thể:

1. Tính toán giá trị bằng `Function` hoặc phương thức thuần.
2. Xác thực kết quả theo quy tắc nghiệp vụ.
3. Gọi `Consumer` để thực hiện hành động **sau khi kết quả hợp lệ**.

```text
Input
  │
  ▼
Hàm thuần: tính / biến đổi / xác thực
  │
  ▼
Output dạng giá trị
  │
  ▼
Consumer: in / ghi / gửi / cập nhật trạng thái
```

Đây là trực giác của mô hình **functional core, imperative shell**: lõi làm việc với giá trị, lớp ngoài điều phối tác dụng phụ.

## 5. `accept` không trả về giá trị để nối như `map`

Xét danh sách chuỗi:

```java
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;

List<String> names = List.of("an", "binh", "chi");

Function<String, String> upper = String::toUpperCase;

Consumer<String> print = System.out::println;

List<String> transformed = names.stream()
    .map(upper)
    .toList();

transformed.forEach(print);
```

Hai giai đoạn khác nhau:

- `map(upper)` trả **Stream<String>` mới biểu diễn các giá trị sau biến đổi.
- `forEach(print)` thực hiện hành động và trả `void`.

Nếu thử:

```java
// Không hợp lệ: forEach trả void, không thể tiếp tục map.
// names.stream().forEach(print).map(upper);
```

Đây không phải hạn chế “thiếu sức mạnh” của API; nó nhắc ta rằng **sau khi đã làm hiệu ứng terminal**, không còn một giá trị Stream mới để tiếp tục.

### 5.1. Muốn biến đổi thì trả giá trị

```java
Function<String, String> normalize =
    input -> input.trim().toLowerCase();

List<String> normalized = names.stream()
    .map(normalize)
    .toList();
```

### 5.2. Muốn thực hiện hành động thì dùng Consumer

```java
Consumer<String> displayNormalized =
    input -> System.out.println(input.trim().toLowerCase());

names.forEach(displayNormalized);
```

Đoạn thứ hai in các giá trị nhưng **không tạo danh sách chuẩn hóa**. Nếu một bước sau cần dữ liệu đã chuẩn hóa, cách thứ nhất biểu đạt rõ hơn và dễ kiểm thử hơn.

## 6. `Consumer.andThen`: nối hai hành động theo thứ tự

`Consumer<T>` có phương thức mặc định:

```java
Consumer<T> andThen(Consumer<? super T> after)
```

Nó tạo một Consumer mới, khi gọi `accept(value)` sẽ thực hiện:

1. Consumer ban đầu với `value`.
2. Consumer `after` với **cùng `value`**.

Ví dụ:

```java
import java.util.function.Consumer;

Consumer<String> audit = message ->
    System.out.println("AUDIT: " + message);

Consumer<String> notify = message ->
    System.out.println("NOTIFY: " + message);

Consumer<String> both = audit.andThen(notify);

both.accept("order-created");

// AUDIT: order-created
// NOTIFY: order-created
```

Điểm cần hiểu đúng: `andThen` **không truyền kết quả của Consumer đầu sang Consumer sau**, vì Consumer đầu không có giá trị trả về. Nó truyền **cùng một đối số gốc** cho cả hai.

### 6.1. Phân biệt `Consumer.andThen` và `Function.andThen`

```java
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, Integer> length = String::length;

Function<String, Integer> trimThenLength =
    trim.andThen(length);

System.out.println(trimThenLength.apply("  AB  ")); // 2
```

Với `Function`, đầu ra bước trước trở thành đầu vào bước sau:

```text
Function:
    T ── f ──> R ── g ──> V
```

Còn với `Consumer`:

```text
Consumer:
              ┌── first.accept(T)  ──> void
    T ────────┤
              └── after.accept(T)  ──> void
                 (chạy sau first)
```

Hai loại `andThen` cùng mang ý nghĩa “chạy sau”, nhưng có **kiểu dữ liệu khác nhau**.

### 6.2. Nếu Consumer đầu ném ngoại lệ

Theo hợp đồng, nếu Consumer đầu **ném exception**, Consumer sau **không được thực thi**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> events = new ArrayList<>();

Consumer<String> first = value -> {
    events.add("first");
    throw new IllegalStateException("failed");
};

Consumer<String> second =
    value -> events.add("second");

Consumer<String> chained = first.andThen(second);

try {
    chained.accept("x");
} catch (IllegalStateException exception) {
    System.out.println(exception.getMessage()); // failed
}

System.out.println(events); // [first]
```

Lưu ý: tác dụng phụ `events.add("first")` **đã xảy ra** trước khi ném lỗi. `andThen` không phải transaction và không có rollback.

### 6.3. `andThen(null)` không hợp lệ

`andThen` yêu cầu Consumer phía sau khác `null`; truyền `null` làm ném `NullPointerException` khi ghép. Nếu muốn “không có hành động thứ hai”, dùng một Consumer no-op:

```java
Consumer<String> noOp = ignored -> {};

Consumer<String> combined = audit.andThen(noOp);
```

### 6.4. Ghép nhiều hành động có làm chúng atomic không?

Không. `audit.andThen(notify)` chỉ nói về **thứ tự thực thi**. Nếu `audit` thành công nhưng `notify` thất bại, hệ thống có thể đã ghi audit nhưng chưa gửi thông báo.

Với nghiệp vụ quan trọng như thanh toán, phát sự kiện và lưu dữ liệu, cần cơ chế riêng như **outbox, transaction, idempotency, retry** hoặc xử lý bù trừ. Không thể suy ra an toàn giao dịch chỉ từ `andThen`.

## 7. `BiConsumer.andThen`: hai hành động dùng chung một cặp đối số

`BiConsumer<T,U>` có phương thức mặc định `andThen` tương tự:

```java
import java.util.function.BiConsumer;

BiConsumer<String, Integer> logQuantity =
    (sku, quantity) ->
        System.out.println("LOG " + sku + "=" + quantity);

BiConsumer<String, Integer> displayQuantity =
    (sku, quantity) ->
        System.out.println("DISPLAY " + sku + ": " + quantity);

BiConsumer<String, Integer> both =
    logQuantity.andThen(displayQuantity);

both.accept("BOOK", 2);

// LOG BOOK=2
// DISPLAY BOOK: 2
```

Cả hai nhận **cùng** `sku` và `quantity`. Nếu callback đầu ném exception, callback sau không chạy. Nếu callback phía sau là `null` thì không thể ghép.

### 7.1. Không nhầm `BiConsumer` với `BiFunction`

`BiFunction<T,U,R>` cho phép kết hợp hai đầu vào thành **một kết quả**:

```java
import java.util.function.BiFunction;

BiFunction<Long, Integer, Long> lineTotal =
    (unitPriceVnd, quantity) ->
        Math.multiplyExact(unitPriceVnd, quantity.longValue());

long total = lineTotal.apply(120_000L, 2);
// 240000
```

Trong khi đó:

```java
BiConsumer<Long, Integer> printLineTotal =
    (unitPriceVnd, quantity) ->
        System.out.println(
            Math.multiplyExact(unitPriceVnd, quantity.longValue())
        );

printLineTotal.accept(120_000L, 2);
// In 240000, không trả lại long.
```

Nếu nghiệp vụ cần dùng `total` ở bước sau, `BiFunction` hoặc phương thức thuần `calculateLineTotal` thường phù hợp hơn.

## 8. `Iterable.forEach`: Consumer chạy trên các phần tử

`Iterable<T>` có phương thức mặc định `forEach(Consumer<? super T> action)`. Với List:

```java
import java.util.List;

List<String> items = List.of("book", "pen", "notebook");

items.forEach(item ->
    System.out.println("Item: " + item)
);
```

Một method reference tương đương, nếu mục tiêu chỉ là in:

```java
items.forEach(System.out::println);
```

Với `List` có thứ tự, `Iterable.forEach` mặc định thực thi các phần tử theo thứ tự lặp của iterator trừ khi implementation ghi đè với hợp đồng khác. Ở đây danh sách `List.of` có encounter order rõ.

### 8.1. `forEach` có sửa danh sách không?

Bản thân thao tác `forEach` chỉ gọi callback. Nhưng **callback có thể sửa đối tượng khác**, kể cả danh sách đang được duyệt:

```java
import java.util.ArrayList;
import java.util.List;

List<String> values =
    new ArrayList<>(List.of("a", "b", "c"));

// Không nên:
// values.forEach(value -> values.add(value.toUpperCase()));
```

Nếu callback sửa cấu trúc của `ArrayList` trong khi duyệt, có thể gặp `ConcurrentModificationException` hoặc vi phạm giả định của iterator. Đây không phải cách hợp lệ để “vừa duyệt vừa tạo thêm phần tử”.

Thay vào đó, tạo kết quả mới:

```java
List<String> upper = values.stream()
    .map(String::toUpperCase)
    .toList();

// values vẫn là [a, b, c].
// upper chứa [A, B, C].
```

Nếu yêu cầu là **thay đổi danh sách có chủ đích**, dùng API phù hợp, ví dụ `List.replaceAll(UnaryOperator<E>)`, theo hợp đồng sửa tại chỗ. Đừng giấu việc sửa input trong một Consumer mang tên chung chung.

## 9. `Map.forEach`: trường hợp điển hình của `BiConsumer`

`Map<K,V>` có phương thức `forEach(BiConsumer<? super K, ? super V> action)`, vì mỗi phần tử của Map được xem là một cặp **khóa–giá trị**.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.BiConsumer;

Map<String, Integer> inventory = new LinkedHashMap<>();
inventory.put("BOOK", 3);
inventory.put("PEN", 5);

BiConsumer<String, Integer> display =
    (sku, quantity) ->
        System.out.println(sku + ": " + quantity);

inventory.forEach(display);

// BOOK: 3
// PEN: 5
```

Dùng `LinkedHashMap` ở ví dụ này giúp có **thứ tự lặp theo thứ tự chèn** trong cấu hình mặc định. Nếu thay bằng `HashMap`, không có bảo đảm thứ tự lặp tương tự. Không nên dựa trên một lần chạy có vẻ đúng thứ tự để khẳng định mọi Map đều ổn định theo thứ tự nhập.

### 9.1. Hai đối số chính là `key` và `value`

```java
inventory.forEach((key, value) -> {
    System.out.println("Key = " + key);
    System.out.println("Value = " + value);
});
```

Nếu muốn **biến đổi giá trị của Map** thay vì chỉ thực hiện tác dụng phụ, Java còn có `Map.replaceAll(BiFunction<? super K, ? super V, ? extends V>)`; phương thức này cần **giá trị mới**, nên không nhận `BiConsumer`.

```java
Map<String, Integer> mutableInventory = new LinkedHashMap<>();
mutableInventory.put("BOOK", 3);

mutableInventory.replaceAll((sku, quantity) -> quantity + 1);
// BOOK -> 4
```

`replaceAll` là thao tác **sửa Map**, cần gọi có chủ đích trên cấu trúc được phép cập nhật. `forEach` không tự động hiểu một callback `void` là phép thay giá trị.

### 9.2. Sửa Map trong khi `forEach` là một vấn đề riêng

Không nên thêm/xóa entry của một `HashMap` hoặc `LinkedHashMap` thông thường trong chính callback `forEach` nếu hợp đồng collection không cho phép. Muốn tạo kết quả mới từ Map, có thể duyệt nguồn rồi thêm vào một Map **khác** do hàm sở hữu:

```java
Map<String, Integer> source = Map.of(
    "BOOK", 3,
    "PEN", 5
);

Map<String, Integer> doubled = new LinkedHashMap<>();

source.forEach((sku, quantity) ->
    doubled.put(sku, quantity * 2)
);
```

Ví dụ này dùng mutation **cục bộ** trong `doubled` và không sửa `source`, nhưng vẫn có tác dụng phụ trong callback ở cấp cục bộ. Nếu cần kết quả bất biến/không lộ accumulator, có thể trả snapshot:

```java
Map<String, Integer> snapshot = Map.copyOf(doubled);
```

`Map.copyOf` tạo Map không cho phép cập nhật và không cho phép khóa/giá trị `null`; nó **không bảo đảm giữ thứ tự duyệt của LinkedHashMap**. Trong ví dụ `String`/`Integer` đều bất biến, snapshot không có vấn đề deep mutability.

## 10. `Optional.ifPresent` và `ifPresentOrElse`

`Optional<T>` biểu diễn một giá trị có thể có hoặc không. Nó có những API gắn trực tiếp với `Consumer`.

### 10.1. `ifPresent(Consumer<? super T>)`

```java
import java.util.Optional;

Optional<String> email =
    Optional.of("user@example.com");

email.ifPresent(value ->
    System.out.println("Send to " + value)
);
```

Consumer chỉ được gọi khi Optional có giá trị. Với `Optional.empty()`, callback không chạy:

```java
Optional.<String>empty()
    .ifPresent(System.out::println);
// Không in gì.
```

### 10.2. Phân biệt `ifPresent` và `map`

```java
Optional<String> raw =
    Optional.of("  HELLO  ");

Optional<String> normalized =
    raw.map(text -> text.trim().toLowerCase());

// normalized = Optional["hello"].
```

`Optional.map(Function)` tạo một **Optional mới** diễn tả kết quả biến đổi. `ifPresent(Consumer)` chỉ thực hiện hành động và trả `void`.

```java
raw.ifPresent(System.out::println);
// In "  HELLO  "; không tạo Optional đã chuẩn hóa.
```

Nếu cần tiếp tục pipeline thuần, dùng `map`, `filter` hoặc `flatMap` theo kiểu kết quả. Nếu cần **hành động cuối**, `ifPresent` là lựa chọn rõ ràng.

### 10.3. `ifPresentOrElse`

Từ Java 9, `Optional.ifPresentOrElse` nhận một `Consumer` cho nhánh có giá trị và một `Runnable` cho nhánh rỗng:

```java
Optional<String> maybeEmail = Optional.empty();

maybeEmail.ifPresentOrElse(
    value -> System.out.println("Email: " + value),
    () -> System.out.println("No email")
);

// No email
```

Hai nhánh đều thực hiện hành động, không trả một kết quả mới. Nếu nghiệp vụ cần **giá trị mặc định**, xem `orElse`, `orElseGet` hoặc trả một `Result` có thông tin lỗi; đừng dùng `ifPresentOrElse` chỉ để sửa biến ngoài và lấy kết quả gián tiếp.

## 11. Stream: `forEach` là terminal operation

Một Stream pipeline thường mô tả các phép biến đổi trước, chỉ thực thi khi có terminal operation. `Stream.forEach(Consumer<? super T>)` là một terminal operation: nó kích hoạt xử lý và trả `void`.

```java
import java.util.List;

List<String> items = List.of("book", "pen");

items.stream()
    .map(String::toUpperCase)
    .forEach(System.out::println);

// BOOK
// PEN
```

### 11.1. Thứ tự trong stream tuần tự và song song

Với stream tuần tự trên một List, ví dụ đơn giản thường thể hiện thứ tự phần tử. Nhưng `Stream.forEach` **không cam kết bảo toàn encounter order của pipeline trong mọi trường hợp**, đặc biệt với stream song song.

```java
import java.util.stream.IntStream;

IntStream.range(0, 10)
    .parallel()
    .forEach(System.out::println);

// Có thể in các số không theo thứ tự 0, 1, ..., 9.
```

Nếu hành động cần theo **encounter order** của một stream có thứ tự, có thể dùng `forEachOrdered`:

```java
IntStream.range(0, 10)
    .parallel()
    .forEachOrdered(System.out::println);

// In theo thứ tự 0 đến 9 đối với ordered source này.
```

`forEachOrdered` bảo toàn encounter order khi có order xác định, nhưng **không bảo đảm mọi callback chạy cùng một luồng cụ thể**, không tự làm một đối tượng dùng chung thread-safe và có thể hạn chế một số lợi ích song song.

### 11.2. Stream không phải nơi lý tưởng để phát sinh hiệu ứng bắt buộc

Các thao tác trung gian như `map`, `filter` và `peek` có thể được đánh giá lười hoặc được tối ưu hóa tùy terminal operation. Nếu side effect nằm trong một callback trung gian, chương trình có thể dễ bị hiểu sai về thời điểm và số lần thực thi.

```java
List<String> names = List.of("a", "b", "c");

long count = names.stream()
    .peek(System.out::println)
    .count();
```

Không nên dựa vào việc `peek` luôn in đủ ba phần tử: Stream có thể suy ra kích thước mà không cần duyệt từng phần tử trong một số pipeline. `peek` thích hợp hơn cho quan sát/debug, không phải bước bắt buộc để lưu dữ liệu hoặc tính phí.

### 11.3. Non-interference và statelessness

Các callback trong Stream, đặc biệt khi chạy song song, nên tránh:

- **Can thiệp nguồn đang duyệt** (sửa collection đầu vào trong callback).
- **Phụ thuộc trạng thái mutable dùng chung** giữa nhiều phần tử.
- **Giả định thứ tự gọi callback** khi API không bảo đảm.
- **Dùng exception như một giao thức kiểm soát luồng không có hợp đồng rõ**.

Nếu chỉ cần biến đổi danh sách, ưu tiên:

```java
List<String> upper = names.stream()
    .map(String::toUpperCase)
    .toList();
```

Nếu thực sự cần gửi các giá trị tới một hệ thống khác, phân biệt giai đoạn **chuẩn bị dữ liệu** và giai đoạn **thực hiện I/O**.

## 12. Vì sao Consumer có trạng thái chia sẻ nguy hiểm trong parallel Stream?

Xem một cách đếm phần tử sai:

```java
import java.util.stream.IntStream;

final int[] counter = {0};

IntStream.range(0, 100_000)
    .parallel()
    .forEach(value -> counter[0]++);

System.out.println(counter[0]);
// Không được bảo đảm bằng 100000.
```

`counter` là tham chiếu effectively final, nhưng phần tử `counter[0]` có thể sửa được. Phép `++` gồm đọc, cộng, ghi; nhiều luồng có thể xen kẽ làm **mất cập nhật**.

### 12.1. Những gì `final` không bảo đảm

`final` trên biến tham chiếu **không**:

- Đóng băng dữ liệu trong object.
- Làm phép `counter[0]++` thành atomic.
- Tự áp dụng đồng bộ cho các luồng.
- Bảo vệ tất cả bất biến của object chia sẻ.

Dùng một `AtomicInteger` có thể giải quyết việc tăng nguyên tử của **một biến đếm**, nhưng callback vẫn mang tác dụng phụ, và các bước nghiệp vụ gồm nhiều trường vẫn cần quy tắc đồng bộ riêng.

### 12.2. Tính tổng/đếm bằng terminal operation

```java
long count = IntStream.range(0, 100_000)
    .parallel()
    .count();

long sum = IntStream.rangeClosed(1, 100)
    .parallel()
    .asLongStream()
    .sum();

System.out.println(count); // 100000
System.out.println(sum);   // 5050
```

Khi có terminal operation diễn đạt chính xác phép gộp, ta không phải sửa một biến đếm ngoài pipeline.

### 12.3. Một Consumer đúng về thread-safety vẫn có thể sai về nghiệp vụ

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger processedCount = new AtomicInteger();

IntStream.range(0, 100)
    .parallel()
    .forEach(value -> processedCount.incrementAndGet());
```

Bộ đếm có thể cập nhật an toàn ở mức atomic, nhưng chương trình vẫn thực hiện hiệu ứng vào state chia sẻ. Nếu callback dùng để thanh toán, gửi mail hoặc ghi audit, thread-safety của counter không làm những hiệu ứng đó **idempotent** hay **có giao dịch**. Hãy chọn abstraction theo bản chất công việc, không chỉ theo việc code có chạy hết hay không.

## 13. Một ví dụ điển hình: làm mất tính thuần vì `forEach`

Giả sử muốn tạo danh sách nhãn sản phẩm:

```java
import java.util.ArrayList;
import java.util.List;

List<String> products = List.of("book", "pen");
List<String> labels = new ArrayList<>();

products.forEach(product ->
    labels.add(product.toUpperCase())
);
```

Mã có thể chạy đúng trong một luồng, nhưng callback sửa accumulator `labels` ngoài lambda. Đây là đột biến cục bộ nếu toàn bộ phương thức sở hữu `labels` và không lộ tham chiếu trong quá trình chạy; **không nhất thiết là sai**.

Tuy nhiên, trong trường hợp này, cách khai báo phép biến đổi bằng `map` đơn giản và diễn đạt ý định hơn:

```java
List<String> labels = products.stream()
    .map(String::toUpperCase)
    .toList();
```

So sánh:

| Cách viết | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| `forEach(labels::add)` | Gọi Consumer để sửa List kết quả | Có accumulator bên ngoài callback, cần quản lý quyền sở hữu |
| `map(...).toList()` | Ánh xạ giá trị rồi thu kết quả | Ít trạng thái mutable lộ ra trong pipeline |

Nếu bài toán có logic dừng sớm phức tạp hoặc dùng một builder mutable vì hiệu năng, **vòng lặp cục bộ rõ ràng** vẫn có thể là lựa chọn tốt. Không nên cố dùng `Consumer` như phép biến đổi giá trị chỉ vì muốn “viết theo lambda”.

## 14. `CompletableFuture.thenAccept`: hành động sau một kết quả bất đồng bộ

`CompletableFuture<T>` cho phép diễn tả một bước phụ thuộc vào kết quả tương lai. Khi callback cần **trả giá trị mới**, dùng `thenApply(Function)`. Khi callback chỉ **thực hiện hành động**, dùng `thenAccept(Consumer)`.

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> source =
    CompletableFuture.completedFuture("order-123");

CompletableFuture<Integer> length =
    source.thenApply(String::length);

CompletableFuture<Void> printed =
    source.thenAccept(value ->
        System.out.println("Received: " + value)
    );

System.out.println(length.join()); // 9
printed.join(); // Chờ hành động in hoàn tất hoặc nhận exception.
```

`thenAccept` trả `CompletableFuture<Void>`. `Void` ở đây biểu diễn **không có kết quả dữ liệu hữu ích**; nó vẫn đại diện cho việc **hoàn tất hay thất bại** của giai đoạn hành động.

### 14.1. `thenApply` và `thenAccept` phục vụ hai hợp đồng

```text
thenApply:
    CompletableFuture<T>
          │ Function<T,R>
          ▼
    CompletableFuture<R>

thenAccept:
    CompletableFuture<T>
          │ Consumer<T>
          ▼
    CompletableFuture<Void>
```

Nếu muốn tiếp tục làm việc với giá trị chuyển đổi, `thenApply` là lựa chọn đúng. Nếu cần lưu hoặc gửi đầu ra qua hành động có hiệu ứng, `thenAccept` diễn tả việc đó ở ranh giới.

### 14.2. Không đồng nghĩa callback luôn chạy trên luồng khác

Biến thể `thenAccept` **không có hậu tố `Async`** không cam kết tạo một luồng mới. Callback có thể chạy trên luồng hoàn tất giai đoạn trước hoặc luồng gọi đăng ký, tùy trạng thái và ngữ nghĩa `CompletableFuture`.

`thenAcceptAsync` yêu cầu thực thi bất đồng bộ theo executor mặc định hoặc executor được cung cấp, nhưng **không tự làm callback thread-safe**.

```java
import java.util.concurrent.Executor;

void schedulePrint(
    CompletableFuture<String> source,
    Executor executor
) {
    source.thenAcceptAsync(
        System.out::println,
        executor
    );
}
```

Ví dụ trên chỉ cho thấy chữ ký; với hệ thống thật cần giữ hoặc xử lý `CompletableFuture<Void>` được trả về để quan sát lỗi.

### 14.3. Nếu giai đoạn trước thất bại

Nếu `source` hoàn thành bất thường (*exceptionally*), callback của `thenAccept` **không chạy**; giai đoạn phụ thuộc cũng hoàn thành bất thường. Nếu chính Consumer ném exception, `CompletableFuture<Void>` phụ thuộc cũng có thể hoàn thành bất thường.

```java
CompletableFuture<String> failed = new CompletableFuture<>();
failed.completeExceptionally(
    new IllegalStateException("load failed")
);

CompletableFuture<Void> action =
    failed.thenAccept(System.out::println);

// Consumer không in gì, action hoàn thành exceptionally.
```

Khi gọi `join()` trên giai đoạn thất bại, người gọi có thể nhận `CompletionException` bọc nguyên nhân. Phải thiết kế chỗ xử lý exception, timeout và retry, thay vì cho rằng `void` đồng nghĩa “không thể thất bại”.

## 15. `thenAcceptBoth` và `whenComplete`: hai trường hợp nhận hai đối số

`BiConsumer` có vai trò rõ ràng với những API bất đồng bộ xử lý **hai giá trị** hoặc **kết quả–lỗi**.

### 15.1. `thenAcceptBoth`

`CompletableFuture.thenAcceptBoth` phối hợp hai giai đoạn thành công và chuyển hai kết quả vào một `BiConsumer`.

```java
CompletableFuture<String> orderId =
    CompletableFuture.completedFuture("O-001");

CompletableFuture<Long> totalVnd =
    CompletableFuture.completedFuture(240_000L);

CompletableFuture<Void> recorded =
    orderId.thenAcceptBoth(
        totalVnd,
        (id, amount) ->
            System.out.println(id + " => " + amount)
    );

recorded.join();
// O-001 => 240000
```

Hai tham số của BiConsumer có **hai kiểu riêng**, suy luận từ hai tương lai. Hành động chỉ chạy khi cả hai giai đoạn đáp ứng điều kiện thành công; nếu một giai đoạn hoàn thành exceptionally, giai đoạn phụ thuộc không có hai giá trị thành công để đưa cho callback.

### 15.2. `whenComplete`: quan sát kết quả hoặc lỗi

`CompletableFuture.whenComplete` nhận một `BiConsumer<? super T, ? super Throwable>`.

```java
CompletableFuture<String> task =
    CompletableFuture.completedFuture("OK");

CompletableFuture<String> observed =
    task.whenComplete((value, error) -> {
        if (error == null) {
            System.out.println("Success: " + value);
        } else {
            System.out.println("Failed: " + error.getMessage());
        }
    });

System.out.println(observed.join()); // OK
```

`whenComplete` hữu ích cho hành động quan sát như logging, metric hoặc cleanup phù hợp. Khác với `handle(BiFunction<T,Throwable,U>)`, `whenComplete` **không dùng kết quả của callback để thay thế giá trị trả về**; giai đoạn phụ thuộc thông thường giữ kết quả/exception của giai đoạn nguồn, trừ các quy tắc liên quan đến lỗi từ chính action.

### 15.3. Cần hiểu các trường hợp `null`

Khi `whenComplete` được gọi:

- Nếu nguồn thành công, đối số `error` là `null`.
- Nếu nguồn thất bại, đối số `value` thông thường là `null`.
- Nếu `T` được phép là `null`, `value == null` **không đủ** để xác định thất bại; phải kiểm tra `error`.

```java
CompletableFuture<String> nullable =
    CompletableFuture.completedFuture(null);

nullable.whenComplete((value, error) -> {
    if (error == null) {
        System.out.println("Completed normally");
    }
}).join();
```

Tương tự, nếu action trong `whenComplete` tự ném exception, giai đoạn phụ thuộc có thể thất bại; nếu nguồn đã thất bại thì exception của nguồn thường được ưu tiên theo hợp đồng. Vì vậy không nên đặt các thao tác rủi ro hoặc logic phục hồi nghiệp vụ trong `whenComplete` mà không hiểu thứ tự xử lý lỗi.

### 15.4. Nếu cần phục hồi bằng một giá trị

Dùng `handle` hoặc các phương thức phục hồi phù hợp:

```java
CompletableFuture<Integer> parsed =
    CompletableFuture.<String>failedFuture(
        new IllegalArgumentException("missing")
    ).handle((value, error) ->
        error == null ? value.length() : 0
    );

System.out.println(parsed.join()); // 0
```

`handle` nhận một `BiFunction` vì nó **trả giá trị mới**. `whenComplete` nhận `BiConsumer` vì nó phục vụ **hành động** chứ không trả giá trị thay thế.

## 16. Method reference và kiểu Consumer

Một method reference có thể đáp ứng `Consumer<T>` khi lời gọi mục tiêu nhận một đối số và phù hợp với vị trí **không dùng kết quả trả về**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

Consumer<String> print = System.out::println;

List<String> output = new ArrayList<>();

Consumer<String> append = output::add;

append.accept("A");
append.accept("B");

System.out.println(output); // [A, B]
```

`List.add(E)` trả `boolean`, nhưng khi được dùng làm target của functional interface trả `void`, giá trị trả về **bị bỏ qua**. Vì thế `output::add` có thể dùng làm Consumer dù `add` không có kiểu trả `void`.

**Hệ quả:** Chữ ký Consumer khiến người gọi không thấy tín hiệu `true/false` từ phương thức nguồn. Nếu giá trị trả về chứa thông tin nghiệp vụ quan trọng, đừng chọn Consumer chỉ để bỏ nó.

### 16.1. Method reference không tự làm thuần hành động

`output::add` vẫn sửa danh sách. `System.out::println` vẫn thực hiện I/O. Method reference chỉ là **cách viết gọn** thay cho lambda tương ứng.

### 16.2. Khi nào method reference gây hiểu nhầm?

Nếu mục tiêu là biến đổi:

```java
List<String> upper = List.of("a", "b").stream()
    .map(String::toUpperCase)
    .toList();
```

Dùng `String::toUpperCase` như `Function<String,String>` là đúng vì nó trả chuỗi mới. Dùng `forEach(String::toUpperCase)` chỉ gọi phương thức và **bỏ giá trị trả về**, không tạo danh sách chữ hoa và không thay đổi chuỗi `String` gốc.

```java
List<String> source = List.of("a", "b");

// Không tạo ra danh sách chữ hoa:
source.forEach(String::toUpperCase);

// Đúng mục tiêu biến đổi:
List<String> transformed =
    source.stream().map(String::toUpperCase).toList();
```

Vì `String` bất biến, lần gọi `toUpperCase` với kết quả bị bỏ qua không đem lại thay đổi hữu ích.

## 17. Consumer với checked exception: chữ ký không khai báo `throws`

Phương thức `Consumer.accept` không khai báo checked exception. Vì vậy một lambda dùng làm Consumer không thể tự ý ném checked exception chưa được xử lý như `IOException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Consumer;

// Ví dụ không biên dịch nếu bỏ xử lý checked exception:
// Consumer<Path> printLines = path ->
//     Files.readAllLines(path).forEach(System.out::println);
```

`Files.readAllLines` khai báo `throws IOException`, nên cần bắt lỗi, bọc lỗi theo hợp đồng hoặc dùng abstraction khác.

Một cách xử lý minh họa:

```java
Consumer<Path> printLines = path -> {
    try {
        Files.readAllLines(path)
            .forEach(System.out::println);
    } catch (IOException exception) {
        throw new java.io.UncheckedIOException(exception);
    }
};
```

Cách này chuyển checked exception sang unchecked exception. Nó **không biến lỗi thành kết quả có kiểu**, và caller cần biết `UncheckedIOException` có thể xảy ra.

### 17.1. Nếu lỗi là kết quả nghiệp vụ dự kiến

Thay vì dùng Consumer làm API cốt lõi, cân nhắc một hàm trả `Result<T,E>` hoặc kiểu kết quả chuyên biệt:

```java
record DeliveryResult(
    boolean success,
    String errorCode
) {}

@FunctionalInterface
interface Sender {
    DeliveryResult send(String message);
}
```

Đây chỉ là mô hình kiểu minh họa; trong ứng dụng thật nên dùng một sum type có các nhánh thành công/thất bại rõ để tránh trạng thái mâu thuẫn như `success = true` nhưng `errorCode` khác null.

**Nguyên tắc:** Nếu caller phải **ra quyết định theo kết quả của hành động**, một API chỉ trả `void` có thể quá nghèo thông tin. Không nhất thiết cố nhét mọi thao tác có thể thất bại vào `Consumer`.

## 18. Thiết kế Consumer như dependency injection cho hiệu ứng

Một lợi ích lớn của `Consumer<T>` là cho phép truyền **hành động cần thực hiện** vào phương thức, giúp tách tính toán và I/O.

Giả sử ứng dụng tạo biên nhận thanh toán từ dữ liệu đã được xác thực.

### 18.1. Phần tính toán thuần

```java
record Purchase(
    String id,
    long unitPriceVnd,
    int quantity
) {}

record Receipt(
    String purchaseId,
    long totalVnd
) {}

static Receipt calculateReceipt(Purchase purchase) {
    if (purchase.id() == null || purchase.id().isBlank()) {
        throw new IllegalArgumentException("Missing purchase id");
    }

    if (purchase.unitPriceVnd() < 0 || purchase.quantity() <= 0) {
        throw new IllegalArgumentException("Invalid purchase values");
    }

    long total = Math.multiplyExact(
        purchase.unitPriceVnd(),
        purchase.quantity()
    );

    return new Receipt(purchase.id(), total);
}
```

`calculateReceipt` không đọc database, không ghi file, không đổi trạng thái chia sẻ. Với dữ liệu đầu vào hợp lệ và không tràn `long`, nó cho kết quả xác định. Trong hợp đồng ở đây, lỗi đầu vào được biểu diễn bằng ngoại lệ; nếu lỗi validation là trường hợp nghiệp vụ thường xuyên, có thể chọn `Result<Receipt,ValidationError>` rõ hơn.

### 18.2. Phần điều phối nhận Consumer

```java
import java.util.Objects;
import java.util.function.Consumer;

static void processPurchase(
    Purchase purchase,
    Consumer<? super Receipt> sink
) {
    Objects.requireNonNull(sink, "sink");

    Receipt receipt = calculateReceipt(purchase);
    sink.accept(receipt);
}
```

Chức năng:

1. Kiểm tra và tính biên nhận bằng hàm thuần.
2. **Chỉ khi tính thành công**, gọi action `sink`.
3. `sink` quyết định cách xử lý hiệu ứng: in, ghi file, gửi API hoặc test.

Sử dụng:

```java
Purchase purchase = new Purchase("O-001", 120_000L, 2);

processPurchase(
    purchase,
    receipt -> System.out.println(
        receipt.purchaseId() + ": " + receipt.totalVnd()
    )
);

// O-001: 240000
```

Đây là một cách cụ thể để tổ chức **functional core, imperative shell**. `processPurchase` tự nó **không thuần** vì có gọi `sink.accept`. Nhưng phần tính toán có thể được test và tái sử dụng mà không cần môi trường I/O.

### 18.3. Caller quyết định chính sách hiệu ứng

Giữ một bản ghi vào danh sách trong test:

```java
import java.util.ArrayList;
import java.util.List;

List<Receipt> saved = new ArrayList<>();

processPurchase(
    new Purchase("O-002", 50_000L, 3),
    saved::add
);

System.out.println(saved.size());           // 1
System.out.println(saved.get(0).totalVnd()); // 150000
```

Trong test, `saved::add` là một fake sink. Việc nó có trạng thái là **có chủ đích và được kiểm soát trong phạm vi test**.

### 18.4. Hạn chế quan trọng: `void` không mang kết quả lưu

Nếu `sink` gửi bản ghi lên mạng, `Consumer.accept` chỉ cho phép caller biết “lời gọi trả về bình thường” hoặc “đã ném exception”; nó không mang kiểu kết quả riêng cho **ID đã lưu, mã lỗi, số lần retry**.

Khi cần phản hồi:

```java
@FunctionalInterface
interface ReceiptRepository {
    String save(Receipt receipt);
}
```

Một interface miền trả ID có thể phù hợp hơn `Consumer<Receipt>`. Khi có lỗi có kiểu, dùng một loại `Result` hay exception policy rõ. **Không nên ép một hoạt động trả kết quả thành Consumer rồi phải dựa vào biến ngoài để đọc kết quả.**

## 19. `BiConsumer` giúp truyền ngữ cảnh cùng giá trị

Trong nhiều hành động, chỉ giá trị chính là chưa đủ; callback cần thêm thông tin như **ID, khóa, vị trí dòng** hoặc loại sự kiện.

```java
import java.util.function.BiConsumer;

BiConsumer<String, Receipt> recordReceipt =
    (requestId, receipt) ->
        System.out.println(
            "request=" + requestId
            + ", amount=" + receipt.totalVnd()
        );

Receipt receipt = new Receipt("O-100", 250_000L);

recordReceipt.accept("REQ-777", receipt);
```

`BiConsumer<String, Receipt>` thể hiện hai đầu vào có ý nghĩa rõ. Tuy vậy, nếu hai giá trị luôn thuộc về **một đơn vị nghiệp vụ**, đóng chúng thành record có thể dễ đọc và tránh đảo thứ tự tham số:

```java
record ReceiptEvent(
    String requestId,
    Receipt receipt
) {}

Consumer<ReceiptEvent> recordEvent = event ->
    System.out.println(
        event.requestId() + ": " + event.receipt().totalVnd()
    );
```

Hai thiết kế đều hợp lệ:

- **BiConsumer** phù hợp khi một API vốn đưa riêng hai giá trị (như `Map.forEach`).
- **Consumer với record** phù hợp khi cặp dữ liệu là một thông điệp/event thống nhất, cần lưu, truyền hoặc bổ sung trường về sau.

Đừng tạo một `BiConsumer` chỉ vì muốn giảm số lớp; hãy chọn kiểu giúp **người gọi hiểu ý nghĩa** của đối số.

## 20. Chuỗi side effect và vấn đề thứ tự nghiệp vụ

Một hành động có thể cần nhiều bước:

```java
Consumer<Receipt> audit = receipt ->
    System.out.println("AUDIT " + receipt.purchaseId());

Consumer<Receipt> notifyCustomer = receipt ->
    System.out.println("NOTIFY " + receipt.purchaseId());

Consumer<Receipt> afterPayment =
    audit.andThen(notifyCustomer);
```

### 20.1. Thứ tự là một phần của hợp đồng

`audit.andThen(notifyCustomer)` **khác** `notifyCustomer.andThen(audit)` nếu hiệu ứng quan sát được. Ví dụ khách hàng có thể nhận thông báo trước khi audit được ghi, làm khó việc truy vết khi lỗi.

Định luật hợp thành của **hàm thuần** không cấp phép tráo thứ tự hành động có hiệu ứng. Phép ghép Consumer có thứ tự rõ, nhưng **không bảo đảm giao dịch**.

### 20.2. Điều gì xảy ra khi hành động thứ hai lỗi?

Giả sử bước audit thành công, bước gửi thông báo lỗi. `afterPayment.accept(receipt)` sẽ ném exception từ bước sau nhưng tác dụng phụ audit đã xảy ra. Retry cả chuỗi có thể ghi audit hai lần.

Chính vì vậy, khi cần độ tin cậy:

- Dùng ID/idempotency key ổn định.
- Phân biệt lỗi có thể retry và lỗi vĩnh viễn.
- Lưu trạng thái tiến độ hoặc dùng outbox/queue theo thiết kế hệ thống.
- Xác định cơ chế xử lý một phần và bù trừ khi cần.
- Tránh dùng `Consumer.andThen` như một giải pháp duy nhất cho workflow giao dịch.

### 20.3. Không thể “khôi phục dữ liệu” từ Consumer đã chạy

Một Consumer không trả giá trị. Nếu cần tính toán bước tiếp theo dựa trên **kết quả thực thi hành động**, thì chữ ký `void` không đủ. Hãy thiết kế kiểu trả kết quả riêng, ví dụ `DeliveryOutcome`, `Result` hoặc một `CompletableFuture<Result<...>>` nếu bất đồng bộ.

## 21. Consumer và tính lười: thời điểm gọi quan trọng

`Consumer` là một đối tượng biểu diễn hành động; **tạo Consumer không tự chạy hành động**.

```java
Consumer<String> print = value ->
    System.out.println("Value: " + value);

// Chưa in gì.
print.accept("A");
// Bây giờ mới in.
```

Điều này khác giữa **đăng ký callback** và **thực thi callback**. Với Stream, CompletableFuture, event listener hoặc GUI, thời điểm gọi có thể cách xa thời điểm tạo.

### 21.1. Capture trạng thái có thể thay đổi

```java
import java.util.ArrayList;
import java.util.List;

final List<String> messages = new ArrayList<>();

Consumer<String> append = messages::add;

append.accept("A");
System.out.println(messages); // [A]

append.accept("B");
System.out.println(messages); // [A, B]
```

Biến `messages` là tham chiếu effectively final, nhưng object được tham chiếu vẫn mutable.

### 21.2. Đọc live state và snapshot khác nhau

```java
import java.util.function.IntConsumer;

final int[] factor = {2};

IntConsumer live =
    value -> System.out.println(value * factor[0]);

final int snapshotFactor = factor[0];

IntConsumer fixed =
    value -> System.out.println(value * snapshotFactor);

factor[0] = 3;

live.accept(10);  // 30
fixed.accept(10); // 20
```

Nếu hành động dùng dữ liệu tại lúc **lên lịch**, snapshot là lựa chọn phù hợp. Nếu dùng dữ liệu mới nhất tại lúc **thực thi**, cần thiết kế live state và đồng bộ thích hợp nếu đa luồng.

**Cú pháp lambda không xác định rõ thời điểm dữ liệu được chụp**: với primitive là giá trị capture; với tham chiếu mutable, callback có thể đọc state mới của object khi chạy.

## 22. Consumer có thể giữ sống đối tượng lâu hơn dự kiến

Một Consumer được lưu trong event bus, executor, GUI listener hoặc collection có thể giữ tham chiếu tới những object mà nó sử dụng.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<byte[]> largeCache = new ArrayList<>();
largeCache.add(new byte[1_000_000]);

Consumer<String> listener = event ->
    System.out.println(event + ", cacheSize=" + largeCache.size());
```

Nếu hệ thống giữ `listener` lâu dài, `largeCache` có thể cũng được giữ sống vì callback cần đọc nó. Phải cân nhắc vòng đời của callback và dữ liệu bị capture.

Nếu chỉ cần **kích thước tại thời điểm đăng ký**:

```java
final int snapshotSize = largeCache.size();

Consumer<String> listenerWithSnapshot = event ->
    System.out.println(event + ", cacheSize=" + snapshotSize);
```

Phiên bản này không cần giữ tham chiếu đến danh sách lớn qua `listenerWithSnapshot`, nhưng **thay đổi ý nghĩa** từ kích thước mới nhất sang kích thước tại lúc đăng ký. Phải chọn theo hợp đồng nghiệp vụ.

Khi API yêu cầu hủy đăng ký bằng đúng tham chiếu listener, hãy lưu Consumer đã đăng ký để hủy chính xác thay vì tạo một lambda “trông giống hệt” rồi giả định cùng identity.

## 23. Chuyên biệt cho primitive: `IntConsumer`, `LongConsumer` và `ObjIntConsumer`

`Consumer<Integer>` dùng kiểu wrapper `Integer`. Với dữ liệu nguyên thủy lớn, Java có các functional interface chuyên biệt tránh việc phải chuyển đổi wrapper không cần thiết.

```java
import java.util.function.IntConsumer;
import java.util.function.LongConsumer;
import java.util.function.DoubleConsumer;

IntConsumer printInt = System.out::println;
LongConsumer printLong = System.out::println;
DoubleConsumer printDouble = System.out::println;

printInt.accept(10);
printLong.accept(100L);
printDouble.accept(1.5);
```

BiConsumer cũng có một số dạng hai đối số chuyên biệt: `ObjIntConsumer<T>`, `ObjLongConsumer<T>` và `ObjDoubleConsumer<T>`.

```java
import java.util.function.ObjIntConsumer;

ObjIntConsumer<String> printStock =
    (sku, quantity) ->
        System.out.println(sku + ": " + quantity);

printStock.accept("BOOK", 2);
```

| Giao diện | Dạng tham số | Phương thức |
| --- | --- | --- |
| `Consumer<Integer>` | `Integer` | `accept(Integer)` |
| `IntConsumer` | `int` | `accept(int)` |
| `LongConsumer` | `long` | `accept(long)` |
| `DoubleConsumer` | `double` | `accept(double)` |
| `BiConsumer<T,Integer>` | `T, Integer` | `accept(T,Integer)` |
| `ObjIntConsumer<T>` | `T, int` | `accept(T,int)` |

Khi tối ưu các vòng lặp xử lý lượng dữ liệu lớn, có thể cân nhắc primitive specialization để giảm boxing/unboxing. Tuy nhiên, không nên tạo API quá nhiều biến thể chỉ để tối ưu giả định; hãy đo chi phí thực tế trên môi trường triển khai.

## 24. Kiểm thử Consumer: xác minh hiệu ứng thay vì chỉ giá trị trả về

Vì `Consumer.accept` trả `void`, không thể chỉ so sánh giá trị kết quả như với hàm thuần. Ta cần xác minh **hành vi có thể quan sát**:

- Có gọi Consumer hay không?
- Đối số được truyền có đúng không?
- Gọi bao nhiêu lần?
- Có đúng thứ tự không?
- Khi lỗi, bước sau có bị bỏ qua không?
- Khi callback ném exception, lớp điều phối xử lý thế nào?
- Có phát sinh hiệu ứng lặp khi retry hay không?

### 24.1. Fake Consumer với danh sách ghi nhận

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> calls = new ArrayList<>();

Consumer<String> fake = calls::add;

fake.accept("first");
fake.accept("second");

// Kiểm tra kỳ vọng trong test:
// calls.equals(List.of("first", "second")) == true
```

Trong test, sửa `calls` là có chủ đích để quan sát side effect. Không nên chuyển cách này thành một shared accumulator trong parallel Stream mà không có đồng bộ.

### 24.2. Kiểm thử thứ tự `andThen`

```java
List<String> calls = new ArrayList<>();

Consumer<String> first = value ->
    calls.add("first:" + value);

Consumer<String> second = value ->
    calls.add("second:" + value);

first.andThen(second).accept("X");

// calls = ["first:X", "second:X"]
```

Kiểm thử này bảo vệ thứ tự hợp đồng **hai hành động cùng nhận một đối số**.

### 24.3. Kiểm thử khi hành động đầu lỗi

```java
List<String> calls = new ArrayList<>();

Consumer<String> failing = value -> {
    calls.add("failing");
    throw new IllegalStateException("problem");
};

Consumer<String> afterward = value ->
    calls.add("afterward");

try {
    failing.andThen(afterward).accept("X");
} catch (IllegalStateException expected) {
    // Trường hợp lỗi dự kiến trong test.
}

// calls chỉ chứa ["failing"].
```

Điều kiện quan trọng không chỉ là **có exception**, mà còn là hành động sau **không chạy**. Nếu callback đầu đã thực hiện một hiệu ứng trước khi lỗi, test cũng cần phản ánh hiệu ứng đã xảy ra.

### 24.4. Test của functional core không cần Consumer thực

Với ví dụ biên nhận, kiểm tra `calculateReceipt` bằng input/output, không cần database, log hay mock. Chỉ trong test của `processPurchase` mới thay `sink` bằng fake Consumer để xác minh **lời gọi hiệu ứng**.

Phân chia này giảm số test phải setup tài nguyên bên ngoài và giúp phân biệt lỗi tính toán với lỗi điều phối.

## 25. Các lỗi thiết kế thường gặp

### Lỗi 1 — Dùng `Consumer` để tính và trả dữ liệu

`Consumer` không trả kết quả, nên đừng sửa biến ngoài chỉ để “lấy kết quả từ lambda”. Nếu cần giá trị, chọn `Function`, `BiFunction`, `map`, `reduce` hoặc phương thức thuần.

### Lỗi 2 — Nghĩ rằng mọi Consumer đều thuần vì dùng lambda

`message -> System.out.println(message)` vẫn có I/O. `list::add` vẫn sửa List. Cú pháp không xóa tác dụng phụ.

### Lỗi 3 — Nghĩ `final` bảo vệ trạng thái của object

`final List<String> x` chỉ ngăn gán lại biến `x`; `x.add(...)` vẫn có thể sửa danh sách nếu implementation cho phép.

### Lỗi 4 — Ghép Consumer bằng `andThen` rồi coi đó là transaction

`andThen` chỉ diễn tả thứ tự. Khi action sau thất bại, hiệu ứng action trước không tự được hoàn tác.

### Lỗi 5 — Dùng `Map.forEach` mà giả định Map nào cũng giữ thứ tự chèn

`HashMap` không cam kết thứ tự lặp như `LinkedHashMap`. Nếu thứ tự output là nghiệp vụ, cần chọn collection và hợp đồng phù hợp.

### Lỗi 6 — Dùng Consumer có accumulator dùng chung trong parallel Stream

`ArrayList.add` hoặc `counter[0]++` không tự an toàn khi nhiều luồng gọi đồng thời. Ưu tiên `collect`, `reduce`, `count` và các thao tác chuẩn.

### Lỗi 7 — Đặt hiệu ứng bắt buộc trong `peek`

Stream có thể tối ưu bỏ việc duyệt từng phần tử khi terminal operation không cần. `peek` không phải phương án tin cậy để gửi email, ghi DB hay thay đổi trạng thái quan trọng.

### Lỗi 8 — Bỏ qua lỗi vì `accept` trả `void`

`void` không đồng nghĩa không lỗi. Callback có thể ném exception; trong `CompletableFuture`, lỗi có thể làm stage hoàn thành exceptionally. Cần chính sách error handling rõ.

### Lỗi 9 — Dùng `BiConsumer` chỉ để tránh tạo record có tên

Nếu hai giá trị là một thông điệp nghiệp vụ thống nhất, record có thể thể hiện ý nghĩa rõ, cho phép thêm trường và giảm nguy cơ truyền nhầm thứ tự đối số.

### Lỗi 10 — Dựa vào callback chạy đúng một lần

Một số cơ chế retry, listener hoặc điều phối bất đồng bộ có thể gọi lại action theo chính sách. Không được mặc định một Consumer phục vụ thanh toán hay lưu DB được gọi đúng một lần trong toàn bộ vòng đời hệ thống nếu chưa có bảo đảm. **Idempotency** cần được thiết kế ở tầng nghiệp vụ.

## 26. Một bài toán tổng hợp: tiếp nhận đơn và phát hiệu ứng có kiểm soát

Hãy xây luồng gồm các giai đoạn:

```text
Purchase đã được parse
       │
       ▼
calculateReceipt(Purchase) ───────> Receipt
     (lõi thuần)
       │
       ▼
Kiểm tra điều kiện nghiệp vụ bổ sung
       │
       ▼
Consumer<Receipt> save
       │
       ▼
Consumer<Receipt> notify
       │
       ▼
Trả trạng thái điều phối / phát lỗi
```

Có thể viết phiên bản đơn giản:

```java
static void process(
    Purchase purchase,
    Consumer<Receipt> save,
    Consumer<Receipt> notify
) {
    Receipt receipt = calculateReceipt(purchase);
    save.andThen(notify).accept(receipt);
}
```

Với mức bài học này, phiên bản trên minh họa việc **đưa hành động thành tham số** và ghép thứ tự. Nhưng nếu hành động `save` hoặc `notify` tương tác hệ thống thật, hãy phân tích:

1. Nếu `save` lỗi trước khi lưu xong, `notify` không được gọi.
2. Nếu `save` lưu xong nhưng `notify` lỗi, có trạng thái **đã lưu nhưng chưa thông báo**.
3. Retry cả `process` có thể lặp lại `save`.
4. `Consumer<Receipt>` không trả ID bản ghi đã lưu hoặc mã lỗi có kiểu.
5. Nếu cần độ tin cậy cao, nên tách **hợp đồng repository** và **hợp đồng phát sự kiện** với kết quả/transaction/idempotency rõ.

### 26.1. Một hướng thiết kế chắc chắn hơn

Thay vì dùng Consumer cho mọi thao tác nghiệp vụ, dùng những interface **trả kết quả** ở nơi cần:

```java
interface ReceiptStore {
    String save(Receipt receipt);
}

interface ReceiptNotifier {
    void notifySaved(String receiptId);
}
```

Lớp điều phối phải xử lý các trạng thái thất bại theo chính sách hệ thống. Có thể kết hợp transaction/outbox hoặc một cơ chế phát sự kiện có khả năng retry; điều đó không thể chỉ diễn đạt bằng `Consumer.andThen`.

**Bài học thiết kế:** Consumer hữu ích ở ranh giới hành động đơn giản, nhưng không nên **ép mọi hiệu ứng có kết quả** vào một giao diện không trả về giá trị.

## 27. Bài tập thực hành

### Bài 1 — Dự đoán kiểu giao diện

Với các yêu cầu sau, chọn `Consumer`, `BiConsumer`, `Function`, `BiFunction` hoặc `Predicate`:

1. Nhận một tên và in ra console.
2. Nhận mã sản phẩm và số lượng, in một dòng.
3. Nhận `Order` rồi trả `String` là mã đơn.
4. Nhận giá và số lượng rồi trả tổng tiền.
5. Nhận `Order` và kiểm tra đã thanh toán chưa.

**Đáp án định hướng:** Lần lượt `Consumer`, `BiConsumer`, `Function`, `BiFunction`, `Predicate`.

### Bài 2 — Viết một Consumer và một BiConsumer

Viết:

```java
Consumer<String> printUppercase = ...;
BiConsumer<String, Integer> printStock = ...;
```

Yêu cầu: `printUppercase.accept("java")` in `JAVA`; `printStock.accept("PEN", 4)` in `PEN: 4`. Không sửa đối số đầu vào.

### Bài 3 — Kiểm tra `andThen`

Cho `first` ghi `"first:" + x` và `second` ghi `"second:" + x` vào danh sách test. Gọi `first.andThen(second).accept("A")`. Dự đoán nội dung và thứ tự. Sau đó sửa `first` để ném exception; xác định `second` có được gọi không.

### Bài 4 — Vì sao `forEach` không trả danh sách mới?

So sánh:

```java
List<String> source = List.of("a", "b");

source.forEach(String::toUpperCase);

List<String> upper = source.stream()
    .map(String::toUpperCase)
    .toList();
```

Giải thích vì sao lời gọi đầu không làm `source` trở thành `["A","B"]` và không trả một danh sách. Nêu vai trò của `Function` trong `map`.

### Bài 5 — `Map.forEach` có hai tham số gì?

Tạo `LinkedHashMap<String,Integer>` gồm hai sản phẩm. In từng cặp bằng `BiConsumer`, rồi chuyển một bản sao thành Map giá trị tăng gấp đôi. Không sửa Map nguồn và giải thích tại sao `replaceAll` có hợp đồng khác `forEach`.

### Bài 6 — `Optional.ifPresentOrElse`

Cho `Optional<String> maybeEmail`. Viết hai callback: nếu có email, in người nhận; nếu rỗng, in `"No email"`. Giải thích vì sao callback thứ hai dùng `Runnable` thay vì `Consumer`.

### Bài 7 — Parallel Stream và bộ đếm mutable

Phân tích:

```java
final int[] count = {0};

IntStream.range(0, 1000)
    .parallel()
    .forEach(i -> count[0]++);
```

Vì sao `count[0]` không được bảo đảm là 1000? Viết lại bằng terminal operation không sửa biến chia sẻ.

### Bài 8 — Đối chiếu `thenApply` và `thenAccept`

Từ `CompletableFuture.completedFuture("ABC")`, viết:

- `thenApply` để tạo `CompletableFuture<Integer>` là độ dài chuỗi.
- `thenAccept` để tạo `CompletableFuture<Void>` có hành động in.
- Cách quan sát ngoại lệ nếu Consumer ném lỗi.

### Bài 9 — `whenComplete` khác `handle` thế nào?

Tạo một CompletableFuture thành công và một future thất bại. Viết callback `whenComplete((value, error) -> ...)` để ghi nhật ký. Sau đó dùng `handle` để phục hồi lỗi bằng giá trị mặc định. Nêu rõ tại sao `whenComplete` không phải phép thay giá trị thất bại như `handle`.

### Bài 10 — Phân tách tính tiền và gửi kết quả

Dùng `Purchase`, `Receipt` và `calculateReceipt`. Viết `processPurchase` nhận `Consumer<Receipt>` rồi kiểm thử bằng một danh sách `saved`. Bảo đảm khi `calculateReceipt` ném lỗi trước khi tạo Receipt thì Consumer **không được gọi**.

### Bài 11 — Chọn `Consumer` hay interface nghiệp vụ

Một thao tác lưu biên nhận phải trả ID lưu, có thể thất bại vì phiên bản dữ liệu cũ. Có nên nhận `Consumer<Receipt>` không? Đề xuất chữ ký và kiểu kết quả mang thông tin đủ để caller xử lý, thay vì giấu ID trong biến mutable bên ngoài.

### Bài 12 — Phân tích retry và tính idempotent

Có hai Consumer `save` và `notify` được ghép bằng `andThen`. `save` thành công, `notify` lỗi, lớp ngoài retry cả chuỗi. Liệt kê các hiệu ứng có thể lặp lại và thiết kế idempotency key hoặc outbox thích hợp để tránh gửi/lưu trùng ngoài ý muốn.

### Bài 13 — Capture trạng thái và thời điểm thực thi

Một callback `Consumer<Order>` đọc mức phí từ một object cấu hình mutable. Object có thể thay đổi sau khi đăng ký callback. Hãy đề xuất hai cách làm: dùng **mức phí tại thời điểm tạo yêu cầu** và dùng **mức phí mới nhất tại thời điểm xử lý**. Xác định cách đồng bộ và kiểm thử tương ứng.

### Bài 14 — Method reference bỏ kết quả trả về

Giải thích vì sao `Consumer<String> add = list::add` hợp lệ dù `List.add` trả `boolean`. Khi nào việc bỏ giá trị trả về là một sai lầm nghiệp vụ?

## 28. Câu hỏi tự đánh giá

1. `Consumer<T>` nằm ở package nào và có phương thức trừu tượng nào?
2. `BiConsumer<T,U>` khác `Consumer<T>` ở số lượng và ý nghĩa đối số ra sao?
3. Tại sao `accept` trả `void` nhưng vẫn có thể ném exception?
4. Một Consumer có bắt buộc gây tác dụng phụ không?
5. Vì sao `Stream.map` cần `Function` chứ không nhận `Consumer` để biến đổi dữ liệu?
6. `Consumer.andThen` truyền **giá trị nào** cho Consumer thứ hai?
7. Nếu Consumer đầu ném exception, Consumer thứ hai có chạy không?
8. `Consumer.andThen` có bảo đảm transaction hoặc rollback không?
9. `BiConsumer.andThen` khác `BiFunction.andThen` ở đâu?
10. `Iterable.forEach` sử dụng giao diện nào?
11. `Map.forEach` chuyển những đối số nào tới `BiConsumer`?
12. Khi nào nên dùng `LinkedHashMap` thay `HashMap` để kiểm soát thứ tự lặp?
13. `Optional.ifPresent` khác `Optional.map` như thế nào?
14. `Optional.ifPresentOrElse` dùng giao diện nào cho nhánh rỗng?
15. `Stream.forEach` có phải một terminal operation không?
16. `forEachOrdered` bảo đảm điều gì trên stream có encounter order?
17. Vì sao Consumer làm thay đổi `ArrayList` dùng chung có thể không an toàn trong parallel Stream?
18. `AtomicInteger` có tự làm callback thuần không?
19. Khi nào một phép `count` hoặc `sum` tốt hơn Consumer sửa accumulator?
20. `CompletableFuture.thenAccept` trả loại kết quả nào?
21. Nếu nguồn của `thenAccept` hoàn thành exceptionally, Consumer có chạy không?
22. `thenApply` và `thenAccept` khác nhau thế nào về dữ liệu được trả?
23. `thenAcceptBoth` và `whenComplete` dùng `BiConsumer` cho hai mục tiêu nào?
24. `whenComplete` có tự phục hồi bằng một giá trị mới không?
25. Vì sao method reference `String::toUpperCase` trong `forEach` không thay đổi chuỗi gốc?
26. Vì sao `Consumer<Path>` không cho phép tự động truyền ra `IOException` được khai báo checked?
27. Tại sao `final` trên biến List bị capture không làm List bất biến?
28. Nếu một Consumer được đăng ký lâu dài, nó có thể ảnh hưởng vòng đời đối tượng ra sao?
29. Khi nào Consumer với record sự kiện dễ đọc hơn BiConsumer nhận hai tham số?
30. Làm thế nào kiểm thử một Consumer khi nó không có giá trị trả về?

## 29. Tổng kết: Consumer là ranh giới hành động, không phải phép biến đổi giá trị

Các chữ ký cần nhớ:

```text
Consumer<T>:
    void accept(T value)

BiConsumer<T,U>:
    void accept(T first, U second)

Function<T,R>:
    R apply(T value)

BiFunction<T,U,R>:
    R apply(T first, U second)
```

`Consumer` và `BiConsumer` giúp **truyền hành động như một giá trị hàm**, từ đó tách cách xử lý hiệu ứng khỏi nơi điều phối. Chúng xuất hiện tự nhiên trong `forEach`, `Map`, `Optional`, `CompletableFuture` và nhiều callback API của Java.

Nhưng **không trả về giá trị** không đồng nghĩa “an toàn”, “thuần” hay “không thể lỗi”. Một Consumer có thể sửa state, gọi I/O, ném exception, giữ tham chiếu mutable, hoặc chạy nhiều lần theo chính sách của hệ thống. `andThen` chỉ sắp thứ tự hành động, không tạo một giao dịch nguyên tử. Trong Stream song song, callback sửa dữ liệu chia sẻ có thể gây race; trong hệ thống bất đồng bộ, lỗi và retry phải được mô hình hóa riêng.

Khi thiết kế phần mềm theo Functional Programming, hãy ưu tiên **Function và kiểu dữ liệu kết quả** cho các phép tính, xác thực và biến đổi; sử dụng **Consumer/BiConsumer tại ranh giới có hiệu ứng** khi hợp đồng thật sự là “nhận dữ liệu và thực hiện hành động”. Nếu caller cần biết kết quả lưu, mã lỗi hoặc ID mới, hãy **trả những thông tin đó bằng một interface có kiểu thích hợp**, thay vì giấu chúng trong tác dụng phụ.

**Thông điệp cuối:** Hãy chọn functional interface theo **hợp đồng đầu vào–đầu ra**, không chỉ theo cú pháp lambda. Consumer/BiConsumer là công cụ hữu ích khi hành động được gọi đúng chỗ, có thứ tự, lỗi và quyền sở hữu được thiết kế rõ ràng — còn phần lõi biến đổi vẫn nên dễ suy luận và dễ kiểm thử.
