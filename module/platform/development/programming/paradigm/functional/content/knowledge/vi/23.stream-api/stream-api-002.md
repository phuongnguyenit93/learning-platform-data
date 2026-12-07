# Nguồn dữ liệu, phép toán trung gian và phép toán kết thúc

Java Stream API cung cấp một cách mô tả **quy trình xử lý dữ liệu** bằng các phép toán như `filter`, `map`, `flatMap`, `sorted` và `reduce`. Thay vì viết nhiều vòng lặp điều khiển từng bước, ta diễn đạt **dữ liệu đến từ đâu**, **cần biến đổi thế nào**, và **kết quả cuối cùng được lấy ra bằng thao tác nào**.

Điểm dễ nhầm nhất là xem `Stream<T>` như một `List<T>` khác. **Stream không phải nơi lưu trữ phần tử**: nó là một cách tiêu thụ một nguồn dữ liệu theo pipeline, thường xử lý **lười** (*lazy*) và chỉ thực sự thực hiện các phép toán trung gian khi được thúc đẩy bởi một **phép toán kết thúc** (*terminal operation*). Một stream thông thường chỉ dùng cho **một lượt tiêu thụ**.

Bài thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ áp dụng tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và lazy evaluation để hiểu chính xác ba thành phần **nguồn dữ liệu → phép toán trung gian → phép toán kết thúc**, cùng tác dụng phụ, kiểm soát tài nguyên và đánh đổi khi thiết kế hệ thống Java.

> **Môi trường:** Các ví dụ chủ yếu dùng Java 17 trở lên. Những API có mặt từ Java 8 sẽ được phân biệt với `Stream.toList()` (Java 16), `takeWhile`/`dropWhile`/`ofNullable` (Java 9) và các API mới hơn. Mỗi đoạn mã có thể là ví dụ độc lập nếu tên biến hoặc lớp trùng nhau.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân loại một thao tác Stream thành **nguồn**, **trung gian** hoặc **kết thúc**, và giải thích hợp đồng của từng loại.
2. Viết pipeline có kiểu với `map`, `filter`, `flatMap`, `distinct`, `sorted`, `limit` và các terminal operation thông dụng.
3. Giải thích **lazy evaluation**, **short-circuiting**, **stream fusion** theo từng phần tử và vì sao không được dựa vào callback có side effect.
4. Phân biệt Stream với Collection, nhận biết một stream chỉ tiêu thụ một lần và khi nào phải **tạo nguồn stream mới**.
5. Chọn phép toán kết thúc phù hợp: `toList`, `collect`, `reduce`, `count`, `findFirst`, `anyMatch`, `forEach` hoặc primitive streams.
6. Nhận diện sự khác nhau giữa **encounter order**, **thứ tự kết quả**, **thứ tự chạy callback** và các ảnh hưởng của parallel stream.
7. Đóng đúng nguồn I/O, tránh state mutable dùng chung và thiết kế pipeline dễ kiểm thử bằng các hàm thuần.

## 2. Mô hình ba giai đoạn

Một pipeline thông thường có dạng:

\[
\underbrace{\text{source}}_{\text{nguồn}}
\;\longrightarrow\;
\underbrace{\text{intermediate}_1\longrightarrow\cdots
\longrightarrow\text{intermediate}_n}_{\text{mô tả biến đổi}}
\;\longrightarrow\;
\underbrace{\text{terminal}}_{\text{kích hoạt tiêu thụ}}.
\]

~~~java
import java.util.List;

List<String> names = List.of(" An ", "Binh", "  ", "Chi", "An");

List<String> result = names.stream()  // SOURCE
    .map(String::trim)                // INTERMEDIATE
    .filter(s -> !s.isEmpty())        // INTERMEDIATE
    .distinct()                       // INTERMEDIATE
    .sorted()                         // INTERMEDIATE
    .toList();                        // TERMINAL (Java 16+)

System.out.println(result); // [An, Binh, Chi]
~~~

Ba câu hỏi cần phân biệt:

- **Source – Nguồn:** Những phần tử được lấy từ đâu?
- **Intermediate – Trung gian:** Khi một phần tử đi qua pipeline, nó có thể bị lọc, đổi kiểu, tách thành nhiều phần tử hoặc sắp xếp như thế nào?
- **Terminal – Kết thúc:** Kết quả được tính ra, kiểm tra, thu thập hoặc sử dụng bằng cách nào?

~~~mermaid
flowchart LR
    A["List: An, Binh, rỗng, Chi, An"] --> B["stream(): nguồn"]
    B --> C["map(trim)"]
    C --> D["filter(nonEmpty)"]
    D --> E["distinct()"]
    E --> F["sorted()"]
    F --> G["toList(): kết thúc"]
    G --> H["[An, Binh, Chi]"]
~~~

**Không phải** mỗi bước trung gian tạo ra một danh sách trung gian đầy đủ. Với nhiều pipeline tuần tự, Java có thể chuyển từng phần tử qua các bước trước khi lấy phần tử tiếp theo. Tuy nhiên, những thao tác có trạng thái như `sorted` có thể cần tích lũy thông tin trước khi phát kết quả.

## 3. Stream khác Collection ở đâu?

~~~java
List<Integer> numbers = List.of(1, 2, 3);

// Collection: giữ dữ liệu và có thể dùng nhiều lần.
int size1 = numbers.size();
int size2 = numbers.size();

// Stream: pipeline tiêu thụ dữ liệu.
long total = numbers.stream()
    .mapToLong(Integer::longValue)
    .sum();
~~~

| Tiêu chí | `Collection<T>` | `Stream<T>` |
|---|---|---|
| Vai trò chính | Biểu diễn và quản lý nhóm phần tử | Diễn đạt phép tính trên chuỗi phần tử |
| Truy cập nhiều lượt | Thường có thể | Mỗi stream chỉ có một lượt tiêu thụ |
| Có thêm/xóa phần tử? | Phụ thuộc collection | Không có API `add`/`remove` trên Stream |
| Kiểu thực thi | Qua iterator, phương thức collection… | Pipeline trung gian/kết thúc |
| Đánh giá lười | Không phải đặc tính chung của mọi Collection | Trung gian thường lười |
| Dữ liệu vô hạn | Không phải mô hình collection hữu hạn điển hình | Có thể có nguồn tiềm năng vô hạn |
| Cần đóng? | Collection thông thường không | Stream từ I/O có thể cần `close` |

**Stream là cách nhìn/tiêu thụ một nguồn**, không đồng nhất với việc đã sao chép nguồn. Nếu nguồn collection bị sửa không đúng cách trong lúc pipeline đang chạy, kết quả có thể sai hoặc phát sinh `ConcurrentModificationException` tùy nguồn.

### Stream không nhất thiết giữ toàn bộ dữ liệu

~~~java
import java.util.stream.Stream;

Stream<Integer> source = Stream.iterate(1, n -> n + 1);
List<Integer> firstFive = source.limit(5).toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
~~~

Nguồn `Stream.iterate` có thể sinh các phần tử theo nhu cầu. Nếu không giới hạn hoặc không dùng phép toán kết thúc có khả năng dừng sớm, một phép toán cần duyệt hết nguồn có thể **không bao giờ kết thúc**.

## 4. Các nguồn Stream thông dụng

Java hỗ trợ nhiều cách tạo nguồn:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.Stream;

// 1. Từ Collection
Stream<String> fromList = List.of("A", "B").stream();

