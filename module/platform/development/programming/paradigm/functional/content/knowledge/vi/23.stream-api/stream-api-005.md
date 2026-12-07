# flatMap và mapMulti khi một phần tử tạo nhiều kết quả

## Mục tiêu học tập

Trong **Stream API** của Java, phép biến đổi đơn giản thường đưa mỗi giá trị đầu vào thành **một** giá trị đầu ra: `Stream<T>.map` nhận hàm `T → R` rồi tạo `Stream<R>`. Nhưng không phải bài toán nào cũng có quan hệ một–một. Một dòng văn bản có thể tạo nhiều từ; một đơn hàng chứa nhiều sản phẩm; một giá trị đầu vào có thể tạo **không, một hoặc nhiều** kết quả; một cấu trúc chứa các danh sách con cần được làm phẳng thành một luồng giá trị.

Hai phép toán giải quyết kiểu bài toán này là:

- **`flatMap`:** với mỗi phần tử, gọi một hàm **trả về Stream con**, rồi nối các phần tử của những Stream con vào luồng kết quả.
- **`mapMulti`:** với mỗi phần tử, gọi một hàm nhận **bộ tiêu thụ kết quả** (*downstream consumer*); hàm chủ động phát ra không, một hoặc nhiều kết quả bằng `accept`, không cần tự tạo Stream con cho từng phần tử.

Cả hai cùng thể hiện tư duy lập trình hàm: biến đổi dữ liệu thành luồng kết quả, hợp thành các thao tác và tách phần quyết định thuần khỏi tác dụng phụ. Tuy nhiên, chúng có **hợp đồng callback, yêu cầu phiên bản Java và đặc điểm thực thi khác nhau**; chọn đúng giúp code sáng nghĩa và tránh hiểu lầm về lazy evaluation.

Sau bài học, người học có thể:

- Phân biệt `map`, `filter`, `flatMap`, `mapMulti` theo **số kết quả mỗi phần tử** và chữ ký kiểu.
- Giải thích chính xác vì sao `map` trên một callback trả Stream tạo `Stream<Stream<R>>`, còn `flatMap` trả `Stream<R>`.
- Viết callback `flatMap` trả `Stream.empty()`, `Stream.of(...)` hoặc Stream sinh từ collection.
- Viết callback `mapMulti` dùng `downstream.accept(...)`, tránh giữ `downstream` để dùng sau.
- Áp dụng cho danh sách lồng, `Optional`, parser và đối tượng nghiệp vụ; biết khi nào cần giữ lỗi thay vì âm thầm bỏ dữ liệu.
- Sử dụng `flatMapToInt`, `mapMultiToInt` và `IntStream.mapMulti` trong bài toán dữ liệu nguyên thủy.
- Hiểu tác động của **lazy evaluation, short-circuit, parallel stream, thứ tự kết quả, tài nguyên và side effect**.
- Đọc các ví dụ Java 17+ hoàn chỉnh và lựa chọn phép toán phù hợp với yêu cầu thật.

> **Phiên bản:** `Stream.flatMap` có từ Java 8; `Optional.stream` có từ Java 9; `String.isBlank`/`strip` có từ Java 11; **`Stream.mapMulti` và các biến thể `mapMultiToInt`, `mapMultiToLong`, `mapMultiToDouble` xuất hiện từ Java 16**. Các chương trình đầy đủ trong bài hướng tới **JDK 17 trở lên**. Khi hỗ trợ Java 8–15, dùng `flatMap` hoặc một phương án tương thích thay vì sao chép trực tiếp mã `mapMulti`.

## 1. Từ một–một sang không–một–nhiều

Xét tập câu:

```java
List<String> lines = List.of(
    "học lập trình hàm",
    "Java Stream API",
    "map và flatMap"
);
```

Nếu mục tiêu là tính **độ dài từng câu**, một đầu vào tạo một đầu ra:

```java
List<Integer> lengths = lines.stream()
    .map(String::length)
    .toList();

// Một độ dài cho mỗi dòng.
```

Nếu mục tiêu là **lấy từng từ**, một câu sinh nhiều từ. Dùng `map` với `split` sẽ tạo mảng lồng:

```java
List<String[]> groupedWords = lines.stream()
    .map(line -> line.split("\\s+"))
    .toList();

// Có ba phần tử kiểu String[],
// mỗi phần tử là các từ trong một dòng.
```

Nếu muốn một `List<String>` các từ, cần làm phẳng **một lớp tập hợp**.

### 1.1. Bốn phép toán khác nhau ở đâu?

| Phép toán | Callback / ý định | Số đầu ra cho một đầu vào | Ví dụ |
| --- | --- | --- | --- |
| `map` | `T → R` | Một | Chuỗi → độ dài |
| `filter` | `T → boolean` | Không hoặc một bản gốc | Chỉ giữ số dương |
| `flatMap` | `T → Stream<R>` | Không, một hoặc nhiều | Câu → Stream từ |
| `mapMulti` | `(T, Consumer<R>) → void` | Không, một hoặc nhiều | Câu → gọi `accept` cho từng từ |

Viết theo ký pháp kiểu:

```text
map      : (T → R)                  → Stream<T> → Stream<R>
filter   : (T → boolean)            → Stream<T> → Stream<T>
flatMap  : (T → Stream<R>)          → Stream<T> → Stream<R>
mapMulti : ((T, Consumer<R>) → void)→ Stream<T> → Stream<R>
```

`flatMap` và `mapMulti` có chung **hình dạng kết quả đầu ra**, nhưng khác cách callback tạo dữ liệu. `mapMulti` không phải một biến thể đặt tên khác của `filter`: nó có thể tạo **nhiều** phần tử mới từ một giá trị đầu vào.

### 1.2. Bài toán có thể phát 0, 1 hoặc N kết quả

Ví dụ quy tắc mở rộng mã số:

```java
// Số âm: không tạo kết quả.
// Số 0: tạo một kết quả 0.
// Số dương n: tạo n bản sao của n.
List<Integer> expanded = Stream.of(-2, 0, 2, 3)
    .flatMap(n -> {
        if (n < 0) return Stream.<Integer>empty();
        if (n == 0) return Stream.of(0);
        return IntStream.range(0, n)
            .mapToObj(ignored -> n);
    })
    .toList();

// [0, 2, 2, 3, 3, 3]
```

Đây là phép biến đổi **một–nhiều với số lượng không cố định**, chứ không chỉ lọc hoặc ánh xạ thông thường.

## 2. flatMap: biến một phần tử thành một Stream rồi làm phẳng

Chữ ký khái niệm của `Stream<T>.flatMap`:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper
);
```

Đọc từ trong ra ngoài:

1. Có một phần tử kiểu `T`.
2. Gọi `mapper.apply(t)` để nhận một `Stream` con chứa các `R`.
3. Cho các phần tử con đi vào luồng kết quả `Stream<R>`.
4. Tiếp tục với các phần tử nguồn khác theo ngữ nghĩa của Stream.

### 2.1. Làm phẳng danh sách lồng

```java
List<List<Integer>> batches = List.of(
    List.of(1, 2),
    List.of(),
    List.of(3, 4, 5)
);

List<Integer> numbers = batches.stream()
    .flatMap(List::stream)
    .toList();

// [1, 2, 3, 4, 5]
```

`List::stream` là **unbound instance method reference**: mỗi danh sách con làm receiver và trả một `Stream<Integer>`. `flatMap` nối kết quả của các Stream con thành một luồng duy nhất.

Sơ đồ:

```mermaid
flowchart LR
    A["Stream&lt;List&lt;Integer&gt;&gt;"] --> B["flatMap(List::stream)"]
    B --> C["1, 2"]
    B --> D["(không phần tử)"]
    B --> E["3, 4, 5"]
    C --> F["Stream&lt;Integer&gt;"]
    D --> F
    E --> F
