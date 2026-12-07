# Giới hạn của peek và tác dụng phụ dùng để chẩn đoán

Trong Java Stream API, một đoạn code như `orders.stream().filter(...).map(...).toList()` thường dễ đọc vì biểu diễn **dữ liệu đi qua các phép biến đổi** thay vì liệt kê từng thao tác cập nhật. Tuy nhiên, khi kết quả sai, lập trình viên có thể muốn xem giá trị trung gian: bản ghi nào bị loại, hàm `map` trả gì và một thao tác được gọi bao nhiêu lần.

`Stream.peek` thường xuất hiện trong tình huống này:

```java
List<String> normalized = names.stream()
    .peek(name -> System.out.println("input = " + name))
    .map(String::strip)
    .peek(name -> System.out.println("cleaned = " + name))
    .filter(name -> !name.isEmpty())
    .toList();
```

Ý tưởng “nhìn vào pipeline mà không đổi giá trị” rất tiện, nhưng dễ dẫn tới ngộ nhận nguy hiểm: **`peek` không phải một lời hứa rằng callback sẽ chạy đúng một lần cho mọi phần tử**. Stream **lười**, có thể **kết thúc sớm**, có các **tối ưu bỏ qua giai đoạn** khi không ảnh hưởng kết quả terminal, và có thể **xử lý song song**. Nếu callback `peek` ghi audit, cập nhật số dư, gửi message, ghi database hoặc giữ bộ đếm nghiệp vụ, hiệu ứng quan trọng có thể bị bỏ qua hoặc xảy ra theo thứ tự không được đảm bảo.

Bài học này thuộc chương **Gỡ lỗi và khả năng đọc** trong module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là biết dùng `peek` như **công cụ hỗ trợ quan sát trong lúc chẩn đoán**, biết **giới hạn của nó**, và tách các **tác dụng phụ bắt buộc** khỏi những phép biến đổi dữ liệu mà ta muốn giữ thuần khiết, rõ ràng, dễ kiểm thử. Ví dụ sử dụng **Java 17**. Các đoạn có `main` và khai báo đầy đủ có thể chạy độc lập; những snippet ngắn minh họa chữ ký/ý tưởng cần đặt vào ngữ cảnh tương ứng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `peek` là **intermediate operation** nhận `Consumer` và trả Stream, không phải một terminal operation.
2. Phân biệt **xây dựng pipeline** với **tiêu thụ phần tử**; hiểu vì sao không có terminal thì các callback thường chưa chạy.
3. Chỉ ra những trường hợp `peek` có thể **không chạy**, chạy **ít hơn số phần tử nguồn**, hoặc không có thứ tự ổn định.
4. Giải thích tại sao `count()` có thể lấy kích thước trực tiếp từ nguồn có kích thước biết trước mà không gọi `peek`.
5. Phân tích `limit`, `findFirst`, `findAny`, `anyMatch` và `takeWhile` dưới góc nhìn **short-circuit**.
6. Đánh giá tác dụng phụ trong `peek` với **parallel stream**, shared mutable state, thread safety, log interleaving và giới hạn của `forEachOrdered`.
7. Phân biệt log chẩn đoán **best-effort** với **audit, metric, event hoặc side effect bắt buộc**.
8. Thay `peek` bằng các ranh giới thích hợp: **terminal `forEach`**, phép gộp bằng Collector, ảnh chụp giá trị trung gian, hoặc instrumentation ở tầng I/O.
9. Viết các phép biến đổi **pure**, sử dụng dữ liệu bất biến và giữ tác dụng phụ tại một **imperative shell** có hợp đồng rõ.
10. Kiểm thử pipeline không dựa vào số lần gọi `peek`, đồng thời vẫn kiểm tra giá trị, lỗi, thứ tự và số lần thực hiện nghiệp vụ khi cần.
11. Sử dụng log có cấu trúc, correlation ID và điều khiển mức log mà không để dữ liệu nhạy cảm lọt vào output.
12. Chẩn đoán vấn đề hiệu năng do `println`/logging bên trong pipeline và tránh thay đổi hiện tượng cần đo.

## 1. `peek` thực chất là gì?

Chữ ký chính của Stream đối tượng:

```java
Stream<T> peek(Consumer<? super T> action);
```

Trong đó:

- `Stream<T>` biểu diễn một pipeline dữ liệu có thể được tiêu thụ.
- `Consumer<? super T>` nhận một phần tử kiểu `T` và có kiểu trả về `void`.
- `peek` **trả lại một Stream** để tiếp tục hợp thành, không trả `List`, `Optional`, số đếm hay kết quả cuối.
- Về **giá trị** đi qua pipeline, `peek` không chủ động thay thế phần tử bằng một phần tử mới.
- Callback được gọi **khi và nếu** pipeline thật sự cần phần tử tại giai đoạn ấy, theo cách thực thi mà Stream được phép lựa chọn.

Java còn có `IntStream.peek(IntConsumer)`, `LongStream.peek(LongConsumer)` và `DoubleStream.peek(DoubleConsumer)`; nguyên tắc lười, giới hạn đánh giá và side effect vẫn cần được hiểu tương tự.

### 1.1. Phân biệt `map`, `filter` và `peek`

| Phép toán | Callback | Tác động vào kết quả | Công dụng chính |
| --- | --- | --- | --- |
| `map(Function<T,R>)` | `T → R` | Biến đổi phần tử thành kiểu/giá trị mới | Chuyển đổi dữ liệu |
| `filter(Predicate<T>)` | `T → boolean` | Chỉ giữ phần tử thỏa điều kiện | Chọn phần tử |
| `peek(Consumer<T>)` | `T → void` | Không chủ đích đổi phần tử trong luồng | Quan sát để chẩn đoán |
| `forEach(Consumer<T>)` | `T → void` | **Terminal**; tiêu thụ luồng | Thực hiện hành động trên phần tử |
| `collect(Collector)` | Collector có các hàm tích lũy | **Terminal**; tạo kết quả gộp | Thu danh sách, Map, thống kê |

Về mặt cú pháp, Java cho phép lambda bên trong `peek` sửa đối tượng:

```java
// Phản mẫu: sửa phần tử ngay trong phép toán quan sát.
// orders.stream()
//     .peek(order -> order.setStatus("SENT"))
//     .toList();
```

Nhưng như vậy `peek` không còn chỉ “nhìn”. Nó **làm thay đổi dữ liệu bên ngoài**, khiến hành vi của pipeline phụ thuộc vào việc runtime có thực sự duyệt giai đoạn ấy hay không. Nếu cần thay đổi trạng thái đơn hàng, hãy tổ chức một **bước nghiệp vụ tường minh** có lỗi, transaction và số lần thực hiện được kiểm soát.

### 1.2. `peek` được thiết kế chủ yếu để hỗ trợ debug

```java
import java.util.List;

class PeekSimple {
    public static void main(String[] args) {
        List<Integer> result = List.of(1, 2, 3, 4).stream()
            .filter(x -> x % 2 == 0)
            .peek(x -> System.out.println("selected: " + x))
            .map(x -> x * 10)
            .toList();

        System.out.println(result); // [20, 40]
    }
}
```

Khi thực thi theo pipeline tuần tự thông thường, thông điệp chẩn đoán có thể cho biết giá trị sau `filter`. Tuy nhiên, **kết quả nghiệp vụ là danh sách `[20,40]`**, không phải số lượng dòng log. Người gọi hợp lệ cần dựa vào output và hợp đồng terminal operation, không dựa vào số lần `peek` in ra.

## 2. Stream là mô tả tính toán lười, không phải danh sách đã xử lý sẵn

Một pipeline Stream thường có ba phần:

```text
             Source
       List / Array / I/O
                 |
                 v
     Intermediate operations
      filter -> map -> peek
                 |
                 v
      Terminal operation
      toList / count / reduce
                 |
                 v
       Kết quả được tạo
```

Các intermediate operations như `map`, `filter`, `sorted`, `peek` và `limit` thường chỉ **xây mô tả pipeline**, không bắt buộc thực hiện phép biến đổi ngay lúc phương thức được gọi.

### 2.1. Không có terminal: không nên chờ callback chạy

```java
import java.util.List;
import java.util.stream.Stream;

class NoTerminal {
    public static void main(String[] args) {
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
            .peek(x -> System.out.println("peek: " + x))
            .map(x -> x * 2);

        System.out.println("pipeline constructed");
        // Chưa có terminal operation: không dựa vào peek/map
        // để thực hiện bất cứ hành động nghiệp vụ nào.

        System.out.println(pipeline.toList()); // [2, 4, 6]
    }
}
```

Không nên diễn giải code như “peek sẽ chạy trước, map sẽ chạy sau, cuối cùng đến toList” ngay ở lúc xây pipeline. Chính **terminal operation** là nơi khởi động việc tiêu thụ theo kế hoạch thực thi.

### 2.2. Một Stream không phải bộ chứa có thể duyệt lại tùy ý

```java
import java.util.List;
import java.util.stream.Stream;

class StreamSingleUse {
    public static void main(String[] args) {
        Stream<Integer> stream = List.of(1, 2, 3).stream();
        System.out.println(stream.count()); // 3

        // Không được dùng lại cùng stream sau terminal:
        // stream.toList(); // IllegalStateException khi sử dụng.
    }
}
```

Nếu cần debug nhiều lần, tạo **pipeline mới từ nguồn có thể tái duyệt**, hoặc materialize snapshot dữ liệu trung gian khi điều đó là cần thiết và phù hợp ngân sách bộ nhớ. Với nguồn I/O một lần (cursor/file/network), không được giả định có thể đọc lại mà không gây hiệu ứng hoặc tốn chi phí.

### 2.3. Lazy cũng làm vị trí lỗi khác với vị trí xây pipeline

```java
import java.util.List;
import java.util.stream.Stream;

class LazyError {
    public static void main(String[] args) {
        Stream<Integer> numbers = List.of("10", "bad").stream()
            .map(Integer::parseInt);

        // Dòng tạo numbers không cần parse ngay.
        // Lỗi NumberFormatException xuất hiện khi terminal
        // thực sự duyệt đến "bad":
        try {
            System.out.println(numbers.toList());
        } catch (NumberFormatException error) {
            System.out.println("Invalid input detected");
        }
    }
}
```

Điều này ảnh hưởng debugging: đặt breakpoint ở nơi **khai báo `map`** không nhất thiết là nơi callback được gọi; phải quan sát lúc terminal bắt đầu tiêu thụ và khi phần tử đi qua giai đoạn.

## 3. Terminal operation cần thiết nhưng không bảo đảm mọi `peek` được gọi

Một hiểu lầm thường gặp:

> “Tôi đã gọi `count()` rồi, vậy `peek` chắc chắn sẽ chạy một lần cho mỗi phần tử.”

Không đúng. Stream API cho phép **bỏ qua các giai đoạn hoặc lần gọi callback** nếu runtime có thể chứng minh việc bỏ qua không ảnh hưởng tới **kết quả terminal operation**. `peek` có side effect sẽ không được ưu tiên bảo toàn nếu side effect ấy không phải là một phần kết quả được cam kết.

### 3.1. `count()` trên nguồn biết trước kích thước

```java
import java.util.List;

class CountMaySkipPeek {
    public static void main(String[] args) {
        long count = List.of("A", "B", "C").stream()
            .peek(value -> System.out.println("observed: " + value))
            .count();

        System.out.println("count = " + count); // 3
        // Các dòng observed: ... có thể KHÔNG xuất hiện.
    }
}
```

Với nguồn `List` có **số phần tử biết trước**, pipeline `peek` không làm thay đổi số phần tử, nên `count()` có thể suy ra kết quả từ kích thước mà **không duyệt từng phần tử**. Đây không phải lỗi của JVM: nó là một tối ưu hợp lệ của Stream.

Quan trọng: **không khẳng định một phiên bản JVM nhất định luôn bỏ hoặc luôn gọi `peek`**. Hợp đồng cho phép bỏ qua callback khi việc ấy không làm thay đổi kết quả.

### 3.2. `map` cũng không phải nơi đặt hiệu ứng bắt buộc

```java
import java.util.List;

class CountMaySkipMap {
    public static void main(String[] args) {
        long size = List.of("A", "B", "C").stream()
            .map(value -> {
                System.out.println("mapping: " + value);
                return value.toLowerCase();
            })
            .count();

        System.out.println(size); // 3
        // Mapping có thể không cần thực hiện để biết số lượng.
    }
}
```

Đặt email hoặc lệnh ghi database vào `map` thay cho `peek` **không giải quyết vấn đề**. Nếu terminal chỉ cần số lượng, mapping có thể không cần thực hiện; side effect vẫn có nguy cơ bị bỏ.

### 3.3. Khi kích thước không còn suy trực tiếp được

```java
import java.util.List;

class FilterCount {
    public static void main(String[] args) {
        long count = List.of("A", "BB", "CCC").stream()
            .filter(value -> value.length() >= 2)
            .count();

        System.out.println(count); // 2
    }
}
```

