# Tạo Gatherer tuần tự hoặc có khả năng kết hợp

> Phạm vi áp dụng: JDK 24 trở lên. Stream Gatherers được hoàn tất theo JEP 485 trong Java 24. Trên JDK 25–27, `Gatherer`, `Stream.gather(...)` và các factory method của `Gatherer` là API ổn định, không cần bật `--enable-preview`.

`Gatherer<T, A, R>` là một intermediate operation do ứng dụng định nghĩa để biến một stream đầu vào thành stream đầu ra. Nó có thể phát ra không phần tử, một phần tử hoặc nhiều phần tử cho mỗi phần tử đầu vào; cũng có thể giữ trạng thái giữa các lần xử lý, gom dữ liệu trước khi phát kết quả hoặc dừng đọc đầu vào khi đã đủ điều kiện.

Khi các thao tác có sẵn như `map`, `filter`, `flatMap` và `Gatherers` chưa biểu diễn được quy tắc nghiệp vụ, ta có thể tạo Gatherer riêng. Điểm cần quyết định đầu tiên là thuật toán có cần đọc dữ liệu theo một trạng thái tuần tự hay có thể chia đầu vào thành các phần rồi kết hợp trạng thái từng phần một cách chính xác.

## 1. Ba kiểu tham số của Gatherer

Khai báo tổng quát của API là:

```java
Gatherer<T, A, R>
```

| Kiểu | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `T` | Kiểu phần tử đầu vào | `Order`, `Integer`, `String` |
| `A` | Kiểu trạng thái trung gian mà Gatherer tự quản lý | `LastValue<T>`, `MaxState`, `ArrayList<T>` |
| `R` | Kiểu phần tử được phát xuống bước kế tiếp | `T`, `Integer`, `List<T>` |

Ví dụ, Gatherer nhận `Integer`, lưu giá trị lớn nhất trong một `MaxState` rồi phát ra một `Integer` có kiểu `Gatherer<Integer, MaxState, Integer>`.

Trạng thái `A` thường là một đối tượng mutable riêng cho mỗi lần đánh giá hoặc mỗi phân vùng song song. Không dùng một biến `static` chung để lưu trạng thái của nhiều lần chạy Gatherer.

## 2. Bốn hàm tạo nên một Gatherer

Một Gatherer được mô tả bởi bốn hàm. Tùy bài toán, một số hàm có thể dùng mặc định:

| Hàm | Kiểu hàm | Trách nhiệm |
| --- | --- | --- |
| `initializer()` | `Supplier<A>` | Tạo trạng thái ban đầu |
| `integrator()` | `Integrator<A, T, R>` | Nhận từng phần tử đầu vào, cập nhật trạng thái và có thể phát kết quả xuống downstream |
| `combiner()` | `BinaryOperator<A>` | Gộp hai trạng thái khi Gatherer được đánh giá song song |
| `finisher()` | `BiConsumer<A, Downstream<? super R>>` | Thực hiện bước cuối khi đã đọc hết đầu vào; có thể phát thêm kết quả |

Luồng xử lý tuần tự có thể hình dung như sau:

```text
initializer() -> state
                   |
input element -> integrator(state, element, downstream)
                   |             |
                   |             +-> downstream.push(result)
                   |
             lặp đến hết đầu vào
                   |
finisher(state, downstream)
```

`Downstream` là cầu nối đến bước tiếp theo trong pipeline. Gọi `downstream.push(value)` để chuyển một phần tử ra ngoài. Phương thức trả về `true` nếu downstream còn nhận thêm phần tử, và `false` nếu downstream đã từ chối nhận thêm.

`integrator` cũng trả về boolean. Trả về `true` để tiếp tục nhận phần tử đầu vào; trả về `false` để short-circuit và không xử lý thêm đầu vào. Nếu integrator có phát dữ liệu, nên trả trực tiếp kết quả `downstream.push(...)` khi muốn dừng ngay khi downstream không còn cần dữ liệu.

