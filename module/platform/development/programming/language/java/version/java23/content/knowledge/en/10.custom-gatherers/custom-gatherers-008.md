# Thành phần không giữ trạng thái và tránh tác dụng phụ dùng chung

Một custom Gatherer nên mô tả phép biến đổi của từng phần tử bằng các hàm có hành vi ổn định, không phụ thuộc vào biến mutable dùng chung bên ngoài. Khi cần trạng thái để xử lý một chuỗi phần tử, hãy đặt trạng thái đó vào tham số `A` do `initializer()` tạo ra. Cách tổ chức này giúp mỗi lần chạy pipeline và mỗi phân vùng song song có vùng trạng thái riêng, tránh lỗi dữ liệu và kết quả khó dự đoán.

**Gatherer API đã ổn định từ Java 24 qua JEP 485 và tiếp tục có trong JDK 27.** Ví dụ trong bài dùng API `java.util.stream.Gatherer` hiện hành, không cần `--enable-preview`. Từ “không giữ trạng thái” trong bài nói về các thành phần hàm không nắm giữ mutable state dùng chung; một Gatherer vẫn có thể có trạng thái tích lũy riêng khi thuật toán cần điều đó.

## 1. Phân biệt Gatherer không trạng thái và Gatherer có trạng thái

`Gatherer<T, A, R>` có ba tham số kiểu:

| Tham số | Ý nghĩa |
|---|---|
| `T` | Kiểu phần tử đầu vào từ stream phía trước |
| `A` | Kiểu trạng thái trung gian, có thể mutable; thường là chi tiết nội bộ của Gatherer |
| `R` | Kiểu phần tử được đẩy xuống stream phía sau |

Một Gatherer được cấu thành từ tối đa bốn hàm:

- `initializer()` tạo trạng thái trung gian cho một lần xử lý hoặc một phân vùng.
- `integrator()` nhận trạng thái, phần tử đầu vào và `Downstream`; hàm có thể cập nhật trạng thái và đẩy không, một hoặc nhiều kết quả xuống dưới.
- `combiner()` ghép hai trạng thái trung gian khi việc xử lý được chia thành nhiều phân vùng song song.
- `finisher()` thực hiện bước cuối khi phần đầu vào đã được xử lý xong, ví dụ đẩy phần dữ liệu còn lại trong buffer.

Các accessor `initializer()`, `integrator()`, `combiner()` và `finisher()` phải trả về các hàm có ngữ nghĩa tương đương qua những lần gọi khác nhau. Đối tượng hàm có thể được tái sử dụng; vì thế không nên biến việc gọi accessor thành cách cấp phát một callback có trạng thái dùng chung hoặc phụ thuộc vào lần gọi trước.

Gatherer không trạng thái thường dùng `A` là `Void` và factory `Gatherer.of(Integrator)`. JDK nhận biết initializer mặc định là dấu hiệu Gatherer không giữ trạng thái trung gian. Với Gatherer có trạng thái, `A` mô tả nơi lưu trạng thái của lần xử lý; trạng thái được tạo bởi initializer, không đặt trong field mutable dùng chung của object Gatherer.

Điểm phân biệt quan trọng:

- **Thành phần hàm không giữ trạng thái dùng chung:** `integrator`, `combiner`, `finisher` không dựa vào biến mutable bên ngoài để quyết định kết quả; chúng nhận dữ liệu và trạng thái cần thiết qua tham số.
- **Trạng thái của một lần xử lý:** nếu thuật toán cần nhớ phần tử trước, bộ đếm hoặc buffer, nó có thể thay đổi object `A` được truyền vào callback.
- **Trạng thái dùng chung:** biến `static`, field mutable của một Gatherer dùng lại nhiều lần, hoặc object mutable được nhiều callback/phân vùng cùng truy cập. Đây là nguồn gây race condition và kết quả phụ thuộc lịch chạy.

