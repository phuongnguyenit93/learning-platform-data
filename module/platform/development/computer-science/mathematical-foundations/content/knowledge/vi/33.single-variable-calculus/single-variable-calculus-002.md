# Giới hạn hàm và giới hạn dãy

Giới hạn mô tả xu hướng của một đại lượng khi đầu vào tiến gần đến một giá trị hoặc tăng không giới hạn. Với dãy số, ta hỏi các số hạng tiến gần đến đâu khi chỉ số tăng mãi. Với hàm số, ta hỏi giá trị của hàm tiến gần đến đâu khi biến độc lập tiến gần một điểm. Khái niệm này là nền tảng để định nghĩa tính liên tục, đạo hàm và tích phân.

Trong khoa học máy tính, giới hạn giúp phân tích sai số của thuật toán, hành vi của một dãy xấp xỉ, độ ổn định của phép lặp và xu hướng của các hàm tăng trưởng. Bài học thuộc chương **Giải tích một biến** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi ký hiệu và lập luận toán học được dùng để mô hình hóa và phân tích các quá trình. Ta sẽ xây dựng định nghĩa epsilon–N cho dãy, epsilon–delta cho hàm, rồi sử dụng các định lý giới hạn để tính toán và chứng minh.

## 1. Ý tưởng trực quan về giới hạn

Một dãy số là danh sách có thứ tự:

\[
a_1,a_2,a_3,\ldots
\]

Ta nói dãy tiến đến số \(L\) nếu các số hạng càng về sau càng gần \(L\), và từ một vị trí đủ lớn trở đi mọi số hạng đều nằm trong bất kỳ khoảng nhỏ nào quanh \(L\).

Ví dụ:

\[
a_n=\frac{n}{n+1}
=1-\frac{1}{n+1}.
\]

Khi \(n\) tăng, số hạng tiến gần 1. Ta viết:

\[
\lim_{n\to\infty}\frac{n}{n+1}=1.
\]

Với hàm số, ý tưởng tương tự nhưng đầu vào tiến gần một điểm:

\[
\lim_{x\to 2}(x^2+1)=5.
\]

Khi \(x\) đủ gần 2 nhưng có thể khác 2, giá trị \(x^2+1\) đủ gần 5. Giá trị của hàm ngay tại \(x=2\) không phải điều quyết định giới hạn; điều quan trọng là hành vi ở các điểm lân cận.

## 2. Giới hạn của dãy số: định nghĩa epsilon–N

Cho dãy số thực \((a_n)\). Ta nói dãy hội tụ đến \(L\in\mathbb R\), ký hiệu:

\[
\boxed{\lim_{n\to\infty}a_n=L}
\]

nếu với mọi \(\varepsilon>0\), tồn tại số nguyên dương \(N\) sao cho:

\[
\boxed{n\ge N\Rightarrow |a_n-L|<\varepsilon.}
\]

Định nghĩa này thường được gọi là định nghĩa epsilon–N.

- \(\varepsilon\) là độ sai lệch tối đa ta chấp nhận quanh giới hạn.
- \(N\) là mốc chỉ số phụ thuộc vào \(\varepsilon\).
- Khi \(n\ge N\), mọi số hạng đều nằm trong khoảng \((L-\varepsilon,L+\varepsilon)\).

Điểm quan trọng là từ một chỉ số đủ lớn trở đi, **tất cả** số hạng đều phải nằm trong khoảng yêu cầu. Chỉ có một số hạng gần \(L\) là chưa đủ để chứng minh hội tụ.

### Ví dụ 1: chứng minh \(1/n\to 0\)

Ta cần chứng minh rằng với mọi \(\varepsilon>0\), có thể chọn \(N\) sao cho:

\[
n\ge N\Rightarrow \left|\frac1n-0\right|<\varepsilon.
\]

Vì \(1/n<\varepsilon\) tương đương \(n>1/\varepsilon\), ta chọn một số nguyên \(N>1/\varepsilon\), chẳng hạn:

\[
N=\left\lfloor\frac1\varepsilon\right\rfloor+1.
\]

Khi \(n\ge N\), ta có \(n>1/\varepsilon\), do đó \(1/n<\varepsilon\). Vậy:

\[
\boxed{\lim_{n\to\infty}\frac1n=0.}
\]

### Ví dụ 2: chứng minh \(n/(n+1)\to 1\)

Ta biến đổi sai lệch:

\[
\left|\frac{n}{n+1}-1\right|
=\frac1{n+1}.
\]

Với \(\varepsilon>0\), chọn \(N>1/\varepsilon\). Khi \(n\ge N\):

\[
\frac1{n+1}<\frac1n\le\frac1N<\varepsilon.
\]

Do đó:

\[
\boxed{\lim_{n\to\infty}\frac{n}{n+1}=1.}
\]

## 3. Dãy không hội tụ

Không phải dãy nào cũng có giới hạn hữu hạn.

### Dãy dao động

