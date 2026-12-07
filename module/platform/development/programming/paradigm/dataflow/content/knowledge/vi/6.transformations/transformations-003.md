# Mở rộng một đầu vào thành nhiều đầu ra bằng flatMap

> **Ý chính:** `flatMap` áp dụng một phép biến đổi cho **từng phần tử đầu vào**, trong đó mỗi phần tử có thể tạo ra **không, một hoặc nhiều phần tử đầu ra**. Sau đó, các tập/luồng con được **làm phẳng (flatten)** thành một luồng kết quả. Trong dataflow, đây là mẫu biến đổi hữu ích khi số kết quả phụ thuộc nội dung dữ liệu.

Bài học thuộc chương **Phép biến đổi** của module **DATAFLOW_PROGRAMMING**. Chúng ta sẽ đọc `flatMap` bằng đồ thị phụ thuộc và luồng token, thực hành bằng Java Stream và Project Reactor, rồi xem hệ quả đối với thứ tự, đồng thời, backpressure, lỗi và xử lý phân tán. Mục tiêu không chỉ là nhớ cú pháp mà còn hiểu **mỗi phần tử biến thành bao nhiêu phần tử, kết quả đi tới đâu và khi nào downstream có thể xử lý chúng**.

## 1. Bài toán: một đơn hàng có nhiều dòng sản phẩm

Giả sử nguồn nhận các đơn hàng:

~~~text
Order(101, items=[A, B])
Order(102, items=[])
Order(103, items=[C, D, E])
~~~

Bộ phận kho cần xử lý **từng dòng sản phẩm**, thay vì từng đơn hàng. Chúng ta muốn:

~~~text
Line(101, A)
Line(101, B)
Line(103, C)
Line(103, D)
Line(103, E)
~~~

Đơn 101 sinh **2** dòng, đơn 102 sinh **0** dòng, đơn 103 sinh **3** dòng. Một phép `map` thông thường có thể biến mỗi đơn thành **một danh sách**; `flatMap` đi xa hơn, đưa các phần tử **bên trong danh sách** ra cùng một luồng.

~~~mermaid
flowchart LR
    A["Order 101"] --> F["flatMap: lấy items"]
    B["Order 102"] --> F
    C["Order 103"] --> F
    F --> X1["Line 101/A"]
    F --> X2["Line 101/B"]
    F --> X3["Line 103/C"]
    F --> X4["Line 103/D"]
    F --> X5["Line 103/E"]
~~~

Trong sơ đồ, các cạnh từ `flatMap` tới từng `Line` minh họa **số kết quả phát ra**. Trong một API streaming, các `Line` thường đi **lần lượt trên cùng một cạnh đầu ra** tới nút phía sau; không nhất thiết hệ thống tạo năm kênh vật lý.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải `flatMap` là phép **0..N** (*zero-to-many*) và phân biệt nó với `map`, `filter`, `flatten`.
2. Tự viết `flatMap` với Java Stream để biến danh sách đối tượng thành luồng chi tiết.
3. Dùng `Flux.flatMap` để nối các luồng con, phân biệt `flatMap`, `concatMap` và `flatMapSequential` khi xử lý bất đồng bộ.
4. Giải thích vì sao mở rộng dữ liệu có thể tăng lưu lượng, dùng bộ đệm và tạo nhu cầu backpressure.
5. Xử lý các vấn đề về khóa tương quan, lỗi từng nhánh, giới hạn đồng thời và thứ tự kết quả.

## 2. Ngữ nghĩa cốt lõi: map rồi flatten

Giả sử nguồn cung cấp các phần tử thuộc kiểu `A`. Hàm biến đổi:

\[
f: A \rightarrow \operatorname{Collection}(B)
\]

có thể trả về **một collection** với kích thước bất kỳ cho mỗi `A`. Ở phiên bản luồng, giá trị trả về thường là `Stream<B>` hoặc `Publisher<B>`.

Hai thao tác khác nhau:

1. **Map:** áp dụng `f` cho từng phần tử. Kết quả ban đầu là **một luồng các collection/luồng con**.
2. **Flatten:** lần lượt đưa các phần tử bên trong mỗi collection/luồng con vào luồng đầu ra chung theo ngữ nghĩa của toán tử.

~~~text
Input:      [a1, a2, a3]
                 |
map(f):     [[b1,b2], [], [b3,b4,b5]]
                 |
flatten:    [b1, b2, b3, b4, b5]
~~~

Với **collection có thứ tự và xử lý tuần tự**, có thể hình dung:

\[
\operatorname{flatMap}(S,f)
= \operatorname{flatten}(\operatorname{map}(S,f)).
\]

Biểu thức cho thấy bản chất **map rồi làm phẳng một mức**. Với `flatMap` bất đồng bộ trong các thư viện reactive, các **luồng con có thể chạy cùng lúc và xen kẽ phần tử**: kết quả vẫn được làm phẳng, nhưng thứ tự không nhất thiết giống phép nối danh sách tuần tự.