// 2. Từ các giá trị cụ thể
Stream<String> fromValues = Stream.of("A", "B");

// 3. Từ mảng
Stream<String> fromArray =
    Arrays.stream(new String[]{"A", "B"});

// 4. Stream rỗng
Stream<String> empty = Stream.empty();

// 5. Stream primitive (0,1,2,3,4)
IntStream range = IntStream.range(0, 5);

// 6. Sinh phần tử theo nhu cầu
Stream<String> repeated = Stream.generate(() -> "ping");

// 7. Lặp một phép chuyển trạng thái
Stream<Integer> sequence = Stream.iterate(1, n -> n + 1);
~~~

Các biến stream trên mô tả **những pipeline riêng biệt**. Không cần gọi `close` cho mỗi stream chỉ để «giải phóng list»; trường hợp nguồn có tài nguyên I/O sẽ được xử lý riêng ở mục 18.

### Nguồn từ collection

~~~java
List<String> words = List.of("functional", "java");

long longWords = words.stream()
    .filter(word -> word.length() >= 5)
    .count();

System.out.println(longWords); // 1 ("functional")
~~~

`words.stream()` lấy một stream tuần tự với nguồn là collection. Nếu cần duyệt lại, **gọi `words.stream()` lần nữa**, không tái sử dụng stream cũ.

### Nguồn từ các kiểu primitive

~~~java
import java.util.stream.IntStream;

int sum = IntStream.rangeClosed(1, 5).sum(); // 15
long count = IntStream.range(1, 5).count();  // 4
~~~

`range(1, 5)` có cận trên loại trừ `5`, còn `rangeClosed(1, 5)` bao gồm `5`. `IntStream`, `LongStream` và `DoubleStream` giúp tránh boxing không cần thiết so với nhiều thao tác trên `Stream<Integer>`, `Stream<Long>` hoặc `Stream<Double>`.

### Nguồn từ I/O

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path path = Path.of("names.txt");

try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long nonEmptyLines = lines
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .count();

    System.out.println(nonEmptyLines);
}
~~~

Khác với stream từ `List.of`, nguồn `Files.lines` gắn với tài nguyên tệp. Việc đóng qua `try-with-resources` là **một phần của hợp đồng sử dụng đúng**; một terminal operation **không tự động đóng mọi stream**.

## 5. Phép toán trung gian: mô tả pipeline

Một **intermediate operation** trả về một Stream mới (hoặc dạng stream khác như `IntStream`), cho phép nối thêm các phép tính:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> pipeline = List.of(" a ", "bb", "ccc").stream()
    .map(String::trim)
    .filter(word -> word.length() >= 2);

// Đến đây chưa có terminal operation.
List<String> result = pipeline.toList();

System.out.println(result); // [bb, ccc]
~~~

Theo hợp đồng của Stream API, **đa số intermediate operation là lười**: tạo pipeline chứ không bắt đầu xử lý ngay lập tức. Đây là điểm nối với khái niệm *lazy evaluation* trong lập trình hàm.

### Các trung gian thường dùng

| Phép toán | Ý nghĩa | Ví dụ đầu vào → đầu ra |
|---|---|---|
| `filter(predicate)` | Chỉ giữ phần tử đạt điều kiện | `[1,2,3] → [2]` |
| `map(mapper)` | Chuyển từng phần tử sang giá trị khác | `["a","bb"] → [1,2]` |
| `flatMap(mapper)` | Mỗi phần tử sinh ra một stream con, sau đó làm phẳng | `[[1,2],[3]] → [1,2,3]` |
| `distinct()` | Bỏ phần tử trùng theo `equals` | `[1,1,2] → [1,2]` |
| `sorted()` | Sắp xếp theo thứ tự tự nhiên hoặc `Comparator` | `[3,1,2] → [1,2,3]` |
| `limit(n)` | Lấy tối đa `n` phần tử đầu tiên | `[1,2,3] → [1,2]` với `n=2` |
| `skip(n)` | Bỏ qua `n` phần tử đầu tiên | `[1,2,3] → [3]` với `n=2` |
| `peek(action)` | Thực hiện action khi phần tử đi qua, chủ yếu để gỡ lỗi | Không nên dùng cho nghiệp vụ cốt lõi |
| `takeWhile(predicate)` | Giữ tiền tố liên tiếp đạt điều kiện (Java 9+) | `[1,2,0,3] → [1,2]` với `n>0` trên stream có thứ tự |
| `dropWhile(predicate)` | Bỏ tiền tố liên tiếp đạt điều kiện (Java 9+) | `[1,2,0,3] → [0,3]` với `n>0` trên stream có thứ tự |

`map` và `filter` thông thường không phải thao tác kết thúc. Chúng **không tự ép** toàn bộ nguồn thành danh sách; muốn thu thập kết quả cần terminal operation thích hợp.

## 6. filter: chọn phần tử theo điều kiện

~~~java
import java.util.List;

record Order(String id, long totalInCents, boolean paid) {}

List<Order> orders = List.of(
    new Order("A", 50_000, true),
    new Order("B", 10_000, false),
    new Order("C", 80_000, true)
);

List<Order> largePaidOrders = orders.stream()
    .filter(Order::paid)
    .filter(order -> order.totalInCents() >= 60_000)
    .toList();

System.out.println(largePaidOrders.size()); // 1
System.out.println(largePaidOrders.get(0).id()); // C
~~~

`Predicate<Order>` trong `filter` nhận một order và trả Boolean. Hai phép `filter` liên tiếp thể hiện logic **AND** đối với những phần tử được giữ:

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
\equiv \operatorname{filter}(x\mapsto p(x)\land q(x),xs)
\]

với các predicate **thuần** và cách đánh giá ngắn mạch tương thích.

**Cẩn trọng với side effect:** nếu `p` hoặc `q` ghi log, sửa object hoặc ném lỗi phụ thuộc thời điểm gọi, hai cách viết có thể có đặc điểm quan sát và tối ưu khác nhau. Không xem luật của danh sách thuần là bảo đảm mọi callback tùy ý được chạy một số lần cố định.

## 7. map: chuyển một phần tử thành một phần tử khác

~~~java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");

List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();

System.out.println(lengths); // [2, 4, 3]
~~~

`map` có dạng khái niệm:

\[
\operatorname{map}:(A\to B)\to\operatorname{Stream}(A)
\to\operatorname{Stream}(B).
\]

Nó là một phép biến đổi **một phần tử đầu vào thành một giá trị kết quả**. Với kiểu trả về là một Collection, `map` **không làm phẳng** collection ấy:

~~~java
List<List<Integer>> nested = List.of(
    List.of(1, 2),
    List.of(3, 4)
);

List<Integer> sizes = nested.stream()
    .map(List::size)
    .toList();

System.out.println(sizes); // [2, 2]
~~~

Nếu mapper trả về Stream con và bạn cần nối tất cả phần tử của các stream con thành một luồng, dùng `flatMap`.

## 8. flatMap: mở rộng và làm phẳng

~~~java
import java.util.List;

List<List<String>> groups = List.of(
    List.of("A", "B"),
    List.of("C"),
    List.of()
);

List<String> allMembers = groups.stream()
    .flatMap(List::stream)
    .toList();

System.out.println(allMembers); // [A, B, C]
~~~

Mỗi phần tử `List<String>` được chuyển thành một `Stream<String>`; `flatMap` ghép nội dung các stream con theo ngữ nghĩa của pipeline. Với stream tuần tự có thứ tự, kết quả giữ thứ tự encounter của các nhóm và phần tử con.

