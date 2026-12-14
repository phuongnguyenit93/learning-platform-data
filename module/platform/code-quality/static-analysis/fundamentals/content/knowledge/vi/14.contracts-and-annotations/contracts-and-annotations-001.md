# Hợp đồng API, điều kiện trước, điều kiện sau và bất biến

Một phương thức Java có thể **biên dịch hợp lệ** nhưng vẫn được gọi sai cách, trả về kết quả không đúng kỳ vọng hoặc làm hỏng trạng thái đối tượng. Để đánh giá những trường hợp ấy, ta cần biết **hợp đồng** (*contract*) giữa bên cung cấp API và bên sử dụng: *người gọi phải bảo đảm điều gì trước khi gọi, phương thức cam kết điều gì khi kết thúc, và trạng thái nào phải được duy trì?*

Trong chương **Hợp đồng và annotation** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, khái niệm này đặc biệt quan trọng đối với **phân tích tĩnh mã nguồn và bytecode Java**. Một bộ phân tích có thể tận dụng hợp đồng để suy luận luồng điều khiển, luồng dữ liệu, nullness, khoảng giá trị, khả năng xảy ra exception và đường truyền dữ liệu không tin cậy. Nhưng công cụ chỉ suy luận đáng tin khi hợp đồng **đúng với triển khai và được áp dụng trên đúng đường gọi**. Một annotation viết trên mã không tự biến giả định thành bảo đảm runtime.

Mục tiêu của bài:

- Phân biệt **điều kiện trước** (*precondition*), **điều kiện sau** (*postcondition*) và **bất biến** (*invariant*).
- Hiểu cách viết một hợp đồng API chính xác cho đầu vào, kết quả, exception và tác dụng phụ.
- Đọc ký pháp Hoare `{P} C {Q}`, phân biệt chứng minh *partial correctness* với chứng minh kết thúc.
- Phân tích một lớp Java có trạng thái để chứng minh constructor và các phương thức bảo toàn bất biến.
- Biết khi nào Java compiler, các lệnh kiểm tra runtime, annotation, framework hoặc static analyzer thực sự **thực thi/kiểm tra** hợp đồng.
- Phát hiện giả định sai có thể tạo **false positive** hoặc **false negative** và tích hợp quy tắc thích hợp vào IDE, build, CI.

## 1. Hợp đồng API là lời hứa có điều kiện

Một API không chỉ bao gồm tên, tham số và kiểu trả về. Hợp đồng có thể mô tả những điều **không thể biểu diễn đủ bằng hệ thống kiểu Java thông thường**, ví dụ tham số phải dương, danh sách không rỗng, phép gọi phải diễn ra trong một transaction hoặc giá trị trả về không bao giờ `null`.

| Thành phần | Thời điểm cần xét | Câu hỏi | Ví dụ |
| --- | --- | --- | --- |
| **Precondition — P** | Trước khi thao tác bắt đầu | Bên gọi phải cung cấp/duy trì điều gì? | `quantity > 0` và `quantity <= available` |
| **Postcondition — Q** | Khi thao tác **hoàn tất bình thường** | Bên thực thi cam kết điều gì? | Số lượng còn lại bằng số cũ trừ `quantity` |
| **Invariant — I** | Tại các thời điểm/hệ biên được quy định | Tính chất nào luôn phải được bảo toàn? | `0 <= used && used <= capacity` |
| **Exceptional postcondition** | Khi thao tác kết thúc bằng exception | Exception nào có thể xảy ra và trạng thái sau đó thế nào? | Sai input ném `IllegalArgumentException` trước khi sửa trạng thái |
| **Frame condition / effects** | Xuyên suốt thao tác | Những vị trí lưu trữ nào có thể thay đổi? | Chỉ `used` được cập nhật, `capacity` không đổi |

**Hợp đồng có điều kiện:** Nếu bên gọi thỏa P và các giả định môi trường liên quan, phía triển khai có nghĩa vụ đáp ứng Q khi kết thúc bình thường, đồng thời duy trì I tại những thời điểm hợp đồng quy định. Nếu P sai, **không thể tự động áp Q**; kết quả dành cho input sai phải được định nghĩa riêng nếu API muốn cam kết cách xử lý.

Hợp đồng API có thể xuất hiện trong JavaDoc, interface, annotation, một đặc tả riêng, test, hoặc trực tiếp trong mã kiểm tra đầu vào. Nhưng **tồn tại văn bản mô tả** không đồng nghĩa **đã có công cụ kiểm tra** hay **runtime sẽ cưỡng chế** hợp đồng ấy.

## 2. Điều kiện trước: trách nhiệm của người gọi

Xét một phép tính đơn giản:

```java
static int incrementNonnegative(int value) {
    return value + 1;
}
```

Nếu API muốn kết quả luôn là một số nguyên dương và **không tràn `int`**, điều kiện trước thích hợp là:

\[
P:\quad 0 \le value < Integer.MAX\_VALUE
\]

Với đầu vào thỏa P, kết quả là `value + 1`, nằm trong `[1, Integer.MAX_VALUE]`. Tuy nhiên, **mã hiện tại chưa kiểm tra P**. Nếu bên gọi truyền `Integer.MAX_VALUE`, phép cộng `int` tràn thành `Integer.MIN_VALUE` theo ngữ nghĩa Java, vi phạm điều kiện sau “kết quả dương”.

Để API tự phát hiện lời gọi không hợp lệ, thêm guard:

```java
static int incrementNonnegative(int value) {
    if (value < 0 || value == Integer.MAX_VALUE) {
        throw new IllegalArgumentException("value must be in [0, MAX_VALUE)");
    }
    return value + 1;
}
```

Giờ ta có thể mô tả hai đường:

- **Đường hoàn tất bình thường:** `0 <= value < Integer.MAX_VALUE`, kết quả là `value + 1` và `result > 0`.
- **Đường đầu vào không hợp lệ:** phương thức chủ động ném `IllegalArgumentException` trước khi tính kết quả.

**Precondition** và **guard** không phải hai từ đồng nghĩa. Precondition là **một điều kiện trong đặc tả**; guard là **cơ chế kiểm tra tại runtime**. Nhiều API đặt trách nhiệm kiểm tra điều kiện trước cho caller, trong khi các API ở biên nhận dữ liệu không tin cậy thường nên có validation tường minh.

### Khi nào điều kiện trước là thiết kế kém?

Một tiền điều kiện quá mạnh có thể khiến API khó sử dụng hoặc che đậy lỗi thiết kế. Ví dụ “caller phải biết trước tài khoản có số dư không âm, không bị thread khác thay đổi và luôn tồn tại” là một cam kết khó giữ nếu số dư được chia sẻ, thay đổi từ nơi khác. Thay vì áp đặt một điều kiện không thực tế, API có thể dùng **phương thức nguyên tử**, kiểm tra và cập nhật trong cùng phạm vi đồng bộ hoặc transaction.