Do đó, “không trạng thái” không có nghĩa mọi Gatherer đều phải bỏ qua `A`. Mục tiêu là cô lập trạng thái theo lần đánh giá và giữ cho các thành phần không phụ thuộc vào một vùng mutable dùng chung.

## 2. Tạo Gatherer không trạng thái bằng `Gatherer.of`

Ví dụ sau tạo một Gatherer chuyển chuỗi thành chữ thường. Mỗi phần tử được xử lý độc lập; không cần bộ đếm, buffer hoặc trạng thái tích lũy:

```java
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Gatherer;

final class TextGatherers {
    private TextGatherers() {
    }

    static Gatherer<String, Void, String> lowercase() {
        return Gatherer.of(
                (Void unused, String value,
                 Gatherer.Downstream<? super String> downstream) ->
                        downstream.push(value.toLowerCase(Locale.ROOT))
        );
    }

    static <T, R> Gatherer<T, Void, R> map(
            Function<? super T, ? extends R> mapper) {
        Objects.requireNonNull(mapper, "mapper");
        return Gatherer.of(
                (Void unused, T element,
                 Gatherer.Downstream<? super R> downstream) ->
                        downstream.push(mapper.apply(element))
        );
    }
}
```

Sử dụng Gatherer:

```java
import java.util.List;
import java.util.stream.Stream;

final class UseTextGatherer {
    public static void main(String[] args) {
        List<String> result = Stream.of("Java", "Gatherer", "Stream")
                .gather(TextGatherers.lowercase())
                .toList();

        System.out.println(result);
    }
}
```

Kết quả:

```text
[java, gatherer, stream]
```

`A` là `Void` vì Gatherer không cần lưu trạng thái. `unused` chỉ là tham số theo chữ ký của `Integrator`; không đọc hoặc ghi nó. `downstream.push(...)` chuyển kết quả sang bước tiếp theo và trả về `false` khi downstream không nhận thêm phần tử. Vì vậy, integrator trả thẳng giá trị này để báo cho pipeline biết có thể tiếp tục nhận input hay phải dừng.

Factory `Gatherer.of(Integrator)` tạo Gatherer không trạng thái và cho phép xử lý song song. Tuy nhiên, điều đó chỉ an toàn khi integrator và các hàm mà nó gọi cũng không dựa vào mutable state dùng chung. Ví dụ `map(mapper)` ở trên yêu cầu `mapper` có hành vi ổn định, không ghi vào một collection hoặc counter dùng chung.

## 3. Tránh mutable state dùng chung trong callback

Đoạn sau có vẻ tiện vì có thể vừa biến đổi dữ liệu vừa ghi lại các phần tử đã thấy:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Gatherer;

final class UnsafeGatherer {
    private static final List<String> SEEN = new ArrayList<>();

    static Gatherer<String, Void, String> recordAndPass() {
        return Gatherer.of((unused, value, downstream) -> {
            SEEN.add(value); // Mutable state dùng chung
            return downstream.push(value);
        });
    }
}
```

Nếu stream chạy song song, nhiều integrator có thể gọi `SEEN.add` cùng lúc. `ArrayList` không hỗ trợ những lần ghi đồng thời đó, nên có thể phát sinh race condition hoặc dữ liệu sai. Ngay cả khi thay bằng collection đồng bộ, chương trình vẫn phụ thuộc vào thứ tự thread được lập lịch, làm thay đổi kết quả quan sát được giữa các lần chạy. Danh sách static còn giữ dữ liệu từ pipeline trước, khiến các lần sử dụng Gatherer ảnh hưởng lẫn nhau.

Không nên sửa vấn đề này bằng cách chỉ bọc collection trong `synchronized` hoặc dùng `AtomicInteger`. Đồng bộ hóa có thể loại bỏ một số race condition, nhưng không làm cho thứ tự cập nhật trở nên xác định, không cô lập dữ liệu giữa các lần chạy và có thể tạo điểm tranh chấp làm mất lợi ích song song.

Hãy để Gatherer chỉ tạo kết quả của phép biến đổi:

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

final class PassThroughExample {
    static Gatherer<String, Void, String> passThrough() {
        return Gatherer.of(
                (unused, value, downstream) -> downstream.push(value));
    }

    public static void main(String[] args) {
        List<String> values = Stream.of("a", "b", "c")
                .gather(passThrough())
                .toList();
    }
}
```

