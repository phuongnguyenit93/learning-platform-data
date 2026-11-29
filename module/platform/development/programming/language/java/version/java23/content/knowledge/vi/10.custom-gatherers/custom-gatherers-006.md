# Gatherer tùy biến

## Combiner và điều kiện kết hợp trạng thái song song

`Gatherer<T, A, R>` có thể xử lý một stream theo cách song song khi gatherer cung cấp một **combiner có khả năng hợp nhất đúng hai trạng thái tích lũy độc lập**. Trong pipeline song song, Java chia đầu vào thành các partition, tạo state riêng cho từng partition, chạy integrator trên từng phần rồi dùng combiner để ghép các state trước khi gọi finisher.

Gatherer API đã ổn định từ **Java 24** theo [JEP 485](https://openjdk.org/jeps/485). Vì vậy, ví dụ trong bài dùng được trên JDK 24 trở lên, bao gồm Java 27, mà không cần bật preview. Java 22 và 23 chỉ là các mốc preview trong lịch sử phát triển; không dùng cờ preview của những bản đó cho dự án hiện tại.

### Bốn thành phần của một Gatherer

Một gatherer có ba tham số kiểu:

- `T`: kiểu phần tử đầu vào.
- `A`: kiểu state nội bộ dùng để ghi nhớ dữ liệu giữa các lần tích hợp.
- `R`: kiểu phần tử được phát ra downstream.

Bốn hàm phối hợp để thực hiện phép biến đổi:

| Thành phần | Kiểu hàm | Nhiệm vụ |
|---|---|---|
| `initializer` | `Supplier<A>` | Tạo state mới cho một lần xử lý hoặc một partition. |
| `integrator` | `Gatherer.Integrator<A, T, R>` | Nhận state và phần tử đầu vào, cập nhật state và có thể phát kết quả qua `Downstream`. |
| `combiner` | `BinaryOperator<A>` | Hợp nhất hai state đã được xử lý độc lập thành một state. |
| `finisher` | `BiConsumer<A, Downstream<? super R>>` | Thực hiện bước cuối và có thể phát thêm kết quả khi upstream kết thúc. |

Không phải gatherer nào cũng cần cả bốn hàm. Gatherer không có state có thể dùng factory method nhận riêng integrator; gatherer chỉ chạy tuần tự có thể dùng `Gatherer.ofSequential(...)`. Với gatherer có state, initializer và integrator là nền tảng; combiner quyết định có thể chia công việc song song hay không; finisher chỉ cần khi phải xử lý trạng thái sau phần tử cuối cùng.

### Combiner bật xử lý song song như thế nào?

Nếu không cung cấp combiner riêng, `Gatherer` dùng `Gatherer.defaultCombiner()`. Combiner mặc định này đánh dấu gatherer chỉ được đánh giá tuần tự. Vì vậy, gọi `.parallel()` trên stream **không tự biến một gatherer tuần tự thành gatherer song song**.

Khi có combiner tùy chỉnh, thư viện có thể xử lý pipeline theo các bước khái quát sau:

1. Chia nguồn đầu vào thành các partition.
2. Gọi `initializer` để tạo một state độc lập cho từng partition.
3. Chạy `integrator` trên các phần tử thuộc partition tương ứng.
4. Khi hai partition đã hoàn tất tích hợp, gọi `combiner` để hợp nhất state của chúng.
5. Tiếp tục kết hợp các state trung gian nếu có nhiều partition.
6. Gọi `finisher` trên state đã hợp nhất để phát kết quả cuối.

Do đó, combiner không nhận hai phần tử đầu vào thông thường. Nó nhận **hai state đã được tích lũy riêng**, thường là hai đối tượng mutable khác nhau do initializer tạo ra.

### Điều kiện để combiner đúng

Một combiner chỉ hữu ích nếu kết quả sau khi hợp nhất tương đương với việc xử lý tuần tự toàn bộ phần tử theo đúng ngữ nghĩa của gatherer. Cần kiểm tra các điều kiện sau:

**1. Mỗi partition phải có state riêng.**

Nếu `A` là state mutable, initializer phải tạo một đối tượng mới cho mỗi lần được gọi. Không trả về cùng một `ArrayList`, `HashMap`, `StringBuilder` hoặc đối tượng mutable dùng chung cho nhiều partition. Integrator chỉ sửa state được truyền vào lần gọi đó; không lưu state vào biến static hoặc một vùng mutable dùng chung.

**2. Combiner phải giữ đủ thông tin để ghép hai phần dữ liệu.**

State của mỗi partition phải lưu đủ dữ liệu để combiner tạo ra trạng thái tương đương với việc xử lý nối tiếp hai phần đầu vào. Nếu state chỉ giữ một giá trị trung gian chưa đủ thông tin, việc ghép có thể sai.

Ví dụ, không thể tính trung bình chung bằng cách lấy trung bình cộng của hai giá trị trung bình từng partition nếu hai partition có số phần tử khác nhau. Hãy giữ cả `sum` và `count`, rồi cộng từng trường khi combine; chỉ tính `sum / count` trong finisher.

**3. Phép hợp nhất phải kết hợp được theo mọi cách chia nhóm.**

Thư viện có thể tạo cây kết hợp khác nhau tùy cách nguồn bị chia. Vì thế, combiner cần có tính kết hợp (*associative*) về mặt ngữ nghĩa: hợp nhất `(a với b)` rồi với `c` phải cho cùng kết quả với hợp nhất `a` với `(b với c)`. Nếu kết quả thay đổi theo cách nhóm partition, pipeline song song có thể cho kết quả khác pipeline tuần tự.

**4. Giữ thứ tự nếu phép biến đổi phụ thuộc encounter order.**

Với stream có thứ tự, combiner phải ghép state của phần bên trái trước phần bên phải. Ví dụ nối chuỗi phải tạo `left + right`, không được đảo thành `right + left`. Nếu phép tính không phụ thuộc thứ tự, như cộng tổng hoặc lấy giá trị lớn nhất, thứ tự ghép có thể không ảnh hưởng kết quả.

**5. Xử lý được state rỗng.**

State ban đầu biểu diễn partition chưa có phần tử phải kết hợp đúng với state của partition có dữ liệu. Với phép cộng, state `0` là identity; với phép nối chuỗi, chuỗi rỗng là identity. Nếu state dùng sentinel hoặc cấu trúc phức tạp hơn, combiner cần xử lý rõ trường hợp một bên chưa tích lũy phần tử.

**6. Không dựa vào side effect hoặc thứ tự chạy giữa các partition.**

Các partition có thể được xử lý trên những thread khác nhau. Không dùng `integrator` để cập nhật một biến bên ngoài mà không có cơ chế đồng bộ thích hợp; ngay cả khi dùng đồng bộ, side effect cũng không tự trở thành một phần của kết quả gatherer. Hãy đặt dữ liệu cần tích lũy trong state và để combiner hợp nhất state.

### Ví dụ: cộng bình phương theo từng partition

Ví dụ sau tạo gatherer nhận `Integer`, tích lũy tổng bình phương vào một state `long[]` và phát ra một giá trị `Long` khi hoàn tất.

```java
import java.util.stream.Gatherer;
import java.util.stream.IntStream;

public class ParallelGathererExample {

    static Gatherer<Integer, long[], Long> sumSquares() {
        return Gatherer.of(
            // Initializer: mỗi partition nhận một mảng riêng.
            () -> new long[1],

            // Integrator: cộng bình phương phần tử vào state của partition.
            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                state[0] += (long) value * value;
                return true;
            }),

            // Combiner: cộng state bên phải vào state bên trái.
            (left, right) -> {
                left[0] += right[0];
                return left;
            },

            // Finisher: phát một kết quả tổng hợp.
            (state, downstream) -> {
                downstream.push(state[0]);
            }
        );
    }

    public static void main(String[] args) {
        long result = IntStream.rangeClosed(1, 4)
            .boxed()
            .parallel()
            .gather(sumSquares())
            .findFirst()
            .orElseThrow();

        System.out.println(result);
    }
}
```

Kết quả:

```text
30
```

Các phần tử `1, 2, 3, 4` được biến đổi thành `1, 4, 9, 16`. Mỗi partition có thể tính tổng con của mình. Combiner cộng các tổng con lại; kết quả cuối là `1 + 4 + 9 + 16 = 30`.

Phép cộng có tính kết hợp và không phụ thuộc thứ tự, nên cách chia partition không làm thay đổi kết quả. `left` và `right` là hai state riêng; combiner cập nhật `left` rồi trả về state này. Theo hợp đồng Gatherer, state đã được chuyển cho combiner sẽ không được chuyển lại cho integrator.

### Ví dụ ghép state có giữ thứ tự

Không phải mọi phép hợp nhất đều không phụ thuộc thứ tự. Nếu gatherer tích lũy chuỗi, combiner phải nối state trái trước state phải:

```java
static Gatherer<String, StringBuilder, String> joinInOrder() {
    return Gatherer.of(
        StringBuilder::new,
        Gatherer.Integrator.ofGreedy((state, element, downstream) -> {
            state.append(element);
            return true;
        }),
        (left, right) -> {
            left.append(right);
            return left;
        },
        (state, downstream) -> {
            downstream.push(state.toString());
        }
    );
}
```

Với stream có encounter order `A, B, C, D`, kết quả phải là `ABCD` dù dữ liệu được xử lý trong nhiều partition. Combiner đảo hai state sẽ tạo ra kết quả sai thứ tự. Nối chuỗi có tính kết hợp, nhưng không có tính giao hoán: `AB` khác `BA`.

### Ví dụ về combiner sai: trung bình của các trung bình

Giả sử một partition chứa hai giá trị `10, 20`, partition còn lại chứa `100`. Trung bình của partition thứ nhất là `15`, partition thứ hai là `100`. Lấy trung bình hai kết quả này cho ra `57.5`, trong khi trung bình của cả ba phần tử là `130 / 3`, xấp xỉ `43.33`.

Vấn đề là mỗi giá trị trung bình không lưu số lượng phần tử đã tạo ra nó. State đúng phải giữ cả tổng và số lượng:

```java
static final class AverageState {
    long sum;
    long count;
}

static Gatherer<Integer, AverageState, Double> average() {
    return Gatherer.of(
        AverageState::new,
        Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
            state.sum += value;
            state.count++;
            return true;
        }),
        (left, right) -> {
            left.sum += right.sum;
            left.count += right.count;
            return left;
        },
        (state, downstream) -> {
            if (state.count != 0) {
                downstream.push((double) state.sum / state.count);
            }
        }
    );
}
```

Phép combine cộng `sum` và `count`, cả hai đều kết hợp được. Finisher chỉ tính trung bình sau khi mọi state đã được hợp nhất. Với stream rỗng, finisher không phát kết quả nên downstream như `findFirst()` nhận `Optional.empty()`.

### `of(...)`, `ofSequential(...)` và combiner mặc định

Có hai factory method thường dùng khi tạo gatherer có state:

| Factory | Khả năng xử lý | Khi dùng |
|---|---|---|
| `Gatherer.of(initializer, integrator, combiner, finisher)` | Có thể parallelize | Có cách hợp nhất state của các partition đúng về mặt ngữ nghĩa. |
| `Gatherer.ofSequential(...)` | Chỉ tuần tự | Trạng thái phụ thuộc thứ tự và không thể hợp nhất an toàn. Có overload nhận initializer, integrator và overload nhận thêm finisher. |

Nếu triển khai `Gatherer` trực tiếp và không override `combiner()`, implementation dùng `defaultCombiner()`, nghĩa là chỉ chạy tuần tự. Với gatherer có state nhưng không có cách hợp nhất đúng, hãy dùng một trong các overload `Gatherer.ofSequential(initializer, integrator)` hoặc `Gatherer.ofSequential(initializer, integrator, finisher)`. Factory `Gatherer.of(initializer, integrator, combiner, finisher)` là overload dành cho trường hợp đã cung cấp combiner tùy chỉnh.

Gatherer không có state có thể dùng `Gatherer.of(integrator)` hoặc overload có finisher; các factory này tạo gatherer stateless có thể xử lý song song mà không cần hợp nhất state. Đây là các overload khác với factory có state, vì tham số state của chúng là `Void`.

### Short-circuit và `Integrator.ofGreedy`

`integrator` trả về `boolean`:

- `true`: gatherer muốn tiếp tục nhận phần tử đầu vào.
- `false`: gatherer short-circuit và không muốn nhận thêm phần tử.

Nếu integrator có thể tự dừng dựa trên dữ liệu, hãy dùng `Gatherer.Integrator.of(...)`. Nếu integrator luôn xử lý hết phần đầu vào và không chủ động short-circuit, dùng `Gatherer.Integrator.ofGreedy(...)` để thông báo điều đó cho thư viện và cho phép tối ưu.

Khi xử lý song song, một partition có thể đã xử lý các phần tử ở phía sau trước khi partition trước đó phát tín hiệu dừng. Nếu một partition sớm hơn short-circuit, output và state thuộc phần dữ liệu phía sau có thể bị loại bỏ. Vì vậy, không đặt side effect không thể hoàn tác trong integrator và không dựa vào số lần integrator được gọi khi stream chạy song song.

### Gatherer không có `CONCURRENT` hay `UNORDERED` characteristic

`Collector` có `Collector.Characteristics.CONCURRENT` và `UNORDERED`, nhưng `Gatherer` không khai báo hai characteristic này. Mô hình song song của Gatherer dựa trên **state riêng cho từng partition rồi hợp nhất bằng combiner**. Không được hiểu việc cung cấp combiner là cho phép nhiều thread đồng thời sửa cùng một state.

Nếu cần chạy các tác vụ ánh xạ độc lập đồng thời, có thể xem xét built-in `Gatherers.mapConcurrent(maxConcurrency, mapper)`. Đây là gatherer riêng để thực thi mapper với giới hạn concurrency; nó không thay thế combiner cho một phép tích lũy state tùy biến.

### Chi phí và khi nào nên dùng parallel

Có combiner chỉ làm gatherer đủ điều kiện xử lý song song; nó không đảm bảo chạy nhanh hơn. Việc chia nguồn, cấp phát state và hợp nhất các state có chi phí. Nếu mỗi phần tử chỉ cần một phép tính nhỏ hoặc nguồn khó chia, chạy tuần tự có thể hiệu quả hơn.

Nên cân nhắc parallel khi:

- Nguồn dữ liệu có thể chia thành các partition hiệu quả.
- Công việc trong integrator đủ lớn để bù chi phí điều phối.
- State mỗi partition tương đối nhỏ.
- Combiner gọn, ít cấp phát và không phải duyệt lại toàn bộ dữ liệu đã xử lý.
- Kết quả của combiner đã được kiểm tra với nhiều cách chia partition, bao gồm partition rỗng hoặc rất nhỏ.

Nếu không thể chứng minh combiner giữ đúng ngữ nghĩa, hãy dùng gatherer tuần tự. Không thêm combiner chỉ để `.parallel()` có hiệu lực.

### Lịch sử và trạng thái hiện hành

| JDK | JEP | Trạng thái |
|---|---|---|
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | Stream Gatherers preview lần đầu. |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Preview lần thứ hai. |
| Java 24 | [JEP 485](https://openjdk.org/jeps/485) | API được hoàn tất và trở thành tính năng ổn định. |
| Java 25–27 | Java SE API | `Gatherer`, `Gatherer.of`, `Gatherer.ofSequential` và `Stream.gather` tiếp tục là API ổn định; không cần preview flags. |

### Biên dịch và chạy

Ví dụ trong bài dùng API ổn định từ Java 24. Có thể biên dịch với JDK 24 trở lên mà không bật preview:

```bash
javac --release 24 ParallelGathererExample.java
java ParallelGathererExample
```

Nếu dùng JDK 27, thay `24` bằng `27` để biên dịch theo mức ngôn ngữ và API của JDK 27. `Gatherer` thuộc module `java.base`, nên không cần thêm module riêng.

### Tài liệu tham khảo

- [Gatherer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Gatherer.Integrator — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.html)
- [Gatherer.Integrator.Greedy — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html)
- [Gatherer.Downstream — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.Downstream.html)
- [Stream.gather — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer))
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473)
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461)
