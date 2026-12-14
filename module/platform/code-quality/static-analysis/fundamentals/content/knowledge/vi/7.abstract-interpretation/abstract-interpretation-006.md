# Phần tử đỉnh, phần tử đáy và ý nghĩa tùy miền phân tích

Trong **diễn giải trừu tượng** (*abstract interpretation*), bộ phân tích tĩnh không cần chạy Java với mọi đầu vào cụ thể. Thay vào đó, nó gộp nhiều trạng thái thực thành một **giá trị trừu tượng** để suy luận về các đường đi điều khiển và luồng dữ liệu. Hai ký hiệu thường gặp là **phần tử đỉnh** (`⊤`, *top*) và **phần tử đáy** (`⊥`, *bottom*). Dễ hiểu sai chúng nếu chỉ nhớ “đỉnh = không biết” và “đáy = không tồn tại” mà không xác định **miền phân tích** và **quan hệ thứ tự** đang dùng.

Bài học thuộc chương **Diễn giải trừu tượng** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trong thực hành Java, các miền nullness, dấu số, khoảng giá trị và taint là cơ sở để công cụ đưa ra cảnh báo về `NullPointerException`, chia cho 0, giới hạn dữ liệu hoặc nguồn dữ liệu không tin cậy. Hiểu đúng `⊤`/`⊥` giúp đọc cảnh báo, phân biệt false positive với lỗi thực, và hiểu cách công cụ phân tích được tích hợp vào IDE, build và CI.

Sau bài, bạn có thể:
- Phát biểu ý nghĩa của `⊤`, `⊥` dựa trên thứ tự trừu tượng và tập trạng thái cụ thể chúng đại diện.
- Tính phép hợp (*join*) và phép giao thông tin (*meet*) trong miền nullness, dấu số và một số miền khác.
- Giải thích vì sao `⊥` ở đầu một đường đi thường biểu thị **không có trạng thái khả thi**, nhưng trong một biểu diễn khác có thể có cách diễn giải khác.
- Phân tích ví dụ Java có nhánh điều kiện, vòng lặp, phép toán số nguyên và đường source–sink bằng trạng thái trừu tượng.
- Nhận diện cảnh báo do mất độ chính xác, các giả định về thư viện/framework, và giới hạn của công cụ.

## 1. Từ tập trạng thái cụ thể đến giá trị trừu tượng

Xét tham số `String name` của Java. Ở thời điểm chưa biết đầu vào, `name` có thể là `null` hoặc một tham chiếu `String` khác `null`. Phân tích tĩnh thường không liệt kê mọi chuỗi có thể có, mà dùng một số nhãn:

- `NULL`: chắc chắn tham chiếu `null`.
- `NON_NULL`: chắc chắn tham chiếu khác `null`.
- `MAYBE_NULL`: có thể `null`, có thể khác `null`.
- `UNREACHABLE`: không có trạng thái chạy cụ thể nào đi tới điểm đang xét.

Ta gọi tập trạng thái thực mà một nhãn đại diện là **ý nghĩa cụ thể** (*concretization*). Với ký hiệu `γ`:

\[
\gamma(\mathrm{NULL})=\{\mathrm{null}\}
\]

\[
\gamma(\mathrm{NON\_NULL})=\{\text{mọi tham chiếu String khác null}\}
\]

\[
\gamma(\mathrm{MAYBE\_NULL})=\gamma(\mathrm{NULL})\cup\gamma(\mathrm{NON\_NULL})
\]

\[
\gamma(\mathrm{UNREACHABLE})=\varnothing
\]

Đây là **mô hình đơn giản hóa** dành cho một biến tham chiếu; analyzer thực tế có thể theo dõi object identity, trường đối tượng, đường ngoại lệ, kiểu động và nhiều trạng thái khác.

Điểm cốt lõi là **độ bao phủ các trạng thái có thể xảy ra**. Một nhãn được gọi là “ít chính xác hơn” nếu nó biểu diễn **nhiều khả năng hơn**. `MAYBE_NULL` bao phủ cả `NULL` và `NON_NULL`, nên không cho phép kết luận biến chắc chắn an toàn khi dereference.

### Thứ tự thông tin, ký hiệu `⊑`

Với miền dùng để **xấp xỉ các khả năng có thể xảy ra** (*may analysis*), ta thường định nghĩa:

\[
a \sqsubseteq b \quad \text{khi} \quad \gamma(a) \subseteq \gamma(b)
\]

Đọc là “`a` không bao quát nhiều khả năng hơn `b`” hoặc “`a` chính xác ít nhất bằng `b`”. Chẳng hạn:

\[
\bot\sqsubseteq\mathrm{NULL}\sqsubseteq\top
\quad\text{và}\quad
\bot\sqsubseteq\mathrm{NON\_NULL}\sqsubseteq\top
\]

Còn `NULL` và `NON_NULL` **không so sánh được** theo thứ tự này: không tập nào chứa tập kia.

