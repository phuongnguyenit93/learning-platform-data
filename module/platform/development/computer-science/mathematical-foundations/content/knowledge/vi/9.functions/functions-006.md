# Hàm đồng nhất và hàm ngược

Hàm số mô tả một quy tắc gán cho mỗi đầu vào đúng một đầu ra. Trong khoa học máy tính, hàm xuất hiện trong phép biến đổi dữ liệu, ánh xạ mã định danh, chuyển đổi trạng thái và cấu trúc chương trình. Hai khái niệm cơ bản giúp hiểu cách các phép biến đổi tương tác với nhau là **hàm đồng nhất** và **hàm ngược**.

Hàm đồng nhất giữ nguyên mọi phần tử. Hàm ngược thực hiện phép biến đổi theo chiều ngược lại để khôi phục đầu vào từ đầu ra. Tuy nhiên, không phải hàm nào cũng có hàm ngược: để khôi phục duy nhất đầu vào từ đầu ra trên toàn bộ miền và đối miền đã chọn, hàm phải là song ánh.

## 1. Nhắc lại miền xác định, đối miền và ảnh

Một hàm \(f:A\rightarrow B\) gồm:

- **Miền xác định** \(A\): tập các đầu vào được phép.
- **Đối miền** \(B\): tập mà các giá trị đầu ra được quy định thuộc về.
- **Quy tắc gán**: mỗi \(a\in A\) được gán đúng một phần tử \(f(a)\in B\).

**Ảnh** của hàm \(f\), ký hiệu \(\operatorname{Im}(f)\) hoặc \(f(A)\), là tập các giá trị thực sự được nhận:

\[
f(A)=\{f(a)\mid a\in A\}\subseteq B.
\]

Ảnh có thể nhỏ hơn đối miền. Chẳng hạn, với \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\), ta có:

\[
f(\mathbb R)=[0,\infty)\subsetneq\mathbb R.
\]

Việc phân biệt đối miền với ảnh rất quan trọng khi xét tính toàn ánh và sự tồn tại của hàm ngược.

## 2. Hàm đồng nhất

Với một tập hợp \(A\), **hàm đồng nhất trên \(A\)** là hàm:

\[
\operatorname{id}_A:A\rightarrow A
\]

được định nghĩa bởi:

\[
\operatorname{id}_A(a)=a\qquad\forall a\in A.
\]

Nghĩa là hàm trả lại chính phần tử đầu vào, không thay đổi nó.

Ví dụ, nếu \(A=\{a,b,c\}\), thì:

\[
\operatorname{id}_A(a)=a,\quad
\operatorname{id}_A(b)=b,\quad
\operatorname{id}_A(c)=c.
\]

Đồ thị của hàm là:

\[
\{(a,a)\mid a\in A\}.
\]

Với tập số thực, hàm đồng nhất có dạng \(f(x)=x\), đồ thị là đường thẳng \(y=x\).

### 2.1. Hàm đồng nhất không phải hàm hằng

Hàm đồng nhất giữ nguyên từng đầu vào:

\[
\operatorname{id}_A(x)=x.
\]

Hàm hằng với một giá trị cố định \(c\) trả về cùng một kết quả cho mọi đầu vào:

\[
g(x)=c.
\]

Hai hàm này chỉ trùng nhau trong những trường hợp đặc biệt. Ví dụ trên tập \(A=\{1,2,3\}\), hàm đồng nhất trả về lần lượt 1, 2, 3; hàm hằng \(g(x)=1\) luôn trả về 1.

### 2.2. Vai trò trong phép hợp thành

Cho \(f:A\rightarrow B\). Khi hợp thành với hàm đồng nhất ở đầu ra hoặc đầu vào, ta không làm thay đổi \(f\):

\[
\operatorname{id}_B\circ f=f,
\qquad
f\circ\operatorname{id}_A=f.
\]

Giải thích theo từng phần tử:

\[
(\operatorname{id}_B\circ f)(a)
=\operatorname{id}_B(f(a))=f(a),
\]

\[
(f\circ\operatorname{id}_A)(a)
=f(\operatorname{id}_A(a))=f(a).
\]

