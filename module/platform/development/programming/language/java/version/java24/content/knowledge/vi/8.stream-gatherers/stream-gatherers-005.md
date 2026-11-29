# Tích lũy kết quả bằng scan và fold

> **Chương:** Stream Gatherers — **JAVA_VERSION_JAVA24**. Bài học hướng dẫn hai gatherer có sẵn, `Gatherers.scan` và `Gatherers.fold`, để tích lũy trạng thái trong pipeline Stream. Đây là một kỹ năng thiết thực khi khai thác JDK mới và đánh giá khả năng nâng cấp mã Java. Hai thao tác này thuộc **JEP 485 — Stream Gatherers**, đã là **API chuẩn từ JDK 24**, tiếp tục dùng được trên JDK hiện đại.

**Phạm vi phiên bản:** Stream Gatherers từng được thử nghiệm trong JDK 22–23, nhưng **JEP 485 được chuẩn hóa trong JDK 24**. Nếu đang dùng JDK 24 trở lên, những ví dụ trong bài **không cần `--enable-preview`**. Không đánh đồng trạng thái của Stream Gatherers với các tính năng Java 24 khác vẫn còn preview. Vì bài này tập trung vào Stream API, không cần cờ preview, incubator hay bật module riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `Stream.gather(...)`, `Gatherers.scan(...)`, `Gatherers.fold(...)` và hai tham số `initial`, `scanner`/`folder`.
2. Tính tổng lũy kế, số dư sau từng giao dịch và tổng kết cuối kỳ.
3. Phân biệt **kết quả sau mỗi phần tử** của `scan` với **một kết quả cuối** của `fold`.
4. Dự đoán kết quả với nguồn rỗng, một phần tử, nhiều phần tử và giá trị âm.
5. Chọn giữa `scan`, `fold`, `reduce`, `collect` và vòng lặp theo nhu cầu.
6. Tránh lỗi về trạng thái mutable, thứ tự phần tử, overflow và kỳ vọng sai về parallel stream.

**Điều kiện đầu vào:** JDK 24 hoặc mới hơn, biết `List`, `Stream`, lambda và terminal operations như `toList()`, `findFirst()`.

## 2. Gatherer tích lũy trong pipeline hoạt động ra sao?

Một Stream truyền thống thường biến đổi từng phần tử bằng `map`, lọc với `filter`, rồi tổng hợp bằng terminal operation `reduce` hoặc `collect`. Tuy nhiên, nếu muốn **phát ra kết quả tích lũy tại mỗi bước**, `map` thông thường không đủ vì thao tác đó không được thiết kế để giữ trạng thái của các phần tử trước.

Từ Java 24:

~~~java
import java.util.stream.Gatherers;

// Một ví dụ về intermediate operation mới:
var prefixes = java.util.stream.Stream.of(1, 2, 3)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .toList();
~~~

`Stream.gather(Gatherer)` là **intermediate operation**: nó tạo một Stream mới và chỉ thực hiện khi có terminal operation như `toList()` hoặc `findFirst()`. Các gatherer được dựng sẵn nằm trong lớp `java.util.stream.Gatherers` thuộc module `java.base`.

Hai hàm chúng ta học có chữ ký khái quát:

~~~java
static <T, R> Gatherer<T, ?, R> scan(
        Supplier<R> initial,
        BiFunction<? super R, ? super T, ? extends R> scanner)

static <T, R> Gatherer<T, ?, R> fold(
        Supplier<R> initial,
        BiFunction<? super R, ? super T, ? extends R> folder)
~~~

| Thành phần | Ý nghĩa |
|---|---|
| `T` | Kiểu của phần tử đầu vào. |
| `R` | Kiểu của giá trị tích lũy và phần tử đầu ra; **có thể khác `T`**. |
| `initial` | `Supplier<R>` cấp giá trị xuất phát cho lần thực thi. |
| `scanner` / `folder` | Hàm nhận trạng thái `R` hiện tại và phần tử `T` kế tiếp, trả về trạng thái `R` mới. |
| `gather(...)` | Nối một bước biến đổi trung gian vào Stream. |
| Terminal operation | Kích hoạt quá trình duyệt và nhận đầu ra. |