Nếu cần ghi log, lưu audit hoặc cập nhật hệ thống bên ngoài, hãy thực hiện tại một bước terminal được thiết kế cho tác dụng phụ, sau khi đã xác định rõ yêu cầu về thứ tự và xử lý lỗi. Nếu mục tiêu chỉ là thu thập các phần tử, dùng `toList()`, `collect()` hoặc một collector phù hợp thay vì ghi từng phần tử vào biến ngoài từ integrator.

## 4. Khi cần trạng thái, đặt nó trong `A`

Một số phép biến đổi thực sự cần nhớ dữ liệu đã nhận. Ví dụ, gom các phần tử thành từng batch có kích thước cố định và phát ra batch cuối cùng nếu nó chưa đủ kích thước. Trạng thái `pending` phải thay đổi trong lúc xử lý, nhưng nó chỉ thuộc về một lần đánh giá Gatherer.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Gatherer;

final class BatchGatherers {
    private BatchGatherers() {
    }

    private static final class BatchState<T> {
        private final List<T> pending = new ArrayList<>();
    }

    static <T> Gatherer<T, BatchState<T>, List<T>> batches(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        return Gatherer.<T, BatchState<T>, List<T>>ofSequential(
                BatchState::new,
                (state, element, downstream) -> {
                    state.pending.add(element);
                    if (state.pending.size() < batchSize) {
                        return true;
                    }

                    List<T> completed = Collections.unmodifiableList(
                            new ArrayList<>(state.pending));
                    state.pending.clear();
                    return downstream.push(completed);
                },
                (state, downstream) -> {
                    if (!state.pending.isEmpty()) {
                        List<T> remainder = Collections.unmodifiableList(
                                new ArrayList<>(state.pending));
                        downstream.push(remainder);
                    }
                }
        );
    }
}
```

Sử dụng:

```java
import java.util.List;
import java.util.stream.Stream;

final class UseBatchGatherer {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5)
                .gather(BatchGatherers.batches(2))
                .toList();

        System.out.println(batches);
    }
}
```

Kết quả:

```text
[[1, 2], [3, 4], [5]]
```

Trong ví dụ này, `BatchState::new` tạo buffer mới. Integrator chỉ thay đổi buffer nhận qua `state`; nó không ghi vào field của Gatherer hay collection ở phạm vi bên ngoài. Finisher phát ra phần còn lại khi upstream kết thúc. Bản sao không sửa được của từng batch giúp downstream không vô tình thay đổi buffer nội bộ.

`ofSequential(...)` phù hợp ở đây vì ranh giới batch phụ thuộc thứ tự gặp phần tử và ví dụ không cung cấp một combiner đúng để ghép hai buffer từ hai phân vùng mà vẫn giữ chính xác ngữ nghĩa batch. Nó buộc riêng bước gathering chạy tuần tự, thay vì giả vờ rằng có thể xử lý song song an toàn bằng một collection dùng chung.

Nếu thuật toán cần trạng thái và có thể chia input thành các phân vùng độc lập, hãy cung cấp đủ bốn hàm cho `Gatherer.of(initializer, integrator, combiner, finisher)`. Initializer tạo trạng thái riêng cho từng phân vùng; combiner ghép các trạng thái sau khi hai phân vùng đã xử lý xong. Combiner phải giữ đúng ý nghĩa của phép biến đổi khi cách chia input thay đổi. Nếu không xây dựng được phép ghép đúng, hãy chọn `ofSequential`.

Ví dụ minh họa trạng thái đếm cục bộ có thể ghép an toàn:

```java
import java.util.stream.Gatherer;