Xét:

\[
a_n=(-1)^n.
\]

Các số hạng luân phiên giữa \(-1\) và \(1\). Với \(\varepsilon=1/2\), không có mốc \(N\) nào khiến mọi số hạng sau đó nằm trong một khoảng bán kính \(1/2\) quanh cùng một số \(L\). Dãy không hội tụ.

### Dãy tăng không bị chặn

Với \(a_n=n\), các số hạng tăng không giới hạn. Dãy không hội tụ đến một số thực hữu hạn. Ta có thể nói dãy tiến tới \(+\infty\) theo nghĩa mở rộng.

### Dãy có các số hạng ngày càng nhỏ nhưng không đơn điệu

Ví dụ:

\[
a_n=\frac{(-1)^n}{n}.
\]

Dãy đổi dấu nhưng độ lớn tiến về 0:

\[
|a_n|=\frac1n\to0.
\]

Vì \(-1/n\le a_n\le1/n\), định lý kẹp cho thấy \(a_n\to0\).

## 4. Giới hạn vô cực của dãy

Ta viết:

\[
\lim_{n\to\infty}a_n=+\infty
\]

nếu với mọi \(M>0\), tồn tại \(N\) sao cho:

\[
n\ge N\Rightarrow a_n>M.
\]

Tương tự, \(a_n\to-\infty\) nếu với mọi \(M>0\), từ một chỉ số đủ lớn trở đi \(a_n<-M\).

Đây không phải hội tụ đến một số thực; \(+\infty\) và \(-\infty\) là ký hiệu mô tả sự tăng hoặc giảm không giới hạn.

Ví dụ:

\[
\lim_{n\to\infty}n^2=+\infty,
\qquad
\lim_{n\to\infty}(-n)=-\infty.
\]

## 5. Dãy đơn điệu và định lý hội tụ đơn điệu

Dãy \((a_n)\) tăng nếu \(a_{n+1}\ge a_n\) với mọi \(n\); dãy giảm nếu \(a_{n+1}\le a_n\).

**Định lý hội tụ đơn điệu:**

- Mọi dãy tăng và bị chặn trên đều hội tụ.
- Mọi dãy giảm và bị chặn dưới đều hội tụ.

Giới hạn của dãy tăng bị chặn trên bằng cận trên đúng nhỏ nhất (supremum) của tập các số hạng. Định lý dựa trên tính đầy đủ của tập số thực.

### Ví dụ

Xét:

\[
a_n=1-\frac1n,\qquad n\ge1.
\]

Ta có:

\[
a_{n+1}-a_n
=\frac1n-\frac1{n+1}
=\frac1{n(n+1)}>0.
\]

Dãy tăng. Đồng thời \(a_n<1\), nên bị chặn trên bởi 1. Theo định lý hội tụ đơn điệu, dãy hội tụ; từ công thức trực tiếp, giới hạn là 1.

Định lý này hữu ích khi khó tìm giới hạn bằng biến đổi đại số nhưng dễ chứng minh tính đơn điệu và bị chặn.

## 6. Tiêu chuẩn Cauchy cho dãy

Một dãy \((a_n)\) là dãy Cauchy nếu với mọi \(\varepsilon>0\), tồn tại \(N\) sao cho:

\[
m,n\ge N\Rightarrow |a_m-a_n|<\varepsilon.
\]

Nghĩa là các số hạng ở đủ xa trong dãy gần nhau từng đôi một, không cần biết trước giới hạn là số nào.

**Tiêu chuẩn Cauchy trong \(\mathbb R\):** một dãy số thực hội tụ khi và chỉ khi nó là dãy Cauchy.

Tính đầy đủ của \(\mathbb R\) làm cho điều kiện Cauchy đủ để bảo đảm có giới hạn thực. Trong tập số hữu tỉ \(\mathbb Q\), mệnh đề này không đúng nếu giới hạn cần nằm trong \(\mathbb Q\): có những dãy Cauchy hữu tỉ hội tụ đến số vô tỉ.

Tiêu chuẩn Cauchy đặc biệt hữu ích trong chứng minh hội tụ của các thuật toán lặp và các dãy xấp xỉ.

## 7. Định nghĩa giới hạn hàm epsilon–delta

Cho hàm \(f\) xác định trên một miền chứa các điểm đủ gần \(a\), ngoại trừ có thể tại chính \(a\). Ta nói:

\[
\boxed{\lim_{x\to a}f(x)=L}
\]

nếu với mọi \(\varepsilon>0\), tồn tại \(\delta>0\) sao cho:

\[
\boxed{0<|x-a|<\delta
\Rightarrow |f(x)-L|<\varepsilon.}
\]

Đây là định nghĩa epsilon–delta.

- \(\varepsilon\) quy định độ gần của giá trị hàm với \(L\).
- \(\delta\) quy định độ gần của đầu vào với \(a\).
- Điều kiện \(0<|x-a|\) loại trừ điểm \(x=a\); giới hạn chỉ xét hành vi khi tiến gần điểm đó.

