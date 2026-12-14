# Phép hợp nhất tại nhánh và lượng thông tin bị mất

## Mục tiêu học tập

Một phương thức Java có thể rẽ sang nhiều nhánh rồi quay lại cùng một điểm trong đồ thị luồng điều khiển (CFG). Tại điểm hội tụ đó, trình phân tích tĩnh cần **gộp thông tin từ các đường đi** để tiếp tục suy luận mà không phải theo dõi từng lần thực thi riêng lẻ. Thao tác này thường được gọi là **phép hợp nhất** (*join*). Join giúp phân tích mở rộng được tới chương trình lớn, nhưng trong nhiều miền trừu tượng nó cũng làm mất độ chính xác.

Trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, đây là kiến thức nền để hiểu phân tích luồng dữ liệu (*data-flow analysis*), diễn giải trừu tượng (*abstract interpretation*), phát hiện lỗi về số nguyên, null, dữ liệu không tin cậy và xử lý cảnh báo trong IDE, build hoặc CI.

Sau bài học, người học có thể:

1. Xác định điểm hợp nhất của các nhánh trên CFG và giải thích vì sao analyzer cần join.
2. Tính join của hai trạng thái trong miền **hằng số**, **khoảng số**, **nullness** và **taint** ở mức nhập môn.
3. Phân biệt tập giá trị thực sự có thể xảy ra với một trạng thái trừu tượng **bao phủ** tập đó.
4. Nêu ví dụ mất tương quan giữa các biến khi phân tích không nhạy với đường đi hoặc không theo dõi quan hệ giữa biến.
5. Phân biệt join thông thường với `φ` của SSA và `widening` tại vòng lặp.
6. Dựa trên các trạng thái trước/sau điểm hợp nhất để điều tra cảnh báo *false positive* hoặc thiếu cảnh báo.

## 1. Từ luồng điều khiển đến điểm hợp nhất

Xét một phương thức Java đơn giản:

```java
public final class JoinDemo {
    static int points(boolean premium) {
        int result;
        if (premium) {
            result = 0;
        } else {
            result = 10;
        }

        if (result == 5) {
            return -1; // Không có đầu vào nào đi tới đây.
        }
        return result;
    }
}
```

Hai đường đi cụ thể là:

| Đầu vào | Nhánh được chạy | `result` khi ra khỏi nhánh | Giá trị trả về |
| --- | --- | ---: | ---: |
| `premium == true` | Gán `result = 0` | 0 | 0 |
| `premium == false` | Gán `result = 10` | 10 | 10 |

Đoạn `if (result == 5)` có trong mã nguồn nhưng **không thể đúng** với bất cứ giá trị `premium` nào. Dù vậy, một công cụ phân tích tĩnh dùng mô hình xấp xỉ đơn giản có thể không đủ thông tin để chứng minh nhánh này bất khả thi.

CFG rút gọn:

```mermaid
flowchart TD
    E([Entry]) --> C{"premium?"}
    C -- "true" --> T["T: result = 0"]
    C -- "false" --> F["F: result = 10"]
    T --> J(("J: điểm hợp nhất"))
    F --> J
    J --> Q{"result == 5?"}
    Q -- "true, nhưng không khả thi" --> R1["return -1"]
    Q -- "false" --> R2["return result"]
    R1 --> X([Exit])
    R2 --> X
```

Nút `J` có **hai cạnh đi vào**. Công cụ phân tích theo hướng tiến (*forward data-flow analysis*) cần biểu diễn trạng thái tại `J` sao cho thông tin đó bao phủ các trạng thái từ cả `T` và `F`.

**Điểm quan trọng:** join là phép hợp nhất **thông tin phân tích**, không phải lệnh Java thực thi để gộp hai giá trị. Mỗi lần chạy thật chỉ đi qua **một** nhánh; không có lần chạy nào lấy trung bình `0` và `10`.

## 2. Tập kết quả cụ thể và biểu diễn trừu tượng

Với ví dụ trên, nếu chỉ xét biến `result` tại `J`, tập giá trị cụ thể là:

```text
C = {0, 10}
```

