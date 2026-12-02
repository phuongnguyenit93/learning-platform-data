# Vị từ, đối số và miền diễn giải

Logic mệnh đề xem mỗi phát biểu như một đơn vị đúng hoặc sai. Nhưng nhiều yêu cầu trong khoa học máy tính nói về những đối tượng cụ thể: một số có dương không, người dùng nào được đọc tài liệu nào, hay phần tử nào thỏa một điều kiện.

Logic vị từ cho phép mở cấu trúc bên trong các phát biểu đó. Ta đặt tên cho điều kiện, truyền các đối tượng vào làm đối số và xác định điều kiện đúng hay sai theo một miền cùng cách diễn giải đã chọn.

Trong chương **Logic vị từ**, bài học này xây dựng ba thành phần nền tảng: **vị từ**, **đối số** và **miền diễn giải**. Chúng là cơ sở để học lượng từ, quan hệ, hàm và cách viết đặc tả toán học cho chương trình.

## 1. Từ mệnh đề cụ thể đến điều kiện có biến

Câu:

> Số `7` lớn hơn `3`.

là một mệnh đề đúng.

Câu:

> `x` lớn hơn `3`.

chứa một biến chưa được xác định. Với `x=7`, nó đúng; với `x=2`, nó sai.

Ta đặt tên:

\[
P(x):\quad x>3.
\]

`P` là ký hiệu vị từ, còn `x` là đối số đang được biểu diễn bằng một biến.

Nếu miền đang xét là các số nguyên:

\[
P(7)=\text{Đúng},
\qquad
P(2)=\text{Sai}.
\]

Ký hiệu “`P(7)=Đúng`” ở đây diễn đạt giá trị chân trị của điều kiện sau khi thay đối số cụ thể. Cũng có thể nói ngắn gọn “`P(7)` đúng”.

### 1.1. Công thức mở và mệnh đề đóng

Một biểu thức như `P(x)` thường được gọi là công thức mở khi `x` vẫn là biến tự do. Giá trị của nó được đánh giá theo cách gán giá trị cho `x`.

Để có một phát biểu không còn phụ thuộc biến tự do, ta có thể:

- Thay biến bằng một đối tượng cụ thể, chẳng hạn `P(7)`.
- Dùng lượng từ để nói về biến, chẳng hạn “với mọi số nguyên `x`, `P(x)`”.

Lượng từ sẽ được học kỹ ở các bài tiếp theo. Điều cần hiểu ở đây là công thức có biến và phát biểu về một đối tượng đã xác định không ở cùng mức.

Một công thức mở có thể đúng với mọi cách gán, chẳng hạn `x=x`. Điều đó không làm biến tự do biến mất về mặt cú pháp; nó chỉ là một tính chất đặc biệt của công thức.

### 1.2. Biến không tự mang một giá trị cố định

Khi viết `P(x)`, chữ `x` không mặc nhiên là một số cụ thể. Phải có miền và cách gán.

Trong một đoạn lập luận, có thể nói “chọn `x=5`”. Ở đoạn khác, có thể xét `x=−1`. Nếu muốn phát biểu áp dụng cho tất cả, phải nói rõ điều đó bằng ngôn ngữ hoặc lượng từ phù hợp.

## 2. Vị từ là điều kiện được đánh giá trên đối tượng

Một vị từ một đối số trên miền `D` có thể được hiểu như một ánh xạ:

\[
P:D\to\{\text{Đúng},\text{Sai}\}.
\]

Mỗi đối tượng hợp lệ trong `D` được gán một giá trị chân trị.

Ví dụ:

\[
\operatorname{Even}(n):\quad n\text{ là số chẵn},
\qquad n\in\mathbb{Z}.
\]

Khi đó:

\[
\operatorname{Even}(4)\text{ đúng},
\qquad
\operatorname{Even}(5)\text{ sai}.
\]

Cách nhìn Boolean này hữu ích khi liên hệ với chương trình. Trong cách trình bày hình thức của logic vị từ, vị từ cũng thường được diễn giải bằng một quan hệ, tức tập những bộ đối số làm nó đúng.

### 2.1. Tên vị từ không phải toàn bộ định nghĩa

