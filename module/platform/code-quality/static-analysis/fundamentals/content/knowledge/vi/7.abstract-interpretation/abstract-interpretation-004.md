# Trừu tượng hóa khoảng giá trị và thông tin null

## 1. Vì sao phân tích tĩnh cần trừu tượng hóa giá trị?

Một chương trình Java nhận đầu vào chưa biết, có thể rẽ nhiều nhánh và lặp nhiều lần. Nếu cố chạy chương trình với **mọi** đầu vào và ghi lại mọi trạng thái, ta sẽ đối mặt với không gian giá trị rất lớn, thậm chí vô hạn theo mô hình toán học của các hệ thống có bộ nhớ, I/O và số vòng lặp không bị chặn trước. Phân tích tĩnh cần một cách biểu diễn ngắn gọn nhiều trạng thái cùng lúc.

**Diễn giải trừu tượng (abstract interpretation)** là khuôn khổ suy luận thay một tập trạng thái cụ thể bằng một trạng thái **trừu tượng** dễ tính toán hơn. Hai dạng thông tin thường dùng trong phân tích mã Java là:

- **Khoảng giá trị (interval):** thay vì biết một biến `int` bằng chính xác số nào, công cụ biết nó nằm trong một khoảng, chẳng hạn `count ∈ [0, 10]`.
- **Thông tin khả năng null (nullness/nullability):** thay vì biết địa chỉ đối tượng cụ thể, công cụ biết một tham chiếu chắc chắn là `null`, chắc chắn **khác `null`**, hoặc **có thể là `null`**.

Bài học **Trừu tượng hóa khoảng giá trị và thông tin null** thuộc chương **Diễn giải trừu tượng** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Các miền trừu tượng này giúp công cụ phát hiện truy cập `null`, điều kiện luôn đúng/sai, phép chia có thể cho mẫu số bằng `0`, chỉ số vượt biên và các đường đi không khả thi. Chúng cũng là cơ sở để giải thích **false positive** khi tích hợp bộ phân tích Java vào IDE, build và CI.

Sau bài này, bạn có thể:

1. Chuyển một tập giá trị cụ thể thành biểu diễn khoảng và trạng thái nullness.
2. Hiểu thứ tự chính xác, phép hợp (*join*), phép giao (*meet*) và hàm chuyển (*transfer function*).
3. Theo dõi trạng thái qua gán, nhánh `if`, phép đọc mảng, lời gọi phương thức và vòng lặp.
4. Mô tả vì sao cần *fixpoint*, *widening* và đôi khi *narrowing*.
5. Đánh giá cảnh báo Java dựa trên giới hạn của miền trừu tượng, nhất là overflow, quan hệ giữa biến và thay đổi trạng thái.

## 2. Từ tập giá trị cụ thể sang một trạng thái trừu tượng

Giả sử `level` trong một chương trình chỉ có thể nhận các giá trị cụ thể `{2, 4, 7}`. Ta có thể thay cả tập bằng khoảng **`[2, 7]`**. Cách biểu diễn này ngắn gọn nhưng **mất thông tin**: `[2, 7]` cũng bao gồm `3`, `5`, `6`, mặc dù các giá trị ấy không hề nằm trong tập ban đầu.

```text
Tập cụ thể có thể xảy ra:   {2, 4, 7}
Trừu tượng hóa bằng khoảng: [2, 7]
Các giá trị bị bổ sung:    {3, 5, 6}
```

Với tham chiếu:

```java
String name = chooseDefault ? "guest" : null;
```

Nếu không biết `chooseDefault`, công cụ có thể mô tả `name` bằng trạng thái **MaybeNull**. Trạng thái này đại diện cho cả `null` và mọi tham chiếu khác `null` có thể phù hợp với kiểu của biến.

### 2.1. Tính bảo thủ và mục tiêu soundness

Một phân tích **xấp xỉ bao trên (over-approximation)** cố gắng bảo đảm: mọi trạng thái chạy thực tế thuộc phạm vi mô hình đều nằm trong tập trạng thái mà kết quả trừu tượng đại diện. Nếu phân tích là **sound đối với một thuộc tính và các giả định đã nêu**, kết luận “không có lỗi thuộc loại đó” có thể có ý nghĩa chứng minh trong mô hình. Tuy nhiên, xấp xỉ bao trên có thể giữ thêm các trạng thái không thực sự xảy ra nên vẫn báo **false positive**.

Hai phép biến đổi khái niệm:

- **Trừu tượng hóa `α`:** đi từ tập trạng thái cụ thể sang một giá trị trừu tượng, ví dụ `α({2, 4, 7}) = [2, 7]`.
- **Cụ thể hóa `γ`:** giải thích giá trị trừu tượng đại diện cho những trạng thái nào, ví dụ `γ([2, 7]) = {2, 3, 4, 5, 6, 7}` trong miền `int`.

Một diễn giải trừu tượng đúng theo mục tiêu bao trên phải giữ được quan hệ: **tập giá trị thật nằm trong tập do `γ` mô tả** ở mỗi điểm chương trình quan trọng. Không phải mọi công cụ phân tích thực tế đều sound tuyệt đối trên toàn Java: reflection, native code, concurrent mutation, cấu hình thiếu classpath hoặc giới hạn tài nguyên có thể ảnh hưởng đến kết luận. Vì vậy, cần biết **phạm vi và giả định** của công cụ trước khi dùng kết quả như một bảo đảm.

## 3. Miền khoảng giá trị: `Interval`

### 3.1. Phần tử của miền

Một phần tử khoảng thường được viết `[l, u]`, với `l` là cận dưới và `u` là cận trên (`l <= u`). Một miền khoảng đơn giản chứa:

| Ký hiệu | Ý nghĩa | Tập cụ thể đại diện |
| --- | --- | --- |
| `[5, 5]` | Biến chắc chắn bằng `5` | `{5}` |
| `[0, 10]` | Biến nằm từ `0` đến `10`, kể cả hai đầu | `{0, 1, ..., 10}` |
| `[−∞, 4]` | Có cận trên, chưa biết cận dưới | Mọi số không vượt quá `4` trong miền số được mô hình hóa |
| `⊤` (*top*) | Chưa có giới hạn hữu ích về giá trị | Mọi giá trị có thể có của kiểu đang xét |
| `⊥` (*bottom*) | Không có giá trị/trạng thái nào | Tập rỗng `∅` |

Các ký hiệu `−∞` và `+∞` ở trên thường dùng khi giới thiệu khoảng trên **số nguyên toán học**. Khi phân tích `int` Java, tập giá trị thực chỉ từ `Integer.MIN_VALUE` đến `Integer.MAX_VALUE`; một biểu diễn `⊤` cho `int` có thể tương ứng khoảng hữu hạn ấy. Không được diễn giải `+∞` như một giá trị có thể lưu trong biến `int` Java.

### 3.2. Thứ tự độ chính xác và phép hợp `join`

Viết `a ⊑ b` nếu `a` **chính xác ít nhất bằng** `b`, nghĩa là `γ(a) ⊆ γ(b)`. Chẳng hạn:

```text
[2, 2] ⊑ [0, 10] ⊑ ⊤
⊥ ⊑ [2, 2]
```

Khi hai đường điều khiển nhập lại, công cụ thường dùng **join `⊔`** để tìm một khoảng chứa cả hai trạng thái:

```text
[2, 4] ⊔ [8, 10] = [2, 10]
[5, 5] ⊔ [9, 9] = [5, 9]
⊥ ⊔ [3, 7]      = [3, 7]
```

Với khoảng không rỗng, join lấy **cận dưới nhỏ hơn** và **cận trên lớn hơn**. Nhờ đó, mọi giá trị của hai nhánh đều được giữ; đổi lại, phép hợp có thể thêm những giá trị chỉ là khả năng xấp xỉ.

### 3.3. Phép giao `meet` để thu hẹp theo điều kiện

**Meet `⊓`** trong miền khoảng tương ứng với phần giao của hai khoảng nếu phần giao vẫn không rỗng:

```text
[0, 10] ⊓ [5, 20] = [5, 10]
[0, 10] ⊓ [20, 30] = ⊥
```

Giả sử tại một điểm trong chương trình biết `x ∈ [0, 10]`. Khi đi theo nhánh `if (x >= 7)`, công cụ có thể thu hẹp trạng thái thành `x ∈ [7, 10]`. Trên nhánh `else`, trạng thái thành `x ∈ [0, 6]`. Đây là **branch refinement/filtering**: điều kiện `if` cung cấp thông tin mới, nhưng cần thực hiện cả phép thu hẹp phù hợp với ngữ nghĩa Java của biểu thức.

## 4. Hàm chuyển khoảng theo phép gán và phép tính

Hàm chuyển (*transfer function*) mô tả cách một câu lệnh cập nhật trạng thái trừu tượng. Trong miền khoảng trên số nguyên toán học, có thể minh họa:

| Biểu thức hoặc lệnh | Trạng thái đầu vào | Trạng thái đầu ra / dự đoán |
| --- | --- | --- |
| `x = 5;` | `x` chưa biết | `x = [5, 5]` |
| `y = x + 3;` | `x = [2, 6]` | `y = [5, 9]` |
| `z = a - b;` | `a = [8, 12]`, `b = [1, 3]` | `z = [5, 11]` |
| `w = a * b;` | `a = [2, 4]`, `b = [−3, 5]` | `w = [−12, 20]` |
| `if (x < 4)` đi nhánh đúng | `x = [0, 9]` | `x = [0, 3]` |
| `if (x < 4)` đi nhánh sai | `x = [0, 9]` | `x = [4, 9]` |

Các phép cộng/trừ/nhân ở bảng trên giả định **không tràn số khi biểu diễn kết quả**. Một analyzer Java đúng cần sử dụng ngữ nghĩa số nguyên có dấu với độ rộng cố định, hoặc mở rộng kết quả về khoảng an toàn hơn khi việc wrap-around có thể xảy ra.

### 4.1. Phép nhân và phép chia phức tạp hơn phép cộng

Với hai khoảng `[a, b]` và `[c, d]` trên số nguyên toán học, khoảng bao kết quả nhân thường lấy giá trị nhỏ nhất/lớn nhất trong bốn tích `ac`, `ad`, `bc`, `bd`. Phép chia cần chú ý thêm **mẫu số có thể bằng `0`**:

```java
static int ratio(int numerator, int denominator) {
    return numerator / denominator;
}
```

Nếu `denominator ∈ [−2, 3]`, miền này **bao gồm `0`**; vì vậy phép chia có thể ném `ArithmeticException`. Nếu có kiểm tra:

```java
if (denominator == 0) {
    throw new IllegalArgumentException("zero denominator");
}
return numerator / denominator;
```

Trên đường bình thường đến phép chia, mẫu số **khác `0`**. Một **miền khoảng đơn** không biểu diễn chính xác hợp hai đoạn `[-2, -1] ∪ [1, 3]` bằng một khoảng duy nhất; nếu chỉ join thành `[-2, 3]`, nó lại chứa `0`. Bộ phân tích có thể cần **phân nhánh riêng**, miền giữ tập khoảng hoặc miền bổ sung tính *non-zero* để giữ kết luận mẫu số an toàn.

### 4.2. Phép toán Java không giống mọi phép toán trên số nguyên toán học

```java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;       // Integer.MIN_VALUE
long wider = (long) max + 1; // 2147483648L
```

Kết luận `max + 1 ∈ [2147483648, 2147483648]` **không đúng** với biểu thức có kiểu `int` Java. Công cụ có thể chọn miền khoảng trên **bit-vector có overflow**, hoặc dùng quy tắc bảo thủ: khi kết quả có khả năng wrap-around và không biểu diễn chính xác bằng một khoảng, nới rộng thành miền bao gồm tất cả kết quả thực sự có thể xảy ra. Với phép cộng cần báo tràn có chủ đích, `Math.addExact` cho phép thể hiện lỗi bằng ngoại lệ.

