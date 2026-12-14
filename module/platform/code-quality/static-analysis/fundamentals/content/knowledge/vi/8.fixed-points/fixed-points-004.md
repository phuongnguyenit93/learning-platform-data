# Tính đơn điệu và điều kiện hội tụ trong miền phù hợp

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta dùng phân tích tĩnh mã nguồn và bytecode Java để tìm lỗi, nguy cơ bảo mật, vi phạm quy tắc và những đường thực thi cần kiểm tra. Nhiều phép phân tích phải lan truyền thông tin trên **đồ thị luồng điều khiển** (*control-flow graph*, CFG). Khi CFG chứa vòng lặp, thông tin ở đầu vòng lặp lại phụ thuộc vào kết quả của những lượt lặp trước. Vì thế, công cụ thường phải giải **hệ phương trình luồng dữ liệu** bằng cách cập nhật trạng thái nhiều lần.

Để quá trình này cho kết quả có ý nghĩa và dừng trong thời gian hữu hạn, hai ý tưởng nền tảng là:

- **Tính đơn điệu (*monotonicity*)** của các hàm truyền, hàm hợp và toán tử toàn cục: bổ sung thông tin đầu vào theo thứ tự trừu tượng không làm đầu ra đi ngược thứ tự đó.
- **Điều kiện hội tụ (*convergence*)** của chuỗi trạng thái: miền trừu tượng, cách khởi tạo, lịch cập nhật và kỹ thuật tăng tốc phải bảo đảm thuật toán đi tới một trạng thái ổn định, gọi là **điểm cố định (*fixed point*)** hoặc một **hậu điểm cố định (*post-fixpoint*)** phù hợp.

Bài học thuộc chương **Điểm cố định** sẽ giải thích cặn kẽ mối liên hệ giữa miền trừu tượng, lattice, hàm truyền, thuật toán worklist, chuỗi tăng, **finite height**, **ascending chain condition**, **widening** và kết quả phân tích Java.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa điểm cố định, tiền/hậu điểm cố định và phân biệt điểm cố định của **phân tích** với việc **chương trình kết thúc**.
2. Mô tả miền trừu tượng có thứ tự, `⊥`, `⊤`, phép `join` và điều kiện để một chuỗi cập nhật là tăng đơn điệu.
3. Kiểm tra một hàm truyền có **đơn điệu** theo thứ tự trừu tượng đã chọn hay không.
4. Giải thích vì sao hàm đơn điệu trên miền có chiều cao hữu hạn cho phép giải hệ luồng dữ liệu bằng phép lặp đến khi ổn định.
5. Nhận diện trường hợp **miền vô hạn** khiến lặp thông thường không dừng và biết khi nào cần **widening**, giới hạn giá trị hoặc một miền khác.
6. Tính bằng tay vài bước phân tích vòng lặp Java và đọc kết quả công cụ trong IDE, build, CI mà không nhầm `UNKNOWN`, `UNREACHABLE` hoặc trạng thái phân tích chưa hoàn tất.

## 2. Điểm cố định là gì?

Giả sử `F` là toán tử cập nhật thông tin của một phép phân tích, `X` là trạng thái chứa thông tin ở các điểm chương trình. **Điểm cố định** là một trạng thái `X*` thỏa:

```text
F(X*) = X*
```

Nói đơn giản, áp dụng các quy tắc phân tích thêm một lượt **không làm thay đổi kết quả**.

Ví dụ trong một miền tập hợp, toán tử:

```text
F(S) = {a} ∪ S
```

cho:

```text
S0 = {}
S1 = {a}
S2 = {a}
```

Vậy `{a}` là điểm cố định. Nếu chọn `S0 = {a,b}`, nó cũng là điểm cố định của toán tử trên, nhưng chứa khả năng `b` không được chứng minh từ đầu vào ban đầu. Đó là lý do nhiều bài toán phân tích tìm **điểm cố định nhỏ nhất** (*least fixed point*) theo một thứ tự đã chọn, thay vì tùy tiện chọn bất kỳ điểm cố định nào.

### 2.1. Tiền điểm cố định và hậu điểm cố định

Với thứ tự trừu tượng `⊑` được hiểu là “mô tả không nhiều khả năng hơn”, ta dùng các thuật ngữ:

| Tên | Điều kiện | Trực giác |
| --- | --- | --- |
| **Điểm cố định** | `F(X) = X` | Cập nhật không đổi |
| **Tiền điểm cố định (pre-fixpoint)** | `F(X) ⊑ X` | Trạng thái `X` đã đủ rộng để bao các kết quả mà `F` tạo ra |
| **Hậu điểm cố định (post-fixpoint)** | `X ⊑ F(X)` | Áp dụng `F` có thể còn thêm khả năng |

**Lưu ý về tên gọi:** Một số tài liệu dùng thuật ngữ *post-fixpoint* cho `F(X) ⊑ X`, theo quy ước diễn đạt “hậu” khác nhau. Trong bài này, để không phụ thuộc cách gọi, ta **luôn nêu bất đẳng thức**. Đặc biệt, với bài toán phân tích xuôi dùng xấp xỉ trên, kết quả an toàn thường cần một trạng thái ổn định `X` sao cho **`F(X) ⊑ X`**; đây là điều kiện không mất các khả năng mà phép cập nhật có thể tạo ra.

