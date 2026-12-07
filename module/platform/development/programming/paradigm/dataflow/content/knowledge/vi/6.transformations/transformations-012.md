# Tính kết hợp, tính giao hoán và điều kiện thực hiện phép gộp

## Mục tiêu bài học

Trong **Dataflow Programming**, dữ liệu thường được chia thành nhiều phần, xử lý ở nhiều nút rồi hợp nhất thành một kết quả. Để phép gộp (aggregation/reduction) có thể chạy song song hoặc phân tán mà vẫn giữ đúng ngữ nghĩa, cần hiểu hai tính chất đại số: **tính kết hợp (associativity)** và **tính giao hoán (commutativity)**.

Hai tính chất này trả lời hai câu hỏi khác nhau:

- Có thể thay đổi **cách nhóm** các phép toán mà vẫn giữ kết quả không?
- Có thể thay đổi **thứ tự** các toán hạng mà vẫn giữ kết quả không?

Sau bài học, người học có thể:

- Phân biệt tính kết hợp, giao hoán, phần tử đơn vị và tính lũy đẳng.
- Xác định phép toán nào có thể được chia thành các phép gộp cục bộ rồi kết hợp kết quả.
- Hiểu vì sao phép cộng có thể phù hợp với reduce song song, còn phép trừ hoặc phép chia thông thường thì không.
- Thiết kế bộ tích lũy (accumulator) có trạng thái đủ để gộp chính xác, ví dụ tính trung bình bằng cặp tổng và số lượng.
- Phân tích ảnh hưởng của thứ tự, số thực dấu phẩy động, overflow, retry và dữ liệu trùng trong pipeline.
- Hiện thực và kiểm tra phép gộp bằng Java Streams và trong môi trường phân tán.

## 1. Phép gộp trong đồ thị dataflow

Giả sử một nguồn phát các giao dịch và hệ thống cần tính tổng tiền:

~~~mermaid
flowchart LR
    S["Source: giao dịch"] --> P["Partition theo vùng"]
    P --> A["Aggregate cục bộ A"]
    P --> B["Aggregate cục bộ B"]
    P --> C["Aggregate cục bộ C"]
    A --> M["Merge partial results"]
    B --> M
    C --> M
    M --> K["Sink: tổng cuối"]
~~~

Thay vì gửi toàn bộ giao dịch tới một nút duy nhất, pipeline có thể tính kết quả cục bộ trên từng partition, rồi gộp các kết quả đó. Cách làm này giảm lượng dữ liệu truyền đi và tăng khả năng song song.

Ví dụ:

~~~text
Partition A: 10 + 20 + 30 = 60
Partition B:  5 + 15      = 20
Partition C:  7           =  7

Kết quả cuối: 60 + 20 + 7 = 87
~~~

Để cách chia này đúng, phép gộp phải có những tính chất phù hợp. Nếu kết quả phụ thuộc vào cách runtime chia partition, thứ tự worker hoàn tất hoặc cấu trúc cây gộp, cùng một dữ liệu có thể cho ra kết quả khác nhau.

### Hai cách nhóm cùng một dãy dữ liệu

Với các giá trị `a`, `b`, `c`, một phép gộp nhị phân `⊕` có thể được thực hiện theo hai cách:

~~~text
(a ⊕ b) ⊕ c
a ⊕ (b ⊕ c)
~~~

Đây là **thay đổi cách nhóm**. Nó không nhất thiết thay đổi thứ tự các giá trị: cả hai biểu thức đều giữ thứ tự `a, b, c`.

Đổi thứ tự là việc khác:

~~~text
a ⊕ b
b ⊕ a
~~~

Một phép toán có thể kết hợp nhưng không giao hoán. Ví dụ nối chuỗi:

~~~text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"

"A" + "B" = "AB"
"B" + "A" = "BA"
~~~

Phép nối chuỗi có tính kết hợp, nhưng không có tính giao hoán.

## 2. Tính kết hợp (associativity)

Một phép toán nhị phân `⊕` có tính **kết hợp** nếu với mọi giá trị hợp lệ `a`, `b`, `c`:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Nói cách khác, ta có thể thay đổi vị trí đặt dấu ngoặc mà không thay đổi kết quả. Điều này cho phép runtime chia dữ liệu thành các nhóm, gộp từng nhóm trước rồi gộp các kết quả trung gian.

### Ví dụ phép toán kết hợp

