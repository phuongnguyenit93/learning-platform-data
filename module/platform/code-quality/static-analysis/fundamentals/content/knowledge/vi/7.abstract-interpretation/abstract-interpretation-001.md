# Vì sao phải xấp xỉ tập trạng thái cụ thể của chương trình

## Mục tiêu học tập

Phân tích tĩnh cố gắng trả lời những câu hỏi như “có đường thực thi nào chia cho 0?”, “đối tượng ở đây có thể bằng `null`?” hoặc “dữ liệu từ request có tới điểm thực thi SQL không?” **mà không chạy hết mọi đầu vào và mọi đường đi**. Khó khăn cốt lõi là tập trạng thái của chương trình thường quá lớn để duyệt chính xác. **Diễn giải trừu tượng** (*abstract interpretation*) cung cấp cách biểu diễn các tập trạng thái ấy bằng thông tin gọn hơn, đủ để suy luận về một số thuộc tính quan trọng.

Sau bài này, bạn có thể:

- Mô tả một **trạng thái cụ thể** (*concrete state*) và hiểu vì sao tập trạng thái có thể đạt tới của chương trình nhanh chóng trở nên khổng lồ.
- Phân biệt **ngữ nghĩa cụ thể** với **trạng thái trừu tượng**, giải thích phép xấp xỉ và mối quan hệ giữa chúng.
- Dùng **miền khoảng giá trị** (*interval domain*) để theo dõi các biến số nguyên qua phép gán và nhánh `if`.
- Hiểu **over-approximation**, **soundness**, phép **join**, **transfer function** và nhu cầu tìm **điểm cố định** trong vòng lặp.
- Giải thích vì sao phân tích bảo thủ có thể tạo *false positive* và vì sao “không có cảnh báo” chỉ có ý nghĩa trong phạm vi mô hình và giả thiết của công cụ.
- Liên hệ các khái niệm với kiểm tra `null`, dữ liệu không tin cậy và quy trình đọc cảnh báo Java trong IDE, build và CI.

Chủ đề thuộc chương **Diễn giải trừu tượng** của học phần phân tích tĩnh mã nguồn và bytecode Java. Mọi mô hình dưới đây đều được trình bày với giả thiết rõ ràng; tính chính xác về ngữ nghĩa số học Java, ngoại lệ và thư viện là yếu tố thiết yếu khi áp dụng vào công cụ thực tế.

## 1. Trạng thái cụ thể là gì?

Một **trạng thái cụ thể** ghi lại những thông tin cần thiết để xác định một bước thực thi của chương trình tại một thời điểm. Đối với một phương thức Java, trạng thái có thể bao gồm:

- **Vị trí thực thi**: lệnh hoặc vị trí trong đồ thị luồng điều khiển (CFG) sắp thực hiện.
- **Biến cục bộ và tham số**: giá trị thật của `int`, `boolean`, tham chiếu đối tượng, v.v.
- **Heap**: các đối tượng, mảng, trường và liên kết tham chiếu hiện có.
- **Ngữ cảnh gọi hàm và ngoại lệ**: call stack, giá trị trên operand stack khi phân tích bytecode, trạng thái ngoại lệ nếu có.
- **Trạng thái môi trường/đồng thời**: tài nguyên, thông tin tương tác bên ngoài, các luồng khác nếu mô hình cần xét.

Để đơn giản hóa, xét chương trình không có heap và giả sử ta đứng ngay trước phép chia:

```java
static int quotient(int numerator, int denominator) {
    return numerator / denominator;
}
```

Hai trạng thái cụ thể khác nhau có thể là:

```text
s1 = (pc = trước phép chia, numerator = 12, denominator = 3)
s2 = (pc = trước phép chia, numerator = 12, denominator = 0)
```

Ở `s1`, phép chia hợp lệ và trả về 4; ở `s2`, phép chia số nguyên ném `ArithmeticException`. **Chỉ biết “denominator có kiểu int” không đủ để kết luận về tính an toàn của phép chia.**

Tập trạng thái cụ thể có thể đạt tới (*reachable concrete states*) là tập những trạng thái có thể phát sinh từ các đầu vào hợp lệ và các bước thực thi được mô hình hóa. Để phát hiện lỗi chia cho 0, lý tưởng nhất là biết chính xác liệu trong tập này có trạng thái nào tới phép chia với `denominator == 0` hay không.

### 1.1. Trạng thái và đường đi là hai thứ khác nhau

Một **trạng thái** là ảnh chụp tại một thời điểm; một **đường thực thi** là chuỗi trạng thái được nối bởi những bước chuyển hợp lệ. Hai đường khác nhau có thể hội tụ về cùng trạng thái, hoặc đi đến cùng vị trí mã nhưng mang giá trị biến khác nhau.

```mermaid
flowchart TD
    A["Entry: denominator có thể là int bất kỳ"] --> B{"denominator == 0?"}
    B -->|"Đúng"| C["Trạng thái: denominator = 0"]
    B -->|"Sai"| D["Trạng thái: denominator khác 0"]
    C --> E["Nguy cơ ArithmeticException nếu thực hiện phép chia"]
    D --> F["Phép chia số nguyên hợp lệ về mẫu số"]
```

CFG mô tả **cấu trúc có thể chuyển điều khiển**; tập trạng thái bổ sung **giá trị dữ liệu tại từng điểm**. Phân tích tĩnh cần kết hợp cả hai để hiểu một cạnh có khả thi hay không và thao tác tiếp theo có an toàn hay không.

## 2. Vì sao không thể liệt kê mọi trạng thái một cách thực dụng?

### 2.1. Bùng nổ theo số biến

