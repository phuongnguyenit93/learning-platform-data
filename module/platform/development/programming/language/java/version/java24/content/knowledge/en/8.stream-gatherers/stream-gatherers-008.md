# `Downstream.push`, short-circuit và xử lý luồng vô hạn với Stream Gatherers

> **Chương:** Stream Gatherers  
> **Module:** `JAVA_VERSION_JAVA24` — học cách áp dụng khả năng của Java 24 trên JDK mới, phân biệt API chuẩn với cơ chế phụ thuộc phiên bản, đồng thời kiểm thử tính đúng, hiệu năng và tương thích khi nâng cấp.  
> **Mốc cập nhật:** 29/11/2026. **Stream Gatherers là API chuẩn từ JDK 24 (JEP 485)**, và các API `Stream.gather`, `Gatherer.Downstream`, `Gatherer.Integrator`, `Gatherers` vẫn có trong Java SE 27. Các ví dụ trong bài dùng API chuẩn Java 24+, **không cần `--enable-preview`**.

## 1. Bài toán: tạo đầu ra nhưng biết lúc nào phải dừng

Stream truyền thống cung cấp `map`, `filter`, `flatMap`, `takeWhile` và `limit`. Với các phép biến đổi phức tạp hơn như phân lô, quét tích lũy, sinh nhiều kết quả từ một phần tử, kiểm tra ngưỡng rồi dừng, Java cung cấp `Stream.gather(Gatherer)`. `Gatherer` là **phép biến đổi trung gian** có thể duy trì state, phát ra 0, 1 hoặc nhiều phần tử cho mỗi đầu vào, và chủ động kết thúc sớm.

Điểm trọng tâm của bài này là sự phối hợp giữa hai tín hiệu:

1. **`downstream.push(result)`**: “Tôi vừa thử chuyển một kết quả sang bước tiếp theo. Bước đó còn muốn nhận thêm không?”
2. **Giá trị trả về của `integrate(state, input, downstream)`**: “Gatherer này còn muốn nhận *phần tử đầu vào tiếp theo* không?”

Hai câu hỏi liên quan nhưng không giống nhau. Nếu downstream đã đủ dữ liệu, integrator cần **chuyển tín hiệu dừng ngược lên** thay vì tiếp tục làm việc; nếu bản thân integrator phát hiện điều kiện dừng, nó có thể trả về `false` ngay cả khi downstream chưa đạt giới hạn.

Sơ đồ một pipeline đồng bộ:

```mermaid
flowchart LR
    A["Upstream Stream"] -->|"đầu vào T"| B["Gatherer.Integrator"]
    B -->|"downstream.push(R)"| C["Các stage sau gather"]
    C --> D["Terminal operation"]
    C -.->|"push trả false: không nhận thêm"| B
    B -.->|"integrate trả false: dừng lấy đầu vào"| A
```

**Tính ổn định:** Java 22–23 từng đưa Gatherers vào preview; **JDK 24 đã hoàn tất JEP 485**. Không áp dụng ghi chú preview cũ từ những trang hướng dẫn chưa cập nhật thay cho Javadoc Java SE 24/27 và JEP 485. Các bản preview cũ không phải giao diện nên dùng để viết ví dụ mới.

## 2. Các thành phần của một Gatherer

Định nghĩa kiểu:

```java
Gatherer<T, A, R>
```

Trong đó `T` là kiểu phần tử đầu vào, `A` là kiểu state nội bộ và `R` là kiểu phần tử đầu ra. State có thể là `Void` với gatherer không lưu trạng thái, hoặc một class/record/list riêng cho phép biến đổi.

| Thành phần | Đầu vào/đầu ra | Vai trò và giới hạn |
|---|---|---|
| `initializer()` | `Supplier<A>` | Khởi tạo state cho lần đánh giá. Không dùng biến `static` chia sẻ để làm state ẩn giữa các pipeline. |
| `integrator()` | `(A state, T element, Downstream<? super R>) → boolean` | Xử lý một đầu vào, có thể phát 0/nhiều kết quả; trả `false` để ngừng lấy thêm đầu vào. |
| `combiner()` | `(A left, A right) → A` | Cho phép ghép state của các phần được xử lý song song; bỏ combiner (mặc định) nếu tính toán phụ thuộc thứ tự và không có phép ghép đúng. |
| `finisher()` | `(A state, Downstream<? super R>) → void` | Tác vụ cuối khi quá trình thu thập kết thúc; thường phát lô còn dở hoặc giá trị tổng hợp cuối. Phải xử lý khả năng downstream đã ngừng nhận. |
| `Stream.gather(...)` | `Stream<T> → Stream<R>` | Nối Gatherer vào pipeline; terminal operation mới kích hoạt việc xử lý. |

Để tạo Gatherer, có thể dùng các factory chuẩn:

- `Gatherer.ofSequential(...)` cho phép biến đổi tuần tự; phù hợp với `takeUntilInclusive`, việc duy trì bộ đếm và các bước phụ thuộc thứ tự.
- `Gatherer.of(...)` cho gatherer có thể song song hóa hợp lệ; nếu có state thì cần combiner mang đúng ngữ nghĩa.
- `Gatherer.Integrator.of(...)` cho integrator **có thể chủ động short-circuit**.
- `Gatherer.Integrator.ofGreedy(...)` khi integrator **không tự khởi xướng short-circuit** và muốn tiêu thụ tất cả input còn được cung cấp, trừ khi downstream ngừng nhận.
- Các gatherer có sẵn `Gatherers.windowFixed`, `windowSliding`, `scan`, `fold`, `mapConcurrent` giải quyết nhiều nhu cầu phổ biến, nên ưu tiên dùng trước khi tự viết.

API chuẩn ghi rõ rằng không được giữ tham chiếu `state` hoặc `Downstream` lại để dùng bên ngoài lần callback được truyền vào. Không chạy luồng nền tự gọi `push` sau khi integrator/finisher đã trả về.

## 3. Hợp đồng của `Downstream.push`

### 3.1. Giá trị trả về nói về **phần tử tiếp theo**

Method:

```java
boolean push(R element);
```

Khi gọi `downstream.push(value)`:

- `true`: downstream **còn có thể** nhận thêm phần tử.
- `false`: downstream **không** nhận thêm phần tử; những lần `push` kế tiếp trên cùng downstream cũng sẽ trả `false`.
- Phần tử **vừa đưa vào** có thể vẫn được downstream chấp nhận, ngay cả khi `push` trả `false` vì nó đã đạt `limit`. **Đừng hiểu `false` là “phần tử hiện tại bị từ chối”.**
- Việc tiếp tục gọi `push` sau khi biết downstream từ chối là không có ích; đừng tạo thêm output, cấp phát bộ nhớ hoặc thực hiện I/O vô nghĩa.

Ví dụ: với `.limit(3)` phía sau Gatherer, lần `push` thứ ba có thể cung cấp **phần tử thứ ba hợp lệ** và đồng thời báo `false` vì đã đủ 3 phần tử. Từ lúc đó integrator nên dừng hoặc kết thúc lượt hiện tại mà không sinh thêm kết quả.

### 3.2. Mẫu đúng khi phát đúng một output cho một input

```java
return Gatherer.<Integer, Integer>ofSequential(
    Gatherer.Integrator.of((ignored, value, downstream) ->
        downstream.push(value * 2)
    )
);
```

Đây là một đoạn **biểu thức trong phương thức** trả về Gatherer, không phải một file đầy đủ. Sau khi đẩy giá trị đã nhân đôi, integrator **trả nguyên boolean từ `push`**. Nhờ vậy tín hiệu “đã đủ” của terminal stage như `limit` hoặc `findFirst` được truyền lên upstream. Với bài toán nhân đôi đơn giản, `Stream.map` vẫn nên là lựa chọn trực tiếp; Gatherer chỉ để minh họa hợp đồng.

### 3.3. `isRejecting()` chỉ là tín hiệu *best effort*

`Gatherer.Downstream.isRejecting()` trả `true` nếu biết downstream không muốn thêm dữ liệu. Nhưng Javadoc mô tả đây là phép kiểm tra **best effort** và **implementation mặc định luôn trả `false`**. Vì vậy:

- `isRejecting() == true` ⇒ có thể tránh công việc phát thêm kết quả.
- `isRejecting() == false` ⇒ **không bảo đảm** rằng lần `push` tiếp theo sẽ trả `true`.
- Sau khi thực sự `push`, **phải xét boolean nó trả về** nếu cần hợp tác dừng; không thể chỉ dựa vào `isRejecting()`.
- Trong các chuỗi gatherer ghép bằng `andThen` hoặc nhiều stage khác, kết quả `isRejecting()` có thể không phản ánh tất cả chi tiết downstream; không được thiết kế correctness dựa trên kết quả `false`.

Tình huống hay gặp: `isRejecting()` hữu ích trong **finisher** để tránh tính toán và đẩy dữ liệu lớn nếu downstream đã được biết là kết thúc. Tuy nhiên, đó là một tối ưu; logic vẫn phải chịu được việc `push` trả `false`.

## 4. Ví dụ hoàn chỉnh: phát nhiều đầu ra và tôn trọng `limit`

Một input có thể phát nhiều output. Khi output thứ nhất khiến downstream dừng, cần **không phát output thứ hai**.

File `PushAndLimitDemo.java`, dùng JDK 24+:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class PushAndLimitDemo {
    // Với mỗi x, phát x và x * 10 theo thứ tự.
    static Gatherer<Integer, ?, Integer> expand() {
        return Gatherer.<Integer, Integer>ofSequential(
            Gatherer.Integrator.of((ignored, value, downstream) -> {
                // Sau push thứ nhất, downstream có thể đã đủ dữ liệu.
                if (!downstream.push(value)) {
                    return false;
                }
                return downstream.push(value * 10);
            })
        );
    }

    public static void main(String[] args) {
        var result = Stream.of(1, 2, 3, 4)
                .gather(expand())
                .limit(3)
                .toList();
        System.out.println(result);
    }
}
```

Kết quả:

```text
[1, 10, 2]
```

Diễn giải: từ `1` có `1` và `10`. Sang `2`, `push(2)` là phần tử kết quả thứ ba và có thể trả `false` vì downstream đã đủ. Integrator lập tức trả `false`, nên **không có** `push(20)`. Ở đây việc tự chủ động dừng không chỉ tiết kiệm công sức mà còn giúp kiểm soát chính xác số output mong muốn.

Một cách triển khai sai:

```java
// SAI: bỏ qua việc downstream đã ngừng nhận.
downstream.push(value);
downstream.push(value * 10);
return true;
```

Khi downstream đã từ chối, `push` sau không mang lại output; quá trình tính toán vẫn có thể chạy thừa và gây tác dụng phụ. Nếu một integrator không tự chủ động dừng nhưng luôn phải phát **nhiều** phần tử, nên kiểm tra từng lần `push` và truyền kết quả dừng lên.

## 5. `short-circuit`: hai nguyên nhân dẫn đến kết thúc

### 5.1. Downstream chủ động kết thúc

Ví dụ:

```java
Stream.iterate(1, n -> n + 1)
      .gather(expand())
      .limit(5)
      .toList();
