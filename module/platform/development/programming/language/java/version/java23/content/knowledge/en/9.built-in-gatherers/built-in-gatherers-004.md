# `Stream.gather()` và vị trí trong pipeline

Stream API có các phép toán quen thuộc như `filter()`, `map()` và `flatMap()`. Chúng phù hợp với nhiều thao tác biến đổi từng phần tử, nhưng khó biểu diễn trực tiếp những phép toán cần nhớ các phần tử trước đó, gom nhiều phần tử thành một nhóm, tạo kết quả tích lũy theo từng bước hoặc xử lý một số tác vụ đồng thời có giới hạn.

`Stream.gather()` bổ sung một điểm mở rộng cho pipeline. Phương thức này nhận một `Gatherer` và trả về một `Stream` mới. Gatherer có thể đọc nhiều phần tử đầu vào, giữ trạng thái nội bộ, phát ra không phần tử, một phần tử hoặc nhiều phần tử, và thực hiện công việc khi nguồn đầu vào kết thúc. Vì `gather()` là một phép toán trung gian, nó có thể nằm giữa các bước `filter()`, `map()` và phép toán trung gian khác trước khi pipeline đi đến terminal operation.

Trong Java 23, Stream Gatherers vẫn là Preview lần thứ hai theo JEP 473. Tính năng được chuẩn hóa trong Java 24 theo JEP 485. Trên JDK 24 trở lên, `Stream.gather()`, `Gatherer` và lớp `Gatherers` là API ổn định, không cần bật preview.

## 1. Vị trí của `gather()` trong Stream pipeline

Một Stream pipeline gồm ba phần:

1. **Source**: nguồn dữ liệu, ví dụ `Collection.stream()`, `Stream.of(...)` hoặc một stream được tạo từ file.
2. **Intermediate operations**: các phép toán trả về Stream mới, ví dụ `filter()`, `map()`, `sorted()` và `gather()`.
3. **Terminal operation**: phép toán bắt đầu xử lý và tạo kết quả cuối cùng, ví dụ `toList()`, `count()`, `reduce()` hoặc `forEach()`.

`gather()` nằm ở phần thứ hai. Nó nhận dữ liệu đã đi qua các bước upstream và chuyển kết quả của Gatherer cho các bước downstream.

Theo đặc tả API, `gather()` là một *stateful intermediate operation*: nó có thể cần trạng thái giữa các phần tử đầu vào để quyết định khi nào và phát ra dữ liệu gì. Điều này khác với `map()` thông thường, vốn thường biến đổi độc lập từng phần tử.

```text
Source
  |
  v
filter() / map() / các bước upstream
  |
  v
gather(Gatherer)       <- nhận T, phát ra R
  |
  v
map() / filter() / các bước downstream
  |
  v
Terminal operation
```

Chữ ký API có dạng:

```java
default <R> Stream<R> gather(Gatherer<? super T, ?, R> gatherer)
```

Nếu Stream trước `gather()` có kiểu phần tử `T`, Gatherer nhận các phần tử kiểu `T` và tạo ra một Stream mới có kiểu phần tử `R`. Vì vậy, kiểu dữ liệu của pipeline có thể thay đổi tại vị trí `gather()`.

`gather()` được khai báo trên `Stream<T>`. Các primitive stream như `IntStream`, `LongStream` và `DoubleStream` không có phương thức này trực tiếp. Nếu cần dùng Gatherer với primitive stream, có thể chuyển sang object stream bằng `boxed()` rồi tiếp tục pipeline:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

List<List<Integer>> pairs = IntStream.of(1, 2, 3, 4)
        .boxed()
        .gather(Gatherers.windowFixed(2))
        .toList();
```

Ví dụ, `windowFixed(2)` biến `Stream<Integer>` thành `Stream<List<Integer>>`: mỗi phần tử đầu ra là một nhóm số nguyên thay vì một số nguyên riêng lẻ.

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowFixed(2))
        .toList();

System.out.println(batches);
```