Ở trường hợp này, để biết có bao nhiêu phần tử qua `filter`, runtime thông thường cần **đánh giá điều kiện lọc trên dữ liệu**. Tuy nhiên, điều đó vẫn **không tạo lời hứa chung** về việc một `peek` tùy ý đặt trước/sau `filter` được gọi cho mọi phần tử; Stream có các quyền tối ưu và short-circuit tùy terminal/source.

**Quy tắc:** nếu cần **kết quả đếm thực sự là dữ liệu nghiệp vụ**, dùng `count()` hoặc Collector để tạo số đếm; đừng dùng `AtomicInteger` trong `peek` rồi đọc nó như số liệu đáng tin.

## 4. Short-circuit: pipeline có thể dừng trước khi nhìn thấy cả nguồn

Một số terminal operations chỉ cần **một phần dữ liệu** để trả lời:

- `findFirst`: lấy phần tử đầu theo encounter order nếu có.
- `findAny`: lấy một phần tử bất kỳ phù hợp.
- `anyMatch`: chỉ cần một phần tử thỏa predicate.
- `allMatch`: chỉ cần một phần tử làm điều kiện sai.
- `noneMatch`: chỉ cần một phần tử làm điều kiện đúng.

Các intermediate operations như `limit`, `takeWhile` (trên nguồn có encounter order) cũng có thể **giảm số phần tử cần tiêu thụ**.

### 4.1. Ví dụ `anyMatch`

```java
import java.util.List;

class ShortCircuitMatch {
    public static void main(String[] args) {
        boolean found = List.of(1, 2, 3, 4, 5).stream()
            .peek(value -> System.out.println("seen = " + value))
            .anyMatch(value -> value >= 3);

        System.out.println(found); // true
        // Không cần xét 4 và 5 để xác định true.
    }
}
```

Với luồng tuần tự này, terminal có đủ thông tin khi gặp `3`; không có lý do nghiệp vụ để tiếp tục duyệt toàn bộ nguồn. Đừng dùng số dòng `seen` như bằng chứng tất cả bản ghi đã được xử lý.

### 4.2. Ví dụ `findFirst` chỉ cần phần tử phù hợp đầu tiên

```java
import java.util.List;
import java.util.Optional;

class FindFirstExample {
    public static void main(String[] args) {
        Optional<String> first = List.of("A", "BB", "CCC").stream()
            .filter(s -> s.length() > 1)
            .peek(s -> System.out.println("candidate: " + s))
            .findFirst();

        System.out.println(first.orElse("none")); // BB
        // Không cần terminal tìm thấy đầu tiên phải xét cả CCC.
    }
}
```

Với parallel stream, pipeline có thể bắt đầu xử lý thêm phần tử trong lúc xác định kết quả, nên **không dựa vào số lần callback** để suy ra số phần tử “đã xét” theo ngữ nghĩa nghiệp vụ.

### 4.3. `limit` không phải “chạy các giai đoạn trước trên toàn bộ danh sách”

```java
import java.util.List;

List<Integer> result = List.of(1, 2, 3, 4, 5).stream()
    .map(x -> x * 2)
    .limit(2)
    .toList();

System.out.println(result); // [2, 4]
```

Không cần map toàn bộ 5 phần tử để tạo 2 phần tử đầu. Một `peek` ở giữa có thể chỉ quan sát những phần tử runtime thực sự cần. Nếu thay terminal `toList` bằng `count` trên nguồn có kích thước xác định, runtime còn có thể suy luận số lượng mà **không chạy các bước biến đổi**.

### 4.4. `takeWhile` và `dropWhile` thay đổi phạm vi quan sát

```java
import java.util.List;

List<Integer> prefix = List.of(1, 2, 3, 0, 4, 5)
    .stream()
    .takeWhile(x -> x > 0)
    .toList();

System.out.println(prefix); // [1, 2, 3]
```

Với nguồn có encounter order, `takeWhile` lấy phần đầu liên tiếp thỏa điều kiện. Nếu `peek` được đặt trước hoặc sau nó, phạm vi quan sát có thể khác nhau. Debug phải **nói rõ đang quan sát sau giai đoạn nào**, không chỉ viết “đã log danh sách”.

## 5. `peek` trước và sau `filter` có ý nghĩa chẩn đoán khác nhau

```text
Nguồn             [A, "", B, ""]
   |
   +-- peek BEFORE filter  --> nhìn những phần tử được tiêu thụ ở phía trước
   |
   v
filter(nonBlank)
   |
   +-- peek AFTER filter   --> nhìn những phần tử còn lại được tiêu thụ
   |
   v
toList()            [A, B]
```

Nếu mục tiêu chỉ là **tìm giá trị đầu vào nào bị lọc**, một `peek` sau `filter` không cho biết phần tử bị loại; nó chỉ thấy phần tử đi qua. Nhưng đặt một `peek` trước `filter` cũng không biến nó thành audit đầy đủ được bảo đảm khi terminal có thể kết thúc sớm hoặc bỏ traversal.

### 5.1. Quan sát hai phía để hiểu pipeline

```java
import java.util.List;

class BeforeAfterFilter {
    public static void main(String[] args) {
        List<String> result = List.of("An", "", "Bình", " ")
            .stream()
            .peek(x -> System.out.println("raw: [" + x + "]"))
            .map(String::strip)
            .filter(x -> !x.isEmpty())
            .peek(x -> System.out.println("kept: [" + x + "]"))
            .toList();

        System.out.println(result); // [An, Bình]
    }
}
```

Trong môi trường debug tuần tự, những dòng log này có thể rất hữu ích để xác định vị trí dữ liệu bị loại. Nhưng logic cần kiểm thử bằng **`result`**, không bằng việc giả định có đúng bốn dòng “raw” và hai dòng “kept” ở mọi cách tối ưu hợp lệ.

### 5.2. Nếu cần thống kê số phần tử bị loại, hãy tạo dữ liệu thống kê

Thay vì:

```java
// Không dùng counters bên trong peek làm số liệu bắt buộc:
// AtomicInteger dropped = new AtomicInteger();
// source.stream()
//     .peek(x -> { if (!valid(x)) dropped.incrementAndGet(); })
//     .filter(this::valid)
//     .toList();
```

hãy thiết kế **kết quả gộp** chứa `kept` và `dropped` với vòng lặp/Collector được kiểm soát. Ví dụ cụ thể sẽ xuất hiện ở mục 15 và 16.

## 6. Thứ tự của `peek` không đồng nghĩa thứ tự của output

Một pipeline có thể giữ encounter order trong **kết quả**, nhưng callback chẩn đoán không có cùng bảo đảm về **thời điểm, thứ tự hoặc thread thực hiện**, nhất là khi có xử lý song song.

### 6.1. `sorted` thay đổi vị trí quan sát

```java
import java.util.List;

class SortObservation {
    public static void main(String[] args) {
        List<Integer> sorted = List.of(4, 1, 3, 2).stream()
            .peek(x -> System.out.println("before sort: " + x))
            .sorted()
            .peek(x -> System.out.println("after sort: " + x))
            .toList();

        System.out.println(sorted); // [1, 2, 3, 4]
    }
}
```

Về mặt ý nghĩa dữ liệu, `peek` đầu quan sát các phần tử trước khi `sorted` tạo thứ tự mới, còn `peek` sau nằm trên dòng phần tử đã qua sắp xếp. Nếu muốn kiểm tra **tập giá trị đầu vào và kết quả cuối**, snapshot rõ ràng có thể dễ đọc hơn việc suy từ log xen kẽ:

```java
List<Integer> input = List.of(4, 1, 3, 2);
List<Integer> result = input.stream().sorted().toList();

System.out.println("input:  " + input);
System.out.println("sorted: " + result);
```

Hai danh sách được giữ rõ ở biên nên người đọc biết chắc **đang đối chiếu dữ liệu nào**. Đổi lại, việc materialize snapshot trung gian có thể tăng memory; chỉ nên thêm khi cần chẩn đoán hoặc phục vụ yêu cầu nghiệp vụ.

### 6.2. `forEachOrdered` bảo đảm hành động terminal theo encounter order

```java
import java.util.List;

class OrderedTerminal {
    public static void main(String[] args) {
        List.of(1, 2, 3, 4)
            .parallelStream()
            .map(x -> x * 10)
            .forEachOrdered(System.out::println);
        // 10, 20, 30, 40 theo encounter order.
    }
}
```

`forEachOrdered` là **terminal operation** có hợp đồng về thứ tự hành động nếu Stream có encounter order. Trong parallel stream, các hành động được tổ chức bảo đảm thứ tự encounter, nhưng **không nhất thiết cùng chạy trên một thread cố định**.

Quan trọng: `forEachOrdered` ở cuối **không biến tất cả callback `peek` phía trước thành các lần log có thứ tự được bảo đảm**. Nếu cần một chuỗi sự kiện nghiệp vụ đúng thứ tự, hãy đặt hành động tại **bước có hợp đồng đúng thứ tự** và xét cả cơ chế retry/lỗi.

### 6.3. `unordered()` thay đổi quyền tối ưu theo thứ tự

```java
import java.util.List;

List<Integer> result = List.of(3, 1, 2)
    .parallelStream()
    .unordered()
    .map(x -> x * 2)
    .toList();
```

`unordered()` cho phép pipeline bỏ ràng buộc encounter order của nguồn khi phù hợp. Nếu downstream không có yêu cầu thứ tự, việc này có thể cải thiện một số thao tác song song; nhưng nếu domain cần thứ tự kết quả, **không thể thêm `unordered()` chỉ vì muốn nhanh hơn**. Một debugger thấy các giá trị được in ở thứ tự khác không phải bằng chứng tự thân rằng thuật toán sai — phải xem **hợp đồng thứ tự của nguồn và terminal**.

## 7. Parallel Stream làm `peek` khó dùng để suy ra trình tự

`parallelStream()` hoặc `stream().parallel()` cho phép xử lý các phần tử bằng nhiều worker, tùy nguồn, kích thước, terminal, tài nguyên và chính sách thực thi. Nó **không có nghĩa mỗi phần tử có một thread riêng**.

```java
import java.util.List;

class ParallelPeek {
    public static void main(String[] args) {
        List<Integer> result = List.of(1, 2, 3, 4, 5, 6)
            .parallelStream()
            .peek(x -> System.out.println(
                Thread.currentThread().getName() + " saw " + x
            ))
            .map(x -> x * x)
            .toList();

        System.out.println(result); // [1, 4, 9, 16, 25, 36]
    }
}
```

Danh sách kết quả có encounter order, nhưng thứ tự các dòng `saw` **không được xem như thứ tự nguồn**. Nhiều callback có thể chạy trên các thread khác nhau và xen kẽ. Khi debug, tên thread chỉ giúp quan sát một **lần thực thi cụ thể**, không phải hợp đồng dài hạn.

### 7.1. Shared `ArrayList` trong `peek` là phản mẫu

```java
import java.util.ArrayList;
import java.util.List;

class UnsafeParallelPeek {
    public static void main(String[] args) {
        List<Integer> observed = new ArrayList<>();

        List<Integer> result = List.of(1, 2, 3, 4)
            .parallelStream()
            .peek(observed::add) // Không an toàn nhiều writer.
            .map(x -> x * 2)
            .toList();

        System.out.println(result);
        // observed không có bảo đảm đúng số lượng/thứ tự.
    }
}
```

`ArrayList` không được thiết kế để nhiều thread gọi `add` đồng thời không đồng bộ. Dù trường hợp nhỏ **có vẻ chạy đúng**, đó không chứng minh an toàn. Việc dùng một collection thread-safe **chỉ sửa lỗi race ở thao tác ghi**, chứ không khôi phục bảo đảm `peek` được gọi bao nhiêu lần.

### 7.2. `AtomicInteger` không biến số liệu từ `peek` thành business count

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounterObservation {
    public static void main(String[] args) {
        AtomicInteger observed = new AtomicInteger();

        long count = List.of(1, 2, 3, 4).parallelStream()
            .peek(x -> observed.incrementAndGet())
            .count();

        System.out.println(count); // 4
        System.out.println(observed.get());
        // Không có hợp đồng bảo đảm observed == 4.
    }
}
```

`AtomicInteger` giúp cập nhật counter **không mất tăng do race** khi callback thực sự chạy, nhưng không buộc Stream chạy callback. Nếu `count` có thể suy trực tiếp số phần tử, `observed` có thể không tăng. **Đồng bộ hóa state và bảo đảm side effect xảy ra là hai vấn đề khác nhau**.

### 7.3. Parallel và short-circuit làm việc “đếm callback” càng khó

Một `parallelStream().anyMatch(...)` có thể khởi động kiểm tra ở nhiều phần tử trước khi một worker tìm thấy kết quả. Một số callback có thể đang chạy hoặc chưa chạy khi kết quả đã đủ. Không dựa vào số lần log ở một lần chạy để suy ra:

- Bao nhiêu phần tử **bắt buộc phải đánh giá** theo ngữ nghĩa.
- Thứ tự thứ nhất/thứ hai của một sự kiện nghiệp vụ.
- Hiệu ứng nào đã cam kết chạy đúng một lần.
- Concurrency và memory visibility của dữ liệu chia sẻ.

Nếu cần các thông tin ấy, hãy định nghĩa phép đo hoặc hành động **ở tầng thực sự sở hữu công việc** và có mô hình concurrency phù hợp.

## 8. Stateful lambda và aliasing phá mục tiêu chẩn đoán rõ ràng

Trong Java, một lambda có thể capture một reference *effectively final*, nhưng đối tượng đằng sau reference có thể vẫn mutable.

```java
import java.util.ArrayList;
import java.util.List;

