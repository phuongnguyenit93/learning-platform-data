# Khi nào dùng đệ quy, phép gấp hoặc vòng lặp để dễ hiểu hơn

Một danh sách có 100 số cần tính tổng; một cây thư mục có hàng nghìn thư mục con cần thống kê; một luồng dữ liệu phải dừng khi gặp sản phẩm không hợp lệ. Cả ba bài toán đều có thể dẫn tới câu hỏi: **nên viết đệ quy (*recursion*), dùng phép gấp (*fold/reduce*) hay một vòng lặp?**

Trong lập trình hàm, đệ quy thường thay thế vòng lặp để mô tả việc xử lý một cấu trúc theo **cơ sở và bước quy nạp**. Fold làm rõ một **mẫu kết hợp lặp lại** bằng cách tách cơ chế duyệt khỏi phép tổng hợp. Vòng lặp lại có thể rất thích hợp trong một chương trình theo phong cách hàm: một biến tích lũy được thay đổi **cục bộ, không bị lộ ra ngoài** không nhất thiết làm hàm có tác dụng phụ quan sát được.

Không có công thức “functional = dùng đệ quy ở mọi nơi” hoặc “fold luôn gọn và nhanh hơn loop”. Ba cách thể hiện **những ý tưởng khác nhau**, với chi phí stack, heap, độ rõ ràng của control flow và khả năng xử lý lỗi khác nhau.

Bài thuộc chương **Đệ quy** của module **`FUNCTIONAL_PROGRAMMING`**. Nội dung đặt đệ quy vào bức tranh lớn của *pure function*, dữ liệu bất biến, hàm bậc cao, hợp thành, suy luận về tác dụng phụ và các phép biến đổi trên ngữ cảnh như Functor/Monad. Ví dụ chính sử dụng **Java 17**; một số đoạn Haskell ngắn dùng để làm rõ luật fold và đánh đổi với lazy evaluation.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Đọc một lời gọi đệ quy qua **base case**, **recursive case**, **độ đo tiến triển** và bất biến.
- Phân biệt đệ quy theo **đầu vào tuyến tính** với đệ quy theo **cấu trúc cây hoặc đồ thị**.
- Giải thích độ phức tạp thời gian, **call stack** và khi nào có nguy cơ `StackOverflowError`.
- Phân biệt **đệ quy đuôi** (*tail recursion*) với đệ quy không ở vị trí đuôi; hiểu vì sao **Java 17 không bảo đảm tối ưu hóa tail call**.
- Đọc một phép `foldLeft` hoặc `foldRight` thành “giá trị ban đầu + phép kết hợp + thứ tự duyệt”.
- Sử dụng `Stream.reduce`, `mapToLong` và `anyMatch` đúng hợp đồng, không hiểu nhầm reduction với short-circuit.
- Viết vòng lặp có biến tích lũy **nằm hoàn toàn trong hàm**, trả về giá trị bất biến hoặc kết quả primitive.
- Chọn đệ quy khi hình dạng dữ liệu mang tính đệ quy; chọn fold khi đang tổng hợp giá trị theo một phép kết hợp; chọn loop khi cần hiệu năng ổn định hoặc control flow rõ.
- Biểu diễn thống kê một cây thư mục bằng **đệ quy trực tiếp**, **structural fold** và **vòng lặp dùng stack tường minh**.
- Giải thích vì sao xử lý **cây** khác xử lý **đồ thị có chu trình** và vì sao phải xác định ý nghĩa của các node được tham chiếu nhiều lần.
- Kiểm tra sự tương đương giữa ba cách triển khai bằng unit test và các luật tổng hợp.
- Nhận diện bẫy `Math.addExact`, số âm, associativity, overflow, dữ liệu mutable, nguồn Stream lazy, ngoại lệ và side effect trong callback.
- Đề xuất lựa chọn thực tế dựa trên **độ rõ, yêu cầu dừng sớm, quy mô dữ liệu, giới hạn JVM và yêu cầu nhóm phát triển**.

## 2. Cùng một bài toán, ba cách biểu diễn

Giả sử danh sách chỉ chứa những số `long` **không âm**:

```text
[10, 20, 30]
```

Mục tiêu:

\[
sum([10,20,30])=60
\]

Ta có thể dùng:

- **Đệ quy:** Tổng của danh sách = phần tử đầu + tổng phần còn lại.
- **Fold:** Bắt đầu từ 0, lần lượt kết hợp mỗi phần tử bằng phép cộng.
- **Loop:** Duyệt từng phần tử và cập nhật biến tích lũy local.

Cả ba có thể trả `60`, nhưng khác nhau ở cách **diễn đạt cấu trúc và tổ chức trạng thái trung gian**.

| Cách | Tâm điểm ý tưởng | Trạng thái tiến triển | Rủi ro chính |
| --- | --- | --- | --- |
| Đệ quy | Bài toán nhỏ hơn cùng dạng | Call stack và các tham số | Stack sâu, khó quan sát nếu thiếu base case |
| Fold/reduce | Áp dụng một phép gộp lên cấu trúc | Accumulator theo API fold | Dùng phép gộp sai luật, che thứ tự hoặc lỗi |
| Loop | Thực hiện từng bước tường minh | Biến local, chỉ số, stack/queue | Mutation rò ra ngoài hoặc điều kiện lặp sai |

**Một thiết kế tốt không được quyết định chỉ bằng số dòng.** Một hàm đệ quy ba dòng vẫn có thể không an toàn với một triệu phần tử; một loop mười dòng có thể dễ review hơn một pipeline fold lồng nhiều callback.

## 3. Đệ quy là giải bài toán qua bài toán nhỏ hơn

Ví dụ định nghĩa toán học:

\[
sum([])=0
\]

\[
sum(x::xs)=x+sum(xs)
\]

Hai thành phần:

1. **Base case:** khi danh sách rỗng thì dừng và trả 0.
2. **Recursive case:** tách một phần tử và giải bài toán trên phần còn lại.

### 3.1. Dấu vết lời gọi

```text
sum([10,20,30])
  = 10 + sum([20,30])
  = 10 + 20 + sum([30])
  = 10 + 20 + 30 + sum([])
  = 10 + 20 + 30 + 0
  = 60
```

Đây là cách suy luận rất gần **quy nạp theo chiều dài danh sách**: nếu ta biết cách giải danh sách ngắn hơn, ta giải được danh sách hiện tại.

### 3.2. Ba câu hỏi để kiểm tra lời gọi đệ quy

- **Dừng ở đâu?** Có base case bao phủ tất cả trạng thái kết thúc hợp lệ không?
- **Tiến triển ra sao?** Mỗi lần gọi có làm giảm một độ đo hữu hạn, ví dụ `remainingItems`, `depth` hoặc độ lớn của cây con?
- **Kết quả ghép thế nào?** Kết quả bài toán nhỏ hơn có được ghép đúng để cho kết quả bài toán lớn không?

Nếu không chứng minh được một độ đo giảm nghiêm ngặt đến base case, mã có thể lặp vô hạn hoặc gây `StackOverflowError`.

### 3.3. Đừng tạo bản sao danh sách sau mỗi bước nếu không cần

Ví dụ này kém hiệu quả:

```java
// Phác họa không khuyến nghị cho ArrayList lớn.
static long slowSum(List<Long> xs) {
    if (xs.isEmpty()) {
        return 0L;
    }

    return Math.addExact(
            xs.get(0),
            slowSum(new java.util.ArrayList<>(
                    xs.subList(1, xs.size())
            ))
    );
}
```

Ở mỗi cấp, tạo một bản sao danh sách gần như toàn bộ phần còn lại: tổng chi phí sao chép có thể lên tới `O(n²)`. Đệ quy không tự gây ra chi phí đó; chính **lựa chọn biểu diễn và sao chép** gây ra.

Dùng một chỉ số `index` trên danh sách hỗ trợ truy cập ngẫu nhiên, hoặc một cấu trúc có thao tác lấy phần đuôi hiệu quả, sẽ khác về chi phí. Với `LinkedList`, `get(index)` lại có chi phí truy cập khác; **đừng giả định mọi `List` có `get(i)` là `O(1)`**.

## 4. Đệ quy và call stack của JVM

Một lời gọi thường tạo một **stack frame** chứa trạng thái thực thi. Khi đệ quy gọi tiếp, nhiều frame còn tồn tại cho đến khi kết quả được trả ngược lên.

```mermaid
flowchart TD
    A["sum(0): chờ sum(1)"] --> B["sum(1): chờ sum(2)"]
    B --> C["sum(2): chờ sum(3)"]
    C --> D["sum(3): base case = 0"]
    D --> E["Trả kết quả ngược từng frame"]
```

Với danh sách dài `n`, cách đệ quy tuyến tính có thể cần **`O(n)` frame**. Độ sâu tối đa mà JVM chịu được còn phụ thuộc stack size, kích thước frame, tối ưu JIT và môi trường chạy; không có một ngưỡng `n` cố định an toàn trên mọi máy.

### 4.1. `StackOverflowError` không giống một lỗi dữ liệu bình thường

Nếu dữ liệu có độ sâu không được giới hạn và đệ quy vượt khả năng stack, JVM có thể ném `StackOverflowError`.

Không nên xây chiến lược vận hành như:

```java
// Không khuyến nghị.
try {
    return summarizeRecursively(root);
} catch (StackOverflowError exhausted) {
    return fallbackValue;
}
```

vì sau khi stack cạn, chương trình đang ở tình trạng tài nguyên nghiêm trọng, và một giá trị fallback có thể che mất việc xử lý chưa hoàn tất.

Nếu dữ liệu có thể rất sâu, hãy **đổi thuật toán** sang loop với stack tường minh, xử lý theo chunk hoặc một cấu trúc phù hợp; có thể thêm giới hạn depth theo yêu cầu domain. Tăng stack size JVM chỉ là một biện pháp vận hành có giới hạn, không phải một lời bảo đảm thuật toán đã ổn định với input tùy ý.

## 5. Đệ quy đuôi là gì?

Một lời gọi đệ quy là **tail call** nếu kết quả của lời gọi đó được trả về trực tiếp, không còn phép tính nào phải làm sau khi lời gọi trả về.

Không phải tail recursion:

```java
return Math.addExact(
        values.get(index),
        sumAt(values, index + 1)
);
```

Sau khi `sumAt` trả về, caller còn phải **cộng phần tử hiện tại**. Frame caller cần giữ chỗ cho phép cộng.

Một cách đệ quy đuôi dùng accumulator:

```java
static long sumTail(
        List<Long> values,
        int index,
        long accumulator
) {
    if (index == values.size()) {
        return accumulator;
    }

    long next = Math.addExact(
            accumulator,
            values.get(index)
    );

    return sumTail(values, index + 1, next);
}
```

Lời gọi `sumTail(...)` là hành động cuối cùng.

### 5.1. Tail recursion không bảo đảm tiết kiệm stack trong Java 17

Một số compiler/ngôn ngữ có **tail-call optimization** (TCO) hoặc kiểm tra tail recursion. **Java 17 và JVM thông thường không bảo đảm TCO** cho lời gọi đệ quy này.

Vì vậy, chỉ chuyển:

```text
sum(index) = item + sum(index+1)
```

thành:

```text
sumTail(index, accumulator)
```

**không đủ để kết luận** một triệu phần tử có thể xử lý mà không vượt stack.

Với Java, loop thường là lựa chọn rõ ràng nếu mục tiêu của tail recursion chỉ là tối ưu một vòng duyệt tuyến tính sâu.

### 5.2. Khi nào tail recursion vẫn hữu ích?

- Khi học phép biến đổi từ **trạng thái tiến triển** sang accumulator.
- Trong ngôn ngữ/công cụ có hợp đồng tối ưu tail call rõ.
- Khi một bài toán có độ sâu đã được giới hạn.
- Khi cần suy luận cách chuyển thuật toán sang vòng lặp.

Nhưng không nên chọn nó chỉ vì tên gọi “tail” mà bỏ qua rủi ro stack thực tế.

## 6. Fold: biến cấu trúc lặp lại thành một phép gấp

