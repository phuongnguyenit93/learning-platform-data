# Chuỗi số và các tiêu chuẩn hội tụ cơ bản

Một **chuỗi số** được tạo bằng cách cộng vô hạn các số hạng của một dãy. Vì không thể thực hiện phép cộng vô hạn trong một bước, ta định nghĩa chuỗi thông qua giới hạn của các tổng hữu hạn, gọi là **tổng riêng**. Chuỗi hội tụ khi dãy tổng riêng tiến đến một giới hạn hữu hạn; nếu không có giới hạn hữu hạn, chuỗi phân kỳ.

Trong giải tích một biến, chuỗi số giúp biểu diễn số thực, xấp xỉ hàm, nghiên cứu sai số và giải quyết các bài toán tích lũy vô hạn. Các tiêu chuẩn hội tụ cho phép kết luận một chuỗi có hội tụ hay không mà không cần tính trực tiếp tổng của nó. Mỗi tiêu chuẩn có giả thiết riêng, vì vậy cần nhận dạng đúng dạng số hạng trước khi áp dụng.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này rèn khả năng lập luận bằng giới hạn, bất đẳng thức và cấu trúc đại số. Bài học trình bày định nghĩa chuỗi, điều kiện cần, các chuỗi mẫu, tiêu chuẩn so sánh, tích phân, luân phiên, tỷ số và căn, cùng quy trình lựa chọn tiêu chuẩn phù hợp.

## 1. Dãy số và chuỗi số

Một dãy số thực là một hàm xác định trên các số nguyên dương:

\[
a:\mathbb N\to\mathbb R,\qquad n\mapsto a_n
\]

Từ dãy \((a_n)\), ta tạo chuỗi:

\[
\boxed{\sum_{n=1}^{\infty}a_n
=a_1+a_2+a_3+\cdots}
\]

Ký hiệu này biểu thị quá trình lấy giới hạn của các tổng hữu hạn, không có nghĩa là cộng trực tiếp vô hạn số hạng.

### 1.1. Tổng riêng

Tổng riêng thứ \(N\) của chuỗi là:

\[
\boxed{S_N=\sum_{n=1}^{N}a_n}
\]

Các tổng riêng tạo thành một dãy:

\[
S_1,\ S_2,\ S_3,\ldots
\]

Chuỗi \(\sum_{n=1}^{\infty}a_n\) **hội tụ** nếu tồn tại giới hạn hữu hạn:

\[
\boxed{
\lim_{N\to\infty}S_N=S
}
\]

Khi đó \(S\) được gọi là tổng của chuỗi:

\[
\sum_{n=1}^{\infty}a_n=S
\]

Nếu giới hạn không tồn tại hoặc vô hạn, chuỗi phân kỳ.

Ví dụ:

\[
1+\frac12+\frac14+\frac18+\cdots
\]

có tổng riêng:

\[
S_N=1+\frac12+\cdots+\frac1{2^{N-1}}
=2-\frac1{2^{N-1}}
\]

Vì:

\[
\lim_{N\to\infty}S_N=2
\]

nên chuỗi hội tụ và có tổng bằng 2.

### 1.2. Phần dư của chuỗi

Nếu chuỗi hội tụ với tổng \(S\), phần dư sau \(N\) số hạng là:

\[
\boxed{R_N=S-S_N}
\]

Phần dư cho biết sai số khi xấp xỉ tổng vô hạn bằng tổng riêng. Việc chứng minh chuỗi hội tụ chưa tự động cho ta một ước lượng sai số; một số tiêu chuẩn như tiêu chuẩn luân phiên và tích phân còn cung cấp cận cho \(R_N\).

## 2. Điều kiện cần để chuỗi hội tụ

Nếu chuỗi:

\[
\sum_{n=1}^{\infty}a_n
\]

hội tụ, thì số hạng tổng quát phải tiến về 0:

\[
\boxed{
\lim_{n\to\infty}a_n=0
}
\]

Thật vậy, nếu \(S_N\to S\), thì:

\[
a_N=S_N-S_{N-1}
\]

Khi \(N\to\infty\), cả \(S_N\) và \(S_{N-1}\) đều tiến đến \(S\), nên hiệu tiến đến 0.

Đây là **điều kiện cần**, không phải điều kiện đủ.

### 2.1. Tiêu chuẩn số hạng không tiến về 0

Nếu:

\[
\lim_{n\to\infty}a_n\ne0
\]

hoặc giới hạn không tồn tại, chuỗi phân kỳ.

Ví dụ:

\[
\sum_{n=1}^{\infty}\frac{n}{n+1}
\]

vì:

\[
\lim_{n\to\infty}\frac{n}{n+1}=1\ne0
\]

nên chuỗi phân kỳ.

### 2.2. Số hạng tiến về 0 chưa đủ

Chuỗi điều hòa:

\[
\sum_{n=1}^{\infty}\frac1n
\]

có:

\[
\lim_{n\to\infty}\frac1n=0
\]

nhưng vẫn phân kỳ. Vì vậy không được kết luận một chuỗi hội tụ chỉ từ việc số hạng tiến về 0.

