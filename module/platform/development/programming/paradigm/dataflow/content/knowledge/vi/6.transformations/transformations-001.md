# Ánh xạ giá trị bằng map

Trong lập trình **dataflow**, dữ liệu được truyền giữa các nút xử lý qua các cạnh của đồ thị. **`map`** là phép biến đổi cơ bản: nhận một phần tử, áp dụng hàm ánh xạ lên phần tử đó và tạo một giá trị đầu ra tương ứng. Nếu nguồn phát nhiều phần tử, cùng một phép biến đổi được áp dụng lặp lại cho từng phần tử.

Ví dụ, một đơn hàng chứa mã đơn, số lượng và đơn giá. Phép `map` có thể biến đơn hàng đó thành một bản ghi chứa mã đơn và thành tiền. Mỗi đơn được chuyển đổi độc lập, không cần đợi tổng doanh thu của những đơn khác.

Bài thuộc chương **Phép biến đổi** của module `DATAFLOW_PROGRAMMING`. Ta sẽ nối ý nghĩa của `map` trong đồ thị dataflow với thiết kế pipeline, lập lịch, backpressure, xử lý phân tán và hai kiểu triển khai thường gặp: Java `Stream`, `CompletableFuture` và các thư viện Reactive Streams.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ngữ nghĩa `map` dưới dạng hàm `f: A → B` và quan hệ một-đối-một của các phần tử xử lý thành công.
2. Phân biệt `map` với `filter`, `flatMap`, `reduce`, `groupBy` và cấu trúc dữ liệu `Map<K,V>` của Java.
3. Thiết kế pipeline gồm nhiều phép ánh xạ, chọn kiểu đầu vào/đầu ra và giữ thông tin nguồn gốc dữ liệu khi cần.
4. Sử dụng `Stream.map` và `CompletableFuture.thenApply`, đồng thời đọc đúng ý nghĩa `map` trong Reactive Streams.
5. Phân tích tính thuần khiết, thứ tự, khả năng song song hóa, lỗi, retry, dữ liệu trùng và backpressure.
6. Viết kiểm thử cho tính đúng của phép biến đổi trong những tình huống thực tế.

## 2. Mô hình toán học và ngữ nghĩa

### 2.1. Một hàm được áp dụng trên từng phần tử

Cho hàm:

\[
f: A \rightarrow B
\]

Với chuỗi giá trị `[a₁, a₂, …, aₙ]`, phép ánh xạ lý tưởng là:

\[
\operatorname{map}(f,[a_1,\ldots,a_n])
=[f(a_1),\ldots,f(a_n)]
\]

Nếu `f` xử lý thành công trên mọi phần tử và trả một giá trị, mỗi đầu vào tạo **đúng một đầu ra**. Số lượng phần tử không đổi, nhưng kiểu và nội dung có thể thay đổi.

Ví dụ `f(x) = x × 10`:

| Đầu vào | Phép biến đổi | Đầu ra |
| ---: | --- | ---: |
| 2 | `map(x → x × 10)` | 20 |
| 5 | `map(x → x × 10)` | 50 |
| 8 | `map(x → x × 10)` | 80 |

~~~mermaid
flowchart LR
    A["Source: 2, 5, 8"] --> M["map: x × 10"]
    M --> B["Sink: 20, 50, 80"]
~~~

Sơ đồ là mô tả **toán tử logic**. Nút `map` có thể được lập lịch chạy một lần cho từng bản ghi, xử lý theo batch, hoặc có nhiều subtask trên các partition. Hình vẽ không chỉ ra số luồng hay số máy thực thi.

### 2.2. Một-đối-một là hợp đồng của đường xử lý thành công

Cần hiểu cẩn thận câu “`map` không đổi số phần tử”:

- Nếu hàm trả kết quả bình thường, một đầu vào sinh một đầu ra.
- Nếu hàm ném ngoại lệ, pipeline có thể dừng với lỗi hoặc chuyển phần tử sang nhánh lỗi, tùy framework.
- Nếu subscription bị hủy giữa chừng, chưa chắc mọi đầu vào đều được xử lý.
- Nếu nguồn gửi bản ghi trùng, `map` áp dụng cho từng lần nhận và cũng có thể tạo đầu ra trùng.

