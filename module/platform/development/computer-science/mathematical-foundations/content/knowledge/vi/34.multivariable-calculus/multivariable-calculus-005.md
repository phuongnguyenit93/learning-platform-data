# Đạo hàm theo hướng và vai trò của chuẩn

Đạo hàm riêng đo tốc độ thay đổi khi chỉ một tọa độ biến thiên. Trong nhiều bài toán, ta thay đổi đồng thời nhiều tọa độ theo một hướng đã chọn. Đạo hàm theo hướng mô tả tốc độ của đầu ra trên chuyển động đó.

Để so sánh các hướng công bằng, cần quy định một bước đầu vào dài bao nhiêu. Đây là vai trò của **chuẩn**. Nếu một vectơ dài gấp đôi vectơ khác, chuyển động theo vectơ đó với cùng tham số cũng nhanh gấp đôi; chênh lệch đạo hàm chưa chắc đến từ hướng hình học tốt hơn.

Bài học xây dựng đạo hàm dọc một vectơ, giải thích điều kiện dùng công thức gradient, rồi so sánh hướng tăng nhanh nhất theo chuẩn Euclid, chuẩn 1, chuẩn vô cực và một chuẩn có trọng số.

## 1. Đi theo một vectơ trong không gian đầu vào

Cho hàm thực:

\[
f:U\subseteq\mathbb R^n\to\mathbb R,
\]

với \(U\) mở và \(\mathbf a\in U\). Chọn vectơ \(\mathbf v\ne0\). Đường thẳng qua \(\mathbf a\) theo vectơ đó là:

\[
\gamma(t)=\mathbf a+t\mathbf v.
\]

Khi \(t\) đủ gần 0, các điểm nằm trong \(U\). Hàm một biến:

\[
\varphi(t)=f(\mathbf a+t\mathbf v)
\]

cho biết đầu ra khi ta chuyển động trên đường thẳng.

Nếu giới hạn hữu hạn tồn tại, đặt:

\[
\boxed{D_{\mathbf v}f(\mathbf a)
=\lim_{t\to0}\frac{f(\mathbf a+t\mathbf v)-f(\mathbf a)}{t}.}
\]

Đây là đạo hàm theo tham số của chuyển động \(\gamma\) tại 0. Vectơ \(\mathbf v\) chứa cả hướng lẫn độ dài.

### 1.1. Quy ước hai phía

Bài này dùng giới hạn \(t\to0\) từ cả hai phía tại điểm trong. Một số tài liệu tối ưu hóa dùng đạo hàm theo hướng một phía với \(t\to0^+\); khi đó cần đọc rõ quy ước.

Ví dụ \(f(x)=|x|\) tại 0 có tốc độ một phía theo \(v\) bằng \(|v|\), nhưng thương sai phân hai phía theo \(v\ne0\) không có cùng giới hạn. Không gộp hai định nghĩa khi xét hàm không khả vi.

## 2. Chuẩn hóa để đo trên một đơn vị quãng đường

Với chuẩn Euclid:

\[
\|\mathbf v\|_2=\sqrt{v_1^2+\cdots+v_n^2},
\]

đường \(\gamma(t)=\mathbf a+t\mathbf v\) dịch chuyển một khoảng:

\[
\|\gamma(t)-\mathbf a\|_2=|t|\|\mathbf v\|_2.
\]

Nếu \(\|\mathbf v\|_2\ne1\), một đơn vị tham số không tương ứng một đơn vị khoảng cách.

Để chỉ mô tả hướng có chiều, đặt:

\[
\boxed{\mathbf u=\frac{\mathbf v}{\|\mathbf v\|_2}.}
\]

Khi đó \(\|\mathbf u\|_2=1\), và \(D_{\mathbf u}f(\mathbf a)\) là tốc độ theo một đơn vị quãng đường Euclid dọc hướng đã chọn.

Nhiều giáo trình chỉ dùng tên “đạo hàm theo hướng” với vectơ đơn vị. Bài này cho phép ký hiệu \(D_{\mathbf v}\) với vectơ bất kỳ, nhưng luôn nói rõ khi tốc độ đã được chuẩn hóa theo khoảng cách.

### 2.1. Đổi độ dài vectơ đổi tốc độ theo tham số

Với quy ước giới hạn hai phía, nếu đạo hàm liên quan tồn tại thì:

\[
D_{\alpha\mathbf v}f(\mathbf a)
=\alpha D_{\mathbf v}f(\mathbf a).
\]

Đặc biệt:

\[
\boxed{D_{\mathbf u}f(\mathbf a)
=\frac{D_{\mathbf v}f(\mathbf a)}{\|\mathbf v\|_2}.}
\]