## 3. Miền trừu tượng và thứ tự thông tin

### 3.1. Lattice là nền tảng của phép hợp

Phân tích tĩnh không lưu mọi trạng thái cụ thể. Nó gộp chúng vào các **trạng thái trừu tượng**, ví dụ:

- `NULL`, `NONNULL`, `MAYBE_NULL` cho khả năng null;
- `NEG`, `ZERO`, `POS` và các tập dấu cho giá trị nguyên;
- `CONST(5)` hoặc `UNKNOWN` cho lan truyền hằng;
- `{d1, d2}` cho tập định nghĩa biến có thể tới một điểm (*reaching definitions*);
- `[min, max]` cho khoảng giá trị.

Một **miền có thứ tự** `(L, ⊑)` cho phép nói trạng thái nào mô tả ít hoặc nhiều khả năng hơn. Khi mọi cặp trạng thái có **cận trên nhỏ nhất** (*least upper bound*, hay `join`, ký hiệu `⊔`) và **cận dưới lớn nhất** (*meet*, ký hiệu `⊓`), miền là một **lattice**.

Trong phân tích *may* (tìm những gì **có thể** xảy ra), một cách định nghĩa tự nhiên là dùng phép hợp tập:

```text
L = P({a, b, c})
A ⊑ B   ⇔   A ⊆ B
A ⊔ B   =   A ∪ B
⊥       =   {}
⊤       =   {a, b, c}
```

Một `join` tốt phải giữ đủ thông tin của tất cả đường đi. Nếu đường thứ nhất có `{a}`, đường thứ hai có `{b}`, kết quả là `{a,b}`; chỉ giữ `{a}` sẽ bỏ mất khả năng từ đường thứ hai.

### 3.2. Thứ tự, bottom và top phụ thuộc bài toán

| Khái niệm | Ý nghĩa trong miền tập hợp may-analysis |
| --- | --- |
| `A ⊑ B` | `A` là tập con của `B` |
| `⊥` | Chưa có khả năng/tình huống nào được đưa vào |
| `⊤` | Mọi khả năng trong vũ trụ đang xét |
| `A ⊔ B` | Gộp khả năng hai đường bằng phép hợp |
| `A ⊓ B` | Giữ phần giao nếu phù hợp cho phép lọc |

Nhưng **không phải mọi phép phân tích đều dùng đúng thứ tự và phép hợp trên**. Ví dụ, một phân tích *must* về các thuộc tính đúng trên **mọi đường** thường hợp thông tin ở điểm nối bằng **giao tập**, và có thể khởi tạo theo một chiều khác. Khi kiểm tra tính đơn điệu, phải cố định **miền, thứ tự và phương trình** của phép phân tích trước.

### 3.3. Chiều cao hữu hạn và chuỗi tăng

Một **chuỗi tăng** theo `⊑` là:

```text
X0 ⊑ X1 ⊑ X2 ⊑ ...
```

Đối với miền `P({a,b,c})`, chuỗi có thể là:

```text
{} ⊂ {a} ⊂ {a,b} ⊂ {a,b,c}
```

Không thể thêm phần tử mãi: miền chỉ có một số hữu hạn bước tăng **nghiêm ngặt**. Miền có **chiều cao hữu hạn (*finite height*)** khi độ dài của mọi chuỗi tăng nghiêm ngặt được chặn bởi một số hữu hạn chung.

Một khái niệm rộng hơn là **điều kiện chuỗi tăng (*ascending chain condition*, ACC)**: không tồn tại chuỗi tăng nghiêm ngặt vô hạn. ACC đủ để mỗi chuỗi tăng cụ thể phải ổn định, dù không nhất thiết có cùng một chặn hữu hạn chung trên độ dài của mọi chuỗi.

Đây là điều kiện liên quan trực tiếp đến việc vòng lặp giải phương trình phân tích có thể dừng.

## 4. Tính đơn điệu của hàm truyền

Một hàm `f: L → L` được gọi là **đơn điệu (monotone)** nếu:

```text
Với mọi X, Y ∈ L:
    X ⊑ Y  ⇒  f(X) ⊑ f(Y)
```

Tức là khi đầu vào đã bao gồm **nhiều khả năng hơn**, đầu ra không được loại mất những khả năng mà đầu vào hẹp hơn có thể tạo ra.

### 4.1. Ví dụ đúng: GEN/KILL trong reaching definitions

Trong phân tích **các định nghĩa có thể tới được**, một block có thể tạo một số định nghĩa mới (`GEN`) và ghi đè những định nghĩa cũ (`KILL`). Hàm truyền:

```text
f(S) = GEN ∪ (S \ KILL)
```

Với `GEN` và `KILL` cố định cho block đang xét, hàm này **đơn điệu**:

- Nếu `S1 ⊆ S2` thì `S1 \ KILL ⊆ S2 \ KILL`.
- Hợp cùng một `GEN` ở hai vế vẫn giữ quan hệ bao hàm.
- Vì vậy `f(S1) ⊆ f(S2)`.

