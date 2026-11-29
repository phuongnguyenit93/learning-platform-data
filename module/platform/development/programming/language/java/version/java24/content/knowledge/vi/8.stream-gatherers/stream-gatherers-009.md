# Ghép gatherer bằng `andThen` và quản lý trạng thái từng pipeline

## 1. Bối cảnh: ghép các phép biến đổi Stream thành một gatherer

Khi xử lý đơn hàng, telemetry hoặc chuỗi sự kiện, một pipeline thường gồm **nhiều bước phụ thuộc kết quả của bước trước**: tính tổng lũy kế, chia thành cửa sổ, gộp một nhóm, rồi xuất bản ghi. `Stream.map`, `filter` và `collect` giải quyết nhiều nhu cầu, nhưng không thuận tiện cho một số phép biến đổi có **trạng thái theo thứ tự phần tử** hoặc có quan hệ **một-nhiều, nhiều-một**. Java bổ sung `Gatherer` để viết và ghép những phép biến đổi này trong Stream.

Kể từ **JDK 24**, [JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485) là API **chính thức** thuộc `java.base`, gồm `Stream.gather(...)`, `Gatherer` và `Gatherers`. API vẫn áp dụng trên **JDK 25 LTS, 26 và 27** (mốc cập nhật **29/11/2026**). Với dự án mới, lựa chọn JDK đang được nhà cung cấp hỗ trợ; nếu muốn triển khai lâu dài có thể đặt baseline **JDK 25 LTS**. Lưu ý rằng JDK 22/23 từng đưa Gatherers vào **preview**, nhưng **JDK 24 trở lên không cần `--enable-preview`** riêng cho Stream Gatherers. Không dùng hướng dẫn preview cũ khi viết ứng dụng trên JDK hiện hành.

Mục tiêu của bài học:

1. Hiểu kiểu dữ liệu của `Gatherer<T, A, R>` và cách `andThen` nối đầu ra của một gatherer vào đầu vào của gatherer tiếp theo.
2. Biết khi nào `stream.gather(a).gather(b)` tương đương `stream.gather(a.andThen(b))` và tại sao thứ tự ghép quan trọng.
3. Thiết kế **initializer tạo state mới cho từng lần đánh giá/partition**, không làm rò rỉ kết quả giữa các pipeline.
4. Dùng `Gatherers.scan`, `windowFixed`, `fold` và `Gatherer.ofSequential` trong ví dụ có thể biên dịch bằng JDK 24+.
5. Xử lý đúng giới hạn về chạy song song, kết thúc luồng, short-circuit, khả năng tái sử dụng và kiểm thử.

## 2. Nguyên lý: `Gatherer<T, A, R>` và bốn thành phần vòng đời

Một gatherer đại diện cho **quy tắc biến đổi**, được áp dụng vào một stream khi gọi `gather`. Ba tham số kiểu:

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `T` | Kiểu phần tử đầu vào | `Integer` từ `Stream<Integer>` |
| `A` | Kiểu trạng thái nội bộ, có thể mutable | `Long`, một record/class đếm, buffer; thường được che bằng wildcard `?` |
| `R` | Kiểu phần tử được đẩy sang bước sau | `Long` hoặc `List<Integer>` |

Một custom gatherer có tối đa bốn thành phần:

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `initializer()` | Cung cấp **state mới** để xử lý | State phải thuộc lần đánh giá/partition; tránh trả về đối tượng mutable dùng chung. |
| `integrator()` | Nhận `(state, element, downstream)`, cập nhật state, có thể phát 0, 1 hoặc nhiều kết quả | Phát kết quả bằng `downstream.push(result)`; giá trị boolean từ integrator điều khiển có tiếp tục nhận upstream không. |
| `combiner()` | Gộp trạng thái hai partition nếu chạy song song | Phải phù hợp tính kết hợp, thứ tự và ngữ nghĩa. `defaultCombiner()` nghĩa là gatherer chỉ đánh giá tuần tự. |
| `finisher()` | Thực hiện phần cuối khi upstream hết dữ liệu, có thể phát thêm kết quả | Dùng để xả buffer, hoàn tất kết quả `fold` hoặc cửa sổ cuối; chú ý downstream có thể đã từ chối nhận thêm. |