## 3. Tạo Gatherer tuần tự bằng `ofSequential`

Hãy dùng `Gatherer.ofSequential(...)` khi kết quả của phần tử hiện tại phụ thuộc vào trạng thái được tích lũy từ những phần tử trước và không có cách gộp hai trạng thái độc lập một cách đúng đắn.

Ví dụ sau loại bỏ những phần tử trùng nhau đứng liền kề. Nó giữ lại phần tử đầu tiên của mỗi chuỗi giá trị giống nhau, nhưng vẫn giữ lại một giá trị nếu nó xuất hiện lại sau một giá trị khác:

```java
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class SequentialGathererDemo {
    private static final class LastValue<T> {
        private boolean hasValue;
        private T value;
    }

    static <T> Gatherer<T, LastValue<T>, T> distinctAdjacent() {
        return Gatherer.ofSequential(
                LastValue::new,
                Gatherer.Integrator.of((state, element, downstream) -> {
                    boolean emit = !state.hasValue
                            || !Objects.equals(state.value, element);

                    state.hasValue = true;
                    state.value = element;

                    return !emit || downstream.push(element);
                })
        );
    }

    public static void main(String[] args) {
        var result = Stream.of("A", "A", "B", "A", "A", "C", "C")
                .gather(distinctAdjacent())
                .toList();

        System.out.println(result);
    }
}
```

Kết quả:

```text
[A, B, A, C]
```

`LastValue` lưu giá trị gần nhất và một cờ cho biết đã đọc phần tử nào chưa. Cờ này cần thiết vì `null` cũng có thể là một phần tử hợp lệ; chỉ so sánh với giá trị mặc định `null` sẽ không phân biệt được trạng thái ban đầu với phần tử `null` thực tế.

`ofSequential(initializer, integrator)` tự dùng `defaultCombiner()`. Điều đó đánh dấu Gatherer chỉ được đánh giá tuần tự. Kể cả khi stream đầu vào được gọi `.parallel()`, Gatherer này không được tách thành nhiều phân vùng để chạy song song vì hai phân vùng không thể tự biết phần tử cuối của phân vùng trước để loại bỏ trùng lặp ở ranh giới.

Nếu cần thực hiện hành động sau khi đọc hết đầu vào, dùng overload có `finisher`:

```java
// Mẫu overload: State và integrator là phần triển khai riêng của bài toán.
Gatherer.ofSequential(
        State::new,
        integrator,
        (state, downstream) -> {
            if (state.hasPendingValue) {
                downstream.push(state.pendingValue);
            }
        }
);
```

Finisher phù hợp khi Gatherer cần giữ lại phần tử cuối, đóng một nhóm chưa hoàn chỉnh hoặc phát kết quả tổng hợp sau khi đã đọc xong stream.

## 4. Tạo Gatherer có thể kết hợp bằng `of`

Một Gatherer có thể xử lý song song khi thuật toán có thể:

1. Tạo một trạng thái độc lập cho từng phân vùng đầu vào.
2. Xử lý từng phân vùng mà không cần truy cập trạng thái của phân vùng khác.
3. Kết hợp hai trạng thái đã hoàn tất thành một trạng thái tương đương với xử lý dữ liệu theo đúng thứ tự.