class CapturedMutable {
    public static void main(String[] args) {
        List<Integer> state = new ArrayList<>();

        List<Integer> values = List.of(1, 2, 3).stream()
            .peek(state::add)
            .toList();

        System.out.println(values);
        System.out.println(state);
    }
}
```

Ví dụ này cố ý dùng state có thể quan sát được. Dù hoạt động như ta mong trong một lần chạy, nó đã **gắn kết kết quả chẩn đoán với lịch đánh giá Stream**. Nếu đổi terminal từ `toList` sang `count` hoặc thêm short-circuit, số lần cập nhật `state` có thể đổi; nếu đổi thành parallel, còn có nguy cơ race.

### 8.1. Đừng dùng `peek` để sửa phần tử trong place

```java
import java.util.List;

final class MutableUser {
    private boolean active;

    void setActive(boolean active) {
        this.active = active;
    }

    boolean isActive() {
        return active;
    }
}

// Phản mẫu nếu cần bảo đảm mỗi User được kích hoạt:
// List<MutableUser> users = ...;
// long size = users.stream()
//     .peek(u -> u.setActive(true))
//     .count();
```

`count()` có thể suy từ kích thước mà không gọi `peek`, nên **không bảo đảm bất kỳ user nào được cập nhật**. Nếu việc cập nhật là hành động bắt buộc, hãy thực hiện bằng **bước tác dụng phụ riêng** có kết quả/lỗi rõ, hoặc tốt hơn, dựng **trạng thái người dùng mới bất biến** nếu domain cho phép thay vì sửa object tại chỗ.

### 8.2. Thay mutable domain object bằng giá trị mới

```java
import java.util.List;

record User(String id, boolean active) {}

class ImmutableUsers {
    public static void main(String[] args) {
        List<User> updated = List.of(
            new User("u1", false),
            new User("u2", false)
        ).stream()
            .map(user -> new User(user.id(), true))
            .toList();

        System.out.println(updated);
        // [User[id=u1, active=true], User[id=u2, active=true]]
    }
}
```

Ở đây `map` mô tả phép biến đổi **giá trị** thành một record mới. Nếu terminal thực sự cần danh sách kết quả, giá trị được tạo theo hợp đồng. Nó không cập nhật bất cứ bản ghi cơ sở dữ liệu nào: nếu có yêu cầu ghi DB, đó là **một hiệu ứng khác** cần được thực hiện ở tầng điều phối.

### 8.3. Callback quan sát có thể thay đổi dữ liệu dù không đổi phần tử Stream

`peek` có kiểu `Consumer<T>` trả `void` nên không thay **tham chiếu phần tử** trong luồng bằng một kết quả khác; nhưng callback vẫn có thể sửa **trạng thái nội bộ của đối tượng**, sửa biến static, ghi file hoặc gửi I/O. Vì vậy câu “`peek` không biến đổi dữ liệu” chỉ đúng khi ta nói về **chính hình dạng pipeline**, không phải một bảo đảm runtime về tính thuần khiết của callback.

## 9. Side effect chẩn đoán khác side effect nghiệp vụ

Không phải mọi tác dụng phụ đều sai. Một ứng dụng thực cần log, metrics, tracing, audit, email, thanh toán và ghi cơ sở dữ liệu. Vấn đề là **mục đích và hợp đồng** của tác dụng phụ.

| Mục đích | Có thể dùng `peek`? | Tại sao? |
| --- | --- | --- |
| In vài giá trị khi đang tìm bug cục bộ | **Có thể**, như công cụ quan sát tạm thời | Dòng in không phải kết quả có bảo đảm |
| Theo dõi một pipeline trong môi trường thử nghiệm | Có thể nếu chấp nhận thiếu/thừa quan sát và overhead | Không dùng như nguồn sự thật duy nhất |
| Đếm chính xác bản ghi đã xử lý | **Không nên** | Callback có thể bị bỏ khi tối ưu/short-circuit |
| Ghi audit bắt buộc cho mỗi giao dịch | **Không** | Cần hợp đồng thực hiện, lỗi, retry, idempotency |
| Gửi email hoặc message nghiệp vụ | **Không** | Không thể dựa vào `peek` để bảo đảm side effect |
| Ghi log request ở ranh giới service | **Nên làm ở service/adapter** | Tầng đó sở hữu event, kết quả và lỗi |
| Tính số phần tử theo điều kiện | **Dùng `count`/Collector** | Kết quả là dữ liệu của phép tính |
| Phát sự kiện sau commit | **Ở tầng transaction/outbox** | Cần kiểm soát atomicity và failure |

### 9.1. Log chẩn đoán là “best-effort”, không phải audit

**Diagnostic log** giúp người vận hành hiểu điều đã xảy ra ở **lần chạy đang được quan sát**. Nó có thể được sampling, tắt theo level, bị giới hạn số dòng hoặc bị mất vì hệ thống log lỗi. Điều đó thường chấp nhận được với debug logs.

**Audit record** có thể là nghĩa vụ nghiệp vụ/pháp lý, cần dữ liệu đáng tin, định danh sự kiện, độ bền, quyền truy cập và quy tắc retry. Không được biến debug `peek` thành cơ chế audit chỉ vì nó viết ít dòng.

### 9.2. “Ghi log xong” không đồng nghĩa “xử lý nghiệp vụ thành công”

```java
// Phản mẫu:
// orderStream
//     .peek(order -> logger.info("Processed " + order.id()))
//     .map(this::charge)
//     .toList();
```

Log “Processed” ở **trước `charge`** không chứng minh thanh toán thành công. Nếu `charge` ném lỗi, dòng log đó đã trở nên gây hiểu nhầm. Cần ghi nhận sự kiện ở **ranh giới có trạng thái thành công/lỗi thật**: ví dụ sau khi charge thành công hoặc thông qua hệ thống sự kiện/transaction phù hợp.

### 9.3. Không thay `peek` bằng `map` rồi gọi là bảo đảm

```java
// Vẫn sai nếu side effect là điều bắt buộc:
// stream.map(item -> {
//     audit.send(item); // Hiệu ứng ẩn trong mapper.
//     return transform(item);
// }).count();
```

Nếu terminal `count()` có thể suy từ kích thước mà không cần mapper, hiệu ứng `audit.send` cũng không được bảo đảm. Giải pháp là **thay mô hình điều phối**, không đổi tên operation.

## 10. Chi phí của `println` và logger có thể che mất bug hiệu năng

`System.out.println` là một **hoạt động I/O** và có chi phí đồng bộ/ghi output. Khi gọi cho từng phần tử trong pipeline lớn, nó có thể:

- Làm tăng độ trễ nhiều hơn chính phép tính.
- Khiến nhiều worker tranh chấp cùng luồng output.
- Thay đổi thời điểm chạy, scheduling và hiện tượng race.
- Tạo rất nhiều chuỗi tạm, tăng allocation/GC.
- Gây rò rỉ dữ liệu cá nhân, token hoặc thông tin nhạy cảm nếu in cả object.
- Làm log trở nên quá lớn, khó tìm sự kiện thật.

### 10.1. Không đo throughput với `peek(System.out::println)` rồi quy lỗi cho Stream

```java
import java.util.stream.IntStream;

// Benchmark phản mẫu nếu mục tiêu là đo chi phí map:
// long total = IntStream.range(0, 1_000_000)
//     .peek(System.out::println)
//     .map(x -> x * 2)
//     .asLongStream()
//     .sum();
```

Đoạn code làm trộn **chi phí tính** với **chi phí in 1 triệu dòng**, chưa kể `peek` là callback không được cam kết số lần chạy trong mọi tình huống. Muốn đo algorithm, hãy so sánh các phiên bản **cùng đầu vào và cùng hợp đồng**, tách logging khỏi phần đo khi có thể, sử dụng JMH và đo cả allocation/GC.

### 10.2. Level và lazy message

Với `java.util.logging.Logger`, có thể dùng Supplier cho message để tránh tạo chuỗi khi mức log không được bật:

```java
import java.util.logging.Level;
import java.util.logging.Logger;

class LoggingExample {
    private static final Logger LOG =
        Logger.getLogger(LoggingExample.class.getName());

    static void reportResult(String requestId, int count) {
        LOG.log(
            Level.FINE,
            () -> "request=" + requestId + " count=" + count
        );
    }
}
```

Việc tạo message lười là một tối ưu **của logging**, không làm `peek` đáng tin hơn. Nếu đặt `LOG.log(...)` vào `peek`, log vẫn phụ thuộc vào việc callback được gọi. Với hệ thống log hiện đại, còn cần sampling, rate limit, structured fields và phân quyền.

### 10.3. Ưu tiên log dữ liệu tối thiểu và không nhạy cảm

Thay vì log toàn bộ `User`, số thẻ, thông tin xác thực hoặc request body, nên log các trường có mục đích chẩn đoán rõ: **correlation/request ID**, mã lỗi đã chuẩn hóa, số bản ghi, độ trễ, phiên bản schema, stage và thông tin đã được làm sạch.

```text
Nên:  requestId=R-42 stage=parse outcome=FAILED error=INVALID_NUMBER
Tránh: requestId=R-42 rawPayload=<toàn bộ thông tin cá nhân>
```

Trong tài liệu này, ví dụ `println` phục vụ minh họa kỹ thuật, **không phải mẫu logging production**.

## 11. Ngoại lệ trong callback `peek` có thể làm hỏng pipeline

Một callback chẩn đoán cũng là code Java. Nó có thể ném `RuntimeException`; khi đó terminal operation có thể thất bại dù dữ liệu và các phép biến đổi nghiệp vụ vốn hợp lệ.

```java
import java.util.List;

class PeekFailure {
    public static void main(String[] args) {
        try {
            List<Integer> data = List.of(1, 2, 3).stream()
                .peek(x -> {
                    if (x == 2) {
                        throw new IllegalStateException(
                            "debug callback failed"
                        );
                    }
                })
                .map(x -> x * 10)
                .toList();

            System.out.println(data);
        } catch (IllegalStateException error) {
            System.out.println(error.getMessage());
            // debug callback failed
        }
    }
}
```

Trong luồng tuần tự với `toList` cần tạo đủ giá trị, callback đi đến `2` và ném lỗi. Vì Stream là một pipeline, lỗi của code debug đã **can thiệp vào đường dữ liệu nghiệp vụ**.

### 11.1. Với parallel pipeline, hiệu ứng có thể đã xảy ra ở nơi khác

Nếu callback `peek` gây lỗi trong một pipeline song song, các task khác có thể đã chạy một phần; không nên suy rằng mọi side effect đã được rollback. Log chẩn đoán có thể ghi trước khi lỗi được báo, và thứ tự xuất hiện trong log không nhất thiết phản ánh quan hệ nghiệp vụ.

### 11.2. Không “chữa” bằng cách bắt mọi lỗi của logging

```java
// Phản mẫu:
// .peek(x -> {
//     try {
//         sendAudit(x);
//     } catch (Exception ignored) {
//         // Mất dữ liệu audit, nhưng kết quả vẫn được công bố thành công.
//     }
// })
```

Nếu side effect chỉ là **log chẩn đoán không bắt buộc**, lỗi logging có thể được hệ thống quan sát/giới hạn theo chính sách riêng. Nhưng nếu đó là **audit bắt buộc**, nuốt lỗi làm giả trạng thái thành công. Cần thiết kế cơ chế ghi sự kiện độc lập có hợp đồng về độ bền, idempotency, lỗi và retry, chứ không che lỗi ngay trong `peek`.

### 11.3. Không dùng lỗi log để kiểm tra dữ liệu nghiệp vụ

Nếu cần báo lỗi khi có phần tử không hợp lệ, đặt validation trong **phép biến đổi có kết quả/hợp đồng lỗi rõ**, ví dụ:

```java
static int parsePositive(String input) {
    int value = Integer.parseInt(input);
    if (value <= 0) {
        throw new IllegalArgumentException(
            "Expected positive integer"
        );
    }
    return value;
}
```

Sau đó:

```java
List<Integer> values = raw.stream()
    .map(MyParser::parsePositive)
    .toList();