Một dạng gây nhầm lẫn:

```java
static boolean appearsObvious(int n) {
    return n + 1 > n;
}
```

Đường trả `false` **khả thi** khi `n == Integer.MAX_VALUE`. Phân tích điều kiện nếu quên quy tắc tràn của `int` có thể loại nhầm một đường thực thi hợp lệ.

## 5. Miền nullness: `Null`, `NonNull`, `MaybeNull`

Với kiểu tham chiếu Java, miền trừu tượng về null thường được trình bày bằng bốn trạng thái:

| Trạng thái | Nghĩa | Ví dụ điển hình |
| --- | --- | --- |
| **`⊥`** | Không có trạng thái thực thi nào đi tới điểm này | Nhánh đã được chứng minh không khả thi |
| **`Null`** | Tham chiếu chắc chắn bằng `null` | `String s = null;` |
| **`NonNull`** | Tham chiếu chắc chắn khác `null` | `String s = "ok";` hoặc `s = new String("ok");` trên đường gán thành công |
| **`MaybeNull` = `⊤`** | Có thể `null` hoặc khác `null` | Tham số `String s` không có hợp đồng bổ sung |

Đồ thị thứ tự của miền nullness:

```mermaid
flowchart BT
    B["⊥: không có trạng thái"] --> N["Null"]
    B --> P["NonNull"]
    N --> T["MaybeNull (⊤)"]
    P --> T
```

`Null` và `NonNull` **không so sánh được** theo thứ tự độ chính xác: cả hai đều là thông tin cụ thể hơn `MaybeNull`, nhưng không trạng thái nào chứa trạng thái kia. Do đó:

```text
Null    ⊔ NonNull = MaybeNull
Null    ⊓ NonNull = ⊥
NonNull ⊔ NonNull = NonNull
⊥       ⊔ Null    = Null
```

Không được hiểu `MaybeNull` là “chắc chắn sẽ xảy ra NullPointerException”. Nó chỉ nói rằng **phân tích chưa loại trừ được khả năng `null`**; tính khả thi thực tế còn phụ thuộc đường đi, lời gọi, bất biến và thông tin kiểu.

### 5.1. Các phép gán làm thay đổi nullness

```java
String a = null;        // a: Null
String b = "hello";     // b: NonNull
String c = input;       // c: MaybeNull nếu input chưa có hợp đồng
c = new String("ok");  // c: NonNull nếu tạo đối tượng thành công
```

Kết quả trên áp dụng **sau khi câu lệnh hoàn tất bình thường**. Một thao tác tạo đối tượng có thể ném lỗi hoặc ngoại lệ; các đường bất thường phải được xét riêng nếu công cụ mô hình hóa chúng. Gán lại `c` thay đổi trạng thái nullness của **biến `c`**, không tự thay đổi biến `input` trước đó.

### 5.2. Phân nhánh là nguồn thông tin null mạnh nhất

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Tại đầu phương thức, nếu chưa có annotation/hợp đồng, `input: MaybeNull`. Trên nhánh đúng của `input == null`, trạng thái được thu hẹp thành `Null` rồi `return`; trên nhánh sai, trạng thái thành `NonNull`. Vì vậy, ở dòng `input.length()`, công cụ có thể chứng minh phép truy cập **an toàn đối với khả năng `null` của `input`**.

```mermaid
flowchart TD
    E["Entry: input = MaybeNull"] --> Q{"input == null?"}
    Q -- "Đúng" --> N["input = Null"]
    Q -- "Sai" --> P["input = NonNull"]
    N --> R["return 0"]
    P --> M["input.length()"]
    M --> X["return kết quả"]
```

Tương tự, các cách sau có thể thu hẹp nullness nếu analyzer hiểu ngữ nghĩa của chúng:

```java
if (input != null && !input.isBlank()) {
    System.out.println(input.length());
}

String checked = java.util.Objects.requireNonNull(input);
System.out.println(checked.length());
```

`&&` đánh giá ngắn mạch: `input.isBlank()` không được gọi khi `input == null`. `Objects.requireNonNull(input)` **ném `NullPointerException`** trên đường `input == null`; trên đường trả về bình thường, kết quả là `NonNull`. Không có nghĩa thao tác này biến một giá trị `null` thành chuỗi hợp lệ.

### 5.3. Vì sao `String` là một kiểu hợp lệ chưa đủ để suy ra `NonNull`?

```java
String text = null; // Hợp lệ khi biên dịch
// text.length();    // Nếu thực thi sẽ ném NullPointerException
```

Kiểu tham chiếu Java không tự đảm bảo non-null. Annotation như `@Nullable` và `@NonNull` có thể cung cấp hợp đồng bổ sung, nhưng ý nghĩa và mức độ được kiểm tra phụ thuộc bộ annotation và công cụ. Trừ khi có quy tắc hoặc hợp đồng rõ ràng, tham số tham chiếu bên ngoài thường cần được xem là có thể `null`.

## 6. Kết hợp khoảng và nullness trên cùng một trạng thái

Phân tích chương trình cần theo dõi **nhiều biến cùng lúc**. Một trạng thái trừu tượng có thể là ánh xạ:

```text
σ# = {
    count -> [0, 10],
    amount -> [5, 5],
    name -> NonNull,
    optionalName -> MaybeNull
}
```

Ký hiệu `σ#` đọc là một *abstract environment*. Với biến nguyên thủy phù hợp, dùng miền khoảng; với biến tham chiếu, dùng miền nullness. Có thể dùng **tích Descartes của các miền trừu tượng (product domain)** để giữ cả hai loại thông tin ở một điểm chương trình. Nếu các thành phần được cập nhật/ghép một cách độc lập, phân tích này thường **không giữ được quan hệ giữa hai biến**.

Ví dụ:

```java
static void handle(String name, int count) {
    if (name == null) {
        return;
    }
    if (count < 0 || count > 10) {
        return;
    }
    System.out.println(name.length());
    System.out.println(count);
}
```

