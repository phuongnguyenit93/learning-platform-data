# Initializer tạo trạng thái riêng cho mỗi phép tính

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vai trò của `initializer()` trong một custom `Gatherer`.
- Phân biệt thời điểm tạo gatherer với thời điểm tạo state khi pipeline được thực thi.
- Viết `Supplier` trả về state mới cho từng lần đánh giá pipeline.
- Hiểu vì sao parallel gatherer có thể cần nhiều state và một combiner.
- Tránh chia sẻ state mutable giữa các lần chạy hoặc giữa các luồng.

## Trạng thái của Gatherer API

Stream Gatherers được giới thiệu dưới dạng preview trong JDK 22 qua JEP 461 và tiếp tục preview trong JDK 23 qua JEP 473. JEP 485 hoàn tất API trong JDK 24. Từ JDK 24, `Gatherer`, `Gatherer.of(...)`, `Gatherer.ofSequential(...)` và `Stream.gather(...)` là API ổn định; mã dùng các API này không cần `--enable-preview`.

Bài học tập trung vào `initializer()` trong custom gatherer. Đây là phần quan trọng khi phép biến đổi cần nhớ dữ liệu đã xử lý, chẳng hạn tổng tích lũy, số lượng phần tử, phần tử lớn nhất hoặc một buffer tạm. Nội dung áp dụng cho các JDK hiện hành có Stream Gatherers stable; ví dụ dùng hợp đồng API Java SE 27.

## `Gatherer<T, A, R>` và state `A`

Một gatherer biến đổi stream đầu vào thành stream đầu ra. Ba tham số kiểu mô tả:

| Tham số | Ý nghĩa |
|---|---|
| `T` | Kiểu phần tử đầu vào. |
| `A` | Kiểu state trung gian mà gatherer dùng để ghi nhớ tiến trình xử lý. State này có thể mutable và thường được ẩn khỏi mã gọi. |
| `R` | Kiểu phần tử đầu ra. |

Ví dụ `Gatherer<Integer, AverageState, Double>` nhận các số nguyên, giữ tổng và số lượng trong `AverageState`, rồi phát ra giá trị trung bình kiểu `Double`.

Một gatherer có thể được mô tả bằng bốn hàm phối hợp với nhau:

| Thành phần | Kiểu hàm | Vai trò |
|---|---|---|
| `initializer()` | `Supplier<A>` | Tạo state mới cho một lần xử lý hoặc một partition. |
| `integrator()` | `Integrator<A, T, R>` | Nhận state và một phần tử, cập nhật state, có thể phát kết quả xuống downstream. |
| `combiner()` | `BinaryOperator<A>` | Gộp hai state khi gatherer hỗ trợ xử lý song song. |
| `finisher()` | `BiConsumer<A, Downstream<? super R>>` | Thực hiện bước cuối và có thể phát kết quả còn lại sau khi hết đầu vào. |

Trong bài này, `initializer()` là trọng tâm: nó trả về một `Supplier<A>`, nghĩa là một hàm có thể được gọi để lấy state. Khi state mutable, supplier phải tạo một đối tượng mới cho mỗi lần được gọi, ví dụ `AverageState::new` hoặc `() -> new ArrayList<>()`.

Integrator nhận ba đối số: state hiện tại, phần tử đầu vào và `Downstream`. Nó có thể cập nhật state rồi gọi `downstream.push(...)` để phát kết quả. Giá trị trả về `true` nghĩa là có thể tiếp tục nhận phần tử; `false` yêu cầu gatherer dừng nhận thêm đầu vào.

## Khi nào initializer được gọi?

Tạo một gatherer và gắn nó vào stream chưa đồng nghĩa state đã được tạo. `gather(...)` là intermediate operation, nên pipeline được đánh giá khi có terminal operation như `toList()`, `forEach(...)` hoặc `count()`.

Với xử lý tuần tự, vòng đời khái niệm của một lần đánh giá là:

1. Terminal operation bắt đầu đánh giá pipeline.
2. Stream implementation gọi `initializer().get()` để lấy state ban đầu.
3. Với từng phần tử đầu vào, `integrator()` nhận state hiện tại và cập nhật nó.
4. Khi hết đầu vào, `finisher()` được gọi nếu gatherer có bước kết thúc.
5. Với initializer tạo state mới đúng cách, state của lần đánh giá đó không bị tái sử dụng cho lần đánh giá độc lập tiếp theo.