Vì vậy, hàm đồng nhất đóng vai trò phần tử trung hòa đối với phép hợp thành hàm, với điều kiện miền và đối miền khớp nhau.

## 3. Hàm một-một, toàn ánh và song ánh

Muốn có hàm ngược từ \(B\) về \(A\), mỗi đầu ra phải xác định được đúng một đầu vào. Điều này liên quan đến ba tính chất.

### 3.1. Hàm đơn ánh (một-một)

Hàm \(f:A\rightarrow B\) là **đơn ánh** (injective) nếu hai đầu vào khác nhau không thể cho cùng một đầu ra. Viết hình thức:

\[
\forall x_1,x_2\in A,\quad
f(x_1)=f(x_2)\Rightarrow x_1=x_2.
\]

Tương đương, nếu \(x_1\ne x_2\) thì \(f(x_1)\ne f(x_2)\).

Ví dụ \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=2x+1\), là đơn ánh. Nếu \(2x_1+1=2x_2+1\), suy ra \(x_1=x_2\).

Ngược lại, \(g:\mathbb R\rightarrow\mathbb R\), \(g(x)=x^2\), không đơn ánh vì \(g(2)=g(-2)=4\).

### 3.2. Hàm toàn ánh

Hàm \(f:A\rightarrow B\) là **toàn ánh** (surjective) nếu mọi phần tử của đối miền đều là ảnh của ít nhất một phần tử trong miền:

\[
\forall y\in B,\quad\exists x\in A:\ f(x)=y.
\]

Ví dụ, \(f:\mathbb R\rightarrow[0,\infty)\), \(f(x)=x^2\), là toàn ánh: với mỗi \(y\ge0\), chọn \(x=\sqrt y\) thì \(f(x)=y\).

Nhưng hàm \(g:\mathbb R\rightarrow\mathbb R\), \(g(x)=x^2\), không toàn ánh vì không có \(x\in\mathbb R\) nào để \(x^2=-1\).

### 3.3. Hàm song ánh

Hàm \(f:A\rightarrow B\) là **song ánh** (bijective) nếu vừa đơn ánh vừa toàn ánh:

- Mỗi đầu ra trong \(B\) được đạt tới bởi ít nhất một đầu vào.
- Mỗi đầu ra trong \(B\) được đạt tới bởi không quá một đầu vào.

Kết hợp hai điều kiện, mỗi \(y\in B\) có đúng một \(x\in A\) sao cho \(f(x)=y\).

Chính tính chất này cho phép xác định hàm ngược \(f^{-1}:B\rightarrow A\).

## 4. Định nghĩa hàm ngược

Cho hàm song ánh \(f:A\rightarrow B\). **Hàm ngược** của \(f\), ký hiệu \(f^{-1}\), là hàm:

\[
f^{-1}:B\rightarrow A
\]

sao cho:

\[
f^{-1}(f(a))=a\qquad\forall a\in A,
\]

và:

\[
f(f^{-1}(b))=b\qquad\forall b\in B.
\]

Nói cách khác, \(f\) biến đầu vào \(a\) thành đầu ra \(b\), còn \(f^{-1}\) nhận \(b\) và khôi phục \(a\).

Hai đẳng thức có thể viết bằng phép hợp thành:

\[
f^{-1}\circ f=\operatorname{id}_A,
\qquad
f\circ f^{-1}=\operatorname{id}_B.
\]

Đây là hai điều kiện quan trọng để xác nhận một hàm đã cho thực sự là hàm ngược của \(f\).

Ký hiệu \(f^{-1}\) ở đây chỉ **hàm ngược**. Nó không có nghĩa là lấy \(1/f(x)\). Hai ký hiệu này mô tả hai phép toán khác nhau: hàm ngược đổi đầu ra trở lại đầu vào, còn \(1/f(x)\) là nghịch đảo nhân của một giá trị số khi \(f(x)\ne0\).

### 4.1. Ví dụ: hàm tuyến tính

Cho:

\[
f:\mathbb R\rightarrow\mathbb R,\qquad f(x)=3x-2.
\]

Để tìm hàm ngược, đặt \(y=3x-2\), rồi giải phương trình theo \(x\):