Ở các lệnh in, trên mọi đường bình thường đến vị trí đó:

- `name = NonNull`, vì nhánh `name == null` đã `return`.
- `count ∈ [0, 10]`, vì mọi giá trị âm và lớn hơn `10` đã `return`.

Đây là **kết luận về những đường đi tới đoạn mã**, không phải kết luận rằng tất cả đầu vào đều được chấp nhận. Nếu `name == null` hoặc `count` nằm ngoài khoảng, chương trình trở về sớm. Tập trạng thái tại điểm sau hai điều kiện đã được lọc tương ứng.

## 7. Phân tích luồng dữ liệu trên CFG bằng trạng thái trừu tượng

Để áp dụng những miền trên vào một phương thức, bộ phân tích thường tạo CFG gồm các khối lệnh và cạnh điều khiển. Tại mỗi nút, nó duy trì:

- **`IN[n]`:** trạng thái trừu tượng có thể đi vào nút `n`.
- **`OUT[n]`:** trạng thái sau khi áp dụng tác động của nút `n`.
- **Hàm chuyển `F_n`:** biến `IN[n]` thành `OUT[n]`; với nhánh, có thể có hàm lọc riêng trên từng cạnh đúng/sai.

Với phân tích chuyển tiếp (*forward data-flow analysis*), công thức khái niệm là:

```text
IN[n]  = JOIN( trạng thái từ mọi cạnh đi vào n )
OUT[n] = F_n(IN[n])
```

Ở nút `Entry`, đặt trạng thái ban đầu theo hợp đồng đầu vào. Với những nút không có đường đi đến, trạng thái là `⊥` (không có thực thi). Khi một nút có nhiều tiền nhiệm, `JOIN` hợp thông tin của mọi đường còn khả dĩ. Trong CFG chứa vòng lặp, các kết quả phụ thuộc lẫn nhau và thường cần thuật toán lặp để đạt **điểm cố định (fixpoint)**.

### 7.1. Ví dụ: hai nhánh nhập lại và mất độ chính xác

```java
static int choose(boolean enabled) {
    int value;
    if (enabled) {
        value = 2;
    } else {
        value = 8;
    }
    return value;
}
```

Phân tích từng đường:

| Vị trí | Đường `enabled == true` | Đường `enabled == false` |
| --- | --- | --- |
| Sau phép gán | `value = [2, 2]` | `value = [8, 8]` |
| Ngay tại điểm nhập hai nhánh | `value = [2, 2] ⊔ [8, 8] = [2, 8]` | Cùng trạng thái hợp `[2, 8]` |

Giá trị trả về thực tế chỉ có thể là `2` hoặc `8`, nhưng **miền khoảng** đại diện nó bằng `[2, 8]`; các giá trị từ `3` đến `7` là *khả năng giả do xấp xỉ*. Nếu sau phép hợp có `if (value == 5)`, bộ phân tích khoảng đơn có thể chưa chứng minh được nhánh này không khả thi.

Đó là một **nguồn false positive**, không phải lỗi của Java. Muốn giữ tập `{2, 8}` chính xác hơn, công cụ cần miền biểu diễn tập giá trị rời rạc, kết hợp nhiều khoảng, hoặc tách trạng thái theo nhánh.

### 7.2. Ví dụ: nullness tại điểm nhập nhánh

```java
static int count(String input, boolean reset) {
    String current = input;
    if (reset) {
        current = "new";
    }
    return current.length();
}
```

Không có hợp đồng về `input`, nên `input = MaybeNull`. Trên nhánh `reset == true`, `current = NonNull`; nhánh còn lại giữ `current = MaybeNull`. Tại điểm nhập nhánh: `NonNull ⊔ MaybeNull = MaybeNull`. Cảnh báo **possible null dereference** ở `current.length()` là có đường khả thi: `reset == false` và `input == null`.

Nếu mã trước đó chứng minh `input != null`, ví dụ bằng `Objects.requireNonNull(input)`, thì cả hai nhánh sẽ có `current = NonNull` và công cụ có thể loại cảnh báo tương ứng trên **đường tiếp tục bình thường**.

### 7.3. Pseudocode của bộ giải luồng dữ liệu

```text
đặt state[Entry] theo tiền điều kiện
đặt state[các nút khác] = ⊥
worklist = [Entry]

while worklist chưa rỗng:
    n = lấy một nút từ worklist
    for mỗi cạnh n -> m:
        candidate = transfer_and_refine(n, cạnh, state[n])
        updated = join(state[m], candidate)
        if updated thay đổi state[m]:
            state[m] = updated
            đưa m vào worklist
```

Đây là **pseudocode minh họa**: công cụ thực tế có thể dùng thứ tự duyệt, widening tại loop header, các trạng thái sau ngoại lệ, summary của phương thức được gọi và nhiều chiến lược tối ưu khác. `JOIN` phải bảo toàn các khả năng phù hợp với mô hình; không thể loại một đường chỉ vì nó chưa xuất hiện trong vài lần duyệt.

## 8. Vòng lặp, điểm cố định, widening và narrowing

Xét vòng lặp:

```java
static int iterations() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return i;
}
```

Nếu theo dõi cận của `i` tại đầu vòng, các vòng lặp suy luận có thể dần mở rộng kết quả:

```text
Lần đầu:       i ∈ [0, 0]
Sau thêm cạnh: i ∈ [0, 1]
Sau thêm cạnh: i ∈ [0, 2]
...
```

Với chương trình này có thể lần lượt tính đến cận `100`, nhưng vòng lặp tổng quát có thể cần số lần lặp rất lớn hoặc không biết giới hạn. Nếu miền khoảng chứa cận vô hạn hoặc có chuỗi tăng dài, **widening (`▽`)** thường được dùng để tiến nhanh tới một xấp xỉ ổn định.

Ví dụ, một quy tắc widening khoảng đơn giản trên số nguyên toán học có thể nới cận trên thành `+∞` khi nó liên tục tăng:

```text
[0, 0] ▽ [0, 1] = [0, +∞]
```