### map và flatMap khác nhau

~~~java
List<String> words = List.of("java", "fp");

List<String[]> arrays = words.stream()
    .map(word -> word.split(""))
    .toList();
// List chứa 2 mảng String[].

List<String> letters = words.stream()
    .flatMap(word -> java.util.Arrays.stream(word.split("")))
    .toList();
// [j, a, v, a, f, p]
~~~

Đừng nhầm `flatMap` với «chạy tất cả phép tính song song». Nó mô tả **cấu trúc kết quả** và **cách hợp thành nguồn con**. Stream thực thi tuần tự hay song song là thuộc tính khác.

### Mô hình hóa quan hệ một–nhiều

~~~java
record Team(String name, List<String> members) {}

List<Team> teams = List.of(
    new Team("A", List.of("Lan", "Minh")),
    new Team("B", List.of("Hà"))
);

List<String> members = teams.stream()
    .flatMap(team -> team.members().stream())
    .toList();

System.out.println(members); // [Lan, Minh, Hà]
~~~

Trong thực tế, các danh sách đầu vào nên ổn định trong lúc duyệt. Nếu các thành phần record chứa mutable list đang bị nơi khác sửa, việc dùng Stream không tự bảo đảm kết quả nhất quán.

## 9. Intermediate operations không thực hiện ngay

Hãy đo **thời điểm mapper được gọi**:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(1, 2, 3).stream()
    .map(n -> {
        System.out.println("map " + n);
        return n * 10;
    });

System.out.println("Đã tạo pipeline");
List<Integer> result = pipeline.toList();
System.out.println(result);
~~~

Kết quả minh họa cho pipeline tuần tự thông thường:

~~~text
Đã tạo pipeline
map 1
map 2
map 3
[10, 20, 30]
~~~

`map` được **khai báo** trước, nhưng nội dung mapper chỉ cần thực thi khi terminal operation `toList()` tiêu thụ pipeline. Đó là **laziness**, không phải Java đã tính sẵn rồi giấu kết quả.

### Đánh giá theo từng phần tử, không nhất thiết theo từng giai đoạn

~~~java
List<Integer> output = List.of(1, 2, 3).stream()
    .filter(n -> {
        System.out.println("filter " + n);
        return n >= 2;
    })
    .map(n -> {
        System.out.println("map " + n);
        return n * 10;
    })
    .toList();
~~~

Với pipeline tuần tự đơn giản này, ta thường quan sát:

~~~text
filter 1
filter 2
map 2
filter 3
map 3
~~~

Tức là phần tử `2` có thể đi qua cả `filter` và `map` trước khi Java xử lý `3`. Hãy xem đây là **mô hình xử lý theo nhu cầu** phù hợp để hiểu stream, không phải lời hứa rằng mọi callback có side effect luôn được gọi chính xác theo log này trong mọi pipeline và mọi tối ưu.

## 10. Phép toán kết thúc: lúc pipeline được tiêu thụ

Một **terminal operation** hoàn tất việc tiêu thụ và tạo một kết quả cuối cùng, thực hiện hành động hoặc kiểm tra một điều kiện. Một số terminal operation trả giá trị, một số trả `void`.

| Terminal operation | Kiểu/ý nghĩa kết quả | Trường hợp sử dụng |
|---|---|---|
| `toList()` | `List<T>` không sửa được (Java 16+) | Lấy các phần tử kết quả |
| `collect(collector)` | Kết quả do Collector quyết định | Gom nhóm, tạo Map, tổng hợp |
| `count()` | `long` | Đếm |
| `reduce(...)` | Giá trị tích lũy/`Optional<T>` | Gộp dữ liệu với phép toán kết hợp |
| `findFirst()` | `Optional<T>` | Lấy phần tử đầu theo encounter order |
| `findAny()` | `Optional<T>` | Lấy một phần tử bất kỳ |
| `anyMatch` / `allMatch` / `noneMatch` | `boolean` | Kiểm điều kiện toàn bộ/một phần |
| `min` / `max` | `Optional<T>` | Tìm cực trị |
| `forEach(action)` | `void` | Thực hiện hành động trên phần tử |
| `toArray()` | Mảng | Chuyển kết quả sang array |
| `sum()` / `average()` | Kết quả của primitive stream | Tổng và trung bình số |

`collect` và `reduce` có thể **xử lý hết nguồn**; `findFirst`, `anyMatch`, `limit` phối hợp với terminal operation và các match operation có thể **dừng sớm**. Không suy luận rằng mọi terminal luôn duyệt tất cả phần tử.

### Các ví dụ cùng một nguồn

~~~java
List<Integer> data = List.of(2, 4, 7, 9);

long countEven = data.stream()
    .filter(n -> n % 2 == 0)
    .count(); // 2

boolean hasOdd = data.stream()
    .anyMatch(n -> n % 2 != 0); // true

int firstLarge = data.stream()
    .filter(n -> n > 5)
    .findFirst()
    .orElse(-1); // 7
~~~

Chú ý mỗi phép tính ở trên gọi **`data.stream()` mới**. Không dùng lại một đối tượng Stream sau khi nó đã thực hiện terminal operation.

## 11. Stream chỉ có một lượt sử dụng

Phản ví dụ:

~~~java
import java.util.stream.Stream;

Stream<Integer> numbers = Stream.of(1, 2, 3);
long count = numbers.count(); // 3

// KHÔNG HỢP LỆ để dùng lại cùng Stream:
// long sum = numbers.mapToInt(Integer::intValue).sum();
// Thường ném IllegalStateException.
~~~

Stream API yêu cầu stream được thao tác/tiêu thụ một lần. Một số implementation phát hiện việc dùng lại và ném `IllegalStateException`; đặc tả không bắt buộc mọi cách dùng lại đều được phát hiện trong mọi trường hợp. **Đừng dựa vào việc thiếu exception** để tái sử dụng.

### Cách đúng: tạo Stream mới từ nguồn có thể lặp lại

~~~java
List<Integer> numbers = List.of(1, 2, 3);

long count = numbers.stream().count(); // 3
int sum = numbers.stream().mapToInt(Integer::intValue).sum(); // 6
~~~

Nếu muốn tạo lại một pipeline đã xác định:

~~~java
import java.util.function.Supplier;
import java.util.stream.Stream;

Supplier<Stream<Integer>> positiveNumbers =
    () -> Stream.of(-1, 2, 3, 0, 4).filter(n -> n > 0);

long count = positiveNumbers.get().count(); // 3
int sum = positiveNumbers.get()
    .mapToInt(Integer::intValue)
    .sum(); // 9
~~~

`Supplier<Stream<T>>` trả **stream mới mỗi lần gọi** nếu implementation được viết như ví dụ. Bản thân `Supplier` không bảo đảm nguồn bên dưới có thể phát lại: với socket, iterator một lượt hoặc file đã đóng, cần một hợp đồng **mở lại nguồn** riêng.

## 12. Short-circuit: không phải mọi phần tử đều được xử lý

Với một phép toán có thể kết thúc sớm, Stream có thể không cần chạy mapper/predicate trên toàn bộ nguồn:

~~~java
import java.util.List;

int first = List.of(1, 2, 3, 4, 5).stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * 10)
    .findFirst()
    .orElse(-1);

System.out.println(first); // 20
~~~