Ví dụ:

```text
GEN  = {d3}
KILL = {d1, d2}
S1   = {d1}
S2   = {d1, d4}     (S1 ⊆ S2)

f(S1) = {d3}
f(S2) = {d3, d4}   (f(S1) ⊆ f(S2))
```

Đây là phép kiểm tra **tính đơn điệu theo thứ tự tập hợp**, không phải kiểm tra tên phương thức hay tính “tăng đều” của giá trị số trong Java.

### 4.2. Ví dụ sai: toán tử phủ định tập

Trên miền `P({a})`, xét:

```text
g(S) = {a} \ S
```

Vì `{} ⊆ {a}` nhưng `g({}) = {a}` **không phải** tập con của `g({a}) = {}`, nên `g` **không đơn điệu**.

Lặp từ `{}` cho:

```text
{} → {a} → {} → {a} → ...
```

Thuật toán không hội tụ. Đây là ví dụ toán học của toán tử không đơn điệu; **không phải mô hình chuyển trạng thái hợp lệ để áp dụng tùy tiện cho lệnh Java**. Nó minh họa vì sao chỉ có miền hữu hạn vẫn chưa đủ nếu cách cập nhật có thể dao động.

### 4.3. Phân biệt “hàm đơn điệu” với “hàm tăng giá trị”

```java
int x = 10;
x = x - 3;
```

Giá trị cụ thể của `x` **giảm**, nhưng phép truyền trừ hằng vẫn có thể **đơn điệu trong miền tập khả năng**:

```text
f(S) = { JavaIntSubtract(v, 3) | v ∈ S }
```

Nếu `A ⊆ B`, chắc chắn `f(A) ⊆ f(B)`. Tính đơn điệu của **phép phân tích** không có nghĩa mọi biến của **chương trình** phải tăng.

## 5. Tính đơn điệu của toàn bộ hệ phương trình

Trong phân tích tiến (*forward data-flow analysis*), với mỗi basic block `B`:

```text
IN[B]  = JOIN(OUT[P] của các tiền nhiệm P của B)
OUT[B] = TRANSFER_B(IN[B])
```

Ở entry còn có thông tin khởi tạo/tiền điều kiện; trong phân tích có điều kiện nhánh, trạng thái đi qua mỗi cạnh có thể được **lọc** trước khi vào `JOIN`.

Ta có thể gom mọi trạng thái `IN[B]`, `OUT[B]` của một CFG hữu hạn thành một vector `X`. Hệ phương trình tương ứng với một toán tử toàn cục `F(X)`. Khi:

1. Mỗi `TRANSFER_B` đơn điệu theo miền đã chọn.
2. Phép `JOIN` tương thích với thứ tự và đơn điệu theo từng đối số.
3. Phép lọc điều kiện và các phép nối trạng thái khác cũng đơn điệu.

thì toán tử toàn cục `F` là **đơn điệu** trong thứ tự tích trên các trạng thái ở các block.

**Đơn điệu là tính chất của toàn bộ phương trình**, không chỉ của một phép cộng hoặc một rule. Nếu bộ phận xử lý alias, thư viện hoặc branch refinement sử dụng một hàm không bảo toàn thứ tự, kết quả toàn cục có thể mất tính đơn điệu.

## 6. Tại sao đơn điệu cộng miền hữu hạn dẫn tới hội tụ?

Giả sử `F: L → L` đơn điệu, `L` có phần tử nhỏ nhất `⊥`. Xét phép lặp kiểu Kleene từ bottom:

```text
X0 = ⊥
X1 = F(X0)
X2 = F(X1)
...
```

Vì `⊥ ⊑ F(⊥)`, ta có `X0 ⊑ X1`. Từ tính đơn điệu:

```text
X0 ⊑ X1  ⇒  F(X0) ⊑ F(X1)  ⇒  X1 ⊑ X2
```

Lặp lại lập luận đó, ta được:

```text
X0 ⊑ X1 ⊑ X2 ⊑ ...
```

Nếu **miền có chiều cao hữu hạn** (hoặc đáp ứng ACC cho chuỗi đang xét), chuỗi không thể tăng nghiêm ngặt vô hạn. Tại một bước `k`:

```text
Xk = X(k+1) = F(Xk)
```

Như vậy, `Xk` là **điểm cố định**. Vì bắt đầu từ `⊥` và `F` đơn điệu, điểm cố định thu được không vượt quá bất kỳ điểm cố định nào khác; đó là **điểm cố định nhỏ nhất** theo `⊑`.

### 6.1. Chỉ “miền hữu hạn” là đủ không?

Nếu các phép cập nhật **không** có tính đơn điệu hoặc thuật toán tùy ý thay kết quả bằng trạng thái nhỏ hơn, vẫn có thể dao động trên một miền hữu hạn. Ví dụ toán tử phủ định tập ở mục 4 lặp mãi giữa hai trạng thái.

Nếu các trạng thái tăng đơn điệu nhưng miền có thể có **chuỗi tăng vô hạn**, ta vẫn có thể không dừng sau hữu hạn bước. Vì vậy, phải xem xét **cả điều kiện về hàm lẫn miền**, cùng cách thiết kế thuật toán.

