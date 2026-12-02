# Ví dụ khử trùng lặp liên tiếp hoặc gom nhóm theo điều kiện

Custom Gatherer cho phép xây dựng một intermediate operation của Stream khi `map()`, `filter()` hoặc `flatMap()` chưa diễn đạt được quy tắc xử lý. Hai bài toán điển hình là nhớ phần tử trước để loại bỏ các giá trị trùng liên tiếp, hoặc giữ một nhóm đang mở rồi phát nhóm đó khi gặp phần tử không còn thỏa điều kiện.

Điểm cốt lõi của một Gatherer tùy biến là quản lý state có vòng đời rõ ràng, xử lý từng phần tử qua integrator và gửi kết quả xuống downstream. Nếu Gatherer cần giữ dữ liệu đến cuối nguồn, finisher sẽ phát phần còn lại. Các ví dụ trong bài dùng API chính thức từ Java 24, không cần bật preview.

## Trạng thái API

Stream Gatherers được preview trong Java 22 và Java 23, sau đó hoàn tất bằng JEP 485 trong Java 24:

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 22 | JEP 461 | Preview lần đầu |
| Java 23 | JEP 473 | Preview lần thứ hai |
| Java 24 | JEP 485 | Chính thức, không còn preview |
| Java 25, 26 và 27 | — | API ổn định |

Các kiểu `Gatherer`, `Gatherers`, `Gatherer.Integrator` và `Gatherer.Downstream` nằm trong `java.util.stream`, thuộc module `java.base`. Từ Java 24, có thể dùng `Stream.gather()` và tự tạo Gatherer mà không cần `--enable-preview`. Khi viết mã cho JDK mới, hãy theo Javadoc của phiên bản đích vì các ví dụ preview cũ có thể khác API cuối cùng.

## Mô hình của một custom Gatherer

`Gatherer<T, A, R>` mô tả phép biến đổi từ các phần tử đầu vào kiểu `T` sang các phần tử đầu ra kiểu `R`, có thể dùng state trung gian kiểu `A`:

```java
Gatherer<T, A, R>
```

| Kiểu | Vai trò |
|---|---|
| `T` | Kiểu phần tử từ upstream |
| `A` | Kiểu state nội bộ mà Gatherer quản lý |
| `R` | Kiểu phần tử phát xuống downstream |

Một Gatherer có thể được xây dựng từ bốn hàm:

| Thành phần | Vai trò | Thời điểm gọi |
|---|---|---|
| Initializer | Tạo state mới | Khi bắt đầu một lần thực thi hoặc một partition |
| Integrator | Xử lý một phần tử đầu vào, cập nhật state và có thể phát kết quả | Với từng phần tử upstream |
| Combiner | Ghép hai state độc lập thành một state | Khi Gatherer hỗ trợ thực thi song song |
| Finisher | Phát dữ liệu còn giữ trong state hoặc hoàn tất xử lý | Khi upstream kết thúc |

Không phải Gatherer nào cũng cần đủ bốn hàm. Với logic phụ thuộc encounter order như so sánh hai phần tử kề nhau hoặc gom nhóm liên tiếp, `Gatherer.ofSequential()` thường là lựa chọn đúng. Factory này nhận initializer, integrator và tùy chọn finisher; nó không yêu cầu combiner.

### Vòng đời xử lý

```text
initializer()
      |
      v
Tạo state mới
      |
      v
Nhận phần tử T từ upstream
      |
      v
integrator(state, element, downstream)
      |
      +---- cập nhật state
      |
      +---- downstream.push(R) ----> bước kế tiếp trong Stream
      |
      +---- return true ----------> nhận phần tử kế tiếp
      |
      +---- return false ---------> dừng nhận input
      |
      v
upstream kết thúc
      |
      v
finisher(state, downstream)
      |
      v
Phát phần dữ liệu còn lại (nếu có)
```

