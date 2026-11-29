# So sánh Gatherer với `map`, `flatMap` và `Collector`

`map`, `flatMap`, `Gatherer` và `Collector` đều tham gia xử lý dữ liệu trong Stream, nhưng giải quyết các bài toán khác nhau. `map()` biến đổi từng phần tử thành một phần tử mới; `flatMap()` biến mỗi phần tử thành một Stream con rồi làm phẳng các Stream đó; `Gatherer` cho phép xây dựng một intermediate operation tổng quát hơn, có thể giữ trạng thái, đệm dữ liệu, phát nhiều kết quả hoặc thực hiện bước kết thúc; `Collector` gom toàn bộ dữ liệu thành một kết quả cuối cùng ở terminal operation.

Điểm quan trọng khi lựa chọn là xác định ta đang cần biến đổi luồng dữ liệu để tiếp tục pipeline, hay đang cần tổng hợp luồng thành một kết quả. Với biến đổi đơn giản, các thao tác Stream có sẵn thường rõ ràng nhất. Khi cần một intermediate operation có trạng thái hoặc có logic phát dữ liệu phức tạp, `Gatherer` là lựa chọn phù hợp. Khi cần một kết quả tổng hợp cuối cùng như `List`, `Map`, tổng hoặc thống kê, dùng `collect()` với `Collector`.

## Trạng thái và phiên bản

Stream Gatherers trải qua hai lần preview trước khi được hoàn tất:

| Phiên bản Java | JEP | Trạng thái |
|---|---|---|
| Java 22 | JEP 461 — Stream Gatherers | Preview lần đầu |
| Java 23 | JEP 473 — Stream Gatherers | Preview lần thứ hai |
| Java 24 | JEP 485 — Stream Gatherers | Chính thức, không còn preview |
| Java 25, 26 và 27 | — | API ổn định được kế thừa từ Java 24 |

`Gatherer`, `Gatherers` và `Stream.gather()` thuộc `java.base`, package `java.util.stream`; API có từ Java 24. Mã sử dụng chúng trên JDK 24 trở lên không cần `--enable-preview`. Java 23 chỉ có phiên bản preview, vì vậy ví dụ hiện hành trong bài dùng API đã ổn định từ Java 24.

## Nhìn nhanh sự khác nhau

| Tiêu chí | `map()` | `flatMap()` | `Gatherer` | `Collector` |
|---|---|---|---|---|
| Vai trò | Intermediate operation | Intermediate operation | Intermediate operation | Dùng với terminal `collect()` |
| Đầu vào mỗi bước | Một phần tử `T` | Một phần tử `T` | Một phần tử `T` cùng state nếu cần | Một phần tử `T` cùng accumulator |
| Đầu ra | Một phần tử `R` cho mỗi phần tử vào | Không, hoặc nhiều phần tử `R` sau khi flatten | Không, một hoặc nhiều phần tử `R` qua downstream | Một kết quả cuối kiểu `R` |
| Trạng thái giữa các phần tử | Không có state do operation quản lý | Không có state do operation quản lý | Có thể có state `A` | Có accumulator `A` |
| Đệm dữ liệu | Không phải mục đích của `map` | Không phải mục đích của `flatMap` | Có thể đệm để phát kết quả sau | Tích lũy dữ liệu vào container |
| Kết thúc xử lý | Tiếp tục downstream cho từng phần tử | Tiếp tục downstream cho từng phần tử con | Có thể chạy `finisher` để phát dữ liệu còn lại | Chạy `finisher` để trả kết quả cuối |
| Mục tiêu thường gặp | Chuyển đổi một-một | Mở rộng một-nhiều | Logic trung gian có state, window, scan, buffering, custom transformation | Gom nhóm, tạo collection, thống kê, reduction |

`Gatherer` không phải một phiên bản thay thế bắt buộc cho `map()` và `flatMap()`. Nó là abstraction tổng quát hơn cho intermediate operation. `Collector` có cấu trúc hàm tương tự Gatherer ở mức tên gọi, nhưng vị trí trong pipeline và ý nghĩa đầu ra khác hẳn.

## `map()`: một phần tử vào, một phần tử ra