```

Nguồn `Stream.iterate` là **vô hạn**. Nhưng terminal chỉ yêu cầu 5 output và gatherer truyền tín hiệu dừng, nên pipeline có thể trả về danh sách `[1, 10, 2, 20, 3]` mà không cần duyệt vô hạn phần tử nguồn.

### 5.2. Gatherer tự quyết định kết thúc

Ngược lại, integrator có thể trả `false` **vì điều kiện nghiệp vụ** ngay cả khi downstream vẫn còn muốn nhận:

```java
if (event.isTerminal()) {
    downstream.push(event); // đưa cả event kết thúc vào kết quả
    return false;           // không đọc event tiếp theo
}
return downstream.push(event);
```

Đây là **minh họa riêng lẻ** cho một kiểu `event` có method `isTerminal()`, chưa phải class biên dịch độc lập. Tốt hơn, xem hàm generic `takeUntilInclusive` hoàn chỉnh ngay sau đây. Nó xử lý đồng thời hai lý do dừng.

| Nguyên nhân | Ai báo dừng? | Dấu hiệu | Việc integrator nên làm |
|---|---|---|---|
| `limit(n)` hoặc `findFirst()` sau `gather` đã đủ output | Downstream | `push(...)` trả `false` | Ngừng tạo output mới, trả `false`. |
| Dữ liệu đạt điều kiện kết thúc nghiệp vụ | Chính integrator | Ví dụ `predicate.test(element) == true` | Có thể `push` phần tử cuối rồi trả `false`. |
| Upstream đã hết dữ liệu | Nguồn Stream | Không còn input để gọi integrator | Xử lý `finisher` nếu có, rồi kết thúc. |
| Upstream là vô hạn nhưng gatherer không short-circuit | Không bên nào dừng | Vẫn còn input, không có terminal nào được đáp ứng | Pipeline có thể **không bao giờ trả về**. |

Khi integrator trả `false`, Javadoc coi quá trình đó tương đương với việc không còn phần tử nguồn cho gatherer. **Không nhất thiết đồng nghĩa mọi tài nguyên đã đóng**: stream có nguồn là file, socket hay dữ liệu cần đóng vẫn phải được quản lý bằng cách phù hợp.

## 6. Ví dụ hoàn chỉnh: `takeUntilInclusive` trên luồng vô hạn

Stream có `takeWhile(predicate)` từ Java 9, nhưng nó **loại bỏ** phần tử đầu tiên không thỏa điều kiện. Nếu muốn **giữ cả phần tử kết thúc**, có thể xây dựng Gatherer không lưu state:

File `TakeUntilInclusiveDemo.java`:

```java
import java.util.Objects;
import java.util.function.Predicate;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class TakeUntilInclusiveDemo {
    static <T> Gatherer<T, ?, T> takeUntilInclusive(
            Predicate<? super T> stop) {
        Objects.requireNonNull(stop, "stop");

        return Gatherer.<T, T>ofSequential(
            Gatherer.Integrator.of((ignored, element, downstream) -> {
                // 1) Phát element, kể cả element đạt điều kiện stop.
                boolean wantsMore = downstream.push(element);

                // 2) Trả false nếu downstream đã đủ HOẶC
                //    điều kiện nghiệp vụ muốn dừng.
                return wantsMore && !stop.test(element);
            })
        );
    }

    public static void main(String[] args) {
        var result = Stream.iterate(1, n -> n + 1)
                .gather(takeUntilInclusive(n -> n >= 5))
                .toList();
        System.out.println(result);

        var exclusive = Stream.iterate(1, n -> n + 1)
                .takeWhile(n -> n < 5)
                .toList();
        System.out.println(exclusive);
    }
}
```

Kết quả:

```text
[1, 2, 3, 4, 5]
[1, 2, 3, 4]
```

**Vì sao không treo?** Với `n == 5`, phần tử `5` được đẩy xuống trước, sau đó integrator trả `false`; upstream ngừng cấp phần tử tiếp theo. Không cần `limit` phía sau vì **chính Gatherer** bảo đảm ngừng khi điều kiện xảy ra.

Điều kiện quan trọng: predicate phải **thực sự trở thành true sau hữu hạn đầu vào**. Nếu `stop.test(element)` luôn false trên một nguồn vô hạn và downstream cũng không giới hạn đầu ra, `toList()` sẽ không kết thúc và có thể tiêu hao bộ nhớ vô hạn. Không dùng điều kiện kết thúc dựa vào hy vọng không được chứng minh.

Hàm này cố ý gọi `stop.test` **sau `push`**; nếu downstream vừa trả `false`, biểu thức `&&` không đánh giá predicate nữa. Predicate nên không có side effect để sự tối ưu này không ảnh hưởng nghiệp vụ. Nếu cần kiểm tra **trước khi gửi** và loại bỏ phần tử kết thúc, dùng `takeWhile` hoặc một gatherer với ngữ nghĩa riêng.

## 7. Những phép biến đổi có sẵn trên Stream vô hạn

Không phải gatherer nào cũng phát output ngay khi nhận input. Đặt `limit` ở đâu quyết định khả năng kết thúc.

### 7.1. `windowFixed`: output theo từng nhóm

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowInfiniteDemo {
    public static void main(String[] args) {
        List<List<Integer>> firstTwo = Stream.iterate(1, n -> n + 1)
                .gather(Gatherers.windowFixed(3))
                .limit(2)
                .toList();
        System.out.println(firstTwo);

        var sliding = Stream.iterate(1, n -> n + 1)
                .gather(Gatherers.windowSliding(3))
                .limit(2)
                .toList();
        System.out.println(sliding);
    }
}
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6]]
[[1, 2, 3], [2, 3, 4]]
```