Một phân tích chính xác có thể lưu tập này. Tuy nhiên, tập giá trị của một biến `int` có thể rất lớn; với nhiều biến, nhánh và vòng lặp, việc giữ mọi trạng thái cụ thể thường không khả thi. Analyzer dùng **miền trừu tượng** (*abstract domain*) để mô tả nhiều giá trị cùng lúc.

Ví dụ ba biểu diễn:

| Miền biểu diễn | Trạng thái nhánh `T` | Trạng thái nhánh `F` | Kết quả tại `J` | Thông tin bị mất |
| --- | --- | --- | --- | --- |
| Tập giá trị chính xác | `{0}` | `{10}` | `{0, 10}` | Không mất khả năng của riêng biến `result` |
| Miền khoảng (*interval*) | `[0, 0]` | `[10, 10]` | `[0, 10]` | Không còn biết các giá trị 1 đến 9 là bất khả thi |
| Lan truyền hằng số (*constant propagation*) | `Const(0)` | `Const(10)` | `Unknown` | Không còn biết hai giá trị cụ thể |

Trong miền khoảng, `[0, 10]` có nghĩa là **analyzer cho phép bất kỳ số nào từ 0 đến 10**. Đây là tập bao phủ an toàn cho `{0, 10}`, nhưng chứa thêm `5`. Vì vậy ở câu lệnh `result == 5`, analyzer dùng khoảng số có thể phải giữ cả cạnh `true`, dù cạnh này không khả thi trong chương trình thực.

Không thể gọi một kết quả phân tích là *false positive* chỉ vì nó mất thông tin: phải có **quy tắc thực sự phát cảnh báo sai**. Chẳng hạn, một rule về “đường đi đáng ngờ” có thể báo nhánh `return -1` là tới được; nếu nhánh được xác minh bất khả thi, cảnh báo đó là false positive.

### 2.1. Join là phép bao phủ nhỏ nhất mà miền đang dùng biểu diễn được

Ký hiệu `a ⊔ b` là join của hai trạng thái trừu tượng `a` và `b`. Nếu `γ(a)` là tập các trạng thái cụ thể được biểu diễn bởi `a`, một join **sound** cần thỏa:

```text
γ(a ⊔ b) ⊇ γ(a) ∪ γ(b)
```

Trong miền khoảng:

```text
[0, 0] ⊔ [10, 10] = [0, 10]
```

Đây là **khoảng nhỏ nhất** chứa cả hai khoảng đầu vào, hay *convex hull* của chúng trên trục số nguyên. Không phải phép cộng:

```text
Join([0, 0], [10, 10]) = [0, 10]
Không phải: 0 + 10 = 10
Không phải: (0 + 10) / 2 = 5
```

Miền khoảng càng mở rộng, analyzer thường càng khó chứng minh một tính chất cần các giá trị rời rạc cụ thể. Dù vậy, mở rộng bao phủ vẫn hữu ích: nó cho phép giữ cả các khả năng thực tế mà không phải liệt kê từng phần tử.

### 2.2. Thứ tự trừu tượng và ý nghĩa của “thông tin”

Với miền khoảng, `[0, 0]` **chính xác hơn** `[0, 10]` vì nó biểu diễn ít giá trị hơn; `[0, 10]` chính xác hơn `[-∞, +∞]`. Có thể viết:

```text
[0, 0] ⊑ [0, 10] ⊑ ⊤
```

- `⊑` được hiểu là “ít bao phủ hơn hoặc bằng / chính xác hơn hoặc bằng” trong thứ tự trừu tượng này.
- `⊤` (*top*) biểu diễn mọi giá trị mà miền cho phép.
- `⊥` (*bottom*) thường biểu diễn trạng thái **không thể tới được** hay tập trạng thái rỗng.

Join chọn **cận trên bé nhất** (*least upper bound*) trong thứ tự trừu tượng đó. Mỗi miền có biểu diễn và quan hệ thứ tự riêng; không có công thức join duy nhất dùng nguyên xi cho mọi loại phân tích.

## 3. Phép hợp nhất trong phương trình luồng dữ liệu