Ví dụ một gatherer đếm/tính tổng lũy kế sử dụng `initializer` để thiết lập biến trạng thái. Khi đầu vào đi qua, mỗi phần tử sẽ cập nhật state rồi chuyển kết quả cho gatherer sau. `initializer` **không phải hàm chạy một lần khi viết ra biến `Gatherer`**; nó là công thức để hệ thống tạo state trong quá trình thực thi terminal operation.

```mermaid
flowchart LR
    A["Stream<T>"] --> B["Gatherer<T, A, R><br/>state A"]
    B -->|push R| C["Gatherer<R, B, U><br/>state B"]
    C -->|push U| D["Terminal operation"]
    E["initializer A"] --> B
    F["initializer B"] --> C
```

Sơ đồ có hai state độc lập. Chữ `B` được dùng trong sơ đồ cho kiểu state thứ hai; nó **không** phải cùng biến với `A` và không có ý nghĩa một bên sở hữu state bên kia.

## 3. `andThen` kết nối đầu ra, giữ đúng thứ tự

Phương thức mặc định:

```java
<RR> Gatherer<T, ?, RR> andThen(
    Gatherer<? super R, ?, ? extends RR> that);
```

Diễn giải: nếu gatherer đầu tiên nhận `T` và phát `R`, gatherer tiếp theo phải **chấp nhận giá trị `R`** (hoặc một kiểu cha phù hợp), rồi phát `RR`. Kết quả là một **gatherer ghép**, nhận `T` và phát `RR`. Kiểu trạng thái của gatherer ghép được che bằng `?` vì state thực tế thuộc nhiều stage nội bộ.

Hai cách dưới đây **tương đương về ngữ nghĩa**:

```java
stream.gather(first).gather(second);
stream.gather(first.andThen(second));
```

Lưu ý `stream` ở hai dòng chỉ minh họa công thức; bạn phải tạo **hai stream mới** nếu muốn thực thi cả hai cách, vì một `Stream` chỉ được thực thi terminal operation một lần.

`andThen` nối **gatherer**, còn `Stream.gather` đưa gatherer vào **pipeline**. Việc gọi `first.andThen(second)` không tự duyệt dữ liệu; xử lý chỉ xảy ra khi có terminal operation như `toList()`, `count()` hoặc `findFirst()`.

### 3.1. Ví dụ thực thi đầy đủ: tính tổng lũy kế rồi chia cửa sổ

Lưu tệp **`ComposedGatherersDemo.java`**:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ComposedGatherersDemo {
    // Stage 1: mỗi giá trị đầu ra là tổng lũy kế đến vị trí hiện tại.
    static final Gatherer<Integer, ?, Integer> PREFIX_TOTAL =
            Gatherers.scan(() -> 0, Integer::sum);

    // Stage 2: tạo cửa sổ 3 phần tử từ kết quả của Stage 1.
    static final Gatherer<Integer, ?, List<Integer>> PIPELINE =
            PREFIX_TOTAL.andThen(Gatherers.windowFixed(3));

    public static void main(String[] args) {
        List<List<Integer>> combined =
                Stream.of(1, 2, 3, 4, 5, 6, 7)
                        .gather(PIPELINE)
                        .toList();

        List<List<Integer>> separate =
                Stream.of(1, 2, 3, 4, 5, 6, 7)
                        .gather(PREFIX_TOTAL)
                        .gather(Gatherers.windowFixed(3))
                        .toList();

        System.out.println(combined);
        System.out.println(separate);
        System.out.println(combined.equals(separate));
    }
}
```

Biên dịch/chạy bằng JDK 24, 25, 26 hoặc 27:

```bash
javac --release 24 ComposedGatherersDemo.java
java ComposedGatherersDemo
```

Đầu ra:

```text
[[1, 3, 6], [10, 15, 21], [28]]
[[1, 3, 6], [10, 15, 21], [28]]
true
```

Giải thích từng bước:

| Phần tử nguồn | Sau `scan(() -> 0, Integer::sum)` | Cửa sổ của `windowFixed(3)` |
| --- | --- | --- |
| `1` | `1` | Bắt đầu cửa sổ đầu |
| `2` | `3` | Cửa sổ đầu có `[1, 3]` |
| `3` | `6` | Phát `[1, 3, 6]` |
| `4` | `10` | Bắt đầu cửa sổ thứ hai |
| `5` | `15` | Đang tích lũy |
| `6` | `21` | Phát `[10, 15, 21]` |
| `7` | `28` | Khi kết thúc stream, phát cửa sổ cuối `[28]` |

`scan` duy trì **tổng lũy kế**, còn `windowFixed` duy trì **buffer cửa sổ**. Hai tập trạng thái này không bị trộn chỉ vì ta dùng `andThen`.

### 3.2. Thứ tự ghép đổi kết quả

Nếu thực hiện **chia cửa sổ trước**, rồi tính **tổng của từng cửa sổ**, bạn nhận được dữ liệu khác:

```java
Gatherer<List<Integer>, ?, Integer> sumEachWindow =
        Gatherer.ofSequential((ignored, window, downstream) ->
                downstream.push(
                        window.stream().mapToInt(Integer::intValue).sum()
                )
        );

