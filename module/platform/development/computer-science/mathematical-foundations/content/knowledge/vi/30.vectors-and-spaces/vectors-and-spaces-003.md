# Không gian vectơ và các tiên đề

Trong **Computer Science Mathematical Foundations**, vectơ và không gian vectơ cung cấp ngôn ngữ toán học để biểu diễn dữ liệu nhiều chiều, trạng thái hệ thống, tín hiệu, ảnh, nghiệm của hệ phương trình và các phép biến đổi tuyến tính. Một vectơ không chỉ là một mũi tên hình học hoặc một danh sách số; nó là phần tử của một tập hợp có hai phép toán thỏa những quy tắc nhất quán.

**Không gian vectơ** (vector space) là tập hợp các đối tượng có thể cộng với nhau và nhân với vô hướng. Các phép toán phải thỏa một hệ tiên đề bảo đảm rằng những phép biến đổi đại số quen thuộc như đổi thứ tự phép cộng, phân phối và nhân vô hướng theo nhóm đều hợp lệ.

Bài học định nghĩa không gian vectơ trên một trường, phát biểu tám tiên đề, rút ra các hệ quả quan trọng, phân tích các ví dụ và phản ví dụ, rồi giới thiệu phép kiểm tra một tập con có phải không gian con hay không.

## 1. Vectơ không nhất thiết là một mũi tên

Trong hình học phổ thông, ta thường hình dung vectơ là một mũi tên có độ dài và hướng. Cách nhìn đó hữu ích nhưng chưa bao quát hết khái niệm đại số.

Một vectơ có thể là:

- Một bộ số như \((2,-1,4)\).
- Một đa thức như \(p(x)=1+3x-x^2\).
- Một ma trận số.
- Một hàm số thuộc một tập hàm đã xác định.
- Một tín hiệu được mô tả bằng dãy giá trị.

Điểm chung của các đối tượng này là ta có thể định nghĩa phép cộng và phép nhân với vô hướng sao cho chúng tuân theo cùng một hệ quy tắc.

Vì vậy, khi nghiên cứu không gian vectơ, điều quan trọng là tập hợp phần tử cùng với hai phép toán được định nghĩa trên tập hợp đó, chứ không phải hình dạng trực quan của từng phần tử.

## 2. Trường vô hướng

Không gian vectơ được xây dựng trên một **trường** (field) \(\mathbb{F}\). Phần tử của trường được dùng làm **vô hướng** (scalar).

Các trường thường gặp:

- \(\mathbb{R}\): trường số thực.
- \(\mathbb{Q}\): trường số hữu tỷ.
- \(\mathbb{C}\): trường số phức.
- \(\mathbb{F}_p\): trường hữu hạn có \(p\) phần tử khi \(p\) là số nguyên tố.

Một trường có phép cộng và phép nhân thỏa các quy tắc đại số quen thuộc; mọi phần tử khác 0 đều có nghịch đảo nhân. Trong định nghĩa không gian vectơ, các vô hướng phải lấy từ cùng một trường đã chọn.

Ví dụ, \(\mathbb{R}^n\) thường được xét như không gian vectơ trên \(\mathbb{R}\). Ta cũng có thể xét \(\mathbb{C}^n\) trên \(\mathbb{C}\).

Cần phân biệt **vô hướng** với **vectơ**. Vô hướng thuộc trường \(\mathbb{F}\), còn vectơ thuộc tập \(V\). Phép nhân vô hướng nhận một phần tử của \(\mathbb{F}\) và một phần tử của \(V\), rồi trả về một phần tử của \(V\).

## 3. Định nghĩa không gian vectơ

Cho một trường \(\mathbb{F}\) và một tập không rỗng \(V\). Ta có hai phép toán:

1. **Phép cộng vectơ**:
   \[
   +:V\times V\rightarrow V.
   \]
   Với \(u,v\in V\), kết quả \(u+v\) cũng thuộc \(V\).

2. **Phép nhân vô hướng**:
   \[
   \cdot:\mathbb{F}\times V\rightarrow V.
   \]
   Với \(a\in\mathbb{F}\) và \(v\in V\), kết quả \(av\) thuộc \(V\).