Tên như `Valid(x)`, `Ready(x)` hoặc `Safe(x)` chỉ gợi ý ý nghĩa. Chúng chưa cho biết chính xác điều kiện nào được kiểm tra.

Ví dụ, “mã hợp lệ” có thể có các nghĩa:

- Đúng định dạng.
- Đã tồn tại trong hệ thống.
- Chưa bị thu hồi.
- Được phép sử dụng trong ngữ cảnh hiện tại.

Muốn lập luận, phải định nghĩa tiêu chí. Không nên thay đổi ngầm ý nghĩa của `Valid` giữa các bước.

### 2.2. Vị từ ghép cũng là một điều kiện

Nếu `A(x)` và `B(x)` đã có nghĩa, ta có thể tạo:

\[
C(x):=A(x)\land\neg B(x).
\]

Ví dụ:

- `Active(u)`: tài khoản `u` đang hoạt động.
- `Blocked(u)`: tài khoản `u` bị chặn.

Định nghĩa:

\[
\operatorname{Eligible}(u)
:=
\operatorname{Active}(u)\land\neg\operatorname{Blocked}(u).
\]

Sau khi gán một người dùng cụ thể cho `u`, các vị từ thành phần có giá trị đúng sai và công thức ghép được tính bằng các phép nối mệnh đề đã học.

Logic vị từ mở rộng khả năng nói về đối tượng; nó vẫn dùng các phép nối của logic mệnh đề.

## 3. Đối số và số ngôi của vị từ

Vị từ có thể nhận nhiều đối số.

| Số đối số | Tên gọi | Ví dụ |
|---:|---|---|
| 1 | Một ngôi | `Even(n)` |
| 2 | Hai ngôi | `CanRead(u,d)` |
| 3 | Ba ngôi | `Between(x,a,b)` |

Số đối số còn được gọi là số ngôi hoặc arity.

Một cách định nghĩa vị từ ba ngôi là:

\[
\operatorname{Between}(x,a,b)
:\quad a\le x\le b,
\qquad x,a,b\in\mathbb{R}.
\]

Ở đây, đối số thứ nhất là giá trị cần kiểm tra, đối số thứ hai là cận dưới, đối số thứ ba là cận trên.

### 3.1. Thứ tự đối số là một phần của ý nghĩa

Với:

\[
\operatorname{Less}(x,y):\quad x<y,
\]

ta có:

\[
\operatorname{Less}(2,5)\text{ đúng},
\qquad
\operatorname{Less}(5,2)\text{ sai}.
\]

Không thể đổi vị trí đối số rồi giữ nguyên kết quả, trừ khi vị từ có tính chất đối xứng tương ứng.

Tương tự, `CanRead(user,document)` không cùng nghĩa với `CanRead(document,user)`. Trong một mô hình phân loại người dùng và tài liệu thành các miền khác nhau, cách viết thứ hai còn có thể sai loại đối số.

### 3.2. Số ngôi không phải số biến phân biệt xuất hiện

Vị từ `R(x,y)` có hai ngôi. Biểu thức:

\[
R(x,x)
\]

vẫn là một lần dùng vị từ hai ngôi: có hai vị trí đối số, cả hai cùng nhận giá trị của `x`.

Ngược lại:

\[
R(x,y)\land R(y,z)
\]

chứa ba biến khác nhau, nhưng từng lần dùng `R` vẫn có hai đối số.

Phân biệt này quan trọng khi đọc các quan hệ như “bằng nhau”, “kết nối với” hoặc “đứng trước”.

### 3.3. Cố định một đối số tạo ra điều kiện mới

Nếu đã có `CanRead(u,d)` và chọn một tài liệu cố định `d₀`, thì:

\[
Q(u):=\operatorname{CanRead}(u,d_0)
\]

là một vị từ một đối số về người dùng.

Vị từ gốc `CanRead` vẫn có hai ngôi. Ta chỉ định nghĩa một điều kiện mới bằng cách cố định vị trí đối số thứ hai.

Tương tự, cố định người dùng `u₀` sẽ tạo điều kiện một đối số trên các tài liệu:

\[
T(d):=\operatorname{CanRead}(u_0,d).
\]

Hai cách cố định trả lời hai câu hỏi khác nhau.

## 4. Miền xác định những đối tượng được phép xét

Miền diễn giải, hay miền đối tượng, là tập các đối tượng mà biến có thể nhận giá trị.

Với `P(x): x²<4`, ta có thể chọn:

- `D=ℤ`: các số nguyên.
- `D=ℝ`: các số thực.

Điều kiện nhìn giống nhau, nhưng những đối tượng thỏa điều kiện khác nhau:

\[
\{x\in\mathbb{Z}\mid x^2<4\}
=
\{-1,0,1\},
\]

còn:

\[
\{x\in\mathbb{R}\mid x^2<4\}
=
(-2,2).
\]

Trên số thực, các giá trị như `0.5` hoặc `−1.7` cũng được xét. Trên số nguyên, chúng không phải đầu vào thuộc miền.

### 4.1. Miền không phải một ghi chú có thể bỏ qua

Câu “có một `x` thỏa `x²=2`” đúng trên số thực và sai trên số nguyên.

Câu “mọi `x` đều không âm” đúng nếu miền là các số thực không âm, nhưng sai nếu miền là toàn bộ số thực.

Khi gặp một biến, hãy hỏi ngay: biến này chạy trên tập nào?

### 4.2. Không nhầm ngoài miền với làm vị từ sai

Giả sử `Even` chỉ được định nghĩa trên số nguyên. Khi đó:

\[
\operatorname{Even}(3)
\]

là một phát biểu sai.

Nhưng việc đưa chuỗi `"hello"` vào `Even` không phải tự động là một trường hợp sai trong cùng mô hình. Đối tượng ấy nằm ngoài miền đã định.

Một chương trình thực tế có thể chủ động trả về `false`, báo lỗi hoặc từ chối đầu vào ngoài miền. Đó là quyết định thiết kế bổ sung, cần được đặc tả.

### 4.3. Những miền thường gặp trong khoa học máy tính

| Biến | Miền có thể chọn |
|---|---|
| Chỉ số mảng | Các số nguyên `i` thỏa `0≤i<n` |
| Mã tài khoản | Tập chuỗi theo định dạng đã quy định |
| Trạng thái giao thức | Một tập hữu hạn như `{Idle,Waiting,Done}` |
| Đỉnh đồ thị | Tập đỉnh `V` |
| Chuỗi ký tự | Các chuỗi hữu hạn trên một bảng chữ cái |
| Thời lượng | Các số thực không âm trong mô hình lý tưởng |
| Người dùng | Tập tài khoản thuộc phạm vi hệ thống |

Miền nên được chọn theo câu hỏi. “Mọi người dùng” có thể là mọi tài khoản hiện có, chỉ tài khoản hoạt động hoặc mọi tài khoản từng được tạo. Các miền đó cho những phát biểu khác nhau.

## 5. Diễn giải không chỉ là chọn miền

Để đánh giá một công thức, thường cần biết thêm ký hiệu nào chỉ đối tượng nào, hàm nào và quan hệ nào.

Một cách diễn giải cung cấp:

1. Miền đối tượng.
2. Ý nghĩa của các ký hiệu hằng, nếu có.
3. Ý nghĩa của các ký hiệu hàm, nếu có.
4. Quan hệ được gán cho các ký hiệu vị từ.

Ví dụ, chỉ nhìn:

\[
R(a,b)
\]

chưa đủ để biết đúng hay sai. Cần biết `a,b` chỉ những đối tượng nào và `R` là quan hệ gì.

### 5.1. Cùng miền, khác quan hệ

Chọn miền:

\[
D=\{0,1,2\},
\]

và hiểu các ký hiệu `0,1,2` là những số tương ứng.

Cách diễn giải thứ nhất cho `R` là quan hệ nhỏ hơn:

\[
R_1=\{(0,1),(0,2),(1,2)\}.
\]

Cách diễn giải thứ hai cho `R` là quan hệ cùng giá trị:

\[
R_2=\{(0,0),(1,1),(2,2)\}.
\]