Kết quả:

```text
[[1, 2], [3, 4], [5, 6]]
```

Sau `gather()`, các phép toán tiếp theo nhận một `List<Integer>` ở mỗi lượt. Chẳng hạn, có thể tính tổng từng nhóm:

```java
List<Integer> batchTotals = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowFixed(2))
        .map(batch -> batch.stream()
                .mapToInt(Integer::intValue)
                .sum())
        .toList();

System.out.println(batchTotals);
```

Kết quả:

```text
[3, 7, 11]
```

Đây là điểm khác biệt quan trọng: `gather()` không kết thúc pipeline bằng một giá trị tổng hợp. Nó tạo ra một Stream mới để các phép toán phía sau tiếp tục xử lý.

## 2. Vì sao vị trí của `gather()` làm thay đổi kết quả?

Các bước trong pipeline được áp dụng theo thứ tự. Một Gatherer chỉ nhận những phần tử mà các bước upstream đã chuyển đến nó. Khi chuyển `filter()` từ trước sang sau `gather()`, tập dữ liệu mà Gatherer gom nhóm sẽ thay đổi.

### Lọc trước, sau đó mới gom nhóm

```java
List<List<Integer>> result = Stream.of(1, 2, 3, 4, 5, 6)
        .filter(number -> number % 2 == 0)
        .gather(Gatherers.windowFixed(2))
        .toList();

System.out.println(result);
```

Luồng xử lý:

```text
[1, 2, 3, 4, 5, 6]
       |
       v filter số chẵn
[2, 4, 6]
       |
       v windowFixed(2)
[[2, 4], [6]]
```

Kết quả là `[[2, 4], [6]]`. Phần tử cuối tạo thành một cửa sổ chưa đủ kích thước nhưng vẫn được phát ra.

### Gom nhóm trước, sau đó mới lọc trong từng nhóm

```java
List<List<Integer>> result = Stream.of(1, 2, 3, 4, 5, 6)
        .gather(Gatherers.windowFixed(2))
        .map(batch -> batch.stream()
                .filter(number -> number % 2 == 0)
                .toList())
        .toList();

System.out.println(result);
```

Kết quả:

```text
[[2], [4], [6]]
```

Ở đây Gatherer nhận đủ sáu phần tử và tạo ba cửa sổ trước. `map()` phía sau mới lọc các số trong từng cửa sổ. Hai pipeline dùng cùng một phép lọc và cùng một Gatherer, nhưng ý nghĩa khác nhau vì vị trí của chúng khác nhau.

Khi thiết kế pipeline, hãy xác định Gatherer cần xử lý dữ liệu thô, dữ liệu đã lọc hay dữ liệu đã chuyển đổi. Quyết định này ảnh hưởng trực tiếp đến ranh giới nhóm, trạng thái tích lũy và số lượng phần tử đầu ra.

## 3. `Gatherer` và `Gatherers` khác nhau thế nào?

`Gatherer<T, A, R>` là interface mô tả một phép toán trung gian. Ba tham số kiểu có ý nghĩa như sau:

| Tham số | Ý nghĩa |
| --- | --- |
| `T` | Kiểu phần tử đầu vào mà Gatherer nhận |
| `A` | Kiểu trạng thái nội bộ mà Gatherer có thể dùng để nhớ dữ liệu giữa các lần xử lý |
| `R` | Kiểu phần tử đầu ra được chuyển xuống pipeline |

Một Gatherer có thể được xây dựng từ bốn thành phần:

- `initializer()`: tạo trạng thái ban đầu cho một lần thực thi.
- `integrator()`: nhận từng phần tử đầu vào, cập nhật trạng thái và có thể phát dữ liệu xuống downstream.
- `combiner()`: kết hợp hai trạng thái trung gian khi phép toán hỗ trợ xử lý song song.
- `finisher()`: thực hiện hành động cuối khi upstream kết thúc, có thể phát thêm kết quả từ trạng thái còn lại.