```

Trong đoạn ngữ cảnh, `raw` và `MyParser` là biến/class của ứng dụng. Ở đây lỗi validation là **phần ngữ nghĩa của `map` khi kết quả được yêu cầu**, không phải tác dụng phụ chẩn đoán đặt trong `peek`.

## 12. `forEach` và `forEachOrdered`: khi hành động là mục đích của terminal

Nếu ý định của chương trình là **thực hiện một hành động cho các phần tử** thay vì tạo danh sách kết quả, một terminal operation thể hiện ý định trực tiếp hơn `peek`:

```java
import java.util.List;

class ForEachAction {
    public static void main(String[] args) {
        List<String> events = List.of("A", "B", "C");

        // Terminal action: tiêu thụ Stream.
        events.stream().forEach(
            event -> System.out.println("event=" + event)
        );
    }
}
```

`forEach` là terminal operation thực hiện action trên phần tử của Stream được tiêu thụ. Khác với `peek(...).count()`, hành động chính ở đây là **mục đích của terminal**, không phải một hiệu ứng có thể bị bỏ qua để tính một kết quả khác.

### 12.1. Những giới hạn vẫn tồn tại

Không được nhảy từ “`forEach` thể hiện ý định hành động” sang “chính xác một lần trong mọi hoàn cảnh”:

- Nếu callback ném exception giữa chừng, một số phần tử có thể chưa được xử lý.
- Nếu chương trình crash sau khi ghi DB nhưng trước khi phản hồi, caller có thể retry và hiệu ứng lặp.
- `parallelStream().forEach(...)` không bảo đảm thứ tự encounter và có thể gọi action đồng thời.
- Hệ thống I/O có lỗi riêng; `forEach` không tự cung cấp transaction, retry hay idempotency.

Với audit/thanh toán, cần **hợp đồng ở tầng application và storage**; `forEach` chỉ là cách rõ nghĩa hơn để biểu diễn duyệt hành động trong một scope.

### 12.2. Cần thứ tự? Sử dụng `forEachOrdered` khi nguồn ordered

```java
import java.util.List;

List<String> events = List.of("start", "validate", "finish");
events.parallelStream().forEachOrdered(
    event -> System.out.println(event)
);
// start, validate, finish theo encounter order.
```

Nếu thứ tự quan trọng, còn phải xét **thứ tự của hiệu ứng bên ngoài**. Hai lệnh HTTP gửi theo thứ tự chưa chắc được hệ thống đích commit theo thứ tự nếu request được xử lý bất đồng bộ; API Stream không tự tạo transaction phân tán.

### 12.3. Nếu muốn một kết quả, dùng terminal tạo kết quả

```java
import java.util.List;

List<String> names = List.of("  An ", " Bình ");
List<String> normalized = names.stream()
    .map(String::strip)
    .toList();
```

Khi mục đích là tạo danh sách mới, `toList` phản ánh đúng ý định. Không cần viết:

```java
// Phản mẫu: dùng forEach chỉ để lén xây result mutable bên ngoài.
// List<String> result = new ArrayList<>();
// names.stream().forEach(name -> result.add(name.strip()));
```

Đặc biệt với Stream song song, shared accumulator như vậy có thể không thread-safe. Dùng `map(...).toList()` hoặc `collect(...)` đúng loại giúp cấu trúc và kết quả rõ hơn.

## 13. Nếu muốn nhìn giá trị trung gian chắc chắn, tạo ranh giới materialize

Khi nghi ngờ một phép lọc/chuyển đổi có bug, đôi khi cách dễ suy luận nhất là tách pipeline thành **các kết quả trung gian có tên**:

```java
import java.util.List;

class NamedSnapshots {
    public static void main(String[] args) {
        List<String> input = List.of("  An ", " ", "  Bình");

        List<String> cleaned = input.stream()
            .map(String::strip)
            .toList();

        System.out.println("cleaned = " + cleaned);

        List<String> nonBlank = cleaned.stream()
            .filter(text -> !text.isEmpty())
            .toList();

        System.out.println("nonBlank = " + nonBlank);
    }
}
```

Khác với việc phải suy từ thứ tự dòng `peek`:

- `cleaned` là **kết quả đã materialize**, không còn chờ terminal khác.
- `nonBlank` là kết quả của bước lọc từ `cleaned`.
- Có thể đặt breakpoint, so sánh `equals` và kiểm tra invariant ở mỗi bước.
- Không phụ thuộc log có chạy hay không để biết nội dung danh sách.

**Đánh đổi:** mỗi snapshot có thể giữ thêm bộ nhớ và duyệt dữ liệu nhiều lần. Trong production, khi dữ liệu lớn, nên bỏ các snapshot chẩn đoán không cần thiết hoặc thay bằng thống kê được gộp trong một lượt. Nhưng trong quá trình điều tra lỗi, **tính rõ ràng và khả năng tái hiện** thường đáng giá hơn việc tối ưu sớm một vài allocation.

### 13.1. Snapshot của collection không đồng nghĩa deep immutable

`Stream.toList()` trả một danh sách **không cho sửa qua API**, nhưng nếu phần tử là object mutable, một alias khác vẫn có thể sửa object bên trong. Nếu debug để chứng minh trạng thái không đổi, cần snapshot cả **giá trị các field có ý nghĩa**, ví dụ ánh xạ sang record bất biến thay vì giữ reference mutable.

### 13.2. Khi nguồn I/O chỉ đọc được một lần

Không phải Stream nào cũng có thể tái duyệt bằng cách gọi `stream()` trên một List. Ví dụ `Files.lines` đọc dữ liệu lười và cần tài nguyên file; database cursor có thể chỉ cho duyệt một lần. Nếu materialize snapshot, bạn đang lựa chọn **giữ dữ liệu ở RAM** để có thể kiểm tra lại; với file rất lớn, cần giới hạn số phần tử, sampling được đánh dấu rõ hoặc thống kê gọn.

## 14. Debug theo ranh giới nghiệp vụ: log một kết quả có tên

Thay vì log từng phần tử bên trong hàm core thuần khiết, ta có thể:

1. Để core nhận dữ liệu bất biến và trả kết quả theo một hợp đồng rõ.
2. Tại lớp điều phối, ghi một sự kiện **trước và sau lời gọi** chứa request ID, số lượng, thời gian và trạng thái thành công/lỗi.
3. Khi cần, bổ sung một snapshot thống kê không nhạy cảm ở ranh giới.

```java
import java.util.List;
import java.util.Objects;
import java.util.logging.Level;
import java.util.logging.Logger;

record NormalizationResult(List<String> values, int dropped) {
    NormalizationResult {
        values = List.copyOf(values);
        if (dropped < 0) {
            throw new IllegalArgumentException("Negative drop count");
        }
    }
}

final class NameNormalizer {
    static NormalizationResult normalize(List<String> names) {
        Objects.requireNonNull(names, "names");

        List<String> cleaned = names.stream()
            .map(s -> Objects.requireNonNull(s, "name").strip())
            .toList();

        List<String> retained = cleaned.stream()
            .filter(s -> !s.isEmpty())
            .toList();

        return new NormalizationResult(
            retained,
            Math.subtractExact(cleaned.size(), retained.size())
        );
    }
}

final class NormalizationService {
    private static final Logger LOG =
        Logger.getLogger(NormalizationService.class.getName());

    NormalizationResult execute(
        String requestId,
        List<String> names
    ) {
        Objects.requireNonNull(requestId, "requestId");
        NormalizationResult result = NameNormalizer.normalize(names);

        LOG.log(
            Level.FINE,
            () -> "requestId=" + requestId
                + " retained=" + result.values().size()
                + " dropped=" + result.dropped()
        );
        return result;
    }
}
```

Đoạn này không dùng `peek` để đếm. `dropped` được tính từ **hai kết quả Stream đã materialize**; log ở ranh giới được tạo **sau khi core hoàn tất bình thường**. Nếu core thất bại do phần tử `null`, service hiện đang truyền lỗi lên người gọi, không tạo dòng “retained=...” như thể đã thành công.

**Chú ý:** đây là ví dụ dễ hiểu, chưa phải phương án tối ưu allocation khi dữ liệu rất lớn. Mục 16 sẽ dùng một lượt duyệt với bộ đệm cục bộ và **kết quả dữ liệu chứa cả thống kê**.

### 14.1. Quan sát lỗi ở đúng tầng

```java
// Ý tưởng tại application boundary:
// try {
//     Result result = core.calculate(input);
//     logSuccess(requestId, result.summary());
//     return result;
// } catch (KnownDomainException error) {
//     logFailure(requestId, error.code());
//     throw error;
// }
```

Đây là **sơ đồ**, chưa định nghĩa các kiểu của ứng dụng. Tầng application biết trạng thái cuối, nên log `SUCCESS` hoặc `FAILED` đáng tin hơn một `peek` đặt tùy tiện giữa pipeline. Không được log payload nhạy cảm hay nuốt lỗi chỉ để có thông điệp “đẹp”.

### 14.2. Metrics phải định nghĩa đơn vị đo rõ

“Số bản ghi đã xử lý” có thể mang nhiều nghĩa:

- Số bản ghi **đọc từ nguồn**.
- Số bản ghi **hợp lệ sau validation**.
- Số bản ghi **đã được ghi thành công**.
- Số request **hoàn tất sau retry**.

Một `peek` trước `filter` và một `peek` sau `filter` đang nhìn những **giai đoạn khác nhau**. Nếu dashboard cần một chỉ số tin cậy, hãy định nghĩa **nó được ghi khi trạng thái nào xảy ra**, rồi đo tại đúng ranh giới đó.

## 15. Collector để tính thống kê chính xác thay vì dựa vào `peek`

Nếu muốn biết bao nhiêu phần tử thỏa điều kiện, một Collector có thể **trả kết quả thống kê như dữ liệu**.

### 15.1. `partitioningBy` với `counting`

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class CountPartition {
    public static void main(String[] args) {
        List<String> names = List.of("An", "", "Bình", " ");

        Map<Boolean, Long> countByValidity = names.stream()
            .collect(Collectors.partitioningBy(
                s -> !s.isBlank(),
                Collectors.counting()
            ));

        System.out.println(countByValidity.get(true));  // 2
        System.out.println(countByValidity.get(false)); // 2
    }
}
```

Ở đây **kết quả của phép tính** chính là một Map chứa số đếm cho hai nhóm. Terminal operation phải xác định số lượng theo predicate để trả Map đúng, không phải “hy vọng `peek` cập nhật counter”.

Định nghĩa `true` ở đây là `!s.isBlank()`; nếu chính sách nghiệp vụ khác, đổi predicate và test. Với `null`, phép gọi `isBlank` ném lỗi; không được tự suy rằng `null` là chuỗi rỗng trừ khi hợp đồng nói như vậy.

### 15.2. `teeing`: một lượt duyệt cho kết quả và số lượng

Java 12+ có `Collectors.teeing` để áp dụng **hai downstream collectors** lên một nguồn và kết hợp hai kết quả:

```java
import java.util.List;
import java.util.stream.Collectors;

record CollectedNames(List<String> values, long count) {
    CollectedNames {
        values = List.copyOf(values);
    }
}

class TeeExample {
    public static void main(String[] args) {
        CollectedNames output = List.of("An", "", "Bình")
            .stream()
            .filter(s -> !s.isEmpty())
            .collect(Collectors.teeing(
                Collectors.toList(),
                Collectors.counting(),
                CollectedNames::new
            ));

        System.out.println(output.values()); // [An, Bình]
        System.out.println(output.count());  // 2
    }
}
```

`teeing` làm cho **giá trị và số đếm sau filter** trở thành hai output được tính theo hợp đồng Collector. `List.copyOf` tại record tạo danh sách unmodifiable; ví dụ giả định không có phần tử null (vì `List.copyOf` từ chối null).

Nếu cần đếm **cả phần tử bị filter loại**, Collector đặt **sau `filter`** không thể nhìn được phần tử đó. Phải thu thập thống kê **trước khi lọc** hoặc dùng một fold/collector trả hai nhóm dữ liệu trong cùng một lượt.

### 15.3. Collectors không biến phép gộp sai luật thành đúng

`Collector` có supplier, accumulator, combiner và finisher. Trong parallel stream, implementation có thể tạo **nhiều bộ chứa riêng** rồi gộp chúng; accumulator/combiner phải tuân thủ hợp đồng của Collector. Không nên dùng một shared mutable Map ngoài Collector rồi giả vờ đó là một phép gộp an toàn.

Nếu tác vụ nghiệp vụ có lỗi giữa chừng, một Collector có thể đã xây **kết quả nội bộ chưa hoàn tất**. Không xuất bản buffer đó như một kết quả thành công; xử lý lỗi và công bố snapshot đúng ranh giới.

## 16. Một lượt duyệt với mutable local accumulator và immutable result

