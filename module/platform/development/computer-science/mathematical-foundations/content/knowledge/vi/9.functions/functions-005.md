# Hợp thành hàm và điều kiện xác định

Một phép biến đổi dữ liệu thường gồm nhiều bước: xử lý đầu vào bằng một hàm, rồi đưa kết quả đó vào một hàm khác. Hợp thành hàm mô tả chính quy trình này.

Điểm cần kiểm tra là đầu ra của bước trước có thuộc miền xác định của bước sau không. Một công thức ghép nhìn có vẻ hợp lệ vẫn có thể không xác định tại một số đầu vào, và phép rút gọn đại số có thể che mất những điểm bị loại ban đầu.

Bài học thuộc chương **Hàm số**, tập trung vào thứ tự hợp thành, miền xác định và cách giữ các điều kiện nhất quán khi xây một chuỗi phép biến đổi.

## 1. Định nghĩa hợp thành

Cho:

\[
f:A\rightarrow B,
\qquad g:B\rightarrow C.
\]

Hợp thành của \(g\) sau \(f\), ký hiệu \(g\circ f\), là hàm:

\[
g\circ f:A\rightarrow C,
\]

được định nghĩa bởi:

\[
\boxed{(g\circ f)(x)=g(f(x)).}
\]

Trình tự là:

\[
x\xmapsto{f}f(x)\xmapsto{g}g(f(x)).
\]

Hàm ở phía phải của ký hiệu hợp thành được áp dụng trước. Đọc \(g\circ f\) là “\(g\) hợp với \(f\)” hoặc “áp dụng \(f\), rồi áp dụng \(g\)”, với thứ tự đã nói rõ.

```mermaid
flowchart LR
    A[Miền A] -->|f| B[Miền trung gian B]
    B -->|g| C[Đối miền C]
    A -. g hợp sau f .-> C
```

Khai báo \(f:A\rightarrow B\) bảo đảm \(f(x)\in B\), còn \(B\) là miền của \(g\). Vì vậy hợp thành trong khuôn này được xác định với mọi \(x\in A\).

## 2. Ví dụ đầu tiên và thứ tự thực hiện

Trên \(\mathbb R\), cho:

\[
f(x)=x+1,
\qquad g(x)=x^2.
\]

Khi đó:

\[
(g\circ f)(x)=g(x+1)=(x+1)^2.
\]

Nếu đổi thứ tự:

\[
(f\circ g)(x)=f(x^2)=x^2+1.
\]

Hai hàm khác nhau. Tại \(x=1\):

\[
(g\circ f)(1)=4,
\qquad(f\circ g)(1)=2.
\]

Do đó phép hợp thành nói chung không giao hoán:

\[
g\circ f\ne f\circ g.
\]

Trong một bài cụ thể, hai thứ tự có thể tình cờ cho cùng hàm, nhưng cần kiểm tra thay vì giả sử.

Hợp thành cũng không phải phép nhân giá trị. Biểu thức \(g(f(x))\) không có nghĩa \(g(x)\cdot f(x)\).

## 3. Điều kiện xác định tổng quát

Giả sử:

\[
f:A\rightarrow B,
\qquad g:D\rightarrow C.
\]

Hai miền trung gian \(B,D\) không được giả sử khớp nhau. Để tính \(g(f(x))\), cần:

1. \(x\in A\), để \(f(x)\) có nghĩa.
2. \(f(x)\in D\), để đưa kết quả đó vào \(g\).

Vì vậy tập đầu vào dùng được là:

\[
\boxed{E=\{x\in A:f(x)\in D\}.}
\]

Trên \(E\), quy tắc \(x\mapsto g(f(x))\) cho một hàm đến \(C\).

Nếu muốn hợp thành xác định trên **toàn bộ \(A\)**, cần và đủ:

\[
\boxed{f(A)\subseteq D.}
\]

Điều kiện \(B\subseteq D\) là một cách đủ để bảo đảm điều đó, vì \(f(A)\subseteq B\). Nhưng nó mạnh hơn mức thực sự cần ở các giá trị đạt được.