Trình tự lượng từ rất quan trọng: với mỗi \(\varepsilon>0\), ta phải tìm được một \(\delta>0\). Giá trị \(\delta\) thường phụ thuộc vào \(\varepsilon\), \(f\) và \(a\), nhưng không được phụ thuộc vào \(x\).

### Ví dụ: chứng minh \(\lim_{x\to2}(3x+1)=7\)

Ta có:

\[
|(3x+1)-7|=3|x-2|.
\]

Với một \(\varepsilon>0\), chọn:

\[
\delta=\frac{\varepsilon}{3}.
\]

Nếu \(0<|x-2|<\delta\), thì:

\[
|(3x+1)-7|
=3|x-2|<3\delta=\varepsilon.
\]

Vậy:

\[
\boxed{\lim_{x\to2}(3x+1)=7.}
\]

## 8. Ví dụ epsilon–delta với hàm bình phương

Chứng minh:

\[
\lim_{x\to2}x^2=4.
\]

Ta phân tích:

\[
|x^2-4|=|x-2||x+2|.
\]

Thừa số \(|x+2|\) còn phụ thuộc \(x\), nên ta khống chế nó bằng cách yêu cầu thêm \(|x-2|<1\). Khi đó:

\[
1<x<3\Rightarrow |x+2|<5.
\]

Ta chọn:

\[
\delta=\min\left(1,\frac{\varepsilon}{5}\right).
\]

Nếu \(0<|x-2|<\delta\), thì:

\[
|x^2-4|
=|x-2||x+2|
<5|x-2|
<5\delta
\le\varepsilon.
\]

Vậy giới hạn bằng 4.

Ví dụ này minh họa kỹ thuật thường dùng trong chứng minh epsilon–delta: phân tích sai lệch thành tích, rồi giới hạn một thừa số bằng cách chọn một lân cận đủ nhỏ.

## 9. Giới hạn không phụ thuộc giá trị tại điểm

Giả sử hai hàm \(f\) và \(g\) bằng nhau tại mọi điểm trong một lân cận thủng của \(a\), tức là tồn tại \(\delta_0>0\) sao cho:

\[
0<|x-a|<\delta_0\Rightarrow f(x)=g(x).
\]

Khi đó \(f\) và \(g\) có cùng giới hạn tại \(a\), nếu một trong hai giới hạn tồn tại.

Đặc biệt, thay đổi hoặc gán lại giá trị của hàm tại đúng điểm \(a\) không làm thay đổi giới hạn khi \(x\to a\).

Ví dụ:

\[
f(x)=
\begin{cases}
\frac{x^2-1}{x-1},&x\ne1,\\
100,&x=1.
\end{cases}
\]

Với \(x\ne1\), ta rút gọn:

\[
\frac{x^2-1}{x-1}=x+1.
\]

Do đó:

\[
\lim_{x\to1}f(x)=2,
\]

cho dù \(f(1)=100\).

## 10. Giới hạn trái và giới hạn phải

Giới hạn hai phía tại \(a\) xét các giá trị \(x\) tiến đến \(a\) từ cả hai phía. Ta cũng có thể xét riêng từng phía.

**Giới hạn trái:**

\[
\lim_{x\to a^-}f(x)=L
\]

nếu \(f(x)\) tiến đến \(L\) khi \(x<a\) tiến gần \(a\).

**Giới hạn phải:**

\[
\lim_{x\to a^+}f(x)=L
\]

nếu \(f(x)\) tiến đến \(L\) khi \(x>a\) tiến gần \(a\).

Với miền xác định là một khoảng, định nghĩa epsilon–delta một phía lần lượt dùng:

\[
0<a-x<\delta
\]

hoặc:

\[
0<x-a<\delta.
\]

### Ví dụ hàm bước

Xét:

\[
f(x)=
\begin{cases}
-1,&x<0,\\
1,&x\ge0.
\end{cases}
\]

Khi \(x\to0^-\), \(f(x)=-1\); khi \(x\to0^+\), \(f(x)=1\). Hai giới hạn một phía khác nhau, nên giới hạn hai phía tại 0 không tồn tại.

## 11. Điều kiện tồn tại giới hạn hai phía

Nếu \(a\) là điểm trong của miền xác định và hai giới hạn một phía đều tồn tại hữu hạn, thì:

\[
\boxed{\lim_{x\to a}f(x)=L
\iff
\lim_{x\to a^-}f(x)
=\lim_{x\to a^+}f(x)=L.}
\]

Nếu hai giới hạn một phía khác nhau, giới hạn hai phía không tồn tại.

Ví dụ hàm:

\[
f(x)=|x|
\]

có:

\[
\lim_{x\to0^-}|x|=0,\qquad
\lim_{x\to0^+}|x|=0.
\]

Do đó \(\lim_{x\to0}|x|=0\).