Với một CFG gồm các *basic block*, một dạng phương trình forward data-flow thường gặp:

```text
IN[B]  =  ⊔ OUT[P]       với P là các predecessor của B
OUT[B] =  F_B(IN[B])
```

Trong đó:

- `IN[B]` là trạng thái phân tích tại **đầu** block `B`.
- `OUT[P]` là trạng thái tại **cuối** block trước `P`.
- `F_B` (*transfer function*) mô hình hóa tác dụng của các lệnh trong `B`.
- `⊔` hợp nhất thông tin từ các cạnh đi vào. Khi phân tích có lọc trạng thái theo điều kiện cạnh, các trạng thái cần được lọc **trước khi join** tại điểm đích.

Áp dụng cho `JoinDemo.points`:

```text
OUT[T]: result = Const(0)
OUT[F]: result = Const(10)
IN[J] = OUT[T] ⊔ OUT[F]
```

Kết quả phụ thuộc vào miền:

- Miền constant propagation: `IN[J].result = Unknown`.
- Miền khoảng: `IN[J].result = [0, 10]`.
- Miền tập giá trị rời rạc có sức biểu diễn phù hợp: `IN[J].result = {0, 10}`.

Phân tích ngược (*backward data-flow analysis*) cũng có các điểm hợp nhất, nhưng thông tin được truyền theo chiều ngược cạnh CFG. Không nên áp dụng máy móc phương trình trên cho mọi thuật toán; hướng phân tích và ý nghĩa trạng thái phải được xác định trước.

### 3.1. Join trong phân tích “có thể” và “chắc chắn”

Tên gọi join đôi khi gây nhầm lẫn vì một số thuật toán dùng **hợp tập**, một số dùng **giao tập**:

| Phân tích điển hình | Câu hỏi tại điểm hội tụ | Phép tập hợp thường thấy |
| --- | --- | --- |
| *Reaching definitions* (định nghĩa có thể đi tới) | Định nghĩa nào có thể đến từ **ít nhất một** tiền nhiệm? | **Hợp** các tập định nghĩa |
| *Available expressions* (biểu thức chắc chắn sẵn có) | Biểu thức nào có mặt theo **mọi** đường đi? | **Giao** các tập biểu thức |
| *Definitely assigned* (chắc chắn đã được gán) | Biến nào được bảo đảm đã gán ở **mọi** đường đến? | **Giao** các thuộc tính bảo đảm |
| Miền khoảng số | Khoảng nào bao phủ toàn bộ giá trị từ các nhánh? | **Bao khoảng nhỏ nhất** |

Đây không phải mâu thuẫn: join được xác định theo **thứ tự thông tin của miền tương ứng**. Với miền “chắc chắn”, thứ tự thường đảo chiều quan hệ bao hàm tập hợp. Vì thế đừng thuộc lòng “join luôn là phép hợp tập”; hãy xác định thuộc tính là “**có thể**” (*may*) hay “**chắc chắn**” (*must*).

## 4. Hợp nhất thông tin hằng số, khoảng, nullness và taint

### 4.1. Miền lan truyền hằng số

Miền giá trị của một biến có thể được mô tả đơn giản:

```text
⊥                 : không có đường đi khả thi
Const(c)          : chắc chắn có giá trị c
Unknown (⊤ / NAC): không chứng minh được một hằng số duy nhất
```

Quy tắc join cơ bản:

```text
⊥ ⊔ Const(3)         = Const(3)
Const(3) ⊔ Const(3)   = Const(3)
Const(3) ⊔ Const(7)   = Unknown
Unknown ⊔ Const(3)    = Unknown
```

Ví dụ:

```java
int port;
if (useDefault) {
    port = 8080;
} else {
    port = 8080;
}
// Tại đây, port vẫn là Const(8080).
```

**Join không nhất thiết làm mất thông tin.** Nếu hai nhánh cho cùng hằng số, analyzer vẫn giữ được hằng số. Khi một nhánh bất khả thi, join với `⊥` cũng không cần làm rộng kết quả.

### 4.2. Miền khoảng

Với `I₁ = [a, b]` và `I₂ = [c, d]` không rỗng:

```text
I₁ ⊔ I₂ = [min(a, c), max(b, d)]
```

Ví dụ:

```text
[1, 3] ⊔ [8, 9] = [1, 9]
[-4, -1] ⊔ [2, 5] = [-4, 5]
```

Trong ví dụ thứ hai, khoảng kết quả chứa cả `0` dù cả hai khoảng ban đầu **đều không chứa 0**. Nếu có phép chia `100 / x` sau điểm hội tụ, analyzer chỉ dùng miền khoảng có thể báo khả năng chia cho 0. Cần kiểm tra dữ liệu có thể đi tới điểm đó thật không trước khi kết luận.

**Riêng Java:** `int` và `long` có tràn số theo bề rộng bit. Phép tính transfer function phải mô hình hóa đúng kiểu Java, nếu không cảnh báo có thể sai ngay cả trước khi join. Một khoảng số học trên `ℤ` không tự động mô tả đúng mọi phép cộng/nhân Java.

### 4.3. Miền nullness

Một miền nullness đơn giản:

```text
NULL       : chắc chắn null
NON_NULL   : chắc chắn khác null
MAYBE_NULL : có thể null hoặc khác null
```

Khi hai nhánh có trạng thái khác nhau:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
NON_NULL ⊔ NON_NULL = NON_NULL
```

```java
String message;
if (hasMessage) {
    message = "ready"; // NON_NULL
} else {
    message = null;    // NULL
}
// Tại đây, message = MAYBE_NULL.
// message.length(); sẽ thực sự lỗi nếu hasMessage == false.
```

Ở ví dụ này, cảnh báo null dereference sau join là **có căn cứ** nếu không có kiểm tra bảo vệ tiếp theo. Mất thông tin sau join không đồng nghĩa mọi cảnh báo phát ra đều là false positive.

### 4.4. Miền taint cho phân tích bảo mật

Taint analysis theo dõi dữ liệu đến từ nguồn không đáng tin cậy (*source*) trên đường tới thao tác nhạy cảm (*sink*). Trong một mô hình may-taint đơn giản:

```text
CLEAN ⊔ TAINTED = MAY_BE_TAINTED
```

Tại điểm hợp nhất, một giá trị có thể bị đánh dấu tainted nếu **ít nhất một đường** mang dữ liệu không đáng tin cậy đến đó. Điều này hữu ích để không bỏ qua đường tấn công, nhưng có thể tạo cảnh báo thừa khi luồng đến sink trên thực tế chỉ sử dụng nhánh clean. Việc nhận diện nguồn, sanitizer và sink đúng vẫn là điều kiện cần trước khi đánh giá chất lượng kết quả.

## 5. Lượng thông tin mất không chỉ nằm ở giá trị một biến

Một analyzer có thể giữ chính xác từng biến riêng lẻ nhưng vẫn **mất mối quan hệ giữa các biến** khi hợp nhất.

### 5.1. Ví dụ nullness và cờ bảo vệ

```java
static int safeLength(boolean enabled) {
    String text;
    boolean canRead;

    if (enabled) {
        text = "ok";
        canRead = true;
    } else {
        text = null;
        canRead = false;
    }

    if (canRead) {
        return text.length();
    }
    return 0;
}
```

Xét từng nhánh:

| Nhánh | `canRead` | `text` | Kết quả thực tế |
| --- | --- | --- | --- |
| `enabled == true` | `true` | `"ok"`, không null | Gọi `length()` và trả 2 |
| `enabled == false` | `false` | `null` | Không gọi `length()`, trả 0 |

Chương trình **không dereference null** trên các đường này. Quan hệ quan trọng là:

```text
canRead == true  ⇒  text != null
```

Nhưng nếu analyzer giữ **mỗi biến độc lập**, tại điểm hợp nhất có thể chỉ còn:

```text
canRead ∈ {true, false}
text ∈ {null, non-null}
```

Nếu xem tích Descartes của hai miền độc lập, mô hình cho phép tổ hợp **`canRead = true` và `text = null`**, dù tổ hợp đó không bao giờ xuất hiện ở bất kỳ nhánh nào. Khi đến `if (canRead)`, công cụ chỉ lọc được giá trị của cờ, còn trạng thái nullness của `text` có thể vẫn là `MAYBE_NULL`. Một cảnh báo tại `text.length()` khi ấy có thể là **false positive do mất tương quan**.

Điểm khác biệt:

- **Lưu riêng các khả năng của từng biến** chưa giữ được khả năng kết hợp giữa chúng.
- **Lưu cặp trạng thái** như `{(true, NON_NULL), (false, NULL)}` bảo toàn quan hệ trong ví dụ này.
- **Phân tích nhạy với đường đi**, phân tích quan hệ hoặc suy luận ràng buộc có thể chứng minh `canRead ⇒ text != null` và loại cảnh báo.

Phân tích thật có thể khôi phục một phần thông tin qua điều kiện sau join, ví dụ bằng kỹ thuật *refinement* hoặc suy luận giá trị có nguồn gốc tương quan. Mức độ thành công phụ thuộc miền và thuật toán; không phải mọi công cụ đều xử lý được trường hợp này.

### 5.2. Ví dụ quan hệ số học

```java
static boolean hasMismatch(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 1;
        y = 2;
    } else {
        x = 3;
        y = 4;
    }
    return y - x != 1; // Luôn false.
}
```

Hai trạng thái cụ thể là `(x=1, y=2)` và `(x=3, y=4)`. Mỗi trạng thái đều thỏa `y - x = 1`. Tuy nhiên, các khoảng độc lập sau join trở thành `x ∈ [1,3]`, `y ∈ [2,4]`. Khi trừ khoảng, analyzer có thể tính:

```text
y - x ∈ [2 - 3, 4 - 1] = [-1, 3]
```

Khoảng này chứa nhiều kết quả khác 1. **Thông tin đã mất là quan hệ `y = x + 1`**, không chỉ là các giá trị rời rạc. Miền quan hệ như các hệ ràng buộc tuyến tính có thể giữ điều kiện đó, đổi lại chi phí phân tích có thể tăng.

## 6. Phân biệt join với phép φ trong SSA

Trong biểu diễn **Static Single Assignment (SSA)**, mỗi biến có một lần gán; khi hai nhánh tạo phiên bản khác nhau của biến, một **φ-function** (*phi*) thể hiện cách chọn phiên bản tương ứng với cạnh điều khiển đi vào:

```text
if (premium):
    result₁ = 0