Nếu có `n` biến `boolean` độc lập, chỉ riêng các tổ hợp giá trị của chúng đã là `2^n`. Với 30 biến boolean, có hơn **một tỷ** tổ hợp. Chương trình thực tế còn có số nguyên, chuỗi, mảng, đối tượng và trạng thái thư viện.

| Dữ liệu trong mô hình đơn giản | Số cấu hình có thể có |
| --- | --- |
| 10 biến boolean | 1.024 |
| 20 biến boolean | 1.048.576 |
| 30 biến boolean | 1.073.741.824 |
| Một biến `int` Java | 2³² giá trị |
| Hai biến `int` độc lập | 2⁶⁴ cặp giá trị |

Bảng đếm **không khẳng định mọi cấu hình đều reachable**; nó cho thấy không gian mà phân tích chính xác có thể phải phân biệt trong trường hợp xấu. Biết chính xác những cấu hình nào thực sự reachable cũng chính là một bài toán khó.

### 2.2. Nhánh, vòng lặp và heap làm bài toán lớn hơn

Một phương thức có nhiều điều kiện có thể tạo rất nhiều tổ hợp đường đi. Vòng lặp đưa cùng điểm chương trình quay lại với các giá trị khác nhau; các cấu trúc dữ liệu cấp phát động tạo thêm đối tượng và quan hệ tham chiếu.

```java
static int accumulate(int[] values) {
    int sum = 0;
    for (int value : values) {
        if (value > 0) {
            sum += value;
        }
    }
    return sum;
}
```

Để dự đoán chính xác `sum`, ta phải biết chiều dài mảng, từng phần tử, điều kiện nhánh, số lần lặp và quy tắc tràn `int`. Một vài lần chạy kiểm thử có thể cho kết quả đúng với các mảng đã chọn nhưng không đại diện cho tất cả mảng có thể truyền vào.

Các chương trình có cấp phát động và đầu vào không giới hạn còn có thể được mô hình hóa với không gian trạng thái không bị chặn. Với chương trình tổng quát trong mô hình tính toán đủ mạnh, không tồn tại thuật toán quyết định chính xác mọi thuộc tính hành vi; ví dụ bài toán dừng tổng quát là không quyết định được. Trong thực tế, ngay cả khi giới hạn tài nguyên khiến tập trạng thái hữu hạn, việc duyệt đầy đủ vẫn thường bất khả thi.

### 2.3. Kiểm thử lấy mẫu; phân tích tĩnh cần mô tả tập

Kiểm thử thực thi chương trình với các ca cụ thể. Phân tích tĩnh muốn đưa ra kết luận về **nhiều đầu vào hoặc nhiều đường đi cùng lúc**. Nó phải chọn một biểu diễn vừa:

1. Đủ **gọn** để tính toán trong thời gian và bộ nhớ chấp nhận được.
2. Giữ được thông tin cần thiết cho **thuộc tính muốn kiểm tra**.
3. Có cách chuyển thông tin qua các lệnh, nhánh và vòng lặp.
4. Có thể lý giải độ tin cậy của kết luận dựa trên giả thiết đã công bố.

Đó là động cơ của **xấp xỉ tập trạng thái cụ thể**.

## 3. Từ tập cụ thể sang trạng thái trừu tượng

Giả sử tại một điểm chương trình, giá trị thực sự có thể có của biến `count` thuộc tập:

```text
S = {1, 4, 7}
```

Ta có thể lưu đúng ba phần tử. Nhưng với tập hàng triệu giá trị, cách lưu này không hiệu quả. **Miền khoảng** (*interval domain*) thay cả tập bằng một khoảng:

```text
alpha(S) = [1, 7]
```

Khoảng `[1, 7]` mô tả cả các giá trị 2, 3, 5 và 6 dù chúng **không thuộc S**. Đây là giá phải trả khi nén thông tin: ta giữ được giới hạn nhỏ nhất/lớn nhất nhưng mất chi tiết “chỉ có 1, 4, 7”.

### 3.1. Concrete domain và abstract domain

- **Miền cụ thể** (*concrete domain*) biểu diễn tập trạng thái thật cần quan tâm, thường mô hình hóa bằng tập các trạng thái, ký hiệu `P(States)`.
- **Miền trừu tượng** (*abstract domain*) biểu diễn các tập trạng thái bằng phần tử nhỏ gọn: khoảng số nguyên, trạng thái `NULL/NON_NULL/MAYBE_NULL`, tập dấu số, nguồn dữ liệu không tin cậy, v.v.
- **Phép trừu tượng hóa `α`** (*abstraction*) chuyển tập cụ thể sang mô tả trừu tượng.
- **Phép cụ thể hóa `γ`** (*concretization*) diễn giải một phần tử trừu tượng thành **tập trạng thái mà nó đại diện**.

Với miền khoảng số nguyên:

```text
alpha({1, 4, 7}) = [1, 7]
gamma([1, 7])   = {1, 2, 3, 4, 5, 6, 7}
```

Ta có:

```text
S ⊆ gamma(alpha(S))
```

Tức là **mọi giá trị thật được giữ lại trong mô tả trừu tượng**, nhưng có thể xuất hiện thêm giá trị giả. Đây là trực giác của **xấp xỉ bao ngoài** (*over-approximation*).

### 3.2. Một trạng thái trừu tượng có thể mô tả nhiều trạng thái cụ thể

| Miền trừu tượng | Phần tử trừu tượng | Những giá trị thật được biểu diễn | Thông tin bị mất |
| --- | --- | --- | --- |
| **Khoảng** | `[2, 8]` | Mọi số nguyên từ 2 đến 8 | Không biết chỉ những giá trị nào thực sự reachable |
| **Dấu số** | `POSITIVE` | Các giá trị dương | Không biết giá trị cụ thể và giới hạn trên |
| **Nullness** | `MAYBE_NULL` | `null` hoặc tham chiếu khác `null` | Không biết nhánh nào, object nào |
| **Hằng số** | `CONST(5)` | Chính xác giá trị 5 | Không mất thông tin về giá trị đó |
| **Taint** | `MAY_BE_TAINTED` | Giá trị có thể xuất phát từ nguồn không tin cậy | Không nhất thiết biết nguồn, đường đi hoặc cách xử lý chính xác |