### 6.2. Lý thuyết tổng quát: Tarski và Kleene

- **Định lý Knaster–Tarski:** Một hàm đơn điệu trên một **complete lattice** có tập các điểm cố định tạo thành một complete lattice; vì thế tồn tại điểm cố định nhỏ nhất và lớn nhất. Định lý này **không tự bảo đảm** máy tính tìm được điểm cố định sau một số bước hữu hạn.
- **Phép lặp Kleene:** Trên một miền có điều kiện phù hợp, như hàm liên tục theo chuỗi tăng (*Scott-continuous*) hoặc miền có chiều cao hữu hạn, lặp từ `⊥` có thể xây dựng điểm cố định nhỏ nhất qua các xấp xỉ tăng. Ở miền vô hạn, **chỉ tính đơn điệu** không bảo đảm chuỗi `X0, X1, ...` đạt điểm cố định sau hữu hạn bước.

Trong thực hành xây dựng trình phân tích Java, điều quan trọng hơn là nhận biết **miền nào bảo đảm dừng** và **khi nào cần widening hoặc giới hạn tính toán**.

## 7. Ví dụ Java: suy luận qua vòng lặp bằng tập giá trị

Xét:

```java
static int finishAtThree() {
    int n = 0;

    while (n < 3) {
        n++;
    }

    return 12 / n;
}
```

Mục tiêu: biết `n` có thể bằng 0 tại phép chia hay không. Với đoạn mã này, chương trình luôn thoát vòng lặp tại `n = 3`; phép chia số nguyên trả `4`.

### 7.1. CFG rút gọn

```mermaid
flowchart TD
    E["E: n = 0"] --> H{"H: n < 3?"}
    H -->|true| B["B: n++"]
    B -->|quay lại| H
    H -->|false| X["X: return 12 / n"]
```

Khối `H` nhận dữ liệu cả từ `E` và từ cạnh quay lại `B → H`. Nếu chỉ phân tích một lượt, ta mới thấy `n = 0` ban đầu; chưa xét các giá trị sau khi lặp.

### 7.2. Phân tích tập giá trị hữu hạn

Sử dụng miền **tập giá trị nguyên nhỏ** cho đúng ví dụ này, cùng phép lọc điều kiện `n < 3`. Tại header:

| Lượt cập nhật | Giá trị đến từ `E` | Giá trị đi từ `B` về `H` | Tập ở header sau join |
| --- | --- | --- | --- |
| Ban đầu | `{0}` | Chưa có, `{}` | `{0}` |
| Lần 1 | `{0}` | `{1}` | `{0, 1}` |
| Lần 2 | `{0}` | `{1, 2}` | `{0, 1, 2}` |
| Lần 3 | `{0}` | `{1, 2, 3}` | `{0, 1, 2, 3}` |
| Lần tiếp | `{0}` | Vẫn `{1, 2, 3}` | Không đổi: **điểm cố định** |

Chi tiết phép lọc: trên cạnh `H → B`, chỉ những `n < 3` được tăng, tức `{0,1,2}`. Phép `n++` cho `{1,2,3}`; giá trị `3` **không** đi vào thân thêm lần nữa vì điều kiện đã sai. Trên cạnh `H → X`, lọc `n >= 3` từ tập header `{0,1,2,3}` được `{3}`; nên phép chia dùng mẫu số **3**, không phải 0.

Ở đây ta chọn một miền và hàm lọc đủ chính xác để biểu diễn các trạng thái xảy ra. Một analyzer đơn giản không lọc theo điều kiện, hoặc giới hạn kích thước tập thấp, có thể giữ kết quả rộng hơn và phát cảnh báo chia cho 0 dù chương trình thực không có đường đó.

### 7.3. Miền dấu cho kết luận yếu hơn nhưng vẫn hữu ích

Nếu chỉ giữ dấu `NEG/ZERO/POS`, tại header có thể hợp `ZERO` từ khởi tạo với `POS` từ thân thành `NONNEG`. Trên cạnh `n >= 3`, một phép lọc được thiết kế đúng có thể thu về `POS`, từ đó cũng chứng minh mẫu số khác 0.

Tuy nhiên, chỉ miền dấu không đủ suy ra **chính xác n = 3**, cũng không chắc lọc được điều kiện `n >= 3` nếu rule chỉ hỗ trợ so sánh với 0. Do đó, **khả năng hội tụ** và **độ chính xác của kết luận** là hai thuộc tính khác nhau.

## 8. Thuật toán worklist và điều kiện dừng thực tế

Không nhất thiết phải quét lại toàn bộ CFG sau mỗi thay đổi. Một thuật toán **worklist** chỉ đánh dấu xử lý lại những block bị ảnh hưởng:

```text
Cho CFG hữu hạn, miền L, join và các transfer đơn điệu.
Khởi tạo IN/OUT của các block chưa tới được là BOTTOM.
Gán thông tin ban đầu ở entry theo tham số/tiền điều kiện.
Đưa entry và những block cần xử lý vào worklist.

while worklist chưa rỗng:
    B = lấy một block
    new_in = JOIN(thông tin trên các cạnh tiền nhiệm của B,
                  cộng trạng thái khởi tạo nếu B là entry)
    new_out = TRANSFER_B(new_in)

    if new_in hoặc new_out làm thay đổi trạng thái của B:
        cập nhật IN[B], OUT[B]
        đưa các block kế tiếp chịu ảnh hưởng vào worklist

Kết thúc khi worklist rỗng và tất cả phương trình đã ổn định.
```