Khi cần cả danh sách phần tử hợp lệ, danh sách phần tử bị loại và lý do, một vòng lặp cục bộ thường **dễ đọc và có hợp đồng rõ** hơn chồng nhiều `peek` với counters.

### 16.1. Ví dụ Java 17 độc lập

Tạo file `NameDiagnostics.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class NameDiagnostics {
    private NameDiagnostics() {}

    record Rejection(int index, String reason) {
        Rejection {
            if (index < 0) {
                throw new IllegalArgumentException("Negative index");
            }
            Objects.requireNonNull(reason, "reason");
        }
    }

    record Batch(
        List<String> accepted,
        List<Rejection> rejected
    ) {
        Batch {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
        }

        int total() {
            return Math.addExact(accepted.size(), rejected.size());
        }
    }

    static Batch process(List<String> input) {
        Objects.requireNonNull(input, "input");

        List<String> accepted = new ArrayList<>();
        List<Rejection> rejected = new ArrayList<>();

        for (int i = 0; i < input.size(); i++) {
            String value = input.get(i);

            if (value == null) {
                rejected.add(new Rejection(i, "MISSING_NAME"));
                continue;
            }

            String cleaned = value.strip();
            if (cleaned.isEmpty()) {
                rejected.add(new Rejection(i, "BLANK_NAME"));
                continue;
            }

            accepted.add(cleaned);
        }

        return new Batch(accepted, rejected);
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>();
        input.add(" An ");
        input.add("");
        input.add(null);
        input.add(" Bình ");

        Batch result = process(input);

        System.out.println(result.accepted()); // [An, Bình]
        System.out.println(result.rejected());
        // [Rejection[index=1, reason=BLANK_NAME],
        //  Rejection[index=2, reason=MISSING_NAME]]
        System.out.println(result.total()); // 4

        input.set(0, "Changed");
        if (!result.accepted().equals(List.of("An", "Bình"))) {
            throw new AssertionError("Snapshot unexpectedly changed");
        }

        System.out.println("PASS");
    }
}
```

**Ý nghĩa:**

1. Mỗi phần tử đầu vào được xét **một lần** trong một lời gọi hoàn tất bình thường.
2. Trạng thái `accepted` và `rejected` là mutable nhưng **chỉ thuộc sở hữu hàm `process`**.
3. `Batch` đóng băng hai danh sách bằng `List.copyOf`; phần tử của chúng là `String` hoặc record có component bất biến.
4. `Rejection` ghi **vị trí đầu vào và mã lý do**, thay vì một dòng log khó đối chiếu.
5. Không có `peek` và không có side effect ra file/network/console trong `process`.
6. Người gọi có thể **test dữ liệu kết quả trực tiếp**, không cần capture stdout.

Đây là ví dụ đơn giản với `List`; trong pipeline xử lý file lớn, có thể không nên giữ **mọi phần tử bị loại** trong RAM. Khi đó, hợp đồng nên nêu rõ giới hạn danh sách lỗi, cơ chế sampling, xuất kết quả theo lô hoặc luồng lỗi riêng. Tối ưu tài nguyên không được biến “đã xử lý đầy đủ” thành “im lặng bỏ phần tử”.

### 16.2. Mutation cục bộ không tự làm hàm không thuần

Phần lớn lý do ưu tiên pure functions trong FP là **không có thay đổi quan sát được bên ngoài**. `process` có thể dùng `ArrayList.add` nội bộ mà vẫn có hành vi thuần theo input nếu:

- Input không bị sửa đồng thời trong lúc đọc.
- Buffer không thoát khỏi scope trước khi đóng băng.
- Không đọc/ghi global state, network hoặc clock.
- Kết quả không chứa alias mutable mà bên ngoài có thể thay đổi.

Đây là cách cân bằng **khả năng suy luận** với **chi phí allocation và hiệu năng**, không cần ép mọi phép tính thành những bản sao danh sách ở mỗi vòng.

### 16.3. Nếu chỉ cần số lượng, đừng lưu danh sách

```java
import java.util.List;

static long countValid(List<String> input) {
    return input.stream()
        .filter(s -> s != null && !s.isBlank())
        .count();
}
```

Hàm này trả **số lượng phần tử hợp lệ theo predicate**. Nó không cho danh sách giá trị, không cho lý do bị loại; nếu đó là đúng yêu cầu, nó vừa ngắn vừa dễ kiểm thử. Đừng thêm một cơ chế theo dõi từng item chỉ vì đang debug.

## 17. Giải pháp “tap” bằng hàm trợ giúp vẫn có giới hạn giống `peek`

Đôi khi nhóm tạo helper để chèn một `Consumer` vào pipeline:

```java
import java.util.function.Consumer;
import java.util.function.UnaryOperator;

static <T> UnaryOperator<T> tap(Consumer<? super T> observer) {
    return value -> {
        observer.accept(value);
        return value;
    };
}
```

Dùng với `map`:

```java
List<Integer> result = numbers.stream()
    .map(tap(System.out::println))
    .map(x -> x * 2)
    .toList();
```

Trông giống một phép biến đổi giữ nguyên giá trị, nhưng **side effect vẫn nằm trong intermediate `map`**. Với terminal như `count` có thể suy từ kích thước, callback có thể bị bỏ qua. Tên helper đẹp hơn không thay đổi hợp đồng thực thi của Stream.

Nếu nhóm muốn cung cấp một helper “tap” để debug **best-effort**, hãy ghi rõ:

- Có thể không chạy cho phần tử không được terminal cần đến.
- Không bảo đảm số lần gọi trong mọi pipeline.
- Không dùng cho audit, database write, metrics bắt buộc.
- Đặc biệt thận trọng khi Stream song song hoặc nguồn được chia sẻ.

Một helper để **tiện chẩn đoán** không được giới thiệu như cơ chế chuyển mọi side effect thành an toàn.

## 18. Kiểm thử pipeline: assert dữ liệu, không assert số lần `peek`

Một test đúng cho hàm thuần nên so sánh **đầu vào–đầu ra và bất biến**, chẳng hạn:

```java
import java.util.List;

class NormalizeTest {
    static List<String> normalize(List<String> input) {
        return input.stream()
            .map(String::strip)
            .filter(s -> !s.isEmpty())
            .toList();
    }

    public static void main(String[] args) {
        List<String> source = List.of(" An ", "", " Bình ");
        List<String> actual = normalize(source);

        if (!actual.equals(List.of("An", "Bình"))) {
            throw new AssertionError("Wrong normalization");
        }
        if (!source.equals(List.of(" An ", "", " Bình "))) {
            throw new AssertionError("Input mutated");
        }
    }
}
```

Test này không quan tâm mapper chạy trên thread nào hoặc có bao nhiêu dòng log. Nó quan tâm **kết quả theo hợp đồng** và input không đổi.

### 18.1. Đừng viết test phụ thuộc vào tối ưu hóa `count()`

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

class BadTestIdea {
    public static void main(String[] args) {
        AtomicInteger seen = new AtomicInteger();

        long size = List.of(1, 2, 3).stream()
            .peek(x -> seen.incrementAndGet())
            .count();

        if (size != 3) {
            throw new AssertionError("Wrong count");
        }

        // KHÔNG assert seen.get() == 3:
        // số lần gọi peek không nằm trong hợp đồng count().
    }
}
```

Nếu một test **muốn chứng minh hành động bắt buộc được gọi**, hãy di chuyển hành động đó ra khỏi `peek` đến một API/hàm cụ thể có hợp đồng phù hợp rồi dùng spy/fake để kiểm tra.

### 18.2. Với số liệu diagnostics, dùng một kiểu kết quả rõ

```java
import java.util.List;

NameDiagnostics.Batch actual = NameDiagnostics.process(
    List.of(" An ", " ", "Bình")
);

if (!actual.accepted().equals(List.of("An", "Bình"))) {
    throw new AssertionError("Wrong accepted list");
}
if (actual.rejected().size() != 1 ||
    actual.rejected().get(0).index() != 1 ||
    !actual.rejected().get(0).reason().equals("BLANK_NAME")) {
    throw new AssertionError("Wrong diagnostics");
}
```

Trong ví dụ, `NameDiagnostics` là lớp ở mục 16, đặt cùng package/file test thích hợp. Kết quả `Batch` chứa dữ liệu chẩn đoán theo **hợp đồng output**, không phụ thuộc khả năng của terminal tối ưu bỏ callback.

### 18.3. Kiểm tra thuộc tính tổng số phần tử

Với `NameDiagnostics.process`, nếu không xảy ra lỗi và input ổn định:

\[
|\mathrm{accepted}| + |\mathrm{rejected}| = |\mathrm{input}|.
\]

Đây là **invariant kiểm thử được**: mỗi phần tử đầu vào thuộc đúng một trong hai nhóm. Nếu có một nhánh code vô tình bỏ qua phần tử, property test có thể phát hiện.

### 18.4. Test race không dựa vào `Thread.sleep`

Nếu logic chạy song song, nên test:

- Kết quả danh sách theo thứ tự/giá trị đã cam kết.
- Không có shared mutable state bị cập nhật trái hợp đồng.
- Dữ liệu bất biến được publish an toàn nếu các thread cùng đọc.
- Lỗi từ worker không bị biến thành kết quả rỗng giả.
- Nếu cần bảo đảm hành động, các spy ở **ranh giới hiệu ứng** ghi nhận số lần gọi theo policy.

Một test có `Thread.sleep(50)` rồi assert counter có thể hỏng trên CI do scheduler; cũng không chứng minh absence of race. Ưu tiên future/latch hoặc executor do test điều khiển, và phân biệt test **quan hệ phụ thuộc** với đo **hiệu năng song song**.

## 19. Debug pipeline với nguồn I/O: đóng tài nguyên vẫn là bắt buộc

Với một Stream đọc file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

final class LogFileReader {
    static List<String> firstErrors(Path path)
        throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines
                .filter(line -> line.startsWith("ERROR"))
                .limit(10)
                .toList();
        }
    }
}
```

`Files.lines` trả Stream có tài nguyên mở. `try-with-resources` đóng khi rời scope, kể cả khi pipeline kết thúc sớm với `limit` hoặc ném lỗi. `Stream.toList` tạo output độc lập với việc giữ Stream I/O mở; vì `String` bất biến, output phù hợp với một snapshot dữ liệu ở cấp giá trị.

### 19.1. Không tưởng rằng terminal tự động đóng Stream tài nguyên

```java
// Phản mẫu với Files.lines nếu quên đóng:
// Stream<String> lines = Files.lines(path);
// List<String> first = lines.limit(10).toList();
// // Không có try-with-resources / close.
```

Các terminal operations của Stream **không bảo đảm tự gọi `close()` cho một Stream `BaseStream` bất kỳ**. Với stream giữ tài nguyên bên ngoài, caller nên dùng `try-with-resources` hoặc cơ chế ownership rõ ràng.

### 19.2. `onClose` không phải “mỗi phần tử đã được xử lý”

```java
import java.util.List;
import java.util.stream.Stream;

class OnCloseExample {
    public static void main(String[] args) {
        try (Stream<Integer> stream =
                 List.of(1, 2, 3).stream()
                     .onClose(() ->
                         System.out.println("stream closed")
                     )) {
            System.out.println(stream.findFirst().orElse(-1)); // 1
        }
        // onClose chạy khi try-with-resources đóng stream.
    }
}
```

`onClose` gắn **close handler**, không phải callback xử lý mỗi phần tử. Nó có thể hữu ích để dọn dẹp/quan sát lifecycle của Stream **khi `close` thực sự được gọi**, nhưng không thay `peek` và không chứng minh tất cả các phần tử đã được duyệt. Nếu Stream chưa được đóng, đừng chờ handler chạy chỉ vì terminal đã trả kết quả.

### 19.3. Nguồn vô hạn càng phải có giới hạn rõ

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> firstFive = Stream.iterate(1, x -> x + 1)
    .limit(5)
    .toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
```

Với nguồn có thể vô hạn, terminal như `toList` **không thể hoàn tất** nếu không có cách giới hạn/sớm kết thúc. Chèn `peek` để in tất cả phần tử càng gây rủi ro log vô hạn. Thiết kế phải làm rõ termination, giới hạn số bản ghi, backpressure và cleanup.

## 20. Observability trong async/parallel: request ID và context không tự đi theo mọi thread

Trong ứng dụng lớn, một pipeline có thể chạy ở nhiều thread/Executor. Nếu ghi log chỉ bằng tên thread, các dòng từ nhiều request có thể xen kẽ:

```text
worker-1 processed A
worker-2 processed X
worker-1 processed B
worker-2 processed Y
```

Không thể biết A/B thuộc request nào nếu không có **correlation ID** hoặc context rõ. Với `CompletableFuture`, parallel stream và executor, không nên giả định một `ThreadLocal` của thread tạo request **được tự động truyền** sang mọi worker. Cơ chế propagation phụ thuộc framework và cách lắp Executor.

### 20.1. Đưa định danh vào dữ liệu chẩn đoán

```java
import java.util.List;