List<Integer> batchTotals =
        Stream.of(1, 2, 3, 4, 5, 6, 7)
                .gather(Gatherers.<Integer>windowFixed(3)
                        .andThen(sumEachWindow))
                .toList();

System.out.println(batchTotals); // [6, 15, 7]
```

Đoạn trên giả định các `import` ở ví dụ trước. Khác biệt:

- `scan` rồi `windowFixed`: xuất **các cửa sổ chứa giá trị lũy kế**.
- `windowFixed` rồi `sumEachWindow`: xuất **một số tổng cho mỗi cửa sổ**.

Quy tắc thiết kế: vẽ rõ **kiểu và ý nghĩa của kết quả sau mỗi stage** trước khi đặt `andThen`. Hai gatherer đều đúng kiểu generic vẫn có thể tạo nghiệp vụ sai nếu ghép ngược thứ tự.

## 4. Quản lý state: một gatherer có thể tái sử dụng, stream thì không

Một **đối tượng `Gatherer` có thể tái sử dụng** như một định nghĩa phép biến đổi nếu nó tuân thủ hợp đồng API; mỗi lần chạy trên một stream mới sẽ có **state xử lý độc lập**. Ngược lại, một **đối tượng `Stream` không thể dùng lại** sau terminal operation.

Dùng lại `PIPELINE` định nghĩa ở ví dụ chính:

```java
List<List<Integer>> first =
        Stream.of(1, 2, 3)
                .gather(PIPELINE)
                .toList();

List<List<Integer>> second =
        Stream.of(10, 20, 30)
                .gather(PIPELINE)
                .toList();

System.out.println(first);  // [[1, 3, 6]]
System.out.println(second); // [[10, 30, 60]]
```

`scan` của lần chạy thứ hai khởi đầu từ 0, **không lấy tổng `6` còn lại từ lần chạy trước**. `windowFixed` cũng có buffer mới. Biến `static final PIPELINE` chỉ giữ **quy tắc biến đổi**, không giữ danh sách đã tính.

Cần phân biệt rõ ba cấp:

| Cấp | Ví dụ | Có tái sử dụng? |
| --- | --- | --- |
| **Gatherer definition** | `PREFIX_TOTAL`, `PIPELINE`, một custom gatherer không capture state mutable | Có, dùng với nhiều stream mới. |
| **Stream instance** | `Stream.of(1, 2, 3).gather(PIPELINE)` | Không; sau terminal operation đã tiêu thụ. |
| **Mutable state của một lần đánh giá** | Tổng lũy kế, buffer cửa sổ tạo bởi `initializer` | Không được chia sẻ giữa các lần đánh giá/partition độc lập. |

### 4.1. `initializer` phải tạo state mới

Ví dụ custom gatherer tính tổng `long` sau mỗi phần tử:

```java
import java.util.stream.Gatherer;

public final class RunningTotal {
    private RunningTotal() { }

    static final class SumState {
        long total;
    }