Việc chọn P là **quyết định về trách nhiệm**; không phải mọi việc kiểm tra đều nên đẩy lên caller.

## 3. Điều kiện sau: lời hứa về kết quả và trạng thái

Điều kiện sau mô tả những gì đúng **sau khi thao tác kết thúc bình thường**. Nó có thể nói về:

- Giá trị trả về, chẳng hạn `result != null`.
- Quan hệ với tham số, chẳng hạn `result >= 0`.
- Quan hệ giữa **trạng thái trước và sau**, chẳng hạn `used_after = used_before + quantity`.
- Thay đổi của một số field/đối tượng, hoặc cam kết **không** thay đổi chúng.
- Tác dụng phụ đã được hoàn tất, nếu thực sự có thể bảo đảm điều đó.

Ví dụ hàm chuyển đổi:

```java
static String normalized(String input) {
    Objects.requireNonNull(input, "input");
    return input.strip();
}
```

Hợp đồng có thể viết:

```text
Precondition trên đường bình thường:
    input != null

Normal postcondition:
    result != null
    result.equals(input.strip())

Exceptional behavior khi input == null:
    ném NullPointerException theo Objects.requireNonNull
```

Với tham chiếu khác null, `String.strip()` trả một `String` khác null. Lệnh `Objects.requireNonNull` cưỡng chế điều kiện đầu vào tại runtime và tạo đường exception khi nó sai.

**Không nhầm postcondition với kết quả mong muốn “nếu không có gì bất thường”.** Nếu phương thức gọi network hoặc database, kết quả còn có thể phụ thuộc timeout, transaction, lỗi I/O và cơ chế retry. Khi đó hợp đồng phải ghi rõ nhánh thành công, nhánh thất bại và những tác dụng phụ đã hoặc chưa được cam kết.

### Giá trị trước khi gọi: `old` và snapshot

Trong tài liệu hợp đồng, ký hiệu `old(x)` thường chỉ giá trị `x` **ở đầu thao tác**, không phải một hàm Java có sẵn. Ví dụ:

\[
Q:\quad used = old(used) + requested
\]

Nó có nghĩa kết thúc bình thường thì giá trị field `used` hiện tại bằng giá trị trước gọi cộng số lượng yêu cầu. Khi viết test, có thể tự lưu snapshot trước lời gọi để so sánh; test đó chỉ xác minh **một số trường hợp cụ thể**, chưa là chứng minh tổng quát.

```java
int before = pool.used(); // Giả sử API có accessor chỉ đọc
pool.reserve(2);
assertEquals(before + 2, pool.used());
```

Trong snippet này, `assertEquals` là assertion từ thư viện kiểm thử (ví dụ JUnit) sau khi đã import phù hợp; nó không phải một cú pháp hợp đồng do Java tự hiểu.

## 4. Bất biến: tính chất phải được bảo toàn

Một **bất biến đối tượng** (*object invariant*) là tính chất phải đúng tại **những thời điểm được quy định** trong vòng đời của một đối tượng. Ví dụ:

```text
capacity >= 0
0 <= used <= capacity
```

Nó mạnh hơn một postcondition đơn lẻ: ta muốn điều kiện này đúng sau khi tạo đối tượng và sau các thao tác công khai hợp lệ.

Một **bất biến vòng lặp** (*loop invariant*) là tính chất đúng tại đầu (hoặc vị trí chuẩn được định nghĩa) của mỗi vòng lặp; nó giúp chứng minh kết quả lặp. Hai loại invariant liên quan nhau nhưng **không đồng nhất**: invariant đối tượng nói về trạng thái của một thực thể, còn invariant vòng lặp nói về trạng thái trong một tiến trình tính toán.

### Bất biến đối tượng không nhất thiết đúng ở mọi câu lệnh trung gian

Giả sử phương thức thay đồng thời hai field và chỉ bảo đảm bất biến ở **biên phương thức**. Trong quá trình thực thi, một phép gán trung gian có thể tạm thời làm bất biến sai, rồi phép gán tiếp theo khôi phục nó. Điều này có thể chấp nhận trong mô hình **đơn luồng, không quan sát trạng thái trung gian**, với hợp đồng cho phép.

Nhưng nếu có callback, gọi phương thức có thể quan sát object, exception chen giữa, hoặc thread khác đọc state không được đồng bộ, trạng thái tạm thời ấy trở thành vấn đề. Vì thế phải định nghĩa **tại thời điểm nào invariant bắt buộc đúng** và xem tính tái nhập (*reentrancy*), đồng thời và exception.

Đừng dùng câu “bất biến đúng mọi thời điểm” như một khẳng định phổ quát không có điều kiện về thời điểm quan sát.

## 5. Ví dụ Java hoàn chỉnh: hợp đồng của một kho vé

Xét một lớp giữ số lượng vé đã đặt:

```java
public final class TicketPool {
    private final int capacity;
    private int used;

    public TicketPool(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity must be nonnegative");
        }
        this.capacity = capacity;
        this.used = 0;
    }

    public void reserve(int requested) {
        if (requested <= 0 || requested > capacity - used) {
            throw new IllegalArgumentException("invalid reservation");
        }
        used += requested;
    }

    public int remaining() {
        return capacity - used;
    }

    public int used() {
        return used;
    }
}
```

Giả định phân tích: đối tượng không được sửa bằng reflection/JNI hoặc cơ chế ngoài mô hình; ví dụ chỉ xét **truy cập tuần tự**, chưa có bảo vệ cho các lời gọi đồng thời. Tất cả thao tác thay `used` đều đi qua `reserve`.

### 5.1. Hợp đồng của constructor

**Precondition của đường tạo thành công:** `capacity >= 0`. Trên input `capacity < 0`, constructor ném `IllegalArgumentException`, nên không có một instance `TicketPool` được khởi tạo thành công để đưa cho caller.

**Postcondition khi tạo thành công:**

\[
this.capacity = capacity \quad\land\quad this.used = 0
\]

Suy ra bất biến:

\[
I:\quad 0 \le used \le capacity
\]

vì `capacity >= 0` và `used = 0`.

### 5.2. Hợp đồng của `reserve`

Trước phương thức, giả sử I đúng. Để thao tác hoàn tất bình thường:

\[
P:\quad requested > 0 \;\land\; requested \le capacity - used
\]

Sau khi chạy `used += requested`:

\[
Q:\quad used = old(used) + requested
\quad\land\quad capacity = old(capacity)
\]

Kiểm tra bảo toàn I:

1. Từ I, `used >= 0`.
2. Từ P, `requested > 0`, nên `used + requested >= 0`.
3. Từ P, `requested <= capacity - used`, suy ra `used + requested <= capacity`.
4. Vì `0 <= used <= capacity <= Integer.MAX_VALUE` và tổng không vượt `capacity`, phép cộng `used + requested` **không tràn `int`** trên đường bình thường.

Vậy sau thao tác thành công, `0 <= used <= capacity` vẫn đúng. Đây là một **lập luận bảo toàn bất biến** dựa trên cả guard lẫn phạm vi giá trị Java, không chỉ dựa vào tên phương thức.

### 5.3. Hành vi khi điều kiện trước sai

Trong `reserve`, phép kiểm tra xảy ra **trước** lệnh sửa `used`. Nếu `requested <= 0` hoặc vượt số vé còn lại, phương thức ném `IllegalArgumentException` và `used` chưa bị thay đổi bởi phương thức này.

Đây là một **exceptional postcondition** hữu ích:

```text
Nếu guard phát hiện requested không hợp lệ:
    ném IllegalArgumentException
    used_after == used_before
    capacity_after == capacity_before
```

Cam kết này dựa trên **đoạn mã cụ thể** và giả định truy cập tuần tự. Nó không có nghĩa mọi phương thức ném exception đều tự động rollback trạng thái.

### 5.4. Hợp đồng của `remaining`

`remaining()` không ghi field nào trên đường bình thường. Từ invariant `0 <= used <= capacity`, suy ra:

\[
0 \le capacity-used \le capacity
\]

Nên normal postcondition là:

```text
result == capacity - used
result >= 0
Không thay đổi state của TicketPool
```

Phương thức `remaining` thuần đọc giúp bên gọi suy luận dễ hơn, nhưng **không cung cấp cơ chế đồng bộ**. Nếu các thread truy cập `used` đồng thời, cần thiết kế hợp đồng concurrency riêng thay vì mặc định kết quả kiểm tra tại một thời điểm vẫn đúng khi thread khác gọi `reserve`.

## 6. Biểu diễn bằng Hoare logic: `{P} C {Q}`

Một **Hoare triple** có dạng:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó:

- `P`: điều kiện trước.
- `C`: câu lệnh/đoạn chương trình.
- `Q`: điều kiện sau.

Theo nghĩa **partial correctness** truyền thống, bộ ba phát biểu: *nếu P đúng trước khi chạy C và C kết thúc bình thường, thì Q đúng sau khi chạy*. Bản thân bộ ba **không khẳng định C luôn kết thúc**.

Ví dụ:

\[
\{x\ge0 \land x<Integer.MAX\_VALUE\}
\quad x=x+1 \quad
\{x>0\}
\]

Nếu câu lệnh trong ví dụ được hiểu là phép gán `int` Java, tiền điều kiện loại trường hợp overflow và làm mệnh đề đúng.

### Partial correctness và total correctness

| Khái niệm | Bảo đảm được diễn đạt | Còn thiếu gì? |
| --- | --- | --- |
| **Partial correctness** | Nếu thao tác kết thúc bình thường, hậu điều kiện đúng | Không bảo đảm thao tác sẽ kết thúc |
| **Total correctness** | Thao tác kết thúc và đáp ứng hậu điều kiện theo giả định | Cần chứng minh thêm termination, và định nghĩa rõ các đường kết thúc được tính |
| **Exception-aware contract** | Mô tả riêng đường bình thường và đường exception | Cần mô hình chính xác loại exception và state sau exception |

Với Java, phải cẩn thận vì câu lệnh có thể **ném exception**. Một đặc tả chỉ nêu normal postcondition thường không nói gì về trạng thái cuối của đường exception. Các hệ logic/chứng minh giàu hơn có thể dùng nhiều postcondition theo từng kết quả, hoặc mô hình các cạnh exception trong CFG.

### Weakest precondition: suy ngược từ điều kiện sau

Muốn câu lệnh `x = x + 1` bảo đảm `x > 0` sau khi chạy, ta có thể thay `x` trong điều kiện sau bằng biểu thức phía phải:

\[
wp(x := x+1,\ x>0) \ \text{(trên số nguyên toán học)}
\quad \equiv\quad x+1>0
\]

Tuy nhiên, với **`int` Java có tràn**, tính toán `wp` phải dùng ngữ nghĩa bit-vector hoặc có tiền điều kiện ngăn overflow. Chẳng hạn `x >= 0 && x < Integer.MAX_VALUE` đủ mạnh để chứng minh kết quả dương và không tràn, dù không phải điều kiện yếu nhất cho tất cả giá trị `int`.

Điểm chính: công cụ có thể **đi từ trước tới sau** (*forward data-flow*) hoặc **suy yêu cầu từ sau về trước** (*backward reasoning*) để xác định những điều caller phải bảo đảm.

## 7. Bất biến vòng lặp: khởi tạo, bảo toàn và suy kết quả

Xét Java:

```java
static int sumUpTo(int limit) {
    if (limit < 0 || limit > 1_000) {
        throw new IllegalArgumentException();
    }

    int sum = 0;
    int i = 0;

    while (i < limit) {
        i++;
        sum += i;
    }
    return sum;
}
```

Một bất biến vòng lặp hữu ích tại đầu mỗi lần kiểm tra điều kiện là:

\[
I:\quad 0\le i\le limit
\quad\land\quad
sum = \frac{i(i+1)}{2}
\]

**Ba nghĩa vụ chứng minh:**

1. **Khởi tạo:** trước vòng lặp, `i = 0` và `sum = 0` nên I đúng.
2. **Bảo toàn:** nếu I đúng, `i < limit` và chạy thân vòng, `i` tăng một rồi `sum` cộng giá trị `i` mới. Ta có:

   \[
   sum'=\frac{i(i+1)}{2}+(i+1)=\frac{(i+1)(i+2)}{2}
   \]

   và vì `i < limit` trước vòng, `i + 1 <= limit`, nên I tiếp tục đúng.
3. **Kết thúc vòng:** khi điều kiện `i < limit` sai và I đúng, do `i <= limit` nên `i == limit`. Suy ra `sum = limit(limit+1)/2`.

Đầu vào `limit <= 1000` làm tổng tối đa là 500.500, nằm trong `int`. Vì thế số học của triển khai Java trong ví dụ không tràn. Nếu bỏ giới hạn này, công thức trên **số nguyên toán học** không tự chứng minh kết quả Java `int` chính xác.

Một **ranking function** có thể dùng để chứng minh vòng lặp kết thúc là `limit - i`: trên đường vào thân vòng nó là số nguyên dương, và giảm 1 mỗi lượt, trong khi `limit` không đổi. Đây là nghĩa vụ **termination** bổ sung cho chứng minh partial correctness.

## 8. Frame conditions: API được phép thay đổi những gì?

