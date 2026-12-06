# Khả vi toàn phần và xấp xỉ tuyến tính

Trong giải tích nhiều biến, một hàm có thể thay đổi theo nhiều hướng cùng lúc. Để mô tả chính xác cách hàm biến thiên gần một điểm, ta cần một khái niệm mạnh hơn việc chỉ tính từng đạo hàm riêng: **khả vi toàn phần**. Một hàm khả vi tại điểm nếu gần điểm đó, thay đổi của hàm có thể được xấp xỉ bởi một ánh xạ tuyến tính và sai số nhỏ hơn bậc nhất so với độ dịch chuyển đầu vào.

Ánh xạ tuyến tính này là đạo hàm toàn phần. Với hàm vô hướng, nó được biểu diễn bởi gradient; với hàm vector, nó được biểu diễn bởi ma trận Jacobian. Từ đó ta xây dựng xấp xỉ tuyến tính, mặt phẳng tiếp xúc, quy tắc dây chuyền và các phương pháp tính gần đúng trong tối ưu hóa, học máy, mô phỏng và khoa học dữ liệu.

## 1. Hàm nhiều biến và biến thiên gần một điểm

### 1.1. Hàm vô hướng nhiều biến

Một hàm vô hướng n biến có dạng:

\[
f:\mathbb R^n\rightarrow\mathbb R.
\]

Đầu vào là vector:

\[
x=(x_1,\ldots,x_n),
\]

và đầu ra là một số thực \(f(x)\).

Ví dụ:

\[
f(x,y)=x^2+3xy+y^2.
\]

Hàm này nhận một điểm trong mặt phẳng và trả về một giá trị thực.

### 1.2. Hàm vector

Một hàm vector có thể ánh xạ từ n biến sang m thành phần:

\[
F:\mathbb R^n\rightarrow\mathbb R^m.
\]

Ta có thể viết:

\[
F(x)=
\begin{bmatrix}
f_1(x)\\
f_2(x)\\
\vdots\\
f_m(x)
\end{bmatrix}.
\]

Ví dụ, một phép biến đổi tọa độ trong mặt phẳng:

\[
F(x,y)=
\begin{bmatrix}
x^2-y\\
xy
\end{bmatrix}.
\]

Mỗi thành phần của F là một hàm vô hướng.

### 1.3. Dịch chuyển đầu vào

Xét một điểm \(a\in\mathbb R^n\). Một điểm gần a có thể viết:

\[
x=a+h,
\]

trong đó h là vector dịch chuyển nhỏ:

\[
h=(h_1,\ldots,h_n).
\]

Độ lớn của dịch chuyển thường được đo bằng chuẩn Euclid:

\[
\|h\|_2=\sqrt{h_1^2+\cdots+h_n^2}.
\]

Ta muốn mô tả \(f(a+h)-f(a)\) khi \(\|h\|\) tiến về 0.

### 1.4. Xấp xỉ tuyến tính là gì?

Nếu f khả vi tại a, thay đổi của hàm gần a được xấp xỉ bởi một biểu thức tuyến tính theo h:

\[
f(a+h)-f(a)\approx L(h),
\]

trong đó L là ánh xạ tuyến tính. Với hàm vô hướng, L có dạng tích vô hướng với một vector; với hàm vector, L được biểu diễn bằng một ma trận.

Điểm quan trọng là sai số của xấp xỉ phải nhỏ hơn bậc nhất so với \(\|h\|\), chứ không chỉ đơn giản là sai số tiến về 0.

## 2. Định nghĩa khả vi toàn phần

### 2.1. Định nghĩa cho hàm vô hướng

Cho \(f:\mathbb R^n\to\mathbb R\) và một điểm a trong miền xác định mở. Hàm f khả vi toàn phần tại a nếu tồn tại một ánh xạ tuyến tính:

\[
L:\mathbb R^n\rightarrow\mathbb R
\]

sao cho:

\[
\boxed{
f(a+h)=f(a)+L(h)+r(h),
}
\]

với phần dư thỏa:

\[
\boxed{
\lim_{h\to0}\frac{|r(h)|}{\|h\|}=0.
}
\]

Ta cũng viết:

\[
r(h)=o(\|h\|).
\]

Ánh xạ L được gọi là đạo hàm toàn phần của f tại a, ký hiệu \(Df(a)\) hoặc \(df_a\).

### 2.2. Định nghĩa cho hàm vector

Với \(F:\mathbb R^n\to\mathbb R^m\), F khả vi tại a nếu tồn tại ánh xạ tuyến tính:

\[
L:\mathbb R^n\rightarrow\mathbb R^m
\]

sao cho:

\[
\boxed{
F(a+h)=F(a)+L(h)+r(h),
\qquad
\frac{\|r(h)\|}{\|h\|}\to0.
}
\]

Trong không gian hữu hạn chiều, mọi ánh xạ tuyến tính đều có thể biểu diễn bằng phép nhân ma trận. Vì vậy tồn tại ma trận J sao cho:

\[
L(h)=Jh.
\]

Ma trận J chính là ma trận Jacobian tại a.

### 2.3. Vì sao cần điều kiện phần dư?

Điều kiện:

\[
\frac{\|r(h)\|}{\|h\|}\to0
\]