Pipeline tuần tự có thứ tự chỉ cần tìm phần tử chẵn đầu tiên (`2`), rồi đổi nó thành `20`. Những phần tử sau không bắt buộc được duyệt.

### anyMatch, allMatch và noneMatch

~~~java
List<Integer> values = List.of(2, 4, 7, 8);

boolean anyOdd = values.stream()
    .anyMatch(n -> n % 2 != 0); // true

boolean allPositive = values.stream()
    .allMatch(n -> n > 0); // true

boolean noneNegative = values.stream()
    .noneMatch(n -> n < 0); // true
~~~

Với nguồn **rỗng**, theo luật lượng từ:

~~~java
import java.util.stream.Stream;

boolean any = Stream.<Integer>empty()
    .anyMatch(n -> n > 0); // false

boolean all = Stream.<Integer>empty()
    .allMatch(n -> n > 0); // true

boolean none = Stream.<Integer>empty()
    .noneMatch(n -> n > 0); // true
~~~

`allMatch` đúng trên tập rỗng vì không có phản ví dụ; `noneMatch` đúng vì không có phần tử nào thỏa. Đây là kết quả toán học nhất quán, không phải bug.

### Nguồn vô hạn cần đường dừng

~~~java
import java.util.stream.Stream;

List<Long> powers = Stream.iterate(1L, n -> n * 2)
    .limit(5)
    .toList();

System.out.println(powers); // [1, 2, 4, 8, 16]
~~~

`limit(5)` là **trung gian short-circuiting**; `toList` là **terminal**. Nếu bỏ `limit`, `toList` cố thu hết một nguồn không kết thúc, có thể chạy mãi hoặc cạn bộ nhớ.

## 13. Stateful intermediate operations: sorted và distinct

Không phải mọi trung gian đều có thể xử lý từng phần tử độc lập mà không giữ trạng thái:

~~~java
List<Integer> numbers = List.of(4, 2, 4, 1, 3);

List<Integer> result = numbers.stream()
    .distinct()
    .sorted()
    .toList();

System.out.println(result); // [1, 2, 3, 4]
~~~

`distinct` cần nhận diện phần tử đã thấy (theo `equals`); `sorted` cần biết thứ tự của các phần tử. Với nguồn hữu hạn không được sắp sẵn, `sorted` thường cần tích lũy dữ liệu trước khi phát kết quả được sắp.

**Hệ quả:**

- `sorted` trên nguồn vô hạn không có điểm kết thúc thường **không thể phát phần tử đầu tiên một cách tổng quát**.
- `distinct` trên nguồn không bị giới hạn có thể phải giữ số lượng lớn phần tử đã gặp.
- `sorted().limit(10)` không nhất thiết có thể dừng ngay sau khi nhìn 10 phần tử, vì cần tìm 10 phần tử nhỏ nhất theo thứ tự.
- `limit(10).sorted()` chọn **10 phần tử đầu theo encounter order** rồi sắp 10 phần tử ấy; đây là **bài toán khác**.

~~~java
List<Integer> data = List.of(9, 7, 5, 3, 1);

List<Integer> a = data.stream()
    .sorted()
    .limit(2)
    .toList(); // [1, 3]

List<Integer> b = data.stream()
    .limit(2)
    .sorted()
    .toList(); // [7, 9]
~~~

**Thứ tự các phép toán có ý nghĩa.** Chỉ hoán đổi những bước khi bạn có chứng cứ rằng luật biến đổi tương ứng giữ nguyên kết quả và các hành vi quan sát quan trọng.

## 14. takeWhile và dropWhile khác filter

`filter` xem **từng phần tử** theo predicate; `takeWhile` và `dropWhile`, trên stream có encounter order, làm việc với **tiền tố liên tiếp**:

~~~java
import java.util.List;

List<Integer> nums = List.of(2, 4, 1, 6, 8);

List<Integer> filtered = nums.stream()
    .filter(n -> n % 2 == 0)
    .toList(); // [2, 4, 6, 8]

List<Integer> prefix = nums.stream()
    .takeWhile(n -> n % 2 == 0)
    .toList(); // [2, 4]

List<Integer> remainder = nums.stream()
    .dropWhile(n -> n % 2 == 0)
    .toList(); // [1, 6, 8]
~~~

`takeWhile` dừng lấy kết quả khi gặp `1` không đạt, dù phần tử sau (`6`, `8`) lại thỏa. `dropWhile` bỏ tiền tố thỏa điều kiện rồi giữ tất cả phần tử còn lại. Trên stream **không có encounter order**, chi tiết lựa chọn tập con có thể linh hoạt hơn theo đặc tả; nếu cần một tiền tố có nghĩa, hãy bảo đảm nguồn **có thứ tự**.

API `takeWhile`/`dropWhile` xuất hiện từ **Java 9**; với Java 8 cần cách tổ chức khác hoặc tự xây logic có trạng thái, thay vì giả định tên phương thức tồn tại.

## 15. Các phép toán kết thúc trả Optional

Một nguồn có thể rỗng, nên các terminal operation như `findFirst`, `findAny`, `min`, `max` và overload `reduce(BinaryOperator)` trả `Optional<T>`:

~~~java
import java.util.List;
import java.util.Optional;

Optional<Integer> firstEven = List.of(1, 3, 5).stream()
    .filter(n -> n % 2 == 0)
    .findFirst();

System.out.println(firstEven.isPresent()); // false

int selected = firstEven.orElse(-1); // -1
~~~

`Optional.empty()` biểu diễn **không có phần tử phù hợp**, thay vì tự chế một giá trị null mang nhiều nghĩa.

### orElse và orElseGet

~~~java
Optional<String> maybeName = Optional.of("An");

String defaultValue = maybeName.orElse("Khách");
String lazyDefault = maybeName.orElseGet(() -> "Khách");
~~~

`orElse` nhận một giá trị đối số đã được đánh giá; `orElseGet` nhận `Supplier` và chỉ gọi khi Optional rỗng. Nếu tạo mặc định tốn công hoặc có I/O, phân biệt **eager** và **lazy fallback** là quan trọng.

### Chú ý phần tử null

`findFirst`/`findAny` không có hợp đồng cho phép trả một phần tử `null` như giá trị Optional hợp lệ. Nếu nguồn có phần tử null và phép tìm chọn đúng phần tử đó, có thể xảy ra `NullPointerException`. Nên chuẩn hóa nguồn hoặc dùng phép `filter(java.util.Objects::nonNull)` khi null có thể xuất hiện và việc bỏ qua null đúng nghĩa nghiệp vụ.

## 16. toList, collect và Collectors

Từ Java 16, `Stream.toList()` trả một **List không sửa được**:

~~~java
import java.util.List;

List<String> words = List.of("a", "bb", "ccc").stream()
    .filter(word -> word.length() > 1)
    .toList();

System.out.println(words); // [bb, ccc]
// words.add("dddd"); // Ném UnsupportedOperationException.
~~~

Với Java 8, có thể dùng `collect(Collectors.toList())`:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> result = List.of("a", "bb", "ccc").stream()
    .filter(word -> word.length() > 1)
    .collect(Collectors.toList());
~~~

**Không nhầm hợp đồng:**

- `Stream.toList()`: trả List **unmodifiable** theo tài liệu Java.
- `Collectors.toList()`: **không bảo đảm** implementation, kiểu cụ thể, khả năng sửa hay thread safety của List kết quả.
- `Collectors.toCollection(ArrayList::new)`: chọn rõ kiểu collection nếu thật sự cần một `ArrayList` có thể sửa.
- `Collectors.toUnmodifiableList()` (Java 10+) tạo List không sửa được và từ chối phần tử null; hành vi null của các API khác có thể khác.