Để phát hai output `windowFixed(3)` đầy đủ, gatherer phải thấy đủ hai nhóm 3 đầu vào. Với `windowSliding(3)`, mỗi output tiếp theo trượt một phần tử. Các danh sách kết quả của hai gatherer chuẩn là **không sửa được**; không dựa vào implementation type của chúng.

Với **nguồn hữu hạn** có ít hơn một window hoàn chỉnh, `finisher` của gatherer chuẩn có thể phát cửa sổ cuối ngắn hơn kích thước yêu cầu. Với **nguồn vô hạn**, không có “cửa sổ cuối” vì input không hết tự nhiên; phải có tiêu chí short-circuit để terminal nhận đủ dữ liệu.

### 7.2. `scan`: có đầu ra tăng dần nên có thể dừng sau N kết quả

```java
var runningSums = Stream.iterate(1, n -> n + 1)
        .gather(Gatherers.scan(() -> 0, Integer::sum))
        .limit(5)
        .toList();

System.out.println(runningSums);
// [1, 3, 6, 10, 15]
```

`scan` sinh một giá trị tích lũy sau mỗi input, nên `limit(5)` phía sau có thể nhận đủ 5 output và kết thúc. Nhưng phép cộng `int` có thể tràn nếu số phần tử quá lớn; nếu cần tổng lớn, dùng `long` hoặc `BigInteger` tùy bài toán.

### 7.3. `fold`: chờ hết upstream mới có kết quả

`Gatherers.fold` phát **một kết quả tổng hợp cuối** sau khi xử lý xong input (không phát từng tổng con như `scan`). Vì vậy:

```java
// SAI về tính kết thúc với nguồn vô hạn: đừng chạy ví dụ này.
Stream.iterate(1, n -> n + 1)
      .gather(Gatherers.fold(() -> 0L, (sum, n) -> sum + n))
      .findFirst();
```

`findFirst()` chỉ kết thúc khi có output; với `fold` trên nguồn vô hạn, output không xuất hiện vì upstream chưa hết. Đặt `limit(1)` **sau** `fold` cũng không giải quyết được vấn đề.

Mẫu **đúng** là giới hạn số input **trước** `fold`:

```java
var sum = Stream.iterate(1, n -> n + 1)
        .limit(8) // upstream có đúng 8 phần tử
        .gather(Gatherers.fold(() -> 0L, (acc, n) -> acc + n))
        .findFirst();

System.out.println(sum); // Optional[36]
```

| Pipeline trên nguồn vô hạn | Có bảo đảm kết thúc? | Nguyên nhân |
|---|---|---|
| `.gather(Gatherers.scan(...)).limit(5).toList()` | **Có**, nếu hàm scan hoàn tất bình thường. | Scan phát output theo từng input; downstream đạt 5 kết quả. |
| `.gather(Gatherers.windowFixed(3)).limit(2).toList()` | **Có** với nguồn sinh phần tử bình thường. | Hai cửa sổ có thể được tạo sau hữu hạn input. |
| `.gather(Gatherers.fold(...)).limit(1).toList()` | **Không**. | Fold chờ input hết; limit sau fold không làm upstream hữu hạn. |
| `.limit(8).gather(Gatherers.fold(...)).toList()` | **Có**. | Upstream được chặn ở 8 input, finisher có thể phát kết quả. |
| `.gather(takeUntilInclusive(...)).toList()` | **Tùy predicate**. | Phải có phần tử thỏa điều kiện trong số hữu hạn input. |
| `.filter(predicate).limit(5).toList()` | **Tùy dữ liệu**. | Nếu đầu vào vô hạn nhưng không bao giờ có đủ 5 phần tử thỏa, pipeline không kết thúc. |

**Quy tắc vận hành:** Với luồng vô hạn, hãy chứng minh rằng sẽ có **hữu hạn input cần đọc trước khi terminal hoàn tất**. Giới hạn output không tự bảo đảm điều đó nếu một stage chỉ phát ra kết quả sau khi đọc hết nguồn hoặc quá nhiều phần tử bị loại bỏ.

