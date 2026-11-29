# Kiểm thử tương đương tuần tự, song song và kết thúc sớm

Một Custom Gatherer có thể chạy tuần tự hoặc được xử lý song song nếu cung cấp hàm kết hợp trạng thái phù hợp. Ngoài việc kiểm tra kết quả cuối, cần kiểm tra tính đúng đắn của từng phần trạng thái, thứ tự đầu ra và hành vi khi pipeline không cần đọc hết nguồn. Đây là các điểm dễ bị bỏ sót khi Gatherer hoạt động đúng trên một stream nhỏ nhưng sai khi đổi sang `parallelStream()` hoặc khi downstream dừng sớm.

`Gatherer` là API chính thức từ Java 24 theo JEP 485. Java 22 (JEP 461) và Java 23 (JEP 473) là các giai đoạn preview trước khi API được hoàn tất. Các ví dụ trong bài dùng API ổn định trên JDK 24 trở lên, không cần bật `--enable-preview`.

## 1. Bốn hàm quyết định hành vi của Gatherer

Một Gatherer được mô tả bằng ba kiểu và tối đa bốn hàm:

```java
Gatherer<T, A, R>
```

| Thành phần | Vai trò | Điều cần kiểm tra |
| --- | --- | --- |
| `T` | Kiểu phần tử đầu vào | Không tự bỏ qua hoặc tích hợp trùng phần tử trong phần nguồn mà Gatherer tiêu thụ; short-circuit có thể kết thúc phần còn lại |
| `A` | Kiểu trạng thái trung gian | Trạng thái mới được tạo riêng cho mỗi lần khởi tạo/phân vùng |
| `R` | Kiểu phần tử đầu ra | Kết quả có đúng giá trị, số lượng và thứ tự mong muốn |
| `initializer()` | Tạo trạng thái ban đầu | Không trả lại cùng một đối tượng mutable dùng chung cho nhiều lần đánh giá |
| `integrator()` | Xử lý một phần tử đầu vào, cập nhật state và có thể phát đầu ra | Trả `false` khi không muốn nhận thêm phần tử; truyền kết quả `downstream.push` khi downstream từ chối thêm dữ liệu |
| `combiner()` | Ghép hai state của hai phân vùng | Phép ghép phải bảo toàn ngữ nghĩa; thường cần tính kết hợp và phải giữ thứ tự nếu kết quả phụ thuộc thứ tự đầu vào |
| `finisher()` | Thực hiện bước cuối sau khi upstream kết thúc | Chỉ phát kết quả cuối từ state đã được tích hợp hoặc kết hợp xong |

Hai factory method quan trọng:

- `Gatherer.of(initializer, integrator, combiner, finisher)` tạo Gatherer có thể xử lý song song. Combiner phải thực sự ghép được hai trạng thái độc lập.
- `Gatherer.ofSequential(initializer, integrator[, finisher])` tạo Gatherer chỉ xử lý tuần tự. Đây là lựa chọn phù hợp khi logic phụ thuộc một trạng thái duy nhất theo thứ tự hoặc chưa có cách kết hợp đúng.

Nếu dùng combiner mặc định (`Gatherer.defaultCombiner()`), Gatherer chỉ được đánh giá tuần tự. Gọi `.parallel()` trên stream không tự biến Gatherer tuần tự thành Gatherer có thể kết hợp song song.

## 2. Kiểm thử Gatherer có thể chạy song song

Ví dụ đầu tiên xây dựng một Gatherer tính số lượng và tổng của một luồng số. Kết quả chỉ được phát một lần trong `finisher`, sau khi mọi phần tử đã được xử lý. Ta dùng `BigInteger` cho tổng để tránh làm ví dụ kiểm thử bị sai do tràn `long`.

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.LongStream;

public class GathererParallelTest {
    record Summary(long count, BigInteger sum) {}

    static final class SummaryState {
        long count;
        BigInteger sum = BigInteger.ZERO;

        void add(long value) {
            count = Math.incrementExact(count);
            sum = sum.add(BigInteger.valueOf(value));
        }

        SummaryState combine(SummaryState other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }
    }

    static Gatherer<Long, SummaryState, Summary> summarize() {
        return Gatherer.of(
                SummaryState::new,
                (state, value, downstream) -> {
                    state.add(value);
                    return true;
                },
                SummaryState::combine,
                (state, downstream) -> {
                    downstream.push(new Summary(state.count, state.sum));
                }
        );
    }

