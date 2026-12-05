# Phân phối biên và phân phối có điều kiện

Khi nghiên cứu hai đại lượng ngẫu nhiên cùng lúc, ta thường biết phân phối của chúng một cách đồng thời. Tuy nhiên, nhiều câu hỏi chỉ quan tâm đến một đại lượng, hoặc muốn biết một đại lượng thay đổi thế nào khi đã biết giá trị của đại lượng kia. **Phân phối biên** trả lời câu hỏi thứ nhất bằng cách loại bỏ biến còn lại khỏi phân phối đồng thời. **Phân phối có điều kiện** mô tả phân phối của một biến khi đã biết thông tin về biến khác.

Hai khái niệm này xuất hiện trong phân tích dữ liệu, mô hình dự đoán, suy luận thống kê và các thuật toán học máy. Chúng giúp chuyển từ mô hình xác suất chung sang thông tin riêng lẻ hoặc thông tin sau khi quan sát một điều kiện.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Nắm vững phân phối biên và có điều kiện giúp diễn giải dữ liệu ngẫu nhiên, mô hình hóa sự phụ thuộc và tính xác suất sau khi có quan sát.

## 1. Phân phối đồng thời của hai biến ngẫu nhiên

Cho hai biến ngẫu nhiên \(X\) và \(Y\). **Phân phối đồng thời** (joint distribution) mô tả xác suất các giá trị của \(X\) và \(Y\) xảy ra cùng nhau.

Với biến ngẫu nhiên rời rạc, hàm khối xác suất đồng thời (joint probability mass function, joint PMF) là:

\[
p_{X,Y}(x,y)=P(X=x,Y=y).
\]

Hàm này phải thỏa:

\[
p_{X,Y}(x,y)\geq0
\]

và:

\[
\sum_x\sum_y p_{X,Y}(x,y)=1.
\]

Tổng được lấy trên mọi cặp giá trị có thể có của \(X\) và \(Y\).

Với biến ngẫu nhiên liên tục, phân phối đồng thời thường được mô tả bằng mật độ xác suất đồng thời \(f_{X,Y}(x,y)\). Mật độ không âm và có tích phân trên toàn mặt phẳng bằng 1:

\[
f_{X,Y}(x,y)\geq0,\qquad
\int_{-\infty}^{\infty}\int_{-\infty}^{\infty}
f_{X,Y}(x,y)\,dx\,dy=1.
\]

Xác suất để \((X,Y)\) rơi vào một miền \(D\) được tính bằng:

\[
P((X,Y)\in D)=\iint_D f_{X,Y}(x,y)\,dx\,dy.
\]

Phân phối đồng thời là nguồn thông tin để suy ra phân phối biên và phân phối có điều kiện.

## 2. Phân phối biên của biến ngẫu nhiên rời rạc

**Phân phối biên** (marginal distribution) của \(X\) mô tả xác suất của \(X\) mà không phân biệt \(Y\) nhận giá trị nào. Để tính xác suất \(X=x\), ta cộng xác suất đồng thời trên tất cả giá trị có thể của \(Y\):

\[
\boxed{p_X(x)=\sum_y p_{X,Y}(x,y).}
\]

Tương tự:

\[
\boxed{p_Y(y)=\sum_x p_{X,Y}(x,y).}
\]

Đây là phép **lấy tổng theo biến còn lại** (marginalization).

### Ví dụ: bảng phân phối đồng thời

Giả sử \(X\) là số lỗi được phát hiện trong một phiên kiểm thử, nhận các giá trị \(0,1,2\). Biến \(Y\) cho biết phiên kiểm thử thuộc loại A hoặc B. Phân phối đồng thời được cho bởi bảng:

| \(X\) | \(Y=A\) | \(Y=B\) | Tổng hàng |
|---:|---:|---:|---:|
| 0 | 0,10 | 0,20 | 0,30 |
| 1 | 0,20 | 0,10 | 0,30 |
| 2 | 0,10 | 0,30 | 0,40 |
| **Tổng cột** | **0,40** | **0,60** | **1,00** |

Mỗi ô trong bảng là xác suất đồng thời. Tổng các ô bằng 1, nên đây là một phân phối hợp lệ.

Để tìm phân phối biên của \(X\), cộng theo từng hàng:

\[
\begin{aligned}
p_X(0)&=0,10+0,20=0,30,\\
p_X(1)&=0,20+0,10=0,30,\\
p_X(2)&=0,10+0,30=0,40.
\end{aligned}
\]

Để tìm phân phối biên của \(Y\), cộng theo từng cột:

\[
\begin{aligned}
p_Y(A)&=0,10+0,20+0,10=0,40,\\
p_Y(B)&=0,20+0,10+0,30=0,60.
\end{aligned}
\]

Phân phối biên trả lời các câu hỏi riêng:

- Xác suất một phiên có đúng một lỗi là \(P(X=1)=0,30\).
- Xác suất phiên thuộc loại B là \(P(Y=B)=0,60\).

Khi lấy phân phối biên, ta không còn giữ thông tin về cách \(X\) kết hợp với từng giá trị của \(Y\). Thông tin phụ thuộc có thể bị mất sau phép cộng.

## 3. Phân phối biên của biến ngẫu nhiên liên tục

Với mật độ đồng thời \(f_{X,Y}(x,y)\), mật độ biên của \(X\) được tính bằng cách tích phân theo \(y\):

\[
\boxed{f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy.}
\]

Tương tự:

\[
\boxed{f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx.}
\]

Nếu miền mà mật độ đồng thời khác 0 bị giới hạn, ta chỉ cần tích phân trên miền tương ứng; ngoài miền đó mật độ bằng 0.

### Ví dụ: mật độ đều trên một tam giác

Cho mật độ đồng thời:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<y<x<1,\\
0,&\text{các trường hợp khác.}
\end{cases}
\]

Miền có mật độ dương là tam giác nằm dưới đường \(y=x\), phía trên \(y=0\), với \(0<x<1\).

Trước tiên, kiểm tra tổng xác suất:

\[
\int_0^1\int_0^x 2\,dy\,dx
=\int_0^1 2x\,dx
=1.
\]

Vậy đây là mật độ xác suất hợp lệ.

Với \(0<x<1\), mật độ biên của \(X\) là:

\[
\begin{aligned}
f_X(x)
&=\int_0^x2\,dy\\
&=2x.
\end{aligned}
\]

Ngoài khoảng \((0,1)\), \(f_X(x)=0\).

Với \(0<y<1\), mật độ biên của \(Y\) là:

\[
\begin{aligned}
f_Y(y)
&=\int_y^1 2\,dx\\
&=2(1-y).
\end{aligned}
\]

Ngoài khoảng \((0,1)\), \(f_Y(y)=0\).

Ta có thể kiểm tra:

\[
\int_0^1 2x\,dx=1,\qquad
\int_0^1 2(1-y)\,dy=1.
\]

Hai mật độ biên đều tích phân bằng 1.

### Phân phối biên và hàm phân phối tích lũy

Hàm phân phối tích lũy đồng thời là:

\[
F_{X,Y}(x,y)=P(X\leq x,Y\leq y).
\]

Các hàm phân phối tích lũy biên có thể lấy bằng giới hạn:

\[
F_X(x)=\lim_{y\to+\infty}F_{X,Y}(x,y),
\]

\[
F_Y(y)=\lim_{x\to+\infty}F_{X,Y}(x,y).
\]

Với biến liên tục có mật độ, lấy đạo hàm hàm phân phối biên theo biến tương ứng sẽ thu được mật độ biên tại những điểm thích hợp.

## 4. Phân phối có điều kiện của biến rời rạc

Khi đã biết \(Y=y\), ta quan tâm đến phân phối của \(X\) trong những trường hợp mà điều kiện \(Y=y\) xảy ra. Nếu \(P(Y=y)>0\), xác suất có điều kiện là:

\[
P(X=x\mid Y=y)
=\frac{P(X=x,Y=y)}{P(Y=y)}.
\]

Do đó:

\[
\boxed{
p_{X\mid Y}(x\mid y)
=\frac{p_{X,Y}(x,y)}{p_Y(y)}
}
\]

khi \(p_Y(y)>0\).

Tương tự, nếu \(p_X(x)>0\):

\[
\boxed{
p_{Y\mid X}(y\mid x)
=\frac{p_{X,Y}(x,y)}{p_X(x)}.
}
\]

### Tính phân phối có điều kiện từ bảng ví dụ

Sử dụng bảng ở phần 2. Ta biết \(Y=A\) có xác suất \(0,40\). Khi đó:

\[
\begin{aligned}
P(X=0\mid Y=A)&=\frac{0,10}{0,40}=0,25,\\
P(X=1\mid Y=A)&=\frac{0,20}{0,40}=0,50,\\
P(X=2\mid Y=A)&=\frac{0,10}{0,40}=0,25.
\end{aligned}
\]

Phân phối có điều kiện của \(X\) khi \(Y=A\):

| Giá trị \(x\) | \(P(X=x\mid Y=A)\) |
|---:|---:|
| 0 | 0,25 |
| 1 | 0,50 |
| 2 | 0,25 |
| **Tổng** | **1,00** |

Nếu biết \(Y=B\), ta chia các xác suất trong cột B cho \(0,60\):

\[
\begin{aligned}
P(X=0\mid Y=B)&=\frac{0,20}{0,60}=\frac13,\\
P(X=1\mid Y=B)&=\frac{0,10}{0,60}=\frac16,\\
P(X=2\mid Y=B)&=\frac{0,30}{0,60}=\frac12.
\end{aligned}
\]

Mỗi phân phối có điều kiện đều có tổng bằng 1. Phân phối của \(X\) thay đổi theo thông tin về \(Y\), cho thấy hai biến có thể phụ thuộc nhau.

## 5. Phân phối có điều kiện của biến liên tục

Với biến liên tục, xác suất tại một điểm thường bằng 0:

\[
P(Y=y)=0.
\]

Vì vậy, không thể thay trực tiếp \(P(Y=y)\) vào mẫu số của công thức xác suất có điều kiện như trường hợp rời rạc. Ta dùng mật độ có điều kiện.

Nếu \(f_Y(y)>0\), mật độ có điều kiện của \(X\) khi \(Y=y\) được viết:

\[
\boxed{
f_{X\mid Y}(x\mid y)
=\frac{f_{X,Y}(x,y)}{f_Y(y)}.
}
\]

Tương tự, nếu \(f_X(x)>0\):

\[
\boxed{
f_{Y\mid X}(y\mid x)
=\frac{f_{X,Y}(x,y)}{f_X(x)}.
}
\]

Các công thức được hiểu tại những giá trị điều kiện mà mật độ biên dương và theo nghĩa gần khắp nơi. Trong xác suất liên tục, phân phối có điều kiện tại từng điểm có xác suất 0 cần được xác định thông qua một phiên bản phân phối có điều kiện; công thức mật độ là cách dùng chuẩn trong các mô hình có mật độ đồng thời.

### Kiểm tra mật độ có điều kiện

Với mỗi \(y\) hợp lệ, mật độ có điều kiện phải không âm và tích phân theo \(x\) bằng 1:

\[
\int_{-\infty}^{\infty}f_{X\mid Y}(x\mid y)\,dx=1.
\]

Thật vậy:

\[
\begin{aligned}
\int_{-\infty}^{\infty}f_{X\mid Y}(x\mid y)\,dx
&=\frac{1}{f_Y(y)}
\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx\\
&=\frac{f_Y(y)}{f_Y(y)}=1.
\end{aligned}
\]

Điều kiện \(f_Y(y)>0\) cho phép phép chia này.

### Ví dụ: phân phối có điều kiện trong miền tam giác

Với mật độ đồng thời ở phần 3:

\[
f_{X,Y}(x,y)=2\quad\text{khi }0<y<x<1,
\]

ta đã tìm được:

\[
f_X(x)=2x,\qquad 0<x<1,
\]

\[
f_Y(y)=2(1-y),\qquad 0<y<1.
\]

Với \(0<x<1\), mật độ có điều kiện của \(Y\) khi biết \(X=x\) là:

\[
f_{Y\mid X}(y\mid x)
=\frac{2}{2x}
=\frac1x,\qquad 0<y<x.
\]

Ngoài khoảng \(0<y<x\), mật độ bằng 0. Kiểm tra:

\[
\int_0^x\frac1x\,dy=1.
\]

Như vậy, khi biết \(X=x\), \(Y\) phân phối đều trên khoảng \((0,x)\).

Theo chiều ngược lại, với \(0<y<1\):

\[
f_{X\mid Y}(x\mid y)
=\frac{2}{2(1-y)}
=\frac{1}{1-y},\qquad y<x<1.
\]