Một cách chứng minh chuỗi điều hòa phân kỳ là nhóm số hạng:

\[
\begin{aligned}
1+\frac12
&+\left(\frac13+\frac14\right)\\
&+\left(\frac15+\cdots+\frac18\right)
+\cdots
\end{aligned}
\]

Mỗi nhóm sau nhóm đầu có tổng ít nhất \(1/2\):

- Nhóm \(\frac13+\frac14\) có tổng lớn hơn \(1/2\).
- Nhóm từ \(\frac15\) đến \(\frac18\) có 4 số hạng, mỗi số ít nhất \(1/8\), nên tổng ít nhất \(1/2\).
- Nhóm tiếp theo có 8 số hạng, mỗi số ít nhất \(1/16\), nên tổng ít nhất \(1/2\).

Có vô hạn nhóm đóng góp ít nhất \(1/2\), nên tổng riêng tăng không bị chặn. Chuỗi phân kỳ.

## 3. Chuỗi hình học

Chuỗi hình học có dạng:

\[
\boxed{
\sum_{n=0}^{\infty}ar^n
=a+ar+ar^2+\cdots
}
\]

Trong đó \(a\) là số hạng đầu và \(r\) là công bội.

Tổng riêng:

\[
S_N=a+ar+\cdots+ar^N
\]

Nếu \(r\ne1\), nhân với \(r\):

\[
rS_N=ar+ar^2+\cdots+ar^{N+1}
\]

Lấy hiệu:

\[
(1-r)S_N=a-ar^{N+1}
\]

Do đó:

\[
S_N=a\frac{1-r^{N+1}}{1-r}
\]

Nếu \(|r|<1\), ta có \(r^{N+1}\to0\), nên:

\[
\boxed{
\sum_{n=0}^{\infty}ar^n
=\frac{a}{1-r},\qquad |r|<1
}
\]

Nếu \(|r|\ge1\) và \(a\ne0\), số hạng \(ar^n\) không tiến về 0, nên chuỗi phân kỳ.

Trường hợp \(a=0\), mọi số hạng đều bằng 0 và chuỗi hội tụ với tổng 0.

### 3.1. Ví dụ

Xét:

\[
3+\frac32+\frac34+\frac38+\cdots
\]

Ta có \(a=3\), \(r=1/2\), nên:

\[
S=\frac{3}{1-1/2}=6
\]

Ngược lại:

\[
1+2+4+8+\cdots
\]

có \(r=2\), số hạng không tiến về 0, nên phân kỳ.

### 3.2. Ứng dụng của chuỗi hình học

Chuỗi hình học xuất hiện trong:

- Tổng chi phí của một thuật toán giảm theo tỷ lệ cố định qua từng bước.
- Phân tích thời gian chạy theo các mức kích thước \(n,n/2,n/4,\ldots\).
- Mô hình khấu hao hoặc suy giảm theo tỷ lệ.
- Biểu diễn số thập phân tuần hoàn.
- Xấp xỉ và phân tích sai số lặp.

## 4. Chuỗi p

Chuỗi p có dạng:

\[
\boxed{
\sum_{n=1}^{\infty}\frac1{n^p}
}
\]

với \(p\) là số thực.

Tiêu chuẩn cơ bản:

\[
\boxed{
\sum_{n=1}^{\infty}\frac1{n^p}
\begin{cases}
\text{hội tụ},&p>1\\
\text{phân kỳ},&p\le1
\end{cases}
}
\]

Với \(p\le0\), số hạng không tiến về 0, nên chuỗi phân kỳ. Với \(0<p\le1\), có thể dùng tiêu chuẩn tích phân để chứng minh phân kỳ.

### 4.1. Chứng minh bằng tiêu chuẩn tích phân

Xét hàm:

\[
f(x)=\frac1{x^p}
\]

Với \(p>0\), hàm dương, liên tục và giảm trên \([1,\infty)\). Ta tính:

\[
\int_1^\infty\frac1{x^p}\,dx
\]

Nếu \(p\ne1\):

\[
\int_1^b x^{-p}\,dx
=
\frac{b^{1-p}-1}{1-p}
\]

- Nếu \(p>1\), \(b^{1-p}\to0\), tích phân hội tụ.
- Nếu \(0<p<1\), \(b^{1-p}\to\infty\), tích phân phân kỳ.

Nếu \(p=1\):

\[
\int_1^b\frac1x\,dx=\ln b\to\infty
\]

Do tiêu chuẩn tích phân, chuỗi có cùng tính hội tụ với tích phân tương ứng. Kết hợp trường hợp \(p\le0\), ta thu được kết luận trên.

### 4.2. Ví dụ

- \(\sum 1/n^2\) hội tụ vì \(p=2>1\).
- \(\sum 1/\sqrt n\) phân kỳ vì \(p=1/2\le1\).
- \(\sum 1/n\) phân kỳ vì \(p=1\).

Tổng của chuỗi p khi \(p>1\) có liên hệ với hàm zeta Riemann:

\[
\zeta(p)=\sum_{n=1}^{\infty}\frac1{n^p}
\]

Không phải mọi giá trị \(p>1\) đều có biểu thức tổng sơ cấp đơn giản.

