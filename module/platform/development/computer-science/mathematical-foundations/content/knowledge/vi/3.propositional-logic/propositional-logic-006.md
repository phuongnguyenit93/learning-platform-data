# Hằng đúng, hằng sai và tính thỏa được

Khi đọc một công thức logic, ta cần biết công thức đó đúng trong mọi trường hợp, sai trong mọi trường hợp hay chỉ đúng với một số cách gán giá trị chân lý. Ba khả năng này tương ứng với **hằng đúng**, **hằng sai** và **công thức thỏa được**. Chúng giúp phân loại công thức một cách chính xác và là nền tảng cho việc kiểm tra ràng buộc, suy luận về chương trình và giải bài toán SAT trong khoa học máy tính.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, logic mệnh đề cung cấp ngôn ngữ để diễn đạt điều kiện và kiểm tra tính đúng đắn. Bài học thuộc chương **Logic mệnh đề**, tập trung vào cách xác định một công thức có thỏa được hay không và cách phân biệt công thức đúng với mọi phép gán với công thức chỉ đúng trong một số trường hợp.

Sau bài học, bạn có thể:

- Xác định phép gán giá trị chân lý và giá trị của công thức dưới phép gán đó.
- Phân biệt hằng đúng, hằng sai và công thức thỏa được nhưng không phải hằng đúng.
- Dùng bảng chân trị hoặc lập luận tương đương để phân loại công thức.
- Giải thích mối liên hệ giữa tính thỏa được, phủ định và tính hằng đúng.
- Mô hình hóa một nhóm điều kiện thành công thức và nhận biết khi nào các điều kiện không thể đồng thời đúng.

## 1. Công thức mệnh đề và phép gán chân lý

Một **biến mệnh đề** là ký hiệu đại diện cho một mệnh đề có giá trị chân lý đúng hoặc sai. Ta thường dùng `p`, `q`, `r` để đặt tên cho các biến này. Một **công thức mệnh đề** được tạo từ các biến mệnh đề, hằng chân lý và các phép nối logic như phủ định `¬`, hội `∧`, tuyển `∨`, kéo theo `⇒` và tương đương `⇔`.

Trong logic cổ điển hai giá trị, mỗi biến mệnh đề nhận một trong hai giá trị:

- `T` (True): đúng.
- `F` (False): sai.

Một **phép gán chân lý** (truth assignment) chỉ định giá trị T hoặc F cho mỗi biến xuất hiện trong công thức. Khi đã có phép gán, giá trị của toàn bộ công thức được xác định theo bảng chân trị của các phép nối.

| p | q | `¬p` | `p ∧ q` | `p ∨ q` | `p ⇒ q` | `p ⇔ q` |
|---|---|---|---|---|---|---|
| T | T | F | T | T | T | T |
| T | F | F | F | T | F | F |
| F | T | T | F | T | T | F |
| F | F | T | F | F | T | T |

Đặc biệt, mệnh đề kéo theo `p ⇒ q` chỉ sai khi p đúng và q sai. Nếu p sai, kéo theo được xem là đúng trong logic cổ điển, bất kể q nhận giá trị nào. Đây là quy ước quan trọng khi phân loại công thức có chứa phép kéo theo.

Ví dụ, với công thức `p ∨ q`, phép gán `p=T, q=F` làm công thức đúng; phép gán `p=F, q=F` làm công thức sai. Do đó chỉ nhìn vào tên công thức hoặc một phép gán đơn lẻ chưa đủ để kết luận nó là hằng đúng hay hằng sai.

## 2. Hằng đúng (tautology)

Một công thức `φ` là **hằng đúng** nếu nó đúng dưới mọi phép gán chân lý cho các biến mệnh đề của nó. Ta viết:

\[
\models \varphi
\]

Ký hiệu này đọc là “φ là đúng một cách hiển nhiên theo ngữ nghĩa” hoặc “φ đúng với mọi phép gán”. Một phép gán bất kỳ cũng không thể làm công thức hằng đúng trở thành sai.