nghĩa là khi dịch chuyển đủ nhỏ, sai số nhỏ hơn đáng kể so với độ lớn dịch chuyển. Chỉ yêu cầu \(r(h)\to0\) là chưa đủ, vì tính liên tục cũng cho phần thay đổi tiến về 0 nhưng không đảm bảo có một xấp xỉ tuyến tính tốt.

Ví dụ, hàm \(f(x)=|x|\) liên tục tại 0 nhưng không có một đường thẳng duy nhất mô tả tốt biến thiên từ cả hai phía tại đó.

### 2.4. Đạo hàm toàn phần là duy nhất

Nếu hai ánh xạ tuyến tính L và M đều thỏa định nghĩa, thì:

\[
\frac{\|(L-M)(h)\|}{\|h\|}\to0.
\]

Giả sử chọn một vector v bất kỳ và đặt \(h=tv\). Với \(t\ne0\):

\[
\frac{\|(L-M)(tv)\|}{\|tv\|}
=\frac{|t|\|(L-M)(v)\|}{|t|\|v\|}
=\frac{\|(L-M)(v)\|}{\|v\|}.
\]

Vế phải không phụ thuộc t. Vì giới hạn bằng 0, ta có \((L-M)(v)=0\). Điều này đúng với mọi v, nên L=M.

Do đó đạo hàm toàn phần tại một điểm, nếu tồn tại, là duy nhất.

## 3. Ma trận Jacobian

### 3.1. Định nghĩa

Với hàm:

\[
F:\mathbb R^n\rightarrow\mathbb R^m,
\]

nếu các đạo hàm riêng tồn tại, ma trận Jacobian được viết:

\[
\boxed{
J_F(a)=
\begin{bmatrix}
\dfrac{\partial f_1}{\partial x_1}&\cdots&
\dfrac{\partial f_1}{\partial x_n}\\
\vdots&\ddots&\vdots\\
\dfrac{\partial f_m}{\partial x_1}&\cdots&
\dfrac{\partial f_m}{\partial x_n}
\end{bmatrix}_{x=a}.
}
\]

J có m hàng và n cột.

Hàng i mô tả sự biến thiên bậc nhất của thành phần đầu ra \(f_i\); cột j mô tả ảnh hưởng bậc nhất của biến đầu vào \(x_j\).

### 3.2. Đạo hàm toàn phần qua Jacobian

Nếu F khả vi tại a, thì:

\[
\boxed{DF(a)(h)=J_F(a)h.}
\]

Do đó:

\[
F(a+h)=F(a)+J_F(a)h+o(\|h\|).
\]

Đây là dạng ma trận của xấp xỉ tuyến tính nhiều biến.

### 3.3. Hàm vô hướng và gradient

Với \(f:\mathbb R^n\to\mathbb R\), Jacobian chỉ có một hàng:

\[
J_f(a)=
\begin{bmatrix}
\dfrac{\partial f}{\partial x_1}&
\cdots&
\dfrac{\partial f}{\partial x_n}
\end{bmatrix}.
\]

Gradient thường được viết dưới dạng vector cột:

\[
\boxed{
\nabla f(a)=
\begin{bmatrix}
\dfrac{\partial f}{\partial x_1}\\
\vdots\\
\dfrac{\partial f}{\partial x_n}
\end{bmatrix}_{x=a}.
}
\]

Vì vậy:

\[
Df(a)(h)=\nabla f(a)^Th
=\nabla f(a)\cdot h.
\]

### 3.4. Kích thước cần được kiểm tra

Nếu F ánh xạ từ \(\mathbb R^3\) sang \(\mathbb R^2\), Jacobian có kích thước \(2\times3\). Khi nhân J với vector dịch chuyển h có 3 thành phần, kết quả có 2 thành phần, đúng với số chiều đầu ra.

Kiểm tra kích thước giúp tránh nhầm thứ tự hàng, cột hoặc dùng chuyển vị sai.

## 4. Liên hệ với đạo hàm riêng

### 4.1. Đạo hàm riêng đo biến thiên theo một trục

Với \(f(x,y)\), đạo hàm riêng theo x tại \((a,b)\):

\[
f_x(a,b)=
\lim_{t\to0}
\frac{f(a+t,b)-f(a,b)}{t},
\]

nếu giới hạn tồn tại.

Tương tự:

\[
f_y(a,b)=
\lim_{t\to0}
\frac{f(a,b+t)-f(a,b)}{t}.
\]

Mỗi đạo hàm riêng chỉ xét một hướng tọa độ tại một thời điểm.

### 4.2. Khả vi kéo theo có đạo hàm riêng

Nếu f khả vi toàn phần tại a, thì mọi đạo hàm riêng tại a đều tồn tại và các phần tử của Jacobian chính là các đạo hàm riêng đó.

Để thấy điều này, chọn \(h=te_j\), trong đó \(e_j\) là vector đơn vị theo trục j. Từ định nghĩa:

\[
f(a+te_j)=f(a)+tL(e_j)+o(|t|).
\]

Chia cho t rồi lấy giới hạn:

\[
\frac{\partial f}{\partial x_j}(a)=L(e_j).
\]

Các giá trị này xác định toàn bộ ánh xạ tuyến tính L.