`integrator` có hai cách giao tiếp khác nhau:

- Giá trị trả về `true` nghĩa là Gatherer muốn tiếp tục nhận phần tử đầu vào; `false` nghĩa là dừng tích hợp thêm input.
- `downstream.push(value)` gửi một giá trị đầu ra tới bước kế tiếp. Nó trả về `false` khi downstream không còn nhận thêm phần tử.

Không nhầm hai tín hiệu này. Nếu `push()` trả về `false`, integrator thường phải trả về `false` để dừng upstream. Nếu muốn bỏ qua phần tử hiện tại nhưng tiếp tục đọc nguồn, không gọi `push()` và trả về `true`.

Gatherer không được giữ tham chiếu đến state hoặc `Downstream` lâu hơn thời gian gọi hàm được truyền tham chiếu đó; cũng không chia sẻ các tham chiếu này sang thread khác. State phải do initializer tạo và chỉ được dùng theo vòng đời mà Stream Gatherer quy định.

## Ví dụ 1: loại bỏ các phần tử trùng liên tiếp

Giả sử một luồng sự kiện có trạng thái:

```text
OPEN, OPEN, ACTIVE, ACTIVE, ACTIVE, CLOSED, CLOSED
```

Ta chỉ muốn phát một giá trị khi trạng thái khác trạng thái ngay trước đó:

```text
OPEN, ACTIVE, CLOSED
```

Đây không phải `distinct()` thông thường. `distinct()` loại bỏ mọi giá trị trùng trong toàn bộ Stream, còn yêu cầu này chỉ loại bỏ những phần tử trùng đứng cạnh nhau. Ví dụ `OPEN, ACTIVE, OPEN` phải giữ cả hai lần xuất hiện của `OPEN`.

### Cài đặt Gatherer

```java
import java.util.Objects;
import java.util.stream.Gatherer;

public final class ConsecutiveDistinct {
    private ConsecutiveDistinct() { }

    public static <T> Gatherer<T, ?, T> gatherer() {
        class State {
            boolean hasPrevious;
            T previous;
        }

        return Gatherer.<T, State, T>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    boolean duplicate = state.hasPrevious
                            && Objects.equals(state.previous, element);

                    state.hasPrevious = true;
                    state.previous = element;

                    if (duplicate) {
                        return true;
                    }

                    return downstream.push(element);
                }
        );
    }
}
```

State chỉ cần hai trường:

- `hasPrevious` phân biệt Stream chưa có phần tử nào với trường hợp phần tử trước là `null`.
- `previous` giữ giá trị gần nhất để so sánh với phần tử hiện tại.

Khi gặp phần tử trùng, integrator không phát gì xuống downstream nhưng trả `true` để tiếp tục đọc. Khi gặp phần tử mới, nó cập nhật state rồi gọi `downstream.push(element)`. Kết quả của `push()` được trả thẳng về integrator để tôn trọng yêu cầu dừng của downstream.

### Sử dụng

```java
import java.util.List;
import java.util.stream.Stream;

List<String> states = Stream.of(
                "OPEN", "OPEN", "ACTIVE", "ACTIVE", "ACTIVE", "CLOSED", "CLOSED")
        .gather(ConsecutiveDistinct.gatherer())
        .toList();

System.out.println(states);
```

Kết quả:

```text
[OPEN, ACTIVE, CLOSED]
```

Với đầu vào `[A, B, A]`, kết quả là `[A, B, A]`. Đây là điểm khác biệt quan trọng với `distinct()`, vốn chỉ phát một lần mỗi giá trị trong toàn bộ luồng.

## Ví dụ 2: gom các phần tử liên tiếp có cùng khóa

Một bài toán gần với loại bỏ trùng liên tiếp là gom các phần tử thành nhóm khi chúng có cùng khóa. Khi khóa thay đổi, Gatherer phát nhóm hiện tại rồi bắt đầu nhóm mới.