Với \(\alpha>0\), hướng có chiều không đổi, nhưng tốc độ chuyển động tăng \(\alpha\) lần. Với \(\alpha<0\), chiều chuyển động đảo lại.

Vectơ 0 không xác định một hướng để chuẩn hóa. Đường ứng với vectơ 0 đứng yên nên thương sai phân bằng 0, nhưng không dùng nó làm một hướng đơn vị.

## 3. Khả vi và công thức gradient

Nếu \(f\) khả vi toàn phần tại \(\mathbf a\), tồn tại ánh xạ tuyến tính \(df_{\mathbf a}\) sao cho:

\[
f(\mathbf a+\mathbf h)
=f(\mathbf a)+df_{\mathbf a}(\mathbf h)
+o(\|\mathbf h\|_2).
\]

Trong tọa độ Euclid, ánh xạ tuyến tính đó được biểu diễn bởi gradient:

\[
\nabla f(\mathbf a)=
\begin{pmatrix}
\partial f/\partial x_1\\
\vdots\\
\partial f/\partial x_n
\end{pmatrix}_{\mathbf a},
\]

và:

\[
df_{\mathbf a}(\mathbf h)
=\nabla f(\mathbf a)^T\mathbf h.
\]

Thay \(\mathbf h=t\mathbf v\), chia cho \(t\ne0\), rồi lấy giới hạn:

\[
\boxed{D_{\mathbf v}f(\mathbf a)
=\nabla f(\mathbf a)\cdot\mathbf v.}
\]

Giả thiết khả vi toàn phần bảo đảm công thức đúng với mọi hướng. Một điều kiện đủ thường dùng là các đạo hàm riêng tồn tại và liên tục trên một lân cận của \(\mathbf a\).

Chỉ biết các đạo hàm riêng tại đúng một điểm tồn tại chưa đủ để áp dụng kết luận toàn phần này.

## 4. Ví dụ tính đầy đủ với vectơ chưa chuẩn hóa

Cho:

\[
f(x,y)=x^2+3xy-y^2,
\qquad\mathbf a=(1,2),
\qquad\mathbf v=(3,4).
\]

Hàm là đa thức nên khả vi. Gradient là:

\[
\nabla f(x,y)=(2x+3y,\ 3x-2y).
\]

Tại điểm xét:

\[
\nabla f(1,2)=(8,-1).
\]

Đạo hàm theo vectơ \(\mathbf v\):

\[
D_{(3,4)}f(1,2)=8\cdot3-1\cdot4=20.
\]

Nhưng \(\|\mathbf v\|_2=5\). Vectơ đơn vị cùng hướng là:

\[
\mathbf u=(3/5,4/5).
\]

Tốc độ theo một đơn vị quãng đường là:

\[
\boxed{D_{\mathbf u}f(1,2)
=8\cdot\frac35-\frac45=4.}
\]

Hai số 20 và 4 đều đúng cho hai cách tham số hóa khác nhau. Nếu đề yêu cầu hướng của vectơ \((3,4)\) theo quy ước vectơ đơn vị, kết quả cần báo là 4.

### 4.1. Đối chiếu trực tiếp từ định nghĩa

Ta có \(f(1,2)=3\), và khai triển theo đường:

\[
f(1+3t,2+4t)=3+20t+29t^2.
\]

Do đó:

\[
\frac{f(1+3t,2+4t)-f(1,2)}t
=20+29t\to20.
\]

Nếu dùng \((1,2)+t(3/5,4/5)\), hệ số bậc nhất trở thành 4. Phép chuẩn hóa không đổi đường hình học, nhưng đổi tốc độ đi trên đường đó.

## 5. Vì sao cần giả thiết khả vi?

Xét hàm:

\[
f(x,y)=
\begin{cases}
\dfrac{x^3}{x^2+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Hàm liên tục tại gốc vì:

\[
|f(x,y)|\le|x|\le\sqrt{x^2+y^2}.
\]

Với \(\mathbf v=(p,q)\ne0\):

\[
f(tp,tq)=t\frac{p^3}{p^2+q^2}.
\]

Vì vậy mọi đạo hàm theo vectơ tại gốc đều tồn tại:

\[
\boxed{D_{(p,q)}f(0,0)=\frac{p^3}{p^2+q^2}.}
\]

Các đạo hàm riêng là:

\[
f_x(0,0)=1,\qquad f_y(0,0)=0.
\]

Nếu áp dụng công thức gradient một cách thiếu điều kiện, ta sẽ dự đoán \(D_{(p,q)}=p\). Nhưng tại \((p,q)=(1,1)\), giá trị thực bằng \(1/2\), khác 1.

Ánh xạ từ hướng đến đạo hàm không tuyến tính:

\[
D_{(1,0)}+D_{(0,1)}=1,
\qquad D_{(1,1)}=\frac12.
\]

Do đó hàm không khả vi toàn phần tại gốc, dù liên tục và có đạo hàm theo mọi hướng. Các giới hạn trên từng đường thẳng chưa cho một xấp xỉ tuyến tính kiểm soát mọi cách tiếp cận.

Đây là khác biệt giữa “tồn tại tốc độ riêng trên mỗi đường” và “có một ánh xạ tuyến tính mô tả thay đổi theo mọi nhiễu nhỏ”.

## 6. Hướng tăng nhanh nhất trong chuẩn Euclid

Giả sử \(f\) khả vi tại \(\mathbf a\), đặt \(\mathbf g=\nabla f(\mathbf a)\). Với vectơ đơn vị Euclid \(\mathbf u\):

\[
D_{\mathbf u}f(\mathbf a)=\mathbf g\cdot\mathbf u.
\]

Bất đẳng thức Cauchy–Schwarz cho:

\[
|\mathbf g\cdot\mathbf u|
\le\|\mathbf g\|_2\|\mathbf u\|_2
=\|\mathbf g\|_2.
\]

Nếu \(\mathbf g\ne0\), giá trị tăng lớn nhất là:

\[
\boxed{\max_{\|\mathbf u\|_2=1}D_{\mathbf u}f(\mathbf a)
=\|\mathbf g\|_2,}
\]

đạt tại:

\[
\boxed{\mathbf u_{\max}=\frac{\mathbf g}{\|\mathbf g\|_2}.}
\]

Giá trị giảm nhỏ nhất là \(-\|\mathbf g\|_2\), đạt theo hướng đối diện.

### 6.1. Diễn giải bằng góc

Nếu \(\theta\) là góc giữa \(\mathbf g\) và vectơ đơn vị \(\mathbf u\), thì:

\[
D_{\mathbf u}f=\|\mathbf g\|_2\cos\theta.
\]

| Hướng so với gradient | Tốc độ bậc nhất |
|---|---|
| Cùng hướng | Tăng nhanh nhất theo chuẩn Euclid |
| Ngược hướng | Giảm nhanh nhất theo chuẩn Euclid |
| Vuông góc | Bằng 0 |
| Tạo góc nhọn | Dương |
| Tạo góc tù | Âm |

Trong ví dụ \(\mathbf g=(8,-1)\), hướng tăng nhanh nhất là \((8,-1)/\sqrt{65}\), tốc độ bằng \(\sqrt{65}\).

### 6.2. Nếu gradient bằng 0

Khi \(\mathbf g=0\), mọi đạo hàm theo hướng của hàm khả vi đều bằng 0. Không có một hướng tăng bậc nhất ưu tiên, và không được chia cho \(\|\mathbf g\|_2\).

Điều đó không có nghĩa hàm hằng hay điểm xét chắc chắn là cực trị. Với \(f(x,y)=x^2+y^2\), mọi đạo hàm theo hướng tại gốc bằng 0 nhưng hàm tăng theo bậc hai khi rời gốc. Với \(f(x,y)=x^2-y^2\), cũng có gradient 0 tại gốc nhưng có hướng tăng và hướng giảm theo bậc hai.

## 7. Hướng tiếp tuyến với tập mức

Giả sử đường \(\gamma(t)\) nằm trên tập mức \(f(\mathbf x)=c\), đi qua \(\mathbf a\) tại \(t=0\), và khả vi. Nếu \(f\) khả vi tại \(\mathbf a\), quy tắc dây chuyền cho:

\[
0=\frac{d}{dt}f(\gamma(t))\bigg|_{t=0}
=\nabla f(\mathbf a)\cdot\gamma'(0).
\]

Vì vậy gradient Euclid khác 0 vuông góc với các vectơ tiếp tuyến của tập mức tại điểm xét.

Trong ví dụ \(\nabla f(1,2)=(8,-1)\), vectơ \((1,8)\) vuông góc với gradient vì \(8-8=0\). Tốc độ bậc nhất theo hướng đó bằng 0.

Tuy nhiên, một đường thẳng đi theo vectơ vuông góc với gradient không nhất thiết nằm hoàn toàn trên tập mức. Nó chỉ không thay đổi giá trị ở bậc nhất tại điểm đang xét; các hạng bậc cao hơn vẫn có thể thay đổi đầu ra.

Nếu gradient bằng 0, phương trình vuông góc trở thành đẳng thức 0 với mọi vectơ, nên không tự xác định được hình dạng hoặc hướng tiếp tuyến của tập mức.

## 8. Đi theo đường cong: tốc độ theo thời gian và theo độ dài

Với đường khả vi \(\gamma(t)\) và hàm \(f\) khả vi tại các điểm liên quan:

\[
\boxed{\frac{d}{dt}f(\gamma(t))
=\nabla f(\gamma(t))\cdot\gamma'(t).}
\]

Đây là tốc độ đầu ra theo tham số \(t\). Nếu \(t\) là thời gian, nó là tốc độ theo thời gian, không nhất thiết theo đơn vị khoảng cách.

Khi \(\gamma'(t)\ne0\), tốc độ chuyển động Euclid là \(\|\gamma'(t)\|_2\). Vectơ hướng đơn vị là:

\[
\mathbf u(t)=\frac{\gamma'(t)}{\|\gamma'(t)\|_2}.
\]

Do đó:

\[
\frac{d}{dt}f(\gamma(t))
=\|\gamma'(t)\|_2D_{\mathbf u(t)}f(\gamma(t)).
\]

### Ví dụ

Cho \(f(x,y)=x^2+y^2\), \(\gamma(t)=(t,t^2)\). Tại \(t=1\):

\[
\gamma(1)=(1,1),\quad
\nabla f(1,1)=(2,2),\quad
\gamma'(1)=(1,2).
\]

Tốc độ theo tham số là \(2\cdot1+2\cdot2=6\). Tốc độ di chuyển là \(\sqrt5\), nên tốc độ đầu ra trên một đơn vị độ dài là \(6/\sqrt5\).

Có thể đối chiếu trực tiếp \(f(\gamma(t))=t^2+t^4\), có đạo hàm tại 1 bằng 6.

## 9. Chuẩn quyết định thế nào là một bước đơn vị

Ngoài chuẩn Euclid, hai chuẩn thông dụng là:

\[
\|\mathbf v\|_1=\sum_i|v_i|,
\qquad
\|\mathbf v\|_\infty=\max_i|v_i|.
\]

Trong \(\mathbb R^2\), tập \(\|\mathbf v\|\le1\) có hình tròn với chuẩn 2, hình thoi với chuẩn 1 và hình vuông với chuẩn vô cực.

Nếu chuẩn dùng để đo bước thay đổi là \(\|\cdot\|\), thì vectơ đơn vị cùng hướng với \(\mathbf v\ne0\) phải là:

\[
\mathbf u=\frac{\mathbf v}{\|\mathbf v\|}.
\]

Đạo hàm dọc một vectơ cụ thể không bị đổi định nghĩa chỉ vì ta chọn chuẩn khác để so sánh bước. Điều thay đổi là tập các vectơ được coi là có cùng ngân sách độ dài.

Với hàm khả vi và hệ tọa độ cố định, công thức:

\[
D_{\mathbf v}f=\mathbf g^T\mathbf v
\]

vẫn mô tả ánh xạ tuyến tính. Nhưng tối đa hóa nó trên các quả cầu đơn vị khác nhau có thể cho các hướng khác nhau.

### 9.1. Các chuẩn tương đương không có nghĩa bài toán tối ưu giống nhau

Trong hữu hạn chiều, các chuẩn tương đương nên cho cùng khái niệm liên tục và khả vi toàn phần. Tuy nhiên, chúng không cho cùng một quả cầu đơn vị hoặc cùng giá trị độ dài.

Vì vậy đổi chuẩn không biến một hàm không khả vi thành khả vi, nhưng có thể đổi hướng tăng nhanh nhất trên mỗi đơn vị bước.

## 10. Chuẩn đối ngẫu và tốc độ tăng lớn nhất

Với chuẩn đầu vào \(\|\cdot\|\), định nghĩa chuẩn đối ngẫu của vectơ hệ số \(\mathbf g\) qua phép ghép cặp chuẩn tắc:

\[
\boxed{\|\mathbf g\|_*
=\max_{\|\mathbf v\|\le1}|\mathbf g^T\mathbf v|.}
\]

Quả cầu đơn vị đối xứng qua gốc, nên:

\[
\boxed{\max_{\|\mathbf v\|\le1}D_{\mathbf v}f
=\|\mathbf g\|_*.}
\]

Giá trị giảm mạnh nhất là \(-\|\mathbf g\|_*\). Nếu \(\mathbf g\ne0\), nghiệm tăng lớn nhất nằm trên biên \(\|\mathbf v\|=1\).

Các cặp thông dụng:

| Chuẩn bước đầu vào | Chuẩn đối ngẫu | Tốc độ tăng lớn nhất |
|---|---|---|
| Chuẩn 2 | Chuẩn 2 | \(\|\mathbf g\|_2\) |
| Chuẩn 1 | Chuẩn vô cực | \(\max_i|g_i|\) |
| Chuẩn vô cực | Chuẩn 1 | \(\sum_i|g_i|\) |

### 10.1. Với ngân sách chuẩn 1

Ta có:

\[
\mathbf g^T\mathbf v
\le\sum_i|g_i||v_i|
\le\|\mathbf g\|_\infty\|\mathbf v\|_1.
\]

Nếu chọn chỉ số \(j\) có \(|g_j|\) lớn nhất, vectơ:

\[
\mathbf v=\operatorname{sgn}(g_j)\mathbf e_j
\]

đạt tốc độ \(|g_j|\). Ngân sách chuẩn 1 có thể được dồn hết vào một tọa độ nhạy nhất. Nếu có nhiều tọa độ cùng đạt cực đại, hướng tối ưu không nhất thiết duy nhất.

### 10.2. Với ngân sách chuẩn vô cực

Điều kiện là \(|v_i|\le1\) ở mọi tọa độ. Chọn \(v_i=\operatorname{sgn}(g_i)\) cho các \(g_i\ne0\) đạt:

\[
\mathbf g^T\mathbf v=\sum_i|g_i|.
\]

Ngân sách này cho phép đồng thời thay đổi mọi tọa độ tới độ lớn 1. Vì vậy nó khác ngân sách tổng độ lớn bằng 1.

### 10.3. Một ví dụ so sánh

Cho gradient Euclid tại điểm xét là \(\mathbf g=(3,4)\).

| Chuẩn bước | Một hướng đơn vị tối ưu | Tốc độ tăng lớn nhất |
|---|---|---:|
| Chuẩn 2 | \((3/5,4/5)\) | 5 |
| Chuẩn 1 | \((0,1)\) | 4 |
| Chuẩn vô cực | \((1,1)\) | 7 |

Các số 5, 4, 7 dùng ba ngân sách đầu vào khác nhau. Không diễn giải chúng như việc bản thân hàm thay đổi độ nhạy khi chưa nói rõ cách đo bước.

## 11. Chuẩn có trọng số và gradient theo một tích vô hướng khác

Cho \(M\) là ma trận thực đối xứng xác định dương. Định nghĩa:

\[
\|\mathbf v\|_M=\sqrt{\mathbf v^TM\mathbf v}.
\]

Chuẩn này có thể mô tả các tọa độ có thang hoặc chi phí thay đổi khác nhau. Với gradient Euclid \(\mathbf g\ne0\), bài toán:

\[
\max_{\mathbf v^TM\mathbf v\le1}\mathbf g^T\mathbf v
\]

có nghiệm:

\[
\boxed{\mathbf v_*=
\frac{M^{-1}\mathbf g}{\sqrt{\mathbf g^TM^{-1}\mathbf g}},}
\]

và giá trị lớn nhất:

\[
\boxed{\sqrt{\mathbf g^TM^{-1}\mathbf g}.}
\]

Có thể suy ra bằng bất đẳng thức Cauchy–Schwarz trong tích vô hướng \(\langle\mathbf p,\mathbf q\rangle_M=\mathbf p^TM\mathbf q\), vì:

\[
\mathbf g^T\mathbf v
=\langle M^{-1}\mathbf g,\mathbf v\rangle_M.
\]

### 11.1. Ví dụ

Với \(\mathbf g=(3,4)\), \(M=\operatorname{diag}(1,4)\):

\[
M^{-1}\mathbf g=(3,1),
\qquad\mathbf g^TM^{-1}\mathbf g=13.
\]

Hướng tối ưu theo chuẩn này là \((3,1)/\sqrt{13}\), tốc độ lớn nhất bằng \(\sqrt{13}\). Kiểm tra:

\[
\left\|\frac{(3,1)}{\sqrt{13}}\right\|_M^2
=\frac{9+4}{13}=1.
\]

Tọa độ thứ hai bị tính chi phí bình phương lớn hơn, nên hướng tối ưu dành tỷ lệ chuyển động khác với hướng gradient Euclid.

### 11.2. Phân biệt vi phân và vectơ biểu diễn gradient

Vi phân \(df_{\mathbf a}\) là ánh xạ tuyến tính cho tốc độ trên mọi vectơ. Với tích vô hướng Euclid, nó được biểu diễn bởi \(\mathbf g\):

\[
df_{\mathbf a}(\mathbf v)=\mathbf g^T\mathbf v.
\]

Với tích vô hướng có trọng số \(M\), vectơ biểu diễn tương ứng là:

\[
\operatorname{grad}_M f=M^{-1}\mathbf g,
\]

vì \(df_{\mathbf a}(\mathbf v)=\langle\operatorname{grad}_M f,\mathbf v\rangle_M\).

Do đó khi nói gradient là hướng tăng nhanh nhất, cần biết đang dùng tích vô hướng và chuẩn nào. Với một chuẩn tổng quát không đến từ tích vô hướng, công thức chuẩn đối ngẫu vẫn dùng được, nhưng không mặc định có cùng một biểu diễn gradient kiểu Euclid.

Trong tính toán, biểu thức \(M^{-1}\mathbf g\) có thể được thực hiện bằng giải hệ \(M\mathbf w=\mathbf g\), không cần lập nghịch đảo tường minh.

## 12. Thang đo và đơn vị của các biến

Nếu các tọa độ đo những đại lượng có đơn vị khác nhau, độ dài Euclid của vectơ tọa độ có thể không tự mang một ý nghĩa vật lý phù hợp. Việc đổi đơn vị một tọa độ làm đổi thành phần gradient và ngân sách bước tính theo tọa độ.

Giả sử đổi biến tuyến tính \(\mathbf x=S\mathbf y\). Quy tắc dây chuyền cho:

\[
\nabla_{\mathbf y}(f(S\mathbf y))
=S^T\nabla_{\mathbf x}f.
\]

Đây là cách thành phần vi phân đổi theo tọa độ. Nếu tiếp tục dùng chuẩn Euclid trực tiếp trong cả hai hệ mà không chuyển cách đo độ dài, ta đang so sánh hai tập bước khác nhau trong không gian ban đầu.

Chuẩn hóa thang biến hoặc dùng một chuẩn có trọng số là một cách làm rõ “một bước nhỏ” nghĩa là gì. Việc lựa chọn đó cần gắn với ý nghĩa dữ liệu và mô hình, không chỉ với độ lớn các con số hiển thị.

Đơn vị của \(D_{\mathbf v}f\) cũng phụ thuộc tham số đường đi. Khi đã chuẩn hóa theo một chuẩn có ý nghĩa, có thể diễn giải nó là mức thay đổi đầu ra trên một đơn vị độ dài theo chuẩn đó.

## 13. Hướng giảm và giới hạn của bước cục bộ

Với \(\mathbf g=\nabla f(\mathbf a)\ne0\), chọn \(\mathbf v=-\mathbf g\). Khi đó:

\[
D_{-\mathbf g}f(\mathbf a)=-\|\mathbf g\|_2^2<0.
\]

Khả vi cho:

\[
f(\mathbf a-\eta\mathbf g)
=f(\mathbf a)-\eta\|\mathbf g\|_2^2+o(\eta)
\qquad(\eta\to0^+).
\]

Vì vậy một bước đủ nhỏ theo hướng âm gradient làm giá trị giảm. Hướng âm gradient đã chuẩn hóa là hướng giảm nhanh nhất trên một đơn vị bước Euclid.

Đây là bảo đảm cục bộ cho bước đủ nhỏ, không bảo đảm mọi độ dài bước đều làm hàm giảm. Các hạng bậc cao hơn có thể chi phối khi bước lớn.

Theo chuẩn có trọng số, một hướng giảm tự nhiên là \(-M^{-1}\mathbf g\), với tốc độ bậc nhất \(-\mathbf g^TM^{-1}\mathbf g\). Nó phản ánh ngân sách và hình học đã chọn.

### 13.1. Ràng buộc còn giới hạn hướng được phép

Nếu điểm nằm trên biên một miền ràng buộc, không phải mọi vectơ nhỏ đều khả thi. Hướng giảm nhanh nhất không ràng buộc có thể đi ra ngoài miền.

Ví dụ tối thiểu hóa \(f(x,y)=x\) trên miền \(x\ge0\). Tại biên \(x=0\), âm gradient hướng về \(x<0\), không hợp lệ, trong khi mọi điểm trên biên đã đạt giá trị nhỏ nhất 0.

Khi đó phải xét các hướng hoặc đường đi khả thi và đạo hàm một phía phù hợp. Kết luận gradient bằng 0 cho cực trị trong không tự áp dụng cho một điểm tối ưu ở biên.

## 14. Tính đạo hàm theo hướng trên máy

Nếu có gradient đúng, phép tính \(\mathbf g^T\mathbf v\) cần \(O(n)\) phép tính số học. Nếu chỉ đánh giá được \(f\), có thể xấp xỉ bằng sai phân theo một hướng:

\[
D_{\mathbf u}f(\mathbf a)
\approx\frac{f(\mathbf a+h\mathbf u)-f(\mathbf a-h\mathbf u)}{2h}.
\]

Để đầu ra là tốc độ trên một đơn vị độ dài đã chọn, chuẩn hóa \(\mathbf u\) theo đúng chuẩn trước khi dùng công thức.

```text
input: f, điểm a, vectơ v khác 0, chuẩn norm, bước h > 0
u = v / norm(v)
kiểm tra a + h*u và a - h*u thuộc miền đánh giá
return (f(a + h*u) - f(a - h*u)) / (2*h)
```

Hai lần đánh giá hàm có thể cho một xấp xỉ theo một hướng mà không cần ước lượng riêng mọi thành phần gradient. Tuy nhiên, một hướng không cho đầy đủ thông tin về mọi hướng khác.

Với giả thiết độ trơn thích hợp dọc đường, sai phân trung tâm có sai số cắt cụt bậc hai theo \(h\). Số dấu phẩy động còn có sai số làm tròn, nên bước quá nhỏ có thể làm phép trừ các giá trị gần nhau mất độ chính xác.

Cần kiểm tra rõ:

- Vectơ đã được chuẩn hóa theo chuẩn nào?
- Bước ở đây đo theo tham số hay theo độ dài đã chọn?
- Hai điểm lấy mẫu có nằm trong miền không?
- Hàm có khả vi tại điểm và dọc vùng đang lấy mẫu không?

Một giá trị do thư viện hoặc một công cụ đạo hàm trả tại điểm không trơn có thể là quy ước của công cụ. Nó không thay thế việc kiểm tra đạo hàm cổ điển có tồn tại theo định nghĩa đang dùng hay không.

## 15. Liên hệ với hàm đầu ra vectơ

Với \(F:\mathbb R^n\to\mathbb R^m\) khả vi tại \(\mathbf a\), đạo hàm dọc vectơ có dạng:

\[
D_{\mathbf v}F(\mathbf a)=J_F(\mathbf a)\mathbf v,
\]

trong đó \(J_F\) là ma trận Jacobian. Kết quả là một vectơ đầu ra, nên để đo độ lớn cần chọn cả chuẩn đầu vào lẫn chuẩn đầu ra.

Mức khuếch đại tuyến tính lớn nhất là chuẩn toán tử:

\[
\max_{\|\mathbf v\|_{\mathrm{in}}\le1}
\|J_F(\mathbf a)\mathbf v\|_{\mathrm{out}}.
\]

Nếu cả hai chuẩn đều là chuẩn 2, giá trị này là giá trị kỳ dị lớn nhất của Jacobian. Với đầu ra vô hướng, Jacobian là hàng \(\mathbf g^T\), và kết quả trở về các công thức chuẩn đối ngẫu đã xét.

Liên hệ này cho thấy vai trò của chuẩn không chỉ nằm ở tên gọi vectơ đơn vị: nó quyết định cách đo độ nhạy của một phép biến đổi tuyến tính cục bộ.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Vectơ chỉ cho hướng, không ảnh hưởng độ lớn đạo hàm | Trong đường a + tv, độ dài vectơ còn quyết định tốc độ theo t. |
| Không cần chuẩn hóa khi so sánh tốc độ các hướng | Cần dùng cùng một ngân sách độ dài theo chuẩn đã chọn. |
| Có đạo hàm riêng tại điểm thì luôn dùng được gradient cho mọi hướng | Khả vi toàn phần hoặc điều kiện đủ thích hợp mới bảo đảm công thức. |
| Có mọi đạo hàm theo hướng thì hàm khả vi | Các giới hạn theo đường thẳng có thể không tạo một ánh xạ tuyến tính. |
| Gradient luôn là hướng tăng nhanh nhất bất kể chuẩn | Phát biểu chuẩn thuộc hình học Euclid; chuẩn khác có thể cho hướng khác. |
| Chuẩn 1 và chuẩn vô cực chỉ là cách viết khác của cùng bước | Quả cầu đơn vị và ngân sách từng tọa độ khác nhau. |
| Gradient bằng 0 nghĩa hàm hằng | Chỉ phần biến thiên bậc nhất bằng 0. |
| Vuông góc gradient nghĩa đường thẳng nằm trong tập mức | Chỉ bảo đảm tốc độ bậc nhất bằng 0 tại điểm. |
| Âm gradient với bước bất kỳ luôn làm giảm hàm | Bảo đảm cơ bản là cục bộ với bước đủ nhỏ. |
| Đổi đơn vị biến không ảnh hưởng hướng tối ưu tính theo tọa độ | Cần chuyển cả cách đo độ dài hoặc nhận rằng ngân sách đã đổi. |
| Có thể chuẩn hóa vectơ 0 | Không có hướng đơn vị và không được chia cho chuẩn bằng 0. |
| Hướng giảm không ràng buộc luôn dùng được ở biên | Cần xét hướng hoặc đường đi khả thi. |

## 17. Bài tập tự kiểm tra

### Bài 1: Chuẩn hóa trước khi báo tốc độ

Với \(f(x,y)=x^2+3xy-y^2\), tại \((1,2)\), tính đạo hàm theo vectơ \((3,4)\) và theo hướng đơn vị cùng chiều.

**Đối chiếu:** Gradient bằng \((8,-1)\). Đạo hàm theo vectơ bằng 20; chuẩn vectơ bằng 5, nên tốc độ theo hướng đơn vị Euclid bằng 4.

### Bài 2: Tăng nhanh nhất trong chuẩn 2

Gradient tại điểm là \((3,4)\). Tìm hướng đơn vị tăng nhanh nhất và tốc độ tương ứng.

**Đối chiếu:** Hướng \((3/5,4/5)\), tốc độ 5. Hướng đối diện cho tốc độ -5.

### Bài 3: Đổi chuẩn thành chuẩn 1

Với gradient \((3,4)\), tối đa hóa đạo hàm trên \(|v_1|+|v_2|\le1\).

**Đối chiếu:** Giá trị lớn nhất bằng \(\|(3,4)\|_\infty=4\), đạt tại \((0,1)\).

### Bài 4: Ngân sách từng tọa độ

Với gradient \((3,-4)\), tối đa hóa đạo hàm khi \(\max(|v_1|,|v_2|)\le1\).

**Đối chiếu:** Chọn \((1,-1)\), được tốc độ \(3+4=7\), bằng chuẩn 1 của gradient.

### Bài 5: Chuẩn có trọng số

Gradient Euclid là \((3,4)\), \(M=\operatorname{diag}(1,4)\). Tìm một vectơ đơn vị theo chuẩn \(M\) tăng nhanh nhất.

**Đối chiếu:** \(M^{-1}\mathbf g=(3,1)\), nên hướng \((3,1)/\sqrt{13}\), tốc độ \(\sqrt{13}\).

### Bài 6: Đạo hàm bằng 0 chưa phải hằng

Với \(f(x,y)=x^2+y^2\), mọi đạo hàm theo hướng tại gốc bằng bao nhiêu? Có thể kết luận hàm không đổi gần gốc không?

**Đối chiếu:** Chúng đều bằng 0 vì gradient bằng 0. Nhưng trên đường \(t\mathbf u\), giá trị là \(t^2\|\mathbf u\|_2^2\), vẫn thay đổi theo bậc hai.

### Bài 7: Kiểm tra giả thiết khả vi

Với hàm \(f=x^3/(x^2+y^2)\) ngoài gốc, \(f(0,0)=0\), so sánh \(D_{(1,1)}f(0,0)\) với tích vô hướng của vectơ đạo hàm riêng \((1,0)\) và \((1,1)\).

**Đối chiếu:** Giá trị thực là \(1/2\), còn tích vô hướng bằng 1. Hàm không khả vi toàn phần tại gốc, nên không được áp dụng công thức gradient như cho hàm khả vi.

### Bài 8: Đường cong và tốc độ

Cho \(f(x,y)=x^2+y^2\), \(\gamma(t)=(t,t^2)\). Tại \(t=1\), tìm tốc độ đầu ra theo t và theo một đơn vị độ dài Euclid của đường.

**Đối chiếu:** Tốc độ theo t là 6, tốc độ di chuyển là \(\sqrt5\), nên tốc độ trên một đơn vị độ dài là \(6/\sqrt5\).

## 18. Những điều cần nắm vững

Đạo hàm dọc vectơ \(\mathbf v\) là tốc độ của \(f(\mathbf a+t\mathbf v)\) theo tham số. Muốn diễn giải theo một đơn vị quãng đường, cần chuẩn hóa vectơ bằng chuẩn đã chọn; thay độ dài vectơ làm thay đổi tốc độ theo tham số.

Nếu hàm khả vi toàn phần, đạo hàm theo vectơ bằng vi phân tác động lên vectơ, hay \(\nabla f\cdot\mathbf v\) trong tọa độ Euclid. Tồn tại đạo hàm riêng hoặc mọi đạo hàm theo hướng chưa tự đủ bảo đảm giả thiết đó.

Chuẩn quyết định tập bước đơn vị và do đó quyết định hướng tăng nhanh nhất. Với chuẩn 2, hướng đó là gradient đã chuẩn hóa; với chuẩn khác, tốc độ lớn nhất được mô tả bằng chuẩn đối ngẫu và hướng tối ưu có thể đổi. Để dùng kết quả trong tính toán, còn cần giữ rõ thang biến, độ dài bước và các ràng buộc của miền.