Do đó, khi biết \(Y=y\), \(X\) phân phối đều trên \((y,1)\).

Hai phân phối có điều kiện mô tả hai cách nhìn khác nhau của cùng một phân phối đồng thời.

## 6. Quy tắc nhân của xác suất

Từ định nghĩa xác suất có điều kiện, với biến cố \(A,B\) và \(P(B)>0\):

\[
P(A\cap B)=P(A\mid B)P(B).
\]

Nếu \(P(A)>0\), ta cũng có:

\[
P(A\cap B)=P(B\mid A)P(A).
\]

Vì vậy:

\[
\boxed{P(A\cap B)=P(A\mid B)P(B)=P(B\mid A)P(A).}
\]

Đây là quy tắc nhân. Nó cho biết xác suất hai sự kiện cùng xảy ra bằng xác suất sự kiện điều kiện nhân với xác suất của điều kiện đó.

### Dạng cho biến rời rạc

Với \(p_Y(y)>0\):

\[
p_{X,Y}(x,y)=p_{X\mid Y}(x\mid y)p_Y(y).
\]

Tương tự:

\[
p_{X,Y}(x,y)=p_{Y\mid X}(y\mid x)p_X(x).
\]

### Dạng cho mật độ

Trong trường hợp có mật độ:

\[
f_{X,Y}(x,y)=f_{X\mid Y}(x\mid y)f_Y(y),
\]

ở những điểm mà các mật độ có điều kiện và biên được xác định phù hợp. Công thức này là cách phân tích mật độ đồng thời thành mật độ có điều kiện và mật độ biên.

## 7. Quy tắc xác suất toàn phần

Phân phối biên có thể được khôi phục từ các phân phối có điều kiện.

Với biến rời rạc:

\[
\boxed{
p_X(x)=\sum_y p_{X\mid Y}(x\mid y)p_Y(y).
}
\]

Đây là **quy tắc xác suất toàn phần** theo biến \(Y\). Ta chia các trường hợp theo mọi giá trị của \(Y\), rồi cộng xác suất của chúng.

Với biến liên tục:

\[
\boxed{
f_X(x)=\int_{-\infty}^{\infty}
f_{X\mid Y}(x\mid y)f_Y(y)\,dy.
}
\]

### Ví dụ sử dụng bảng

Từ bảng ở phần 2:

\[
P(X=1\mid Y=A)=0,5,\qquad P(Y=A)=0,4,
\]

\[
P(X=1\mid Y=B)=\frac16,\qquad P(Y=B)=0,6.
\]

Do đó:

\[
\begin{aligned}
P(X=1)
&=P(X=1\mid Y=A)P(Y=A)\\
&\quad+P(X=1\mid Y=B)P(Y=B)\\
&=0,5\cdot0,4+\frac16\cdot0,6\\
&=0,2+0,1=0,3.
\end{aligned}
\]

Kết quả trùng với tổng hàng \(X=1\) trong phân phối biên.

## 8. Độc lập và mối liên hệ với phân phối có điều kiện

Hai biến ngẫu nhiên \(X,Y\) độc lập nếu thông tin về một biến không làm thay đổi phân phối của biến kia.

Với biến rời rạc, điều kiện độc lập là:

\[
\boxed{p_{X,Y}(x,y)=p_X(x)p_Y(y)}
\]

với mọi cặp giá trị.

Khi \(p_Y(y)>0\), chia hai vế cho \(p_Y(y)\):

\[
p_{X\mid Y}(x\mid y)=p_X(x).
\]

Do đó, nếu \(X\) và \(Y\) độc lập, biết \(Y=y\) không làm thay đổi phân phối của \(X\). Tương tự:

\[
p_{Y\mid X}(y\mid x)=p_Y(y)
\]

khi \(p_X(x)>0\).

Với biến liên tục có mật độ, điều kiện tương ứng là:

\[
\boxed{f_{X,Y}(x,y)=f_X(x)f_Y(y)}
\]

gần khắp nơi. Khi đó mật độ có điều kiện bằng mật độ biên tại các giá trị điều kiện hợp lệ.

### Kiểm tra độc lập bằng bảng xác suất

Với bảng ở phần 2:

\[
p_X(0)=0,30,\qquad p_Y(A)=0,40.
\]

Nếu \(X,Y\) độc lập thì:

\[
p_{X,Y}(0,A)=0,30\cdot0,40=0,12.
\]

Nhưng bảng cho \(p_{X,Y}(0,A)=0,10\). Hai giá trị khác nhau, nên \(X\) và \(Y\) không độc lập.

Ta cũng thấy:

\[
P(X=0\mid Y=A)=0,25\neq0,30=P(X=0).
\]

Thông tin \(Y=A\) làm thay đổi xác suất \(X=0\), nên hai biến phụ thuộc.

## 9. Phân phối có điều kiện không đồng nghĩa với quan hệ nhân quả

Nếu phân phối của \(X\) thay đổi khi biết \(Y\), ta có bằng chứng về sự phụ thuộc thống kê giữa hai biến. Điều đó không tự chứng minh \(Y\) gây ra thay đổi ở \(X\).

Ví dụ, số lượt truy cập một trang và lượng quảng cáo hiển thị có thể cùng tăng vào giờ cao điểm. Phân phối có điều kiện có thể cho thấy số lượt truy cập cao thường đi kèm nhiều quảng cáo hơn. Nhưng có thể cả hai cùng chịu ảnh hưởng của thời điểm trong ngày.

Phân phối có điều kiện mô tả mối liên hệ xác suất. Để kết luận nhân quả, cần thêm thiết kế nghiên cứu, giả định hoặc phương pháp suy luận phù hợp.

## 10. Kỳ vọng có điều kiện

Từ phân phối có điều kiện, ta có thể tính kỳ vọng của một biến khi biết biến khác.

Với \(X\) rời rạc và \(p_Y(y)>0\):

\[
\boxed{
E[X\mid Y=y]
=\sum_x x\,p_{X\mid Y}(x\mid y).
}
\]

Với biến liên tục có mật độ có điều kiện:

\[
\boxed{
E[X\mid Y=y]
=\int_{-\infty}^{\infty}
x f_{X\mid Y}(x\mid y)\,dx,
}
\]

khi tích phân tồn tại.

Kỳ vọng có điều kiện là một giá trị trung bình sau khi đã biết thông tin về \(Y\). Nó có thể thay đổi theo \(y\).

### Ví dụ rời rạc

Từ bảng xác suất ở phần 2, khi \(Y=A\):

\[
\begin{aligned}
E[X\mid Y=A]
&=0\cdot0,25+1\cdot0,50+2\cdot0,25\\
&=1.
\end{aligned}
\]

Khi \(Y=B\):

\[
\begin{aligned}
E[X\mid Y=B]
&=0\cdot\frac13+1\cdot\frac16+2\cdot\frac12\\
&=\frac76.
\end{aligned}
\]

Thông tin loại phiên kiểm thử làm thay đổi số lỗi kỳ vọng.

### Luật kỳ vọng toàn phần

Với \(Y\) rời rạc:

\[
\boxed{E[X]=\sum_y E[X\mid Y=y]P(Y=y).}
\]

Với \(Y\) liên tục, tổng được thay bằng tích phân:

\[
E[X]=\int E[X\mid Y=y]f_Y(y)\,dy.
\]

Đây là cách tính kỳ vọng chung bằng cách lấy trung bình các kỳ vọng có điều kiện theo phân phối của biến điều kiện.

## 11. Phương sai có điều kiện và luật phương sai toàn phần

Phương sai có điều kiện được tính từ phân phối có điều kiện:

\[
\operatorname{Var}(X\mid Y=y)
=E[X^2\mid Y=y]-\big(E[X\mid Y=y]\big)^2.
\]

Nó mô tả mức độ biến thiên của \(X\) sau khi cố định thông tin \(Y=y\).

Luật phương sai toàn phần phát biểu:

\[
\boxed{
\operatorname{Var}(X)
=E[\operatorname{Var}(X\mid Y)]
+\operatorname{Var}(E[X\mid Y]).
}
\]

Hai thành phần có ý nghĩa:

- \(E[\operatorname{Var}(X\mid Y)]\): mức biến thiên trung bình còn lại bên trong từng nhóm điều kiện.
- \(\operatorname{Var}(E[X\mid Y])\): mức biến thiên giữa các kỳ vọng của những nhóm điều kiện khác nhau.

Đẳng thức này cho thấy tổng biến thiên có thể tách thành biến thiên bên trong nhóm và biến thiên giữa các nhóm.

