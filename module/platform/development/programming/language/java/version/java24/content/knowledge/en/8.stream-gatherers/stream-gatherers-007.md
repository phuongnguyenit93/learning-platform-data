# Tạo gatherer bằng `of`, `ofSequential` và `Integrator`

> **Trạng thái cập nhật ngày 29/11/2026:** Stream Gatherers đã trở thành API **chính thức từ Java 24** qua [JEP 485](https://openjdk.org/jeps/485). Các kiểu `Gatherer`, `Gatherer.Integrator`, `Gatherer.Downstream` và những factory method trong bài còn được hỗ trợ trên **JDK 25 LTS** và **JDK 27**. Các ví dụ dùng JDK 25 trở lên và **không cần `--enable-preview`**. Java 24 là bản không LTS; khi triển khai thật, chọn bản JDK còn được nhà cung cấp vá lỗi và tương thích với hệ thống.

## 1. Vì sao cần tự tạo Gatherer?

Các phép `map`, `filter`, `flatMap`, `reduce` và `collect` giải quyết phần lớn bài toán Stream thông thường. `Stream.gather(...)` bổ sung khả năng **tạo một phép biến đổi trung gian riêng**, có thể nhớ trạng thái giữa các phần tử, phát không/phát nhiều kết quả cho mỗi đầu vào, dừng sớm hoặc phát nốt dữ liệu khi nguồn kết thúc.

Ví dụ:

- Tổng lũy kế `[2, 3, 4]` → `[2, 5, 9]`.
- Gom `[A, B, C, D, E]` thành `[[A, B], [C, D], [E]]`.
- Dừng đọc **trước** phần tử đầu tiên đạt ngưỡng cho trước.
- Gộp trạng thái độc lập của các phân vùng khi xử lý song song.

Phép `gather` vẫn trả về một `Stream` và có thể đứng giữa pipeline:

```java
List<List<Integer>> groups = Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.windowFixed(2))
        .toList(); // [[1, 2], [3, 4], [5]]
```

Ví dụ trên dùng gatherer có sẵn. Bài này tập trung vào **cách tự xây** gatherer bằng `Gatherer.of(...)`, `Gatherer.ofSequential(...)`, `Gatherer.Integrator.of(...)` và `Gatherer.Integrator.ofGreedy(...)`. Khi `Gatherers.scan`, `windowFixed`, `windowSliding`, `fold` hoặc `mapConcurrent` đã phù hợp, nên ưu tiên dùng implementation chuẩn trước khi viết lại.

## 2. Các tham số kiểu và bốn thành phần

Giao diện chính có dạng `Gatherer<T, A, R>`:

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| `T` | Kiểu phần tử đầu vào | `Integer`, `String` |
| `A` | Kiểu **state riêng** của gatherer (có thể mutable) | `SumState`, `BatchState<String>`; hoặc `Void` khi không dùng state |
| `R` | Kiểu phần tử đầu ra gửi xuống pipeline | `Long`, `List<String>` |

Một gatherer có tối đa bốn chức năng phối hợp:

| Thành phần | Kiểu hàm | Mục đích |
|---|---|---|
| Initializer | `Supplier<A>` | Tạo state mới cho một lượt xử lý/phân vùng. |
| Integrator | `Gatherer.Integrator<A,T,R>` | Tích hợp từng phần tử vào state và tùy ý gửi 0, 1 hoặc nhiều kết quả. |
| Combiner | `BinaryOperator<A>` | Gộp state từ hai phân vùng nếu phép gather hỗ trợ thực thi song song. |
| Finisher | `BiConsumer<A, Gatherer.Downstream<? super R>>` | Xử lý state sau cùng, ví dụ phát một batch còn dư. |

```text
Stream<T> ──► initializer() ──► state A
                                    │
            integrator(state, T, downstream)
                   │                    │
                   ├─ push(0..n giá trị R)
                   └─ true / false: có xử lý tiếp đầu vào không?
                                    │
            combiner(left, right) nếu có chia phân vùng
                                    │
            finisher(state, downstream) ──► Stream<R>
```

Sơ đồ chỉ minh họa hợp đồng. Runtime có thể tối ưu bằng cách không gọi các thành phần mặc định không cần thiết, hoặc tạo nhiều state và gộp chúng theo đồ thị song song.

### Những overload cần phân biệt

| Factory | State | Song song tại gather stage? | Công dụng |
|---|---|---|---|
| `Gatherer.of(integrator)` | Không (`Void`) | **Có khả năng** | Biến đổi độc lập từng phần tử. |
| `Gatherer.of(integrator, finisher)` | Không (`Void`) | Có khả năng | Biến đổi độc lập, có hành động cuối. |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Có | Có khả năng nếu combiner đúng | Tổng hợp state từ nhiều phân vùng. |
| `Gatherer.ofSequential(integrator)` | Không | **Không** tại gather stage | Phép biến đổi không cần song song. |
| `Gatherer.ofSequential(initializer, integrator)` | Có | Không tại gather stage | Tổng lũy kế theo thứ tự input. |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Có | Không tại gather stage | Nhóm phần tử và phát nhóm cuối. |

Ngoài các overload trong bảng, `ofSequential(integrator, finisher)` cũng hỗ trợ trường hợp không state. Tên `ofSequential` chỉ nói về **stage gatherer**; upstream/downstream không nhất thiết bị buộc tuần tự toàn bộ. Ngược lại, factory `of` không tự bảo đảm nhanh hơn hay luôn được chạy song song.

## 3. Hợp đồng `Integrator` và `Downstream`

`Integrator` nhận ba tham số:

```java
boolean integrate(A state, T element, Gatherer.Downstream<? super R> downstream);
```

- Trả **`true`**: vẫn muốn tiếp nhận phần tử nguồn tiếp theo.
- Trả **`false`**: kết thúc việc đưa thêm phần tử nguồn vào gatherer (*short-circuit*). Đây **không phải** tín hiệu “bỏ qua phần tử hiện tại rồi đọc tiếp”.
- `downstream.push(result)` gửi kết quả xuống stage tiếp theo và trả **`true`** nếu downstream còn nhận được, **`false`** nếu không nhận thêm.
- `downstream.isRejecting()` cung cấp tín hiệu *best effort* về việc downstream đã từ chối kết quả; giá trị `false` không bảo đảm mọi push sau này đều thành công.

Hai factory dành cho integrator:

| Factory | Hợp đồng | Dùng khi |
|---|---|---|
| `Gatherer.Integrator.of(...)` | Integrator có thể **chủ động short-circuit** theo điều kiện riêng. | Đến ngưỡng thì dừng, gặp dấu kết thúc, dừng theo logic nghiệp vụ. |
| `Gatherer.Integrator.ofGreedy(...)` | Integrator **không chủ động dừng**; chỉ chuyển tiếp việc downstream không còn muốn nhận. JVM có thể tối ưu dựa vào hợp đồng này. | Ánh xạ mọi phần tử, tạo tổng lũy kế, gom nhóm liên tục. |

Ví dụ minh họa ý nghĩa (chỉ là trích đoạn, không phải chương trình đầy đủ):

```java
// Tự dừng: dùng of, không dùng ofGreedy.
Gatherer.Integrator.of((state, element, downstream) -> {
    if (element >= limit) return false;
    return downstream.push(element);
});

// Không tự dừng: dùng ofGreedy.
Gatherer.Integrator.ofGreedy((state, element, downstream) ->
        downstream.push(element));
```

Không dùng `Integrator.ofGreedy(...)` rồi tự ý `return false` vì đạt ngưỡng riêng: điều đó vi phạm ý nghĩa **greedy**. Một phép lọc muốn **bỏ phần tử nhưng vẫn tiếp tục** có thể không gọi `push` và trả `true`.

**Quy tắc quyền sở hữu:** Không lưu giữ reference của `state` hay `downstream` ngoài thời gian callback được truyền vào. Không cho callback bất đồng bộ, virtual thread hay field static giữ lại rồi gọi `push` về sau. Điều này quan trọng hơn sự khác biệt giữa factory `of` và `ofSequential`.

## 4. Chương trình minh họa hoàn chỉnh

Lưu mã sau vào **`GathererWorkshop.java`** (UTF-8). Tệp dùng năm biến thể tương ứng với các tình huống trong bảng:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GathererWorkshop {

    // (1) Stateless + parallelizable: đổi từng chuỗi độc lập.
    static Gatherer<String, Void, String> normalize() {
        return Gatherer.of(
                Gatherer.Integrator.ofGreedy((unused, text, downstream) ->
                        downstream.push(text.strip().toUpperCase(Locale.ROOT)))
        );
    }

    static final class SumState {
        long total;
    }

    // (2) Stateful + sequential: tổng lũy kế.
    static Gatherer<Integer, SumState, Long> runningSum() {
        return Gatherer.ofSequential(
                SumState::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    state.total = Math.addExact(state.total, value.longValue());
                    return downstream.push(state.total);
                })
        );
    }

    // (3) Stateless + sequential: dừng trước phần tử đầu tiên >= limit.
    static Gatherer<Integer, Void, Integer> beforeAtLeast(int limit) {
        return Gatherer.ofSequential(
                Gatherer.Integrator.of((unused, value, downstream) -> {
                    if (value >= limit) return false;
                    return downstream.push(value);
                })
        );
    }

    static final class BatchState<T> {
        final ArrayList<T> pending = new ArrayList<>();
    }

    // (4) Stateful + sequential + finisher: phát nốt nhóm cuối.
    // Input không chứa null vì List.copyOf không chấp nhận null.
    static <T> Gatherer<T, BatchState<T>, List<T>> batches(int size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        return Gatherer.<T, BatchState<T>, List<T>>ofSequential(
                BatchState<T>::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    state.pending.add(value);
                    if (state.pending.size() == size) {
                        List<T> snapshot = List.copyOf(state.pending);
                        state.pending.clear();
                        return downstream.push(snapshot);
                    }
                    return !downstream.isRejecting();
                }),
                (state, downstream) -> {
                    if (!state.pending.isEmpty() && !downstream.isRejecting()) {
                        downstream.push(List.copyOf(state.pending));
                    }
                }
        );
    }

    static final class MaxState {
        boolean present;
        int max;
    }

    // (5) Stateful + parallelizable: combiner gộp các phân vùng.
    static Gatherer<Integer, MaxState, Integer> maxGatherer() {
        return Gatherer.of(
                MaxState::new,
                Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                    if (!state.present || value > state.max) {
                        state.present = true;
                        state.max = value;
                    }
                    return true; // integrator không chủ động short-circuit
                }),
                (left, right) -> {
                    if (right.present &&
                            (!left.present || right.max > left.max)) {
                        left.present = true;
                        left.max = right.max;
                    }
                    return left;
                },
                (state, downstream) -> {
                    if (state.present && !downstream.isRejecting()) {
                        downstream.push(state.max);
                    }
                }
        );
    }

    public static void main(String[] args) {
        System.out.println(Stream.of("  lan ", "mai", " an ")
                .gather(normalize()).toList());

        System.out.println(Stream.of(2, 3, 4)
                .gather(runningSum()).toList());

        System.out.println(Stream.of(2, 4, 8, 1)
                .gather(beforeAtLeast(8)).toList());

        System.out.println(Stream.of("A", "B", "C", "D", "E")
                .gather(batches(2)).toList());

        System.out.println(Stream.of(3, 10, -2, 6).parallel()
                .gather(maxGatherer()).toList());
    }
}
```

Biên dịch/chạy trên **JDK 25 LTS** hoặc phiên bản mới hơn có hỗ trợ target 25:

```bash
java -version
javac -version
javac --release 25 GathererWorkshop.java
java GathererWorkshop
```

Kết quả mong đợi:

```text
[LAN, MAI, AN]
[2, 5, 9]
[2, 4]
[[A, B], [C, D], [E]]
[10]
```

Vì những API trong mã đã **chính thức từ Java 24**, nếu có nhu cầu kiểm thử tương thích JDK 24 trong môi trường phù hợp, có thể biên dịch với `--release 24` trên compiler hỗ trợ release này mà **không cần bật preview cho Gatherers**. Bài vẫn chọn `--release 25` để có một baseline là JDK 25 LTS khi chạy ví dụ và xây dựng ứng dụng mới.

## 5. Trường hợp `of(integrator)`: xử lý độc lập từng phần tử

Đọc lại hàm `normalize()`:

```java
static Gatherer<String, Void, String> normalize() {
    return Gatherer.of(
            Gatherer.Integrator.ofGreedy((unused, text, downstream) ->
                    downstream.push(text.strip().toUpperCase(Locale.ROOT)))
    );
}
```

Các điều cần lưu ý:

1. `A = Void`: gatherer **không có state** cần lưu qua các phần tử; tham số `unused` không dùng.
2. `text.strip()` và `toUpperCase(Locale.ROOT)` tạo kết quả dựa trên **chính phần tử đang đọc**. `Locale.ROOT` tránh phụ thuộc vào locale mặc định của máy.
3. `downstream.push(...)` trả về cờ tiếp tục từ phía downstream; trả lại cờ này giúp tôn trọng `limit(...)` hoặc các terminal operation dừng sớm.
4. `Gatherer.of(integrator)` là factory cho gatherer **stateless và parallelizable**. Lambda vẫn phải tránh biến mutable dùng chung hoặc tác dụng phụ khiến kết quả phụ thuộc thứ tự thực thi.

Vì `normalize()` tương đương phép `map`, code sản xuất thường viết đơn giản hơn:

```java
stream.map(text -> text.strip().toUpperCase(Locale.ROOT));
```

Ví dụ `normalize()` có mục đích cho thấy **cách xây bằng `of`**, không khuyến nghị thay thế mọi `map` bằng gatherer tùy biến.

## 6. Trường hợp `ofSequential(initializer, integrator)`: state theo thứ tự

`runningSum()` phải ghi nhớ tổng của các phần tử đã gặp, nên có state riêng:

```java
static final class SumState {
    long total;
}