Do đó, `map` **không tự bảo đảm** rằng mọi phần tử ban đầu luôn tới được sink trong mọi điều kiện lỗi, retry, hủy hay mất kết nối.

### 2.3. Đầu ra có thể khác kiểu hoàn toàn

Một vài ánh xạ thông dụng:

| Hàm | Kiểu đầu vào → đầu ra | Mục đích |
| --- | --- | --- |
| `Integer::toString` | `Integer → String` | Chuyển sang văn bản |
| `String::trim` | `String → String` | Chuẩn hóa khoảng trắng |
| `order → order.id()` | `Order → String` | Lấy thuộc tính |
| `order → toAmount(order)` | `Order → AmountLine` | Tạo record kết quả |
| `reading → toFahrenheit(reading)` | `ReadingC → ReadingF` | Đổi đơn vị |
| `customer → toResponse(customer)` | `Customer → CustomerDto` | Chuyển DTO |

Không nhất thiết phải thay đổi đối tượng gốc. Với các kiểu bất biến như `record` của Java, ta thường tạo đối tượng mới và dùng nó làm kết quả.

## 3. Ví dụ xuyên suốt: chuyển đơn hàng thành dòng doanh thu

Dữ liệu đầu vào có ba đơn:

| Mã đơn | Số lượng | Đơn giá (USD) | Thành tiền (USD) |
| --- | ---: | ---: | ---: |
| `S-01` | 2 | 10.50 | 21.00 |
| `S-02` | 1 | 7.00 | 7.00 |
| `S-03` | 3 | 2.25 | 6.75 |

Ta định nghĩa:

~~~text
Sale(id, quantity, unitPrice)
     |
     | map(toAmount)
     v
AmountLine(sourceId, amount)
~~~

Với công thức:

\[
\text{amount}=\text{quantity}\times\text{unitPrice}
\]

~~~mermaid
flowchart LR
    A["Sale(S-01, 2, 10.50)"] --> M["map: toAmount"]
    M --> B["AmountLine(S-01, 21.00)"]
~~~

Hàm chuyển đổi chỉ dùng dữ liệu có sẵn trong đơn hàng; mỗi record có thể xử lý độc lập. Giữ `sourceId` trong kết quả giúp truy vết record nguồn khi kiểm toán hoặc phát hiện lỗi.

Nếu cần tính **tổng doanh thu 34.75 USD**, sau `map` phải có thêm phép tổng hợp `reduce/aggregate`. `map` tự nó chỉ tạo các dòng doanh thu riêng lẻ.

~~~mermaid
flowchart LR
    SRC["Source: Sale"] --> VAL["Validate"]
    VAL --> M["map: Sale → AmountLine"]
    M --> R["reduce: cộng amount"]
    R --> S["Sink: tổng 34.75"]
~~~

## 4. Phân biệt `map` với các phép biến đổi khác

| Toán tử | Số phần tử đầu ra thường gặp | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- | --- |
| **`map`** | Một đầu vào → một đầu ra thành công | “Giá trị này trở thành gì?” | Đơn hàng → thành tiền |
| **`filter`** | Một đầu vào → 0 hoặc 1 | “Giá trị này có được giữ lại?” | Giữ đơn có số lượng dương |
| **`flatMap`** | Một đầu vào → 0, 1 hoặc nhiều | “Giá trị này được trải thành những phần tử nào?” | Đơn hàng → từng mặt hàng |
| **`reduce`/`aggregate`** | Nhiều giá trị → trạng thái/kết quả gộp | “Tổng hợp các giá trị thế nào?” | Tổng doanh thu |
| **`groupBy`/`keyBy`** | Định tuyến/nhóm theo khóa | “Giá trị thuộc nhóm nào?” | Nhóm theo ngày |
| **`join`** | Ghép nhiều nguồn | “Các record nào tương ứng?” | Đơn hàng + tỷ giá |

Một nhầm lẫn phổ biến là gọi `Map<K,V>` của Java là phép `map` trong dataflow. `java.util.Map<K,V>` là **cấu trúc lưu cặp khóa–giá trị**; phép `map` là **toán tử biến đổi**. Hai khái niệm có thể dùng chung nhưng không đồng nghĩa.

### 4.1. `map` khác `flatMap`

Giả sử có hai danh sách con:

~~~java
List<List<String>> data = List.of(
    List.of("A", "B"),
    List.of("C")
);