```

Không tạo một danh sách chứa danh sách trong kết quả cuối.

### 2.2. So sánh với map: một lớp lồng được giữ lại

```java
Stream<Stream<Integer>> nested = batches.stream()
    .map(List::stream);

// nested là Stream<Stream<Integer>>.

Stream<Integer> flattened = batches.stream()
    .flatMap(List::stream);

// flattened là Stream<Integer>.
```

Các Stream ở ví dụ là **hai pipeline riêng biệt**. Stream không phải collection có thể dùng đi dùng lại: sau terminal operation như `toList`, không được dùng lại cùng một Stream để chạy phép khác.

### 2.3. Stream.empty, Stream.of và Stream từ collection

Callback của `flatMap` có thể trả các kiểu Stream tương ứng với số lượng kết quả:

```java
Function<Integer, Stream<String>> expand = n -> {
    if (n < 0) return Stream.empty();

    if (n == 0) return Stream.of("zero");

    return Stream.of("positive:" + n, "square:" + (n * n));
};

List<String> values = Stream.of(-1, 0, 2)
    .flatMap(expand)
    .toList();

// ["zero", "positive:2", "square:4"]
```

Mỗi đầu vào có thể tạo **0, 1 hoặc 2** kết quả. Callback trả Stream con, không trả trực tiếp List hoặc mảng.

### 2.4. Một lời gọi flatMap không làm phẳng đệ quy

Với dữ liệu ba cấp, `flatMap` được áp dụng **từng cấp theo kiểu**:

```java
List<List<List<Integer>>> deep = List.of(
    List.of(List.of(1, 2)),
    List.of(List.of(3))
);

Stream<List<Integer>> oneLevel = deep.stream()
    .flatMap(List::stream);

List<Integer> fullyFlattened = deep.stream()
    .flatMap(List::stream)
    .flatMap(List::stream)
    .toList();

// [1, 2, 3]
```

Một lần `flatMap` chuyển từ `Stream<List<List<Integer>>>` thành `Stream<List<Integer>>`. Muốn thêm một lớp, viết thêm phép làm phẳng tương ứng; đừng đồng nhất `flatMap` với một thao tác “xóa mọi lớp lồng nhau”.

## 3. mapMulti: phát kết quả vào downstream consumer

Từ Java 16, `Stream<T>` hỗ trợ `mapMulti`. Thay vì bắt callback tạo một Stream con, API cung cấp một consumer để callback **phát từng kết quả**:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
);
```

Ở mức ý tưởng:

```text
Một phần tử T
    ↓
mapper(T, downstream)
    ↓
downstream.accept(R1)
downstream.accept(R2)
...
    ↓
Stream<R> kết quả
```

Callback không trả Stream. Nó trả `void`, và mỗi lần gọi `downstream.accept(value)` có nghĩa là phát ra một giá trị đầu ra.

### 3.1. Làm phẳng danh sách lồng bằng mapMulti

```java
List<List<Integer>> batches = List.of(
    List.of(1, 2),
    List.of(),
    List.of(3, 4, 5)
);

List<Integer> numbers = batches.stream()
    .<Integer>mapMulti((batch, out) -> {
        for (Integer value : batch) {
            out.accept(value);
        }
    })
    .toList();

// [1, 2, 3, 4, 5]
```

Trong ví dụ:

- `batch` có kiểu `List<Integer>`.
- `out` là `Consumer<Integer>` do Stream cung cấp.
- Danh sách rỗng không gọi `out.accept` → không phát kết quả.
- Danh sách có ba phần tử gọi `accept` ba lần.
- `<Integer>` là **type witness** giúp compiler suy luận kiểu trả về khi lambda `mapMulti` phức tạp.

Có thể viết gọn bằng method reference trong một số trường hợp:

```java
List<Integer> same = batches.stream()
    .<Integer>mapMulti((batch, out) -> batch.forEach(out))
    .toList();
```

Cách viết này vẫn không cần tạo `Stream<Integer>` con ở từng lượt.

### 3.2. Không phát, phát một hoặc phát nhiều

```java
List<String> outputs = Stream.of(-1, 0, 2)
    .<String>mapMulti((n, out) -> {
        if (n < 0) {
            return; // Không phát đầu ra.
        }

        if (n == 0) {
            out.accept("zero"); // Một đầu ra.
            return;
        }

        out.accept("positive:" + n);
        out.accept("square:" + (n * n)); // Hai đầu ra.
    })
    .toList();

// ["zero", "positive:2", "square:4"]
```

Đây là phép biến đổi tương ứng ví dụ `flatMap` trước đó nhưng được diễn đạt theo phong cách **đẩy kết quả** (*push-style emission*).

### 3.3. Consumer chỉ có hiệu lực trong callback

Javadoc của `mapMulti` quy định consumer được cung cấp cho mapper **chỉ được dùng trong phạm vi lần gọi mapper đó**. Không lưu nó vào biến dùng chung, không đưa sang thread khác và không sử dụng lại sau khi mapper đã trả về.

Ví dụ **không được làm**:

```java
// Sai mô hình sử dụng, đừng chạy:
// Consumer<String>[] saved = new Consumer[1];
// stream.<String>mapMulti((input, out) -> {
//     saved[0] = out; // Lưu consumer để dùng sau.
// });
//
// saved[0].accept("late"); // Không có hợp đồng hợp lệ.
```

`mapMulti` không phải kênh sự kiện bất đồng bộ tùy ý. Nó là phép biến đổi **đồng bộ theo lời gọi mapper** trong pipeline Stream; muốn phát dữ liệu về sau, cần thiết kế cơ chế khác có quản lý thời gian sống, trạng thái và backpressure.

## 4. flatMap so với mapMulti: giống mục tiêu, khác cách mô tả

Hai cách lấy phần tử từ các danh sách con:

```java
List<Integer> viaFlatMap = batches.stream()
    .flatMap(List::stream)
    .toList();

List<Integer> viaMapMulti = batches.stream()
    .<Integer>mapMulti((batch, out) -> batch.forEach(out))
    .toList();
```

Với dữ liệu và callback thuần trong ví dụ, hai kết quả **bằng nhau về nội dung và thứ tự**: `[1, 2, 3, 4, 5]`. Tuy vậy, cách diễn đạt và chi phí có thể khác.

| Khía cạnh | `flatMap` | `mapMulti` |
| --- | --- | --- |
| Callback | `T → Stream<R>` | `(T, Consumer<R>) → void` |
| Cách tạo kết quả | Trả một Stream con | Gọi `out.accept(r)` |
| Số kết quả | 0…N | 0…N |
| Khi đầu vào vốn là collection/Stream | Thường rất rõ: `List::stream`, `Optional::stream` | Có thể thuận tiện với vòng lặp `forEach(out)` |
| Khi đầu ra rất ít phần tử mỗi đầu vào | Có thể phải tạo nhiều Stream nhỏ | Có thể tránh tạo Stream con |
| Khi cần giữ tài nguyên Stream con | `flatMap` có hợp đồng đóng Stream con | Mapper tự chịu trách nhiệm nếu mở tài nguyên |
| Khi cần viết nhiều nhánh phát kết quả | Dùng `Stream.empty/of/concat` | Có thể dùng `if` và nhiều `accept` trực tiếp |
| Suy luận generic | Thường trực quan khi callback trả Stream<R> | Đôi khi cần `.<R>mapMulti(...)` |
| Lazy/short-circuit | Phụ thuộc pipeline và terminal operation | Phụ thuộc pipeline; callback vẫn có thể phát nhiều kết quả trong một lần gọi |

### 4.1. Có phải mapMulti luôn nhanh hơn flatMap?

**Không có bảo đảm như vậy.** `mapMulti` được thiết kế hữu ích khi mỗi phần tử tạo ít hoặc không có kết quả và khi tránh tạo Stream con làm code hoặc chi phí nặng hơn. Tuy nhiên, hiệu năng thực tế còn tùy:

- JDK và implementation Stream.
- Số phần tử đầu vào và số kết quả mỗi phần tử.
- Chi phí của chính callback.
- Pipeline có short-circuit/parallel hay không.
- Cấp phát bộ nhớ, boxing và chi phí của terminal operation.

Theo API, bản triển khai mặc định của `mapMulti` **có thể dùng bộ đệm nội bộ rồi chuyển qua `flatMap`**; một implementation có thể chọn cách tối ưu hơn. Không nên khẳng định `mapMulti` chắc chắn không cấp phát bộ nhớ trung gian trên mọi JDK. Khi hiệu năng quan trọng, đo trên **JDK và dữ liệu thực tế**.

### 4.2. Chọn theo cách tạo kết quả tự nhiên

- Nếu callback **đã có Stream con** hoặc một nguồn Stream lồng, `flatMap` thường ngắn gọn nhất.
- Nếu callback **duyệt một cấu trúc** và phát vài giá trị theo điều kiện, `mapMulti` thường biểu đạt trực tiếp hơn.
- Nếu mỗi đầu vào luôn có đúng một kết quả, `map` thường đơn giản hơn cả hai.
- Nếu chỉ muốn giữ hoặc bỏ **nguyên phần tử**, `filter` rõ hơn thay vì viết `flatMap(x -> condition ? Stream.of(x) : Stream.empty())`.
- Không đổi từ `flatMap` sang `mapMulti` chỉ để tối ưu khi chưa có lý do thực tế.

## 5. Ví dụ thực tế: một đơn hàng có nhiều dòng sản phẩm

Mô hình một đơn có mã đơn và danh sách dòng hàng:

```java
record LineItem(String sku, int quantity) {}

record Order(String orderId, List<LineItem> items) {}

record OrderLine(
    String orderId,
    String sku,
    int quantity
) {}
```

Ta muốn một danh sách `OrderLine`, mỗi dòng hàng mang theo mã đơn. Một đơn không có dòng nào tạo **0 đầu ra**.

### 5.1. Dùng flatMap

```java
List<OrderLine> lines = orders.stream()
    .flatMap(order ->
        order.items().stream().map(item ->
            new OrderLine(
                order.orderId(),
                item.sku(),
                item.quantity()
            )
        )
    )
    .toList();
```

Đọc lần lượt:

1. Mỗi `Order` được xử lý bởi `flatMap`.
2. `order.items().stream()` tạo một Stream con các `LineItem`.
3. `map` trên Stream con tạo `OrderLine`, giữ mã đơn.
4. `flatMap` nối các Stream con vào `Stream<OrderLine>` chung.

Đây là cách diễn đạt rất phù hợp khi **chuyển cấu trúc cha–con thành danh sách phẳng**.

### 5.2. Dùng mapMulti

```java
List<OrderLine> lines = orders.stream()
    .<OrderLine>mapMulti((order, out) -> {
        for (LineItem item : order.items()) {
            out.accept(new OrderLine(
                order.orderId(),
                item.sku(),
                item.quantity()
            ));
        }
    })
    .toList();
```

Cách này không đòi khai báo Stream con cho mỗi đơn. Mỗi item được đưa thẳng vào consumer do Stream cung cấp.

### 5.3. Dữ liệu bất biến và ranh giới kiểm tra

`record Order` giữ tham chiếu tới `List<LineItem>`, không tự đảm bảo list bất biến. Trong ứng dụng cần snapshot tin cậy, có thể viết constructor:

```java
record Order(String orderId, List<LineItem> items) {
    Order {
        Objects.requireNonNull(orderId, "orderId");
        items = List.copyOf(items);
    }
}
```

Đây là **phiên bản thay thế** khai báo `Order` ban đầu. `List.copyOf` tạo bản sao không chỉnh sửa qua API list, đồng thời không chấp nhận phần tử null; tuy vậy nó không sao chép sâu dữ liệu mutable bên trong.

Hãy quyết định rõ có cho đơn rỗng, item có quantity bằng 0, SKU rỗng hay không. `flatMap`/`mapMulti` chỉ giúp mở rộng phần tử, **không tự xác thực quy tắc nghiệp vụ**.

## 6. Optional: từ 0 hoặc 1 kết quả sang luồng phẳng

`Optional<T>` biểu diễn có hoặc không có giá trị. Một danh sách Optional thường cần chuyển thành một luồng chỉ gồm các giá trị hiện diện.

```java
List<Optional<String>> candidates = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Bình")
);
```

### 6.1. flatMap với Optional.stream

Từ Java 9, `Optional.stream()` trả Stream 0 hoặc 1 phần tử:

```java
List<String> present = candidates.stream()
    .flatMap(Optional::stream)
    .toList();

// ["An", "Bình"]
```

`Optional::stream` là method reference unbound: mỗi `Optional` đầu vào làm receiver và trả Stream chứa giá trị hoặc rỗng.

### 6.2. mapMulti với Optional.ifPresent

Từ Java 16:

```java
List<String> present = candidates.stream()
    .<String>mapMulti((optional, out) -> {
        optional.ifPresent(out);
    })
    .toList();

// ["An", "Bình"]
```

`Optional.ifPresent` nhận `Consumer<? super T>`, do đó `out` có thể được truyền vào. Khi giá trị vắng mặt, không gọi `accept`; khi có giá trị, gọi đúng một lần.

Có thể rút gọn:

```java
List<String> present = candidates.stream()
    .<String>mapMulti((optional, out) -> optional.ifPresent(out))
    .toList();
```

Với Optional, hai cách đều rất rõ. Nếu đang làm việc trên Java 9–15, `flatMap(Optional::stream)` là lựa chọn tự nhiên.

### 6.3. Map với Optional khác flatMap với Optional

```java
Stream<Stream<String>> nested = candidates.stream()
    .map(Optional::stream);

Stream<String> flattened = candidates.stream()
    .flatMap(Optional::stream);
```

`map` giữ mỗi Stream con như một phần tử. `flatMap` làm phẳng một lớp. Đây chính là ý tưởng `map` so với `flatMap` trong Functor/Monad được áp dụng vào API Java.

## 7. Lọc và biến đổi trong một lượt: mapMulti có nên thay filter + map?

Giả sử input là chuỗi số; ta chỉ muốn lấy **số nguyên dương hợp lệ**.

```java
static Optional<Integer> parsePositiveInt(String raw) {
    if (raw == null || !raw.matches("[0-9]+")) {
        return Optional.empty();
    }

    try {
        int number = Integer.parseInt(raw);
        return number > 0
            ? Optional.of(number)
            : Optional.empty();
    } catch (NumberFormatException error) {
        return Optional.empty();
    }
}
```

Hàm này coi đầu vào rỗng, chuỗi không phải số dương và số vượt miền `int` là **không có kết quả hợp lệ**. Đó là một chính sách mẫu; một API cần giải thích vì sao sai nên dùng kiểu lỗi rõ nghĩa hơn.

### 7.1. flatMap trên giá trị Optional

```java
List<Integer> parsed = Stream.of("12", "x", "0", "7")
    .map(MyClass::parsePositiveInt)
    .flatMap(Optional::stream)
    .toList();

// [12, 7]
```

`MyClass` là tên lớp giả định chứa `parsePositiveInt`. Ở chương trình độc lập bên dưới, cách viết sẽ dùng tên lớp thật của chương trình.

### 7.2. mapMulti phát khi parse thành công

```java
List<Integer> parsed = Stream.of("12", "x", "0", "7")
    .<Integer>mapMulti((raw, out) ->
        parsePositiveInt(raw).ifPresent(out)
    )
    .toList();

// [12, 7]
```

Một callback có thể quyết định phát `0` hoặc `1` giá trị mà không cần tạo Stream con. Đối với logic parse đơn giản, `map + flatMap` có ưu điểm dễ tách bước; `mapMulti` có ưu điểm diễn đạt trực tiếp “nếu parse thành công thì phát kết quả”.

### 7.3. Nếu cần biết lý do lỗi, không nên âm thầm bỏ

