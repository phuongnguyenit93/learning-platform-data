# Điều kiện xử lý song song và tính đúng đắn của combiner

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Stream Gatherers.
>
> **Mục tiêu:** nhận biết khi nào một `Gatherer` có thể đánh giá trên các phân vùng song song; thiết kế `combiner` bảo toàn kết quả của phép biến đổi; kiểm tra tính kết hợp, phần tử trung hòa, thứ tự, tính độc lập của trạng thái và tình huống short-circuit.

**Trạng thái hiện hành:** **Stream Gatherers (JEP 485) là API chuẩn từ JDK 24**, thuộc `java.util.stream`, tiếp tục sử dụng được trên những JDK mới hơn. Không cần `--enable-preview` khi biên dịch hay chạy mã chỉ dùng `Stream.gather`, `Gatherer`, `Gatherers` trên JDK 24+. Java 22 và 23 từng cung cấp Gatherers dạng preview; tài liệu hoặc ví dụ yêu cầu bật preview cho Gatherers tại JDK 24 là thông tin không còn phù hợp.

`Gatherer` là điểm mở rộng cho **thao tác trung gian** của Stream; ví dụ nhóm theo cửa sổ, xử lý có trạng thái, phát sinh nhiều đầu ra hoặc phát sinh đầu ra khi hoàn tất stream. Bài học này tập trung vào một ràng buộc quan trọng của `Gatherer`: **không phải cứ gọi `.parallel()` hoặc tự viết một combiner là có thể song song hóa đúng**.

## 1. Nhận diện vai trò của bốn hàm

Một gatherer có kiểu `Gatherer<T, A, R>`, với:

- `T`: kiểu phần tử đầu vào.
- `A`: kiểu trạng thái trung gian, có thể mutable.
- `R`: kiểu phần tử đầu ra sau biến đổi.

Bốn chức năng cấu thành một gatherer:

| Thành phần | Kiểu giao diện điển hình | Trách nhiệm |
| --- | --- | --- |
| **Initializer** | `Supplier<A>` | Tạo trạng thái **riêng** cho mỗi phân vùng hoặc lượt đánh giá |
| **Integrator** | `Gatherer.Integrator<A,T,R>` | Nhận từng phần tử, cập nhật trạng thái và có thể `downstream.push(...)` |
| **Combiner** | `BinaryOperator<A>` | Gộp hai trạng thái đã được tính **độc lập** thành một trạng thái tương đương |
| **Finisher** | `BiConsumer<A,Downstream<? super R>>` | Tạo đầu ra cuối từ trạng thái đã gộp, nếu cần |

Một luồng xử lý có thể hình dung:

```text
                              nguồn dữ liệu có thứ tự
                                        │
                  ┌─────────────────────┼────────────────────┐
                  │                     │                    │
               partition A          partition B           partition C
                  │                     │                    │
              initializer           initializer           initializer
                  │                     │                    │
              integrator            integrator            integrator
                  │                     │                    │
               state A               state B              state C
                  │                     │                    │
                  └────────── combiner ──┴──── combiner ──────┘
                                        │
                                  state đã gộp
                                        │
                                     finisher
                                        │
                                  downstream
```

Sơ đồ minh họa trường hợp triển khai **thực sự chia công việc thành các phân vùng**. Số lượng phân vùng, chiến lược kết hợp và việc có song song thật hay không phụ thuộc thư viện stream, nguồn dữ liệu, kích thước workload và môi trường chạy; không được xem sơ đồ là lịch thực thi bắt buộc.

### 1.1. Khác biệt giữa “được phép song song” và “được chạy song song”

Theo hợp đồng API của JDK 24:

- `Gatherer.defaultCombiner()` xác định gatherer **chỉ được đánh giá tuần tự**.
- `Gatherer.ofSequential(...)` tạo gatherer tuần tự; nó sử dụng combiner mặc định.
- `Gatherer.of(initializer, integrator, combiner, finisher)` cung cấp combiner cụ thể, vì thế gatherer **có thể** được phân vùng và hợp nhất.
- `Gatherer.of(integrator)` tạo gatherer **stateless và cho phép song song**, phù hợp với biến đổi độc lập của từng phần tử.
- `parallelStream()` hoặc `.parallel()` yêu cầu chế độ xử lý song song cho stream; chúng **không bảo đảm** mọi gatherer được chia thành nhiều task, cũng không đảm bảo tốc độ tăng.

