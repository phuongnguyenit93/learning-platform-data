# Khai triển Taylor và phần dư xấp xỉ

Một hàm số phức tạp có thể được xấp xỉ gần một điểm bằng một đa thức đơn giản. Ý tưởng này rất hữu ích vì đa thức dễ tính giá trị, đạo hàm và tích phân hơn nhiều hàm ban đầu. **Khai triển Taylor** xây dựng đa thức xấp xỉ bằng các đạo hàm của hàm tại một điểm; **phần dư Taylor** mô tả và giới hạn sai số giữa hàm thật với đa thức đó.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Taylor là công cụ nền tảng trong tính toán số, phân tích sai số, mô hình hóa hàm phi tuyến và thiết kế thuật toán xấp xỉ.

## 1. Ý tưởng xấp xỉ một hàm bằng đa thức

Cho hàm \(f(x)\) và một điểm \(a\) thuộc miền xác định. Ta muốn tìm đa thức \(P_n(x)\) bậc không quá \(n\), sao cho \(P_n(x)\) gần \(f(x)\) khi \(x\) ở gần \(a\).

Một đa thức có dạng:

\[
P_n(x)=c_0+c_1(x-a)+\cdots+c_n(x-a)^n.
\]

Ta chọn các hệ số để đa thức khớp với hàm tại \(a\), đồng thời khớp các đạo hàm đến bậc \(n\):

\[
P_n^{(k)}(a)=f^{(k)}(a),
\qquad k=0,1,\ldots,n.
\]

Điều kiện này xác định duy nhất đa thức Taylor bậc \(n\):

\[
\boxed{
T_n(x)
=\sum_{k=0}^{n}
\frac{f^{(k)}(a)}{k!}(x-a)^k.
}
\]

Trong đó:

- \(a\) là điểm khai triển.
- \(n\) là bậc của đa thức Taylor.
- \(f^{(k)}(a)\) là đạo hàm cấp \(k\) của \(f\) tại \(a\).
- \(0!=1\) và \(f^{(0)}(a)=f(a)\).

Đa thức \(T_n\) là mô hình địa phương của \(f\) quanh \(a\). Bậc \(n\) càng cao thường cho xấp xỉ tốt hơn khi các điều kiện trơn phù hợp được thỏa mãn, nhưng không nên mặc định sai số luôn giảm ở mọi điểm hoặc với mọi hàm.

## 2. Công thức Taylor và đa thức Maclaurin

Viết các số hạng đầu:

\[
\begin{aligned}
T_0(x)&=f(a),\\
T_1(x)&=f(a)+f'(a)(x-a),\\
T_2(x)&=f(a)+f'(a)(x-a)
+\frac{f''(a)}{2!}(x-a)^2,\\
T_3(x)&=f(a)+f'(a)(x-a)
+\frac{f''(a)}{2!}(x-a)^2
+\frac{f'''(a)}{3!}(x-a)^3.
\end{aligned}
\]

Khi chọn \(a=0\), ta được **khai triển Maclaurin**, là trường hợp đặc biệt của Taylor:

\[
\boxed{
T_n(x)=\sum_{k=0}^{n}
\frac{f^{(k)}(0)}{k!}x^k.
}
\]

### Ví dụ: khai triển \(e^x\) quanh \(a=0\)

Với \(f(x)=e^x\), mọi đạo hàm đều bằng \(e^x\), nên:

\[
f^{(k)}(0)=1.
\]

Đa thức Maclaurin bậc 3:

\[
\boxed{
T_3(x)=1+x+\frac{x^2}{2}
+\frac{x^3}{6}.
}
\]

Gần \(x=0\), ta có thể dùng:

\[
e^x\approx1+x+\frac{x^2}{2}+\frac{x^3}{6}.
\]

## 3. Vì sao các đạo hàm xác định hệ số?

Xét đa thức tổng quát:

\[
P_n(x)=c_0+c_1(x-a)+\cdots+c_n(x-a)^n.
\]

Thay \(x=a\):

\[
P_n(a)=c_0.
\]

Đạo hàm lần thứ nhất:

\[
P_n'(x)=c_1+2c_2(x-a)+\cdots
+nc_n(x-a)^{n-1},
\]

nên:

\[
P_n'(a)=c_1.
\]

Đạo hàm lần thứ hai cho:

\[
P_n''(a)=2!c_2.
\]

Tiếp tục như vậy:

\[
P_n^{(k)}(a)=k!c_k.
\]

Để \(P_n^{(k)}(a)=f^{(k)}(a)\), ta phải chọn:

\[
c_k=\frac{f^{(k)}(a)}{k!}.
\]

Đó chính là hệ số trong công thức Taylor.

## 4. Định lý Taylor và phần dư

Đa thức Taylor là một xấp xỉ. Để biết xấp xỉ chính xác đến đâu, ta viết:

\[
\boxed{f(x)=T_n(x)+R_n(x),}
\]

trong đó \(R_n(x)\) là **phần dư Taylor** (Taylor remainder), tức sai số có dấu:

\[
R_n(x)=f(x)-T_n(x).
\]

Một dạng phát biểu tiêu chuẩn của định lý Taylor là:

Nếu \(f\) có các đạo hàm đến cấp \(n+1\) liên tục trên đoạn nối \(a\) và \(x\), thì tồn tại một điểm \(\xi\) nằm giữa \(a\) và \(x\) sao cho:

\[
\boxed{
R_n(x)=
\frac{f^{(n+1)}(\xi)}{(n+1)!}(x-a)^{n+1}.
}
\]

Đây là **dạng Lagrange của phần dư**.

Điểm \(\xi\) phụ thuộc vào \(f,a,x,n\), và thường không biết chính xác. Tuy vậy, ta có thể giới hạn giá trị đạo hàm trên cả đoạn để suy ra cận sai số.

### Cận sai số Lagrange

Nếu trên đoạn nối \(a\) và \(x\):

\[
|f^{(n+1)}(t)|\leq M,
\]

thì:

\[
\boxed{
|R_n(x)|
\leq\frac{M|x-a|^{n+1}}{(n+1)!}.
}
\]

Cận này cho biết độ sai khác tối đa được bảo đảm giữa hàm và đa thức tại điểm đang xét.

## 5. Các dạng phần dư khác

Ngoài dạng Lagrange, phần dư Taylor còn có các biểu diễn hữu ích khác.

### Dạng Cauchy

Với các điều kiện khả vi phù hợp, tồn tại \(\xi\) giữa \(a\) và \(x\) sao cho:

\[
\boxed{
R_n(x)=
\frac{f^{(n+1)}(\xi)}{n!}
(x-\xi)^n(x-a).
}
\]

Dạng Cauchy thay đổi cách phân bố các thừa số khoảng cách so với dạng Lagrange. Cả hai đều biểu diễn cùng phần dư, nhưng điểm trung gian \(\xi\) có thể khác nhau.

### Dạng tích phân

Nếu \(f^{(n+1)}\) liên tục trên đoạn đang xét, phần dư có thể viết:

\[
\boxed{
R_n(x)=\frac1{n!}
\int_a^x f^{(n+1)}(t)(x-t)^n\,dt.
}
\]

Dạng tích phân cho thấy phần dư tích lũy ảnh hưởng của đạo hàm cấp \(n+1\) trên toàn đoạn từ \(a\) đến \(x\). Nó cũng là cơ sở để suy ra cận Lagrange.

Thật vậy, nếu \(|f^{(n+1)}(t)|\leq M\), thì:

\[
\begin{aligned}
|R_n(x)|
&\leq\frac{M}{n!}
\left|\int_a^x(x-t)^n\,dt\right|\\
&=\frac{M|x-a|^{n+1}}{(n+1)!}.
\end{aligned}
\]

### Dạng Peano

Trong khai triển tiệm cận quanh \(a\), nếu \(f\) đủ khả vi đến cấp \(n\) trong lân cận của \(a\), ta có thể viết:

\[
\boxed{
f(x)=T_n(x)+o((x-a)^n),
\qquad x\to a.
}
\]

Ký hiệu \(o((x-a)^n)\) nghĩa là phần dư chia cho \((x-a)^n\) tiến về 0 khi \(x\to a\). Dạng Peano mô tả bậc nhỏ hơn của sai số khi tiến sát điểm khai triển, nhưng không trực tiếp cho một cận số cụ thể như dạng Lagrange.

## 6. Ví dụ: xấp xỉ \(\ln(1+x)\)

Xét:

\[
f(x)=\ln(1+x),\qquad a=0.
\]

Các đạo hàm:

\[
\begin{aligned}
f(x)&=\ln(1+x),\\
f'(x)&=\frac1{1+x},\\
f''(x)&=-\frac1{(1+x)^2},\\
f'''(x)&=\frac2{(1+x)^3},\\
f^{(4)}(x)&=-\frac6{(1+x)^4}.
\end{aligned}
\]

Tại \(x=0\):

\[
f(0)=0,\quad f'(0)=1,\quad
f''(0)=-1,\quad f'''(0)=2.
\]

Vì vậy đa thức Taylor bậc 3 là:

\[
\boxed{
T_3(x)=x-\frac{x^2}{2}+\frac{x^3}{3}.
}
\]

Tại \(x=0,1\):

\[
\begin{aligned}
T_3(0,1)
&=0,1-\frac{0,1^2}{2}
+\frac{0,1^3}{3}\\
&=0,095333\ldots
\end{aligned}
\]

Giá trị thật:

\[
\ln(1,1)\approx0,0953102.
\]

Sai số thực xấp xỉ:

\[
|R_3(0,1)|\approx0,0000231.
\]

### Giới hạn sai số

Trên đoạn \([0,0,1]\):

\[
|f^{(4)}(t)|
=\frac6{(1+t)^4}\leq6.
\]

Do đó \(M=6\). Cận Lagrange:

\[
\begin{aligned}
|R_3(0,1)|
&\leq\frac{6(0,1)^4}{4!}\\
&=\frac{6\cdot0,0001}{24}\\
&=0,000025.
\end{aligned}
\]

Sai số thực nhỏ hơn cận \(0,000025\), như định lý bảo đảm.

## 7. Các khai triển Maclaurin thường dùng

Một số hàm có chuỗi Taylor quen thuộc quanh 0:

### Hàm mũ

\[
\boxed{
e^x=\sum_{k=0}^{\infty}\frac{x^k}{k!}
=1+x+\frac{x^2}{2!}+\frac{x^3}{3!}+\cdots
}
\]

Chuỗi hội tụ với mọi \(x\in\mathbb R\).

### Sin

\[
\boxed{
\sin x=\sum_{k=0}^{\infty}
(-1)^k\frac{x^{2k+1}}{(2k+1)!}
=x-\frac{x^3}{3!}+\frac{x^5}{5!}-\cdots
}
\]

Chuỗi hội tụ với mọi \(x\in\mathbb R\).

### Cosin

\[
\boxed{
\cos x=\sum_{k=0}^{\infty}
(-1)^k\frac{x^{2k}}{(2k)!}
=1-\frac{x^2}{2!}+\frac{x^4}{4!}-\cdots
}
\]

Chuỗi hội tụ với mọi \(x\in\mathbb R\).

### Logarit

\[
\boxed{
\ln(1+x)=
\sum_{k=1}^{\infty}
(-1)^{k+1}\frac{x^k}{k}
=x-\frac{x^2}{2}+\frac{x^3}{3}-\cdots
}
\]

Chuỗi này hội tụ khi \(-1<x\leq1\); tại \(x=1\) chuỗi hội tụ có điều kiện về \(\ln2\), còn tại \(x=-1\) chuỗi phân kỳ.

### Hàm hình học

\[
\boxed{
\frac1{1-x}=\sum_{k=0}^{\infty}x^k
=1+x+x^2+x^3+\cdots
}
\]

Chuỗi hội tụ khi \(|x|<1\).

Các miền hội tụ là một phần quan trọng của công thức. Việc viết chuỗi vô hạn không tự động bảo đảm chuỗi bằng hàm tại mọi điểm.

## 8. Ví dụ: xấp xỉ hàm mũ bằng Taylor

Với \(f(x)=e^x\), đa thức Maclaurin bậc 2:

\[
T_2(x)=1+x+\frac{x^2}{2}.
\]

Tại \(x=0,1\):

\[
T_2(0,1)=1+0,1+\frac{0,01}{2}=1,105.
\]

Giá trị thật:

\[
e^{0,1}\approx1,105170185.
\]

Sai số thực:

\[
|R_2(0,1)|\approx0,000170185.
\]

Đạo hàm cấp 3 của \(e^x\) vẫn là \(e^x\). Trên đoạn \([0,0,1]\):

\[
|f'''(t)|=e^t\leq e^{0,1}.
\]

Chọn \(M=e^{0,1}\), ta có:

\[
\begin{aligned}
|R_2(0,1)|
&\leq\frac{e^{0,1}(0,1)^3}{3!}\\
&\approx0,0001842.
\end{aligned}
\]

Cận trên lớn hơn sai số thực và xác nhận xấp xỉ nằm trong giới hạn đã tính.

## 9. Bậc của phần dư và ý nghĩa tiệm cận

Khi \(x\) gần \(a\), thừa số \((x-a)^{n+1}\) trong cận Lagrange thường khiến sai số giảm nhanh theo khoảng cách đến điểm khai triển:

\[
|R_n(x)|\leq
\frac{M}{(n+1)!}|x-a|^{n+1}.
\]

Nếu \(M\) được chặn trên một lân cận cố định, ta thường viết:

\[
R_n(x)=O((x-a)^{n+1})
\]

khi \(x\to a\). Ký hiệu \(O((x-a)^{n+1})\) nói rằng độ lớn phần dư không vượt quá một hằng số nhân với \(|x-a|^{n+1}\) đủ gần \(a\).

Ký hiệu:

- \(O((x-a)^k)\): sai số có độ lớn không quá cấp \(|x-a|^k\).
- \(o((x-a)^k)\): sai số nhỏ hơn cấp đó theo nghĩa tỷ số tiến về 0.

Không nên nhầm hai ký hiệu: \(o((x-a)^k)\) là điều kiện mạnh hơn \(O((x-a)^k)\).

### Bậc xấp xỉ không đồng nghĩa với sai số luôn giảm theo bậc

Tăng \(n\) thêm một bậc làm đa thức khớp thêm một đạo hàm tại \(a\), nhưng cận sai số còn phụ thuộc đạo hàm cấp cao hơn. Nếu đạo hàm lớn hoặc điểm \(x\) nằm xa \(a\), đa thức bậc cao hơn không nhất thiết cải thiện xấp xỉ tại điểm đó.

## 10. Chọn điểm khai triển

Điểm \(a\) ảnh hưởng trực tiếp đến chất lượng xấp xỉ.

### Khai triển quanh 0

Maclaurin tiện lợi khi cần xấp xỉ gần 0, hoặc khi các đạo hàm tại 0 đơn giản.

### Khai triển quanh điểm gần giá trị cần tính

Nếu cần tính \(f(x)\) tại một giá trị gần \(a\), khai triển quanh \(a\) có thể cho sai số nhỏ hơn với cùng bậc đa thức, vì \(|x-a|\) nhỏ.

Ví dụ, để xấp xỉ \(\ln(2,05)\), có thể viết:

\[
\ln(2,05)=\ln2+\ln(1+0,025)
\]

và khai triển \(\ln(1+u)\) quanh \(u=0\), thay vì khai triển trực tiếp \(\ln x\) quanh 0.

### Chọn điểm nằm trong miền trơn

Điểm khai triển nên nằm trong vùng hàm có đủ đạo hàm cần thiết. Nếu hàm có điểm kỳ dị hoặc đạo hàm tăng rất nhanh gần biên miền xác định, cận phần dư có thể không hữu ích.

## 11. Dùng phần dư để chọn bậc đa thức

Giả sử muốn xấp xỉ \(f(x)\) với sai số không vượt quá \(\varepsilon>0\). Nếu tìm được \(M\) sao cho:

\[
|f^{(n+1)}(t)|\leq M
\]

trên đoạn nối \(a\) và \(x\), chỉ cần chọn \(n\) thỏa:

\[
\boxed{
\frac{M|x-a|^{n+1}}{(n+1)!}
\leq\varepsilon.
}
\]

Đây là điều kiện đủ. Nó có thể bảo thủ vì \(M\) là cận trên và có thể lớn hơn nhiều giá trị đạo hàm thực tế.

### Ví dụ chọn bậc

Xét \(e^x\) tại \(x=0,1\), khai triển quanh \(a=0\), muốn sai số nhỏ hơn \(10^{-4}\). Với đa thức bậc \(n\), trên đoạn \([0,0,1]\):

\[
|f^{(n+1)}(t)|=e^t\leq e^{0,1}.
\]

Ta cần:

\[
\frac{e^{0,1}(0,1)^{n+1}}{(n+1)!}
\leq10^{-4}.
\]

Thử \(n=2\):

\[
\frac{e^{0,1}(0,1)^3}{3!}
\approx1,84\cdot10^{-4},
\]

chưa đủ.

Với \(n=3\):

\[
\frac{e^{0,1}(0,1)^4}{4!}
\approx4,61\cdot10^{-6},
\]

đã nhỏ hơn \(10^{-4}\). Vì vậy đa thức bậc 3 đáp ứng cận sai số yêu cầu.

## 12. Taylor và xấp xỉ hàm sin

Với:

\[
\sin x=x-\frac{x^3}{3!}+\frac{x^5}{5!}-\cdots,
\]

ta có thể xấp xỉ tại \(x=0,2\) bằng đa thức:

\[
T_4(x)=x-\frac{x^3}{6},
\]

vì hệ số của \(x^4\) bằng 0.

Khi dùng định lý Taylor bậc 4, phần dư Lagrange có dạng:

\[
R_4(x)=\frac{f^{(5)}(\xi)}{5!}x^5.
\]

Với \(f(x)=\sin x\), đạo hàm cấp 5 là \(\cos x\), có trị tuyệt đối không vượt quá 1. Do đó:

\[
|R_4(0,2)|
\leq\frac{(0,2)^5}{120}
\approx2,67\cdot10^{-6}.
\]

Giá trị xấp xỉ:

\[
\sin(0,2)\approx0,2-\frac{0,2^3}{6}
=0,1986667.
\]

Cận sai số nhỏ vì điểm cần tính gần tâm khai triển và các đạo hàm của sin bị chặn bởi 1.

## 13. Khi nào chuỗi Taylor bằng chính hàm số?

Từ định lý Taylor:

\[
f(x)=T_n(x)+R_n(x).
\]

Nếu với một điểm \(x\) cố định:

\[
\lim_{n\to\infty}R_n(x)=0,
\]

thì:

\[
\boxed{
f(x)=\sum_{k=0}^{\infty}
\frac{f^{(k)}(a)}{k!}(x-a)^k.
}
\]

Điều kiện phần dư tiến về 0 là điều cần kiểm tra để kết luận chuỗi Taylor thực sự biểu diễn hàm tại điểm đó.

Một hàm có đạo hàm mọi cấp chưa chắc bằng chuỗi Taylor của nó trên một lân cận. Ví dụ:

\[
f(x)=
\begin{cases}
e^{-1/x^2},&x\neq0,\\
0,&x=0.
\end{cases}
\]

Hàm này có mọi đạo hàm tại 0 bằng 0, nên chuỗi Taylor tại 0 là chuỗi 0. Tuy nhiên \(f(x)>0\) khi \(x\neq0\). Vì vậy chuỗi Taylor không bằng hàm tại các điểm khác 0, dù hàm có đạo hàm mọi cấp.

Một hàm bằng chuỗi Taylor của nó trong một lân cận được gọi là hàm giải tích (analytic) tại điểm đó. Tính khả vi vô hạn và tính giải tích là hai điều kiện khác nhau.

## 14. Ứng dụng trong tính toán và khoa học máy tính

### Tính hàm số trên máy tính

Máy tính có thể dùng đa thức để xấp xỉ các hàm như \(e^x\), \(\sin x\), \(\cos x\) hoặc \(\ln x\). Thuật toán thường kết hợp:

- Giảm miền giá trị đầu vào để đưa về vùng khai triển thuận lợi.
- Tính đa thức bằng sơ đồ Horner để giảm số phép nhân.
- Ước lượng phần dư để kiểm soát sai số.

### Phương pháp Newton

Khai triển Taylor bậc nhất:

\[
f(x+h)\approx f(x)+f'(x)h
\]

là cơ sở cho phương pháp Newton giải \(f(x)=0\). Đặt xấp xỉ tuyến tính bằng 0:

\[
f(x)+f'(x)h=0,
\]

ta được:

\[
\boxed{x_{\text{mới}}=x-\frac{f(x)}{f'(x)}.}
\]

Đây là phép cập nhật dùng tiếp tuyến của hàm để ước lượng vị trí nghiệm. Phương pháp cần \(f'(x)\neq0\) tại bước đang xét và hội tụ phụ thuộc điểm khởi đầu cùng tính chất của hàm.

### Sai số trong mô phỏng

Trong mô phỏng vật lý hoặc hệ thống, thay hàm phi tuyến bằng đa thức có thể giảm chi phí tính toán. Phần dư Taylor cung cấp một cách định lượng sai số mô hình hóa do phép xấp xỉ.

### Xấp xỉ trong học máy

Các mô hình tuyến tính hóa hàm mất mát hoặc hàm mục tiêu quanh tham số hiện tại có thể dùng khai triển Taylor bậc nhất hoặc bậc hai. Gradient và ma trận Hessian xuất hiện từ các hệ số đạo hàm trong khai triển.

## 15. Sơ đồ quy trình xấp xỉ Taylor

~~~text
Chọn hàm f và điểm cần xấp xỉ x
                |
                v
       Chọn tâm khai triển a
                |
                v
   Tính các đạo hàm tại điểm a
                |
                v
   Lập đa thức Taylor bậc n
                |
                v
  Tìm cận đạo hàm cấp n+1 trên đoạn
                |
                v
    Ước lượng cận phần dư Lagrange
                |
         +------+------+
         |             |
         v             v
   Sai số đạt yêu   Sai số chưa đạt
   cầu đã chọn      yêu cầu đã chọn
         |             |
         v             v
     Chấp nhận     Tăng bậc n hoặc
     xấp xỉ        chọn tâm a khác
~~~

## 16. Những lỗi thường gặp

- **Quên giai thừa:** hệ số đúng là \(f^{(k)}(a)/k!\).
- **Nhầm Taylor với Maclaurin:** Maclaurin chỉ là Taylor tại \(a=0\).
- **Dùng đạo hàm sai cấp:** phần dư của đa thức bậc \(n\) phụ thuộc đạo hàm cấp \(n+1\).
- **Nhầm đa thức với hàm:** \(T_n(x)\) chỉ là xấp xỉ; cần xét phần dư để biết mức chính xác.
- **Không kiểm tra điều kiện của định lý:** dạng Lagrange cần đạo hàm cấp \(n+1\) tồn tại và đủ điều kiện trên đoạn nối hai điểm.
- **Lấy cận đạo hàm chỉ tại tâm:** phải tìm cận trên trên toàn đoạn giữa \(a\) và \(x\).
- **Quên trị tuyệt đối:** cận sai số dùng \(|R_n(x)|\) và \(|x-a|\).
- **Cho rằng bậc cao hơn luôn tốt hơn:** đạo hàm cấp cao có thể lớn; miền xấp xỉ và hội tụ cần được xem xét.
- **Cho rằng mọi hàm trơn đều bằng chuỗi Taylor:** khả vi vô hạn chưa đủ để bảo đảm tính giải tích.
- **Bỏ qua miền hội tụ của chuỗi vô hạn:** mỗi khai triển có miền hội tụ riêng.
- **Dùng cận bảo thủ như sai số thực:** cận chỉ bảo đảm sai số không vượt quá một mức; sai số thực có thể nhỏ hơn.

## 17. Bài tập tự kiểm tra

**Bài 1.** Viết đa thức Taylor bậc 2 của \(f(x)=x^3+2x\) quanh \(a=1\).

**Bài 2.** Viết đa thức Maclaurin bậc 3 của \(e^x\).

**Bài 3.** Tính đa thức Taylor bậc 2 của \(f(x)=\ln x\) quanh \(a=1\).

**Bài 4.** Phát biểu dạng Lagrange của phần dư Taylor bậc \(n\).

**Bài 5.** Nếu \(|f^{(3)}(t)|\leq4\) trên đoạn từ \(a=0\) đến \(x=0,2\), hãy tìm cận sai số khi dùng đa thức Taylor bậc 2.

**Bài 6.** Dùng Maclaurin bậc 3 để xấp xỉ \(\ln(1,1)\).

**Bài 7.** Vì sao phải kiểm tra phần dư khi muốn kết luận chuỗi Taylor vô hạn bằng hàm ban đầu?

**Bài 8.** Với \(f(x)=\sin x\), hãy viết đa thức Maclaurin bậc 5.

**Bài 9.** Nếu \(f\) có mọi đạo hàm tại \(a\), điều đó có đủ để kết luận \(f\) bằng chuỗi Taylor trong một lân cận không?

**Bài 10.** Nêu mối liên hệ giữa khai triển Taylor bậc nhất và bước cập nhật của phương pháp Newton.

### Đáp án gợi ý

1. \(f(1)=3\), \(f'(x)=3x^2+2\), \(f'(1)=5\), \(f''(x)=6x\), \(f''(1)=6\). Do đó \(T_2(x)=3+5(x-1)+3(x-1)^2\).
2. \(T_3(x)=1+x+x^2/2+x^3/6\).
3. \(f(1)=0\), \(f'(1)=1\), \(f''(1)=-1\), nên \(T_2(x)=(x-1)-(x-1)^2/2\).
4. Tồn tại \(\xi\) giữa \(a\) và \(x\) sao cho \(R_n(x)=f^{(n+1)}(\xi)(x-a)^{n+1}/(n+1)!\).
5. \(|R_2(0,2)|\leq4(0,2)^3/3!=0,005333\ldots\).
6. \(T_3(0,1)=0,1-0,01/2+0,001/3=0,095333\ldots\).
7. Vì \(f(x)=T_n(x)+R_n(x)\); chỉ khi \(R_n(x)\to0\) mới có thể kết luận giới hạn các đa thức bằng \(f(x)\).
8. \(T_5(x)=x-x^3/6+x^5/120\).
9. Không. Hàm khả vi vô hạn có thể không giải tích; cần kiểm tra phần dư tiến về 0.
10. Taylor bậc nhất \(f(x+h)\approx f(x)+f'(x)h\). Đặt vế phải bằng 0 để ước lượng nghiệm cho \(h=-f(x)/f'(x)\), dẫn đến \(x_{\text{mới}}=x-f(x)/f'(x)\).

## Kết luận

Đa thức Taylor bậc \(n\) tại \(a\) được tạo từ các đạo hàm của hàm đến cấp \(n\), với hệ số \(f^{(k)}(a)/k!\). Phần dư \(R_n=f-T_n\) mô tả sai số của xấp xỉ; dạng Lagrange cho cận \(|R_n(x)|\leq M|x-a|^{n+1}/(n+1)!\) khi đạo hàm cấp \(n+1\) được chặn trên đoạn đang xét. Các dạng Cauchy, tích phân và Peano cung cấp những cách biểu diễn phần dư theo mục đích khác nhau. Muốn dùng chuỗi Taylor vô hạn để biểu diễn chính hàm số, phải chứng minh phần dư tiến về 0. Những công cụ này giúp xây dựng xấp xỉ có kiểm soát trong tính toán số, mô phỏng, phương pháp Newton và học máy.