Với gatherer song song, các state của partition được gộp sau khi integrator đã xử lý xong phần tương ứng. Một state đã được chuyển cho combiner hoặc finisher sẽ không được chuyển lại cho integrator.

```mermaid
flowchart TD
    A[Tạo Gatherer] --> B[Gắn Gatherer vào pipeline]
    B --> C[Terminal operation bắt đầu]
    C --> D[initializer.get tạo state mới]
    D --> E[Integrator cập nhật state theo từng phần tử]
    E --> F{Còn phần tử?}
    F -->|Có| E
    F -->|Không| G[Finisher xử lý phần cuối]
    G --> H[Kết thúc lần đánh giá]
```

Điểm cần nhớ: state được tạo khi pipeline chạy, không phải khi phương thức tạo gatherer được gọi. Vì vậy, có thể tái sử dụng cùng một đối tượng `Gatherer` cho nhiều stream độc lập mà mỗi lần đánh giá vẫn có state riêng.

## Ví dụ: tính trung bình bằng state riêng cho từng lần chạy

Ta xây dựng gatherer nhận `Integer`, cộng dồn tổng và số lượng, rồi phát ra trung bình khi kết thúc. State được tạo trong initializer:

```java
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class AverageGathererDemo {
    static final class AverageState {
        long sum;
        long count;
    }

    static Gatherer<Integer, AverageState, Double> average() {
        return Gatherer.ofSequential(
            AverageState::new,
            (state, element, downstream) -> {
                state.sum += element;
                state.count++;
                return true;
            },
            (state, downstream) -> {
                if (state.count > 0) {
                    downstream.push((double) state.sum / state.count);
                }
            }
        );
    }

    public static void main(String[] args) {
        Gatherer<Integer, AverageState, Double> average = average();

        var first = Stream.of(10, 20, 30)
                          .gather(average)
                          .toList();

        var second = Stream.of(2, 4)
                           .gather(average)
                           .toList();

        System.out.println(first);  // [20.0]
        System.out.println(second); // [3.0]
    }
}
```

`AverageState::new` là initializer. Mỗi lần framework cần state, supplier gọi constructor để tạo một `AverageState` mới. Lần đánh giá thứ nhất có tổng `60` và số lượng `3`; lần thứ hai bắt đầu với state mới, có tổng `6` và số lượng `2`. Nếu state bị dùng chung, kết quả lần thứ hai sẽ bị ảnh hưởng bởi các phần tử của lần thứ nhất.

Ở ví dụ này:

- `AverageState` là kiểu state `A`.
- `AverageState::new` là initializer `Supplier<A>`.
- Lambda thứ hai là integrator: cập nhật `sum`, `count` và trả về `true` để tiếp tục nhận đầu vào.
- Lambda thứ ba là finisher: phát một kết quả khi stream kết thúc và có ít nhất một phần tử.
- `ofSequential(...)` tạo gatherer tuần tự, phù hợp vì ta chưa cung cấp combiner để gộp state.

Với stream rỗng, `count` vẫn bằng 0 nên finisher không phát kết quả; danh sách kết quả là `[]`. Trong ứng dụng thực tế, hãy chọn kiểu tổng và kiểm soát overflow theo miền dữ liệu. Ví dụ dùng `long` để minh họa, nhưng tổng của một tập dữ liệu rất lớn vẫn có thể vượt miền `long`.

## Vì sao không tạo state bên ngoài initializer?

Một lỗi phổ biến là tạo một state mutable khi xây dựng gatherer rồi để mọi lần chạy cùng sử dụng state đó:

```java
import java.util.function.Supplier;

// Không nên: mọi lần đánh giá đều nhận cùng một đối tượng.
AverageState shared = new AverageState();
Supplier<AverageState> unsafeInitializer = () -> shared;

// Nên: mỗi lần gọi tạo một state mới.
Supplier<AverageState> safeInitializer = AverageState::new;
```

Supplier `unsafeInitializer` không thực sự khởi tạo state mới; nó chỉ trả về cùng tham chiếu `shared`. Nếu gatherer được dùng lại, dữ liệu của lần chạy trước còn nằm trong state. Nếu gatherer được chạy song song, nhiều partition có thể cùng truy cập một đối tượng mutable, dẫn đến race condition và kết quả sai. `safeInitializer` gọi constructor mỗi lần và trả về state độc lập.

