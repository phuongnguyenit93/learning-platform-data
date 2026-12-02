# Sinh các giá trị tích lũy bằng `Gatherers.scan`

`Gatherers.scan()` tạo ra một chuỗi kết quả tích lũy theo từng phần tử của Stream. Với mỗi phần tử đầu vào, hàm scanner nhận giá trị tích lũy hiện tại và phần tử mới, tính giá trị tiếp theo rồi phát giá trị đó xuống các bước sau của pipeline. Kết quả vì thế chứa toàn bộ các *prefix* (tiền tố) của phép tích lũy, thay vì chỉ chứa kết quả cuối cùng.

Ví dụ, với đầu vào `1, 2, 3, 4, 5` và giá trị ban đầu `0`, phép cộng tạo ra `1, 3, 6, 10, 15`. Đây là cách biểu diễn gọn cho running total, số dư sau từng giao dịch, tổng điểm theo thời gian hoặc trạng thái tích lũy khác.

## Trạng thái và phiên bản

Stream Gatherers được giới thiệu qua các bản preview trước khi trở thành API ổn định:

| Phiên bản Java | JEP | Trạng thái |
|---|---|---|
| Java 22 | JEP 461 — Stream Gatherers | Preview lần đầu |
| Java 23 | JEP 473 — Stream Gatherers | Preview lần thứ hai |
| Java 24 | JEP 485 — Stream Gatherers | Chính thức, không còn preview |
| Java 25, 26 và 27 | — | API ổn định được kế thừa từ Java 24 |

`Gatherers` và `Stream.gather()` thuộc module `java.base`, package `java.util.stream`; API `Gatherers` có từ Java 24. Vì vậy, mã dùng `Gatherers.scan()` cần JDK 24 trở lên. Trên JDK 24+, không cần `--enable-preview` cho Stream Gatherers. Java 23 chỉ có phiên bản preview; không nên dùng tùy chọn preview của JDK 23 cho dự án hiện đại khi API đã được hoàn tất.

## `scan()` là gì?

`scan()` là một built-in gatherer thực hiện *prefix scan* (phép tích lũy tiền tố). Nó nhận một giá trị khởi đầu và một hàm kết hợp. Sau mỗi phần tử đầu vào, hàm kết hợp được gọi với trạng thái tích lũy hiện tại và phần tử đó; kết quả trả về trở thành trạng thái mới và được phát xuống downstream.

Chữ ký API:

```java
public static <T, R> Gatherer<T, ?, R> scan(
        Supplier<R> initial,
        BiFunction<? super R, ? super T, ? extends R> scanner)
```

Ý nghĩa các kiểu:

- `T`: kiểu của phần tử đầu vào.
- `R`: kiểu của trạng thái tích lũy và cũng là kiểu phần tử đầu ra.
- `Supplier<R> initial`: cung cấp trạng thái ban đầu cho một lần thực thi gatherer.
- `BiFunction<? super R, ? super T, ? extends R> scanner`: nhận trạng thái hiện tại và phần tử đầu vào tiếp theo, rồi trả về trạng thái mới.

Hai tham số `initial` và `scanner` phải khác `null`; nếu truyền `null`, phương thức ném `NullPointerException`.

`T` và `R` không cần giống nhau. Ví dụ, một Stream chứa `Integer` có thể dùng `scan()` để tạo ra các tiền tố kiểu `String`, hoặc dùng `Transaction` để tạo ra các số dư kiểu `BigDecimal`.

## Cách `scan()` tạo ra từng giá trị

Giả sử đầu vào là `[1, 2, 3, 4, 5]`, giá trị ban đầu là `0`, scanner là phép cộng:

```java
Gatherers.scan(() -> 0, Integer::sum)
```

Quá trình tích lũy:

| Lần xử lý | Trạng thái trước đó | Phần tử mới | Kết quả phát ra |
|---:|---:|---:|---:|
| 1 | 0 | 1 | 1 |
| 2 | 1 | 2 | 3 |
| 3 | 3 | 3 | 6 |
| 4 | 6 | 4 | 10 |
| 5 | 10 | 5 | 15 |