### 4.3. Chiều ngược lại không đúng

Việc mọi đạo hàm riêng tồn tại tại a chưa đủ để kết luận hàm khả vi tại a. Các đạo hàm riêng chỉ kiểm tra biến thiên dọc theo các trục tọa độ, trong khi khả vi yêu cầu một xấp xỉ tuyến tính đúng khi tiến đến a theo mọi hướng.

Ta cần kiểm tra phần dư theo mọi vector h, không chỉ h nằm trên một trục.

### 4.4. Ví dụ có đạo hàm riêng nhưng không liên tục

Xét:

\[
f(x,y)=
\begin{cases}
\dfrac{x^2y}{x^4+y^2},&(x,y)\ne(0,0),\\[6pt]
0,&(x,y)=(0,0).
\end{cases}
\]

Trên hai trục tọa độ:

\[
f(h,0)=0,\qquad f(0,k)=0.
\]

Vì vậy:

\[
f_x(0,0)=0,\qquad f_y(0,0)=0.
\]

Nhưng theo đường cong \(y=x^2\), với \(x\ne0\):

\[
f(x,x^2)=
\frac{x^2x^2}{x^4+x^4}
=\frac12.
\]

Khi x tiến về 0, giá trị hàm dọc đường cong vẫn bằng \(1/2\), trong khi \(f(0,0)=0\). Hàm không liên tục tại gốc, nên không thể khả vi tại đó.

Ví dụ này cho thấy có đủ đạo hàm riêng tại một điểm vẫn chưa bảo đảm tính liên tục, càng chưa bảo đảm khả vi.

### 4.5. Ngay cả mọi đạo hàm theo hướng tồn tại cũng chưa đủ

Với ví dụ trên, xét hướng cố định \(v=(a,b)\). Khi \(b\ne0\):

\[
\begin{aligned}
D_vf(0,0)
&=\lim_{t\to0}\frac{f(ta,tb)-f(0,0)}{t}\\
&=\lim_{t\to0}
\frac{a^2b}{t^2a^4+b^2}\\
&=\frac{a^2}{b}.
\end{aligned}
\]

Nếu \(b=0\), đạo hàm theo hướng bằng 0. Các đạo hàm theo hướng này tồn tại nhưng phụ thuộc vào v theo một cách không tuyến tính. Một đạo hàm toàn phần phải là ánh xạ tuyến tính theo hướng h. Vì vậy hàm vẫn không khả vi tại gốc.

## 5. Điều kiện đủ để khả vi

### 5.1. Định lý về đạo hàm riêng liên tục

Một điều kiện đủ thường dùng:

Nếu các đạo hàm riêng bậc nhất của f tồn tại trong một lân cận mở của a và liên tục tại a, thì f khả vi toàn phần tại a.

Với hàm vector, áp dụng điều kiện này cho từng thành phần sẽ suy ra F khả vi.

### 5.2. Lớp hàm \(C^1\)

Nếu các đạo hàm riêng bậc nhất tồn tại và liên tục trên một miền mở, ta nói hàm thuộc lớp \(C^1\) trên miền đó.

Ta có:

\[
f\in C^1\Longrightarrow f\text{ khả vi}.
\]

Chiều ngược lại nói chung không đúng: một hàm có thể khả vi dù các đạo hàm riêng không liên tục tại điểm đó.

### 5.3. Trực giác chứng minh

Xét hàm hai biến và thay đổi từ \((a,b)\) sang \((a+h,b+k)\). Ta có thể tách biến thiên thành hai bước:

\[
\begin{aligned}
f(a+h,b+k)-f(a,b)
={}&[f(a+h,b+k)-f(a,b+k)]\\
&+[f(a,b+k)-f(a,b)].
\end{aligned}
\]

Dùng định lý giá trị trung bình một biến cho từng đoạn, biến thiên được biểu diễn bằng đạo hàm riêng tại những điểm gần \((a,b)\), nhân với h hoặc k.

Nếu các đạo hàm riêng liên tục tại \((a,b)\), chúng gần với giá trị tại điểm đó khi h,k nhỏ. Phần sai khác còn lại có tỷ lệ so với \(\sqrt{h^2+k^2}\) tiến về 0. Vì vậy phần tuyến tính chính là:

\[
f_x(a,b)h+f_y(a,b)k.
\]

### 5.4. Cách dùng trong bài tập

Với hàm gồm đa thức, hàm mũ, lượng giác và các phép hợp thông thường, các đạo hàm riêng thường liên tục trên miền xác định. Khi đó có thể dùng định lý trên để kết luận khả vi mà không cần tính trực tiếp giới hạn phần dư.

Ở điểm có mẫu số bằng 0, căn thức biên hoặc định nghĩa từng đoạn, cần kiểm tra miền xác định và tính liên tục của đạo hàm riêng cẩn thận.

## 6. Xấp xỉ tuyến tính

### 6.1. Công thức tổng quát

Nếu f khả vi tại a, xấp xỉ tuyến tính của f gần a là:

\[
\boxed{
L_f(x)=f(a)+\nabla f(a)^T(x-a).
}
\]

Trong đó \(x-a\) là vector dịch chuyển từ điểm gốc a đến điểm cần ước lượng.