Biết `Q` về kết quả **chưa đủ** khi chương trình có heap mutable.

```java
static int getAndAdvance(Counter counter) {
    int before = counter.value;
    counter.value++;
    return before;
}
```

Giả sử đã kiểm tra `counter != null`. Hậu điều kiện “`result == old(counter.value)`” đúng nhưng **bỏ sót** việc hàm thay đổi `counter.value`. Người gọi cần biết thêm:

```text
result == old(counter.value)
counter.value == old(counter.value) + 1
Không sửa những field khác của Counter
```

Đây là **hợp đồng về tác dụng phụ** hoặc *frame condition*. Trong một số hệ đặc tả, có thể biểu diễn một tập vị trí bộ nhớ được phép ghi (*modifies/assignable clause*).

### Tại sao alias làm hợp đồng khó hơn?

```java
Counter first = new Counter();
Counter second = first;

getAndAdvance(first);
int current = second.value; // Quan sát được cập nhật
```

Nếu `first` và `second` alias cùng object, lời hứa “chỉ sửa `first.value`” vẫn có thể làm thay đổi giá trị đọc qua `second.value`. Nó không có nghĩa `second` là một object khác và bất biến. Phân tích liên thủ tục cần kết hợp **hợp đồng frame** với **points-to/alias analysis** để biết nơi nào chịu tác dụng phụ.

**Điều kiện không sửa** cũng cần nói rõ phạm vi: “không sửa field trực tiếp của object” không nhất thiết nghĩa “không sửa bất kỳ object nào có thể tới qua field tham chiếu”. Hợp đồng về **đồ thị heap** phải phân biệt đối tượng chủ và đối tượng được tham chiếu.

## 9. Annotation diễn đạt hợp đồng, nhưng ai đọc nó?

Trong Java, annotation là **metadata** có cú pháp rõ ràng. Ý nghĩa thực tế phụ thuộc vào compiler, annotation processor, IDE, analyzer, framework hoặc mã runtime **được thiết kế để sử dụng annotation đó**.

| Cách thể hiện | Có được Java/JVM tự cưỡng chế? | Ý nghĩa thực tế |
| --- | --- | --- |
| `@Override` | Java compiler kiểm tra quy tắc override | Đây là annotation có ý nghĩa ngôn ngữ rõ ràng |
| `@Deprecated` | Compiler/IDE có thể cảnh báo theo tùy chọn | Không ngăn runtime gọi API |
| `@NotNull` của Jakarta Validation | **Không** tự động chỉ vì annotation xuất hiện | Cần một bước bean validation được kích hoạt bởi caller/framework |
| Annotation nullness dành cho static analyzer | Phụ thuộc công cụ hỗ trợ và cấu hình | Thường làm giàu giả định về giá trị; không mặc nhiên chèn guard |
| Java `assert condition;` | Mặc định thường tắt nếu không bật assertion khi chạy | Không nên dùng thay guard cho input public API |
| `Objects.requireNonNull(value)` | **Có:** đây là lời gọi Java kiểm tra khi thực thi | Ném NPE nếu giá trị null trên đường chạy tới lệnh |
| `if (...) throw ...` | **Có:** nếu đường đi tới điều kiện và điều kiện đúng | Cưỡng chế hợp đồng bằng mã cụ thể |

Bảng tránh hai ngộ nhận đối lập: **annotation không phải vô dụng**, vì công cụ có thể tận dụng để kiểm tra; nhưng **annotation không tự biến thành guard runtime** nếu không có thành phần tiêu thụ nó.

### Nullness annotation trong phân tích tĩnh

Ví dụ về ý định hợp đồng (cú pháp minh họa, không chọn một thư viện nullness cụ thể):

```java
// Giả định @NonNull được định nghĩa và analyzer hiểu đúng ý nghĩa.
@NonNull String findName(@NonNull String id);
```

Bộ phân tích có thể coi:

- Precondition của caller: `id != null`.
- Postcondition khi trả về bình thường: `result != null`.

Nếu caller gọi `findName(null)`, công cụ có thể cảnh báo **vi phạm tiền điều kiện**. Nếu implementation thực sự có đường `return null;`, một công cụ kiểm tra implementation có thể báo **vi phạm hậu điều kiện**.

Nhưng nếu analyzer **tin annotation mà không kiểm tra implementation**, một annotation sai có thể che mất lỗi NPE downstream. Vì thế quy trình chất lượng cần phân biệt **hợp đồng được khai báo**, **hợp đồng được kiểm tra tĩnh** và **hợp đồng được cưỡng chế runtime**.

## 10. Jakarta Bean Validation và Spring: hợp đồng tại biên

Xét một DTO dùng Jakarta Validation:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Min;

public record CreateOrderRequest(
        @NotBlank String customerId,
        @Min(1) int quantity
) {}
```

Hai annotation nêu **ràng buộc mong muốn**: `customerId` không được null/rỗng/trắng theo ý nghĩa của `@NotBlank`, `quantity >= 1`. Nhưng đoạn này **không tự động ngăn** mọi lời gọi:

```java
CreateOrderRequest request = new CreateOrderRequest("", 0);
```

Java không tự kích hoạt Bean Validation khi constructor record được gọi theo cú pháp trên. Để kiểm tra phải có **Validator được gọi**, hoặc một integration/framework kích hoạt validation tại biên cụ thể. Ví dụ kiểm tra tường minh:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
import java.util.Set;

try (var factory = Validation.buildDefaultValidatorFactory()) {
    Validator validator = factory.getValidator();

    CreateOrderRequest request = new CreateOrderRequest("", 0);
    Set<ConstraintViolation<CreateOrderRequest>> violations =
            validator.validate(request);

    if (!violations.isEmpty()) {
        throw new IllegalArgumentException("Invalid order request");
    }
}
```

Để chạy ví dụ, ứng dụng phải có provider Jakarta Validation và những dependency cần thiết; đoạn code sử dụng `var` và `record` của các phiên bản Java tương ứng. Việc tạo một `ValidatorFactory` cho mỗi request không phải cấu hình khuyên dùng trong ứng dụng thực; ví dụ chỉ minh họa **validation là thao tác được gọi**, không phải một cơ chế tự xảy ra.

Trong Spring MVC, một handler có thể khai báo:

```java
@PostMapping("/orders")
ResponseEntity<Void> create(@Valid @RequestBody CreateOrderRequest request) {
    service.create(request);
    return ResponseEntity.accepted().build();
}
```

Trong một cấu hình Spring phù hợp, binding và validation có thể được kích hoạt khi request đi qua **đường HTTP**. Nhưng nếu một phép gọi Java trực tiếp tới `service.create(...)` không đi qua bước validation đó, **không nên suy ra** các annotation DTO đã luôn được cưỡng chế.