Nếu một quy ước khai báo yêu cầu miền trung gian khớp trực tiếp, khi \(f(A)\subseteq D\) ta có thể ghi lại cùng quy tắc \(f\) với đối miền phù hợp trong \(D\), rồi hợp thành theo khuôn ở phần đầu.

### Một cách viết theo miền của biểu thức

Khi \(f,g\) được cho bằng công thức trên các miền riêng, thường viết:

\[
\operatorname{Dom}(g\circ f)
=
\{x\in\operatorname{Dom}(f):f(x)\in\operatorname{Dom}(g)\}.
\]

Đây là công thức quan trọng để tìm điều kiện xác định. Không được chỉ lấy giao hai miền như thể cả hai hàm cùng nhận trực tiếp \(x\).

## 4. Ví dụ hữu hạn: Chỉ một phần miền đi qua được hai bước

Cho:

\[
A=\{a,b,c\},
\qquad f(a)=1,\ f(b)=3,\ f(c)=2.
\]

Hàm \(g\) chỉ được định nghĩa trên \(D=\{1,2\}\), với:

\[
g(1)=đỏ,
\qquad g(2)=xanh.
\]

Ta có:

| x | f(x) | Có thuộc miền g? | g(f(x)) |
|---|---|---|---|
| a | 1 | Có | đỏ |
| b | 3 | Không | Chưa được định nghĩa |
| c | 2 | Có | xanh |

Tập đầu vào hợp lệ là:

\[
E=\{a,c\}.
\]

Quy tắc hợp thành là một hàm từ \(E\) đến \(\{đỏ,xanh\}\). Nó chưa là hàm toàn phần trên \(A\), vì đầu vào \(b\) tạo giá trị trung gian nằm ngoài miền của \(g\).

Không thể gán tùy ý một màu cho \(b\) rồi coi đó là kết quả của cùng hợp thành. Việc bổ sung hành vi cho trường hợp này tạo một định nghĩa mới.

## 5. Ảnh của hàm trong quyết định khả năng hợp thành

Xét:

\[
f:\mathbb R\rightarrow\mathbb R,
\qquad f(x)=x^2,
\]

\[
g:[0,+\infty)\rightarrow\mathbb R,
\qquad g(y)=\sqrt y.
\]

Dù đối miền đã ghi của \(f\) là \(\mathbb R\), tập ảnh thực sự là:

\[
f(\mathbb R)=[0,+\infty).
\]

Tập ảnh nằm trong miền của \(g\), nên \(g(f(x))\) được xác định với mọi \(x\in\mathbb R\). Ta có thể viết cùng hàm bình phương với đối miền \([0,+\infty)\) để làm miền trung gian khớp rõ ràng.

Kết quả:

\[
(g\circ f)(x)=\sqrt{x^2}=|x|.
\]

Không được rút thành \(x\) trên toàn \(\mathbb R\). Ví dụ, tại \(x=-2\), kết quả là 2.

Theo chiều ngược, với \(x\ge0\):

\[
(f\circ g)(x)=(\sqrt x)^2=x.
\]

Hai thứ tự có cả miền đầu vào lẫn biểu thức kết quả khác nhau. Dấu căn bậc hai thực chỉ căn không âm, nên “bình phương rồi lấy căn” không khôi phục dấu ban đầu.

## 6. Ví dụ: Căn và phân thức theo hai thứ tự

Cho:

\[
f:[0,+\infty)\rightarrow\mathbb R,
\qquad f(x)=\sqrt x,
\]

\[
g:\mathbb R\setminus\{1\}\rightarrow\mathbb R,
\qquad g(y)=\frac1{y-1}.
\]

### 6.1. Tính g sau f

Biểu thức là:

\[
(g\circ f)(x)=\frac1{\sqrt x-1}.
\]

Điều kiện:

\[
x\ge0
\]

để \(f(x)\) có nghĩa, và:

\[
\sqrt x\ne1
\]

để kết quả trung gian thuộc miền \(g\). Do \(x\ge0\), điều kiện sau tương đương \(x\ne1\).

Vậy:

\[
\operatorname{Dom}(g\circ f)
=[0,+\infty)\setminus\{1\}.
\]

### 6.2. Tính f sau g

Biểu thức là:

\[
(f\circ g)(x)=\sqrt{\frac1{x-1}}.
\]

Trước hết cần \(x\ne1\). Sau đó giá trị \(1/(x-1)\) phải không âm:

\[
\frac1{x-1}\ge0.
\]

Tử số dương và phân thức không thể bằng 0, nên điều kiện tương đương \(x>1\).

Vậy:

\[
\operatorname{Dom}(f\circ g)=(1,+\infty).
\]

Chỉ đổi thứ tự hai hàm đã tạo hai miền hợp thành khác nhau. Lấy giao đơn giản \([0,+\infty)\cap(\mathbb R\setminus\{1\})\) sẽ không cho miền đúng của chiều thứ hai, vì hàm ngoài nhận \(g(x)\), không nhận trực tiếp \(x\).

## 7. Rút gọn công thức không xóa điều kiện ban đầu

Cho:

\[
f:\mathbb R\setminus\{1\}\rightarrow\mathbb R,
\qquad f(x)=\frac{x^2-1}{x-1},
\]

\[
g:[2,+\infty)\rightarrow\mathbb R,
\qquad g(y)=\sqrt{y-2}.
\]

Để hợp thành, cần:

\[
x\ne1,
\qquad \frac{x^2-1}{x-1}\ge2.
\]

Trên miền \(x\ne1\), có:

\[
\frac{x^2-1}{x-1}=x+1.
\]

Điều kiện trở thành \(x+1\ge2\), tức \(x\ge1\), đồng thời vẫn phải giữ \(x\ne1\). Do đó miền đúng là:

\[
E=(1,+\infty).
\]

Trên miền đó:

\[
(g\circ f)(x)=\sqrt{x-1}.
\]

Biểu thức rút gọn \(\sqrt{x-1}\) tự nó có miền tự nhiên \([1,+\infty)\), nhưng hợp thành ban đầu không được định nghĩa tại 1 vì \(f(1)\) không tồn tại.

Có thể định nghĩa một hàm mới mở rộng kết quả đến \(x=1\), nhưng đó là một bước định nghĩa thêm. Hai hàm có cùng biểu thức trên phần miền chung chưa nhất thiết có cùng miền xác định.

## 8. Hợp thành ba hàm

Với các khai báo khớp miền:

\[
f:A\rightarrow B,
\quad g:B\rightarrow C,
\quad h:C\rightarrow D,
\]

có thể tính:

\[
(h\circ g\circ f)(x)=h(g(f(x))).
\]

Nếu các miền riêng không khớp sẵn, kiểm tra theo thứ tự:

1. \(x\) thuộc miền của \(f\).
2. \(f(x)\) thuộc miền của \(g\).
3. Sau khi \(g(f(x))\) đã có nghĩa, giá trị đó thuộc miền của \(h\).

### Ví dụ

Cho:

\[
f(x)=x-2\quad(x\in\mathbb R),
\]

\[
g(y)=\sqrt y\quad(y\ge0),
\]

\[
h(z)=\frac1{z-1}\quad(z\ne1).
\]

Biểu thức cuối là:

\[
\frac1{\sqrt{x-2}-1}.
\]

Điều kiện từ căn là \(x\ge2\). Điều kiện từ mẫu là \(\sqrt{x-2}\ne1\), tương đương \(x\ne3\) trong miền đang xét.

Vậy miền hợp thành là:

\[
[2,+\infty)\setminus\{3\}.
\]

Mỗi bước tạo thêm một nghĩa vụ về giá trị trung gian. Chỉ kiểm tra biểu thức đầu và biểu thức cuối theo cách tách rời có thể bỏ sót điều kiện của bước giữa.

## 9. Tính kết hợp

Trong chuỗi khai báo khớp miền, phép hợp thành có tính kết hợp:

\[
\boxed{h\circ(g\circ f)=(h\circ g)\circ f.}
\]

Với \(x\in A\):

