# Chuỗi lũy thừa và bán kính hội tụ

Trong giải tích và tính toán khoa học, một hàm phức tạp đôi khi có thể được biểu diễn hoặc xấp xỉ bằng tổng vô hạn các lũy thừa của biến. Chẳng hạn, chuỗi hình học biểu diễn \(1/(1-x)\) khi \(|x|<1\), còn các chuỗi Taylor giúp xấp xỉ hàm mũ, lượng giác và nhiều hàm khác bằng đa thức.

Một **chuỗi lũy thừa** có dạng:

\[
\boxed{
\sum_{n=0}^{\infty}a_n(x-c)^n
}
\]

trong đó \(a_n\) là các hệ số và \(c\) là tâm của chuỗi. Chuỗi có thể hội tụ với một số giá trị \(x\), nhưng phân kỳ với những giá trị khác. **Bán kính hội tụ** \(R\) mô tả khoảng cách từ tâm đến ranh giới của vùng hội tụ: chuỗi hội tụ tuyệt đối khi \(|x-c|<R\) và phân kỳ khi \(|x-c|>R\). Hai đầu mút cách tâm đúng \(R\) phải được kiểm tra riêng.

## 1. Chuỗi lũy thừa

Chuỗi lũy thừa quanh tâm \(c\) là chuỗi vô hạn:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n
=a_0+a_1(x-c)+a_2(x-c)^2+\cdots.
\]

Trong đó:

- \(x\) là biến.
- \(c\) là tâm (center) của chuỗi.
- \(a_n\) là hệ số của lũy thừa bậc \(n\).
- \(n\) chạy qua các số nguyên không âm.

Khi \(c=0\), chuỗi có dạng Maclaurin:

\[
\sum_{n=0}^{\infty}a_nx^n.
\]

Khi \(c\ne0\), chuỗi được viết theo các lũy thừa của \(x-c\).

### 1.1. Tổng riêng và tổng của chuỗi

Tổng riêng thứ \(N\) là đa thức:

\[
S_N(x)=\sum_{n=0}^{N}a_n(x-c)^n.
\]

Nếu giới hạn:

\[
\lim_{N\to\infty}S_N(x)
\]

tồn tại và hữu hạn, chuỗi hội tụ tại \(x\); giới hạn đó là tổng của chuỗi tại điểm ấy. Nếu giới hạn không tồn tại hoặc không hữu hạn, chuỗi phân kỳ tại \(x\).

Một chuỗi lũy thừa vì vậy không tự động xác định một hàm trên toàn bộ trục số. Nó chỉ xác định hàm tại những điểm mà chuỗi hội tụ.

## 2. Ví dụ cơ bản: chuỗi hình học

Với \(|r|<1\), ta có:

\[
1+r+r^2+\cdots=\frac1{1-r}.
\]

Thay \(r=x\):

\[
\boxed{
\sum_{n=0}^{\infty}x^n=\frac1{1-x},
\qquad |x|<1.
}
\]

Tại \(x=1\), các số hạng đều bằng 1 nên chuỗi phân kỳ. Tại \(x=-1\), chuỗi trở thành:

\[
1-1+1-1+\cdots,
\]

các tổng riêng dao động giữa 1 và 0, nên cũng phân kỳ.

Vì vậy miền hội tụ của chuỗi hình học này là:

\[
(-1,1),
\]

và bán kính hội tụ bằng 1.

## 3. Miền hội tụ và bán kính hội tụ

Với chuỗi:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

tồn tại một số \(R\in[0,\infty]\), gọi là **bán kính hội tụ**, sao cho:

- Chuỗi hội tụ tuyệt đối khi \(|x-c|<R\).
- Chuỗi phân kỳ khi \(|x-c|>R\).
- Tại \(|x-c|=R\), cần kiểm tra từng đầu mút riêng.

Nếu \(R>0\), vùng hội tụ trên trục thực luôn chứa khoảng mở:

\[
(c-R,c+R).
\]

Miền hội tụ thực có thể là:

\[
(c-R,c+R),\quad
[c-R,c+R),\quad
(c-R,c+R],\quad
[c-R,c+R].
\]

Nó cũng có thể chỉ là \(\{c\}\) nếu \(R=0\), hoặc toàn bộ \(\mathbb R\) nếu \(R=\infty\). Hai đầu mút không được tự động đưa vào hay loại khỏi miền hội tụ chỉ dựa trên bán kính.

### 3.1. Ý nghĩa hình học

Trên trục số, bán kính \(R\) tạo ra hai điểm cách tâm \(c\) một khoảng \(R\):

\[
x_-=c-R,\qquad x_+=c+R.
\]

Ở giữa hai điểm này chuỗi hội tụ tuyệt đối; ở bên ngoài chuỗi phân kỳ. Hai điểm \(x_-\) và \(x_+\) là các điểm biên cần kiểm tra riêng.

## 4. Tiêu chuẩn Cauchy–Hadamard

Với chuỗi lũy thừa:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

đặt:

\[
L=\limsup_{n\to\infty}\sqrt[n]{|a_n|}.
\]

**Công thức Cauchy–Hadamard** cho bán kính hội tụ:

\[
\boxed{
R=\frac1L
=\frac1{\displaystyle\limsup_{n\to\infty}
\sqrt[n]{|a_n|}}.
}
\]

Quy ước:

- Nếu \(L=0\), thì \(R=\infty\).
- Nếu \(L=\infty\), thì \(R=0\).

### 4.1. Vì sao công thức xuất hiện?

Xét giá trị tuyệt đối của số hạng tổng quát:

\[
|a_n(x-c)^n|
=|a_n|\,|x-c|^n.
\]

Theo tiêu chuẩn căn bậc \(n\), căn bậc \(n\) của biểu thức này có giới hạn trên:

\[
\limsup_{n\to\infty}
\sqrt[n]{|a_n(x-c)^n|}
=|x-c|L.
\]

- Nếu \(|x-c|L<1\), chuỗi hội tụ tuyệt đối.
- Nếu \(|x-c|L>1\), số hạng tổng quát không tiến về 0, nên chuỗi phân kỳ.
- Nếu \(|x-c|L=1\), tiêu chuẩn căn không kết luận được.

Do đó ranh giới xảy ra tại \(|x-c|=1/L\), chính là bán kính \(R\).

### 4.2. Ví dụ tính bằng Cauchy–Hadamard

Xét:

\[
\sum_{n=1}^{\infty}\frac{x^n}{n}.
\]

Ta có:

\[
a_n=\frac1n,\qquad
\sqrt[n]{|a_n|}=\frac1{\sqrt[n]{n}}.
\]

Vì:

\[
\lim_{n\to\infty}\frac1{\sqrt[n]{n}}=1,
\]

nên:

\[
\boxed{R=1.}
\]

Chuỗi hội tụ tuyệt đối khi \(|x|<1\), phân kỳ khi \(|x|>1\). Tại \(x=1\) và \(x=-1\), cần kiểm tra riêng.

## 5. Tiêu chuẩn tỷ số

Trong nhiều bài toán, tiêu chuẩn tỷ số dễ dùng hơn công thức limsup.

Nếu giới hạn:

\[
L=\lim_{n\to\infty}
\left|\frac{a_{n+1}}{a_n}\right|
\]

tồn tại, thì bán kính hội tụ là:

\[
\boxed{R=\frac1L.}
\]

Quy ước \(1/0=\infty\) và \(1/\infty=0\). Công thức này áp dụng khi giới hạn tỷ số hệ số tồn tại; nếu giới hạn không tồn tại, có thể dùng Cauchy–Hadamard.

### 5.1. Ví dụ

Xét:

\[
\sum_{n=0}^{\infty}\frac{(x-2)^n}{3^n}.
\]

Hệ số:

\[
a_n=\frac1{3^n}.
\]

Tỷ số:

\[
\left|\frac{a_{n+1}}{a_n}\right|
=\frac13.
\]

Vì vậy:

\[
\boxed{R=3.}
\]

Chuỗi hội tụ tuyệt đối khi:

\[
|x-2|<3
\iff -1<x<5,
\]

và phân kỳ khi \(x<-1\) hoặc \(x>5\). Hai đầu mút \(-1\) và 5 được kiểm tra ở phần sau.

## 6. Kiểm tra hai đầu mút

Sau khi tìm được \(R\), không thể kết luận miền hội tụ chỉ bằng khoảng mở \((c-R,c+R)\). Ta phải thay từng đầu mút vào chuỗi ban đầu rồi xét chuỗi số thu được.

Quy trình:

1. Tìm bán kính \(R\).
2. Viết hai đầu mút \(x=c-R\) và \(x=c+R\).
3. Thay đầu mút bên trái vào chuỗi.
4. Kiểm tra chuỗi số có hội tụ không.
5. Làm tương tự với đầu mút bên phải.
6. Ghi miền hội tụ với dấu ngoặc vuông hoặc tròn đúng theo kết quả.

### 6.1. Ví dụ: hai đầu mút đều phân kỳ

Xét:

\[
\sum_{n=0}^{\infty}\left(\frac{x-2}{3}\right)^n.
\]

Đây là chuỗi hình học có bán kính \(R=3\), tâm \(c=2\). Miền hội tụ bên trong là:

\[
(-1,5).
\]

Tại \(x=5\), số hạng tổng quát bằng 1:

\[
1+1+1+\cdots,
\]

nên phân kỳ.

Tại \(x=-1\), số hạng tổng quát bằng \((-1)^n\):

\[
1-1+1-1+\cdots,
\]

không có giới hạn tổng riêng, nên phân kỳ.

Miền hội tụ chính xác:

\[
\boxed{(-1,5).}
\]

### 6.2. Ví dụ: một đầu mút hội tụ có điều kiện

Xét:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n+1}x^n}{n}.
\]

Vì \(|a_n|=1/n\), bán kính hội tụ là \(R=1\).

Với \(|x|<1\), chuỗi hội tụ tuyệt đối.

Tại \(x=1\):

\[
1-\frac12+\frac13-\frac14+\cdots
\]

là chuỗi luân phiên có số hạng giảm về 0, nên hội tụ theo tiêu chuẩn Leibniz. Tuy nhiên chuỗi trị tuyệt đối:

\[
\sum_{n=1}^{\infty}\frac1n
\]

phân kỳ. Vì vậy chuỗi tại \(x=1\) hội tụ có điều kiện.

Tại \(x=-1\):

\[
-1-\frac12-\frac13-\frac14-\cdots
\]

phân kỳ.

Miền hội tụ là:

\[
\boxed{(-1,1].}
\]

Trong khoảng hội tụ, tổng chuỗi bằng \(\ln(1+x)\); tại \(x=1\), tổng bằng \(\ln2\).

### 6.3. Ví dụ: cả hai đầu mút hội tụ tuyệt đối

Xét:

\[
\sum_{n=1}^{\infty}\frac{x^n}{n^2}.
\]

Ta có \(R=1\). Tại \(x=1\):

\[
\sum_{n=1}^{\infty}\frac1{n^2}
\]

hội tụ. Tại \(x=-1\):

\[
\sum_{n=1}^{\infty}\frac{(-1)^n}{n^2}
\]

cũng hội tụ tuyệt đối vì chuỗi trị tuyệt đối là chuỗi \(p\) với \(p=2>1\).

Do đó miền hội tụ là:

\[
\boxed{[-1,1].}
\]

Ba ví dụ cho thấy cùng bán kính \(R=1\) nhưng hai đầu mút có thể cùng bị loại, chỉ một đầu mút được nhận, hoặc cả hai đầu mút được nhận.