```text
Input: ["12", "x", "0", "7"]

Sau khi chỉ lấy giá trị thành công:
  [12, 7]

Thông tin đã mất:
  "x" sai định dạng
  "0" không dương
```

Nếu nghiệp vụ cần **thông báo tất cả lỗi**, `Optional.empty` và `mapMulti` kiểu bỏ dữ liệu không đủ. Có thể biểu diễn:

```java
sealed interface ParseOutcome permits Parsed, Invalid {}

record Parsed(int value) implements ParseOutcome {}

record Invalid(String original, String reason)
    implements ParseOutcome {}
```

Sau đó trả về `Stream<ParseOutcome>` có **một kết quả cho mỗi input**, hoặc ghép các phép kiểm tra theo kiểu `Result/Validation`. Tách **điều kiện thất bại** khỏi **hành động bỏ phần tử** giúp tránh đánh mất thông tin không chủ ý.

## 8. Các biến thể cho kiểu nguyên thủy

Đối với số lượng lớn giá trị `int`, `long` hoặc `double`, dùng `Stream<Integer>` có thể tạo chi phí boxing. Stream API có các phép làm phẳng sinh **primitive stream**.

### 8.1. flatMapToInt

```java
int[] digits = Stream.of("1,2", "3", "4,5,6")
    .flatMapToInt(text ->
        Arrays.stream(text.split(","))
            .mapToInt(Integer::parseInt)
    )
    .toArray();

// [1, 2, 3, 4, 5, 6]
```

`flatMapToInt` nhận mapper kiểu `T → IntStream` và trả `IntStream`, giúp tránh việc đưa từng giá trị primitive qua `Integer` trong phần kết quả của pipeline.

### 8.2. mapMultiToInt

Từ Java 16, có thể phát trực tiếp vào `IntConsumer`:

```java
int[] digits = Stream.of("1,2", "3", "4,5,6")
    .mapMultiToInt((text, out) -> {
        for (String part : text.split(",")) {
            out.accept(Integer.parseInt(part));
        }
    })
    .toArray();

// [1, 2, 3, 4, 5, 6]
```

`mapMultiToInt` trả `IntStream`. Các biến thể tương tự là `mapMultiToLong` và `mapMultiToDouble`.

**Giới hạn lỗi:** `Integer.parseInt` có thể ném `NumberFormatException` nếu dữ liệu không hợp lệ. Trong code sản xuất, hãy kiểm tra đầu vào hoặc xác định chính sách chuyển lỗi. `mapMultiToInt` không tự nuốt exception.

### 8.3. mapMulti trực tiếp trên IntStream

`IntStream` cũng có `mapMulti` (Java 16+) với consumer nguyên thủy thích hợp:

```java
int[] repeated = IntStream.rangeClosed(1, 3)
    .mapMulti((number, out) -> {
        for (int i = 0; i < number; i++) {
            out.accept(number);
        }
    })
    .toArray();

// [1, 2, 2, 3, 3, 3]
```

Đừng nhầm `Stream<T>.mapMultiToInt` (từ **object stream** sang `IntStream`) với `IntStream.mapMulti` (từ **IntStream** sang `IntStream`).

### 8.4. Khi nào cần bản primitive?

| Dữ liệu | API thường phù hợp | Đầu ra |
| --- | --- | --- |
| `Stream<String>`, callback trả các số `int` | `flatMapToInt` hoặc `mapMultiToInt` | `IntStream` |
| `IntStream`, mỗi số tạo nhiều số `int` | `IntStream.mapMulti` | `IntStream` |
| `Stream<Order>`, mỗi đơn tạo nhiều `LineItem` | `flatMap` hoặc `mapMulti` | `Stream<LineItem>` |
| `Stream<T>`, callback cần trả `long` | `flatMapToLong` hoặc `mapMultiToLong` | `LongStream` |
| `Stream<T>`, callback cần trả `double` | `flatMapToDouble` hoặc `mapMultiToDouble` | `DoubleStream` |

Chọn API chuyên dụng khi pipeline chủ yếu xử lý primitive và có lợi ích đáng kể về cấp phát hoặc thống kê; vẫn cần đo trên dữ liệu thật trước khi khẳng định một phương án nhanh hơn.

## 9. Suy luận kiểu generic với mapMulti

Một vấn đề thực tế là Java đôi khi không suy luận ra đúng kiểu `R` của `mapMulti` từ thân lambda, vì callback không **trả về** một `Stream<R>` hay giá trị `R` trực tiếp mà chỉ gọi consumer.

### 9.1. Type witness giúp khai báo kết quả mong muốn

```java
List<Number> numbers = Stream.of(1, 2)
    .<Number>mapMulti((value, out) -> {
        out.accept(value);
        out.accept(value.doubleValue());
    })
    .toList();

// [1, 1.0, 2, 2.0]
```

`.<Number>mapMulti(...)` xác định rõ `R = Number`. Nhờ vậy cả `Integer` lẫn `Double` có thể được phát vào cùng `Consumer<Number>`.

### 9.2. Không cần type witness mọi lúc

Trong các tình huống kiểu rõ ràng, compiler có thể suy luận đúng từ kiểu đích và cách dùng. Nhưng khi gặp lỗi kiểu `Stream<Object>` thay vì `Stream<String>`, một cách khắc phục thường là:

```java
List<String> result = candidates.stream()
    .<String>mapMulti((optional, out) -> {
        optional.ifPresent(out);
    })
    .toList();
```

Type witness giúp code **thể hiện hợp đồng đầu ra**, không phải phép ép kiểu nguy hiểm. Ngược lại, thêm ép kiểu `(String) value` tùy tiện có thể chỉ che giấu lỗi thiết kế.

### 9.3. Nguồn chứa nhiều loại kết quả

Nếu một callback phát nhiều **biến thể cùng một kiểu gốc**, nên định nghĩa kiểu tổng hoặc supertype rõ ràng:

```java
sealed interface Event permits Info, Warning {}
record Info(String text) implements Event {}
record Warning(String text) implements Event {}

List<Event> events = Stream.of("ok", "warn:error")
    .<Event>mapMulti((line, out) -> {
        out.accept(new Info(line));

        if (line.startsWith("warn:")) {
            out.accept(new Warning(line));
        }
    })
    .toList();
```

Đây là **một ví dụ độc lập** định nghĩa `Event/Info/Warning`, không cần ghép chung với các kiểu khác cùng tên. Type witness `Event` nói rõ luồng kết quả gồm nhiều biến thể có chung hợp đồng, thay vì dùng `Object` rồi ép kiểu ở phía sau.

## 10. null, Stream.empty và kiểu dữ liệu đầu vào

`flatMap` và `mapMulti` đều biến đổi cấu trúc, nhưng chúng có những khác biệt quan trọng khi gặp `null`.

### 10.1. flatMap với mapper trả null

Theo hợp đồng `Stream.flatMap`, nếu mapper trả về **null Stream**, API xử lý như một Stream rỗng. Ví dụ:

```java
List<String> output = Stream.of("A", "skip", "B")
    .flatMap(s ->
        s.equals("skip") ? null : Stream.of(s)
    )
    .toList();

// ["A", "B"]
```

Tuy nhiên, **không nên chủ động trả null**: dùng `Stream.empty()` rõ ý định, tránh áp dụng nhầm hành vi này cho các API khác hoặc khiến người đọc nghĩ null là một Stream hợp lệ.

```java
List<String> output = Stream.of("A", "skip", "B")
    .flatMap(s ->
        s.equals("skip") ? Stream.empty() : Stream.of(s)
    )
    .toList();
```

### 10.2. mapMulti không có Stream con để trả null

Với `mapMulti`, cách biểu diễn “không có kết quả” là **không gọi `out.accept`**:

```java
List<String> output = Stream.of("A", "skip", "B")
    .<String>mapMulti((s, out) -> {
        if (!s.equals("skip")) {
            out.accept(s);
        }
    })
    .toList();

// ["A", "B"]
```