## 5. Chuỗi rút gọn (telescoping series)

Một chuỗi rút gọn có số hạng được viết dưới dạng hiệu:

\[
a_n=b_n-b_{n+1}
\]

Khi cộng các số hạng, nhiều thành phần triệt tiêu:

\[
\begin{aligned}
S_N
&=(b_1-b_2)+(b_2-b_3)+\cdots+(b_N-b_{N+1})\\
&=b_1-b_{N+1}
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\sum_{n=1}^{\infty}(b_n-b_{n+1})
=b_1-\lim_{n\to\infty}b_{n+1}
}
\]

nếu giới hạn ở vế phải tồn tại hữu hạn.

### 5.1. Ví dụ phân tích phân thức

Xét:

\[
\sum_{n=1}^{\infty}\frac1{n(n+1)}
\]

Ta phân tích:

\[
\frac1{n(n+1)}
=\frac1n-\frac1{n+1}
\]

Tổng riêng:

\[
\begin{aligned}
S_N
&=\left(1-\frac12\right)
+\left(\frac12-\frac13\right)
+\cdots
+\left(\frac1N-\frac1{N+1}\right)\\
&=1-\frac1{N+1}
\end{aligned}
\]

Lấy giới hạn:

\[
\boxed{
\sum_{n=1}^{\infty}\frac1{n(n+1)}=1
}
\]

### 5.2. Nhận dạng chuỗi rút gọn

Khi gặp phân thức hữu tỷ, có thể thử:

- Phân tích thành phân thức đơn.
- Tách hiệu hai biểu thức liên tiếp.
- Viết vài tổng riêng đầu để quan sát phần triệt tiêu.

Không phải mọi chuỗi phân thức đều rút gọn; cần chứng minh dạng \(b_n-b_{n+1}\) hoặc một dạng tương đương.

## 6. Tiêu chuẩn so sánh trực tiếp

Tiêu chuẩn so sánh thường dùng cho chuỗi có số hạng không âm.

Giả sử từ một chỉ số đủ lớn trở đi:

\[
0\le a_n\le b_n
\]

Khi đó:

1. Nếu \(\sum b_n\) hội tụ thì \(\sum a_n\) hội tụ.
2. Nếu \(\sum a_n\) phân kỳ thì \(\sum b_n\) phân kỳ.

Lý do: các tổng riêng của chuỗi không âm tăng theo \(N\). Nếu chúng bị chặn trên, chúng có giới hạn hữu hạn. Bất đẳng thức từng số hạng tạo ra bất đẳng thức giữa các tổng riêng.

### 6.1. Ví dụ chứng minh hội tụ

Xét:

\[
\sum_{n=1}^{\infty}\frac1{n^2+3n}
\]

Với \(n\ge1\):

\[
0\le\frac1{n^2+3n}
\le\frac1{n^2}
\]

Vì chuỗi p \(\sum1/n^2\) hội tụ, chuỗi đã cho hội tụ theo tiêu chuẩn so sánh.

### 6.2. Ví dụ chứng minh phân kỳ

Xét:

\[
\sum_{n=1}^{\infty}\frac1{n+1}
\]

Với \(n\ge1\):

\[
\frac1{n+1}\ge\frac1{2n}
\]

Do chuỗi điều hòa:

\[
\sum_{n=1}^{\infty}\frac1{2n}
=\frac12\sum_{n=1}^{\infty}\frac1n
\]

phân kỳ, chuỗi ban đầu cũng phân kỳ.

### 6.3. Chỉ cần bất đẳng thức từ một chỉ số trở đi

Các số hạng đầu hữu hạn không ảnh hưởng tính hội tụ. Vì vậy không cần bất đẳng thức đúng với mọi \(n\), chỉ cần đúng với mọi \(n\ge N_0\) nào đó.

## 7. Tiêu chuẩn so sánh giới hạn

Khi khó tìm bất đẳng thức trực tiếp, ta so sánh tốc độ giảm của hai số hạng.

Giả sử \(a_n,b_n>0\) từ một chỉ số đủ lớn và:

\[
\boxed{
\lim_{n\to\infty}\frac{a_n}{b_n}=L
}
\]

Nếu \(0<L<\infty\), hai chuỗi:

\[
\sum a_n,\qquad\sum b_n
\]

cùng hội tụ hoặc cùng phân kỳ.

Vì tỷ số tiến đến một hằng số dương hữu hạn, từ một chỉ số đủ lớn ta có thể tìm hai hằng số \(c_1,c_2>0\) sao cho:

\[
c_1b_n\le a_n\le c_2b_n
\]

rồi áp dụng tiêu chuẩn so sánh trực tiếp.

### 7.1. Ví dụ

Xét:

\[
\sum_{n=1}^{\infty}\frac{3n+1}{n^3+2}
\]

So sánh với \(1/n^2\):

\[
\lim_{n\to\infty}
\frac{(3n+1)/(n^3+2)}{1/n^2}
=
\lim_{n\to\infty}
\frac{3n^3+n^2}{n^3+2}
=3
\]

Vì \(3\) nằm trong \((0,\infty)\) và \(\sum1/n^2\) hội tụ, chuỗi đã cho hội tụ.