`Fold` có thể được hiểu là một mẫu tính:

\[
foldLeft(z,[x_1,x_2,\ldots,x_n],f)
=
f(\ldots f(f(z,x_1),x_2)\ldots,x_n)
\]

Trong đó:

- `z` là giá trị ban đầu, hay **identity** nếu đang gấp theo Monoid.
- `f` là phép kết hợp từ **accumulator** và **phần tử**.
- Danh sách quyết định thứ tự các phần tử được tiêu thụ.

Ví dụ:

```text
z = 0
f(acc, x) = acc + x

start: 0
after 10: 10
after 20: 30
after 30: 60
```

`Fold` hữu ích vì nó tách:

- **Cách duyệt** cấu trúc.
- **Cách tổng hợp** kết quả.

Trong lập trình hàm, đây là cách tóm gọn mẫu đệ quy trên danh sách hoặc cây. Nhưng **không phải mọi đệ quy đều có thể biến thành một fold đơn giản mà vẫn giữ toàn bộ control flow mong muốn**.

## 7. `foldLeft` và `foldRight` khác nhau ở đâu?

Đây là hai hướng kết hợp cần phân biệt:

### 7.1. Fold trái

```text
foldLeft(z, [a,b,c], f)
    = f(f(f(z,a),b),c)
```

### 7.2. Fold phải

```text
foldRight(z, [a,b,c], f)
    = f(a,f(b,f(c,z)))
```

Hai hình dạng khác nhau, và với phép kết hợp **không kết hợp** hoặc có ý nghĩa thứ tự, kết quả có thể khác.

Ví dụ phép trừ:

```text
foldLeft(0, [2,3], subtract):
    (0 - 2) - 3 = -5

foldRight(0, [2,3], subtract):
    2 - (3 - 0) = -1
```

### 7.3. Đừng đọc mọi `Stream.reduce` là một `foldLeft` chặt

Với một stream tuần tự có encounter order, phép reduce thường dễ được hiểu như việc gộp lần lượt. Tuy nhiên, **hợp đồng của `Stream.reduce` nhấn mạnh tính kết hợp** để thư viện có thể kết hợp các phần kết quả, nhất là với parallel stream.

Đừng dựa vào việc một biểu thức reduce **bắt buộc thực hiện theo dấu ngoặc trái** trên mọi chế độ chạy. Nếu thứ tự từng bước là thành phần của nghĩa nghiệp vụ, hãy chọn API/thuật toán có hợp đồng thứ tự rõ và đừng parallelize một phép toán không kết hợp.

### 7.4. Haskell `foldr` và lazy evaluation

Trong Haskell, cách viết:

```haskell
import Data.List (foldl')

sumRec :: [Integer] -> Integer
sumRec []     = 0
sumRec (x:xs) = x + sumRec xs

sumFold :: [Integer] -> Integer
sumFold = foldl' (+) 0

anyTrue :: [Bool] -> Bool
anyTrue = foldr (||) False
```

`foldl'` là fold trái strict hơn, thường tốt cho accumulator số học dài. `foldr` trong ngôn ngữ lazy có thể xử lý một số cấu trúc vô hạn khi hàm kết hợp **không cần đánh giá đối số còn lại**.

Ví dụ khái niệm:

```haskell
foldr (||) False (True : repeat False)
-- True
```

Vì `(||)` có thể trả `True` mà không cần xem phần đuôi vô hạn.

**Không chuyển kết luận này trực tiếp sang Java `Stream.reduce`.** Java có ngữ nghĩa strict/lazy và hợp đồng terminal operations khác. Nếu muốn dừng khi gặp điều kiện đầu tiên, `anyMatch` hoặc loop với `return` thường phù hợp hơn.

## 8. Vòng lặp không tự mâu thuẫn với lập trình hàm

Một hàm Java:

```java
static long sumLoop(List<Long> values) {
    long accumulator = 0L;

    for (long value : values) {
        accumulator = Math.addExact(
                accumulator, value
        );
    }

    return accumulator;
}
```

có một biến local mutable, nhưng caller **không thể truy cập hoặc sửa biến đó**, và hàm không thay đổi collection đầu vào.

Với nguồn dữ liệu bất biến, mỗi phần tử có ngữ nghĩa giá trị ổn định và phép tính không phụ thuộc trạng thái ngoài, hàm có thể được xem là **thuần theo ngữ nghĩa quan sát đầu vào/đầu ra** trong miền đã công bố.

### 8.1. Phân biệt hai loại mutation

| Mutation | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Cục bộ, không lộ tham chiếu** | `long accumulator` bên trong hàm | Thường kiểm soát được, vẫn phải kiểm tra kết quả |
| **Thay object được chia sẻ** | `inputList.add(...)` hoặc sửa `static total` | Caller/luồng khác có thể quan sát tác dụng phụ |

Hàm thuần không có nghĩa **CPU tuyệt đối không ghi lên vùng nhớ nào**. Nó nói đến **kết quả có thể suy luận theo giá trị, không có effect có thể quan sát ngoài hợp đồng**.

### 8.2. “Mutable builder, immutable result” là một mẫu hữu ích

Khi cần dựng danh sách:

```java
static List<String> uppercaseCopy(
        List<String> source
) {
    var result = new java.util.ArrayList<String>();

    for (String value : source) {
        result.add(value.toUpperCase(
                java.util.Locale.ROOT
        ));
    }

    return List.copyOf(result);
}
```

Danh sách `result` chỉ được tạo và sửa **bên trong hàm**, rồi trả một snapshot không sửa được ở cấp container. Vì `String` bất biến và source không bị thay, kiểu API này có hợp đồng giá trị rõ.

Nếu danh sách chứa phần tử mutable, `List.copyOf` **không deep-copy từng phần tử**. Đó là vấn đề mô hình dữ liệu, không phải chuyện loop hay recursion.

## 9. Bảng quyết định ban đầu

| Tình huống | Lựa chọn nên xem xét trước | Vì sao |
| --- | --- | --- |
| Tính tổng một danh sách dài | Fold/reduce hoặc loop | Mẫu gộp tuyến tính, tránh stack sâu |
| Tính tổng đơn giản trong Java | `mapToLong(...).reduce(...)` hoặc loop | Ý nghĩa gộp rõ, lựa chọn theo hiệu năng/đọc hiểu |
| Xử lý cây có độ sâu nhỏ, cấu trúc rõ | Đệ quy | Code tương ứng với các node con |
| Biến một cây thành một giá trị tổng hợp | Structural fold trên cây | Tách traversal khỏi cách kết hợp |
| Cây có thể sâu hàng chục nghìn cấp | Loop với `Deque` | Không phụ thuộc call stack JVM |
| Đồ thị có chu trình | Loop/DFS/BFS với `visited`, hoặc đệ quy có quản lý chu trình | Cần chính sách tránh lặp vô hạn |
| Tìm phần tử đầu thỏa điều kiện | `anyMatch`/`findFirst` hoặc loop | Dừng sớm có hợp đồng rõ |
| Thu thập mọi lỗi validation độc lập | Validation/applicative hoặc loop tích lũy | Fold fail-fast không tự tích lũy |
| Ghép trạng thái nhiều bước có I/O | Điều phối tường minh | Transaction, retry và cancellation cần quyền sở hữu rõ |
| Thuật toán chia để trị | Đệ quy nếu depth được khống chế | Hình dạng thuật toán dễ thấy |

Bảng chỉ là **điểm xuất phát**. Ta vẫn phải xem kích thước input, luật gộp, dữ liệu mutable, thời điểm thực thi và yêu cầu nghiệp vụ.

## 10. Một ví dụ xuyên suốt: danh sách và cây thư mục

Ta sẽ viết một chương trình Java 17 với **hai nhóm dữ liệu**:

1. `Numbers`: danh sách `long` không âm, có thể tính tổng bằng ba cách.
2. `Entry`: cây gồm `Document` và `Folder`, thống kê số file, số thư mục và tổng byte bằng:
   - Đệ quy trực tiếp.
   - **Structural fold** trên cây.
   - Loop duyệt với một `Deque<Entry>`.

Ngoài ra, ta duyệt cây theo **pre-order** để trả đường dẫn bằng đệ quy và loop, cho thấy việc bảo toàn thứ tự không thể bị bỏ qua như khi cộng các số.

Các đầu vào được mô hình hóa bằng record bất biến và snapshot của `List`. Không có đọc file thật hay truy vấn hệ điều hành trong lõi.

### 10.1. Mô hình cây

```mermaid
flowchart TD
    R["Folder: root"] --> A["Document: README.md | 12 B"]
    R --> S["Folder: src"]
    R --> E["Folder: empty"]
    S --> B["Document: App.java | 20 B"]
    S --> C["Document: Config.java | 8 B"]
```

Từ cấu trúc này:

```text
documents = 3
folders   = 3  // root, src, empty
totalBytes = 40
```

Đường duyệt pre-order:

```text
root
root/README.md
root/src
root/src/App.java
root/src/Config.java
root/empty
```

**Hợp đồng:** đây là một **cây hữu hạn, không có chu trình**. Hai tham chiếu tới cùng một node con nếu được gắn ở hai nhánh khác nhau sẽ được tính **theo hai lần xuất hiện trong cây traversal**, không phải đếm object identity duy nhất như một đồ thị.

## 11. Chương trình Java 17 đầy đủ

Lưu toàn bộ chương trình dưới đây vào tệp `RecursionFoldLoopDemo.java`. Các kiểu được đặt lồng bên trong class để ví dụ tự chứa. Cả ba phép tính tổng danh sách đều dùng `Math.addExact` và giả định `Numbers` chỉ có giá trị không âm.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;
import java.util.Objects;
import java.util.function.BiFunction;
import java.util.function.Function;

public final class RecursionFoldLoopDemo {

    private RecursionFoldLoopDemo() {}

    // =========================================================
    // 1. Input dữ liệu danh sách có hợp đồng bất biến.
    // =========================================================

    public record Numbers(List<Long> values) {
        public Numbers {
            Objects.requireNonNull(values, "values");
            values = List.copyOf(values);

            for (long value : values) {
                if (value < 0L) {
                    throw new IllegalArgumentException(
                            "Numbers must be non-negative"
                    );
                }
            }
        }
    }

    // Đệ quy theo vị trí (không copy danh sách).
    public static long sumRecursive(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");
        return sumAt(numbers.values(), 0);
    }

    private static long sumAt(
            List<Long> values,
            int index
    ) {
        if (index == values.size()) {
            return 0L;
        }

        return Math.addExact(
                values.get(index),
                sumAt(values, index + 1)
        );
    }

    // Tail-recursive về hình dạng, nhưng Java không
    // bảo đảm tối ưu tail call.
    public static long sumTailRecursive(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");

        return sumTailAt(
                numbers.values(),
                0,
                0L
        );
    }

    private static long sumTailAt(
            List<Long> values,
            int index,
            long accumulator
    ) {
        if (index == values.size()) {
            return accumulator;
        }

        long next = Math.addExact(
                accumulator,
                values.get(index)
        );

        return sumTailAt(
                values,
                index + 1,
                next
        );
    }

    // Fold/reduce. Do miền số không âm,
    // phép cộng chính xác có luật phù hợp nếu
    // tổng không vượt Long.MAX_VALUE.
    public static long sumFold(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");

        return numbers.values().stream()
                .mapToLong(Long::longValue)
                .reduce(0L, Math::addExact);
    }

    // Vòng lặp và accumulator cục bộ.
    public static long sumLoop(Numbers numbers) {
        Objects.requireNonNull(numbers, "numbers");
        long total = 0L;

        for (long value : numbers.values()) {
            total = Math.addExact(total, value);
        }

        return total;
    }

    // Dừng sớm: có giá trị nào vượt threshold?
    public static boolean anyAboveLoop(
            Numbers numbers,
            long threshold
    ) {
        Objects.requireNonNull(numbers, "numbers");

        for (long value : numbers.values()) {
            if (value > threshold) {
                return true;
            }
        }

        return false;
    }