Lưu ý: ký hiệu `⊑` và cách đọc “càng lên càng ít chính xác” phản ánh **lựa chọn thứ tự đang dùng ở bài này**. Một số tài liệu/miền phân tích dùng thứ tự ngược hoặc nhấn mạnh thông tin phải đúng (*must analysis*); khi ấy không nên bê nguyên trực giác này sang mà không kiểm tra định nghĩa.

## 2. Phần tử đỉnh `⊤` và phần tử đáy `⊥` là gì?

Trong một tập có thứ tự bộ phận `(D, \sqsubseteq)`:

- **Đỉnh** `⊤` là phần tử lớn nhất: với mọi `x ∈ D`, có `x ⊑ ⊤`.
- **Đáy** `⊥` là phần tử nhỏ nhất: với mọi `x ∈ D`, có `⊥ ⊑ x`.
- Nếu cả hai tồn tại, chúng **duy nhất** trong cấu trúc thứ tự đã chọn.

Dưới thứ tự xấp xỉ *may* nêu trên, `⊤` thường biểu diễn **mọi khả năng mà miền không phân biệt thêm được**, còn `⊥` biểu diễn **không có trạng thái cụ thể nào**. Hai nhận định này chỉ chắc chắn khi cấu trúc miền, hàm `γ` và thứ tự đã được xác định phù hợp.

### Mạng giá trị nullness

Một mạng (*lattice*) nhỏ có bốn phần tử:

```text
                 TOP = MAYBE_NULL
                  /           \
                NULL        NON_NULL
                  \           /
                 BOTTOM = UNREACHABLE
```

Có thể hình dung nó như sơ đồ Hasse: các cạnh biểu diễn quan hệ bao phủ, không có cạnh trực tiếp giữa `NULL` và `NON_NULL`. Những tính chất quan trọng:

| Giá trị | Tập trạng thái đại diện | Ta có thể kết luận gì tại điểm chương trình? |
| --- | --- | --- |
| `⊥ = UNREACHABLE` | `∅` | Không có đường chạy khả thi tới điểm đó **theo mô hình phân tích** |
| `NULL` | Chỉ giá trị `null` | Nếu dereference trên một đường thực sự tới đây, sẽ có nguy cơ NPE chắc chắn theo ngữ nghĩa Java |
| `NON_NULL` | Các tham chiếu khác `null` | Dereference không thất bại **do receiver null**; vẫn có thể có lỗi khác |
| `⊤ = MAYBE_NULL` | `null` hoặc khác `null` | Không thể tự kết luận an toàn; cần nhánh kiểm tra/hợp đồng đáng tin cậy |

**Đỉnh không phải là “giá trị xấu nhất” theo nghiệp vụ.** Trong miền nullness, nó là “có thể `null` hoặc khác `null`”. Trái lại, nếu miền trừu tượng có hai nhãn về mức tin cậy đầu vào, đỉnh lại diễn đạt hai khả năng về mức tin cậy. Ý nghĩa phải đến từ **miền**, không đến từ hình vẽ.

**Đáy không đồng nghĩa với `null`, 0, `false` hay giá trị mặc định.** Các giá trị ấy có thể là những **trạng thái hoàn toàn khả thi**. `⊥` trong lattice nullness vừa mô tả mới có nghĩa **tập khả năng rỗng**.

### Phân biệt các loại “không biết”

Khi gặp một cảnh báo, nên tách ba điều:
1. `⊤`: **có trạng thái khả thi nhưng phân tích không phân biệt được**, ví dụ biến có thể null.
2. `⊥`: **không tồn tại trạng thái khả thi** tại điểm đang xét trong mô hình, ví dụ nhánh mâu thuẫn.
3. **Chưa được khởi tạo / không hợp lệ / lỗi phân tích:** đây là những khái niệm riêng. Chẳng hạn, Java kiểm tra *definite assignment* cho biến cục bộ; **đừng tự thay** “biến chưa gán” bằng `⊥` nullness mà không xem định nghĩa IR của công cụ.

Một hệ thống phân tích cụ thể có thể tái sử dụng từ “bottom” cho giá trị *undefined* hoặc dùng thứ tự khác. Muốn hiểu một báo cáo, hãy đọc **hợp đồng của miền** thay vì đồng nhất mọi nhãn “bottom” giữa các công cụ.

## 3. Join và meet: hai phép toán làm việc với đỉnh và đáy

Nếu một miền là lattice, với hai phần tử `a`, `b` có:

- **Join** `a ⊔ b`: *cận trên nhỏ nhất* (*least upper bound*), đại diện kết quả **gộp những khả năng** từ hai nhánh đối với may analysis.
- **Meet** `a ⊓ b`: *cận dưới lớn nhất* (*greatest lower bound*), thường đại diện phần thông tin chung/cắt bớt khả năng khi áp thêm ràng buộc, nếu miền hỗ trợ.

Với mạng nullness ở trên:

| Phép toán | Kết quả | Giải thích |
| --- | --- | --- |
| `NULL ⊔ NON_NULL` | `⊤ = MAYBE_NULL` | Một nhánh cho null, nhánh kia non-null |
| `NULL ⊔ NULL` | `NULL` | Hai nhánh chỉ có null |
| `NON_NULL ⊔ ⊥` | `NON_NULL` | Nhánh không thể tới không thêm khả năng |
| `x ⊔ ⊤` | `⊤` | Gộp với tập mọi khả năng vẫn là mọi khả năng |
| `NULL ⊓ NON_NULL` | `⊥` | Không giá trị nào vừa null vừa non-null |
| `x ⊓ ⊤` | `x` | Lọc bởi điều kiện “không thêm thông tin” giữ nguyên |
| `x ⊓ ⊥` | `⊥` | Không thể thỏa thêm một điều kiện bất khả thi |

Hai định luật hữu ích:

\[
x \sqcup \bot = x,\qquad x \sqcup \top = \top
\]

\[
x \sqcap \top = x,\qquad x \sqcap \bot = \bot
\]

Phép join là trọng tâm tại **điểm nhập nhánh của CFG** đối với bài toán theo dõi các khả năng. Phép meet hữu ích khi **lọc trạng thái theo điều kiện**, nhưng cách lọc chính xác là một **transfer function**: đôi lúc nó làm giảm khả năng nhiều hơn một meet đơn giản, hoặc không đủ biểu diễn các quan hệ giữa biến nếu miền quá thô.

## 4. Ví dụ Java: đỉnh sau hợp nhánh và đáy khi nhánh mâu thuẫn

Xét:

```java
static int measure(String input, boolean fallback) {
    String value;
    if (fallback) {
        value = "guest";
    } else {
        value = input;
    }

    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Giả sử phân tích chỉ biết `input` có thể null, còn `fallback` chưa rõ. Các bước:

1. Tại điểm vào, trạng thái của `input` là `⊤ = MAYBE_NULL`.
2. Sau nhánh `fallback == true`, `value` là `NON_NULL` nhờ hằng chuỗi `"guest"`.
3. Sau nhánh `fallback == false`, `value` có trạng thái `⊤` do nhận `input`.
4. Ở điểm hợp nhánh: `NON_NULL ⊔ ⊤ = ⊤`. Vì thế **chưa an toàn** nếu dereference ngay.
5. Nhánh `value == null` lọc trạng thái thành `NULL` và trả về trước.
6. Đường tới `value.length()` đi qua điều kiện `value != null`, nên trạng thái `value` được lọc thành `NON_NULL`; lời gọi này không thất bại vì receiver null.

Phân tích chỉ khớp mẫu “biến có khả năng null rồi được gọi method” mà không tôn trọng CFG ở bước 5–6 sẽ báo **false positive**.

### Khi một đường đi rơi xuống `⊥`

```java
static void impossible(String value) {
    if (value == null) {
        if (value != null) {
            System.out.println(value.length());
        }
    }
}
```

Trong nhánh ngoài, `value` được lọc thành `NULL`. Để đi vào nhánh `value != null` bên trong, nó đồng thời phải là `NON_NULL`. Phép giao là:

\[
\mathrm{NULL}\sqcap\mathrm{NON\_NULL}=\bot
\]

Đường này không khả thi và analyzer có thể đánh dấu trạng thái đầu vào nhánh trong là `⊥`. Một trình phân tích đường đi chính xác có thể bỏ qua báo NPE ở câu lệnh không thể chạy. Thực tế tối ưu compiler, mô hình biểu thức và độ chính xác của công cụ ảnh hưởng đến việc phát hiện nhánh bất khả thi; không nên mặc định mọi analyzer đều loại được.

### Cạm bẫy: `⊥` ở điểm CFG khác `⊥` của một biến

Trong phân tích trạng thái toàn chương trình, một **trạng thái không thể tới** thường là `⊥` của **toàn bộ môi trường** tại điểm CFG. Nếu một implementation biểu diễn môi trường bằng map `biến → giá trị trừu tượng`, nó phải chọn quy tắc nhất quán cho `⊥` toàn trạng thái. Đừng đọc ký hiệu một ô `x = ⊥` và tự cho rằng mọi analyzer đều sử dụng đúng ngữ nghĩa ấy; có thiết kế dành ký hiệu đó cho “chưa được gán”, “không có dữ liệu” hoặc thành phần mang kiểu đặc biệt.

## 5. Đỉnh và đáy đổi ý nghĩa khi đổi miền phân tích

Nhìn cùng một ký hiệu `⊤`, câu hỏi đầu tiên phải là: **⊤ của miền nào?**

### 5.1. Miền dấu số nguyên (sign analysis)

Một miền dấu có thể biểu diễn các tập hợp của ba loại dấu: âm, bằng 0, dương. Với mô hình dạng **tập con**:

\[
S = \{\mathrm{NEG},\mathrm{ZERO},\mathrm{POS}\},\qquad D=\mathcal{P}(S)
\]

Thứ tự là quan hệ **bao hàm tập con**. Khi đó:

- `⊥ = ∅`: không có giá trị nào khả thi.
- `{NEG}`: giá trị chắc chắn âm.
- `{ZERO}`: giá trị chắc chắn bằng 0.
- `{POS}`: giá trị chắc chắn dương.
- `{NEG, ZERO}`: giá trị không dương.
- `{ZERO, POS}`: giá trị không âm.
- `{NEG, POS}`: khác 0 nhưng chưa biết dấu.
- `⊤ = {NEG, ZERO, POS}`: giá trị có thể mang **bất cứ dấu nào**.

Ví dụ:

```java
static int sample(boolean high) {
    int x;
    if (high) {
        x = 9;   // {POS}
    } else {
        x = -2;  // {NEG}
    }
    return x;    // {NEG, POS} sau join
}
```

Với miền tập con, kết quả join là `{POS} ∪ {NEG} = {POS, NEG}`, **chưa cần là `⊤`** vì kết quả không thể bằng 0. Tuy nhiên, một miền dấu **thô hơn** chỉ có `NEG`, `ZERO`, `POS` và `⊤` sẽ buộc join thành `⊤`. Đó là **mất độ chính xác vì thiết kế miền**, không phải vì mã Java có thể trả 0.

Đừng gắn một định nghĩa duy nhất “⊤ = mọi số nguyên” cho mọi miền số: trong miền dấu, nó nói **dấu có thể bất kỳ**, không cung cấp giá trị hay khoảng cụ thể.

### 5.2. Miền khoảng giá trị (interval analysis)

Một miền khoảng diễn đạt `x ∈ [l, u]`. Với các khoảng trên miền số nguyên toán học:

- `⊥ = ∅`: khoảng rỗng, không có giá trị hợp lệ.
- `[2, 6]`: giá trị thuộc khoảng từ 2 đến 6.
- `⊤ = [-∞, +∞]`: mọi số nguyên toán học trong mô hình.
- `[2, 6] ⊔ [9, 11] = [2, 11]` nếu join dùng **bao khoảng nhỏ nhất**.

Ví dụ:

```java
int retries = 2;  // [2, 2]
if (enabled) {
    retries = 5;  // [5, 5]
}
// Điểm hợp nhánh: [2, 5]
```

Khoảng `[2, 5]` bao cả 3 và 4, dù chương trình cụ thể **chỉ có thể** cho 2 hoặc 5 ở đây. Đây là over-approximation có chủ đích để miền vẫn nhỏ và thao tác nhanh.

**Cẩn trọng với Java `int`:** số học Java có giới hạn 32 bit và phép cộng/trừ thông thường có thể tràn. Nếu analyzer dùng khoảng trên **số nguyên toán học** mà bỏ qua wraparound, kết luận về phép cộng Java có thể **không sound**. Một triển khai cần mô hình hóa overflow, mở rộng kết quả an toàn (đôi khi thành `⊤`), hoặc dùng miền phù hợp với số nguyên hữu hạn và tiền điều kiện bảo đảm không tràn. Vì thế, `[-∞,+∞]` trong mô hình toán học và `[Integer.MIN_VALUE,Integer.MAX_VALUE]` trong mô hình các giá trị `int` đều có thể đóng vai trò `⊤` tùy miền.

### 5.3. Miền truyền hằng số (constant propagation)

Một miền mẫu cho một biến có dạng:

```text
          TOP = not-a-known-constant
             /   |   \
            0    1    ...    (mọi hằng cụ thể)
             \   |   /
             BOTTOM