### Grouping

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Item(String category, String name) {}

List<Item> items = List.of(
    new Item("book", "A"),
    new Item("tool", "B"),
    new Item("book", "C")
);

Map<String, List<Item>> groups = items.stream()
    .collect(Collectors.groupingBy(Item::category));

System.out.println(groups.get("book").size()); // 2
~~~

`groupingBy` là terminal operation thông qua `collect`; nó tổ chức phần tử theo khóa. Loại Map và thứ tự duyệt key không được bảo đảm là `HashMap` hay `LinkedHashMap` trừ khi cung cấp map factory thích hợp.

### Chuyển sang Map và khóa trùng

~~~java
import java.util.Map;
import java.util.stream.Collectors;

record User(long id, String name) {}

List<User> users = List.of(
    new User(1, "An"),
    new User(2, "Bình")
);

Map<Long, String> byId = users.stream()
    .collect(Collectors.toMap(User::id, User::name));
~~~

Nếu hai phần tử có cùng key và dùng overload `toMap(keyMapper, valueMapper)`, collector ném `IllegalStateException` do khóa trùng. Khi trùng khóa là tình huống hợp lệ, định nghĩa **merge function** phù hợp:

~~~java
Map<Long, String> firstNameById = users.stream()
    .collect(Collectors.toMap(
        User::id,
        User::name,
        (earlier, later) -> earlier
    ));
~~~

`(earlier, later) -> earlier` là ví dụ chính sách giữ giá trị trước khi va chạm trong quá trình kết hợp. Trong parallel stream hoặc khi thứ tự encounter không được bảo đảm, đừng tự suy rằng giá trị «trước» luôn là bản ghi xuất hiện đầu tiên theo ý định nghiệp vụ; nên quy định rõ yêu cầu thứ tự và phép merge.

## 17. reduce: tổng hợp bằng phép kết hợp

`reduce` dùng một phép toán gộp nhiều phần tử thành một kết quả:

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

`0` là **identity** của phép cộng; `Integer::sum` là phép kết hợp (trên số nguyên Java, bao gồm ngữ nghĩa tràn số modulo của cộng `int`). Trong mô hình tổng quát:

\[
\operatorname{reduce}(e,\oplus,[x_1,\ldots,x_n])
=e\oplus x_1\oplus\cdots\oplus x_n.
\]

Để giảm song song và có thể nhóm phần tử theo nhiều cách mà vẫn có kết quả đúng theo hợp đồng, toán tử gộp cần có **tính kết hợp** (*associativity*) và identity phải phù hợp:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),\quad
e\oplus a=a\oplus e=a.
\]

### Phản ví dụ: phép trừ không kết hợp

~~~java
int result = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
~~~

Không nên dùng phép trừ làm accumulator của `reduce(identity, accumulator)` khi mong muốn kết quả độc lập cách nhóm: `(10 - 3) - 2 = 5` khác `10 - (3 - 2) = 9`. `0` cũng không phải đơn vị hai phía của phép trừ. Với pipeline song song, việc dùng phép toán không kết hợp có thể khiến kết quả không như mong đợi.

### count, sum và primitive streams thường rõ hơn

~~~java
List<Integer> numbers = List.of(1, 2, 3, 4);

int total = numbers.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 10

double average = numbers.stream()
    .mapToInt(Integer::intValue)
    .average()
    .orElse(0.0); // 2.5
~~~

`average()` trả `OptionalDouble` vì stream có thể rỗng. Khi có thao tác số chuyên dụng, dùng `IntStream`/`LongStream`/`DoubleStream` thường dễ đọc và có thể giảm boxing.

## 18. Nguồn I/O: terminal không thay thế close

`Stream` kế thừa `AutoCloseable`, nhưng terminal operation **không tự đóng** stream. Hầu hết nguồn trong bộ nhớ như `List.stream()` không cần đóng, còn nguồn từ tệp có thể nắm giữ handle:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class FileReaderExample {
    static List<String> readNonEmpty(Path path) throws IOException {
        try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
            return lines
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList();
        }
    }
}
~~~

`try-with-resources` tạo một phạm vi rõ ràng:

1. **Acquire:** gọi `Files.lines` mở nguồn cần quản lý.
2. **Use:** terminal `toList` tiêu thụ dữ liệu qua các bước trung gian.
3. **Release:** gọi `close` khi rời khỏi `try`, kể cả nếu xử lý ném lỗi.

### Phản ví dụ: trả một Stream phụ thuộc vào tệp đã đóng

~~~java
// KHÔNG NÊN LÀM:
static Stream<String> brokenLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(s -> !s.isBlank());
    }
}
~~~

Hàm trả một pipeline **chưa được tiêu thụ**, nhưng khối `try` đã đóng nguồn. Người gọi có thể gặp lỗi khi bắt đầu terminal operation. Đây là lỗi **lazy computation thoát khỏi phạm vi sở hữu tài nguyên**.

Giải pháp:

- **Tiêu thụ trong `try`** rồi trả dữ liệu đã materialize khi kích thước phù hợp.
- Hoặc **chuyển quyền sở hữu** một nguồn còn mở cho người gọi, tài liệu hóa trách nhiệm `close` và bảo đảm mọi đường sử dụng đều đóng nguồn.
- Với dữ liệu lớn, thiết kế một API callback/bracket để người gọi tiêu thụ stream **bên trong phạm vi**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;
import java.util.stream.Stream;

static <R> R withLines(
    Path path,
    Function<Stream<String>, R> consume
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return consume.apply(lines);
    }
}
~~~

**Hợp đồng `withLines`:** callback phải hoàn tất mọi thao tác còn cần tệp **trước khi trả về**, và không được trả một stream/iterator lười tiếp tục đọc tệp sau khi đã đóng. Chữ ký generic này không tự ngăn việc callback làm sai; cần kỷ luật API hoặc kiểu sở hữu mạnh hơn.

## 19. Side effect trong pipeline: cần kiểm soát

Các phép toán Stream được thiết kế để hợp thành tốt nhất khi callback là **stateless** và **non-interfering**:

- **Stateless:** kết quả cho một phần tử không phụ thuộc vào trạng thái mutable thay đổi qua các lần gọi.
- **Non-interfering:** callback không làm thay đổi nguồn dữ liệu được pipeline đang duyệt theo cách phá hợp đồng.

Ví dụ nên tránh:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = List.of(1, 2, 3);
List<Integer> output = new ArrayList<>();

source.stream()
    .map(n -> {
        output.add(n * 2); // Tác dụng phụ chia sẻ.
        return n * 2;
    })
    .count();
~~~

Vấn đề không chỉ là phong cách: **Stream API có quyền tối ưu hóa để bỏ qua việc thực thi một số callback** nếu điều đó không ảnh hưởng kết quả terminal theo hợp đồng. Chẳng hạn `count()` trên nguồn có kích thước đã biết có thể suy số phần tử mà không chạy `map`.

### Cách đúng hơn: trả dữ liệu, không mutate ngoài

~~~java
List<Integer> doubled = source.stream()
    .map(n -> n * 2)
    .toList();

System.out.println(doubled); // [2, 4, 6]
~~~