Không cần `synchronized` hoặc `ThreadLocal` để thay thế cho initializer đúng cách. State được truyền rõ ràng vào integrator và do Stream implementation quản lý theo vòng đời gatherer.

## Initializer khi chạy song song

Initializer không nhất thiết chỉ được gọi một lần cho toàn bộ một phép tính. Khi gatherer có combiner và stream được xử lý song song, thư viện có thể chia dữ liệu thành các partition. Mỗi partition được xử lý với state riêng, sau đó các state trung gian được gộp lại bằng combiner.

```mermaid
flowchart TD
    A[Stream song song] --> B[Partition A]
    A --> C[Partition B]
    B --> D[Initializer tạo state A]
    C --> E[Initializer tạo state B]
    D --> F[Integrator xử lý partition A]
    E --> G[Integrator xử lý partition B]
    F --> H[Combiner gộp hai state]
    G --> H
    H --> I[Finisher]
    I --> J[Downstream]
```

Số partition và số lần initializer được gọi do cách thư viện chia nguồn dữ liệu quyết định. Không viết logic phụ thuộc vào số lần gọi cụ thể, thứ tự tạo state hoặc thread nào thực hiện initializer. Điều quan trọng là mỗi state mutable phải thuộc riêng một phần xử lý; framework không dùng chung state đó giữa các partition trong lúc integrator của chúng đang chạy.

### Ví dụ parallel gatherer cộng dồn

Phép tính tổng có thể gộp kết quả của các partition bằng phép cộng. Ví dụ dưới đây dùng `BigInteger` để tránh giới hạn miền của `long`:

```java
import java.math.BigInteger;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class ParallelTotalGathererDemo {
    static final class SumState {
        BigInteger total = BigInteger.ZERO;
    }

    static Gatherer<Integer, SumState, BigInteger> total() {
        return Gatherer.of(
            SumState::new,
            (state, element, downstream) -> {
                state.total = state.total.add(BigInteger.valueOf(element));
                return true;
            },
            (left, right) -> {
                left.total = left.total.add(right.total);
                return left;
            },
            (state, downstream) -> {
                downstream.push(state.total);
            }
        );
    }

    public static void main(String[] args) {
        var result = Stream.of(1, 2, 3, 4, 5, 6)
                           .parallel()
                           .gather(total())
                           .toList();

        System.out.println(result); // [21]
    }
}
```

`Gatherer.of(...)` nhận đủ bốn thành phần. Mỗi partition có một `SumState` do `SumState::new` tạo. Integrator cộng phần tử vào state của partition đó. Combiner cộng tổng của state bên phải vào state bên trái và trả state kết hợp. Finisher phát tổng cuối xuống downstream.

Phép gộp phải cho kết quả đúng bất kể cách phân hoạch và thứ tự kết hợp mà framework sử dụng. Với tổng số nguyên lớn, `BigInteger.add` có tính kết hợp nên phù hợp cho ví dụ này. Với phép tính khác, hãy kiểm tra tính kết hợp và khả năng gộp state trước khi cung cấp combiner.

Số state thực tế không cố định; đừng dựa vào việc stream có đúng hai partition như sơ đồ. Ví dụ minh họa luồng dữ liệu, không cam kết số luồng hay số lần initializer được gọi.

## Chọn `ofSequential` hay `of`?

| Factory | Thành phần cần cung cấp | Khả năng xử lý gatherer |
|---|---|---|
| `Gatherer.ofSequential(initializer, integrator)` | Initializer và integrator | Gatherer chạy tuần tự; dùng khi state không có cách gộp phù hợp. |
| `Gatherer.ofSequential(initializer, integrator, finisher)` | Thêm bước kết thúc | Gatherer chạy tuần tự và có thể phát kết quả cuối. |
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Cả bốn hàm | Có thể xử lý song song; combiner phải gộp state đúng. |

Gatherer có `defaultCombiner()` chỉ được đánh giá tuần tự. Gọi `.parallel()` trên stream không tự biến gatherer tuần tự thành gatherer song song. Các stage khác trong pipeline vẫn có thể được framework tối ưu theo quy tắc của Stream API, nhưng phần gatherer dùng default combiner không được chia state để chạy song song.