| Phép toán | Kết hợp? | Giải thích |
|---|---|---|
| Cộng số nguyên theo modulo cố định | Có | Phép cộng modulo là kết hợp |
| Nhân số nguyên theo modulo cố định | Có | Phép nhân modulo là kết hợp |
| `min` / `max` trên một miền có thứ tự | Có | Kết quả không phụ thuộc cách nhóm |
| Hợp hai tập hợp | Có | `(A ∪ B) ∪ C = A ∪ (B ∪ C)` |
| Nối chuỗi | Có | Nối trái hoặc phải đều giữ thứ tự chuỗi |
| Phép trừ | Không | `(10 - 3) - 2 = 5`, `10 - (3 - 2) = 9` |
| Phép chia | Không | `(24 / 4) / 2 = 3`, `24 / (4 / 2) = 12` |

Với phép trừ, việc chia thành các tổng cục bộ rồi lấy hiệu giữa chúng thường không tương đương với phép trừ tuần tự ban đầu. Vì vậy, không thể tùy ý dùng một combiner song song cho phép trừ nếu muốn giữ nguyên ngữ nghĩa tuần tự.

### Vì sao kết hợp quan trọng với reduce?

Giả sử dữ liệu là `[1, 2, 3, 4]` và phép toán là cộng:

~~~text
Tuần tự:
(((1 + 2) + 3) + 4) = 10

Chia hai partition:
Partition A: 1 + 2 = 3
Partition B: 3 + 4 = 7
Gộp: 3 + 7 = 10

Cây gộp khác:
(1 + 2) + (3 + 4) = 10
~~~

Do phép cộng kết hợp, runtime có thể chọn cây gộp khác nhau mà vẫn giữ kết quả toán học.

**Lưu ý:** tính kết hợp là tính chất của phép toán trên một miền giá trị và ngữ nghĩa cụ thể. Không nên kết luận rằng một toán tử trong mã luôn kết hợp chỉ dựa trên tên gọi như `sum` hoặc `merge`; kiểu dữ liệu, overflow, làm tròn và tác dụng phụ có thể thay đổi tính chất thực tế.

## 3. Tính giao hoán (commutativity)

Một phép toán nhị phân `⊕` có tính **giao hoán** nếu với mọi giá trị hợp lệ `a`, `b`:

\[
a \oplus b = b \oplus a
\]

Nó cho phép đổi thứ tự các toán hạng mà vẫn có cùng kết quả.

| Phép toán | Giao hoán? | Ví dụ |
|---|---|---|
| Cộng số nguyên không tràn hoặc theo modulo | Có | `2 + 5 = 5 + 2` |
| Nhân số nguyên theo modulo | Có | `2 × 5 = 5 × 2` |
| `min` / `max` | Có | `min(2, 5) = min(5, 2)` |
| Hợp tập hợp | Có | `A ∪ B = B ∪ A` |
| Nối chuỗi | Không | `"AB" != "BA"` |
| Phép trừ | Không | `8 - 3 != 3 - 8` |
| Phép chia | Không | `8 / 2 != 2 / 8` |
| Ghép danh sách theo thứ tự | Không | `[A] ++ [B] != [B] ++ [A]` |

### Kết hợp không đồng nghĩa giao hoán

Đây là phân biệt quan trọng khi tối ưu dataflow:

~~~text
Nối chuỗi:
("A" + "B") + "C" = "A" + ("B" + "C")   // kết hợp
"A" + "B" != "B" + "A"                 // không giao hoán
~~~

Một phép nối chuỗi có thể được chia thành các đoạn, xử lý song song rồi ghép lại **nếu giữ đúng thứ tự các đoạn**. Nếu runtime tự do đảo các đoạn, kết quả sẽ sai so với thứ tự đầu vào.

### Khi nào giao hoán có ích?

Nếu phép toán vừa kết hợp vừa giao hoán, runtime có thể linh hoạt hơn:

- Gộp các partition theo bất kỳ thứ tự hoàn tất nào.
- Nhận partial result từ các worker không theo thứ tự ban đầu.
- Thay đổi cây reduce để cân bằng tải.
- Hợp nhất kết quả từ nhiều node hoặc nhiều replica mà không cần giữ thứ tự đầu vào.

Nếu chỉ có tính kết hợp, vẫn có thể chạy song song, nhưng phải giữ thứ tự các đoạn dữ liệu. Ví dụ nối chuỗi theo partition có thứ tự: gộp kết quả partition 0 trước partition 1, rồi partition 2.

## 4. Phần tử đơn vị và cấu trúc monoid

Một phép gộp thường cần thêm **phần tử đơn vị (identity element)** `e` sao cho:

\[
e \oplus a = a \oplus e = a
\]

Ví dụ:

| Phép gộp | Phần tử đơn vị |
|---|---|
| Cộng số | `0` |
| Nhân số | `1` |
| Nối chuỗi | Chuỗi rỗng `""` |
| Hợp tập hợp | Tập rỗng `∅` |
| `max` trên số thực mở rộng | `−∞` |
| `min` trên số thực mở rộng | `+∞` |
| `max` trên `long` Java | `Long.MIN_VALUE` |
| `min` trên `long` Java | `Long.MAX_VALUE` |

Một tập giá trị cùng với phép toán đóng, kết hợp và phần tử đơn vị tạo thành **monoid**. Với bài toán reduce, monoid rất hữu ích vì runtime có thể:

1. Bắt đầu một partition với giá trị identity.
2. Gộp các phần tử trong partition thành partial result.
3. Gộp các partial result bằng cùng phép toán.
4. Xử lý partition rỗng mà không cần một nhánh đặc biệt, miễn identity thực sự đúng.

Một **semigroup** có phép toán kết hợp nhưng không bắt buộc có identity. Trong thực tế, nếu pipeline có thể gặp partition rỗng, việc có identity sẽ giúp API và lịch gộp đơn giản hơn.

### Identity phải đúng với miền dữ liệu

Ví dụ `Long.MIN_VALUE` là identity hợp lý cho phép `max` trên miền `long`. Nhưng nếu ứng dụng chỉ chấp nhận giá trị từ 0 đến 1.000, có thể dùng 0 làm identity cho `max` **chỉ khi** miền dữ liệu đảm bảo không có số âm. Chọn identity sai có thể làm kết quả sai khi partition rỗng.

Tương tự, `0` là identity của phép cộng số, nhưng không phải identity của phép nhân. Giá trị identity không phải một giá trị mặc định tùy ý để “cho reduce chạy được”; nó phải thỏa luật đại số.

## 5. Điều kiện để phép gộp có thể chia nhỏ và kết hợp

Để một phép gộp có thể chạy theo mô hình partition → partial result → combine một cách an toàn, cần xét các điều kiện sau.

| Điều kiện | Câu hỏi cần trả lời | Hậu quả nếu không thỏa |
|---|---|---|
| **Đóng (closure)** | Gộp hai giá trị hợp lệ có luôn tạo ra giá trị cùng miền kết quả không? | Partial result không thể tiếp tục gộp theo cùng contract |
| **Kết hợp** | Có thể thay đổi cách nhóm mà giữ kết quả không? | Kết quả phụ thuộc cây reduce/partition |
| **Identity** | Có giá trị trung hòa cho nhóm rỗng không? | Partition rỗng hoặc khởi tạo accumulator dễ sai |
| **Giao hoán khi cần đảo thứ tự** | Có thể nhận partial result theo thứ tự bất kỳ không? | Cần giữ thứ tự gốc hoặc thứ tự khóa |
| **Deterministic/pure** | Cùng đầu vào có cho cùng kết quả, không tác động state dùng chung không? | Kết quả phụ thuộc lịch hoặc worker |
| **Combiner tương thích accumulator** | Gộp partial result có tương đương xử lý các phần tử gốc không? | Kết quả song song khác kết quả tuần tự |
| **Cùng ngữ nghĩa nhóm** | Các partial result có cùng key, window, schema và phiên bản không? | Gộp nhầm các nhóm nghiệp vụ |
| **Duplicate policy** | Retry hoặc replay có thể gửi cùng phần tử lần nữa không? | Cộng/đếm trùng hoặc nhân đôi side effect |

### Phép gộp đúng nhưng vẫn cần giữ thứ tự

Nếu phép toán kết hợp nhưng không giao hoán, runtime phải giữ thứ tự các đoạn:

~~~text
Input: [A, B, C, D, E, F]

Partial 1: [A, B] -> "AB"
Partial 2: [C, D] -> "CD"
Partial 3: [E, F] -> "EF"

Combine theo thứ tự partition:
("AB" + "CD") + "EF" = "ABCDEF"
~~~

Gộp `EF`, `AB`, `CD` sẽ cho kết quả khác. Đây không phải lỗi của tính kết hợp; đó là vi phạm yêu cầu thứ tự khi phép toán không giao hoán.

### Phép gộp không kết hợp

Với phép trừ:

~~~text
Input: [20, 5, 2]

Reduce tuần tự trái:
(20 - 5) - 2 = 13