### 7.2. Hai trường hợp giới hạn bằng 0 hoặc vô hạn

Nếu \(a_n,b_n\ge0\) và:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}=0
\]

thì \(a_n\) nhỏ hơn \(b_n\) về bậc từ một chỉ số đủ lớn. Nếu \(\sum b_n\) hội tụ, \(\sum a_n\) cũng hội tụ.

Nếu:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}=\infty
\]

thì \(a_n\) lớn hơn \(b_n\) về bậc. Nếu \(\sum b_n\) phân kỳ, \(\sum a_n\) cũng phân kỳ.

Trong hai trường hợp này, không thể suy luận chiều ngược lại chỉ từ giới hạn bằng 0 hoặc vô hạn. Hãy giữ đúng hướng của tiêu chuẩn so sánh.

## 8. Tiêu chuẩn tích phân

Giả sử \(a_n=f(n)\), trong đó \(f\) liên tục, dương và giảm trên \([N,\infty)\). Khi đó:

\[
\boxed{
\sum_{n=N}^{\infty}a_n
\text{ hội tụ}
\iff
\int_N^\infty f(x)\,dx
\text{ hội tụ}
}
\]

Đây là **tiêu chuẩn tích phân**.

Ý tưởng hình học: với hàm giảm, diện tích dưới đồ thị có thể được chặn bởi các hình chữ nhật có chiều rộng 1 và chiều cao là các số hạng của chuỗi. Vì vậy tổng diện tích và tổng số hạng có cùng tính hội tụ.

### 8.1. Ví dụ

Xét:

\[
\sum_{n=2}^{\infty}\frac1{n\ln n}
\]

Đặt:

\[
f(x)=\frac1{x\ln x}
\]

Hàm dương, liên tục và giảm với \(x\ge2\). Ta có:

\[
\int_2^b\frac1{x\ln x}\,dx
=
\ln(\ln b)-\ln(\ln2)
\]

Khi \(b\to\infty\), tích phân tiến đến vô hạn. Vì vậy:

\[
\boxed{
\sum_{n=2}^{\infty}\frac1{n\ln n}
\text{ phân kỳ}
}
\]

### 8.2. Cận phần dư

Với \(f\) dương, liên tục và giảm, nếu chuỗi hội tụ thì phần dư sau \(N\) số hạng thỏa:

\[
\boxed{
\int_{N+1}^{\infty}f(x)\,dx
\le R_N
\le
\int_N^{\infty}f(x)\,dx
}
\]

Cận này hữu ích khi cần chọn số số hạng để xấp xỉ tổng với sai số không vượt quá một mức cho trước.

### 8.3. Lưu ý khi áp dụng

Không thể dùng tiêu chuẩn tích phân chỉ vì \(a_n=f(n)\). Cần kiểm tra \(f\) dương, liên tục và giảm trên một khoảng từ một chỉ số đủ lớn trở đi. Nếu hàm không giảm hoặc đổi dấu liên tục, cần tiêu chuẩn khác.

## 9. Chuỗi luân phiên và tiêu chuẩn Leibniz

Chuỗi luân phiên có dấu thay đổi theo từng số hạng, thường có dạng:

\[
\boxed{
\sum_{n=1}^{\infty}(-1)^{n-1}b_n
=b_1-b_2+b_3-b_4+\cdots
}
\]

với \(b_n\ge0\).

**Tiêu chuẩn Leibniz:** nếu:

1. \(b_n\) giảm dần từ một chỉ số đủ lớn trở đi (thường giả sử giảm dần từ đầu).
2. \(\lim_{n\to\infty}b_n=0\).

thì chuỗi luân phiên hội tụ.

### 9.1. Ý tưởng chứng minh

Xét các tổng riêng chẵn:

\[
S_{2N}=(b_1-b_2)+\cdots+(b_{2N-1}-b_{2N})
\]

Mỗi cặp trong ngoặc không âm vì \(b_{2j-1}\ge b_{2j}\). Do đó \(S_{2N}\) tăng theo \(N\).

Mặt khác, các tổng riêng chẵn bị chặn trên bởi \(b_1\). Vì vậy chúng hội tụ. Các tổng riêng lẻ nằm giữa hai tổng riêng chẵn liên tiếp, và khoảng cách giữa chúng là \(b_{2N+1}\to0\). Do đó toàn bộ dãy tổng riêng hội tụ.

### 9.2. Ví dụ: chuỗi điều hòa luân phiên

Xét:

\[
1-\frac12+\frac13-\frac14+\cdots
\]

Ta có:

\[
b_n=\frac1n
\]

Dãy \(b_n\) giảm và tiến về 0. Theo tiêu chuẩn Leibniz, chuỗi hội tụ.

Chuỗi điều hòa dương \(\sum1/n\) phân kỳ, nhưng chuỗi điều hòa luân phiên lại hội tụ. Đây là ví dụ quan trọng cho thấy dấu của các số hạng có thể thay đổi tính hội tụ.

### 9.3. Ước lượng phần dư luân phiên