\[
\begin{aligned}
\bigl(h\circ(g\circ f)\bigr)(x)
&=h((g\circ f)(x))\\
&=h(g(f(x)))\\
&=(h\circ g)(f(x))\\
&=\bigl((h\circ g)\circ f\bigr)(x).
\end{aligned}
\]

Cả hai phía có cùng miền, đối miền và giá trị tại mọi đầu vào, nên bằng nhau.

Tính kết hợp cho phép thay cách đặt ngoặc, không cho phép thay thứ tự thực hiện \(f,g,h\).

Nếu đang dùng các hàm chỉ xác định trên những miền riêng, cả hai cách đặt ngoặc phải giữ đầy đủ cùng các điều kiện trung gian. Theo cách xem hợp thành trên các đầu vào có đủ điều kiện, hai phía đều được xác định đúng khi toàn bộ chuỗi \(f\), rồi \(g\), rồi \(h\) được xác định.

## 10. Hàm đồng nhất và tập ảnh của hợp thành

Hàm đồng nhất trên \(A\) là:

\[
id_A:A\rightarrow A,
\qquad id_A(x)=x.
\]

Với \(f:A\rightarrow B\):

\[
id_B\circ f=f,
\qquad f\circ id_A=f.
\]

Chỉ số \(A,B\) cho biết hàm đồng nhất phải được đặt ở miền nào để hợp thành đúng.

Nếu \(g\circ f\) được xác định trên toàn bộ \(A\), thì:

\[
\boxed{(g\circ f)(A)=g(f(A)).}
\]

Các giá trị trung gian mà \(g\) thực sự nhận là \(f(A)\), không nhất thiết toàn bộ miền của \(g\).

Chẳng hạn, nếu \(f\) chỉ tạo ra các giá trị 1 và 2, hợp thành chỉ sử dụng \(g(1),g(2)\), dù \(g\) còn được định nghĩa ở nhiều điểm khác.

Nếu hợp thành chỉ dùng được trên \(E\subseteq A\), công thức tương ứng là tập ảnh trên \(E\):

\[
(g\circ f)(E)=g(f(E)).
\]

## 11. Miền hợp thành có thể rỗng

Xét:

\[
f:\mathbb R\rightarrow\mathbb R,
\qquad f(x)=x^2+1,
\]

và:

\[
g:(-\infty,0)\rightarrow\mathbb R,
\qquad g(y)=\sqrt{-y}.
\]

Mọi \(f(x)\ge1\), nên không có \(x\in\mathbb R\) nào cho \(f(x)<0\). Vì thế:

\[
E=\{x\in\mathbb R:f(x)\in(-\infty,0)\}=\varnothing.
\]

Không có đầu vào thực nào đi qua được cả hai bước. Theo cách xem quy tắc hợp thành trên miền hợp lệ, ta được hàm có miền rỗng, không phải một hàm toàn phần từ \(\mathbb R\) đến \(\mathbb R\).

Việc từng hàm riêng đều được định nghĩa tốt trên miền của nó chưa bảo đảm có đầu vào đi qua toàn chuỗi.

## 12. Mô hình một chuỗi xử lý dữ liệu

Giả sử:

\[
trim:Strings\rightarrow Strings
\]

loại ký tự trắng ở hai đầu theo quy ước cố định.

Cho \(NumericStrings\) là tập chuỗi biểu diễn số nguyên theo cú pháp đã định nghĩa, và:

\[
parse:NumericStrings\rightarrow\mathbb Z.
\]

Khi đó \(parse\circ trim\) chỉ xác định trên:

\[
E=\{s\in Strings:trim(s)\in NumericStrings\}.
\]

Chuỗi `" 42 "` có thể đi qua hai bước: giá trị trung gian là `"42"`, rồi kết quả là 42. Chuỗi `"hello"` không đáp ứng miền của bước phân tích số nguyên.

Nếu thêm:

\[
reciprocal:\mathbb Z\setminus\{0\}\rightarrow\mathbb Q,
\qquad reciprocal(n)=1/n,
\]