static Gatherer<Integer, SumState, Long> runningSum() {
    return Gatherer.ofSequential(
            SumState::new,
            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                state.total = Math.addExact(state.total, value.longValue());
                return downstream.push(state.total);
            })
    );
}
```

| Lần xử lý | `T` vào | Tổng trước | Tổng sau | `R` đẩy ra |
|---|---:|---:|---:|---:|
| 1 | 2 | 0 | 2 | 2 |
| 2 | 3 | 2 | 5 | 5 |
| 3 | 4 | 5 | 9 | 9 |

Một kết quả prefix ở phân vùng sau phụ thuộc **toàn bộ phần tử trước phân vùng đó**. Chỉ ghép hai tổng cuối cùng không đủ để dựng đầy đủ dãy prefix một cách tương đương. `ofSequential(...)` dùng combiner mặc định, làm gatherer stage **không được parallelize**, ngay cả khi nguồn đã gọi `parallel()`. Với source có encounter order, đây là lựa chọn dễ kiểm soát.

`Math.addExact` cố ý báo `ArithmeticException` nếu tổng `long` tràn phạm vi. Nếu không muốn phát triển gatherer riêng cho prefix scan, API chuẩn đã có:

```java
List<Long> totals = Stream.of(2, 3, 4)
        .gather(Gatherers.scan(() -> 0L, (sum, n) -> sum + n))
        .toList();