List<Integer> sizes = data.stream()
    .map(List::size)
    .toList(); // [2, 1]

List<String> items = data.stream()
    .flatMap(List::stream)
    .toList(); // [A, B, C]
~~~

`map(List::size)` tạo hai kết quả từ hai danh sách. `flatMap(List::stream)` trải các phần tử bên trong, tạo ba kết quả. Nếu dùng `map(List::stream)` thì kết quả là stream của các stream, chưa được làm phẳng.

### 4.2. `map` không tự lọc phần tử sai

Ví dụ:

~~~java
List<String> values = List.of("12", "x", "5");

// Lỗi khi gặp "x":
List<Integer> numbers = values.stream()
    .map(Integer::parseInt)
    .toList();
~~~

`map` không có nghĩa “chuyển được thì giữ, không được thì bỏ”. Với dữ liệu có thể sai, cần thiết kế chính sách lỗi: fail pipeline, biểu diễn kết quả thành công/thất bại, hoặc tách nhánh lỗi.

Một cách giữ thông tin cho từng record là ánh xạ sang kiểu kết quả:

~~~java
sealed interface ParseResult permits Parsed, Rejected {}
record Parsed(int value) implements ParseResult {}
record Rejected(String source) implements ParseResult {}

static ParseResult parse(String text) {
    try {
        return new Parsed(Integer.parseInt(text));
    } catch (NumberFormatException ex) {
        return new Rejected(text);
    }
}
~~~

Khi dùng `map(YourClass::parse)`, mỗi chuỗi đầu vào tạo một `Parsed` hoặc `Rejected`. Downstream quyết định xử lý các trường hợp đó ra sao.

## 5. Java 17: ví dụ đầy đủ với `Stream.map`

Chương trình dưới đây dùng `BigDecimal` cho giá tiền thập phân, tạo các dòng thành tiền từ một danh sách đơn hàng và sau đó tính tổng. Mã có thể biên dịch độc lập trên Java 17.

~~~java
import java.math.BigDecimal;
import java.util.List;

public class OrderMappingExample {
    record Sale(String id, int quantity, BigDecimal unitPrice) {}
    record AmountLine(String sourceId, BigDecimal amount) {}

    static AmountLine toAmount(Sale sale) {
        if (sale.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive: " + sale.id()
            );
        }
        BigDecimal amount = sale.unitPrice().multiply(
            BigDecimal.valueOf(sale.quantity())
        );
        return new AmountLine(sale.id(), amount);
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("S-01", 2, new BigDecimal("10.50")),
            new Sale("S-02", 1, new BigDecimal("7.00")),
            new Sale("S-03", 3, new BigDecimal("2.25"))
        );

        List<AmountLine> lines = sales.stream()
            .map(OrderMappingExample::toAmount)
            .toList();

        System.out.println(lines);
        // [AmountLine[sourceId=S-01, amount=21.00],
        //  AmountLine[sourceId=S-02, amount=7.00],
        //  AmountLine[sourceId=S-03, amount=6.75]]

        BigDecimal total = lines.stream()
            .map(AmountLine::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println("Total: " + total); // Total: 34.75
    }
}
~~~

Ở đây:

1. `sales.stream()` tạo nguồn phần tử từ danh sách.
2. `map(OrderMappingExample::toAmount)` mô tả chuyển đổi từ `Sale` sang `AmountLine`.
3. `toList()` là terminal operation tiêu thụ stream và tạo danh sách kết quả.
4. `map(AmountLine::amount)` ở bước sau trích ra từng số tiền.
5. `reduce(BigDecimal.ZERO, BigDecimal::add)` mới là phép tổng hợp nhiều phần tử thành một giá trị.

**`Stream.map` là intermediate operation có tính lazy**: việc tạo pipeline bằng `map` chưa nhất thiết thực thi hàm ngay; hàm được áp dụng khi terminal operation tiêu thụ phần tử.

Nếu `toAmount` ném lỗi, thao tác terminal `toList()` có thể thất bại. `map` không tự hoàn tác những side effect đã xảy ra trước thời điểm lỗi.

## 6. `map` với `CompletableFuture`

`CompletableFuture<T>` đại diện cho **một kết quả bất đồng bộ**, thay vì luồng chứa nhiều phần tử. `thenApply` là phép ánh xạ một kết quả khi stage trước hoàn thành thành công.