thì cần kiểm tra tiếp kết quả phân tích khác 0. Chuỗi `"0"` đi qua bước phân tích nhưng không đi qua bước lấy nghịch đảo.

Đây là cách phát biểu tiền điều kiện của cả chuỗi từ miền của từng bước. Nếu chương trình phải xử lý mọi chuỗi, có thể định nghĩa thêm kiểu kết quả chứa cả thành công và lỗi, rồi quy định rõ bước sau nhận và chuyển tiếp những giá trị nào. Khi đó miền và đối miền của các hàm đã thay đổi theo thiết kế mới.

## 13. Hợp thành toán học và thứ tự trong chương trình

Ký hiệu \(g(f(x))\) giả sử \(f\) và \(g\) là các quy tắc gán giá trị đã xác định trên các miền tương ứng.

Trong chương trình, một lời gọi có thể thay đổi trạng thái hoặc phụ thuộc dữ liệu ngoài tham số hiển thị. Nếu muốn lập luận bằng hợp thành hàm, cần đưa đủ thông tin trạng thái vào mô hình hoặc bảo đảm những quy tắc gán được dùng đúng với giả thiết.

Ví dụ, nếu bước đầu tạo một giá trị cùng trạng thái mới, bước tiếp theo có thể phải nhận cả hai thông tin đó. Chỉ viết một công thức trên giá trị đầu ra mà bỏ trạng thái bị thay đổi có thể không mô tả đủ quá trình.

Ngoài điều kiện miền, một cài đặt còn cần kết thúc trên đầu vào đã cam kết và thực hiện số học theo mô hình đã chọn. Tính hợp lệ của biểu thức toán học chưa tự chứng minh mọi chi tiết thực thi của code.

## 14. Một quy trình tìm miền xác định

1. **Ghi thứ tự hàm.** Đổi \(g\circ f\) thành \(g(f(x))\) trước khi biến đổi.
2. **Giữ miền của hàm trong.** Điều kiện này không được mất khi rút gọn công thức.
3. **Thay đầu ra vào miền của hàm ngoài.** Nếu miền ngoài là \(D\), viết \(f(x)\in D\).
4. **Giải hệ điều kiện.** Kết hợp căn, mẫu, khoảng và các ràng buộc khác theo đúng miền.
5. **Rút gọn trên miền đã xác định.** Nêu biểu thức cuối cùng cùng miền của nó.
6. **Kiểm tra điểm biên và điểm bị loại.** Đặc biệt các mẫu bằng 0 và các nhánh căn bằng 0.

Nếu có nhiều hàm, lặp việc kiểm tra theo từng giá trị trung gian. Một bảng gồm bước, miền cần thỏa và điều kiện suy ra thường giúp tránh bỏ sót.

## 15. Những lỗi thường gặp

### Đọc ngược thứ tự

\(g\circ f\) áp dụng \(f\) trước. Khi hai thứ tự đều tính được, kết quả vẫn thường khác nhau.

### Lấy giao hai miền đầu vào

Miền của hợp thành không nói rằng \(x\) phải là đầu vào trực tiếp của cả hai hàm. Hàm ngoài nhận \(f(x)\), nên cần \(f(x)\) thuộc miền của nó.

### Bỏ điều kiện sau phép khử

Một biểu thức có mẫu \(x-1\) không tự có giá trị tại 1 sau khi khử được thừa số. Điều kiện ban đầu vẫn cần giữ nếu chưa định nghĩa hàm mở rộng.

### Chỉ nhìn đối miền rộng rồi kết luận không hợp thành được

Đối miền ghi của \(f\) có thể rộng hơn tập ảnh. Nếu ảnh thật sự nằm trong miền của \(g\), toàn bộ giá trị \(g(f(x))\) vẫn được xác định trên miền của \(f\).

### Cho rằng kết hợp nghĩa là giao hoán

Đổi ngoặc trong ba hàm giữ nguyên thứ tự, còn đổi vị trí các hàm thay thứ tự. Đây là hai tính chất khác nhau.

### Đồng nhất các biểu thức rút gọn mà quên miền