### Ví dụ cơ bản

Xét công thức:

\[
p\lor\neg p.
\]

| p | `¬p` | `p ∨ ¬p` |
|---|---|---|
| T | F | T |
| F | T | T |

Khi p đúng, vế `p` đúng. Khi p sai, vế `¬p` đúng. Vì ít nhất một trong hai vế luôn đúng, công thức `p ∨ ¬p` là hằng đúng. Đây là luật bài trung (law of excluded middle) trong logic cổ điển.

Một ví dụ khác là:

\[
(p\land q)\Rightarrow p.
\]

Nếu `p ∧ q` đúng thì p chắc chắn đúng; nếu `p ∧ q` sai thì phép kéo theo cũng đúng. Vì vậy công thức đúng dưới mọi phép gán.

### Cách chứng minh một công thức là hằng đúng

Có thể dùng một trong các cách sau:

1. **Lập bảng chân trị:** liệt kê tất cả phép gán của các biến và kiểm tra cột kết quả luôn là T.
2. **Biến đổi tương đương:** dùng các luật logic đã biết để biến công thức thành một hằng đúng hiển nhiên, chẳng hạn `T`.
3. **Lập luận theo trường hợp:** xét các khả năng của biến hoặc biểu thức con, rồi chứng minh kết quả luôn đúng.

Nếu công thức có n biến mệnh đề khác nhau, bảng chân trị đầy đủ có `2^n` hàng. Mỗi hàng tương ứng với một phép gán. Với số biến nhỏ, đây là cách trực quan; với số biến lớn, việc liệt kê toàn bộ hàng có thể tốn nhiều thời gian.

## 3. Hằng sai (contradiction)

Một công thức `φ` là **hằng sai** (còn gọi là mâu thuẫn, contradiction) nếu nó sai dưới mọi phép gán chân lý. Không tồn tại phép gán nào làm công thức đúng. Ta có thể diễn đạt bằng:

\[
\models \neg\varphi.
\]

Điều này có nghĩa phủ định của φ là hằng đúng.

### Ví dụ cơ bản

Xét công thức:

\[
p\land\neg p.
\]

| p | `¬p` | `p ∧ ¬p` |
|---|---|---|
| T | F | F |
| F | T | F |

Không thể có một phép gán khiến p và `¬p` cùng đúng. Vì vậy `p ∧ ¬p` là hằng sai. Đây là luật không mâu thuẫn (law of non-contradiction).

Ví dụ khác:

\[
(p\Rightarrow q)\land p\land\neg q.
\]

Phần `p ∧ ¬q` chỉ đúng khi p đúng và q sai; đúng ở trường hợp đó thì `p ⇒ q` lại sai. Với mọi phép gán khác, ít nhất một trong hai thành phần p hoặc `¬q` sai nên toàn bộ hội sai. Vì vậy không có phép gán nào làm cả ba thành phần cùng đúng, và công thức là hằng sai.

Một công thức có chứa cả `p` và `¬p` chưa chắc đã là hằng sai. Chẳng hạn `p ∨ ¬p` là hằng đúng. Cần xem cách các thành phần được kết hợp bởi phép nối logic, không chỉ đếm sự xuất hiện của biến và phủ định của nó.

## 4. Công thức thỏa được (satisfiable)

Một công thức `φ` là **thỏa được** nếu tồn tại ít nhất một phép gán chân lý làm cho nó đúng. Ta viết:

\[
\exists v:\;v(\varphi)=T,
\]

trong đó `v` là một phép gán chân lý và `v(φ)` là giá trị của φ dưới phép gán đó. Phép gán làm công thức đúng được gọi là **mô hình** (model) của công thức.

Ví dụ, công thức:

\[
p\land q
\]

thỏa được vì phép gán `p=T, q=T` làm công thức đúng. Công thức này không phải hằng đúng vì các phép gán khác, chẳng hạn `p=T, q=F`, làm nó sai.