Khi đó, `R(0,1)` đúng trong cách thứ nhất và sai trong cách thứ hai.

Miền giống nhau không bảo đảm công thức có cùng chân trị nếu ký hiệu quan hệ được hiểu khác nhau.

### 5.2. Ví dụ tên quan hệ dễ gây hiểu nhầm

Trong đồ thị `A → B → C`, từ “kết nối” có thể được hiểu là:

- Có cạnh trực tiếp.
- Có đường đi qua một hoặc nhiều cạnh.

Theo nghĩa cạnh trực tiếp, quan hệ giữa `A` và `C` sai nếu không có cạnh `A → C`. Theo nghĩa có đường đi, nó đúng.

Cần định nghĩa vị từ như `HasEdge(x,y)` hay `Reachable(x,y)`, thay vì dùng một từ mơ hồ rồi đổi nghĩa trong lập luận.

### 5.3. Dấu bằng có vai trò đặc biệt

Nếu ngôn ngữ logic có dấu bằng với cách hiểu thông thường, `x=y` nói hai đối số chỉ cùng một đối tượng.

Nếu muốn nói “cùng độ dài” hoặc “cùng quyền”, hãy định nghĩa vị từ riêng như `SameLength(x,y)` hoặc `SamePermissions(x,y)`. Không nên dùng dấu bằng cho một tiêu chí yếu hơn rồi suy luận như hai đối tượng là một.

## 6. Vị từ và quan hệ: hai cách nhìn cùng thông tin

Với vị từ một ngôi `P` trên `D`, tập những đối tượng làm nó đúng là:

\[
S_P=\{x\in D\mid P(x)\}.
\]

Khi đó:

\[
P(x)\text{ đúng}
\Leftrightarrow
x\in S_P.
\]

Ví dụ, vị từ chẵn trên số nguyên tương ứng với tập số nguyên chẵn.