    static Gatherer<Integer, ?, Long> runningSum() {
        return Gatherer.<Integer, SumState, Long>ofSequential(
                SumState::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    state.total = Math.addExact(state.total, value.longValue());
                    return downstream.push(state.total);
                })
        );
    }
}
```

Chú ý:

- `SumState::new` là một **supplier tạo đối tượng mới** cho mỗi state mà hệ thống yêu cầu; không lấy một `SumState` mutable dùng chung.
- `state.total` cập nhật trong `integrator` thay vì được capture bên ngoài.
- `Math.addExact` giúp lộ lỗi tràn `long` bằng `ArithmeticException` (lựa chọn của ví dụ, không phải tính năng bắt buộc của Gatherer).
- `ofSequential` nói rõ phép tính tổng theo thứ tự; không giả vờ có thể gộp độc lập các partition mà vẫn bảo toàn dãy prefix.
- `Integrator.ofGreedy(...)` cho biết integrator không tự short-circuit upstream; khi downstream từ chối nhận thêm, hàm vẫn tôn trọng giá trị `downstream.push(...)`.

Sử dụng cùng một định nghĩa với hai stream khác nhau:

```java
Gatherer<Integer, ?, Long> sums = RunningTotal.runningSum();

System.out.println(Stream.of(1, 2, 3).gather(sums).toList());
System.out.println(Stream.of(10, 20).gather(sums).toList());

// [1, 3, 6]
// [10, 30]
```

*Đoạn sử dụng cần `import java.util.stream.Stream;` và đặt trong phương thức hoặc lớp thích hợp.*

### 4.2. Ghép hai custom/stateful stage: hai state độc lập

Kết hợp gatherer `runningSum()` với `scan` có giá trị khởi đầu `100L`:

```java
Gatherer<Integer, ?, Long> firstStage = RunningTotal.runningSum();

Gatherer<Long, ?, Long> secondStage =
        Gatherers.<Long, Long>scan(() -> 100L, Long::sum);

Gatherer<Integer, ?, Long> twoStatePipeline =
        firstStage.andThen(secondStage);

System.out.println(Stream.of(1, 2, 3)
        .gather(twoStatePipeline).toList()); // [101, 104, 110]

System.out.println(Stream.of(10, 20)
        .gather(twoStatePipeline).toList()); // [110, 140]
```

Ở lần chạy đầu, state của stage 1 tạo chuỗi `1, 3, 6`; state **riêng** của stage 2 cộng dồn các giá trị ấy từ `100`, tạo `101, 104, 110`. Ở lần chạy thứ hai, **cả hai** stage khởi tạo lại state theo ngữ nghĩa của gatherer: stage 1 tạo `10, 30`, stage 2 tạo `110, 140`. Đây chính là ý nghĩa **quản lý trạng thái từng pipeline**.

## 5. Lỗi nguy hiểm: state mutable bị capture và dùng chung

Lỗi dễ mắc là đặt accumulator **bên ngoài** `initializer` nhưng lại giả định nó thuộc stream:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public final class LeakyGathererDemo {
    static Gatherer<Integer, ?, Integer> brokenGatherer() {
        int[] shared = {0}; // SAI: mảng mutable bị capture vào closure.
        return Gatherer.ofSequential((unused, value, downstream) -> {
            shared[0] += value;
            return downstream.push(shared[0]);
        });
    }

    public static void main(String[] args) {
        var broken = brokenGatherer();
        System.out.println(Stream.of(1, 2).gather(broken).toList());
        System.out.println(Stream.of(1, 2).gather(broken).toList());
    }
}
```

Trong trình tự chạy tuần tự đơn giản, kết quả có thể là:

```text
[1, 3]
[4, 6]
```

Lần chạy thứ hai không được reset về `0` vì **cùng mảng `shared` tồn tại trong closure của gatherer**. Trong thực thi đồng thời, vấn đề còn nghiêm trọng hơn: các lần chạy chia sẻ dữ liệu mutable, có nguy cơ tranh chấp và mất tính đúng. Dù thay bằng `AtomicInteger` hoặc `ThreadLocal` để tránh một số race condition, **ngữ nghĩa mỗi pipeline có state riêng vẫn không được bảo đảm**.

Cách đúng là chuyển accumulator vào state do `initializer` tạo:

```java
static final class SumState {
    int value;
}

static Gatherer<Integer, ?, Integer> correctGatherer() {
    return Gatherer.<Integer, SumState, Integer>ofSequential(
            SumState::new,
            Gatherer.Integrator.ofGreedy((state, x, downstream) -> {
                state.value = Math.addExact(state.value, x);
                return downstream.push(state.value);
            })
    );
}
```