    public static void main(String[] args) {
        List<Long> values = LongStream.rangeClosed(1, 100_000)
                .boxed()
                .toList();

        Gatherer<Long, SummaryState, Summary> gatherer = summarize();

        Summary sequential = values.stream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        Summary parallel = values.parallelStream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        if (!sequential.equals(parallel)) {
            throw new AssertionError(
                    "Sequential and parallel results differ: "
                            + sequential + " vs " + parallel);
        }

        System.out.println(sequential);
        System.out.println("Sequential and parallel results match.");
    }
}
```

Kết quả dự kiến:

```text
Summary[count=100000, sum=5000050000]
Sequential and parallel results match.
```

`SummaryState::combine` cộng số lượng và tổng của state bên phải vào state bên trái rồi trả lại state đã ghép. Phép cộng số lượng và `BigInteger` có tính kết hợp, nên cách chia nguồn thành các phân vùng khác nhau không làm thay đổi kết quả cuối. Mỗi phân vùng có state riêng do `SummaryState::new` tạo ra; không có biến mutable static dùng chung giữa các integrator.

`findFirst()` lấy kết quả duy nhất do finisher phát ra. Nó không thể làm Gatherer này dừng đọc nguồn sau phần tử đầu tiên, vì muốn tính tổng và số lượng thì Gatherer phải xử lý toàn bộ đầu vào trước khi tạo `Summary`.

## 3. Kiểm tra thứ tự khi kết hợp các phân vùng

Ví dụ tổng ở trên không phụ thuộc thứ tự. Nếu kết quả phụ thuộc encounter order, combiner phải ghép phần bên trái trước phần bên phải. Ví dụ dưới đây minh họa nguyên tắc đó bằng một Gatherer tạo chuỗi từ các phần tử:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;

public class GathererOrderTest {
    static Gatherer<String, List<String>, String> joinInEncounterOrder() {
        return Gatherer.<String, List<String>, String>of(
                ArrayList::new,
                (state, value, downstream) -> {
                    state.add(value);
                    return true;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                },
                (state, downstream) -> {
                    downstream.push(String.join(" -> ", state));
                }
        );
    }

    public static void main(String[] args) {
        List<String> words = List.of("đỏ", "xanh", "vàng", "tím");
        Gatherer<String, List<String>, String> gatherer = joinInEncounterOrder();

        String sequential = words.stream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        String parallel = words.parallelStream()
                .gather(gatherer)
                .findFirst()
                .orElseThrow();

        if (!sequential.equals(parallel)) {
            throw new AssertionError("Encounter order was not preserved");
        }

        System.out.println(sequential);
    }
}
```

Combiner `left.addAll(right)` giữ nguyên thứ tự giữa hai phân vùng. Nếu viết ngược thành `right.addAll(left)` rồi trả về `right`, kết quả có thể đảo thứ tự các đoạn. Đây là ví dụ kiểm tra tính đúng đắn của combiner, không phải cách thay thế `Collectors.joining` hoặc `Stream.toList()` trong ứng dụng thông thường: state giữ toàn bộ phần tử trong bộ nhớ và chỉ phát chuỗi sau khi nguồn kết thúc.

Với Gatherer có đầu ra phụ thuộc thứ tự, hãy kiểm thử ít nhất:

- Stream có encounter order, chẳng hạn `List.stream()` và `List.parallelStream()`.
- Kết quả tuần tự bằng kết quả song song cả về giá trị lẫn thứ tự.
- Các trường hợp nguồn rỗng, một phần tử và nhiều phần tử để kiểm tra combiner với state nhỏ.
- Combiner luôn ghép theo đúng hướng ngữ nghĩa của dữ liệu, không dựa vào thứ tự thread thực thi.

## 4. Kiểm tra Gatherer chỉ xử lý tuần tự

Không phải Gatherer nào cũng có thể kết hợp state một cách đúng đắn. Ví dụ, một phép biến đổi cần giữ một trạng thái duy nhất và dừng ngay tại phần tử đầu tiên không thỏa điều kiện có thể được xây bằng `ofSequential`:

`ofSequential` giữ Gatherer ở chế độ tuần tự ngay cả khi pipeline nguồn được đánh dấu `.parallel()`. Không nên dùng `.parallel()` để kỳ vọng integrator của Gatherer này chạy đồng thời.