## 7. Hội tụ tuyệt đối và hội tụ có điều kiện

Một chuỗi:

\[
\sum_{n=0}^{\infty}u_n
\]

**hội tụ tuyệt đối** nếu:

\[
\sum_{n=0}^{\infty}|u_n|
\]

hội tụ.

Chuỗi **hội tụ có điều kiện** nếu chuỗi ban đầu hội tụ nhưng chuỗi trị tuyệt đối phân kỳ.

Với chuỗi lũy thừa:

- Mọi điểm nằm bên trong bán kính hội tụ đều cho hội tụ tuyệt đối.
- Mọi điểm nằm bên ngoài bán kính hội tụ đều cho phân kỳ.
- Tại hai đầu mút có thể hội tụ tuyệt đối, hội tụ có điều kiện hoặc phân kỳ.

Hội tụ tuyệt đối mạnh hơn hội tụ thông thường. Không được kết luận chuỗi tại đầu mút hội tụ tuyệt đối chỉ vì chuỗi ban đầu hội tụ.

## 8. Bán kính hội tụ bằng 0 hoặc vô hạn

Không phải chuỗi lũy thừa nào cũng có bán kính dương hữu hạn.

### 8.1. Bán kính bằng vô hạn

Xét:

\[
\sum_{n=0}^{\infty}\frac{x^n}{n!}.
\]

Ta có:

\[
\left|\frac{a_{n+1}}{a_n}\right|
=\frac1{n+1}\to0.
\]

Do đó \(R=\infty\). Chuỗi hội tụ tuyệt đối với mọi \(x\in\mathbb R\), và tổng của nó là:

\[
e^x=\sum_{n=0}^{\infty}\frac{x^n}{n!}.
\]

### 8.2. Bán kính bằng 0

Xét:

\[
\sum_{n=1}^{\infty}n!x^n.
\]

Hệ số có tỷ số:

\[
\left|\frac{a_{n+1}}{a_n}\right|=n+1\to\infty.
\]

Vì vậy \(R=0\). Với mọi \(x\ne0\), chuỗi phân kỳ; tại \(x=0\), mọi số hạng đều bằng 0 nên chuỗi hội tụ.

Miền hội tụ chỉ là \(\{0\}\).

## 9. Hàm được biểu diễn bởi chuỗi lũy thừa

Nếu chuỗi:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n
\]

hội tụ trong \(|x-c|<R\), ta có thể định nghĩa hàm:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n
\]

trên khoảng hội tụ đó.

Trong nội miền hội tụ, chuỗi lũy thừa có những tính chất mạnh:

- Hội tụ tuyệt đối.
- Hội tụ đều trên mọi đoạn đóng nằm hoàn toàn bên trong khoảng hội tụ.
- Có thể lấy đạo hàm và tích phân từng số hạng.
- Hàm tổng có đạo hàm mọi cấp trong khoảng hội tụ.

Những tính chất này là lý do chuỗi lũy thừa đặc biệt hữu ích trong giải tích.

## 10. Lấy đạo hàm từng số hạng

Nếu:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n
\]

có bán kính hội tụ \(R>0\), thì trong khoảng \(|x-c|<R\):

\[
\boxed{
f'(x)=\sum_{n=1}^{\infty}
na_n(x-c)^{n-1}.
}
\]

Chuỗi đạo hàm có cùng bán kính hội tụ \(R\) với chuỗi ban đầu. Tuy nhiên, hành vi hội tụ tại hai đầu mút có thể thay đổi; cần kiểm tra riêng nếu muốn biết miền hội tụ của chuỗi đạo hàm.

### 10.1. Ví dụ

Từ chuỗi hình học:

\[
\frac1{1-x}=\sum_{n=0}^{\infty}x^n,
\qquad |x|<1,
\]

lấy đạo hàm hai vế:

\[
\frac1{(1-x)^2}
=\sum_{n=1}^{\infty}nx^{n-1},
\qquad |x|<1.
\]