Với hàm vector F:

\[
\boxed{
L_F(x)=F(a)+J_F(a)(x-a).
}
\]

### 6.2. Dạng hai biến

Với \(f(x,y)\) khả vi tại \((a,b)\):

\[
\boxed{
\begin{aligned}
L(x,y)={}&f(a,b)\\
&+f_x(a,b)(x-a)\\
&+f_y(a,b)(y-b).
\end{aligned}
}
\]

Đây là mặt phẳng tuyến tính gần đúng cho đồ thị z=f(x,y).

### 6.3. Ý nghĩa hình học

Đồ thị của hàm hai biến là một mặt trong không gian ba chiều. Nếu hàm khả vi tại \((a,b)\), mặt phẳng:

\[
z=L(x,y)
\]

là mặt phẳng tiếp xúc theo nghĩa xấp xỉ bậc nhất tại điểm \((a,b,f(a,b))\).

Mặt phẳng này có cùng giá trị hàm tại điểm gốc và cùng các độ dốc theo hai trục tọa độ.

### 6.4. Ví dụ tính xấp xỉ

Cho:

\[
f(x,y)=x^2+3xy+y^2
\]

và điểm \(a=(1,-1)\).

Giá trị tại điểm:

\[
f(1,-1)=1-3+1=-1.
\]

Đạo hàm riêng:

\[
f_x=2x+3y,\qquad f_y=3x+2y.
\]

Tại \((1,-1)\):

\[
f_x(1,-1)=-1,\qquad f_y(1,-1)=1.
\]

Vậy:

\[
\boxed{
L(x,y)=-1-(x-1)+(y+1).
}
\]

Rút gọn:

\[
L(x,y)=-x+y+1.
\]

Nếu cần ước lượng tại \((1.02,-0.97)\):

\[
L(1.02,-0.97)
=-1.02-0.97+1=-0.99.
\]

Giá trị thật:

\[
f(1.02,-0.97)=1.02^2+3(1.02)(-0.97)+(-0.97)^2
=-0.9869.
\]

Sai số tuyệt đối bằng \(0.0031\), đúng bằng phần dư bậc hai:

\[
0.02^2+3(0.02)(0.03)+0.03^2=0.0031.
\]

Sai số nhỏ so với giá trị hàm và có bậc hai theo độ dịch chuyển.

### 6.5. Mặt phẳng tiếp xúc

Với \(z=f(x,y)\), phương trình mặt phẳng tiếp xúc tại \((a,b,f(a,b))\):

\[
\boxed{
z-f(a,b)
=f_x(a,b)(x-a)+f_y(a,b)(y-b).
}
\]

Nếu cả hai đạo hàm riêng bằng 0, mặt phẳng tiếp xúc nằm ngang. Điểm đó có thể là cực trị hoặc điểm yên ngựa; chỉ riêng gradient bằng 0 chưa đủ phân loại.

## 7. Sai số của xấp xỉ tuyến tính

### 7.1. Phần dư bậc nhỏ hơn một

Khả vi tại a có nghĩa:

\[
f(a+h)=f(a)+Df(a)h+r(h)
\]

với:

\[
\lim_{h\to0}\frac{|r(h)|}{\|h\|}=0.
\]

Ký hiệu \(r(h)=o(\|h\|)\) nói rằng sai số nhỏ hơn bậc nhất.

### 7.2. Phân biệt \(o(\|h\|)\) và \(O(\|h\|^2)\)

Nếu:

\[
r(h)=O(\|h\|^2),
\]

thì tồn tại hằng số C và lân cận của 0 sao cho:

\[
|r(h)|\leq C\|h\|^2.
\]

Điều này mạnh hơn \(r(h)=o(\|h\|)\), vì:

\[
\frac{C\|h\|^2}{\|h\|}=C\|h\|\to0.
\]

Khả vi chỉ đảm bảo sai số là \(o(\|h\|)\), không nhất thiết là \(O(\|h\|^2)\). Muốn có cận bậc hai, thường cần giả thiết đạo hàm bậc hai bị chặn trong một lân cận.

### 7.3. Cận sai số từ Hessian

Nếu f có đạo hàm bậc hai liên tục trên đoạn nối a với a+h, và chuẩn toán tử của Hessian bị chặn bởi M trên đoạn đó, thì:

\[
\boxed{
|f(a+h)-f(a)-\nabla f(a)^Th|
\leq\frac{M}{2}\|h\|_2^2.
}
\]

Đây là một cận phần dư Taylor bậc nhất. Nó cho phép định lượng độ tin cậy của xấp xỉ.

### 7.4. Ví dụ với hàm bậc hai

Với:

\[
f(x,y)=x^2+3xy+y^2
\]

tại \((1,-1)\), đặt \(h=(h_1,h_2)\). Ta có:

\[
\begin{aligned}
f(1+h_1,-1+h_2)
={}&-1-h_1+h_2\\
&+h_1^2+3h_1h_2+h_2^2.
\end{aligned}
\]

Phần tuyến tính là:

\[
-1-h_1+h_2,
\]

còn phần dư:

\[
r(h)=h_1^2+3h_1h_2+h_2^2.
\]

Vì các số hạng đều có bậc hai:

\[
r(h)=O(\|h\|_2^2).
\]

## 8. Đạo hàm theo hướng và gradient

### 8.1. Đạo hàm theo hướng

Với vector hướng đơn vị \(u\), đạo hàm theo hướng của f tại a là:

\[
D_uf(a)=
\lim_{t\to0}
\frac{f(a+tu)-f(a)}{t},
\]

nếu giới hạn tồn tại.

Nếu f khả vi tại a, thay khai triển khả vi:

\[
f(a+tu)=f(a)+tDf(a)u+o(|t|).
\]

Suy ra:

\[
\boxed{
D_uf(a)=\nabla f(a)^Tu.
}
\]

### 8.2. Hướng tăng nhanh nhất

Theo bất đẳng thức Cauchy–Schwarz:

\[
\nabla f(a)^Tu
\leq\|\nabla f(a)\|_2\|u\|_2.
\]

Với \(\|u\|_2=1\), đạo hàm theo hướng lớn nhất là:

\[
\boxed{
\max_{\|u\|_2=1}D_uf(a)=\|\nabla f(a)\|_2.
}
\]

Nếu gradient khác 0, hướng tăng nhanh nhất là:

\[
u=\frac{\nabla f(a)}{\|\nabla f(a)\|_2}.
\]

Hướng giảm nhanh nhất là hướng ngược lại.

### 8.3. Gradient vuông góc đường đồng mức

Đường đồng mức của hàm hai biến được xác định bởi:

\[
f(x,y)=c.
\]

Tại điểm gradient khác 0, vector gradient vuông góc với tiếp tuyến của đường đồng mức. Điều này giải thích vì sao gradient chỉ hướng tăng nhanh nhất và thường được dùng trong các thuật toán tối ưu.

## 9. Đạo hàm của hàm vector

### 9.1. Xấp xỉ tuyến tính vector

Với:

\[
F:\mathbb R^n\to\mathbb R^m,
\]

nếu F khả vi tại a:

\[
\boxed{
F(a+h)=F(a)+J_F(a)h+o(\|h\|).
}
\]

Mỗi hàng của Jacobian tạo xấp xỉ tuyến tính cho một thành phần đầu ra.

### 9.2. Ví dụ

Cho:

\[
F(x,y)=
\begin{bmatrix}
x^2+y\\
xy
\end{bmatrix}.
\]

Jacobian:

\[
J_F(x,y)=
\begin{bmatrix}
2x&1\\
y&x
\end{bmatrix}.
\]

Tại \(a=(1,2)\):

\[
F(1,2)=
\begin{bmatrix}3\\2\end{bmatrix},
\qquad
J_F(1,2)=
\begin{bmatrix}
2&1\\
2&1
\end{bmatrix}.
\]

Với dịch chuyển \(h=(h_1,h_2)^T\), xấp xỉ:

\[
F(1+h_1,2+h_2)
\approx
\begin{bmatrix}3\\2\end{bmatrix}
+
\begin{bmatrix}
2&1\\
2&1
\end{bmatrix}
\begin{bmatrix}h_1\\h_2\end{bmatrix}.
\]

### 9.3. Đạo hàm là phép biến đổi cục bộ

Ma trận Jacobian mô tả cách một vùng rất nhỏ quanh a bị biến dạng ở bậc nhất. Nó có thể:

- Kéo giãn theo một số hướng.
- Co lại theo một số hướng.
- Xoay hoặc phản xạ.
- Chiếu mất một số chiều nếu hạng không đầy đủ.

SVD của Jacobian có thể mô tả chính xác các hệ số co giãn và hướng tương ứng.

## 10. Quy tắc dây chuyền

### 10.1. Hàm hợp

Cho:

\[
F:\mathbb R^n\to\mathbb R^m,\qquad
G:\mathbb R^m\to\mathbb R^p.
\]

Nếu F khả vi tại a và G khả vi tại \(F(a)\), thì hàm hợp \(G\circ F\) khả vi tại a và:

\[
\boxed{
D(G\circ F)(a)=DG(F(a))\,DF(a).
}
\]

Ở dạng ma trận:

\[
\boxed{
J_{G\circ F}(a)
=J_G(F(a))J_F(a).
}
\]

Thứ tự nhân rất quan trọng: Jacobian của G đứng bên trái, Jacobian của F đứng bên phải.

### 10.2. Ý nghĩa

Một thay đổi nhỏ h ở đầu vào được F biến thành thay đổi gần \(J_F(a)h\). Sau đó G biến đổi thay đổi này gần:

\[
J_G(F(a))J_F(a)h.
\]

Vì vậy đạo hàm của hàm hợp là tích các ánh xạ tuyến tính cục bộ theo đúng thứ tự áp dụng.

### 10.3. Ví dụ

Đặt:

\[
F(x,y)=
\begin{bmatrix}
x+y\\
xy
\end{bmatrix},
\qquad
G(u,v)=u^2+v.
\]

Hàm hợp:

\[
H(x,y)=(x+y)^2+xy.
\]

Ta có:

\[
J_F(x,y)=
\begin{bmatrix}
1&1\\
y&x
\end{bmatrix},
\]

và:

\[
J_G(u,v)=
\begin{bmatrix}2u&1\end{bmatrix}.
\]

Thay \(u=x+y\), rồi nhân:

\[
\begin{aligned}
J_H(x,y)
&=
\begin{bmatrix}2(x+y)&1\end{bmatrix}
\begin{bmatrix}
1&1\\
y&x
\end{bmatrix}\\
&=
\begin{bmatrix}
2(x+y)+y&2(x+y)+x
\end{bmatrix}.
\end{aligned}
\]

Tính trực tiếp:

\[
H_x=2(x+y)+y,\qquad
H_y=2(x+y)+x,
\]

cho kết quả giống nhau.

## 11. Xấp xỉ tuyến tính trong tính toán

### 11.1. Lan truyền sai số đầu vào

Giả sử đầu vào x được đo với sai số nhỏ \(\Delta x\). Với hàm vô hướng khả vi:

\[
\Delta f\approx\nabla f(x)^T\Delta x.
\]

Do đó:

\[
|\Delta f|
\lesssim\|\nabla f(x)\|_2\|\Delta x\|_2.
\]

Gradient lớn cho biết đầu ra nhạy với sai số đầu vào theo một số hướng.

### 11.2. Lan truyền sai số cho hàm vector

Với \(F:\mathbb R^n\to\mathbb R^m\):

\[
\Delta F\approx J_F(x)\Delta x.
\]

Suy ra:

\[
\|\Delta F\|_2
\lesssim\|J_F(x)\|_2\|\Delta x\|_2.
\]

Chuẩn phổ của Jacobian là hệ số khuếch đại sai số lớn nhất ở bậc nhất.

### 11.3. Ví dụ kỹ thuật

Một cảm biến đo hai đại lượng x và y, sau đó phần mềm tính:

\[
f(x,y)=x^2+3xy+y^2.
\]

Nếu cảm biến có sai số nhỏ \(\Delta x,\Delta y\), thay đổi đầu ra gần đúng:

\[
\Delta f\approx(2x+3y)\Delta x
+(3x+2y)\Delta y.
\]

Biểu thức cho biết mỗi sai số đo đóng góp vào sai số kết quả như thế nào tại trạng thái hiện tại.

## 12. Khả vi và tính liên tục

### 12.1. Khả vi kéo theo liên tục

Nếu f khả vi tại a:

\[
f(a+h)-f(a)=Df(a)h+o(\|h\|).
\]

Vì ánh xạ tuyến tính liên tục trong không gian hữu hạn chiều:

\[
\|Df(a)h\|\leq C\|h\|
\]

với một hằng số C thích hợp. Khi h tiến về 0, cả hai phần đều tiến về 0. Do đó:

\[
\boxed{
f\text{ khả vi tại a}
\Longrightarrow
f\text{ liên tục tại a}.
}
\]

### 12.2. Liên tục không kéo theo khả vi

Hàm:

\[
f(x)=|x|
\]

liên tục tại 0 nhưng không khả vi tại 0 vì đạo hàm trái là -1 và đạo hàm phải là 1.

Xét trong hai biến:

\[
g(x,y)=\sqrt{x^2+y^2}.
\]

g liên tục tại gốc nhưng không có xấp xỉ tuyến tính duy nhất thỏa điều kiện khả vi tại đó.

### 12.3. Chuỗi suy luận

Một số quan hệ cần nhớ:

\[
\text{khả vi}
\Longrightarrow
\text{liên tục}
\Longrightarrow
\text{không nhất thiết khả vi}.
\]

Đạo hàm riêng tồn tại tại một điểm không đủ để kết luận khả vi. Đạo hàm riêng liên tục trong một lân cận là một điều kiện đủ thuận tiện.

## 13. Khả vi liên tục và các lớp \(C^k\)

### 13.1. Lớp \(C^1\)

Hàm thuộc \(C^1\) nếu các đạo hàm riêng bậc nhất tồn tại và liên tục trên miền mở. Khi đó hàm khả vi tại mọi điểm trong miền.

### 13.2. Lớp \(C^2\)

Hàm thuộc \(C^2\) nếu các đạo hàm riêng đến bậc hai tồn tại và liên tục. Khi đó có thể dùng Hessian để mô tả độ cong và xây dựng khai triển Taylor bậc hai.

### 13.3. Lớp \(C^k\)

Tổng quát, \(C^k\) là lớp hàm có các đạo hàm riêng liên tục đến bậc k. Các lớp này giúp nêu điều kiện trơn cho định lý và thuật toán.

### 13.4. Hàm trơn

Hàm thuộc \(C^\infty\) nếu có đạo hàm liên tục ở mọi bậc. Các hàm đa thức, hàm mũ và lượng giác là những ví dụ trơn trên miền xác định thích hợp.

## 14. Liên hệ với Taylor nhiều biến

### 14.1. Khai triển bậc nhất

Khả vi chính là khả năng xấp xỉ hàm bằng đa thức bậc nhất:

\[
f(a+h)=f(a)+\nabla f(a)^Th+o(\|h\|).
\]

Đây là khai triển Taylor bậc nhất theo nghĩa phần dư nhỏ hơn bậc nhất.

### 14.2. Khai triển bậc hai

Nếu f có đạo hàm bậc hai liên tục, ta có:

\[
\boxed{
f(a+h)=f(a)+\nabla f(a)^Th
+\frac12h^TH_f(a)h+o(\|h\|^2),
}
\]

trong đó \(H_f(a)\) là ma trận Hessian:

\[
H_f(a)=
\begin{bmatrix}
f_{x_1x_1}&\cdots&f_{x_1x_n}\\
\vdots&\ddots&\vdots\\
f_{x_nx_1}&\cdots&f_{x_nx_n}
\end{bmatrix}_{x=a}.
\]

### 14.3. Vì sao bậc hai hữu ích?

Xấp xỉ bậc nhất chỉ mô tả độ dốc. Thành phần Hessian mô tả độ cong, giúp đánh giá:

- Hàm tăng hay giảm theo từng hướng.
- Điểm dừng là cực tiểu, cực đại hay yên ngựa.
- Độ lớn sai số của xấp xỉ tuyến tính.
- Bước cập nhật trong các thuật toán tối ưu bậc hai.

## 15. Ứng dụng trong khoa học máy tính

### 15.1. Tối ưu hóa và học máy

Một hàm mất mát thường phụ thuộc nhiều tham số:

\[
J(\theta_1,\ldots,\theta_n).
\]

Gradient mô tả hướng tăng nhanh nhất. Để giảm hàm mất mát, gradient descent cập nhật:

\[
\boxed{
\theta_{k+1}=\theta_k-\eta\nabla J(\theta_k),
}
\]

với \(\eta>0\) là tốc độ học.

Xấp xỉ tuyến tính giúp hiểu vì sao một bước nhỏ theo hướng gradient âm có thể làm giảm hàm khi gradient khác 0 và bước đủ nhỏ.

### 15.2. Lan truyền ngược

Mạng nơ-ron là hợp của nhiều hàm vector. Quy tắc dây chuyền cho phép nhân các Jacobian theo từng lớp để tính gradient của hàm mất mát theo tham số.

Lan truyền ngược (backpropagation) là cách tổ chức phép tính này hiệu quả, tránh tạo và nhân tường minh toàn bộ Jacobian lớn khi chỉ cần các tích vector–Jacobian.

### 15.3. Đồ họa máy tính

Phép biến đổi tọa độ, phép chiếu và biến dạng hình học có thể được xấp xỉ cục bộ bằng Jacobian. Điều này hữu ích khi tính hướng pháp tuyến, độ biến thiên diện tích và ánh xạ texture.

### 15.4. Mô phỏng vật lý

Trong mô hình nhiều biến, đạo hàm toàn phần cho biết một thay đổi nhỏ của trạng thái ảnh hưởng đến đầu ra. Nó được dùng trong tuyến tính hóa hệ động lực, phân tích ổn định và thiết kế bộ điều khiển.

### 15.5. Ước lượng và độ nhạy

Trong thống kê và khoa học dữ liệu, Jacobian mô tả độ nhạy của các đại lượng dự đoán theo tham số. Nó hỗ trợ xấp xỉ sai số, lan truyền hiệp phương sai và đánh giá khả năng nhận dạng tham số.

## 16. Quy trình kiểm tra khả vi và lập xấp xỉ

Khi gặp một hàm nhiều biến:

1. **Xác định miền:** kiểm tra điểm đang xét có nằm trong miền mở của hàm hay không.
2. **Tính đạo hàm riêng:** lập gradient hoặc Jacobian nếu các đạo hàm tồn tại.
3. **Kiểm tra điều kiện đủ:** nếu các đạo hàm riêng liên tục gần điểm, có thể kết luận hàm khả vi.
4. **Nếu điều kiện đủ không áp dụng:** quay lại định nghĩa, tìm ánh xạ tuyến tính ứng viên và kiểm tra phần dư.
5. **Viết xấp xỉ:** dùng \(f(a)+\nabla f(a)^T(x-a)\) hoặc \(F(a)+J_F(a)(x-a)\).
6. **Ước lượng sai số:** dùng phần dư bậc nhỏ hoặc cận Hessian nếu có giả thiết bậc hai.
7. **Kiểm tra kích thước:** bảo đảm Jacobian nhân đúng vector dịch chuyển.
8. **Thế một điểm gần:** so sánh xấp xỉ với giá trị thật nếu có thể tính được.

Không nên chỉ thấy các đạo hàm riêng tồn tại rồi kết luận khả vi. Tại điểm đặc biệt, cần kiểm tra tính liên tục và phần dư theo mọi hướng.

## 17. Những lỗi thường gặp