## 8. `finisher`, lô dữ liệu còn dở và trạng thái rejecting

Custom gatherer đôi khi phải giữ một phần input tới cuối stream, chẳng hạn nhóm cuối chưa đủ kích thước. Trên nguồn **hữu hạn**, `finisher` giúp đẩy kết quả còn lại. Trên nguồn **vô hạn** không có điểm kết thúc, finisher sẽ không được gọi nếu pipeline không có short-circuit.

### 8.1. Ví dụ tự viết gatherer chia lô

File `BatchGathererDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class BatchGathererDemo {
    static <T> Gatherer<T, ?, List<T>> batches(int size) {
        if (size < 1) {
            throw new IllegalArgumentException("size phải >= 1");
        }

        return Gatherer.<T, List<T>, List<T>>ofSequential(
            ArrayList::new, // state riêng cho lần đánh giá
            Gatherer.Integrator.of((batch, element, downstream) -> {
                batch.add(element);
                if (batch.size() < size) {
                    return true; // Chưa phát output nào: tiếp tục input.
                }

                List<T> complete = List.copyOf(batch);
                batch.clear();
                return downstream.push(complete);
            }),
            (batch, downstream) -> {
                // Có thể không được gửi nếu downstream đã kết thúc.
                if (!batch.isEmpty() && !downstream.isRejecting()) {
                    downstream.push(List.copyOf(batch));
                }
            }
        );
    }

    public static void main(String[] args) {
        System.out.println(
            Stream.of(1, 2, 3, 4, 5)
                  .gather(batches(2))
                  .toList()
        ); // [[1, 2], [3, 4], [5]]

        System.out.println(
            Stream.iterate(1, n -> n + 1)
                  .gather(batches(2))
                  .limit(2)
                  .toList()
        ); // [[1, 2], [3, 4]]
    }
}
```

**Ngữ nghĩa:**

- Integrator giữ tối đa `size` phần tử trong state; khi đạt kích thước, đẩy `List.copyOf(batch)` và trả boolean của `push`. Phương thức `List.copyOf` không chấp nhận phần tử `null`; ví dụ giả định input **không null**. Nếu cần hỗ trợ null, chọn cách sao chép danh sách tương thích với yêu cầu đó.
- Finisher thử đẩy phần còn dở khi stream kết thúc và downstream **chưa được biết là từ chối**. Kiểm tra `isRejecting` giúp tránh làm việc vô ích, nhưng `false` không bảo đảm `push` sẽ thành công.
- Trên luồng vô hạn bị `limit(2)` cắt sau khi có hai batch, downstream không còn muốn output. Không dựa vào finisher để phát một “batch cuối” vì downstream đã đạt giới hạn.
- Nếu chỉ cần phân lô, **ưu tiên `Gatherers.windowFixed(size)`**: nó đã có sẵn, đã được kiểm thử trong JDK và mô tả rõ điều kiện phát batch cuối.

### 8.2. Có thể giả định `finisher` luôn chạy không?

Đặc tả cung cấp hook kết thúc: quá trình gathering bình thường hoặc kết thúc sớm có thể dẫn đến callback finisher; nhưng đối với gatherer có **defaultFinisher**, việc gọi hook rỗng là tùy implementation. Khi đã có finisher riêng, thiết kế nó theo đúng trạng thái và khả năng downstream từ chối.

Không được hiểu finisher là nơi chắc chắn gửi được output bất chấp `limit`/`findFirst`. Nếu downstream đã rejecting thì kết quả mới có thể không được nhận; đồng thời `isRejecting()` không phải cờ tuyệt đối để suy ra kết quả tương lai của `push`. Không đặt logic bắt buộc cho tính nhất quán nghiệp vụ vào việc “chắc chắn terminal nhìn thấy giá trị finisher” trong pipeline đã short-circuit.

## 9. Phân biệt `Integrator.of` và `Integrator.ofGreedy`

Hai factory đều trả một integrator có chữ ký:

```java
boolean integrate(A state, T element, Gatherer.Downstream<? super R> downstream)
```

Nhưng **giao ước với Stream engine** khác nhau:

| Factory | Khả năng | Chọn khi nào? |
|---|---|---|
| `Gatherer.Integrator.of(...)` | Cho phép trả `false` vì điều kiện nội bộ, ngay cả khi downstream vẫn nhận. | `takeUntilInclusive`, phát N phần tử rồi dừng, phát đến ngưỡng, lấy đến dấu kết thúc. |
| `Gatherer.Integrator.ofGreedy(...)` | Khẳng định integrator không tự short-circuit; nó chỉ truyền trạng thái downstream từ chối. | Transformations luôn xử lý mọi input được cung cấp, ví dụ prefix scan thông thường. |

Trong trường hợp `ofGreedy`, engine **được phép bỏ qua boolean trả về từ integrator để tối ưu** vì đã biết gatherer không tự chủ động dừng. Do đó **không dùng `ofGreedy`** nếu cần dừng khi gặp giá trị ngưỡng; lệnh `return false` của bạn có thể không được coi là yêu cầu short-circuit độc lập.

Ví dụ:

```java
// Không tự dừng theo điều kiện dữ liệu:
Gatherer<Integer, ?, Integer> addOne =
        Gatherer.<Integer, Integer>ofSequential(
            Gatherer.Integrator.ofGreedy(
                (ignored, item, out) -> out.push(item + 1)
            )
        );
```

Đây là gatherer minh họa ngữ nghĩa greedy, không phải lý do thay thế `map(n -> n + 1)` trong mã thực tế.

## 10. Tác động của song song hóa và xử lý bất đồng bộ

### 10.1. `ofSequential` giúp tránh lời hứa combiner không đúng

Các gatherer đếm phần tử theo thứ tự, nhận biết “phần tử đầu tiên” hoặc kết thúc theo predicate thường nên dùng `ofSequential`. Khi tự tạo combiner cho gatherer có state, bạn phải bảo toàn ngữ nghĩa của thứ tự gặp phần tử và việc short-circuit giữa các partition. Không chỉ ghép hai danh sách rồi khẳng định mọi phép biến đổi đã đúng.

`Stream.parallel()` **không bảo đảm** một gatherer tùy chỉnh xử lý phân vùng song song: gatherer có combiner mặc định chỉ được đánh giá tuần tự ở stage gather. Ngược lại, nếu có combiner hợp lệ, Stream engine có thể phân hoạch nguồn và kết hợp state; trong trường hợp đó không dựa vào số lượng callback hay thứ tự tác dụng phụ để chứng minh logic.

### 10.2. `mapConcurrent` và việc hủy là *best effort*

JDK 24+ có `Gatherers.mapConcurrent(maxConcurrency, mapper)` dùng **virtual threads**, giới hạn mức đồng thời của mapper và **giữ thứ tự kết quả của stream**. Nếu downstream dừng sớm, các tác vụ đang chạy sẽ được **cố gắng hủy theo best effort**.

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ConcurrentDemo {
    static String lookup(Integer id) {
        // Ví dụ mã đồng bộ giả lập; trong hệ thống thật có thể là I/O.
        return "order-" + id;
    }

    public static void main(String[] args) {
        var firstThree = Stream.iterate(1, n -> n + 1)
                .gather(Gatherers.mapConcurrent(4, ConcurrentDemo::lookup))
                .limit(3)
                .toList();
        System.out.println(firstThree); // [order-1, order-2, order-3]
    }
}
```

**Không** hiểu việc `limit(3)` thành công là mọi lời gọi `lookup` khác chắc chắn đã bị hủy ngay và không có side effect. Task đang tiến hành có thể đã chạy một phần; mapper nên có timeout, cơ chế phản ứng khi bị interrupt và tính idempotent nếu thực hiện I/O/ghi dữ liệu bên ngoài. `mapConcurrent` không tự triển khai chính sách retry, transaction hay điều tiết nguồn dữ liệu từ mạng.

## 11. An toàn bộ nhớ, tài nguyên và tính kết thúc

### 11.1. Tránh giữ toàn bộ input trong state

Những lỗi nghiêm trọng nhất khi xử lý nguồn vô hạn thường đến từ thiết kế state hoặc phép toán terminal:

| Thiết kế | Hệ quả | Hướng khắc phục |
|---|---|---|
| `state.add(element)` cho **mọi** input mà không giới hạn | Bộ nhớ tăng theo số phần tử nhận. | Dùng state có giới hạn như bộ đếm/tổng/cửa sổ kích thước cố định; giữ dữ liệu ra bộ nhớ ngoài theo nhu cầu. |
| `toList()` trên output vô hạn | Không thể hoàn tất và có thể cạn heap. | Đặt giới hạn **có thể chứng minh sẽ đạt được**; hoặc dùng terminal tiêu thụ tuần tự có kế hoạch dừng. |
| `fold` chỉ phát cuối nguồn vô hạn | Không có output để `findFirst/limit` dừng. | Đặt `limit` ở **upstream** hoặc dùng `scan` phát kết quả dần. |
| `windowFixed(veryLargeSize)` | Có thể cấp phát buffer quá lớn trước khi phát window. | Dùng kích thước batch dựa trên tải thực tế; so sánh hiệu quả, heap và GC. |
| Phớt lờ `push(false)` khi fan-out nhiều output | Vẫn tính toán/đẩy thừa output. | Kiểm tra sau từng `push`, truyền `false` lên integrator. |
| Giữ `Downstream` vào field hoặc gọi từ task async sau callback | Vi phạm hợp đồng API, có thể gây race hoặc dùng đối tượng sai vòng đời. | Chỉ dùng `Downstream` trong callback được giao; dùng API concurrent chuẩn hoặc queue thiết kế riêng. |
| Làm side effect trong mapper/integrator rồi kỳ vọng short-circuit hủy sạch | Các tác vụ/một phần xử lý có thể đã chạy. | Idempotency, timeout, kiểm soát retry và kiểm thử hủy. |

### 11.2. Kết thúc sớm không đồng nghĩa đóng nguồn

Nếu nguồn Stream giữ tài nguyên hệ thống, chẳng hạn `Files.lines(path)`, hãy dùng `try-with-resources` để bảo đảm đóng nguồn ngay cả khi gatherer short-circuit:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class FileGatherDemo {
    public static List<String> throughEndMarker(Path file) throws Exception {
        try (Stream<String> lines = Files.lines(file)) {
            return lines
                    .gather(TakeUntilInclusiveDemo.takeUntilInclusive(
                            line -> line.equals("END")))
                    .toList();
        }
    }
}
```