Sau đó, cùng một `correctGatherer()` có thể dùng với các stream mới và mỗi lần bắt đầu tổng mới. Một lỗi tương đương cũng có thể xuất hiện khi viết `() -> sharedState` trong `initializer`: cú pháp có supplier nhưng **không sinh object mới**. Với state mutable, hãy dùng `State::new` hoặc `() -> new State(...)`.

### Những gì không được giữ ra ngoài lời gọi

Theo hợp đồng API, implementation không được capture, giữ lại hoặc chia sẻ giữa các thread **tham chiếu đến state** hay `Gatherer.Downstream` lâu hơn thời gian của lời gọi callback đang nhận chúng. Vì vậy:

- Không đưa `state` vào static field, collection toàn cục hoặc callback chạy nền.
- Không giữ `downstream` để gọi `push` sau khi `integrate` hoặc `finish` đã trả về.
- Không dựa vào số lần gọi chính xác của `initializer` hoặc `finisher` để tạo side effect nghiệp vụ; thư viện có quyền tối ưu hóa, chia partition hoặc short-circuit.
- Giữ các tham số cấu hình **bất biến** (ví dụ window size, threshold); tạo dữ liệu đệm mutable qua supplier theo mỗi lần chạy.

Nếu cần đếm số lần thực thi toàn hệ thống, hãy dùng cơ chế metrics riêng và xác định rõ hành vi đồng thời. Metrics là quan sát **bên ngoài pipeline**, không phải state mang ý nghĩa kết quả phép gather.

## 6. `finisher`, dữ liệu đệm và bước ghép cuối chuỗi

Không phải gatherer nào cũng phát kết quả ngay sau mỗi phần tử:

- `scan` thường phát một kết quả cho từng phần tử đầu vào.
- `windowFixed(n)` phát khi đủ `n` phần tử, và có thể phát **cửa sổ cuối chưa đầy** khi upstream kết thúc.
- `fold` tích lũy toàn bộ đầu vào và phát **một giá trị cuối** (qua finisher) nếu pipeline được tiêu thụ đến mức cần giá trị đó.

Ví dụ ghép `windowFixed` với `fold`:

```java
Gatherer<List<Integer>, ?, Integer> sumWindows =
        Gatherers.fold(
                () -> 0,
                (sum, window) ->
                        sum + window.stream().mapToInt(Integer::intValue).sum()
        );

List<Integer> result =
        Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.<Integer>windowFixed(2)
                        .andThen(sumWindows))
                .toList();

System.out.println(result); // [15]
```

Các cửa sổ lần lượt là `[1, 2]`, `[3, 4]` và `[5]`. Khi kết thúc, `fold` phát **một kết quả** `15` cho pipeline. Đừng nhầm `fold` với `scan`: `scan` phát dãy prefix, còn `fold` chỉ phát giá trị tổng hợp cuối.

### Trường hợp short-circuit

Đoạn sau chỉ cần kết quả đầu:

```java
var firstWindow =
        Stream.of(1, 2, 3, 4, 5, 6)
                .gather(Gatherers.windowFixed(2))
                .findFirst();

System.out.println(firstWindow.orElseThrow()); // [1, 2]
```

`findFirst()` có thể khiến downstream **không cần thêm** phần tử. `Gatherer.Downstream.push(value)` trả về `boolean` thể hiện downstream còn nhận dữ liệu không; `Downstream.isRejecting()` có thể được dùng để kiểm tra trạng thái từ chối. Custom integrator phải tôn trọng giao thức này thay vì tiếp tục phát dữ liệu vô hạn hoặc có side effect với các phần tử không cần.

Không suy rằng mọi stage/finisher **chắc chắn chạy hết** trong một pipeline có `findFirst`, `limit` hoặc một gatherer tự short-circuit. Tương tự, nếu stage phía trước là `fold`, nó cần đi qua dữ liệu để tạo kết quả cuối nên `findFirst` sau `fold` không mang ý nghĩa có thể dừng sau phần tử nguồn đầu tiên.

## 7. `andThen` và hiệu năng: ghép không đồng nghĩa song song