Đây là **mã giả**, không phải cài đặt của một công cụ cụ thể. Một solver thực tế cần quy tắc xử lý trạng thái entry, phép lọc theo cạnh, việc lưu trạng thái và thứ tự xử lý rõ ràng.

Để bảo đảm dừng và cho kết quả mong muốn khi dùng lịch cập nhật bất đồng bộ, cần:

1. **CFG/bộ biến trạng thái được xét là hữu hạn** hoặc đã được trừu tượng hóa thành hữu hạn vị trí phân tích.
2. **Miền phù hợp:** có ACC/chiều cao hữu hạn hoặc áp dụng chính sách tăng tốc có bảo đảm.
3. **Phép cập nhật đơn điệu** theo thứ tự đã chọn; solver không âm thầm vứt thông tin cần giữ.
4. **Lịch xử lý công bằng (*fair*):** mọi block bị ảnh hưởng đều được xem xét lại, không bị bỏ qua vĩnh viễn.
5. **Tiêu chí dừng chính xác:** không còn thay đổi trạng thái; trạng thái `UNKNOWN` không được nhầm với “đã xử lý xong mọi thứ”.

Với các điều kiện này, thuật toán worklist có thể đạt điểm cố định của hệ phương trình mà không cần duyệt từng đường thực thi cụ thể của chương trình.

### 8.1. Thứ tự cập nhật ảnh hưởng hiệu năng, không nên ảnh hưởng tính đúng

Cùng một bài toán may-analysis với các phép truyền đơn điệu và solver hợp lệ, xử lý các block theo thứ tự khác nhau có thể làm số lần lặp tăng hoặc giảm. Trên CFG có vòng lặp, một thứ tự gần với hướng luồng điều khiển hoặc theo thành phần liên thông mạnh (*strongly connected component*, SCC) thường giúp tránh cập nhật thừa.

Tuy nhiên, **đổi thứ tự xử lý không được làm mất cạnh hay bỏ qua trạng thái mới**. Nếu pipeline giới hạn số lượt chạy rồi công bố “đã phân tích sạch”, việc kết thúc do **hết ngân sách** phải được phân biệt với **hội tụ**.

## 9. Miền vô hạn: đơn điệu vẫn có thể lặp mãi

Xét miền **khoảng số nguyên toán học** có dạng `[l, u]`, trong đó `l` và `u` có thể là `-∞`, `+∞`. Trên phép phân tích khoảng:

```text
X0 = [0, 0]
X1 = [0, 1]
X2 = [0, 2]
X3 = [0, 3]
...
```

Theo thứ tự bao hàm tập giá trị, chuỗi này tăng mãi. Không có một số hữu hạn bước đảm bảo nó ổn định **nếu không có thêm giới hạn hay tăng tốc**.

Một đoạn Java minh họa:

```java
static int countToMillion() {
    int i = 0;
    while (i < 1_000_000) {
        i++;
    }
    return i;
}
```

Chương trình thực chỉ chạy hữu hạn lượt và không tràn `int`. Nhưng một phép phân tích khoảng **không dùng đầy đủ điều kiện nhánh**, hoặc dùng cách cập nhật đơn giản theo từng lượt, có thể phải tăng cận trên từ 0 đến 1.000.000 trước khi ổn định. Nếu thay thành ngưỡng rất lớn, chi phí phân tích có thể trở nên không thực tế.

**Chú ý Java:** `int` chỉ chứa số 32 bit nên tập trạng thái cụ thể vẫn hữu hạn. Điều đó không làm một thuật toán thăm từng giá trị trở nên nhanh: số bước có thể cực lớn. Còn miền khoảng có đầu mút vô hạn trừu tượng hóa nhiều giá trị và có thể chứa chuỗi tăng vô hạn theo định nghĩa toán học.

## 10. Widening: đánh đổi độ chính xác để bảo đảm hội tụ

**Widening** (`▽`) là phép kết hợp trạng thái cũ và trạng thái mới theo cách tăng nhanh đến một xấp xỉ đủ rộng. Nó được dùng khi chỉ `join` không có bảo đảm dừng hiệu quả.

Với miền khoảng nguyên toán học, một dạng widening cơ bản:

```text
[l1, u1] ▽ [l2, u2] = [l, u]

l = l1    nếu l2 >= l1; ngược lại l = -∞
u = u1    nếu u2 <= u1; ngược lại u = +∞
```

Áp dụng cho:

```text
[0, 0] ▽ [0, 1] = [0, +∞]
```

thay vì tiếp tục:

```text
[0, 0] → [0, 1] → [0, 2] → ...
```