\[
y=3x-2
\quad\Rightarrow\quad
x=\frac{y+2}{3}.
\]

Do đó:

\[
f^{-1}(y)=\frac{y+2}{3}.
\]

Kiểm tra hợp thành:

\[
f^{-1}(f(x))
=\frac{(3x-2)+2}{3}=x,
\]

\[
f(f^{-1}(y))
=3\left(\frac{y+2}{3}\right)-2=y.
\]

Vậy hàm đã tìm đúng là hàm ngược.

### 4.2. Ví dụ: bình phương trên miền không âm

Xét:

\[
f:[0,\infty)\rightarrow[0,\infty),\qquad f(x)=x^2.
\]

Trên miền này, hàm đơn ánh vì nếu \(x_1^2=x_2^2\) và \(x_1,x_2\ge0\), thì \(x_1=x_2\). Hàm cũng toàn ánh vì với mọi \(y\ge0\), tồn tại \(x=\sqrt y\ge0\) sao cho \(x^2=y\).

Do đó hàm song ánh và có hàm ngược:

\[
f^{-1}:[0,\infty)\rightarrow[0,\infty),
\qquad f^{-1}(y)=\sqrt y.
\]

Nếu giữ miền là toàn bộ \(\mathbb R\), hàm \(x^2\) không đơn ánh, nên không có hàm ngược là một hàm \(\mathbb R\rightarrow\mathbb R\). Việc giới hạn miền đã loại bỏ sự trùng lặp giữa \(x\) và \(-x\).

## 5. Vì sao hàm ngược tồn tại khi và chỉ khi hàm song ánh?

Ta chứng minh hai chiều.

**Chiều 1: Nếu \(f\) có hàm ngược thì \(f\) là song ánh.**

Giả sử có \(g:B\rightarrow A\) sao cho:

\[
g\circ f=\operatorname{id}_A,\qquad
f\circ g=\operatorname{id}_B.
\]

Để chứng minh đơn ánh, giả sử \(f(x_1)=f(x_2)\). Áp dụng \(g\) vào hai vế:

\[
g(f(x_1))=g(f(x_2))
\Rightarrow x_1=x_2.
\]

Vậy \(f\) đơn ánh.

Để chứng minh toàn ánh, lấy bất kỳ \(y\in B\). Chọn \(x=g(y)\in A\). Khi đó:

\[
f(x)=f(g(y))=y.
\]

Vậy mọi \(y\in B\) đều có tiền ảnh, nên \(f\) toàn ánh.

**Chiều 2: Nếu \(f\) song ánh thì có hàm ngược.**

Vì \(f\) toàn ánh, với mỗi \(y\in B\) tồn tại ít nhất một \(x\in A\) sao cho \(f(x)=y\). Vì \(f\) đơn ánh, \(x\) đó là duy nhất. Ta định nghĩa:

\[
f^{-1}(y)=\text{phần tử duy nhất }x\in A
\text{ sao cho }f(x)=y.
\]

Định nghĩa này cho đúng một đầu ra trong \(A\) với mỗi \(y\in B\), nên \(f^{-1}\) là hàm. Theo cách định nghĩa, hai đẳng thức hợp thành ở phần 4 đều đúng.

Kết luận:

\[
f:A\rightarrow B\text{ có hàm ngược}
\iff f\text{ là song ánh}.
\]

## 6. Hàm ngược trái và hàm ngược phải

Đôi khi ta gặp một hàm có một phép khôi phục chỉ đúng theo một chiều. Với \(f:A\rightarrow B\) và \(g:B\rightarrow A\):

- Nếu \(g\circ f=\operatorname{id}_A\), ta gọi \(g\) là **hàm ngược trái** của \(f\). Điều kiện này kéo theo \(f\) đơn ánh.
- Nếu \(f\circ g=\operatorname{id}_B\), ta gọi \(g\) là **hàm ngược phải** của \(f\). Điều kiện này kéo theo \(f\) toàn ánh.
- Nếu cả hai đẳng thức đều đúng, \(g\) là hàm ngược hai phía và \(f\) là song ánh.