Một gatherer tuần tự có thể trở thành nút thắt của pipeline; điều này **không có nghĩa toàn bộ các bước khác của pipeline chắc chắn không thể chạy song song**. Đánh giá thực tế phải dựa trên benchmark và chẩn đoán, không suy ra từ một lời gọi `.parallel()`.

## 2. Điều kiện để combiner đúng về ngữ nghĩa

**Hợp đồng quan trọng nhất:** xử lý toàn bộ input tuần tự và xử lý từng phần rồi gộp trạng thái phải cho **kết quả quan sát được tương đương** theo ngữ nghĩa gatherer.

Giả sử `S(X)` là trạng thái sau khi một phân vùng chứa chuỗi phần tử `X` được xử lý từ trạng thái khởi tạo. Ký hiệu `merge` là combiner, `++` là nối hai phân vùng theo encounter order. Điều kiện mong muốn:

```text
merge(S(X), S(Y))  tương đương  S(X ++ Y)

merge(merge(S(X), S(Y)), S(Z))
    tương đương
merge(S(X), merge(S(Y), S(Z)))
```

Từ đó suy ra các thuộc tính cần xét:

1. **Kết hợp (associativity):** thay cách đặt ngoặc khi gộp ba phân vùng không làm thay đổi kết quả được định nghĩa.
2. **Trung hòa (identity):** trạng thái của phân vùng rỗng không làm sai trạng thái phân vùng khác. Nó thường được tạo bởi `initializer`.
3. **Đúng thứ tự nếu thuật toán có thứ tự:** `merge(left, right)` phải coi `left` tương ứng với phần input đứng trước `right`; **không đòi combiner giao hoán**. Nối chuỗi có tính kết hợp nhưng không giao hoán.
4. **Trạng thái không bị chia sẻ hoặc rò rỉ:** mỗi initializer tạo trạng thái độc lập. Combiner có thể sửa một trạng thái đầu vào rồi trả về nó nếu ngữ nghĩa đúng, nhưng không được dựa vào việc những trạng thái đó cùng tồn tại ngoài vòng đời callback.
5. **Dữ liệu đầu ra hợp lệ:** nếu integrator đã `push` đầu ra dựa vào trạng thái cục bộ, một combiner chỉ nhận trạng thái **không thể tự sửa những đầu ra sai đã phát đi trước đó**.
6. **Không dựa vào lịch thực thi:** mã không giả định số lượng thread, số phân vùng, số lần combiner được gọi, thứ tự các lần callback hay một cách chia input cố định.

**Lưu ý về toán học:** tính kết hợp là thuộc tính của **phép gộp trạng thái và hiệu quả quan sát được**, không chỉ là việc cú pháp combiner có phép `+`. Trong hệ thống số dấu phẩy động, cộng `double` không luôn kết hợp chính xác do sai số làm tròn; cách gộp khác nhau có thể tạo ra kết quả gần đúng nhưng khác vài bit.

## 3. Ví dụ đúng: Gatherer cộng tổng từ trạng thái độc lập

Ví dụ này tích lũy `long sum` trong mỗi phân vùng; combiner cộng hai subtotal và finisher phát **một** tổng cuối. Để tập trung vào tính song song, dữ liệu ví dụ đủ nhỏ nên không tràn `long`.

```java
import java.util.List;
import java.util.stream.Gatherer;

public class ParallelSumGatherer {
    static final class SumState {
        long total;
    }

    static Gatherer<Integer, ?, Long> summing() {
        return Gatherer.<Integer, SumState, Long>of(
            SumState::new,

            Gatherer.Integrator.ofGreedy((state, value, downstream) -> {
                state.total += value;
                return true; // không tự short-circuit
            }),

            (left, right) -> {
                left.total += right.total;
                return left; // trạng thái đã gộp, không cần dùng right nữa
            },

            (state, downstream) -> {
                downstream.push(state.total);
            }
        );
    }

    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3, 4, 5);

        System.out.println(numbers.stream()
            .gather(summing())
            .toList());                // [15]

        System.out.println(numbers.parallelStream()
            .gather(summing())
            .toList());                // [15]
    }
}
```

**Giải thích các điều kiện:**