Nhóm khác:
20 - (5 - 2) = 17
~~~

Không có một combiner tự do nào có thể thay đổi cách nhóm mà vẫn bảo toàn phép trừ tuần tự tổng quát. Nếu nghiệp vụ thực chất cần “số dư đầu kỳ + tổng phát sinh vào − tổng phát sinh ra”, hãy biểu diễn thành các thành phần cộng/trừ riêng rồi tính biểu thức cuối, hoặc thiết kế một accumulator có phép combine được chứng minh đúng.

## 6. Thiết kế accumulator thay vì gộp kết quả cuối quá sớm

Một lỗi thường gặp là lấy các kết quả đã rút gọn một phần rồi áp dụng cùng công thức trên chúng, dù kết quả đó chưa chứa đủ thông tin.

### Ví dụ: tính trung bình

Không thể lấy trung bình các trung bình cục bộ nếu các partition có số phần tử khác nhau:

~~~text
Partition A: [10, 20]     average = 15
Partition B: [100]        average = 100

Average của hai average:
(15 + 100) / 2 = 57.5        // SAI

Average của toàn bộ dữ liệu:
(10 + 20 + 100) / 3 = 43.333...  // ĐÚNG
~~~

Accumulator cần giữ **tổng và số lượng**:

~~~text
Stats = (sum, count)

add((sum, count), value)
  = (sum + value, count + 1)

combine((sumA, countA), (sumB, countB))
  = (sumA + sumB, countA + countB)

average(Stats) = sum / count
~~~

Phép combine trên cặp `(sum, count)` kết hợp và có identity `(0, 0)` với số học chính xác. Chỉ khi kết thúc mới chia để lấy trung bình. Với số nguyên có giới hạn, cần xem xét overflow của `sum`; với số thực, vẫn có vấn đề làm tròn.

### Ví dụ: đếm và tổng hợp

Một accumulator có thể lưu:

~~~java
record Stats(long count, long sum) {
    static Stats empty() {
        return new Stats(0, 0);
    }

    Stats add(long value) {
        return new Stats(count + 1, sum + value);
    }

    Stats combine(Stats other) {
        return new Stats(count + other.count, sum + other.sum);
    }

    double average() {
        if (count == 0) {
            throw new IllegalStateException("No values");
        }
        return (double) sum / count;
    }
}
~~~

Identity là `Stats.empty()`, còn `combine` gộp hai trạng thái mà không làm mất số lượng. Trong ứng dụng có nguy cơ tổng vượt miền `long`, nên dùng `BigInteger` cho tổng hoặc xác định rõ chính sách overflow thay vì giả định phép cộng luôn an toàn.

### Ví dụ: thống kê phương sai

Đối với variance, chỉ giữ trung bình của mỗi partition là không đủ. Một cách gộp trạng thái là:

~~~text
State = (n, mean, M2)

n    : số lượng mẫu
mean : trung bình
M2   : tổng bình phương độ lệch so với mean
~~~

Khi gộp state A và B:

~~~text
delta = meanB - meanA
n     = nA + nB
mean  = meanA + delta * nB / n
M2    = M2A + M2B + delta² * nA * nB / n
~~~

Sau đó variance mẫu có thể tính từ `M2 / (n - 1)` nếu `n > 1`. Công thức cần xử lý riêng state rỗng và giới hạn số học; nó minh họa nguyên tắc quan trọng: **thiết kế trạng thái trung gian đủ thông tin để kết hợp**, thay vì chỉ gộp các giá trị trình bày cuối cùng.

## 7. Số thực dấu phẩy động và tính kết hợp trong thực tế

Về toán học, phép cộng là kết hợp. Nhưng trong máy tính, `float` và `double` có độ chính xác hữu hạn. Mỗi phép toán có thể làm tròn, nên phép cộng dấu phẩy động **không kết hợp tuyệt đối**.

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // thường là 0.0
~~~

Một cây reduce song song có thể nhóm các phép cộng khác với vòng lặp tuần tự; do đó kết quả `double` có thể khác một lượng nhỏ giữa các lần chạy hoặc giữa cấu hình worker khác nhau.

### Chọn chính sách số học