```

- `⊥`: không có trạng thái cụ thể tới điểm đang xét (trong phiên bản may-domain này).
- `CONST(7)`: biến luôn bằng 7.
- `CONST(8)`: biến luôn bằng 8.
- `⊤`: không thể khẳng định một giá trị hằng duy nhất.

`CONST(7) ⊔ CONST(7) = CONST(7)`, nhưng `CONST(7) ⊔ CONST(8) = ⊤`.

Ở đây `⊤` **không phải “giá trị cực lớn”**; nó là nhãn “không biết hằng nào”. Mô hình constant propagation khác có thể mang trạng thái *uninitialized*, *nonconstant* hoặc *overdefined* riêng và định nghĩa `⊥` khác. Tên nhãn chỉ có ý nghĩa trong hợp đồng miền đó.

### 5.4. Miền taint (dữ liệu tin cậy/chưa tin cậy)

Để phân tích nguy cơ bảo mật, ta có thể dùng một miền minh họa:

\[
D=\mathcal{P}(\{\mathrm{TRUSTED},\mathrm{TAINTED}\})
\]

| Phần tử | Ý nghĩa trong mô hình minh họa |
| --- | --- |
| `⊥ = ∅` | Không có luồng thực thi khả thi tới đây |
| `{TRUSTED}` | Chỉ có giá trị thuộc loại trusted theo mô hình |
| `{TAINTED}` | Chỉ có giá trị từ nguồn bị gắn taint |
| `⊤ = {TRUSTED, TAINTED}` | Có thể trusted, có thể tainted |

**Đỉnh không đồng nghĩa với “chắc chắn độc hại”**: nó là tình trạng chưa loại trừ khả năng tainted. Với chính sách bảo mật thận trọng, `⊤` có thể phải được cảnh báo khi đến sink; nhưng kết luận về **khả năng khai thác** còn phụ thuộc dữ liệu, sanitizer, sink và đường đi thực tế.

Đồng thời, nhiều công cụ taint dùng miền Boolean hoặc tập “các loại taint”, với thứ tự khác; trong vài miền `⊤` có thể được đặt tên “tainted” để biểu diễn trạng thái gộp cao nhất. Không thể khẳng định giá trị trừu tượng của một engine nếu không biết định nghĩa miền và cách chuyển trạng thái của engine ấy.

### Bảng đối chiếu nhanh

| Miền may-analysis được mô tả | `⊥` | Ví dụ phần tử ở giữa | `⊤` |
| --- | --- | --- | --- |
| Nullness | Không thể tới | `NULL`, `NON_NULL` | Có thể null hoặc non-null |
| Dấu số (powerset) | Không có dấu khả thi | `{POS}`, `{NEG,ZERO}` | `{NEG,ZERO,POS}` |
| Khoảng | Khoảng rỗng | `[2,5]` | Toàn bộ miền số đang xét |
| Hằng số | Không có trạng thái khả thi | `CONST(7)` | Không xác định một hằng duy nhất |
| Taint hai trạng thái | Không có đường khả thi | `{TRUSTED}`, `{TAINTED}` | Trusted hoặc tainted |

**Không gộp** những giá trị đỉnh của các miền khác nhau thành cùng “giá trị unknown” nếu không kiểm tra chúng biểu diễn loại thông tin nào.

## 6. Sản phẩm của nhiều miền: một trạng thái có nhiều khía cạnh

Một analyzer thực tế có thể theo dõi **nullness**, **khoảng số**, **taint** và **khả năng tới được** cùng lúc. Ở cách kết hợp đơn giản bằng **miền tích Descartes** (*product domain*), thông tin cho một vị trí có thể được ghi như:

```text
VariableState:
  nullness = NON_NULL
  taint    = {TAINTED}
  type     = java.lang.String