- `SumState::new` sinh ra **đối tượng mới** mỗi khi initializer được sử dụng. Hai phân vùng không dùng chung `SumState`.
- Integrator chỉ sửa `state.total`, **không phát đầu ra từng phần**. Nó đánh dấu `ofGreedy` vì không chủ động dừng input sớm.
- Combiner `left.total += right.total` có tính kết hợp với các giá trị minh họa: `(1 + 2) + (3 + 4 + 5)` và `1 + (2 + 3) + (4 + 5)` đều cho tổng 15.
- Trạng thái rỗng có `total = 0`, là phần tử trung hòa của phép cộng.
- Finisher chỉ phát kết quả từ **trạng thái sau tích lũy và kết hợp**. Vì thế số lượng phân vùng không làm tăng số đầu ra.
- Hai lời gọi `summing()` tạo gatherer cho hai lượt đánh giá độc lập. Dùng lại cùng một gatherer stateless về cấu hình cũng được nếu các callback và closure của nó tuân thủ hợp đồng; không nên giữ state mutable toàn cục trong đối tượng gatherer.

### 3.1. Vấn đề tràn số không biến mất nhờ combiner

Với `long`, phép cộng Java có thể tràn miền mà không ném lỗi, nên **tổng toán học** có thể không còn đúng nếu dữ liệu lớn. Các phép cộng `long` có hành vi modulo và do đó vẫn có tính kết hợp theo bit, nhưng đây có thể **không phải yêu cầu nghiệp vụ**.

Nếu cần tổng số nguyên không giới hạn, dùng `BigInteger` cho trạng thái, gộp bằng `BigInteger.add`. Nếu muốn lỗi khi tràn, dùng `Math.addExact` nhưng phải xác định hợp đồng khi gặp ngoại lệ, vì những cách phân nhóm khác nhau có thể gặp hoặc không gặp tràn ở trạng thái trung gian. Với số thực, cân nhắc độ chính xác yêu cầu, loại dữ liệu thích hợp, test sai số cho phép hoặc cấu trúc tích lũy có kiểm soát.

## 4. Ví dụ sai: combiner lấy trung bình của hai trung bình

Giả sử các phân vùng có độ dài khác nhau:

```text
Dữ liệu:        [10, 20, 30, 40]
Phân vùng trái: [10]          => avg = 10,  count = 1
Phân vùng phải: [20, 30, 40] => avg = 30,  count = 3

SAI:   (10 + 30) / 2 = 20
ĐÚNG:  (10 + 20 + 30 + 40) / 4 = 25
```

Combiner `(left.average + right.average) / 2` đánh đồng **hai nhóm** với **hai phần tử**. Nó không bảo toàn thông tin về số lượng phần tử, nên kết quả phụ thuộc cách JVM chia stream.

Thiết kế đúng phải giữ **tổng và số lượng**:

```text
state A: { sum = 10, count = 1 }
state B: { sum = 90, count = 3 }

combine(A, B) -> { sum = 100, count = 4 }
finisher      -> 100 / 4.0 = 25.0
```

Ví dụ gatherer hoàn chỉnh:

```java
import java.util.List;
import java.util.stream.Gatherer;

public class AverageGatherer {
    static final class AverageState {
        long sum;
        long count;
    }

    static Gatherer<Integer, ?, Double> averaging() {
        return Gatherer.<Integer, AverageState, Double>of(
            AverageState::new,
            Gatherer.Integrator.ofGreedy((state, number, downstream) -> {
                state.sum += number;
                state.count++;
                return true;
            }),
            (left, right) -> {
                left.sum += right.sum;
                left.count += right.count;
                return left;
            },
            (state, downstream) -> {
                if (state.count > 0) {
                    downstream.push((double) state.sum / state.count);
                }
            }
        );
    }

    public static void main(String[] args) {
        List<Integer> values = List.of(10, 20, 30, 40);
        System.out.println(values.stream().gather(averaging()).toList());         // [25.0]
        System.out.println(values.parallelStream().gather(averaging()).toList()); // [25.0]
    }
}
```

Trong ví dụ này, stream rỗng tạo **danh sách đầu ra rỗng** vì finisher không phát phần tử khi `count == 0`; đây là chính sách được khai báo rõ, thay vì tự ý trả về 0 hoặc `NaN`.

Tương tự, muốn tính phương sai, không nên lấy trung bình đơn giản của phương sai từng phần. Cần trạng thái mang đủ thông tin (chẳng hạn `count`, `mean`, `M2` với công thức gộp phù hợp) và kiểm tra tính ổn định số. **Thiết kế combiner quyết định tính đúng đắn hơn là số dòng code.**