```java
import java.util.function.Predicate;
import java.util.stream.Gatherer;

static <T> Gatherer<T, ?, T> takeWhile(Predicate<? super T> predicate) {
    return Gatherer.<T, T>ofSequential(
            (unused, element, downstream) ->
                    predicate.test(element) && downstream.push(element)
    );
}
```

Integrator chỉ phát phần tử nếu predicate còn đúng. Khi gặp phần tử không thỏa điều kiện, nó trả `false`; Stream không đưa thêm phần tử nào vào integrator của Gatherer tuần tự đó. Nếu `downstream.push(element)` trả `false`, kết quả đó cũng được truyền ngược lại để dừng tích hợp.

Ta có thể kiểm tra hành vi với một nguồn vô hạn:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

AtomicInteger inspected = new AtomicInteger();

List<Integer> prefix = Stream.iterate(1, n -> n + 1)
        .peek(ignored -> inspected.incrementAndGet())
        .gather(takeWhile(n -> n <= 5))
        .toList();

if (!prefix.equals(List.of(1, 2, 3, 4, 5))) {
    throw new AssertionError("Unexpected prefix: " + prefix);
}

if (inspected.get() != 6) {
    throw new AssertionError("Expected to inspect the boundary element too");
}

System.out.println(prefix);          // [1, 2, 3, 4, 5]
System.out.println(inspected.get()); // 6
```

Nguồn phải đọc đến `6` để kiểm tra predicate và biết rằng phần tử đó là ranh giới dừng. Phần tử `6` không được phát ra downstream. Đây là kiểm thử kết thúc sớm do chính integrator yêu cầu.

## 5. Kiểm tra downstream dừng nhận dữ liệu

Một trường hợp khác là downstream hoàn tất sớm, chẳng hạn terminal operation `findFirst()`. Khi downstream đã có phần tử đầu tiên, `downstream.push` trả `false`. Integrator nên trả chính giá trị đó để pipeline không tiếp tục tiêu thụ nguồn:

```java
AtomicInteger inspected = new AtomicInteger();

var first = Stream.iterate(1, n -> n + 1)
        .peek(ignored -> inspected.incrementAndGet())
        .gather(takeWhile(n -> true))
        .findFirst();