Cả `scan` và `fold` đều là thao tác **có trạng thái và phụ thuộc thứ tự**. Không nên hiểu chúng là cách tự động tăng tốc tổng hợp dữ liệu bằng nhiều CPU.

## 3. `scan`: tạo một kết quả sau mỗi đầu vào

Ví dụ dễ hình dung nhất là **tổng chạy** (*running sum*, *prefix sum*). Giả sử các thay đổi doanh thu theo ngày là `[5, -2, 7, 1]`. Mỗi bước cần xuất tổng đến thời điểm đó.

Tạo tệp **`RunningTotals.java`**:

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class RunningTotals {
    public static void main(String[] args) {
        List<Integer> changes = List.of(5, -2, 7, 1);

        List<Integer> runningTotals = changes.stream()
                .gather(Gatherers.scan(
                        () -> 0,
                        (total, change) -> Math.addExact(total, change)))
                .toList();

        System.out.println("Thay đổi: " + changes);
        System.out.println("Tích lũy: " + runningTotals);
    }
}
~~~

Chạy:

~~~shell
javac RunningTotals.java
java RunningTotals
~~~

Kết quả:

~~~text
Thay đổi: [5, -2, 7, 1]
Tích lũy: [5, 3, 10, 11]
~~~

**Cách tính của `scan`:**

| Bước | Phần tử đầu vào | Trạng thái trước bước | Trạng thái mới, được phát ra |
|---:|---:|---:|---:|
| Khởi tạo | — | `0` | Chưa phát phần tử nào |
| 1 | `5` | `0` | `5` |
| 2 | `-2` | `5` | `3` |
| 3 | `7` | `3` | `10` |
| 4 | `1` | `10` | `11` |

**Không có số `0` ở đầu kết quả**: seed `() -> 0` là điểm xuất phát nội bộ, không phải một phần tử được tự động đưa vào downstream. Với `n` phần tử đầu vào, `scan` dựng sẵn này thông thường phát ra `n` kết quả, mỗi kết quả là tích lũy sau phần tử tương ứng.

### Ngữ nghĩa dưới dạng công thức

Với seed `a₀`, dữ liệu đầu vào `x₁, x₂, …, xₙ`, và hàm tích lũy `f`:

~~~text
a₁ = f(a₀, x₁)
a₂ = f(a₁, x₂)
...
aₙ = f(aₙ₋₁, xₙ)

scan phát: [a₁, a₂, ..., aₙ]
~~~

Sơ đồ:

~~~mermaid
flowchart LR
    S["seed = 0"] --> A["+ 5"]
    A --> O1["phát 5"]
    O1 --> B["+ (-2)"]
    B --> O2["phát 3"]
    O2 --> C["+ 7"]
    C --> O3["phát 10"]
    O3 --> D["+ 1"]
    D --> O4["phát 11"]
~~~

### `scan` còn dùng được để tính gì?

Vì `R` có thể khác `T`, `scan` không chỉ cộng số:

- Số lượt truy cập lũy kế sau mỗi sự kiện.
- Số dư tài khoản sau từng giao dịch.
- Số lượng lỗi đã gặp tính đến từng bản ghi.
- Giá trị trung bình chạy với trạng thái gồm `count` và `sum`.
- Kiểm tra có từng chạm ngưỡng nào đó trong các bước trước hay chưa.

Đây là lý do nó hữu ích cho báo cáo diễn tiến hoặc phát cảnh báo theo thời gian.

## 4. `fold`: chỉ phát một kết quả cuối