- **Đồng nhất đạo hàm riêng với đạo hàm toàn phần:** đạo hàm riêng chỉ kiểm tra các hướng tọa độ.
- **Cho rằng có mọi đạo hàm riêng là đủ:** điều đó không bảo đảm hàm liên tục hoặc khả vi.
- **Chỉ kiểm tra theo một vài đường:** khả vi yêu cầu giới hạn phần dư đúng theo mọi cách tiến đến điểm.
- **Nhầm đạo hàm theo hướng với khả vi:** mọi đạo hàm theo hướng có thể tồn tại nhưng phụ thuộc hướng không tuyến tính.
- **Quên điều kiện phần dư:** cần \(r(h)=o(\|h\|)\), không chỉ \(r(h)\to0\).
- **Nhầm kích thước Jacobian:** hàm từ \(\mathbb R^n\) sang \(\mathbb R^m\) có Jacobian m hàng, n cột.
- **Nhầm gradient hàng và cột:** quy ước phổ biến là gradient cột, còn Jacobian của hàm vô hướng là hàng chuyển vị của gradient.
- **Dùng sai điểm trong quy tắc dây chuyền:** Jacobian của hàm ngoài phải tính tại giá trị đầu ra của hàm trong.
- **Đảo thứ tự nhân Jacobian:** \(J_G(F(a))J_F(a)\), không phải thứ tự ngược.
- **Dùng xấp xỉ xa điểm khai triển:** xấp xỉ tuyến tính chỉ được bảo đảm tốt khi dịch chuyển đủ nhỏ.
- **Khẳng định sai số luôn bậc hai:** khả vi chỉ đảm bảo phần dư \(o(\|h\|)\); cận bậc hai cần giả thiết mạnh hơn.
- **Quên tâm khai triển:** phải dùng \(x-a\), không phải x, khi khai triển tại a khác gốc.
- **Kết luận gradient bằng 0 là cực trị:** còn phải xét Hessian hoặc các điều kiện khác.

## 18. Tự kiểm tra

1. Định nghĩa khả vi toàn phần tại một điểm bằng phần dư.
2. Vì sao ánh xạ tuyến tính trong định nghĩa khả vi có thể biểu diễn bằng ma trận?
3. Jacobian của hàm \(F:\mathbb R^n\to\mathbb R^m\) có kích thước bao nhiêu?
4. Gradient liên hệ với Jacobian của hàm vô hướng như thế nào?
5. Khả vi kéo theo những tính chất nào về đạo hàm riêng và tính liên tục?
6. Vì sao đạo hàm riêng tồn tại chưa đủ để kết luận khả vi?
7. Phát biểu một điều kiện đủ phổ biến để hàm khả vi.
8. Viết công thức xấp xỉ tuyến tính của hàm vô hướng nhiều biến.
9. Đạo hàm theo hướng liên hệ với gradient ra sao khi hàm khả vi?
10. Phát biểu quy tắc dây chuyền cho hàm vector.
11. Phân biệt \(o(\|h\|)\) và \(O(\|h\|^2)\).
12. Jacobian được dùng thế nào trong lan truyền sai số?
13. Vì sao xấp xỉ tuyến tính hữu ích trong gradient descent?
14. Khi nào cần dùng Hessian để đánh giá sai số?

**Gợi ý trả lời:**

1. Tồn tại ánh xạ tuyến tính L sao cho \(f(a+h)=f(a)+L(h)+r(h)\) và \(r(h)/\|h\|\to0\).
2. Trong không gian hữu hạn chiều, mọi ánh xạ tuyến tính đều có biểu diễn ma trận theo các cơ sở đã chọn.
3. \(m\times n\).
4. Jacobian là hàng \(\nabla f(a)^T\) theo quy ước gradient cột.
5. Mọi đạo hàm riêng tồn tại và hàm liên tục tại điểm.
6. Đạo hàm riêng chỉ kiểm tra biến thiên dọc trục, không kiểm tra phần dư theo mọi hướng.
7. Các đạo hàm riêng bậc nhất tồn tại trong lân cận và liên tục tại điểm.
8. \(L_f(x)=f(a)+\nabla f(a)^T(x-a)\).
9. \(D_uf(a)=\nabla f(a)^Tu\) với u là hướng đơn vị.
10. \(J_{G\circ F}(a)=J_G(F(a))J_F(a)\).
11. \(o(\|h\|)\) yêu cầu tỷ lệ với \(\|h\|\) tiến về 0; \(O(\|h\|^2)\) chặn sai số bởi một hằng số nhân bình phương độ dịch chuyển và mạnh hơn.
12. \(\Delta F\approx J_F(x)\Delta x\).
13. Gradient cho hướng tăng nhanh nhất; đi ngược hướng đó với bước đủ nhỏ thường làm giảm hàm.
14. Khi cần cận sai số bậc hai hoặc mô tả độ cong và điều kiện cực trị.

## 19. Kết nối với các chủ đề tiếp theo

Khả vi toàn phần là điều kiện để một hàm nhiều biến có mô hình tuyến tính cục bộ duy nhất. Đạo hàm toàn phần được biểu diễn bởi Jacobian; với hàm vô hướng, Jacobian liên hệ trực tiếp với gradient. Xấp xỉ tuyến tính cho biết thay đổi đầu ra gần đúng bằng đạo hàm nhân với thay đổi đầu vào, còn phần dư phải nhỏ hơn bậc nhất.

Các khái niệm này là nền tảng cho quy tắc dây chuyền, khai triển Taylor, tối ưu hóa nhiều biến, lan truyền ngược, phân tích độ nhạy và tuyến tính hóa hệ thống. Khi áp dụng, cần phân biệt sự tồn tại của đạo hàm riêng với khả vi thực sự, kiểm tra kích thước ma trận và chỉ tin cậy xấp xỉ trong vùng đủ gần điểm khai triển.