Ta gọi \(V\) là **không gian vectơ trên \(\mathbb{F}\)** nếu hai phép toán này thỏa tám tiên đề dưới đây.

Tính đóng được thể hiện ngay trong kiểu ánh xạ của hai phép toán: cộng hai vectơ phải cho một vectơ, và nhân một vô hướng với một vectơ cũng phải cho một vectơ. Nếu một phép toán tạo ra kết quả nằm ngoài \(V\), cấu trúc đó không phải không gian vectơ.

## 4. Tám tiên đề của không gian vectơ

Với mọi \(u,v,w\in V\) và \(a,b\in\mathbb{F}\), các tiên đề gồm:

### Nhóm tiên đề về phép cộng vectơ

**V1. Tính giao hoán**

\[
u+v=v+u.
\]

Đổi thứ tự hai vectơ không làm thay đổi tổng.

**V2. Tính kết hợp**

\[
(u+v)+w=u+(v+w).
\]

Có thể nhóm các phép cộng theo những cách khác nhau mà kết quả không đổi.

**V3. Tồn tại vectơ không**

Có một vectơ \(0_V\in V\) sao cho:

\[
v+0_V=v
\]

với mọi \(v\in V\). Vectơ này được gọi là **vectơ không** (zero vector).

**V4. Tồn tại vectơ đối**

Với mỗi \(v\in V\), tồn tại một vectơ \(-v\in V\) sao cho:

\[
v+(-v)=0_V.
\]

Vectơ \(-v\) được gọi là **vectơ đối** (additive inverse) của \(v\).

### Nhóm tiên đề liên hệ phép nhân vô hướng

**V5. Phân phối vô hướng đối với tổng vectơ**

\[
a(u+v)=au+av.
\]

**V6. Phân phối tổng vô hướng đối với vectơ**

\[
(a+b)v=av+bv.
\]

**V7. Tính kết hợp của phép nhân vô hướng**

\[
a(bv)=(ab)v.
\]

Có thể nhân một vectơ với \(b\), rồi nhân kết quả với \(a\), hoặc nhân hai vô hướng trước.

**V8. Vô hướng đơn vị**

\[
1_{\mathbb F}v=v.
\]

Nhân vectơ với phần tử đơn vị nhân của trường không làm thay đổi vectơ.

Các đẳng thức trên phải đúng với mọi phần tử được nêu, không chỉ với một vài ví dụ. Đây là điều phân biệt một chứng minh đại số với việc thử một số trường hợp riêng.

## 5. Vì sao các tiên đề quan trọng?

Tám tiên đề bảo đảm phép cộng vectơ tạo thành một nhóm abel (nhóm giao hoán), còn phép nhân vô hướng tương thích với cấu trúc trường.

Nhờ đó, ta có thể:

- Bỏ ngoặc hoặc đổi thứ tự khi cộng nhiều vectơ.
- Có một phần tử trung hòa duy nhất.
- Trừ vectơ bằng cách cộng vectơ đối.
- Phân phối và thu gọn các biểu thức tuyến tính.
- Kết hợp nhiều lần nhân vô hướng một cách nhất quán.

Ví dụ, biểu thức:

\[
a(u+v)+bu
\]

có thể biến đổi thành:

\[
a\cdot u+a\cdot v+b\cdot u=(a+b)\cdot u+a\cdot v.
\]

Các phép biến đổi này dựa trên V1, V2, V5 và V6. Nếu thiếu một tiên đề, một quy tắc biến đổi quen thuộc có thể không còn hợp lệ.

## 6. Những hệ quả đại số suy ra từ tiên đề

Một số tính chất không cần liệt kê thành tiên đề riêng vì chúng có thể chứng minh từ tám tiên đề.

### Vectơ không là duy nhất

