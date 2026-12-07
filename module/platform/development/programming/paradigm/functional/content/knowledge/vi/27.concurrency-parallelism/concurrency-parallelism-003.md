# Phép kết hợp có tính kết hợp và điều kiện phân chia dữ liệu

**Chia một công việc thành nhiều phần rồi chạy song song** nghe có vẻ đơn giản: xử lý mỗi phần trên một luồng, sau đó ghép các kết quả. Nhưng bước **ghép** không tự động đúng. Nếu kết quả thay đổi khi đặt ngoặc khác nhau, nếu một phần tử bị đếm hai lần, hoặc nếu hai tác vụ cùng sửa một bộ tích lũy, kết quả song song có thể sai ngay cả khi mã tuần tự chạy đúng với dữ liệu mẫu.

Lập trình hàm (Functional Programming) cung cấp một cách suy luận mạnh: biểu diễn việc xử lý bằng **hàm không có tác dụng phụ**, tóm tắt mỗi phần bằng một **giá trị**, rồi dùng một phép kết hợp có **tính kết hợp** (*associativity*) và **phần tử đơn vị** (*identity*) để ghép các giá trị ấy. Khi phép gộp tuân luật và cách phân chia dữ liệu giữ đúng ngữ nghĩa, chương trình có thể thay đổi cách nhóm mà vẫn giữ kết quả.

Bài học thuộc chương **Đồng thời và song song** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ kết nối tư duy pure function, dữ liệu bất biến, fold/reduce, hàm bậc cao và luật đại số với Java Stream API, `parallelStream`, `Collector` và `Spliterator`. Trọng tâm là **phép kết hợp có tính kết hợp và các điều kiện để phân chia dữ liệu đúng**, không phải giả định rằng gọi `parallel()` sẽ tự làm mọi thuật toán an toàn, chính xác hoặc nhanh hơn.

Các ví dụ ưu tiên **Java 8**; một số API mới hơn được ghi rõ. Những đoạn mã có nhãn “phản ví dụ” được giữ để phân tích lỗi, **không nên đưa vào hệ thống thực**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **concurrency** và **parallelism**, giải thích vì sao phép gộp là một phần của bài toán song song.
2. Phát biểu **tính kết hợp**, **phần tử đơn vị**, **tính giao hoán** và điều kiện tương thích giữa accumulator với combiner.
3. Nhận diện những yêu cầu khi phân chia nguồn: **đủ phần tử, không trùng, không mất, không sửa đồng thời trái hợp đồng, xử lý ranh giới và bảo toàn thứ tự khi cần**.
4. Thiết kế `reduce` và `collect` đúng trên Stream tuần tự và song song.
5. Sửa các phép gộp không hợp lệ như **trừ liên tiếp, lấy trung bình của các trung bình**, accumulator mutable dùng chung và làm tròn tại từng phần.
6. Phân tích các trường hợp đặc biệt: số dấu phẩy động, tràn số, phép gộp không giao hoán, stateful operation và nguồn dữ liệu mutable.
7. Biết khi nào nên xử lý song song, khi nào giữ tuần tự hoặc dùng thuật toán nhiều giai đoạn.
8. Xây kiểm thử cho luật đại số, ranh giới phân chia và tính nhất quán của kết quả.

## 1. Tại sao tính đúng đắn của song song khác việc “chạy nhiều luồng”?

**Concurrency** (*đồng thời*) nói về nhiều tác vụ có tiến trình thực thi chồng lấn hoặc được điều phối để cùng tiến triển. **Parallelism** (*song song*) nói về việc những phần việc thực sự được thực hiện đồng thời trên nhiều đơn vị xử lý. Một chương trình concurrent không nhất thiết chạy parallel trên một thời điểm; ngược lại, chương trình parallel thường cần cơ chế phối hợp nhiều tác vụ.

Trong bài toán xử lý tập dữ liệu, ta thường muốn:

```text
                  DỮ LIỆU ĐẦU VÀO
                   [a,b,c,d,e,f]
                         |
                    Phân chia
                    /       \
               [a,b,c]     [d,e,f]
                  |           |
               xử lý        xử lý
                  |           |
                 R1          R2
                    \       /
                  combine(R1,R2)
                         |
                      KẾT QUẢ
```

Có **hai** lớp điều kiện:

- **Điều kiện về dữ liệu:** mỗi đơn vị dữ liệu thuộc đúng phần cần xử lý; các phần không vô tình bỏ sót, lặp lại hoặc dùng trạng thái thay đổi ngoài dự kiến.
- **Điều kiện về phép tính:** kết quả từng phần có thể được **gộp lại mà không phụ thuộc vào cách chia và cách đặt ngoặc** trong những giới hạn đã định.

Nếu điều kiện thứ nhất sai, một phép cộng có tính kết hợp vẫn có thể đếm thiếu hoặc đếm đôi. Nếu điều kiện thứ hai sai, chia đúng dữ liệu vẫn có thể tạo kết quả khác tuần tự.

### 1.1. Java Stream có thể làm công việc chia/gộp

```java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(2, 3, 5, 7);

int sequential = numbers.stream()
        .reduce(0, Integer::sum);

int parallel = numbers.parallelStream()
        .reduce(0, Integer::sum);

System.out.println(sequential); // 17
System.out.println(parallel);   // 17
```

Với phép cộng `int` theo hợp đồng Java và phần tử đơn vị 0, phép gộp có tính kết hợp theo **ngữ nghĩa số nguyên modulo 32 bit**. Java có thể kết hợp các phần tổng theo nhiều cách mà vẫn nhận cùng kết quả trong miền ấy.

**Cảnh báo:** đây không phải lời hứa rằng tổng `int` luôn đúng về mặt nghiệp vụ khi vượt giới hạn kiểu số, cũng không chứng minh rằng parallel nhanh hơn. Ta sẽ tách các vấn đề này ở phần sau.

## 2. Luật quan trọng nhất: tính kết hợp

Một phép toán nhị phân `⊕` có **tính kết hợp** khi:

\[
\forall a,b,c\in M:\quad
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Nói ngắn gọn: **đổi cách nhóm, không đổi kết quả**.

Ví dụ với phép cộng:

```text
((2 + 3) + 5) + 7 = 17
 (2 + 3) + (5 + 7) = 17
 2 + (3 + (5 + 7)) = 17
```

Khi đó, việc tính trên hai, bốn hay nhiều phần có thể được xem như **các cách đặt ngoặc khác nhau**.

### 2.1. Tính kết hợp không giống tính giao hoán

Tính giao hoán (*commutativity*) là:

\[
a\oplus b=b\oplus a.
\]

Hai tính chất độc lập về mặt yêu cầu:

| Phép toán | Kết hợp? | Giao hoán? | Ghi chú |
|---|---|---|---|
| Cộng số nguyên toán học | Có | Có | Đơn vị 0 |
| Nhân số nguyên toán học | Có | Có | Đơn vị 1 |
| Nối chuỗi | Có | **Không** | `"A"+"B"` khác `"B"+"A"` |
| Nối danh sách theo thứ tự | Có | **Không** | Đơn vị là danh sách rỗng |
| Lấy `max` trong một miền có thứ tự | Có | Có | Cần xác định miền, giá trị đơn vị |
| Phép trừ | **Không** | Không | Đổi ngoặc làm đổi kết quả |
| Trung bình cộng của hai số bằng trọng số 1/2 | **Không** nói chung | Có | Không phải phép gộp tổng quát cho các nhóm khác kích thước |

**Parallel reduction không bắt buộc phép gộp phải giao hoán**. Khi Stream có *encounter order*, một phép gộp kết hợp như nối chuỗi vẫn có thể cho đúng thứ tự logic. Tuy nhiên, nếu nguồn **unordered** hoặc collector tuyên bố **UNORDERED**, không nên dùng một phép gộp nhạy thứ tự rồi mong giữ được “giá trị xuất hiện trước”.

### 2.2. Phép trừ là phản ví dụ cơ bản

```java
int left  = (10 - 4) - 2; // 4
int right = 10 - (4 - 2); // 8

System.out.println(left == right); // false
```

Một đoạn mã:

```java
// Phản ví dụ: không dùng phép trừ làm reducer
// khi cần kết quả độc lập cách chia/gộp.
int wrong = java.util.stream.Stream.of(10, 4, 2)
        .parallel()
        .reduce(0, (a, b) -> a - b);
```

không có quyền dựa vào kết quả của một lần chạy nào đó. `0` cũng **không phải phần tử đơn vị trái** của phép trừ vì `0-a` nói chung khác `a`.

Nếu thật sự cần “lấy 10 trừ 4 rồi trừ 2” thì đó là phép tính có **thứ tự bắt buộc**. Có thể xử lý tuần tự hoặc chuyển bài toán sang một phép toán kết hợp đúng nghĩa, ví dụ đổi các khoản cần trừ thành số đối rồi cộng, nếu miền số và chính sách tràn cho phép.

## 3. Phần tử đơn vị và monoid

Phần tử đơn vị (*identity element*) `e` của phép `⊕` phải trung hòa phép toán ở **cả hai phía**:

\[
e\oplus a=a,\qquad a\oplus e=a.
\]

Ví dụ:

| Phép gộp | Identity đúng | Kết quả khi không có phần tử |
|---|---|---|
| Cộng | `0` | `0` |
| Nhân | `1` | `1` |
| Nối chuỗi | `""` | Chuỗi rỗng |
| Nối danh sách | Danh sách rỗng | Danh sách rỗng |
| AND boolean | `true` | `true` |
| OR boolean | `false` | `false` |

Một **monoid** là tập giá trị cùng phép gộp **đóng**, **có tính kết hợp** và **có phần tử đơn vị**. Monoid cung cấp mô hình gần với dạng `reduce(identity, combiner)`.

### 3.1. Identity phải là trung hòa, không phải phí cố định

```java
int bad = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(10, Integer::sum);
```

Nếu ý định là “tổng cộng thêm phí 10”, `10` không phải phần tử đơn vị cho phép cộng. Mỗi phần của một phép giảm song song có thể bắt đầu bằng 10 và khiến phí được cộng nhiều lần.

Đúng hơn:

```java
int sum = java.util.stream.Stream.of(2, 3, 5)
        .parallel()
        .reduce(0, Integer::sum);

int totalWithFee = 10 + sum; // 20
```

Phí là **quy tắc áp dụng một lần sau tổng hợp**, không phải identity.

### 3.2. Không phải mọi bài toán đều có đơn vị tự nhiên

Với `max` trên một Stream có thể rỗng và số nguyên âm, `0` là identity sai:

```java
int wrongMax = java.util.stream.Stream.of(-5, -2)
        .reduce(0, Integer::max);

System.out.println(wrongMax); // 0, không thuộc đầu vào.
```

Giải pháp:

```java
java.util.OptionalInt max =
        java.util.stream.IntStream.of(-5, -2).max();

System.out.println(max.getAsInt()); // -2
```

`OptionalInt` giúp phân biệt “không có phần tử” với “giá trị lớn nhất bằng một số đặc biệt”. Có thể dùng `Integer.MIN_VALUE` như identity toán học trên miền `int` cho `max`, nhưng khi nguồn rỗng, giá trị đó dễ bị hiểu nhầm là có dữ liệu.

## 4. Điều kiện để phân chia dữ liệu một cách đúng đắn

Hãy xem nguồn là dãy:

\[
D=[d_1,d_2,\ldots,d_n].
\]

Ta chia thành `P_1,P_2,\ldots,P_k`. Việc chia **đúng** phụ thuộc hợp đồng dữ liệu; với bài toán mỗi phần tử được xử lý đúng một lần, các yêu cầu cơ bản gồm:

1. **Đầy đủ:** hợp của các phần bao phủ mọi phần tử/đơn vị công việc thuộc nguồn.
2. **Không đếm đôi:** cùng một đơn vị công việc không bị xử lý hai lần ngoài ý định.
3. **Không có phần tử lạ:** mỗi phần chỉ chứa dữ liệu thuộc đầu vào được định nghĩa.
4. **Nhất quán nguồn:** việc đọc/chia không vô tình chạy trên dữ liệu đang bị sửa đồng thời trái hợp đồng.
5. **Ranh giới được xử lý đúng:** thuật toán phụ thuộc phần tử liền kề, cửa sổ hoặc trạng thái tích lũy có thể cần dữ liệu bổ sung.
6. **Thứ tự được bảo toàn khi cần:** nếu phép gộp không giao hoán và kết quả có thứ tự, các phần phải được ghép theo logic encounter order phù hợp.

Với bài toán tổng hợp một tập các giá trị độc lập, bốn điều kiện đầu và phép gộp đúng thường là nền tảng. Với bài toán có **quan hệ giữa phần tử**, phải phân tích thêm ranh giới và thứ tự.

### 4.1. Sai vì bỏ sót một phần

```text
Nguồn:       [2, 3, 5, 7]
Phần 1:      [2, 3]
Phần 2:      [7]        <-- quên 5

Tổng nhóm:   5 + 7 = 12, không phải 17.
```

Phép cộng hoàn toàn kết hợp, nhưng dữ liệu chia **thiếu** nên kết quả sai.

### 4.2. Sai vì xử lý trùng

```text
Nguồn:       [2, 3, 5, 7]
Phần 1:      [2, 3, 5]
Phần 2:      [5, 7]      <-- đếm 5 hai lần

Tổng nhóm:  10 + 12 = 22, không phải 17.
```

Một số thuật toán dùng **vùng chồng lấp** (*halo/overlap*) có chủ đích để đọc phần tử sát ranh giới. Khi đó cần phân biệt **dữ liệu đọc thêm** với **đơn vị kết quả được ghi/đếm**. Không được tự đưa mọi giá trị đọc lặp vào tổng chung.

### 4.3. Chia đúng có thể vẫn cần thứ tự

Với dữ liệu `["A","B","C","D"]`:

```text
P1 = ["A","B"]
P2 = ["C","D"]

fold(P1) ++ fold(P2) = "ABCD"
fold(P2) ++ fold(P1) = "CDAB"
```

Không có phần tử nào bị mất hoặc trùng, nhưng vì phép nối **không giao hoán**, thứ tự ghép là một phần của hợp đồng. Nếu mục tiêu không phụ thuộc thứ tự, cần một phép gộp không nhạy thứ tự hoặc sắp xếp rõ ràng trước/sau bước tổng hợp.

## 5. Công thức cho một phép xử lý có thể chia/gộp

Gọi `F(D)` là kết quả khi xử lý toàn bộ nguồn và `⊕` là phép gộp các kết quả từng phần. Ta muốn:

\[
F(P_1\mathbin{+\!\!+}P_2)
=F(P_1)\oplus F(P_2),
\]

trong đó `++` là phép nối **dữ liệu theo đúng thứ tự logic**. Nếu có nhiều phần:

\[
F(D)=F(P_1)\oplus F(P_2)\oplus\cdots\oplus F(P_k).
\]

Đây là tính chất gần với **homomorphism**: xử lý toàn bộ và xử lý từng phần rồi gộp có cùng kết quả. Nó đòi hỏi:

- `F` tạo **bản tóm tắt đủ thông tin** từ từng phần.
- `⊕` tương thích với cách tạo tóm tắt.
- `⊕` kết hợp để có thể thay đổi cách nhóm.
- Dữ liệu được chia đúng và ghép theo thứ tự phù hợp.

### 5.1. Bản tóm tắt không nhất thiết là kết quả cuối

Để tính **trung bình**, mỗi phần không nên chỉ trả một số trung bình. Bản tóm tắt đúng hơn gồm **tổng** và **số phần tử**; chỉ chia để lấy trung bình **sau khi đã gộp tất cả**.

Tương tự, để tính phương sai, top-k hoặc một kết quả phụ thuộc ranh giới, bản tóm tắt có thể chứa nhiều thành phần hơn một số đơn lẻ. **Chọn đúng thông tin trung gian** thường quan trọng hơn chọn API song song.

## 6. Java Stream phân chia công việc như thế nào?

Java Stream mô tả một pipeline xử lý trên nguồn dữ liệu. Khi gọi `parallel()` hoặc dùng `parallelStream()`, thư viện **có thể** chia công việc và gộp kết quả bằng các tác vụ song song. Nhưng:

- `parallel()` **không cam kết** một số lượng thread cố định.
- Không phải mọi pipeline đều thực sự chạy đồng thời trên nhiều core trong mọi hoàn cảnh.
- Lịch chạy, ranh giới chia và số lần gọi một callback **không phải hợp đồng để xây tác dụng phụ nghiệp vụ**.
- Stream có thể giữ hoặc mất encounter order tùy nguồn và các thao tác đã dùng.

```java
import java.util.List;
import java.util.Arrays;

List<Integer> values = Arrays.asList(2, 3, 5, 7);

int result = values.parallelStream()
        .map(x -> x * 2)
        .reduce(0, Integer::sum);

System.out.println(result); // 34
```

Trong ví dụ, `map` thuần khiết, phép gộp kết hợp và identity đúng, nên Java có quyền chọn nhiều cách nhóm. Kết quả không phụ thuộc vào tên thread nào đã xử lý phần tử.

### 6.1. `Spliterator` là cơ chế biểu diễn nguồn có thể chia

Nguồn của Stream sử dụng **`Spliterator`** để duyệt và hỗ trợ tách phần việc. Một `Spliterator` có:

- `tryAdvance`: xử lý phần tử tiếp theo nếu có.
- `forEachRemaining`: duyệt phần còn lại.
- `trySplit`: cố tách một phần công việc để xử lý riêng; **có thể trả `null`** nếu không tách được.
- `estimateSize` và những **characteristics** mô tả đặc điểm nguồn.

Các đặc tính đáng chú ý:

| `Spliterator` characteristic | Ý nghĩa khái quát |
|---|---|
| `ORDERED` | Nguồn có encounter order xác định |
| `SIZED` | Có thông tin kích thước chính xác trong điều kiện hợp đồng |
| `SUBSIZED` | Các spliterator sau chia cũng có tính chất SIZED phù hợp |
| `IMMUTABLE` | Nguồn không bị sửa cấu trúc trong quá trình duyệt theo hợp đồng đặc tính |
| `CONCURRENT` | Nguồn hỗ trợ thay đổi đồng thời với lúc duyệt theo hợp đồng của nó |
| `DISTINCT` | Các phần tử phân biệt theo hợp đồng nguồn |
| `SORTED` | Các phần tử có thứ tự sắp xếp theo comparator/natural order tương ứng |

`CONCURRENT` **không có nghĩa** người đọc nhận một snapshot cố định; việc nhìn thấy các cập nhật phụ thuộc hợp đồng collection/spliterator cụ thể. `IMMUTABLE` cũng không nên được suy rộng thành “mọi đối tượng phần tử bất biến sâu”.

### 6.2. Một ví dụ chia thủ công chỉ để hiểu cơ chế

```java
import java.util.Arrays;
import java.util.Spliterator;

Spliterator<Integer> remainder =
        Arrays.asList(2, 3, 5, 7).spliterator();

Spliterator<Integer> prefix = remainder.trySplit();

// prefix có thể khác null; phần chia phụ thuộc implementation.
// Với ORDERED spliterator, phần được tách là một prefix
// theo encounter order của các phần tử còn lại.
```

Không dựa vào `trySplit()` luôn chia chính xác đôi danh sách. Một spliterator có thể từ chối chia, hoặc chia với kích thước khác nhau theo chiến lược của nguồn.

## 7. Hai dạng `reduce` cùng kiểu phần tử

`Stream<T>` cung cấp:

```java
Optional<T> reduce(BinaryOperator<T> accumulator);

T reduce(T identity, BinaryOperator<T> accumulator);
```

Ở dạng không có identity, kết quả là `Optional<T>` vì nguồn có thể rỗng. Ở dạng có identity, kết quả là `T` và nguồn rỗng cho chính identity.

### 7.1. Dạng không identity

```java
import java.util.Optional;
import java.util.stream.Stream;

Optional<Integer> largest = Stream.of(5, 2, 9)
        .parallel()
        .reduce(Integer::max);

Optional<Integer> none = Stream.<Integer>empty()
        .reduce(Integer::max);

System.out.println(largest); // Optional[9]
System.out.println(none);    // Optional.empty
```

`reduce(BinaryOperator)` vẫn đòi hỏi accumulator **kết hợp** và không tạo tác dụng phụ trái hợp đồng. Mapper trả `null` không phải một cách hợp lệ để biểu diễn kết quả optional của phép reduce.

### 7.2. Dạng có identity

```java
int product = Stream.of(2, 3, 5)
        .parallel()
        .reduce(1, (a, b) -> a * b);

System.out.println(product); // 30
```

`1` là identity hai phía của phép nhân. Nếu đưa `0` vào, mọi nhánh bị triệt tiêu; `0` không phải identity của phép nhân.

### 7.3. Đừng dùng phép toán không kết hợp để “ép” tuần tự

```java
// Có thể tạo kết quả bất ngờ nếu đổi sang parallel:
int result = Stream.of(20, 3, 2)
        .reduce(0, (a, b) -> a - b);
```

Không nên xây API dựa vào “hiện tại chỉ gọi stream() tuần tự” nếu chữ ký ngầm kỳ vọng là **reduction có thể chia/gộp**. Nếu thật sự cần một phép fold có thứ tự, hãy ghi rõ **yêu cầu tuần tự** và không quảng bá nó là một phép rút gọn độc lập với cách nhóm.

## 8. `reduce` ba tham số: accumulator phải tương thích combiner

Dạng tổng quát:

```java
<U> U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
);
```

Khi kiểu phần tử `T` khác kiểu kết quả `U`, ta cần:

- **Identity** kiểu `U` trung hòa `combiner`.
- **Accumulator** có kiểu gần `(U,T) → U`, thêm một phần tử vào bản tóm tắt.
- **Combiner** kiểu `(U,U) → U`, gộp hai bản tóm tắt.
- Accumulator và combiner **tương thích** theo luật.

Luật tương thích quan trọng:

\[
\operatorname{combine}\bigl(u,\operatorname{accumulate}(e,t)\bigr)
=\operatorname{accumulate}(u,t).
\]

Nghĩa là: **đưa một phần tử vào tóm tắt hiện tại** phải tương đương với **tạo một tóm tắt chỉ chứa phần tử ấy rồi gộp vào kết quả hiện tại**.

### 8.1. Ví dụ tổng độ dài chuỗi

```java
import java.util.Arrays;
import java.util.List;

List<String> names = Arrays.asList("Lan", "An", "Binh");

long length = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                Long::sum
        );

System.out.println(length); // 9
```

Ở đây:

\[
\begin{aligned}
e &= 0,\\
a(u,t) &= u+\operatorname{length}(t),\\
c(u,v) &= u+v.
\end{aligned}
\]

Do đó:

\[
c(u,a(0,t))
=u+(0+\operatorname{length}(t))
=a(u,t).
\]

Với miền dữ liệu không làm sai hợp đồng tổng độ dài, accumulator và combiner là tương thích.

### 8.2. Combiner sai thường chỉ lộ khi song song

```java
long wrong = names.parallelStream()
        .reduce(
                0L,
                (sum, name) -> sum + name.length(),
                (left, right) -> left // Sai: bỏ phần bên phải.
        );
```

Nếu Stream chạy tuần tự, combiner có thể không tham gia như mong đợi trong một lần thực thi; kết quả đôi khi vẫn “đúng”. Khi song song gộp nhiều tổng từng phần, combiner trên làm mất dữ liệu.

Ta có thể **phát hiện bằng luật**, không cần đợi một cuộc chạy parallel tình cờ bộc lộ:

\[
c(u,a(0,t))=u
\ne u+\operatorname{length}(t).
\]

## 9. Ví dụ đầy đủ: gộp thống kê bất biến bằng Java 8

Một ví dụ đáng học là tính **tổng và số lượng** trong cùng một phép gộp. Ta dùng `BigInteger` cho tổng để tránh tràn số nguyên ở phần tổng, và `long` cho số phần tử trong phạm vi thực tế (có kiểm tra tràn khi cộng count).

Đặt toàn bộ đoạn sau vào file `ParallelStatisticsDemo.java`. Đây là ví dụ độc lập, biên dịch trên **Java 8 trở lên**.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.Arrays;
import java.util.List;

public final class ParallelStatisticsDemo {
    private ParallelStatisticsDemo() {}

    static final class Stats {
        private final BigInteger sum;
        private final long count;

        Stats(BigInteger sum, long count) {
            if (sum == null || count < 0L) {
                throw new IllegalArgumentException("Invalid stats");
            }
            this.sum = sum;
            this.count = count;
        }

        static Stats empty() {
            return new Stats(BigInteger.ZERO, 0L);
        }

        Stats add(Integer value) {
            return new Stats(
                    sum.add(BigInteger.valueOf(value.longValue())),
                    Math.addExact(count, 1L)
            );
        }

        Stats combine(Stats other) {
            return new Stats(
                    sum.add(other.sum),
                    Math.addExact(count, other.count)
            );
        }

        BigDecimal average() {
            if (count == 0L) {
                throw new IllegalStateException("Empty dataset");
            }
            return new BigDecimal(sum).divide(
                    BigDecimal.valueOf(count),
                    MathContext.DECIMAL64
            );
        }

        BigInteger sum() { return sum; }
        long count() { return count; }
    }

    static Stats summarize(List<Integer> data, boolean parallel) {
        java.util.stream.Stream<Integer> stream = data.stream();
        if (parallel) {
            stream = stream.parallel();
        }

        return stream.reduce(
                Stats.empty(),
                (stats, item) -> stats.add(item),
                Stats::combine
        );
    }

    public static void main(String[] args) {
        List<Integer> data = Arrays.asList(10, 20, 30, 40);

        Stats sequential = summarize(data, false);
        Stats parallel = summarize(data, true);

        System.out.println(sequential.sum());   // 100
        System.out.println(sequential.count()); // 4
        System.out.println(sequential.average()); // 25

        if (!sequential.sum().equals(parallel.sum())
                || sequential.count() != parallel.count()) {
            throw new AssertionError("Parallel result differs");
        }

        Stats empty = summarize(
                java.util.Collections.<Integer>emptyList(),
                true
        );
        System.out.println(empty.count()); // 0
    }
}
```

### 9.1. Vì sao đây là một reduction phù hợp?

- `Stats` dùng trường `final` và các kiểu dữ liệu bất biến/tham trị.
- `add` tạo một `Stats` **mới**, không sửa `Stats` đầu vào.
- `combine` gộp hai tóm tắt và trả một **giá trị mới**.
- `Stats.empty()` trung hòa `combine` trên miền thống kê hợp lệ.
- `sum` và `count` được cộng theo thành phần, nên phép gộp **kết hợp** khi không có tràn count.
- Mọi phần có thể xử lý độc lập từ `Stats.empty()` rồi ghép lại.

### 9.2. Ràng buộc miền dữ liệu vẫn tồn tại

`Math.addExact` của `count` có thể ném `ArithmeticException` khi vượt miền `long`. Trong ví dụ thực tế, số lượng phần tử được giả định đủ nhỏ để mọi cách nhóm hợp lệ không tràn count. Muốn một monoid chính xác trên miền không giới hạn, có thể dùng `BigInteger` cho cả count.

Việc tính trung bình dùng `MathContext.DECIMAL64` nên kết quả **được làm tròn ở bước cuối**. Bản tóm tắt `sum + count` vẫn giữ thông tin chính xác trong miền đã chọn.

## 10. Phản ví dụ kinh điển: trung bình của các trung bình

Giả sử dữ liệu:

```text
D = [10, 20, 100]
```

Trung bình thật:

\[
\frac{10+20+100}{3}
=43{,}333\ldots
\]

Nếu chia thành hai nhóm:

```text
P1 = [10, 20] -> average = 15
P2 = [100]    -> average = 100
```

và lấy **trung bình đơn giản của hai trung bình**:

\[
\frac{15+100}{2}=57{,}5,
\]

thì sai vì nhóm một có **hai phần tử**, còn nhóm hai chỉ có **một phần tử**.

### 10.1. Sửa bằng bản tóm tắt có trọng số

Mỗi phần trả một cặp:

\[
\mathrm{Summary}=(\mathrm{sum},\mathrm{count}).
\]

Phép gộp:

\[
(s_1,n_1)\oplus(s_2,n_2)
=(s_1+s_2,n_1+n_2).
\]

Khi ấy:

```text
P1 -> (30, 2)
P2 -> (100, 1)
---------------- combine
      (130, 3)
---------------- finish
      130 / 3 = 43.333...
```

Điều quan trọng là **đừng làm tròn trung bình ở từng phần rồi gộp**; như vậy mất thông tin cần thiết để tạo trung bình toàn cục.

### 10.2. Trong Java có API chuyên biệt

```java
java.util.OptionalDouble average =
        java.util.stream.IntStream.of(10, 20, 100)
                .parallel()
                .average();
```

`IntStream.average()` và các collector thống kê giúp tránh tự cài đặt nhiều phép tính tổng hợp phổ biến. Nhưng nếu nghiệp vụ cần **độ chính xác số học hoặc quy tắc làm tròn đặc biệt**, cần xem hợp đồng của API và có thể dùng tóm tắt như `Stats` rồi hoàn thiện kết quả một lần.

## 11. Phép gộp số dấu phẩy động: đúng đại số thực chưa chắc đúng IEEE 754

Trong toán học trên số thực, phép cộng có tính kết hợp. Nhưng `double` của Java dùng số dấu phẩy động với làm tròn, nên **thứ tự nhóm có thể làm thay đổi kết quả**:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left  = (a + b) + c; // 1.0
double right = a + (b + c); // 0.0

System.out.println(left == right); // false
```

Một Stream song song tính tổng `double` có thể gộp số theo thứ tự khác chạy tuần tự. Vì thế **không nên cam kết kết quả bằng nhau từng bit** nếu phép giảm dựa vào phép cộng dấu phẩy động thông thường.

### 11.1. Chọn chính sách sai số rõ ràng

Tùy bài toán:

- Chấp nhận **sai số có giới hạn** và so sánh kết quả theo tiêu chí số học phù hợp.
- Dùng **thuật toán cộng có bù** (*compensated summation*) nếu cần giảm sai số; không giả định mọi phép gộp các bộ bù đều kết hợp chính xác.
- Dùng **BigDecimal** hoặc số nguyên đơn vị nhỏ nhất cho tiền và xác định **quy tắc làm tròn**.
- Dùng **BigInteger** khi cần tổng số nguyên chính xác không giới hạn.
- Giữ thứ tự giảm tuần tự khi **tính tái lập được** theo một thứ tự cố định quan trọng hơn lợi ích song song.

### 11.2. `BigDecimal` cũng cần chú ý thời điểm làm tròn

`BigDecimal.add` không có `MathContext` có thể cộng các giá trị thập phân một cách chính xác theo biểu diễn của chúng. Nhưng nếu một hàm gộp **làm tròn sau mỗi phép cộng**, việc đặt ngoặc khác nhau có thể tạo kết quả khác.

Do đó, nên tách hai giai đoạn:

1. **Tích lũy bằng biểu diễn đủ chính xác**.
2. **Làm tròn ở bước hoàn thiện** theo chính sách nghiệp vụ.

### 11.3. Phép cộng `int`: kết hợp nhưng có thể sai miền nghiệp vụ

```java
int wrapped = java.util.stream.IntStream
        .of(Integer.MAX_VALUE, 1)
        .parallel()
        .sum();

System.out.println(wrapped); // -2147483648
```

Phép cộng `int` Java quay vòng khi tràn, vẫn có tính kết hợp theo modulo \(2^{32}\), nhưng `-2147483648` **không phải tổng toán học** mà người dùng báo cáo mong muốn. Tính kết hợp **không thay thế** việc chọn kiểu số và xử lý overflow.

## 12. Phép gộp không giao hoán nhưng vẫn song song được

Nối chuỗi là ví dụ:

```java
import java.util.Arrays;
import java.util.List;

List<String> parts = Arrays.asList("A", "B", "C", "D");

String joined = parts.parallelStream()
        .reduce("", String::concat);

System.out.println(joined); // ABCD
```

Nối chuỗi là phép gộp kết hợp theo giá trị chuỗi, nhưng không giao hoán. Với **ordered stream từ List**, reduce có thể gộp các nhóm mà vẫn bảo toàn encounter order logic.

**Đừng đánh đồng**:

1. **Encounter order**: thứ tự logic của phần tử theo nguồn/pipeline.
2. **Execution order**: thứ tự thực tế các callback được chạy.
3. **Result order**: thứ tự kết quả mà phép gộp đúng luật phải biểu diễn.

Các callback xử lý `"C"` có thể được thực thi trước callback cho `"A"` mà kết quả giảm vẫn là `"ABCD"`.

### 12.1. Khi không có encounter order

`HashSet` không hứa thứ tự gặp phần tử như `List`. Nếu nối một tập unordered, chuỗi kết quả **không được xem là có thứ tự nghiệp vụ xác định**.

Nếu thứ tự quan trọng, hãy:

- Sử dụng nguồn có thứ tự hoặc sắp xếp rõ ràng theo comparator.
- Bảo toàn thứ tự khi ghép các bản tóm tắt.
- Không tùy tiện chèn `unordered()` vào pipeline.

### 12.2. Hiệu năng của nối chuỗi bằng `reduce`

`String` là bất biến; `String::concat` trong một phép giảm dài có thể tạo nhiều chuỗi trung gian. `Collectors.joining()` thường diễn đạt ý định và quản lý quá trình nối hiệu quả hơn:

```java
String joined = parts.parallelStream()
        .collect(java.util.stream.Collectors.joining());
```

Một phép toán **đúng về đại số** chưa chắc **hiệu quả về tài nguyên**.

## 13. `collect`: khi kết quả từng phần là container mutable

`reduce` thiên về **gộp giá trị**. Nếu muốn xây `List`, `Map` hoặc cấu trúc mutable khác, `collect` có hợp đồng phù hợp hơn.

Ví dụ:

```java
List<String> words = Arrays.asList("A", "B", "C");

List<String> copy = words.parallelStream()
        .collect(java.util.stream.Collectors.toList());
```

Collector có ba vai trò nền tảng:

- **Supplier**: tạo container tích lũy **mới**.
- **Accumulator**: thêm một phần tử vào container của tác vụ.
- **Combiner**: gộp hai container từng phần.

### 13.1. Mẫu `collect` với `ArrayList`

```java
List<String> collected = words.parallelStream()
        .collect(
                java.util.ArrayList::new,
                java.util.List::add,
                java.util.List::addAll
        );
```

Collector có thể tạo nhiều danh sách độc lập rồi gộp kết quả. Java quản lý vòng đời các container từng phần theo hợp đồng reduction. Trong ví dụ, mỗi phần được thêm vào danh sách của nó; `addAll` ghép các phần theo trình tự phù hợp.

### 13.2. Phản ví dụ: dùng một container chung trong `reduce`

```java
List<String> identity = new java.util.ArrayList<>();

// PHẢN VÍ DỤ: không dùng để thu gom song song.
List<String> wrong = words.parallelStream()
        .reduce(
                identity,
                (list, item) -> {
                    list.add(item);
                    return list;
                },
                (left, right) -> {
                    left.addAll(right);
                    return left;
                }
        );
```

Ở dạng `reduce` ba tham số, giá trị `identity` là **cùng một đối tượng** được truyền làm identity, không phải một supplier tạo danh sách mới cho mỗi phần. Accumulator/combiner sửa tại chỗ làm vi phạm hợp đồng giảm giá trị và có nguy cơ race, gộp trùng hoặc mất dữ liệu.

Đổi `ArrayList` thành `Collections.synchronizedList(...)` không tự làm phép giảm ấy đúng: vấn đề còn nằm ở **aliasing, identity, cách ghép và số lần tác động**, không chỉ ở từng thao tác thêm có khóa hay không.

### 13.3. `Collectors.toList()` không hứa bất biến

Kết quả của `Collectors.toList()` không được đặc tả là một danh sách immutable/unmodifiable hay một loại List nhất định. Nếu cần một snapshot chỉ đọc trong Java 8:

```java
List<String> result = java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(collected)
);
```

Với Java 10+, có thể dùng `List.copyOf(collected)` nếu các phần tử không chứa `null` và phù hợp hợp đồng. **Bất biến nông của container không tự đóng băng các đối tượng phần tử mutable**.

## 14. Tính kết hợp của một `Collector` không phải chuyện tự nhiên

Collector tùy biến cũng cần các **luật tương đương** khi chia và gộp. Một collector đúng cần kết quả quan sát của:

```text
collect toàn bộ dữ liệu
```

tương đương với:

```text
collect phần A
collect phần B
combine(A, B)
finish(kết quả kết hợp)
```

theo những đặc tính mà collector đã công bố. Với collector có thứ tự, cách gộp phải giữ ý nghĩa encounter order; với collector `UNORDERED`, kết quả không được phụ thuộc vào thứ tự nguồn.

### 14.1. Supplier không được trả cùng một instance mutable dùng chung

```java
java.util.ArrayList<String> shared =
        new java.util.ArrayList<>();

// PHẢN VÍ DỤ:
// words.parallelStream().collect(
//     () -> shared,
//     java.util.List::add,
//     java.util.List::addAll
// );
```

Supplier của collector có thể được gọi nhiều lần. Nếu mọi lời gọi trả **cùng một danh sách**, nhiều phần không còn là những container độc lập; race hoặc tự gộp với chính nó có thể làm sai kết quả.

### 14.2. Combiner phải trả kết quả tương ứng với hợp của các phần

```java
// PHẢN VÍ DỤ: bỏ qua phần bên phải.
java.util.function.BinaryOperator<List<String>> wrongCombine =
        (left, right) -> left;
```

Nếu `left` là kết quả phần A còn `right` là kết quả phần B, việc bỏ `right` phá điều kiện **đầy đủ dữ liệu**. Khi chạy tuần tự, lỗi có thể không lộ nếu không có lần gộp hai phần thực sự.

## 15. Gom theo khóa: điều kiện phụ thuộc thứ tự

Nhiều bài toán song song cần xây một `Map` từ các bản ghi. Với các khóa trùng, **merge function** chính là phép gộp các giá trị thuộc cùng khóa.

```java
import java.util.Arrays;
import java.util.Map;
import java.util.stream.Collectors;

final class Line {
    final String sku;
    final int quantity;

    Line(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }
}

List<Line> lines = Arrays.asList(
        new Line("A", 2),
        new Line("B", 5),
        new Line("A", 3)
);

Map<String, Integer> stock = lines.parallelStream()
        .collect(Collectors.toMap(
                line -> line.sku,
                line -> line.quantity,
                Integer::sum
        ));

System.out.println(stock.get("A")); // 5
```

`Integer::sum` có tính kết hợp và giao hoán theo `int` modulo, nên phép gộp không nhạy thứ tự. Nếu tổng thực tế có thể tràn, phải chọn miền số/hợp đồng khác.

### 15.1. Giữ bản ghi trước/sau cần định nghĩa “trước/sau”

```java
Map<String, Line> keepFirst = lines.stream()
        .collect(Collectors.toMap(
                line -> line.sku,
                java.util.function.Function.identity(),
                (first, ignored) -> first
        ));
```

Phép chọn phía trước **có tính kết hợp nhưng không giao hoán**. Với ordered stream, thứ tự gặp phần tử cung cấp ý nghĩa “đầu tiên” cho phép gộp tuân hợp đồng. Nhưng nếu dùng nguồn unordered hoặc collector concurrent/unordered, không nên dựa vào chính sách này để chọn “bản ghi xuất hiện đầu tiên”.

Nếu nghiệp vụ muốn “bản ghi có thời điểm cập nhật mới nhất”, hãy so sánh timestamp và định nghĩa tie-break ổn định, không lấy thread nào hoàn thành trước làm tiêu chí.

### 15.2. `toConcurrentMap` đánh đổi thứ tự

`Collectors.toConcurrentMap` là collector **concurrent, unordered**. Nó có thể hỗ trợ nhiều worker tích lũy vào cấu trúc concurrent theo hợp đồng. Nhưng kiểu `ConcurrentMap` không bảo đảm thứ tự chèn/duyệt theo nguồn, và một thao tác nhiều bước nghiệp vụ vẫn có thể cần đồng bộ/transaction riêng.

```java
java.util.concurrent.ConcurrentMap<String, Integer> concurrent =
        lines.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        line -> line.sku,
                        line -> line.quantity,
                        Integer::sum
                ));
```

Collector concurrent không tự “cứu” một merge function không kết hợp hoặc phụ thuộc thứ tự.

## 16. Thuật toán có phụ thuộc giữa các phần: không thể chỉ `map` rồi `reduce`

Không phải mọi tác vụ đều có thể chia thành những phần độc lập **mà không cần thông tin phụ**.

### 16.1. Prefix sum: kết quả phụ thuộc phần trước

Với dữ liệu:

```text
Input:      [2, 3, 5, 7]
Prefix sum: [2, 5, 10, 17]
```

Giá trị ở vị trí 3 cần biết tổng các phần tử trước đó. Nếu chia:

```text
P1 = [2, 3] -> prefix [2, 5]
P2 = [5, 7] -> prefix [5, 12]   <-- chưa đúng toàn cục
```

Ta cần **tổng của P1** để cộng bù cho kết quả P2:

```text
sum(P1) = 5
prefix(P2) + 5 = [10, 17]
```

Đây là mẫu **scan/prefix computation** thường cần nhiều giai đoạn: tính tổng từng phần, tính prefix các tổng phần, rồi điều chỉnh từng nhóm. `reduce` chỉ cho một kết quả tổng hợp, không trực tiếp trả mọi prefix.

Java có API `Arrays.parallelPrefix` từ **Java 8** cho những mảng và phép toán phù hợp:

```java
int[] values = { 2, 3, 5, 7 };
java.util.Arrays.parallelPrefix(values, Integer::sum);

System.out.println(java.util.Arrays.toString(values));
// [2, 5, 10, 17]
```

Theo hợp đồng, phép toán cho `parallelPrefix` phải phù hợp về tính kết hợp để cách chia/gộp có nghĩa đúng.

### 16.2. Cửa sổ trượt: cần phần tử sát ranh giới

Muốn tính tổng cửa sổ ba phần tử:

```text
Input: [1, 2, 3, 4, 5, 6]
Sum3: [6, 9, 12, 15]
```

Nếu chia thành `[1,2,3]` và `[4,5,6]`, mỗi nhóm không có đủ thông tin để tính cửa sổ `[2,3,4]` và `[3,4,5]`. Cần:

- Đọc thêm phần tử vùng **overlap/halo** ở ranh giới, hoặc
- Tạo một **bản tóm tắt biên** gồm prefix/suffix phù hợp rồi ghép các nhóm.

Khi dùng overlap, phải **phân công rõ quyền xuất kết quả** để không ghi trùng một cửa sổ. Chia đúng không chỉ là chia đúng số phần tử; nó còn là **bảo toàn quan hệ mà thuật toán cần**.

### 16.3. Loại trùng toàn cục

Mỗi nhóm có thể loại trùng **nội bộ**, nhưng một phần tử xuất hiện ở cả hai nhóm vẫn trùng trong kết quả cuối. Nếu mục đích là tập giá trị duy nhất, có thể gộp các `Set` theo phép hợp tập:

\[
A\cup B
\]

là phép toán kết hợp, giao hoán và có đơn vị là tập rỗng. Tuy nhiên, kết quả Set không giữ thứ tự phần tử theo mặc định, và các quy tắc `equals`/`hashCode` của phần tử phải phù hợp.

### 16.4. Xếp hạng, sort và top-k

Việc chọn top-k toàn cục có thể có thuật toán “mỗi nhóm giữ top-k, rồi gộp giữ top-k” **nếu** comparator có thứ tự/tie-break phù hợp, mỗi nhóm bảo toàn đủ ứng viên và k được chọn đúng. Nhưng một `map` cục bộ đơn giản không tự tạo được thứ tự toàn cục.

Với dữ liệu lớn, có thể chọn:

1. Tạo bản tóm tắt top-k ở mỗi phần.
2. Hợp nhất các bản tóm tắt bằng một quy tắc kết hợp có nghĩa.
3. Xuất kết quả theo thứ tự xác định.

Không nên trộn **thứ tự hoàn thành của worker** với **xếp hạng dữ liệu**.

## 17. Ranh giới an toàn: nguồn dữ liệu có thể bị sửa đồng thời

Một nguồn `ArrayList` đang bị ghi từ luồng khác trong khi Stream duyệt **không trở nên an toàn** chỉ vì dùng `parallelStream()`.

```java
java.util.List<String> source =
        new java.util.ArrayList<>();

// Luồng A: duyệt source.parallelStream()
// Luồng B: thêm/xóa vào source đồng thời
```

Điều này có thể vi phạm hợp đồng của nguồn/spliterator, cho kết quả thiếu/khó dự đoán hoặc phát sinh `ConcurrentModificationException` trong một số trường hợp. Exception ấy chỉ là phát hiện **best effort**, không phải cơ chế kiểm tra thread safety đáng tin cậy.

### 17.1. Chụp một nguồn ổn định trước khi xử lý

Nếu dữ liệu là `String` bất biến và nguồn được kiểm soát sao cho không có sửa đồng thời **trong lúc chụp**, Java 8 có thể làm:

```java
java.util.List<String> snapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

int totalLength = snapshot.parallelStream()
        .mapToInt(String::length)
        .sum();
```

Một bản sao cấu trúc được tạo **trước** khi chạy pipeline. Nhưng việc copy **không tự giải quyết** race nếu nguồn bị ghi đồng thời ngay khi copy, và cũng **không bất biến hóa sâu** các phần tử mutable.

### 17.2. Nguồn đồng thời có hợp đồng riêng

Một collection concurrent có thể cho phép truy cập đồng thời mà không khóa toàn bộ thao tác. Tuy nhiên:

- Không phải iterator/spliterator nào cũng cho **snapshot tại cùng một thời điểm logic**.
- Việc nhìn thấy các phần tử được thêm/xóa trong lúc duyệt phụ thuộc cấu trúc và hợp đồng của nó.
- Muốn kết quả đại diện cho một **phiên bản dữ liệu xác định**, vẫn phải định nghĩa ranh giới chụp, phiên bản hoặc transaction.

**Concurrency-safe collection** không đồng nghĩa **snapshot nhất quán toàn cục**.

## 18. Trạng thái ngoài và tác dụng phụ trong callback

Một phép gộp có thể kết hợp trên giấy nhưng vẫn không ổn định nếu callback phụ thuộc trạng thái mutable ngoài Stream.

### 18.1. Phản ví dụ: thêm vào danh sách chia sẻ

```java
java.util.List<Integer> audit =
        new java.util.ArrayList<>();

int sum = java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .map(value -> {
            audit.add(value); // Không an toàn khi nhiều luồng ghi.
            return value;
        })
        .sum();
```

Thay `ArrayList` bằng một collection concurrent có thể khắc phục một số race của `add`, nhưng **không khiến callback trở thành pure function** và không biến số lần gọi hoặc thứ tự ghi thành cam kết nghiệp vụ.

### 18.2. `AtomicInteger` không xóa mọi phụ thuộc ẩn

```java
java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

int sum = java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .map(value -> {
            calls.incrementAndGet();
            return value;
        })
        .sum();
```

`AtomicInteger` làm phép tăng bộ đếm nguyên tử, nhưng pipeline vẫn có **tác dụng phụ**. Không nên dùng nó như cách đếm số lần callback “bắt buộc” được thực thi trong mọi kiểu tối ưu, nhất là khi thay pipeline bằng một biểu thức Stream khác.

Khi cần **đếm phần tử**, dùng `count()` hoặc một collector phù hợp, thay vì đếm gián tiếp qua tác dụng phụ:

```java
long count = java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .count();

System.out.println(count); // 1000
```

### 18.3. Không đọc thời gian hoặc random ẩn để quyết định kết quả

```java
// Phản ví dụ: một bước không thuần khiết.
java.util.function.IntUnaryOperator unstable = value ->
        value + (int) (System.nanoTime() & 1L);
```

Nếu yêu cầu cần thời điểm hoặc seed, hãy **đưa chúng thành đầu vào rõ ràng** hoặc cấu hình cho mỗi phần/tác vụ. Với tính ngẫu nhiên trong tính toán song song, phải thiết kế quy tắc seed theo phần tử/partition nếu cần kết quả tái lập, thay vì phụ thuộc lịch chạy thread.

## 19. Lỗi, hủy và tác dụng phụ đã chạy ở các phần khác

Một điểm quan trọng khi kết hợp **song song** với **I/O**: nếu một task ném ngoại lệ, điều đó không chứng minh các task khác **chưa từng thực hiện tác dụng phụ**.

Ví dụ phản diện:

```java
orders.parallelStream()
        .forEach(order -> {
            remotePaymentGateway.charge(order);
        });
```

Đây là đoạn **minh họa nguy cơ**, không có định nghĩa `orders`/`remotePaymentGateway` vì chúng thuộc ứng dụng thực tế. Nếu một lời gọi charge thất bại, các lời gọi khác có thể đã gửi request. Kết thúc bằng ngoại lệ **không tạo rollback toàn cục** cho những tác vụ đã thực thi.

### 19.1. Phân biệt ba bài toán

1. **Tính toán song song thuần khiết:** gộp giá trị trong bộ nhớ, có thể chạy lại nếu đầu vào ổn định và hợp đồng phù hợp.
2. **Tác dụng phụ idempotent:** có thể chạy lại theo một khóa idempotency hoặc giao thức đã thiết kế.
3. **Tác dụng phụ không thể hoàn tác:** thanh toán, email, cập nhật giao dịch bên ngoài… cần cơ chế điều phối, trạng thái bền và xử lý retry/hủy riêng.

`parallelStream` không cung cấp **transaction phân tán**, không tự quyết định chính sách retry và không bảo đảm hủy mọi tác vụ khác ngay khi có lỗi. Nếu yêu cầu nghiệp vụ phụ thuộc những đặc tính này, hãy thiết kế tầng điều phối thích hợp (ví dụ structured task orchestration, hàng đợi công việc, transaction/outbox hoặc giao thức idempotency).

### 19.2. Thiết kế thuận lợi hơn cho kiểm thử

Thay vì gọi gateway trong `map` hoặc `reduce`, có thể:

1. **Tính các quyết định thuần khiết** từ dữ liệu đã chụp.
2. **Xác thực** kết quả và những điều kiện toàn cục.
3. **Thực hiện I/O** ở ranh giới có chính sách retry và ghi nhận rõ ràng.

Điều này không cấm I/O song song, nhưng giúp tách rõ **tính đúng đắn của phép tính** khỏi **tính đúng đắn của giao thức có tác dụng phụ**.

## 20. Khi nào xử lý song song thực sự có lợi?

Một thuật toán đúng về đại số vẫn có thể **chạy chậm hơn** nếu chia quá nhiều phần hoặc chi phí ghép lớn.

Một mô hình đơn giản:

\[
T_{\mathrm{parallel}}
\approx T_{\mathrm{partition}}
+ T_{\mathrm{work}}
+ T_{\mathrm{combine}}
+ T_{\mathrm{coordination}}.
\]

Nếu công việc mỗi phần rất nhỏ, chi phí chia/gộp và điều phối có thể vượt lợi ích chạy nhiều core.

### 20.1. Những yếu tố cần đánh giá

| Yếu tố | Câu hỏi |
|---|---|
| Kích thước nguồn | Có đủ phần tử để chia thành các phần có ích không? |
| Độ nặng của phép tính | Mỗi phần tử cần CPU đáng kể hay chỉ cộng một số? |
| Khả năng chia | `Spliterator` có chia hiệu quả, cân bằng được tải không? |
| Tính độc lập | Có cần đồng bộ hoặc truy cập tài nguyên chung cho mỗi phần tử không? |
| Combiner | Việc gộp kết quả có rẻ hơn phần việc đã phân chia không? |
| Bộ nhớ | Có tạo nhiều bản tóm tắt/container trung gian lớn không? |
| Thứ tự | Pipeline có yêu cầu encounter order hoặc nhiều thao tác trạng thái không? |
| Môi trường | Ứng dụng có đang chia sẻ CPU với nhiều tác vụ khác không? |

### 20.2. Không phải Stream nào cũng chia nhanh

Một `ArrayList` có kích thước xác định thường chia vùng dữ liệu thuận lợi hơn một nguồn phải duyệt từng phần tử mới biết cách chia. Các thao tác stateful như `sorted`, `distinct`, `limit` hoặc `skip` có thể thay đổi chi phí của pipeline, đặc biệt trên ordered parallel stream.

Không nên suy luận tốc độ chỉ từ **số core**. Một phép `sum` rất nhẹ trên dữ liệu nhỏ có thể chậm hơn khi parallel do chi phí task.

### 20.3. Benchmark cần đúng mục tiêu

Với một bài toán thực:

- Kiểm thử **độ đúng** trước khi benchmark.
- Đo trên dữ liệu có kích thước/phân bố đại diện.
- Phân biệt chi phí dựng nguồn, chia, xử lý và gộp.
- Xem thêm cấp phát, GC, tranh chấp và tác động lên những tác vụ khác.
- Benchmark trên JVM có warm-up và phương pháp phù hợp (ví dụ JMH) nếu cần kết quả tin cậy.

**Không tối ưu bằng cách phá luật kết hợp hoặc chuyển phần lõi thuần khiết sang shared mutable state** chỉ để rút số dòng hay thấy CPU bận hơn.

## 21. Kiểm thử luật và ranh giới phân chia

Ta cần kiểm tra **hai loại tính đúng đắn**: luật phép gộp và tính đầy đủ/độc lập của việc chia.

### 21.1. Kiểm tra identity và associativity

```java
java.util.function.BinaryOperator<Integer> plus =
        Integer::sum;

int identity = 0;

for (int a : new int[] { -3, 0, 5 }) {
    if (plus.apply(identity, a) != a
            || plus.apply(a, identity) != a) {
        throw new AssertionError("Sai identity");
    }
}

for (int a : new int[] { -3, 0, 5 }) {
    for (int b : new int[] { 1, 4 }) {
        for (int c : new int[] { -2, 7 }) {
            int left = plus.apply(plus.apply(a, b), c);
            int right = plus.apply(a, plus.apply(b, c));

            if (left != right) {
                throw new AssertionError("Sai associativity");
            }
        }
    }
}
```

Các ví dụ hữu hạn chỉ phát hiện lỗi trên dữ liệu đã thử; muốn khẳng định một tính chất tổng quát còn cần **lập luận về miền dữ liệu và phép toán**.

### 21.2. Kiểm tra luật tương thích của reduction ba tham số

```java
java.util.function.BiFunction<Long, String, Long> addLength =
        (sum, text) -> sum + text.length();

java.util.function.BinaryOperator<Long> combine =
        Long::sum;

for (long current : new long[] { 0L, 3L, 10L }) {
    for (String text : new String[] { "", "a", "hello" }) {
        long lhs = combine.apply(
                current, addLength.apply(0L, text)
        );
        long rhs = addLength.apply(current, text);

        if (lhs != rhs) {
            throw new AssertionError("Sai luật tương thích");
        }
    }
}
```

### 21.3. Kiểm tra nhiều cách chia dữ liệu

Ví dụ tổng bằng `BigInteger` để tránh tràn:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.List;

List<Long> values = Arrays.asList(2L, 3L, 5L, 7L);

BigInteger expected = values.stream()
        .map(BigInteger::valueOf)
        .reduce(BigInteger.ZERO, BigInteger::add);

for (int cut = 0; cut <= values.size(); cut++) {
    List<Long> leftPart = values.subList(0, cut);
    List<Long> rightPart = values.subList(cut, values.size());

    BigInteger left = leftPart.stream()
            .map(BigInteger::valueOf)
            .reduce(BigInteger.ZERO, BigInteger::add);

    BigInteger right = rightPart.stream()
            .map(BigInteger::valueOf)
            .reduce(BigInteger.ZERO, BigInteger::add);

    if (!expected.equals(left.add(right))) {
        throw new AssertionError("Chia sai tại " + cut);
    }
}
```

Ta thử **mọi điểm cắt** của một danh sách nhỏ, bao gồm phần rỗng ở đầu/cuối. `subList` ở đây là **view**, không phải snapshot, nhưng phù hợp với ví dụ vì `values` **không bị sửa trong quá trình kiểm thử**. Trong hệ thống có sửa đồng thời, cần chụp/đồng bộ nguồn theo hợp đồng.

### 21.4. So sánh tuần tự và song song không đủ để chứng minh luật

```java
int seq = values.stream()
        .mapToInt(Long::intValue)
        .sum();

int par = values.parallelStream()
        .mapToInt(Long::intValue)
        .sum();

if (seq != par) {
    throw new AssertionError("Không nhất quán");
}
```

Kết quả bằng nhau trong một lần chạy không bảo đảm một combiner tự viết luôn đúng. Phải kiểm tra **associativity, identity, compatibility** và mọi điều kiện liên quan đến chia, thứ tự, nguồn dữ liệu, tác dụng phụ.

### 21.5. Kiểm thử các tình huống dễ bị bỏ qua

- Nguồn **rỗng**, chỉ có **một phần tử**, số phần tử lẻ.
- Các điểm cắt tại đầu, cuối và giữa dữ liệu.
- Dữ liệu có **khóa trùng**, giá trị cực đại/cực tiểu, giá trị âm.
- Kết quả cần **giữ thứ tự** nhưng nguồn có thể unordered.
- Phần tử ở ranh giới **cửa sổ**, prefix hoặc quan hệ giữa các phần.
- Nguồn bị sửa khi đọc: phải có cơ chế snapshot/đồng bộ, không chỉ mong không ném exception.
- Kết quả **double** phải được đánh giá theo chính sách sai số; không mặc định so sánh bằng nhau từng bit.
- Callback ném lỗi hoặc có I/O: kiểm thử tác dụng phụ đã xảy ra và chính sách retry/hủy.

## 22. Quy trình thiết kế trước khi bấm `parallel()`

1. **Định nghĩa đầu ra.** Cần một giá trị tổng hợp, một Map, một danh sách giữ thứ tự, hay nhiều kết quả prefix/window?
2. **Chọn đơn vị chia.** Phần tử độc lập hay từng khoảng có phụ thuộc ranh giới?
3. **Kiểm tra độ bao phủ.** Không mất, không trùng đơn vị kết quả; xác định cách xử lý vùng overlap.
4. **Xác định snapshot.** Nguồn có thể bị sửa khi đang duyệt không? Ai sở hữu dữ liệu và cơ chế đồng bộ?
5. **Tạo bản tóm tắt đủ thông tin.** Ví dụ `(sum,count)` để tính average; không làm tròn quá sớm.
6. **Định nghĩa combiner.** Có tính kết hợp không? Có identity đúng trên miền dữ liệu không?
7. **Kiểm tra luật tương thích.** Với reduce ba tham số, accumulator có ghép được với kết quả từng phần không?
8. **Xem xét thứ tự.** Nếu không giao hoán, encounter order có được bảo toàn không? Nếu unordered, có cần thay thuật toán?
9. **Cô lập tác dụng phụ.** Không ghi I/O hoặc sửa trạng thái ngoài trong accumulator nếu công việc đó phụ thuộc đúng số lần gọi.
10. **Chọn API.** `reduce` cho giá trị; `collect` cho container; `parallelPrefix` cho scan; thuật toán nhiều giai đoạn khi có phụ thuộc toàn cục.
11. **Kiểm thử luật và ca biên.** Chạy nhiều cách cắt và so sánh tuần tự/song song; kiểm tra lỗi/tràn.
12. **Benchmark.** Chỉ bật parallel ở nơi lợi ích lớn hơn chi phí điều phối, chia và gộp.

### 22.1. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Kết quả đổi khi chạy parallel | Phép gộp không kết hợp, identity/combiner sai | Test luật và các cách nhóm |
| Tổng lớn hơn dự kiến | Phần tử bị xử lý hai lần; overlap không loại trừ | Kiểm tra coverage và ownership của phần |
| Tổng nhỏ hơn dự kiến | Bỏ phần; combiner vứt một vế | Test mọi điểm cắt, kiểm tra combiner |
| Danh sách bị trùng/lộn xộn | Shared mutable accumulator, nhầm order | Dùng collector đúng và kiểm tra encounter order |
| Trung bình sai | Gộp trung bình nhóm không trọng số | Gộp `sum+count` rồi mới chia |
| Kết quả `double` lệch vài chữ số | Làm tròn theo thứ tự nhóm khác | Xác định sai số hoặc phép cộng chuyên biệt |
| Đọc không nhất quán | Nguồn mutable bị sửa trong lúc duyệt | Snapshot/đồng bộ có hợp đồng rõ |
| Parallel chậm hơn | Chia/gộp nhiều, data nhỏ, tranh chấp | Benchmark và cân chỉnh granularity |

## 23. Bài tập tự kiểm tra

**Câu 1.** Phân biệt concurrency và parallelism. Vì sao một thuật toán được chạy trên nhiều thread chưa đủ để khẳng định kết quả đúng?

**Câu 2.** Phát biểu tính kết hợp và phần tử đơn vị. Phép cộng và phép trừ khác nhau ở đâu khi đưa vào `reduce`?

**Câu 3.** Một tập gồm `[2,3,5,7]` được chia thành `[2,3,5]` và `[5,7]`. Kết quả tính tổng sai ở điểm nào dù phép cộng kết hợp?

**Câu 4.** Giải thích vì sao tính giao hoán không phải điều kiện bắt buộc với reduction của một ordered stream. Cho ví dụ phép toán kết hợp nhưng không giao hoán.

**Câu 5.** Với `Stream<String>`, hãy viết identity, accumulator và combiner cho dạng `reduce` ba tham số tính tổng độ dài `long`.

**Câu 6.** Viết luật tương thích giữa `accumulator` và `combiner` khi dùng `reduce(identity,accumulator,combiner)`.

**Câu 7.** Một combiner trả `left` và bỏ `right`. Vì sao kết quả tuần tự có thể chưa bộc lộ lỗi nhưng parallel sai?

**Câu 8.** Tính trung bình `[10,20,100]` bằng cách chia `[10,20]` và `[100]`. Vì sao trung bình của hai trung bình không đúng? Hãy nêu bản tóm tắt phù hợp.

**Câu 9.** Vì sao phép cộng `double` có thể cho kết quả khác khi đổi cách nhóm? Hãy đưa ra bộ ba số minh họa.

**Câu 10.** Một `ArrayList` được dùng làm identity của `reduce`, accumulator gọi `add`. Vì sao sai? Nên dùng API nào để tạo danh sách trong parallel stream?

**Câu 11.** `Spliterator.trySplit()` có bắt buộc trả một nửa nguồn dữ liệu không? `ORDERED` và `CONCURRENT` nói điều gì?

**Câu 12.** Vì sao một thuật toán prefix sum hoặc cửa sổ trượt cần xử lý ranh giới khác với phép tổng độc lập?

**Câu 13.** Nếu nguồn là `HashSet` unordered và reducer nối chuỗi, có nên cam kết một chuỗi theo thứ tự cụ thể không? Làm gì nếu thứ tự rất quan trọng?

**Câu 14.** Việc thêm một `AtomicInteger` đếm callback có khiến pipeline `map` trở thành pure function không? Tại sao?

**Câu 15.** Vì sao `List.copyOf(source)` không tự giải quyết mọi vấn đề nếu một luồng khác sửa `source` đúng lúc đang sao chép?

**Câu 16.** Tại sao exception trong một tác vụ `parallelStream().forEach(order -> charge(order))` không có nghĩa toàn bộ tác vụ đã được rollback?

**Câu 17.** Khi nào nên tránh `parallelStream` dù phép gộp đúng luật? Nêu ít nhất ba yếu tố hiệu năng.

**Câu 18.** Thiết kế kế hoạch kiểm thử cho một reducer tự viết: ngoài so sánh một lần kết quả tuần tự/song song, cần kiểm tra thêm những gì?

<details>
<summary>Đáp án gợi ý</summary>

1. Concurrency là các tác vụ tiến triển chồng lấn/được điều phối cùng nhau; parallelism là thực thi thực sự cùng lúc trên nhiều đơn vị xử lý. Muốn đúng còn cần dữ liệu chia đủ, không trùng và phép gộp đúng luật.
2. Kết hợp: `(a⊕b)⊕c=a⊕(b⊕c)`; identity `e⊕a=a⊕e=a`. Cộng với 0 phù hợp; trừ không kết hợp và 0 không phải identity trái.
3. Phần tử `5` bị tính hai lần. Phép gộp đúng không bù được cách chia sai.
4. Nối chuỗi có tính kết hợp nhưng không giao hoán; ordered stream có thể giữ encounter order logic khi kết hợp kết quả từng phần.
5. `identity=0L`, `accumulator=(sum,text)->sum+text.length()`, `combiner=Long::sum`, với miền số không làm sai tổng nghiệp vụ.
6. `combine(u,accumulate(identity,t)) == accumulate(u,t)`; thêm một phần tử trực tiếp phải tương đương tạo phần riêng rồi ghép.
7. Khi chạy tuần tự, combiner có thể không được dùng theo cách bộc lộ sai; khi có nhiều phần, kết quả phía phải bị mất.
8. Vì hai nhóm có kích thước khác nhau. Gộp `(sum,count)`: `(30,2)+(100,1)=(130,3)`, rồi chia `130/3`.
9. Làm tròn IEEE 754 khiến phép cộng double không kết hợp chính xác; ví dụ `1e16`, `-1e16`, `1.0` cho hai cách nhóm có thể ra 1 và 0.
10. `reduce` yêu cầu gộp giá trị với identity thích hợp, không phải dùng chung một object mutable để sửa; dùng `collect` với supplier tạo container mới.
11. Không. `trySplit()` có thể trả null/chia theo chiến lược nguồn; `ORDERED` nói về encounter order, `CONCURRENT` nói về khả năng hỗ trợ thay đổi đồng thời theo hợp đồng nguồn, không hứa snapshot.
12. Prefix cần biết tổng các phần trước; cửa sổ cần phần tử sát ranh giới. Có thể dùng scan nhiều giai đoạn hoặc overlap có quyền xuất kết quả rõ.
13. Không. Cần chọn nguồn có thứ tự hoặc sắp xếp rõ ràng, đồng thời dùng phép gộp giữ thứ tự logic.
14. Không. Atomic bảo đảm tính nguyên tử của bộ đếm nhưng vẫn là tác dụng phụ và phụ thuộc cách thực thi.
15. Nếu nguồn bị sửa khi copy, quá trình chụp không tự tạo snapshot nhất quán. Cần đồng bộ, phiên bản dữ liệu hoặc API snapshot của nguồn.
16. Các tác vụ khác có thể đã thực hiện charge. Parallel Stream không cung cấp transaction hoặc rollback phân tán; cần idempotency/điều phối I/O riêng.
17. Ví dụ dữ liệu nhỏ, công việc mỗi phần tử quá nhẹ, nguồn khó chia, combiner đắt, tranh chấp bộ nhớ hoặc yêu cầu giữ thứ tự cao.
18. Kiểm tra identity hai phía, associativity, luật tương thích, nguồn rỗng, mọi điểm cắt trên mẫu nhỏ, tràn số, thứ tự, dữ liệu mutable/đồng thời và chính sách lỗi/tác dụng phụ.

</details>

## Ghi nhớ

- **Phép gộp có tính kết hợp** cho phép đổi cách nhóm; **identity đúng** cho phép dùng các phần rỗng và khởi tạo nhiều kết quả từng phần.
- **Chia dữ liệu đúng** đòi hỏi đầy đủ, không trùng đơn vị kết quả, nguồn ổn định theo hợp đồng và xử lý đúng ranh giới hoặc thứ tự khi thuật toán cần.
- **Giao hoán không bắt buộc cho mọi ordered reduction**; nhưng khi nguồn/collector unordered, một phép gộp nhạy thứ tự có thể không cho ý nghĩa xác định.
- `reduce` ba tham số đòi hỏi **accumulator và combiner tương thích**; `collect` thích hợp hơn khi xây container mutable có supplier riêng.
- **Đúng luật trên toán học chưa chắc đúng với kiểu số máy**: `double` làm tròn theo cách nhóm và `int` có thể tràn so với tổng nghiệp vụ.
- **Không dùng shared mutable state, I/O hoặc dữ liệu đang bị sửa trái hợp đồng** trong callback chỉ vì pipeline dùng `parallel()`.
- **Chọn đúng bản tóm tắt và thuật toán**: trung bình cần `(sum,count)`; prefix/window/top-k cần xét dữ liệu biên hoặc nhiều giai đoạn.
- **Kiểm thử luật trước, benchmark sau**. Song song chỉ hữu ích khi lợi ích thực tế vượt chi phí chia, điều phối và gộp.