Ví dụ dữ liệu log có service name:

```text
api, api, billing, billing, search, api
```

Ta muốn nhận các nhóm liên tiếp:

```text
[[api, api], [billing, billing], [search], [api]]
```

Nhóm cuối cùng vẫn phải được phát khi upstream kết thúc, ngay cả khi không có phần tử tiếp theo làm khóa thay đổi. Vì thế ví dụ này cần finisher.

### Cài đặt `groupConsecutiveBy`

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Gatherer;

public final class ConsecutiveGroups {
    private ConsecutiveGroups() { }

    public static <T, K> Gatherer<T, ?, List<T>> groupConsecutiveBy(
            Function<? super T, ? extends K> keyExtractor) {
        Objects.requireNonNull(keyExtractor);

        class State {
            boolean hasGroup;
            K currentKey;
            final List<T> current = new ArrayList<>();
        }

        return Gatherer.<T, State, List<T>>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    K nextKey = keyExtractor.apply(element);

                    if (state.hasGroup
                            && !Objects.equals(state.currentKey, nextKey)) {
                        List<T> completed = Collections.unmodifiableList(
                                new ArrayList<>(state.current));
                        state.current.clear();
                        state.hasGroup = false;

                        if (!downstream.push(completed)) {
                            return false;
                        }
                    }

                    if (!state.hasGroup) {
                        state.currentKey = nextKey;
                        state.hasGroup = true;
                    }

                    state.current.add(element);
                    return true;
                },
                (state, downstream) -> {
                    if (state.hasGroup) {
                        List<T> completed = Collections.unmodifiableList(
                                new ArrayList<>(state.current));
                        downstream.push(completed);
                        state.current.clear();
                        state.hasGroup = false;
                    }
                }
        );
    }
}
```

Integrator thực hiện ba việc:

1. Tính khóa của phần tử hiện tại bằng `keyExtractor`.
2. Nếu khóa khác khóa nhóm hiện tại, tạo bản sao bất biến của nhóm cũ và phát xuống downstream.
3. Bắt đầu nhóm mới nếu cần, thêm phần tử hiện tại rồi tiếp tục đọc upstream.

Finisher phát nhóm cuối cùng còn trong state. Nếu không có finisher, nhóm cuối sẽ bị mất vì không có phần tử kế tiếp để kích hoạt nhánh “khóa thay đổi”.

`Collections.unmodifiableList(new ArrayList<>(...))` tạo snapshot độc lập và không chặn phần tử `null`. Nếu dùng `List.copyOf(...)`, cần bảo đảm các phần tử trong nhóm không null vì `List.copyOf` từ chối null.

### Sử dụng với log entry

```java
import java.util.List;
import java.util.stream.Stream;

record LogEntry(String service, String message) { }

List<LogEntry> logs = List.of(
        new LogEntry("api", "request received"),
        new LogEntry("api", "request validated"),
        new LogEntry("billing", "invoice created"),
        new LogEntry("billing", "payment pending"),
        new LogEntry("search", "index updated"),
        new LogEntry("api", "response sent")
);

List<List<LogEntry>> groups = logs.stream()
        .gather(ConsecutiveGroups.groupConsecutiveBy(LogEntry::service))
        .toList();