Đổi chỉ số \(k=n-1\):

\[
\boxed{
\frac1{(1-x)^2}
=\sum_{k=0}^{\infty}(k+1)x^k,
\qquad |x|<1.
}
\]

Đây là một cách tạo ra công thức tổng mới từ chuỗi đã biết.

## 11. Tích phân từng số hạng

Trong khoảng hội tụ:

\[
f(x)=\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

ta có thể tích phân từng số hạng:

\[
\boxed{
\int f(x)\,dx
=C+\sum_{n=0}^{\infty}
\frac{a_n}{n+1}(x-c)^{n+1}.
}
\]

Chuỗi nguyên hàm có cùng bán kính hội tụ \(R\). Như với đạo hàm, hai đầu mút phải được xét riêng nếu cần xác định miền hội tụ ở biên.

### 11.1. Ví dụ

Từ:

\[
\frac1{1+x}
=\sum_{n=0}^{\infty}(-1)^nx^n,
\qquad |x|<1,
\]

tích phân từ 0 đến \(x\):

\[
\begin{aligned}
\ln(1+x)
&=\sum_{n=0}^{\infty}
\frac{(-1)^n}{n+1}x^{n+1}\\
&=\boxed{
\sum_{n=1}^{\infty}
\frac{(-1)^{n+1}}n x^n
},
\qquad |x|<1.
\end{aligned}
\]

Đây là chuỗi lũy thừa của \(\ln(1+x)\). Điểm \(x=1\) còn hội tụ có điều kiện như đã xét; \(x=-1\) phân kỳ.

## 12. Liên hệ với chuỗi Taylor và Maclaurin

Nếu hàm \(f\) có đủ đạo hàm tại tâm \(c\), chuỗi Taylor hình thức của hàm là:

\[
\boxed{
\sum_{n=0}^{\infty}
\frac{f^{(n)}(c)}{n!}(x-c)^n.
}
\]

Khi \(c=0\), chuỗi được gọi là chuỗi Maclaurin:

\[
\sum_{n=0}^{\infty}
\frac{f^{(n)}(0)}{n!}x^n.
\]

Một hàm có thể có chuỗi Taylor nhưng không nhất thiết bằng tổng chuỗi đó trên mọi điểm mà chuỗi hội tụ. Muốn khẳng định biểu diễn Taylor đúng bằng hàm, cần kiểm tra phần dư Taylor tiến về 0 trong miền đang xét.

Ví dụ, các khai triển quen thuộc:

\[
e^x=\sum_{n=0}^{\infty}\frac{x^n}{n!},
\qquad R=\infty,
\]

\[
\sin x=\sum_{n=0}^{\infty}
(-1)^n\frac{x^{2n+1}}{(2n+1)!},
\qquad R=\infty,
\]

\[
\cos x=\sum_{n=0}^{\infty}
(-1)^n\frac{x^{2n}}{(2n)!},
\qquad R=\infty.
\]

Các chuỗi này hội tụ với mọi số thực \(x\).

## 13. Cách tìm bán kính hội tụ trong thực hành

Khi gặp chuỗi:

\[
\sum_{n=0}^{\infty}a_n(x-c)^n,
\]

có thể làm theo trình tự:

1. Xác định tâm \(c\) và hệ số \(a_n\).
2. Thử tiêu chuẩn tỷ số:
   \[
   R=\frac1{\lim |a_{n+1}/a_n|}
   \]
   nếu giới hạn tồn tại.
3. Nếu tỷ số không có giới hạn, dùng Cauchy–Hadamard:
   \[
   R=\frac1{\limsup\sqrt[n]{|a_n|}}.
   \]
4. Viết khoảng mở hội tụ tuyệt đối:
   \[
   (c-R,c+R)
   \]
   khi \(0<R<\infty\).
5. Thay từng đầu mút vào chuỗi ban đầu.
6. Dùng các tiêu chuẩn chuỗi số phù hợp: số hạng tổng quát, so sánh, tỷ số, căn, chuỗi luân phiên hoặc chuỗi \(p\).
7. Ghi miền hội tụ cuối cùng, chỉ đóng những đầu mút đã chứng minh hội tụ.

Không dùng tiêu chuẩn tỷ số hoặc căn để kết luận tại biên khi giá trị giới hạn bằng 1.

## 14. Ứng dụng trong khoa học máy tính

### 14.1. Xấp xỉ hàm để tính số

Các hàm \(e^x\), \(\sin x\), \(\cos x\) có thể được xấp xỉ bằng tổng riêng của chuỗi lũy thừa. Chẳng hạn:

\[
e^x\approx1+x+\frac{x^2}{2!}
+\frac{x^3}{3!}+\cdots+\frac{x^N}{N!}.
\]

Khi tăng \(N\), tổng riêng tiến về \(e^x\) với mọi \(x\) thực. Trong chương trình số, cần cân nhắc sai số cắt cụt và sai số làm tròn.

### 14.2. Phân tích thuật toán và hàm sinh

Chuỗi lũy thừa có dạng gần với hàm sinh (generating function), nơi hệ số mã hóa thông tin về số cách, số cấu hình hoặc số đối tượng theo kích thước. Bán kính hội tụ giúp nghiên cứu tốc độ tăng của hệ số và hành vi tiệm cận của dãy.

Trong phân tích thuật toán, hàm sinh thường được dùng để biểu diễn dãy số đếm, giải truy hồi và suy ra tốc độ tăng trưởng. Cần phân biệt chuỗi lũy thừa dùng để biểu diễn một hàm giải tích với hàm sinh hình thức trong tổ hợp; hàm sinh hình thức có thể được thao tác đại số mà không yêu cầu hội tụ số học.

### 14.3. Kiểm soát miền sử dụng của xấp xỉ

Một khai triển có thể chỉ hội tụ trong một khoảng. Nếu chương trình dùng tổng riêng bên ngoài khoảng đó, xấp xỉ có thể không hội tụ về hàm mục tiêu. Bán kính hội tụ vì vậy là thông tin cần thiết khi chọn miền đầu vào cho phương pháp xấp xỉ.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Nghĩ chuỗi lũy thừa hội tụ với mọi \(x\) | Miền hội tụ phụ thuộc hệ số | Tính bán kính trước |
| Nhầm tâm \(c\) với bán kính \(R\) | Tâm xác định vị trí, bán kính xác định khoảng cách biên | Viết rõ \(|x-c|<R\) |
| Dùng \(R\) làm hai đầu mút | Đầu mút là \(c-R\) và \(c+R\) | Tính cả hai điểm biên |
| Kết luận đầu mút hội tụ từ tiêu chuẩn tỷ số có giới hạn 1 | Tiêu chuẩn tỷ số không kết luận ở trường hợp này | Thay từng đầu mút và xét chuỗi số |
| Cho rằng hai đầu mút có hành vi giống nhau | Mỗi đầu mút tạo ra một chuỗi số khác | Kiểm tra riêng trái và phải |
| Dùng dấu ngoặc vuông cho cả hai đầu mút mặc định | Không phải đầu mút nào cũng hội tụ | Chỉ đóng đầu mút đã kiểm tra |
| Nhầm hội tụ với hội tụ tuyệt đối | Có chuỗi hội tụ nhưng chuỗi trị tuyệt đối phân kỳ | Xét riêng \(\sum|u_n|\) |
| Cho rằng đạo hàm làm đổi bán kính hội tụ | Đạo hàm từng số hạng giữ nguyên bán kính | Phân biệt bán kính với hành vi tại biên |
| Cho rằng chuỗi Taylor luôn bằng hàm | Hàm có thể không giải tích hoặc phần dư không tiến về 0 | Kiểm tra điều kiện biểu diễn Taylor |
| Nhầm hàm sinh hình thức với chuỗi hội tụ | Hàm sinh hình thức không nhất thiết được xét như tổng số học | Xác định mục đích đại số hay giải tích |

## 16. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa chuỗi lũy thừa quanh tâm \(c\).

**Câu 2.** Phát biểu công thức Cauchy–Hadamard để tìm bán kính hội tụ.

**Câu 3.** Tìm bán kính hội tụ của:

\[
\sum_{n=0}^{\infty}\frac{(x-1)^n}{4^n}.
\]

**Câu 4.** Tìm bán kính hội tụ của:

\[
\sum_{n=1}^{\infty}\frac{x^n}{n}.
\]

**Câu 5.** Xét hai đầu mút của chuỗi:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n+1}x^n}{n}.
\]