## 12. Ứng dụng trong khoa học máy tính

### Dự đoán và phân loại

Trong bài toán phân loại, \(Y\) có thể là nhãn lớp và \(X\) là một đặc trưng. Phân phối:

\[
P(X=x\mid Y=y)
\]

cho biết đặc trưng \(X\) có phân phối thế nào trong lớp \(y\). Một bộ phân loại xác suất có thể kết hợp các phân phối có điều kiện với xác suất tiên nghiệm \(P(Y=y)\).

### Mô hình ngôn ngữ

Với hai từ hoặc hai token kế tiếp \(X,Y\), phân phối có điều kiện:

\[
P(Y=y\mid X=x)
\]

diễn tả xác suất token tiếp theo là \(y\) khi token hiện tại là \(x\). Mô hình chuỗi dài hơn thường dùng phân phối có điều kiện theo ngữ cảnh:

\[
P(X_t\mid X_1,\ldots,X_{t-1}).
\]

### Phân tích lỗi phần mềm

Gọi \(X\) là số lỗi và \(Y\) là môi trường chạy. Phân phối biên \(P_X\) mô tả số lỗi tổng thể, còn \(P(X=x\mid Y=y)\) mô tả số lỗi trong một môi trường cụ thể. Nếu các phân phối có điều kiện khác nhau đáng kể, việc chỉ xem số liệu tổng thể có thể che khuất vấn đề ở một môi trường.

### Mạng cảm biến và dữ liệu thời gian

Nếu \(X\) là nhiệt độ và \(Y\) là độ ẩm, phân phối đồng thời mô tả sự kết hợp của hai đại lượng. Phân phối biên mô tả riêng từng đại lượng; phân phối có điều kiện \(f_{X\mid Y}(x\mid y)\) mô tả nhiệt độ khi độ ẩm được biết.

## 13. Quy trình giải bài toán

Khi được cho phân phối đồng thời và cần tìm phân phối biên hoặc có điều kiện, hãy làm theo các bước:

1. **Xác định loại biến:** rời rạc hay liên tục.
2. **Đọc miền giá trị:** xác định mọi giá trị hoặc miền mà phân phối đồng thời khác 0.
3. **Kiểm tra chuẩn hóa:** tổng xác suất hoặc tích phân của phân phối đồng thời phải bằng 1.
4. **Tìm phân phối biên:** cộng theo biến còn lại nếu rời rạc; tích phân theo biến còn lại nếu liên tục.
5. **Kiểm tra chuẩn hóa biên:** tổng hoặc tích phân của từng phân phối biên phải bằng 1.
6. **Tìm phân phối có điều kiện:** chia xác suất đồng thời cho xác suất biên dương, hoặc chia mật độ đồng thời cho mật độ biên tại miền hợp lệ.
7. **Kiểm tra chuẩn hóa có điều kiện:** tổng hoặc tích phân của phân phối có điều kiện phải bằng 1.
8. **Xét độc lập nếu được hỏi:** kiểm tra phân phối đồng thời có phân tích thành tích hai phân phối biên hay không.

Với biến liên tục, cần xác định đúng cận tích phân từ miền hỗ trợ. Đặt cận sai là một nguyên nhân phổ biến dẫn đến mật độ biên không chuẩn hóa.

## 14. Những lỗi thường gặp

- **Nhầm phân phối đồng thời với phân phối biên:** phân phối đồng thời giữ thông tin về cả hai biến; phân phối biên đã cộng hoặc tích phân bỏ biến còn lại.
- **Cộng sai chiều:** để tìm \(p_X(x)\), phải cộng theo mọi giá trị \(y\); để tìm \(p_Y(y)\), phải cộng theo mọi giá trị \(x\).
- **Tích phân sai miền:** cận tích phân phải bám theo miền mà mật độ đồng thời khác 0.
- **Quên chuẩn hóa:** phân phối biên và phân phối có điều kiện đều phải có tổng hoặc tích phân bằng 1.
- **Chia cho xác suất biên bằng 0:** phân phối có điều kiện rời rạc tại \(y\) theo công thức tỉ số chỉ xác định khi \(P(Y=y)>0\).
- **Dùng tỉ số xác suất điểm cho biến liên tục:** với biến liên tục \(P(Y=y)=0\); cần dùng mật độ có điều kiện.
- **Nhầm độc lập với không tương quan:** độc lập kéo theo không tương quan khi các kỳ vọng và phương sai thích hợp tồn tại, nhưng không tương quan nói chung không đủ để kết luận độc lập.
- **Coi phụ thuộc là nhân quả:** phân phối có điều kiện mô tả liên hệ, không tự xác định nguyên nhân.
- **Nhầm phân phối có điều kiện với phân phối biên:** biết thêm \(Y=y\) có thể làm thay đổi phân phối của \(X\).