Không được hiểu `mapMulti` là callback có thể `return Stream.empty()`: chữ ký callback là `void`.

### 10.3. Phát null khác với bỏ qua null

`Stream<R>` tham chiếu có thể chứa phần tử `null` trong nhiều trường hợp, và `mapMulti` có thể gọi `out.accept(null)` khi bộ xử lý phía sau cho phép. Điều đó **không đồng nghĩa bỏ qua phần tử**.

```java
List<String> withNull = Stream.of("A")
    .<String>mapMulti((s, out) -> {
        out.accept(null);
        out.accept(s);
    })
    .toList();

// [null, "A"] với Stream.toList() của Java 16+.
```

Một số terminal operation hoặc collector có yêu cầu khác; ví dụ `Collectors.toUnmodifiableList()` không cho phép phần tử null. Vì vậy, khi null không có ý nghĩa nghiệp vụ, tốt hơn là **không phát giá trị null** và kiểm tra dữ liệu ở ranh giới.

### 10.4. Stream.ofNullable là lựa chọn gọn cho 0/1

Từ Java 9:

```java
String maybeName = null;

List<String> present = Stream.ofNullable(maybeName).toList();
// []
```

`Stream.ofNullable` không phải thay thế `mapMulti` cho bài toán N kết quả, nhưng rất hữu ích khi cần biến một tham chiếu nullable thành Stream có 0 hoặc 1 phần tử.

## 11. Lazy evaluation, short-circuit và giới hạn phát nhiều kết quả

Các phép `flatMap` và `mapMulti` đều là **intermediate operations**: gọi chúng chủ yếu xây pipeline; quá trình biến đổi phần tử diễn ra khi một terminal operation yêu cầu dữ liệu.

### 11.1. Chưa có terminal operation thì chưa xử lý toàn bộ

```java
Stream<String> words = Stream.of("Java FP", "Stream API")
    .flatMap(line -> Arrays.stream(line.split(" ")));

// Đến đây pipeline được mô tả.
// Chưa yêu cầu tạo toàn bộ danh sách từ.

List<String> collected = words.toList();
// ["Java", "FP", "Stream", "API"]
```

Tương tự:

```java
Stream<String> words = Stream.of("Java FP", "Stream API")
    .<String>mapMulti((line, out) -> {
        for (String word : line.split(" ")) {
            out.accept(word);
        }
    });

List<String> collected = words.toList();
```

Đừng nhầm **lazy pipeline** với việc nguồn dữ liệu luôn lazy: nếu một collection đã được tạo trước đó, việc tạo collection vẫn xảy ra trước pipeline.

### 11.2. limit và findFirst có thể dừng sớm

```java
List<Integer> firstThree = IntStream.rangeClosed(1, 100)
    .boxed()
    .flatMap(n -> Stream.of(n, -n))
    .limit(3)
    .toList();

// [1, -1, 2]
```

`limit(3)` chỉ cần ba kết quả để hoàn tất. Tuy vậy, **đừng dựa vào số lần thực thi mapper hoặc số lần tạo phần tử trung gian** trừ khi API đưa ra bảo đảm rõ ràng. Cách thực thi có thể khác tùy JDK, đặc biệt khi pipeline song song hoặc một mapper phát rất nhiều kết quả.

### 11.3. Một mapper mapMulti có thể phát hàng triệu kết quả trong một lần gọi

```java
Stream.of(1)
    .<Integer>mapMulti((ignored, out) -> {
        for (int n = 0; n < 1_000_000; n++) {
            out.accept(n);
        }
    })
    .limit(3)
    .toList();
```

Kết quả về mặt nội dung chỉ cần `[0, 1, 2]`. Nhưng mapper ở trên có **vòng lặp một triệu lượt** và không nhận tín hiệu hủy trực tiếp từ `out.accept`. Không được mặc định `limit(3)` sẽ làm mapper dừng vòng lặp chính xác sau ba lần phát; triển khai có thể vẫn tạo hoặc đệm nhiều phần tử trong lượt xử lý một input.

Nếu số đầu ra cực lớn hoặc nguồn có thể vô hạn, cân nhắc giữ dữ liệu dưới dạng **Stream con thích hợp** cho `flatMap`, thiết kế nguồn `Spliterator`/iterator, hoặc một giao thức phát có kiểm soát khác. `mapMulti` thích hợp nhất khi số kết quả trên mỗi đầu vào **vừa phải hoặc hữu hạn có thể kiểm soát**.

### 11.4. Không dùng side effect trong mapper để đếm phần tử đã xử lý

```java
AtomicInteger calls = new AtomicInteger();

List<Integer> first = Stream.of(1, 2, 3)
    .<Integer>mapMulti((n, out) -> {
        calls.incrementAndGet();
        out.accept(n);
    })
    .limit(1)
    .toList();
```

`calls` là side effect phục vụ quan sát thử nghiệm, **không phải nền tảng đúng đắn của thuật toán**. Khi thay terminal operation hoặc chuyển sang parallel stream, số lần/điểm thực thi có thể khác mong đợi. Trong code nghiệp vụ, đừng dùng `mapMulti` để đảm bảo “ghi log đúng một lần cho mỗi phần tử” nếu hành vi đó phải độc lập với tối ưu pipeline.

## 12. Thứ tự phần tử và parallel stream

Khi nguồn là **ordered stream** như `List.stream()`, và mapper phát kết quả theo thứ tự xác định, `flatMap`/`mapMulti` thường giữ **encounter order** tương ứng trong kết quả được thu thập bởi terminal operation bảo toàn thứ tự, ví dụ `toList()`.

```java
List<String> pairs = List.of("A", "B").stream()
    .<String>mapMulti((value, out) -> {
        out.accept(value + "1");
        out.accept(value + "2");
    })
    .toList();

// ["A1", "A2", "B1", "B2"]
```

Nếu nguồn không có encounter order (ví dụ một số stream đến từ tập hợp không thứ tự) hoặc pipeline gọi `unordered()`, thứ tự cuối cùng không còn là hợp đồng bạn nên dựa vào.

### 12.1. parallelStream không bảo đảm callback chạy lần lượt

```java
List<String> result = List.of("A", "B", "C")
    .parallelStream()
    .<String>mapMulti((value, out) -> {
        out.accept(value + "-x");
        out.accept(value + "-y");
    })
    .toList();
```

Kết quả của một ordered stream thu thập bằng `toList` vẫn cần tuân thủ encounter order của pipeline. Nhưng **thứ tự chạy callback trên thread**, thời điểm chạy và cách chia công việc có thể khác với cách xử lý tuần tự.

Vì vậy:

- Giữ mapper **stateless và non-interfering**: không sửa nguồn, không dùng biến đếm dùng chung để quyết định kết quả.
- Đừng giả định một mapper luôn được thực thi trên cùng thread.
- Không truy cập collection mutable dùng chung mà không có chính sách đồng bộ.
- Nếu kết quả phụ thuộc thứ tự logic, giữ encounter order và chọn terminal operation phù hợp.
- Không sử dụng `parallelStream` như một tối ưu mặc định: hiệu quả phụ thuộc quy mô, chi phí mapper và đặc điểm nguồn.

### 12.2. Ví dụ stateful sai tinh thần lập trình hàm

```java
List<Integer> shared = new ArrayList<>();

List<Integer> result = Stream.of(1, 2, 3)
    .parallel()
    .<Integer>mapMulti((value, out) -> {
        shared.add(value); // Race: ArrayList không thread-safe.
        out.accept(value * 2);
    })
    .toList();
```

Kết quả `result` có thể vẫn đúng trong vài lần chạy, nhưng danh sách `shared` có thể bị cập nhật không an toàn. Thay vì tích lũy bằng side effect trong mapper, hãy **đưa kết quả qua pipeline rồi dùng terminal operation/collector phù hợp**.

## 13. Stream con có tài nguyên: flatMap và trách nhiệm đóng