Ví dụ về suy ra đơn ánh từ hàm ngược trái: nếu \(f(x_1)=f(x_2)\), áp dụng \(g\) cho hai vế:

\[
x_1=g(f(x_1))=g(f(x_2))=x_2.
\]

Ví dụ về suy ra toàn ánh từ hàm ngược phải: với mỗi \(y\in B\), chọn \(x=g(y)\). Khi đó \(f(x)=f(g(y))=y\).

Hai khái niệm này giúp phân tích các phép biến đổi chỉ khôi phục được một phần thông tin hoặc chỉ bảo đảm một phía của điều kiện.

## 7. Hàm ngược và quan hệ ngược

Với quan hệ \(R\subseteq A\times B\), **quan hệ ngược** được định nghĩa:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}\subseteq B\times A.
\]

Quan hệ ngược đổi chỗ hai thành phần của từng cặp.

Nếu \(f:A\rightarrow B\) là một hàm, đồ thị của nó là:

\[
G_f=\{(a,f(a))\mid a\in A\}.
\]

Đổi chỗ các thành phần trong đồ thị tạo ra:

\[
G_f^{-1}=\{(f(a),a)\mid a\in A\}.
\]

Tập cặp này luôn là một quan hệ từ \(B\) đến \(A\), nhưng chưa chắc là đồ thị của một hàm. Nếu \(f\) không đơn ánh, một giá trị đầu ra có thể ghép với nhiều đầu vào, khiến quan hệ ngược không còn là hàm.

Nếu \(f\) đơn ánh, quan hệ ngược là hàm từ \(f(A)\) về \(A\). Nếu muốn quan hệ ngược là hàm xác định trên toàn bộ \(B\), cần thêm điều kiện \(f\) toàn ánh. Vì vậy, hàm ngược \(f^{-1}:B\rightarrow A\) tồn tại đúng khi \(f\) song ánh.

## 8. Tính chất của hàm ngược

Khi \(f:A\rightarrow B\) là song ánh, một số tính chất quan trọng là:

### 8.1. Hàm ngược của hàm ngược

\[
(f^{-1})^{-1}=f.
\]

Đảo chiều hai lần sẽ trở lại phép biến đổi ban đầu.

### 8.2. Hàm đồng nhất tự nghịch đảo

\[
(\operatorname{id}_A)^{-1}=\operatorname{id}_A.
\]

Vì hàm đồng nhất đã giữ nguyên mọi phần tử, áp dụng nó theo chiều ngược vẫn không thay đổi phần tử.

### 8.3. Hàm ngược của hợp thành

Cho \(f:A\rightarrow B\) và \(g:B\rightarrow C\) đều song ánh. Khi đó:

\[
(g\circ f)^{-1}=f^{-1}\circ g^{-1}.
\]

Thứ tự bị đảo ngược. Muốn khôi phục đầu vào ban đầu, trước tiên phải đảo phép biến đổi được thực hiện sau cùng, rồi mới đảo phép biến đổi trước đó.

Kiểm tra:

\[
\begin{aligned}
(f^{-1}\circ g^{-1})\circ(g\circ f)
&=f^{-1}\circ(g^{-1}\circ g)\circ f\\
&=f^{-1}\circ\operatorname{id}_B\circ f\\
&=\operatorname{id}_A.
\end{aligned}
\]

Tương tự, hợp thành theo chiều còn lại bằng \(\operatorname{id}_C\).

### 8.4. Tính duy nhất

Nếu \(g,h:B\rightarrow A\) đều là hàm ngược của \(f:A\rightarrow B\), thì:

\[
g=g\circ\operatorname{id}_B
=g\circ(f\circ h)
=(g\circ f)\circ h
=\operatorname{id}_A\circ h=h.
\]

Vì vậy, một hàm song ánh có đúng một hàm ngược.

## 9. Cách tìm và kiểm tra hàm ngược

Với hàm số thực được cho bằng công thức, có thể thực hiện theo quy trình:

1. Ghi rõ miền xác định và đối miền.
2. Kiểm tra hàm có đơn ánh và toàn ánh trên hai tập đã chọn hay không.
3. Viết \(y=f(x)\).
4. Giải phương trình theo \(x\) để biểu diễn \(x\) theo \(y\).
5. Đổi tên biến đầu ra để viết công thức \(f^{-1}(x)\).
6. Kiểm tra cả hai hợp thành \(f^{-1}(f(x))=x\) và \(f(f^{-1}(y))=y\) trên đúng miền tương ứng.

Không nên chỉ biến đổi đại số rồi kết luận có hàm ngược. Phương trình có thể cho nhiều giá trị \(x\) với cùng \(y\), hoặc một số giá trị trong đối miền không có tiền ảnh.

**Ví dụ.** Xét \(f(x)=x^2+1\) với miền và đối miền đều là \(\mathbb R\). Giải \(y=x^2+1\) cho:

\[
x=\pm\sqrt{y-1}.
\]

Với \(y>1\), có hai giá trị \(x\) đối nhau; với \(y<1\), không có giá trị thực \(x\). Vì vậy hàm không song ánh và không có hàm ngược \(\mathbb R\rightarrow\mathbb R\).

Nếu giới hạn thành:

\[
f:[0,\infty)\rightarrow[1,\infty),\qquad f(x)=x^2+1,
\]

thì hàm song ánh và:

\[
f^{-1}(y)=\sqrt{y-1},\qquad y\ge1.
\]

## 10. Ứng dụng trong khoa học máy tính

### 10.1. Mã hóa và giải mã

Một phép mã hóa có thể mô hình hóa bằng hàm \(E:A\rightarrow B\), ánh xạ dữ liệu gốc sang dạng mã. Nếu cần giải mã duy nhất cho mọi mã hợp lệ, phép mã hóa phải đơn ánh trên miền dữ liệu; nếu muốn mọi phần tử của \(B\) đều là mã hợp lệ, cần toàn ánh lên \(B\). Khi cả hai điều kiện đúng, hàm giải mã là hàm ngược:

\[
D=E^{-1},\qquad D(E(x))=x.
\]

Nếu hai dữ liệu khác nhau bị ánh xạ thành cùng một mã, không thể giải mã duy nhất chỉ từ mã đó.

### 10.2. Chuyển đổi đơn vị

Đổi nhiệt độ Celsius sang Fahrenheit bằng:

\[
F(C)=\frac95C+32.
\]

Hàm này là song ánh trên \(\mathbb R\), và phép đổi ngược là:

\[
C(F)=\frac59(F-32).
\]

Áp dụng hai phép biến đổi liên tiếp theo hai chiều sẽ khôi phục giá trị ban đầu.

### 10.3. Ánh xạ định danh

Khi hệ thống gán mã định danh cho đối tượng, nếu yêu cầu mỗi mã xác định duy nhất một đối tượng và mọi đối tượng đều có mã, ánh xạ giữa tập đối tượng và tập mã phải là song ánh. Nếu mã có thể được chia sẻ, ánh xạ không đơn ánh; nếu có mã không được sử dụng, ánh xạ không toàn ánh lên tập mã đã khai báo.

### 10.4. Phép biến đổi dữ liệu

Một phép biến đổi có hàm ngược giúp khôi phục trạng thái trước đó. Trong thiết kế hệ thống, cần xác định thông tin nào được giữ lại. Nếu phép biến đổi loại bỏ dữ liệu hoặc gộp nhiều đầu vào thành cùng một đầu ra, nó không thể có hàm ngược trên miền ban đầu.

Ví dụ, chuyển danh sách số thành tập hợp các giá trị khác nhau làm mất thứ tự và số lần lặp. Nhiều danh sách có thể tạo ra cùng một tập hợp, nên không thể khôi phục chính xác danh sách ban đầu chỉ từ tập hợp kết quả.