Ở đầu mút của miền xác định, thường chỉ xét giới hạn một phía từ bên trong miền.

## 12. Tiêu chuẩn dãy cho giới hạn hàm

Một cách kiểm tra giới hạn hàm là dùng các dãy đầu vào.

**Tiêu chuẩn dãy (Heine):** nếu \(a\) là điểm tụ của miền xác định, thì:

\[
\boxed{\lim_{x\to a}f(x)=L}
\]

khi và chỉ khi với mọi dãy \((x_n)\) trong miền xác định thỏa:

\[
x_n\ne a,\qquad x_n\to a,
\]

ta đều có:

\[
f(x_n)\to L.
\]

Tiêu chuẩn này nối giới hạn hàm với giới hạn dãy. Nó đặc biệt hữu ích để chứng minh một giới hạn không tồn tại: chỉ cần tìm hai dãy cùng tiến đến \(a\) nhưng ảnh của chúng có giới hạn khác nhau, hoặc một dãy ảnh không hội tụ.

### Ví dụ chứng minh không tồn tại giới hạn

Xét:

\[
f(x)=\sin\left(\frac1x\right),\qquad x\ne0.
\]

Chọn:

\[
x_n=\frac1{\frac{\pi}{2}+2\pi n},
\qquad
y_n=\frac1{\frac{3\pi}{2}+2\pi n}.
\]

Cả hai dãy đều tiến đến 0, nhưng:

\[
f(x_n)=1,\qquad f(y_n)=-1.
\]

Vì hai dãy ảnh có giới hạn khác nhau, \(\lim_{x\to0}\sin(1/x)\) không tồn tại.

## 13. Các định lý giới hạn cơ bản

Giả sử:

\[
\lim_{x\to a}f(x)=L,\qquad
\lim_{x\to a}g(x)=M.
\]

Khi các biểu thức được xác định trong lân cận đang xét, ta có các quy tắc:

### Giới hạn hằng và đồng nhất

\[
\lim_{x\to a}c=c,\qquad
\lim_{x\to a}x=a.
\]

### Tổng và hiệu

\[
\boxed{\lim_{x\to a}(f(x)\pm g(x))=L\pm M.}
\]

### Nhân với hằng số

\[
\boxed{\lim_{x\to a}cf(x)=cL.}
\]

### Tích

\[
\boxed{\lim_{x\to a}f(x)g(x)=LM.}
\]

### Thương

Nếu \(M\ne0\) và mẫu số khác 0 trong một lân cận thủng đủ nhỏ:

\[
\boxed{\lim_{x\to a}\frac{f(x)}{g(x)}=\frac{L}{M}.}
\]

### Lũy thừa nguyên dương

\[
\lim_{x\to a}f(x)^k=L^k,\qquad k\in\mathbb N.
\]

### Căn bậc n

Với căn bậc chẵn, cần các biểu thức nằm trong miền xác định và giới hạn phù hợp:

\[
\lim_{x\to a}\sqrt[n]{f(x)}=\sqrt[n]{L}
\]

khi \(n\) chẵn, \(f(x)\ge0\) trong miền xét và \(L\ge0\). Với căn bậc lẻ, hàm căn liên tục trên toàn trục thực.

Các quy tắc tương tự đúng cho giới hạn dãy.

## 14. Hàm hợp và định lý giới hạn

Nếu:

\[
\lim_{x\to a}g(x)=b
\]

và \(f\) liên tục tại \(b\), thì:

\[
\boxed{\lim_{x\to a}f(g(x))=f(b).}
\]

Đây là cách hợp thức hóa phép thay trực tiếp trong nhiều bài toán. Chẳng hạn, đa thức và hàm lượng giác, hàm mũ, hàm logarit trên miền xác định của chúng đều liên tục, nên có thể dùng tính liên tục để tính giới hạn hàm hợp.

Ví dụ:

\[
\lim_{x\to1}\sqrt{3x+1}
=\sqrt{3(1)+1}=2.
\]

Việc thay trực tiếp hợp lệ vì biểu thức bên trong tiến đến 4 và căn bậc hai liên tục tại 4.

## 15. Định lý kẹp

Nếu tồn tại một lân cận thủng của \(a\) sao cho:

\[
f(x)\le g(x)\le h(x),
\]

và:

\[
\lim_{x\to a}f(x)
=\lim_{x\to a}h(x)=L,
\]

thì:

\[
\boxed{\lim_{x\to a}g(x)=L.}
\]

Định lý kẹp cũng đúng với dãy: nếu từ một chỉ số đủ lớn trở đi \(a_n\le b_n\le c_n\), và hai dãy ngoài cùng cùng tiến đến \(L\), thì dãy ở giữa cũng tiến đến \(L\).

### Ví dụ: giới hạn của \(x\sin(1/x)\)

Vì:

\[
-1\le\sin(1/x)\le1,
\]

ta có:

\[
-|x|\le x\sin(1/x)\le|x|.
\]