Trong xử lý tệp, cơ sở dữ liệu hoặc nguồn I/O, Stream con có thể giữ tài nguyên. Đây là điểm khác biệt quan trọng khi chọn `flatMap` hoặc `mapMulti`.

### 13.1. flatMap đóng Stream con theo hợp đồng

Javadoc của `Stream.flatMap` quy định **mỗi Stream con được đóng sau khi các phần tử của nó đã được đưa vào kết quả**. Ví dụ với `Files.lines`:

```java
static Stream<String> linesOrThrow(Path path) {
    try {
        return Files.lines(path, StandardCharsets.UTF_8);
    } catch (IOException error) {
        throw new UncheckedIOException(error);
    }
}

static void printAllLines(List<Path> paths) {
    try (Stream<String> lines = paths.stream()
            .flatMap(MyClass::linesOrThrow)) {
        lines.forEach(System.out::println);
    }
}
```

`MyClass` là tên lớp giả định chứa hai phương thức. Những import cần thiết gồm `java.nio.file.*`, `java.nio.charset.StandardCharsets`, `java.io.*`, `java.util.*` và `java.util.stream.*`.

Dùng `try-with-resources` cho luồng bên ngoài giúp bảo đảm nó được đóng khi thoát phạm vi, kể cả khi terminal operation ném lỗi. `flatMap` chịu trách nhiệm đóng các Stream con mà nó mở ra trong quá trình xử lý; bản thân API không thay thế các chính sách về IOException, bảo đảm đóng của nguồn tùy chỉnh hoặc phục hồi sau lỗi.

### 13.2. mapMulti không tự quản lý tài nguyên bạn mở trong mapper

Nếu mở một `Files.lines(path)` bên trong callback `mapMulti`, bạn phải tự đóng nó đúng cách:

```java
Stream<Path> pathStream = paths.stream();

try (pathStream) {
    List<String> lines = pathStream
        .<String>mapMulti((path, out) -> {
            try (Stream<String> fileLines =
                     linesOrThrow(path)) {
                fileLines.forEach(out);
            }
        })
        .toList();
}
```

Đây chỉ là ví dụ minh họa ranh giới tài nguyên. Vì `fileLines.forEach(out)` chạy bên trong một lời gọi mapper, cách này có thể kém phù hợp khi mỗi tệp rất lớn hoặc cần short-circuit. Khi callback đã trả một **Stream con quản lý tài nguyên**, `flatMap` thường diễn đạt tự nhiên và đúng mô hình hơn.

### 13.3. Không phải mọi Stream cần close

Stream từ `List.stream()` hoặc `Stream.of(...)` không thường giữ file/socket cần giải phóng, nên không nhất thiết phải bọc mọi pipeline trong `try-with-resources`. Ngược lại, các Stream trả từ `Files.lines`, truy vấn dữ liệu hoặc nguồn tự định nghĩa có thể giữ tài nguyên ngoài; hãy đọc hợp đồng nguồn.

Đừng ngầm giả định `collect`, `toList` hoặc `count` sẽ tự động đóng mọi Stream có tài nguyên; `BaseStream.close()` là thao tác riêng.

## 14. Tính thuần và tác dụng phụ: cùng kiểu đầu ra chưa chắc cùng hành vi

Trong môn lập trình hàm, `flatMap` gợi liên hệ đến phép nối tính toán sinh ngữ cảnh; với Stream, các kết quả có thể được xem như **danh sách sinh từ mỗi phần tử**. Khi callback thuần và dữ liệu ổn định, có thể suy luận dựa trên đầu vào và các kết quả được phát ra.

### 14.1. Phép mở rộng thuần

```java
static Stream<Integer> factorsOfTwo(int n) {
    return Stream.of(n, n * 2);
}

List<Integer> values = Stream.of(1, 2, 3)
    .flatMap(MyClass::factorsOfTwo)
    .toList();

// [1, 2, 2, 4, 3, 6]
```

Hàm `factorsOfTwo` không sửa trạng thái ngoài và kết quả xác định bởi `n` (theo ngữ nghĩa số nguyên Java, kể cả overflow nếu miền cho phép). `flatMap` giúp hợp thành nó vào luồng nguồn.

Tương ứng qua `mapMulti`:

```java
List<Integer> values = Stream.of(1, 2, 3)
    .<Integer>mapMulti((n, out) -> {
        out.accept(n);
        out.accept(n * 2);
    })
    .toList();
```

Với cùng dữ liệu, ta có cùng danh sách kết quả.

### 14.2. Cùng kết quả, nhưng có thể khác side effect

```java
List<String> logs = new ArrayList<>();

Stream.of("A", "B")
    .flatMap(value -> {
        logs.add("đã xử lý " + value);
        return Stream.of(value.toLowerCase(Locale.ROOT));
    })
    .toList();
```

Dù `logs` chứa dữ liệu mong đợi trong một thử nghiệm tuần tự, nó khiến pipeline phụ thuộc vào state bên ngoài. Nếu chuyển thành parallel stream hoặc đổi cách tiêu thụ, thứ tự tác dụng phụ và thời điểm gọi có thể khác.

Vì vậy, **đẳng thức kiểu kết quả** không tự cho phép thay `flatMap` bằng `mapMulti` trong những chương trình có logging, mutation hoặc exception mà người dùng quan sát được. Tương đương cần xét cả tác dụng phụ nếu chúng thuộc hợp đồng.

### 14.3. Ranh giới functional core – imperative shell

Trong một pipeline nghiệp vụ:

- Lõi có thể phân tích một dữ liệu đã nhận và **trả danh sách kết quả hoặc lỗi**.
- Lớp ngoài nhận dữ liệu, đọc đồng hồ, gọi mạng, lưu kết quả, ghi log ở những điểm đã định nghĩa.
- `flatMap` và `mapMulti` hỗ trợ **mở rộng dữ liệu**, không tự làm I/O trở nên thuần.

Một hàm tạo Stream còn có yếu tố **trì hoãn thực thi**: callback có thể chỉ chạy khi terminal operation xuất hiện. Khi thiết kế API, cần quyết định rõ có muốn **trả Stream còn sống** cho caller hay thu thập thành một cấu trúc bất biến trước khi vượt qua ranh giới module.

### 14.4. Liên hệ map, flatMap và luật hợp thành

Ở mức ý tưởng, với cấu trúc danh sách thuần:

```text
map(f, xs)        : List<B>
flatMap(f, xs)    : List<B> khi f : A → List<B>
flatten(xss)      : List<B> khi xss : List<List<B>>
```

`flatMap` tương ứng **map rồi flatten một lớp**. Tuy nhiên Java Stream là đối tượng pipeline **dùng một lần**, có ngữ nghĩa lazy và có thể mang nguồn hiệu ứng. Không nên sao chép máy móc toàn bộ luật của List Monad lên mọi Stream runtime mà không xét cách đánh giá và quan sát liên quan.

## 15. Chương trình Java 17+ hoàn chỉnh: so sánh hai cách

Đoạn sau có thể đặt nguyên trong tệp `OneToManyDemo.java` và chạy bằng JDK 17 trở lên. Nó dùng ba trường hợp: flatten đơn hàng, phát lặp số nguyên và lấy giá trị hiện diện từ Optional.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.IntStream;

public class OneToManyDemo {

    record Order(String id, List<String> tags) {
        Order {
            Objects.requireNonNull(id, "id");
            tags = List.copyOf(tags);
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("A", List.of("gift", "new")),
            new Order("B", List.of("repeat")),
            new Order("C", List.of())
        );

        List<String> viaFlatMap = orders.stream()
            .flatMap(order ->
                order.tags().stream().map(tag ->
                    order.id() + ":" + tag
                )
            )
            .toList();

        List<String> viaMapMulti = orders.stream()
            .<String>mapMulti((order, out) -> {
                for (String tag : order.tags()) {
                    out.accept(order.id() + ":" + tag);
                }
            })
            .toList();