## 11. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Cho rằng mọi hàm đều có hàm ngược | Hàm có thể không đơn ánh hoặc không toàn ánh | Kiểm tra cả hai điều kiện trên miền và đối miền |
| Chỉ kiểm tra đơn ánh | Đầu ra trong đối miền có thể không có tiền ảnh | Kiểm tra tính toàn ánh |
| Nhầm ảnh với đối miền | Ảnh có thể là tập con thực sự của đối miền | Viết rõ \(f(A)\subseteq B\) |
| Đổi tên \(f^{-1}\) thành \(1/f\) | Hàm ngược là phép đảo ánh xạ, không phải nghịch đảo số học | Kiểm tra công thức hợp thành với hàm đồng nhất |
| Quên đổi thứ tự khi lấy ngược hợp thành | Phép biến đổi sau cùng phải được đảo trước | Dùng \((g\circ f)^{-1}=f^{-1}\circ g^{-1}\) |
| Chỉ kiểm tra một chiều hợp thành | Có thể mới chứng minh được một hàm ngược trái hoặc phải | Kiểm tra cả hai đẳng thức |
| Không nêu miền và đối miền | Tính song ánh phụ thuộc vào hai tập đã chọn | Ghi miền, đối miền trước khi tìm hàm ngược |
| Dùng công thức căn mà bỏ nghiệm hoặc miền | Có thể tạo nhiều giá trị hoặc giá trị không hợp lệ | Xét tính đơn ánh và điều kiện của căn |

## 12. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa hàm đồng nhất trên tập \(A\). Vì sao hàm đồng nhất là phần tử trung hòa của phép hợp thành?

**Câu 2.** Cho \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=5x+10\). Hãy tìm \(f^{-1}\) và kiểm tra hai hợp thành.

**Câu 3.** Hàm \(g:\mathbb R\rightarrow\mathbb R\), \(g(x)=x^2\), có hàm ngược không? Giải thích bằng tính đơn ánh và toàn ánh.

**Câu 4.** Giới hạn miền và đối miền nào để \(g(x)=x^2\) có hàm ngược là căn bậc hai chính?

**Câu 5.** Với \(f:A\rightarrow B\) và \(g:B\rightarrow A\), nếu \(g\circ f=\operatorname{id}_A\), có thể kết luận điều gì về \(f\)? Nếu \(f\circ g=\operatorname{id}_B\), có thể kết luận điều gì?

**Câu 6.** Nếu \(f\) và \(g\) đều song ánh, hãy viết công thức hàm ngược của \(g\circ f\) và giải thích vì sao thứ tự bị đảo.

### Gợi ý đáp án

1. \(\operatorname{id}_A(a)=a\) với mọi \(a\in A\). Ta có \(\operatorname{id}_B\circ f=f\) và \(f\circ\operatorname{id}_A=f\).
2. \(y=5x+10\Rightarrow x=(y-10)/5\). Do đó \(f^{-1}(y)=(y-10)/5\); thay vào hai hợp thành đều thu được biến ban đầu.
3. Không. Hàm không đơn ánh vì \(g(1)=g(-1)\), và không toàn ánh lên \(\mathbb R\) vì không nhận giá trị âm.
4. Chọn \(g:[0,\infty)\rightarrow[0,\infty)\). Khi đó \(g^{-1}(y)=\sqrt y\).
5. \(g\circ f=\operatorname{id}_A\) kéo theo \(f\) đơn ánh; \(f\circ g=\operatorname{id}_B\) kéo theo \(f\) toàn ánh.
6. \((g\circ f)^{-1}=f^{-1}\circ g^{-1}\). Khi đảo một chuỗi phép biến đổi, phải đảo phép thực hiện sau cùng trước.

## Kết luận

Hàm đồng nhất trên \(A\) giữ nguyên mọi phần tử và đóng vai trò phần tử trung hòa của phép hợp thành. Hàm ngược đảo chiều một phép ánh xạ và khôi phục đầu vào từ đầu ra. Một hàm \(f:A\rightarrow B\) có hàm ngược trên toàn bộ \(B\) khi và chỉ khi nó song ánh: đơn ánh bảo đảm mỗi đầu ra có nhiều nhất một tiền ảnh, còn toàn ánh bảo đảm mỗi đầu ra có ít nhất một tiền ảnh. Khi áp dụng vào khoa học máy tính, cần xét miền và đối miền rõ ràng, kiểm tra khả năng khôi phục dữ liệu và xác minh cả hai phép hợp thành.