Một công thức thỏa được không nhất thiết đúng trong mọi trường hợp. Điều kiện “có ít nhất một phép gán đúng” yếu hơn điều kiện “mọi phép gán đều đúng”.

### Công thức thỏa được nhưng không phải hằng đúng

Xét:

\[
p\lor q.
\]

| p | q | `p ∨ q` |
|---|---|---|
| T | T | T |
| T | F | T |
| F | T | T |
| F | F | F |

Có ba phép gán làm công thức đúng nên công thức thỏa được. Tuy nhiên, hàng cuối làm nó sai, do đó nó không phải hằng đúng. Một công thức vừa thỏa được vừa không phải hằng đúng thường được gọi là **công thức khả biến** (contingency): giá trị của nó phụ thuộc vào phép gán.

### Quan hệ giữa ba khái niệm

Ba khái niệm có quan hệ như sau:

| Loại công thức | Số phép gán làm công thức đúng | Số phép gán làm công thức sai |
|---|---:|---:|
| Hằng đúng | Tất cả | 0 |
| Hằng sai | 0 | Tất cả |
| Thỏa được nhưng không hằng đúng | Ít nhất 1 | Ít nhất 1 |

Theo định nghĩa, mọi hằng đúng đều thỏa được trong logic mệnh đề cổ điển. Một hằng sai thì không thỏa được. Vì vậy, “thỏa được” bao gồm hai trường hợp: hằng đúng và công thức khả biến.

Có thể hình dung quan hệ phân loại bằng sơ đồ:

```mermaid
flowchart TD
    A[Công thức mệnh đề] --> B{Có phép gán làm công thức đúng?}
    B -->|Không| C[Hằng sai / Không thỏa được]
    B -->|Có| D{Mọi phép gán đều đúng?}
    D -->|Có| E[Hằng đúng]
    D -->|Không| F[Thỏa được nhưng không hằng đúng]
```

## 5. Mối liên hệ giữa công thức và phủ định

Phủ định giúp chuyển việc kiểm tra một loại công thức thành việc kiểm tra loại còn lại:

- `φ` là hằng đúng khi và chỉ khi `¬φ` là hằng sai.
- `φ` là hằng sai khi và chỉ khi `¬φ` là hằng đúng.
- `φ` thỏa được khi và chỉ khi `¬φ` không phải hằng đúng.
- `φ` không thỏa được khi và chỉ khi `¬φ` là hằng đúng.

Đặc biệt, để chứng minh φ không phải hằng đúng, chỉ cần tìm một phép gán làm φ sai. Để chứng minh φ không thỏa được, phải chỉ ra rằng mọi phép gán đều làm φ sai, hoặc chứng minh phủ định của φ là hằng đúng.

### Ví dụ dùng phủ định

Cho:

\[
\varphi=(p\Rightarrow q)\land p\land\neg q.
\]

Ta biến đổi:

\[
\begin{aligned}
\neg\varphi
&=\neg\big((p\Rightarrow q)\land p\land\neg q\big)\\
&=\neg(p\Rightarrow q)\lor\neg p\lor q\\
&=(p\land\neg q)\lor\neg p\lor q.
\end{aligned}
\]

Biểu thức cuối luôn đúng: nếu p sai thì `¬p` đúng; nếu p đúng và q sai thì `p ∧ ¬q` đúng; nếu p đúng và q đúng thì q đúng. Do đó `¬φ` là hằng đúng và φ là hằng sai.

## 6. Phân loại công thức bằng bảng chân trị

Bảng chân trị là phương pháp có hệ thống để kiểm tra mọi phép gán. Quy trình cơ bản:

1. Liệt kê tất cả biến mệnh đề khác nhau trong công thức.
2. Tạo tất cả tổ hợp T/F cho các biến. Với n biến, có `2^n` tổ hợp.
3. Tạo cột cho các biểu thức con theo thứ tự ưu tiên hoặc theo cấu trúc ngoặc.
4. Tính giá trị từng cột từ trong ra ngoài.
5. Đọc cột cuối: toàn T là hằng đúng; toàn F là hằng sai; có cả T và F là công thức khả biến và do đó thỏa được.

### Ví dụ: kiểm tra luật kéo theo

Ta muốn phân loại công thức:

\[
\varphi=(p\Rightarrow q)\Leftrightarrow(\neg p\lor q).
\]

| p | q | `p ⇒ q` | `¬p` | `¬p ∨ q` | `φ` |
|---|---|---|---|---|---|
| T | T | T | F | T | T |
| T | F | F | F | F | T |
| F | T | T | T | T | T |
| F | F | T | T | T | T |

Cột cuối toàn T, vì vậy công thức là hằng đúng. Kết quả cũng cho thấy phép kéo theo tương đương với `¬p ∨ q` trong logic mệnh đề cổ điển.

### Đọc bảng chân trị để tìm mô hình

Nếu công thức thỏa được, bất kỳ hàng nào có giá trị cuối T đều là một mô hình. Ví dụ, với `p ∨ q`, các hàng `(T,T)`, `(T,F)` và `(F,T)` là ba mô hình. Hàng `(F,F)` không phải mô hình vì công thức sai.

Khi cần chứng minh công thức không thỏa được, cột cuối không được có hàng T. Nếu có dù chỉ một hàng T, công thức đã có mô hình và do đó thỏa được.

## 7. Kiểm tra tính thỏa được bằng cách tìm kiếm

Với một công thức có ít biến, có thể liệt kê mọi phép gán. Đây là cách làm rõ định nghĩa và hữu ích khi kiểm tra ví dụ nhỏ.

```text
function isSatisfiable(formula, variables):
    for each assignment in all T/F assignments of variables:
        if evaluate(formula, assignment) == T:
            return true, assignment
    return false, none
```

Nếu hàm tìm thấy một phép gán làm công thức đúng, nó trả về `true` cùng phép gán đó. Phép gán này là chứng cứ trực tiếp rằng công thức thỏa được. Nếu đã duyệt hết mọi phép gán mà không tìm thấy, công thức không thỏa được.

Với n biến, số phép gán là `2^n`. Do đó, thuật toán vét cạn có số lần đánh giá tăng theo hàm mũ của số biến. Cách này phù hợp cho công thức nhỏ, bài tập và kiểm chứng các ví dụ; với công thức lớn, cần các thuật toán SAT chuyên dụng và cấu trúc dữ liệu hỗ trợ tìm kiếm hiệu quả hơn.

### Bài toán SAT

**SAT (Boolean satisfiability problem)** hỏi liệu một công thức Boolean có ít nhất một phép gán làm nó đúng hay không. Một SAT solver có thể trả lời:

- `SAT` và cung cấp một mô hình thỏa mãn nếu tìm thấy phép gán phù hợp.
- `UNSAT` nếu chứng minh được không tồn tại phép gán nào thỏa mãn công thức.

Một mô hình thỏa mãn là chứng cứ dễ kiểm tra: chỉ cần thay các giá trị vào công thức và đánh giá. Kết quả UNSAT cần một quá trình chứng minh rằng không có phép gán nào tồn tại; các bộ giải SAT hiện đại có thể tạo chứng chỉ để công cụ kiểm tra độc lập xác minh.

SAT là một bài toán nền tảng trong khoa học máy tính lý thuyết. Phiên bản tổng quát của SAT là NP-đầy đủ. Điều đó không có nghĩa mọi trường hợp đều khó như nhau: cấu trúc công thức, số biến, số mệnh đề và các ràng buộc có thể khiến một bộ giải xử lý được nhiều bài toán thực tế rất lớn.

## 8. Ứng dụng: kiểm tra một nhóm điều kiện có thể cùng đúng không