Nếu các điều kiện Leibniz được thỏa mãn, sai số khi lấy \(N\) số hạng không vượt quá số hạng đầu tiên bị bỏ:

\[
\boxed{
|R_N|\le b_{N+1}
}
\]

Hơn nữa, tổng thật nằm giữa hai tổng riêng liên tiếp:

\[
S_{N+1}\le S\le S_N
\]

hoặc ngược lại, tùy theo dấu của số hạng bị bỏ.

Cận phần dư này giúp xác định số số hạng cần tính để đạt độ chính xác mong muốn.

## 10. Hội tụ tuyệt đối và hội tụ có điều kiện

Với chuỗi có thể có số hạng âm:

\[
\sum_{n=1}^{\infty}a_n
\]

ta xét chuỗi giá trị tuyệt đối:

\[
\sum_{n=1}^{\infty}|a_n|
\]

Nếu chuỗi giá trị tuyệt đối hội tụ, chuỗi ban đầu được gọi là **hội tụ tuyệt đối**.

\[
\boxed{
\sum|a_n|\text{ hội tụ}
\implies
\sum a_n\text{ hội tụ}
}
\]

Đây là định lý quan trọng: hội tụ tuyệt đối kéo theo hội tụ thông thường.

Một chuỗi hội tụ nhưng chuỗi giá trị tuyệt đối phân kỳ được gọi là **hội tụ có điều kiện**.

### 10.1. Ví dụ hội tụ tuyệt đối

Xét:

\[
\sum_{n=1}^{\infty}\frac{(-1)^n}{n^2}
\]

Ta có:

\[
\sum_{n=1}^{\infty}
\left|\frac{(-1)^n}{n^2}\right|
=
\sum_{n=1}^{\infty}\frac1{n^2}
\]

là chuỗi p với \(p=2>1\), nên hội tụ. Do đó chuỗi ban đầu hội tụ tuyệt đối.

### 10.2. Ví dụ hội tụ có điều kiện

Chuỗi:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n-1}}n
\]

hội tụ theo tiêu chuẩn Leibniz. Nhưng chuỗi giá trị tuyệt đối là:

\[
\sum_{n=1}^{\infty}\frac1n
\]

phân kỳ. Vì vậy chuỗi điều hòa luân phiên hội tụ có điều kiện.

### 10.3. Vì sao hội tụ tuyệt đối mạnh hơn?

Khi tổng các trị tuyệt đối hữu hạn, tổng của mọi phần dương và tổng độ lớn của mọi phần âm đều hữu hạn. Vì thế việc triệt tiêu giữa số hạng dương và âm không phải lý do duy nhất khiến chuỗi hội tụ.

Với hội tụ có điều kiện, sự triệt tiêu dấu đóng vai trò thiết yếu. Trong giải tích nâng cao, định lý Riemann cho biết việc sắp xếp lại các số hạng của một chuỗi thực hội tụ có điều kiện có thể làm thay đổi tổng hoặc khiến chuỗi phân kỳ. Chuỗi hội tụ tuyệt đối thì không bị thay đổi tổng bởi phép hoán vị các số hạng.

## 11. Tiêu chuẩn tỷ số

Cho chuỗi:

\[
\sum_{n=1}^{\infty}a_n
\]

Xét giới hạn:

\[
\boxed{
L=\lim_{n\to\infty}
\left|\frac{a_{n+1}}{a_n}\right|
}
\]

nếu giới hạn tồn tại.

Tiêu chuẩn tỷ số cho biết:

- Nếu \(L<1\), chuỗi hội tụ tuyệt đối.
- Nếu \(L>1\) hoặc \(L=\infty\), chuỗi phân kỳ.
- Nếu \(L=1\), tiêu chuẩn không kết luận.

Tiêu chuẩn này đặc biệt hữu ích với số hạng có giai thừa, lũy thừa hoặc tích nhiều thừa số.

### 11.1. Ví dụ hội tụ

Xét:

\[
\sum_{n=1}^{\infty}\frac{n}{2^n}
\]

Ta có:

\[
\left|\frac{a_{n+1}}{a_n}\right|
=
\frac{(n+1)/2^{n+1}}{n/2^n}
=
\frac{n+1}{2n}
\]

Suy ra:

\[
L=\lim_{n\to\infty}\frac{n+1}{2n}
=\frac12<1
\]

Chuỗi hội tụ tuyệt đối.

### 11.2. Ví dụ phân kỳ

Xét:

\[
\sum_{n=1}^{\infty}\frac{n!}{3^n}
\]

Ta có:

\[
\frac{a_{n+1}}{a_n}
=
\frac{(n+1)!/3^{n+1}}{n!/3^n}
=
\frac{n+1}{3}
\to\infty
\]

Vì tỷ số không tiến về một số nhỏ hơn 1, số hạng cuối cùng tăng và đặc biệt không tiến về 0. Chuỗi phân kỳ.

### 11.3. Trường hợp \(L=1\) không kết luận

Xét hai chuỗi:

\[
\sum_{n=1}^{\infty}\frac1n
\qquad\text{và}\qquad
\sum_{n=1}^{\infty}\frac1{n^2}
\]