**Quan trọng:** `flatMap` **không** đồng nghĩa tự động xử lý song song, không tự bỏ mọi phần tử rỗng/null theo cùng cách ở mọi thư viện, và không tự cung cấp cơ chế phân tán hay retry. Phải đọc hợp đồng của API cụ thể.

## 3. So sánh map, filter, flatten và flatMap

| Phép toán | Hàm biến đổi điển hình | Số phần tử đầu ra trên một đầu vào | Mục đích |
| --- | --- | --- | --- |
| `map` | `A -> B` | Thường là đúng **1** | Chuyển đổi giá trị/kiểu |
| `filter` | `A -> boolean` | **0 hoặc 1** | Giữ hoặc loại phần tử theo điều kiện |
| `flatten` | `Collection<Collection<B>> -> Collection<B>` | Phụ thuộc các collection con | Bỏ một lớp cấu trúc lồng nhau |
| `flatMap` | `A -> Stream<B>` / `A -> Publisher<B>` | **0..N** | Tạo nhiều phần tử rồi gộp chúng vào luồng chung |
| `groupBy` | `A -> key` | Phụ thuộc nhóm | Phân nhóm theo khóa, thường tạo các luồng/nhóm |
| `reduce` | `Stream<B> -> R` | Thường 1 kết quả mỗi phép gộp hữu hạn | Tổng hợp nhiều phần tử |

Ví dụ:

~~~text
Dữ liệu: [1, 2, 3]

map(x -> [x, -x]):
    [[1, -1], [2, -2], [3, -3]]

flatMap(x -> [x, -x]):
    [1, -1, 2, -2, 3, -3]

filter(x -> x % 2 == 1):
    [1, 3]

map(x -> x * 10):
    [10, 20, 30]
~~~

`flatMap` có thể đóng vai trò lọc nếu hàm trả luồng rỗng cho dữ liệu không đạt điều kiện. Tuy nhiên, khi chỉ muốn loại phần tử, `filter` **rõ ý định hơn** và thường dễ tối ưu/đọc hơn. Tương tự, khi luôn chỉ có một kết quả, `map` thường đơn giản hơn `flatMap`.

### Phân biệt mở rộng kết quả với broadcast

Hai đồ thị sau khác nhau về ý nghĩa:

~~~text
Broadcast một Order:
                        ┌→ Kiểm tra rủi ro(Order)
Order ─→ fan-out ───────┤
                        └→ Tính phí(Order)

flatMap một Order:
Order ─→ lấy danh sách dòng hàng ─→ Line A, Line B, Line C
~~~

**Broadcast/fan-out** cấp cùng một phần tử cho **nhiều nhánh xử lý**. **flatMap** dùng nội dung của một phần tử để **tạo một tập đầu ra** rồi phát các đầu ra ấy. Trong thiết kế phức tạp có thể dùng cả hai: broadcast đơn sang hai loại phân tích, và mỗi nhánh dùng `flatMap` để mở rộng dữ liệu nội bộ.

## 4. Mô hình hóa flatMap bằng đồ thị dataflow

Một pipeline xử lý đơn hàng:

~~~mermaid
flowchart LR
    O["Order stream"] --> V["validate"]
    V --> F["flatMap: Order -> Line*"]
    F --> P["priceLine"]
    P --> G["groupBy orderId"]
    G --> A["sum"]
    A --> R["Quote stream"]
~~~

Quy tắc của nút `flatMap`:

- **Đầu vào:** một token `Order`.
- **Phép xử lý:** trích danh sách dòng hàng, áp dụng điều kiện/biến đổi cần thiết.
- **Đầu ra:** phát `k` token `Line`, trong đó `k >= 0` và có thể khác nhau giữa các đơn.
- **Downstream:** nhận từng `Line` trên cạnh tiếp theo; bước tổng hợp cần biết **dòng hàng thuộc đơn nào**.

Vì số lượng token đầu ra tùy dữ liệu, biến thể này là **một phép biến đổi có tỷ lệ phát động**. Không thể mặc định nó là actor SDF (*Synchronous Dataflow*) có tỷ lệ cố định trên cạnh ra. Nếu bài toán luôn sinh đúng ba phần tử và điều này được ràng buộc đúng cho mọi đầu vào, actor vẫn có thể được mô hình hóa bằng một tỷ lệ cố định thích hợp; **tên API `flatMap` không quyết định mô hình tính toán**.

### Không phải cứ phát nhiều phần tử là đủ

Nếu downstream cần tính **tổng tiền theo đơn**, nó phải phân biệt dòng của đơn 101 và đơn 103. Chỉ phát ra `"A"`, `"B"`, `"C"` mà **mất `orderId`** khiến việc tổng hợp đúng gặp khó khăn.

Một dạng đầu ra nên có khóa:

~~~text
Line(orderId=101, sku=A)
Line(orderId=101, sku=B)
Line(orderId=103, sku=C)
~~~