    public static boolean anyAboveStream(
            Numbers numbers,
            long threshold
    ) {
        Objects.requireNonNull(numbers, "numbers");

        return numbers.values().stream()
                .mapToLong(Long::longValue)
                .anyMatch(value -> value > threshold);
    }

    // =========================================================
    // 2. Tree data model: chỉ có Document và Folder.
    // =========================================================

    public sealed interface Entry
            permits Document, Folder {
        String name();
    }

    private static void validateName(String name) {
        Objects.requireNonNull(name, "name");

        if (name.isBlank()
                || name.equals(".")
                || name.equals("..")
                || name.contains("/")
                || name.contains("\\")) {
            throw new IllegalArgumentException(
                    "Invalid entry name"
            );
        }
    }

    public record Document(
            String name,
            long bytes
    ) implements Entry {
        public Document {
            validateName(name);

            if (bytes < 0L) {
                throw new IllegalArgumentException(
                        "Negative document size"
                );
            }
        }
    }

    public record Folder(
            String name,
            List<Entry> children
    ) implements Entry {
        public Folder {
            validateName(name);
            Objects.requireNonNull(children, "children");
            children = List.copyOf(children);
        }
    }

    // Ba thông số đều không âm.
    public record Summary(
            long documents,
            long folders,
            long bytes
    ) {
        public Summary {
            if (documents < 0L
                    || folders < 0L
                    || bytes < 0L) {
                throw new IllegalArgumentException(
                        "Negative summary"
                );
            }
        }

        public static Summary zero() {
            return new Summary(0L, 0L, 0L);
        }

        public Summary plus(Summary other) {
            Objects.requireNonNull(other, "other");

            return new Summary(
                    Math.addExact(
                            documents, other.documents
                    ),
                    Math.addExact(
                            folders, other.folders
                    ),
                    Math.addExact(
                            bytes, other.bytes
                    )
            );
        }
    }

    // =========================================================
    // 3. Cách 1: đệ quy trực tiếp theo Entry.
    // =========================================================

    public static Summary summarizeRecursive(
            Entry entry
    ) {
        Objects.requireNonNull(entry, "entry");

        if (entry instanceof Document document) {
            return new Summary(
                    1L, 0L, document.bytes()
            );
        }

        Folder folder = (Folder) entry;
        Summary total = new Summary(0L, 1L, 0L);

        for (Entry child : folder.children()) {
            total = total.plus(
                    summarizeRecursive(child)
            );
        }

        return total;
    }

    // =========================================================
    // 4. Cách 2: generic structural fold trên cây.
    // =========================================================

    public static <R> R foldEntry(
            Entry entry,
            Function<Document, R> onDocument,
            BiFunction<Folder, List<R>, R> onFolder
    ) {
        Objects.requireNonNull(entry, "entry");
        Objects.requireNonNull(onDocument, "onDocument");
        Objects.requireNonNull(onFolder, "onFolder");

        if (entry instanceof Document document) {
            return Objects.requireNonNull(
                    onDocument.apply(document),
                    "onDocument returned null"
            );
        }

        Folder folder = (Folder) entry;
        List<R> results = new ArrayList<>();

        for (Entry child : folder.children()) {
            results.add(
                    foldEntry(child, onDocument, onFolder)
            );
        }

        return Objects.requireNonNull(
                onFolder.apply(
                        folder,
                        List.copyOf(results)
                ),
                "onFolder returned null"
        );
    }

    public static Summary summarizeFold(Entry entry) {
        return RecursionFoldLoopDemo.<Summary>foldEntry(
                entry,
                doc -> new Summary(
                        1L, 0L, doc.bytes()
                ),
                (folder, childSummaries) -> {
                    Summary total = new Summary(
                            0L, 1L, 0L
                    );

                    for (Summary child : childSummaries) {
                        total = total.plus(child);
                    }

                    return total;
                }
        );
    }

    // =========================================================
    // 5. Cách 3: stack tường minh và vòng lặp.
    // =========================================================

    public static Summary summarizeLoop(
            Entry root
    ) {
        Objects.requireNonNull(root, "root");

        Deque<Entry> pending = new ArrayDeque<>();
        pending.push(root);

        Summary total = Summary.zero();

        while (!pending.isEmpty()) {
            Entry entry = pending.pop();

            if (entry instanceof Document document) {
                total = total.plus(
                        new Summary(
                                1L, 0L, document.bytes()
                        )
                );
            } else {
                Folder folder = (Folder) entry;

                total = total.plus(
                        new Summary(0L, 1L, 0L)
                );

                // Duyệt pre-order theo thứ tự children.
                // Stack LIFO nên push theo thứ tự ngược.
                List<Entry> children = folder.children();

                for (int i = children.size() - 1;
                     i >= 0;
                     i--) {
                    pending.push(children.get(i));
                }
            }
        }

        return total;
    }

    // =========================================================
    // 6. Đường dẫn: recursion và loop cùng pre-order.
    // =========================================================

    public static List<String> pathsRecursive(
            Entry root
    ) {
        Objects.requireNonNull(root, "root");
        List<String> builder = new ArrayList<>();

        collectPaths(root, "", builder);

        return List.copyOf(builder);
    }

    private static void collectPaths(
            Entry entry,
            String parentPath,
            List<String> builder
    ) {
        String path = parentPath.isEmpty()
                ? entry.name()
                : parentPath + "/" + entry.name();

        builder.add(path);

        if (entry instanceof Folder folder) {
            for (Entry child : folder.children()) {
                collectPaths(child, path, builder);
            }
        }
    }

    private record PendingPath(
            Entry entry,
            String parentPath
    ) {}

    public static List<String> pathsLoop(
            Entry root
    ) {
        Objects.requireNonNull(root, "root");

        Deque<PendingPath> pending =
                new ArrayDeque<>();

        List<String> result = new ArrayList<>();
        pending.push(new PendingPath(root, ""));

        while (!pending.isEmpty()) {
            PendingPath frame = pending.pop();

            Entry entry = frame.entry();

            String path = frame.parentPath().isEmpty()
                    ? entry.name()
                    : frame.parentPath()
                            + "/" + entry.name();

            result.add(path);

            if (entry instanceof Folder folder) {
                List<Entry> children = folder.children();

                for (int i = children.size() - 1;
                     i >= 0;
                     i--) {
                    pending.push(
                            new PendingPath(
                                    children.get(i),
                                    path
                            )
                    );
                }
            }
        }

        return List.copyOf(result);
    }

    // =========================================================
    // 7. Demo: main là shell in kết quả.
    // =========================================================

    public static void main(String[] args) {
        Numbers numbers = new Numbers(
                List.of(10L, 20L, 30L)
        );

        System.out.println(sumRecursive(numbers));     // 60
        System.out.println(sumTailRecursive(numbers)); // 60
        System.out.println(sumFold(numbers));          // 60
        System.out.println(sumLoop(numbers));          // 60

        System.out.println(
                anyAboveLoop(numbers, 25L)
        ); // true

        System.out.println(
                anyAboveStream(numbers, 25L)
        ); // true

        Entry tree = new Folder(
                "root",
                List.of(
                        new Document("README.md", 12L),
                        new Folder(
                                "src",
                                List.of(
                                        new Document(
                                                "App.java", 20L
                                        ),
                                        new Document(
                                                "Config.java", 8L
                                        )
                                )
                        ),
                        new Folder("empty", List.of())
                )
        );

        Summary recursive = summarizeRecursive(tree);
        Summary folded = summarizeFold(tree);
        Summary iterative = summarizeLoop(tree);

        System.out.println(recursive);
        // Summary[documents=3, folders=3, bytes=40]

        System.out.println(
                recursive.equals(folded)
                        && folded.equals(iterative)
        ); // true

        System.out.println(pathsRecursive(tree));
        // [root, root/README.md, root/src,
        //  root/src/App.java, root/src/Config.java,
        //  root/empty]

        System.out.println(
                pathsRecursive(tree).equals(pathsLoop(tree))
        ); // true
    }
}
```

### 11.1. Kết quả kỳ vọng

| Phép tính | Kết quả |
| --- | --- |
| `sumRecursive` | `60` |
| `sumTailRecursive` | `60` |
| `sumFold` | `60` |
| `sumLoop` | `60` |
| `anyAboveLoop(numbers,25)` | `true` |
| `anyAboveStream(numbers,25)` | `true` |
| `summarizeRecursive(tree)` | `Summary(3,3,40)` |
| `summarizeFold(tree)` | `Summary(3,3,40)` |
| `summarizeLoop(tree)` | `Summary(3,3,40)` |
| `pathsRecursive(tree)` | `["root", "root/README.md", ...]` |
| `pathsLoop(tree)` | Cùng thứ tự và giá trị với đệ quy |

### 11.2. Tại sao phải thống nhất hợp đồng đầu vào?

`Numbers` từ chối số âm, `List.copyOf` từ chối phần tử null và cô lập cấu trúc mutable đầu vào. Điều này cho phép phát biểu:

\[
0\le x_i,\quad
\sum_i x_i\le Long.MAX\_VALUE
\]

thì các cách cộng **không gặp overflow** và cho cùng tổng toán học.

Nếu tổng vượt miền `long`, code sử dụng `Math.addExact` để **báo lỗi thay vì âm thầm wrap**. Việc một cách cộng phát hiện overflow ở thời điểm khác cách khác không nên bị ngầm coi là “mất tính thuần”; đó là **đường lỗi cần mô tả**.

### 11.3. Tại sao cây dùng sealed interface?

`Entry` có hai nhánh được phép: `Document` và `Folder`. Constructor của `Folder` tạo `List.copyOf` để snapshot cấu trúc children; `Document` có giá trị byte không âm. Không có một object mutable bên ngoài có thể thêm node vào `children` sau khi `Folder` đã được tạo.

Vì chỉ có hai kiểu đã biết, code có thể xử lý bằng `instanceof` rồi chuyển nhánh còn lại sang `Folder`. Trong module lớn hơn, nên cân nhắc pattern matching hoặc một visitor/fold nếu có nhiều biến thể; **không cần thêm framework** chỉ để phân biệt hai record.

### 11.4. Vì sao cả hàm dùng loop vẫn có thể mang tính thuần?

`summarizeLoop` cập nhật `pending` và `total` nhưng cả hai được tạo **riêng cho mỗi lời gọi**. Không có ai bên ngoài giữ tham chiếu tới `pending` hoặc đổi `total` từ xa. Kết quả `Summary` là record bất biến theo giá trị.

Điều tương tự đúng cho builder trong `pathsRecursive`: helper đệ quy nhận một `ArrayList` mutable nhưng danh sách ấy **không bị lộ** và chỉ được trả thành snapshot qua `List.copyOf`. Đây là **mutation cục bộ như một chi tiết implementation**, khác việc sửa input hoặc ghi trạng thái chia sẻ.

### 11.5. Structural fold có giảm dùng stack không?

**Không.** `foldEntry` trong ví dụ vẫn **gọi đệ quy trên từng child**. Nó chỉ trừu tượng hóa *phần xử lý node* thành hai callback:

```text
onDocument(Document) → R