Với cả hai, tỷ số số hạng liên tiếp đều tiến về 1. Nhưng chuỗi thứ nhất phân kỳ, chuỗi thứ hai hội tụ. Vì vậy \(L=1\) không cho kết luận.

## 12. Tiêu chuẩn căn

Xét:

\[
\boxed{
L=\limsup_{n\to\infty}\sqrt[n]{|a_n|}
}
\]

Tiêu chuẩn căn cho biết:

- Nếu \(L<1\), chuỗi hội tụ tuyệt đối.
- Nếu \(L>1\), chuỗi phân kỳ.
- Nếu \(L=1\), tiêu chuẩn không kết luận.

Dùng \(\limsup\) giúp phát biểu tiêu chuẩn ngay cả khi giới hạn căn bậc \(n\) thông thường không tồn tại.

### 12.1. Ví dụ

Xét:

\[
\sum_{n=1}^{\infty}\left(\frac{2n+1}{5n+3}\right)^n
\]

Ta có:

\[
\sqrt[n]{|a_n|}
=
\frac{2n+1}{5n+3}
\]

nên:

\[
L=\lim_{n\to\infty}\frac{2n+1}{5n+3}
=\frac25<1
\]

Chuỗi hội tụ tuyệt đối.

### 12.2. Khi nào chọn tiêu chuẩn căn?

Tiêu chuẩn căn thường tiện khi số hạng có dạng:

\[
a_n=(c_n)^n
\]

hoặc chứa lũy thừa bậc \(n\). Nếu biểu thức tỷ số \(a_{n+1}/a_n\) đơn giản hơn, tiêu chuẩn tỷ số có thể phù hợp hơn.

## 13. Tiêu chuẩn Cauchy cho chuỗi

Một chuỗi:

\[
\sum_{n=1}^{\infty}a_n
\]

hội tụ khi và chỉ khi với mọi \(\varepsilon>0\), tồn tại \(N\) sao cho mọi \(m>n\ge N\):

\[
\boxed{
\left|\sum_{k=n+1}^{m}a_k\right|<\varepsilon
}
\]

Đây là tiêu chuẩn Cauchy. Nó nói rằng các tổng của những đoạn đuôi đủ xa phải nhỏ tùy ý.

Nếu chuỗi hội tụ, tổng riêng \(S_N\) là dãy Cauchy, nên hiệu giữa hai tổng riêng đủ xa nhỏ. Ngược lại, nếu điều kiện Cauchy đúng, dãy tổng riêng là dãy Cauchy; do \(\mathbb R\) đầy đủ, dãy đó hội tụ.

Tiêu chuẩn Cauchy là tiêu chuẩn nền tảng, nhưng trong bài toán cụ thể thường khó áp dụng trực tiếp hơn so sánh, tích phân hoặc tỷ số.

### 13.1. Hệ quả cho chuỗi không âm

Nếu \(a_n\ge0\), các tổng riêng tăng. Chuỗi hội tụ khi và chỉ khi dãy tổng riêng bị chặn trên.

Điều này là hệ quả của tính đầy đủ của số thực: mọi dãy tăng và bị chặn trên đều hội tụ.

## 14. Bảng tổng hợp các tiêu chuẩn hội tụ

| Dạng chuỗi hoặc thông tin | Tiêu chuẩn | Kết luận |
|---|---|---|
| \(\lim a_n\ne0\) hoặc không tồn tại | Số hạng tổng quát | Phân kỳ |
| \(ar^n\) | Chuỗi hình học | Hội tụ khi \(|r|<1\) |
| \(1/n^p\) | Chuỗi p | Hội tụ khi \(p>1\) |
| \(b_n-b_{n+1}\) | Chuỗi rút gọn | Tính tổng riêng rồi lấy giới hạn |
| \(0\le a_n\le b_n\) | So sánh trực tiếp | Chuỗi nhỏ hơn hội tụ nếu chuỗi lớn hơn hội tụ |
| \(a_n/b_n\to L\in(0,\infty)\) | So sánh giới hạn | Hai chuỗi cùng tính hội tụ |
| \(a_n=f(n)\), \(f\) dương, liên tục, giảm | Tích phân | Chuỗi và tích phân cùng tính hội tụ |
| \((-1)^{n-1}b_n\), \(b_n\downarrow0\) | Leibniz | Hội tụ; sai số không quá số hạng kế tiếp |
| \(|a_{n+1}/a_n|\to L\) | Tỷ số | \(L<1\): hội tụ tuyệt đối; \(L>1\): phân kỳ |
| \(\limsup\sqrt[n]{|a_n|}=L\) | Căn | \(L<1\): hội tụ tuyệt đối; \(L>1\): phân kỳ |
| \(\sum|a_n|\) hội tụ | Hội tụ tuyệt đối | \(\sum a_n\) hội tụ |

Các tiêu chuẩn có thể kết hợp. Ví dụ, tiêu chuẩn tỷ số có thể chứng minh hội tụ tuyệt đối, sau đó suy ra hội tụ thông thường. Tiêu chuẩn so sánh giới hạn thường dùng để đưa một biểu thức phức tạp về chuỗi p.

## 15. Quy trình chọn tiêu chuẩn