Nếu làm việc với nhiều luồng, khóa tương quan cũng hữu ích cho join, partition và thứ tự theo đơn hàng.

## 5. Java 17: flatMap trên Stream hữu hạn

Java `Stream.flatMap` nhận một hàm trả về `Stream<R>` cho từng phần tử; các stream con được làm phẳng vào stream kết quả. Ví dụ có thể chạy độc lập với Java 17:

~~~java
import java.util.List;

public class FlatMapOrdersDemo {
    record Order(long id, List<String> skus) {}
    record Line(long orderId, String sku) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(101, List.of("A", "B")),
            new Order(102, List.of()),
            new Order(103, List.of("C", "D", "E"))
        );

        // Map Order -> Stream<Line>, rồi flatten thành Stream<Line>.
        List<Line> lines = orders.stream()
            .flatMap(order ->
                order.skus().stream()
                    .map(sku -> new Line(order.id(), sku))
            )
            .toList();

        lines.forEach(System.out::println);
    }
}
~~~

Với danh sách đầu vào và stream **tuần tự có thứ tự** như ví dụ, đầu ra là:

~~~text
Line[orderId=101, sku=A]
Line[orderId=101, sku=B]
Line[orderId=103, sku=C]
Line[orderId=103, sku=D]
Line[orderId=103, sku=E]
~~~

Giải thích chi tiết:

1. `orders.stream()` tạo stream các `Order`, mỗi đơn xuất hiện một lần.
2. `order.skus().stream()` tạo stream **con** của các SKU trong một đơn. Đơn 102 tạo stream rỗng.
3. `map(sku -> new Line(...))` giữ `orderId` và biến từng SKU thành `Line`.
4. `flatMap` ghép nội dung các stream con thành stream `Line` chung.
5. `toList()` là một **terminal operation** khiến pipeline hữu hạn được thực thi và thu thập kết quả.

### Điều gì xảy ra nếu dùng map?

~~~java
var nested = orders.stream()
    .map(order ->
        order.skus().stream()
            .map(sku -> new Line(order.id(), sku))
            .toList()
    )
    .toList();
~~~

`nested` là một `List<List<Line>>`, có ba danh sách con tương ứng ba đơn (danh sách của đơn 102 rỗng). Điều đó phù hợp nếu **muốn giữ ranh giới nhóm**, nhưng không phù hợp khi downstream cần **một stream phẳng các dòng hàng**.

### Java Stream có tự chạy song song không?

Không. `stream()` trong ví dụ là **tuần tự**. Muốn xử lý song song phải dùng cơ chế thích hợp, ví dụ `parallelStream()`; khi đó kết quả và mức song song còn phụ thuộc nguồn, toán tử, trình thu thập và tính an toàn của hàm.

**Không chuyển sang `parallelStream()` chỉ vì dùng `flatMap`.** Với I/O chặn, tác dụng phụ hoặc thao tác cần thứ tự, việc dùng chung ForkJoinPool và sự tranh chấp tài nguyên có thể khiến hiệu năng hoặc tính đúng khó dự đoán.

## 6. FlatMap trong Reactive Streams: một phần tử tạo một Publisher

Trong hệ sinh thái reactive Java, `Flux.flatMap` (Project Reactor) áp dụng mapper để lấy **Publisher con** cho mỗi phần tử nguồn, đăng ký và làm phẳng các phần tử từ các Publisher ấy.

Ví dụ tối giản với Project Reactor (`reactor-core`):

~~~java
import reactor.core.publisher.Flux;
import java.util.List;

public class ReactorFlatMapDemo {
    record Order(long id, List<String> skus) {}
    record Line(long orderId, String sku) {}

    public static void main(String[] args) {
        Flux<Order> orders = Flux.just(
            new Order(101, List.of("A", "B")),
            new Order(102, List.of()),
            new Order(103, List.of("C", "D", "E"))
        );

        Flux<Line> lines = orders.flatMap(order ->
            Flux.fromIterable(order.skus())
                .map(sku -> new Line(order.id(), sku))
        );

        lines.collectList()
            .doOnNext(System.out::println)
            .block();
    }
}
~~~

Trong ví dụ này, mọi inner `Flux` đều đồng bộ và hữu hạn. Kết quả chứa năm `Line` tương ứng, nhưng không nên suy từ ví dụ đồng bộ rằng **mọi pipeline `flatMap` bất đồng bộ đều giữ đúng thứ tự các đơn đầu vào**.

Các khác biệt so với Java Stream:

| Java Stream | Project Reactor `Flux` |
| --- | --- |
| Thường biểu diễn xử lý đồng bộ một dãy hữu hạn | Có thể biểu diễn luồng hữu hạn hoặc kéo dài bất đồng bộ |
| `flatMap` nhận `Stream` con | `flatMap` nhận `Publisher` con |
| Thứ tự encounter của stream có thứ tự được API quy định khi xử lý phù hợp | `Flux.flatMap` có thể **xen kẽ** phần tử từ nhiều inner Publisher |
| Terminal operation như `toList()` kích hoạt xử lý | Subscription/consumer kích hoạt dòng tín hiệu |
| Không có giao thức Reactive Streams demand | Publisher/Subscriber phối hợp qua `request(n)` nếu tuân thủ giao thức |