Nếu thật sự cần ghi log hoặc gọi I/O, thực hiện ở **ranh giới tác dụng phụ** sau khi quyết định rõ giá trị, hoặc dùng terminal operation phù hợp theo hợp đồng. Nhưng ngay cả `forEach` cũng cần xem xét thứ tự và concurrency; đừng coi nó là một phép biến đổi thuần.

## 20. peek không nên chứa logic nghiệp vụ quan trọng

`peek` hữu ích để quan sát tạm thời một phần tử được xử lý:

~~~java
List<Integer> output = List.of(1, 2, 3).stream()
    .peek(n -> System.out.println("source=" + n))
    .filter(n -> n > 1)
    .map(n -> n * 10)
    .toList();
~~~

Tuy nhiên, `peek` **là phép toán trung gian**, callback chỉ chạy khi và nếu phần tử cần được xử lý. Trong một số pipeline như:

~~~java
long count = List.of(1, 2, 3).stream()
    .peek(System.out::println)
    .count();
~~~

Java có thể trả ngay `3` mà **không gọi `peek` trên phần tử nào** vì kích thước nguồn đã biết. Vì vậy, không được đưa **ghi dữ liệu, thu tiền, cập nhật cache, phát sự kiện bắt buộc** vào `peek` rồi tin rằng nó chạy đầy đủ.

Một terminal operation như `forEach` diễn đạt chủ ý thực hiện hành động rõ hơn, nhưng điều đó **không cho phép tùy tiện thay đổi source** hoặc bỏ qua các vấn đề về đồng thời và lỗi I/O.

## 21. Encounter order, findFirst và findAny

**Encounter order** là thứ tự phần tử mà nguồn và các phép toán bảo toàn khi áp dụng. Ví dụ `List.stream()` có thứ tự theo vị trí danh sách; một số nguồn như `HashSet.stream()` không cam kết thứ tự encounter.

~~~java
List<Integer> values = List.of(3, 1, 2);

List<Integer> sameOrder = values.stream()
    .map(n -> n * 10)
    .toList(); // [30, 10, 20]

List<Integer> sorted = values.stream()
    .sorted()
    .toList(); // [1, 2, 3]
~~~

`map` không tự ý sắp xếp; `sorted` tạo thứ tự theo comparator/tự nhiên.

### findFirst khác findAny

~~~java
import java.util.Optional;

Optional<Integer> first = values.parallelStream()
    .filter(n -> n > 1)
    .findFirst(); // 3, theo encounter order của List.

Optional<Integer> any = values.parallelStream()
    .filter(n -> n > 1)
    .findAny(); // Có thể là 3 hoặc 2.
~~~

`findAny` cho phép hệ thống chọn phần tử thuận tiện, nhất là trong pipeline song song; đừng dựa vào một kết quả cụ thể nếu bài toán cần **phần tử đầu tiên theo thứ tự**.

### forEach không bảo đảm thứ tự encounter khi song song

~~~java
List.of(1, 2, 3, 4).parallelStream()
    .forEach(System.out::println);
// Thứ tự in không được bảo đảm.

List.of(1, 2, 3, 4).parallelStream()
    .forEachOrdered(System.out::println);
// In theo encounter order: 1, 2, 3, 4.
~~~

`forEachOrdered` giữ thứ tự hành động theo encounter order của stream có thứ tự, nhưng có thể giảm lợi ích song song. Để ưu tiên kết quả bất biến, thường tốt hơn là **collect dữ liệu** rồi thực hiện I/O ở ranh giới có thứ tự rõ.

## 22. Parallel Stream và các điều kiện của callback

~~~java
import java.util.List;

long total = List.of(1, 2, 3, 4, 5).parallelStream()
    .mapToLong(n -> (long) n * n)
    .sum(); // 55
~~~

Đây là trường hợp có phép biến đổi không sửa trạng thái chia sẻ và một phép gộp số phù hợp. Nhưng **parallel không tự làm pipeline nhanh hơn**: chi phí chia công việc, gộp kết quả, dữ liệu nhỏ, thao tác stateful hoặc I/O chậm có thể làm hiệu năng kém hơn.

### Phản ví dụ: mutable accumulator dùng chung

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

List.of(1, 2, 3, 4, 5).parallelStream()
    .forEach(shared::add); // Không an toàn: ArrayList không đồng bộ.
~~~

Khi nhiều luồng cùng gọi `add` trên `ArrayList`, chương trình có thể mất phần tử hoặc phá trạng thái; kích thước nhỏ tình cờ đúng không chứng minh an toàn.

Giải pháp:

~~~java
List<Integer> collected = List.of(1, 2, 3, 4, 5)
    .parallelStream()
    .map(n -> n * 2)
    .toList();
// [2, 4, 6, 8, 10], giữ encounter order của List.
~~~

Các collector chuẩn được dùng đúng hợp đồng có thể điều phối tích lũy song song mà không yêu cầu người dùng tự mutate một danh sách chia sẻ. Tuy vậy, mapper/accumulator/comparator do bạn viết vẫn phải đáp ứng điều kiện **stateless, non-interfering, associative** phù hợp.

### Phân biệt kết quả và thứ tự hành động

Một parallel pipeline có thể **giữ thứ tự kết quả trong `toList()`** nhưng chạy mapper trên nhiều luồng và theo lịch thực thi khác nhau. Đừng suy từ `toList()` có thứ tự rằng những lời gọi `System.out.println` bên trong mapper cũng được sắp theo thứ tự ấy.

## 23. Tối ưu hóa pipeline không có nghĩa thay đổi ngữ nghĩa

Java Stream có quyền tránh làm những công việc không cần thiết để đạt kết quả cuối cùng theo hợp đồng. Ví dụ:

~~~java
long count = List.of(10, 20, 30).stream()
    .map(n -> n * 100)
    .count(); // 3
~~~

Vì `map` không đổi số lượng phần tử, Java có thể suy `count = 3` từ kích thước nguồn. Kết quả đúng theo ngữ nghĩa **đếm**, dù mapper không cần được gọi. Nếu mapper có side effect, kỳ vọng «map chạy 3 lần» không được bảo đảm.

Các khả năng tối ưu hóa thường chịu ảnh hưởng của:

- Nguồn có biết kích thước hay không (ví dụ đặc tính `SIZED` của `Spliterator`).
- Phép toán trung gian có thể đổi số phần tử (`filter`) hay không (`map`).
- Pipeline có stateful operation như `sorted`/`distinct` không.
- Nguồn có encounter order hay không.
- Terminal operation cần toàn bộ kết quả hay chỉ một điều kiện/ngắn mạch.

Điều quan trọng trong thiết kế functional là viết callback **không phụ thuộc vào việc Java gọi chính xác bao nhiêu lần hoặc theo thứ tự nào** nếu API không cam kết điều đó.

## 24. Ví dụ hoàn chỉnh: xử lý dữ liệu đơn hàng

Một ứng dụng nhận các dòng đơn hàng và muốn lấy mã sản phẩm của những đơn đã thanh toán, có tổng tiền dương, sắp theo mức tổng từ cao đến thấp.

~~~java
import java.util.Comparator;
import java.util.List;

record OrderLine(
    String orderId,
    String productId,
    long totalInCents,
    boolean paid
) {}