Trong phần mềm, nhiều quy tắc được biểu diễn thành các điều kiện Boolean. Tính thỏa được giúp trả lời liệu có tồn tại một trạng thái dữ liệu đáp ứng tất cả quy tắc hay không.

### Ví dụ: điều kiện truy cập

Giả sử:

- `a`: người dùng đã đăng nhập.
- `m`: người dùng có vai trò quản trị.
- `r`: người dùng được cấp quyền đọc tài liệu.

Một quy tắc có thể là: người dùng được đọc nếu đã đăng nhập và là quản trị viên, hoặc được cấp quyền đọc:

\[
R=(a\land m)\lor r.
\]

Công thức thỏa được, ví dụ phép gán `a=T, m=T, r=F` làm R đúng. Công thức không phải hằng đúng vì phép gán cả ba biến đều F làm R sai. Như vậy hệ thống có một số trạng thái cho phép đọc và một số trạng thái không cho phép đọc.

Giả sử một yêu cầu khác vô tình áp dụng đồng thời hai quy tắc:

- Chỉ tài khoản đã đăng nhập mới được truy cập: `a`.
- Tài khoản chưa đăng nhập mới được truy cập: `¬a`.

Nhóm điều kiện là:

\[
C=a\land\neg a.
\]

`C` là hằng sai nên không tồn tại trạng thái nào thỏa mãn cả hai quy tắc. Đây là dấu hiệu của một cấu hình mâu thuẫn hoặc yêu cầu không thể thực hiện đồng thời.

### Kiểm tra tính tương thích của nhiều ràng buộc

Giả sử một cấu hình cần thỏa các điều kiện `C_1`, `C_2`, ..., `C_k`. Ta ghép chúng bằng phép hội:

\[
C=C_1\land C_2\land\cdots\land C_k.
\]

Nếu C thỏa được, tồn tại ít nhất một cấu hình đáp ứng mọi điều kiện. Nếu C không thỏa được, nhóm ràng buộc có xung đột. Trong thực tế, cần xem lại giả định, quy tắc ưu tiên hoặc dữ liệu đầu vào để xác định nguyên nhân.

### Liên hệ với kiểm thử và xác minh chương trình

Một công thức điều kiện có thể mô tả trạng thái đầu vào cần kiểm tra. Nếu công thức thỏa được, mô hình tìm được có thể chuyển thành một ca kiểm thử. Nếu công thức biểu diễn một trạng thái lỗi mà ta muốn chứng minh không thể xảy ra, tính không thỏa được của công thức là bằng chứng logic rằng trạng thái đó không thể xuất hiện theo mô hình đã xây dựng.

Ví dụ, để kiểm tra một nhánh chương trình có thể chạy hay không, ta kết hợp điều kiện đường đi từ đầu hàm đến nhánh đó. Nếu công thức điều kiện đường đi không thỏa được, nhánh đó không thể được đi tới dưới các giả định đã mã hóa. Kết luận chỉ chính xác khi mô hình đã mô tả đầy đủ điều kiện liên quan; bỏ sót ràng buộc có thể tạo ra mô hình giả hoặc bỏ qua lỗi thật.

## 9. Một số lỗi thường gặp

- **Nhầm thỏa được với hằng đúng:** một phép gán làm công thức đúng chỉ chứng minh nó thỏa được. Muốn kết luận hằng đúng phải kiểm tra tất cả phép gán.
- **Nhầm hằng sai với công thức đang sai ở một trường hợp:** hằng sai phải sai dưới mọi phép gán. Một hàng F không đủ để kết luận như vậy.
- **Chỉ tìm mô hình nhưng kết luận công thức là hằng đúng:** mô hình chỉ cho thấy có ít nhất một phép gán đúng.
- **Bỏ sót biến khi lập bảng:** mỗi biến mệnh đề khác nhau cần có cột giá trị; số hàng phải là `2^n`.
- **Tính sai phép kéo theo:** `p ⇒ q` sai duy nhất khi p=T và q=F.
- **Không giữ ngoặc và thứ tự phép toán:** hãy xác định cấu trúc công thức trước khi lập cột trung gian.
- **Coi một kết quả thử là chứng minh UNSAT:** muốn kết luận không thỏa được, phải loại trừ toàn bộ phép gán hoặc dùng một chứng minh hợp lệ.