**Điểm cần kiểm tra:** annotation nằm ở đâu, thành phần nào xử lý, validation group nào được áp dụng, handler/service được gọi qua đường nào, và điều kiện dữ liệu có thể đổi sau validation không. Một static analyzer dựa vào hợp đồng framework phải công bố hoặc mô hình hóa các tiền đề ấy.

## 11. Không dùng Java `assert` thay hợp đồng đầu vào công khai

Xét:

```java
static int divide(int total, int divisor) {
    assert divisor != 0 : "divisor must not be zero";
    return total / divisor;
}
```

Trong một JVM thông thường khi assertion không được bật, `assert` không thực thi kiểm tra. Nếu `divisor == 0`, phép chia số nguyên vẫn gây `ArithmeticException`. Nếu bật assertions (ví dụ option runtime `-ea`), mã có thể ném `AssertionError` sớm hơn.

Với **input không tin cậy** hoặc tiền điều kiện public API cần được cưỡng chế runtime, dùng guard:

```java
static int divide(int total, int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must not be zero");
    }
    return total / divisor;
}
```

`assert` vẫn hữu ích cho các **giả định nội bộ** vốn phải đúng nếu chương trình được viết đúng, khi việc bật/tắt assertion không làm thay đổi các nghĩa vụ an toàn của API. Nhưng việc kiểm tra quyền, validation của request hoặc một điều kiện tránh thao tác nguy hiểm **không nên phụ thuộc vào trạng thái bật/tắt assert**.

## 12. Hợp đồng khi kế thừa: không làm caller cũ thất vọng

Một lớp con override một phương thức phải chú ý tới **behavioral subtyping** và **nguyên tắc thay thế Liskov** (*Liskov Substitution Principle*). Nếu một object của subtype được truyền vào chỗ chấp nhận base type, người gọi dựa trên hợp đồng base phải tiếp tục có thể sử dụng nó đúng cách.

Tư duy hợp đồng:

- **Không làm tiền điều kiện mạnh hơn** so với hợp đồng base: subtype không được từ chối những đầu vào mà base đã chấp nhận theo cam kết.
- **Không làm hậu điều kiện yếu hơn**: subtype phải giữ ít nhất những gì base cam kết sau khi hoàn tất bình thường.
- **Bảo toàn các bất biến liên quan** và quy tắc tác dụng phụ/exception mà caller base có quyền dựa vào.

Ví dụ thiết kế sai về mặt hợp đồng:

```java
interface Formatter {
    // Contract: accepts every non-null String; returns non-null String.
    String format(String input);
}

final class RestrictiveFormatter implements Formatter {
    @Override
    public String format(String input) {
        Objects.requireNonNull(input);
        if (input.isBlank()) {
            throw new IllegalArgumentException("blank input");
        }
        return input.trim();
    }
}
```

Nếu hợp đồng của `Formatter` **chấp nhận mọi chuỗi khác null**, bao gồm `""` và `"   "`, thì `RestrictiveFormatter` đã **thêm** yêu cầu “không được blank”. Caller đã được base hứa hỗ trợ chuỗi trắng có thể bị subtype từ chối.

Cách khắc phục là giữ hợp đồng base, hoặc định nghĩa lại yêu cầu ngay trong base interface và áp thống nhất cho mọi implementation. Việc mã **biên dịch được** không chứng minh đã giữ đúng behavioral contract.

### Trả về và nullness

Giả sử base API bảo đảm trả về `NON_NULL`. Subtype không được nới lời hứa thành “có thể null” nếu caller dựa vào base để dereference an toàn. Ngược lại, một subtype trả kết quả luôn non-null khi base cho phép null thường là **hậu điều kiện mạnh hơn**, có ích cho caller, miễn không phá các nghĩa vụ khác.

Java compiler chỉ kiểm tra **những quy tắc override được ngôn ngữ quy định** như kiểu trả về tương thích và giới hạn checked exception. Compiler thông thường không tự chứng minh được toàn bộ tiền điều kiện nghiệp vụ, bất biến hay hậu điều kiện của từng implementation.

## 13. Hợp đồng trên đường exception: đừng tưởng tự rollback

Một normal postcondition thường **không áp dụng** nếu phương thức ném exception. Xét:

```java
final class Ledger {
    private int processed;

    void process(String input) {
        processed++;              // Đã thay đổi state
        Objects.requireNonNull(input);
        // Xử lý input...
    }
}
```

Nếu `input == null`, phương thức ném `NullPointerException` sau khi `processed` **đã tăng**. Không thể suy ra “có exception thì state không đổi”.

Có thể chuyển guard lên trước:

```java
void process(String input) {
    Objects.requireNonNull(input, "input");
    processed++;
    // Xử lý input...
}
```

Với **đường null ngay tại guard**, `processed` chưa bị thay đổi. Tuy nhiên, nếu các thao tác **sau** `processed++` lại ném exception, state vẫn có thể đã đổi. Muốn có hợp đồng “tất cả lỗi đều rollback”, cần một thiết kế đảm bảo **exception safety** phù hợp: xác thực trước mọi side effect, tính toán trên bản sao rồi commit, hoặc cơ chế transaction/compensation có phạm vi rõ ràng.

### Transaction cũng là hợp đồng có điều kiện

`@Transactional` trong Spring có thể gắn transaction cho các đường gọi được framework intercept phù hợp. Nó không phải cú pháp Java tự bảo đảm atomicity cho mọi lần gọi, mọi nguồn dữ liệu và mọi side effect ngoài database. Có thể có self-invocation tránh proxy, transaction manager không quản lý tài nguyên liên quan hoặc quy tắc rollback khác nhau theo exception và cấu hình.

Vì thế, một static analyzer không nên tự suy luận “cứ thấy `@Transactional` thì mọi thay đổi heap, file và database đều được rollback”. Cần mô hình phạm vi transaction và hợp đồng thực của framework.

## 14. Hợp đồng và dữ liệu không tin cậy: validation khác sanitization

Một API có thể có tiền điều kiện như `name != null` hoặc `name.length() <= 100`. Các điều kiện đó giúp tránh lỗi nullness hoặc giới hạn dữ liệu, nhưng **không bảo đảm** dữ liệu phù hợp với mọi sink bảo mật.

Xét:

```java
static void lookup(Connection connection, String name) throws SQLException {
    Objects.requireNonNull(name);

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        // Xử lý kết quả
    }
}
```

Tiền điều kiện `name != null` được kiểm tra runtime, nhưng giá trị `name` **vẫn là input không tin cậy** nếu đến từ request. Nối giá trị ấy vào SQL có thể tạo nguy cơ SQL injection.

Cách xử lý đúng cho **tham số giá trị**:

```java
static void lookup(Connection connection, String name) throws SQLException {
    Objects.requireNonNull(name);

    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            // Xử lý kết quả
        }
    }
}
```

Hợp đồng API bảo mật có thể diễn đạt:

- **Source:** `name` có thể do người dùng điều khiển.
- **Precondition về nullness:** `name != null`.
- **Sink:** một câu SQL được thực thi.
- **Yêu cầu:** dữ liệu giá trị phải được truyền qua parameterization, không ghép thành cú pháp truy vấn.

**Không có sanitizer phổ quát cho mọi ngữ cảnh**: mã hóa HTML không phải cách bảo vệ SQL, và validation “chỉ chữ/số” không phải sự thay thế tổng quát cho prepared statements. Một bộ phân tích taint phải hiểu **hợp đồng API tại sink**, không chỉ annotation tên “safe”.

## 15. Bộ phân tích tĩnh sử dụng hợp đồng như thế nào?

Một công cụ phân tích CFG/luồng dữ liệu có thể xử lý một lời gọi phương thức theo hai hướng:

1. **Phân tích implementation:** đi vào thân hàm và suy ra những gì xảy ra trên các đường bình thường/exception.
2. **Dùng hợp đồng hoặc summary:** không cần mở toàn bộ thân hàm; dùng precondition, postcondition, tập field được sửa và những exception đã mô tả.

Ví dụ:

```text
Call site:
    String name = repository.findName(id);
    int n = name.length();

Declared/summarized contract of findName:
    requires id != null
    ensures result != null   // Chỉ trên đường trả về bình thường
```

Nếu analyzer **tin** `ensures result != null` và không phát hiện vi phạm ở implementation, nó có thể xem `name.length()` an toàn với NPE do receiver null. Sự tin tưởng này có thể đúng nếu hợp đồng được kiểm chứng, hoặc có thể tạo **false negative** nếu implementation đôi khi trả null.

Nếu công cụ không biết summary, nó có thể bảo thủ coi return value là `MAYBE_NULL` rồi báo **possible null dereference**, tạo ra **false positive** nếu API thật sự luôn trả non-null.

### Mô hình hóa một phương thức không có source

Với lời gọi thư viện chỉ có bytecode hoặc API bên ngoài, analyzer có thể không mở được toàn bộ thân hàm. Hợp đồng chính xác là một **cầu nối thông tin**:

| Thông tin hợp đồng | Giúp phân tích gì? |
| --- | --- |
| `requires parameter != null` | Phát hiện caller vi phạm; lọc trạng thái đầu vào khi đúng |
| `ensures result != null` | Chứng minh dereference sau lời gọi an toàn trên đường bình thường |
| `ensures result >= 0` | Giới hạn khoảng giá trị cho kiểm tra index/size |
| `modifies receiver.field` | Theo dõi heap side effect, alias và taint |
| `throws ... if condition` | Bổ sung cạnh exception vào CFG, tránh giả định mọi lời gọi đều trả về |
| `result aliases parameter` | Nối luồng dữ liệu và các thay đổi đối tượng qua lời gọi |
| `pure / no state change` | Giữ thông tin về những vị trí heap không bị sửa, nếu cam kết đúng |

**Độ chính xác của summary quyết định độ tin cậy của suy luận.** Một summary quá rộng có thể tạo cảnh báo sai; một summary bỏ sót side effect hoặc đường exception có thể khiến analyzer kết luận an toàn sai.

### Inference khác verification

- **Contract inference:** công cụ suy một tính chất có vẻ đúng từ mã và mô hình.
- **Contract verification:** công cụ kiểm tra implementation có thỏa hợp đồng đã khai báo không.
- **Contract assumption:** công cụ tạm tin hợp đồng ở call site mà chưa hoặc không kiểm tra implementation.
- **Runtime validation:** mã/phần mềm thực sự kiểm tra điều kiện khi chương trình chạy.

Bốn công việc này không thay thế được nhau. Một kết luận “return non-null theo annotation” cần xác định là kết quả **được chứng minh**, **được suy ra**, hay chỉ **được giả định**.

## 16. Sai hợp đồng dẫn đến false positive và false negative

### False positive vì công cụ không biết điều kiện sau

```java
static String createLabel() {
    return "READY";
}

static int labelLength() {
    String label = createLabel();
    return label.length();
}
```

Trong đoạn code minh họa này, `createLabel()` luôn trả chuỗi literal khác null. Nếu analyzer không thấy implementation và không có summary, nó có thể coi kết quả `MAYBE_NULL` rồi báo ở `length()`. Hợp đồng đúng “normal return non-null” giúp giảm cảnh báo này.

### False negative vì tin annotation sai

```java
// Giả sử @NonNull có ý nghĩa theo một công cụ phân tích được cấu hình.
@NonNull
static String maybeName(boolean ok) {
    return ok ? "OK" : null;
}
```

Khi `ok == false`, implementation thực sự trả `null`. Nếu công cụ tin `@NonNull` mà không kiểm tra thân hàm, một lời gọi `maybeName(false).length()` có thể không bị cảnh báo dù có đường NPE. Đây là **false negative do giả định hợp đồng sai**.

Nếu analyzer kiểm tra implementation, nó có thể báo vi phạm tại `return null`. Vì thế, annotation có giá trị nhất khi đi cùng chính sách **kiểm tra tính nhất quán**.

### False positive vì bỏ sót precondition đã được cưỡng chế

```java
static int guardedLength(String text) {
    Objects.requireNonNull(text);
    return text.length();
}
```

Nếu phân tích **đường bình thường** sau `requireNonNull`, `text` chắc chắn khác null. Công cụ không mô hình hóa hậu điều kiện của `Objects.requireNonNull` có thể báo NPE ở `length()`. Trong khi đó, việc truyền `null` vẫn làm phương thức ném NPE ngay tại guard, nên không được viết một kết luận quá rộng kiểu “phương thức không thể ném NPE”.

**Quy tắc triage:** xem công cụ đang cảnh báo **tại vị trí nào, trên đường nào**, và báo về **vi phạm precondition** hay **khả năng lỗi sau khi guard đã chạy**.

## 17. Hợp đồng trong thiết kế đồng thời và callback

Một bất biến như `0 <= used <= capacity` ở `TicketPool` có thể được chứng minh cho các lời gọi **tuần tự**, nhưng không tự động có nghĩa phương thức `reserve` an toàn khi hai thread gọi đồng thời:

```java
// Hai thread cùng có thể đọc số vé còn lại,
// cùng vượt qua guard rồi cùng cập nhật used.
pool.reserve(1);
```

