# Hàm chuyển trừu tượng cho phép gán, phép toán và điều kiện

Khi phân tích tĩnh Java, ta thường không biết giá trị cụ thể của biến tại thời điểm chương trình chạy. Dù vậy, ta vẫn có thể suy luận rằng `count` nằm trong khoảng `[0, 10]`, `user` chắc chắn khác `null`, hoặc dữ liệu của `query` **có thể** đến từ nguồn không tin cậy. Cách làm đó dựa trên **diễn giải trừu tượng** (*abstract interpretation*): thay vô số trạng thái cụ thể bằng những trạng thái mô tả gần đúng, rồi mô phỏng tác động của từng câu lệnh bằng **hàm chuyển trừu tượng** (*abstract transfer function*).

Bài này thuộc chương **Diễn giải trừu tượng** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là cách xây hàm chuyển cho **phép gán, phép toán số học/logic và điều kiện Java**, sau đó nối các hàm này dọc control-flow graph (CFG). Nắm được chúng giúp hiểu công cụ phân tích mã nguồn/bytecode phát hiện null dereference, chia cho 0, lỗi khoảng giá trị và luồng dữ liệu bảo mật như thế nào; đồng thời giải thích false positive khi cấu hình công cụ trong IDE, build hoặc CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **trạng thái cụ thể**, **trạng thái trừu tượng**, miền trừu tượng và hàm cụ thể hóa `γ` (*concretization*).
2. Định nghĩa hàm chuyển `F#` của phép gán `x = e` và tính tác động của phép cộng, trừ, nhân, chia trong **miền khoảng** (*interval domain*).
3. Dùng **hàm lọc/giả định** `assume#` để thu hẹp trạng thái ở cạnh `true`/`false` của `if`, `&&` và `||`.
4. Tính tay một phân tích qua nhánh, nối trạng thái tại điểm hợp nhất, và hiểu vì sao vòng lặp cần điểm cố định (*fixpoint*).
5. Nhận diện các giới hạn về overflow số nguyên, ngoại lệ, tác dụng phụ, alias và lời gọi thư viện trước khi kết luận một cảnh báo là đúng hoặc sai.

## 1. Từ trạng thái cụ thể sang trạng thái trừu tượng

Một **trạng thái cụ thể** của chương trình có thể xem như ánh xạ từ biến/vị trí bộ nhớ tới giá trị đang có. Chẳng hạn:

```text
σ1 = { x = 2,  y = 5 }
σ2 = { x = 7,  y = 10 }
σ3 = { x = -1, y = 2 }
```

Nếu không biết đầu vào, static analyzer không thể chỉ chọn một trạng thái trong số đó. Nó lưu một **trạng thái trừu tượng** `σ#` đại diện cho **một tập** trạng thái cụ thể:

```text
σ# = { x ∈ [-1, 7], y ∈ [2, 10] }
```

Ký hiệu `[l, u]` diễn tả mọi số nguyên từ `l` đến `u`, kể cả hai đầu mút. Ví dụ `x ∈ [-1, 7]` chứa các khả năng `x = 2`, `x = 7`, `x = -1`, đồng thời có thể chứa những giá trị thực tế không xuất hiện trên bất kỳ đường chạy nào. Đó là cái giá của việc dùng mô hình gọn.

### 1.1. Miền khoảng và các phần tử đặc biệt

Trong miền khoảng số nguyên đơn giản:

- `[2, 5]` biểu diễn các giá trị 2, 3, 4, 5.
- `[0, +∞]` biểu diễn các giá trị không âm theo **mô hình số nguyên toán học**.
- `[-∞, +∞]` là trạng thái **không biết giới hạn** của biến trong mô hình ấy, thường ký hiệu `⊤` (*top*).
- `⊥` (*bottom*) biểu diễn **không có trạng thái khả thi**; chẳng hạn sau khi ràng buộc `x ∈ [1, 3]` với `x > 10`.

Trong Java, `int` và `long` là kiểu có giới hạn và phép toán có thể tràn số; ký hiệu `±∞` ở đây là **cách viết thuận tiện của miền phân tích**, không phải giá trị mà `int` Java có thể lưu. Một analyzer đúng phải xử lý riêng ngữ nghĩa tràn số hoặc giới hạn miền theo kiểu dữ liệu thực tế.

**Hàm cụ thể hóa** `γ` cho biết tập trạng thái cụ thể do một giá trị trừu tượng đại diện. Ví dụ:

\[
\gamma([2,5])=\{2,3,4,5\}.
\]

Thứ tự `a# ⊑ b#` nghĩa là `a#` **chính xác ít nhất bằng** `b#` nếu mọi giá trị thuộc `γ(a#)` đều thuộc `γ(b#)`. Ta có:

```text
[2, 3] ⊑ [1, 5] ⊑ [-∞, +∞]
```

Đi lên trong thứ tự này thường có nghĩa **giữ nhiều khả năng hơn và ít thông tin chính xác hơn**.

### 1.2. Miền trừu tượng không nhất thiết là khoảng số