Ví dụ này gọi method `takeUntilInclusive` từ file `TakeUntilInclusiveDemo.java` ở mục 6, nên cần đặt hai file cùng package và biên dịch cùng nhau. Nếu file không chứa `END`, phương thức vẫn dừng khi hết file; nếu có marker, nó giữ marker và ngừng đọc tiếp. Dù theo nhánh nào, `try-with-resources` đóng stream/file đúng vòng đời.

**Phân biệt các khái niệm:**

- **Short-circuit:** giới hạn số phần tử cần lấy để hoàn tất phép tính.
- **Resource cleanup:** đóng stream/file/socket/connection đúng lúc.
- **Backpressure bất đồng bộ:** cơ chế phối hợp nhu cầu giữa producer và consumer theo thời gian. `Downstream.push` trong Gatherer cung cấp **tín hiệu hợp tác dừng trong Stream pipeline**, không phải một giao thức Reactive Streams độc lập với request/cancel từ subscriber.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa và kiểm tra |
|---|---|---|
| `toList()` treo với nguồn `Stream.iterate` | Không có giới hạn hữu hạn được bảo đảm. | Sử dụng `limit`, `takeWhile`, custom gatherer short-circuit hoặc nguồn hữu hạn theo nghiệp vụ. |
| `findFirst()` treo dù đã đặt sau `fold` | `fold` chỉ phát ở finisher, không có output trước khi input hết. | Chặn input bằng `limit` **trước fold** hoặc dùng `scan`. |
| `limit(3)` cho ra đúng 3 phần tử nhưng log thấy tính toán thừa | Integrator bỏ qua boolean của `push` hoặc pipeline có bước tính toán/lookahead. | Xử lý `push(false)` đúng, rồi xác minh bằng benchmark/đếm có kiểm soát; không cam kết số input đã đọc chính xác chỉ từ output. |
| `isRejecting() == false` nhưng `push(...)` trả `false` | `isRejecting` chỉ best effort. | Dùng kết quả `push` làm tín hiệu quyết định khi thực sự phát output. |
| `finisher` không đưa được batch còn dở vào kết quả | Downstream đã ngừng nhận output. | Chỉ phát batch cuối nếu còn nhu cầu; với yêu cầu “luôn flush” dữ liệu nghiệp vụ, dùng cơ chế bền vững riêng ngoài `finisher`. |
| `NullPointerException` trong custom batch | Ví dụ dùng `List.copyOf` với phần tử null. | Xác định rõ chính sách null và dùng cấu trúc phù hợp hoặc lọc trước. |
| `ofGreedy` không dừng khi ngưỡng đạt | Greedy integrator được engine coi là không tự short-circuit. | Dùng `Integrator.of` và trả `false` khi đạt ngưỡng. |
| Pipeline chạy `parallel()` nhưng gatherer chỉ tuần tự | Gatherer có default combiner hoặc được tạo bằng `ofSequential`. | Chỉ thêm combiner nếu chứng minh được đúng đắn khi ghép state; benchmark lại. |
| `mapConcurrent` trả kết quả muộn dù `limit` nhỏ | Có các tác vụ đang chạy, hủy chỉ best effort hoặc có I/O chậm. | Thiết lập timeout, xử lý interrupt, đo p95/p99; không dựa vào hủy tức thời. |
| Compiler báo không tìm thấy `Stream.gather` hoặc `Gatherers` | Baseline JDK thấp hơn 24. | Sử dụng JDK 24+ và `--release 24` hoặc target mới hơn; không dùng cờ preview để bổ sung API thiếu ở JDK cũ. |

## 13. Kiểm thử hiệu quả và bài tập thực hành

Các ví dụ chuẩn trong bài có thể biên dịch bằng **JDK 24+**, không cần cờ preview:

```bash
java --version
javac --version

javac --release 24 PushAndLimitDemo.java
java PushAndLimitDemo

javac --release 24 TakeUntilInclusiveDemo.java
java TakeUntilInclusiveDemo

javac --release 24 WindowInfiniteDemo.java
java WindowInfiniteDemo

javac --release 24 BatchGathererDemo.java
java BatchGathererDemo
```

Các file Java mẫu có thể đặt trong cùng thư mục làm việc, **mỗi file chứa đúng class `public` có tên tương ứng**. Những đoạn code được gắn nhãn “SAI” là minh họa lỗi, không được biên dịch nguyên xi. Với `FileGatherDemo`, cần có `TakeUntilInclusiveDemo` trong cùng package và một file input thực tế.

### 13.1. Bài tập 1: mô phỏng tín hiệu dừng

Với `PushAndLimitDemo`, đổi `limit(3)` thành `limit(1)`, `limit(2)` và `limit(5)`. Dự đoán output trước khi chạy; chú ý phần tử cuối có thể đã được nhận dù `push` trả `false`.

### 13.2. Bài tập 2: thay đổi điều kiện kết thúc