Với `Mono`, `Mono.flatMap` làm phẳng một `Mono` con (kết quả **0 hoặc 1**, không mở rộng 1 thành nhiều). Khi mapper của một `Mono` tạo **nhiều phần tử**, có thể dùng `Mono.flatMapMany` để nhận `Flux`; lựa chọn API phụ thuộc **kiểu kết quả**, không chỉ tên `flatMap`.

## 7. Thứ tự khi flatMap chạy bất đồng bộ

Giả sử một nguồn lần lượt phát các yêu cầu `1, 2, 3`, mỗi yêu cầu cần gọi dịch vụ khác nhau:

~~~text
Request 1 ──────────────── hoàn thành cuối
Request 2 ─────── hoàn thành giữa
Request 3 ─── hoàn thành đầu
~~~

`Flux.flatMap` có thể đăng ký/xử lý các inner Publisher **đồng thời**, rồi phát dữ liệu khi từng inner có kết quả. Đầu ra có thể là `3, 2, 1` dù nguồn phát `1, 2, 3`.

Ví dụ minh họa với `Mono.delay`:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

Flux<Integer> source = Flux.just(1, 2, 3);

Flux<String> unordered = source.flatMap(i ->
    Mono.delay(Duration.ofMillis((4 - i) * 100L))
        .map(tick -> "done-" + i)
);

// Có thể phát done-3, done-2, done-1;
// lịch chạy và độ trễ thực tế phụ thuộc scheduler.
~~~

Không được giả định `flatMap` luôn đảo thứ tự: nó **cho phép kết quả xen kẽ**; thứ tự cụ thể phụ thuộc Publisher con, scheduler và thời điểm phát.

### flatMap, concatMap và flatMapSequential

| Toán tử Reactor | Cách xử lý inner Publisher | Thứ tự đầu ra | Đánh đổi thường gặp |
| --- | --- | --- | --- |
| `flatMap` | Có thể xử lý nhiều inner đồng thời | Có thể **xen kẽ** theo thời điểm phần tử sẵn sàng | Throughput tốt khi tác vụ độc lập; thứ tự khó dự đoán |
| `concatMap` | Xử lý các inner **lần lượt**, đợi inner trước hoàn tất | Theo thứ tự nguồn và thứ tự từng inner | Độ trễ cao hơn nếu một inner chậm hoặc không hoàn tất |
| `flatMapSequential` | Có thể xử lý nhiều inner sớm, nhưng phát theo thứ tự outer source | Giữ thứ tự các nhóm kết quả theo outer source | Cần buffer kết quả của inner về sớm; có thể chờ head-of-line |

~~~java
Flux<String> keptInOrder = source.concatMap(i ->
    Mono.delay(Duration.ofMillis((4 - i) * 100L))
        .map(tick -> "done-" + i)
);

Flux<String> concurrentlyOrdered = source.flatMapSequential(i ->
    Mono.delay(Duration.ofMillis((4 - i) * 100L))
        .map(tick -> "done-" + i)
);
~~~

Đây là hai **cách điều phối khác nhau**. Nếu nghiệp vụ cần giữ thứ tự phát đơn hàng hoặc cập nhật trạng thái theo khóa, phải xác định ngữ nghĩa thứ tự cần thiết **trước khi chọn toán tử**. Nhiều luồng trên nhiều partition không tự có thứ tự toàn cục.

### Ghi nhớ đặc biệt: kết quả phẳng vẫn có thể giữ khóa

Nếu mỗi đơn sinh một tập dòng hàng và flatMap bất đồng bộ khiến các dòng từ nhiều đơn xen kẽ, **thứ tự không giúp xác định dòng thuộc đơn nào**. Gắn `orderId` vào từng phần tử đầu ra sẽ giữ khả năng gom đúng theo khóa.

## 8. FlatMap, tác vụ bất đồng bộ và CompletableFuture

`CompletableFuture` diễn đạt một **kết quả bất đồng bộ**, không phải dòng nhiều phần tử. Nó có cơ chế **làm phẳng cấu trúc lồng nhau** tương tự về ý tưởng, nhưng **khác số lượng kết quả**:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> initial =
    CompletableFuture.completedFuture(10);

// Kết quả vẫn là CompletableFuture<CompletableFuture<Integer>>.
CompletableFuture<CompletableFuture<Integer>> nested =
    initial.thenApply(x ->
        CompletableFuture.completedFuture(x * 2)
    );

// thenCompose làm phẳng một tầng Future.
CompletableFuture<Integer> flattened =
    initial.thenCompose(x ->
        CompletableFuture.completedFuture(x * 2)
    );