Kết quả là `[1, 3, 6, 10, 15]`. Có thể mô tả tổng quát như sau:

\[
r_0 = initial()
\]
\[
r_i = scanner(r_{i-1}, t_i), \quad i = 1, 2, \ldots, n
\]

Các giá trị được phát ra là `r1` đến `rn` theo thứ tự encounter order. Với một lần xử lý đầy đủ, mỗi phần tử đầu vào tạo ra một phần tử đầu ra. `r0` chỉ là trạng thái khởi tạo, không phải một phần tử đầu ra riêng; nếu downstream short-circuit, Stream có thể chỉ yêu cầu một phần đầu vào.

## Ví dụ cơ bản: tổng tích lũy

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class RunningTotal {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println(totals);
    }
}
```

Kết quả:

```text
[1, 3, 6, 10, 15]
```

Ở đây `Stream.gather()` là stateful intermediate operation: nó trả về một Stream mới để có thể tiếp tục nối `map()`, `filter()` hoặc terminal operation như `toList()`. `scan()` không tự tiêu thụ toàn bộ dữ liệu tại thời điểm khai báo pipeline; Stream vẫn giữ tính lazy và bắt đầu xử lý khi terminal operation được gọi.

## Ví dụ thực tế: số dư tài khoản sau từng giao dịch

Giả sử mỗi giao dịch có số tiền dương khi nạp và âm khi rút. Ta muốn tạo danh sách số dư sau mỗi giao dịch, bắt đầu từ số dư đầu kỳ.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Gatherers;

record Transaction(String reference, BigDecimal amount) { }

public class RunningBalance {
    public static void main(String[] args) {
        BigDecimal openingBalance = new BigDecimal("100.00");

        List<Transaction> transactions = List.of(
                new Transaction("deposit-01", new BigDecimal("20.00")),
                new Transaction("withdraw-02", new BigDecimal("-15.00")),
                new Transaction("deposit-03", new BigDecimal("7.00"))
        );

        List<BigDecimal> balances = transactions.stream()
                .gather(Gatherers.scan(
                        () -> openingBalance,
                        (currentBalance, transaction) ->
                                currentBalance.add(transaction.amount())
                ))
                .toList();

        System.out.println(balances);
    }
}
```

Kết quả:

```text
[120.00, 105.00, 112.00]
```

`BigDecimal` là immutable, nên mỗi lần `add()` trả về một giá trị mới và không sửa số dư trước đó. Đây là kiểu accumulator thuận tiện cho ví dụ tiền tệ. Trong ứng dụng thực tế, cần xác định rõ quy tắc scale, rounding và kiểm tra dữ liệu giao dịch tại ranh giới nghiệp vụ.

Nếu cần đưa cả số dư đầu kỳ vào danh sách kết quả, hãy thêm nó một cách tường minh:

```java
import java.util.stream.Stream;

List<BigDecimal> balancesIncludingOpening = Stream.concat(
        Stream.of(openingBalance),
        transactions.stream().gather(Gatherers.scan(
                () -> openingBalance,
                (balance, transaction) -> balance.add(transaction.amount())
        ))
).toList();
```

Danh sách khi đó bắt đầu bằng `100.00`, tiếp theo là `120.00`, `105.00` và `112.00`.

## Dùng accumulator có kiểu khác kiểu đầu vào

`scan()` không chỉ cộng số. Ví dụ sau chuyển các chữ số thành chuỗi tiền tố:

```java
List<String> prefixes = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.scan(
                () -> "",
                (text, digit) -> text + digit
        ))
        .toList();
```

Kết quả:

```text
[1, 12, 123, 1234, 12345]
```

Input có kiểu `Integer`, còn accumulator và output có kiểu `String`. Cách dùng này hữu ích khi muốn biến một chuỗi sự kiện thành các trạng thái mô tả, tạo mã định danh tăng dần hoặc ghép dữ liệu theo từng bước.