Cho `TakeUntilInclusiveDemo` xử lý `Stream.iterate(1, n -> n + 1)` và dừng khi `n % 7 == 0`. Kết quả kỳ vọng là `[1, 2, 3, 4, 5, 6, 7]`. Thêm `.limit(3)` phía sau Gatherer, xác nhận rằng downstream có thể dừng **trước** khi điều kiện nghiệp vụ đạt tới.

### 13.3. Bài tập 3: kiểm tra giới hạn input/output

Đối chiếu:

```java
// Hữu hạn: 8 input được đưa tới fold.
Stream.iterate(1, n -> n + 1)
      .limit(8)
      .gather(Gatherers.fold(() -> 0L, (sum, n) -> sum + n))
      .findFirst();

// Không hữu hạn: đừng chạy trên nguồn vô hạn không có điểm kết thúc.
Stream.iterate(1, n -> n + 1)
      .gather(Gatherers.fold(() -> 0L, (sum, n) -> sum + n))
      .limit(1)
      .findFirst();
```

Hãy giải thích **vì sao vị trí của `limit`** thay đổi khả năng kết thúc dù cùng dùng `fold`.

### 13.4. Bài tập 4: kiểm thử finisher

Thử `batches(2)` trên input `[]`, `[1]`, `[1,2]` và `[1,2,3]`. Kỳ vọng tương ứng là `[]`, `[[1]]`, `[[1,2]]` và `[[1,2],[3]]`. Thêm `.limit(1)` sau Gatherer và xác minh rằng không cần gửi thêm lô khi downstream đã đủ output.

### 13.5. Bài tập 5: kiểm thử trên runtime mục tiêu

Khi ứng dụng nâng từ JDK 24 lên JDK mới hơn, lập bảng theo dõi **đầu ra, số phần tử upstream xử lý, số lần gọi mapper, bộ nhớ state, thời gian xử lý và hành vi đóng tài nguyên**. So sánh riêng tuần tự và song song nếu có combiner, và test với nguồn vô hạn nhưng có điều kiện dừng hữu hạn. Không kết luận về hiệu năng chỉ từ một lần chạy hoặc chỉ từ số lượng output.

## 14. Kết luận áp dụng trên JDK hiện hành

`Downstream.push` là cầu nối kết quả tới stage tiếp theo. **Giá trị boolean trả về mô tả khả năng nhận thêm output**, còn boolean của `Integrator.integrate` là quyết định **có tiếp tục lấy input** hay không. Giao thức này cho phép Gatherer ngừng sớm cả khi downstream đã đủ dữ liệu lẫn khi chính Gatherer đạt điều kiện dừng.

Với Stream vô hạn, cần xác định rõ điểm kết thúc bằng `limit`, `takeWhile`, một Gatherer có short-circuit đúng hoặc giới hạn input trước những stage chỉ phát kết quả cuối như `fold`. Chọn `scan`/`windowFixed` khi muốn output tăng dần và có thể giới hạn kết quả; tránh giữ state không giới hạn. Chỉ dùng `isRejecting` như một gợi ý tối ưu, không thay thế kết quả `push`. Khi pipeline đụng tới file hoặc I/O, quản lý vòng đời tài nguyên và tác dụng phụ riêng với việc short-circuit.

Stream Gatherers là **API Java chuẩn từ JDK 24**, vẫn hữu ích trên JDK 25–27. Phần lớn ví dụ không phụ thuộc syntax preview hay module incubator; những tính năng khác của Java 24 như AOT, virtual threads, Class-File API hoặc mật mã hậu lượng tử có những quy tắc triển khai và kiểm thử riêng, không được suy diễn từ hành vi của `Downstream.push`.

## 15. Tài liệu chính thức

1. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — JEP chính thức được tích hợp vào JDK 24.
2. [Java SE 24 — `Gatherer`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — initializer, integrator, combiner, finisher và ràng buộc callback.
3. [Java SE 24 — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — hợp đồng `push`, `isRejecting` và hành vi sau khi trả `false`.
4. [Java SE 24 — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — ý nghĩa boolean do integrator trả về và cách tạo greedy integrator.
5. [Java SE 27 — `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) và [`Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — kiểm chứng API vẫn hiện hành.
6. [Java SE 27 — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — `windowFixed`, `windowSliding`, `scan`, `fold` và `mapConcurrent`.
7. [Java SE 27 — `Stream.gather`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — giao điểm Gatherer với Stream và short-circuit.
8. [dev.java — The Gatherer API](https://dev.java/learn/api/streams/gatherers/) — hướng dẫn chuyên sâu về `push`, rejecting state và xử lý finisher (đối chiếu với Javadoc chuẩn khi có khác biệt).
9. [Oracle — Java 24 Release Announcement](https://www.oracle.com/news/announcement/oracle-releases-java-24-2025-03-18/) — xác nhận JEP 485 trong nhóm thư viện Java 24.

> **Lưu ý tài liệu:** Một số trang hướng dẫn `Stream Gatherers` của Oracle vẫn còn phần chú thích “preview” từ các vòng trước khi JEP 485 hoàn tất. Tại thời điểm viết, **Javadoc Java SE 24/27 và JEP 485** là nguồn chính xác để xác định trạng thái chuẩn của API; khi lựa chọn cờ biên dịch, không dùng hướng dẫn preview đó.
