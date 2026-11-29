# Trích hệ số từ các khai triển quen thuộc

## 1. Mục tiêu của việc trích hệ số

Giả sử một dãy được mã hóa bằng hàm sinh thông thường:

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

Sau khi tìm được biểu thức cho \(A(x)\), ta vẫn cần khôi phục số hạng:

\[
a_n=[x^n]A(x).
\]

Ký hiệu \([x^n]\) nghĩa là lấy hệ số của \(x^n\), không phải thay \(x=n\).

Trích hệ số hiệu quả thường không cần khai triển toàn bộ biểu thức. Ta đưa hàm sinh về những dạng đã biết, như cấp số nhân, nhị thức, lũy thừa của \(1/(1-x)\), rồi dùng phép dịch chỉ số, thay biến hoặc phân tích phân thức.

Trong chương **Hàm sinh**, kỹ năng này hoàn thiện quá trình chuyển một bài toán đếm hoặc truy hồi thành đại số rồi quay lại số lượng cần tìm. Nó cũng rèn cách kiểm soát chỉ số, điều kiện biên và sự tương ứng giữa biểu thức với dãy số trong nền tảng toán học cho khoa học máy tính.

## 2. Quy ước hệ số và hai quy tắc cơ bản

Ta xét chuỗi lũy thừa theo các số mũ nguyên không âm quanh \(x=0\). Với chuỗi như vậy, quy ước:

\[
[x^k]A(x)=0\qquad(k<0).
\]

### 2.1. Tính tuyến tính

\[
\boxed{[x^n](\alpha A(x)+\beta B(x))
=\alpha[x^n]A(x)+\beta[x^n]B(x).}
\]

Nhờ đó, có thể trích hệ số từng số hạng của một tổng.

### 2.2. Nhân với lũy thừa của \(x\)

Với \(s\ge0\):

\[
\boxed{[x^n]x^sA(x)=[x^{n-s}]A(x).}
\]

Nếu \(n<s\), kết quả bằng 0. Thừa số \(x^s\) dịch vị trí hệ số lên \(s\) bậc.

Ví dụ:

\[
[x^7]\frac{x^3}{1-x}=[x^4]\frac1{1-x}=1,
\]

nhưng:

\[
[x^2]\frac{x^3}{1-x}=0.
\]

Việc bỏ quên phép dịch là một trong những nguyên nhân phổ biến khiến công thức số hạng sai chỉ số.

## 3. Khai triển cấp số nhân

Đẳng thức hình thức cơ bản là:

\[
\frac1{1-x}=\sum_{n\ge0}x^n.
\]

Thay \(x\) bằng \(rx\):

\[
\boxed{\frac1{1-rx}=\sum_{n\ge0}r^nx^n.}
\]

Do đó:

\[
\boxed{[x^n]\frac1{1-rx}=r^n.}
\]

Ví dụ:

\[
[x^5]\frac1{1-3x}=3^5=243.
\]

Nếu mẫu có dấu cộng, viết lại đúng dạng:

\[
\frac1{1+2x}=\frac1{1-(-2)x},
\]

nên:

\[
[x^n]\frac1{1+2x}=(-2)^n.
\]

Dấu luân phiên xuất phát từ \(r=-2\), không phải một điều chỉnh thêm sau khi tính.

## 4. Định lý nhị thức cho lũy thừa không âm

Với số nguyên \(m\ge0\):

\[
(1+rx)^m=\sum_{k=0}^{m}\binom mk r^kx^k.
\]

Vì vậy:

\[
\boxed{
[x^n](1+rx)^m=
\begin{cases}
\binom mn r^n,&0\le n\le m,\\
0,&n>m.
\end{cases}}
\]

Ví dụ:

\[
[x^3](1-2x)^7=\binom73(-2)^3=-280.
\]

Đây là một đa thức bậc không quá \(m\). Không được dùng cùng công thức với hệ số \(\binom mn\) khi mẫu là \((1-rx)^m\); dạng nghịch đảo có khai triển vô hạn khác.

## 5. Khai triển nhị thức âm

Với số nguyên \(m\ge1\):