Khi được giao xét chuỗi \(\sum a_n\), có thể làm theo trình tự:

1. **Kiểm tra số hạng tổng quát:** tính \(\lim a_n\). Nếu không bằng 0, kết luận phân kỳ ngay.
2. **Nhận dạng chuỗi mẫu:** kiểm tra chuỗi hình học, chuỗi p hoặc chuỗi rút gọn.
3. **Xét dấu:** nếu \(a_n\ge0\), ưu tiên so sánh, so sánh giới hạn hoặc tích phân.
4. **Nếu dấu luân phiên:** đặt \(b_n=|a_n|\), kiểm tra \(b_n\) giảm về 0 bằng Leibniz.
5. **Kiểm tra hội tụ tuyệt đối:** xét \(\sum|a_n|\) trước khi kết luận chuỗi dấu bất kỳ.
6. **Nếu có giai thừa hoặc tích:** thử tiêu chuẩn tỷ số.
7. **Nếu có biểu thức lũy thừa bậc \(n\):** thử tiêu chuẩn căn.
8. **Nếu số hạng gần một hàm đơn giản:** thử so sánh giới hạn với \(1/n^p\), \(1/n\) hoặc một chuỗi đã biết.
9. **Kiểm tra giả thiết:** xác nhận tính dương, giảm, liên tục hoặc giới hạn cần thiết của tiêu chuẩn.
10. **Kết luận rõ:** nêu tiêu chuẩn, điều kiện được thỏa và kết quả hội tụ/phân kỳ.

Không nên áp dụng liên tiếp nhiều tiêu chuẩn một cách máy móc. Hãy chọn tiêu chuẩn khớp với cấu trúc số hạng và chứng minh đầy đủ giả thiết.

## 16. Ví dụ tổng hợp

### 16.1. Chuỗi có số hạng tương đương \(1/n^2\)

Xét:

\[
\sum_{n=1}^{\infty}\frac{2n^2+1}{n^4+3}
\]

So sánh giới hạn với \(1/n^2\):

\[
\lim_{n\to\infty}
\frac{(2n^2+1)/(n^4+3)}{1/n^2}
=
\lim_{n\to\infty}
\frac{2n^4+n^2}{n^4+3}
=2
\]

Vì giới hạn là số dương hữu hạn và chuỗi \(\sum1/n^2\) hội tụ, chuỗi đã cho hội tụ.

### 16.2. Chuỗi luân phiên nhưng không hội tụ tuyệt đối

Xét:

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n-1}}{\sqrt n}
\]

Ta có \(b_n=1/\sqrt n\) giảm và tiến về 0, nên chuỗi hội tụ theo Leibniz.

Nhưng:

\[
\sum_{n=1}^{\infty}\left|
\frac{(-1)^{n-1}}{\sqrt n}
\right|
=
\sum_{n=1}^{\infty}\frac1{n^{1/2}}
\]

là chuỗi p với \(p=1/2\), nên phân kỳ. Vì vậy chuỗi ban đầu hội tụ có điều kiện.

### 16.3. Chuỗi dùng tiêu chuẩn tỷ số

Xét:

\[
\sum_{n=1}^{\infty}\frac{4^n}{n!}
\]

Ta có:

\[
\frac{a_{n+1}}{a_n}
=
\frac{4^{n+1}/(n+1)!}{4^n/n!}
=
\frac4{n+1}\to0
\]

Vì giới hạn nhỏ hơn 1, chuỗi hội tụ tuyệt đối.

### 16.4. Chuỗi dùng tiêu chuẩn tích phân

Xét:

\[
\sum_{n=2}^{\infty}\frac1{n(\ln n)^2}
\]

Hàm:

\[
f(x)=\frac1{x(\ln x)^2}
\]

dương, liên tục và giảm với \(x\ge2\). Tích phân:

\[
\int_2^\infty\frac1{x(\ln x)^2}\,dx
=
\left[-\frac1{\ln x}\right]_2^\infty
=\frac1{\ln2}
\]

hội tụ. Vì vậy chuỗi hội tụ theo tiêu chuẩn tích phân.

## 17. Những lỗi thường gặp