Khi \(x\to0\), hai biên đều tiến đến 0. Theo định lý kẹp:

\[
\boxed{\lim_{x\to0}x\sin(1/x)=0.}
\]

### Giới hạn lượng giác cơ bản

Khi góc đo bằng radian:

\[
\boxed{\lim_{x\to0}\frac{\sin x}{x}=1.}
\]

Một chứng minh hình học chuẩn dùng bất đẳng thức:

\[
\cos x\le\frac{\sin x}{x}\le1
\]

với \(0<x<\pi/2\), sau đó áp dụng tính chẵn của \(\sin x/x\) để xét phía âm. Vì \(\cos x\to1\), định lý kẹp cho giới hạn bằng 1.

## 16. Giới hạn của dãy dùng các quy tắc đại số

Nếu:

\[
\lim_{n\to\infty}a_n=A,\qquad
\lim_{n\to\infty}b_n=B,
\]

thì:

\[
\lim(a_n\pm b_n)=A\pm B,
\]

\[
\lim(a_nb_n)=AB,
\]

và nếu \(B\ne0\), mẫu số khác 0 từ một chỉ số đủ lớn trở đi:

\[
\lim\frac{a_n}{b_n}=\frac AB.
\]

Các quy tắc này cho phép tính nhiều giới hạn bằng biến đổi đại số.

### Ví dụ: phân thức hữu tỉ

\[
\lim_{n\to\infty}\frac{3n^2-2n+1}{n^2+4}
=\lim_{n\to\infty}
\frac{3-\frac2n+\frac1{n^2}}
{1+\frac4{n^2}}
=3.
\]

Ta chia cả tử và mẫu cho lũy thừa cao nhất \(n^2\); các số hạng chứa \(1/n\) hoặc \(1/n^2\) tiến đến 0.

## 17. Giới hạn của hàm khi x tiến tới vô cùng

Ta viết:

\[
\lim_{x\to+\infty}f(x)=L
\]

nếu với mọi \(\varepsilon>0\), tồn tại \(R>0\) sao cho:

\[
x>R\Rightarrow |f(x)-L|<\varepsilon.
\]

Tương tự, \(x\to-\infty\) xét các giá trị âm có độ lớn đủ lớn.

Ví dụ:

\[
\lim_{x\to+\infty}\frac{2x+1}{x}=2,
\]

vì:

\[
\frac{2x+1}{x}=2+\frac1x
\]

và \(1/x\to0\).

Nếu giới hạn hữu hạn \(L\) tồn tại khi \(x\to+\infty\), đường thẳng \(y=L\) là tiệm cận ngang về phía \(+\infty\). Có thể có hai tiệm cận ngang khác nhau ở hai phía vô cực.

## 18. Giới hạn vô cực của hàm và tiệm cận đứng

Ta viết:

\[
\lim_{x\to a}f(x)=+\infty
\]

nếu với mọi \(M>0\), tồn tại \(\delta>0\) sao cho:

\[
0<|x-a|<\delta\Rightarrow f(x)>M.
\]

Giới hạn bằng \(-\infty\) được định nghĩa tương tự với \(f(x)<-M\).

Nếu ít nhất một giới hạn một phía của hàm tại \(a\) là \(+\infty\) hoặc \(-\infty\), đường thẳng \(x=a\) thường được gọi là tiệm cận đứng của đồ thị.

Ví dụ:

\[
\lim_{x\to0^+}\frac1x=+\infty,
\qquad
\lim_{x\to0^-}\frac1x=-\infty.
\]

Do đó \(x=0\) là tiệm cận đứng của đồ thị \(y=1/x\), dù giới hạn hai phía theo nghĩa một giá trị vô cực duy nhất không tồn tại.

## 19. Quy tắc so sánh tốc độ tăng của đa thức và phân thức

Với đa thức:

\[
P(x)=a_nx^n+\cdots+a_1x+a_0,\qquad a_n\ne0,
\]

ta có:

\[
\lim_{x\to+\infty}\frac{P(x)}{x^n}=a_n.
\]

Số hạng bậc cao nhất chi phối hành vi khi \(x\) lớn.

Với phân thức hữu tỉ \(P(x)/Q(x)\), trong đó bậc tử là \(m\), bậc mẫu là \(n\):

- Nếu \(m<n\), giới hạn khi \(x\to\pm\infty\) bằng 0.
- Nếu \(m=n\), giới hạn bằng tỷ số hệ số dẫn đầu.
- Nếu \(m>n\), độ lớn thường tăng không giới hạn; cần xét dấu và chia đa thức để xác định giới hạn có dấu hoặc tiệm cận xiên.

Ví dụ:

\[
\lim_{x\to\infty}\frac{5x^2+1}{2x^2-3}
=\frac52.
\]

Đây là một cách tìm tiệm cận ngang cho phân thức hữu tỉ.

## 20. Một số giới hạn chuẩn thường dùng