System.out.println(flattened.join());  // 20
~~~

`thenCompose` là cách tránh Future lồng Future: `A -> CompletableFuture<B>` được hợp thành `CompletableFuture<B>`. Nó **không** tự biến một phần tử thành nhiều sự kiện.

Nếu muốn gọi API bất đồng bộ cho từng đơn rồi phát **từng dòng hàng**, có thể:

1. Dùng `CompletableFuture` để lấy `List<Line>` của từng đơn.
2. Sau khi các future hoàn tất, làm phẳng các danh sách bằng `Stream.flatMap`.
3. Hoặc dùng `Flux.flatMap` nối các Publisher bất đồng bộ và phát dòng hàng liên tục với demand/backpressure.

Khi chọn phương án, phải xét số tác vụ đồng thời, bộ nhớ giữ kết quả, xử lý lỗi và liệu consumer có cần nhận phần tử sớm khi từng nhánh hoàn tất hay không.

## 9. Tính số lượng đầu ra và chi phí vận hành

Giả sử nguồn phát `N` phần tử. Mỗi phần tử `i` mở rộng thành `k_i` phần tử, với `k_i >= 0`. Tổng số kết quả là:

\[
M = \sum_{i=1}^{N} k_i.
\]

Ví dụ:

| Phần tử nguồn | `k_i` | Kết quả |
| --- | ---: | --- |
| Order 101 | 2 | A, B |
| Order 102 | 0 | Không phát |
| Order 103 | 3 | C, D, E |
| **Tổng** | **5** | **5 dòng hàng** |

**Hệ quả:** Một consumer downstream cần xử lý `M` phần tử, không chỉ `N` phần tử nguồn. Nếu mỗi sự kiện đầu vào mở rộng trung bình thành 12 sự kiện, nguồn 500 sự kiện/giây có thể tạo khoảng **6.000 kết quả/giây** trên cạnh ra, giả sử tốc độ trung bình ổn định và không lọc bớt.

Nếu `k_i` biến thiên mạnh hoặc không có giới hạn, một phần tử có thể tạo **burst** lớn. Điều này ảnh hưởng đến:

- **Bộ nhớ:** có giữ toàn bộ danh sách kết quả trước khi phát hay phát dần từng phần tử?
- **Thông lượng:** downstream có xử lý kịp tổng số token mới không?
- **Độ trễ:** một phần tử đầu vào có quá nhiều đầu ra làm các phần tử sau bị chờ?
- **Cân bằng tải:** một khóa “nóng” có thể tạo nhiều kết quả hơn các khóa khác.
- **Bộ đệm tại điểm hợp:** toán tử ghép dữ liệu có thể đợi thêm các kết quả còn thiếu.

### Giới hạn đồng thời của Reactor flatMap

`Flux.flatMap` có các overload cho phép chỉ định **concurrency** và **prefetch**:

~~~java
Flux<Integer> source = Flux.range(1, 1000);

Flux<Integer> expanded = source.flatMap(
    i -> Flux.range(i * 10, 3),
    8,  // concurrency: giới hạn số inner Publisher hoạt động đồng thời
    4   // prefetch: nhu cầu ban đầu của từng inner theo hợp đồng Reactor
);
~~~

Với ví dụ này, `Flux.range(i * 10, 3)` sinh đúng 3 số cho mỗi `i`. `concurrency = 8` giới hạn số inner Publisher được mở đồng thời, **không** có nghĩa chỉ tối đa 8 phần tử tổng cộng đang nằm trong bộ đệm hệ thống. `prefetch = 4` ảnh hưởng nhu cầu/request và cách toán tử quản lý các inner; dung lượng thực tế còn tùy downstream, queue và tốc độ xử lý.

Nếu mapper tạo tác vụ I/O hoặc nhiều publisher dài hạn, cần chọn concurrency có xét số connection, memory, CPU và khả năng bị nghẽn.

## 10. Backpressure khi một đầu vào mở rộng thành nhiều đầu ra

Một pipeline:

~~~text
Nguồn: 500 Order/s → flatMap (trung bình 12 Line/Order)
                  → 6.000 Line/s → downstream: 2.000 Line/s
~~~

Khi phát đều, lượng kết quả tới downstream lớn hơn khả năng xử lý khoảng **4.000 Line/giây**. Nếu không điều chỉnh nguồn hoặc giới hạn lượng đang chờ, hàng đợi/bộ đệm có thể tăng.

**Backpressure** giúp phía tiêu thụ thông báo nhu cầu nhận phần tử, từ đó điều chỉnh tốc độ phát phù hợp. Trong giao thức Reactive Streams, `Subscription.request(n)` cấp quyền nhận tối đa `n` phần tử **bổ sung** theo demand; nó **không** đại diện cho `n` phần tử/giây.