## 10. Quy trình thực hành

Khi được giao phân loại một công thức, hãy làm theo quy trình:

1. Liệt kê các biến mệnh đề và xác định công thức cần đánh giá.
2. Viết lại công thức với ngoặc rõ ràng nếu có nguy cơ nhầm thứ tự phép nối.
3. Chọn cách làm: bảng chân trị cho công thức nhỏ; biến đổi tương đương hoặc bộ giải SAT cho trường hợp phù hợp.
4. Nếu tìm thấy một phép gán đúng, ghi lại mô hình và kết luận công thức thỏa được.
5. Nếu tất cả phép gán đều đúng, kết luận hằng đúng; nếu tất cả đều sai, kết luận hằng sai.
6. Nếu có cả hàng đúng và hàng sai, kết luận công thức khả biến: nó thỏa được nhưng không phải hằng đúng.
7. Kiểm tra lại kết luận bằng quan hệ giữa công thức và phủ định của nó.

## 11. Bài tập tự kiểm tra

**Bài 1 – Phân loại trực tiếp.** Phân loại các công thức sau thành hằng đúng, hằng sai hoặc thỏa được nhưng không phải hằng đúng:

\[
\begin{aligned}
\varphi_1&=p\lor\neg p,\\
\varphi_2&=p\land\neg p,\\
\varphi_3&=p\land q,\\
\varphi_4&=(p\land q)\Rightarrow p.
\end{aligned}
\]

Với mỗi công thức, nêu một phép gán làm nó đúng nếu có thể; nếu là hằng sai, giải thích vì sao không có phép gán như vậy.

**Bài 2 – Tìm mô hình.** Với công thức `(p ∨ q) ∧ ¬r`, hãy tìm tất cả phép gán làm công thức đúng và chỉ ra một phép gán làm nó sai.

**Bài 3 – Dùng phủ định.** Giải thích vì sao chứng minh `¬φ` là hằng đúng đủ để kết luận φ là hằng sai. Áp dụng với `φ=(p ⇒ q) ∧ p ∧ ¬q`.

**Bài 4 – Bảng chân trị.** Lập bảng chân trị cho `(p ⇒ q) ⇔ (¬p ∨ q)` và phân loại công thức.

**Bài 5 – Ràng buộc mâu thuẫn.** Một hệ thống yêu cầu `x` đúng và đồng thời yêu cầu `x` sai. Viết công thức biểu diễn, phân loại và giải thích ý nghĩa đối với cấu hình hệ thống.

**Bài tập tổng hợp:** Một hệ thống phân quyền có các biến `l` (đã đăng nhập), `a` (là quản trị viên), `o` (chủ sở hữu tài nguyên) và `g` (được cấp quyền theo nhóm). Quy tắc cho phép truy cập là `l ∧ (a ∨ o ∨ g)`. Hãy tìm một mô hình cho phép truy cập và một phép gán bị từ chối. Sau đó bổ sung yêu cầu “chỉ người chưa đăng nhập mới được truy cập” (`¬l`) vào nhóm ràng buộc và chứng minh nhóm điều kiện mới có thỏa được hay không. Giải thích điều gì cần xem lại trong đặc tả nếu hệ thống cần có ít nhất một trạng thái truy cập hợp lệ.

Khi đã phân biệt được “mọi phép gán”, “ít nhất một phép gán” và “không có phép gán nào”, bạn có thể đọc chính xác các kết luận logic trong bài toán và chương trình. Hãy luôn ghi rõ mô hình hoặc lập luận loại trừ các mô hình trước khi kết luận một công thức thỏa được hay không thỏa được.