Không có một miền nào là tốt nhất cho mọi bài toán. Muốn kiểm tra **chia cho 0**, miền khoảng hoặc dấu số có thể đủ. Muốn kiểm tra **chỉ số mảng**, cần theo dõi giới hạn và quan hệ với độ dài mảng. Muốn tìm **SQL injection**, cần mô hình nguồn dữ liệu, phép lan truyền, sanitizer và điểm thực thi truy vấn, thay vì chỉ xét khoảng số nguyên.

### 3.3. Top, bottom và mức độ chính xác

Trong một miền trừu tượng, thường có các phần tử đặc biệt:

- **`⊤` (*top*)**: mô tả mọi giá trị/trạng thái có thể có trong vũ trụ đang xét; nghĩa là **hầu như chưa biết gì hữu ích**.
- **`⊥` (*bottom*)**: mô tả tập rỗng; nghĩa là **không có trạng thái khả thi** theo mô hình.
- **Thứ tự độ chính xác**: mô tả A chính xác hơn B nếu `γ(A) ⊆ γ(B)`.

Với miền khoảng của `int`, `[3, 3]` chính xác hơn `[1, 7]`. Một mô hình `int` có thể đặt `⊤ = [Integer.MIN_VALUE, Integer.MAX_VALUE]`; một mô hình số nguyên toán học có thể dùng `[-∞, +∞]`. **Không được dùng phép toán số nguyên toán học để khẳng định về Java `int` nếu bỏ qua quy tắc tràn số.**

### 3.4. Trừu tượng hóa cả trạng thái nhiều biến

Một trạng thái có hai biến có thể được xấp xỉ bằng hai khoảng riêng:

```text
Trạng thái cụ thể: {(x=1, y=2), (x=2, y=4)}
Xấp xỉ theo từng biến: x ∈ [1, 2], y ∈ [2, 4]
```

Xấp xỉ này còn bao gồm `(x=1, y=4)`, vốn không xuất hiện trong tập ban đầu. Mối quan hệ `y = 2*x` đã bị mất. Đây là hạn chế của miền **không quan hệ** (*non-relational domain*) như khoảng độc lập cho từng biến.

Miền **quan hệ** (*relational domain*) có thể lưu những ràng buộc như `y = 2*x` hoặc `x < y`, nhưng thường đắt hơn về tính toán. Câu hỏi nên đặt là: “Thuộc tính đang kiểm tra có cần giữ quan hệ giữa các biến không?”.

## 4. Tính sound: xấp xỉ bao ngoài để không bỏ mất trạng thái

Một phép phân tích được gọi là **sound đối với một ngữ nghĩa và một thuộc tính đã xác định** nếu mô tả trừu tượng không bỏ sót những hành vi cụ thể mà nó tuyên bố bao phủ.

Trực giác:

```text
Tập trạng thái reachable thật  ⊆  Tập được phần tử trừu tượng mô tả
                S             ⊆             gamma(A)
```

Nếu `γ(A)` **không chứa** trạng thái xấu nào, `S` cũng không thể chứa trạng thái xấu nào. Ngược lại, nếu `γ(A)` **có chứa** trạng thái xấu, ta **chưa thể chắc chắn** trạng thái xấu đó thực sự reachable: nó có thể là sản phẩm của xấp xỉ.

Ví dụ, nếu khoảng của mẫu số tại phép chia là `[1, 100]`, ta có thể loại trừ chia cho 0 theo mô hình khoảng đã tính. Nếu khoảng là `[-1, 1]`, 0 nằm trong đó nên phải xem thêm; không thể kết luận lỗi chắc chắn xảy ra.

### 4.1. Hàm chuyển phải bao trùm kết quả thực

Mỗi lệnh có một cách biến đổi trạng thái. Ký hiệu:

- `F`: phép chuyển cụ thể, áp dụng lệnh cho tập trạng thái cụ thể.
- `F#`: phép chuyển trừu tượng, áp dụng lệnh cho phần tử của miền trừu tượng.

Điều kiện sound thường được viết dưới dạng:

```text
F(gamma(A)) ⊆ gamma(F#(A))
```

Nghĩa là mọi kết quả cụ thể có thể xảy ra từ những trạng thái được A đại diện đều phải được `F#(A)` bao phủ. Phép chuyển trừu tượng được phép **rộng hơn**, nhưng không được **bỏ đi** kết quả thực mà nó cần bảo toàn.

Ví dụ với phép cộng số học **không tràn**:

```text
x ∈ [2, 4]
y ∈ [10, 12]
z = x + y
=> z ∈ [12, 16]
```

Khoảng `[12, 16]` bao gồm mọi tổng có thể có. Tuy nhiên, nếu là phép cộng `int` Java và hai toán hạng có thể tràn, không thể đơn giản lấy giới hạn toán học rồi coi đó là xấp xỉ sound. Công cụ phải mô hình hóa phép toán modulo 2³², tách trường hợp hoặc dùng kết quả bao ngoài đủ rộng.

### 4.2. Xấp xỉ bao trong phục vụ mục đích khác

**Under-approximation** cố giữ **chỉ những trạng thái đã biết là khả thi**; nó có thể bỏ qua những trạng thái khác. Cách này hữu ích khi muốn tìm **một lỗi có thể tái hiện**, ví dụ thực thi biểu tượng tìm được một đường cụ thể và đầu vào thỏa các điều kiện.