record TaggedValue(String requestId, int index, int value) {}

class ContextData {
    static List<TaggedValue> tag(
        String requestId,
        List<Integer> source
    ) {
        return java.util.stream.IntStream
            .range(0, source.size())
            .mapToObj(i -> new TaggedValue(
                requestId, i, source.get(i)
            ))
            .toList();
    }
}
```

`TaggedValue` chứa **request ID và index** như dữ liệu, nên thông tin để diễn giải kết quả không phụ thuộc vào trạng thái ẩn của thread. Nếu buộc phải log theo index, có thể **thu các record và sắp xếp theo index ở ranh giới** phù hợp thay vì dựa vào thứ tự `peek` in ra.

### 20.2. Log theo request ở tầng sở hữu pipeline

```java
// Sơ đồ trong một service:
// List<Result> results = core.transform(taggedInputs);
// logger.info("requestId={} stage={} resultCount={}",
//             requestId, "transform", results.size());
```

Đoạn minh họa dùng cú pháp placeholder của một logger framework; **không phải API của `java.util.logging.Logger`** và cần tích hợp đúng thư viện trong dự án. Tầng service có thể ghi `resultCount` sau khi phép tính hoàn tất, thay vì dựa vào thread nào đã gọi `peek`.

### 20.3. Diagnostics cần đủ chi tiết, không cần tiết lộ nội dung nhạy cảm

Một cấu trúc như:

```text
requestId=R-42 stage=normalize inputCount=120 accepted=117 rejected=3
```

thường có ích hơn việc in cả 120 payload. Nếu cần tra cứu một phần tử lỗi, có thể ghi **mã lỗi + index/key đã được cho phép**, không tự log password, token, dữ liệu sức khỏe hoặc thông tin người dùng không cần thiết.

## 21. Chọn công cụ debug phù hợp với câu hỏi đang điều tra

| Câu hỏi | Công cụ thích hợp | Tránh suy luận sai |
| --- | --- | --- |
| Giá trị sau một phép `map` là gì? | Tạm dùng `peek`, breakpoint, snapshot trung gian | `peek` không cam kết in mọi phần tử |
| Tại sao một phần tử bị loại? | Tách predicate có tên, kết quả phân loại kèm lý do | `peek` sau `filter` không thấy phần tử đã loại |
| Có bao nhiêu giá trị hợp lệ? | `filter(...).count()` hoặc Collector thống kê | Không lấy số đếm từ `AtomicInteger` trong `peek` |
| Output có đúng thứ tự không? | Assert `List.equals`, snapshot có index | Không suy thứ tự từ log parallel worker |
| Lỗi ở giai đoạn nào? | Hàm nhỏ có tên, exception có ngữ cảnh, breakpoint | Đừng bắt mọi lỗi rồi trả empty |
| Có bao nhiêu lần gọi API? | Spy/metric tại adapter I/O | Số lần `peek` không bằng số I/O |
| Đã lưu DB hay gửi message thành công? | Xác nhận tại boundary/transaction/outbox | Log `peek` “processed” không đủ |
| Có rò rỉ file/connection không? | `try-with-resources`, profiler/resource metrics | Terminal Stream không auto-close |
| Tại sao pipeline chậm? | Profiler, JMH, log tổng hợp, tracing | `println` từng phần tử có thể thay bottleneck |
| Khi parallel có race không? | Thiết kế ownership, deterministic tests, load tools | Log một lần chạy không chứng minh không có race |
| Cần tái hiện dữ liệu lỗi? | Immutable snapshot/seed, sanitization | Đừng in toàn bộ dữ liệu nhạy cảm |

### 21.1. Một quy trình gỡ lỗi năm bước

1. **Nêu triệu chứng bằng dữ liệu:** ví dụ “đầu ra thiếu SKU A” hoặc “số record hợp lệ thấp hơn mong đợi”.
2. **Xác định hợp đồng:** thứ tự, số bản ghi, lỗi, `null` và trạng thái nguồn.
3. **Chia pipeline thành stage có tên** hoặc dùng `peek` tạm thời ở các vị trí rõ để định vị giai đoạn sai.
4. **Chuyển quan sát thành assertion/test**: kết quả nào sai, input tối thiểu nào tái hiện, thuộc tính nào bị phá?
5. **Gỡ bỏ log/breakpoint tạm**; nếu cần theo dõi lâu dài, đặt instrumentation ở ranh giới với hợp đồng, sampling và bảo mật rõ.

### 21.2. Khi nào giữ `peek` trong code production?

Có thể có những pipeline nơi một `peek` dùng **quan sát best-effort, không quan trọng cho tính đúng** được giữ vì mục đích hỗ trợ chẩn đoán. Điều kiện cần lưu ý:

- Không tạo hiệu ứng nghiệp vụ bắt buộc.
- Khi bị bỏ qua, kết quả và trạng thái nghiệp vụ vẫn đúng.
- Callback stateless hoặc thread-safe theo cách dùng.
- Chi phí logging được giới hạn và kiểm soát theo level/sampling.
- Không đưa dữ liệu nhạy cảm vào log.
- Không dùng số lần gọi `peek` làm metric để ra quyết định.

Tuy nhiên, với instrumentation vận hành quan trọng, **stage-level metrics hoặc application boundary logging** thường rõ nghĩa hơn.

## 22. Case study Java 17: chẩn đoán import dữ liệu không phụ thuộc `peek`

Một hệ thống nhận từng dòng giao dịch dạng `id=amountCents`. Yêu cầu:

1. Dòng hợp lệ có ID không rỗng và số cents là `long` không âm.
2. Dòng lỗi phải có **mã lý do và vị trí đầu vào**; không đưa raw payload vào log.
3. **Không được mất dòng**: mỗi input thuộc nhóm accepted hoặc rejected.
4. Phải giữ **thứ tự xuất hiện** trong từng nhóm.
5. Trả một kết quả **bất biến theo giá trị công khai**.
6. Tầng xử lý dữ liệu không gửi email/log/network; lớp ngoài có thể ghi **một summary** sau khi xử lý thành công.

Một cách sai là dùng `peek` để cập nhật bộ đếm lỗi và cuối cùng gọi `count()`:

```java
// Phản mẫu: không thể dùng số lần gọi peek làm thống kê lỗi.
// AtomicInteger invalid = new AtomicInteger();
// long inputCount = lines.stream()
//     .peek(line -> {
//         if (!valid(line)) invalid.incrementAndGet();
//     })
//     .count();
```

Khi nguồn là `List` có kích thước biết trước và chỉ có `peek` không đổi số phần tử, `count()` **có thể bỏ qua traversal**. Biến `invalid` không đáng tin cho quyết định nghiệp vụ.

### 22.1. Thiết kế bằng một hàm trả kết quả có cấu trúc

Tạo file `ImportDiagnosticsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class ImportDiagnosticsDemo {

    record Accepted(String id, long cents) {
        Accepted {
            Objects.requireNonNull(id, "id");
            if (id.isBlank() || cents < 0) {
                throw new IllegalArgumentException(
                    "Invalid accepted row"
                );
            }
        }
    }

    record Rejected(int index, String reason) {
        Rejected {
            if (index < 0) {
                throw new IllegalArgumentException(
                    "Negative index"
                );
            }
            Objects.requireNonNull(reason, "reason");
        }
    }

    record Batch(
        List<Accepted> accepted,
        List<Rejected> rejected
    ) {
        Batch {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
        }

        int totalCount() {
            return Math.addExact(
                accepted.size(), rejected.size()
            );
        }
    }

    static Batch parse(List<String> source) {
        Objects.requireNonNull(source, "source");

        List<Accepted> accepted = new ArrayList<>();
        List<Rejected> rejected = new ArrayList<>();

        for (int index = 0; index < source.size(); index++) {
            String line = source.get(index);

            if (line == null) {
                rejected.add(
                    new Rejected(index, "MISSING_LINE")
                );
                continue;
            }

            String[] pair = line.split("=", -1);
            if (pair.length != 2 ||
                pair[0].isBlank() ||
                pair[1].isBlank()) {
                rejected.add(
                    new Rejected(index, "BAD_FORMAT")
                );
                continue;
            }

            final long cents;
            try {
                cents = Long.parseLong(pair[1].strip());
            } catch (NumberFormatException parseError) {
                rejected.add(
                    new Rejected(index, "INVALID_AMOUNT")
                );
                continue;
            }

            if (cents < 0) {
                rejected.add(
                    new Rejected(index, "NEGATIVE_AMOUNT")
                );
                continue;
            }

            accepted.add(
                new Accepted(pair[0].strip(), cents)
            );
        }

        return new Batch(accepted, rejected);
    }

    private static final Logger LOG =
        Logger.getLogger(ImportDiagnosticsDemo.class.getName());

    static Batch execute(
        String requestId,
        List<String> source
    ) {
        Objects.requireNonNull(requestId, "requestId");

        Batch batch = parse(source);
        LOG.log(
            Level.INFO,
            () -> "requestId=" + requestId
                + " inputCount=" + batch.totalCount()
                + " accepted=" + batch.accepted().size()
                + " rejected=" + batch.rejected().size()
        );
        return batch;
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>();
        input.add("ORDER-1=1500");
        input.add("bad-line");
        input.add(null);
        input.add("ORDER-2=250");
        input.add("ORDER-3=-1");
        input.add("ORDER-4=abc");

        Batch batch = execute("REQ-42", input);

        if (batch.totalCount() != input.size()) {
            throw new AssertionError(
                "Every source row must be classified"
            );
        }

        if (batch.accepted().size() != 2 ||
            batch.rejected().size() != 4) {
            throw new AssertionError("Wrong classification");
        }

        System.out.println(batch.accepted());
        // [Accepted[id=ORDER-1, cents=1500],
        //  Accepted[id=ORDER-2, cents=250]]

        System.out.println(batch.rejected());
        // [Rejected[index=1, reason=BAD_FORMAT],
        //  Rejected[index=2, reason=MISSING_LINE],
        //  Rejected[index=4, reason=NEGATIVE_AMOUNT],
        //  Rejected[index=5, reason=INVALID_AMOUNT]]
    }
}
```

### 22.2. Vì sao cách này đáng tin hơn `peek`?

| Thuộc tính | Dùng side effect trong `peek` | Dùng `Batch` có dữ liệu chẩn đoán |
| --- | --- | --- |
| Đếm lỗi | Phụ thuộc callback có được gọi không | `rejected.size()` là kết quả cụ thể |
| Biết dòng nào sai | Phải dò log có thể thiếu/xen kẽ | `Rejected(index,reason)` giữ vị trí và mã lỗi |
| Kiểm thử | Dễ phải capture stdout/counter | So sánh record và invariant trực tiếp |
| Không rò rỉ payload | Dễ in nguyên raw line | Chỉ công bố index/mã lỗi ở report |
| Parallel order | Log có thể interleave | Bản hiện tại cố ý duyệt tuần tự, giữ order |
| Output bất biến | Không được `peek` bảo đảm | `Batch` copy hai danh sách |
| Logic và I/O | Trộn vào callback | `parse` xử lý data; `execute` log ở biên |

`parse` dùng `ArrayList` mutable **cục bộ**, nhưng không sửa input, không log và trả record chứa snapshot. Đây là sự phối hợp giữa **tư duy pure function** và hiệu quả xây kết quả trong Java.

### 22.3. Ranh giới và hạn chế được công bố

- `String.split` và `Long.parseLong` có chi phí CPU/cấp phát; đây là ví dụ minh họa hợp đồng chẩn đoán, không phải parser hiệu năng tối ưu nhất.
- Giá trị như `" ORDER-1 =1500 "` có thể cần chính sách trim ID chặt hơn; hiện tại `pair[0].isBlank()` và `Accepted` kiểm tra ID, nhưng không tự áp chuẩn mã định danh ngoài việc strip khi ghi output.
- Các ID trùng **được giữ nguyên số lần xuất hiện**; ví dụ không định nghĩa loại trùng là lỗi.
- `Batch` lưu tất cả accepted/rejected trong RAM. Với file nhiều triệu dòng, cần giới hạn bộ nhớ, streaming hoặc batch I/O với các báo cáo lỗi được quản lý riêng.
- Việc `execute` đã ghi log summary **không tương đương** “tất cả giao dịch đã được lưu database”: ở đây chưa có bước ghi.
- Nếu đầu vào `List` bị thread khác sửa trong lúc duyệt, ứng dụng cần cơ chế snapshot/ownership; `parse` không tự bảo đảm một ảnh chụp nguyên tử từ danh sách mutable đang thay đổi.

### 22.4. Mở rộng khi cần audit thật

Nếu sau khi parse, một service phải **lưu mỗi Accepted vào database** và ghi audit thành công, hãy tổ chức rõ các bước:

```text
Input
  |
  v