`map()` áp dụng một `Function<T, R>` cho từng phần tử. Số lượng phần tử của Stream về cơ bản được giữ nguyên; chỉ kiểu hoặc giá trị phần tử thay đổi.

```java
import java.util.List;

record Product(String name, int price) { }

List<Product> products = List.of(
        new Product("Keyboard", 50),
        new Product("Mouse", 20),
        new Product("Monitor", 200)
);

List<String> names = products.stream()
        .map(Product::name)
        .toList();
```

Kết quả:

```text
[Keyboard, Mouse, Monitor]
```

Mỗi `Product` được chuyển thành một `String`. Không cần tự quản lý state hay viết một Gatherer riêng cho thao tác một-một như vậy.

Một điểm cần nhớ: nếu mapper trả về `null`, Stream vẫn có thể chứa `null` như một phần tử. `map()` không tự loại bỏ giá trị null. Nếu cần bỏ phần tử, hãy kết hợp `filter(Objects::nonNull)` hoặc biểu đạt quy tắc chuyển đổi rõ ràng.

## `flatMap()`: một phần tử vào, nhiều phần tử sau khi làm phẳng

`flatMap()` dùng một hàm biến mỗi phần tử đầu vào thành một Stream con. Các phần tử của từng Stream con được ghép nối vào Stream kết quả theo encounter order khi Stream có thứ tự.

```java
import java.util.List;

record LineItem(String sku, int quantity) { }
record Order(String id, List<LineItem> items) { }

List<Order> orders = List.of(
        new Order("O-100", List.of(
                new LineItem("A", 2),
                new LineItem("B", 1)
        )),
        new Order("O-101", List.of(
                new LineItem("C", 4)
        ))
);

List<LineItem> allItems = orders.stream()
        .flatMap(order -> order.items().stream())
        .toList();
```

Kết quả là một Stream phẳng gồm ba `LineItem`, không còn cấu trúc nhóm theo từng `Order`.

`flatMap()` phù hợp khi mỗi phần tử có thể mở rộng thành một tập hợp phần tử con, ví dụ đơn hàng thành dòng hàng, dòng văn bản thành từ, thư mục thành các file hoặc một đối tượng thành danh sách kết quả. Stream con do mapper trả về sẽ được đóng sau khi các phần tử của nó được đưa vào Stream kết quả; nếu mapper trả về `null`, nó được xem như Stream rỗng.

Nếu cần tạo một số lượng nhỏ phần tử bằng cách gọi một `Consumer` nhiều lần, `mapMulti()` cũng là một lựa chọn có sẵn từ Java 16. Nó tránh việc tạo một Stream con cho từng phần tử như `flatMap()`. Khi logic cần state, buffering hoặc phát dữ liệu ở cuối luồng, `mapMulti()` vẫn không thay thế được Gatherer.

## `Gatherer`: một intermediate operation tổng quát

`Gatherer<T, A, R>` mô tả một phép biến đổi từ Stream đầu vào kiểu `T` thành Stream đầu ra kiểu `R`, với state trung gian kiểu `A` nếu cần. Gatherer có thể:

- Không giữ state hoặc giữ state giữa nhiều phần tử.
- Phát không, một hoặc nhiều phần tử đầu ra cho một phần tử đầu vào.
- Đệm các phần tử đầu vào rồi mới phát kết quả.
- Phát thêm kết quả khi upstream kết thúc.
- Báo downstream không cần thêm phần tử để dừng tích hợp đầu vào.
- Hỗ trợ xử lý tuần tự hoặc song song nếu có combiner đúng.

Ví dụ về các bài toán phù hợp gồm gom phần tử thành cửa sổ cố định hoặc trượt, tích lũy prefix, loại bỏ các phần tử trùng nhau liên tiếp, giới hạn số tác vụ đồng thời hoặc xây dựng một intermediate operation theo quy tắc nghiệp vụ riêng.

### Bốn thành phần của Gatherer

Một Gatherer có thể được mô tả bằng bốn hàm:

| Thành phần | Trách nhiệm |
|---|---|
| `initializer()` | Tạo state mới cho một lần thực thi hoặc một partition |
| `integrator()` | Nhận state và phần tử đầu vào; cập nhật state và gửi không, một hoặc nhiều phần tử đến `Downstream` |
| `combiner()` | Ghép hai state khi Gatherer hỗ trợ thực thi song song |
| `finisher()` | Thực hiện hành động cuối khi upstream kết thúc, có thể phát dữ liệu còn được đệm xuống downstream |

Trong integrator, `downstream.push(value)` gửi một phần tử tới bước tiếp theo và trả về `false` nếu downstream không còn muốn nhận thêm dữ liệu. Integrator cũng trả về một Boolean: `false` có nghĩa Gatherer không cần nhận thêm phần tử đầu vào. Điều này cho phép một Gatherer dừng xử lý sớm.

Không phải Gatherer nào cũng cần đủ bốn hàm do các factory method cung cấp mặc định cho một số vai trò. `Gatherer.of(...)` với initializer, integrator, combiner và finisher cho phép định nghĩa Gatherer có khả năng song song; `Gatherer.ofSequential(...)` tạo Gatherer chỉ chạy tuần tự. Chỉ cung cấp combiner khi có thể kết hợp state của các partition mà vẫn giữ đúng ngữ nghĩa đầu ra.

### Ví dụ: loại bỏ các giá trị trùng nhau liên tiếp

Giả sử nguồn phát sự kiện trạng thái như `OPEN, OPEN, ACTIVE, ACTIVE, CLOSED`. Ta chỉ muốn phát trạng thái khi nó thay đổi. Đây là phép biến đổi có state: phải nhớ phần tử trước đó.

```java
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ConsecutiveDistinctDemo {
    static <T> Gatherer<T, ?, T> distinctConsecutive() {
        class State {
            boolean hasPrevious;
            T previous;
        }

        return Gatherer.<T, State, T>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    boolean changed = !state.hasPrevious
                            || !Objects.equals(state.previous, element);

                    state.hasPrevious = true;
                    state.previous = element;

                    return !changed || downstream.push(element);
                }
        );
    }

    public static void main(String[] args) {
        var result = Stream.of(
                        "OPEN", "OPEN", "ACTIVE", "ACTIVE", "CLOSED")
                .gather(distinctConsecutive())
                .toList();

        System.out.println(result);
    }
}
```

Kết quả:

```text
[OPEN, ACTIVE, CLOSED]
```

State lưu phần tử trước đó và cờ cho biết đã nhận phần tử nào chưa. Khi phần tử mới giống phần tử trước, integrator không gọi `downstream.push()` nhưng trả `true` để tiếp tục đọc upstream. Khi phần tử thay đổi, nó phát phần tử mới. Ví dụ dùng `ofSequential()` vì logic so sánh phần tử kề nhau phụ thuộc thứ tự và không có combiner hợp lệ để ghép hai partition độc lập một cách tùy ý.

### Built-in Gatherers

Java cung cấp sẵn một số Gatherer phổ biến qua `Gatherers`:

| Built-in Gatherer | Mục đích | Ví dụ |
|---|---|---|
| `Gatherers.windowFixed(n)` | Gom các phần tử thành nhóm cố định; nhóm cuối có thể ít hơn `n` | Batch xử lý mỗi 100 bản ghi |
| `Gatherers.windowSliding(n)` | Tạo cửa sổ trượt; mỗi cửa sổ mới bỏ phần tử cũ nhất và thêm phần tử tiếp theo | Tính chỉ số theo 5 sự kiện gần nhất |
| `Gatherers.scan(initial, scanner)` | Phát trạng thái tích lũy sau mỗi phần tử | Running total, số dư tài khoản |
| `Gatherers.fold(initial, folder)` | Tích lũy và phát kết quả cuối cùng khi kết thúc | Ghép hoặc tổng hợp toàn bộ luồng thành một kết quả |
| `Gatherers.mapConcurrent(limit, mapper)` | Thực hiện mapper đồng thời bằng virtual threads với giới hạn số tác vụ và giữ encounter order | Gọi dịch vụ từ xa có giới hạn concurrency |