## 15. Bài tập tự kiểm tra

**Bài 1.** Cho bảng phân phối đồng thời:

| \(X\) | \(Y=0\) | \(Y=1\) |
|---:|---:|---:|
| 0 | 0,15 | 0,25 |
| 1 | 0,20 | 0,10 |
| 2 | 0,10 | 0,20 |

Tính hai phân phối biên.

**Bài 2.** Với bảng ở Bài 1, tính \(P(X=1\mid Y=0)\).

**Bài 3.** Với bảng ở Bài 1, tính \(P(Y=1\mid X=2)\).

**Bài 4.** Cho mật độ đồng thời \(f_{X,Y}(x,y)=2\) trên miền \(0<y<x<1\), bằng 0 ngoài miền. Tìm \(f_X(x)\) và \(f_Y(y)\).

**Bài 5.** Với mật độ ở Bài 4, tìm \(f_{Y\mid X}(y\mid x)\).

**Bài 6.** Hai biến rời rạc có độc lập nếu điều kiện nào được thỏa mãn?

**Bài 7.** Một biến \(X\) có \(P(X=0\mid Y=A)=0,2\), \(P(Y=A)=0,4\), \(P(X=0\mid Y=B)=0,5\), \(P(Y=B)=0,6\). Tính \(P(X=0)\).

**Bài 8.** Vì sao không thể dùng trực tiếp \(P(Y=y)\) làm mẫu số trong công thức xác suất có điều kiện khi \(Y\) liên tục?

**Bài 9.** Cho \(E[X\mid Y=0]=2\), \(E[X\mid Y=1]=5\), \(P(Y=0)=0,7\), \(P(Y=1)=0,3\). Tính \(E[X]\).

### Đáp án gợi ý

1. \(p_X(0)=0,40\), \(p_X(1)=0,30\), \(p_X(2)=0,30\); \(p_Y(0)=0,45\), \(p_Y(1)=0,55\). Tổng bằng 1.
2. \(P(X=1\mid Y=0)=0,20/0,45=4/9\).
3. \(P(Y=1\mid X=2)=0,20/(0,10+0,20)=2/3\).
4. \(f_X(x)=2x\) với \(0<x<1\); \(f_Y(y)=2(1-y)\) với \(0<y<1\); bằng 0 ngoài các khoảng đó.
5. \(f_{Y\mid X}(y\mid x)=1/x\) khi \(0<y<x<1\), bằng 0 ngoài miền; tích phân theo \(y\) từ 0 đến \(x\) bằng 1.
6. \(p_{X,Y}(x,y)=p_X(x)p_Y(y)\) với mọi cặp giá trị.
7. \(P(X=0)=0,2\cdot0,4+0,5\cdot0,6=0,38\).
8. Với biến liên tục, xác suất tại một điểm bằng 0. Dùng mật độ có điều kiện \(f_{X\mid Y}(x\mid y)=f_{X,Y}(x,y)/f_Y(y)\) tại nơi mật độ biên dương.
9. \(E[X]=2\cdot0,7+5\cdot0,3=2,9\).

## Kết luận

Phân phối biên được suy ra từ phân phối đồng thời bằng cách cộng theo biến còn lại trong trường hợp rời rạc hoặc tích phân trong trường hợp liên tục. Phân phối có điều kiện mô tả phân phối của một biến khi đã biết thông tin về biến khác; với biến rời rạc, ta chia xác suất đồng thời cho xác suất biên, còn với biến liên tục ta dùng tỉ số các mật độ. Quy tắc nhân và quy tắc xác suất toàn phần liên kết các phân phối này. So sánh phân phối có điều kiện với phân phối biên cũng là cách kiểm tra sự phụ thuộc giữa các biến. Khi tính toán, cần kiểm tra miền giá trị, điều kiện mẫu số dương và tính chuẩn hóa của từng phân phối.