Nếu không cần các bước trung gian mà chỉ cần giá trị tổng kết, có thể dùng `Gatherers.fold`:

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class FinalTotal {
    public static void main(String[] args) {
        List<Integer> changes = List.of(5, -2, 7, 1);

        int result = changes.stream()
                .gather(Gatherers.fold(
                        () -> 0,
                        (total, change) -> Math.addExact(total, change)))
                .findFirst()
                .orElseThrow();

        System.out.println("Tổng cuối: " + result);
    }
}
~~~

Kết quả:

~~~text
Tổng cuối: 11
~~~

Thay vì `[5, 3, 10, 11]`, downstream chỉ nhận **một giá trị `11` sau khi fold hoàn tất**. Vì `fold` bản thân là một gatherer, kết quả vẫn là **Stream**; ví dụ trên dùng `findFirst()` để lấy một giá trị từ Stream đó.

### Bảng so sánh nhanh

| Thuộc tính | `Gatherers.scan` | `Gatherers.fold` |
|---|---|---|
| Khi phát phần tử | Sau mỗi lần tích lũy đầu vào | Sau khi quá trình tích lũy hoàn thành |
| Đầu vào `[5,-2,7,1]`, seed `0` | `[5,3,10,11]` | `[11]` |
| Stream nguồn rỗng | Không phát phần tử: `[]` | Phát giá trị khởi tạo: `[0]` |
| Phân tích diễn tiến từng bước | Phù hợp | Không có giá trị trung gian |
| Chỉ cần tổng cuối | Làm được nhưng không cần thiết phải phát mọi prefix | Phù hợp hơn |
| Đặc tính thứ tự | Tích lũy theo encounter order | Tích lũy theo encounter order |

**Lưu ý về nguồn rỗng:** `fold` phát giá trị do `initial.get()` cung cấp ngay cả khi đầu vào không có phần tử. Điều này rất khác với `stream.reduce(BinaryOperator)` không có identity, vốn trả về `Optional.empty()` trên Stream rỗng.

Kiểm tra nhanh:

~~~java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class EmptyInput {
    public static void main(String[] args) {
        var scan = Stream.<Integer>empty()
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        var fold = Stream.<Integer>empty()
                .gather(Gatherers.fold(() -> 0, Integer::sum))
                .toList();

        System.out.println(scan); // []
        System.out.println(fold); // [0]
    }
}
~~~

Không cần viết `if (list.isEmpty())` cho `fold` nếu giá trị xuất phát đã đúng với nghiệp vụ; ngược lại, phải chọn seed cẩn thận vì nó được trả về khi không có dữ liệu.

## 5. Thực hành thực tế: dòng tiền và số dư sau từng giao dịch

Một nhu cầu phổ biến là **xem lịch sử số dư** và **biết số dư cuối kỳ**. Dùng `BigDecimal` để không làm tròn ngoài ý muốn như các phép tính tiền bằng `double`.

Tạo tệp **`AccountStatement.java`**:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.stream.Gatherers;

public class AccountStatement {

    record Entry(String description, BigDecimal amount) {}
    record Snapshot(String description, BigDecimal balance) {}

    public static void main(String[] args) {
        BigDecimal opening = new BigDecimal("100.00");

        List<Entry> entries = List.of(
                new Entry("Thu", new BigDecimal("200.00")),
                new Entry("Chi A", new BigDecimal("-35.50")),
                new Entry("Chi B", new BigDecimal("-19.25"))
        );

        List<Snapshot> history = entries.stream()
                .gather(Gatherers.scan(
                        () -> new Snapshot("Đầu kỳ", opening),
                        (previous, entry) -> new Snapshot(
                                entry.description(),
                                previous.balance().add(entry.amount()))))
                .toList();

        BigDecimal closing = entries.stream()
                .gather(Gatherers.fold(
                        () -> opening,
                        (balance, entry) -> balance.add(entry.amount())))
                .findFirst()
                .orElseThrow();

        history.forEach(System.out::println);
        System.out.println("Số dư cuối kỳ: " + closing);
    }
}
~~~

Biên dịch và chạy với JDK 24+:

~~~shell
javac AccountStatement.java
java AccountStatement
~~~