Ví dụ tạo các batch:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7)
        .gather(Gatherers.windowFixed(3))
        .toList();
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6], [7]]
```

Để tạo cửa sổ trượt ba phần tử:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowSliding(3))
        .toList();
```

Kết quả:

```text
[[1, 2, 3], [2, 3, 4], [3, 4, 5]]
```

Các list cửa sổ do built-in window Gatherer phát ra là unmodifiable. Hãy kiểm tra tài liệu API cho giới hạn kích thước cửa sổ và chi phí bộ nhớ nếu dùng cửa sổ lớn.

## `Collector`: tổng hợp toàn bộ Stream thành kết quả cuối

`Collector<T, A, R>` được dùng với `Stream.collect()` để thực hiện mutable reduction. `T` là kiểu phần tử đầu vào, `A` là kiểu container tích lũy mutable và `R` là kiểu kết quả cuối. Khác Gatherer, Collector không tạo ra một Stream mới để nối thêm intermediate operation; nó trả về kết quả cuối khi terminal operation hoàn tất.

Một Collector gồm bốn thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| `supplier()` | Tạo container tích lũy mới |
| `accumulator()` | Đưa một phần tử đầu vào vào container |
| `combiner()` | Ghép hai container tích lũy khi reduction song song |
| `finisher()` | Chuyển container trung gian thành kết quả cuối |

Ví dụ tổng doanh thu theo loại sản phẩm:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String category, int amount) { }

List<Sale> sales = List.of(
        new Sale("Book", 100),
        new Sale("Food", 50),
        new Sale("Book", 80)
);

Map<String, Integer> totalsByCategory = sales.stream()
        .collect(Collectors.groupingBy(
                Sale::category,
                Collectors.summingInt(Sale::amount)
        ));
```

Kết quả:

```text
{Book=180, Food=50}
```

`collect()` tiêu thụ Stream và trả về một `Map`. Sau đó không thể nối `map()` hoặc `gather()` lên chính Stream đã tiêu thụ; nếu cần tiếp tục xử lý kết quả, hãy dùng `Map` vừa nhận hoặc xây dựng một pipeline mới từ dữ liệu phù hợp.

### Vì sao Collector có combiner?

Với parallel stream, framework có thể chia dữ liệu thành các partition. Mỗi partition có container riêng; accumulator xử lý phần tử trong partition, sau đó combiner ghép các container con. Để kết quả tuần tự và song song tương đương, phép reduction phải thỏa các ràng buộc identity và associativity. Không phải phép tính theo thứ tự nào cũng có thể được viết thành một Collector song song đúng.

Collector phù hợp cho việc gom nhóm, tạo collection, tính tổng/min/max/average, nối chuỗi hoặc tạo summary. Dùng Collector khi câu hỏi là: *Sau khi xử lý hết Stream, tôi cần trả về một kết quả tổng hợp nào?*

## Gatherer và Collector giống nhau ở đâu, khác nhau ở đâu?

Cả hai có thể giữ state và có khái niệm combiner/finisher, nhưng chúng phục vụ hai vị trí khác nhau:

| Khía cạnh | Gatherer | Collector |
|---|---|---|
| Vị trí | Intermediate operation qua `Stream.gather()` | Terminal operation qua `Stream.collect()` |
| Kết quả chính | Một Stream mới gồm các phần tử `R` | Một kết quả cuối kiểu `R` |
| State | Có thể cập nhật state khi xử lý và phát kết quả từng bước | Tích lũy vào container rồi trả kết quả cuối |
| Phát kết quả | Integrator có thể phát nhiều lần qua downstream; finisher cũng có thể phát | Finisher trả một kết quả reduction |
| Buffering | Có thể đệm một phần dữ liệu trước khi phát | Container giữ dữ liệu/tóm tắt phục vụ reduction |
| Dừng sớm | Integrator có thể báo không nhận thêm input; downstream cũng có thể short-circuit | Thường tiêu thụ toàn bộ nguồn cần thiết cho reduction; short-circuit không phải mục đích của Collector |
| Parallel | Có thể song song nếu Gatherer có combiner hợp lệ; `ofSequential()` thì không | Hỗ trợ parallel reduction nếu các hàm thỏa identity/associativity và characteristics phù hợp |

Một cách nhớ hữu ích: Gatherer biến đổi *dòng chảy* của dữ liệu; Collector gom dữ liệu để tạo *kết quả cuối*. Gatherer có thể được đặt giữa `filter()` và `map()` rồi tiếp tục pipeline. Collector kết thúc pipeline hiện tại.

## Có thể viết `map()` hoặc `flatMap()` bằng Gatherer không?

Có. Javadoc của `Gatherer` minh họa một Gatherer tương đương `map()` bằng cách áp dụng mapper rồi đẩy đúng một kết quả xuống downstream:

```java
import java.util.stream.Gatherer;