else:
    result₂ = 10

result₃ = φ(result₁, result₂)
```

`φ` có ý nghĩa: **khi chạy**, `result₃` nhận `result₁` hoặc `result₂` tùy predecessor thực tế. Nó **không lấy trung bình** hai giá trị và cũng không tự đồng nghĩa với phép join của miền khoảng.

Khi analyzer tính giá trị trừu tượng của `result₃`, nó có thể thực hiện:

```text
Abstract(result₃) = Abstract(result₁) ⊔ Abstract(result₂)
```

Trong miền khoảng, kết quả là `[0,10]`; trong miền tập giá trị rời rạc, kết quả có thể là `{0,10}`. **SSA mô tả sự hợp nhất tên/định nghĩa; join mô tả sự hợp nhất thông tin phân tích**. Đây là hai khái niệm liên quan nhưng khác nhau.

Java source thông thường không viết `φ` trực tiếp. Compiler hoặc analyzer có thể xây dựng SSA từ AST, IR hoặc bytecode để phân tích luồng dữ liệu hiệu quả hơn.

## 7. Join ở đầu vòng lặp và sự khác biệt với widening

Điểm hội tụ không chỉ xuất hiện sau `if`. Đầu một vòng lặp thường nhận trạng thái từ:

1. Đường **đi vào lần đầu** (*preheader*).
2. Đường **quay lại** sau phần thân (*back edge*).

Ví dụ:

```java
static int countToHundred() {
    int count = 0;
    while (count < 100) {
        count++;
    }
    return count; // 100
}
```

Ở đầu vòng lặp, analyzer phải hợp nhất giá trị `count = 0` ban đầu với giá trị từ các lượt trước. Một phép phân tích theo khoảng có thể cập nhật tuần tự:

```text
Lần đầu:        count ∈ [0, 0]
Sau một lượt:   count ∈ [0, 1]
Sau hai lượt:   count ∈ [0, 2]
...
Điểm bất động hữu hạn cho ví dụ: miền trước điều kiện có thể bao phủ [0, 100]
```

Đây là quá trình **lặp phân tích để tìm điểm bất động** (*fixed point*): thông tin không còn thay đổi sau khi áp dụng các transfer function và join. Với chương trình và miền khác, dãy xấp xỉ có thể tăng rất lâu hoặc không hội tụ bằng số bước hữu hạn nếu miền có chuỗi tăng vô hạn.

**Widening** là một toán tử tăng tốc hội tụ: nó có thể cố ý nới rộng hơn mức join để kết thúc phân tích. Chẳng hạn, từ một dãy khoảng `[0,0]`, `[0,1]`, `[0,2]`, một widening khoảng đơn giản có thể chuyển cận trên thành `+∞`, sau đó cần lọc theo điều kiện hoặc dùng *narrowing* để thu hẹp khi thuật toán hỗ trợ.

| Thao tác | Mục đích chính | Có thể mất độ chính xác? |
| --- | --- | --- |
| **Join** | Gộp thông tin ở nhiều đường đi trong miền trừu tượng | Có, nếu miền không biểu diễn được hợp chính xác |
| **Widening** | Đảm bảo/tăng tốc hội tụ ở vòng lặp trong các miền thích hợp | Có; thường nới rộng mạnh hơn join |
| **Narrowing / refinement** | Thu hẹp xấp xỉ sau một bước phân tích hoặc dùng ràng buộc mới | Có thể lấy lại một phần thông tin |

Với Java `int`, khi suy luận về vòng lặp còn phải xét **giới hạn số nguyên và overflow**. Phép phân tích dùng số nguyên toán học mà quên quy tắc Java có thể cho kết luận thiếu an toàn, độc lập với chuyện có join hay widening.

## 8. Khi nào join không làm mất thông tin đáng kể?

Không phải cứ có hai cạnh vào là cảnh báo phải kém chính xác:

- **Hai nhánh cho cùng thuộc tính:** `NON_NULL ⊔ NON_NULL = NON_NULL`; kết quả không thay đổi.
- **Một nhánh không thể tới:** `⊥ ⊔ Const(7) = Const(7)`.
- **Miền đủ giàu:** một miền tập giá trị có thể giữ `{0,10}`, thay vì khoảng `[0,10]`.
- **Phân tích giữ điều kiện nhánh:** lưu trạng thái riêng theo đường hoặc bổ sung điều kiện `premium ⇒ result = 0` và `¬premium ⇒ result = 10`.
- **Analyzer tinh chỉnh sau join:** kiểm tra `result == 5` bằng suy luận ràng buộc hoặc truy ngược đường gọi có thể chứng minh nhánh không khả thi, dù trạng thái khoảng trước đó rộng.

Sự đánh đổi là **chi phí**: giữ nhiều trạng thái phân biệt làm tăng số đường, nhu cầu bộ nhớ và thời gian, nhất là ở vòng lặp, đệ quy, lời gọi ảo, phản xạ (*reflection*) và phân tích liên phương thức. Các analyzer vì vậy lựa chọn mức độ nhạy theo yêu cầu của từng rule.

## 9. Tác động thực tế lên cảnh báo phân tích tĩnh

### 9.1. Một false positive có thể xuất hiện như thế nào?

Trong `JoinDemo.points`, đường `result == 5` bất khả thi, nhưng miền khoảng tại `J` là `[0,10]`. Nếu rule chỉ dựa vào khoảng, nó không loại được nhánh `true`. Một cảnh báo liên quan đường này có thể là false positive **sau khi** xác minh rằng không có đường thực tế tới đó.

Trong `safeLength`, việc trộn riêng `canRead` và `text` có thể dẫn tới cảnh báo null dereference sai. Cả hai trường hợp cho thấy vấn đề là **mất quan hệ**, chứ không nhất thiết do vị trí cảnh báo bị ánh xạ sai.

### 9.2. Cảnh báo thật vẫn có thể xuất hiện sau join

```java
static int parseLength(boolean external, int suppliedLength) {
    int length;
    if (external) {
        length = suppliedLength;
    } else {
        length = 8;
    }
    return 100 / length;
}
```

Nếu `suppliedLength == 0` và `external == true`, phép chia thực sự ném `ArithmeticException`. Phân tích join có thể mô tả `length` là giá trị bất kỳ từ đầu vào hoặc `8`, nhưng cảnh báo chia cho 0 ở đây **không phải** do mất độ chính xác tạo ra; có đường thực thi cụ thể gây lỗi.

### 9.3. Join có gây false negative không?

Một **over-approximation sound** giữ lại tất cả trạng thái có thể xảy ra, nên riêng thao tác mở rộng do join không được phép bỏ mất đường lỗi thực. Nó thường làm tăng khả năng cảnh báo thừa, không trực tiếp làm mất lỗi.

Tuy nhiên, công cụ thực tế có thể bỏ sót lỗi do giới hạn call graph, thiếu mô hình thư viện, giả định không đúng, heuristic, dừng phân tích sớm hoặc rule chỉ phát cảnh báo khi độ tin cậy cao. Khi đó có thể có **false negative**. Phải phân biệt giới hạn của join trong một miền sound với giới hạn tổng thể của một analyzer triển khai thực tế.

## 10. Cách điều tra một cảnh báo gần điểm hợp nhất

Khi một quy tắc Java báo `Possible null dereference`, `Division by zero`, `Potential SQL injection` hoặc `Unreachable branch`, hãy lần lượt:

1. **Xác định vị trí sink và rule ID.** Xem thông điệp đang dự đoán điều gì: giá trị có thể null, chia cho 0, dữ liệu tainted hay nhánh tới được.
2. **Vẽ CFG nhỏ quanh nơi báo.** Tìm các predecessor của block chứa cảnh báo và điểm hai nhánh hội tụ.
3. **Ghi trạng thái mỗi nhánh trước join.** Ví dụ `result=0` hoặc `result=10`; `text=NON_NULL, canRead=true` hoặc `text=NULL, canRead=false`.
4. **Tìm miền và phép hợp nhất được dùng.** Rule có giữ hằng số, khoảng, thông tin nullness, taint, điều kiện đường đi hay quan hệ giữa biến không?
5. **Kiểm tra đầu vào và đường đi cụ thể.** Có thể dựng bộ đầu vào thoả **đồng thời** mọi điều kiện trên đường dẫn tới sink hay không? Cân nhắc validation ở các entry point và lời gọi liên phương thức.
6. **Xét Java semantics.** Các ràng buộc số học phải tôn trọng overflow, cast, chia nguyên và ngoại lệ. Với reference, xem alias, side effect hoặc phép gán lại nếu có.
7. **Đối chiếu bằng chứng thực thi.** Unit/integration test giúp kiểm tra một phản ví dụ cụ thể, nhưng test không quan sát thấy lỗi chưa chứng minh không có đường lỗi.
8. **Ra quyết định theo bằng chứng.** Sửa lỗi khả thi, cải thiện mô hình/annotation hoặc tái cấu trúc code để thể hiện bất biến rõ hơn; chỉ suppress sau khi giải thích được vì sao cảnh báo sai.

Trong IDE, công cụ có thể dùng phân tích nhanh và mất thông tin sớm để trả kết quả tức thì; pipeline build/CI hoặc đợt quét bảo mật chuyên sâu có thể dùng phân tích theo đường đi hoặc liên phương thức sâu hơn. Đây là **các lựa chọn cấu hình/khả năng phụ thuộc công cụ và rule**, không có bảo đảm mọi analyzer đều tự động cải thiện độ chính xác khi chạy lâu hơn.

### Ví dụ tái cấu trúc để bảo toàn điều kiện bảo vệ

Nếu một API thực sự chỉ dereference chuỗi trong nhánh đã tạo chuỗi đó, viết gần nhau giúp người review và nhiều analyzer dễ chứng minh hơn:

```java
static int safeLengthSimplified(boolean enabled) {
    if (enabled) {
        String text = "ok";
        return text.length();
    }
    return 0;
}
```

Đoạn code này giữ nguyên hành vi của ví dụ `safeLength` trong phạm vi đã nêu, đồng thời bỏ nhu cầu ghép lại quan hệ `canRead ⇒ text != null` ở sau nhánh. **Chỉ refactor khi chắc chắn hợp đồng và side effect được giữ nguyên**; không nên thay cấu trúc chỉ để che cảnh báo mà chưa xác minh tính đúng đắn.

## 11. Bài tập tự kiểm tra

**Câu 1.** Với `if (flag) x = 2; else x = 8;`, trạng thái `x` sau join là gì trong miền khoảng và trong miền hằng số?

**Đáp án:** Miền khoảng `[2,8]`; miền hằng số `Unknown` (vì hai nhánh khác hằng số). Tập giá trị thực tế của `x` là `{2,8}`.

**Câu 2.** Nếu cả hai nhánh cùng gán `x = 5`, join có làm mất hằng số không?

**Đáp án:** Không. `Const(5) ⊔ Const(5) = Const(5)`.

**Câu 3.** Vì sao miền khoảng `[-4,-1] ⊔ [2,5]` có thể dẫn tới cảnh báo chia cho 0 dù mỗi khoảng ban đầu đều không chứa 0?

**Đáp án:** Join cho `[-4,5]`, bao gồm số 0 vốn không xuất hiện ở bất kỳ nhánh nào. Nếu không giữ được tập rời rạc hoặc điều kiện đường đi, analyzer có thể không loại được trường hợp mẫu số 0.

**Câu 4.** Trong `safeLength`, cảnh báo tại `text.length()` có thể là false positive vì sao?

**Đáp án:** Trạng thái hợp lệ chỉ gồm `(canRead=true, text=NON_NULL)` và `(canRead=false, text=NULL)`. Sau join độc lập, analyzer có thể hình dung tổ hợp không khả thi `(true, NULL)`.

**Câu 5.** Có thể viết “join luôn bằng phép hợp hai tập dữ liệu” không?

**Đáp án:** Không. Với *reaching definitions* kiểu may thường dùng hợp; với thuộc tính *must* có thể dùng giao; miền khoảng dùng khoảng bao nhỏ nhất. Định nghĩa chung là cận trên bé nhất theo thứ tự trừu tượng tương ứng.

**Câu 6.** `φ(x₁,x₂)` trong SSA có tự tính thành khoảng `[min(x₁,x₂), max(x₁,x₂)]` lúc runtime không?

**Đáp án:** Không. `φ` chọn giá trị gắn với predecessor thực tế; miền khoảng của analyzer *có thể* dùng join để xấp xỉ giá trị trừu tượng của kết quả `φ`.

**Câu 7.** Đầu vòng lặp có hai cạnh vào; điều gì khác biệt giữa join và widening?

**Đáp án:** Join hợp nhất các trạng thái trong miền hiện tại; widening chủ động nới rộng kết quả nhằm giúp quá trình lặp phân tích hội tụ. Widening thường làm mất thêm độ chính xác và có thể được theo sau bằng narrowing.

## Ghi nhớ

- **Join xảy ra tại điểm hội tụ luồng điều khiển**, giúp analyzer mang thông tin từ tất cả predecessor sang block tiếp theo.
- **Độ chính xác phụ thuộc miền trừu tượng:** `{0,10}` có thể bị biểu diễn bằng `[0,10]` hoặc `Unknown`, khiến công cụ không loại được giá trị không khả thi.
- **Mất tương quan giữa các biến** có thể gây false positive dù từng biến riêng lẻ được phân tích hợp lý.
- **Join không đồng nhất với SSA φ hoặc widening**; cả ba phục vụ các mục đích khác nhau.
- **Phân tích sound phải bao phủ mọi hành vi thực**; cảnh báo cần được đối chiếu với ràng buộc đường đi, ngữ nghĩa Java, công cụ và đầu vào cụ thể trước khi sửa hoặc suppress.