class OrderPipeline {
    static List<String> topPaidProducts(
        List<OrderLine> lines,
        int maximum
    ) {
        if (maximum < 0) {
            throw new IllegalArgumentException("maximum < 0");
        }

        return lines.stream()  // SOURCE
            .filter(OrderLine::paid) // INTERMEDIATE
            .filter(row -> row.totalInCents() > 0)
            .sorted(Comparator.comparingLong(
                (OrderLine row) -> row.totalInCents()
            ).reversed())
            .map(OrderLine::productId)
            .limit(maximum)
            .toList();         // TERMINAL
    }

    public static void main(String[] args) {
        List<OrderLine> lines = List.of(
            new OrderLine("A", "book", 90_000, true),
            new OrderLine("B", "pen", 12_000, true),
            new OrderLine("C", "bag", 80_000, false),
            new OrderLine("D", "lamp", 60_000, true)
        );

        System.out.println(topPaidProducts(lines, 2));
        // [book, lamp]
    }
}
~~~

Phân tích:

1. **Source:** `lines.stream()` lấy một stream từ dữ liệu đầu vào.
2. **Filter:** bỏ đơn chưa thanh toán và tổng tiền không dương.
3. **Sorted:** sắp các đơn còn lại theo `totalInCents` giảm dần.
4. **Map:** chỉ lấy `productId`.
5. **Limit:** chọn tối đa `maximum` mã sản phẩm.
6. **Terminal:** `toList()` tạo kết quả để dùng bên ngoài pipeline.

Nếu muốn kết quả **duy nhất theo productId**, có thể thêm `distinct()` **sau** `map` và **trước** `limit`. Thứ tự rất quan trọng: `limit(2).distinct()` có thể trả ít hơn hai mã duy nhất khi hai dòng đầu có cùng sản phẩm.

### Hợp đồng thuần của ví dụ

Với `lines` không bị mutate đồng thời và các record `OrderLine` chứa component ổn định, `topPaidProducts` không thực hiện I/O hay sửa tham số. Tuy nhiên, nó **có thể ném lỗi** khi `maximum < 0` hoặc dữ liệu vi phạm kỳ vọng (ví dụ phần tử null). Nếu cần kết quả có kiểu lỗi thay vì exception, tầng ứng dụng có thể dùng `Result`/`Either` hoặc validate trước khi gọi.

## 25. Những lỗi thường gặp

| Sai lầm | Tại sao sai hoặc nguy hiểm | Cách khắc phục |
|---|---|---|
| Xem Stream như List | Không có lưu trữ và không tái sử dụng một Stream tùy ý | Tạo stream mới từ nguồn có thể phát lại |
| Gọi `map` rồi nghĩ đã xử lý dữ liệu | Intermediate thường lười | Thêm terminal operation thích hợp |
| Dùng lại stream sau `count` | Một lượt tiêu thụ | Lấy nguồn stream mới |
| Không đóng `Files.lines` | Có thể giữ handle I/O | Dùng `try-with-resources` |
| Trả stream I/O từ `try` đã đóng | Lazy pipeline dùng nguồn đã hết vòng đời | Tiêu thụ trong scope hoặc chuyển ownership rõ |
| Dùng `peek` để cập nhật database | Callback có thể không được chạy đầy đủ | Đặt hiệu ứng ở biên rõ ràng |
| Dùng mutable `ArrayList` trong parallel `forEach` | Race condition | Dùng collector/toList phù hợp |
| Dùng phép trừ trong `reduce` song song | Không kết hợp, identity sai | Dùng toán tử có luật phù hợp |
| Nhầm `takeWhile` với `filter` | Một bên là tiền tố, một bên xét toàn nguồn | Chọn theo yêu cầu nghiệp vụ |
| Cho rằng `findAny` là phần tử đầu | Không bảo đảm thứ tự đầu tiên | Dùng `findFirst` khi yêu cầu |
| Cho rằng `sorted().limit(n)` và `limit(n).sorted()` giống nhau | Thứ tự pipeline đổi kết quả | Xác định ngữ nghĩa trước khi đổi |
| Cho rằng `Stream.toList()` là ArrayList mutable | Trả List unmodifiable | Dùng collector với map/list factory rõ |
| Tự tin `Collectors.toList()` luôn mutable | API không bảo đảm | Dùng `toCollection(ArrayList::new)` |
| Cho rằng record input luôn bất biến sâu | Có thể chứa list/object mutable | Snapshot và kiểm ownership |
| Cho rằng parallel luôn nhanh hơn | Có chi phí phối hợp và có thể giữ nhiều trạng thái | Benchmark trên dữ liệu thực |

## 26. Kiểm thử pipeline theo giá trị và tính chất

Phần lớn pipeline dễ kiểm thử nếu các mapper/predicate thuần và nguồn ổn định:

~~~java
import java.util.List;

class StreamTests {
    static List<Integer> positiveSquares(List<Integer> values) {
        return values.stream()
            .filter(n -> n > 0)
            .map(n -> n * n)
            .toList();
    }

    public static void main(String[] args) {
        assert positiveSquares(List.of()).isEmpty();
        assert positiveSquares(List.of(-2, 0, 3))
            .equals(List.of(9));
        assert positiveSquares(List.of(1, 2, 3))
            .equals(List.of(1, 4, 9));
    }
}
~~~

Chạy với `java -ea` khi dùng Java assertions. Trong một dự án lớn, nên dùng JUnit và property-based testing để kiểm những **tính chất** không phụ thuộc cách pipeline được tối ưu:

- **Filter:** kết quả không có phần tử vi phạm predicate.
- **Map:** với một mapper thuần, thứ tự của nguồn có encounter order được giữ.
- **Distinct:** không có hai phần tử kết quả bằng nhau theo `equals`.
- **Sorted:** mỗi cặp kề nhau phù hợp comparator.
- **Limit:** `result.size() <= maximum` (với `maximum >= 0`).
- **Reduce:** kết quả đúng trên nguồn rỗng, đơn phần tử và nhóm khác nhau; accumulator có luật phù hợp.
- **Nguồn I/O:** stream được đóng khi thành công, ném lỗi và dừng sớm.
- **Single-use:** thiết kế không dựa vào dùng lại chính đối tượng Stream.

**Không nên kiểm thử rằng `peek` hoặc `map` có side effect đã chạy đúng `n` lần** trừ khi đó thật sự là một phần của hợp đồng phương thức được chọn; nhiều tối ưu của Stream API cho phép bỏ qua những callback không ảnh hưởng kết quả terminal.

## 27. Bài tập vận dụng

**Bài 1 — Phân loại thao tác.** Cho `List.of(1, 2, 3).stream().filter(n -> n > 1).map(n -> n * 2).toList()`. Xác định source, intermediate và terminal; tính kết quả.

**Bài 2 — Laziness.** Một pipeline có `.map(n -> { log(n); return n * 2; })` nhưng chưa có terminal. Có thể khẳng định `log` đã chạy không? Điều gì xảy ra khi thêm `count()`?

**Bài 3 — Dùng lại stream.** Vì sao không nên gọi `count()` rồi `findFirst()` trên cùng `Stream`? Nếu nguồn là `List`, cách sửa đơn giản nhất là gì?

**Bài 4 — map và flatMap.** Từ `List.of(List.of(1, 2), List.of(3))`, viết pipeline thu `List<Integer>` là `[1, 2, 3]`. `map(List::stream)` tạo kiểu kết quả gì?

**Bài 5 — filter và takeWhile.** Với `[2, 4, 1, 6]` và predicate `n % 2 == 0`, tính `filter`, `takeWhile` và `dropWhile`.