| Nhu cầu | Lựa chọn | Giới hạn |
|---|---|---|
| Tính toán đo lường, chấp nhận sai số | `double` và sai số cho phép | Kết quả có thể phụ thuộc cây gộp |
| Tiền tệ cần chính xác theo đơn vị nhỏ nhất | `long` lưu cent/đồng nhỏ nhất | Phải kiểm tra overflow |
| Số thập phân chính xác theo quy tắc nghiệp vụ | `BigDecimal` với precision/rounding xác định | Làm tròn tại từng bước có thể làm mất tính kết hợp |
| Cần kết quả lặp lại bit-for-bit | Thứ tự gộp xác định hoặc thuật toán số học chuyên biệt | Có thể giảm khả năng song song |

`BigDecimal.add` không làm tròn khi dùng precision không giới hạn và vì vậy có thể bảo toàn tính kết hợp của phép cộng chính xác. Nhưng nếu dùng `MathContext` để làm tròn ở mỗi lần cộng, kết quả có thể lại phụ thuộc cách nhóm. Với số tiền, thường nên lưu số nguyên ở đơn vị nhỏ nhất, cộng bằng kiểu đủ rộng và áp dụng quy tắc làm tròn tại ranh giới nghiệp vụ đã xác định.

### Tính đúng theo sai số không giống tính đúng tuyệt đối

Nếu bài toán chấp nhận sai số, hãy nêu rõ:

- Sai số tuyệt đối/tương đối tối đa.
- Phạm vi giá trị và số lượng phần tử.
- Phép tính có thể được gộp theo thứ tự nào.
- Có yêu cầu kết quả giống hệt giữa các lần chạy hay chỉ nằm trong tolerance.

Không nên viết test `actual == expected` cho kết quả floating point nếu contract cho phép sai số; nhưng cũng không nên tăng tolerance tùy tiện để che lỗi thuật toán.

## 8. Java Streams: reduce và collect

### Reduce với phép cộng

~~~java
import java.util.List;

public class ReduceDemo {
    public static void main(String[] args) {
        List<Long> values = List.of(10L, 20L, 30L, 40L);

        long sequential = values.stream()
            .reduce(0L, Long::sum);

        long parallel = values.parallelStream()
            .reduce(0L, Long::sum);

        System.out.println(sequential); // 100
        System.out.println(parallel);   // 100
    }
}
~~~

Phép cộng `long` ở đây dùng ngữ nghĩa wrap-around của kiểu nguyên Java; nó có tính kết hợp theo modulo `2^64`. Tuy nhiên, nếu yêu cầu nghiệp vụ là **phải phát hiện tràn số và báo lỗi**, `Math.addExact` có thể ném exception tại một nhóm trung gian khác nhau tùy cây gộp. Khi đó phải xác định cách phát hiện overflow nhất quán, ví dụ dùng `BigInteger` rồi kiểm tra miền ở cuối hoặc dùng accumulator có contract riêng.

### Reduce ba tham số và combiner

Java Stream có overload:

~~~java
U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
)
~~~

Để dùng đúng trong xử lý song song:

- `identity` phải là phần tử đơn vị cho giá trị tích lũy.
- `combiner` phải có tính kết hợp.
- `accumulator` và `combiner` phải tương thích: gộp accumulator của identity với một phần tử phải tương đương đưa phần tử đó vào accumulator hiện tại.
- Không mutate một identity dùng chung như một vùng nhớ toàn cục.

Ví dụ nối chuỗi:

~~~java
String result = List.of("A", "B", "C", "D")
    .parallelStream()
    .reduce(
        "",
        (partial, item) -> partial + item,
        (left, right) -> left + right
    );

System.out.println(result); // ABCD trên ordered stream
~~~

Nối chuỗi kết hợp nhưng không giao hoán. Ordered stream và hợp đồng của reduce giữ thứ tự encounter; nếu bỏ ordering hoặc dùng một nguồn không có thứ tự xác định, không thể giả định kết quả vẫn là `"ABCD"`.

### Không dùng reduce để mutate container

Mẫu dễ sai:

~~~java
// Không nên: StringBuilder là mutable identity.
StringBuilder bad = words.parallelStream().reduce(
    new StringBuilder(),
    StringBuilder::append,
    StringBuilder::append
);
~~~

`reduce` được thiết kế cho phép gộp các giá trị theo luật identity/associativity; việc dùng một container mutable có thể làm các phần tích lũy chia sẻ/thay đổi trạng thái không như mong muốn.

Khi cần gom phần tử vào container mutable, dùng **`collect`**:

~~~java
String joined = words.parallelStream()
    .collect(
        StringBuilder::new,
        StringBuilder::append,
        StringBuilder::append
    )
    .toString();
~~~