static <T, R> Gatherer<T, ?, R> mapWithGatherer(
        java.util.function.Function<? super T, ? extends R> mapper) {
    return Gatherer.of(
            (unused, element, downstream) ->
                    downstream.push(mapper.apply(element))
    );
}
```

Ví dụ này cho thấy Gatherer đủ tổng quát để mô tả phép một-một. Tuy nhiên, trong ứng dụng thông thường hãy gọi `stream.map(mapper)`: API ngắn gọn hơn và diễn đạt đúng ý định. Tương tự, nếu chỉ cần biến mỗi phần tử thành một Stream con rồi flatten, `flatMap()` đã thể hiện ý định rõ ràng.

Hãy tạo Gatherer riêng khi cần state qua nhiều phần tử, buffering, phát kết quả cuối, dừng upstream có kiểm soát, hoặc một phép biến đổi phức tạp không thể diễn đạt gọn bằng các intermediate operation có sẵn.

## Cách chọn đúng abstraction

| Câu hỏi | Lựa chọn |
|---|---|
| Mỗi phần tử chỉ cần đổi thành một giá trị khác? | `map()` |
| Mỗi phần tử có thể tạo ra một Stream con cần flatten? | `flatMap()`; cân nhắc `mapMulti()` nếu chỉ phát ít phần tử bằng callback |
| Cần giữ state giữa các phần tử hoặc gom thành cửa sổ rồi phát ra tiếp? | `Gatherer` |
| Cần gọi mapper đồng thời với mức concurrency giới hạn trong một pipeline? | `Gatherers.mapConcurrent()` |
| Cần biến một Stream thành `List`, `Map`, summary hoặc một giá trị cuối? | `collect()` với `Collector` hoặc reduction phù hợp |
| Cần chạy phép tích lũy nhưng vẫn giữ mọi prefix? | `Gatherers.scan()` |
| Chỉ cần kết quả cuối của phép tích lũy? | `reduce()`, `collect()` hoặc `Gatherers.fold()` tùy semantics |

Trước khi tự viết Gatherer hoặc Collector, hãy kiểm tra `Gatherers` và `Collectors` vì JDK đã cung cấp nhiều thao tác phổ biến. Với Gatherer tùy chỉnh, bắt đầu bằng `ofSequential()` nếu logic phụ thuộc encounter order hoặc chưa có combiner đúng; chỉ thiết kế combiner khi có thể chứng minh cách ghép state cho kết quả tương đương.

## Biên dịch và chạy

Các ví dụ Gatherer trong bài dùng API ổn định từ Java 24. Biên dịch với JDK 24 trở lên:

```bash
javac --release 24 GathererComparisonDemo.java
java GathererComparisonDemo
```

Không cần `--enable-preview`. `map()`, `flatMap()`, `mapMulti()` và `Collector` đã ổn định từ các phiên bản Java trước; `Gatherer`/`Stream.gather()` ổn định từ Java 24.

## Tài liệu tham khảo

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — hoàn tất Stream Gatherers trong Java 24.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — mô hình state, integrator, downstream, combiner, finisher, `andThen()` và ví dụ triển khai `map()`.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — các built-in Gatherer như `fold`, `mapConcurrent`, `scan`, `windowFixed`, `windowSliding`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — semantics của `map()`, `flatMap()`, `mapMulti()`, `gather()` và `collect()`.
- [Collector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collector.html) — mutable reduction, bốn thành phần và ràng buộc khi chạy song song.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — preview lần đầu trong Java 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — preview lần thứ hai trong Java 23.