```

Nghĩa là tham chiếu đã được biết không null, nhưng dữ liệu bên trong vẫn có thể xuất phát từ một nguồn không tin cậy. Tình trạng non-null **không khử taint**; ngược lại, kiểm tra đầu vào không tự bảo đảm không null nếu không có hậu điều kiện phù hợp.

Với sản phẩm của các lattice, join thường được tính **theo từng thành phần**:

\[
(a_1,a_2)\sqcup(b_1,b_2)=(a_1\sqcup b_1,\;a_2\sqcup b_2)
\]

Tuy nhiên, phép kết hợp độc lập có thể làm mất **tương quan giữa các biến hoặc thuộc tính**. Ví dụ `x == y` hoặc “nếu `x` là null thì `flag` là false” có thể không được biểu diễn bằng hai nhãn nullness độc lập. Một *relational domain* hoặc cơ chế path-sensitive có thể giữ lại những ràng buộc đó với chi phí cao hơn.

Đối với trạng thái CFG không thể tới, thiết kế phân tích thường có một `⊥` chung cho **toàn bộ trạng thái**; không nên suy diễn từ sản phẩm hình thức rằng “một thành phần ⊥, các thành phần khác bất kỳ” luôn là một trạng thái khả thi có ý nghĩa. Thực hành cần đặt quy ước nhất quán về unreachable.

## 7. Transfer function: chương trình làm thay đổi trạng thái trừu tượng

Lattice nói **các trạng thái được so sánh và gộp thế nào**; còn một **transfer function** mô tả lệnh chương trình biến đổi thông tin ra sao.

Ví dụ miền nullness:

| Lệnh/điều kiện | Trạng thái trước | Kết luận sau nếu đi theo đường phù hợp |
| --- | --- | --- |
| `s = null;` | Bất kỳ | `s = NULL` |
| `s = "hello";` | Bất kỳ | `s = NON_NULL` |
| `s = input;` | `input = MAYBE_NULL` | `s = MAYBE_NULL` |
| Nhánh đúng của `if (s == null)` | `s = MAYBE_NULL` | `s = NULL` |
| Nhánh sai của `if (s == null)` | `s = MAYBE_NULL` | `s = NON_NULL` |
| Nhánh đúng của `if (s != null)` khi `s = NULL` | `s = NULL` | `⊥`: nhánh mâu thuẫn |
| `s.length()` | `s = NON_NULL` | Không thể NPE **vì receiver null** |
| `s.length()` | `s = MAYBE_NULL` | Cần cân nhắc cảnh báo và phân nhánh ngoại lệ |

Trong phân tích đúng ngữ nghĩa Java, thứ tự đánh giá, short-circuit, exception và sự thay đổi heap cũng tác động tới transfer function. Ví dụ `if (s != null && !s.isEmpty())` chỉ đọc receiver ở `isEmpty()` khi điều kiện bên trái đúng; bộ phân tích chỉ xét hình dạng AST mà không xử lý `&&` sẽ sai về luồng điều khiển.

### Monotonicity và tính sound

Một hệ thống data-flow thông thường yêu cầu các transfer function **đơn điệu** theo thứ tự trừu tượng:

\[
a\sqsubseteq b \implies F(a)\sqsubseteq F(b)
\]

Nói cách khác, cung cấp đầu vào bao quát hơn không được vô cớ làm đầu ra “chắc chắn” hơn theo nghĩa vi phạm thứ tự. Để một cảnh báo/khẳng định **sound**, phép trừu tượng phải bao phủ những hành vi cụ thể của câu lệnh, gồm cả tác dụng phụ và cạnh ngoại lệ được xét trong bài toán.

Một phép xấp xỉ có thể sound nhưng **thô**, vì gộp nhiều hành vi dẫn tới cảnh báo false positive. Ngược lại, một mô hình thiếu tình huống có thể giảm cảnh báo nhưng khiến **false negative** tăng. Soundness luôn được đánh giá **so với ngữ nghĩa và phạm vi đã mô hình hóa**, không phải lời hứa toàn bộ ứng dụng Java an toàn.

## 8. Join trên CFG, vòng lặp và điểm bất động

Ở điểm hợp nhánh, kết quả từ các predecessor được gộp bằng join (với forward may-analysis):

\[
IN[B]=\bigsqcup_{P\in pred(B)}OUT[P]
\]

\[
OUT[B]=F_B(IN[B])
\]

Với vòng lặp, trạng thái đi từ cuối vòng về đầu vòng cần được xét lại. Một thuật toán **worklist** thường làm:
1. Gán trạng thái đầu vào cho entrypoint; các nút khác khởi tạo ở `⊥` nếu đang tính nghiệm theo cách lan truyền từ dưới.
2. Chọn một basic block có đầu vào thay đổi.
3. Áp transfer function để tính đầu ra, rồi join vào các successor.
4. Lặp cho đến khi kết quả ổn định, hoặc sử dụng kỹ thuật hội tụ phù hợp.

Ví dụ:

```java
static int count(int n) {
    int i = 0;
    while (i < n) {
        i = i + 1;
    }
    return i;
}
```

Trong miền khoảng, việc tăng `i` qua vòng lặp có thể tạo dãy xấp xỉ ngày càng rộng như `[0,0]`, `[0,1]`, `[0,2]`,... nếu chưa tận dụng được ràng buộc `i < n`. Nếu `n` chưa biết và miền chứa khoảng vô hạn, việc lặp join thông thường có thể không dừng trong thời gian hữu hạn.

### Widening và narrowing

Để tăng tốc/hỗ trợ hội tụ trên các miền có chuỗi tăng vô hạn, một số analyzer dùng **widening** (`▽`). Widening có thể “nhảy” từ `[0,k]` lên `[0,+∞]` khi cận trên liên tục tăng. Nó chấp nhận mất một phần độ chính xác để đạt điểm ổn định.

Sau widening, có thể dùng **narrowing** (thu hẹp) trong điều kiện phù hợp để cải thiện kết quả. Không phải mọi analyzer, mọi miền hoặc mọi vòng lặp đều cần widening. Trong miền hữu hạn như lattice nullness bốn phần tử, một quá trình lặp đơn điệu trên số lượng điểm CFG hữu hạn có thể hội tụ mà không cần widening.

Quan trọng: `⊤` xuất hiện sau widening **không nhất thiết nghĩa là một biến thật có thể nhận mọi giá trị**; có thể đó là dấu hiệu bộ phân tích đã mất đủ thông tin để không còn thu hẹp được tập khả năng theo miền sử dụng.

## 9. “May” và “must”: thứ tự có thể đảo trực giác

Đến đây, mọi ví dụ chủ yếu dùng **may-analysis với thứ tự bao hàm**: đi lên biểu thị **nhiều khả năng có thể xảy ra hơn**, `⊤` bao quát, `⊥` rỗng.

Trong một **must-analysis**, câu hỏi khác: “Điều gì phải đúng trên **mọi** đường đi?” Ví dụ *definitely initialized* hoặc tập biểu thức chắc chắn đã được tính trên mọi đường đi. Ở điểm hợp nhánh, ta thường lấy **giao** của những sự thật có ở các predecessor, không phải hợp các sự thật chỉ đúng ở một nhánh.

Nếu miền là tập “những tính chất bảo đảm đúng” và vẫn dùng **thứ tự bao hàm tập thông thường**, thì:
- Tập lớn chứa **nhiều sự thật được bảo đảm hơn**.
- Tập rỗng diễn đạt **chưa bảo đảm tính chất nào**.
- Giao hai tập giữ lại những điều **cả hai nhánh đều bảo đảm**.

Nếu một tài liệu **đảo thứ tự** để phù hợp với framework giải thuật của nó, nhãn `⊤`/`⊥` và cách diễn đạt “nhiều/ít thông tin” có thể đổi. Ví dụ, với tập facts và thứ tự **bao hàm ngược**, phần tử đỉnh của thứ tự đó có thể là **tập rỗng**, trong khi đáy là **tập toàn bộ facts**. Không có mâu thuẫn: **đỉnh và đáy là khái niệm của thứ tự**, không phải tên bất biến của một ý nghĩa nghiệp vụ.

Một câu hỏi an toàn khi đọc thuật toán là: **“Dùng quan hệ nào để xác định `a ⊑ b`; join/meet là gì; các trạng thái thực được biểu diễn bằng gì?”**. Sau khi trả lời đủ ba ý, mới suy ra ý nghĩa của `⊤`, `⊥`.

## 10. False positive, false negative và cách đọc cảnh báo

### Khi `⊤` gây cảnh báo chưa chắc là lỗi thực

```java
static int safeLength(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Trước điều kiện, `input` có thể là `⊤` nullness. Sau nhánh trả về sớm, đường đến `length()` là `NON_NULL`, nên quy tắc nullness đủ nhạy với đường đi sẽ không cảnh báo NPE tại đó.

Nếu công cụ chỉ gắn `MAYBE_NULL` theo biến mà không lọc theo nhánh, nó có thể cảnh báo dù đường đi thực tế an toàn. Đây là **mất độ chính xác** trong mô hình, chưa nhất thiết là lỗi sản phẩm.

### Khi một giả định làm `⊤` bị thay thành trạng thái an toàn sai

```java
static int risky(String input) {
    return input.length();
}
```

Nếu tham số xuất phát từ bên ngoài và không có hợp đồng đủ mạnh, bắt đầu ở `MAYBE_NULL` là hợp lý. Một analyzer tự giả định mọi tham số `String` là non-null hoặc mọi annotation validation luôn được runtime thực thi có thể bỏ sót đường NPE. Bớt cảnh báo không đồng nghĩa phân tích chính xác hơn; cần **bằng chứng bảo đảm** cho thao tác lọc.

### Khi `⊥` chỉ là kết quả của mô hình thiếu đường đi

Một công cụ không mô hình hóa callback framework, reflection, dependency injection hoặc phương thức gọi từ bên ngoài có thể đánh dấu một hàm như **không thể tới** từ tập entrypoint hiện tại (`⊥` ở điểm vào). Điều đó có nghĩa “không thể tới **trong call graph đã xây dựng**”, chứ không chứng minh hàm không thể chạy trong ứng dụng thật.

Các cảnh báo bảo mật phụ thuộc **source–sink** cần mô hình những nguồn dữ liệu như request và những đường gọi framework. Nếu vô tình bỏ entrypoint, trạng thái `⊥` giả tạo có thể khiến công cụ **không báo** lỗ hổng. Do vậy, sự vắng mặt cảnh báo cần được đọc theo phạm vi entrypoint, dependency và quy tắc đã bật.

### Checklist đọc kết quả của miền

| Câu hỏi | Tại sao cần |
| --- | --- |
| Miền nào đang được áp dụng: nullness, dấu, interval, constant, taint hay miền tích? | Xác định ý nghĩa của từng nhãn |
| Quan hệ thứ tự `⊑` là gì? | Xác định đúng top, bottom, join và meet |
| `⊥` chỉ “unreachable” hay một nhãn khởi tạo/undefined riêng? | Tránh nhầm một trạng thái trừu tượng với giá trị runtime |
| Trạng thái vào phương thức/biến được khởi tạo thế nào? | Biết tính đầy đủ của entrypoint và assumption |
| Analyzer có phân biệt nhánh, alias, exception, overflow hay gọi liên thủ tục không? | Hiểu nguyên nhân mất chính xác |
| Top xuất hiện do input chưa biết, join hay widening? | Đọc đúng nguồn mất thông tin |
| Đâu là tiền điều kiện để kết luận chắc chắn, và đâu chỉ là “may”? | Phân loại cảnh báo, không lẫn với lỗi đã chứng minh |
| Có test/trace/ca phản ví dụ nào xác nhận đường đi? | Xác thực kết luận và điều chỉnh model |

## 11. Đưa kiến thức vào IDE, build và CI Java

Trong IDE, các phân tích nullness hoặc constant propagation có thể hiển thị ngay rằng một biến chuyển từ `MAYBE_NULL` thành `NON_NULL` sau kiểm tra. Khi thấy cảnh báo, trước tiên quan sát **đường đi điều kiện**, sau đó mới xem việc thêm annotation hay suppression có hợp lý không.

Ở bước build, nhiều công cụ phân tích mã nguồn/bytecode như Error Prone, PMD, SpotBugs hoặc các SAST engine chuyên dụng có **mức hỗ trợ miền trừu tượng và phân tích luồng dữ liệu khác nhau**. Không nên mặc định tất cả đều dùng chung mạng nullness bốn giá trị, hay tất cả đều triển khai widening và taint analysis. Việc sử dụng ý tưởng lattice có thể là phần cốt lõi của một engine, hoặc chỉ được công cụ thể hiện gián tiếp qua loại cảnh báo và suy luận đường đi.

Trong CI, nên lưu:
- Phiên bản Java, analyzer, rule và mô hình thư viện.
- Phạm vi source/bytecode, module, entrypoint, dependency và cấu hình framework được đưa vào phân tích.
- Mức nghiêm trọng, độ tin cậy và đường đi liên quan của cảnh báo.
- Baseline những vấn đề cũ, kết quả xác minh false positive và test cho các đường lỗi đã tái hiện.
- Tài liệu về thay đổi độ sâu phân tích hoặc giới hạn thời gian nếu chúng ảnh hưởng độ chính xác.

Cách đọc tốt nhất là từ **loại giá trị trừu tượng** đến **các chuyển trạng thái**, **điều kiện đường đi** và **bằng chứng thực tế**. Đừng chặn merge chỉ vì thấy từ “TOP” hoặc xóa cảnh báo chỉ vì “BOTTOM”: đây là **ký hiệu toán học có ngữ nghĩa phụ thuộc miền**.

## 12. Tự kiểm tra: suy luận top/bottom đúng miền

**Câu 1.** Trong mạng nullness bốn phần tử, tính `NULL ⊔ NON_NULL` và `NULL ⊓ NON_NULL`. Hai kết quả nói lên điều gì?

**Câu 2.** Trong miền dấu dạng tập con `{NEG,ZERO,POS}`, join của `{NEG}` và `{POS}` là gì? Tại sao không nhất thiết là `⊤`?

**Câu 3.** Trong miền khoảng, join của `[1,3]` và `[7,9]` là gì? Khoảng sau join có cho biết 4, 5, 6 từng xuất hiện trong một lần chạy không?

**Câu 4.** Một entrypoint Spring không được call graph nhận diện và analyzer ghi `⊥`. Có đủ căn cứ kết luận route HTTP không bao giờ chạy không?

**Câu 5.** Một công cụ thấy biến ở trạng thái `MAYBE_NULL` trước `if (value == null) return;`, nhưng vẫn cảnh báo NPE tại `value.length()` phía sau. Hãy nêu một nguyên nhân liên quan tới độ chính xác miền hoặc CFG.

**Câu 6.** Trong miền “tập các facts chắc chắn đúng”, join/meet và top/bottom có giữ nguyên cách hiểu như miền may-analysis theo bao hàm khả năng không? Hãy chỉ ra điều cần kiểm tra.

### Gợi ý đáp án

1. `NULL ⊔ NON_NULL = MAYBE_NULL = ⊤`, vì hợp hai khả năng có thể null hoặc không null. `NULL ⊓ NON_NULL = ⊥`, vì không có tham chiếu nào đồng thời null và non-null.
2. `{NEG, POS}`. Miền tập con còn biểu diễn được “khác 0”; chỉ miền dấu thô hơn thiếu tập này mới có thể phải làm tròn lên `⊤`.
3. `[1,9]`. Không: 4–6 là những giá trị **bị đưa thêm do over-approximation**, không phải bằng chứng tồn tại lần chạy cụ thể.
4. Không. `⊥` phản ánh không tới được **trong mô hình hiện tại**; entrypoint có thể bị bỏ sót vì proxy, reflection hoặc framework callback.
5. Analyzer có thể chưa phân nhánh đủ chính xác, bỏ cạnh return, mất thông tin sau join hoặc dùng model chỉ theo biến mà không theo đường đi. Cần xem giải thích cảnh báo, cấu hình và CFG thực tế.
6. Không thể suy từ tên ký hiệu. Phải xem **thứ tự của facts**, phép hợp tại nhánh và ý nghĩa cụ thể của mỗi phần tử; must-analysis có thể lấy **giao các bảo đảm** và tài liệu có thể dùng thứ tự ngược.

**Ghi nhớ:** `⊤` là phần tử **lớn nhất theo thứ tự đã định nghĩa**, `⊥` là phần tử **nhỏ nhất**. Trong các miền *may* với thứ tự bao hàm trạng thái, chúng thường lần lượt biểu diễn **mọi khả năng** và **không có trạng thái khả thi**; nhưng nhãn cụ thể như `MAYBE_NULL`, `{NEG,ZERO,POS}` hoặc `[-∞,+∞]` hoàn toàn tùy miền. Muốn phân tích tĩnh Java đáng tin cậy, phải hiểu cả lattice, transfer function, CFG, giả định thư viện/framework và mức độ xấp xỉ đứng sau cảnh báo.