Parse -> Batch(accepted, rejected)      [pure core]
  |
  v
Validate policy / decide next step      [application]
  |
  v
Commit accepted rows                    [database / I/O]
  |
  v
Record audit outcome                    [transaction/outbox]
  |
  v
Respond with confirmed state            [API boundary]
```

Trong mô hình thực, transaction và outbox cần thiết kế theo hạ tầng, retry và idempotency; không thể chỉ dùng `peek(audit::send)` để đạt exactly-once. Khi lỗi ghi DB, hệ thống phải trả trạng thái lỗi hoặc partial theo hợp đồng, không lấy một dòng log “accepted” ở parse làm bằng chứng đã lưu.

## 23. Bảng ngộ nhận và sự thật

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`peek` là terminal operation.” | Nó là **intermediate operation** và trả Stream. |
| “Có `peek` là Stream được duyệt ngay.” | Intermediate operations thường lười; cần terminal để tiêu thụ. |
| “Gọi terminal chắc chắn gọi `peek` cho mọi phần tử.” | Stream có quyền bỏ callback không ảnh hưởng kết quả terminal. |
| “`count()` phải duyệt mọi phần tử.” | Với nguồn biết trước kích thước và pipeline giữ cardinality, `count` có thể lấy size trực tiếp. |
| “`map` chắc chắn chạy nên đặt audit ở map tốt hơn peek.” | `map` cũng là intermediate, có thể bị bỏ khi không cần kết quả mapped. |
| “`peek` luôn thực hiện đúng một lần cho mỗi phần tử nguồn.” | Short-circuit, tối ưu và nguồn song song phá giả định này. |
| “`peek` sau `filter` sẽ cho biết cả phần tử bị loại.” | Nó chỉ ở sau filter, không nhìn những phần tử đã bị bỏ. |
| “Dùng `peek` trước `filter` là đếm đầy đủ input.” | Terminal có thể short-circuit hoặc skip traversal. |
| “Thêm `limit` chỉ đổi số phần tử output.” | Nó có thể giảm số phần tử được đánh giá ở các stage trước. |
| “`findAny` và `findFirst` giống nhau.” | `findAny` không cam kết phần tử đầu theo encounter order. |
| “`peek` không có tác dụng phụ vì trả nguyên Stream.” | Consumer có thể ghi I/O/sửa state/object; chỉ shape pipeline không đổi phần tử. |
| “`final` làm closure bất biến.” | Reference final vẫn có thể trỏ tới object mutable. |
| “`AtomicInteger` trong peek là số liệu chính xác.” | Atomic chỉ bảo vệ update thực sự xảy ra, không buộc callback được gọi. |
| “Parallel Stream luôn log theo thứ tự đầu vào.” | Các callback có thể chạy trên nhiều thread và log xen kẽ. |
| “`forEachOrdered` làm mọi `peek` trước đó chạy theo thứ tự.” | Nó cam kết encounter order cho action terminal, không cam kết thứ tự mọi callback trung gian. |
| “`forEach` bảo đảm transaction exactly-once.” | Nó thể hiện hành động terminal, không tự giải quyết crash, retry và I/O failure. |
| “Chuyển `peek` sang `map(tap(...))` giải quyết vấn đề.” | Side effect vẫn nằm ở intermediate operation. |
| “`peek(System.out::println)` đo hiệu năng đúng.” | Logging từng phần tử có thể thống trị chi phí và thay scheduling. |
| “Thêm log không thể làm chương trình thất bại.” | Callback logging có thể ném exception và làm terminal thất bại. |
| “Log dòng ‘processed’ nghĩa là DB đã commit.” | Log không xác nhận trạng thái commit hay idempotency. |
| “Capture stdout là cách tốt nhất test Stream.” | Test giá trị và hợp đồng; stdout chỉ là công cụ quan sát tạm. |
| “Một lần test parallel không race nghĩa là an toàn.” | Race phụ thuộc lịch; cần thiết kế ownership/thread safety và test phù hợp. |
| “`onClose` chạy mỗi khi terminal xong.” | `onClose` chạy khi Stream thực sự được đóng. |
| “Terminal `toList` tự đóng mọi file Stream.” | Cần `try-with-resources` hoặc close theo ownership. |
| “Log tên thread đủ truy vết request.” | Cần request/correlation ID hoặc context được truyền đúng; thread có thể tái sử dụng. |
| “Tắt log level làm `peek` trở thành pure.” | Callback vẫn là một tác dụng phụ tiềm năng, không phải bảo đảm ngữ nghĩa. |
| “Có dữ liệu typed trong Batch thì phải dùng Stream.” | Vòng lặp cục bộ có thể rõ hơn và bảo vệ hợp đồng tốt hơn. |
| “Bỏ mọi mutable local mới là functional.” | Mutation cục bộ không thoát scope có thể cùng tồn tại với pure observable behavior. |
| “Khi debug phải log nguyên payload.” | Nên ưu tiên mã lỗi, index, request ID và dữ liệu đã làm sạch để tránh lộ bí mật. |
| “Snapshot log sẽ miễn phí.” | Materialization, chuỗi log và memory retention đều có chi phí. |

## 24. Bài tập thực hành có lời giải

### Bài 1 — phân loại `peek`

```java
Stream<String> pipeline = names.stream()
    .peek(System.out::println)
    .map(String::strip);
```

**Câu hỏi:** `peek` là intermediate hay terminal? Khi tạo `pipeline`, nó có buộc in toàn bộ `names` không?

**Đáp án:** `peek` là **intermediate operation** nhận `Consumer` và trả Stream. Việc tạo pipeline không buộc tiêu thụ dữ liệu; không có terminal thì không dựa vào nó để in mọi phần tử. Mọi ví dụ dùng `names` đều giả định đã có biến List trong ngữ cảnh.

### Bài 2 — vì sao `peek` có thể không in gì?

```java
long n = List.of("A", "B", "C").stream()
    .peek(System.out::println)
    .count();
```

**Câu hỏi:** `n` bằng bao nhiêu? Có bắt buộc in A, B, C không?

**Đáp án:** `n == 3`, nhưng **không bắt buộc in**. Với nguồn biết trước kích thước và pipeline chỉ có `peek` không đổi cardinality, `count()` có thể suy ra số phần tử mà không duyệt từng phần tử.

### Bài 3 — đếm phần tử thật sự thỏa điều kiện

Input `["An", "", "Bình", " "]`. Hãy tính số chuỗi không blank mà không dùng counter trong `peek`.

**Đáp án:**

```java
long valid = List.of("An", "", "Bình", " ")
    .stream()
    .filter(s -> !s.isBlank())
    .count();

System.out.println(valid); // 2
```

Kết quả `count()` là dữ liệu theo hợp đồng của filter, không phải side effect của observer.

### Bài 4 — short-circuit của `anyMatch`

```java
boolean found = List.of(1, 2, 3, 4).stream()
    .peek(x -> System.out.println(x))
    .anyMatch(x -> x >= 2);
```

**Câu hỏi:** có cần duyệt tới `3` và `4` để biết kết quả không?

**Đáp án:** không. Với Stream tuần tự, khi gặp `2` đã đủ chứng minh `anyMatch` là true; runtime được dừng sớm. Không dùng những dòng log `peek` để khẳng định toàn bộ danh sách đã được xử lý.

### Bài 5 — `peek` đặt trước hay sau `filter`?

Muốn biết những giá trị nào **còn lại sau filter** trong một lần debug, nên đặt `peek` ở đâu?

**Đáp án:** đặt ngay **sau `filter`** và trước terminal đang dùng để xem phần tử đi qua giai đoạn đó. Nếu muốn tìm phần tử bị loại, cần so sánh đầu vào với đầu ra, hoặc thiết kế kết quả phân loại có lý do. Kể cả `peek` trước filter cũng **không biến log thành thống kê đầy đủ** cho mọi terminal.

### Bài 6 — `AtomicInteger` có giải quyết đủ không?

```java
AtomicInteger count = new AtomicInteger();
long result = List.of(10, 20, 30).stream()
    .peek(x -> count.incrementAndGet())
    .count();
```

**Câu hỏi:** vì sao không nên assert `count.get() == result`?

**Đáp án:** `AtomicInteger` bảo đảm update không mất khi callback được gọi, nhưng Stream có thể bỏ callback `peek` để tính `count` từ kích thước. `result == 3` mới là số lượng đáng tin theo terminal.

### Bài 7 — shared mutable list với parallel stream

```java
List<Integer> seen = new ArrayList<>();

List<Integer> result = List.of(1, 2, 3).parallelStream()
    .peek(seen::add)
    .map(x -> x * 2)
    .toList();
```

**Câu hỏi:** hai vấn đề độc lập là gì?

**Đáp án:** (1) `ArrayList` không thread-safe khi nhiều callback thêm đồng thời; (2) `peek` không cam kết được gọi ở mọi tình huống dù thay `ArrayList` bằng cấu trúc thread-safe. Nếu cần output `[2,4,6]`, chỉ dùng `map(...).toList()`; nếu cần thống kê, tạo dữ liệu thống kê bằng Collector hoặc một pass có contract.

### Bài 8 — `forEachOrdered` có giải quyết `peek` không?

```java
List.of(1, 2, 3).parallelStream()
    .peek(x -> log(x))
    .forEachOrdered(x -> save(x));
```

**Câu hỏi:** có thể suy `log(1)`, `log(2)`, `log(3)` luôn diễn ra đúng thứ tự đó không?

**Đáp án:** không. `forEachOrdered` có hợp đồng thứ tự cho **action terminal** nếu nguồn có encounter order. Nó không cam kết mọi callback `peek` trước đó được gọi theo cùng thứ tự. `log` và `save` là hàm giả định của ứng dụng; lưu dữ liệu thật còn cần chính sách I/O, retry và idempotency.

### Bài 9 — khi hành động là mục đích

Một chương trình cần gọi `notifyUser` cho mỗi user đã chọn. Có nên viết `stream.peek(this::notifyUser).count()` không?

**Đáp án:** không. Hành động nên ở **bước có hợp đồng thực thi rõ**, ví dụ một terminal `forEach` với lỗi được xử lý hoặc lớp điều phối transaction/message publisher. `forEach` vẫn **không bảo đảm exactly-once xuyên qua crash/retry**; cần idempotency/outbox/transaction tùy yêu cầu.

### Bài 10 — tác dụng phụ trong `map`

```java
long count = orders.stream()
    .map(order -> {
        sendAudit(order);
        return order.total();
    })
    .count();
```

**Câu hỏi:** đổi `peek` sang `map` có bảo đảm audit không?

**Đáp án:** không. `map` là intermediate operation; nếu `count` có thể suy được số phần tử mà không cần giá trị mapped, callback có thể không chạy. Audit cần đường hiệu ứng riêng và hợp đồng rõ. `orders`, `sendAudit` và `total` là thành phần miền trong snippet, chưa tạo thành file độc lập.

### Bài 11 — lỗi logging

```java
List<Integer> result = List.of(1, 2, 3).stream()
    .peek(x -> {
        if (x == 2) {
            throw new IllegalStateException("log failed");
        }
    })
    .toList();
```

**Câu hỏi:** kết quả có chắc vẫn là `[1,2,3]` không?

**Đáp án:** không. Khi terminal duyệt tới `2` và callback ném lỗi, pipeline có thể thất bại. Chẩn đoán trong `peek` có thể can thiệp vào đường thành công. Đừng coi “chỉ là log” như một hiệu ứng không thể làm code lỗi.

### Bài 12 — đếm hai nhóm bằng Collector

Cho `List<String> names`, hãy trả hai số: blank và nonblank mà không cập nhật counter trong `peek`.

**Đáp án:**

```java
Map<Boolean, Long> counts = names.stream()
    .collect(Collectors.partitioningBy(
        s -> !s.isBlank(),
        Collectors.counting()
    ));