**Bài 6 — Thứ tự sorted/limit.** Với `[9, 8, 1, 2]`, so sánh kết quả `sorted().limit(2)` với `limit(2).sorted()`.

**Bài 7 — Optional.** Với danh sách không có số âm, `filter(n -> n < 0).findFirst()` trả gì? Hãy viết cách lấy mặc định `-1` khi không tìm được.

**Bài 8 — toList và collector.** `Stream.toList()` có cho phép `add` không? Nếu cần `ArrayList` mutable, nên dùng collector nào?

**Bài 9 — ToMap với khóa trùng.** Nếu hai `User` có cùng `id`, `Collectors.toMap(User::id, User::name)` xử lý thế nào? Viết merge function giữ tên có độ dài lớn hơn.

**Bài 10 — Reduce.** Phát biểu hai điều kiện quan trọng của identity/accumulator khi muốn reduce song song độc lập cách nhóm. Vì sao phép trừ không phù hợp cho ví dụ tổng số?

**Bài 11 — Nguồn vô hạn.** Viết pipeline lấy 5 số lẻ đầu tiên từ `Stream.iterate(1, n -> n + 1)`. Nếu bỏ `limit` mà dùng `toList()` sẽ có nguy cơ gì?

**Bài 12 — I/O và lazy stream.** Giải thích vì sao không nên trả `Files.lines(path).filter(...)` từ một `try-with-resources` đã kết thúc. Đề xuất cách trả dữ liệu an toàn.

**Bài 13 — Parallel side effect.** Nêu rủi ro của `parallelStream().forEach(list::add)` khi `list` là `ArrayList` chia sẻ. Viết lại theo `map` và `toList`.

**Bài 14 — Encounter order.** Khi dùng `findFirst` và `findAny` trên một parallel stream từ `List.of(1, 2, 3)`, có thể cam kết gì? `forEachOrdered` khác `forEach` ở điểm nào?

**Bài 15 — Pipeline nghiệp vụ.** Từ các `OrderLine` của mục 24, thêm điều kiện `productId` duy nhất vào kết quả và vẫn giới hạn số mã sản phẩm. Đặt `distinct` ở đâu?

### Gợi ý đáp án

1. `stream()` là source, `filter` và `map` là intermediate, `toList` là terminal; kết quả `[4, 6]`.
2. Khi chưa có terminal, mapper thông thường chưa chạy. Ngay cả với `count()`, Java có thể tối ưu để không gọi mapper nếu biết kích thước nguồn; không dựa vào log để chứng minh xử lý.
3. Stream chỉ có một lượt tiêu thụ. Tạo `list.stream().count()` và `list.stream().findFirst()` riêng.
4. Dùng `flatMap(List::stream).toList()`. `map(List::stream)` tạo `Stream<Stream<Integer>>` trước terminal; nếu thu bằng `toList` sẽ là danh sách các stream con.
5. `filter`: `[2, 4, 6]`; `takeWhile`: `[2, 4]`; `dropWhile`: `[1, 6]`.
6. `sorted().limit(2)` cho `[1, 2]`; `limit(2).sorted()` cho `[8, 9]`.
7. `Optional.empty()`; dùng `findFirst().orElse(-1)`.
8. `Stream.toList()` không sửa được. Dùng `collect(Collectors.toCollection(ArrayList::new))` khi cần `ArrayList`.
9. Overload hai tham số ném `IllegalStateException` khi khóa trùng. Ví dụ `(a, b) -> a.length() >= b.length() ? a : b` làm merge function; cần xác định tie-breaker nếu nghiệp vụ quan trọng.
10. Accumulator cần **kết hợp** và identity là đơn vị phù hợp. Phép trừ không kết hợp và `0` không là đơn vị hai phía, nên phụ thuộc cách nhóm.
11. `Stream.iterate(1, n -> n + 1).filter(n -> n % 2 != 0).limit(5).toList()` → `[1, 3, 5, 7, 9]`. Nếu bỏ `limit`, terminal thu toàn nguồn có thể không kết thúc hoặc cạn tài nguyên.
12. Stream phụ thuộc tệp cần handle còn mở; nhưng tài nguyên đã được đóng khi thoát `try`. Thu kết quả trong `try` rồi trả `List`, hoặc giữ scope bằng hàm callback để tiêu thụ trong phạm vi được mở.
13. `ArrayList` không thread-safe cho mutation đồng thời; dùng `source.parallelStream().map(f).toList()` với `f` thuần.
14. `findFirst` giữ phần tử đầu theo encounter order (nếu còn phần tử sau filter); `findAny` có thể chọn bất kỳ phần tử phù hợp. `forEachOrdered` bảo toàn thứ tự hành động theo encounter order, `forEach` không bảo đảm thứ tự với stream song song.
15. `.map(OrderLine::productId).distinct().limit(maximum).toList()`; cần `distinct` trước `limit` nếu muốn số lượng mã **duy nhất** lên tới giới hạn.

## 28. Checklist thiết kế pipeline Stream

1. **Source:** Nguồn có thể phát lại hay chỉ đọc một lần? Có cần mở/đóng tài nguyên?
2. **Kiểu:** Nên dùng `Stream<T>` hay `IntStream`/`LongStream`/`DoubleStream`?
3. **Pipeline:** `filter`, `map`, `flatMap` có đúng kiểu và đúng ý nghĩa dữ liệu không?
4. **Thứ tự:** Việc đổi thứ tự `sorted`, `distinct`, `limit`, `filter` có làm đổi kết quả không?
5. **Lazy:** Có giả định trung gian tự chạy dù không có terminal không?
6. **Terminal:** Có chọn đúng hành động cuối (`toList`, `collect`, `reduce`, `findFirst`, `anyMatch`…) không?
7. **Single-use:** Có tình cờ dùng lại cùng Stream sau một terminal operation không?
8. **Short-circuit:** Có thể dừng sớm đúng yêu cầu hay cần duyệt toàn bộ nguồn?
9. **Infinite source:** Pipeline có một đường kết thúc hữu hạn trước khi thu thập kết quả không?
10. **Optional:** Không tìm thấy phần tử có được xử lý như `Optional.empty` đúng nghĩa không?
11. **Side effects:** Callback có stateless và non-interfering không? Có đang phụ thuộc log trong `peek`/`map` không?
12. **Parallel:** Tính kết hợp, dữ liệu chia sẻ và encounter order có được tôn trọng không?
13. **Collection cuối:** Cần unmodifiable list, mutable list, Map có merge policy hay kiểu kết quả khác?
14. **Resource:** `Files.lines`/stream từ I/O đã được đóng kể cả khi lỗi/dừng sớm chưa?
15. **Kiểm thử:** Đã bao phủ nguồn rỗng, trùng phần tử, null nếu có, thứ tự, giới hạn và trường hợp dữ liệu lớn chưa?

**Tổng kết:** Hãy đọc một Java Stream pipeline theo ba lớp **nguồn dữ liệu → phép toán trung gian → phép toán kết thúc**. Nguồn xác định phần tử và trách nhiệm tài nguyên; trung gian mô tả biến đổi thường **lười**, hợp thành từ những hàm nhỏ; terminal mới **tiêu thụ** pipeline để tạo kết quả hay thực hiện hành động. Hiểu rõ single-use, short-circuit, thứ tự xử lý, tối ưu hóa và tác dụng phụ giúp ta dùng Stream API như một công cụ lập trình hàm đáng tin cậy, thay vì chỉ là cú pháp thay vòng lặp.