onFolder(Folder, List<R của các child>) → R
```

Vì vậy, `summarizeFold` **vẫn có nguy cơ StackOverflowError khi cây rất sâu**. Ngoài ra, nó tạo danh sách kết quả con ở mỗi folder, phát sinh allocation mà `summarizeRecursive` trực tiếp có thể tránh.

Chỉ việc thấy chữ `fold` không đồng nghĩa “đã loại bỏ stack”. Muốn xử lý cây rất sâu, cần một structural fold **iterative** có stack/frame tường minh, một traversal phù hợp hoặc giải pháp khác.

## 12. Phân tích độ phức tạp

Gọi `n` là số phần tử danh sách hoặc số node cây, `h` là độ sâu của cây.

| Hàm | Thời gian | Bộ nhớ phụ | Ghi chú |
| --- | --- | --- | --- |
| `sumRecursive` | `O(n)` | `O(n)` call stack | Giả định `get(i)` gần `O(1)` như ArrayList |
| `sumTailRecursive` | `O(n)` | `O(n)` stack theo bảo đảm an toàn | Java không cam kết TCO |
| `sumFold` | `O(n)` | Thường `O(1)` trạng thái reduction tuần tự | Có overhead pipeline; chi phí runtime phụ thuộc implementation |
| `sumLoop` | `O(n)` | `O(1)` | Trừ bộ nhớ input |
| `summarizeRecursive` | `O(n)` | `O(h)` call stack | Tổng hợp các node |
| `summarizeFold` | `O(n)` | `O(h + b)` ở đường đi và các danh sách kết quả đang sống; tối đa có thể `O(n)` | `b` phụ thuộc các kết quả con còn được giữ; xem giải thích dưới |
| `summarizeLoop` | `O(n)` | `O(w)` frontier của DFS, tối đa `O(n)` | Không dùng call stack theo cây |
| `pathsRecursive` | `O(n + L)` hoặc lớn hơn tùy chuỗi đường dẫn được tạo | `O(h + L)` | `L` tổng độ dài chuỗi path đầu ra |
| `pathsLoop` | `O(n + L)` hoặc lớn hơn tùy độ dài path và copying | `O(w + L)` | Một frame/path được lưu cho node đang chờ |

Ở hàng `summarizeFold`, giới hạn đơn giản, an toàn là **`O(n + h)` bộ nhớ phụ trong trường hợp xấu** vì có thể giữ nhiều kết quả con và các frame; ký hiệu `O(h+b)` chỉ để nhấn mạnh chi phí từ các danh sách đang sống. Số liệu chính xác phụ thuộc hình dạng cây và kích thước kết quả `R`.

Với `paths...`, việc nối chuỗi tạo các đường dẫn trung gian có thể làm tăng chi phí theo **tổng độ dài tiền tố** được sao chép; nếu chuỗi đầu ra chứa mọi đường dẫn đầy đủ, `L` có thể lớn hơn `n` rất nhiều trên cây sâu. Bảng nêu hình dạng tổng quát, không phải benchmark.

### 12.1. `O(h)` không có nghĩa an toàn nếu `h` có thể lớn bằng `n`

Một cây dạng chuỗi:

```text
root
  └── a
       └── b
            └── c
                 └── ...
```

có chiều cao xấp xỉ số node. Vì vậy, đệ quy cây vẫn có thể dùng stack `O(n)` ở input xấu nhất.

Một cây rộng nhưng nông có thể phù hợp với đệ quy về stack, còn DFS iterative sẽ cần giữ nhiều node con chờ duyệt. **Đệ quy và loop không tự động cái nào luôn ít bộ nhớ hơn**; chúng dùng những vùng nhớ và chiến lược khác nhau.

### 12.2. Trong demo, loop cũng có chi phí cấp phát

`summarizeLoop` tạo `Deque<Entry>` và mỗi lần cộng lại tạo một `Summary` mới. Đó là lựa chọn có lợi cho **ngữ nghĩa giá trị và code dễ học**, không phải phiên bản tối ưu allocation cao nhất. Nếu profiling cho thấy cần tối ưu, ta có thể dùng ba biến `long` local rồi dựng một `Summary` cuối cùng.

Một vòng lặp **không bắt buộc** luôn chỉ có một primitive accumulator; chi phí phụ thuộc thiết kế cụ thể.

## 13. Fold không tự quyết định phép gộp có hợp lệ hay không

Với `Stream.reduce(identity, accumulator)`, accumulator cần **kết hợp đúng luật** để dùng an toàn trong các cách phân chia/ghép kết quả của stream.

Ví dụ cộng số nguyên không âm:

```java
long result = numbers.stream()
        .mapToLong(Long::longValue)
        .reduce(0L, Math::addExact);
```

Trong miền **tổng không tràn `long`**, cộng có giá trị đơn vị là 0 và có tính kết hợp.

Nhưng nếu dùng phép trừ:

```java
long result = numbers.stream()
        .mapToLong(Long::longValue)
        .reduce(0L, (a, b) -> a - b);
```

thì callback không đáp ứng luật kết hợp. Kết quả không nên được dùng để suy luận an toàn về **parallel reduction**. Nếu nghiệp vụ muốn “lấy 100 trừ lần lượt từng khoản”, hãy viết loop/fold trái tường minh theo thứ tự xác định.

### 13.1. Luật Monoid giúp chọn fold

Một Monoid gồm:

- `empty` là giá trị đơn vị trái/phải.
- `combine` có tính kết hợp.

Với `Summary`:

```text
empty = Summary(0,0,0)

combine = cộng từng thành phần
```

Trên miền tổng không overflow, `Summary.plus` có:

```text
zero.plus(s) = s

s.plus(zero) = s

a.plus(b).plus(c) = a.plus(b.plus(c))
```

Đó là lý do thống kê cây dễ biểu diễn bằng fold: **cấu trúc chỉ cần nói cách kết hợp các summary con**.

### 13.2. `Math.addExact` và luật toán học có miền áp dụng

`Math.addExact` ném exception khi overflow. Trên toàn bộ miền `long` có thể dương hoặc âm, một số cách nhóm phép cộng có thể ném lỗi sớm **dù một cách nhóm khác cho tổng cuối nằm trong miền**.

Ví dụ:

```text
[Long.MAX_VALUE, 1, -1]
```

Cộng trái sang phải sẽ overflow ở `MAX + 1`; một cách nhóm `1 + (-1)` trước rồi cộng MAX không overflow.

Vì vậy, **không gọi `Math.addExact` là một Monoid toàn phần trên mọi `long`**. Ví dụ chính giới hạn input không âm; khi tổng cuối còn trong miền, mọi tổng phần không âm cũng còn trong miền. Nếu cần kết hợp cả số âm lớn theo thứ tự tùy ý, `BigInteger` hoặc một chính sách lỗi được mô hình hóa có thể phù hợp hơn.

## 14. Trình tự duyệt và phép gộp không giao hoán

Tổng số lượng và tổng byte bằng phép cộng có tính giao hoán, nên kết quả **không nhạy với thứ tự xuất hiện của các node**, trong miền không overflow.

Nhưng danh sách đường dẫn:

```text
[root/README.md, root/src, root/src/App.java]
```

cần một **thứ tự có ý nghĩa**, chẳng hạn pre-order theo children trong input.

### 14.1. Vì sao loop phải push ngược?

`ArrayDeque.push` thêm vào đầu deque, và `pop` lấy phần tử ở đầu: **LIFO**.

Nếu children là:

```text
[A, B, C]
```

và ta push theo `A, B, C` thì pop theo `C, B, A`. Để duyệt `A, B, C`, ta push **`C, B, A`**.

Mã demo:

```java
for (int i = children.size() - 1;
     i >= 0;
     i--) {
    pending.push(children.get(i));
}
```

đảm bảo pre-order của loop phù hợp với đệ quy đi từ phần tử đầu tới cuối.

### 14.2. Đừng dựa vào một Set không có thứ tự để làm pre-order

Nếu `Folder.children` được lấy từ `HashSet` rồi chuyển sang List mà không xác định thứ tự, người đọc không nên mong đợi một thứ tự đường dẫn ổn định theo business.

Để tái hiện kết quả, hãy:

- Lưu children theo một thứ tự có hợp đồng.
- Hoặc sort bằng một `Comparator` phù hợp trước traversal.
- Phân biệt “traversal phải duyệt tất cả” với “traversal phải tạo đúng thứ tự”.

## 15. Cây và đồ thị: một ranh giới quan trọng

Ví dụ `Entry` là **cây hữu hạn**. Cây thường có một đường đi từ gốc tới mỗi **vị trí**. Một đồ thị tổng quát có thể có:

- Node được tham chiếu bởi nhiều parent.
- Chu trình.
- Cạnh quay ngược lại ancestor.
- Đồ thị quá lớn để tải hết vào RAM.

Đoạn đệ quy:

```java
for (Entry child : folder.children()) {
    summarizeRecursive(child);
}
```

không có logic phát hiện chu trình. Nó **không phải thuật toán đồ thị tổng quát**.

### 15.1. Với đồ thị phải nói rõ “đếm node” nghĩa là gì

Giả sử cả A và B đều trỏ tới C:

```text
root
  ├── A ──► C
  └── B ──► C
```

Nếu đang thống kê **lần xuất hiện theo đường đi**, C có thể được tính hai lần.

Nếu đang thống kê **node duy nhất**, cần một tập `visited` dựa trên **danh tính được định nghĩa rõ**, như `NodeId`. Khi đó, loop/DFS/BFS phải kiểm tra visited trước khi xử lý node.

Chọn `HashSet<NodeId>` hoặc `IdentityHashMap` phụ thuộc **ngữ nghĩa node identity** của domain; không được đoán “cùng object tham chiếu” hay “cùng field” là cùng thực thể nếu nghiệp vụ chưa xác định.

### 15.2. Chu trình cần chính sách phát hiện hoặc xử lý

Một đồ thị có chu trình:

```text
A → B → C → A
```

sẽ khiến traversal ngây thơ chạy vô hạn. Cần **visited set**, giới hạn traversal, hoặc thuật toán chuyên biệt nếu muốn phát hiện chu trình, tính thành phần liên thông, thứ tự topo hay đường đi.

Đệ quy không tự giải quyết chu trình. Loop không tự giải quyết chu trình. **Mô hình dữ liệu và invariant của traversal mới quyết định cần cơ chế gì**.

## 16. Dừng sớm: loop hoặc một phép toán chuyên biệt thường rõ hơn fold

Giả sử mục tiêu là kiểm tra danh sách có số nào **lớn hơn 25**. Ta không cần tính tổng toàn bộ danh sách.

```java
static boolean anyAbove(List<Long> values, long limit) {
    for (long value : values) {
        if (value > limit) {
            return true;
        }
    }

    return false;
}
```

Nếu dùng Stream:

```java
boolean found = values.stream()
        .anyMatch(value -> value > 25L);
```

Cả hai diễn đạt **dừng khi đã có đủ thông tin** theo hợp đồng tương ứng. Trong một stream tuần tự, `anyMatch` là một **short-circuiting terminal operation**.

### 16.1. Vì sao không dùng reduce để mô phỏng mọi phép kiểm tra?

```java
boolean found = values.stream()
        .reduce(
                false,
                (acc, value) -> acc || value > 25L,
                Boolean::logicalOr
        );
```

Đoạn trên có kiểu kết quả `boolean` và về giá trị có thể cho đáp án đúng với nguồn hữu hạn, nhưng **`reduce` không cam kết dừng khi accumulator đã true**. Nó còn yêu cầu tuân luật reduction, và phiên bản dùng ba tham số có thể dẫn tới phân chia/kết hợp khi song song.

Với câu hỏi tồn tại, `anyMatch` thể hiện ý định tốt hơn. Với tìm phần tử đầu tiên, `findFirst` phù hợp khi encounter order quan trọng. Với điều kiện có thể tạo lỗi hoặc cần ưu tiên xử lý, loop có thể là lựa chọn đơn giản nhất.

### 16.2. Đệ quy cũng có thể dừng sớm, nhưng cần để ý stack

```java
static boolean anyAboveRec(
        List<Long> values,
        int index,
        long limit
) {
    if (index == values.size()) {
        return false;
    }

    return values.get(index) > limit
            || anyAboveRec(
                    values,
                    index + 1,
                    limit
            );
}
```

`||` short-circuit: nếu phần tử hiện tại vượt ngưỡng, lời gọi đệ quy tiếp theo không được thực hiện. Nhưng nếu không tìm thấy hoặc điều kiện thỏa ở phần tử rất xa, độ sâu stack có thể tiến tới `n`.

Đây là ví dụ cho sự khác nhau giữa **khả năng dừng sớm** và **rủi ro độ sâu đệ quy**: hai thuộc tính không thay thế nhau.

## 17. Lỗi: fold một kết quả có thể thất bại hay dừng ở đâu?

Một phép tính thực tế có thể lỗi:

```text
parse input
  → validate quantity
  → lookup price
  → calculate amount