Với `flatMap` có các nguồn con, runtime phải phối hợp nhu cầu của **downstream**, nhu cầu đặt lên **inner Publishers** và số **inner hoạt động**. Các vấn đề cần quyết định:

1. **Có phát dần được không?** `Flux.fromIterable(list)` có thể làm việc với các phần tử theo nhu cầu; việc mapper tự dựng trước danh sách khổng lồ vẫn có thể tốn nhiều bộ nhớ.
2. **Nguồn con có tôn trọng demand không?** Một adapter bao quanh API push có thể không thể làm chậm bên ngoài, dù Publisher nội bộ có contract demand.
3. **Giới hạn concurrency bao nhiêu?** Mở quá nhiều truy vấn cùng lúc có thể làm cạn connection hoặc queue.
4. **Bộ đệm tối đa là bao nhiêu?** Để nguồn nhanh chờ, drop, ghi ra hàng đợi bền vững hay trả lỗi khi vượt ngưỡng?
5. **Có cần thứ tự không?** `flatMapSequential` có thể phải giữ kết quả từ các inner về sớm trong lúc đợi inner đầu tiên.

### Backpressure không thay thế giới hạn logic nghiệp vụ

Nếu một bản ghi đầu vào tạo ra **hàng triệu phần tử** không hợp lệ, ngay cả khi downstream tiêu thụ đúng tốc độ demand, chi phí CPU, số tác vụ và thời gian xử lý vẫn có thể quá lớn. Ứng dụng cần thêm giới hạn `maxItemsPerInput`, timeout, validation, quota hoặc chính sách loại bỏ phù hợp.

## 11. Xử lý lỗi và dữ liệu bất thường

### 11.1. Một inner Publisher lỗi có thể ảnh hưởng cả luồng

Trong mô hình reactive, một inner Publisher phát lỗi có thể làm `flatMap` báo lỗi toàn pipeline và hủy các subscription khác theo hợp đồng mặc định của toán tử. Nếu muốn **mỗi đơn lỗi được ghi nhận riêng**, phải quyết định xử lý tại vị trí phù hợp thay vì bắt toàn luồng thất bại.

Ví dụ giả mã Reactor minh họa **xử lý lỗi bên trong từng inner**:

~~~java
// Giả định orders là Flux<Order>; lookupLines trả Mono<List<Line>>.
Flux<Line> lines = orders.flatMap(order ->
    lookupLines(order)
        .onErrorResume(error -> {
            logFailure(order.id(), error);
            return Mono.just(List.of()); // Không tạo Line cho đơn lỗi.
        })
        .flatMapMany(Flux::fromIterable)
);
~~~

Đoạn mã là **phác thảo tích hợp**: `lookupLines` và `logFailure` đại diện hàm của ứng dụng, không phải API có sẵn. Việc biến lỗi thành danh sách rỗng nghĩa là **có mất đầu ra nghiệp vụ của đơn đó**; chỉ làm vậy nếu được phép. Trong hệ thống thực tế, có thể phát một `Failure(orderId, reason)` sang kênh riêng để không mất dấu sự cố.

Có thể dùng chính sách trì hoãn lỗi của một số toán tử như `flatMapDelayError`, nhưng phải hiểu rằng nó **không sửa được dữ liệu đã sai** và có thể tiếp tục tiêu thụ tài nguyên đến khi các nguồn còn lại hoàn tất.

### 11.2. Kết quả rỗng cần có nghĩa rõ

`flatMap(order -> Flux.empty())` có thể là:

- Đơn không có dòng hàng: trạng thái hợp lệ, không sinh kết quả.
- Đơn bị lọc vì không đáp ứng điều kiện.
- Đơn gặp lỗi nhưng được “nuốt” lỗi và không có kết quả.

Ba trường hợp **khác nhau về nghiệp vụ**, nhưng đều có thể biểu hiện bằng **0 token đầu ra**. Nếu downstream cần thống kê số đơn thất bại, phải có cơ chế biểu diễn rõ trạng thái hoặc đếm/ghi nhận thông tin đúng nơi.

### 11.3. Retry và tác dụng phụ

Nếu mapper gọi dịch vụ bên ngoài hoặc ghi cơ sở dữ liệu, retry có thể thực hiện lại tác dụng phụ. Để tránh xử lý trùng, cần idempotency key, deduplication hoặc giao dịch theo yêu cầu. `flatMap` không tự đảm bảo *exactly-once* chỉ vì kết quả được phát thành một luồng.

Khi hủy subscription, tác vụ I/O bên ngoài không nhất thiết lập tức dừng; cancellation của Publisher và cancellation của hệ thống ngoài phải được kiểm tra theo thư viện/adapter cụ thể.

## 12. Trạng thái, thứ tự và tương quan sau khi mở rộng

### 12.1. Bảo toàn khóa

Ví dụ:

~~~text
Input:
  Order 101: [A, B]
  Order 102: [C]

Output (có thể xen kẽ):
  Line(101,A), Line(102,C), Line(101,B)
~~~