## Phân biệt `scan()`, `fold()` và `reduce()`

Ba cách này có thể dùng cùng một hàm cộng, nhưng hình dạng kết quả khác nhau:

| Cách làm | Loại thao tác | Kết quả với `[1, 2, 3, 4]` và giá trị đầu `0` |
|---|---|---|
| `Gatherers.scan(() -> 0, Integer::sum)` | Intermediate gatherer | `[1, 3, 6, 10]` |
| `Gatherers.fold(() -> 0, Integer::sum)` | Gatherer tích lũy và chỉ phát kết quả cuối | Một phần tử `10` trong Stream kết quả |
| `Stream.reduce(0, Integer::sum)` | Terminal reduction | Giá trị `10` |

Chọn `scan()` khi cần tất cả trạng thái trung gian. Chọn `reduce()` khi chỉ cần một giá trị cuối cùng và phép reduction phù hợp với quy tắc kết hợp của Stream. `fold()` là một lựa chọn gatherer cho phép tích lũy có thứ tự và phát một kết quả; nó không thay thế `scan()` khi cần từng prefix.

Một khác biệt dễ bỏ sót là `scan()` không phát giá trị khởi tạo. Với Stream rỗng, không có phần tử đầu vào để scanner chạy, vì vậy kết quả của `scan()` cũng là Stream rỗng. Nếu nghiệp vụ cần hiển thị trạng thái đầu tiên, hãy thêm nó như một phần tử riêng, như ví dụ số dư ở trên.

## Kết hợp `scan()` với các thao tác Stream khác

Vì `scan()` trả về Stream, có thể nối thêm các thao tác để lọc hoặc biến đổi những giá trị tích lũy.

### Lọc sau khi tích lũy

```java
List<Integer> milestones = Stream.of(2, -1, 3, 4)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .filter(total -> total >= 3)
        .toList();
```

Các prefix là `[2, 1, 4, 8]`; kết quả sau lọc là `[4, 8]`. Điều kiện `filter()` ở đây xét số tổng sau mỗi phần tử, không xét riêng phần tử đầu vào.

### Lọc đầu vào trước khi tích lũy

```java
List<Integer> positiveTotals = Stream.of(2, -1, 3, 4)
        .filter(value -> value > 0)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();
```

Các phần tử `-1` bị loại trước khi scanner chạy; kết quả là `[2, 5, 9]`. Thứ tự `filter()` và `gather()` vì vậy làm thay đổi ý nghĩa nghiệp vụ:

- `filter().gather(scan())`: chỉ tích lũy những phần tử vượt qua điều kiện.
- `gather(scan()).filter()`: tích lũy tất cả phần tử, sau đó lọc các trạng thái đã tạo.

## Lưu ý quan trọng về đối tượng accumulator mutable

Scanner có thể trả về cùng một đối tượng mutable sau khi sửa nó, nhưng các phần tử được phát xuống downstream là tham chiếu đến đối tượng đó. Nếu `toList()` lưu nhiều lần cùng một tham chiếu, danh sách có thể chứa nhiều phần tử cùng trỏ đến trạng thái cuối cùng thay vì các snapshot độc lập.

Ví dụ dễ gây lỗi:

```java
List<List<Integer>> prefixes = Stream.of(1, 2, 3)
        .gather(Gatherers.scan(
                () -> new java.util.ArrayList<Integer>(),
                (current, value) -> {
                    current.add(value);
                    return current;
                }
        ))
        .toList();
```

Mỗi lần scanner trả về đúng một `ArrayList` đã bị sửa. Các phần tử trong `prefixes` vì vậy có thể cùng tham chiếu đến một list; sau khi xử lý xong, chúng đều thể hiện `[1, 2, 3]`, không phải ba snapshot `[1]`, `[1, 2]`, `[1, 2, 3]`.

Nếu cần lưu snapshot, hãy tạo accumulator mới ở mỗi bước và phát một giá trị không bị sửa ở các bước sau:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