Giả sử \(0_V\) và \(0'_V\) đều là vectơ không. Khi đó:

\[
0_V=0_V+0'_V=0'_V.
\]

Vậy vectơ không là duy nhất.

### Vectơ đối là duy nhất

Giả sử \(w_1,w_2\) đều là vectơ đối của \(v\). Khi đó:

\[
\begin{aligned}
w_1
&=w_1+0_V\\
&=w_1+(v+w_2)\\
&=(w_1+v)+w_2\\
&=0_V+w_2\\
&=w_2.
\end{aligned}
\]

Vậy mỗi vectơ có đúng một vectơ đối.

### Nhân với vô hướng 0

\[
\boxed{0_{\mathbb F}v=0_V}.
\]

Thật vậy:

\[
(0_{\mathbb F}+0_{\mathbb F})v
=0_{\mathbb F}v+0_{\mathbb F}v.
\]

Vế trái bằng \(0_{\mathbb F}v\). Cộng vectơ đối của \(0_{\mathbb F}v\) vào hai vế, ta thu được \(0_{\mathbb F}v=0_V\).

### Nhân vectơ không với vô hướng

\[
\boxed{a0_V=0_V}.
\]

Từ V5:

\[
a(0_V+0_V)=a0_V+a0_V.
\]

Vế trái bằng \(a0_V\). Khử \(a0_V\) ở hai vế bằng vectơ đối, suy ra \(a0_V=0_V\).

### Nhân với số đối

\[
\boxed{(-a)v=-(av)},\qquad
\boxed{a(-v)=-(av)}.
\]

Các đẳng thức này theo sau từ tính phân phối và tính duy nhất của vectơ đối.

Đặc biệt:

\[
(-1_{\mathbb F})v=-v.
\]

## 7. Ví dụ 1: Không gian \(\mathbb{R}^n\)

Xét:

\[
\mathbb{R}^n=
\{(x_1,x_2,\ldots,x_n)\mid x_i\in\mathbb{R}\}.
\]

Định nghĩa phép cộng theo từng tọa độ:

\[
(x_1,\ldots,x_n)+(y_1,\ldots,y_n)
=
(x_1+y_1,\ldots,x_n+y_n),
\]

và phép nhân vô hướng:

\[
a(x_1,\ldots,x_n)
=
(ax_1,\ldots,ax_n).
\]

Vectơ không là:

\[
0_{\mathbb R^n}=(0,\ldots,0),
\]

còn vectơ đối của \(v=(x_1,\ldots,x_n)\) là:

\[
-v=(-x_1,\ldots,-x_n).
\]

Các tiên đề đúng vì phép cộng và phép nhân số thực thỏa các quy tắc tương ứng ở từng tọa độ. Do đó \(\mathbb{R}^n\) là không gian vectơ trên \(\mathbb{R}\).

### Ví dụ tính toán trong \(\mathbb{R}^3\)

Cho:

\[
u=(1,2,-1),\qquad v=(3,0,4).
\]

Khi đó:

\[
u+v=(4,2,3).
\]

Với \(a=2\):

\[
2u=(2,4,-2).
\]

Ta có:

\[
2(u+v)=(8,4,6)=2u+2v,
\]

minh họa tiên đề phân phối V5.

## 8. Ví dụ 2: Không gian các đa thức

Ký hiệu \(\mathcal P_n(\mathbb R)\) là tập các đa thức thực có bậc không vượt quá \(n\):

\[
\mathcal P_n(\mathbb R)
=
\{a_0+a_1x+\cdots+a_nx^n\mid a_i\in\mathbb R\}.
\]

Dùng phép cộng đa thức thông thường và nhân mỗi hệ số với vô hướng thực. Tổng của hai đa thức có bậc không vượt quá \(n\) vẫn có bậc không vượt quá \(n\); nhân với vô hướng cũng không tạo ra số hạng có bậc cao hơn \(n\).

Đa thức không:

\[
0(x)=0+0x+\cdots+0x^n.
\]

Đa thức đối của \(p(x)\) là \(-p(x)\). Các tiên đề còn lại được thừa hưởng từ phép cộng và nhân số thực trên từng hệ số. Vì vậy \(\mathcal P_n(\mathbb R)\) là không gian vectơ trên \(\mathbb R\).

Ví dụ với \(n=2\):

\[
p(x)=1+2x-x^2,\qquad
q(x)=3-x+4x^2.
\]

Ta có:

\[
p(x)+q(x)=4+x+3x^2,
\]

vẫn thuộc \(\mathcal P_2(\mathbb R)\).

## 9. Ví dụ 3: Không gian ma trận

Tập tất cả ma trận \(m\times n\) trên trường \(\mathbb F\), ký hiệu:

\[
M_{m\times n}(\mathbb F),
\]

là một không gian vectơ trên \(\mathbb F\) với phép cộng ma trận và nhân từng phần tử ma trận với vô hướng.

Vectơ không trong trường hợp này là ma trận không có mọi phần tử bằng 0. Ma trận đối của \(A\) là \(-A\).

Ví dụ:

\[
A=
\begin{bmatrix}
1&2\\
0&-1
\end{bmatrix},
\qquad
B=
\begin{bmatrix}
3&0\\
4&2
\end{bmatrix}.
\]

Khi đó:

\[
A+B=
\begin{bmatrix}
4&2\\
4&1
\end{bmatrix}.
\]

Phép cộng và nhân vô hướng được thực hiện theo từng vị trí, nên các tiên đề được kế thừa từ trường \(\mathbb F\).

## 10. Ví dụ 4: Không gian các hàm

Cho \(S\) là một tập bất kỳ và xét tập tất cả hàm từ \(S\) đến \(\mathbb R\):

\[
\mathcal F(S,\mathbb R)=\{f\mid f:S\rightarrow\mathbb R\}.
\]

Định nghĩa phép cộng và nhân vô hướng theo từng điểm:

\[
(f+g)(x)=f(x)+g(x),
\]

\[
(af)(x)=a f(x).
\]

Hàm không là hàm luôn trả về 0:

\[
0(x)=0\quad\text{với mọi }x\in S.
\]

Hàm đối của \(f\) là hàm \((-f)(x)=-f(x)\). Các tiên đề đúng tại từng \(x\) do tính chất của số thực. Vì vậy tập hàm này là không gian vectơ.

Ví dụ cho thấy vectơ không nhất thiết phải là một bộ số có số tọa độ hữu hạn. Một hàm cũng có thể là một vectơ nếu phép toán được định nghĩa phù hợp.

## 11. Phản ví dụ: Tập không phải không gian vectơ

Kiểm tra các tiên đề giúp phát hiện cấu trúc không phải không gian vectơ. Chỉ cần một tiên đề sai là đủ bác bỏ.

### Các số thực dương với phép toán thông thường

Tập \(\mathbb R_{>0}\) không phải không gian vectơ trên \(\mathbb R\), vì:

- Không chứa số 0, nên không có phần tử cộng trung hòa.
- Không chứa số đối của một số dương.
- Nhân với vô hướng 0 cho kết quả 0 nằm ngoài tập.

### Các vectơ khác không trong \(\mathbb R^2\)

Tập:

\[
V=\mathbb R^2\setminus\{(0,0)\}
\]

không phải không gian vectơ vì không chứa vectơ không. Ngoài ra, với \(v\ne0\), nhân \(0v\) cho vectơ không nằm ngoài \(V\).

### Đường thẳng không đi qua gốc

Xét tập:

\[
W=\{(x,y)\in\mathbb R^2\mid x+y=1\}.
\]

Tập này không chứa \((0,0)\), nên không thể là không gian vectơ với phép toán thông thường. Nó cũng không đóng dưới phép nhân vô hướng: nếu \(w\in W\), thì \(0w=(0,0)\notin W\).

### Các đa thức có bậc đúng bằng 2

Tập các đa thức có bậc đúng bằng 2 không đóng dưới phép cộng hoặc nhân vô hướng. Chẳng hạn:

\[
p(x)=x^2,\qquad q(x)=-x^2
\]

đều có bậc 2 nhưng \(p+q=0\) không có bậc 2. Nhân \(p\) với vô hướng 0 cũng cho đa thức không. Vì vậy tập này không phải không gian vectơ.

## 12. Không gian con

Một tập con \(W\subseteq V\) được gọi là **không gian con** (subspace) nếu bản thân \(W\), với các phép toán kế thừa từ \(V\), cũng là một không gian vectơ trên cùng trường \(\mathbb F\).

Thay vì kiểm tra lại toàn bộ tám tiên đề, ta có thể dùng **phép thử không gian con**. Với \(W\subseteq V\), nếu:

1. \(W\) không rỗng.
2. Với mọi \(u,v\in W\), ta có \(u+v\in W\).
3. Với mọi \(a\in\mathbb F\) và \(v\in W\), ta có \(av\in W\).

thì \(W\) là không gian con.

Vì \(W\) không rỗng, tồn tại \(w\in W\). Tính đóng dưới nhân vô hướng cho \(0w=0_V\in W\), nên \(W\) chứa vectơ không. Tính đóng dưới nhân với \(-1\) cho \(-v\in W\). Các tiên đề còn lại được kế thừa từ \(V\).

Có thể gộp ba điều kiện thành phép thử: \(W\ne\varnothing\) và với mọi \(u,v\in W\), \(a,b\in\mathbb F\), ta có:

\[
a\cdot u+b\cdot v\in W.
\]

## 13. Ví dụ kiểm tra không gian con

Xét tập:

\[
W=\{(x,y,z)\in\mathbb R^3\mid x+y+z=0\}.
\]

Ta kiểm tra:

**Bước 1 — Không rỗng.**

\[
(0,0,0)\in W
\]

vì \(0+0+0=0\).

**Bước 2 — Đóng dưới phép cộng.**

Cho \(u=(x_1,y_1,z_1)\) và \(v=(x_2,y_2,z_2)\) thuộc \(W\). Khi đó:

\[
x_1+y_1+z_1=0,\quad
x_2+y_2+z_2=0.
\]

Tổng của chúng có tổng tọa độ:

\[
(x_1+x_2)+(y_1+y_2)+(z_1+z_2)=0.
\]

Vậy \(u+v\in W\).

**Bước 3 — Đóng dưới phép nhân vô hướng.**

Với \(a\in\mathbb R\):

\[
a x_1+a y_1+a z_1
=a(x_1+y_1+z_1)=0.
\]

Vậy \(au\in W\).

Do thỏa phép thử không gian con, \(W\) là không gian con của \(\mathbb R^3\).

Ngược lại, tập:

\[
U=\{(x,y,z)\in\mathbb R^3\mid x+y+z=1\}
\]

không phải không gian con vì không chứa vectơ không.

## 14. Tổ hợp tuyến tính và không gian sinh

Một biểu thức dạng:

\[
a_1v_1+a_2v_2+\cdots+a_kv_k
\]

được gọi là **tổ hợp tuyến tính** (linear combination) của các vectơ \(v_1,\ldots,v_k\), với các hệ số \(a_i\in\mathbb F\).

Tập tất cả tổ hợp tuyến tính của các vectơ đã cho là **không gian sinh** (span):

\[
\operatorname{span}\{v_1,\ldots,v_k\}
=
\left\{
\sum_{i=1}^k a_iv_i
\mid a_i\in\mathbb F
\right\}.
\]

Không gian sinh luôn là không gian con nhỏ nhất chứa các vectơ đã cho. Nó chứa vectơ không (chọn mọi hệ số bằng 0), đóng dưới phép cộng và nhân vô hướng.

Ví dụ trong \(\mathbb R^2\), với \(v=(1,2)\):

\[
\operatorname{span}\{v\}
=
\{(a,2a)\mid a\in\mathbb R\}.
\]

Đây là đường thẳng đi qua gốc tọa độ có hướng theo \(v\). Mọi vectơ trên đường thẳng đều là bội vô hướng của \(v\).

Khái niệm này cho thấy các tiên đề không gian vectơ tạo nền tảng cho việc mô tả những tập nghiệm và những hướng có thể tạo ra từ một số vectơ cơ sở.

## 15. Vai trò của trường vô hướng

Cùng một tập phần tử và cùng phép cộng có thể tạo ra các không gian vectơ khác nhau khi thay trường vô hướng.

Ví dụ, \(\mathbb C\) là không gian vectơ trên \(\mathbb C\) với số chiều 1. Nhưng nếu chỉ cho phép vô hướng thực, \(\mathbb C\) có thể được xem như không gian vectơ trên \(\mathbb R\) với số chiều 2, vì mỗi số phức có dạng:

\[
z=a+bi,\qquad a,b\in\mathbb R.
\]

Tương tự, \(\mathbb R^2\) là không gian vectơ hai chiều trên \(\mathbb R\), nhưng nếu xem nó là không gian vectơ trên \(\mathbb Q\), cấu trúc và số chiều thay đổi.

Vì thế, phát biểu “\(V\) là không gian vectơ” cần nêu rõ trường vô hướng đang sử dụng.

## 16. Ứng dụng trong khoa học máy tính

### Biểu diễn dữ liệu nhiều chiều

Một bản ghi số có thể được biểu diễn bằng vectơ trong \(\mathbb R^n\). Các phép cộng và nhân vô hướng giúp mô hình hóa tổng hợp đặc trưng, chuẩn hóa và biến đổi tuyến tính.

### Xử lý ảnh và tín hiệu

Một ảnh xám kích thước cố định có thể được xem là vectơ gồm các giá trị điểm ảnh. Tập ảnh cùng kích thước tạo thành một không gian vectơ nếu dùng phép cộng và nhân vô hướng theo từng điểm ảnh.

### Hệ phương trình tuyến tính

Tập nghiệm của một hệ phương trình tuyến tính thuần nhất \(Ax=0\) là không gian con của \(\mathbb R^n\). Nếu hệ có vế phải khác 0, tập nghiệm nếu không rỗng thường là một không gian affine, không nhất thiết là không gian con.

### Học máy

Các đặc trưng, trọng số mô hình và embedding thường được biểu diễn bằng vectơ. Những phép biến đổi tuyến tính như \(x\mapsto Ax\) dựa trên cấu trúc không gian vectơ để phân tích và tính toán.

### Đồ họa máy tính

Vị trí, hướng và phép biến đổi trong không gian hai hoặc ba chiều được biểu diễn bằng vectơ. Các tiên đề bảo đảm những phép cộng và nhân vô hướng được sử dụng nhất quán.

## 17. Quy trình kiểm tra một cấu trúc có phải không gian vectơ

Khi gặp một tập hợp cùng các phép toán, hãy thực hiện theo thứ tự:

1. **Xác định trường:** vô hướng lấy từ \(\mathbb R\), \(\mathbb C\), \(\mathbb Q\) hay trường khác?
2. **Ghi rõ phép toán:** phép cộng và nhân vô hướng được định nghĩa thế nào?
3. **Kiểm tra tính đóng:** kết quả có luôn nằm trong tập không?
4. **Kiểm tra phép cộng:** giao hoán, kết hợp, có vectơ không và vectơ đối.
5. **Kiểm tra phép nhân vô hướng:** hai tính phân phối, tính kết hợp và phần tử đơn vị.
6. **Tìm phản ví dụ nếu nghi ngờ:** chỉ cần một trường hợp vi phạm là đủ kết luận không phải không gian vectơ.
7. **Nếu là tập con:** dùng phép thử không gian con để rút gọn chứng minh.

Khi chứng minh một tiên đề, phải dùng đúng định nghĩa phép toán đã cho. Không được giả định phép cộng hoặc nhân vô hướng là phép toán thông thường nếu đề bài định nghĩa chúng khác đi.

## 18. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Cho rằng mọi tập các bộ số đều là không gian vectơ | Phải có hai phép toán và chúng phải thỏa đủ các tiên đề. |
| Không nêu trường vô hướng | Không gian vectơ luôn được xét trên một trường cụ thể. |
| Nhầm vectơ với vô hướng | Vectơ thuộc \(V\); vô hướng thuộc \(\mathbb F\). |
| Chỉ kiểm tra tính đóng | Tính đóng là cần thiết nhưng chưa đủ; các tiên đề khác cũng phải đúng. |
| Quên vectơ không | Mọi không gian vectơ đều chứa đúng một vectơ không. |
| Nghĩ tập không chứa gốc vẫn có thể là không gian con | Mọi không gian con phải chứa vectơ không của không gian mẹ. |
| Nhầm phép nhân vô hướng với tích vô hướng | Phép nhân vô hướng nhận một vô hướng và một vectơ; tích vô hướng là phép toán khác. |
| Nghĩ đường thẳng nào trong mặt phẳng cũng là không gian con | Chỉ đường thẳng đi qua gốc mới là không gian con với phép toán thông thường. |
| Nghĩ mọi tập nghiệm của hệ tuyến tính đều là không gian con | Hệ thuần nhất có tập nghiệm là không gian con; hệ không thuần nhất thường cho tập affine. |
| Chứng minh bằng vài ví dụ riêng lẻ | Tiên đề phải đúng với mọi phần tử được lượng hóa. |

## 19. Tự kiểm tra

**Câu 1.** Không gian vectơ được xác định trên đối tượng đại số nào?

**Gợi ý:** Một tập \(V\), một trường vô hướng \(\mathbb F\), phép cộng vectơ và phép nhân vô hướng.

**Câu 2.** Tám tiên đề có thể chia thành những nhóm nào?

**Gợi ý:** Bốn tiên đề cho phép cộng vectơ và bốn tiên đề liên hệ phép nhân vô hướng.

**Câu 3.** Vì sao vectơ không là duy nhất?

**Gợi ý:** Nếu có hai phần tử đều là phần tử trung hòa cộng, dùng tính kết hợp và tính chất trung hòa để chứng minh chúng bằng nhau.

**Câu 4.** \(0_{\mathbb F}v\) bằng gì?

**Gợi ý:** Bằng vectơ không \(0_V\).

**Câu 5.** Tập \(\mathbb R^2\setminus\{(0,0)\}\) có phải không gian vectơ trên \(\mathbb R\) không?

**Gợi ý:** Không, vì thiếu vectơ không và không đóng dưới phép nhân vô hướng 0.

**Câu 6.** Tập \(\{(x,y,z)\mid x+y+z=0\}\) có phải không gian con của \(\mathbb R^3\) không?

**Gợi ý:** Có. Chứng minh chứa vectơ không và đóng dưới cộng, nhân vô hướng.

**Câu 7.** Vì sao tập \(\{(x,y,z)\mid x+y+z=1\}\) không phải không gian con?

**Gợi ý:** Nó không chứa vectơ không.

**Câu 8.** Không gian sinh của một tập vectơ là gì?

**Gợi ý:** Tập tất cả tổ hợp tuyến tính của các vectơ đó; đây là không gian con nhỏ nhất chứa chúng.

**Câu 9.** Vì sao phải nêu trường vô hướng khi định nghĩa không gian vectơ?

**Gợi ý:** Cùng một tập và phép cộng có thể có cấu trúc vectơ khác nhau khi chọn trường vô hướng khác nhau.

## 20. Kết nối với các chủ đề tiếp theo

Không gian vectơ trừu tượng hóa những phép toán quen thuộc trên các bộ số, đa thức, ma trận và hàm. Tám tiên đề xác định các quy tắc đại số cần thiết; từ đó ta suy ra tính duy nhất của vectơ không và vectơ đối, đồng thời xây dựng các khái niệm không gian con, tổ hợp tuyến tính và không gian sinh.

Trong khoa học máy tính, cấu trúc này là nền tảng cho đại số tuyến tính, xử lý dữ liệu nhiều chiều, đồ họa, xử lý tín hiệu và học máy. Khi phân tích một cấu trúc, hãy nêu trường vô hướng và phép toán trước, sau đó kiểm tra các tiên đề hoặc dùng phép thử không gian con để chứng minh chính xác.