Một công thức \(x\) trên \(\mathbb R\setminus\{0\}\) và hàm đồng nhất trên toàn \(\mathbb R\) có miền khác nhau. Khi so sánh hàm, cần giữ khai báo miền và đối miền của bài.

## 16. Bài tập có lời giải

### Bài 1: Hai thứ tự

Trên \(\mathbb R\), cho \(f(x)=2x-1\), \(g(x)=x^2\). Tính hai hợp thành.

**Lời giải:**

\[
(g\circ f)(x)=(2x-1)^2,
\qquad
(f\circ g)(x)=2x^2-1.
\]

Cả hai xác định trên \(\mathbb R\), nhưng nói chung khác nhau.

### Bài 2: Giá trị trung gian luôn hợp lệ

Cho \(f(x)=\sqrt x\) trên \([0,+\infty)\), và \(g(y)=1/(y+1)\) trên \(\mathbb R\setminus\{-1\}\). Tìm miền \(g\circ f\).

**Lời giải:** Cần \(x\ge0\). Khi đó \(\sqrt x\ge0\), nên không thể bằng \(-1\). Không phát sinh điểm loại thêm; miền là \([0,+\infty)\), biểu thức là \(1/(\sqrt x+1)\).

### Bài 3: Công thức bằng x nhưng miền có lỗ

Cho \(f(x)=1/x\) trên \(\mathbb R\setminus\{0\}\). Tìm \(f\circ f\).

**Lời giải:** Đầu tiên cần \(x\ne0\). Khi đó \(1/x\ne0\), nên bước ngoài luôn hợp lệ. Kết quả \(1/(1/x)=x\), nhưng miền vẫn là \(\mathbb R\setminus\{0\}\), không gồm 0.

### Bài 4: Ba bước

Cho \(f(x)=x+1\), \(g(y)=\sqrt y\), \(h(z)=1/z\), với các miền thực tự nhiên. Tìm miền \(h\circ g\circ f\).

**Lời giải:** Cần \(x+1\ge0\) để lấy căn, và \(\sqrt{x+1}\ne0\) để lấy nghịch đảo. Kết hợp cho \(x>-1\). Biểu thức là \(1/\sqrt{x+1}\) trên \((-1,+\infty)\).

### Bài 5: Đối miền rộng hơn miền ngoài

Vì sao bình phương \(f:\mathbb R\rightarrow\mathbb R\) vẫn có thể đi trước căn bậc hai thực \(g:[0,+\infty)\rightarrow\mathbb R\)?

**Lời giải:** Tập ảnh của bình phương là \([0,+\infty)\), nằm hoàn toàn trong miền của căn. Có thể ghi lại đối miền của hàm bình phương thành \([0,+\infty)\) mà không đổi giá trị trên các đầu vào, rồi hợp thành theo khai báo khớp miền.

### Bài 6: Kiểm tra một đầu vào cụ thể

Trong ví dụ \(f(x)=(x^2-1)/(x-1)\), \(g(y)=\sqrt{y-2}\), vì sao không được thêm \(x=1\) sau khi rút gọn thành \(\sqrt{x-1}\)?

**Lời giải:** Tại 1, hàm trong ban đầu có mẫu bằng 0 nên không tạo giá trị trung gian. Một biểu thức rút gọn có nghĩa tại điểm đó không làm cho lời gọi \(f(1)\) trước đây có nghĩa. Thêm điểm 1 cần một định nghĩa hàm mở rộng riêng.

## 17. Giữ điều kiện qua toàn chuỗi

Một hợp thành được xác định khi từng bước nhận đúng loại giá trị và thuộc đúng miền đã cam kết. Hãy kiểm tra theo thứ tự thực hiện, lưu các điều kiện ban đầu rồi mới rút gọn biểu thức.

Cách làm này giữ cho công thức, miền xác định và mô hình xử lý dữ liệu khớp nhau. Nó cũng làm rõ khi nào một chuỗi phép biến đổi xử lý được toàn bộ miền đầu vào và khi nào cần thu hẹp miền hoặc định nghĩa thêm hành vi cho các trường hợp còn lại.