`collect` có supplier tạo container riêng cho các vùng tích lũy, accumulator cập nhật container và combiner hợp nhất chúng. Đây là contract phù hợp hơn cho cấu trúc mutable. Tuy nhiên, collector tùy chỉnh vẫn phải tuân thủ các quy tắc kết hợp/identity của Collector và đặc tính concurrency/order mà nó khai báo.

## 9. Gộp kết quả trong hệ phân tán

Trong hệ phân tán, mỗi worker có thể hoàn thành partial result ở một thời điểm khác nhau. Nếu phép gộp kết hợp và giao hoán, coordinator có thể nhận kết quả theo thứ tự bất kỳ:

~~~mermaid
flowchart TD
    S["Input events"] --> P["Partition"]
    P --> W1["Worker 1: partial state"]
    P --> W2["Worker 2: partial state"]
    P --> W3["Worker 3: partial state"]
    W1 --> C["Coordinator: combine"]
    W2 --> C
    W3 --> C
    C --> K["Final result"]
~~~

### Gộp phải đúng nhóm

Hai partial result chỉ được gộp khi chúng thuộc cùng contract nghiệp vụ, ví dụ:

~~~text
key        = storeId
window     = 2026-12-06T10:00/10:05
currency   = VND
schema     = revenue-v2
dimension  = paid-orders
~~~

Không được gộp doanh thu của hai cửa hàng, hai cửa sổ hoặc hai loại tiền chỉ vì accumulator có cùng kiểu dữ liệu. **Khóa và ngữ cảnh nhóm** là một phần của hợp đồng phép gộp.

### Giao hoán không giải quyết duplicate

Giả sử hai worker đều gửi partial result `sum = 100` do một message được retry và xử lý hai lần. Phép cộng có tính kết hợp và giao hoán, nhưng:

~~~text
100 + 100 = 200
~~~

Kết quả vẫn bị đếm trùng. Đây là lý do phải phân biệt:

- **Associative:** đổi cách nhóm không đổi kết quả.
- **Commutative:** đổi thứ tự không đổi kết quả.
- **Idempotent:** áp dụng cùng một giá trị nhiều lần không đổi kết quả sau lần đầu.

Phép toán idempotent thỏa:

\[
a \oplus a = a
\]

Hợp tập hợp là ví dụ có cả kết hợp, giao hoán và idempotent. Phép cộng thông thường không idempotent trừ trường hợp cộng theo miền đặc biệt có tính chất tương ứng. Nếu hệ thống cần chịu replay/duplicate, có thể dùng eventId và deduplication, transaction/checkpoint hoặc accumulator dựa trên tập sự kiện đã định danh. Không dựa vào tính giao hoán để xử lý trùng.

### Retry của partial aggregate

Nếu một worker tính partial sum rồi gửi tới coordinator, retry có thể gửi lại cùng kết quả. Một số cách thiết kế:

1. Gắn `partitionId`, `epoch/checkpointId` và `attempt`; coordinator chỉ chấp nhận một kết quả đã commit cho mỗi partition/epoch.
2. Ghi partial result theo khóa idempotent, dùng upsert thay vì cộng dồn không kiểm soát.
3. Dùng checkpoint/barrier để xác định tập input thuộc một lần tính toán nhất quán.
4. Nếu dùng event-level deduplication, lưu dấu eventId với retention phù hợp và xét chi phí state.

Định danh phải gắn với **phạm vi tính toán**: cùng partition nhưng ở hai epoch khác nhau có thể là hai kết quả hợp lệ khác nhau.

## 10. Thứ tự, cửa sổ và kết quả đến muộn

Trong xử lý stream, một phép gộp thường được thực hiện theo key và window:

~~~text
aggregate(key = storeId, window = 5 minutes)
~~~

Tính kết hợp/giao hoán giúp gộp partial state trong cùng một cửa sổ, nhưng không quyết định **khi nào cửa sổ được đóng** hoặc sự kiện muộn được xử lý ra sao. Đó là phần contract riêng của event time, watermark, allowed lateness và trigger.

Ví dụ, sự kiện có event time 10:02 đến worker sau khi cửa sổ 10:00–10:05 đã phát kết quả. Hệ thống có thể:

- Cập nhật kết quả cũ (late update).
- Phát một correction/retraction.
- Đưa sự kiện vào nhánh late-event.
- Bỏ qua theo chính sách có giám sát.

Nếu mỗi worker gộp theo một cửa sổ khác nhau rồi coordinator kết hợp, kết quả sai dù phép toán rất tốt. Trước khi combine phải đảm bảo **key, window, watermark/checkpoint và version** tương thích.