// [2, 5, 9]
```

Sử dụng state cấp **mỗi evaluation** từ initializer giúp tránh lỗi trộn kết quả giữa các lần chạy. Đừng dùng biến `static long sum` hoặc một `ArrayList` toàn cục để thay state của gatherer, nhất là khi có stream song song.

## 7. `Integrator.of(...)`: chủ động short-circuit đúng cách

`beforeAtLeast(8)` dừng **trước** giá trị đầu tiên lớn hơn hoặc bằng 8:

```java
static Gatherer<Integer, Void, Integer> beforeAtLeast(int limit) {
    return Gatherer.ofSequential(
            Gatherer.Integrator.of((unused, value, downstream) -> {
                if (value >= limit) return false; // dừng và không push value
                return downstream.push(value);
            })
    );
}
```

Với nguồn `[2, 4, 8, 1]`, gatherer đẩy ra 2 và 4, gặp 8 thì `return false`; phần tử 1 không cần được đọc. Kết quả `[2, 4]`. Nếu phần tử đầu tiên đã vượt ngưỡng, đầu ra là `[]`.

Đừng nhầm:

- **Bỏ một phần tử nhưng vẫn đọc tiếp:** không gọi `downstream.push(value)` và **trả `true`**.
- **Dừng đọc toàn bộ phần còn lại:** trả **`false`**.
- **Đã push rồi downstream từ chối:** tôn trọng giá trị `false` từ `downstream.push(...)`.

Đối với stream có thứ tự, phép biến đổi trong ví dụ tương đương `takeWhile(value -> value < limit)`. Nếu chỉ cần điều đó, ưu tiên API `takeWhile` đã có sẵn. Nếu source không có **encounter order**, khái niệm “phần tử đầu tiên chạm ngưỡng” không có ý nghĩa cố định; `ofSequential` không thể tự áp đặt một thứ tự mà nguồn vốn không xác định.

## 8. `finisher`: phát phần còn lại trong state

`batches(2)` tạo nhóm ngay khi đủ hai phần tử; cuối nguồn có thể còn nhóm chưa đủ kích thước.

```text
Input:     A   B   C   D   E
                │       │   │