1. **Cho rằng \(a_n\to0\) đủ để chuỗi hội tụ:** đây chỉ là điều kiện cần; chuỗi điều hòa là phản ví dụ.
2. **Nhầm tổng riêng với số hạng:** chuỗi hội tụ khi dãy tổng riêng có giới hạn hữu hạn.
3. **Dùng so sánh sai chiều:** chuỗi nhỏ hơn chuỗi hội tụ thì hội tụ; chuỗi lớn hơn chuỗi phân kỳ thì phân kỳ.
4. **Áp dụng so sánh cho số hạng đổi dấu mà không xử lý dấu:** tiêu chuẩn so sánh trực tiếp ở dạng cơ bản yêu cầu số hạng không âm.
5. **Dùng so sánh giới hạn khi giới hạn bằng 0 hoặc vô hạn mà kết luận cả hai cùng tính hội tụ:** chỉ khi giới hạn thuộc \((0,\infty)\) mới có kết luận hai chiều.
6. **Áp dụng tiêu chuẩn tích phân khi hàm không giảm:** cần kiểm tra dương, liên tục và giảm từ một điểm trở đi.
7. **Quên kiểm tra \(b_n\to0\) trong tiêu chuẩn Leibniz:** tính giảm một mình chưa đủ.
8. **Nhầm hội tụ với hội tụ tuyệt đối:** hội tụ tuyệt đối kéo theo hội tụ, nhưng chiều ngược lại không đúng.
9. **Kết luận từ tiêu chuẩn tỷ số hoặc căn khi \(L=1\):** trường hợp này không kết luận.
10. **Nhầm tiêu chuẩn tỷ số với điều kiện cần \(a_n\to0\):** chúng là hai phép kiểm tra khác nhau.
11. **Bỏ qua hữu hạn số hạng đầu:** tính hội tụ không thay đổi khi thêm hoặc bỏ hữu hạn số hạng, nhưng phải xử lý riêng nếu các số hạng đầu không xác định.
12. **Dùng công thức tổng chuỗi hình học khi \(|r|\ge1\):** công thức tổng vô hạn chỉ áp dụng khi \(|r|<1\) (hoặc chuỗi không có số hạng khác 0).

## 18. Bài tập tự kiểm tra

**Bài 1.** Phát biểu định nghĩa chuỗi hội tụ thông qua tổng riêng.

**Đáp án:** Chuỗi \(\sum a_n\) hội tụ nếu dãy tổng riêng \(S_N=\sum_{n=1}^Na_n\) có giới hạn hữu hạn khi \(N\to\infty\).

**Bài 2.** Nếu \(\lim_{n\to\infty}a_n=5\), chuỗi \(\sum a_n\) có hội tụ không?

**Đáp án:** Không. Số hạng không tiến về 0 nên chuỗi phân kỳ.

**Bài 3.** Chuỗi hình học \(\sum_{n=0}^{\infty}5(1/3)^n\) có tổng bằng bao nhiêu?

**Đáp án:**

\[
S=\frac5{1-1/3}=\frac{15}{2}
\]

**Bài 4.** Chuỗi \(\sum_{n=1}^{\infty}1/n^{3/2}\) hội tụ hay phân kỳ?

**Đáp án:** Hội tụ vì đây là chuỗi p với \(p=3/2>1\).

**Bài 5.** Chuỗi \(\sum_{n=1}^{\infty}1/n^{2/3}\) hội tụ hay phân kỳ?

**Đáp án:** Phân kỳ vì \(p=2/3\le1\).

**Bài 6.** Tính tổng:

\[
\sum_{n=1}^{\infty}\frac1{n(n+1)}
\]

**Đáp án:** Viết thành \(1/n-1/(n+1)\). Các số hạng triệt tiêu trong tổng riêng và tổng chuỗi bằng 1.

**Bài 7.** Chuỗi \(\sum(-1)^{n-1}/n\) thuộc loại hội tụ nào?

**Đáp án:** Hội tụ có điều kiện: hội tụ theo Leibniz nhưng chuỗi trị tuyệt đối là chuỗi điều hòa phân kỳ.

**Bài 8.** Nếu \(\lim|a_{n+1}/a_n|=0.7\), kết luận gì?

**Đáp án:** Chuỗi hội tụ tuyệt đối theo tiêu chuẩn tỷ số.

**Bài 9.** Nếu \(\limsup\sqrt[n]{|a_n|}=1\), tiêu chuẩn căn cho biết điều gì?

**Đáp án:** Không kết luận được; cần dùng tiêu chuẩn khác.

**Bài 10.** Điều kiện nào cho phép áp dụng tiêu chuẩn tích phân?

**Đáp án:** Có thể viết \(a_n=f(n)\), trong đó \(f\) dương, liên tục và giảm trên \([N,\infty)\) với một \(N\) đủ lớn.

## Kết luận

Chuỗi số được định nghĩa thông qua giới hạn của các tổng riêng. Điều kiện cần để hội tụ là số hạng tổng quát tiến về 0, nhưng điều kiện này không đủ. Các chuỗi hình học và chuỗi p cung cấp những mô hình chuẩn; chuỗi rút gọn cho phép tính tổng bằng triệt tiêu; các tiêu chuẩn so sánh, tích phân và Leibniz giúp xử lý nhiều dạng chuỗi khác nhau.

Với chuỗi có dấu bất kỳ, cần phân biệt hội tụ tuyệt đối và hội tụ có điều kiện. Tiêu chuẩn tỷ số phù hợp với giai thừa và tích, còn tiêu chuẩn căn thường thuận tiện với số hạng có lũy thừa bậc \(n\). Tiêu chuẩn Cauchy cung cấp nền tảng tổng quát cho khái niệm hội tụ.

Khi giải một bài toán, hãy kiểm tra số hạng tổng quát trước, nhận dạng chuỗi mẫu, xác định dấu và chọn tiêu chuẩn có giả thiết phù hợp. Việc nêu rõ giả thiết, bất đẳng thức hoặc giới hạn dùng trong chứng minh giúp kết luận hội tụ hay phân kỳ có cơ sở toán học chặt chẽ.