Thao tác này **bao phủ** cả các giá trị cũ và mới, nhưng mở rộng tới những giá trị không nhất thiết xảy ra. Đây là **xấp xỉ trên**. Trong phép phân tích Java thực, cần xử lý đúng miền số nguyên 32/64 bit; phép tính có tràn không được mô hình hóa như số nguyên toán học nếu điều đó làm mất dấu hoặc đường lỗi có thật.

### 10.1. Widening cần đáp ứng điều kiện gì?

Một widening thích hợp cho phép phân tích may theo thứ tự `⊑` thường cần:

- Bao phủ các đầu vào: `x ⊑ x ▽ y` và `y ⊑ x ▽ y`.
- Với những chuỗi cập nhật phù hợp, phép lặp có widening tại những vị trí đã chọn phải **ổn định sau hữu hạn bước**.
- Không loại bỏ trạng thái cụ thể có thể xảy ra; mở rộng quá nhiều được chấp nhận ở mức độ chính xác, nhưng không được làm phép phân tích mất tính an toàn.

**Widening không nhất thiết là một toán tử đơn điệu theo từng đối số.** Vì vậy, khi áp dụng widening, không được lấy nguyên lập luận hội tụ của phép lặp Kleene đơn điệu trên lattice hữu hạn rồi cho rằng nó áp dụng y hệt. Bảo đảm hội tụ đến từ **tính chất của widening, vị trí áp dụng và chiến lược lặp**.

### 10.2. Chọn vị trí widening

Thông thường, công cụ áp dụng widening tại **header vòng lặp** hoặc những điểm cắt chu trình trong CFG, thay vì ở mọi block. Làm như vậy giúp:

- Ngăn các chuỗi giá trị quay lại tăng vô hạn.
- Giữ kết quả tại những block không tạo chu trình tương đối chính xác.
- Giảm lượng thông tin mất do mở rộng quá mức.

Nếu đặt widening quá sớm, kết quả có thể nhanh chóng thành `[-∞, +∞]`, gây nhiều false positive. Nếu đặt quá ít hoặc sai vị trí, có thể không đạt mục tiêu thời gian.

### 10.3. Narrowing sau widening

Sau khi tìm được một xấp xỉ rộng đủ ổn định, một số analyzer dùng **narrowing** để thu hẹp kết quả dựa trên các điều kiện thực sự của chương trình. Ví dụ, phép lọc `i < 1_000_000` có thể giúp giảm cận tại thân vòng lặp sau khi widening lên `[0, +∞]`.

Narrowing cũng cần quy tắc dừng và bảo toàn tính bao phủ; không được co miền xuống dưới tập hành vi có thể xảy ra. Không có bảo đảm mọi thuật toán narrowing sẽ thu được khoảng chính xác nhất, cũng không phải công cụ nào cũng hỗ trợ.

## 11. Phân biệt ba loại “dừng”

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Chương trình kết thúc** | Mã Java có chạy xong đối với đầu vào/trạng thái đang xét không? | `while (i < 3) i++` dừng nếu `i` bắt đầu hợp lệ |
| **Solver hội tụ** | Thuật toán phân tích đã đạt trạng thái cố định hay hậu quả ổn định đủ an toàn chưa? | Worklist không còn block bị ảnh hưởng |
| **Job/phân tích bị ngắt** | Công cụ có dừng do hết thời gian, bộ nhớ, lỗi parser hoặc bị skip không? | CI job hết timeout, chưa xuất được báo cáo hoàn tất |

Đặc biệt, chương trình có thể **không kết thúc** nhưng solver vẫn hội tụ:

```java
static void loopForever() {
    while (true) {
        // Thân rỗng.
    }
}
```

CFG có chu trình nhưng một phân tích dấu hoặc reaching definitions trên miền hữu hạn có thể đạt điểm cố định nhanh. Điều đó **không chứng minh chương trình sẽ thoát**; bài toán termination của mã cần suy luận riêng.

Ngược lại, một chương trình luôn kết thúc cũng **không bảo đảm** một solver được thiết kế tệ hoặc chọn miền vô hạn không widening sẽ dừng nhanh.

## 12. Tính an toàn của kết luận và sự hội tụ

Một analyzer có thể **hội tụ** nhưng vẫn không **chính xác** hoặc không **an toàn** nếu hàm truyền không mô hình đúng ngữ nghĩa Java.

### 12.1. Hội tụ không đồng nghĩa chứng minh không có lỗi

Ví dụ:

```java
static int ratio(int numerator, int divisor) {
    return numerator / divisor;
}
```

Một phép phân tích dấu đơn điệu trên miền hữu hạn có thể hội tụ ngay với `divisor = {NEG, ZERO, POS}`. Đó là kết quả **ổn định**, nhưng **vẫn chứa 0**, vì thế không được kết luận phép chia an toàn.

Nếu code có guard:

```java
static int guardedRatio(int numerator, int divisor) {
    if (divisor == 0) {
        return 0;
    }
    return numerator / divisor;
}
```

Phân tích có phép lọc nhánh có thể cho `divisor = NONZERO` tại phép chia và loại nguy cơ chia nguyên cho 0. Hai phép phân tích cùng hội tụ, nhưng khác nhau về **độ chính xác của miền và mô hình điều kiện**.

### 12.2. Ngữ nghĩa Java ảnh hưởng hàm truyền

Với Java `int`:

```java
int x = Integer.MAX_VALUE;
int y = x + 1; // y = Integer.MIN_VALUE
```

Một hàm truyền số học theo số nguyên toán học vô hạn có thể suy sai dấu của `y`. Nếu một rule dựa vào dấu đó để loại đường chia cho 0, kết quả có thể là **false negative**. Để an toàn, analyzer phải mô hình đúng phép toán 32 bit hoặc trừu tượng hóa đủ rộng khi không biết.

Các nguồn phức tạp khác gồm **ngoại lệ, alias/heap, đa luồng, reflection, lời gọi qua interface, native code, phụ thuộc thiếu và cấu hình runtime**. Dù phương trình và solver có tính đơn điệu, kết luận vẫn chỉ đúng trong phạm vi và giả định mà công cụ đã mô hình.

### 12.3. Thuật toán đạt trạng thái ổn định có thể sinh false positive

Với widening, thông tin như `i ∈ [0, 1_000_000]` có thể bị nới thành `i ∈ [0, +∞]`. Một cảnh báo “có thể vượt mảng” có thể dựa vào phần giá trị được thêm do trừu tượng hóa, chứ không xảy ra theo mọi đầu vào thực tế. Đây là **false positive do thiếu độ chính xác**, không có nghĩa solver chạy lỗi.

## 13. Từ AST/bytecode Java đến kết quả trong IDE, build và CI

Trong thực tế, cùng một bộ quy tắc có thể được triển khai trên những biểu diễn và miền phân tích khác nhau:

| Thành phần | Vai trò khi giải điểm cố định |
| --- | --- |
| **AST/source** | Cung cấp cấu trúc cú pháp, lệnh gán, điều kiện và vị trí cảnh báo |
| **Bytecode/IR** | Đưa thao tác Java về biểu diễn trung gian, xử lý các lệnh nhảy và lời gọi |
| **CFG** | Cung cấp các block/cạnh, đặc biệt là cạnh quay lại của vòng lặp |
| **Call graph** | Nối thông tin giữa các phương thức khi phân tích liên thủ tục |
| **Abstract domain** | Quyết định thông tin gì được giữ: hằng, dấu, khoảng, nullness, taint |
| **Transfer/join/refinement** | Định nghĩa các phương trình và quy tắc lan truyền |
| **Worklist/widening/narrowing** | Quyết định cách lặp, tốc độ và tiêu chí hội tụ |
| **Rule/reporting** | Diễn giải trạng thái cuối để đưa ra finding và bằng chứng |

Một công cụ Java có thể chạy trong IDE để phản hồi nhanh, trong Maven/Gradle để gắn với build, hoặc trong CI để kiểm tra pull request. Mức chi phí và độ chính xác khác nhau giữa các rule; không nên suy từ tên công cụ rằng mọi rule đều chạy cùng một kiểu solver.

Khi công cụ có báo cáo dạng:

```text
Rule: possible-array-index-error
Method: search
Abstract state: index ∈ [0, +∞]
Widening: applied at loop header
Analysis: completed for module core
```

hãy hỏi:

1. **Cảnh báo dựa vào trạng thái nào?** Đó là tập giá trị thực sự đã suy ra hay một khoảng rộng sau widening?
2. **Tại sao trạng thái ổn định?** Miền hữu hạn, worklist hội tụ, widening hay solver dừng vì ngưỡng?
3. **Đã mô hình đúng nhánh và ngoại lệ chưa?** Guard nào có thể giới hạn chỉ số, đường `break`/`continue` nào có thể ảnh hưởng kết quả?
4. **Phạm vi đủ chưa?** Có đủ source, bytecode, module, dependency, classpath và phiên bản JDK không?
5. **Job hoàn tất thật không?** `COMPLETED` phải khác `SKIPPED`, `TIMED_OUT`, `FAILED` hoặc kết quả bị lọc.
6. **Cần kiểm chứng bằng gì?** Với lỗi chỉ số, dùng test biên và review quan hệ giữa `index` và `array.length`; với bảo mật, xem đường dữ liệu nguồn đến sink.

**0 cảnh báo sau một lần phân tích đã hội tụ** chỉ nghĩa là không có finding được báo cáo theo rule và cấu hình đã chạy, không phải bằng chứng mọi trạng thái Java đều an toàn.

## 14. Thực hành và câu hỏi tự kiểm tra

### Bài A — Kiểm tra tính đơn điệu

Với `L = P({p,q,r})`, xét:

```text
f(S) = {p} ∪ (S \ {q})
```

1. Tính `f({q})` và `f({q,r})`.
2. Hai tập đầu vào có quan hệ `⊆` không? Đầu ra có giữ quan hệ ấy không?
3. Chứng minh `f` đơn điệu cho **mọi** cặp `A ⊆ B`.

**Đáp án:** `f({q}) = {p}`, `f({q,r}) = {p,r}`. Vì `{q} ⊆ {q,r}`, đầu ra giữ `{p} ⊆ {p,r}`. Với mọi `A ⊆ B`, phép trừ cùng `{q}` bảo toàn quan hệ tập con, rồi hợp cùng `{p}` cũng bảo toàn, do đó `f` đơn điệu.