\[
\boxed{
\frac1{(1-x)^m}
=\sum_{n\ge0}\binom{n+m-1}{m-1}x^n.
}
\]

Thay \(x\) bằng \(rx\):

\[
\boxed{
[x^n]\frac1{(1-rx)^m}
=\binom{n+m-1}{m-1}r^n.
}
\]

### Vì sao xuất hiện hệ số tổ hợp này?

Ta có:

\[
\frac1{(1-x)^m}
=(1+x+x^2+\cdots)^m.
\]

Để tạo \(x^n\), chọn các số mũ \(u_1,\ldots,u_m\ge0\) có tổng \(n\). Mỗi nghiệm đóng góp 1. Theo chia sao và vạch, số nghiệm là \(\binom{n+m-1}{m-1}\).

### Những trường hợp nên nhận diện ngay

| Biểu thức | Hệ số của \(x^n\) |
|---|---|
| \(1/(1-x)\) | \(1\) |
| \(1/(1-x)^2\) | \(n+1\) |
| \(1/(1-x)^3\) | \(\binom{n+2}{2}\) |
| \(1/(1-rx)^2\) | \((n+1)r^n\) |
| \(1/(1-rx)^m\) | \(\binom{n+m-1}{m-1}r^n\) |

Nếu \(m=0\), biểu thức là 1: hệ số hằng bằng 1 và mọi hệ số bậc dương bằng 0. Công thức nhị thức âm ở trên được phát biểu với \(m\ge1\).

## 6. Kết hợp dịch bậc và nhị thức âm

Với \(s\ge0\), \(m\ge1\):

\[
\boxed{
[x^n]\frac{x^s}{(1-rx)^m}
=
\begin{cases}
\binom{n-s+m-1}{m-1}r^{n-s},&n\ge s,\\
0,&n<s.
\end{cases}}
\]

### Ví dụ

Tìm:

\[
[x^{10}]\frac{x^3}{(1-2x)^4}.
\]

Trước hết dịch bậc:

\[
[x^{10}]\frac{x^3}{(1-2x)^4}
=[x^7]\frac1{(1-2x)^4}.
\]

Áp dụng khai triển quen thuộc:

\[
\binom{7+4-1}{4-1}2^7
=\binom{10}{3}\cdot128
=15360.
\]

Số mũ của 2 phải là 7, vì chính hệ số bậc 7 của phần mẫu nghịch đảo đang được lấy.

## 7. Tử số là một đa thức: tách thành các phép dịch

Nếu:

\[
P(x)=p_0+p_1x+\cdots+p_dx^d,
\]

thì:

\[
\boxed{
[x^n]P(x)A(x)
=\sum_{j=0}^{\min(d,n)}p_j[x^{n-j}]A(x).
}
\]

Thay vì nhân và khai triển vô hạn, chỉ cần lấy một số hữu hạn hệ số của \(A(x)\).

### Ví dụ

Tìm công thức cho:

\[
a_n=[x^n]\frac{1+2x}{(1-x)^3}.
\]

Tách tử số:

\[
a_n=[x^n]\frac1{(1-x)^3}
+2[x^{n-1}]\frac1{(1-x)^3}.
\]

Với \(n\ge1\):

\[
a_n=\binom{n+2}{2}+2\binom{n+1}{2}
=\frac{(n+1)(3n+2)}2.
\]

Khi \(n=0\), hệ số bằng 1, cũng đúng với công thức cuối cùng. Vì vậy:

\[
\boxed{a_n=\frac{(n+1)(3n+2)}2\qquad(n\ge0).}
\]

Kiểm tra các hệ số đầu: \(1,5,12,22,\ldots\).

## 8. Thay \(x\) bằng \(x^d\): điều kiện chia hết

Nếu:

\[
A(x)=\sum_{k\ge0}a_kx^k,
\]

thì:

\[
A(x^d)=\sum_{k\ge0}a_kx^{dk}\qquad(d\ge1).
\]

Do đó:

\[
\boxed{
[x^n]A(x^d)=
\begin{cases}
a_{n/d},&d\mid n,\\
0,&d\nmid n.
\end{cases}}
\]

Kết hợp thêm dịch bậc:

\[
[x^n]x^sA(x^d)
=
\begin{cases}
a_{(n-s)/d},&n\ge s\text{ và }d\mid(n-s),\\
0,&\text{ngược lại}.
\end{cases}
\]

### Ví dụ 1: nhị thức hữu hạn

\[
[x^{12}](1+x^2)^8=\binom86=28,
\]

vì cần chọn sáu lần hạng tử \(x^2\). Nhưng:

\[
[x^{11}](1+x^2)^8=0,
\]

vì mọi số mũ trong khai triển đều chẵn.

### Ví dụ 2: mẫu có bước nhảy

Tìm \([x^{11}]x^2/(1-x^3)^2\). Sau khi trừ dịch bậc, còn số mũ \(11-2=9=3\cdot3\). Do đó:

\[
[x^{11}]\frac{x^2}{(1-x^3)^2}
=[t^3]\frac1{(1-t)^2}=4.
\]

Biến \(t\) ở đây chỉ giúp ghi rõ rằng ta đã đổi đơn vị số mũ từ bước 1 sang bước 3.

## 9. Tích hai khai triển: phép chập hữu hạn

Nếu đã biết hệ số của \(A(x)\) và \(B(x)\), thì:

\[
\boxed{[x^n]A(x)B(x)=\sum_{k=0}^{n}a_kb_{n-k}.}
\]

Đôi khi tổng hữu hạn này là cách trích hệ số đơn giản nhất, không cần phân tích phân thức.

### Ví dụ: hai mẫu hình học khác bước

Xét:

\[
A(x)=\frac1{(1-x)(1-x^3)}.
\]

Khai triển:

\[
A(x)=\left(\sum_{u\ge0}x^u\right)
\left(\sum_{v\ge0}x^{3v}\right).
\]

Hệ số \(x^n\) đếm nghiệm \(u+3v=n\). Với mỗi \(v\in\{0,\ldots,\lfloor n/3\rfloor\}\), có đúng một giá trị \(u\). Vì vậy:

\[
\boxed{[x^n]A(x)=\left\lfloor\frac n3\right\rfloor+1.}
\]

Chẳng hạn hệ số của \(x^{10}\) bằng 4.

Việc nhận ra bài toán số mũ thường giúp rút gọn tổng chập thành một công thức đếm trực tiếp.

## 10. Phân tích phân thức để tạo những dạng quen thuộc

Một hàm hữu tỉ có thể được tách thành tổng các phân thức dễ lấy hệ số hơn. Khi mẫu đã được phân tích thành các nhân tử tuyến tính, những hạng tử điển hình là:

\[
\frac{C}{(1-rx)^j}.
\]

Mỗi hạng tử có hệ số đã biết từ nhị thức âm.

### 10.1. Hai nhân tử tuyến tính khác nhau

Ta có:

\[
\frac1{(1-x)(1-2x)}
=-\frac1{1-x}+\frac2{1-2x}.
\]

Do đó:

\[
\boxed{
[x^n]\frac1{(1-x)(1-2x)}
=-1+2\cdot2^n=2^{n+1}-1.
}
\]

Có thể kiểm tra bằng phép chập: \(1+2+\cdots+2^n=2^{n+1}-1\).

### 10.2. Nhân tử lặp lại

Khi mẫu có \((1-x)^2\), phần phân tích cần chứa cả \(1/(1-x)\) lẫn \(1/(1-x)^2\). Ví dụ:

\[
\frac1{(1-x)^2(1-2x)}
=\frac4{1-2x}-\frac2{1-x}-\frac1{(1-x)^2}.
\]

Vì thế:

\[
\begin{aligned}
[x^n]\frac1{(1-x)^2(1-2x)}
&=4\cdot2^n-2-(n+1)\\
&=\boxed{2^{n+2}-n-3}.
\end{aligned}
\]

Các hệ số đầu là \(1,4,11,26,\ldots\).

Nhân tử lặp bậc \(j\) tạo thừa số \(\binom{n+j-1}{j-1}\), là một đa thức theo \(n\). Đây là lý do công thức số hạng từ hàm hữu tỉ thường có dạng “đa thức theo \(n\) nhân với cấp số nhân”.

