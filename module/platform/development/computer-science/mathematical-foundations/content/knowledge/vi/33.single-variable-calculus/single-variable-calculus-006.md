# Định lý giá trị trung bình và các giả thiết áp dụng

Đạo hàm mô tả tốc độ thay đổi tức thời của một hàm tại một điểm. Trong khi đó, nhiều câu hỏi thực tế liên quan đến mức thay đổi trên cả một khoảng: nếu một thuật toán tăng thời gian chạy từ \(f(a)\) lên \(f(b)\), có tồn tại một điểm mà tốc độ tức thời bằng tốc độ thay đổi trung bình hay không? Nếu đạo hàm luôn dương, hàm có tăng trên toàn khoảng không? Nếu biết đạo hàm bị chặn, ta có thể giới hạn sai số khi xấp xỉ hàm bằng đường thẳng không?

**Định lý giá trị trung bình** (Mean Value Theorem, MVT) nối tốc độ thay đổi trung bình trên một khoảng với đạo hàm tại ít nhất một điểm bên trong khoảng đó. Định lý có vẻ đơn giản, nhưng kết luận chỉ đúng khi các giả thiết về tính liên tục và khả vi được đáp ứng.

Bài học trình bày định lý Rolle, định lý giá trị trung bình Lagrange và dạng tổng quát Cauchy; giải thích vai trò của từng giả thiết; minh họa bằng ví dụ; rồi dùng định lý để chứng minh tính đơn điệu, bất đẳng thức, tính duy nhất và các giới hạn sai số trong tính toán.

## 1. Tốc độ thay đổi trung bình và tức thời

Cho hàm số \(f\) xác định trên khoảng chứa \(a\) và \(b\), với \(a<b\).

Tốc độ thay đổi trung bình của \(f\) trên đoạn \([a,b]\) là:

\[
\boxed{\frac{f(b)-f(a)}{b-a}}
\]

Đây chính là hệ số góc của đường thẳng đi qua hai điểm trên đồ thị:

\[
(a,f(a)),\qquad (b,f(b))
\]

Đường thẳng đó được gọi là **đường cát tuyến**.

Nếu \(f\) khả vi tại \(c\), đạo hàm:

\[
f'(c)=\lim_{h\to0}\frac{f(c+h)-f(c)}{h}
\]

là tốc độ thay đổi tức thời của hàm tại \(c\), đồng thời là hệ số góc của tiếp tuyến tại điểm \((c,f(c))\).

Định lý giá trị trung bình khẳng định rằng, dưới các giả thiết phù hợp, có ít nhất một điểm \(c\) nằm giữa \(a\) và \(b\) sao cho:

\[
\boxed{
f'(c)=\frac{f(b)-f(a)}{b-a}
}
\]

Nói cách khác, tại một điểm bên trong đoạn, tiếp tuyến của đồ thị song song với đường cát tuyến nối hai đầu đoạn.

## 2. Định lý Rolle

Định lý Rolle là trường hợp đặc biệt làm nền tảng cho định lý giá trị trung bình.

**Phát biểu.** Giả sử hàm \(f\) thỏa mãn:

1. \(f\) liên tục trên đoạn đóng \([a,b]\).
2. \(f\) khả vi trên khoảng mở \((a,b)\).
3. \(f(a)=f(b)\).

Khi đó tồn tại ít nhất một điểm \(c\in(a,b)\) sao cho:

\[
\boxed{f'(c)=0}
\]

### Trực giác hình học

Nếu đồ thị bắt đầu và kết thúc ở cùng một độ cao, đồng thời không bị đứt đoạn và có đạo hàm bên trong, thì phải có ít nhất một điểm mà tiếp tuyến nằm ngang.

Điểm đó có thể là cực đại, cực tiểu hoặc một điểm dừng không phải cực trị.

### Ví dụ

Xét:

\[
f(x)=x^2-4x+3
\]

trên đoạn \([1,3]\).

Ta có:

\[
f(1)=1-4+3=0
\]

\[
f(3)=9-12+3=0
\]

Hàm đa thức liên tục trên \([1,3]\) và khả vi trên \((1,3)\). Vì vậy định lý Rolle áp dụng.

Đạo hàm:

\[
f'(x)=2x-4
\]

Giải \(f'(c)=0\):

\[
2c-4=0\Rightarrow\boxed{c=2}
\]

Điểm \(c=2\) nằm trong \((1,3)\), đúng như định lý khẳng định.

## 3. Định lý giá trị trung bình Lagrange

**Phát biểu.** Giả sử hàm \(f\) thỏa mãn:

1. \(f\) liên tục trên đoạn đóng \([a,b]\).
2. \(f\) khả vi trên khoảng mở \((a,b)\).

Khi đó tồn tại ít nhất một điểm \(c\in(a,b)\) sao cho:

\[
\boxed{
f'(c)=\frac{f(b)-f(a)}{b-a}
}
\]

Đây là định lý giá trị trung bình dạng Lagrange.

Điểm \(c\) không nhất thiết duy nhất. Định lý chỉ bảo đảm có ít nhất một điểm thỏa mãn đẳng thức.

### Ví dụ 1: hàm bình phương

Cho:

\[
f(x)=x^2
\]

trên đoạn \([1,3]\).

Hàm liên tục trên \([1,3]\) và khả vi trên \((1,3)\). Tốc độ thay đổi trung bình là:

\[
\frac{f(3)-f(1)}{3-1}
=\frac{9-1}{2}=4
\]

Theo định lý, tồn tại \(c\in(1,3)\) sao cho:

\[
f'(c)=4
\]

Vì \(f'(x)=2x\), ta giải:

\[
2c=4\Rightarrow\boxed{c=2}
\]

### Ví dụ 2: hàm lập phương

Cho \(f(x)=x^3\) trên \([0,2]\). Tốc độ thay đổi trung bình:

\[
\frac{8-0}{2}=4
\]

Đạo hàm \(f'(x)=3x^2\). Ta cần:

\[
3c^2=4
\]

nên:

\[
c=\frac{2}{\sqrt3}
\]

Nghiệm dương này nằm trong \((0,2)\), nên thỏa mãn kết luận của định lý.

## 4. Chứng minh định lý giá trị trung bình bằng định lý Rolle

Ta xây dựng một hàm phụ có cùng giá trị tại hai đầu đoạn.

Gọi:

\[
m=\frac{f(b)-f(a)}{b-a}
\]

là hệ số góc của đường cát tuyến. Đặt:

\[
g(x)=f(x)-\bigl(f(a)+m(x-a)\bigr)
\]

Hàm \(g\) là hiệu của \(f\) và đường thẳng đi qua \((a,f(a))\), có hệ số góc \(m\).

Vì \(f\) liên tục trên \([a,b]\) và khả vi trên \((a,b)\), nên \(g\) cũng liên tục trên \([a,b]\) và khả vi trên \((a,b)\).

Tại đầu trái:

\[
g(a)=f(a)-f(a)=0
\]

Tại đầu phải:

\[
\begin{aligned}
g(b)
&=f(b)-\bigl(f(a)+m(b-a)\bigr)\\
&=f(b)-\bigl(f(a)+f(b)-f(a)\bigr)\\
&=0
\end{aligned}
\]

Do đó \(g(a)=g(b)\). Theo định lý Rolle, tồn tại \(c\in(a,b)\) sao cho:

\[
g'(c)=0
\]

Mặt khác:

\[
g'(x)=f'(x)-m
\]

Suy ra:

\[
f'(c)-m=0
\]

hay:

\[
\boxed{
f'(c)=\frac{f(b)-f(a)}{b-a}
}
\]

Định lý giá trị trung bình được chứng minh.

## 5. Vai trò của từng giả thiết

Hai giả thiết chính của định lý Lagrange là tính liên tục trên đoạn đóng và tính khả vi trên khoảng mở. Mỗi điều kiện đảm bảo một phần thiết yếu của lập luận.

### Liên tục trên đoạn đóng

Tính liên tục trên \([a,b]\) bảo đảm hàm không bị đứt đoạn tại các điểm trong đoạn, kể cả hai đầu mút. Nó cũng cho phép áp dụng định lý giá trị lớn nhất và nhỏ nhất trên đoạn đóng trong một chứng minh kinh điển của Rolle.

Nếu hàm bị gián đoạn, kết luận có thể sai.

Ví dụ:

\[
f(x)=
\begin{cases}
0,&x<1\\
1,&x\ge1
\end{cases}
\]

trên \([0,2]\). Hàm có:

\[
\frac{f(2)-f(0)}{2-0}=\frac12
\]

Nhưng đạo hàm bằng 0 ở mọi điểm \(x\ne1\), còn tại \(x=1\) đạo hàm không tồn tại. Không có điểm \(c\in(0,2)\) sao cho \(f'(c)=1/2\).

### Khả vi trên khoảng mở

Khả vi bảo đảm đạo hàm tồn tại tại mọi điểm bên trong đoạn. Nếu hàm có góc nhọn hoặc điểm nhọn, kết luận có thể thất bại.

Ví dụ:

\[
f(x)=|x|
\]

trên \([-1,1]\). Hàm liên tục trên đoạn và:

\[
\frac{f(1)-f(-1)}{1-(-1)}=0
\]

Nhưng:

\[
f'(x)=
\begin{cases}
-1,&x<0\\
1,&x>0
\end{cases}
\]

Đạo hàm không tồn tại tại \(x=0\). Không có điểm nào trong \((-1,1)\) có đạo hàm bằng 0.

### Vì sao không yêu cầu khả vi tại hai đầu mút?

Định lý chỉ cần đạo hàm tại một điểm \(c\) nằm trong \((a,b)\). Do đó không cần đạo hàm một phía hoặc đạo hàm hai phía tại \(a,b\). Hàm chỉ cần liên tục tại hai đầu mút.

### Vì sao điều kiện \(a<b\) quan trọng?

Mẫu số \(b-a\) phải khác 0. Định lý được phát biểu trên một đoạn có độ dài dương.

## 6. Định lý giá trị trung bình Cauchy

Định lý Cauchy mở rộng định lý Lagrange cho hai hàm.

**Phát biểu.** Giả sử \(f,g\) liên tục trên \([a,b]\) và khả vi trên \((a,b)\). Khi đó tồn tại \(c\in(a,b)\) sao cho:

\[
\boxed{
(f(b)-f(a))g'(c)
=(g(b)-g(a))f'(c)
}
\]

Nếu \(g'(c)\ne0\), ta có thể viết:

\[
\frac{f'(c)}{g'(c)}
=\frac{f(b)-f(a)}{g(b)-g(a)}
\]

khi mẫu số ở vế phải khác 0.

Dạng đẳng thức nhân chéo là phát biểu an toàn hơn vì không đòi hỏi chia cho các đại lượng có thể bằng 0.

### Chứng minh bằng Rolle

Đặt:

\[
h(x)=(f(b)-f(a))(g(x)-g(a))
-(g(b)-g(a))(f(x)-f(a))
\]

Ta có:

\[
h(a)=0
\]

và:

\[
\begin{aligned}
h(b)
&=(f(b)-f(a))(g(b)-g(a))\\
&\quad -(g(b)-g(a))(f(b)-f(a))\\
&=0
\end{aligned}
\]

Hàm \(h\) liên tục trên \([a,b]\) và khả vi trên \((a,b)\). Theo Rolle, tồn tại \(c\in(a,b)\) sao cho \(h'(c)=0\).

Tính đạo hàm:

\[
h'(x)=(f(b)-f(a))g'(x)
-(g(b)-g(a))f'(x)
\]

Thay \(x=c\), ta được:

\[
(f(b)-f(a))g'(c)
=(g(b)-g(a))f'(c)
\]

Đó là kết luận của định lý Cauchy.

### Lagrange là trường hợp riêng

Chọn \(g(x)=x\). Khi đó:

\[
g(b)-g(a)=b-a,\qquad g'(c)=1
\]

Định lý Cauchy trở thành:

\[
f(b)-f(a)=(b-a)f'(c)
\]

chính là định lý giá trị trung bình Lagrange.

## 7. Diễn giải hình học

Với định lý Lagrange, đường cát tuyến nối hai đầu mút của đồ thị có hệ số góc:

\[
m=\frac{f(b)-f(a)}{b-a}
\]

Định lý bảo đảm có ít nhất một tiếp tuyến tại một điểm bên trong đoạn có cùng hệ số góc.

~~~text
 y
 |
 |                         • (b, f(b))
 |                    ____/
 |               ____/       tiếp tuyến song song
 |          ____/             với đường cát tuyến
 |     •___/
 | (a, f(a))
 +-------------------------------- x
        a       c               b
~~~

Hình minh họa chỉ biểu diễn trực giác. Một hàm có thể có nhiều điểm \(c\) thỏa mãn kết luận, và đồ thị không nhất thiết có hình dạng đơn giản như hình vẽ.

## 8. Dùng định lý để chứng minh hàm tăng hoặc giảm

Định lý giá trị trung bình giúp chuyển dấu của đạo hàm thành so sánh giá trị hàm.

### Đạo hàm dương

Nếu \(f\) liên tục trên \([a,b]\), khả vi trên \((a,b)\) và:

\[
f'(x)>0\quad\text{với mọi }x\in(a,b)
\]

thì \(f\) tăng nghiêm ngặt trên \([a,b]\).

Thật vậy, lấy hai điểm bất kỳ \(x_1<x_2\) trong đoạn. Áp dụng MVT trên \([x_1,x_2]\), tồn tại \(c\in(x_1,x_2)\) sao cho:

\[
f(x_2)-f(x_1)=f'(c)(x_2-x_1)
\]

Vì \(f'(c)>0\) và \(x_2-x_1>0\), suy ra:

\[
f(x_2)>f(x_1)
\]

### Đạo hàm âm

Tương tự, nếu:

\[
f'(x)<0
\]

trên khoảng đang xét, thì hàm giảm nghiêm ngặt.

### Đạo hàm không âm hoặc không dương

Nếu \(f'(x)\ge0\) thì \(f\) không giảm; nếu \(f'(x)\le0\) thì \(f\) không tăng, với các giả thiết liên tục và khả vi tương ứng.

Lưu ý: điều kiện \(f'(x)\ge0\) không nhất thiết cho hàm tăng nghiêm ngặt. Ví dụ \(f(x)=x^3\) tăng nghiêm ngặt dù đạo hàm bằng 0 tại \(x=0\); còn hàm hằng trên một đoạn có đạo hàm bằng 0 nhưng không tăng nghiêm ngặt.

## 9. Dùng định lý để chặn độ thay đổi của hàm

Giả sử \(f\) liên tục trên \([a,b]\), khả vi trên \((a,b)\) và:

\[
|f'(x)|\le M
\]

với mọi \(x\in(a,b)\). Theo MVT, với hai điểm \(x,y\) trong đoạn, tồn tại \(c\) giữa chúng sao cho:

\[
f(x)-f(y)=f'(c)(x-y)
\]

Lấy giá trị tuyệt đối:

\[
|f(x)-f(y)|
=|f'(c)||x-y|
\le M|x-y|
\]

Do đó:

\[
\boxed{|f(x)-f(y)|\le M|x-y|}
\]

Đây là một điều kiện Lipschitz với hằng số \(M\). Nó cho biết hàm không thể thay đổi nhanh hơn tốc độ giới hạn \(M\).

### Ví dụ

Với \(f(x)=\sin x\), ta có:

\[
f'(x)=\cos x,\qquad |\cos x|\le1
\]

Vì vậy, với mọi \(x,y\in\mathbb{R}\):

\[
\boxed{|\sin x-\sin y|\le|x-y|}
\]

Bất đẳng thức này rất hữu ích khi đánh giá độ nhạy của hàm và lan truyền sai số.

## 10. Dùng định lý để chứng minh bất đẳng thức

MVT thường biến một bất đẳng thức về hàm thành bất đẳng thức về đạo hàm.

### Ví dụ: bất đẳng thức logarit

Với \(x>0\), xét:

\[
f(x)=\ln x
\]

Ta có:

\[
f'(x)=\frac1x
\]

Nếu \(x>1\), áp dụng MVT trên \([1,x]\), tồn tại \(c\in(1,x)\) sao cho:

\[
\ln x-\ln1=\frac1c(x-1)
\]

Vì \(c>1\), nên \(1/c<1\). Do đó:

\[
\boxed{\ln x<x-1\quad (x>1)}
\]

Nếu \(0<x<1\), áp dụng MVT trên \([x,1]\), tồn tại \(c\in(x,1)\) sao cho:

\[
0-\ln x=\frac1c(1-x)
\]

Vì \(c<1\), nên \(1/c>1\), suy ra:

\[
-\ln x>1-x
\]

hay:

\[
\ln x<x-1
\]

Vậy bất đẳng thức đúng với mọi \(x>0,\ x\ne1\), và có dấu bằng tại \(x=1\).

### Ví dụ: bất đẳng thức lượng giác

Vì \(|\cos t|\le1\), từ kết quả phần trước:

\[
|\sin x-\sin y|\le|x-y|
\]

Ta có một bất đẳng thức toàn cục mà không cần khai triển chuỗi Taylor.

## 11. Dùng định lý để chứng minh tính duy nhất

Một cách phổ biến để chứng minh phương trình \(f(x)=0\) có nhiều nhất một nghiệm là chứng minh \(f\) đơn điệu nghiêm ngặt.

Giả sử \(f'(x)>0\) trên một khoảng. Khi đó \(f\) tăng nghiêm ngặt. Nếu tồn tại hai nghiệm \(x_1<x_2\), ta phải có:

\[
f(x_1)<f(x_2)
\]

nhưng cả hai đều bằng 0, mâu thuẫn.

Vì vậy phương trình có nhiều nhất một nghiệm.

### Ví dụ

Xét phương trình:

\[
x^3+x+1=0
\]

Đặt:

\[
f(x)=x^3+x+1
\]

Ta có:

\[
f'(x)=3x^2+1>0
\]

với mọi \(x\in\mathbb{R}\). Do đó \(f\) tăng nghiêm ngặt và phương trình có nhiều nhất một nghiệm thực.

Mặt khác:

\[
f(-1)=-1<0,\qquad f(0)=1>0
\]

Theo định lý giá trị trung gian, tồn tại ít nhất một nghiệm trong \((-1,0)\). Kết hợp hai kết quả, phương trình có đúng một nghiệm thực.

## 12. Dùng định lý để chứng minh hai hàm bằng nhau

Giả sử \(f\) và \(g\) liên tục trên đoạn và khả vi trong khoảng mở. Nếu:

\[
f'(x)=g'(x)
\]

với mọi điểm bên trong khoảng, thì:

\[
(f-g)'(x)=0
\]

Theo MVT, với mọi \(x<y\), tồn tại \(c\in(x,y)\) sao cho:

\[
(f-g)(y)-(f-g)(x)
=(f-g)'(c)(y-x)=0
\]

Do đó \(f-g\) là hàm hằng. Tức là tồn tại hằng số \(C\) sao cho:

\[
\boxed{f(x)=g(x)+C}
\]

Đây là cơ sở cho kết luận quen thuộc: hai nguyên hàm của cùng một hàm trên một khoảng liên thông chỉ khác nhau một hằng số.

## 13. Liên hệ với sai số xấp xỉ tuyến tính

Tại điểm \(a\), xấp xỉ tuyến tính của \(f\) là:

\[
L(x)=f(a)+f'(a)(x-a)
\]

Nếu đạo hàm bậc hai tồn tại và bị chặn:

\[
|f''(t)|\le M
\]

trên đoạn nối \(a\) và \(x\), thì phần dư của xấp xỉ tuyến tính thỏa:

\[
\boxed{
|f(x)-L(x)|\le\frac{M}{2}|x-a|^2
}
\]

Kết quả này có thể chứng minh bằng định lý Taylor với phần dư Lagrange; định lý giá trị trung bình là một thành phần quan trọng trong lập luận đó.

Ý nghĩa: nếu độ cong của hàm bị giới hạn, sai số xấp xỉ tuyến tính tăng không nhanh hơn bình phương khoảng cách đến điểm khai triển.

### Ví dụ

Xét \(f(x)=\cos x\) quanh \(a=0\). Ta có:

\[
L(x)=1
\]

vì \(f(0)=1\), \(f'(0)=0\). Đạo hàm bậc hai:

\[
f''(x)=-\cos x
\]

nên \(|f''(x)|\le1\). Vì vậy:

\[
\boxed{|\cos x-1|\le\frac{x^2}{2}}
\]

với mọi \(x\) trong miền đang xét, đặc biệt trên đoạn nối 0 và \(x\).

## 14. Định lý giá trị trung bình và giới hạn

MVT cũng giúp chứng minh một số giới hạn. Ví dụ, nếu \(f\) khả vi trong lân cận của \(a\), thì với \(x\ne a\), áp dụng MVT trên đoạn có hai đầu \(a,x\), tồn tại \(c_x\) nằm giữa \(a\) và \(x\) sao cho:

\[
\frac{f(x)-f(a)}{x-a}=f'(c_x)
\]

Khi \(x\to a\), điểm \(c_x\to a\). Nếu \(f'\) liên tục tại \(a\), ta suy ra:

\[
\lim_{x\to a}\frac{f(x)-f(a)}{x-a}=f'(a)
\]

Đây là cách diễn giải trực tiếp định nghĩa đạo hàm bằng tốc độ thay đổi trung bình trên các khoảng ngày càng nhỏ.

Cần lưu ý rằng tính khả vi tại \(a\) đã chính là sự tồn tại của giới hạn thương sai phân; tính liên tục của đạo hàm là một điều kiện đủ thuận tiện cho lập luận giới hạn trên, không phải điều kiện cần để hàm khả vi.

## 15. Ứng dụng trong phân tích thuật toán và hệ thống

### Tốc độ tăng của hàm chi phí

Giả sử \(T(n)\) là mô hình thời gian chạy được mở rộng thành một hàm thực khả vi \(T(x)\). Trên đoạn \([a,b]\), MVT cho biết tồn tại \(c\in(a,b)\) sao cho:

\[
T'(c)=\frac{T(b)-T(a)}{b-a}
\]

Điều này liên hệ mức tăng thời gian chạy trung bình khi kích thước đầu vào thay đổi với tốc độ tăng tức thời tại một kích thước nằm giữa.

Mô hình liên tục là công cụ phân tích; kích thước đầu vào thực tế thường là số nguyên, nên cần diễn giải phù hợp khi chuyển kết quả về thuật toán rời rạc.

### Chặn độ nhạy của mô hình

Nếu đầu ra \(f(x)\) của một mô hình có đạo hàm bị chặn bởi \(M\), thì:

\[
|f(x)-f(y)|\le M|x-y|
\]

Một thay đổi nhỏ ở đầu vào chỉ có thể làm đầu ra thay đổi tối đa theo tỷ lệ \(M\). Đây là ý tưởng nền tảng trong phân tích ổn định và đánh giá độ nhạy.

### Sai số số học

Nếu một hàm được thay bằng xấp xỉ tuyến tính trong một bước tính toán, giới hạn đạo hàm hoặc đạo hàm bậc hai giúp kiểm soát sai số. MVT cung cấp các cận định lượng thay vì chỉ dựa vào hình vẽ hoặc trực giác.

## 16. Phân biệt định lý giá trị trung bình với định lý giá trị trung bình tích phân

Định lý giá trị trung bình Lagrange nói rằng có một điểm mà đạo hàm bằng tốc độ thay đổi trung bình của hàm:

\[
f'(c)=\frac{f(b)-f(a)}{b-a}
\]

Một định lý khác, thường gọi là định lý giá trị trung bình cho tích phân, nói rằng nếu \(f\) liên tục trên \([a,b]\), thì tồn tại \(c\in[a,b]\) sao cho:

\[
\int_a^b f(x)\,dx=f(c)(b-a)
\]

Hai định lý có dạng và điều kiện khác nhau:

- MVT Lagrange áp dụng cho hàm liên tục trên đoạn và khả vi trong khoảng mở.
- Định lý giá trị trung bình tích phân áp dụng cho hàm liên tục trên đoạn và liên hệ tích phân với một giá trị hàm.

Không nên nhầm hai kết quả chỉ vì cùng có tên “giá trị trung bình”.

## 17. Những lỗi thường gặp khi áp dụng MVT

- **Bỏ qua tính liên tục trên đoạn đóng:** chỉ biết hàm khả vi trong khoảng mở chưa đủ nếu hàm không liên tục ở đầu mút.
- **Bỏ qua tính khả vi bên trong:** hàm có góc nhọn hoặc điểm không khả vi có thể làm kết luận thất bại.
- **Tìm \(c\) ở ngoài đoạn:** điểm được bảo đảm phải thuộc \((a,b)\).
- **Cho rằng \(c\) duy nhất:** định lý chỉ bảo đảm tồn tại ít nhất một điểm.
- **Nhầm tốc độ trung bình với đạo hàm ở đầu mút:** đạo hàm bằng tốc độ trung bình tại một điểm bên trong, không nhất thiết ở \(a\) hoặc \(b\).
- **Chia trong định lý Cauchy khi mẫu số có thể bằng 0:** nên giữ dạng nhân chéo nếu chưa biết đạo hàm hoặc hiệu giá trị ở mẫu khác 0.
- **Dùng dấu đạo hàm không đúng:** \(f'>0\) cho tăng nghiêm ngặt; \(f'\ge0\) chỉ bảo đảm không giảm.
- **Khẳng định hàm khả vi khi chỉ biết liên tục:** liên tục không kéo theo khả vi.
- **Dùng MVT cho hàm rời rạc:** định lý cần hàm thực liên tục và khả vi trên các miền tương ứng; một dãy số nguyên không tự động đáp ứng điều kiện.
- **Quên kiểm tra \(a<b\):** đoạn phải có độ dài dương để thương sai phân được xác định.

## 18. Quy trình giải bài toán

Khi cần áp dụng định lý giá trị trung bình:

1. Xác định đoạn \([a,b]\) và kiểm tra \(a<b\).
2. Kiểm tra hàm liên tục trên toàn đoạn, kể cả hai đầu mút.
3. Kiểm tra hàm khả vi tại mọi điểm trong khoảng mở.
4. Tính thương sai phân \((f(b)-f(a))/(b-a)\).
5. Viết phương trình \(f'(c)=(f(b)-f(a))/(b-a)\).
6. Giải phương trình để tìm các điểm ứng viên.
7. Giữ lại nghiệm nằm trong \((a,b)\).
8. Nếu mục tiêu là chứng minh tính đơn điệu hoặc bất đẳng thức, áp dụng MVT trên một đoạn con tùy ý.
9. Nêu rõ giả thiết và kết luận; không khẳng định tính duy nhất nếu chưa chứng minh riêng.

## 19. Tự kiểm tra

**Bài 1.** Phát biểu định lý giá trị trung bình Lagrange.

Nếu \(f\) liên tục trên \([a,b]\) và khả vi trên \((a,b)\), tồn tại \(c\in(a,b)\) sao cho:

\[
f'(c)=\frac{f(b)-f(a)}{b-a}
\]

**Bài 2.** Cho \(f(x)=x^2+1\) trên \([1,3]\). Tìm điểm \(c\) được bảo đảm bởi MVT.

Ta có:

\[
\frac{f(3)-f(1)}{3-1}
=\frac{10-2}{2}=4
\]

Vì \(f'(x)=2x\), ta giải \(2c=4\), được:

\[
\boxed{c=2}
\]

**Bài 3.** Vì sao \(f(x)=|x|\) trên \([-1,1]\) không thỏa giả thiết khả vi của MVT?

Hàm không khả vi tại \(x=0\), dù liên tục trên đoạn.

**Bài 4.** Nếu \(f'(x)>0\) trên một khoảng và hàm thỏa các giả thiết cần thiết, ta kết luận gì?

Hàm tăng nghiêm ngặt trên khoảng đó.

**Bài 5.** Nếu \(|f'(x)|\le3\), hãy nêu một cận cho \(|f(5)-f(2)|\), giả sử các giả thiết MVT đúng trên \([2,5]\).

\[
|f(5)-f(2)|\le3|5-2|=9
\]

**Bài 6.** Định lý Rolle là trường hợp đặc biệt của MVT khi nào?

Khi \(f(a)=f(b)\), thương sai phân bằng 0, nên có \(c\in(a,b)\) sao cho \(f'(c)=0\).

**Bài 7.** Định lý Cauchy khác định lý Lagrange ở điểm nào?

Cauchy xét hai hàm \(f,g\) và cho đẳng thức:

\[
(f(b)-f(a))g'(c)
=(g(b)-g(a))f'(c)
\]

Lagrange thu được khi chọn \(g(x)=x\).

**Bài 8.** MVT có khẳng định điểm \(c\) là duy nhất không?

Không. Định lý chỉ bảo đảm tồn tại ít nhất một điểm; có thể có nhiều điểm thỏa mãn.

Định lý giá trị trung bình nối tốc độ thay đổi trung bình với đạo hàm tại một điểm bên trong đoạn. Hai giả thiết cốt lõi là hàm liên tục trên đoạn đóng và khả vi trên khoảng mở. Từ định lý Rolle, Lagrange và Cauchy, ta có công cụ chứng minh tính đơn điệu, tính duy nhất, bất đẳng thức và các cận sai số. Mỗi lần áp dụng cần kiểm tra giả thiết trước, xác định đúng khoảng và diễn giải điểm tồn tại \(c\) trong phạm vi kết luận của định lý.