## 5. Kết hợp không đồng nghĩa giao hoán: bảo toàn encounter order

Với nguồn có thứ tự, hai phân vùng `A = [a, b]`, `B = [c, d]` phải cho kết quả theo thứ tự `[a, b, c, d]`. Combiner được phép kết hợp theo các cấu trúc cây khác nhau, nhưng không được **đảo `left` và `right`** nếu tính toán phụ thuộc thứ tự.

Ví dụ, phép nối danh sách theo thứ tự:

```java
// Ví dụ logic combiner trên state kiểu List<String>.
(left, right) -> {
    left.addAll(right);
    return left;
}
```

Có tính kết hợp: `(A ++ B) ++ C == A ++ (B ++ C)` theo chuỗi phần tử. Nhưng `A ++ B` **khác** `B ++ A`; phép gộp không giao hoán. Nó chỉ đúng khi `left` và `right` tương ứng với hai phần liên tiếp theo đúng thứ tự.

Khi nguồn hoặc pipeline đã `unordered()`, ứng dụng **không được trông chờ** thứ tự xuất hiện cố định. Hãy quyết định rõ đầu ra có yêu cầu thứ tự không, rồi kiểm tra thuật toán và test tương ứng. Nếu chỉ cần tổng/số lượng/đếm theo khóa thì phép gộp giao hoán thường đơn giản hơn, nhưng không phải mọi gatherer cần điều đó.

### 5.1. Phân rã theo vị trí khác với phân rã theo khóa

- **Theo vị trí:** các phép như rolling window, prefix scan, tính độ dài đoạn liên tiếp thường phải biết ngữ cảnh ở biên phân vùng.
- **Theo khóa:** các phép như tổng tiền theo customer có thể gộp state theo từng khóa nếu state giữ đúng bản đồ key → tổng, và combiner gộp các khóa không mất dữ liệu.

Nếu thiết kế xử lý theo vị trí mà state chỉ lưu tổng hoặc phần tử cuối, thông tin có thể không đủ để xử lý **ranh giới giữa các phân vùng**. Tính kết hợp của combiner phải được chứng minh trên toàn bộ state dùng bởi thuật toán, không chỉ một phần.

## 6. Khi combiner không cứu được đầu ra đã phát: prefix scan

Xét bài toán tổng lũy tiến:

```text
Input:         [1, 2, 3, 4]
Output đúng:   [1, 3, 6, 10]
```

Nếu chia input thành `[1,2]` và `[3,4]` rồi mỗi phân vùng chạy một integrator với `sum=0`, các phần tử nó phát có thể trở thành:

```text
Partition A: [1, 3]
Partition B: [3, 7]
Ghép ngây thơ: [1, 3, 3, 7]  // SAI
```

Ngay cả combiner cộng subtotal của hai phân vùng ra 10, những giá trị `3` và `7` đã phát từ phân vùng B **không tự chuyển thành** `6` và `10`. Combiner của Gatherer nhận **hai state**, không nhận `Downstream` để sửa những phần tử đã push.

**Giải pháp hiện hành:** dùng `Gatherers.scan` đã có trong API chuẩn từ JDK 24:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class PrefixScanExample {
    public static void main(String[] args) {
        List<Integer> running = List.of(1, 2, 3, 4).stream()
            .gather(Gatherers.scan(() -> 0, Integer::sum))
            .toList();

        System.out.println(running); // [1, 3, 6, 10]
    }
}
```

`Gatherers.scan` là ví dụ **phụ thuộc encounter order** và dùng cơ chế tuần tự của gatherer. Việc gọi `.parallel()` trước hoặc sau `gather` không khiến phần toán học vốn cần prefix toàn cục tự nhiên phân rã được theo cùng giao diện phát đầu ra từng phần.

Có những thuật toán *parallel prefix scan* thực sự, nhưng chúng đòi hỏi cách tính và điều chỉnh prefix giữa các phân vùng qua nhiều pha, không đơn giản là thay `defaultCombiner()` bằng phép cộng rồi giữ nguyên integrator phát từng subtotal.

**Tình huống tương tự:** sliding window, khử trùng lặp liên tiếp và phát hiện thay đổi trạng thái ở biên phân vùng đều cần xử lý ngữ cảnh; đừng tạo combiner chỉ để đạt điều kiện cú pháp “parallelizable”.

## 7. Thời điểm finisher và nguyên tắc không để state thoát ra ngoài

Trong cách đánh giá được phép song song, API yêu cầu:

- Mỗi phân vùng có trạng thái riêng, được integrator xử lý độc lập trước khi combiner gộp.
- Sau khi một state đã được đưa vào combiner hoặc finisher, implementation không đưa chính state đó trở lại integrator.
- Finisher xử lý **trạng thái cuối** sau quá trình kết hợp để phát thêm đầu ra, nếu có.
- Trạng thái và đối tượng `Gatherer.Downstream` không được **lưu lại, giữ qua callback hoặc chia sẻ sang thread khác** sau thời gian callback sở hữu chúng.

Do vậy, ví dụ đúng là:

```java
// Integrator: sửa state riêng, không phát giá trị tổng sớm.
(state, x, downstream) -> {
    state.total += x;
    return true;
}