Không phải Gatherer nào cũng cần tự cài đặt cả bốn thành phần. Các phương thức factory của `Gatherer` cung cấp cách tạo Gatherer từ những thành phần cần thiết. Nếu chỉ cần các phép toán phổ biến, hãy ưu tiên những triển khai có sẵn trong lớp `Gatherers`.

`Gatherers` là lớp tiện ích chứa các factory method tạo Gatherer có sẵn. Trong JDK 26, lớp này cung cấp năm phép toán: `windowFixed()`, `windowSliding()`, `fold()`, `scan()` và `mapConcurrent()`.

## 4. Các Gatherer có sẵn trong JDK hiện đại

### `windowFixed(int windowSize)` — gom nhóm theo cửa sổ cố định

`windowFixed()` chia các phần tử theo từng nhóm liên tiếp có kích thước cố định. Các nhóm không chồng lấn lên nhau. Nếu nguồn không có phần tử thì không có cửa sổ nào được tạo. Nếu số phần tử cuối cùng không đủ kích thước cửa sổ, nhóm cuối vẫn được phát ra với số phần tử còn lại.

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowFixed(3))
        .toList();

System.out.println(windows);
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

Ứng dụng thường gặp:

- Chia danh sách thành các lô nhỏ để gửi theo batch.
- Tổng hợp số liệu theo từng nhóm bản ghi liên tiếp.
- Chia dữ liệu thành từng phần để xử lý hoặc hiển thị theo trang.

Tham số `windowSize` phải lớn hơn hoặc bằng 1; nếu nhỏ hơn 1, API ném `IllegalArgumentException`. Các danh sách cửa sổ trả về là không thể sửa đổi (*unmodifiable*). Không nên giả định kiểu triển khai cụ thể của các danh sách này.

API cũng lưu ý rằng các cửa sổ có thể được cấp phát liền kề và sớm trong quá trình đánh giá. Chọn kích thước cửa sổ rất lớn có thể làm tăng đáng kể bộ nhớ sử dụng.

### `windowSliding(int windowSize)` — gom nhóm theo cửa sổ trượt

`windowSliding()` tạo các cửa sổ có phần tử chồng lấn. Sau mỗi cửa sổ, phần tử cũ nhất bị loại bỏ và phần tử tiếp theo được thêm vào.

```java
List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
        .gather(Gatherers.windowSliding(3))
        .toList();

System.out.println(windows);
```

Kết quả:

```text
[[1, 2, 3],
 [2, 3, 4],
 [3, 4, 5],
 [4, 5, 6],
 [5, 6, 7],
 [6, 7, 8]]
```

Khác với cửa sổ cố định, cửa sổ trượt phù hợp khi mỗi kết quả phụ thuộc vào một vùng dữ liệu liên tiếp có độ dài cố định:

- Tính trung bình trượt của chuỗi số liệu.
- Phát hiện xu hướng trong một số lượng sự kiện gần nhất.
- So sánh các nhóm bản ghi liền kề.

Nếu số phần tử của nguồn nhỏ hơn `windowSize`, Gatherer chỉ tạo một cửa sổ chứa tất cả phần tử của nguồn. Nếu nguồn rỗng, không tạo cửa sổ. Danh sách đầu ra cũng là danh sách không thể sửa đổi. Việc chọn cửa sổ quá lớn có thể làm tăng lượng bộ nhớ sử dụng trong thời gian đánh giá pipeline.

### `scan(Supplier<R> initial, BiFunction<R, T, R> scanner)` — phát ra kết quả tích lũy từng bước

`scan()` thực hiện *prefix scan*: sau mỗi phần tử đầu vào, Gatherer cập nhật giá trị tích lũy rồi phát giá trị mới xuống downstream. Khác với `reduce()`, nó giữ lại các kết quả trung gian thay vì chỉ trả về kết quả cuối.

```java
List<Integer> runningTotals = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();

System.out.println(runningTotals);
```