```

Nếu một bước trả `Result<T>`, việc gấp qua cả danh sách cần một **chiến lược lỗi**:

- **Fail-fast:** gặp lỗi đầu tiên thì dừng, không thực hiện phép tính phụ thuộc sau.
- **Collect errors:** xử lý các phần độc lập rồi tích lũy lỗi.
- **Partial result:** giữ những dòng thành công và đánh dấu dòng thất bại.
- **Transactional/all-or-nothing:** không công bố kết quả mới nếu bất kỳ bước nào lỗi.

### 17.1. Biến lỗi thành giá trị có tên

Một mô hình:

```text
parseLine : RawLine → Result<ValidLine, InputError>
priceLine : ValidLine → Result<PricedLine, PriceError>
```

Nếu đã có phép `flatMap` trên Result, ta có thể nối những bước phụ thuộc. Việc **dùng fold để tổng hợp nhiều kết quả** lại cần thêm quyết định: khi một dòng lỗi, có tiếp tục dòng khác không?

Một đoạn vòng lặp tường minh có thể dễ hiểu:

```java
// Phác họa theo kiểu dữ liệu miền của ứng dụng:
List<LineError> errors = new ArrayList<>();
List<PricedLine> accepted = new ArrayList<>();

for (RawLine line : input) {
    Result<PricedLine, LineError> result =
            processLine(line);

    if (result.isFailure()) {
        errors.add(result.error());
    } else {
        accepted.add(result.value());
    }
}
```

Đây **không phải chương trình độc lập**; `Result`, `RawLine`, `LineError` và `processLine` là API giả định. Ý chính: loop biểu đạt rõ **hai accumulator có ý nghĩa khác nhau** và một chính sách **thu thập mọi lỗi**.

Khi trả kết quả, nên đóng gói danh sách bằng snapshot bất biến; không trả trực tiếp builders mutable.

### 17.2. Dùng fold không tự động biến validation thành Applicative

Nếu ta chọn `Result.flatMap` fail-fast, nó giữ lỗi đầu tiên. Nếu cần tất cả lỗi **độc lập**, có thể dùng Validation/Applicative hoặc một loop rõ ràng.

Đừng biến lỗi thành `Optional.empty()` chung chỉ để fold có kiểu đơn giản. Điều đó làm mất lý do cần sửa dữ liệu, retry hoặc báo cáo cho người dùng.

## 18. Pure core / imperative shell trong ba cách duyệt

Cả đệ quy, fold và loop đều có thể **thuần** hoặc **có hiệu ứng**.

| Cách duyệt | Thuần nếu | Có hiệu ứng nếu |
| --- | --- | --- |
| Đệ quy | Đọc dữ liệu giá trị, trả dữ liệu giá trị | Sửa state chia sẻ, ghi database ở mỗi node |
| Fold | Hàm gộp thuần, nguồn ổn định | Accumulator hoặc callback thay biến global |
| Loop | Chỉ cập nhật biến/builder cục bộ, không sửa input | Sửa danh sách nguồn, gửi network trong vòng lặp |

Một anti-pattern:

```java
static long sumAndAudit(List<Long> values) {
    return values.stream()
            .peek(value -> auditRepository.save(value))
            .mapToLong(Long::longValue)
            .sum();
}
```

Đây là phác họa dùng `auditRepository` của ứng dụng. Nếu audit là một hiệu ứng **bắt buộc**, `peek`/map pipeline không phải nơi phù hợp để đảm bảo nó luôn được thực hiện một lần cho mỗi phần tử. Stream có lazy evaluation, short-circuit và tối ưu hóa terminal operation theo hợp đồng.

Một thiết kế dễ suy luận:

```text
Shell: đọc snapshot nguồn
  ↓
Core: tổng hợp bằng recursion/fold/loop thuần
  ↓
Giá trị Summary/Result bất biến
  ↓
Shell: ghi kết quả, xử lý transaction/audit
```

### 18.1. Mutation cục bộ là implementation detail, không phải global state

Khi review, hỏi:

1. Có ai ngoài hàm giữ tham chiếu đến builder không?
2. Hàm có sửa input hoặc một singleton không?
3. Callback có thể thay đổi hành vi theo thời điểm không?
4. Hai lời gọi cùng input có trả cùng giá trị hoặc cùng lỗi đã định nghĩa không?
5. Nếu chạy lại sau thất bại, có gửi email/ghi dữ liệu lần nữa không?

Nếu chỉ cập nhật biến local không lộ ra ngoài, việc có `for` hoặc `while` không tự làm hỏng tư duy functional.

## 19. Biến đổi cấu trúc: khi đệ quy thể hiện ý tưởng rõ nhất

Không phải mọi bài toán trên cây đều là “tổng hợp một con số”. Ta có thể muốn **biến đổi từng node nhưng giữ hình dạng cây**.

Ví dụ thay tên `Document` bằng một quy tắc nhưng giữ tên `Folder`:

```java
import java.util.List;
import java.util.function.UnaryOperator;

// Dùng Entry, Folder và Document của RecursionFoldLoopDemo.
static Entry renameDocuments(
        Entry entry,
        UnaryOperator<String> rename
) {
    if (entry instanceof Document document) {
        return new Document(
                rename.apply(document.name()),
                document.bytes()
        );
    }

    Folder folder = (Folder) entry;

    List<Entry> transformed = folder.children()
            .stream()
            .map(child -> renameDocuments(
                    child, rename
            ))
            .toList();

    return new Folder(folder.name(), transformed);
}
```

Đây là **đoạn minh họa**; nếu viết thành một class Java riêng, cần import hoặc đặt tên đầy đủ cho các kiểu lồng trong `RecursionFoldLoopDemo`. Cần kiểm tra callback `rename` khác null và bảo đảm tên trả về hợp lệ — constructor `Document` sẽ từ chối tên không hợp lệ.

Vì kết quả là một cây có hình dạng gần như cây cũ, **đệ quy phản ánh trực tiếp cấu trúc dữ liệu**. Một loop tương đương có thể yêu cầu stack frame gồm node, vị trí child và builders đang hoàn thiện.

### 19.1. Tại sao đệ quy thường dễ đọc với cây nhỏ?

Mỗi node chỉ cần biết:

- Nếu là lá, biến đổi lá.
- Nếu là folder, biến đổi từng child rồi dựng folder mới.

Code tương ứng với **định nghĩa quy nạp của cây**. Điều này thường có ích hơn một vòng lặp đầy biến `currentIndex`, `parentStack` và `resultFrames` khi dữ liệu có giới hạn độ sâu rõ ràng.

### 19.2. Khi độ sâu lớn, vẫn cần iterative traversal

Nếu dữ liệu từ người dùng có thể tạo 50.000 folder lồng nhau, đệ quy tree map ở trên có thể vượt stack JVM. Phải cân nhắc:

- Giới hạn độ sâu input.
- Dùng explicit stack và post-order traversal.
- Dùng một thư viện tree transformation có hợp đồng stack-safe.
- Thay biểu diễn dữ liệu, ví dụ dữ liệu dạng bảng `nodeId,parentId` và xử lý theo graph algorithm.

**Tính dễ đọc không bù được việc một input hợp lệ có thể làm chương trình chết do stack.** Cần đồng thời đáp ứng hợp đồng nghiệp vụ và giới hạn vận hành.

## 20. `foldEntry` là structural fold, không chỉ là reduce của danh sách

Trong ví dụ chính:

```java
public static <R> R foldEntry(
        Entry entry,
        Function<Document, R> onDocument,
        BiFunction<Folder, List<R>, R> onFolder
);
```

Nó định nghĩa:

```text
fold(Document):
    onDocument(document)

fold(Folder(children)):
    onFolder(folder, [
        fold(child1),
        fold(child2),
        ...
    ])
```

Đây là một phép **gấp theo cấu trúc dữ liệu** (*structural fold/catamorphism* theo trực giác). Kết quả của mỗi child được gấp trước rồi mới chuyển cho handler của folder.

### 20.1. Tách thuật toán duyệt khỏi quy tắc tổng hợp

Với cùng `foldEntry`, ta có thể tạo:

- Tổng số node.
- Tổng byte.
- Chuỗi mô tả ngắn.
- Danh sách tên file.
- Một cấu trúc thống kê miền.

Ví dụ đếm node:

```java
int nodeCount =
        RecursionFoldLoopDemo.<Integer>foldEntry(
                tree,
                document -> 1,
                (folder, childCounts) -> {
                    int count = 1;

                    for (int childCount : childCounts) {
                        count = Math.addExact(
                                count, childCount
                        );
                    }

                    return count;
                }
        );