// Finisher: phát đầu ra cuối sau khi gatherer đã hoàn tất tích lũy.
(state, downstream) -> {
    downstream.push(state.total);
}
```

Ví dụ sai về thiết kế:

```java
// Không làm như sau:
static final SumState GLOBAL_STATE = new SumState();

// initializer: () -> GLOBAL_STATE
// Các phân vùng sẽ có thể dùng chung một object mutable.
```

Ngay cả khi một số lượt chạy dường như đúng, đối tượng chia sẻ khiến pipeline phụ thuộc thứ tự thread, race condition và những kết quả ngẫu nhiên. **Không cần dùng `synchronized` hay `AtomicLong` quanh một state riêng đúng cách**, vì implementation chịu trách nhiệm cô lập state từng phân vùng và chỉ kết hợp sau khi tích lũy xong.

Tuy nhiên, nếu lambda gọi dịch vụ bên ngoài, sửa collection toàn cục, ghi log có thứ tự bắt buộc, hoặc chia sẻ một đối tượng không thread-safe được capture từ bên ngoài, cơ chế cô lập state **không bảo vệ các side effect đó**.

## 8. Short-circuit, downstream rejection và giả định sai khi chạy song song

Integrator có thể yêu cầu dừng bằng cách trả `false`, hoặc nhận biết downstream không muốn nhận thêm kết quả qua `downstream.push(...)` trả `false` hoặc `downstream.isRejecting()`.

Hai kiểu integrator:

| Kiểu | Ý nghĩa | Phù hợp |
| --- | --- | --- |
| `Gatherer.Integrator.of(...)` | Có thể chủ động short-circuit | Thu thập đến điều kiện đầu tiên, giới hạn input |
| `Gatherer.Integrator.ofGreedy(...)` | Không tự khởi xướng short-circuit; chỉ phản hồi khi downstream ngừng nhận | Quét toàn bộ input để tạo tổng, số lượng, thống kê cuối |

Ví dụ `Gatherer.Integrator.ofGreedy` với biến đổi stateless:

```java
Gatherer<Integer, ?, Integer> doubled = Gatherer.of(
    Gatherer.Integrator.ofGreedy(
        (unused, value, downstream) -> downstream.push(value * 2)
    )
);
```

Ở đây `downstream.push` trả `false` khi downstream không muốn nhận thêm phần tử; `ofGreedy` vẫn phù hợp vì integrator **không tự dừng sớm vì điều kiện nghiệp vụ**.

Với **parallel gatherer**, runtime có thể bắt đầu xử lý nhiều phân vùng; khi phân vùng trước short-circuit thì output/state ở các phân vùng sau có thể bị loại bỏ. Vì vậy không được suy luận:

- `integrator` chắc chắn được gọi đúng N lần khi terminal như `findFirst`, `limit` hoặc `anyMatch` dừng sớm.
- Những side effect trong các phân vùng sau sẽ luôn quan sát được hoặc luôn không xảy ra.
- Trạng thái toàn cục được tăng đúng một lần cho mọi input dù downstream đã từ chối.

**Thiết kế đúng:** kết quả phải phụ thuộc dữ liệu được xác định bởi ngữ nghĩa stream và kết quả của gatherer, không phụ thuộc vào việc thao tác phụ trong từng phân vùng có chạy hay không. Không dùng short-circuiting gatherer để điều phối tác vụ quan trọng cần thực hiện **chính xác một lần** bên ngoài stream.

## 9. Các gatherer dựng sẵn và điều kiện áp dụng

Trước khi tự xây combiner, ưu tiên các thao tác chuẩn có ngữ nghĩa rõ ràng:

| API chuẩn từ JDK 24 | Tác dụng | Điều cần lưu ý khi xét song song |
| --- | --- | --- |
| `Gatherers.fold(initial, folder)` | Tích lũy thành đầu ra cuối, kể cả phép gộp phụ thuộc thứ tự | Có thể cần xử lý tuần tự nếu không có combiner đúng |
| `Gatherers.scan(initial, scanner)` | Phát mỗi giá trị tích lũy dần theo encounter order | Prefix scan cần ngữ cảnh đã xử lý trước đó |
| `Gatherers.windowFixed(size)` | Chia các phần tử thành nhóm có kích thước cố định | Ranh giới nhóm cần đúng theo thứ tự, nhất là giữa phân vùng |
| `Gatherers.windowSliding(size)` | Tạo cửa sổ trượt | Nhóm cần các phần tử ở cả hai phía ranh giới |
| `Gatherers.mapConcurrent(maxConcurrency, mapper)` | Chạy mapper có giới hạn concurrency bằng virtual threads; giữ encounter order | Đây là concurrency của mapper, khác cơ chế chia stream bằng `parallel()` |

Ví dụ với `mapConcurrent`:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class ConcurrentFetchExample {
    static String fetch(String id) {
        // Ví dụ minh họa: tại đây có thể gọi I/O blocking có kiểm soát.
        return "result-" + id;
    }

    public static void main(String[] args) {
        List<String> result = List.of("A", "B", "C").stream()
            .gather(Gatherers.mapConcurrent(3, ConcurrentFetchExample::fetch))
            .toList();

        System.out.println(result); // [result-A, result-B, result-C]
    }
}
```