Vì `used += requested` không phải cập nhật nguyên tử, một triển khai không đồng bộ có thể có **lost update** hoặc điều kiện kiểm tra–cập nhật không còn đúng theo quan hệ thời gian giữa hai thread. Muốn cam kết **linearizability** hoặc tính đúng đắn đồng thời, cần thiết kế đồng bộ phù hợp, chẳng hạn lock hoặc cơ chế atomic và chứng minh cho interleavings tương ứng.

Một điều kiện trước chỉ kiểm tra tại đầu phương thức có thể bị phá vỡ ngay sau đó bởi luồng khác. Với dữ liệu mutable chia sẻ, tiền điều kiện và invariant phải đi cùng **điều kiện sở hữu, visibility, synchronization và atomicity**.

Tương tự, một callback do framework gọi có thể tái nhập vào đối tượng khi invariant đang tạm thời bị phá. Nếu một phương thức public gọi mã do bên ngoài cung cấp ở giữa hai phép gán, caller/callback có thể quan sát trạng thái trung gian. Khi đó hợp đồng “invariant chỉ đúng khi trả về” có thể không đủ.

## 18. Quy trình viết và kiểm tra hợp đồng cho một API Java

Một quy trình hữu ích khi thiết kế hoặc rà soát API:

1. **Chọn phạm vi:** phương thức, constructor, class, interface hay một endpoint; xác định các caller và đường gọi thực tế.
2. **Liệt kê input hợp lệ:** nullness, miền số, định dạng, trạng thái đối tượng, quyền và ràng buộc liên tham số.
3. **Viết normal postconditions:** kết quả, tác dụng phụ, thay đổi heap và quan hệ với trạng thái đầu vào.
4. **Viết exceptional behavior:** loại exception, điều kiện phát sinh và những gì được bảo toàn sau lỗi.
5. **Chọn bất biến:** thuộc tính đúng sau khởi tạo và tại những biên public/callback/concurrency nào.
6. **Kiểm tra overflow, alias, I/O và môi trường:** đảm bảo hợp đồng dùng đúng **ngữ nghĩa Java** và điều kiện triển khai.
7. **Đặt cơ chế cưỡng chế:** guard runtime, validator, static checker, test hoặc verifier; ghi rõ trách nhiệm caller/callee.
8. **Kiểm tra các override và thư viện phụ thuộc:** subtype có giữ hợp đồng base không? Summary có đúng phiên bản API không?
9. **Đưa vào CI:** theo dõi cảnh báo vi phạm mới, regression test và các giả định chưa được chứng minh.
10. **Cập nhật hợp đồng cùng mã:** code thay đổi có thể khiến annotation hoặc JavaDoc trở nên sai, gây nguy hiểm hơn thiếu annotation.

### Một mẫu tài liệu hợp đồng ngắn

```text
API: TicketPool.reserve(int requested)

Preconditions for normal completion:
  0 <= used <= capacity
  requested > 0
  requested <= capacity - used

Normal postconditions:
  used_after == used_before + requested
  capacity_after == capacity_before

Exceptional behavior:
  Invalid request -> IllegalArgumentException before changing used

Class invariant:
  capacity >= 0
  0 <= used <= capacity

Frame:
  Only used is mutable by reserve; capacity does not change

Assumptions:
  Sequential access; no reflection/JNI mutation of private state
```

Mẫu này **không tự động được Java hay IDE thực thi**. Nó là cơ sở để triển khai guard, viết test, tạo summary cho analyzer hoặc chứng minh bằng công cụ hỗ trợ hợp đồng.

## 19. Tích hợp hợp đồng vào IDE, build và CI

| Tầng | Vai trò thực tế | Giới hạn cần ghi nhớ |
| --- | --- | --- |
| **IDE** | Kiểm tra nullable/non-null, kiểu, luồng dữ liệu gần điểm gọi; hiển thị JavaDoc và annotation | Không tự chứng minh toàn bộ side effect liên thủ tục hoặc framework |
| **Java compiler** | Thực thi các quy tắc ngôn ngữ như kiểu, override, definite assignment | Không tự kiểm tra mọi điều kiện nghiệp vụ và annotation tùy ý |
| **Static analyzer trong build** | Kiểm tra việc gọi API theo summary; cảnh báo nullness, phạm vi giá trị, resource | Tùy rule, hỗ trợ annotation, mô hình thư viện và phạm vi mã |
| **Validator runtime** | Thực sự kiểm tra một tập constraint khi **được gọi/kích hoạt** | Không tự kiểm tra mọi đường gọi/không thay thế mọi điều kiện bảo mật |
| **JUnit/integration test** | Quan sát kết quả/hành vi với những input và môi trường cụ thể | Không chứng minh mọi input và mọi thread interleaving |
| **CI/SAST chuyên sâu** | Phân tích source–sink, heap, API contract và cảnh báo mới | Có thể gặp false positive, false negative và giới hạn ngân sách |

Các công cụ Java như Error Prone, PMD, SpotBugs hoặc các engine SAST chuyên sâu không nhất thiết hiểu giống nhau về nullness annotation, Bean Validation, Spring transaction và summary của API. Cần kiểm tra **quy tắc và phiên bản công cụ cụ thể**, không mặc định một công cụ hiểu mọi hợp đồng chỉ vì nó phân tích tĩnh.

Một pipeline hợp lý có thể **bắt đầu từ compiler và quy tắc nhẹ**, sau đó chạy phân tích sâu trên vùng quan trọng. Khi thay annotation hoặc thêm summary, cần so sánh số cảnh báo mới, lỗi xác nhận được và cảnh báo bị mất; **ít cảnh báo hơn không tự chứng minh phân tích tốt hơn** nếu summary sai.

### Khi nhận một cảnh báo về contract

Hãy hỏi:

- Cảnh báo là **caller vi phạm P** hay **callee vi phạm Q/I**?
- Đây là hợp đồng từ **mã kiểm tra runtime**, annotation, JavaDoc hay tóm tắt của analyzer?
- Công cụ đã **kiểm chứng** hợp đồng hay chỉ tin nó?
- Đường gọi qua framework có thực sự kích hoạt validation/proxy?
- Có đường exception, alias hoặc concurrency phá giả định không?
- Có thể tạo unit test/trace để chứng minh hay bác bỏ đường được báo không?