Integrator:  [A,B]   [C,D]  giữ E
                │       │   │
Output:      [A,B]   [C,D]  │
Finisher:                  [E]
```

Trong implementation đã viết:

- **Initializer** tạo `BatchState<T>` mới, bên trong có `ArrayList<T> pending`.
- **Integrator** thêm một phần tử; khi `size() == size` thì tạo snapshot, xóa buffer để tái sử dụng và push.
- Khi chưa đủ nhóm, integrator **không** phát đầu ra nhưng vẫn muốn nhận tiếp, trừ khi `downstream.isRejecting()` đã phát hiện ngừng nhận.
- **Finisher** kiểm tra phần tử còn dư; nếu có và downstream vẫn chấp nhận thì push snapshot cuối.

**Vì sao phải snapshot?** Nếu đẩy thẳng `state.pending` rồi `clear()`, danh sách đã gửi downstream có thể bị sửa thành rỗng. `List.copyOf(state.pending)` tạo bản sao không thể sửa, nhưng **không nhận phần tử `null`**. Trong code xử lý dữ liệu có thể null, phải lựa chọn cách sao chép và hợp đồng null phù hợp.

Với đầu vào rỗng, `pending` vẫn rỗng nên finisher không phát gì; với `["A"]` và `size = 2`, finisher tạo `[A]`. Nếu chỉ cần chia nhóm cố định, API `Gatherers.windowFixed(size)` đã hỗ trợ, không cần tự triển khai.

## 9. `Gatherer.of(initializer, integrator, combiner, finisher)`: stateful song song

Đây là overload quan trọng **khác** với `ofSequential`. Gatherer có state chỉ có thể được parallelize nếu cung cấp combiner **đúng ngữ nghĩa**. Trong `maxGatherer()`:

```java
static final class MaxState {
    boolean present;
    int max;
}