Ví dụ tính giá trị lớn nhất là bài toán có thể kết hợp. Mỗi phân vùng tự tìm maximum của nó; combiner chọn maximum giữa hai kết quả cục bộ.

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class CombinableGathererDemo {
    private static final class MaxState {
        private boolean hasValue;
        private int value;

        void accept(int candidate) {
            if (!hasValue || candidate > value) {
                hasValue = true;
                value = candidate;
            }
        }

        MaxState merge(MaxState other) {
            if (other.hasValue) {
                accept(other.value);
            }
            return this;
        }
    }

    static Gatherer<Integer, MaxState, Integer> maximum() {
        return Gatherer.<Integer, MaxState, Integer>of(
                MaxState::new,
                Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
                    state.accept(element);
                    return true;
                }),
                (left, right) -> left.merge(right),
                (state, downstream) -> {
                    if (state.hasValue) {
                        downstream.push(state.value);
                    }
                }
        );
    }

    public static void main(String[] args) {
        int largest = Stream.of(5, 4, 2, 1, 6, 12, 8, 9)
                .parallel()
                .gather(maximum())
                .findFirst()
                .orElseThrow();

        System.out.println(largest);
    }
}
```

Kết quả:

```text
12
```

Trong ví dụ:

- `initializer` tạo `MaxState` mới cho từng lần xử lý hoặc phân vùng.
- `integrator` cập nhật maximum của phân vùng hiện tại. Nó không phát kết quả giữa chừng.
- `combiner` nhận hai trạng thái đã tích lũy và gộp chúng bằng phép lấy maximum. Phép gộp này có tính kết hợp nên kết quả không phụ thuộc cách chia phân vùng.
- `finisher` phát đúng một giá trị maximum sau khi các trạng thái đã được gộp. Nếu stream rỗng, không có giá trị nào được phát.

`Gatherer.of(initializer, integrator, combiner, finisher)` tạo Gatherer có khả năng được đánh giá song song. Điều đó không có nghĩa runtime bắt buộc phải chạy nhiều thread trong mọi trường hợp; nó chỉ có nghĩa Gatherer cung cấp quy tắc kết hợp để thư viện có thể chia và gộp công việc.

## 5. Điều kiện để combiner đúng

Combiner là phần khó nhất khi thiết kế Gatherer song song. Không thể chỉ ghép hai đối tượng trạng thái tùy ý rồi xem kết quả là đúng. Hàm kết hợp phải bảo toàn ý nghĩa của toàn bộ phép biến đổi.

Để runtime có thể nhóm các phép gộp theo nhiều cấu trúc cây mà vẫn giữ kết quả, combiner phải có tính kết hợp về mặt ngữ nghĩa:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Tính kết hợp cho phép runtime gộp các phân vùng theo nhiều cấu trúc cây khác nhau mà không làm thay đổi kết quả. Với dữ liệu có thứ tự, combiner nhận trạng thái bên trái của phần đầu vào trước và trạng thái bên phải của phần đầu vào sau; nếu thuật toán phụ thuộc thứ tự, phải giữ đúng vai trò trái/phải. Không phải bài toán nào cũng cần tính giao hoán, nhưng không được đảo thứ tự hai phân vùng nếu kết quả phụ thuộc encounter order.

Ví dụ, `max(left, right)` có tính kết hợp và giao hoán. Phép nối chuỗi có thể có tính kết hợp nhưng không giao hoán: `"ab" + "cd"` khác `"cd" + "ab"`. Với phép nối chuỗi, combiner vẫn có thể kết hợp song song nếu luôn ghép phần trái trước phần phải.

Một số bài toán phụ thuộc lịch sử phần tử theo thứ tự như loại bỏ trùng lặp liền kề, phân tích cú pháp trạng thái, hoặc phát hiện chuyển trạng thái có thể cần lưu thêm thông tin ranh giới để xây dựng combiner đúng. Nếu không chứng minh được phép gộp tương đương với xử lý tuần tự, hãy dùng `ofSequential(...)`.

## 6. Chọn đúng factory method

| Factory | Trạng thái | Khả năng song song | Khi nào dùng |
| --- | --- | --- | --- |
| `Gatherer.ofSequential(integrator)` | Không có state (`Void`) | Không | Biến đổi tuần tự, không cần finisher |
| `Gatherer.ofSequential(integrator, finisher)` | Không có state (`Void`) | Không | Stateless nhưng cần hành động cuối |
| `Gatherer.ofSequential(initializer, integrator)` | Có state | Không | Stateful, không có combiner đúng |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Có state | Không | Stateful và cần phát kết quả ở cuối |
| `Gatherer.of(integrator)` | Không có state (`Void`) | Có | Stateless, có thể xử lý mỗi phần tử độc lập |
| `Gatherer.of(integrator, finisher)` | Không có state (`Void`) | Có | Stateless và cần hành động cuối |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Có state | Có | Có trạng thái cục bộ và phép gộp đúng |

Với Gatherer không cần trạng thái, `Gatherer.of(integrator)` là lựa chọn gọn. Ví dụ minh họa một thao tác biến đổi tương đương `map`:

```java
static <T, R> Gatherer<T, ?, R> mapWithGatherer(
        java.util.function.Function<? super T, ? extends R> mapper) {
    return Gatherer.of(
            (unused, element, downstream) ->
                    downstream.push(mapper.apply(element))
    );
}
```

Trong thực tế, hãy dùng `Stream.map(...)` cho phép ánh xạ thông thường. Ví dụ trên chỉ nhằm minh họa Gatherer stateless; custom Gatherer hữu ích khi cần một intermediate operation phức tạp hơn các thao tác Stream chuẩn.

Hàm `mapper` được capture phải tuân thủ yêu cầu không can thiệp nguồn và không phụ thuộc vào mutable state thay đổi trong lúc pipeline chạy. `Gatherer.of(integrator)` không tự làm cho một lambda có side effect trở nên an toàn khi xử lý song song.

## 7. `Integrator.of` và `Integrator.ofGreedy`

Mọi integrator đều trả về boolean. Hai factory method giúp mô tả rõ hợp đồng:

- `Gatherer.Integrator.of(...)` dùng khi integrator có thể chủ động short-circuit bằng cách trả về `false`.
- `Gatherer.Integrator.ofGreedy(...)` dùng khi integrator luôn muốn tiếp tục đọc đầu vào; nó chỉ cần chuyển tiếp trạng thái downstream không còn nhận thêm phần tử. Runtime có thể dựa vào đặc tính này để tối ưu vì integrator không tự dừng sớm.

Ví dụ maximum ở phần trước dùng `ofGreedy` vì nó phải đọc toàn bộ đầu vào để biết giá trị lớn nhất. Ngược lại, Gatherer tìm phần tử đầu tiên thỏa điều kiện có thể phát kết quả rồi trả về `false` để dừng sớm; trường hợp đó dùng `Integrator.of(...)`.

Khi integrator phát phần tử, cần tôn trọng kết quả của `downstream.push(...)`. Nếu downstream trả về `false`, không được tiếp tục phát thêm phần tử. `Downstream.isRejecting()` có thể được dùng như một gợi ý để biết bước tiếp theo đã từ chối dữ liệu, nhưng đây là kiểm tra best-effort; kết quả `push` vẫn là tín hiệu trực tiếp cho lần phát hiện tại.

## 8. Quy tắc quản lý state và downstream

Để Gatherer hoạt động đúng cả trong pipeline tuần tự lẫn song song, hãy giữ các quy tắc sau:

- Mỗi lần gọi `initializer` phải tạo trạng thái mới, độc lập. Không trả về cùng một đối tượng mutable dùng chung cho nhiều phân vùng.
- Không lưu tham chiếu `state` hoặc `downstream` ra ngoài thời gian thực thi của hàm nhận chúng; không chuyển chúng sang thread khác.
- Khi state đã được đưa vào `combiner` hoặc `finisher`, runtime sẽ không đưa state đó trở lại `integrator`.
- Combiner phải trả về trạng thái hợp nhất hợp lệ. Sau khi hai state được kết hợp, chỉ tiếp tục dùng state kết quả.
- Finisher chỉ chạy sau khi đầu vào của Gatherer đã được xử lý; nó có thể phát thêm kết quả qua downstream.
- Các phương thức `initializer()`, `integrator()`, `combiner()` và `finisher()` phải trả về những hàm có ngữ nghĩa nhất quán giữa các lần gọi.
- Không dùng side effect bên ngoài để truyền dữ liệu giữa các phân vùng. Hãy đưa thông tin cần thiết vào state và combiner.

Một state không cần thread-safe nếu mỗi phân vùng sở hữu state riêng và combiner chỉ chạy sau khi hai phân vùng đã hoàn tất tích lũy. Tuy vậy, object được tham chiếu bên trong state vẫn cần được quản lý đúng nếu nó được chia sẻ từ bên ngoài.

## 9. Kết hợp Gatherer bằng `andThen`

Các Gatherer có thể được ghép thành một Gatherer lớn hơn bằng `andThen(...)`. Đầu ra của Gatherer thứ nhất trở thành đầu vào của Gatherer thứ hai:

```java
Gatherer<Integer, ?, Integer> increment =
        Gatherer.of(Gatherer.Integrator.ofGreedy(
                (unused, value, downstream) -> downstream.push(value + 1)
        ));