Đầu ra:

~~~text
Snapshot[description=Thu, balance=300.00]
Snapshot[description=Chi A, balance=264.50]
Snapshot[description=Chi B, balance=245.25]
Số dư cuối kỳ: 245.25
~~~

### Vì sao chọn `record` làm trạng thái?

- `Entry` giữ thông tin giao dịch đầu vào; `amount` dương nghĩa là thu, âm nghĩa là chi.
- `Snapshot` là **giá trị mới, bất biến theo cấu trúc** cho mỗi bước. `BigDecimal` cũng là kiểu immutable.
- `scan` không sửa lại những snapshot đã phát, nên danh sách `history` giữ **đúng số dư lịch sử**.
- `fold` chỉ cần một `BigDecimal` hiện tại nên không cần tạo snapshot hoặc giữ toàn bộ history.

Đầu kỳ là `100.00`, **không phải** một snapshot đầu ra riêng: `scan` chỉ phát các số dư sau khi đã xử lý từng `Entry`. Nếu giao diện cần hiển thị cả số dư đầu kỳ, hãy thêm riêng dòng đó trong phần trình bày hoặc chủ động xây dựng pipeline có thêm mục khởi đầu.

### Tại sao dùng hai Stream?

Một Stream **chỉ có thể duyệt một lần**. `entries.stream()` được gọi hai lần để tạo **hai pipeline riêng** từ cùng `List`. Không giữ một biến `Stream<Entry> stream` rồi gọi hai terminal operations lên cùng đối tượng Stream, vì lần thứ hai thường sẽ gây `IllegalStateException`.

### Bài tập nâng cấp cho nghiệp vụ

Hãy thêm giao dịch chi `-300.00` rồi dùng `history.stream().anyMatch(s -> s.balance().signum() < 0)` để phát hiện có thời điểm bị âm tiền hay không. Với nghiệp vụ thực tế, còn cần chính sách xử lý giao dịch trùng, thay đổi thứ tự bản ghi, tiền tệ, quy tắc làm tròn và điều kiện overdraft.

## 6. Đổi kiểu dữ liệu: từ phần tử sang trạng thái tích lũy

`scan`/`fold` đều cho phép `T` và `R` khác nhau. Giả sử Stream đầu vào là `String`, còn trạng thái bạn muốn theo dõi là **tổng số ký tự đã đọc**:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class TextLengths {
    public static void main(String[] args) {
        List<Integer> lengths = Stream.of("Java", "24", "Stream")
                .gather(Gatherers.scan(
                        () -> 0,
                        (total, word) -> Math.addExact(total, word.length())))
                .toList();

        System.out.println(lengths);
    }
}
~~~

Đầu ra:

~~~text
[4, 6, 12]
~~~

Với đoạn này:

- `T = String` vì nguồn tạo `Stream<String>`.
- `R = Integer` vì seed trả về `0` và hàm tích lũy trả về `Integer`.
- Chương trình lưu lại tổng chiều dài theo **số đơn vị UTF-16** của `String.length()`; nếu cần đếm ký tự Unicode theo code point, hãy dùng `word.codePointCount(0, word.length())`.

Nếu chỉ cần một số cuối cùng, đổi `scan` thành `fold`, và dùng `findFirst().orElseThrow()` thay `toList()`. Đây là biến đổi thường gặp khi chuyển từ báo cáo tiến trình sang báo cáo tổng hợp.

## 7. Ghép gatherer: vừa tích lũy, vừa kết xuất

Vì `scan` phát một Stream mới, có thể nối với `map`, `filter` hoặc gatherer khác. Ví dụ chuyển tổng chạy thành chuỗi hiển thị:

~~~java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ProgressiveReport {
    public static void main(String[] args) {
        List<String> messages = Stream.of(3, 1, 4)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .map(total -> "Tổng hiện tại: " + total)
                .toList();

        System.out.println(messages);
    }
}
~~~

Kết quả:

~~~text
[Tổng hiện tại: 3, Tổng hiện tại: 4, Tổng hiện tại: 8]
~~~

Có thể ghép **`scan` rồi `fold`** nếu cần xử lý kết quả trung gian để tạo một kết quả chung:

~~~java
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ComposeGatherers {
    public static void main(String[] args) {
        Gatherer<Integer, ?, Integer> running =
                Gatherers.scan(() -> 0, Integer::sum);

        Gatherer<Integer, ?, String> formatAll =
                Gatherers.fold(
                        () -> "",
                        (text, total) -> text.isEmpty()
                                ? Integer.toString(total)
                                : text + "," + total);

        String report = Stream.of(2, 3, 4)
                .gather(running.andThen(formatAll))
                .findFirst()
                .orElseThrow();

        System.out.println(report);
    }
}
~~~

Đầu ra:

~~~text
2,5,9
~~~

`running` phát `2`, `5`, `9`. `formatAll` lần lượt ghép các giá trị đó và chỉ phát kết quả cuối. Việc gọi `running.andThen(formatAll)` giúp đóng gói chuỗi biến đổi; về ý nghĩa, có thể viết:

~~~java
Stream.of(2, 3, 4)
        .gather(running)
        .gather(formatAll)
        .findFirst();
~~~

**Cảnh báo hiệu năng:** Việc nối `String` bằng toán tử `+` liên tục trong vòng tích lũy khiến chuỗi trung gian phải tạo lại nhiều lần. Ví dụ trên ngắn để minh họa `andThen`. Với dữ liệu lớn, nếu chỉ cần ghép một chuỗi cuối cùng thì `Collectors.joining(",")` thường là lựa chọn gọn và tiết kiệm hơn.

## 8. Phân biệt scan, fold, reduce và collect

Bốn cơ chế này đều liên quan đến tích lũy nhưng có mục tiêu khác nhau.

| Cơ chế | Loại operation | Đầu ra | Trường hợp ưu tiên |
|---|---|---|---|
| `scan` | Intermediate gatherer | Stream các kết quả sau mỗi bước | Running total, lịch sử số dư, prefix statistics |
| `fold` | Intermediate gatherer | Stream chứa một kết quả tích lũy cuối | Tổng kết phụ thuộc thứ tự, kết quả khác kiểu đầu vào, tiếp tục pipeline |
| `reduce` | Terminal reduction | Một giá trị hoặc `Optional` | Tổng, max, min, phép toán kết hợp được, thường có thể parallel |
| `collect` | Terminal mutable reduction | Container hoặc giá trị tổng hợp | `List`, `Map`, `groupingBy`, `joining`, thống kê |

Đối chiếu ba câu lệnh cho cùng dữ liệu:

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class CompareResults {
    public static void main(String[] args) {
        List<Integer> data = List.of(2, 3, 4);

        var running = data.stream()
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();                         // [2, 5, 9]

        int folded = data.stream()
                .gather(Gatherers.fold(() -> 0, Integer::sum))
                .findFirst().orElseThrow();         // 9

        int reduced = data.stream()
                .reduce(0, Integer::sum);          // 9

        System.out.println(running);
        System.out.println(folded);
        System.out.println(reduced);
    }
}
~~~

Với việc **chỉ cộng số nguyên**, `reduce(0, Integer::sum)` đơn giản và phù hợp hơn `fold`. `fold` phát huy giá trị khi cần tích lũy **khác kiểu dữ liệu đầu vào**, phép biến đổi **phụ thuộc thứ tự** khó xây dựng combiner hoặc muốn giữ bước tích lũy là **intermediate** để nối thêm pipeline.

Không nên chuyển mọi `reduce` thành `fold` một cách máy móc: `reduce`/`collect` có cơ chế phân tách và ghép kết quả phù hợp cho xử lý song song khi các điều kiện đại số được bảo đảm; `scan` và `fold` tích lũy theo thứ tự nên có giới hạn riêng.