Đây là **quy tắc widening minh họa**, không phải kết quả bắt buộc của mọi analyzer. Trong chương trình Java có miền số nguyên cố định, ký hiệu `+∞` biểu diễn “chưa có cận trên hữu ích”, chứ không phải giá trị Java có thể mang. Khi xét phép tăng `i++`, bộ phân tích vẫn phải bảo đảm xấp xỉ bao gồm các hiệu ứng tràn có thể có ở những chương trình khác.

Sau widening, công cụ có thể dùng **narrowing (`△`)** và điều kiện nhánh `i < 100` để lấy lại một phần độ chính xác. Trên đường **vào thân** của vòng ví dụ, `i < 100` được biết; trên đường **ra khỏi vòng**, `i >= 100` được biết. Nếu phân tích đủ mạnh với phép gán khởi tạo, điều kiện và phép tăng, có thể chứng minh `i` cuối cùng bằng `100`.

Trong phân tích tổng quát, vẫn cần phân biệt:

- **Widening:** nới xấp xỉ để thúc đẩy hội tụ, có thể làm mất cận hữu ích.
- **Narrowing:** thử thu hẹp xấp xỉ sau khi đã có trạng thái ổn định; không bảo đảm phục hồi mọi thông tin đã mất.
- **Fixpoint:** trạng thái không còn thay đổi theo các phép cập nhật của thuật toán; không đồng nghĩa kết quả là tập giá trị cụ thể chính xác nhất.

### 8.1. Vì sao kiểm tra mảng không chỉ là một khoảng độc lập?

```java
static int read(int[] values, int index) {
    if (values == null) {
        return -1;
    }
    if (index < 0 || index >= values.length) {
        return -1;
    }
    return values[index];
}
```

Đoạn mã có kiểm tra `null` và chỉ số đầy đủ trên đường bình thường tới `values[index]`. Tuy nhiên, một miền khoảng chỉ theo dõi riêng `index ∈ [0, Integer.MAX_VALUE]` **không tự biểu diễn** quan hệ `index < values.length`. Để chứng minh truy cập mảng hợp lệ, công cụ cần giữ điều kiện tương quan giữa chỉ số và độ dài mảng, hoặc có một quy tắc đặc biệt nhận ra mẫu kiểm tra này. Nếu gộp trạng thái làm mất quan hệ, nó có thể báo false positive dù mã có bảo vệ đầy đủ.

Đối với một biến `int[]` khác `null`, Java bảo đảm `values.length >= 0` và `values.length <= Integer.MAX_VALUE`. Khi `index < 0` hoặc `index >= values.length`, nhánh `return` chặn truy cập. Như vậy, trên đường đến `values[index]` ta biết **`0 <= index < values.length`**; điều này mạnh hơn chỉ biết khoảng của riêng `index`.

## 9. Giới hạn quan hệ: khi hai miền riêng lẻ làm mất mối liên hệ

Một **tích miền đơn giản** giữ trạng thái của từng biến nhưng không nhất thiết giữ **tương quan giữa các biến**. Ví dụ:

```java
static int linked(boolean flag) {
    String text;
    int mode;
    if (flag) {
        text = "ready";
        mode = 1;
    } else {
        text = null;
        mode = 0;
    }
    if (mode == 1) {
        return text.length();
    }
    return 0;
}
```

Trong mọi lần chạy đến `text.length()`, `mode == 1` chỉ xảy ra khi `flag == true`, mà khi đó `text = "ready"`. Vì vậy, phép đọc `text.length()` không gây NPE. Nhưng sau khi **gộp hai đường quá sớm**, miền tích độc lập có thể có:

```text
text = MaybeNull
mode = [0, 1]
```

Khi lọc theo `mode == 1`, miền khoảng thu hẹp `mode` thành `[1, 1]`, nhưng **`text` vẫn là `MaybeNull`**. Bộ phân tích có thể dựng một trạng thái giả gồm `mode == 1` và `text == null`; trên thực tế tổ hợp ấy không tồn tại trong ví dụ. Cảnh báo NPE lúc này là một **false positive do mất tương quan**.

| Đường thực tế | `text` | `mode` | Có đến `text.length()`? |
| --- | --- | --- | --- |
| `flag == true` | `NonNull` | `[1, 1]` | Có, và an toàn về `null` |
| `flag == false` | `Null` | `[0, 0]` | Không, vì `mode != 1` |
| Gộp độc lập | `MaybeNull` | `[0, 1]` | Không đủ thông tin để chứng minh an toàn |

Các kỹ thuật có thể giảm vấn đề này gồm **phân tích nhạy đường đi**, giữ nhiều trạng thái tại điểm hợp, miền quan hệ giữa biến, *trace partitioning* hoặc các quy tắc chuyên dụng suy ra quan hệ giữa biến. Chúng thường tốn nhiều bộ nhớ hoặc thời gian hơn so với một miền khoảng/nullness đơn giản.

### 9.1. Phân tích nullness không thay thế alias analysis

```java
class Holder {
    String value;
}

static int fetch(Holder first, Holder second) {
    if (first == null || second == null) {
        return 0;
    }
    first.value = "ready";
    second.value = null;
    return first.value.length();
}
```

Nếu `first` và `second` cùng trỏ đến một `Holder`, thao tác `second.value = null` làm `first.value` cũng thành `null`, nên dòng cuối có thể ném `NullPointerException`. Nếu chúng trỏ đến hai đối tượng khác nhau, dòng cuối an toàn về `null`.

Phân tích chỉ theo dõi biến `first.value` là `NonNull` sau phép gán đầu tiên nhưng **không xét aliasing** sẽ bỏ sót trường hợp lỗi. Để xử lý đúng trường/heap, cần một mô hình xác định những tham chiếu nào **có thể cùng trỏ đến một đối tượng**, cùng các tác dụng phụ của lời gọi.

### 9.2. Lời gọi phương thức và tính ổn định của nullness

```java
class Session {
    String token;

    void invalidate() {
        token = null;
    }

    int unsafeLength() {
        if (token == null) {
            return 0;
        }
        invalidate();
        return token.length(); // Có thể ném NullPointerException
    }
}
```