if (first.orElseThrow() != 1 || inspected.get() != 1) {
    throw new AssertionError("findFirst did not stop the sequential source");
}
```

Trong hai ví dụ này, `peek` chỉ được dùng như bộ đếm quan sát số phần tử nguồn đã đi qua trong một kiểm thử tuần tự. Không dùng side effect của `peek` làm logic nghiệp vụ; Stream có thể tối ưu pipeline và parallel execution không đảm bảo thứ tự hoặc số lần quan sát side effect như một vòng lặp tuần tự.

## 6. Kết thúc sớm trên stream song song có giới hạn gì?

Khi chạy song song, nguồn có thể được chia thành nhiều phân vùng và các phân vùng có thể được xử lý đồng thời. Một phân vùng phía sau có thể đã tích hợp một số phần tử trước khi phân vùng phía trước trả `false`. Theo hợp đồng Gatherer, nếu một phân vùng sớm hơn kết thúc ngắn mạch, đầu ra và state thuộc phần dữ liệu đứng sau điểm dừng có thể bị loại bỏ khi ghép kết quả.

Điều đó dẫn đến hai quy tắc kiểm thử:

1. Kiểm tra kết quả quan sát được của pipeline, không kiểm tra giả định rằng song song chỉ gọi integrator đến đúng phần tử ranh giới.
2. Không đặt side effect không thể đảo ngược vào integrator rồi dựa vào số lần gọi hoặc thứ tự gọi để xác định kết quả nghiệp vụ.

Nếu yêu cầu là dừng nguồn càng sớm càng tốt tại một ranh giới có thứ tự xác định, dùng Gatherer tuần tự và stream tuần tự. Nếu yêu cầu là xử lý song song, hãy thiết kế combiner để kết quả cuối vẫn đúng dù các phân vùng được xử lý theo lịch khác nhau; không dựa vào short-circuit để kiểm soát tác động bên ngoài.

## 7. Checklist kiểm thử cho Custom Gatherer

| Nhóm kiểm thử | Điều cần xác nhận |
| --- | --- |
| State isolation | Mỗi lần đánh giá hoặc phân vùng có state mới; chạy lại cùng Gatherer không rò state từ lần trước |
| Sequential baseline | Kết quả tuần tự đúng với bộ dữ liệu nhỏ, rỗng, một phần tử và dữ liệu biên |
| Parallel equivalence | Gatherer có combiner cho cùng kết quả với tuần tự khi nguồn có encounter order |
| Combiner | Phép ghép đúng ngữ nghĩa, có tính kết hợp; với kết quả phụ thuộc thứ tự phải ghép trái trước phải |
| Finisher | Phát kết quả cuối đúng một lần hoặc đúng số lần thiết kế; không dùng finisher như `finally` để dọn tài nguyên khi pipeline có thể bị exception hoặc hủy |
| Integrator stop | Trả `false` đúng thời điểm và không tích hợp thêm trong đánh giá tuần tự |
| Downstream cancellation | Truyền `false` từ `downstream.push` để dừng khi terminal operation không cần thêm dữ liệu |
| Reuse | Dùng cùng một định nghĩa Gatherer cho nhiều pipeline không làm chia sẻ state mutable |
| Parallel side effects | Không dựa vào thread cụ thể, thứ tự gọi integrator hoặc số lần gọi khi short-circuit song song |

Các phép kiểm thử nên so sánh kết quả có ý nghĩa nghiệp vụ. Với Gatherer phát ra chuỗi, so sánh cả thứ tự. Với Gatherer tổng hợp không phụ thuộc thứ tự, so sánh toàn bộ record kết quả. Nếu cần kiểm thử concurrency thực tế, dùng dữ liệu đủ lớn và công cụ đo/kiểm thử chuyên biệt; `parallelStream()` không cam kết mọi lần chạy đều thực thi đồng thời trên nhiều thread.

## 8. Lỗi thiết kế thường gặp

- **Dùng một state mutable dùng chung:** đặt `ArrayList`, `HashSet` hoặc biến đếm vào field static rồi cập nhật từ integrator. Các phân vùng có thể cùng truy cập state và làm sai kết quả hoặc gây race condition.
- **Initializer trả cùng một instance:** `() -> SHARED_STATE` khiến các pipeline hoặc phân vùng dùng chung một đối tượng. Hãy tạo instance mới trong supplier, ví dụ `ArrayList::new` hoặc `SummaryState::new`.
- **Combiner không đúng ngữ nghĩa:** nối state sai thứ tự, chỉ giữ một nửa dữ liệu hoặc thực hiện phép ghép không có tính kết hợp. Kết quả có thể đúng khi tuần tự nhưng sai khi song song.
- **Tự ý khai báo Gatherer là parallelizable:** `Gatherer.of` yêu cầu combiner đúng. Nếu chưa thể chứng minh và kiểm thử combiner, dùng `ofSequential`.
- **Bỏ qua giá trị trả về:** nếu downstream từ chối thêm dữ liệu, integrator phải truyền `false` để kết thúc đúng. Chỉ dùng `Gatherer.Integrator.ofGreedy` khi integrator luôn tiêu thụ input và không chủ động short-circuit.
- **Kỳ vọng finisher luôn chạy:** finisher là bước cuối khi xử lý upstream kết thúc bình thường; logic dọn dẹp tài nguyên bên ngoài không nên chỉ phụ thuộc vào nó nếu pipeline có thể bị hủy hoặc phát sinh exception.
- **Dùng side effect để suy ra thứ tự:** parallel stream có thể gọi integrator trên nhiều thread và thứ tự thực thi không phải encounter order. Hãy biểu diễn kết quả trong state và combiner thay vì ghi vào log hoặc biến dùng chung rồi dựa vào thứ tự log.

## 9. Phiên bản và tài liệu tham khảo

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | Preview lần đầu |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Preview lần hai |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | API chính thức |
| Java 25–27 | Java SE API | API ổn định trong `java.base` |

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — bối cảnh và mục tiêu thiết kế Stream Gatherers.
- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — bốn hàm, factory `of`/`ofSequential`, yêu cầu đối với state, combiner và short-circuit.
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — hợp đồng boolean trả về, `of` và `ofGreedy`.
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html) — `push` và `isRejecting`.
- [Stream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html) — `gather(Gatherer)` và tương tác với pipeline tuần tự/song song.

Khi xây Custom Gatherer cho JDK hiện đại, hãy bắt đầu bằng một bản tuần tự có kết quả đúng, sau đó chỉ thêm combiner khi có thể xác định rõ cách ghép các state độc lập. Kiểm thử kết quả tuần tự/song song và các đường kết thúc sớm riêng biệt; đừng suy ra tính đúng đắn song song chỉ từ việc ví dụ tuần tự chạy thành công.