```

Đoạn này dùng biến `tree` thuộc kiểu `RecursionFoldLoopDemo.Entry` của ví dụ chính; với cây mẫu, `nodeCount == 6`.

### 20.2. Chi phí của abstraction cần được nhìn thấy

`foldEntry` dùng `ArrayList<R>` để thu kết quả child và tạo `List.copyOf` trước khi gọi `onFolder`. Điều này dễ suy luận về quyền sở hữu dữ liệu, nhưng gây allocation.

Một trực tiếp `summarizeRecursive` có thể cộng summary child ngay trong vòng lặp mà không cần list trung gian. Một loop duyệt DFS còn có thể cập nhật counters ngay khi thấy node.

**Fold là công cụ tái sử dụng mô hình đệ quy**, không phải lời cam kết giảm CPU, heap hoặc stack.

### 20.3. Cần luật nếu muốn thay cấu trúc kết hợp

Trong `summarizeFold`, kết hợp `Summary.plus` theo thứ tự child. Nếu người tối ưu muốn chạy các nhánh song song hoặc đổi cách nhóm, `plus` phải bảo đảm các luật được dùng theo **miền không overflow** và không có effect.

Nếu thay `plus` bằng một hàm gộp không kết hợp, kết quả có thể khác khi chia công việc, dù cùng cây.

## 21. Debugging và khả năng quan sát

Một phương thức recursive khó debug khi người đọc chỉ thấy nhiều frame cùng tên. Một fold dài khó debug khi callback bị lồng. Loop lại có thể khó debug khi trạng thái thay đổi liên tục.

Dùng những kỹ thuật sau theo đúng cách:

### 21.1. Với đệ quy

- Ghi rõ base case và độ đo tiến triển trong code review.
- Dùng **test cây nhỏ** và cây dạng chuỗi để phát hiện off-by-one.
- Đặt breakpoint trong nhánh leaf và folder.
- Kiểm tra **thứ tự combine** có đúng với nghiệp vụ không.
- Đặt giới hạn depth hoặc chuyển sang loop nếu input không có giới hạn.

### 21.2. Với fold

- Đặt tên rõ cho `identity` và phép `combine`.
- Test luật `combine(z,x)=x` và associativity trên miền phù hợp.
- Không giấu I/O hoặc cập nhật shared state trong callback.
- Khi một fold khó hiểu, viết lại thành **vòng lặp tương đương để đối chiếu**, không coi đó là thất bại của phong cách hàm.

### 21.3. Với loop

- Kiểm tra accumulator được khởi tạo đúng.
- Kiểm tra điều kiện thoát vòng lặp, `break`/`return`.
- Kiểm tra mọi node được đưa vào stack/queue đúng một lần theo **ngữ nghĩa traversal**.
- Với DFS, kiểm tra thứ tự push và pop.
- Đảm bảo builder mutable không bị trả trực tiếp hoặc lưu vào trạng thái chung nếu cần snapshot.

### 21.4. Không dùng side effect trong mapper làm công cụ debug vĩnh viễn

`System.out.println` trong callback có thể tạm giúp phát hiện lỗi, nhưng nếu giữ trong pure core sẽ làm thay đổi thuộc tính cần suy luận. Trong test, có thể gọi trực tiếp từng hàm hoặc gỡ lỗi qua breakpoint. Trong production, tổ chức tracing ở boundary và không lộ dữ liệu nhạy cảm.

## 22. Bộ kiểm thử JUnit 5

Đặt `RecursionFoldLoopDemo.java` trong nguồn chính và `RecursionFoldLoopDemoTest.java` trong nguồn test có JUnit Jupiter.

Bộ test ưu tiên **đường thành công**, **dữ liệu rỗng**, **bất biến**, **đối chiếu ba phương pháp**, **thứ tự pre-order**, **tràn số** và **độ sâu lớn chỉ ở phương pháp loop**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class RecursionFoldLoopDemoTest {

    private static RecursionFoldLoopDemo.Entry sampleTree() {
        return new RecursionFoldLoopDemo.Folder(
                "root",
                List.of(
                        new RecursionFoldLoopDemo.Document(
                                "README.md", 12L
                        ),
                        new RecursionFoldLoopDemo.Folder(
                                "src",
                                List.of(
                                        new RecursionFoldLoopDemo.Document(
                                                "App.java", 20L
                                        ),
                                        new RecursionFoldLoopDemo.Document(
                                                "Config.java", 8L
                                        )
                                )
                        ),
                        new RecursionFoldLoopDemo.Folder(
                                "empty",
                                List.of()
                        )
                )
        );
    }

    @Test
    void emptyNumbersHaveZeroSum() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of()
        );

        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumRecursive(numbers)
        );
        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumTailRecursive(numbers)
        );
        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumFold(numbers)
        );
        assertEquals(
                0L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
    }

    @Test
    void fourWaysAgreeOnSmallNumbers() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(10L, 20L, 30L)
        );

        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumRecursive(numbers)
        );
        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumTailRecursive(numbers)
        );
        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumFold(numbers)
        );
        assertEquals(
                60L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
    }

    @Test
    void sumOfOneElementIsThatElement() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(7L)
        );

        assertEquals(
                7L,
                RecursionFoldLoopDemo.sumRecursive(numbers)
        );
        assertEquals(
                7L,
                RecursionFoldLoopDemo.sumFold(numbers)
        );
        assertEquals(
                7L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
    }

    @Test
    void numbersRejectNegativeValues() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Numbers(
                        List.of(1L, -1L)
                )
        );
    }

    @Test
    void numbersCopyTheirInputList() {
        var input = new ArrayList<Long>();
        input.add(10L);
        input.add(20L);

        var numbers = new RecursionFoldLoopDemo.Numbers(
                input
        );

        input.add(100L);

        assertEquals(
                30L,
                RecursionFoldLoopDemo.sumLoop(numbers)
        );
        assertEquals(2, numbers.values().size());

        assertThrows(
                UnsupportedOperationException.class,
                () -> numbers.values().add(30L)
        );
    }

    @Test
    void allSumMethodsReportOverflow() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(Long.MAX_VALUE, 1L)
        );

        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumRecursive(numbers)
        );
        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumTailRecursive(numbers)
        );
        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumFold(numbers)
        );
        assertThrows(
                ArithmeticException.class,
                () -> RecursionFoldLoopDemo
                        .sumLoop(numbers)
        );
    }

    @Test
    void earlyExitQueriesAgree() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of(10L, 20L, 30L)
        );

        assertEquals(
                RecursionFoldLoopDemo.anyAboveLoop(
                        numbers, 25L
                ),
                RecursionFoldLoopDemo.anyAboveStream(
                        numbers, 25L
                )
        );

        assertTrue(
                RecursionFoldLoopDemo.anyAboveLoop(
                        numbers, 25L
                )
        );

        assertFalse(
                RecursionFoldLoopDemo.anyAboveStream(
                        numbers, 30L
                )
        );
    }

    @Test
    void emptyEarlyExitIsFalse() {
        var numbers = new RecursionFoldLoopDemo.Numbers(
                List.of()
        );

        assertFalse(
                RecursionFoldLoopDemo.anyAboveLoop(
                        numbers, 0L
                )
        );

        assertFalse(
                RecursionFoldLoopDemo.anyAboveStream(
                        numbers, 0L
                )
        );
    }

    @Test
    void documentIsTheRecursiveBaseCase() {
        RecursionFoldLoopDemo.Entry entry =
                new RecursionFoldLoopDemo.Document(
                        "file.txt", 7L
                );

        var expected = new RecursionFoldLoopDemo.Summary(
                1L, 0L, 7L
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeRecursive(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeFold(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeLoop(entry)
        );
    }

    @Test
    void emptyFolderStillCountsAsOneFolder() {
        RecursionFoldLoopDemo.Entry entry =
                new RecursionFoldLoopDemo.Folder(
                        "empty", List.of()
                );

        var expected = new RecursionFoldLoopDemo.Summary(
                0L, 1L, 0L
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeRecursive(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeFold(entry)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeLoop(entry)
        );
    }

    @Test
    void allTreeSummariesMatch() {
        var tree = sampleTree();

        var expected = new RecursionFoldLoopDemo.Summary(
                3L, 3L, 40L
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeRecursive(tree)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeFold(tree)
        );
        assertEquals(
                expected,
                RecursionFoldLoopDemo.summarizeLoop(tree)
        );
    }

    @Test
    void foldCanCountNodesWithAnotherRule() {
        int count =
                RecursionFoldLoopDemo.<Integer>foldEntry(
                        sampleTree(),
                        document -> 1,
                        (folder, childCounts) -> {
                            int total = 1;
                            for (int child : childCounts) {
                                total = Math.addExact(
                                        total, child
                                );
                            }
                            return total;
                        }
                );

        assertEquals(6, count);
    }

    @Test
    void foldDoesNotExposeMutableChildResults() {
        RecursionFoldLoopDemo.Entry tree =
                new RecursionFoldLoopDemo.Folder(
                        "root",
                        List.of(
                                new RecursionFoldLoopDemo.Document(
                                        "a", 1L
                                )
                        )
                );

        String result =
                RecursionFoldLoopDemo.<String>foldEntry(
                        tree,
                        doc -> doc.name(),
                        (folder, children) -> {
                            assertThrows(
                                    UnsupportedOperationException.class,
                                    () -> children.add("extra")
                            );
                            return folder.name();
                        }
                );

        assertEquals("root", result);
    }

    @Test
    void recursiveAndLoopPathsKeepPreorder() {
        var tree = sampleTree();

        var expected = List.of(
                "root",
                "root/README.md",
                "root/src",
                "root/src/App.java",
                "root/src/Config.java",
                "root/empty"
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.pathsRecursive(tree)
        );

        assertEquals(
                expected,
                RecursionFoldLoopDemo.pathsLoop(tree)
        );
    }

    @Test
    void pathResultIsUnmodifiable() {
        var paths = RecursionFoldLoopDemo.pathsLoop(
                sampleTree()
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> paths.add("extra")
        );
    }

    @Test
    void folderCopiesItsMutableChildren() {
        var original =
                new ArrayList<RecursionFoldLoopDemo.Entry>();

        original.add(
                new RecursionFoldLoopDemo.Document(
                        "first.txt", 5L
                )
        );

        var folder = new RecursionFoldLoopDemo.Folder(
                "root", original
        );

        original.add(
                new RecursionFoldLoopDemo.Document(
                        "second.txt", 100L
                )
        );

        assertEquals(1, folder.children().size());

        assertEquals(
                new RecursionFoldLoopDemo.Summary(
                        1L, 1L, 5L
                ),
                RecursionFoldLoopDemo.summarizeLoop(folder)
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> folder.children().clear()
        );
    }

    @Test
    void entryNamesAndSizesAreValidated() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Document(
                        "../escape", 1L
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Document(
                        "bad.txt", -1L
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> new RecursionFoldLoopDemo.Folder(
                        " ", List.of()
                )
        );
    }

    @Test
    void summaryHasIdentityAndAssociativityForSmallValues() {
        var zero = RecursionFoldLoopDemo.Summary.zero();

        var a = new RecursionFoldLoopDemo.Summary(
                1L, 0L, 10L
        );

        var b = new RecursionFoldLoopDemo.Summary(
                0L, 1L, 0L
        );

        var c = new RecursionFoldLoopDemo.Summary(
                2L, 0L, 20L
        );

        assertEquals(a, zero.plus(a));
        assertEquals(a, a.plus(zero));

        assertEquals(
                a.plus(b).plus(c),
                a.plus(b.plus(c))
        );
    }

    @Test
    void explicitStackHandlesVeryDeepTree() {
        RecursionFoldLoopDemo.Entry current =
                new RecursionFoldLoopDemo.Document(
                        "leaf", 7L
                );

        // Tạo cây dạng chuỗi mà không gọi đệ quy.
        for (int i = 0; i < 12_000; i++) {
            current = new RecursionFoldLoopDemo.Folder(
                    "level" + i,
                    List.of(current)
            );
        }

        var summary =
                RecursionFoldLoopDemo.summarizeLoop(current);

        assertEquals(
                new RecursionFoldLoopDemo.Summary(
                        1L, 12_000L, 7L
                ),
                summary
        );

        // KHÔNG gọi summarizeRecursive hoặc summarizeFold
        // trên cây này: chúng còn phụ thuộc call stack JVM.
    }

    @Test
    void smallGeneratedListsHaveEqualSums() {
        List<Long> source = new ArrayList<>();

        for (long i = 0L; i < 100L; i++) {
            source.add(i);
        }

        var values = new RecursionFoldLoopDemo.Numbers(
                source
        );

        long recursive =
                RecursionFoldLoopDemo.sumRecursive(values);

        assertEquals(4_950L, recursive);

        assertEquals(
                recursive,
                RecursionFoldLoopDemo.sumTailRecursive(values)
        );
        assertEquals(
                recursive,
                RecursionFoldLoopDemo.sumFold(values)
        );
        assertEquals(
                recursive,
                RecursionFoldLoopDemo.sumLoop(values)
        );
    }

    @Test
    void foldRejectsNullCallbackResults() {
        var document = new RecursionFoldLoopDemo.Document(
                "x", 0L
        );

        assertThrows(
                NullPointerException.class,
                () -> RecursionFoldLoopDemo.<String>foldEntry(
                        document,
                        doc -> null,
                        (folder, results) -> "unused"
                )
        );

        var folder = new RecursionFoldLoopDemo.Folder(
                "empty", List.of()
        );

        assertThrows(
                NullPointerException.class,
                () -> RecursionFoldLoopDemo.<String>foldEntry(
                        folder,
                        doc -> "unused",
                        (f, results) -> null
                )
        );
    }
}
```

### 22.1. Vì sao test cây rất sâu chỉ dùng loop?

Test `explicitStackHandlesVeryDeepTree` có 12.000 folder lồng nhau và gọi **chỉ `summarizeLoop`**. Test này chứng minh phiên bản loop không dựa vào việc tạo các call frame Java theo chiều sâu của cây. Nó **không chứng minh** mọi cấu trúc input hay mọi kích thước đều an toàn về heap.

Nếu cố gọi đệ quy trên input rất sâu trong unit test mặc định, kết quả có thể phụ thuộc stack configuration của máy chạy CI và gây lỗi tài nguyên không cần thiết. Hãy kiểm thử độ sâu được hỗ trợ theo hợp đồng, còn stress/load test và giới hạn tài nguyên thuộc một chiến lược riêng.

### 22.2. Test luật không tự chứng minh mọi trường hợp

`summaryHasIdentityAndAssociativityForSmallValues` thử ba giá trị. Nó là **test phát hiện sai triển khai**, không phải chứng minh toán học trên mọi `Summary`. Để suy luận đầy đủ, phải xác định miền không overflow và tính kết hợp của cộng từng thành phần.

### 22.3. Test cùng kết quả không có nghĩa cùng chi phí

`summarizeRecursive`, `summarizeFold` và `summarizeLoop` cho cùng giá trị trên cây mẫu, nhưng:

- Số lần cấp phát có thể khác.
- Áp lực stack và heap khác.
- Số bước xử lý node có thể khác ở chi tiết implementation.
- Mức độ phù hợp cho input sâu khác.

Unit test bảo vệ **ngữ nghĩa đầu ra**; benchmark và profiling đánh giá **chi phí vận hành**.

## 23. Đọc kết quả kiểm thử theo hợp đồng, không theo phong cách

Bộ test bảo vệ những bất biến sau:

| Nhóm | Tính chất được kiểm tra |
| --- | --- |
| Base case | Danh sách rỗng có tổng 0; document riêng và folder rỗng có summary đúng |
| Tương đương | Bốn cách cộng danh sách và ba cách thống kê cây cho kết quả như nhau |
| Dữ liệu bất biến | Input lists được sao chép phòng vệ; output paths không sửa được |
| Lỗi | Số âm/tên không hợp lệ bị từ chối; overflow báo lỗi |
| Hợp thành | Summary có đơn vị/tính kết hợp trên tập giá trị nhỏ |
| Thứ tự | Hai traversal tạo đúng pre-order |
| Stack | Phương pháp iterative xử lý cây dạng chuỗi rất sâu |
| Fold | Callback nhận snapshot list không sửa được và không được trả null theo hợp đồng demo |

Một chương trình có thể pass bộ test này nhưng vẫn **có bug trên input khác**. Ví dụ: tên đường dẫn hợp lệ với một nền tảng có thể không hợp lệ với nền tảng khác; phần ví dụ chỉ xây chuỗi đường dẫn trừu tượng, không đọc hệ thống file thật.

## 24. Đánh đổi thực tế khi chọn recursion, fold hoặc loop

### 24.1. Ưu điểm của đệ quy

- Phản ánh trực tiếp hình dạng cây và cấu trúc quy nạp.
- Dễ tách base case và recursive case.
- Hữu ích cho thuật toán chia để trị, parser, AST traversal, cây và backtracking.
- Có thể tạo kết quả bất biến từ các kết quả nhỏ hơn.

**Đánh đổi:** giới hạn call stack, khó giải thích khi độ sâu không được khống chế, có thể tạo allocation do sao chép sai cấu trúc.

### 24.2. Ưu điểm của fold

- Diễn đạt rõ “cấu trúc + phép tổng hợp”.
- Hỗ trợ tái sử dụng traversal cho nhiều kết quả.
- Có các luật identity/associativity giúp suy luận và có thể mở đường cho tối ưu.
- Kết hợp tự nhiên với `map`/`filter` của các collection.

**Đánh đổi:** có thể giấu control flow, không luôn hỗ trợ dừng sớm, có chi phí cấp phát và vẫn có thể dùng đệ quy bên trong structural fold.

### 24.3. Ưu điểm của loop

- Control flow và cập nhật accumulator dễ thấy.
- Không tạo call stack theo số lần lặp.
- Thích hợp cho các phép duyệt tuyến tính rất dài và đường đi cần dừng sớm.
- Dễ dùng `Deque`/queue để quản lý traversal phức tạp.

**Đánh đổi:** nhiều biến mutable dễ gây lỗi nếu scope không kiểm soát, cần tự quản lý stack/queue và thứ tự node khi chuyển từ đệ quy sang iterative.

### 24.4. Chi phí về khả năng bảo trì

Một nhóm thường xuyên làm việc với Java Stream có thể thấy `reduce` rất dễ đọc. Một nhóm viết parser AST có thể quen với structural recursion. Một nhóm tối ưu phân tích dữ liệu hàng triệu phần tử có thể ưu tiên loop.

Khả năng đọc hiểu còn phụ thuộc **thói quen nhóm, tên hàm, độ sâu abstraction, tài liệu invariant và mức cần debug**, không chỉ cú pháp.

## 25. Đừng tối ưu trước khi biết bottleneck

Một người có thể quyết định:

> “Recursion trông functional hơn nên luôn dùng recursion.”

Người khác có thể cho rằng:

> “Loop nhanh nhất nên phải thay mọi fold thành loop.”

Cả hai đều quá tuyệt đối. Một lựa chọn thực dụng:

1. **Viết tiêu chí đúng:** input rỗng, thứ tự, overflow, dữ liệu mutable, lỗi và dừng sớm.
2. **Chọn biểu diễn rõ nhất** cho hình dạng dữ liệu và nhóm sử dụng.
3. **Kiểm thử tương đương** với ví dụ và phản ví dụ.
4. **Đo thật** nếu performance/stack/heap quan trọng.
5. **Tối ưu đúng chỗ** và giữ bộ test để chống hồi quy.

### 25.1. Gợi ý benchmark

Một benchmark có thể so sánh:

- Danh sách 1.000, 100.000 và 1.000.000 số.
- Cây nông/rộng so với cây sâu/hẹp.
- Đầu vào có phép dừng sớm ở đầu, giữa và cuối.
- Khối lượng dữ liệu con mà structural fold cấp phát.
- Số bản snapshot giữ lại trong bộ nhớ.
- CPU, allocation rate, GC pressure và maximum stack usage.

**Không đo thời gian bằng một lần `System.nanoTime()` trên một ví dụ nhỏ rồi kết luận.** JVM có warmup/JIT, GC và nhiều yếu tố khác. Nếu thật sự cần benchmark Java, dùng phương pháp phù hợp như JMH, cô lập logic cần đo và ghi lại cấu hình. Bài này chưa yêu cầu chạy benchmark.

### 25.2. Tail recursion cần đánh giá theo runtime

Một thuật toán đệ quy đuôi có thể tốt trong ngôn ngữ có guarantee tối ưu tail calls, nhưng **không tương đương độ an toàn stack của loop trong Java 17**. Đó là khác biệt giữa **cấu trúc thuật toán** và **hợp đồng runtime**.

## 26. Bảng refactor: cùng một ý tưởng viết bằng ba cách

### 26.1. Tổng danh sách

| Đệ quy | Fold | Loop |
| --- | --- | --- |
| `sumAt(values,i)` | `reduce(0,addExact)` | `for (long v : values)` |
| Base case ở `i == size` | Identity ở `0` | Accumulator khởi tạo `0` |
| Ghép `head + recurse(tail)` | Apply `combine(acc,v)` | `acc=combine(acc,v)` |
| Cần `O(n)` stack khi sâu | Không dựa vào recursion ở mã người dùng | Không dựa vào recursion |

### 26.2. Thống kê cây

| Đệ quy | Structural fold | Stack tường minh |
| --- | --- | --- |
| `summarizeRecursive` | `foldEntry(onDoc,onFolder)` | `summarizeLoop` |
| Nhánh leaf/folder tường minh | Trừu tượng hóa hành vi node | Duyệt node theo `Deque` |
| Stack theo chiều sâu `h` | Vẫn stack theo `h` | Heap frontier theo traversal |
| Ít abstraction | Dễ tái sử dụng cho nhiều dạng kết quả | Phù hợp cây rất sâu |
| Dễ ghép summary con | Callback được truyền các kết quả con | Cập nhật summary khi gặp node |

### 26.3. Khi ý định rõ, đừng đổi chỉ vì thích một từ khóa

Nếu code đang là:

```java
for (long value : values) {
    total = Math.addExact(total, value);
}
```

và dễ review, không có yêu cầu biến thể mới, refactor thành một `foldLeft` tự tạo chỉ vì “functional style” có thể làm tăng chi phí nhận thức.

Ngược lại, nếu cùng một kiểu cây có mười phép tổng hợp khác nhau, viết đi viết lại cùng cơ chế đệ quy sẽ dễ trùng lặp; một structural fold có tên rõ có thể đáng giá.

## 27. Những hiểu lầm thường gặp

**“Lập trình hàm cấm dùng `for` hoặc `while`.”** Không. Điều quan trọng là hợp đồng giá trị và tác dụng phụ quan sát được, không phải cấm toàn bộ mutation cục bộ.

**“Dùng recursion là tự động pure.”** Không. Một hàm đệ quy vẫn có thể ghi file hoặc sửa biến global.

**“Dùng loop là tự động impure.”** Không. Accumulator local không lộ ra ngoài có thể là implementation của một hàm thuần.

**“Tail recursion luôn chạy stack-safe ở Java 17.”** Không. JVM không bảo đảm tối ưu tail call.

**“Gọi `sumAt(values,index+1)` chắc chắn tiến triển nếu index tăng.”** Còn phải có base case đúng và nguồn hữu hạn; cần xem overflow chỉ số hoặc điều kiện không tới được trong các bài toán phức tạp.

**“Mọi `List.get(i)` đều O(1).”** Không. Tùy implementation của List.

**“Đệ quy trên danh sách luôn có thời gian O(n).”** Không nếu mỗi lần lại copy phần đuôi hay thực hiện thao tác O(n).

**“Fold là thuật toán không dùng recursion.”** Không. Structural fold trên cây thường được cài bằng đệ quy.

**“Có `foldEntry` rồi sẽ tránh được `StackOverflowError`.”** Không đối với implementation đệ quy của ví dụ.

**“Fold luôn nhanh hơn loop.”** Không. Callback, boxing, allocation và framework overhead có thể tạo chi phí; phải đo.

**“Loop luôn ít bộ nhớ hơn recursion.”** Không trong mọi input/cấu trúc; explicit stack của DFS trên cây rộng có thể giữ nhiều node.

**“`reduce` tự short-circuit khi accumulator đã đủ.”** Không. Dùng `anyMatch`, `allMatch`, `findFirst` hoặc loop khi cần dừng sớm.

**“Một stream có hai `map` là toàn bộ map đầu chạy xong rồi mới map sau.”** Không bắt buộc; Stream pipeline có thể xử lý từng phần tử khi được tiêu thụ.

**“Một phép kết hợp đúng kiểu sẽ an toàn trong parallel reduce.”** Không. Còn cần associativity, identity, statelessness và các luật API.

**“Tính kết hợp cho phép đảo thứ tự bất kỳ.”** Không. Associativity khác commutativity.

**“`Math.addExact` là Monoid toàn phần trên mọi `long`.”** Không. Nó có thể ném overflow; cần nêu miền áp dụng.

**“Nếu tổng cuối nằm trong miền long thì mọi cách nhóm `addExact` đều thành công với số âm và dương.”** Sai; các tổng trung gian khác nhau có thể overflow.

**“`List.copyOf` làm bất biến mọi object con.”** Không. Nó chỉ bảo vệ container ở cấp list, không deep-copy phần tử mutable.

**“ArrayDeque trong loop tự phát hiện chu trình đồ thị.”** Không. Cần visited set hoặc chiến lược riêng.

**“Đồ thị và cây có thể dùng cùng đệ quy ngây thơ mà không cần thay đổi.”** Không khi có chu trình hoặc node được chia sẻ và cách đếm node chưa rõ.

**“Pre-order của loop tự giống đệ quy.”** Không nếu push children sai thứ tự trên stack LIFO.

**“Bắt `StackOverflowError` rồi trả 0 là fallback hợp lý.”** Không; điều đó có thể che tính toán chưa hoàn tất và tình trạng tài nguyên nghiêm trọng.

**“Một pipeline gọn không cần unit test.”** Không. Base case, overflow, aliasing, thứ tự và luật combine đều cần kiểm tra.

**“Nếu ba cách cho cùng giá trị trên ví dụ nhỏ, chúng luôn tương đương với mọi input.”** Không. Cần xác định tiền đề, các trường hợp biên và giới hạn runtime.

## 28. Checklist chọn giải pháp

Trước khi quyết định, trả lời:

- [ ] Input là **danh sách**, **cây**, **đồ thị** hay luồng dữ liệu?
- [ ] Input có giới hạn độ sâu/độ lớn theo nghiệp vụ không?
- [ ] Có base case rõ và độ đo giảm nghiêm ngặt không?
- [ ] Một bước có thể phải dừng sớm không?
- [ ] Thứ tự các phần tử có ý nghĩa đối với output không?
- [ ] Phép gộp có identity và associativity trên **đúng miền dữ liệu** không?
- [ ] Có overflow hoặc lỗi dữ liệu phải biểu diễn rõ không?
- [ ] Cách fold có vô tình tạo `Result<Result<T>>` hoặc che nhánh thất bại không?
- [ ] Có callback đọc clock, database hoặc sửa state ngoài không?
- [ ] Có đang copy cả phần đuôi danh sách hoặc cây con mỗi cấp không?
- [ ] Đệ quy có thể làm cạn JVM stack không?
- [ ] Nếu dùng loop với DFS, có push children đúng thứ tự không?
- [ ] Nếu là graph, đã có chính sách visited/cycle chưa?
- [ ] Builder mutable có được đóng kín và trả snapshot bất biến không?
- [ ] Cần ưu tiên đọc hiểu, hiệu năng, hay khả năng tái sử dụng nhiều phép tổng hợp?
- [ ] Có bộ test chung đối chiếu các implementation không?
- [ ] Nếu tối ưu song song, đã kiểm tra luật và nguồn dữ liệu ổn định chưa?
- [ ] Có benchmark đại diện trước khi thay đổi một abstraction dễ đọc không?