Các giới hạn sau xuất hiện thường xuyên trong giải tích:

### Dãy lũy thừa hình học

Với số thực \(r\):

\[
\lim_{n\to\infty}r^n=
\begin{cases}
0,&|r|<1,\\
1,&r=1,\\
\text{không hội tụ},&r=-1,\\
\text{không có giới hạn hữu hạn},&|r|>1.
\end{cases}
\]

Khi \(|r|>1\), nếu \(r>1\) thì dãy tiến đến \(+\infty\); nếu \(r<-1\), dấu luân phiên và độ lớn tăng không giới hạn.

### Giới hạn tạo ra số e

\[
\boxed{\lim_{n\to\infty}\left(1+\frac1n\right)^n=e.}
\]

Giới hạn này là một định nghĩa tương đương của hằng số \(e\), cơ số của logarit tự nhiên.

### Giới hạn logarit và hàm mũ

Với \(a>0\):

\[
\lim_{x\to0}\frac{e^{ax}-1}{x}=a.
\]

Với \(x\to0\) và \(1+x>0\):

\[
\lim_{x\to0}\frac{\ln(1+x)}x=1.
\]

### Giới hạn lượng giác

Khi \(x\) đo bằng radian:

\[
\lim_{x\to0}\frac{\sin x}{x}=1,
\qquad
\lim_{x\to0}\frac{1-\cos x}{x^2}=\frac12.
\]

Không được dùng công thức \(\sin x/x\to1\) nếu góc được đo bằng độ mà không chuyển đổi đơn vị.

## 21. Dạng vô định và cách xử lý

Khi thay trực tiếp vào biểu thức, đôi khi xuất hiện các dạng chưa đủ thông tin để kết luận:

- \(0/0\)
- \(\infty/\infty\)
- \(0\cdot\infty\)
- \(\infty-\infty\)
- \(1^\infty\), \(0^0\), \(\infty^0\)

Đây là các **dạng vô định**. Chúng không phải giá trị giới hạn; mỗi biểu thức cần được biến đổi hoặc phân tích thêm.

Các cách xử lý thường dùng ở mức nhập môn:

1. Phân tích nhân tử và rút gọn với điều kiện mẫu khác 0 trong lân cận thủng.
2. Quy đồng hoặc nhân liên hợp với biểu thức chứa căn.
3. Chia tử và mẫu cho lũy thừa cao nhất khi biến tiến đến vô cùng.
4. Dùng định lý kẹp.
5. Dùng các giới hạn chuẩn đã biết.

### Ví dụ dạng \(0/0\)

\[
\lim_{x\to1}\frac{x^2-1}{x-1}
=\lim_{x\to1}\frac{(x-1)(x+1)}{x-1}
=2.
\]

Phép rút gọn chỉ dùng cho \(x\ne1\), đúng với miền xét của giới hạn.

### Ví dụ nhân liên hợp

\[
\begin{aligned}
\lim_{x\to0}\frac{\sqrt{1+x}-1}{x}
&=\lim_{x\to0}
\frac{(\sqrt{1+x}-1)(\sqrt{1+x}+1)}
{x(\sqrt{1+x}+1)}\\
&=\lim_{x\to0}\frac1{\sqrt{1+x}+1}\\
&=\frac12.
\end{aligned}
\]

## 22. Liên hệ giữa giới hạn và tính liên tục

Hàm \(f\) liên tục tại \(a\) nếu:

1. \(f(a)\) được xác định.
2. \(\lim_{x\to a}f(x)\) tồn tại hữu hạn.
3. Giới hạn bằng giá trị hàm:

\[
\boxed{\lim_{x\to a}f(x)=f(a).}
\]

Như vậy, tính liên tục kết nối hành vi lân cận với giá trị ngay tại điểm. Một hàm có giới hạn tại \(a\) nhưng \(f(a)\) không xác định hoặc khác giới hạn thì không liên tục tại đó.

Ví dụ:

\[
f(x)=
\begin{cases}
\frac{x^2-1}{x-1},&x\ne1,\\
2,&x=1
\end{cases}
\]

là liên tục tại 1 vì giới hạn bằng 2 và \(f(1)=2\). Nếu thay \(f(1)=100\), giới hạn vẫn bằng 2 nhưng hàm không liên tục tại 1.

Giới hạn là khái niệm nền tảng để định nghĩa liên tục; sau đó đạo hàm cũng được xây dựng từ giới hạn của thương sai phân.

## 23. Ứng dụng: hội tụ của phép lặp số

Nhiều thuật toán tạo ra một dãy xấp xỉ:

\[
x_0,x_1,x_2,\ldots
\]

Ta mong muốn:

\[
\lim_{n\to\infty}x_n=x^*,
\]

trong đó \(x^*\) là nghiệm hoặc giá trị cần tìm.

Ví dụ, phương pháp lặp đơn có dạng:

\[
x_{n+1}=g(x_n).
\]