Kết quả:

```text
[5, 8, 10, 14]
```

Giá trị `0` là trạng thái ban đầu, không được phát ra như một phần tử riêng. Mỗi đầu vào tạo ra một giá trị tích lũy mới.

`scan()` phù hợp với:

- Tính tổng lũy kế theo thời gian.
- Tính số dư sau từng giao dịch.
- Tạo chuỗi trạng thái hoặc giá trị tích lũy để hiển thị tiến trình.

### `fold(Supplier<R> initial, BiFunction<R, T, R> folder)` — gấp toàn bộ nguồn thành một kết quả

`fold()` tích lũy các phần tử theo thứ tự gặp được thành một kết quả cuối cùng. Nếu xử lý không phát sinh ngoại lệ, Gatherer này chỉ phát ra một phần tử. Đây là phép toán phù hợp khi cần một phép gộp phụ thuộc thứ tự hoặc không có hàm kết hợp trạng thái thích hợp cho xử lý song song.

```java
List<Integer> folded = Stream.of(5, 3, 2, 4)
        .gather(Gatherers.fold(() -> 0, Integer::sum))
        .toList();

System.out.println(folded);
```

Kết quả:

```text
[14]
```

So sánh `scan()` và `fold()`:

| Đặc điểm | `scan()` | `fold()` |
| --- | --- | --- |
| Cập nhật trạng thái sau mỗi phần tử | Có | Có |
| Phát kết quả sau mỗi phần tử | Có | Không |
| Số phần tử đầu ra thông thường | Một kết quả cho mỗi đầu vào | Một kết quả cuối cùng |
| Mục đích | Theo dõi các giá trị tích lũy trung gian | Tạo một giá trị gộp cuối cùng |

`fold()` vẫn là phép toán trung gian: kết quả của nó là một Stream có thể tiếp tục đi qua `map()`, `filter()` hoặc terminal operation. Nếu chỉ cần giá trị cuối cùng và không cần tiếp tục pipeline, `reduce()` có thể là lựa chọn trực tiếp hơn.

### `mapConcurrent(int maxConcurrency, Function<T, R> mapper)` — biến đổi nhiều phần tử đồng thời

`mapConcurrent()` áp dụng hàm `mapper` cho các phần tử đầu vào với mức đồng thời tối đa do `maxConcurrency` chỉ định. API sử dụng virtual threads và giữ thứ tự kết quả theo thứ tự gặp của Stream.

```java
List<ProductDetails> details = productIds.stream()
        .gather(Gatherers.mapConcurrent(4, this::loadProductDetails))
        .toList();
```

Ví dụ này cho phép tối đa bốn thao tác tải chi tiết sản phẩm diễn ra đồng thời. Các kết quả vẫn được chuyển xuống pipeline theo thứ tự của `productIds`.

`mapConcurrent()` hữu ích khi mỗi phần tử cần thực hiện một thao tác độc lập, thường là gọi dịch vụ hoặc I/O có thời gian chờ. Tham số `maxConcurrency` phải ít nhất là 1. Việc giới hạn số tác vụ đồng thời giúp kiểm soát áp lực lên dịch vụ bên ngoài hoặc cơ sở dữ liệu.

Không nên nhầm `mapConcurrent()` với `parallelStream()`:

- `mapConcurrent()` thực hiện mapper đồng thời bằng virtual threads với giới hạn số tác vụ cụ thể và giữ thứ tự đầu ra.
- `parallelStream()` chia việc thực thi pipeline cho cơ chế xử lý song song của Stream; không có nghĩa là mỗi mapper được chạy bằng virtual thread.
- `mapConcurrent()` không tự làm một phép tính CPU-bound trở nên nhanh hơn; lợi ích rõ hơn khi mapper có thời gian chờ I/O.

Nếu downstream không còn cần kết quả, các tác vụ đang chạy sẽ được thử hủy theo cơ chế best-effort. Không nên xem việc hủy này là bảo đảm rằng mọi tác vụ bên ngoài đã dừng ngay lập tức.