Ngay cả khi các dòng xen kẽ, khóa `orderId` vẫn giúp downstream tính tổng đúng theo đơn hoặc định tuyến về partition tương ứng.

### 12.2. Biết khi nào một đơn đã phát hết kết quả

Đây là điểm khó của **streaming phẳng**: sau khi thấy `Line(101,A)`, downstream **không biết** đơn 101 có còn dòng nào nữa nếu không có thông tin kết thúc nhóm hoặc số lượng dự kiến. Một cách thiết kế:

- Mang theo `lineCount` trong metadata đầu vào và các dòng chi tiết; downstream biết cần đủ bao nhiêu.
- Phát thêm **tín hiệu hoàn tất theo đơn** trên một kênh liên quan (phải thiết kế thứ tự/tương quan).
- Xử lý tổng hợp trên **inner Publisher** của từng đơn trước khi làm phẳng.
- Với dữ liệu vô hạn, dùng window, thời hạn chờ và cơ chế checkpoint/state phù hợp.

Nếu cần một kết quả tổng mỗi đơn và dữ liệu đơn đã chứa danh sách đầy đủ, đôi khi **không cần phẳng hóa ra toàn hệ thống**: tính tổng trong một phép `map` sẽ đơn giản hơn.

### 12.3. Ví dụ tổng hợp ngay bên trong mỗi nhóm

~~~java
// orders: Flux<Order>, mỗi Order có skus chứa toàn bộ dòng hàng.
// Với bài toán chỉ cần số lượng dòng, không phải từng Line:
Flux<String> counts = orders.map(order ->
    "order=" + order.id() + ", count=" + order.skus().size()
);
~~~

Điều này giữ **một đầu ra trên một đầu vào**, dễ xác định lúc hoàn tất hơn. Chỉ dùng `flatMap` khi thật sự cần downstream xử lý **từng phần tử được mở rộng**.

## 13. Khi nào flatMap hữu ích và khi nào nên tránh?

| Tình huống | `flatMap` phù hợp? | Ghi chú |
| --- | --- | --- |
| Tách đơn hàng thành từng dòng SKU | **Có** | Phải giữ `orderId` khi cần tổng hợp/join |
| Tách một câu thành nhiều token | **Có** | Một câu có thể sinh 0..N từ |
| Gọi API cho từng ID và nhận một danh sách kết quả | **Có** | Cần giới hạn concurrency, timeout, xử lý lỗi |
| Lọc đơn không hợp lệ | Có thể, nhưng **`filter` rõ hơn** | Tránh ép mapper tạo luồng rỗng không cần thiết |
| Chuyển giá VND thành USD cho từng dòng | Thường **`map`** | 1 phần tử thành 1 phần tử |
| Tính tổng tiền của một Order đã có đầy đủ item | Thường **`map`/reduce nội bộ** | Không cần làm phẳng rồi ghép lại |
| Cần xử lý chính xác theo thứ tự đầu vào | **`concatMap`** hoặc giải pháp giữ thứ tự | Chấp nhận giới hạn thông lượng/độ trễ |
| Inner Publisher có thể vô hạn | Cân nhắc kỹ | `concatMap` có thể không bao giờ sang inner sau; `flatMap` có thể giữ nhiều inner dài hạn |

Một phép biến đổi tốt có hợp đồng rõ ràng: **số phần tử tối đa, kiểu dữ liệu, khóa, lỗi, thứ tự và khả năng hủy**. Điều này quan trọng hơn việc rút ngắn cú pháp.

## 14. Bài thực hành: tách sự kiện mua hàng thành dòng chi tiết

**Đề bài:** Hệ thống nhận ba sự kiện:

~~~text
Purchase(id=20, quantities=[2, 1])
Purchase(id=21, quantities=[])
Purchase(id=22, quantities=[3])
~~~

Mỗi số lượng trong `quantities` cần trở thành một bản ghi `ItemQuantity(purchaseId, quantity)`. Downstream muốn thống kê **tổng số sản phẩm theo purchaseId**.

**Yêu cầu:**

1. Viết kết quả đầu ra của `flatMap` cho ba sự kiện.
2. Nêu kiểu của hàm mapper và lý do `map` đơn thuần tạo cấu trúc lồng nhau.
3. Viết Java Stream code để làm phẳng dữ liệu.
4. Giả sử mỗi sự kiện mở rộng tối đa 100 bản ghi và nguồn có 1.000 sự kiện/giây. Trong trường hợp xấu nhất, downstream phải sẵn sàng xử lý bao nhiêu bản ghi/giây?
5. Nếu dùng `Flux.flatMap` để gọi API bất đồng bộ và nhận các dòng mua hàng, có được suy ra mọi dòng của Purchase 20 sẽ xuất hiện trước dòng Purchase 22 không? Cần mang theo dữ liệu nào để tổng hợp đúng?

<details>
<summary>Gợi ý lời giải</summary>