Nếu dãy hội tụ đến \(x^*\) và \(g\) liên tục tại \(x^*\), lấy giới hạn hai vế cho:

\[
x^*=g(x^*).
\]

Đây là điều kiện điểm bất động. Tuy nhiên, việc tồn tại điểm bất động không tự bảo đảm dãy lặp hội tụ; cần thêm điều kiện về hàm \(g\), miền khởi tạo hoặc tốc độ co.

Một điều kiện đủ thường gặp là \(g\) là ánh xạ co trên một miền đóng thích hợp: tồn tại \(0\le q<1\) sao cho:

\[
|g(x)-g(y)|\le q|x-y|.
\]

Khi các giả thiết của định lý điểm bất động Banach được thỏa mãn, phép lặp hội tụ đến điểm bất động duy nhất trong miền đó.

## 24. Kiểm tra giới hạn bằng số và mã Python

Tính giá trị tại các điểm ngày càng gần một điểm có thể giúp hình thành phỏng đoán, nhưng **không thay thế chứng minh giới hạn**. Một số hữu hạn phép thử không thể xác nhận điều kiện “với mọi epsilon, tồn tại delta” hoặc “từ một N trở đi”.

Ví dụ kiểm tra dãy \(a_n=n/(n+1)\):

~~~python
def sequence_value(n):
    return n / (n + 1)

for n in [1, 2, 5, 10, 100, 1000]:
    print(n, sequence_value(n))
~~~

Các giá trị tiến gần 1. Chứng minh chính xác dựa trên:

\[
|a_n-1|=\frac1{n+1}\to0.
\]

Ví dụ khảo sát hàm \(f(x)=(x^2-1)/(x-1)\) gần 1:

~~~python
def f(x):
    return (x * x - 1) / (x - 1)

for x in [0.9, 0.99, 1.01, 1.1]:
    print(x, f(x))
~~~

Kết quả đều gần 2. Về đại số, với \(x\ne1\), hàm bằng \(x+1\), nên giới hạn bằng 2.

## 25. Những lỗi thường gặp

**Nhầm giá trị hàm tại điểm với giới hạn.** Giới hạn chỉ xét các điểm gần \(a\), không nhất thiết xét \(f(a)\).

**Quên điều kiện \(0<|x-a|\).** Định nghĩa giới hạn bỏ qua chính điểm \(a\); giá trị hàm tại đó có thể không tồn tại.

**Chỉ kiểm tra một dãy để kết luận giới hạn hàm.** Tiêu chuẩn dãy yêu cầu mọi dãy hợp lệ đều cho cùng giới hạn. Để chứng minh không tồn tại, hai dãy có ảnh tiến đến hai giới hạn khác nhau là đủ.

**Cho rằng dãy dao động chắc chắn không hội tụ.** Một dãy có thể đổi dấu nhưng vẫn hội tụ, chẳng hạn \((-1)^n/n\to0\).

**Đảo sai chiều bất đẳng thức.** Khi nhân hoặc chia bất đẳng thức với số âm, phải đổi chiều.

**Dùng quy tắc thương khi giới hạn mẫu bằng 0.** Quy tắc thương yêu cầu giới hạn mẫu khác 0. Trường hợp \(0/0\) là dạng vô định và cần xử lý riêng.

**Coi \(0/0\) là bằng 0.** Đây không phải kết quả; các biểu thức có dạng \(0/0\) có thể có giới hạn bằng 0, số khác 0, vô cực hoặc không tồn tại.

**Dùng định lý kẹp mà không có hai cận cùng giới hạn.** Cần chứng minh bất đẳng thức trong một lân cận hoặc từ một chỉ số đủ lớn, và hai cận phải có cùng giới hạn.

**Nhầm giới hạn vô cực với giới hạn hữu hạn.** \(f(x)\to+\infty\) mô tả tăng không giới hạn, không phải hội tụ đến một số thực.

**Quên đơn vị radian trong giới hạn lượng giác chuẩn.** Công thức \(\sin x/x\to1\) dùng \(x\) theo radian.

**Dựa vào vài giá trị số để khẳng định giới hạn.** Tính số là công cụ khám phá và kiểm tra, không thay thế lập luận tổng quát.

## 26. Quy trình giải bài toán giới hạn

1. **Xác định đối tượng:** giới hạn của dãy hay hàm; điểm hữu hạn, một phía hay vô cùng.
2. **Kiểm tra miền xác định:** xác định biểu thức có nghĩa ở lân cận nào và có cần giới hạn một phía không.
3. **Thử quy tắc trực tiếp:** dùng các định lý tổng, hiệu, tích, thương khi điều kiện được thỏa.
4. **Nhận diện dạng vô định:** nếu có \(0/0\), \(\infty/\infty\) hoặc dạng khác, không kết luận ngay.
5. **Chọn công cụ:** phân tích nhân tử, liên hợp, chia lũy thừa cao nhất, định lý kẹp hoặc giới hạn chuẩn.
6. **Với chứng minh epsilon:** biểu diễn sai lệch theo \(\varepsilon\), tìm mốc \(N\) hoặc bán kính \(\delta\) phù hợp.
7. **Kiểm tra hai phía:** nếu xét giới hạn hai phía, tính giới hạn trái và phải khi cần.
8. **Kiểm tra kết quả:** đối chiếu dấu, miền giá trị, đơn vị và hành vi của biểu thức.
9. **Diễn giải:** nêu rõ kết quả là giới hạn hữu hạn, giới hạn vô cực hay giới hạn không tồn tại.