Với vị từ hai ngôi `R` trên một miền `D), ta có thể diễn giải nó bằng tập:

\[
R\subseteq D\times D.
\]

Vị từ đúng trên `a,b` khi và chỉ khi cặp có thứ tự `(a,b)` thuộc quan hệ.

Với `n` đối số, cách nhìn tương tự dùng các bộ `n` phần tử.

### 6.1. Có thể có các miền đối số khác nhau

Với quyền đọc, đối số thứ nhất là người dùng, đối số thứ hai là tài liệu. Ta có thể mô hình hóa:

\[
\operatorname{CanRead}:U\times T
\to\{\text{Đúng},\text{Sai}\},
\]

trong đó `U` là tập người dùng và `T` là tập tài liệu.

Quan hệ tương ứng là một tập con của `U × T`.

Đây là cách trình bày theo các loại đối tượng. Trong những cách xây dựng logic hình thức khác, có thể dùng một miền chung và những vị từ phân loại. Ở bài học này, việc ghi miền từng đối số giúp tránh nhầm loại.

### 6.2. Không cần lưu toàn bộ bảng để hiểu vị từ

Một vị từ có thể được định nghĩa bằng:

- Một công thức số học.
- Một bảng hữu hạn.
- Tập các bộ đối số làm nó đúng.
- Một quy tắc dựa trên những vị từ khác.

Trên miền vô hạn, việc liệt kê tất cả trường hợp thường không thể làm trực tiếp. Định nghĩa bằng công thức cho phép mô tả toàn bộ điều kiện mà không cần liệt kê.

## 7. Ví dụ đầy đủ: vị từ quyền đọc tài liệu

Giả sử:

\[
U=\{\text{An},\text{Bình}\},
\]

\[
T=\{\text{Spec},\text{Notes}\}.
\]

Định nghĩa quan hệ quyền đọc:

\[
R=
\{
(\text{An},\text{Spec}),
(\text{An},\text{Notes}),
(\text{Bình},\text{Notes})
\}.
\]

Vị từ:

\[
\operatorname{CanRead}(u,d)
\Leftrightarrow
(u,d)\in R.
\]

Bảng giá trị:

| Người dùng | Tài liệu | `CanRead` |
|---|---|---|
| An | Spec | Đúng |
| An | Notes | Đúng |
| Bình | Spec | Sai |
| Bình | Notes | Đúng |

### 7.1. Đối số cụ thể cho mệnh đề cụ thể

\[
\operatorname{CanRead}(\text{Bình},\text{Spec})
\]

là một mệnh đề sai theo cách diễn giải đã cho.

Còn:

\[
\operatorname{CanRead}(u,\text{Spec})
\]

là điều kiện về người dùng `u`. Nó đúng khi gán `u=An` và sai khi gán `u=Bình`.

### 7.2. Cách gán biến và cách diễn giải có vai trò khác nhau

Giữ nguyên miền và quan hệ `R`, thay cách gán `u` có thể làm giá trị công thức thay đổi.

Ngược lại, giữ nguyên `u=Bình`, `d=Spec`, nhưng thay quan hệ quyền bằng cách cấp thêm quyền cho Bình, giá trị cũng có thể thay đổi.

Hai tình huống khác nhau:

- **Cách gán:** biến đang chỉ đối tượng nào trong một cách diễn giải đã có.
- **Cách diễn giải:** các ký hiệu và quan hệ được hiểu thế nào.

Khi chứng minh một phát biểu, cần biết yếu tố nào đang cố định và yếu tố nào được phép thay đổi.

### 7.3. Ghép với trạng thái tài khoản

Thêm vị từ:

\[
\operatorname{Active}:U\to\{\text{Đúng},\text{Sai}\}.
\]

Có thể định nghĩa điều kiện truy cập:

\[
\operatorname{Allowed}(u,d)
:=
\operatorname{Active}(u)\land\operatorname{CanRead}(u,d).
\]

Người dùng có quyền trong bảng nhưng tài khoản không hoạt động sẽ không thỏa `Allowed`.

Nếu chỉ kiểm tra `CanRead`, ta chưa thực hiện điều kiện `Allowed`. Các tên gần nhau không làm hai vị từ tự động tương đương.

### 7.4. Từ mô hình sang kiểm tra đầu vào

Trước khi đánh giá `Allowed(u,d)`, một chương trình có thể cần xác nhận:

- `u` là một tài khoản được biết trong miền `U`.
- `d` là một tài liệu trong miền `T`.
- Các trạng thái dùng để đánh giá thuộc cùng một ảnh chụp dữ liệu phù hợp.

Mô hình hiện tại là một trạng thái xác định. Nếu quyền thay đổi theo thời gian, cần mô tả thêm thời điểm hoặc trạng thái đang dùng, thay vì coi bảng quyền là cố định trong mọi hoàn cảnh.

## 8. Phân biệt vị từ với hàm trả về đối tượng

Một hàm thông thường như:

\[
f:\mathbb{Z}\to\mathbb{Z},
\qquad f(n)=n+1
\]

trả về một số nguyên.

Vị từ:

\[
P(n):\quad n>0
\]

trả về một giá trị chân trị theo cách nhìn Boolean.

Có thể dùng giá trị của hàm làm đối số cho vị từ:

\[
P(f(n)).
\]

Với định nghĩa trên:

\[
P(f(n))
\quad\text{có nghĩa là}\quad
n+1>0.
\]

### 8.1. Hạng thức khác công thức

Trong cách đọc hình thức:

- `n`, `3`, `f(n)` là những biểu thức chỉ đối tượng, thường gọi là hạng thức.
- `P(n)`, `f(n)>3`, `R(n,3)` là công thức có thể được đánh giá đúng sai.

Không nên ghép tùy ý một số và một mệnh đề bằng phép hội. Biểu thức `f(n) ∧ P(n)` không phù hợp nếu `f(n)` là số nguyên chứ không phải giá trị chân trị.

Cần một điều kiện về giá trị đó, chẳng hạn:

\[
(f(n)>3)\land P(n).
\]

### 8.2. Một hàm kiểm tra trong chương trình chưa chắc đã là vị từ toàn phần

Một hàm thực tế có thể báo lỗi, không kết thúc hoặc chỉ chấp nhận một phần đầu vào. Mô hình vị từ hai giá trị cần nêu rõ trên miền nào điều kiện được xác định.

Ví dụ, muốn dùng:

\[
P(x):\quad\frac1x>0,
\]

có thể chọn miền:

\[
D=\mathbb{R}\setminus\{0\}.
\]

Nếu muốn xét cả `x=0`, cần định nghĩa bổ sung để điều kiện có giá trị ở đó, hoặc chọn một mô hình khác phù hợp. Không được mặc nhiên xem phép chia cho không là một mệnh đề sai.

Đây là lý do miền và điều kiện hợp lệ phải được xác định trước khi lập luận bằng đúng/sai.

## 9. Từ vị từ đến phát biểu có lượng từ

Sau khi có vị từ, ta có thể nói về cả miền:

\[
\forall x\in D,\quad P(x)
\]

nghĩa là mọi đối tượng trong `D` đều thỏa `P`.

\[
\exists x\in D,\quad P(x)
\]

nghĩa là có ít nhất một đối tượng trong `D` thỏa `P`.

Với mô hình quyền đọc ở trên:

\[
\exists u\in U:\quad
\operatorname{CanRead}(u,\text{Spec})
\]

đúng vì An là một người dùng thỏa điều kiện.

Nhưng:

\[
\forall u\in U,\quad
\operatorname{CanRead}(u,\text{Spec})
\]

sai vì Bình không có quyền đọc Spec.

Hai công thức dùng cùng vị từ và cùng tài liệu nhưng nói những điều khác nhau do lượng từ. Muốn đọc lượng từ chính xác, trước hết phải biết đối số, miền và ý nghĩa vị từ.

## 10. Quy trình xây dựng một vị từ từ yêu cầu

### Bước 1 — Xác định câu hỏi đúng/sai

Ví dụ: “Người dùng này có được đọc tài liệu này không?”. Nếu đầu ra cần là số tiền, đường đi hoặc một danh sách, có thể cần một hàm hoặc bài toán khác; vị từ có thể dùng để kiểm tra tính hợp lệ của đầu ra đó.

### Bước 2 — Liệt kê đối số

Những yếu tố nào cần thay đổi độc lập? Với quyền đọc, tối thiểu có người dùng và tài liệu. Nếu trạng thái theo thời gian là một phần câu hỏi, có thể cần thêm đối số trạng thái hoặc thời điểm.

### Bước 3 — Chọn miền cho từng đối số

Không chỉ ghi “một giá trị”. Hãy ghi số nguyên, người dùng hiện có, tài liệu hiện có hay một loại đối tượng cụ thể.

### Bước 4 — Định nghĩa điều kiện

Dùng công thức, tập các bộ đối số hoặc những vị từ đã định nghĩa. Không dừng ở tên gợi ý như `Valid` mà thiếu tiêu chí.

### Bước 5 — Kiểm tra các trường hợp

Chuẩn bị ít nhất một bộ đối số làm vị từ đúng, một bộ làm nó sai và một trường hợp biên nếu có.

### Bước 6 — Phân biệt sai với không thuộc phạm vi

Đầu vào ngoài miền cần được xử lý theo đặc tả bổ sung, không tự xem là một hàng sai của bảng vị từ.

### Bước 7 — Kiểm tra sự nhất quán của cách diễn giải

Trong cùng một lập luận, một ký hiệu phải giữ nguyên ý nghĩa trừ khi thông báo rõ việc đổi mô hình.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| `P(x)` luôn là một mệnh đề đã có chân trị cố định | Thường cần cách gán cho biến tự do hoặc lượng từ |
| Tên `Valid` đã đủ làm định nghĩa | Cần tiêu chí chính xác và miền áp dụng |
| Vị từ chỉ có thể nhận một đối số | Có thể có nhiều đối số, với vai trò và miền khác nhau |
| Đổi thứ tự đối số không ảnh hưởng | Thứ tự là một phần của ý nghĩa vị từ |
| Hai vị trí cùng dùng `x` thì vị từ còn một ngôi | Số ngôi đếm vị trí đối số của ký hiệu, không đếm tên biến phân biệt |
| Ngoài miền nghĩa là sai | Có thể là không được định nghĩa trong mô hình |
| Miền giống nhau thì công thức có cùng giá trị | Còn phụ thuộc cách diễn giải các ký hiệu |
| Hàm trả về số cũng có thể ghép trực tiếp bằng hội | Cần chuyển thành một điều kiện đúng/sai phù hợp |
| Bảng quyền hiện tại mô tả mọi thời điểm | Phải thêm thời điểm hoặc trạng thái nếu dữ liệu thay đổi |
| Một vài ví dụ xác định đầy đủ vị từ trên miền vô hạn | Cần một định nghĩa bao phủ toàn miền |

## 12. Bài tập tự kiểm tra

### Bài 1 — Đánh giá vị từ

Cho `P(n): n²<10` trên số nguyên. Tính giá trị của `P(3)`, `P(4)`, `P(−3)`.

**Gợi ý trả lời:** lần lượt đúng, sai, đúng.

### Bài 2 — Miền làm thay đổi câu hỏi

Với `P(x): x²=2`, có đối tượng thỏa `P` trên số nguyên không? Trên số thực thì sao?

**Gợi ý trả lời:** không có trên số nguyên; có trên số thực, chẳng hạn `√2`.

### Bài 3 — Thứ tự đối số

Cho `R(x,y): x<y` trên số nguyên. `R(2,5)` và `R(5,2)` có giống giá trị không?

**Gợi ý trả lời:** không. Biểu thức thứ nhất đúng, biểu thức thứ hai sai.

### Bài 4 — Số ngôi

Nếu `R` là vị từ hai ngôi, `R(x,x)` có làm `R` trở thành vị từ một ngôi không?

**Gợi ý trả lời:** không. `R` vẫn có hai vị trí đối số. Công thức `R(x,x)` chỉ dùng một biến tự do cho cả hai vị trí.

### Bài 5 — Sai hay ngoài miền?

Vị từ `Even` chỉ định nghĩa trên số nguyên. `Even(3)` và lời gọi với đối số là một tài liệu khác nhau thế nào?

**Gợi ý trả lời:** `Even(3)` là một trường hợp sai trong miền. Tài liệu không thuộc miền số nguyên nên cần được xem là đầu vào ngoài phạm vi, trừ khi mô hình được mở rộng rõ ràng.

### Bài 6 — Quan hệ và vị từ

Cho miền `D={a,b}` và quan hệ `R={(a,b)}`. Những biểu thức nào đúng trong `R(a,a)`, `R(a,b)`, `R(b,a)`?

**Gợi ý trả lời:** chỉ `R(a,b)` đúng.

### Bài 7 — Cố định đối số

Với `CanRead(u,d)`, biểu thức `Q(u):=CanRead(u,Spec)` là điều kiện trên loại đối tượng nào?

**Gợi ý trả lời:** người dùng. Tài liệu Spec đã được cố định.

### Bài 8 — Hàm và vị từ

Cho `f(n)=n+2` và `P(x): x>5`. `P(f(4))` có nghĩa gì và có giá trị nào?

**Gợi ý trả lời:** kiểm tra `4+2>5`, nên đúng.

### Bài 9 — Diễn giải còn thiếu

Chỉ có công thức `Connected(a,b)`, chưa có định nghĩa “kết nối”. Vì sao chưa thể kết luận đúng sai chỉ từ tên?

**Gợi ý trả lời:** cần biết miền, các đối tượng được gọi là `a,b` và quan hệ “kết nối” là có cạnh trực tiếp, có đường đi hay một tiêu chí khác.

## 13. Nền tảng cho những phát biểu tổng quát

Vị từ đặt điều kiện lên những đối tượng. Đối số xác định đối tượng nào được đưa vào từng vị trí. Miền giới hạn các đối tượng hợp lệ, còn cách diễn giải cho biết những ký hiệu thực sự có nghĩa gì.

Khi các thành phần đó đã rõ, lượng từ có thể mở rộng từ “đối tượng này thỏa điều kiện” sang “mọi đối tượng” hoặc “có ít nhất một đối tượng”. Cùng nền tảng này cũng giúp định nghĩa quan hệ, đọc hàm, viết đặc tả và bắt đầu chứng minh những tính chất của thuật toán.