```

Các nhóm lần lượt chứa hai log `api`, hai log `billing`, một log `search`, rồi một log `api`. Lần xuất hiện cuối của `api` không nhập vào nhóm đầu vì giữa chúng có nhóm khác. Đây là *grouping consecutive*, không phải `Collectors.groupingBy()`.

## Gom nhóm theo điều kiện thay vì khóa

Không phải lúc nào điều kiện nhóm cũng là bằng nhau của một khóa. Có thể mở rộng cùng mô hình state để so sánh phần tử mới với phần tử trước hoặc với thông tin của nhóm đang mở.

Ví dụ, chia chuỗi số thành các đoạn tăng liên tiếp. Với `[2, 3, 4, 1, 5, 6, 2]`, kết quả mong muốn là `[[2, 3, 4], [1, 5, 6], [2]]`. Điều kiện bắt đầu nhóm mới là `current <= previous`.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;

static Gatherer<Integer, ?, List<Integer>> increasingRuns() {
    class State {
        final List<Integer> current = new ArrayList<>();
    }

    return Gatherer.<Integer, State, List<Integer>>ofSequential(
            State::new,
            (state, value, downstream) -> {
                if (!state.current.isEmpty()
                        && value <= state.current.getLast()) {
                    List<Integer> completed = Collections.unmodifiableList(
                            new ArrayList<>(state.current));
                    state.current.clear();
                    if (!downstream.push(completed)) {
                        return false;
                    }
                }

                state.current.add(value);
                return true;
            },
            (state, downstream) -> {
                if (!state.current.isEmpty()) {
                    downstream.push(Collections.unmodifiableList(
                            new ArrayList<>(state.current)));
                }
            }
    );
}
```

`List.getLast()` có từ Java 21, nên ví dụ này phù hợp với JDK 24 trở lên. Nếu dự án cần dùng API collection cũ hơn, có thể thay bằng `state.current.get(state.current.size() - 1)`.

Ví dụ minh họa cách định nghĩa ranh giới nhóm bằng điều kiện giữa phần tử mới và phần tử cuối của nhóm hiện tại. Với điều kiện phức tạp hơn, nên tách predicate thành một hàm có tên rõ nghĩa và kiểm thử các trường hợp biên như phần tử đầu, phần tử cuối, chuỗi rỗng và giá trị bằng nhau.

## Vì sao các ví dụ dùng `ofSequential()`?

Loại bỏ trùng liên tiếp và gom nhóm liên tiếp đều phụ thuộc encounter order. Nếu Stream bị chia thành nhiều partition, hai phần có thể kết thúc/bắt đầu bằng các giá trị cần so sánh hoặc gộp vào cùng một nhóm. Một combiner đúng phải biết cách ghép phần tử cuối của state bên trái với phần tử đầu của state bên phải, đồng thời giữ đúng thứ tự và quy tắc phát output.

Không có combiner hợp lệ thì không được giả định Gatherer có thể chạy song song. `ofSequential()` diễn đạt chính xác yêu cầu: integrator xử lý lần lượt và không cung cấp combiner. Gọi `.parallel()` ở upstream không biến Gatherer tuần tự thành Gatherer song song.

Nếu thiết kế một Gatherer có thể kết hợp state, dùng `Gatherer.of(initializer, integrator, combiner, finisher)` và phải chứng minh combiner bảo toàn ngữ nghĩa. Combiner không chỉ là thao tác nối hai list một cách máy móc: nó phải đảm bảo kết quả cuối tương đương với xử lý toàn bộ encounter order theo một lượt.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `distinct()` khi chỉ muốn loại trùng liền kề | Làm mất cả những giá trị lặp lại ở vị trí xa nhau | Viết state giữ phần tử trước bằng custom Gatherer |
| Quên phát nhóm cuối trong finisher | Mất dữ liệu còn đệm khi upstream kết thúc | Finisher phải phát phần còn lại |
| Trả `false` khi muốn bỏ qua một phần tử | Dừng đọc toàn bộ upstream | Bỏ qua output nhưng trả `true` |
| Bỏ qua kết quả `downstream.push()` | Tiếp tục làm việc dù downstream đã từ chối output | Propagate `false` từ `push()` về integrator |
| Phát cùng một mutable list rồi tiếp tục sửa nó | Nhiều output cùng phản ánh trạng thái cuối | Phát snapshot độc lập hoặc giá trị bất biến |
| Dùng một state singleton chung cho mọi lần chạy | Trạng thái rò rỉ giữa các pipeline | Tạo state mới trong initializer |
| Viết Gatherer phụ thuộc thứ tự nhưng lại cung cấp combiner sai | Kết quả parallel không tương đương kết quả tuần tự | Dùng `ofSequential()` hoặc chứng minh combiner đúng |
| Giữ tham chiếu `Downstream` sau khi integrator/finisher kết thúc | Vi phạm vòng đời API và có thể gây lỗi thực thi | Chỉ dùng Downstream trong lời gọi hiện tại |