| Miền | Giá trị trừu tượng ví dụ | Dùng để chứng minh hoặc cảnh báo |
|---|---|---|
| **Khoảng** (*interval*) | `x ∈ [1, 8]` | Có thể chia cho 0, vượt giới hạn, giá trị âm |
| **Dấu** (*sign*) | `NEGATIVE`, `ZERO`, `POSITIVE`, hoặc tập các dấu | Kiểm tra dấu, phép chia và nhánh |
| **Nullness** | `NULL`, `NON_NULL`, `MAYBE_NULL` | Dereference, kiểm tra null |
| **Constant propagation** | `CONST(5)`, `UNKNOWN` | Tối ưu nhánh, tính điều kiện hằng |
| **Taint** | `TAINTED`, `UNTAINTED`, `MAYBE_TAINTED` theo một chính sách | Dòng dữ liệu chưa tin cậy đến sink |

Một bộ phân tích có thể kết hợp nhiều miền thành **product domain**: chẳng hạn vừa lưu `x ∈ [0, 10]`, vừa biết tham chiếu `service` khác null. Tuy nhiên, kết hợp miền theo cách độc lập có thể làm mất quan hệ giữa các biến; ví dụ `x = y` nhưng chỉ lưu hai khoảng riêng không diễn tả được đầy đủ `x == y`.

## 2. Hàm chuyển trừu tượng là gì?

Một câu lệnh cụ thể biến trạng thái `σ` thành trạng thái mới hoặc gây chuyển điều khiển. Đặt `F` là **hàm chuyển cụ thể** của một thao tác hoàn tất bình thường. Bộ phân tích dùng `F#` để tạo trạng thái trừu tượng sau thao tác:

\[
F^{\#}:D^{\#}\longrightarrow D^{\#}.
\]

Với phân tích bảo thủ kiểu **over-approximation**, điều kiện an toàn về ngữ nghĩa là: mọi kết quả thực sự có thể xảy ra từ một trạng thái do `a#` mô tả đều nằm trong kết quả mà `F#(a#)` mô tả:

\[
\{F(\sigma)\mid \sigma\in\gamma(a^{\#}),\; F(\sigma)\text{ hoàn tất bình thường}\}
\subseteq \gamma(F^{\#}(a^{\#})).
\]

Nếu thao tác có thể ném ngoại lệ, mô hình cần **thêm trạng thái và cạnh ngoại lệ**, không được mặc định mọi đường đều hoàn tất bình thường. Tương tự, hiệu ứng lên field/heap phải được bảo toàn trong trạng thái trừu tượng.

Một hàm chuyển tốt thường có tính **đơn điệu** (*monotone*): đầu vào kém chính xác hơn không được tạo ra kết quả tự nhiên chính xác hơn theo cách vi phạm quan hệ thứ tự. Tính đơn điệu hỗ trợ giải các phương trình luồng dữ liệu và tính điểm cố định trong vòng lặp.

### 2.1. Ba loại thao tác cần tách rõ

| Thao tác nguồn | Đầu vào trừu tượng | Kết quả mong muốn |
|---|---|---|
| **Phép gán** `x = e` | Môi trường biến và trạng thái bộ nhớ trước phép gán | Tính giá trị `e`, rồi cập nhật đúng nơi chứa `x` nếu RHS hoàn tất |
| **Phép toán** `e1 + e2`, `e1 < e2`, `e1 / e2` | Giá trị trừu tượng các toán hạng, kiểu Java và hiệu ứng đánh giá | Giá trị kết quả gần đúng; có thể kèm trạng thái bất thường |
| **Điều kiện** `if (c)` | Trạng thái đầu vào và cấu trúc logic của `c` | Hai trạng thái riêng trên cạnh `true` và `false`, thu hẹp bởi điều kiện |

Trong nhiều framework, “đánh giá biểu thức” và “chuyển trạng thái” được triển khai chung vì một biểu thức Java như `x++` hoặc `obj.update()` có **tác dụng phụ**. Tách chúng thành phần giá trị và hiệu ứng ở đây để dễ hiểu, nhưng không được đánh rơi các hiệu ứng ấy khi cài đặt.

## 3. Hàm chuyển cho phép gán

Với biến cục bộ `x` và biểu thức `e` không có tác dụng phụ/ngoại lệ, hàm chuyển dạng đơn giản là:

\[
F^{\#}_{x=e}(\sigma^{\#})=
\sigma^{\#}[x\mapsto\operatorname{eval}^{\#}(e,\sigma^{\#})].
\]

Nghĩa là tính giá trị trừu tượng của vế phải, sau đó **thay** giá trị trừu tượng của `x` trong môi trường; các biến khác giữ nguyên. `eval#` là bộ đánh giá biểu thức theo miền đã chọn.

```java
int x = input;
int y = x + 2;
x = 0;
```

Giả sử `input ∈ [1, 4]` và không có overflow:

| Bước | `x` | `y` | Phép chuyển |
|---|---|---|---|
| Trước chương trình | Chưa có giá trị local phù hợp để đọc | Chưa khai báo | Ràng buộc đầu vào `input ∈ [1, 4]` |
| `int x = input` | `[1, 4]` | Chưa khai báo | Tạo/cập nhật symbol `x` |
| `int y = x + 2` | `[1, 4]` | `[3, 6]` | `eval#(x + 2) = [3, 6]` |
| `x = 0` | `[0, 0]` | `[3, 6]` | Gán lại `x`; `y` giữ giá trị đã tính trước đó |

Ở bước cuối, `y` không tự đổi theo `x`: hai biến local kiểu `int` giữ các **giá trị** đã được gán, không có liên kết tham chiếu động giữa `y` và biểu thức `x + 2` trong quá khứ.

### 3.1. Strong update và weak update

**Strong update** thay trạng thái cũ của một vị trí chắc chắn được ghi. Ví dụ `x = 0` với local `x` đã được xác định chính xác sẽ thay khoảng cũ bằng `[0, 0]`.

**Weak update** thường được dùng khi phép ghi có thể tác động đến **một trong nhiều vị trí heap** do alias: thay vì xóa thông tin về tất cả vị trí có khả năng bị ghi, analyzer giữ hợp thông tin cũ và mới cho từng vị trí có thể bị ảnh hưởng.

```java
static class Box { int value; }

static void store(Box a, Box b, boolean chooseA) {
    Box target = chooseA ? a : b;
    target.value = 0;
}
```

Nếu `a` và `b` có thể trỏ tới những đối tượng khác nhau mà công cụ không biết chắc `target` là đối tượng nào, nó **không được kết luận** cả `a.value` và `b.value` chắc chắn bằng 0 sau phép gán. Mô hình alias/heap cần giữ các khả năng đúng; mức mạnh/yếu của cập nhật tùy độ chính xác của phân tích điểm trỏ (*points-to analysis*).

### 3.2. Đánh giá vế phải trước khi gán

```java
int result = 42;
result = 10 / divisor;
```

Nếu `divisor == 0`, phép chia nguyên ném `ArithmeticException` **trước khi** phép gán `result` hoàn tất. Trạng thái theo đường ngoại lệ vẫn có `result == 42`, dù những tác dụng phụ đã thực hiện trong quá trình tính vế phải vẫn có thể tồn tại. Trên đường bình thường, hàm chuyển có thể cập nhật `result` bằng thương số.

Một analyzer chỉ thực hiện `result ← eval#(10 / divisor)` mà không tách nhánh ngoại lệ có thể sai ở cả phép phân tích giá trị lẫn luồng điều khiển.

## 4. Hàm chuyển cho phép toán số học

Trên **miền khoảng**, ta làm toán với các cận để bao phủ tất cả kết quả. Các công thức dưới đây dùng số nguyên toán học và giả định thao tác thực tế **không tràn** kiểu Java đang xét.

Với `X = [a, b]`, `Y = [c, d]`:

\[
X+Y=[a+c,\;b+d].
\]

\[
X-Y=[a-d,\;b-c].
\]

Với phép nhân, lấy min và max của **bốn tích đầu mút**:

\[
X\times Y=\left[\min(ac,ad,bc,bd),\;\max(ac,ad,bc,bd)\right].
\]

Ví dụ tính tay:

```text
x ∈ [-3, 6]
y ∈ [2, 4]

x + y ∈ [-1, 10]
x - y ∈ [-7, 4]
x * y ∈ [-12, 24]
```

Các công thức cho khoảng độc lập có thể **mất thông tin quan hệ**. Nếu `x ∈ [1, 10]`, phép tính `x - x` trong thực tế luôn bằng 0, nhưng phép trừ khoảng độc lập cho `[-9, 9]`. Phân tích constant/symbolic hoặc miền quan hệ (*relational domain*) có thể chứng minh chính xác hơn.

### 4.1. Phép chia và đường ngoại lệ

Với phép chia nguyên Java `x / y`, phải kiểm tra **mẫu số có thể bằng 0 không**:

- Nếu `0 ∉ Y`, có thể tính một khoảng bao phủ các thương số nguyên theo quy tắc làm tròn về 0.
- Nếu `0 ∈ Y`, cần xét **đường ngoại lệ `ArithmeticException`** cho trường hợp `y == 0`, và đường bình thường cho các giá trị `y != 0`.
- Không được lấy một phép chia khoảng toán học thiếu xác định tại 0 rồi kết luận chương trình không có ngoại lệ.

```java
static int quotient(int numerator, int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Ở lệnh `return numerator / denominator`, nhánh còn lại của `if` bảo đảm `denominator != 0` (với biến local không bị thay đổi), nên riêng lỗi **chia cho 0** được loại bỏ. Tuy vậy, phép chia nguyên `Integer.MIN_VALUE / -1` là trường hợp đặc biệt của Java: kết quả bị overflow và bằng `Integer.MIN_VALUE`, không ném ngoại lệ chỉ vì overflow. Phân tích khoảng cần phù hợp với ngữ nghĩa này nếu muốn kết luận chặt chẽ.

### 4.2. Overflow của Java ảnh hưởng trực tiếp đến soundness

```java
int x = Integer.MAX_VALUE;
int y = x + 1; // y == Integer.MIN_VALUE do overflow int.
```

Hàm chuyển khoảng đơn giản `[MAX_VALUE, MAX_VALUE] + [1, 1]` mà trả `[MAX_VALUE+1, MAX_VALUE+1]` theo số nguyên toán học **không còn mô tả giá trị `int` Java**. Một bộ phân tích có thể:

1. Dùng miền số nguyên theo **bit-vector 32/64 bit** có phép toán modulo tương ứng.
2. Chia các khoảng bị quấn quanh (*wrapped intervals*) hoặc dùng một biểu diễn chính xác hơn.
3. Khi không đủ chính xác, **nới rộng** kết quả về một khoảng bao phủ mọi giá trị `int` có thể xảy ra.

Tương tự, `double`/`float` còn có `NaN`, vô cực và quy tắc làm tròn, khác phép toán số nguyên. Không được dùng một công thức khoảng cho mọi kiểu rồi coi đó là mô hình Java đầy đủ.

### 4.3. Lời gọi phương thức không mặc nhiên là phép toán thuần

`String.length()` có thể được mô hình hóa là số nguyên không âm nếu receiver khác null; nhưng với receiver null, nó có thể ném `NullPointerException`. Lời gọi getter tùy ý có thể thay đổi trạng thái, trả giá trị khác nhau sau mỗi lần gọi hoặc ném ngoại lệ. Khi không có source/bytecode của thư viện, analyzer cần summary hoặc xấp xỉ bảo thủ, không được giả định lời gọi là phép toán toán học không tác dụng phụ chỉ vì tên hàm gợi ý như vậy.

## 5. Hàm chuyển cho điều kiện: `assume#`

Điều kiện không chỉ tạo hai đường đi; nó còn **cung cấp thông tin mới** về giá trị của biến trên từng cạnh. Một bộ phân tích thường dùng hàm:

\[
\operatorname{assume}^{\#}(\sigma^{\#},c,\text{true/false}).
\]

Hàm này **lọc** trạng thái đầu vào để giữ những giá trị phù hợp với điều kiện `c` trên cạnh tương ứng. Nếu không còn giá trị khả thi, kết quả là `⊥`.

Ví dụ `x ∈ [-4, 8]` và điều kiện `x > 0`:

```text
             [x > 0?]
              /    \
           true    false
             |        |
     x ∈ [1, 8]   x ∈ [-4, 0]
```

Với một biến `int` và hằng `k`, các phép lọc đơn giản:

| Điều kiện | Cạnh true (với `x ∈ [l, u]`) | Cạnh false |
|---|---|---|
| `x < k` | `[l, min(u, k-1)]` | `[max(l, k), u]` |
| `x <= k` | `[l, min(u, k)]` | `[max(l, k+1), u]` |
| `x > k` | `[max(l, k+1), u]` | `[l, min(u, k)]` |
| `x >= k` | `[max(l, k), u]` | `[l, min(u, k-1)]` |
| `x == k` | `[k, k]` nếu `k` thuộc khoảng | Khoảng có thể không đổi nếu bỏ một điểm ở giữa |

Các khoảng rỗng trở thành `⊥`; các công thức cận mang tính toán học, cần kiểm tra biên kiểu máy khi triển khai (`k ± 1` có thể vượt giới hạn `int`). Với điều kiện `x != k`, miền khoảng **không thể luôn biểu diễn việc loại một điểm ở giữa khoảng**, ví dụ `[0, 10] \ {5}`. Muốn chính xác hơn có thể dùng miền hợp khoảng, miền tập giá trị hoặc thêm ràng buộc disequality.

### 5.1. Phải giữ riêng hai cạnh true/false

```java
static int positivePart(int x) {
    if (x > 0) {
        return x;
    }
    return 0;
}
```

Nếu đầu vào `x ∈ [-5, 9]`, cạnh `true` có `x ∈ [1, 9]` và cạnh `false` có `x ∈ [-5, 0]`. Đầu ra toàn hàm thuộc `[0, 9]`. Nếu bỏ qua điều kiện mà chuyển nguyên khoảng đầu vào vào cả hai nhánh, kết quả có thể kém chính xác, gây cảnh báo giá trị âm giả.

### 5.2. `&&`, `||` và thứ tự đánh giá

Xét:

```java
static boolean safe(String text) {
    return text != null && text.length() > 3;
}
```

`&&` đánh giá vế phải **chỉ khi** vế trái là `true`. Một phép phân tích nullness sẽ tính:

```text
Trước điều kiện: text = MAYBE_NULL

text != null:
  true  -> text = NON_NULL -> đánh giá text.length() > 3
  false -> text = NULL     -> kết quả false, KHÔNG gọi length()
```

Vì vậy, cảnh báo NPE cho lời gọi `length()` chỉ do `text` có thể null tại **đầu điều kiện** là thiếu căn cứ: trạng thái cần xét là ở **cạnh thực sự dẫn tới lời gọi**.

Với `a || b`, vế phải chỉ được đánh giá khi `a` là false. Chẳng hạn `text == null || text.isBlank()` vẫn an toàn với `text == null` vì `isBlank()` chỉ chạy trên đường `text != null`. Ngược lại, `text != null || text.isBlank()` là biểu thức có thể ném NPE khi `text` null.

Các phép lọc trên `&&`/`||` phải tôn trọng **tác dụng phụ và ngoại lệ** của từng toán hạng. Không được đánh giá vế phải trước hoặc giả định nó luôn chạy. Đối với `&` và `|` trên `boolean`, cả hai toán hạng được đánh giá khi vế trái hoàn tất bình thường, nên CFG khác `&&`/`||`.

### 5.3. Điều kiện nhiều biến có thể làm miền khoảng mất thông tin

```java
if (x < y) {
    // x chắc chắn nhỏ hơn y trên đường này.
}
```

Khi chỉ lưu độc lập `x ∈ [0, 10]`, `y ∈ [0, 10]`, miền khoảng đơn thuần không thể mô tả trọn quan hệ `x < y`. Một thuật toán lọc có thể thu hẹp cận một phần, nhưng nhiều thông tin quan hệ vẫn mất. Những miền như **difference-bound matrices, octagons** hoặc **polyhedra** có thể theo dõi quan hệ giữa các biến chính xác hơn, đổi lại tốn tài nguyên. **Chọn miền trừu tượng là sự đánh đổi giữa chi phí và khả năng chứng minh.**

## 6. Ví dụ tính tay qua phép gán, phép toán và điều kiện

Xem phương thức Java sau:

```java
static int compute(int input) {
    int value = input + 2;         // A: phép gán và cộng
    int result;

    if (value > 0) {              // B: lọc hai cạnh
        result = value * 2;       // C: phép nhân
    } else {
        result = -value;          // D: phép đổi dấu
    }

    return result;                // J: điểm hợp nhất
}
```

Giả sử từ hợp đồng đầu vào hoặc phép kiểm tra trước đó, analyzer biết `input ∈ [-3, 6]`. Khoảng này đủ nhỏ để các phép tính dưới đây **không gây overflow `int`**.

```text
                    [input ∈ [-3, 6]]
                            |
                 [value = input + 2]
                            |
                       value ∈ [-1, 8]
                            |
                     [value > 0?]
                        /       \
                      true     false
                       |         |
            value ∈ [1, 8]   value ∈ [-1, 0]
                       |         |
           [result=value*2]   [result=-value]
                       |         |
             result ∈ [2,16]  result ∈ [0,1]
                       \         /
                        [J: join]
                            |
                      result ∈ [0,16]
```

Tính từng bước:

| Bước | Phép chuyển trừu tượng | Kết quả |
|---|---|---|
| A | `eval#(input + 2)` | `value ∈ [-1, 8]` |
| B.true | `assume#(value > 0, true)` | `value ∈ [1, 8]` |
| B.false | `assume#(value > 0, false)` | `value ∈ [-1, 0]` |
| C | Nhân khoảng `[1, 8] × [2, 2]` | `result ∈ [2, 16]` |
| D | Đổi dấu khoảng `[-1, 0]` | `result ∈ [0, 1]` |
| J | `join#([2,16], [0,1])` | `result ∈ [0,16]` |

Với miền khoảng, phép `join#` thường dùng **convex hull** (bao khoảng nhỏ nhất):

\[
[a,b]\sqcup[c,d]=[\min(a,c),\max(b,d)].
\]

Ở ví dụ này, cận `[0,16]` mô tả đúng tập đầu ra một cách an toàn (có thể bao gồm số không thực sự nhận được). Nếu bỏ phép lọc tại `value > 0`, hai nhánh có thể lần lượt cho khoảng `[-2,16]` và `[-8,1]`, nối thành `[-8,16]`. Suy luận thiếu ngữ nghĩa điều kiện khiến analyzer **không chứng minh được kết quả luôn không âm**, dù mã nguồn bảo đảm như vậy.

**Điểm quan trọng:** một `if` không chỉ có nhiệm vụ chọn block. Nó là một **hàm chuyển thông tin trên cạnh**, giúp các phép toán trong mỗi nhánh có đầu vào chính xác hơn.

## 7. Từ các câu lệnh riêng lẻ đến toàn bộ CFG

Trong một phương thức lớn, phân tích cần truyền trạng thái qua các **basic block** và hợp nhất ở điểm có nhiều đường đi tới. Với `IN[B]` là trạng thái vào block `B`, `OUT[B]` là trạng thái ra và `F#_B` là phép chuyển tổng hợp của những lệnh trong block:

\[
OUT[B]=F_B^{\#}(IN[B]).
\]

Ở điểm hợp nhất:

\[
IN[B]=\bigsqcup_{P\in pred(B)}OUT[P].
\]

Ký hiệu `⊔` là **join theo miền trừu tượng**, không nhất thiết là phép hợp tập đơn thuần. Với miền khoảng, join là bao khoảng; với nullness, join của `NULL` và `NON_NULL` là `MAYBE_NULL`. Những cạnh có điều kiện phải áp dụng `assume#` **trước khi** chuyển trạng thái đến hậu nhiệm tương ứng.

### 7.1. Nullness là một ví dụ khác của cùng nguyên lý

Ta có thể dùng miền nullness gồm:

```text
                 MAYBE_NULL (⊤)
                  /        \
                NULL      NON_NULL
                  \        /
                    ⊥
```

`NULL` và `NON_NULL` là hai trạng thái không so sánh được về độ chính xác, nhưng cùng đứng dưới `MAYBE_NULL`. Mỗi lệnh chuyển trạng thái:

- `String name = null;` tạo `name = NULL`.
- `name = "ready";` chuyển thành `name = NON_NULL` nếu phép gán hoàn tất.
- `name = unknownMethod();` có thể cho `MAYBE_NULL` nếu thiếu hợp đồng về kết quả.
- Cạnh true của `name != null` thu hẹp thành `NON_NULL`; cạnh false thu hẹp thành `NULL`.
- Nếu hai đường đi mang `NULL` và `NON_NULL` hợp nhất, kết quả là `MAYBE_NULL`.

Phân tích dựa trên **symbol và vị trí bộ nhớ**: tham số `name` và field `this.name` cùng chữ không phải cùng biến. Một phép kiểm tra tham số không tự bảo đảm field non-null; một getter gọi hai lần cũng không tự bảo đảm trả cùng đối tượng ở cả hai lần.

### 7.2. Biểu diễn source, bytecode và IR

| Mức chương trình | Hàm chuyển quan sát thao tác gì? | Điểm cần giữ chính xác |
|---|---|---|
| **AST + semantic model** | Phép gán, toán tử, thứ tự toán hạng, cú pháp guard, symbol | Đúng khai báo, kiểu, hiệu ứng ngầm như unboxing và short-circuit |
| **JVM bytecode** | `iload`, `istore`, `iadd`, `imul`, `idiv`, `if*`, `invoke*`, `getfield`, `putfield`... | Operand stack, local slot, handler và ngoại lệ ngầm định |
| **CFG/IR/SSA** | Gán vào phiên bản giá trị, lời gọi, nhánh, `phi`, đọc/ghi heap | Cạnh true/false/exception, def–use, join và summary qua phương thức |

Sau khi compiler chuyển source sang bytecode, biểu thức ngắn mạch thường xuất hiện dưới dạng **nhảy có điều kiện**, không còn một instruction tên `&&`. Công cụ từ bytecode phải dựng CFG rồi áp dụng hàm chuyển lên lệnh stack hoặc IR được chuẩn hóa. Cả hai cách tiếp cận đều cần giữ đúng **thứ tự đánh giá, kiểu và đường ngoại lệ**.

Trong SSA, `phi` tại điểm hợp nhất mô tả giá trị đến từ nhánh đã đi qua; `phi` **không phải opcode JVM**. Nếu cả hai nhánh có `result1 ∈ [2,16]` và `result2 ∈ [0,1]`, hàm chuyển cho `result3 = phi(result1, result2)` thường join hai khoảng thành `[0,16]`.

## 8. Vòng lặp, điểm cố định và widening

CFG có vòng lặp chứa cạnh quay về, nên trạng thái đầu vòng phụ thuộc kết quả các lần lặp trước. Analyzer thường tính lặp các phương trình cho đến khi chúng **không còn thay đổi** (*fixpoint*).

```java
static int countToLimit(int limit) {
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Nếu biết `limit = 100`, các trạng thái đầu vòng có thể lần lượt mở rộng từ `[0,0]`, `[0,1]`, `[0,2]`... tùy thuật toán. Phân tích tất cả các giá trị một cách tuần tự có thể tốn kém, nhất là khi giới hạn lớn hoặc chưa biết. **Widening** (`▽`) là phép tăng tốc hội tụ bằng cách mở rộng nhanh khoảng, ví dụ từ `[0,1]` rồi `[0,2]` có thể nhảy tới `[0,+∞]` theo một chính sách widening đơn giản.

Widening tăng tốc nhưng có thể làm mất thông tin như `i <= 100`. Một pha **narrowing**, hoặc widening dùng ngưỡng được lựa chọn, có thể phục hồi một phần độ chính xác. Cần phân biệt:

- **Hội tụ:** thuật toán dừng với nghiệm phù hợp của hệ phương trình trừu tượng.
- **Độ chính xác:** nghiệm đó có đủ hẹp để chứng minh tính chất mong muốn hay không.
- **Soundness:** trạng thái trừu tượng vẫn bao phủ mọi hành vi cụ thể thuộc mô hình phân tích, kể cả khi kết quả kém chính xác.

### 8.1. Các điều kiện có thể không khả thi

Nếu phân tích suy ra `i ∈ [0, 5]` nhưng đến cạnh true của `i > 10`, `assume#` cho `⊥`, nên cạnh đó **không có trạng thái thực thi khả thi** theo giả định hiện có. Loại bỏ đường không khả thi giúp giảm false positive. Tuy nhiên, không được xóa cạnh vì **nghĩ rằng** điều kiện không thể đúng mà không có bằng chứng từ trạng thái/summary hợp lệ.

## 9. Ngoại lệ, tác dụng phụ và heap: vì sao transfer đơn giản chưa đủ?

Ví dụ:

```java
static int attempts;

static int parseLength(String raw) {
    attempts++;
    String cleaned = raw.trim();
    return cleaned.length();
}
```

Nếu `raw == null`, `attempts++` đã tăng trước khi `raw.trim()` ném `NullPointerException` (giả sử không có can thiệp đồng thời và các thao tác trước đó hoàn tất). Trạng thái truyền theo **cạnh ngoại lệ** phải chứa hiệu ứng tăng `attempts`, trong khi local `cleaned` **chưa được gán** từ lời gọi thất bại. Nếu compiler/analyzer bỏ qua đường bất thường, suy luận resource, nullness hoặc trạng thái bộ nhớ có thể sai.

Cần quan tâm các trường hợp:

1. **Short-circuit:** `x != null && x.length() > 0` chỉ đánh giá `length()` trên cạnh `x != null`.
2. **Phép gán có RHS ném ngoại lệ:** biến đích không nhận giá trị mới khi RHS chưa hoàn tất, nhưng các side effect của RHS trước khi ném vẫn có thể tồn tại.
3. **Lời gọi chưa có thân:** thiếu classpath, method summary hoặc mô hình framework buộc analyzer nới trạng thái cho giá trị trả về và những nơi có thể bị sửa.
4. **Field và alias:** gán `obj.value = 0` không tương đương gán local `value = 0`; các tham chiếu khác có thể trỏ tới cùng đối tượng.
5. **Đồng thời:** field chia sẻ giữa các luồng có thể đổi sau guard nếu thiếu đồng bộ; suy luận đơn luồng không tự chứng minh thread-safety.

Một công cụ có thể chọn **bỏ qua một số hiệu ứng hoặc loại ngoại lệ** để giảm chi phí; người dùng cần biết phạm vi mô hình trước khi diễn giải kết quả cảnh báo như bằng chứng chắc chắn.

## 10. Liên hệ với phát hiện lỗi, bảo mật và false positive

### 10.1. Ví dụ chia cho 0

```java
static int safeRatio(int total, int count) {
    if (count == 0) {
        return 0;
    }
    return total / count;
}
```

Một analyzer tính được trạng thái ở lệnh chia sau nhánh `return` là `count != 0` sẽ loại được lỗi chia cho 0. Nếu miền của nó là **khoảng đơn** mà đầu vào `count ∈ [-5,5]`, điều kiện `count != 0` tạo tập rời `[-5,-1] ∪ [1,5]` không thể mô tả bằng một khoảng duy nhất. Một phép lọc mất thông tin có thể giữ `[-5,5]` và **vẫn phát cảnh báo khả năng chia cho 0**, dù guard đúng: đó là một false positive do miền trừu tượng chưa đủ sức diễn đạt, không phải lỗi trong quy tắc Java. Miền hợp khoảng hoặc một fact bổ sung `count ≠ 0` có thể giải quyết.

### 10.2. Ví dụ taint và hàm chuyển của sanitizer

```java
static void handle(String untrusted, boolean useFixed) {
    String value = untrusted;

    if (useFixed) {
        value = "fixed";
    }

    sensitiveSink(value);
}
```

`sensitiveSink` là API minh họa; rủi ro tùy sink cụ thể. Nếu `untrusted` được đánh dấu `TAINTED`, hàm chuyển của phép gán ở nhánh `useFixed` có thể tạo `UNTAINTED`, còn nhánh kia giữ `TAINTED`. Khi join, kết quả là `MAYBE_TAINTED`, nên một rule may-taint có thể báo dữ liệu chưa tin cậy có đường đi đến sink.

Muốn chứng minh dữ liệu đã được làm sạch, cần mô hình **đúng hợp đồng sanitizer**, bao gồm trường hợp nó ném ngoại lệ hoặc chỉ làm sạch một số kiểu dữ liệu. Coi mọi hàm tên `sanitize` là chắc chắn an toàn là một hàm chuyển không có căn cứ, có thể tạo false negative bảo mật.

### 10.3. Kiểm tra một cảnh báo dựa trên đường đi

| Cảnh báo | Transfer hoặc giả định cần xem | Nguyên nhân khả dĩ của false positive |
|---|---|---|
| Possible null dereference | `assume#(x != null)` có được áp dụng lên đúng cạnh không? | Bỏ guard hoặc mất identity của biến |
| Possible division by zero | Miền có biểu diễn được `x != 0` không? | Khoảng đơn không giữ được một lỗ ở số 0 |
| Array index out of bounds | `i >= 0 && i < array.length` có lọc và giữ quan hệ biến–độ dài mảng không? | Miền không quan hệ làm mất ràng buộc giữa `i` và `array.length` |
| Potential taint at sink | Có mô hình source, sanitizer, sink và join các nhánh đúng không? | Thiếu thông tin đường đi, policy hoặc summary thư viện |
| Resource may leak | Hàm mở/đóng, ngoại lệ và ownership có được mô hình không? | Không nhận ra `try-with-resources` hoặc hợp đồng bàn giao tài nguyên |

Quy trình đọc cảnh báo thực tế:

1. **Tìm thao tác gây cảnh báo:** lệnh nguồn, bytecode hoặc IR nào? Kiểu Java và symbol nào đang được xét?
2. **Xác định miền:** analyzer theo dõi khoảng, nullness, dấu, constant, taint hay tổ hợp? Miền đó có thể mô tả ràng buộc quan trọng không?
3. **Lần theo hàm chuyển:** phép gán nào thay trạng thái, phép toán nào có thể overflow/throw, guard nào lọc cạnh true/false?
4. **Kiểm tra join và vòng lặp:** một nhánh không khả thi có bị giữ lại; widening có mở rộng khoảng quá mức hay không?
5. **Xem hợp đồng ngoài phương thức:** classpath, method summary, nullable annotation, alias, ngoại lệ và cấu hình IDE/build/CI có đồng nhất không?
6. **Xác minh tính khả thi:** nếu còn đường đi gây lỗi thật, ưu tiên sửa; nếu chỉ còn đường không khả thi do xấp xỉ, ghi rõ chứng cứ để cải thiện quy tắc/cấu hình hoặc suppress có lý do.

**Một cảnh báo “may be null” không chứng minh lỗi chắc chắn xảy ra.** Mặt khác, không có cảnh báo cũng không mặc nhiên chứng minh mã an toàn: bộ phân tích có thể bỏ qua hiệu ứng, một loại lỗi hoặc một thư viện ngoài phạm vi hỗ trợ.

## 11. Thực hành kiểm tra suy luận của analyzer

Có thể dùng ba đoạn code nhỏ để tự đối chiếu với công cụ Java trong IDE và khi chạy build/CI. Không nhất thiết công cụ nào cũng hỗ trợ tất cả bài toán; xem giải thích của từng rule.

**Tình huống A — Guard khiến lỗi null không thể xảy ra trên nhánh đọc:**

```java
static int length(String s) {
    if (s == null) return 0;
    return s.length();
}
```

**Tình huống B — Khoảng cần loại 0 nhưng khó biểu diễn bằng một interval duy nhất:**

```java
static int divide(int n, int d) {
    if (d == 0) return 0;
    return n / d;
}
```

**Tình huống C — Số nguyên có thể overflow:**

```java
static int next(int n) {
    return n + 1;
}
// Với n = Integer.MAX_VALUE, kết quả là Integer.MIN_VALUE.
```

Khi so sánh kết quả, ghi lại rule ID, phiên bản JDK, dependency/classpath, source hay bytecode được quét, phiên bản analyzer và cấu hình severity. Một rule có thể không phân tích khoảng hoặc overflow dù các đoạn mã vẫn giúp minh họa ngữ nghĩa Java. Điều quan trọng là hiểu **bằng chứng mà hàm chuyển thực sự cung cấp**, thay vì chỉ so số lượng cảnh báo.

## 12. Bài tập tự kiểm tra

### Bài 1 — Phép gán và phép cộng

Cho `x ∈ [3, 8]`, `y ∈ [-1, 2]`, lần lượt chạy `z = x + y; x = 0;`. Tính khoảng của `z` và `x` sau hai phép gán, giả sử không overflow. Vì sao phép gán thứ hai không đổi `z`?

### Bài 2 — Lọc theo điều kiện

Cho `n ∈ [-6, 9]` tại `if (n >= 4)`. Tính trạng thái `n` trên cạnh true, false. Nếu true branch trả `n - 4`, kết quả nằm trong khoảng nào?

### Bài 3 — Join qua hai nhánh

Cho:

```java
static int classify(int v) {
    int r;
    if (v < 0) {
        r = 1;
    } else {
        r = 10;
    }
    return r;
}
```

Tại lệnh `return`, một **miền khoảng đơn** tính `r` bằng khoảng nào? Vì sao khoảng đó có thể chứa những giá trị chương trình không bao giờ trả?

### Bài 4 — Không biểu diễn được `!=`

Nếu `d ∈ [-2, 2]`, tại sao `if (d != 0) return 12 / d;` có thể làm một analyzer chỉ dùng interval vẫn cảnh báo chia cho 0, dù lệnh `return` chỉ chạy khi `d != 0`?

### Bài 5 — Ngoại lệ và side effect

Xét:

```java
static int counter;

static int compute(int denominator) {
    counter++;
    return 10 / denominator;
}
```

Nếu `denominator == 0`, trạng thái nào được mang trên cạnh ngoại lệ? Có thể coi `counter++` chưa diễn ra không?

### Gợi ý đáp án

- **Bài 1:** `z ∈ [2, 10]`; sau `x = 0`, `x ∈ [0, 0]`. `z` là local đã nhận kết quả cộng trước đó và không tự liên kết với `x`.
- **Bài 2:** true: `n ∈ [4, 9]`; false: `n ∈ [-6, 3]`; kết quả `n - 4` trên nhánh true thuộc `[0, 5]`.
- **Bài 3:** `r ∈ [1, 10]`. Miền khoảng bao cả 2, 3, ..., 9, dù chương trình chỉ trả 1 hoặc 10; miền tập giá trị `{1, 10}` có thể chính xác hơn.
- **Bài 4:** `d != 0` cho tập `{-2,-1,1,2}`; một khoảng đơn bao tập này vẫn là `[-2,2]`, chứa 0. Cần miền mạnh hơn hoặc thêm fact khác `d ≠ 0`.
- **Bài 5:** `counter` đã tăng trước khi phép chia ném `ArithmeticException`; cạnh ngoại lệ phải mang trạng thái sau phép tăng. Ngoại lệ không tự hoàn tác tác dụng phụ đã xảy ra.

**Ghi nhớ:** hàm chuyển trừu tượng trả lời **“sau thao tác này, những trạng thái nào vẫn có thể xảy ra?”**. Phép gán cập nhật vị trí lưu trữ, phép toán tạo giá trị gần đúng theo kiểu Java, và điều kiện thu hẹp tập trạng thái trên từng cạnh. Khi truyền các hàm chuyển qua CFG, `join` gộp đường đi còn vòng lặp cần tính điểm cố định. Hiểu chính xác những bước này là nền tảng để đánh giá chất lượng cảnh báo phân tích tĩnh Java, đặc biệt với nullness, số học, taint và false positive.