Nếu phân thức có tử bậc lớn hơn hoặc bằng mẫu, có thể chia đa thức trước. Phần đa thức tạo các hệ số ở hữu hạn bậc đầu; phần phân thức còn lại được xử lý như trên.

## 11. Tử số biểu diễn giới hạn: khai triển rồi lấy hệ số

Đếm nghiệm:

\[
u_1+\cdots+u_m=n,
\qquad0\le u_i\le b-1,
\]

với \(m\ge1\), \(b\ge1\). Hàm sinh là:

\[
(1+x+\cdots+x^{b-1})^m
=\frac{(1-x^b)^m}{(1-x)^m}.
\]

Khai triển tử số hữu hạn:

\[
(1-x^b)^m=\sum_{j=0}^{m}(-1)^j\binom mjx^{bj}.
\]

Dùng phép dịch và nhị thức âm:

\[
\boxed{
[x^n]\frac{(1-x^b)^m}{(1-x)^m}
=
\sum_{j=0}^{\min(m,\lfloor n/b\rfloor)}
(-1)^j\binom mj\binom{n-bj+m-1}{m-1}.
}
\]

Giới hạn \(bj\le n\) bảo đảm không cần lấy hệ số ở bậc âm. Công thức cũng thể hiện nguyên lý bao hàm–loại trừ thông qua các dấu luân phiên.

### Ví dụ

Tính hệ số của \(x^4\) trong \((1+x+x^2)^3\). Ở đây \(m=3,b=3,n=4\):

\[
[x^4](1+x+x^2)^3
=\binom62-3\binom32
=15-9=6.
\]

Đếm trực tiếp cũng được: các bộ số lượng có dạng \((2,2,0)\) hoặc \((2,1,1)\), mỗi dạng có ba cách hoán vị vị trí, tổng bằng 6.

## 12. Khai triển mũ và logarit: chú ý hệ số chuẩn hóa

Ngoài các khai triển hữu tỉ, hai chuỗi quen thuộc là:

\[
e^{rx}=\sum_{n\ge0}\frac{r^n}{n!}x^n,
\]

\[
\log\frac1{1-x}=\sum_{n\ge1}\frac{x^n}{n}.
\]

Do đó:

\[
\boxed{[x^n]e^{rx}=\frac{r^n}{n!}.}
\]

Với logarit:

\[
\boxed{
[x^n]\log\frac1{1-x}=
\begin{cases}
0,&n=0,\\
1/n,&n\ge1.
\end{cases}}
\]

Đối với hàm sinh thông thường, hệ số của \(e^{rx}\) là \(r^n/n!\), không phải \(r^n\). Nếu biểu thức đang được dùng làm hàm sinh mũ của dãy \(a_n\), khi khôi phục \(a_n\) mới nhân hệ số với \(n!\).

Ví dụ:

\[
[x^n]\frac{e^{2x}}{1-x}
=\sum_{k=0}^{n}\frac{2^k}{k!}.
\]

Đây là một tổng hữu hạn chính xác cho hệ số. Không cần biến nó thành một giá trị của hàm số tại \(x=1\).

Các đẳng thức trên có thể hiểu như định nghĩa chuỗi hình thức trên hệ số hữu tỉ hoặc thực. Nếu muốn thay giá trị số vào chuỗi logarit hay sử dụng phép tính giải tích, cần kiểm tra miền hội tụ thích hợp.

## 13. Một chiến lược lựa chọn công cụ

Khi gặp \([x^n]F(x)\), hãy quan sát theo thứ tự:

1. **Có thừa số \(x^s\) không?** Dịch bậc trước.
2. **Có chỉ số chỉ xuất hiện theo bước \(d\) không?** Kiểm tra điều kiện chia hết và dùng thay biến.
3. **Có dạng \((1-rx)^m\) hay nghịch đảo của nó không?** Chọn đúng khai triển hữu hạn hoặc vô hạn.
4. **Tử số có ít hạng tử không?** Dùng tuyến tính và phép dịch.
5. **Tích có ý nghĩa số mũ đơn giản không?** Dùng phép chập hoặc đếm nghiệm.
6. **Mẫu có nhiều nhân tử khác nhau không?** Cân nhắc phân tích phân thức.
7. **Chỉ cần một hệ số nhỏ không?** Có thể khai triển cắt bậc đến mức cần thiết.