`mapConcurrent` phù hợp khi mapper có nhiều thời gian chờ I/O; nó không tự làm công việc CPU-bound nhanh hơn. Cần giới hạn kết nối, timeout, hủy tác vụ và xử lý lỗi theo hệ thống thật. Chọn gatherer dựng sẵn giúp tránh nhiều lỗi gộp trạng thái, nhưng vẫn phải đọc hợp đồng order, memory và cancellation của phương thức dùng.

**Không nên phỏng đoán** cách triển khai bên trong của các gatherer dựng sẵn sẽ luôn chia bao nhiêu partition hoặc dùng bao nhiêu carrier thread: API chủ yếu bảo đảm kết quả/ngữ nghĩa, không hứa lịch thực thi cố định.

## 10. Kiểm thử tính đúng đắn độc lập với số phân vùng

Một bài test chỉ chạy `.parallel()` một lần có thể **không bắt được** lỗi combiner: nguồn quá nhỏ khiến runtime không chia nhiều phân vùng hoặc chia theo cách may mắn.

### 10.1. Kiểm tra luật kết hợp ở mức state

Giả sử trạng thái `SumState` có subtotal `a`, `b`, `c`. Hãy kiểm tra trực tiếp:

```text
combine(combine(a,b),c) == combine(a,combine(b,c))

combine(empty,a) == a
combine(a,empty) == a
```

Với state mutable, các nhánh kiểm tra phải **tạo state mới** cho từng lần gộp; không dùng lại một object đã bị combiner sửa rồi đem so sánh.

Ngoài tính kết hợp, kiểm tra quy luật “tích lũy nối tiếp tương đương gộp kết quả từng phần”:

```text
stateOf(X ++ Y) == combine(stateOf(X), stateOf(Y))
```

Bảo đảm cùng chính sách đầu ra của finisher và thứ tự đối với nguồn ordered.

### 10.2. Ma trận dữ liệu đề xuất

| Nhóm kiểm thử | Dữ liệu cần có | Lỗi dễ phát hiện |
| --- | --- | --- |
| Rỗng và một phần tử | `[]`, `[5]` | Không có identity đúng, finisher sai |
| Hai/ba phân vùng giả lập | `[1]` + `[2,3]` + `[4,5]` | Combiner phụ thuộc cách nhóm |
| Phân vùng lệch kích thước | `[10]` + `[20,30,40]` | Trung bình của trung bình |
| Thứ tự | `[A,B]` + `[C,D]` | Đảo left/right, cộng dồn sai thứ tự |
| Số biên | số âm, 0, `Long.MAX_VALUE`, số thực rất lớn/nhỏ | Tràn và sai số số học |
| Nhiều lần chạy | tuần tự và parallel với 10, 100, 10.000 phần tử | Dùng state toàn cục, chia partition khác nhau |
| Terminal ngắn mạch | `limit`, `findFirst` | Side effect hoặc assumption số lần callback |