## 9. Tính đúng đắn: những điểm phải kiểm tra

### 9.1. Seed được phát khi nào?

~~~text
Input:  []
Seed:    100

scan:    []
fold:    [100]

Input:  [5]
Seed:    100

scan:    [105]
fold:    [105]

Input:  [5, -2, 7]
Seed:    100

scan:    [105, 103, 110]
fold:    [110]
~~~

Dùng `Supplier` để cấp seed thay vì một đối tượng trạng thái mutable dùng chung giữa các pipeline. Mỗi lần chạy độc lập cần có trạng thái riêng nếu phép tích lũy thay đổi trạng thái đó.

### 9.2. Trạng thái mutable dễ tạo snapshot sai

**Ví dụ không nên dùng** nếu muốn lưu lịch sử độc lập:

~~~java
// Ví dụ cố ý minh họa bẫy aliasing, KHÔNG dùng cho history thực tế.
var history = java.util.stream.Stream.of(2, 3, 4)
        .gather(Gatherers.scan(
                () -> new long[1],
                (box, value) -> {
                    box[0] += value;
                    return box;
                }))
        .toList();
~~~

Các phần tử trong `history` có thể cùng tham chiếu tới **một mảng `long[1]` đã bị sửa nhiều lần**. Khi nhìn lại các phần tử cũ sau khi xử lý xong, nội dung của chúng không còn phản ánh trạng thái tại thời điểm phát ra. Đây là lỗi aliasing rất dễ gặp.

Để có lịch sử tin cậy, **tạo trạng thái mới** cho mỗi bước hoặc trả về bản sao bất biến:

~~~java
var safeHistory = java.util.stream.Stream.of(2, 3, 4)
        .gather(Gatherers.scan(
                () -> 0L,
                (total, value) -> Math.addExact(total, value)))
        .toList();  // [2, 5, 9]
~~~

Dùng `record`/`BigDecimal` như ví dụ dòng tiền cũng giúp giữ snapshot độc lập.

### 9.3. Thứ tự đầu vào là một phần của kết quả

Với input `[5, -2, 7]`, `scan` cộng số sẽ cho `[5, 3, 10]`; đổi thành `[-2, 7, 5]` thì cho `[-2, 5, 10]`. Tổng cuối bằng nhau, **đường đi** khác nhau.

Vì vậy:

- Sử dụng nguồn có **encounter order** rõ ràng như `List` nếu cần lịch sử tuần tự.
- Không dùng `unordered()` hoặc nguồn vốn không có thứ tự xác định khi nghiệp vụ phụ thuộc trình tự.
- Nếu các giao dịch đến từ nguồn phân tán, hãy sắp xếp theo khóa nghiệp vụ hợp lệ trước khi dùng `scan`; thời gian bằng nhau cần quy tắc phụ để tránh kết quả không ổn định.

### 9.4. `parallel()` không tự làm scan/fold nhanh hơn

`Gatherers.scan` và `Gatherers.fold` là các thao tác tích lũy **phụ thuộc thứ tự**, về bản chất hoạt động tuần tự; chúng không cung cấp cơ chế kết hợp state kiểu combiner để dễ phân chia cùng phép tích lũy. Việc gọi `stream.parallel()` trước `gather(...)` không khiến bản thân hai thao tác này trở thành phép prefix scan/fold song song có hiệu quả.

Để tối ưu:

- Nếu chỉ cần tổng cuối bằng phép cộng kết hợp được, ưu tiên `mapToLong(...).sum()` hoặc `reduce(...)`.
- Với danh sách lịch sử cần xử lý theo đúng thứ tự, đánh giá pipeline tuần tự trước khi tối ưu.
- Nếu xử lý hàng triệu bản ghi, đo **thông lượng**, **phân bổ bộ nhớ** và **chi phí boxing** bằng benchmark thích hợp, thay vì suy đoán một API mới luôn nhanh hơn.
- `gather` ở đây là thao tác trên **`Stream<T>`**; muốn dùng nguồn số nguyên nguyên thủy từ `IntStream`, cần chuyển thành reference stream (ví dụ `boxed()`), có thể phát sinh chi phí boxing.