Đặt trạng thái **chưa xác minh** khi thiếu chứng cứ. Một cảnh báo có thể phát hiện lỗi thực; cũng có thể phản ánh một assumption thiếu, sai, hoặc mô hình quá thô.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có `@NotNull` là runtime không bao giờ nhận null.” | Phụ thuộc thành phần xử lý annotation và đường gọi; Java không tự cưỡng chế mọi annotation. |
| “Precondition nghĩa là phương thức bắt buộc tự kiểm tra.” | Precondition là hợp đồng; có thể được caller bảo đảm, hoặc callee chọn guard runtime. |
| “Postcondition luôn đúng kể cả khi phương thức ném exception.” | Normal postcondition thường chỉ nói về đường kết thúc bình thường; đường lỗi cần hợp đồng riêng. |
| “Exception tự rollback mọi thay đổi.” | Mã có thể đã sửa heap/file/DB trước khi ném lỗi; cần bảo đảm exception safety hoặc transaction phù hợp. |
| “Invariant phải đúng sau từng phép gán nội bộ.” | Cần xác định các biên quan sát; callback/concurrency có thể khiến trạng thái trung gian quan trọng. |
| “`assert` là cách validate request đáng tin.” | Assertion Java có thể bị tắt; input ngoài cần guard/validator hoạt động thật. |
| “`final` làm toàn bộ object graph bất biến.” | `final` field tham chiếu không tự làm đối tượng được trỏ tới bất biến. |
| “Compiler chấp nhận override tức giữ đúng hợp đồng.” | Compiler kiểm tra quy tắc ngôn ngữ, không chứng minh mọi điều kiện nghiệp vụ. |
| “Gắn một annotation non-null sẽ sửa cảnh báo.” | Annotation sai có thể che lỗi, tạo false negative. |
| “Có validation đầu vào nên an toàn SQL injection.” | Validation và parameterization/sink-specific security khác nhau. |
| “Không có cảnh báo nghĩa là các hợp đồng đều đúng.” | Phạm vi rule, source/bytecode, entrypoint, models và ngân sách có giới hạn. |

## 21. Bài tập tự kiểm tra

### Bài 1 — Xác định P, Q và exception

```java
static int doublePositive(int x) {
    if (x <= 0 || x > Integer.MAX_VALUE / 2) {
        throw new IllegalArgumentException();
    }
    return x * 2;
}
```

Hãy viết điều kiện trước cho đường hoàn tất bình thường, điều kiện sau của kết quả và hành vi khi input không hợp lệ. Vì sao cần cận trên?

### Bài 2 — Bảo toàn bất biến đối tượng

Cho `TicketPool` có `capacity = 10`, `used = 7`. Gọi `reserve(2)` và `reserve(4)` lần lượt. Hãy xác định state/exception sau từng thao tác và giải thích vì sao invariant được bảo toàn.

### Bài 3 — Bình thường và ngoại lệ

```java
static void process(Counter c, String value) {
    c.value++;
    Objects.requireNonNull(value);
}
```

Nếu `value == null` và `c` khác null, điều gì xảy ra với `c.value`? Có thể dùng normal postcondition để khẳng định trạng thái không đổi không?

### Bài 4 — Hoare triple và vòng lặp

Một chứng minh có `{P} C {Q}` với ý nghĩa partial correctness. Đã đủ kết luận `C` chắc chắn dừng chưa? Muốn chứng minh vòng lặp kết thúc, thông tin nào có ích?

### Bài 5 — Bean Validation

Một record có field được gắn `@NotBlank`. Caller trực tiếp dùng `new` để tạo record với chuỗi trống. Java có tự ném exception do `@NotBlank` không? Cần cơ chế nào để kiểm tra?

### Bài 6 — Thay thế hành vi

Base interface cho phép mọi chuỗi non-null, nhưng implementation mới lại ném exception khi nhận chuỗi rỗng. Điều gì bị vi phạm và nên sửa ở đâu?

### Bài 7 — Taint và API contract

Một phương thức kiểm tra `input != null` rồi nối `input` vào chuỗi SQL trước `executeQuery`. Tiền điều kiện nào đã được bảo đảm, và vì sao chưa thể kết luận an toàn bảo mật?

### Bài 8 — Nhận diện false positive và false negative

Công cụ coi `repository.load()` luôn trả non-null nhờ annotation, nhưng có nhánh `return null`. Rủi ro gì? Ngược lại, implementation luôn trả `"OK"` mà công cụ không có summary thì có thể xuất hiện cảnh báo gì?

### Bài 9 — Frame condition và alias

Hai biến `a` và `b` cùng trỏ một object. Một method thay `a.count` và contract ghi “chỉ sửa field `count` của object nhận vào”. Có thể suy ra `b.count` không đổi không?

### Gợi ý đáp án

1. `P: 1 <= x <= Integer.MAX_VALUE / 2`. `Q: result == 2*x` và `result > 0`, không tràn. Input ngoài P ném `IllegalArgumentException`. Cận trên ngăn overflow `int`.
2. Từ `used=7`, `reserve(2)` hợp lệ, state thành `used=9`, `remaining=1`. Gọi `reserve(4)` tiếp theo không hợp lệ, ném `IllegalArgumentException` trước khi ghi; `used` vẫn 9. Cả hai trường hợp giữ `0 <= used <= 10`.
3. `c.value` đã tăng trước khi `Objects.requireNonNull` ném NPE. Không; normal postcondition không áp vào đường exception, và exception không tự rollback.
4. Chưa. Partial correctness chỉ ràng buộc kết quả **nếu** kết thúc bình thường. Có thể cần ranking function giảm trong miền có thứ tự tốt và chứng minh điều kiện lặp tương ứng.
5. Không. Phải gọi Jakarta Validator hoặc sử dụng integration có kích hoạt validation đúng trên đường gọi đó.
6. Implementation đã **tăng cường precondition** so với base, vi phạm behavioral subtyping. Cần giữ hợp đồng của base ở implementation, hoặc thay hợp đồng interface và kiểm tra tính tương thích của tất cả caller/implementation.
7. Đã bảo đảm input khác null trên đường sau guard. Điều này không ngăn ký tự điều khiển cấu trúc SQL; dùng `PreparedStatement` với tham số đúng ngữ cảnh và rà soát đường source–sink.
8. Tin annotation sai có thể tạo **false negative** ở caller. Thiếu hậu điều kiện non-null khi implementation đúng có thể tạo **false positive** tại dereference.
9. Không. Vì `a` và `b` alias, cả hai đường `a.count` và `b.count` chỉ cùng ô field; frame condition mô tả vị trí heap được sửa, không bảo đảm biến tham chiếu khác không quan sát được thay đổi.

**Ghi nhớ:** **Điều kiện trước** mô tả nghĩa vụ của caller, **điều kiện sau** là cam kết của callee khi kết thúc bình thường, và **bất biến** là tính chất phải được bảo toàn ở những biên đã xác định. Hợp đồng tốt còn nêu **exception, frame condition, giả định đồng thời và môi trường**. Với Java, annotation có thể cung cấp thông tin quý giá cho phân tích tĩnh, nhưng chỉ đáng tin khi biết **ai thực thi, ai kiểm tra và ai chỉ đang giả định**. Đó là nền tảng để đọc cảnh báo SAST có cơ sở và giảm cả false positive lẫn false negative trong IDE, build, CI.