### 10.3. So sánh tuần tự và song song bằng dữ liệu quan sát được

```java
import java.util.List;

public class CompareEvaluation {
    public static void main(String[] args) {
        List<Integer> values = java.util.stream.IntStream
            .rangeClosed(1, 10_000).boxed().toList();

        List<Long> sequential = values.stream()
            .gather(ParallelSumGatherer.summing())
            .toList();

        List<Long> parallel = values.parallelStream()
            .gather(ParallelSumGatherer.summing())
            .toList();

        if (!sequential.equals(parallel)) {
            throw new AssertionError(
                "Different results: " + sequential + " vs " + parallel);
        }
        System.out.println(sequential); // [50005000]
    }
}
```

Ví dụ này giả định class `ParallelSumGatherer` ở mục 3 được biên dịch cùng dự án. **Mục tiêu là so sánh kết quả**, không chứng minh runtime chắc chắn đã gọi combiner. Để tăng độ tin cậy, tự kiểm tra combiner bằng state và nhiều phép chia giả lập, cùng với kiểm thử dữ liệu ngẫu nhiên/điểm biên. Chỉ thử hiệu năng sau khi xác minh kết quả đúng.

## 11. Hiệu năng: song song hợp lệ vẫn có thể chậm hơn

Ngay cả combiner đúng về đại số vẫn có thể có performance kém:

- **Dữ liệu ít / thao tác nhẹ:** chi phí chia phân vùng và kết hợp có thể lớn hơn phần tính toán.
- **State lớn:** copy hoặc gộp các cấu trúc dữ liệu phức tạp tốn CPU và heap.
- **Combiner đắt:** merge theo kiểu nối mảng nhiều lần hoặc copy cả collection ở mỗi tầng gây tốn kém.
- **Nguồn khó chia:** một số source/spliterator không tách phân vùng hiệu quả, nên không có lợi ích song song.
- **Trật tự bắt buộc:** các phép biến đổi cần encounter order hoặc phụ thuộc biên làm giảm cơ hội tối ưu.
- **Tác vụ I/O:** blocking I/O không tự nhiên được tăng tốc tối ưu chỉ vì `parallelStream`; cân nhắc `mapConcurrent` với số concurrency được kiểm soát.
- **Giới hạn hệ thống:** CPU, GC, pool kết nối, tài nguyên downstream hoặc cạnh tranh với workload khác giới hạn lợi ích.

Khi benchmarking, so sánh **cùng JDK, cùng workload, cùng giới hạn tài nguyên**; xem throughput, p95/p99 latency, CPU, allocation, GC và số lượng task hữu ích. Dùng JMH cho microbenchmark có kiểm soát; dùng benchmark tích hợp cho tương tác I/O/GC. Tránh `System.nanoTime()` trong một vòng đơn giản để kết luận “parallel luôn nhanh hơn”.

## 12. Checklist thiết kế combiner trước khi đưa vào production

1. Có thật sự cần biến đổi tùy chỉnh? Có thể dùng `map`, `filter`, `reduce`, `collect` hay `Gatherers.*` đã chuẩn hóa không?
2. Mọi phân vùng có thể bắt đầu từ state độc lập do initializer tạo ra hay không?
3. State có đủ thông tin để tính kết quả chính xác **bất kể phân chia input** hay không?
4. Combiner có bảo toàn ngữ nghĩa khi đổi cách đặt ngoặc? State rỗng có là phần tử trung hòa?
5. Với ordered stream, việc kết hợp có giữ quan hệ thứ tự và xử lý đúng ranh giới không?
6. Integrator có phát đầu ra trước khi gộp không? Những đầu ra đó có cần điều chỉnh theo prefix của phân vùng trước hay không?
7. Có shared mutable state, side effect, giữ `Downstream` hoặc reference tới state sau callback không?
8. Có dùng `ofGreedy` đúng hợp đồng, xử lý `push=false`/short-circuit phù hợp, và không dựa vào số lần callback?
9. Kết quả được kiểm chứng với phân vùng rỗng, ngắn, lệch kích thước, ba nhánh, dữ liệu biên và cả sequential/parallel chưa?
10. Số đo trên workload thật có chứng minh lợi ích so với chi phí partition và combine không?