`Stream.gather(first).gather(second)` và `Stream.gather(first.andThen(second))` tương đương về **kết quả và hợp đồng**. Một triển khai Stream **có thể** hợp nhất các `gather` liền nhau (*fusion*) để tối ưu, nhưng **không có bảo đảm về tỷ lệ tăng tốc**, số object được tạo hay số lần gọi callback cụ thể.

Với custom gatherer có state:

- `Gatherer.ofSequential(...)` tạo gatherer **tuần tự**; khi thiếu `combiner` hợp lệ, gatherer không thể được đánh giá song song theo cơ chế phân vùng state, dù source stream có `parallel()`.
- `Gatherer.of(initializer, integrator, combiner, finisher)` cho phép cung cấp quy tắc gộp state để xét đến thực thi song song. Mỗi partition cần **state độc lập**, và `combiner` phải đưa ra kết quả đúng bất kể cách chia/gộp được phép.
- Nếu nghiệp vụ là tổng prefix, tìm trạng thái giữa các lần đọc, cửa sổ trượt có phụ thuộc thứ tự, đừng tự thêm combiner “để nhanh hơn” khi không chứng minh được tính tương đương theo encounter order.
- Không kết luận rằng `andThen` làm toàn bộ Stream “chạy một luồng” hoặc “tự động đa luồng”: hành vi còn tùy các stage, combiner và cách đánh giá của Stream.
- `Gatherers.mapConcurrent(maxConcurrency, mapper)` cho phép áp dụng mapper đồng thời bằng virtual threads với giới hạn concurrency, nhưng **không phải công cụ quản lý state cho `andThen`**. Nếu cần nó, phải xét tính an toàn của mapper, I/O, thứ tự kết quả, chi phí và tài nguyên tách biệt.

Ví dụ cần tránh:

```java
// Không chứng minh được tính đúng nếu chỉ gộp hai tổng prefix.
Gatherer.of(
        MyState::new,
        myPrefixIntegrator,
        (left, right) -> {
            left.total += right.total;
            return left;
        },
        myFinisher
);
```

Đây là **mã giả để minh họa lỗi thiết kế**: chưa có định nghĩa `MyState`, `myPrefixIntegrator` hay `myFinisher`. Gộp hai tổng cuối **không tự khôi phục đúng từng giá trị prefix** ở partition phía sau. Hãy chọn `ofSequential` cho phép biến đổi có tính thứ tự rõ ràng như tổng lũy kế, trừ khi bạn đã thiết kế và kiểm chứng thuật toán song song chính xác.

## 8. Tổ chức gatherer để dùng được trong dịch vụ thực tế

Một dịch vụ lập báo cáo xử lý hàng loạt giao dịch có thể tách:

```text
nguồn Integer
    |
    v
runningSum()          (state tổng lũy kế của lần đánh giá)
    |
    v
windowFixed(3)        (state buffer của cùng lần đánh giá)
    |
    v
toList()              (terminal operation)
```

Có thể tạo một factory trả về **định nghĩa ghép** để tái sử dụng:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class ReportPipeline {
    private ReportPipeline() { }

    static Gatherer<Integer, ?, List<Long>> forReports(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        return RunningTotal.runningSum()
                .andThen(Gatherers.windowFixed(batchSize));
    }

    static List<List<Long>> process(List<Integer> values, int batchSize) {
        return values.stream()
                .gather(forReports(batchSize))
                .toList();
    }
}
```

Ở đây `batchSize` là **cấu hình bất biến theo một lần gọi factory**; state mutable vẫn được tạo trong gatherer lúc đánh giá stream. Một cùng gatherer (hoặc factory tạo gatherer mới) có thể dùng cho nhiều request nếu không chứa reference state của request cũ.

Thiết kế thêm lớp kiểm tra nghiệp vụ:

- Nếu dữ liệu có thể rỗng, quyết định rõ: `scan` trên đầu vào rỗng không phát prefix nào, `windowFixed` cũng không tạo cửa sổ.
- Nếu `batchSize` có thể lớn, giới hạn bộ nhớ cho window buffer; `windowFixed` có thể tạo cấu trúc bộ nhớ phụ thuộc kích thước cửa sổ.
- Nếu dữ liệu số có thể vượt `long`, phải chọn chính sách: dùng `Math.addExact` để thất bại có kiểm soát, hoặc `BigInteger` khi cần độ chính xác không giới hạn.
- Nếu cần phát tán kết quả theo request, không giữ state hoặc `Downstream` để sử dụng sau terminal operation.
- Nếu cần đảm bảo tính đúng dưới concurrency, test bằng **nhiều stream mới chạy đồng thời với cùng gatherer definition**; không coi việc dùng `parallel()` là thay thế cho test này.

### 8.1. Biên dịch, runtime và tương thích JDK

Vì Stream Gatherers **final từ JDK 24**, không cần `--enable-preview`:

```bash
java -version
javac -version