Không cần chọn phương pháp phức tạp nhất. Mục tiêu là có một biểu thức đúng, kiểm soát được các chỉ số và phù hợp với hệ số đang hỏi.

## 14. Kiểm tra kết quả và lỗi thường gặp

| Lỗi | Cách phát hiện hoặc sửa |
|---|---|
| Lấy \([x^n]x^sA(x)=a_{n+s}\) | Nhân \(x^s\) dịch hệ số lên; chỉ số đúng là \(n-s\) |
| Dùng \(\binom mn\) cho \(1/(1-x)^m\) | Nghịch đảo dùng \(\binom{n+m-1}{m-1}\) |
| Bỏ qua bậc không chia hết cho \(d\) | \(A(x^d)\) chỉ có các bậc là bội của \(d\) |
| Nhân từng cặp hệ số cùng chỉ số | Tích hai chuỗi dùng phép chập theo tổng bậc |
| Bỏ các hạng tử phân thức ứng với lũy thừa thấp hơn | Với nhân tử lặp, cần đầy đủ các mẫu \((1-rx)^j\) cần thiết |
| Lẫn OGF và EGF khi gặp \(e^x\) | Hệ số OGF là hệ số đúng của \(x^n\), chưa nhân \(n!\) |
| Thay \(x=1\) để tìm hệ số | Giá trị tại một điểm và hệ số là hai phép toán khác nhau |
| Quên trường hợp \(n=0\) | Đối chiếu trực tiếp hệ số hằng của biểu thức ban đầu |

Một công thức tổng quát nên khớp ít nhất vài hệ số đầu có thể tính trực tiếp. Nếu bài toán đếm yêu cầu số nguyên không âm, kết quả cũng phải thỏa tính chất đó, dù biểu thức trung gian có dấu âm hoặc phân số.

## 15. Bài tập tự kiểm tra

### Bài 1 — Dịch bậc

Tìm \([x^8]x^2/(1-3x)\).

**Lời giải.** Sau khi dịch, lấy hệ số bậc 6 của \(1/(1-3x)\), nên kết quả là \(3^6=729\).

### Bài 2 — Nhị thức âm

Tìm \([x^5]1/(1-x)^4\).

**Lời giải.**

\[
\binom{5+4-1}{4-1}=\binom83=56.
\]

### Bài 3 — Số mũ theo bước

Tìm \([x^9](1+x^3)^5\) và \([x^8](1+x^3)^5\).

**Lời giải.** Bậc 9 tương ứng với ba lần chọn \(x^3\), nên hệ số bằng \(\binom53=10\). Bậc 8 không chia hết cho 3, nên hệ số bằng 0.

### Bài 4 — Tử số hữu hạn

Tìm \([x^6](1-x^2)/(1-x)^2\).

**Lời giải.**

\[
[x^6]\frac1{(1-x)^2}-[x^4]\frac1{(1-x)^2}
=7-5=2.
\]

Cũng có thể rút gọn biểu thức thành \((1+x)/(1-x)\), rồi đọc hệ số bậc dương bằng 2.

### Bài 5 — Phân tích phân thức

Tìm công thức \([x^n]1/((1-x)(1-3x))\).

**Lời giải.**

\[
\frac1{(1-x)(1-3x)}
=-\frac{1/2}{1-x}+\frac{3/2}{1-3x}.
\]

Vậy:

\[
[x^n]\frac1{(1-x)(1-3x)}
=\frac{3^{n+1}-1}{2}.
\]

Giá trị này cũng là tổng \(1+3+\cdots+3^n\).

Trích hệ số là quá trình đưa biểu thức về những mẫu đã hiểu, rồi theo dõi chính xác số mũ đang được hỏi. Một phép dịch đúng, một điều kiện chia hết đúng hoặc một cách tách phân thức phù hợp thường thay thế được việc khai triển dài và dễ sai.