static Gatherer<Integer, MaxState, Integer> maxGatherer() {
    return Gatherer.of(
            MaxState::new, // initializer
            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                if (!state.present || value > state.max) {
                    state.present = true;
                    state.max = value;
                }
                return true;
            }),
            (left, right) -> { // combiner
                if (right.present &&
                        (!left.present || right.max > left.max)) {
                    left.present = true;
                    left.max = right.max;
                }
                return left;
            },
            (state, downstream) -> { // finisher
                if (state.present && !downstream.isRejecting()) {
                    downstream.push(state.max);
                }
            }
    );
}
```

Ví dụ phân vùng giả định:

| Phân vùng | State sau integrator |
|---|---|
| `[3, 10]` | `{present=true, max=10}` |
| `[-2, 6]` | `{present=true, max=6}` |
| Combiner | `max(10,6) = 10` |
| Finisher | Push một phần tử 10 |

**State `present` cần thiết** để phân biệt stream rỗng với giá trị hợp lệ `Integer.MIN_VALUE`. Nếu nguồn rỗng, finisher không push gì, kết quả `[]`. Với mọi cách chia dữ liệu thành phân vùng, phép `max` có tính kết hợp, và cách gộp ở đây cho kết quả như nhau.

Trong một pipeline thực tế, tìm giá trị lớn nhất bằng `Stream.max(...)` hoặc `IntStream.max()` thường đơn giản hơn. Ví dụ tự viết nhằm minh họa **combiner hợp lệ**. Combiner giả như `(left, right) -> left` sẽ làm mất dữ liệu của một phân vùng và cho kết quả sai. Dùng `parallel()` cũng không bảo đảm nhanh hơn do overhead phân vùng, khởi tạo và kết hợp state.

## 10. Kiểm thử, ràng buộc và lỗi thường gặp

### Những quy tắc để tự viết gatherer an toàn

1. **State đúng phạm vi.** Initializer trả state mới cho mỗi lượt xử lý/phân vùng; không chia sẻ trực tiếp một state mutable toàn cục.
2. **Không giữ `Downstream` hay state để dùng sau callback.** Đặc biệt không lưu vào biến static hoặc bàn giao cho thread khác.
3. **Tôn trọng backpressure theo hợp đồng API.** Nếu `push` trả false, không cố phát thêm; `isRejecting()` chỉ là tín hiệu best effort.
4. **Đảm bảo đầu ra không bị thay đổi về sau.** Khi buffer có thể được tái sử dụng, snapshot trước khi push.
5. **Xét dữ liệu ngoại lệ.** Kiểm tra null, chuỗi trống, đầu vào lớn, overflow, size không hợp lệ, cancellation và nguồn vô hạn.
6. **Đúng semantics song song.** Phép gộp state cần kết hợp và giữ ý nghĩa đầu ra; không thêm combiner giả để ép parallel.

| Tình huống | Cách kiểm thử | Kết quả kỳ vọng |
|---|---|---|
| `normalize()` | Nguồn `[" a ","b"]` | `[A, B]`; không phụ thuộc locale mặc định |
| `runningSum()` | Nguồn `[]`, `[2]`, `[2,3,4]` | `[]`, `[2]`, `[2,5,9]` |
| `beforeAtLeast(8)` | `[8,1]`, `[2,8,3]`, `[1,2]` | `[]`, `[2]`, `[1,2]` |
| `batches(2)` | `[]`, `[A]`, `[A,B]`, `[A,B,C]` | `[]`, `[[A]]`, `[[A,B]]`, `[[A,B],[C]]` |
| `maxGatherer()` | Rỗng, toàn số âm, có `Integer.MIN_VALUE` | `[]` hoặc đúng giá trị lớn nhất |
| `maxGatherer()` | Cùng dữ liệu dưới `sequential()` và `parallel()` | **Cùng kết quả**, không phụ thuộc cách chia phân vùng |
| State của gatherer | Dùng lại **cùng instance gatherer** cho hai stream mới | Không rò tổng hoặc pending của lần chạy trước |

Đừng suy luận số lần callback cố định từ một pipeline có short-circuit hoặc các tối ưu hóa của runtime. Hãy kiểm chứng **kết quả quan sát được** và các bất biến của phép biến đổi.

### Các nhận định cần tránh

| Nhận định | Vì sao sai? |
|---|---|
| “Gatherers trên Java 24 vẫn là preview.” | [JEP 485](https://openjdk.org/jeps/485) đã **final** hóa trong Java 24. |
| “`Integrator.ofGreedy` có thể tự `return false` bất kỳ lúc nào.” | Greedy cam kết **không chủ động short-circuit**; hãy dùng `Integrator.of` nếu cần dừng theo nghiệp vụ. |
| “`return false` là bỏ một phần tử.” | Nó dừng **các phần tử nguồn tiếp theo**, không đơn thuần filter phần tử hiện tại. |
| “Gọi `parallel()` làm mọi gatherer chạy song song.” | Stage tạo bởi `ofSequential` không có combiner để parallelize. |
| “Đẩy `ArrayList` rồi `clear` không ảnh hưởng đầu ra.” | Downstream có thể giữ chính reference của list đã bị xóa. |
| “Gatherer luôn tốt hơn `map`, `takeWhile`, `max` hoặc `Gatherers` built-in.” | Viết custom gatherer khi không cần thiết làm tăng độ phức tạp, công sức kiểm thử và nguy cơ sai hợp đồng. |

## 11. Câu hỏi thực hành

1. Trong kiểu `Gatherer<String, Void, String>`, tham số `Void` giải quyết điều gì? Có cần initializer không?
2. Vì sao `ofSequential` phù hợp với prefix sum hơn một gatherer có combiner chỉ cộng hai tổng cuối?
3. Với `[2, 4, 8, 1]`, tại sao `beforeAtLeast(8)` không phát 8 và cũng không phát 1?
4. Nếu bỏ finisher của `batches(2)`, đầu vào `[A, B, C]` sẽ mất nhóm nào?
5. Vì sao `maxGatherer()` cần cờ `present`? Phép gộp `max` cần bảo toàn bất biến gì khi chạy `parallel()`?
6. Hãy viết một gatherer dùng `ofSequential` để bỏ **các phần tử liền kề trùng nhau**: `[A,A,B,B,A]` → `[A,B,A]`. Khi bỏ một phần tử trùng, integrator nên trả true hay false?

## 12. Nguồn chính thức

- [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): Stream Gatherers **chính thức từ Java 24**.
- [Oracle — Java SE 25 `Gatherer` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.html): các overload `of` và `ofSequential`, initializer/integrator/combiner/finisher, các yêu cầu triển khai.
- [Oracle — Java SE 25 `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Integrator.html): ý nghĩa `integrate`, `of`, `ofGreedy` và short-circuit.
- [Oracle — Java SE 25 `Gatherer.Integrator.Greedy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html): hợp đồng greedy không chủ động dừng.
- [Oracle — Java SE 25 `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): `push` và `isRejecting`.
- [Oracle — Java SE 25 `Gatherers`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): các gatherer đã được cung cấp sẵn.
- [Oracle — Java SE 27 `Gatherer` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): đối chiếu API còn áp dụng trên JDK 27.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): kiểm tra vòng đời hỗ trợ JDK khi chọn runtime cho sản phẩm.

**Ghi nhớ:** `Gatherer.of` phù hợp biến đổi stateless hoặc stateful có **combiner đúng** để cho phép xử lý song song. `Gatherer.ofSequential` phù hợp xử lý phụ thuộc thứ tự, giữ state hoặc cần finisher. `Integrator.of` cho phép tự dừng sớm; `Integrator.ofGreedy` **không** tự dừng theo điều kiện riêng. Đây là **API chính thức từ Java 24**, vẫn dùng được trên JDK mới còn được hỗ trợ mà không bật preview.