### 9.5. Cẩn thận với overflow, null và số tiền

- `Integer::sum` và `Long::sum` không báo tràn. Nếu dữ liệu có thể vượt miền số nguyên, dùng `Math.addExact` để **ném `ArithmeticException`** hoặc chuyển sang `BigInteger`.
- Khi tính tiền, `BigDecimal` với quy tắc làm tròn/đơn vị rõ ràng thường phù hợp hơn `double`.
- Các ví dụ tránh trả về giá trị `null` từ hàm tích lũy. Giá trị `null` có thể làm hỏng các terminal operations như `findFirst()` hoặc làm phát sinh `NullPointerException` trong bước sau.
- Đừng dựa vào side effect như ghi biến toàn cục trong lambda để “lưu tổng”: điều đó làm khó kiểm tra trạng thái và có thể gây lỗi khi pipeline thay đổi.

## 10. Bộ kiểm tra nhanh và lỗi thường gặp

Bảng kiểm tra nhỏ:

| Input | Seed | Scan | Fold |
|---|---:|---|---|
| `[]` | `0` | `[]` | `[0]` |
| `[4]` | `0` | `[4]` | `[4]` |
| `[4, 3]` | `0` | `[4, 7]` | `[7]` |
| `[4, -6, 10]` | `0` | `[4, -2, 8]` | `[8]` |
| `[4, 3]` | `100` | `[104, 107]` | `[107]` |

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `cannot find symbol: Gatherers` | Dùng JDK cũ hơn 24 hoặc sai `JAVA_HOME`/`PATH` | Kiểm tra `java --version`, `javac --version` và chuyển sang JDK 24+ cho các ví dụ. |
| `cannot find symbol: method gather(...)` | `Stream.gather` chưa có ở JDK đang dùng, hoặc đang thao tác với `IntStream` | Chuyển sang JDK 24+, dùng `IntStream.boxed()` khi cần reference stream. |
| Chạy `scan` mà thấy thừa seed ở đầu | Đã tự thêm seed vào nguồn hoặc ghép output | Bản thân `scan` không phát seed ban đầu như một output. |
| Chỉ thấy một kết quả sau `fold` | Đây là hành vi thiết kế | Dùng `scan` nếu cần các kết quả trung gian. |
| `findFirst()` không nhận số dư đầu tiên như tưởng tượng | `fold` chỉ phát **sau khi tích lũy xong** | Dùng `scan` và `findFirst()` nếu thật sự muốn prefix đầu, hoặc dùng `fold` để lấy giá trị cuối. |
| Dữ liệu lịch sử bị đồng loạt đổi sang tổng cuối | Đã phát lặp lại cùng tham chiếu mutable | Tạo snapshot immutable hoặc bản sao cho từng bước. |
| Kết quả thay đổi giữa các lượt chạy | Thứ tự nguồn không xác định, có side effect hoặc dữ liệu đầu vào thay đổi | Bảo đảm encounter order, tránh state chia sẻ, xác nhận nguồn dữ liệu. |
| `IllegalStateException: stream has already been operated upon or closed` | Tái sử dụng cùng một `Stream` cho nhiều terminal operations | Tạo Stream mới từ collection hoặc dùng `Supplier<Stream<T>>` nếu thật sự cần. |
| Tổng bị âm bất thường hoặc sai lớn | Tràn số nguyên | Dùng `Math.addExact` hoặc kiểu số có phạm vi phù hợp. |

### Không có JDK 24+ thì sao?

Nếu dự án vẫn dùng JDK cũ và chưa nâng cấp, cách làm phổ biến vẫn là vòng lặp tính tổng chạy hoặc `reduce`/`collect` cho tổng cuối. Ví dụ chạy được trên nhiều JDK:

~~~java
import java.util.ArrayList;
import java.util.List;