## 11. Kiểm thử luật đại số và tính đúng của phép gộp

Một ví dụ đơn lẻ không chứng minh phép toán kết hợp. Nên kiểm tra trên nhiều bộ dữ liệu và nhiều cách phân hoạch.

### Các luật cần kiểm tra

Với miền giá trị `D`, phép toán `combine` và identity `e`:

~~~text
Closure:
  a, b ∈ D => combine(a, b) ∈ D

Associativity:
  combine(combine(a, b), c)
    == combine(a, combine(b, c))

Identity:
  combine(e, a) == a
  combine(a, e) == a

Commutativity (nếu muốn reorder tùy ý):
  combine(a, b) == combine(b, a)

Idempotency (nếu muốn chịu duplicate bằng chính phép toán):
  combine(a, a) == a
~~~

Không phải mọi bài toán đều cần commutativity hoặc idempotency. Hãy kiểm tra đúng tính chất mà scheduler/runtime sẽ dựa vào.

### Kiểm thử bất biến giữa tuần tự và phân hoạch

Một chiến lược hữu ích:

1. Sinh bộ dữ liệu có cả rỗng, một phần tử, nhiều phần tử, giá trị biên và dữ liệu lặp.
2. Tính kết quả tuần tự làm baseline theo contract.
3. Chia dữ liệu thành nhiều cách partition, kể cả partition rỗng và kích thước không đều.
4. Gộp partial result theo nhiều cây khác nhau.
5. So sánh với baseline bằng equality hoặc tolerance đã quy định.
6. Hoán đổi thứ tự partial result nếu thiết kế tuyên bố commutative.
7. Gửi lặp một partial result để kiểm tra chính sách duplicate, không mặc định rằng kết quả phải giống nếu phép gộp không idempotent.

Ví dụ test minh họa cho `Stats`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class StatsTest {
    @Test
    void combinePreservesSumAndCount() {
        Stats a = new Stats(2, 30); // [10, 20]
        Stats b = new Stats(1, 100);

        Stats left = a.combine(b);
        Stats right = Stats.empty().combine(a).combine(b);

        assertEquals(new Stats(3, 130), left);
        assertEquals(left, right);
    }
}
~~~

Test trên cần lớp `Stats` ở ví dụ trước trong cùng project và JUnit 5. Nó kiểm tra một trường hợp; property-based testing hoặc sinh ngẫu nhiên nhiều trạng thái sẽ có giá trị hơn để phát hiện lỗi combine.

### Tolerance cho floating point

Nếu contract là kết quả trong sai số `ε`, so sánh:

~~~text
abs(actual - expected) <= ε
~~~

Với số có độ lớn khác nhau, có thể cần kết hợp sai số tuyệt đối và tương đối:

~~~text
abs(actual - expected)
  <= absTolerance + relTolerance * abs(expected)
~~~

Sai số phải dựa trên yêu cầu nghiệp vụ và phân tích số học, không chọn tùy ý để làm test qua.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao sai | Hướng khắc phục |
|---|---|---|
| Dùng phép trừ làm combiner tự do | Không kết hợp | Biểu diễn lại bằng trạng thái/phép toán kết hợp hoặc giữ thứ tự tuần tự |
| Cho rằng associative nghĩa là có thể đảo thứ tự | Associative chỉ cho đổi cách nhóm | Kiểm tra commutative riêng |
| Tính average bằng average của các average | Mất trọng số theo số phần tử | Gộp `(sum, count)` rồi mới chia |
| Dùng `0` làm identity cho mọi phép toán | Identity phụ thuộc phép toán | Chứng minh luật identity trên miền giá trị |
| Dùng `double` rồi yêu cầu kết quả bit-for-bit cố định | Floating point không kết hợp tuyệt đối | Xác định tolerance hoặc thứ tự gộp xác định |
| Gộp partial result khác key/window | Sai ngữ nghĩa nhóm | Gắn key, window, currency và schema/version |
| Nhầm giao hoán với idempotent | Duplicate vẫn làm sum tăng | Deduplication, idempotent sink hoặc state theo eventId |
| Mutate object accumulator dùng chung | Race condition và kết quả khó dự đoán | Dùng immutable state hoặc collector đúng contract |
| Gộp kết quả đã làm tròn nhiều lần | Sai số tích lũy và phụ thuộc grouping | Giữ precision trong accumulator, làm tròn tại ranh giới |
| Bỏ qua overflow | Kết quả có thể wrap hoặc exception khác nhau | Chọn miền số học và overflow policy rõ ràng |