long nonBlank = counts.get(true);
long blank = counts.get(false);
```

Nếu dữ liệu có thể chứa `null`, phải thêm chính sách phân loại `null` hoặc từ chối đầu vào; không để `isBlank` ném lỗi bất ngờ rồi nuốt lỗi. Cách trên giả định tên không null.

### Bài 13 — `teeing` dùng cho mục đích gì?

Bạn muốn trả `List<String>` sau filter và số lượng phần tử **còn lại**, trong cùng một phép thu gom. Dùng API nào?

**Đáp án:** `Collectors.teeing(Collectors.toList(), Collectors.counting(), merger)` sau `filter`. Với hai downstream collectors, một lượt duyệt có thể cho danh sách và số đếm, rồi merger tạo record chứa cả hai. Nếu muốn đếm **phần tử đã bị loại**, collector ở sau filter không thấy chúng; phải bố trí phép phân loại ở trước filter.

### Bài 14 — đơn vị đo của metric

Một dashboard hiển thị `processed=100` nhưng chưa rõ đó là số bản ghi đọc, bản ghi hợp lệ hay bản ghi đã được lưu DB. Vấn đề là gì?

**Đáp án:** metric thiếu **định nghĩa ngữ nghĩa**. Cùng con số có thể đại diện ba giai đoạn khác nhau. Hãy đặt metric ở ranh giới tương ứng, ví dụ `input_count`, `validated_count` và `persisted_count`, dùng trạng thái thành công thật, không suy từ số dòng `peek`.

### Bài 15 — thiết kế bất biến chẩn đoán

Với `NameDiagnostics.process` nhận ba phần tử `["An", "", "Bình"]`, hãy nêu invariant cần kiểm tra.

**Đáp án:** `accepted.size() + rejected.size() == input.size()`; accepted chứa `["An","Bình"]` theo thứ tự; rejected có một mục với `index=1` và `reason=BLANK_NAME`; input không bị sửa; output List không cho sửa. Đây là dữ liệu chẩn đoán **được trả theo hợp đồng**.

### Bài 16 — nguồn I/O và short-circuit

`Files.lines(path).filter(...).limit(10).toList()` có tự đóng file khi lấy đủ 10 dòng không?

**Đáp án:** không được dựa vào terminal để tự đóng Stream. Dùng:

```java
try (Stream<String> lines = Files.lines(path)) {
    return lines.filter(...).limit(10).toList();
}
```

Đây là **sơ đồ trong ngữ cảnh**: predicate `...` cần được thay bằng lambda cụ thể. `try-with-resources` thực hiện close khi thoát scope, kể cả khi terminal kết thúc sớm hoặc lỗi.

### Bài 17 — `onClose` có chạy ngay sau `count()`?

```java
Stream<String> stream = Stream.of("A", "B")
    .onClose(() -> System.out.println("closed"));

long n = stream.count();
```

**Câu hỏi:** có bảo đảm dòng “closed” xuất hiện không?

**Đáp án:** không. Handler của `onClose` chạy khi Stream được **đóng**; terminal `count()` không tự cam kết gọi `close()`. Cần `try-with-resources`/`close` rõ ràng khi Stream giữ tài nguyên.

### Bài 18 — log theo request trong parallel pipeline

Một log chỉ có `Thread.currentThread().getName()` nhưng hệ thống xử lý nhiều request trên một executor. Vì sao khó tái hiện một lỗi?

**Đáp án:** worker được chia sẻ giữa nhiều request và log xen kẽ; thread name không định danh giao dịch. Dùng request/correlation ID và stage cụ thể, context propagation đúng nếu phụ thuộc `ThreadLocal`, và không log dữ liệu nhạy cảm. Với thứ tự nghiệp vụ, dựa vào index/event sequence theo hợp đồng thay vì thứ tự dòng log.

### Bài 19 — `peek` có phải công cụ đo tốc độ tốt?

```java
long sum = IntStream.range(0, 1_000_000)
    .peek(System.out::println)
    .asLongStream()
    .sum();
```

**Đáp án:** không. Việc in mỗi phần tử có thể chiếm phần lớn thời gian, tạo contention và thay lịch thực thi. Nếu cần benchmark phép cộng, tách logging khỏi code đo, dùng JMH hoặc profiler phù hợp và tránh suy tỷ lệ tốc độ từ một lần chạy.

### Bài 20 — chọn phương án xử lý lỗi import

Một file import có 1.000 dòng, 20 dòng sai cấu trúc. Nghiệp vụ cần trả danh sách lỗi kèm index để người dùng sửa; chương trình hiện đang `peek(System.out::println)` khi gặp dữ liệu sai rồi bỏ qua.

**Đáp án:** tạo một **kiểu kết quả có cấu trúc** (ví dụ `Batch(accepted,rejected)`), giữ `Rejected(index,reason)` và assert `accepted.size()+rejected.size()==input.size()`. In log chỉ là **hỗ trợ chẩn đoán**, không phải API trả lỗi cho người dùng. Với dữ liệu nhạy cảm, không ghi toàn bộ raw line vào log.

### Bài 21 — giả định tương đương khi chuyển sang parallel

Một pipeline `stream().filter(...).map(...).toList()` được thay bằng `parallelStream().filter(...).map(...).toList()`. Các hàm đều pure, đầu vào là `List` bất biến. Có thể kỳ vọng cùng giá trị danh sách không?

**Đáp án:** nếu các hàm thuần và total trên miền hợp lệ, không có shared mutable state, `List` giữ encounter order, các intermediate operations giữ order và terminal `toList` thu kết quả theo encounter order, có thể kỳ vọng **cùng danh sách giá trị**. Nhưng không suy rằng tốc độ tăng hoặc log `peek` giữ thứ tự; phần thực thi có thể khác thread/scheduling và cần benchmark. Nếu map/reduce có số thực với grouping, lỗi hoặc hiệu ứng, cần phân tích thêm từng trường hợp.

### Bài 22 — chẩn đoán lỗi không được làm đổi kết quả

Một nhóm đề nghị thêm `peek(x -> expensiveRemoteLogger.log(x))` vào pipeline đang ổn định.

**Đáp án:** cần xem xét lại. Ghi log từ xa là I/O tốn chi phí, có thể thất bại, tạo áp lực tải và dữ liệu nhạy cảm; `peek` không bảo đảm gọi đều, nên không phù hợp cho nguồn observability bắt buộc. Nếu chỉ cần debug tạm thời, ưu tiên logging giới hạn ở ranh giới với level/sampling; nếu bắt buộc thu sự kiện, thiết kế event publisher ở shell có hợp đồng lỗi, buffering, retry và idempotency.

## 25. Checklist dùng `peek` và side effect chẩn đoán an toàn

### 25.1. Hiểu đường đi dữ liệu trước khi thêm debug

1. **Đã xác định đúng source, intermediate và terminal chưa?** `peek` không tự tiêu thụ Stream.
2. **Terminal cần kết quả gì?** Với `count` trên nguồn có size, mapper/peek có thể không cần chạy.
3. **Có `limit`, `findFirst`, `anyMatch` hoặc `takeWhile` không?** Short-circuit có thể bỏ phần lớn nguồn.
4. **`peek` đang ở trước hay sau `filter`?** Hai vị trí nhìn thấy các giai đoạn dữ liệu khác nhau.
5. **Có `sorted`, `distinct`, `unordered` hoặc parallel mode không?** Kết quả/trace có thể đổi thứ tự hoặc số phần tử.
6. **Nguồn có encounter order không?** Đừng tự suy order từ HashSet hay một stream cố tình unordered.
7. **Có thể kết thúc sớm hoặc bỏ giai đoạn không?** Không dựa vào callback như hợp đồng xử lý bắt buộc.

### 25.2. Phân biệt chẩn đoán và nghiệp vụ

8. **Callback `peek` có chỉ để quan sát tạm không?** Nếu không, nên đổi thiết kế.
9. **Có dùng `peek` để ghi audit, thanh toán, gửi message hoặc cập nhật DB không?** Hãy đưa các hiệu ứng này về application/adapter boundary.
10. **Có dùng counter trong `peek` làm metric chính xác không?** Dùng terminal count/Collector hoặc typed result.
11. **Có side effect ẩn trong `map`/`filter` không?** Chuyển từ `peek` sang intermediate khác không tạo bảo đảm thực thi.
12. **Có nhầm “đã log” với “đã commit” không?** Log không thay trạng thái transaction.
13. **Có phân biệt thiếu dữ liệu và lỗi hạ tầng không?** Không bắt lỗi rồi trả empty giả.
14. **Nếu cần exactly-once, đã có idempotency/transaction/outbox chưa?** Stream terminal không giải quyết crash/retry.

### 25.3. Tính đúng và khả năng suy luận

15. **Hàm xử lý có thuần và không can thiệp nguồn khi có thể không?** Ưu tiên immutable input/output.
16. **Có mutable alias hoặc shared state không?** Lambda capture final reference không chứng minh object immutable.
17. **Parallel pipeline có thread-safe không?** `ArrayList`/`HashMap` dùng chung trong callback là nguy cơ.
18. **Có yêu cầu order của action không?** `forEachOrdered` bảo vệ thứ tự terminal trên nguồn ordered, không bảo đảm mọi log trung gian.
19. **Callback chẩn đoán có thể ném lỗi không?** Nếu có, nó có thể làm thay đổi trạng thái pipeline và cách báo lỗi.
20. **Có định nghĩa được một kết quả chẩn đoán theo kiểu dữ liệu không?** Ví dụ `Batch(accepted,rejected)` dễ test hơn log.
21. **Có thể tách pipeline thành named snapshots để tìm lỗi không?** Chỉ materialize khi phù hợp ngân sách bộ nhớ.
22. **Có invariant test được không?** Ví dụ `accepted.size()+rejected.size()==input.size()`.

### 25.4. Observability và tài nguyên

23. **Có giới hạn số dòng log, level và sampling không?** `println` từng phần tử có thể làm nghẽn chương trình.
24. **Có log dữ liệu nhạy cảm không?** Ưu tiên ID, stage, mã lỗi và thống kê đã làm sạch.
25. **Có request/correlation ID không?** Không dựa vào thread name để nối sự kiện đa luồng.
26. **Có tính đến chi phí chuỗi và logging I/O khi benchmark không?** Đo algorithm riêng nếu mục tiêu là hiệu năng algorithm.
27. **Stream giữ file/cursor/connection có được đóng không?** Terminal không tự cam kết close; dùng `try-with-resources`.
28. **Có dùng `onClose` như lời hứa xử lý đủ mọi item không?** Đây là close handler, không phải terminal count.
29. **Nguồn có thể vô hạn không?** Cần giới hạn, cancellation và tránh output log vô hạn.
30. **Có log ở tầng sở hữu kết quả và lỗi thật không?** Application boundary thường phù hợp hơn `peek`.

### 25.5. Kiểm thử và bảo trì

31. **Test có assert kết quả miền thay vì stdout không?** Giá trị và invariant là nguồn sự thật.
32. **Test có phụ thuộc số lần `peek` chạy không?** Nếu có, cần sửa test hoặc thiết kế.
33. **Có test các nhánh ngắn mạch và lỗi không?** Input rỗng, giá trị sai, limit, failure và kết quả.
34. **Có xác minh input không bị sửa và output có contract bất biến đúng không?** Chú ý cả object con mutable.
35. **Test parallel có nhầm một lần chạy may mắn thành bằng chứng không có race không?** Xem lại ownership và đồng bộ.
36. **Sau khi xử lý bug, có gỡ debug `peek` không cần thiết không?** Giữ pipeline dễ đọc và giảm chi phí.
37. **Nếu giữ instrumentation, nó có contract được tài liệu hóa không?** Ghi rõ best-effort, sampling, không được dùng để xác nhận audit.

## 26. Kết luận: quan sát một phép tính khác với bảo đảm một hiệu ứng

`Stream.peek` có giá trị khi muốn **nhìn nhanh dữ liệu trung gian** ở một pipeline: giá trị nào xuất hiện sau filter, mapper có tạo kết quả bất thường hay một phần tử có hình dạng gì trước lúc sort. Nhưng nó là **intermediate operation lười**, và Stream được phép chỉ đánh giá các phần tử cần thiết để tạo kết quả cuối. `count()` có thể tối ưu bỏ traversal; các terminal short-circuit có thể dừng sớm; parallel stream có thể làm các callback chạy xen kẽ. Vì vậy **`peek` không phải cơ chế đáng tin để bảo đảm ghi audit, đếm nghiệp vụ hoặc thực hiện side effect bắt buộc**.

Khi mục tiêu là **dữ liệu**, dùng các phép biến đổi thuần như `map`/`filter` rồi tạo kết quả bằng `toList`, `reduce` hoặc `collect`. Khi mục tiêu là **thống kê**, trả số đếm/record có cấu trúc từ một Collector hoặc một vòng lặp có bộ đệm cục bộ. Khi mục tiêu là **thực hiện hiệu ứng**, đặt hành động tại một terminal/ranh giới nghiệp vụ có lỗi, thứ tự và idempotency được xác định; `forEach` vẫn không thay thế transaction. Khi mục tiêu là **debug**, có thể dùng `peek` tạm thời, breakpoint hoặc snapshot có tên, nhưng không để dấu vết chẩn đoán trở thành điều kiện để chương trình đúng.

Tư duy lập trình hàm giúp phân chia hai thế giới: **pure core** nhận dữ liệu và tạo kết quả có thể kiểm chứng; **imperative shell** chịu trách nhiệm I/O, log, metrics và quan sát trạng thái bên ngoài. Phân chia này không cấm logging hay mutation cục bộ. Nó làm rõ **điều gì là kết quả bắt buộc** và **điều gì chỉ là thông tin hỗ trợ chẩn đoán**, giúp code Java vừa dễ đọc, dễ gỡ lỗi, vừa giữ đúng hành vi khi runtime tối ưu hoặc thực thi song song.