~~~mermaid
flowchart LR
    A["CompletableFuture<Sale>"] --> B["thenApply(toAmount)"]
    B --> C["CompletableFuture<AmountLine>"]
~~~

Ví dụ độc lập:

~~~java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FutureMappingExample {
    record Sale(String id, int quantity, BigDecimal unitPrice) {}
    record AmountLine(String id, BigDecimal amount) {}

    static AmountLine toAmount(Sale sale) {
        return new AmountLine(
            sale.id(),
            sale.unitPrice().multiply(BigDecimal.valueOf(sale.quantity()))
        );
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Sale> input =
                CompletableFuture.supplyAsync(
                    () -> new Sale("S-01", 2, new BigDecimal("10.50")),
                    executor
                );

            CompletableFuture<AmountLine> output =
                input.thenApply(FutureMappingExample::toAmount);

            System.out.println(output.join());
            // AmountLine[id=S-01, amount=21.00]
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Nếu stage trước hoàn thành bất thường, `thenApply` không áp dụng hàm như nhánh thành công; future phụ thuộc cũng hoàn thành bất thường trừ khi có xử lý lỗi khác.

**Không đồng nhất `thenApply` với việc tự động chạy một thread mới.** Hàm có thể được thực thi bởi luồng hoàn tất stage trước hoặc một luồng khác theo quy tắc thực thi của `CompletableFuture`. Nếu cần cấu hình executor cho dependent stage, xem `thenApplyAsync(fn, executor)`.

### 6.1. Khi kết quả ánh xạ lại là một future

Nếu hàm đồng bộ có kiểu `A → B`, dùng `thenApply`:

~~~java
CompletableFuture<B> mapped = future.thenApply(a -> f(a));
~~~

Nếu hàm bất đồng bộ trả `CompletableFuture<B>`, dùng `thenCompose` để nối và làm phẳng:

~~~java
CompletableFuture<B> composed = future.thenCompose(a -> fetchAsync(a));
~~~

Nếu dùng `thenApply(a -> fetchAsync(a))`, kết quả là `CompletableFuture<CompletableFuture<B>>`. `thenCompose` là cách nối phụ thuộc phù hợp khi bước tiếp theo tự trả về future.

Đây là ví dụ về **ánh xạ một kết quả bất đồng bộ**; nó không tự tạo backpressure hoặc đảm bảo xử lý chính xác một lần cho tác động nghiệp vụ bên ngoài.

## 7. Ghép các phép `map` và tính thuần khiết

### 7.1. Kết hợp hàm

Cho hai hàm `f: A → B` và `g: B → C`, ta có:

\[
\operatorname{map}(g,\operatorname{map}(f,X))
=\operatorname{map}(g\circ f,X)
\]

với `(g ∘ f)(x) = g(f(x))`, khi các phép biến đổi có ngữ nghĩa phù hợp.

Ví dụ:

~~~java
List<String> labels = List.of("  an ", "Bình ", " chi")
    .stream()
    .map(String::trim)
    .map(s -> s.toUpperCase(java.util.Locale.ROOT))
    .map(s -> "USER: " + s)
    .toList();
// [USER: AN, USER: BÌNH, USER: CHI]
~~~

Ba bước có thể đọc như pipeline: chuẩn hóa khoảng trắng → chuẩn hóa chữ hoa → định dạng nhãn. Runtime có thể gộp operator để giảm overhead, nhưng **không được mặc định gộp luôn an toàn** nếu hàm có tác động phụ, phụ thuộc thời gian hoặc cách xử lý ngoại lệ khác nhau.

### 7.2. Ưu tiên hàm thuần, xác định

Một hàm ánh xạ dễ kiểm soát thường:

- Cho cùng kết quả với cùng đầu vào và cấu hình xác định.
- Không thay đổi biến dùng chung bên ngoài.
- Không tự ghi database, gửi email hoặc gọi dịch vụ có side effect.
- Trả về giá trị có kiểu rõ ràng, dễ kiểm thử.

Ví dụ phù hợp:

~~~java
String normalizeCode(String code) {
    return code.trim().toUpperCase(java.util.Locale.ROOT);
}
~~~

Ngược lại, cách viết sau có nguy cơ phát sinh tác động trùng khi retry:

~~~java
// Ví dụ minh họa điều cần tránh trong map có thể replay.
String mapAndWrite(String code) {
    auditService.write(code);  // side effect
    return code.trim();
}
~~~

`map` không cấm side effect về mặt ngôn ngữ; tuy nhiên, nếu record được xử lý lại, `write` có thể được gọi lần nữa. Khi cần tác động nghiệp vụ, nên thiết kế sink, idempotency key và transaction phù hợp.

### 7.3. State mutable là một bẫy

Ví dụ một mapper tăng biến đếm dùng chung:

~~~java
int sequence = 0;

// Ý tưởng không an toàn nếu nhiều tác vụ chạy song song:
// map(order -> new TaggedOrder(++sequence, order))
~~~

Phép tăng không được đồng bộ có thể tạo thứ tự không xác định hoặc mất cập nhật. Nếu cần state theo key, hãy chọn operator/state store được runtime hỗ trợ với quy tắc nhất quán rõ ràng; đừng xem biến mutable trong closure là cơ chế lưu trạng thái phân tán.

## 8. `map` và thứ tự xử lý

### 8.1. Trong Java Stream có thứ tự

Với source `List`, thao tác `stream().map(...).toList()` duy trì thứ tự tương ứng của phần tử khi xử lý thành công:

~~~java
List<Integer> result = List.of(3, 1, 2).stream()
    .map(x -> x * 10)
    .toList();
// [30, 10, 20]
~~~

Với `parallelStream()` trên nguồn có encounter order, các terminal operation bảo toàn thứ tự như `toList()` vẫn có thể trả kết quả theo thứ tự nguồn. Tuy vậy, việc thực thi các tác vụ có thể diễn ra theo thứ tự khác và `forEach` song song không có cùng cam kết thứ tự.

### 8.2. Trong hệ thống phân tán

~~~text
Partition P0: S-01 ── map chậm ──> AmountLine(S-01)
Partition P1: S-02 ── map nhanh ─> AmountLine(S-02)
~~~

Nếu downstream nhận kết quả từ nhiều partition, `S-02` có thể tới trước `S-01`, tùy chính sách merge và ordering. **Quan hệ một-đối-một không bao hàm thứ tự toàn cục.**

Cần phân biệt:

- **Logic:** mỗi record được ánh xạ theo hàm nào.
- **Scheduling:** mapper nào chạy trước hoặc đồng thời.
- **Ordering:** downstream được bảo đảm quan sát kết quả theo thứ tự nào.

Khi nghiệp vụ cần thứ tự, phải dùng sequence/key và cơ chế ordering phù hợp, không suy điều đó từ tên toán tử `map`.

## 9. `map` trong Reactive Streams

Reactive Streams xử lý luồng nhiều phần tử theo thời gian. Trong thư viện như Project Reactor, `map` thực hiện biến đổi đồng bộ theo từng phần tử:

~~~java
// Cần thư viện Reactor; Flux không nằm trong Java SE.
import reactor.core.publisher.Flux;

Flux<Integer> output = Flux.just(2, 5, 8)
    .map(x -> x * 10); // 20, 50, 80 khi được subscribe/request
~~~

Về mặt quan hệ:

~~~mermaid
flowchart LR
    PUB["Publisher<A>"] --> MAP["map(f): A → B"]
    MAP --> SUB["Subscriber<B>"]
~~~

Trong `java.util.concurrent.Flow` của Java SE có `Publisher`, `Subscriber`, `Subscription` và `Processor`, nhưng **không có sẵn phương thức `Publisher.map(...)`**. Muốn ánh xạ với Flow thuần, cần một `Processor` phù hợp hoặc dùng thư viện Reactive Streams cung cấp operator.

### 9.1. Backpressure tác động tới `map` thế nào?

Subscriber có thể thông báo nhu cầu nhận phần tử qua `Subscription.request(n)`. Với `map` đồng bộ 1:1 trong thư viện hỗ trợ backpressure đúng, demand có thể truyền ngược upstream theo số phần tử downstream cần. Nhưng behavior cụ thể còn phụ thuộc:

- Source có tuân thủ demand hay không.
- Các operator trước/sau `map` có buffer, prefetch hoặc đổi scheduler không.
- Hàm ánh xạ tiêu tốn bao nhiêu CPU, bộ nhớ hoặc I/O.
- Cách thư viện truyền lỗi, hủy subscription và xử lý nguồn phát nhanh.

`map` không tự điều tiết một hệ thống bên ngoài không hỗ trợ demand. Nếu producer gửi nhanh hơn consumer, buffer có thể tăng; cần quan sát throughput, latency, queue và cấu hình runtime.

### 9.2. Ánh xạ bất đồng bộ là một trường hợp khác

Nếu chuyển đổi một record đòi hỏi gọi HTTP hoặc database bất đồng bộ:

~~~text
Order → async lookup price → AmountLine
~~~

Một `map` đồng bộ có hàm trả `Future<Price>` thường tạo **một phần tử chứa future**, chứ không tự chờ và trả `Price`. Các thư viện reactive thường dùng `flatMap`, `concatMap` hoặc operator async chuyên dụng để nối publisher/future con theo hợp đồng cụ thể.

Cần quyết định mức đồng thời, giới hạn request đang chờ, timeout, retry và thứ tự. `flatMap` không nên được giả định luôn giữ nguyên thứ tự nguồn hoặc số phần tử đầu ra.

## 10. Lỗi, `null` và định danh dữ liệu

### 10.1. Phải định nghĩa rõ hợp đồng của mapper

Trước khi triển khai, trả lời:

1. Kiểu đầu vào và kiểu đầu ra là gì?
2. Những trường nào bắt buộc? Có chấp nhận `null` hoặc thiếu dữ liệu không?
3. Hàm có thể ném lỗi nào và downstream làm gì khi lỗi?
4. Có cần giữ ID nguồn hoặc thời điểm sự kiện để truy vết không?
5. Tính toán có thể tràn số hoặc sai độ chính xác không?
6. Khi retry, cùng dữ liệu có tạo cùng kết quả và cùng tác động hay không?

Ví dụ, với dữ liệu tiền tệ, `BigDecimal` thường phù hợp hơn `double` cho các phép thập phân; vẫn phải định nghĩa quy tắc làm tròn và scale theo yêu cầu.

### 10.2. `null` không có cùng ngữ nghĩa giữa các thư viện

Java `Stream.map` có thể tạo giá trị `null` trong một số trường hợp; nhiều thư viện Reactive Streams như Reactor **không cho phát phần tử `null`**. Dùng kiểu kết quả rõ ràng, `Optional` hoặc luồng lỗi khi cần biểu diễn “không có giá trị”, thay vì mặc định `null` có thể đi qua mọi pipeline.

### 10.3. `map` không tự phát hiện dữ liệu trùng

Ví dụ broker giao hai lần cùng sự kiện logic:

~~~text
eventId=EV-42, amount=100  // delivery #1
eventId=EV-42, amount=100  // delivery #2
~~~

Sau `map(event -> event.amount())`, ta có thể nhận hai giá trị `100`. `map` không biết hai giá trị đó xuất phát từ cùng `eventId`. Nếu downstream cộng cả hai, kết quả có thể sai. Cần dedup/idempotency theo **định danh sự kiện**, hoặc bảo đảm xử lý/trạng thái phù hợp. Không được tự động loại mọi giá trị tiền giống nhau vì hai sự kiện hợp lệ khác nhau cũng có thể có cùng số tiền.

## 11. Hiệu năng, tối ưu và vận hành

Một mapper chỉ đổi chữ hoa thường rẻ; mapper giải mã ảnh, tính hash trên payload lớn hoặc gọi mạng có thể đắt. Nên đo chi phí thực tế trước khi tối ưu.

| Dấu hiệu | Khả năng gây ra | Cần xem xét |
| --- | --- | --- |
| `map` dùng CPU cao | Hàm tính toán nặng, phân vùng ít | CPU, thời gian mỗi record, parallelism |
| Độ trễ tăng | I/O blocking, downstream chậm | Latency từng stage, scheduler, timeout |
| Bộ nhớ tăng | Tạo object lớn hoặc buffer quá nhiều | Cấp phát, queue, prefetch, backpressure |
| Kết quả khác sau replay | Hàm đọc clock, random, state mutable hoặc API ngoài | Tính xác định, side effect, dữ liệu cấu hình |
| Sai thứ tự | Merge partition, xử lý bất đồng bộ | Ordering theo key/sequence |
| Bản ghi xuất hiện hai lần | Retry hoặc redelivery | Dedup ID, checkpoint và idempotent sink |
| Mất thông tin nguồn gốc | Mapper bỏ ID, version hoặc metadata | Giữ lineage cần thiết trong kết quả |

Runtime có thể **fuse/chain** các toán tử liên tiếp để giảm overhead, nhưng tối ưu phải giữ nguyên ngữ nghĩa, đặc biệt với lỗi, ordering, trạng thái và side effect. Tối ưu về CPU của `map` không giải quyết được điểm nghẽn ở database hoặc network nếu đó mới là thành phần chậm.

## 12. Bài tập thực hành

Một pipeline nhận các record cảm biến:

| `sensorId` | `eventId` | Nhiệt độ °C |
| --- | --- | ---: |
| `T-01` | `E-101` | 0.0 |
| `T-02` | `E-102` | 20.0 |
| `T-03` | `E-103` | 30.5 |
| `T-02` | `E-102` | 20.0 (delivery lại) |

Yêu cầu chuyển sang Fahrenheit:

\[
F=C\times \frac{9}{5}+32
\]

Thực hiện:

1. Xác định đầu vào `ReadingC` và đầu ra `ReadingF`, giữ nguyên `sensorId` và `eventId`.
2. Vẽ đồ thị `source → map(toFahrenheit) → sink`; giải thích tại sao `map` tạo một output cho mỗi delivery thành công.
3. Tính bốn giá trị đầu ra và xác định số **event logic duy nhất**.
4. Viết Java `Stream.map` để chuyển danh sách record và giữ thứ tự.
5. Nếu việc lấy dữ liệu cảm biến cần API chậm 500 ms, phân tích concurrency, timeout và backpressure.
6. Nếu giá trị nhiệt độ là chuỗi `"unknown"`, đề xuất cách giữ thông tin lỗi mà không biến nó thành `0°C`.

Gợi ý triển khai:

~~~java
record ReadingC(String sensorId, String eventId, double temperatureC) {}
record ReadingF(String sensorId, String eventId, double temperatureF) {}

static ReadingF toFahrenheit(ReadingC reading) {
    return new ReadingF(
        reading.sensorId(),
        reading.eventId(),
        reading.temperatureC() * 9.0 / 5.0 + 32.0
    );
}
~~~

**Đáp án đối chiếu:** bốn delivery tạo bốn kết quả `32.0°F`, `68.0°F`, `86.9°F`, `68.0°F`. Nhưng chỉ có **ba `eventId` duy nhất**. Nếu downstream cần tính một lần cho mỗi event logic, phải loại delivery trùng theo ID; không `distinct` theo nhiệt độ, vì những cảm biến khác nhau có thể cho cùng giá trị. Với dữ liệu không hợp lệ, dùng nhánh lỗi hoặc kiểu `Success/Failure` để giữ dấu vết xử lý. Cần có chính sách cho `NaN`, vô hạn, độ chính xác và cách làm tròn khi xử lý số đo thực.

## 13. Tổng kết

- **`map`** áp dụng hàm `A → B` lên từng phần tử; trên đường thành công, thường có quan hệ **1 đầu vào → 1 đầu ra**.
- **`filter`** chọn/bỏ phần tử, **`flatMap`** làm phẳng đầu ra có thể nhiều phần tử, **`reduce/aggregate`** tổng hợp, còn `java.util.Map<K,V>` là cấu trúc dữ liệu.
- Hàm **thuần, xác định, có kiểu và chính sách lỗi rõ** thường dễ kiểm thử, song song hóa và chạy lại.
- `Stream.map` biến đổi nhiều phần tử trong Java Stream; `CompletableFuture.thenApply` biến đổi **một kết quả bất đồng bộ**; thư viện Reactive Streams có `map` và cơ chế demand tùy hợp đồng triển khai.
- `map` không tự bảo đảm thứ tự toàn cục khi phân tán, không tự dedup sự kiện và không ngăn side effect xảy ra nhiều lần khi retry.

Khi thiết kế nút `map` của pipeline dataflow, hãy xác định rõ **kiểu dữ liệu, hàm chuyển đổi, chính sách lỗi, yêu cầu thứ tự và ranh giới side effect** trước khi quyết định cách lập lịch và vận hành.