List<List<Integer>> prefixes = Stream.of(1, 2, 3)
        .gather(Gatherers.scan(
                () -> List.<Integer>of(),
                (current, value) -> {
                    var next = new ArrayList<>(current);
                    next.add(value);
                    return List.copyOf(next);
                }
        ))
        .toList();
```

Kết quả là `[[1], [1, 2], [1, 2, 3]]`. Ví dụ này ưu tiên snapshot bất biến để minh họa tính đúng đắn; việc sao chép toàn bộ prefix ở mỗi bước có thể tốn tổng thời gian và bộ nhớ bậc hai khi dữ liệu lớn. Với dữ liệu lớn, hãy cân nhắc chỉ phát giá trị tổng hợp bất biến, hoặc thiết kế một downstream tiêu thụ snapshot ngay mà không lưu toàn bộ lịch sử.

`Supplier` cũng cần tạo trạng thái riêng cho mỗi lần thực thi. Tránh trả về một mutable singleton dùng chung từ supplier, vì điều đó có thể làm rò rỉ trạng thái giữa các lần chạy pipeline.

## Thứ tự và khả năng chạy song song

Prefix scan phụ thuộc vào kết quả của phần tử trước. `Gatherers.scan()` được triển khai như một gatherer tuần tự (`Gatherer.ofSequential`); nó không có combiner để hợp nhất các trạng thái prefix từ nhiều partition. Vì vậy, không nên kỳ vọng thêm `.parallel()` sẽ làm riêng bước `scan()` chạy song song.

```java
List<Integer> totals = Stream.of(1, 2, 3, 4, 5)
        .parallel()
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();
```

Đoạn mã vẫn hợp lệ, nhưng bản thân gatherer `scan` là tuần tự. Các bước khác trong pipeline có thể có cách thực thi song song riêng theo quy tắc của Stream, nhưng không nên xem `scan()` là một parallel prefix-sum operation.

Nếu nguồn có encounter order, ví dụ `List.stream()`, các prefix được tính theo thứ tự đó. Tránh gọi `unordered()` trước `scan()` nếu kết quả cần phản ánh thứ tự nghiệp vụ. Nếu chỉ cần tổng cuối cùng, `mapToInt(...).sum()` hoặc `reduce()` có thể phù hợp hơn và tận dụng reduction song song khi phép kết hợp thỏa điều kiện.

## Khi nào nên dùng `scan()`?

| Nhu cầu | Cách dùng phù hợp |
|---|---|
| Tổng doanh thu sau từng giao dịch | `scan()` với accumulator `BigDecimal` |
| Số dư tài khoản sau từng biến động | `scan()` với số dư đầu kỳ |
| Điểm số tích lũy theo lượt | `scan()` với accumulator số nguyên |
| Tạo chuỗi tiền tố hoặc trạng thái mô tả theo từng sự kiện | `scan()` với accumulator `String` hoặc record bất biến |
| Chỉ cần tổng hoặc một kết quả cuối | `reduce()`, `sum()` hoặc `fold()` tùy trường hợp |
| Trung bình/trung vị của một cửa sổ gần nhất | Xem xét `Gatherers.windowSliding()` hoặc gatherer chuyên biệt; `scan()` là tích lũy từ đầu luồng, không phải cửa sổ trượt |

## Biên dịch và chạy

Ví dụ trong bài dùng Stream Gatherers đã ổn định từ Java 24. Có thể biên dịch bằng JDK 24 trở lên:

```bash
javac --release 24 RunningTotal.java
java RunningTotal
```

Không cần `--enable-preview`. Nếu dự án đặt mức tương thích cao hơn, hãy thay `24` bằng mức `--release` phù hợp với JDK đích.

## Tài liệu tham khảo

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — hoàn tất Gatherer API trong Java 24.
- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — chữ ký và hành vi của `scan()`, `fold()` cùng các built-in gatherers khác.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — mô hình initializer, integrator, combiner, finisher và ví dụ prefix scan tuần tự.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `Stream.gather()` là stateful intermediate operation.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — preview lần đầu trong Java 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — preview lần thứ hai trong Java 23.