Đây là checklist cho **quyết định thiết kế**, không phải bài kiểm tra “càng nhiều fold càng tốt”.

## 29. Bài tập vận dụng

### Bài 1 — Base case và bước tiến triển

Viết đệ quy tính tổng `List<Long>` không âm. Nêu base case, độ đo giảm theo từng lời gọi và cách ghép kết quả. Giải thích vì sao không nên tạo `new ArrayList<>(subList(...))` ở mọi cấp.

### Bài 2 — Trace stack

Với `[10,20,30]`, vẽ trình tự gọi `sumAt(values,index)` và thứ tự trả kết quả. Tại sao mỗi frame phải đợi lời gọi con ở phiên bản không phải tail-recursive?

### Bài 3 — Tail recursion trong Java

Viết lại phép tính tổng với accumulator để lời gọi cuối là recursion. Giải thích vì sao Java 17 vẫn có thể vượt stack với input rất dài. Chuyển phiên bản ấy thành một loop.

### Bài 4 — Dữ liệu rỗng

So sánh kết quả `sumRecursive`, `sumFold` và `sumLoop` trên danh sách rỗng. Base case/identity/giá trị khởi tạo loop tương ứng thế nào?

### Bài 5 — Bốn cách tính tổng

Chạy chương trình `RecursionFoldLoopDemo` trên `[1,2,3,4,5]`. Kiểm tra bốn cách tính tổng cùng trả 15. Thử `[Long.MAX_VALUE,1]` và xác định lỗi.

### Bài 6 — Fold trái/fold phải

Tính:

```text
foldLeft(0, [2,3], subtract)
foldRight(0, [2,3], subtract)
```

Tại sao hai kết quả khác nhau? Điều đó nói gì về việc dùng phép trừ với parallel reduce?

### Bài 7 — Haskell fold strict và lazy

Đọc `foldl' (+) 0` và `foldr (||) False`. Vì sao `foldr (||) False (True : repeat False)` có thể trả True trong ngôn ngữ lazy? Có được kỳ vọng Java `Stream.reduce` có cùng khả năng không?

### Bài 8 — Dừng sớm

Viết `anyAbove` theo loop, đệ quy và `Stream.anyMatch`. Test khi điều kiện đúng ở đầu, cuối hoặc không tồn tại. Phân tích sâu stack của phiên bản đệ quy.

### Bài 9 — Mô hình dữ liệu cây

Tự xây cây có hai folder và ba document bằng các record của demo. Tính số folder, document và tổng byte. Viết invariant của từng record.

### Bài 10 — Tree base case

Một `Document` có kích thước 9 byte. Một `Folder` rỗng. Dự đoán `Summary` cho từng node và vì sao folder rỗng vẫn được đếm.

### Bài 11 — Đệ quy trên cây

Viết `summarizeRecursive` bằng cách pattern-match hai nhánh `Document`/`Folder`. Giải thích cách kết hợp summary của từng child.

### Bài 12 — Structural fold

Dùng `foldEntry` đếm **tổng số node** thay vì tổng byte. Cần gì ở callback leaf và callback folder? Nó có tránh nguy cơ stack sâu không?

### Bài 13 — Tree paths

Dùng cây mẫu để liệt kê đường dẫn theo pre-order bằng đệ quy. Viết bản loop dùng `ArrayDeque`. Vì sao phải push children theo thứ tự ngược?

### Bài 14 — Kiểm thử thứ tự

Thêm một child giữa `App.java` và `Config.java`. Kiểm tra hai cách traversal vẫn có cùng đường dẫn theo thứ tự input. Nếu đổi sang `HashSet` làm nguồn children, kỳ vọng thứ tự nào còn hợp lệ?

### Bài 15 — Cây quá sâu

Tạo một cây dạng chuỗi bằng vòng lặp với 10.000 folder bao quanh một document. Chỉ gọi `summarizeLoop`. Phân tích vì sao không nên dùng unit test cố ý kích hoạt `StackOverflowError` trên CI.

### Bài 16 — Đồ thị chia sẻ node

Vẽ một đồ thị trong đó hai folder trỏ cùng một node C. Nếu thống kê theo lần xuất hiện và nếu thống kê node duy nhất, kết quả có khác không? Bạn cần định nghĩa `visited` theo khóa nào?

### Bài 17 — Đồ thị có chu trình

Một đồ thị `A→B→C→A` được duyệt không có visited set. Điều gì xảy ra với recursion và loop? Thiết kế một DFS an toàn với `NodeId`.

### Bài 18 — Summary Monoid

Kiểm tra:

```text
zero.plus(a) = a
a.plus(zero) = a
a.plus(b).plus(c) = a.plus(b.plus(c))
```

trên nhiều giá trị không âm không gây overflow. Tại sao luật cần nói rõ miền?

### Bài 19 — Overflow và thứ tự nhóm

Xét `[Long.MAX_VALUE,1,-1]`. So sánh hai cách nhóm phép cộng `Math.addExact`. Vì sao tổng toán học cuối có thể nằm trong miền nhưng một nhóm vẫn ném exception?

### Bài 20 — Dùng BigInteger

Thay phép tính tổng `long` bằng `BigInteger` khi input có thể rất lớn. So sánh lợi ích về đúng số học, chi phí cấp phát và những bất biến vẫn phải kiểm tra.

### Bài 21 — Local mutation

Review một hàm dùng `ArrayList` builder rồi trả `List.copyOf`. Khi nào đó là implementation với ngữ nghĩa thuần? Khi nào builder bị lộ làm phá hợp đồng bất biến?

### Bài 22 — Fold tạo allocation

Trong `foldEntry`, mỗi folder tạo `List<R>` kết quả con. Nếu tree rất rộng, chi phí là gì? Viết một implementation trực tiếp chỉ cần cộng `Summary` con vào biến local, rồi so sánh khả năng đọc và hiệu năng kỳ vọng.

### Bài 23 — Đổi tên document

Viết một hàm biến đổi toàn bộ tên document bằng recursion nhưng giữ nguyên tên folder. Dùng `List.copyOf` hoặc record bất biến cho kết quả. Callback đổi tên có điều kiện thuần nào?

### Bài 24 — Reduce không short-circuit

Một developer dùng `reduce(false,(acc,x)->acc||valid(x))` để xác nhận “đã có phần tử hợp lệ thì không gọi valid cho phần tử sau”. Vì sao đó là giả định không nên dựa vào? Thay bằng `anyMatch` hoặc loop.

### Bài 25 — Thu thập lỗi từng dòng

Một batch có 100 dòng, một số sai quantity. Thiết kế loop tích lũy `List<LineError>` và `List<PricedLine>` để trả mọi lỗi. So sánh với Result fail-fast và Applicative Validation.

### Bài 26 — Kiểm soát side effect

Một hàm đệ quy gọi `repository.save` tại mỗi node. Hãy đánh giá retry, partial failure và idempotency. Đề xuất tách phần tạo lệnh dưới dạng giá trị ra khỏi shell thực thi hiệu ứng.

### Bài 27 — Đo hiệu năng đúng

Thiết kế một benchmark so sánh `sumLoop`, `sumFold` và `sumRecursive` trên dữ liệu tăng dần. Những yếu tố nào cần kiểm soát để kết luận có giá trị? Vì sao không chỉ đo một lần với ba phần tử?

### Bài 28 — Refactor có bảo vệ semantics

Một codebase có một hàm recursive traverse tree. Bạn muốn chuyển sang loop để tránh stack overflow. Hãy viết checklist regression tests: thứ tự, số lượng, thống kê, lỗi, node rỗng và dữ liệu bất biến.

### Bài 29 — Chọn theo nhóm làm việc

Đội A quen Java Streams, đội B quen parser AST và đội C tối ưu batch dữ liệu lớn. Mỗi đội sẽ ưu tiên cách nào cho các bài toán khác nhau? Vì sao không có quy định toàn công ty “cấm recursion” hoặc “cấm loop” tuyệt đối?

### Bài 30 — Case study tổng hợp

Một hệ thống phân tích cây thư mục 500.000 node, có độ sâu chưa biết, cần:

1. Đếm document/folder.
2. Tính tổng byte với kiểm tra overflow.
3. Trả danh sách file có đuôi `.java` theo pre-order.
4. Bỏ qua thư mục không được phân quyền.
5. Báo lỗi nếu nguồn metadata không đọc được.

Đề xuất kiến trúc **pure core / imperative shell**, cấu trúc dữ liệu, thuật toán duyệt, chính sách dừng sớm/điều kiện bỏ qua, kiểu lỗi và chiến lược kiểm thử. Khi nào vẫn dùng recursion; khi nào dùng loop với stack tường minh; có vị trí nào structural fold giúp giảm lặp lại mà không gây nguy cơ độ sâu không?

### Câu hỏi tự kiểm tra

**Có nên viết đệ quy hoặc `Stream.reduce` cho mọi phép duyệt để chương trình “functional” hơn không?**

**Không.** Hãy chọn dựa trên **hình dạng dữ liệu, luật phép gộp, độ sâu, nhu cầu dừng sớm, cách xử lý lỗi và yêu cầu vận hành**. Đệ quy thường thể hiện cây có độ sâu hữu hạn rõ nhất. Fold biểu diễn một mẫu tổng hợp có identity và combine rõ. Loop giúp quản lý trạng thái tiến triển tường minh, tránh stack sâu trong Java và có thể vẫn giữ ngữ nghĩa thuần khi mutation được đóng kín.

## 30. Tổng kết

Khi lựa chọn giữa **đệ quy, phép gấp và vòng lặp**, điều quan trọng nhất không phải cú pháp mà là **mô hình tính toán người đọc cần hiểu**.

1. **Dùng đệ quy khi vấn đề tự nhiên có cấu trúc đệ quy.** Cây, AST, các bài toán chia để trị và những phép biến đổi xây dựng từ kết quả con thường diễn đạt gọn bằng base case và recursive case. Nhưng Java 17 **không bảo đảm tối ưu tail call**, nên phải xét giới hạn độ sâu.
2. **Dùng fold khi mục tiêu là tổng hợp theo một phép kết hợp có hợp đồng.** Một identity đúng và một combine đúng luật làm thuật toán dễ kiểm thử và tái sử dụng. Phân biệt fold của danh sách với structural fold của cây; structural fold có thể vẫn chạy bằng đệ quy và cấp phát kết quả trung gian.
3. **Dùng loop khi control flow, tài nguyên hoặc dừng sớm là ưu tiên.** Một accumulator hoặc builder mutable **cục bộ** không nhất thiết làm hàm có tác dụng phụ ngoài hợp đồng. Với cây sâu, `Deque` giúp chuyển call stack thành explicit stack do ứng dụng quản lý.
4. **Luôn giữ semantics trước khi refactor.** Kiểm tra input rỗng, thứ tự duyệt, overflow, những node được chia sẻ, chu trình, quyền sở hữu dữ liệu và đường lỗi. `reduce` không tự short-circuit; phép toán không kết hợp không an toàn để ghép tùy ý; và một graph không thể xử lý như tree nếu không có chính sách identity/cycle.
5. **Đánh giá khả năng đọc trong đúng bối cảnh.** Code ngắn nhất chưa chắc dễ hiểu nhất. Một loop tường minh có thể tốt hơn nhiều callback lồng nhau; một structural fold có tên lại có thể tốt hơn mười hàm duyệt cây giống nhau.

Tư duy lập trình hàm là **đưa hành vi, dữ liệu và tác dụng phụ về những hợp đồng có thể suy luận**, không phải loại bỏ mọi từ khóa `for`/`while`. Khi có thể giải thích **vì sao thuật toán dừng, nó dùng bao nhiêu stack, nó giữ nguyên dữ liệu nào và kết quả phụ thuộc vào những giá trị nào**, bạn đã có cơ sở vững chắc để chọn cách biểu diễn phù hợp nhất.