Trạng thái `token = NonNull` sau kiểm tra **không còn đúng** sau `invalidate()` vì phương thức đã sửa trường. Một analyzer liên thủ tục có thể dùng tóm tắt tác dụng phụ (*method summary*) để cập nhật trạng thái. Nếu công cụ không biết thân lời gọi hoặc bỏ qua khả năng thay đổi heap, kết quả có thể thiếu an toàn. Với biến/chia sẻ trạng thái giữa nhiều luồng, cần xét thêm mô hình đồng thời và các bảo đảm đồng bộ hóa.

## 10. Một ví dụ hoàn chỉnh kết hợp hai miền

Xét phương thức tính giá trị điều chỉnh, có kiểm tra đầu vào:

```java
static int adjust(String description, int delta) {
    if (description == null) {
        return -1;
    }
    if (delta < 0 || delta > 20) {
        return -2;
    }
    if (delta == 0) {
        return description.length();
    }
    return delta;
}
```

Giả sử mọi giá trị `int delta` và cả `null` đều có thể được truyền vào phương thức. Ban đầu:

```text
description = MaybeNull
delta       = ⊤int
```

Thực hiện phân tích **trên các đường hoàn tất bình thường**:

| Điểm chương trình | `description` | `delta` | Nhận xét |
| --- | --- | --- | --- |
| Entry | `MaybeNull` | `⊤int` | Không có ràng buộc đầu vào bổ sung |
| Nhánh `description == null` | `Null` | `⊤int` | `return -1`, đường này kết thúc |
| Sau `if (description == null)` | `NonNull` | `⊤int` | Không còn đường `description == null` đi tiếp |
| Nhánh điều kiện `delta < 0 || delta > 20` là **sai** | `NonNull` | `[0, 20]` | Mọi giá trị ngoài khoảng đã `return -2` |
| Nhánh `delta == 0` | `NonNull` | `[0, 0]` | `description.length()` an toàn về null |
| Nhánh `delta != 0` | `NonNull` | `[1, 20]` | Trả về `delta`, không có dereference |

Nếu một analyzer hỗ trợ thu hẹp theo từng nhánh, nó có thể kết luận `description.length()` không dereference `null`. Thông tin khoảng cũng cho biết `delta` trên đường cuối chỉ từ `1` đến `20`.

**Chú ý:** không nên vội nói “kiểu trả về của `adjust` luôn thuộc `[-2, 20]`”. Khi `delta == 0`, giá trị trả về là `description.length()`, có thể lớn hơn `20`. Bài tập quan trọng của phân tích trừu tượng là phân biệt **khoảng của đầu vào** và **khoảng của biểu thức trả về** sau khi đã xét từng đường.

Nếu gộp các đường trả về bằng miền khoảng mà không giới hạn độ dài `String`, có thể giữ một kết quả trừu tượng rất rộng, dù các nhánh trả `-1`, `-2` và `delta` khá chặt. Chất lượng kết quả phụ thuộc độ chính xác của mô hình phương thức thư viện `String.length()`.

### 10.1. Tại sao không chỉ dùng một trạng thái chung cho cả phương thức?

Nếu gộp `description = MaybeNull` từ đầu phương thức với trạng thái `description = NonNull` sau kiểm tra và xem chúng tương đương tại mọi dòng, công cụ sẽ bỏ qua **thứ tự điều khiển**. Phân tích dữ liệu đúng cần gắn thông tin trừu tượng với **từng vị trí CFG và từng cạnh**, hoặc áp dụng một phương pháp tương đương bảo toàn tính nhạy ngữ cảnh đường đi.

Chỉ khi đó, trạng thái `NonNull` ở dòng `description.length()` mới có ý nghĩa; một biến có thể là `MaybeNull` ở entry nhưng được bảo đảm `NonNull` tại điểm sử dụng cụ thể.

## 11. Sự khác nhau giữa phân tích mã nguồn và bytecode Java

Trên mã nguồn, analyzer có thể bắt đầu từ AST của Java và phân giải kiểu, lời gọi, annotation; sau đó xây CFG và chạy phân tích khoảng/nullness. Trên bytecode JVM, nó có thể phải nhận diện cùng ngữ nghĩa từ lệnh nạp/lưu biến, kiểm tra điều kiện và lời gọi:

| Khái niệm Java | Dấu hiệu bytecode thường gặp | Thông tin cần khôi phục |
| --- | --- | --- |
| `if (value == null)` | `ifnull` hoặc nhảy tương đương | Trạng thái `Null` trên cạnh đúng, `NonNull` trên cạnh sai |
| `if (value != null)` | `ifnonnull` hoặc nhảy tương đương | Ràng buộc nullness trên các cạnh |
| `if (x < 10)` | Các lệnh nạp giá trị và `if_icmp...` / `if...` | Miền khoảng nào có thể đi theo từng nhánh |
| `i++` | `iinc` hoặc lệnh cộng/lưu tương đương | Hàm chuyển khoảng với ngữ nghĩa số nguyên JVM |
| `array[index]` | `iaload`, `aaload` hoặc lệnh đọc phần tử phù hợp | `array != null`, chỉ số hợp lệ; `aaload` có thể cho kết quả `null` |
| `object.method()` | `invokevirtual`, `invokeinterface` hoặc lệnh tương ứng | Receiver có thể `null`; phân giải lời gọi đa hình |

Ví dụ nguồn:

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Khi xem bytecode bằng `javap -c`, có thể thấy một lệnh kiểm tra `null`, các lệnh nhảy và lệnh gọi `String.length()`. Trình biên dịch được phép sử dụng hướng nhảy khác tương đương nên **không cần giả định một chuỗi opcode duy nhất**. Điều quan trọng là tái tạo đúng cạnh mà trên đó `value` đã được xác nhận khác `null`.