**Khi không chứng minh được tính đúng đắn dưới phép phân vùng và kết hợp, hãy dùng `Gatherer.ofSequential(...)` hoặc gatherer dựng sẵn phù hợp.** Lợi ích hiệu năng không thể bù cho kết quả sai hoặc không ổn định.

## 13. Bài tập tự luyện

**Bài 1 — nhận diện lỗi combiner.** Một gatherer giữ `long count`; combiner trả `left` mà không cộng `right.count`. Hãy chỉ ra dataset ngắn nhất khiến kết quả parallel có thể sai, và sửa lambda đúng.

**Bài 2 — phân nhóm theo khóa.** Với `record Order(String customerId, long cents) {}`, thiết kế state `Map<String, Long>` mới cho mỗi partition; combiner phải cộng các giá trị theo key, không được ghi đè subtotal của cùng key. Giải thích khi nào cần dùng `Math.addExact` hoặc `BigInteger`.

**Bài 3 — order và associativity.** So sánh phép gộp `List<String>` theo thứ tự và phép gộp tập hợp `Set<String>`. Giải thích vì sao tính kết hợp không suy ra tính giao hoán.

**Bài 4 — kiểm tra prefix.** Tìm đầu ra sai khi một gatherer tự viết để tích lũy prefix trên các phân vùng `[1,2]` và `[3,4]`. Giải thích vì sao chỉ cộng state bằng combiner chưa sửa được đầu ra đã push.

**Bài 5 — kiểm tra kết quả không phụ thuộc chia phân vùng.** Viết test sinh nhiều danh sách số nguyên, chia thành 1/2/3 phần bằng các vị trí khác nhau, tính state riêng cho mỗi phần, gộp theo nhiều cây. So sánh với phép xử lý tuần tự toàn danh sách.

**Bài 6 — quyết định chiến lược.** Một pipeline gọi API mạng với 300 phần tử và thời gian chờ nhiều hơn CPU. Đánh giá dùng `parallelStream()` hay `Gatherers.mapConcurrent(maxConcurrency, mapper)`, nêu thêm yêu cầu timeout, rate limit và test chất lượng kết quả.

## 14. Nguồn chính thức và tính tương thích phiên bản

- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): API được chuẩn hóa tại JDK 24.
- [Oracle JDK 24 API — `Gatherer<T,A,R>`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html): hợp đồng initializer, integrator, combiner, finisher; quy tắc partition/isolation, short-circuit.
- [Oracle JDK 24 API — `Gatherer.Integrator`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.html) và [`Greedy`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Integrator.Greedy.html): quy tắc trả boolean và không chủ động short-circuit.
- [Oracle JDK 24 API — `Gatherer.Downstream`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.Downstream.html): `push`, `isRejecting` và tín hiệu downstream dừng nhận.
- [Oracle JDK 24 API — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): `fold`, `scan`, `windowFixed`, `windowSliding`, `mapConcurrent`.
- [Oracle JDK 24 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): khả năng parallel hóa state trung gian.
- [Oracle JDK 26 API — `Gatherer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherer.html): đối chiếu hợp đồng ở JDK mới hơn.

> **Lưu ý khi tra cứu:** một số trang hướng dẫn theo chủ đề của Oracle JDK 24 vẫn hiển thị câu giới thiệu “preview feature” từ giai đoạn trước khi chuẩn hóa. Để xác định trạng thái tại JDK 24, ưu tiên **JEP 485** cùng tài liệu **Java SE 24 API** có `Since: 24`, không sao chép lời khuyên bật preview của JDK 22/23.

**Ghi nhớ:** `combiner` đúng nghĩa là một phép gộp **trạng thái trung gian** bảo toàn toàn bộ ngữ nghĩa của stream khi chia nhiều phân vùng và gộp theo nhiều cây. **Có combiner** mới tạo điều kiện cho gatherer được song song hóa; **combiner đúng** mới bảo vệ tính chính xác; **benchmark thực tế** mới chứng minh được lợi ích hiệu năng.