## Cách kiểm thử một custom Gatherer

Trước khi đưa Gatherer vào pipeline thật, kiểm tra tối thiểu các trường hợp:

1. Stream rỗng: finisher không phát nhóm hoặc giá trị giả.
2. Stream chỉ có một phần tử: phần tử phải được phát đúng một lần.
3. Mọi phần tử giống nhau: chỉ phát một giá trị với distinct liên tiếp, hoặc một nhóm duy nhất với group-by-key.
4. Mọi phần tử khác nhau: mỗi phần tử trở thành một nhóm riêng.
5. Phần tử đầu/cuối tạo ranh giới nhóm: finisher vẫn phát nhóm cuối.
6. Downstream short-circuit: integrator tôn trọng kết quả `push()` và không tiếp tục đọc input không cần thiết.
7. Dữ liệu có `null` nếu nghiệp vụ cho phép: classifier và quy tắc so sánh phải xử lý rõ ràng.
8. Nhiều lần chạy cùng một Gatherer instance: initializer phải tạo state mới, không mang state từ lần chạy trước.

Một kiểm tra nhỏ với `toList()` hữu ích cho output đầy đủ; kiểm tra short-circuit nên dùng downstream như `findFirst()` hoặc `limit(1)` để xác nhận Gatherer dừng đúng lúc.

## Khi nào nên dùng custom Gatherer?

| Nhu cầu | Lựa chọn |
|---|---|
| Chuyển từng phần tử một-một | `map()` |
| Mở rộng từng phần tử thành nhiều phần tử | `flatMap()` hoặc `mapMulti()` |
| Loại bỏ mọi phần tử trùng trong toàn bộ Stream | `distinct()` |
| Loại bỏ phần tử trùng chỉ khi đứng cạnh nhau | Custom Gatherer giữ phần tử trước |
| Gom các phần tử liền nhau có cùng khóa | Custom Gatherer có state nhóm và finisher |
| Gom mọi phần tử theo khóa bất kể vị trí | `Collectors.groupingBy()` |
| Gom thành cửa sổ cố định hoặc trượt | `Gatherers.windowFixed()` hoặc `windowSliding()` |
| Cần tích lũy prefix | `Gatherers.scan()` |

Ưu tiên các intermediate operation và built-in Gatherers khi chúng đã diễn đạt đúng yêu cầu. Chỉ viết custom Gatherer khi logic cần state, buffering, phát nhóm ở cuối, điều khiển downstream hoặc quy tắc xử lý riêng. Giữ state nhỏ, không để lộ mutable object ra ngoài và chọn chế độ tuần tự nếu chưa có cách ghép state song song đúng.

## Biên dịch và chạy

Các ví dụ dùng `Gatherer` và `Stream.gather()` ổn định từ Java 24. Biên dịch với JDK 24 trở lên:

```bash
javac --release 24 CustomGathererDemo.java
java CustomGathererDemo
```

Không cần `--enable-preview`. Nếu dự án đặt target cao hơn, thay `24` bằng mức `--release` phù hợp.

## Tài liệu tham khảo

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — hoàn tất Stream Gatherers trong Java 24.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — factory methods, initializer, integrator, combiner, finisher và quy tắc triển khai.
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — semantics của giá trị boolean trả về từ `integrate()`.
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push()` và `isRejecting()`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — intermediate operation `gather()`.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — preview lần đầu trong Java 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — preview lần thứ hai trong Java 23.