Các công cụ như **SpotBugs** phân tích bytecode; bộ phân tích dựa trên mã nguồn, ví dụ các bộ rule của **SonarJava**, có thể khai thác thêm cấu trúc và ngữ nghĩa mã nguồn. Tập rule, mô hình thư viện và độ chính xác của các công cụ có thể khác nhau, nên không được suy ra rằng mọi công cụ đều dùng đúng miền khoảng/nullness đã minh họa trong bài.

## 12. Nullness, khoảng giá trị và phân tích nguy cơ bảo mật

Hai miền này cung cấp thông tin hữu ích nhưng **không đủ để thay thế phân tích nguồn dữ liệu không tin cậy (taint analysis)**. Một chuỗi có thể chắc chắn `NonNull` và có độ dài hợp lệ nhưng nội dung vẫn chứa dữ liệu nguy hiểm nếu ghép trực tiếp vào câu truy vấn SQL.

```java
import java.sql.SQLException;
import java.sql.Statement;

static void lookup(Statement statement, String userInput)
        throws SQLException {
    if (statement == null || userInput == null) {
        return;
    }
    if (userInput.length() > 100) {
        return;
    }
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

Ở đường tới `executeQuery`, nullness cho biết `statement = NonNull`, `userInput = NonNull`; phân tích độ dài có thể biết `userInput.length() ∈ [0, 100]`. Những ràng buộc này **không chứng minh** chuỗi đã được làm an toàn trước SQL injection. Nếu `userInput` không đáng tin cậy, phép nối trực tiếp vào câu SQL vẫn có thể nguy hiểm.

Một cách thích hợp để truyền **giá trị** vào truy vấn JDBC là dùng placeholder và `PreparedStatement`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void lookupSafely(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (var rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Trong phân tích bảo mật, có thể kết hợp các miền theo kiểu **product domain**: nullness cho biết dereference có thể an toàn không, khoảng giúp lọc điều kiện độ dài/chỉ số, còn miền taint theo dõi dữ liệu từ **source** đến **sink** và cách tham số hóa/sanitization tác động lên dữ liệu. Một đường cảnh báo còn phải **khả thi trên CFG**; kiểm tra `null` hay độ dài không tự chứng minh dữ liệu không mang taint.

## 13. Đọc cảnh báo và nhận diện false positive

Giả sử một analyzer báo `possible null dereference` tại `s.length()` hoặc `possible array index out of bounds` tại `a[i]`. Để đánh giá, hãy thực hiện theo thứ tự:

| Bước | Câu hỏi | Điều có thể cần kiểm tra |
| --- | --- | --- |
| 1. Xác định nút | Cảnh báo thuộc phép đọc/ghi/lời gọi nào? | Vị trí code, rule ID, thông điệp của công cụ |
| 2. Kiểu và miền | Biến là số nguyên, tham chiếu hay kiểu khác? | `int`/`long`, kiểu khai báo, nullability, giá trị ban đầu |
| 3. Đường điều khiển | Những nhánh nào có thể tới điểm lỗi? | `if`, `switch`, `return`, vòng lặp, `throw`, `catch` |
| 4. Trạng thái tại điểm dùng | Công cụ có biết `x ∈ [a,b]` hoặc `ref = NonNull` không? | Điều kiện bảo vệ, gán lại, kết quả `join` |
| 5. Quan hệ bị mất | Có cần quan hệ giữa `i` và `a.length`, hay giữa `flag` và `ref` không? | Join mất tương quan, path sensitivity |
| 6. Heap và lời gọi | Có alias, sửa trường, thư viện hoặc đa hình nào thay đổi trạng thái không? | Points-to, tác dụng phụ, hợp đồng phương thức |
| 7. Mô hình ngôn ngữ | Có overflow, unboxing, phép chia bằng `0`, ngoại lệ không? | Ngữ nghĩa Java/JVM chính xác |
| 8. Kết luận | Có đầu vào cụ thể tái hiện lỗi, hay có chứng minh đường bị loại? | Đường khả thi, giá trị mẫu, ràng buộc UNSAT, giới hạn mô hình |

### 13.1. Một cảnh báo có thể đúng dù giá trị xấp xỉ rất rộng

```java
static int firstCharCode(String input) {
    return input.charAt(0);
}
```

Nếu `input` có thể là `null`, lời gọi `charAt` có thể ném `NullPointerException`. Ngay cả khi `input = NonNull`, chuỗi rỗng vẫn làm `charAt(0)` ném `StringIndexOutOfBoundsException`. Cần **hai loại thông tin khác nhau**: nullness cho receiver và quan hệ giữa chỉ số `0` với `input.length()`.

### 13.2. Một cảnh báo có thể sai do gộp trạng thái

Trong ví dụ `linked(flag)` ở phần 9, sau join, `text = MaybeNull` nhưng đường `mode == 1` thực tế chỉ xảy ra khi `text` khác `null`. Nếu analyzer chỉ dùng các miền độc lập mà không giữ liên hệ giữa `mode` và `text`, cảnh báo có thể là false positive. Muốn xác minh, hãy viết ra **các đường đi cụ thể** và tìm xem có tổ hợp `mode == 1 && text == null` nào thực thi được không.

### 13.3. Không có cảnh báo không đồng nghĩa có chứng minh an toàn

Một phân tích có thể bỏ qua thư viện chưa có summary, giới hạn số vòng lặp, không xét reflection hoặc áp dụng heuristic để giảm thời gian. Không được đồng nhất **“không báo lỗi”** với **“đã loại trừ mọi đầu vào gây lỗi”**. Khi dùng kết quả trong IDE, build và CI, hãy xem thông tin về phiên bản analyzer, rule được bật, JDK mục tiêu, classpath, các annotation và phạm vi mã được quét.

## 14. Bài tập thực hành

Thử suy luận trên giấy trước khi mở phần đáp án. Với bài tập yêu cầu khoảng, giả sử **không có overflow** trừ khi đề bài chỉ rõ điều ngược lại.

### Bài 1 — Join hai khoảng

Một nhánh gán `x ∈ [1, 3]`, nhánh còn lại gán `x ∈ [8, 10]`. Sau khi nhập nhánh, `x` có khoảng trừu tượng nào? Nếu chương trình sau đó kiểm tra `x == 5`, liệu miền khoảng đơn có loại nhánh này ngay không?

### Bài 2 — Thu hẹp theo điều kiện

Trước `if`, biết `x ∈ [−2, 7]` và `x` có kiểu `int`. Hãy tính trạng thái `x` trên nhánh đúng và nhánh sai của:

```java
if (x >= 0) {
    // true branch
} else {
    // false branch
}
```

### Bài 3 — Join nullness

```java
static int example(String input, boolean replace) {
    String s = input;
    if (replace) {
        s = "ok";
    }
    return s.length();
}
```

Nếu `input` là `MaybeNull`, `s` có trạng thái gì sau `if`? Có đầu vào gây NPE không?

### Bài 4 — Không được quên overflow

```java
int n = Integer.MAX_VALUE;
int next = n + 1;
```

Khoảng chính xác của `next` là gì? Vì sao không dùng `[2147483648, 2147483648]` làm khoảng của `int next`?

### Bài 5 — Miền tích và tương quan

```java
static int correlated(boolean ok) {
    String message = null;
    int status = 0;
    if (ok) {
        message = "ready";
        status = 1;
    }
    if (status == 1) {
        return message.length();
    }
    return 0;
}
```

Có đường thực tế khiến `message.length()` nhận `message == null` không? Tại sao bộ phân tích chỉ giữ `message = MaybeNull`, `status = [0,1]` lại có thể báo sai?

### Bài 6 — Phân tích chỉ số mảng

```java
static int checkedRead(int[] data, int i) {
    if (data == null) return -1;
    if (i < 0 || i >= data.length) return -1;
    return data[i];
}
```

Trên đường đến `data[i]`, cần những điều kiện nào để chứng minh an toàn? Khoảng riêng của `i` có đủ để biểu diễn tất cả không?

### Bài 7 — Tập giá trị không chứa số không

Giả sử `denominator` chỉ có thể là `−2`, `−1`, `1` hoặc `3`. Khoảng đơn nhỏ nhất bao cả bốn số là gì? Nếu dùng khoảng này để phát hiện nguy cơ chia cho `0`, kết quả có thể là false positive không?

### Bài 8 — Aliasing và nullness trường

```java
class Data {
    String text;
}