javac --release 24 ComposedGatherersDemo.java
java ComposedGatherersDemo
```

Nếu build trên JDK 25/27 với yêu cầu chạy JDK 24+, giữ `--release 24` giúp kiểm soát API và bytecode. Nếu sản phẩm bắt buộc hỗ trợ **Java 21**, không thể sử dụng trực tiếp `java.util.stream.Gatherer`: phải giữ thuật toán bằng vòng lặp/collector hoặc nâng minimum runtime. **Không thể** chỉ dùng `--release 21` rồi kỳ vọng API có từ JDK 24 xuất hiện.

Trong Maven/Gradle/IDE/CI, bảo đảm compiler, test runner và production JVM ít nhất là JDK 24. Khi triển khai trên nhiều vendor/JDK, so sánh chức năng và hiệu năng với dữ liệu thực tế, không dựa vào timing của demo nhỏ.

## 9. Kiểm thử các ranh giới trạng thái và ngữ nghĩa ghép

Tối thiểu nên kiểm tra các trường hợp:

| Test | Cách thử | Kỳ vọng |
| --- | --- | --- |
| **Tính tương đương của phép ghép** | Cùng dữ liệu, hai stream mới: `.gather(a).gather(b)` và `.gather(a.andThen(b))` | Kết quả giống nhau về ngữ nghĩa. |
| **Thứ tự biến đổi** | So sánh `scan -> windowFixed` và `windowFixed -> sumEachWindow` | Kết quả khác đúng theo định nghĩa mỗi stage. |
| **Lặp lại với một gatherer definition** | Gọi `.gather(PIPELINE)` trên hai stream riêng | Pipeline sau không mang state pipeline trước. |
| **Đồng thời** | Dùng cùng custom gatherer an toàn trên nhiều stream mới, chạy concurrent | Không rò state, không race khi state do initializer quản lý. |
| **Stream rỗng** | `Stream.<Integer>empty().gather(PIPELINE).toList()` | Với `scan -> windowFixed`: danh sách rỗng. |
| **Batch cuối không đầy** | 7 số chia nhóm 3 | Nhóm cuối `[28]` được phát khi kết thúc. |
| **Batch size không hợp lệ** | `Gatherers.windowFixed(0)` | `IllegalArgumentException`. |
| **Tràn số** | Gần giới hạn `long` với `Math.addExact` | Phát hiện tràn; không âm thầm wrap-around. |
| **Short-circuit** | `.gather(Gatherers.windowFixed(2)).findFirst()` | Nhận nhóm đầu; không giả định mọi integrator/finisher chạy đến hết. |
| **Parallel** | So sánh tuần tự và `parallel()` trên custom gatherer được thiết kế có combiner | Kết quả phải đúng khi phân vùng/gộp, tránh chia sẻ state mutable. |

Bài tập thực hành:

1. Đổi ví dụ chính thành `Gatherers.scan(() -> 100, Integer::sum)` rồi ghép `windowFixed(2)`. Viết rõ kết quả từng stage trước khi chạy.
2. Tạo `Gatherer<Integer, ?, Long>` từ `RunningTotal.runningSum()` và ghép thêm `Gatherers.scan(() -> 100L, Long::sum)`; chạy trên hai stream khác nhau, giải thích cả hai lần reset state.
3. Viết một custom gatherer loại bỏ các giá trị trùng **liên tiếp**, dùng state tạo từ supplier. Chứng minh kết quả không bị lẫn khi dùng gatherer đó trên nhiều stream mới.
4. Thay `State::new` thành supplier trả về cùng một object mutable; nhận diện lỗi và sửa lại; không dùng thay thế bằng `AtomicInteger` chỉ để che race.
5. Với `windowFixed(4).andThen(fold(...))`, thử input rỗng, 2 phần tử, 4 phần tử và 9 phần tử. Giải thích thời điểm phát kết quả ở `finisher`.
6. Thử `parallel()` với gatherer tuần tự và ghi lại quan sát; giải thích tại sao tính đúng và hiệu năng **không** thể suy chỉ từ tên phương thức `parallel`.

## 10. Các ngộ nhận cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “`andThen` trả về kết quả cuối và chạy pipeline ngay.” | `andThen` trả **định nghĩa gatherer mới**; xử lý diễn ra khi Stream được tiêu thụ. |
| “`andThen` cũng giống `Stream.map(Function).andThen(...)`.” | `Gatherer.andThen` nối hai **gatherer** có thể stateful, nhiều-một, một-nhiều và có finisher; không phải phương thức của `Stream`. |
| “`.gather(a).gather(b)` và `.gather(a.andThen(b))` khác kết quả.” | Hai cách tương đương **về ngữ nghĩa**; khác biệt cài đặt/fusion không bảo đảm hiệu năng khác. |
| “Một gatherer được khai báo `static final` sẽ có accumulator dùng chung.” | `static final` có thể giữ định nghĩa bất biến; **state của mỗi đánh giá** phải do `initializer` tạo. |
| “Đặt `AtomicInteger` ngoài supplier là giải quyết xong.” | Atomicity không tạo độc lập trạng thái giữa các pipeline; kết quả vẫn có thể lẫn nhau. |
| “`initializer` gọi duy nhất một lần trên mọi Stream.” | Khi có partition hoặc tối ưu khác, số state có thể khác; không dựa vào số lần gọi cố định. |
| “Có `parallel()` thì mọi gatherer đều chạy song song.” | Gatherer có `defaultCombiner()` không được đánh giá song song theo phân vùng state. |
| “`fold` và `scan` đều phát kết quả theo mỗi input.” | `scan` phát prefix; `fold` phát kết quả tổng hợp khi kết thúc. |
| “`findFirst()` vẫn chạy mọi stage đến cuối.” | Terminal operation short-circuit có thể làm downstream từ chối kết quả và dừng upstream sớm. |
| “Stream Gatherers vẫn preview trên Java 24.” | **JEP 485 final ở JDK 24**; các ghi chú preview từ tài liệu JDK 22/23 không áp dụng. |

## 11. Tài liệu chính thức để đối chiếu

- [OpenJDK JEP 485 — Stream Gatherers (JDK 24)](https://openjdk.org/jeps/485): cột mốc đưa Gatherers thành API final; mô tả ứng dụng và thiết kế.
- [Oracle Java 24 — `Gatherer` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html): định nghĩa `Gatherer<T,A,R>`, `andThen`, `initializer`, `integrator`, `combiner`, `finisher` và các ràng buộc về state.
- [Oracle Java 24 — `Gatherers` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): `scan`, `fold`, `windowFixed`, `windowSliding` và `mapConcurrent`.
- [Oracle Java 24 — `Stream.gather`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): phép biến đổi trung gian và khả năng fusion khi gọi nhiều `gather`.
- [Oracle Java 27 — `Gatherer` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): kiểm tra hợp đồng không chia sẻ state, thực thi tuần tự/song song và `andThen` còn áp dụng trên JDK mới.
- [dev.java — The Gatherer API](https://dev.java/learn/api/streams/gatherers/): ví dụ do hệ sinh thái Java cung cấp về stateful gatherer, gộp trạng thái khi song song và cách xây dựng custom operation.

**Ghi nhớ:** `andThen` nối đầu ra của gatherer trước vào đầu vào của gatherer sau, tạo **một định nghĩa pipeline có thể tái sử dụng**. Mỗi stage có state riêng; khi stream được đánh giá, các state mutable phải được tạo qua `initializer` cho **lượt đánh giá/partition tương ứng**, không lưu trong biến chia sẻ ngoài closure. `Stream Gatherers` đã final từ **JDK 24**; dù chạy trên JDK 25 LTS hoặc JDK 27, hãy tiếp tục giữ đúng hợp đồng về state, short-circuit và combiner để tránh kết quả sai hoặc rò rỉ dữ liệu giữa các request.