final class CountGatherers {
    private CountGatherers() {
    }

    private static final class CountState {
        private long count;
    }

    static <T> Gatherer<T, CountState, Long> countElements() {
        return Gatherer.of(
                CountState::new,
                (state, element, downstream) -> {
                    state.count++;
                    return true;
                },
                (left, right) -> {
                    left.count += right.count;
                    return left;
                },
                (state, downstream) -> downstream.push(state.count)
        );
    }
}
```

Mỗi phân vùng có `CountState` riêng. Combiner cộng hai kết quả cục bộ và trả về một trạng thái tổng hợp; không thread nào phải cùng ghi vào một counter toàn cục. Phép cộng có tính kết hợp nên cách nhóm các phân vùng không làm thay đổi kết quả. Trong mã ứng dụng chỉ cần đếm phần tử, hãy ưu tiên `Stream.count()`; ví dụ này dùng để minh họa vòng đời state và combiner của custom Gatherer.

```java
import java.util.List;
import java.util.stream.Stream;

final class UseCountGatherer {
    public static void main(String[] args) {
        List<Long> counts = Stream.of("a", "b", "c", "d")
                .parallel()
                .gather(CountGatherers.countElements())
                .toList();

        System.out.println(counts); // [4]
    }
}
```

## 5. Quy tắc an toàn cho Integrator và Downstream

`Integrator.integrate(state, element, downstream)` trả về `boolean` để báo liệu nó có muốn nhận thêm phần tử đầu vào hay không:

- Trả `true` khi vẫn có thể xử lý phần tử tiếp theo.
- Trả `false` khi Gatherer đã hoàn tất công việc hoặc downstream không còn nhận dữ liệu.
- Nếu một phần tử bị lọc bỏ và không đẩy output, thường trả `true` để tiếp tục xử lý input.
- Nếu đẩy output, hãy kiểm tra và truyền tiếp kết quả của `downstream.push(...)` khi việc từ chối output phải dừng quá trình.

`Downstream` thuộc về lời gọi callback hiện tại. Không lưu nó vào field, không chuyển nó sang thread khác và không giữ tham chiếu tới state được truyền vào callback sau khi callback kết thúc. Đây là ràng buộc của Gatherer API, không chỉ là một quy ước phong cách.

Nếu downstream đã từ chối thêm phần tử, `downstream.isRejecting()` cho phép integrator dừng công việc sớm, tránh tính toán không còn tạo ra kết quả được tiêu thụ. Khi trả `false`, pipeline xem như không còn phần tử nào cần chuyển tiếp cho integrator đó. Vì vậy, không dùng integrator để thực hiện một tác vụ bên ngoài mà chương trình yêu cầu phải chạy đúng một lần cho mọi phần tử; short-circuit có thể khiến một phần input không được xử lý.

## 6. Tác dụng phụ và tính không can thiệp

Stream là lazy: các intermediate operations chỉ chạy khi terminal operation bắt đầu duyệt pipeline. Pipeline có thể dừng sớm khi downstream không cần thêm dữ liệu. Stream implementation cũng có thể bỏ qua một số stage hoặc callback nếu chứng minh được điều đó không làm thay đổi kết quả cần trả về. Do vậy, không dựa vào tác dụng phụ trong integrator, mapper hoặc finisher như một cơ chế bảo đảm ghi nhận mọi phần tử.

Các nguyên tắc thực hành:

1. **Không sửa source đang được duyệt.** Không thêm hoặc xóa phần tử trong collection nguồn từ integrator. Điều này vi phạm non-interference và có thể gây exception hoặc kết quả sai.
2. **Không ghi vào biến mutable dùng chung.** Tránh `static List`, `Map`, counter hoặc object dịch vụ mutable được nhiều callback truy cập.
3. **Không dựa vào thứ tự thực thi callback.** Stream có encounter order có thể bảo toàn thứ tự kết quả, nhưng không đảm bảo integrator của từng phần tử chạy trên cùng thread hoặc theo đúng thứ tự thời gian quan sát được trong parallel pipeline.
4. **Không giữ state hoặc downstream ngoài callback.** Dùng chúng trong thời gian gọi hàm; không lưu vào field, không publish cho thread khác.
5. **Tách tác vụ I/O khỏi phép biến đổi.** Gọi database, gửi message, ghi file hoặc gọi HTTP trong integrator làm pipeline khó retry, khó kiểm thử và có thể tạo tác dụng phụ một phần khi pipeline short-circuit hoặc thất bại.
6. **Ưu tiên kết quả bất biến ở ranh giới.** Nếu cần phát ra batch hoặc object tổng hợp, tạo bản sao độc lập trước khi push xuống downstream.
7. **Chọn đúng mô hình song song.** Dùng `of` với combiner đúng khi trạng thái có thể ghép; dùng `ofSequential` cho logic phụ thuộc thứ tự mà không có combiner hợp lệ.

Nếu cần side effect có chủ đích, hãy thực hiện ở terminal operation phù hợp như `forEach` hoặc `forEachOrdered`, hoặc sau khi đã thu thập kết quả. `forEach` không bảo toàn encounter order trong parallel stream; `forEachOrdered` có bảo đảm thứ tự nhưng có thể hạn chế mức song song. Dù dùng cách nào, vẫn cần xác định cách xử lý exception, retry và tính idempotent của thao tác bên ngoài.

## 7. Checklist khi thiết kế custom Gatherer

- Gatherer có thực sự cần state không? Nếu không, dùng `Gatherer<T, Void, R>` và `Gatherer.of(Integrator)`.
- Nếu cần state, initializer có tạo object mới thay vì trả về một singleton mutable không?
- Integrator có chỉ thay đổi state được truyền vào, thay vì biến static hoặc field dùng chung không?
- Hàm mapper/predicate được capture có ổn định và không sửa source hoặc state dùng chung không?
- Nếu Gatherer song song, combiner có ghép đúng mọi cách chia input hợp lệ không?
- Nếu không có combiner đúng, đã dùng `ofSequential` chưa?
- Callback có truyền tiếp kết quả `downstream.push` và tôn trọng trạng thái rejecting không?
- Có giữ tham chiếu tới state hoặc downstream sau khi callback kết thúc không? Nếu có, hãy thiết kế lại.
- Kết quả có còn đúng khi stream rỗng, downstream short-circuit, chạy nhiều lần hoặc chuyển giữa sequential và parallel không?
- Tác dụng phụ có được chuyển sang terminal stage hoặc bước xử lý riêng không?

## Kết luận

Các thành phần của custom Gatherer nên có hành vi ổn định và tránh mutable state dùng chung. Gatherer không trạng thái dùng `Void` cùng `Gatherer.of(Integrator)`; Gatherer cần tích lũy dữ liệu đặt state trong `A` do initializer tạo. Với xử lý song song, mỗi phân vùng cần trạng thái riêng và combiner phải ghép đúng; khi không thể ghép mà vẫn giữ ngữ nghĩa, dùng `ofSequential`. Không dùng integrator để ghi vào biến toàn cục, sửa stream source hoặc thực hiện side effect mà chương trình kỳ vọng luôn xảy ra cho mọi phần tử.

## Tài liệu tham khảo

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Java SE 27 API — `Gatherer<T, A, R>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Java SE 27 API — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Java SE 27 API — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Java SE 27 API — `Stream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html)
- [Java SE 27 API — package `java.util.stream`, Non-interference, Stateless behaviors and Side-effects](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/package-summary.html)
- [JEP 461 — Stream Gatherers (Preview), JDK 22](https://openjdk.org/jeps/461)
- [JEP 473 — Stream Gatherers (Second Preview), JDK 23](https://openjdk.org/jeps/473)