public class RunningTotalWithoutGatherers {
    public static void main(String[] args) {
        List<Integer> input = List.of(5, -2, 7, 1);
        List<Integer> history = new ArrayList<>();

        int total = 0;
        for (int change : input) {
            total = Math.addExact(total, change);
            history.add(total);
        }

        System.out.println(history); // [5, 3, 10, 11]
    }
}
~~~

Đây là **phương án tương thích**, không phải khuyến nghị thay thế Gatherers khi đã có JDK 24+. Việc chọn cách nào phụ thuộc mức JDK dự án hỗ trợ, mục đích pipeline và khả năng kiểm thử.

## 11. Bài tập thực hành

1. **Tổng chạy với seed khác 0:** Sử dụng `scan(() -> 100, Integer::sum)` cho input `[1, 2, 3]`. Dự đoán `[101, 103, 106]` rồi kiểm tra.
2. **Tích lũy sản phẩm:** Viết `scan(() -> 1L, (product, x) -> Math.multiplyExact(product, x))` với dữ liệu kiểu `Long`. Phân biệt giá trị ở bước 1 và kết quả cuối.
3. **Phát hiện số dư âm:** Tạo một `List<Integer>` gồm các khoản thu chi, dùng `scan` để tính mọi số dư, rồi `anyMatch(x -> x < 0)` để kiểm tra có lúc âm không.
4. **Báo cáo cuối kỳ:** Dùng `fold` với `record Statistics(long count, long sum)` để tính số phần tử và tổng trong **một lượt duyệt**. Chọn giá trị `Statistics(0, 0)` khi stream rỗng.
5. **Kiểm tra case rỗng:** Với `Stream.<Integer>empty()`, giải thích tại sao `scan` ra `[]` còn `fold` ra `[seed]`.
6. **Ghép pipeline:** Dùng `scan` cho `[2, 3, 4]` rồi `fold` thành chuỗi `"2,5,9"` bằng `andThen`.
7. **Ngăn lỗi mutable:** Tìm lỗi trong ví dụ `new long[1]` ở mục 9.2 và thay bằng một `record` hoặc kiểu bất biến.
8. **So sánh công cụ:** Với mục tiêu duy nhất là tính tổng `1..1_000_000`, giải thích vì sao `IntStream.rangeClosed(...).asLongStream().sum()` thường hợp lý hơn dùng `scan(...).toList()`.

**Tiêu chí hoàn thành:** Bạn tự viết được hai chương trình cho cùng nguồn dữ liệu — một trả về **từng trạng thái lũy kế**, một trả về **kết quả cuối** — và giải thích được chính xác lúc phát phần tử, trường hợp stream rỗng, tính thứ tự và rủi ro mutable state.

## 12. Tài liệu tham khảo chính thức

1. OpenJDK, [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — quá trình chuẩn hóa và mục tiêu của API trong JDK 24.
2. Oracle, [`Gatherers` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — mô tả `scan`, `fold`, seed, chữ ký hàm và output.
3. Oracle, [`Stream.gather(Gatherer)` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — intermediate operation của Stream.
4. Oracle, [`Gatherer` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — nguyên tắc xử lý state, combiner và tính tuần tự/song song.
5. Oracle, [`Gatherers` (Java SE 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html) — xác nhận API còn được hỗ trợ khi chuyển lên JDK tiếp theo.
6. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — JEP 485 trong nhóm thư viện đã phát hành.

> **Đọc tài liệu theo trạng thái cuối cùng:** Một số trang hướng dẫn cũ của Oracle về Stream Gatherers trong mục Core Libraries của JDK 24 vẫn giữ ghi chú “preview” từ giai đoạn thử nghiệm. Để xác định trạng thái **thực tế trong bản phát hành JDK 24**, ưu tiên **JEP 485**, **release notes** và **API Java SE 24**: `Gatherers`/`Stream.gather` đã chuẩn hóa và **không cần cờ preview**.