## 27. Tự kiểm tra

1. Phát biểu định nghĩa epsilon–N cho dãy \(a_n\to L\).
2. Chứng minh \(\lim_{n\to\infty}1/n=0\).
3. Dãy \((-1)^n\) có hội tụ không? Vì sao?
4. Phát biểu định nghĩa epsilon–delta cho \(\lim_{x\to a}f(x)=L\).
5. Tìm \(\lim_{x\to2}(5x-1)\).
6. Vì sao thay đổi \(f(a)\) không nhất thiết làm thay đổi giới hạn tại \(a\)?
7. Khi nào giới hạn hai phía tồn tại theo các giới hạn một phía?
8. Phát biểu tiêu chuẩn dãy cho giới hạn hàm.
9. Tính \(\lim_{x\to1}(x^2-1)/(x-1)\).
10. Tính \(\lim_{n\to\infty}(3n^2+n)/(n^2-4)\).
11. Phát biểu định lý kẹp.
12. Tính \(\lim_{x\to0}x\sin(1/x)\).
13. Phân biệt giới hạn \(f(x)\to L\) và \(f(x)\to+\infty\).
14. Nếu \(g\) liên tục tại \(b\) và \(g(x)\to b\) khi \(x\to a\), giới hạn của \(f(g(x))\) bằng gì khi \(f\) liên tục tại \(b\)?
15. Nêu điều kiện cần để dùng quy tắc giới hạn thương.

**Gợi ý trả lời:**

1. Với mọi \(\varepsilon>0\), tồn tại \(N\) sao cho \(n\ge N\Rightarrow |a_n-L|<\varepsilon\).
2. Chọn \(N>1/\varepsilon\); khi \(n\ge N\), \(1/n<\varepsilon\).
3. Không. Dãy luân phiên giữa -1 và 1, không tiến đến một giá trị duy nhất.
4. Với mọi \(\varepsilon>0\), tồn tại \(\delta>0\) sao cho \(0<|x-a|<\delta\Rightarrow |f(x)-L|<\varepsilon\).
5. \(5(2)-1=9\).
6. Giới hạn chỉ phụ thuộc hành vi của hàm trong lân cận thủng quanh điểm.
7. Khi cả hai giới hạn một phía tồn tại và bằng nhau.
8. Mọi dãy \(x_n\ne a\) trong miền xác định với \(x_n\to a\) phải thỏa \(f(x_n)\to L\).
9. Rút gọn thành \(x+1\) với \(x\ne1\), kết quả bằng 2.
10. Chia tử và mẫu cho \(n^2\), kết quả bằng 3.
11. Nếu \(f\le g\le h\) và hai hàm ngoài cùng có cùng giới hạn \(L\), thì hàm ở giữa cũng có giới hạn \(L\).
12. Vì \(-|x|\le x\sin(1/x)\le|x|\), kết quả bằng 0.
13. Giới hạn hữu hạn yêu cầu giá trị tiến gần một số thực; giới hạn \(+\infty\) nghĩa là vượt mọi ngưỡng dương từ một điểm đủ gần hoặc đủ lớn trở đi.
14. \(f(b)\).
15. Giới hạn mẫu phải khác 0 và mẫu số phải khác 0 trong lân cận đang xét đủ gần điểm giới hạn.

## Kết luận

Giới hạn của dãy được mô tả chính xác bằng định nghĩa epsilon–N; giới hạn của hàm được mô tả bằng epsilon–delta. Hai khái niệm liên hệ qua tiêu chuẩn dãy. Các giới hạn một phía quyết định sự tồn tại của giới hạn hai phía; các quy tắc đại số và định lý kẹp giúp tính nhiều giới hạn mà không cần quay lại định nghĩa mỗi lần. Giới hạn vô cực mô tả sự tăng không giới hạn, còn giới hạn khi biến tiến tới vô cùng mô tả hành vi ở xa. Tính liên tục được xác định bằng việc giới hạn tại điểm bằng giá trị hàm tại điểm. Khi chứng minh hoặc tính toán, cần kiểm tra miền xác định, điều kiện của từng định lý và phân biệt kết quả hữu hạn, vô cực với trường hợp không tồn tại. Đây là nền tảng cho các khái niệm tiếp theo của giải tích và cho phân tích sự hội tụ trong thuật toán.
