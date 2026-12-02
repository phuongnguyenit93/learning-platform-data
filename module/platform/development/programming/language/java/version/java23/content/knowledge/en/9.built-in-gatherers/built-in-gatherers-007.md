# Gatherer có sẵn

## Tích lũy kết quả bằng `Gatherers.fold`

`Gatherers.fold` là một built-in gatherer của Java Streams, dùng để đọc các phần tử theo thứ tự và tích lũy chúng thành một kết quả cuối cùng. API này đã ổn định từ **Java 24** theo [JEP 485](https://openjdk.org/jeps/485), vì vậy có thể dùng trên JDK 24 trở lên mà không bật preview. Java 27 vẫn cung cấp API này trong `java.util.stream.Gatherers`.

`fold` phù hợp với phép biến đổi nhiều đầu vào thành một kết quả khi phép tính phụ thuộc vào thứ tự hoặc không có cách kết hợp hai phần trạng thái độc lập. Nó trả về một `Gatherer`, nên được đặt trong pipeline bằng `Stream.gather(...)`; một terminal operation như `findFirst()` hoặc `toList()` mới kích hoạt việc xử lý.

### API và cách hoạt động

Chữ ký API trong Java SE 27:

```java
public static <T, R> Gatherer<T, ?, R> fold(
    Supplier<R> initial,
    BiFunction<? super R, ? super T, ? extends R> folder
)
```

Hai tham số có vai trò khác nhau:

- `initial`: `Supplier` tạo giá trị khởi đầu cho phép tích lũy. Giá trị này cũng là kết quả được phát ra nếu stream đầu vào rỗng.
- `folder`: `BiFunction` nhận trạng thái tích lũy hiện tại (`R`) và phần tử đầu vào tiếp theo (`T`), rồi trả về trạng thái mới (`R`).

Về mặt khái niệm, quá trình xử lý một stream có thứ tự như sau:

1. Gọi `initial` để lấy trạng thái ban đầu.
2. Đọc từng phần tử theo encounter order.
3. Với mỗi phần tử, gọi `folder` bằng trạng thái hiện tại và phần tử đó; dùng giá trị trả về làm trạng thái cho bước tiếp theo.
4. Khi upstream kết thúc, phát ra trạng thái cuối cùng thành một phần tử downstream.

Vì vậy, nếu không có exception, `fold` chỉ tạo một kết quả tổng hợp. Với stream rỗng, kết quả đó chính là giá trị do `initial` cung cấp. Nếu `initial` hoặc `folder` là `null`, API ném `NullPointerException`.

### Ví dụ: áp dụng chuỗi lệnh theo đúng thứ tự

Giả sử một luồng lệnh thay đổi số dư: cộng 10, nhân 2 rồi trừ 3. Mỗi lệnh tác động lên kết quả của lệnh trước, nên không thể tùy ý chia chuỗi lệnh thành các nhóm độc lập rồi cộng các kết quả nhóm.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Gatherers;

record Command(String operation, BigDecimal amount) { }

public class FoldExample {
    public static void main(String[] args) {
        List<Command> commands = List.of(
            new Command("ADD", new BigDecimal("10")),
            new Command("MULTIPLY", new BigDecimal("2")),
            new Command("SUBTRACT", new BigDecimal("3"))
        );

        BigDecimal result = commands.stream()
            .gather(Gatherers.fold(
                () -> BigDecimal.ZERO,
                (current, command) -> switch (command.operation()) {
                    case "ADD" -> current.add(command.amount());
                    case "MULTIPLY" -> current.multiply(command.amount());
                    case "SUBTRACT" -> current.subtract(command.amount());
                    default -> throw new IllegalArgumentException(
                        "Unknown operation: " + command.operation()
                    );
                }
            ))
            .findFirst()
            .orElseThrow();

        System.out.println(result);
    }
}
```

Kết quả:

```text
17
```

Các bước tích lũy lần lượt là `0 + 10 = 10`, `10 × 2 = 20`, rồi `20 - 3 = 17`. `folder` nhận kết quả hiện tại và lệnh kế tiếp; nó không xử lý các lệnh độc lập.

Trong ví dụ này, `BigDecimal` là immutable nên supplier có thể trả về `BigDecimal.ZERO`. Nếu trạng thái là đối tượng mutable như `StringBuilder`, hãy tạo một đối tượng mới trong supplier mỗi lần được gọi, ví dụ `StringBuilder::new`; không trả về một accumulator mutable dùng chung giữa các lần chạy.

### Kết quả khi stream rỗng

`initial` vừa là trạng thái bắt đầu, vừa xác định kết quả khi không có phần tử nào để `folder` xử lý. Vì thế, `fold` vẫn phát ra một kết quả cho stream rỗng:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

String result = Stream.<String>empty()
    .gather(Gatherers.fold(
        () -> "no items",
        (summary, item) -> summary + ", " + item
    ))
    .findFirst()
    .orElseThrow();

System.out.println(result); // no items
```

`findFirst()` trả về `Optional` có giá trị vì gatherer phát ra giá trị khởi tạo. Đây là điểm cần nhớ khi dùng `fold` để tạo kết quả tổng hợp cho đầu vào có thể rỗng.

### Phân biệt `fold` với `reduce`, `scan` và `collect`

Các API này đều tích lũy hoặc tổng hợp dữ liệu nhưng phục vụ những mục đích khác nhau:

| API | Kết quả | Khi nên dùng |
|---|---|---|
| `Gatherers.fold` | Một kết quả sau khi upstream kết thúc; giá trị khởi tạo được phát ra nếu đầu vào rỗng | Phép tích lũy theo thứ tự, phụ thuộc trạng thái trước đó hoặc không có combiner phù hợp |
| `Stream.reduce` | Một giá trị tổng hợp | Phép gộp có accumulator kết hợp được theo tính kết hợp (associative) và có identity phù hợp; có thể chạy song song |
| `Gatherers.scan` | Một kết quả sau mỗi phần tử, tức các giá trị prefix | Cần quan sát tiến trình tích lũy thay vì chỉ lấy kết quả cuối |
| `Stream.collect` | Một container hoặc kết quả mutable reduction | Gom phần tử thành `List`, `Map`, `Set` hoặc cấu trúc dữ liệu khác |

Ví dụ, tính tổng số nguyên nên dùng `reduce` hoặc `mapToInt(...).sum()`:

```java
import java.util.List;

int total = List.of(2, 3, 5).stream()
    .reduce(0, Integer::sum);
```

Nếu cần các tổng lũy kế `2`, `5`, `10`, có thể dùng `scan`:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<Integer> runningTotals = List.of(2, 3, 5).stream()
    .gather(Gatherers.scan(() -> 0, Integer::sum))
    .toList();

// [2, 5, 10]
```

`fold` chỉ phát ra `10` cho cùng dãy đầu vào. Không nên dùng `fold` chỉ để thay thế một phép `sum`, `reduce` hoặc `collect` vốn đã diễn đạt rõ mục đích và có thể tận dụng xử lý song song.

### Thứ tự và khả năng xử lý song song

Javadoc Java SE 27 mô tả `fold` là phép biến đổi có thứ tự (*ordered*) và dùng cho trường hợp không thể cài đặt combiner hoặc phép gộp phụ thuộc bản chất vào thứ tự. Gatherer này không cung cấp combiner, do đó phần fold không thể chia trạng thái thành các partition rồi kết hợp song song.

Điều này có một số hệ quả:

- Giữ encounter order nếu kết quả phụ thuộc thứ tự. Các nguồn như `List.stream()` và `Stream.of(...)` có thứ tự xác định; không gọi `unordered()` trước `fold` nếu thứ tự có ý nghĩa.
- Gọi `.parallel()` trên stream không biến phép fold thành một reduction song song. Chọn `reduce` hoặc một gatherer có combiner nếu phép toán thực sự có thể chia và kết hợp an toàn.
- `fold` chỉ phát ra kết quả sau khi đọc hết upstream. Vì vậy, nó không thể hoàn tất trên một stream vô hạn; nếu cần kết quả từng bước, cân nhắc `scan`.
- Tính toán trong `folder` diễn ra theo thứ tự đầu vào. Tránh phụ thuộc vào side effect bên ngoài; hãy biểu diễn trạng thái cần thiết trong giá trị tích lũy.

### Tạo và kết hợp pipeline

`fold` là intermediate operation, không phải terminal operation. Có thể đặt các bước lọc hoặc chuyển đổi trước nó:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

String names = Stream.of("An", "", "Bình", "Chi")
    .filter(name -> !name.isBlank())
    .gather(Gatherers.fold(
        StringBuilder::new,
        (result, name) -> {
            if (result.length() > 0) result.append(", ");
            return result.append(name);
        }
    ))
    .map(StringBuilder::toString)
    .findFirst()
    .orElseThrow();

System.out.println(names); // An, Bình, Chi
```

Có thể kết hợp các gatherer bằng `andThen`, hoặc gọi `gather` nhiều lần liên tiếp. Hãy chọn cách thể hiện dễ đọc và đảm bảo kiểu đầu ra của gatherer trước tương thích với kiểu đầu vào của gatherer sau.

### Lịch sử và trạng thái hiện hành

| JDK | JEP | Trạng thái |
|---|---|---|
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | Stream Gatherers preview lần đầu. |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Preview lần thứ hai; `Gatherers.fold` vẫn thuộc API preview. |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | Stream Gatherers được hoàn tất; `Gatherers.fold` trở thành API ổn định (`Since: 24`). |
| Java 25–27 | Java SE API | Tiếp tục là API ổn định trong `java.util.stream`; không cần cờ preview. |

Khi phát triển hiện tại, hãy dùng API ổn định từ Java 24 trở lên. Các hướng dẫn Java 22–23 có thể nhắc đến preview flags; đó là thông tin lịch sử, không phải cấu hình cần áp dụng cho JDK 24–27.

### Biên dịch và chạy

Với JDK 24 trở lên, ví dụ `FoldExample.java` có thể biên dịch và chạy mà không bật preview:

```bash
javac --release 24 FoldExample.java
java FoldExample
```

Nếu dự án dùng JDK 27, có thể thay `24` bằng `27` để nhắm đến phiên bản đó. `Gatherers.fold` thuộc module `java.base`, nên không cần khai báo module bổ sung.

### Khuyến nghị sử dụng

- Dùng `fold` khi mỗi phần tử tiếp theo phải được diễn giải dựa trên trạng thái đã tích lũy và chỉ cần kết quả cuối cùng.
- Chọn một initial value có ý nghĩa cho cả trường hợp đầu vào rỗng; nếu không muốn phát ra kết quả mặc định, hãy xử lý trường hợp rỗng rõ ràng ở tầng nghiệp vụ.
- Với accumulator mutable, supplier phải tạo trạng thái mới, không chia sẻ đối tượng mutable giữa các lần đánh giá pipeline.
- Bảo toàn encounter order và tránh side effect bên ngoài trong `folder`.
- Dùng `reduce` cho phép gộp associative có thể song song hóa, `scan` cho kết quả từng bước và `collect` cho việc thu thập vào container.

### Tài liệu tham khảo

- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Stream.gather — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473)
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461)