**Câu 6.** Chuỗi \(\sum x^n/n^2\) hội tụ tại những đầu mút nào của khoảng hội tụ?

**Câu 7.** Nêu sự khác nhau giữa hội tụ tuyệt đối và hội tụ có điều kiện.

**Câu 8.** Nếu chuỗi lũy thừa có bán kính \(R\), bán kính của chuỗi đạo hàm và chuỗi nguyên hàm là bao nhiêu?

**Câu 9.** Tìm bán kính hội tụ của:

\[
\sum_{n=0}^{\infty}\frac{x^n}{n!}.
\]

**Câu 10.** Vì sao không thể chỉ dựa vào chuỗi Taylor hình thức để khẳng định hàm bằng tổng chuỗi?

### Gợi ý đáp án

1. \(\sum_{n=0}^{\infty}a_n(x-c)^n\), với \(a_n\) là hệ số và \(c\) là tâm.
2. \(R=1/\limsup_{n\to\infty}\sqrt[n]{|a_n|}\), với quy ước \(R=\infty\) nếu limsup bằng 0 và \(R=0\) nếu limsup vô hạn.
3. Tỷ số hệ số là \(1/4\), nên \(R=4\), tâm \(c=1\).
4. \(\limsup(1/n)^{1/n}=1\), nên \(R=1\).
5. Tại \(x=1\), chuỗi luân phiên điều hòa hội tụ có điều kiện; tại \(x=-1\), chuỗi âm điều hòa phân kỳ. Miền hội tụ là \((-1,1]\).
6. Cả \(x=1\) và \(x=-1\) đều hội tụ tuyệt đối vì \(\sum1/n^2\) hội tụ.
7. Hội tụ tuyệt đối khi chuỗi trị tuyệt đối hội tụ; hội tụ có điều kiện khi chuỗi gốc hội tụ nhưng chuỗi trị tuyệt đối phân kỳ.
8. Cả chuỗi đạo hàm và chuỗi nguyên hàm đều có cùng bán kính \(R\); hành vi tại đầu mút có thể khác.
9. Tỷ số hệ số tiến về 0, nên \(R=\infty\).
10. Cần kiểm tra phần dư Taylor tiến về 0 trong miền đang xét; việc các đạo hàm tồn tại chưa đủ để bảo đảm chuỗi bằng hàm.

## Kết luận

Chuỗi lũy thừa \(\sum a_n(x-c)^n\) biểu diễn một tổng phụ thuộc vào đầu vào \(x\). Bán kính hội tụ \(R\) xác định vùng hội tụ tuyệt đối bên trong \(|x-c|<R\) và vùng phân kỳ bên ngoài \(|x-c|>R\); hai đầu mút phải được kiểm tra riêng bằng các tiêu chuẩn chuỗi số. Cauchy–Hadamard và tiêu chuẩn tỷ số giúp tìm bán kính, còn các định lý về hội tụ cho phép lấy đạo hàm và tích phân từng số hạng bên trong khoảng hội tụ. Những công cụ này tạo nền tảng cho chuỗi Taylor, xấp xỉ số và hàm sinh trong phân tích toán học và khoa học máy tính.