        if (!viaFlatMap.equals(viaMapMulti)) {
            throw new AssertionError("Hai kết quả khác nhau");
        }

        System.out.println(viaFlatMap);
        // [A:gift, A:new, B:repeat]

        int[] expanded = IntStream.rangeClosed(1, 3)
            .mapMulti((n, out) -> {
                for (int i = 0; i < n; i++) {
                    out.accept(n);
                }
            })
            .toArray();

        System.out.println(
            java.util.Arrays.toString(expanded)
        );
        // [1, 2, 2, 3, 3, 3]

        List<Optional<String>> optionalNames = List.of(
            Optional.of("An"),
            Optional.empty(),
            Optional.of("Bình")
        );

        List<String> present = optionalNames.stream()
            .<String>mapMulti((optional, out) ->
                optional.ifPresent(out)
            )
            .toList();

        System.out.println(present);
        // [An, Bình]
    }
}
```

### 15.1. Vì sao kết quả của hai cách tương đương?

Với mỗi `Order`:

```text
flatMap:
  order → Stream<String> của các nhãn id:tag

mapMulti:
  order → out.accept("id:tag") cho từng tag
```

Cùng một danh sách `tags` được duyệt theo thứ tự; mỗi tag tạo đúng một chuỗi. Không có side effect hay xử lý khác biệt, nên danh sách được thu thập giống nhau.

### 15.2. Những điểm nên thử thêm

- Đơn không có tag: không tạo đầu ra.
- Đơn có một tag: tạo một đầu ra.
- Đơn có nhiều tag: giữ đúng thứ tự.
- Input không có đơn: kết quả rỗng.
- Dữ liệu tag null: `List.copyOf` của ví dụ từ chối đầu vào có null.
- Khi thay `toList()` bằng terminal operation khác, cần kiểm tra lại hợp đồng thứ tự và khả năng dừng sớm nếu pipeline thay đổi.

## 16. Hướng dẫn chọn phép toán theo bài toán

Khi đọc một yêu cầu mới, hãy bắt đầu từ **kiểu của phép biến đổi** và số kết quả mong đợi, không bắt đầu từ tên API bạn muốn dùng.

| Tình huống | Phương án nên xem xét | Vì sao |
| --- | --- | --- |
| Mỗi khách hàng → một tên hiển thị | `map` | Một–một |
| Chỉ giữ khách hàng hoạt động | `filter` | Giữ/bỏ nguyên phần tử |
| Mỗi đơn → danh sách dòng hàng | `flatMap(order -> order.items().stream())` | Đã có collection con |
| Mỗi mã → vài cảnh báo theo điều kiện | `mapMulti` | Phát 0…N kết quả qua nhiều nhánh |
| `Stream<Optional<T>>` → `Stream<T>` | `flatMap(Optional::stream)` hoặc `mapMulti` | Optional có 0 hoặc 1 phần tử |
| Chuỗi CSV → nhiều số nguyên | `flatMapToInt` hoặc `mapMultiToInt` | Đầu ra primitive `int` |
| `IntStream` → lặp số theo quy tắc | `IntStream.mapMulti` | Mở rộng primitive |
| Nguồn là `Files.lines` | Thường ưu tiên `flatMap` kèm quản lý close | Có Stream con mang tài nguyên |
| Một input có thể sinh hàng triệu đầu ra | Xem lại thiết kế nguồn/Stream con | Tránh mapper phát khối dữ liệu khổng lồ không thể hủy giữa chừng |
| Lỗi dữ liệu phải báo chi tiết | `Result`/`Validation` rồi xử lý tường minh | Đừng âm thầm bỏ lỗi bằng 0 kết quả |

### 16.1. Một checklist nhỏ

1. **Callback trả Stream con?** Chọn `flatMap` nếu luồng con là mô hình tự nhiên.
2. **Callback có thể phát vài phần tử mà không cần Stream con?** Cân nhắc `mapMulti`.
3. **Đầu ra là primitive?** Xem `flatMapToInt/Long/Double` hoặc `mapMultiToInt/Long/Double`.
4. **Cần chạy trên Java 8/11?** `mapMulti` không có; dùng cách tương thích.
5. **Nguồn có tài nguyên không?** Xác định ai chịu trách nhiệm close.
6. **Có lỗi nghiệp vụ cần lưu không?** Trả dữ liệu lỗi có kiểu, không mặc định lọc bỏ.
7. **Số kết quả trên mỗi input có lớn không?** Đánh giá lazy/cancellation, không dựa vào `limit` để dừng vòng lặp bên trong mapper.
8. **Có parallel hoặc side effect không?** Kiểm tra statelessness, encounter order và thread-safety.
9. **Có thật sự cần tối ưu không?** Đo trước và so với giải pháp dễ đọc nhất.

## 17. Những nhầm lẫn phổ biến

1. **“flatMap chỉ là map có tên dài hơn.”** Sai. `map` trả một phần tử (có thể là Stream con), còn `flatMap` mở rộng rồi làm phẳng một lớp.
2. **“mapMulti chỉ dùng để filter.”** Sai. Nó có thể phát 0, 1 hoặc N kết quả.
3. **“mapMulti callback phải trả Stream<R>.”** Sai. Callback nhận `Consumer<R>` và dùng `accept`; không trả Stream.
4. **“flatMap làm phẳng vô hạn cấp lồng nhau.”** Sai. Một `flatMap` bỏ một lớp theo kiểu callback; có thể cần lặp lại cho cấu trúc sâu.
5. **“Stream.mapMulti có từ Java 8.”** Sai. Nó có từ Java 16.
6. **“mapMulti chắc chắn nhanh hơn flatMap.”** Sai. Hiệu năng phụ thuộc dữ liệu và implementation.
7. **“mapMulti không bao giờ cấp phát bộ nhớ tạm.”** Không có bảo đảm như vậy; bản triển khai mặc định có thể dùng buffer nội bộ.
8. **“Có thể lưu downstream consumer để phát sau.”** Sai. Consumer chỉ hợp lệ trong phạm vi lời gọi mapper được cung cấp.
9. **“flatMap tự chạy ngay khi khai báo pipeline.”** Sai. Nó là intermediate operation và được thực thi khi terminal operation cần dữ liệu.
10. **“limit(3) chắc chắn dừng vòng for bên trong mapMulti sau ba lần accept.”** Sai. Callback có thể tiếp tục phát kết quả; không có tín hiệu hủy trực tiếp cho vòng lặp của bạn.
11. **“Stream con từ Files.lines không bao giờ cần close.”** Sai. `flatMap` có hợp đồng đóng Stream con, nhưng luồng bên ngoài và nguồn I/O vẫn cần được quản lý.
12. **“mapMulti tự đóng mọi tài nguyên mở trong mapper.”** Sai. Mapper phải tự quản lý tài nguyên nó mở.
13. **“out.accept(null) tương đương không phát kết quả.”** Sai. Nó có thể tạo phần tử null.
14. **“mapMulti tự bắt lỗi parse.”** Sai. Callback ném exception vẫn có thể làm terminal operation thất bại.
15. **“flatMap với Optional không dùng được ở Java 9.”** Sai. `Optional.stream` có từ Java 9.
16. **“parallelStream đảm bảo mapper được gọi theo đúng thứ tự nguồn.”** Sai. Thứ tự thực thi callback có thể khác dù kết quả ordered terminal được bảo toàn.
17. **“Stream.toList() luôn trả danh sách mutable.”** Sai. `Stream.toList` trả danh sách không thể chỉnh sửa bằng các thao tác cập nhật thông thường.
18. **“Dùng flatMap/mapMulti biến callback có I/O thành hàm thuần.”** Sai. Cú pháp Stream không xóa tác dụng phụ.
19. **“Mỗi lần gọi mapMulti phải phát ít nhất một kết quả.”** Sai. Không gọi `accept` là cách hợp lệ để phát 0 phần tử.
20. **“Bỏ kết quả không hợp lệ luôn tốt hơn trả lỗi.”** Sai. Nếu cần chẩn đoán hoặc kiểm toán, việc làm phẳng chỉ lấy thành công sẽ đánh mất thông tin.

## 18. Bài tập thực hành

**Bài 1 — Kiểu kết quả.** Cho `Stream<List<String>>`, xác định kiểu của `map(List::stream)` và `flatMap(List::stream)`. Vì sao một loại chứa Stream con còn một loại chứa String trực tiếp?

**Bài 2 — 0/1/N.** Viết `flatMap` nhận các số `[-1, 0, 2]`: số âm không phát, số 0 phát `"zero"`, số dương `n` phát `n` bản sao của `"positive"`. Dự đoán output.

**Bài 3 — Đổi sang mapMulti.** Viết lại bài 2 bằng `mapMulti` và `out.accept`, không trả Stream con. Nếu callback không phát phần tử nào, output thay đổi như thế nào?

**Bài 4 — Danh sách lồng.** Cho `List<List<Integer>>` gồm `[1,2]`, `[]` và `[3]`. Viết cả `flatMap` và `mapMulti` để trả `[1,2,3]`.

**Bài 5 — Optional.** Cho `Stream<Optional<String>>` với `Optional.of("A")`, `Optional.empty()`, `Optional.of("B")`. Viết hai cách làm phẳng cho JDK 17 và xác định output.

**Bài 6 — Stream primitive.** Với `Stream.of("1,2", "3")`, tạo `int[] {1,2,3}` bằng `flatMapToInt` và `mapMultiToInt`. Điều gì xảy ra khi có chuỗi `"x"`?

**Bài 7 — Type witness.** Viết `Stream.of(1,2).<Number>mapMulti(...)` phát `Integer` và `Double` từ mỗi số. Vì sao kiểu đích `Number` hữu ích?

**Bài 8 — Dữ liệu nghiệp vụ.** Có `Order(id, List<LineItem>)`. Viết callback `flatMap` và `mapMulti` tạo `OrderLine` giữ `id` của Order ở mỗi dòng. Vì sao đơn rỗng tạo 0 kết quả?

**Bài 9 — Lazy và limit.** Dự đoán kết quả của `Stream.of(1).<Integer>mapMulti((x, out) -> { for (int i = 0; i < 100; i++) out.accept(i); }).limit(3).toList()`. Có được kết luận vòng `for` chỉ chạy ba lượt không?

**Bài 10 — Side effect.** Giải thích vì sao cập nhật một `ArrayList` dùng chung trong `parallelStream().mapMulti(...)` là rủi ro. Đề xuất cách thu thập kết quả không dùng mutable state bên ngoài.

**Bài 11 — Tài nguyên.** Khi mapper mở `Files.lines(path)`, ai chịu trách nhiệm đóng Stream con với `flatMap`? Nếu chuyển sang `mapMulti` thì trách nhiệm khác thế nào?

**Bài 12 — Lỗi cần diễn giải.** Parser gặp input `"abc"` và `"0"` nhưng nghiệp vụ cần báo hai nguyên nhân khác nhau. Vì sao `parsePositiveInt` trả Optional và phép bỏ kết quả bằng `mapMulti` chưa đủ? Hãy đề xuất kiểu kết quả thích hợp.

**Bài 13 — Phiên bản Java.** Dự án vẫn chạy Java 11. Trong bài này, API nào không được dùng trực tiếp? Hãy thay một ví dụ `mapMulti` bằng `flatMap` chạy được trên Java 11.

**Bài 14 — Giới hạn Stream.** Một input có thể mở rộng thành hàng triệu kết quả, trong khi caller chỉ lấy ba kết quả đầu. Vì sao nên cân nhắc Stream con hoặc nguồn dữ liệu lazy thay vì một vòng for phát vào `mapMulti`?

### Gợi ý đáp án

- **Bài 1:** `map(List::stream) : Stream<Stream<String>>`; `flatMap(List::stream) : Stream<String>`. `map` giữ một lớp Stream con.
- **Bài 2:** `Stream.of(-1,0,2).flatMap(n -> n < 0 ? Stream.empty() : n == 0 ? Stream.of("zero") : Stream.generate(() -> "positive").limit(n))`. Output `["zero", "positive", "positive"]`.
- **Bài 3:** `.<String>mapMulti((n,out) -> { if(n<0)return; if(n==0){out.accept("zero");return;} for(int i=0;i<n;i++)out.accept("positive"); })`. Không gọi `accept` tức phát 0 kết quả.
- **Bài 4:** `batches.stream().flatMap(List::stream)` hoặc `batches.stream().<Integer>mapMulti((batch,out) -> batch.forEach(out))`.
- **Bài 5:** `flatMap(Optional::stream)` hoặc `.<String>mapMulti((opt,out) -> opt.ifPresent(out))`. Output `["A","B"]`.
- **Bài 6:** `flatMapToInt(s -> Arrays.stream(s.split(",")).mapToInt(Integer::parseInt))` hoặc `mapMultiToInt((s,out) -> { for(String part:s.split(",")) out.accept(Integer.parseInt(part)); })`. Gặp `"x"` sẽ ném `NumberFormatException` nếu không có chính sách xử lý.
- **Bài 7:** `.<Number>mapMulti((n,out) -> {out.accept(n);out.accept(n.doubleValue());})`. Cả `Integer` và `Double` đều là `Number`.
- **Bài 8:** `flatMap` trả Stream của các item đã biến đổi; `mapMulti` lặp item và `out.accept(new OrderLine(...))`. Danh sách rỗng không tạo phần tử.
- **Bài 9:** Kết quả về nội dung là `[0,1,2]`, nhưng không thể bảo đảm chỉ có ba lượt vòng lặp bên trong mapper.
- **Bài 10:** `ArrayList` không thread-safe; dùng `toList`/collector phù hợp để tích lũy đầu ra, không sửa danh sách dùng chung từ callback.
- **Bài 11:** `flatMap` đóng mapped Stream sau khi xử lý theo hợp đồng. Với `mapMulti`, mapper phải tự quản lý `try-with-resources` nếu mở nguồn.
- **Bài 12:** `Optional.empty` không giữ nguyên nhân; dùng `Result<Integer, ParseError>` hoặc một sealed type `Parsed | Invalid`, tùy việc cần dừng sớm hay tích lũy lỗi.
- **Bài 13:** `Stream.mapMulti` và các biến thể `mapMultiTo...`/`IntStream.mapMulti` chưa có ở Java 11; dùng `flatMap`, `flatMapToInt` và `Optional.stream` phù hợp.
- **Bài 14:** Mapper `mapMulti` có thể phát rất nhiều phần tử trong một lần gọi, không nhận tín hiệu hủy trực tiếp; Stream con hoặc Spliterator phù hợp có thể hỗ trợ cách tiêu thụ theo nhu cầu tốt hơn.

## Kết luận

**`flatMap` và `mapMulti` giải quyết cùng một bài toán một–nhiều: mỗi phần tử đầu vào có thể tạo không, một hoặc nhiều phần tử đầu ra.** `flatMap` yêu cầu callback **trả một Stream con** để API làm phẳng; `mapMulti` nhận callback **phát các giá trị vào downstream consumer**. Chọn `flatMap` khi nguồn con vốn là Stream hoặc cần hợp đồng quản lý tài nguyên Stream con; cân nhắc `mapMulti` khi số giá trị phát ra thường ít và callback thích hợp với vòng lặp/điều kiện mà không cần tạo Stream con.

Trong thiết kế theo Functional Programming, điều quan trọng là hiểu **kiểu dữ liệu và số kết quả**, kiểm soát tính thuần của callback, xác định cách xử lý lỗi, biết Stream được đánh giá khi có terminal operation và không mặc định các tối ưu sẽ dừng vòng lặp bên trong mapper. Những phân biệt này giúp mã vừa có ý nghĩa rõ ràng, vừa dễ kiểm thử, bảo trì và đo đạc hiệu năng đúng cách.