### Bài B — Tìm điểm cố định nhỏ nhất

Trên `P({a,b})`, đặt:

```text
F(S) = {a} ∪ (S ∩ {b})
```

Hãy lặp từ `⊥ = {}` đến khi ổn định. Có điểm cố định khác không?

**Đáp án:**

```text
S0 = {}
S1 = {a}
S2 = {a}
```

Điểm cố định nhỏ nhất là `{a}`. Tập `{a,b}` cũng là một điểm cố định vì `F({a,b}) = {a,b}`, nhưng nó rộng hơn theo thứ tự bao hàm.

### Bài C — Phản ví dụ về hội tụ

Xét `G(S) = {a} \ S` trên `P({a})`. Bắt đầu `S0 = {}`.

**Đáp án:** `{} → {a} → {} → ...`. Hàm không đơn điệu, nên phép lặp trực tiếp dao động. Miền chỉ có hai trạng thái **không đủ** để cứu một phép cập nhật không có điều kiện đơn điệu phù hợp.

### Bài D — Vòng lặp Java và hội tụ

```java
static int check() {
    int k = 0;
    while (k < 2) {
        k++;
    }
    return 8 / k;
}
```

**Câu hỏi:** Dùng tập giá trị hữu hạn và lọc `k < 2`, hãy tìm tập tại header và tại phép chia. Tại sao phải thăm lại header?

**Đáp án:** Trạng thái header tiến từ `{0}` sang `{0,1}`, rồi `{0,1,2}` và ổn định. Ở cạnh thoát `k >= 2`, chỉ `{2}` được giữ. Vì thế phép chia dùng mẫu số `2`, trả `4`. Thăm lại header để đưa các giá trị phát sinh từ cạnh quay lại vào phân tích; phân tích một lượt sẽ không thấy `k=1,2`.

### Bài E — Widening và độ chính xác

Giả sử phân tích khoảng đang có `X=[0,0]`, sau một lượt xuất hiện `Y=[0,1]`. Dùng widening cơ bản trong mục 10:

1. `X ▽ Y` là khoảng nào?
2. Có thể dựa vào khoảng đó để khẳng định `i < 10` không?
3. Nêu một loại bằng chứng giúp thu hẹp kết quả.

**Đáp án:** `X ▽ Y = [0,+∞]`. Khoảng này không chứng minh `i < 10`; nó chứa cả giá trị lớn hơn 10. Có thể dùng guard ở cạnh CFG, miền khoảng với ngưỡng (*widening thresholds*), narrowing có bảo đảm hoặc ràng buộc từ bài toán để thu hẹp.

### Bài F — Phân biệt ba khái niệm

Đánh giá các câu sau là **đúng hay sai**, kèm giải thích:

| Phát biểu | Đáp án | Lý do |
| --- | --- | --- |
| Solver đạt điểm cố định thì vòng lặp Java chắc chắn kết thúc | **Sai** | Trạng thái phân tích ổn định không chứng minh chương trình kết thúc |
| Hàm truyền đơn điệu nghĩa là biến số của chương trình chỉ tăng | **Sai** | Đơn điệu xét thứ tự **trạng thái trừu tượng** |
| Miền hữu hạn và hàm đơn điệu giúp lặp từ bottom hội tụ | **Đúng**, khi dùng phép lặp phù hợp | Chuỗi tăng không thể có vô hạn bước tăng nghiêm ngặt |
| Có widening thì mọi kết quả đều chính xác nhất | **Sai** | Widening chủ động mở rộng và có thể giảm độ chính xác |
| Phân tích hội tụ và báo 0 warning chứng minh mã không còn lỗi | **Sai** | Còn phụ thuộc mô hình Java, phạm vi, rule và cấu hình |

## 15. Ghi nhớ

- **Tính đơn điệu** là `X ⊑ Y ⇒ F(X) ⊑ F(Y)`, xét trong **thứ tự trừu tượng**, không phải chiều tăng giảm của biến Java.
- **Điểm cố định** thỏa `F(X)=X`. Với bài toán xấp xỉ trên, một trạng thái `X` đủ an toàn thường cần **`F(X) ⊑ X`**; phải hiểu đúng quy ước gọi tên tiền/hậu điểm cố định.
- **Đơn điệu + miền có ACC/chiều cao hữu hạn + phép lặp/lịch xử lý phù hợp** cho phép worklist dừng ở trạng thái ổn định. Trên miền vô hạn, chỉ đơn điệu **chưa đủ** cho hội tụ sau hữu hạn bước.
- **Widening** giúp dừng bằng cách mở rộng miền có kiểm soát; **narrowing** có thể cải thiện độ chính xác sau đó, với các giới hạn riêng.
- **Solver hội tụ ≠ chương trình kết thúc ≠ chương trình không có lỗi.** Cần kiểm tra tính an toàn của hàm truyền, ngữ nghĩa Java, đường điều khiển và phạm vi mã được phân tích.
- Khi xem báo cáo từ **IDE, build và CI**, phân biệt hội tụ thực sự với lỗi, timeout hoặc bước bị skip; diễn giải warning và false positive theo miền trừu tượng và giả định của rule.