## 5. Kết hợp nhiều Gatherer trong một pipeline

Một Gatherer có thể được kết hợp với Gatherer khác bằng `andThen()`. Gatherer thứ hai nhận đầu ra của Gatherer thứ nhất. Cách viết này giúp thể hiện một chuỗi biến đổi như một phép toán trung gian có thể tái sử dụng.

Ví dụ: tính tổng lũy kế, sau đó gom các tổng thành từng nhóm hai kết quả.

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> groupedTotals = Stream.of(1, 2, 3, 4, 5)
        .gather(
                Gatherers.scan(() -> 0, Integer::sum)
                        .andThen(Gatherers.windowFixed(2))
        )
        .toList();

System.out.println(groupedTotals);
```

Kết quả:

```text
[[1, 3], [6, 10], [15]]
```

Có thể viết cùng logic bằng hai lần gọi `gather()` liên tiếp:

```java
Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .gather(Gatherers.windowFixed(2))
        .toList();
```

Hai cách viết có cùng ý nghĩa. Việc triển khai Stream có thể hợp nhất các lần gọi `gather()` liên tiếp thành một thao tác kết hợp, nhưng API không yêu cầu mọi implementation phải thực hiện tối ưu này.

## 6. `gather()` là intermediate operation: tính lười và short-circuit

Giống các intermediate operation khác, `gather()` không tự tiêu thụ nguồn ngay khi được gọi. Pipeline chỉ bắt đầu xử lý khi một terminal operation được gọi. Điều này cho phép kết hợp Gatherer với các bước downstream như `limit()`, `findFirst()` hoặc `findAny()`.

Một Gatherer có thể giữ dữ liệu tạm thời trước khi phát kết quả. Ví dụ, `windowFixed(3)` cần nhận đủ ba phần tử để tạo một cửa sổ hoàn chỉnh, ngoại trừ cửa sổ cuối cùng khi nguồn kết thúc. Vì vậy, phần tử đầu vào không nhất thiết tạo ra một phần tử đầu ra ngay lập tức.

Một số Gatherer còn có thể short-circuit: integrator báo rằng không cần xử lý thêm đầu vào. Điều này hữu ích khi biến một nguồn vô hạn thành một luồng hữu hạn hoặc khi kết quả cần thiết đã được tìm thấy. Tuy nhiên, không phải mọi Gatherer đều short-circuit theo cùng cách; cần xét hành vi cụ thể của Gatherer đang dùng và terminal operation ở cuối pipeline.

Ví dụ với cửa sổ cố định:

```java
List<List<Integer>> firstTwoBatches = Stream.iterate(1, number -> number + 1)
        .gather(Gatherers.windowFixed(3))
        .limit(2)
        .toList();