| Cách tiếp cận | Quan hệ với tập trạng thái thật | Kết luận có thể rút ra |
| --- | --- | --- |
| **Over-approximation sound** | Tập phân tích **bao toàn bộ** trạng thái thật trong phạm vi mô hình | Nếu không có trạng thái xấu trong tập bao ngoài, có thể kết luận vắng mặt loại lỗi đó **theo giả thiết** |
| **Under-approximation** | Tập phân tích chỉ là **một phần** các trạng thái thật | Nếu có trạng thái xấu đã được xác nhận khả thi, có thể chứng minh **tồn tại** một lỗi; nếu không tìm thấy thì chưa chứng minh an toàn |
| **Heuristic không cam kết sound** | Không có bao hàm được bảo đảm | Có thể báo lỗi hữu ích nhưng cũng có thể bỏ sót; phải xem tài liệu và cấu hình công cụ |

Hai hướng phục vụ câu hỏi khác nhau. Bài này tập trung vào **xấp xỉ bao ngoài** vì đây là cơ sở quan trọng của các phép phân tích dữ liệu bảo thủ như interval và nullness.

## 5. Tính tay miền khoảng qua một phương thức Java

Xét một yêu cầu đơn giản: mẫu số phải dương, còn giá trị không hợp lệ sẽ trả về 0 thay vì thực hiện phép chia.

```java
static int safeDivide(int numerator, int denominator) {
    if (denominator <= 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Giả sử phân tích **nội hàm** và muốn chứng minh thuộc tính:

> Trên mọi đường thực thi bình thường tới lệnh `numerator / denominator`, `denominator != 0`.

### 5.1. Trạng thái tại các điểm trong CFG

```mermaid
flowchart TD
    A["Entry: denominator ∈ [MIN_INT, MAX_INT]"] --> B{"denominator <= 0?"}
    B -->|"Đúng"| C["Nhánh 1: denominator ∈ [MIN_INT, 0]"]
    C --> D["return 0"]
    B -->|"Sai"| E["Nhánh 2: denominator ∈ [1, MAX_INT]"]
    E --> F["numerator / denominator"]
    F --> G["return kết quả"]