Gatherer<Integer, ?, String> toText =
        Gatherer.of(Gatherer.Integrator.ofGreedy(
                (unused, value, downstream) -> downstream.push("value=" + value)
        ));

Gatherer<Integer, ?, String> incrementThenText = increment.andThen(toText);

var result = Stream.of(1, 2, 3)
        .gather(incrementThenText)
        .toList();
```

Kết quả là `[value=2, value=3, value=4]`. Có thể viết tương đương bằng hai lần gọi `gather(...)` liên tiếp. `andThen` hữu ích khi muốn đóng gói một chuỗi biến đổi thành một intermediate operation có thể tái sử dụng.

## 10. Khi nào nên tạo Gatherer riêng?

Trước khi viết Gatherer, hãy kiểm tra xem pipeline có thể biểu diễn bằng các thao tác chuẩn hoặc built-in Gatherers hay không:

- Dùng `map`, `filter`, `flatMap`, `mapMulti` cho các phép biến đổi phổ biến.
- Dùng `Gatherers.windowFixed`, `windowSliding`, `scan`, `fold` hoặc `mapConcurrent` nếu chúng đã đáp ứng yêu cầu.
- Dùng `Gatherer.ofSequential(...)` khi thuật toán có state phụ thuộc encounter order và không có combiner đúng.
- Dùng `Gatherer.of(...)` với combiner khi có thể chứng minh cách gộp state giữ nguyên ngữ nghĩa kết quả.

Không nên thêm Gatherer chỉ để thay thế một `map` hoặc `filter` đơn giản. Custom Gatherer phù hợp khi cần phát nhiều phần tử từ một đầu vào, gom nhiều đầu vào thành kết quả, giữ trạng thái giữa các phần tử, short-circuit theo trạng thái, hoặc tạo một phép biến đổi có thể tái sử dụng và kết hợp trong pipeline.

## 11. Trạng thái theo phiên bản Java

| JDK | JEP | Trạng thái Stream Gatherers |
| --- | --- | --- |
| 22 | [JEP 461](https://openjdk.org/jeps/461) | Preview lần 1 |
| 23 | [JEP 473](https://openjdk.org/jeps/473) | Preview lần 2 |
| 24 | [JEP 485](https://openjdk.org/jeps/485) | Ổn định; API được đưa vào Java SE |
| 25–27 | — | Tiếp tục là API ổn định |

Java 23 là lần preview thứ hai của Stream Gatherers. Từ JDK 24, `Gatherer`, `Gatherer.Integrator`, `Gatherer.Downstream`, `Stream.gather(...)` và `Gatherers` là API chính thức. Vì vậy, mã hướng đến JDK 24 trở lên có thể sử dụng các ví dụ trong bài mà không cần cờ `--enable-preview`.

## Tài liệu tham khảo

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Stream — Java SE 27 API (`gather`)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [JDK 24 Release Notes — Stream Gatherers](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html)