System.out.println(firstTwoBatches);
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6]]
```

Pipeline chỉ cần tạo hai cửa sổ để đáp ứng `limit(2)`. Nguồn vô hạn không cần được tiêu thụ hết.

Riêng `fold()` chỉ phát kết quả sau khi đã xử lý xong upstream. Vì vậy, đặt `limit(1)` sau `fold()` không có nghĩa là chỉ xử lý một phần tử đầu vào; Gatherer vẫn cần hoàn tất phép gộp để tạo kết quả duy nhất.

## 7. Xử lý song song và trạng thái Gatherer

`Stream.gather()` giữ chế độ thực thi của Stream đầu vào. Tuy nhiên, việc pipeline có thể thực sự xử lý Gatherer song song còn phụ thuộc vào khả năng kết hợp trạng thái của Gatherer đó.

Với Gatherer tự xây dựng:

- `initializer()` tạo trạng thái riêng cho mỗi phần xử lý.
- `integrator()` xử lý các phần tử trong một phần dữ liệu và cập nhật trạng thái tương ứng.
- `combiner()` phải kết hợp hai trạng thái một cách đúng đắn nếu muốn hỗ trợ xử lý song song.
- `finisher()` hoàn tất trạng thái sau khi dữ liệu đã được xử lý.

Nếu Gatherer sử dụng combiner mặc định, nó chỉ được đánh giá tuần tự. Gọi `.parallel()` trên Stream không tự tạo ra combiner đúng cho Gatherer. Việc thiết kế combiner sai có thể làm mất thứ tự, gộp sai trạng thái hoặc tạo kết quả không tương đương với xử lý tuần tự.

Đối với Gatherer có trạng thái mutable như `ArrayList`, thư viện quản lý các trạng thái riêng biệt khi phân vùng dữ liệu và kết hợp chúng theo hợp đồng của Gatherer. Không cần tự chia sẻ cùng một state mutable giữa các luồng. Không được giữ hoặc đưa tham chiếu đến state hoặc `Gatherer.Downstream` ra ngoài thời gian gọi các hàm tương ứng.

`mapConcurrent()` là trường hợp riêng: nó quản lý các mapper chạy đồng thời bằng virtual threads và giới hạn số tác vụ, đồng thời giữ thứ tự kết quả. Không cần thêm `.parallel()` chỉ để kích hoạt mức đồng thời của mapper này.

## 8. Khi nào nên dùng Gatherer có sẵn?

| Nhu cầu | API phù hợp |
| --- | --- |
| Chia dữ liệu thành nhóm không chồng lấn | `Gatherers.windowFixed(size)` |
| Tạo các nhóm có phần tử chồng lấn | `Gatherers.windowSliding(size)` |
| Tính giá trị tích lũy sau từng phần tử | `Gatherers.scan(initial, scanner)` |
| Gộp toàn bộ nguồn thành một kết quả theo thứ tự | `Gatherers.fold(initial, folder)` |
| Chạy mapper đồng thời với giới hạn số tác vụ | `Gatherers.mapConcurrent(maxConcurrency, mapper)` |
| Cần phép toán trung gian riêng mà các API trên không đáp ứng | Tạo một `Gatherer` tùy chỉnh |

Trước khi viết Gatherer tùy chỉnh, hãy kiểm tra xem `filter()`, `map()`, `flatMap()`, `mapMulti()`, `reduce()` hoặc `collect()` đã đáp ứng được nhu cầu hay chưa. Gatherer có giá trị khi logic cần trạng thái giữa các phần tử, biến đổi nhiều phần tử thành nhiều phần tử, gom nhóm, short-circuit hoặc cần một bước trung gian chuyên biệt có thể kết hợp vào pipeline.

## 9. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 461 | Preview lần đầu của Stream Gatherers |
| Java 23 | JEP 473 | Preview lần thứ hai |
| Java 24 | JEP 485 | Tính năng chính thức, API ổn định |
| Java 25 trở lên | — | Tiếp tục sử dụng API ổn định, không cần bật preview |

Nếu cần thử nghiệm bằng JDK 23, phải bật preview khi biên dịch và chạy:

```shell
javac --enable-preview --release 23 Main.java
java --enable-preview Main
```

Với JDK 24 trở lên, dùng API ổn định mà không bật preview:

```shell
javac Main.java
java Main
```

Các ví dụ hiện đại nên dùng API đã chuẩn hóa từ Java 24. Không sao chép hướng dẫn preview của Java 23 vào dự án mới nếu dự án đang dùng JDK 24 trở lên.

## Tài liệu tham khảo

- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — trạng thái preview lần thứ hai trong Java 23.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — đặc tả chính thức trong Java 24.
- [Stream (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html) — chữ ký, vị trí và đặc tính stateful intermediate operation của `Stream.gather()`.
- [Gatherer (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html) — mô hình `T`, `A`, `R`, các hàm initializer, integrator, combiner, finisher và cách kết hợp Gatherer.
- [Gatherers (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html) — đặc tả năm Gatherer có sẵn và các giới hạn của từng phép toán.