## 13. Bài tập vận dụng

### Bài 1 — Phân loại tính chất

Với từng phép toán sau, hãy xác định có tính kết hợp, giao hoán, identity nào và có idempotent không:

- Cộng số nguyên theo miền không overflow.
- Nối chuỗi.
- `max` trên tập số nguyên.
- Phép trừ.
- Hợp tập hợp.
- Lấy phần tử đầu tiên theo thứ tự đầu vào.

**Gợi ý:** nối chuỗi kết hợp nhưng không giao hoán; `max` kết hợp, giao hoán, idempotent với identity phù hợp; hợp tập hợp có cả ba tính chất kết hợp/giao hoán/idempotent và identity là tập rỗng. “Phần tử đầu tiên” phụ thuộc thứ tự nên không thể reorder tùy ý.

### Bài 2 — Tính trung bình phân tán

Ba partition có dữ liệu:

~~~text
A = [4, 8]
B = [10]
C = [12, 16, 20]
~~~

Hãy tính trung bình đúng bằng cách gộp `(sum, count)`. So sánh với cách lấy trung bình của ba kết quả trung bình cục bộ.

**Gợi ý:** A có `(12, 2)`, B `(10, 1)`, C `(48, 3)`; tổng là `(70, 6)`, trung bình `11.666...`. Trung bình không trọng số của `6, 10, 16` là `10.666...`, sai.

### Bài 3 — Nối chuỗi song song

Phép nối chuỗi kết hợp nhưng không giao hoán. Hãy mô tả cách chia `[A, B, C, D]` thành hai partition và combine để giữ kết quả `ABCD`. Điều gì xảy ra nếu worker thứ hai hoàn tất trước worker thứ nhất?

**Gợi ý:** gắn sequence/partition index, lưu partial result theo vị trí rồi combine theo thứ tự; không ghép ngay theo thứ tự worker hoàn tất.

### Bài 4 — Floating point

Với `a = 1e16`, `b = -1e16`, `c = 1.0`, giải thích vì sao `(a + b) + c` có thể khác `a + (b + c)` trên `double`. Đề xuất contract kiểm thử cho bài toán tổng hợp số đo.

### Bài 5 — Duplicate trong hệ phân tán

Worker A gửi `sum=500`, coordinator đã cộng thành công nhưng ACK bị mất. A gửi lại cùng partial result. Hãy giải thích vì sao associative và commutative không ngăn tổng bị nhân đôi; đề xuất cách dùng partition/epoch ID hoặc idempotent write.

### Bài 6 — Thiết kế accumulator

Một báo cáo cần `count`, `sum`, `min`, `max` và `average` theo `storeId` trong cửa sổ 5 phút. Hãy thiết kế state trung gian, identity, hàm add và hàm combine. Nêu điều kiện để hai partial state được phép kết hợp.

**Gợi ý:** state có thể gồm `(count, sum, min, max)`; average suy ra từ sum/count ở cuối. Identity là `(0, 0, +∞, −∞)` trên miền số phù hợp. Chỉ combine khi `storeId`, window, currency, schema version và checkpoint tương thích.

### Checklist trước khi bật reduce song song

- Phép gộp có đóng trên miền dữ liệu và có kết hợp theo ngữ nghĩa thực tế không?
- Có identity đúng, kể cả khi partition rỗng không?
- Runtime có thể đổi thứ tự partial result không; nếu có, phép toán có giao hoán không?
- Nếu không giao hoán, partition index/encounter order có được giữ khi combine không?
- Accumulator có lưu đủ thông tin cho kết quả cuối không, như `(sum, count)` thay vì average cục bộ?
- Số học có overflow, rounding hoặc sai số dấu phẩy động không?
- Partial result có cùng key/window/schema/version không?
- Retry/replay có tạo duplicate; phép toán có idempotent hay cần deduplication?
- Accumulator có bị chia sẻ/mutate đồng thời không?
- Test có bao gồm nhiều cách partition, grouping, thứ tự, dữ liệu rỗng và giá trị biên không?

Khi các điều kiện này được xác định, scheduler có thể chia nhỏ công việc, chạy partial aggregation trên nhiều worker và kết hợp kết quả một cách có kiểm soát. **Tính kết hợp cho phép đổi cách nhóm; tính giao hoán cho phép đổi thứ tự; identity cho phép khởi tạo nhóm rỗng; còn contract về dữ liệu, số học và retry quyết định phép gộp có thực sự an toàn trong pipeline hay không.**