Nếu gatherer thực sự không cần state, có thể dùng overload `Gatherer.of(integrator)` hoặc `Gatherer.ofSequential(integrator)`. `Gatherer.defaultInitializer()` biểu thị gatherer stateless; thư viện có thể bỏ qua việc gọi initializer mặc định. Không dùng initializer mặc định cho gatherer cần giữ dữ liệu giữa các phần tử.

## Nguyên tắc thiết kế state an toàn

- **Tạo state mới:** initializer phải trả về đối tượng mới cho mỗi lần gọi khi state mutable. Không trả về singleton, biến `static` hoặc cùng một collection dùng chung.
- **Đưa dữ liệu tích lũy vào state:** tổng, bộ đếm, buffer, cache cục bộ hoặc cờ trạng thái của một phép tính thuộc về `A`, không thuộc về biến mutable nằm ngoài gatherer.
- **Chỉ capture cấu hình bất biến:** có thể capture kích thước batch, ngưỡng hoặc hàm chuyển đổi nếu chúng không bị thay đổi trong lúc pipeline chạy.
- **Không giữ tham chiếu state/downstream lâu hơn lời gọi:** không lưu chúng vào field toàn cục, gửi sang thread khác hoặc dùng sau khi integrator/finisher kết thúc.
- **Gộp đúng khi song song:** combiner phải kết hợp hai kết quả trung gian sao cho tương đương với phép xử lý tuần tự theo yêu cầu của gatherer. Nếu không thể làm điều đó, dùng `ofSequential`.
- **Không phụ thuộc số lần initializer:** trong parallel pipeline, số lần gọi phụ thuộc partitioning; trong sequential pipeline, có một state cho lần đánh giá đó.
- **Không tái sử dụng Stream đã tiêu thụ:** có thể tái sử dụng gatherer, nhưng mỗi stream chỉ được vận hành một lần. Tạo stream mới từ nguồn để thực hiện một lần đánh giá khác.

## Lỗi thường gặp

- **Gọi constructor trước khi tạo gatherer rồi trả lại cùng state:** state không được làm mới giữa các lần đánh giá. Đưa constructor vào supplier.
- **Nghĩ initializer chạy khi gọi `gather(...)`:** state được yêu cầu khi pipeline được thực thi, thường bắt đầu từ terminal operation.
- **Giả định parallel chỉ có một state:** nhiều partition có thể có nhiều state riêng; cung cấp combiner nếu muốn gatherer chạy song song.
- **Dùng `ofSequential` nhưng kỳ vọng integrator song song:** factory này chủ ý chọn gatherer tuần tự.
- **Viết combiner không tương đương phép tính gốc:** kết quả có thể thay đổi theo cách partition được gộp. Chỉ bật parallel khi có phép kết hợp hợp lệ.
- **Dùng state mutable để chứa cấu hình dùng chung:** tách cấu hình bất biến khỏi state của từng lần tính toán.

## Kết luận

`initializer()` là nơi tạo state trung gian cho custom Gatherer. Trong một lần đánh giá tuần tự, supplier tạo state mà integrator cập nhật và finisher xử lý ở cuối. Khi gatherer hỗ trợ parallel, thư viện có thể tạo nhiều state độc lập cho các partition rồi gộp chúng bằng combiner. Vì vậy, hãy tạo đối tượng mutable mới bên trong supplier, không chia sẻ state giữa các lần chạy, và chỉ cung cấp combiner khi có thể kết hợp kết quả trung gian một cách đúng đắn. Đây là cách dùng ổn định của Gatherer API từ JDK 24 trở lên.

## Tài liệu tham khảo

- [Java SE 27 API — `Gatherer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html) — hợp đồng bốn thành phần, vòng đời state, partitioning, combiner và các factory `of`/`ofSequential`.
- [Java SE 27 API — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) — vai trò state, phần tử đầu vào, downstream và giá trị boolean điều khiển short-circuit.
- [Java SE 27 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)) — vị trí của gather trong Stream pipeline.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — hoàn tất Stream Gatherers trong JDK 24.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — lần preview đầu tiên trong JDK 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — lần preview thứ hai trong JDK 23.
- [The Gatherer API — Dev.java](https://dev.java/learn/api/streams/gatherers/) — giải thích state riêng cho partition và vai trò của combiner trong parallel stream.