static int getLength(Data a, Data b) {
    if (a == null || b == null) return 0;
    a.text = "x";
    b.text = null;
    return a.text.length();
}
```

Điều gì xảy ra nếu `a == b`? Vì sao một bộ phân tích nullness chỉ theo tên biến mà không xét aliasing có thể bỏ sót lỗi?

<details>
<summary>Đáp án và giải thích</summary>

1. Join là `[1, 10]`. Hai nhánh thực tế chỉ có giá trị trong `[1,3]` hoặc `[8,10]`, nhưng khoảng đơn `[1,10]` chứa cả `5`; vì thế riêng miền khoảng sau join chưa loại được `x == 5`.
2. Nhánh đúng: `x ∈ [0, 7]`. Nhánh sai: `x ∈ [−2, −1]`. Hai phần này tạo thành toàn bộ tập giá trị đầu vào đã biết.
3. Sau `if`, `s = MaybeNull` vì một đường gán chuỗi không null, đường còn lại giữ `input` có thể null. Đầu vào `replace == false` và `input == null` gây NPE tại `s.length()`.
4. `next ∈ [Integer.MIN_VALUE, Integer.MIN_VALUE]`, tức `[-2147483648, -2147483648]`. Phép cộng `int` Java tràn; giá trị `2147483648` không biểu diễn được bằng `int`.
5. Không có đường như vậy: `status == 1` chỉ khi `ok == true`, lúc đó `message = "ready"`. Sau join độc lập, hai miền có thể kết hợp nhầm `status == 1` với `message == null` và sinh false positive.
6. Trên đường truy cập có `data != null` và `0 <= i < data.length`. Khoảng của riêng `i` không giữ được bất đẳng thức phụ thuộc `data.length`; cần quan hệ giữa chỉ số và chiều dài mảng hoặc quy tắc đặc biệt.
7. Khoảng đơn nhỏ nhất là `[−2, 3]`, bao cả `0` mặc dù tập thật không có `0`. Nếu bộ phân tích chỉ xét khoảng đó, nó có thể báo nguy cơ chia cho `0` sai; nên giữ đường đi, tập khoảng hoặc thông tin *non-zero*.
8. Nếu `a` và `b` trỏ đến cùng đối tượng, `b.text = null` làm `a.text` thành `null`, nên dòng cuối ném NPE. Cần mô hình *points-to/alias* để nhận ra hai tham chiếu có thể cùng trỏ đến một đối tượng.

</details>

## 15. Ghi nhớ khi học diễn giải trừu tượng

**Miền khoảng** giữ một khoảng bao các giá trị số có thể xảy ra; **miền nullness** phân biệt `Null`, `NonNull`, `MaybeNull` và trạng thái không thể tới `⊥`. **Transfer function** cập nhật trạng thái qua phép gán, tính toán và lời gọi; **nhánh `if`** có thể thu hẹp trạng thái; **join** hợp trạng thái ở điểm nhiều đường nhập lại. Với vòng lặp, công cụ tìm **fixpoint**, có thể dùng **widening** để hội tụ và **narrowing** để lấy lại một phần độ chính xác.

Hai miền này hữu ích vì cô đọng nhiều trạng thái, nhưng chúng không tự giữ mọi quan hệ giữa biến, không thay thế alias analysis, không bỏ qua ngữ nghĩa tràn số Java và không chứng minh tính an toàn trước injection. Khi đọc cảnh báo từ IDE, build hoặc CI, hãy tìm **trạng thái trừu tượng tại đúng điểm sử dụng**, các điều kiện đường đi, tác dụng phụ và những thông tin bị mất do `join`. Đó là cách lý giải có căn cứ cả lỗi thật lẫn false positive trong phân tích tĩnh Java.