```

Ở entry, mọi `int` đều có thể là tham số. Khi đi qua cạnh **sai** của điều kiện `denominator <= 0`, công cụ tinh chỉnh khoảng thành `[1, Integer.MAX_VALUE]`. Đây là **path refinement**: dùng thông tin điều kiện để loại những trạng thái không đi theo cạnh đó.

| Điểm chương trình | Khoảng `denominator` | Có thể bằng 0 không? |
| --- | --- | --- |
| Đầu phương thức | `[Integer.MIN_VALUE, Integer.MAX_VALUE]` | Có |
| Trong nhánh `denominator <= 0` | `[Integer.MIN_VALUE, 0]` | Có, nhưng nhánh trả về 0 |
| Trên cạnh sai của điều kiện | `[1, Integer.MAX_VALUE]` | Không |
| Ngay trước phép chia | `[1, Integer.MAX_VALUE]` | **Không** |

Do đó, với mô hình đúng về CFG và điều kiện, bộ phân tích có thể **chứng minh không chia cho 0 tại phép chia này**, dù đầu vào ban đầu hoàn toàn không ràng buộc.

### 5.2. Chứng minh một thuộc tính không chứng minh mọi thứ

Kết luận trên chỉ liên quan đến **mẫu số không bằng 0**. Nó không chứng minh phép chia đáp ứng toàn bộ nghiệp vụ, không đánh giá làm tròn số, tính công bằng của phép chia hoặc điều kiện truy cập.

Trong Java, phép chia `int` có một trường hợp đặc biệt `Integer.MIN_VALUE / -1` tạo kết quả `Integer.MIN_VALUE` theo quy tắc số nguyên Java, không ném `ArithmeticException` vì tràn. Phương thức ở ví dụ không đi đến phép chia với mẫu số âm, nên trường hợp đó không xảy ra tại đây. Điều này minh họa vì sao mô hình toán học và ngữ nghĩa máy phải được phân biệt.

### 5.3. Nếu điều kiện sai đi một chút thì sao?

```java
static int maybeUnsafeDivide(int numerator, int denominator) {
    if (denominator < 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Sau cạnh sai của `denominator < 0`, khoảng là `[0, Integer.MAX_VALUE]`. Giá trị 0 chưa bị loại, vì vậy bộ phân tích có lý do cảnh báo.

Cảnh báo này là một **lỗi có thể tái hiện**: `maybeUnsafeDivide(10, 0)` đi tới phép chia với mẫu số 0. Bổ sung unit test cho đầu vào này giúp xác nhận hành vi rồi sửa điều kiện thành `<= 0` nếu đúng hợp đồng.

## 6. Tại sao xấp xỉ đôi khi cảnh báo nhầm?

Giả sử một phương thức bảo đảm mẫu số chỉ nhận **-1 hoặc 1**:

```java
static int reciprocalSign(boolean negative) {
    int divisor;
    if (negative) {
        divisor = -1;
    } else {
        divisor = 1;
    }
    return 100 / divisor;
}
```

Tại `return`, tập giá trị **cụ thể** của `divisor` là:

```text
S = {-1, 1}
```

Nếu một bộ phân tích chỉ lưu khoảng nhỏ nhất và lớn nhất, sau khi hợp nhất hai nhánh sẽ thu được:

```text
alpha({-1, 1}) = [-1, 1]
```

Khoảng này **chứa 0**, dù không có nhánh nào gán 0 cho `divisor`. Nếu công cụ chỉ nhìn thấy `[-1, 1]` tại phép chia, nó không thể chứng minh mẫu số khác 0 và có thể đưa ra cảnh báo chia cho 0. Đây là **false positive do mất độ chính xác tại điểm hội tụ**.

### 6.1. Join ở điểm hội tụ

Phép **join** (ký hiệu `⊔`) kết hợp thông tin từ các đường đi. Trong miền khoảng, join thường là **bao lồi theo khoảng** (*interval hull*):

```text
[-1, -1] ⊔ [1, 1] = [-1, 1]
```

| Đường đi | Trạng thái cụ thể | Trạng thái trừu tượng |
| --- | --- | --- |
| `negative == true` | `divisor = -1` | `[-1, -1]` |
| `negative == false` | `divisor = 1` | `[1, 1]` |
| Sau khi hai nhánh gặp nhau | `divisor ∈ {-1, 1}` | `[-1, 1]` |

Join phải đủ rộng để giữ mọi giá trị có thể tới từ cả hai nhánh. Với miền khoảng, việc đưa thêm 0 là hệ quả hợp lệ của việc **nén tập rời rạc thành một khoảng liên tục**.

### 6.2. Cách làm chính xác hơn

Có thể tăng độ chính xác bằng những lựa chọn sau:

- **Miền tập hữu hạn**: giữ `{-1, 1}` thay vì `[-1, 1]`.
- **Miền dấu được thiết kế thích hợp**: phân biệt âm, dương và 0, hoặc biểu diễn hợp của hai trường hợp âm/dương.
- **Phân tích nhạy đường đi**: giữ trạng thái của hai nhánh riêng cho đến điểm sử dụng cần kiểm tra.
- **Miền quan hệ**: lưu quan hệ giữa biến và điều kiện nhánh khi thuộc tính yêu cầu.

Nhưng độ chính xác cao hơn thường tiêu tốn thêm bộ nhớ, thời gian và độ phức tạp. Vì vậy, công cụ thực tế phải chọn điểm cân bằng phù hợp với loại lỗi cần phát hiện.

### 6.3. False positive không có nghĩa mọi cảnh báo đều sai

Với `reciprocalSign`, ta có lập luận rõ ràng rằng 0 không thể xuất hiện; đó là cơ sở để phân loại cảnh báo. Nhưng với `maybeUnsafeDivide` ở phần trước, 0 **thực sự khả thi**. Không được suppress cảnh báo chỉ vì “công cụ dùng xấp xỉ” hoặc vì các bài kiểm thử thông thường đều xanh.

Cách xử lý tốt là tìm **đường đi, điều kiện và tập giá trị tại điểm dùng**, rồi đối chiếu với ngữ nghĩa Java và hợp đồng của phương thức.

## 7. Vòng lặp: tại sao phải tìm điểm cố định?

Nhánh `if` chỉ tạo một số đường đi hữu hạn trong ví dụ đơn giản. Vòng lặp có thể chạy nhiều lần, nên trạng thái ở **đầu vòng lặp** phụ thuộc trạng thái sau **những lần lặp trước**.

```java
static long countUp(int limit) {
    if (limit < 0) {
        throw new IllegalArgumentException("limit must be non-negative");
    }

    long i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Ta dùng `long` cho `i`; vì `limit` là số `int` không âm, giá trị `i` không vượt `Integer.MAX_VALUE` trong các đường thực thi hợp lệ của phương thức này, nên phép tăng không làm tràn `long`.

### 7.1. Tập trạng thái ở đầu vòng lặp

Nếu `limit = 3`, các giá trị cụ thể của `i` khi kiểm tra điều kiện là:

```text
{0, 1, 2, 3}
```

Một phép phân tích khoảng bắt đầu từ `[0, 0]`. Sau khi truyền qua cạnh vòng lặp rồi join với trạng thái ban đầu, tập có thể phát triển:

| Bước lặp của bộ phân tích | Khoảng `i` tại đầu vòng lặp |
| --- | --- |
| Khởi tạo | `[0, 0]` |
| Cập nhật lần 1 | `[0, 1]` |
| Cập nhật lần 2 | `[0, 2]` |
| Cập nhật lần 3 | `[0, 3]` |
| Khi không còn mở rộng | `[0, 3]` |

Điều này mô tả **vòng lặp của thuật toán phân tích**, không phải chỉ số lần ứng dụng thực tế chạy lặp. Bộ phân tích đưa thông tin qua CFG nhiều lượt cho đến khi trạng thái ổn định.

### 7.2. Điểm cố định (*fixed point*)

Nếu `F#` mô tả hiệu ứng chuyển và hợp nhất trạng thái quanh vòng lặp, ta tìm phần tử `A` sao cho:

```text
F#(A) = A
```

Một **điểm cố định** cho biết việc truyền thông tin thêm một lượt không làm thay đổi mô tả trừu tượng. Trong phân tích bảo thủ, kết quả phải bao trùm mọi trạng thái reachable theo mô hình; các thuật toán thường tìm một nghiệm đủ an toàn hoặc một điểm cố định hậu (*post-fixpoint*) thỏa quan hệ bao hàm cần thiết.

Với `limit = 3`, quá trình đơn giản có thể dừng nhanh. Nhưng nếu `limit` có thể lớn tới `Integer.MAX_VALUE`, việc mở rộng khoảng thêm 1 sau mỗi lượt sẽ quá tốn thời gian. Với các miền có chuỗi tăng vô hạn, thuật toán tăng dần thậm chí không bảo đảm hội tụ trong số bước hữu hạn nếu không có cơ chế hỗ trợ.

### 7.3. Widening và narrowing

**Widening** (*mở rộng cưỡng bức*) cho phép nhảy từ một xấp xỉ đang tăng sang xấp xỉ rộng hơn để rút ngắn hoặc bảo đảm quá trình hội tụ.

Ví dụ mang tính khái niệm:

```text
[0, 0]  ->  [0, 1]  ->  [0, 2]  -> ...
Sau widening có thể thành [0, +∞] trong miền số nguyên toán học
```

Điều này **giữ an toàn theo hướng bao ngoài** nhưng có thể làm mất giới hạn trên hữu ích. Để khôi phục một phần độ chính xác, một bộ phân tích có thể áp dụng **narrowing**, dùng lại điều kiện nhánh hoặc ràng buộc của chương trình sau khi đã hội tụ.

Chú ý rằng `+∞` trong ví dụ là ký hiệu của **miền số nguyên toán học trừu tượng**. Một analyzer cho Java phải tôn trọng độ rộng bit và quy tắc tràn của `int`/`long`. Không nên suy ra trực tiếp rằng mọi phép toán Java hoạt động trên số nguyên vô hạn.

## 8. Các miền trừu tượng khác cũng giải cùng một vấn đề

Khoảng số nguyên là ví dụ dễ tính tay. Trong công cụ phân tích Java thực tế, ta có thể thấy nhiều loại trạng thái trừu tượng khác nhau:

### 8.1. Nullness

```java
static int lengthOrZero(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Ở entry, `text` có thể mang trạng thái `MAYBE_NULL`. Nhánh `text == null` trả về sớm; trên nhánh tiếp tục, trạng thái được tinh chỉnh thành `NON_NULL`. Công cụ có thể loại trừ NPE tại `text.length()` theo các giả thiết thông thường của đoạn mã.

| Điểm | Nullness trừu tượng của `text` |
| --- | --- |
| Trước `if` | `MAYBE_NULL` |
| Nhánh điều kiện đúng | `NULL` |
| Nhánh điều kiện sai | `NON_NULL` |
| Tại `text.length()` | `NON_NULL` |

Không cần liệt kê mọi đối tượng `String` có thể được truyền vào: với thuộc tính **NPE do tham chiếu `text`**, chỉ cần biết null hay non-null.

### 8.2. Taint analysis

```java
String email = request.getParameter("email");
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
```

Để kiểm tra SQL injection, công cụ không cần biết **mọi chuỗi email** cụ thể; nó có thể đánh dấu `email` là `UNTRUSTED`, truyền trạng thái đó qua phép nối chuỗi, rồi kiểm tra liệu giá trị tới `executeQuery` có thể thay đổi cấu trúc truy vấn không.

Một bản sửa điển hình:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet rows = statement.executeQuery()) {
        // Xử lý dữ liệu...
    }
}
```

Điều này minh họa **trừu tượng theo thuộc tính quan tâm**: khi quan tâm tới ranh giới tin cậy, việc đánh dấu nguồn và điểm dùng quan trọng hơn khoảng số nguyên. Tuy nhiên, bộ phân tích phải có mô hình đúng về source, sink, API thư viện và cách tham số hóa; một cấu hình thiếu mô hình có thể bỏ sót đường dữ liệu.

### 8.3. Tích nhiều miền với nhau

Một analyzer có thể cần theo dõi cùng lúc **nullness**, **khoảng giá trị** và **taint**. Ví dụ trong một controller Java:

- `request` có khác `null` không?
- `quantity` có nằm trong khoảng hợp lệ không?
- `userInput` có được truyền riêng như giá trị tham số SQL không?

Kết hợp các miền tăng sức biểu đạt, nhưng cũng tăng chi phí và yêu cầu mô hình chính xác về ảnh hưởng giữa chúng. Những công cụ khác nhau chọn tập quy tắc, độ sâu phân tích và chiến lược xấp xỉ khác nhau.

## 9. Đọc cảnh báo qua lăng kính xấp xỉ

Phân tích trừu tượng giúp giải thích tại sao một cảnh báo nói **“possibly”** hoặc **“may”** thay vì xác nhận lỗi chắc chắn:

| Cảnh báo giả định | Trạng thái trừu tượng có thể dẫn đến cảnh báo | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| `Possible division by zero` | Khoảng mẫu số chứa 0 | 0 có thực sự nằm trên một đường khả thi tới phép chia không? |
| `Possible null dereference` | Tham chiếu được đánh dấu `MAYBE_NULL` | Có guard hoặc hợp đồng non-null trên **mọi đường** tới điểm dùng không? |
| `Potential SQL injection` | Giá trị `UNTRUSTED` có thể tới SQL sink | Nguồn, đường truyền, thao tác tham số hóa và mô hình thư viện có đúng không? |
| `Array index may be out of bounds` | Khoảng chỉ số có thể vượt giới hạn mảng | Công cụ có biết quan hệ giữa `index` và `array.length` không? |
| `Dead code / unreachable branch` | Mô hình không còn trạng thái tại nhánh (`⊥`) | Giả thiết của phép suy luận có đúng với runtime và cấu hình hiện tại không? |

### 9.1. Cách xác nhận một cảnh báo

1. **Xác định thuộc tính bị kiểm tra.** Ví dụ “mẫu số khác 0” là khác với “kết quả phép chia đúng nghiệp vụ”.
2. **Tìm điểm gây cảnh báo và đường đi.** Xem guard, phép gán, lời gọi và nhánh nào đưa dữ liệu tới đó.
3. **Xem công cụ đã biết gì.** Rule có theo dõi luồng dữ liệu? Có phân tích liên hàm? Có xử lý reflection, exception hoặc alias không?
4. **Đối chiếu miền trừu tượng với trường hợp cụ thể.** Nếu khoảng có 0, thử xây dựng đầu vào thật đưa 0 tới phép chia; nếu không dựng được, kiểm tra invariant loại trừ nó.
5. **Sửa nguyên nhân nếu lỗi thực.** Khi phù hợp, bổ sung kiểm thử hồi quy và chạy lại analyzer.
6. **Nếu false positive, ghi bằng chứng.** Chỉ suppress phạm vi nhỏ có căn cứ; đừng tắt cả nhóm rule để làm CI xanh.

### 9.2. Vì sao có false positive và false negative?

**False positive** có thể xuất hiện khi phân tích bao ngoài tạo ra trạng thái giả: như khoảng `[-1, 1]` chứa 0 dù tập thực chỉ là `{-1, 1}`. Đây là một hệ quả có thể chấp nhận được của phân tích sound nhưng chưa đủ chính xác.

**False negative** xuất hiện khi lỗi thực tồn tại mà công cụ không phát hiện. Nó có thể do quy tắc không bao phủ mẫu lỗi đó, cắt bớt đường phân tích, thiếu mô hình thư viện, reflection, mã native, luồng đồng thời hoặc một giả thiết không đúng. Không thể suy từ “có dùng abstract interpretation” rằng **mọi analyzer thực dụng** đều sound cho mọi loại lỗi trong mọi hoàn cảnh.

Kết quả phải được hiểu theo phạm vi cụ thể: một công cụ có thể sound đối với một nhóm lệnh/thuộc tính nhưng không có cam kết tương đương ở tính năng khác.

## 10. Xấp xỉ tác động gì đến hiệu năng và độ chính xác?

| Lựa chọn thiết kế | Tăng ưu điểm gì? | Đánh đổi gì? |
| --- | --- | --- |
| Khoảng độc lập cho từng biến | Bộ nhớ gọn, truyền giá trị nhanh | Mất thông tin quan hệ và tập giá trị rời rạc |
| Giữ từng nhánh riêng (*path-sensitive*) | Ít hợp nhất sai, giảm một số false positive | Nhiều trạng thái/đường cần lưu, dễ nổ theo số nhánh |
| Phân tích liên hàm | Theo dõi dữ liệu qua lời gọi, nâng khả năng tìm lỗi liên phương thức | Tốn thời gian; cần tóm tắt hàm và mô hình thư viện |
| Miền quan hệ | Chứng minh ràng buộc giữa các biến | Phép toán trừu tượng phức tạp hơn |
| Widening sớm | Hội tụ nhanh hơn với vòng lặp | Có thể mất giới hạn hữu ích, gây thêm cảnh báo |
| Narrowing/tinh chỉnh bằng guard | Có thể lấy lại một phần độ chính xác | Thêm lượt tính toán, không luôn khôi phục đủ thông tin |
| Phân tích heuristic có giới hạn | Phản hồi nhanh trên codebase lớn | Có thể bỏ sót lỗi hoặc không bảo đảm sound |

**Không có cấu hình tối ưu cho mọi trường hợp.** Ví dụ, kiểm tra style trong IDE nên phản hồi rất nhanh; kiểm tra bảo mật liên hàm trong CI có thể chấp nhận chi phí lớn hơn; chứng minh thuộc tính an toàn quan trọng có thể yêu cầu mô hình chính xác và kiểm soát giả thiết chặt chẽ.

## 11. Ứng dụng trong IDE, build và CI Java

Từ góc nhìn sử dụng công cụ, trừu tượng hóa thường diễn ra **bên trong** analyzer; người lập trình cần hiểu nó để đọc kết quả:

- **IDE:** ưu tiên cảnh báo rõ đường đi; kiểm tra guard có thực sự loại các giá trị nguy hiểm trước khi gọi API hay không.
- **Build:** trình biên dịch thực hiện một số phân tích tĩnh theo quy tắc Java; các plugin phân tích nguồn/bytecode có thể dùng những miền dữ liệu khác nhau. Công cụ phân tích bytecode phải chạy sau khi đã có file `.class`.
- **CI:** cấu hình rule, mức ưu tiên và điều kiện chặn phù hợp; khi có cảnh báo mới, cung cấp rule ID, vị trí, nguồn dữ liệu và giả thiết nếu công cụ hỗ trợ.
- **Code review:** kiểm chứng ý định nghiệp vụ, phân tích false positive trên đường đi thật và đảm bảo sửa code không chỉ loại cảnh báo mà còn giữ đúng hành vi.

Ví dụ trong dự án Maven:

```bash
mvn -B clean verify
```

Lệnh này **không tự kích hoạt mọi analyzer**: cần cấu hình plugin và goal đúng vòng đời build. Những công cụ như SpotBugs, PMD hoặc SonarJava có quy tắc và độ chính xác phụ thuộc phiên bản, plugin, cấu hình và khả năng phân tích; không nên giả định mọi công cụ đều có cùng miền trừu tượng hay cùng cam kết soundness.

Kết hợp **phân tích tĩnh + kiểm thử + code review** thường đem lại bằng chứng hữu ích hơn việc chỉ dựa vào một nguồn. Phân tích tĩnh khảo sát nhiều khả năng theo mô hình; kiểm thử xác nhận hành vi ở những ca chạy thật; reviewer đối chiếu với hợp đồng và rủi ro nghiệp vụ.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tạo khoảng xấp xỉ

Tại một điểm mã, biến `attempts` có thể nhận các giá trị cụ thể `{0, 2, 4, 9}`.

**Câu hỏi:** khoảng nhỏ nhất bao toàn bộ tập này là gì? Nó chứa thêm những giá trị nào?

**Đáp án gợi ý:** `[0, 9]`; chứa thêm `1, 3, 5, 6, 7, 8`. Đây là trạng thái giả do xấp xỉ bằng một khoảng liên tục.

### Bài 2 — Chứng minh không chia cho 0

```java
static int divide(int total, int count) {
    if (count == 0) {
        throw new IllegalArgumentException();
    }
    return total / count;
}
```

**Câu hỏi:** nếu phân tích guard chính xác, tại phép chia miền của `count` có chứa 0 không? Nếu dùng một khoảng đơn nhất, kết quả có thể mất độ chính xác ra sao?

**Đáp án gợi ý:** trên các đường bình thường tới phép chia, `count != 0` nên 0 không khả thi. Nhưng một miền khoảng **không thể biểu diễn chính xác** tập `[MIN_INT, -1] ∪ [1, MAX_INT]` bằng một khoảng duy nhất; khi gộp thành `[MIN_INT, MAX_INT]`, nó lại chứa 0, dẫn đến cảnh báo nhầm nếu công cụ không giữ guard/path information. Miền tập khoảng rời hoặc phân tích nhạy đường đi có thể khắc phục.

### Bài 3 — Phân biệt soundness và độ chính xác

Một analyzer xác định mẫu số ở lệnh chia thuộc `[-1, 1]`. Thực tế mẫu số chỉ có thể là `-1` hoặc `1`.

**Câu hỏi:** kết quả của analyzer có thể sound không? Vì sao vẫn có thể tạo false positive?

**Đáp án gợi ý:** có thể sound vì tập thực `{-1, 1}` nằm trọn trong khoảng `[-1, 1]`. Cảnh báo xuất hiện vì xấp xỉ chứa thêm 0, dù 0 không reachable.

### Bài 4 — Widening trên vòng lặp

Một phân tích khoảng mở rộng `i` như `[0,0]`, `[0,1]`, `[0,2]`, … qua các lần cập nhật, trong khi điều kiện dừng có thể rất lớn.

**Câu hỏi:** widening giúp gì và đánh đổi gì?

**Đáp án gợi ý:** widening đẩy nhanh/bảo đảm hội tụ bằng cách nhảy tới khoảng rộng hơn, nhưng có thể làm mất giới hạn trên, dẫn tới suy luận kém chính xác hơn. Narrowing hoặc tinh chỉnh dựa trên guard có thể khôi phục một phần thông tin.

### Bài 5 — Chọn miền theo thuộc tính

Nhóm phát triển cần kiểm tra ba nguy cơ: (a) phép chia cho 0, (b) dereference `null`, (c) dữ liệu HTTP ghép trực tiếp vào SQL.

**Câu hỏi:** miền trừu tượng nào phù hợp nhất để bắt đầu với từng nguy cơ?

**Đáp án gợi ý:** (a) khoảng/dấu số để xem 0 có thể xuất hiện; (b) nullness để biết `NULL/NON_NULL/MAYBE_NULL`; (c) taint theo dõi nguồn, lan truyền và sink. Mỗi miền phục vụ thuộc tính riêng; trường hợp phức tạp có thể cần kết hợp nhiều miền và phân tích liên hàm.

### Bài 6 — “Không có cảnh báo” có nghĩa gì?

Một công cụ không báo SQL injection nhưng dự án dùng reflection gọi thư viện tạo truy vấn SQL mà analyzer không mô hình hóa.

**Câu hỏi:** có thể kết luận ứng dụng không có SQL injection không?

**Đáp án gợi ý:** không. Tính đúng của kết luận phụ thuộc phạm vi phân tích và mô hình API. Cần kiểm tra thư viện, bảo đảm tham số hóa truy vấn và bổ sung kiểm thử phù hợp. “Không thấy đường nguy hiểm” khác với “đã chứng minh không tồn tại đường nguy hiểm”.

## 13. Những điểm cần nhớ

1. **Tập trạng thái cụ thể** chứa các giá trị và đường đi mà chương trình thực sự có thể đạt tới; số lượng thường quá lớn để lưu và duyệt trực tiếp.
2. **Trạng thái trừu tượng** nén nhiều trạng thái cụ thể thành mô tả ngắn như khoảng, dấu số, nullness hoặc taint; nó giữ thông tin hữu ích cho một thuộc tính đã chọn.
3. **Over-approximation** bao trùm mọi trạng thái thật trong phạm vi mô hình. Nếu tập bao ngoài không chứa trạng thái lỗi, có thể chứng minh vắng mặt loại lỗi đó theo giả thiết; nếu có trạng thái lỗi, cần kiểm tra tính khả thi.
4. **Join** hợp nhất thông tin tại điểm hội tụ; **transfer function** truyền trạng thái qua lệnh; **fixed point** giải bài toán vòng lặp; **widening** giúp hội tụ nhanh hơn nhưng có thể mất độ chính xác.
5. **False positive** có thể sinh từ trạng thái giả do xấp xỉ. **False negative** có thể sinh từ quy tắc, giới hạn triển khai hoặc mô hình không bao phủ; soundness không phải nhãn mặc định cho mọi công cụ.
6. Phải tôn trọng **ngữ nghĩa Java thực** (tràn số `int`, ngoại lệ, heap, callback, concurrency...) khi đưa ra kết luận; không dùng một chứng minh trên số nguyên toán học để mặc nhiên bảo đảm chương trình máy.
7. Khi đọc cảnh báo, hãy hỏi: **Miền trừu tượng nào đang được dùng? Giá trị nguy hiểm có thực sự reachable không? Kết luận dựa trên giả thiết gì?**

Điều làm diễn giải trừu tượng hữu ích không phải khả năng tái tạo mọi lần chạy, mà là khả năng **gộp rất nhiều lần chạy vào một mô tả có thể tính toán và có ý nghĩa đối với thuộc tính đang kiểm tra**. Hiểu sự đánh đổi giữa **độ bao phủ** và **độ chính xác** là nền tảng để thiết kế, sử dụng và đánh giá công cụ phân tích tĩnh Java một cách có căn cứ.