Đầu ra mong đợi khi xử lý các collection có thứ tự theo cách tuần tự:

~~~text
ItemQuantity(20, 2)
ItemQuantity(20, 1)
ItemQuantity(22, 3)
~~~

Purchase 21 tạo **không có phần tử**. Mapper tương ứng có kiểu `Purchase -> Stream<ItemQuantity>`, còn `map` tới `List<ItemQuantity>` sẽ tạo một collection lồng nhau.

~~~java
record Purchase(int id, List<Integer> quantities) {}
record ItemQuantity(int purchaseId, int quantity) {}

List<Purchase> purchases = List.of(
    new Purchase(20, List.of(2, 1)),
    new Purchase(21, List.of()),
    new Purchase(22, List.of(3))
);

List<ItemQuantity> result = purchases.stream()
    .flatMap(purchase ->
        purchase.quantities().stream()
            .map(qty -> new ItemQuantity(purchase.id(), qty))
    )
    .toList();
~~~

Đoạn mã là **phần thân minh họa** dùng `java.util.List` trong ngữ cảnh Java 17. Tổng số kết quả tối đa theo giới hạn đã cho là **1.000 × 100 = 100.000 bản ghi/giây**. Đây là **trường hợp xấu nhất**, không phải lưu lượng trung bình.

Với `Flux.flatMap` bất đồng bộ, đầu ra có thể **xen kẽ giữa các Purchase**. Phải giữ `purchaseId` trên mỗi bản ghi và tổng hợp theo khóa. Nếu cần biết **khi nào đủ toàn bộ bản ghi** của từng Purchase, phải thiết kế thêm hợp đồng hoàn tất nhóm, số lượng dự kiến, hoặc tổng hợp ngay bên trong inner Publisher.

</details>

### Tự kiểm tra nhanh

1. **Một phần tử có thể phát ra 0 kết quả qua `flatMap` không?** Có, mapper trả về stream/Publisher rỗng.
2. **`flatMap` có luôn chạy song song?** Không; Java Stream tuần tự và Reactive Streams tùy toán tử, nguồn và scheduler.
3. **Vì sao `flatMap` bất đồng bộ có thể đảo thứ tự kết quả?** Các inner Publisher phát dữ liệu vào những thời điểm khác nhau và có thể xen kẽ.
4. **Muốn thứ tự nguồn với inner bất đồng bộ thì chọn gì?** Xem xét `concatMap` hoặc `flatMapSequential` tùy yêu cầu độ đồng thời và bộ nhớ.
5. **`CompletableFuture.thenCompose` có mở rộng 1 phần tử thành nhiều token không?** Không; nó làm phẳng Future lồng nhau cho một kết quả.
6. **Vì sao khóa tương quan quan trọng?** Khi dữ liệu từ nhiều đầu vào bị xen kẽ, khóa giúp ghép và tổng hợp đúng đối tượng.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **flatMap** | Map từng phần tử sang tập/luồng con rồi làm phẳng kết quả |
| **0..N expansion** | Mỗi đầu vào có thể sinh không hoặc nhiều đầu ra |
| **Inner Publisher** | Publisher được mapper tạo ra từ một phần tử nguồn |
| **Flatten** | Bỏ một cấp lồng nhau và phát các phần tử bên trong |
| **Concurrency** | Số nhánh xử lý có thể hoạt động cùng lúc |
| **Prefetch** | Nhu cầu lấy trước được một số toán tử cấu hình |
| **Backpressure** | Cơ chế phối hợp lượng dữ liệu gửi theo sức tiếp nhận |
| **Correlation key** | Khóa dùng để ghép/tổng hợp đúng đối tượng |
| **Resequencing** | Khôi phục thứ tự theo số thứ tự hoặc hợp đồng nguồn |
| **Head-of-line blocking** | Nhánh chậm khiến kết quả sau phải chờ khi bảo toàn thứ tự |

## 16. Kết luận

`flatMap` là công cụ nền tảng khi **một phần tử đầu vào có thể tạo ra 0, 1 hoặc nhiều phần tử đầu ra**. Trong Java Stream, nó làm phẳng các stream con thành một stream có thứ tự theo hợp đồng của nguồn/toán tử. Trong Project Reactor, `Flux.flatMap` còn cho phép các Publisher con hoạt động bất đồng bộ và **xen kẽ kết quả**, tạo cơ hội tăng thông lượng nhưng đòi hỏi hiểu rõ thứ tự và tài nguyên.

Để dùng `flatMap` đúng trong đồ thị dataflow, hãy xác định **số token có thể phát, khóa tương quan, thứ tự cần giữ, giới hạn đồng thời, backpressure, chính sách lỗi và cách kết thúc nhóm**. Khi những điều này được mô tả rõ, ta có thể mở rộng pipeline từ một phép biến đổi collection đơn giản thành xử lý dữ liệu liên tục, song song hoặc phân tán mà vẫn bảo toàn ngữ nghĩa nghiệp vụ.
