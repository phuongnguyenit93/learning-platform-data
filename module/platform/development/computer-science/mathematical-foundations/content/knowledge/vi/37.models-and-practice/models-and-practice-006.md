# Lập và giải truy hồi cho một quá trình rời rạc

## 1. Quá trình rời rạc và quan hệ truy hồi

Một quá trình rời rạc thay đổi theo từng bước đếm được: vòng lặp của thuật toán, ngày vận hành của hệ thống, lượt chuyển trạng thái hoặc thế hệ của một mô hình. Ta thường không mô tả từng bước bằng cách liệt kê toàn bộ giá trị, mà dùng một quy tắc cho biết trạng thái hiện tại phụ thuộc vào những trạng thái trước đó.

**Quan hệ truy hồi** (recurrence relation) là một phương trình xác định một số hạng của dãy từ một hoặc nhiều số hạng trước nó. Ví dụ:

\[
a_n=a_{n-1}+3,\qquad n\ge1.
\]

Quy tắc này nói rằng mỗi bước, giá trị tăng thêm 3. Nếu biết \(a_0=2\), ta tính được:

\[
a_1=5,\quad a_2=8,\quad a_3=11,\ldots
\]

Một quan hệ truy hồi thường cần đi kèm **điều kiện đầu** (initial conditions), chẳng hạn \(a_0=2\). Chỉ có quy tắc truy hồi mà thiếu đủ điều kiện đầu thì có thể tồn tại nhiều dãy khác nhau cùng thỏa mãn quy tắc.

Một bài toán truy hồi thường có ba thành phần:

- **Trạng thái:** đại lượng cần theo dõi sau mỗi bước, ký hiệu \(a_n\), \(x_n\), \(T(n)\), ...
- **Quy tắc chuyển:** công thức liên hệ trạng thái ở bước mới với các bước trước.
- **Điều kiện đầu:** trạng thái tại một hoặc một số bước ban đầu để xác định duy nhất quá trình.

Mục tiêu của việc giải truy hồi là tìm một biểu thức trực tiếp theo \(n\), thường gọi là **công thức tường minh** (closed form), hoặc ít nhất xác định được tốc độ tăng trưởng của dãy.

## 2. Xác định trạng thái và lập mô hình

Trước khi viết công thức, cần xác định chính xác đại lượng nào đang thay đổi. Một mô hình tốt phải nêu rõ ý nghĩa của biến, đơn vị, chỉ số bước và giả thiết.

### 2.1. Quy trình mô hình hóa

Có thể xây dựng quan hệ truy hồi theo các bước:

1. Chọn trạng thái cần theo dõi sau bước \(n\).
2. Xác định những yếu tố ở bước trước ảnh hưởng đến trạng thái hiện tại.
3. Viết quy tắc cập nhật bằng phương trình.
4. Xác định miền chỉ số \(n\), thường là các số nguyên không âm.
5. Ghi điều kiện đầu cho đủ bậc truy hồi.
6. Kiểm tra công thức bằng cách tính một vài bước đầu và đối chiếu với tình huống.

Ví dụ, nếu \(a_n\) là số tác vụ còn chờ sau ngày \(n\), ta cần biết số tác vụ tồn từ ngày trước, số tác vụ mới đến và số tác vụ được xử lý trong ngày.

### 2.2. Truy hồi có đầu vào bên ngoài

Một mô hình đơn giản có thể viết:

\[
\boxed{x_{n+1}=x_n+u_n-v_n,}
\]

trong đó:

- \(x_n\): lượng công việc tồn tại đầu bước \(n\).
- \(u_n\): lượng công việc mới phát sinh ở bước \(n\).
- \(v_n\): lượng công việc được xử lý ở bước \(n\).

Nếu \(u_n,v_n\) đã biết, truy hồi xác định diễn biến của hàng đợi. Trong mô hình thực tế, cần thêm điều kiện không âm hoặc quy tắc xử lý khi lượng công việc có thể xuống dưới 0. Ví dụ, hệ thống không thể xử lý nhiều hơn số công việc đang có nếu không cho phép xử lý trước.

### 2.3. Truy hồi bậc một và bậc cao

Một truy hồi có **bậc** \(k\) nếu giá trị mới nhất được xác định từ tối đa \(k\) giá trị liên tiếp trước đó.

- Bậc một:
  \[
  a_n=F(n,a_{n-1}).
  \]
  Cần một điều kiện đầu.
- Bậc hai:
  \[
  a_n=F(n,a_{n-1},a_{n-2}).
  \]
  Thường cần hai điều kiện đầu.
- Bậc \(k\):
  \[
  a_n=F(n,a_{n-1},\ldots,a_{n-k}).
  \]
  Thường cần \(k\) điều kiện đầu.

Số điều kiện đầu cần thiết phụ thuộc miền chỉ số và cách truy hồi được định nghĩa. Với truy hồi tuyến tính bậc \(k\) có hệ số của \(a_{n-k}\) khác 0, \(k\) giá trị đầu liên tiếp thường xác định duy nhất toàn bộ dãy.

## 3. Giải truy hồi bậc một bằng khai triển

Cách trực tiếp nhất là thay liên tiếp công thức truy hồi vào chính nó cho đến khi xuất hiện điều kiện đầu. Kỹ thuật này gọi là **khai triển truy hồi** hoặc **unfolding**.

Xét:

\[
a_n=a_{n-1}+c,\qquad a_0=A,
\]

với \(c\) là hằng số. Khai triển:

\[
\begin{aligned}
a_n&=a_{n-1}+c\\
&=a_{n-2}+2c\\
&=a_{n-3}+3c\\
&\ \vdots\\
&=a_0+nc.
\end{aligned}
\]

Thay \(a_0=A\):

\[
\boxed{a_n=A+nc.}
\]

Có thể kiểm tra bằng quy nạp:

- Với \(n=0\), công thức cho \(a_0=A\), đúng điều kiện đầu.
- Giả sử \(a_n=A+nc\). Khi đó
  \[
  a_{n+1}=a_n+c=A+(n+1)c.
  \]
  Công thức đúng cho bước kế tiếp.

### 3.1. Truy hồi nhân với một hệ số cố định

Xét:

\[
a_n=ra_{n-1},\qquad a_0=A.
\]

Khai triển:

\[
a_n=r^na_0.
\]

Vì vậy,

\[
\boxed{a_n=Ar^n.}
\]

Nếu \(|r|<1\), dãy tiến về 0 khi \(n\to\infty\) (trừ trường hợp cần xét riêng \(r=0\), kết quả cũng bằng 0 từ bước sau). Nếu \(|r|>1\) và \(A\ne0\), độ lớn tăng theo cấp số nhân. Nếu \(r=1\), dãy không đổi; nếu \(r=-1\), dãy luân phiên dấu.

### 3.2. Truy hồi tuyến tính bậc một không thuần nhất

Xét:

\[
\boxed{a_n=ra_{n-1}+b,\qquad a_0=A.}
\]

Nếu \(r\ne1\), khai triển:

\[
\begin{aligned}
a_n
&=r(ra_{n-2}+b)+b\\
&=r^2a_{n-2}+rb+b\\
&=\cdots\\
&=r^nA+b(1+r+\cdots+r^{n-1}).
\end{aligned}
\]

Dùng tổng cấp số nhân:

\[
\boxed{
a_n=r^nA+b\frac{1-r^n}{1-r}
\qquad(r\ne1).
}
\]

Nếu \(r=1\), ta có \(a_n=a_{n-1}+b\), nên

\[
\boxed{a_n=A+nb.}
\]

Với \(r\ne1\), có thể viết lại:

\[
a_n=a^*+r^n(A-a^*),
\qquad
a^*=\frac{b}{1-r}.
\]

Giá trị \(a^*\) là điểm bất động của phép cập nhật vì \(a^*=ra^*+b\). Nếu \(|r|<1\), thành phần sai lệch \(r^n(A-a^*)\) tiến về 0, nên \(a_n\to a^*\).

## 4. Ví dụ: lượng tài nguyên tiến tới mức cân bằng

Một hệ thống bắt đầu với \(x_0=20\) đơn vị tài nguyên. Mỗi chu kỳ, hệ thống giữ lại 80% lượng đang có và nhận thêm 10 đơn vị mới. Mô hình:

\[
x_{n+1}=0{,}8x_n+10.
\]

Điểm cân bằng \(x^*\) thỏa mãn:

\[
x^*=0{,}8x^*+10
\quad\Longrightarrow\quad
x^*=50.
\]

Đặt \(e_n=x_n-50\). Khi đó:

\[
\begin{aligned}
e_{n+1}
&=x_{n+1}-50\\
&=0{,}8x_n+10-50\\
&=0{,}8(x_n-50)\\
&=0{,}8e_n.
\end{aligned}
\]

Vì \(e_0=20-50=-30\), ta có

\[
e_n=-30(0{,}8)^n.
\]

Do đó,

\[
\boxed{x_n=50-30(0{,}8)^n.}
\]

Một vài giá trị đầu:

| \(n\) | \(x_n\) |
|---:|---:|
| 0 | 20 |
| 1 | 26 |
| 2 | 30,8 |
| 3 | 34,64 |
| 4 | 37,712 |

Vì \(0{,}8^n\to0\), lượng tài nguyên tiến dần đến 50. Mô hình này minh họa cách một truy hồi mô tả trạng thái qua thời gian và cách điểm cân bằng giúp giải thích hành vi dài hạn.

## 5. Truy hồi tuyến tính thuần nhất hệ số hằng

Một dạng quan trọng là truy hồi tuyến tính bậc \(k\):

\[
\boxed{
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
}
\]

trong đó \(c_1,\ldots,c_k\) là các hằng số và truy hồi được xét từ một chỉ số đủ lớn.

Ta tìm nghiệm bằng cách thử dạng lũy thừa:

\[
a_n=r^n.
\]

Thay vào truy hồi:

\[
r^n=c_1r^{n-1}+\cdots+c_kr^{n-k}.
\]

Nếu \(r\ne0\), chia cho \(r^{n-k}\):

\[
\boxed{
r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0.
}
\]

Phương trình này gọi là **phương trình đặc trưng**. Nghiệm của nó quyết định dạng nghiệm của truy hồi.

### 5.1. Các nghiệm đặc trưng phân biệt

Với truy hồi bậc \(k\), nếu phương trình đặc trưng có \(k\) nghiệm phân biệt \(r_1,\ldots,r_k\), nghiệm tổng quát có dạng:

\[
\boxed{
a_n=A_1r_1^n+\cdots+A_kr_k^n.
}
\]

Các hằng số \(A_i\) được xác định bằng các điều kiện đầu.

### 5.2. Nghiệm đặc trưng lặp

Nếu \(r\) là nghiệm bội \(m\) của phương trình đặc trưng, các thành phần nghiệm tương ứng có dạng:

\[
\boxed{
r^n,\ nr^n,\ n^2r^n,\ldots,n^{m-1}r^n.
}
\]

Ví dụ, nếu phương trình đặc trưng có nghiệm kép \(r\), nghiệm tổng quát của truy hồi bậc hai là

\[
a_n=(A+Bn)r^n.
\]

Việc nhân thêm đa thức theo \(n\) là cần thiết để tạo đủ nghiệm độc lập tuyến tính cho nghiệm lặp.

### 5.3. Cặp nghiệm phức liên hợp

Nếu truy hồi có hệ số thực và phương trình đặc trưng có cặp nghiệm phức liên hợp

\[
r_{1,2}=\rho e^{\pm i\theta},
\]

thì có thể viết thành nghiệm thực:

\[
\boxed{
a_n=\rho^n
\left(A\cos(n\theta)+B\sin(n\theta)\right).
}
\]

Thành phần \(\rho^n\) quyết định biên độ tăng hoặc giảm, còn sin và cos tạo dao động.

## 6. Ví dụ kinh điển: dãy Fibonacci

Dãy Fibonacci được định nghĩa:

\[
\boxed{
F_n=F_{n-1}+F_{n-2},\qquad n\ge2,
}
\]

với điều kiện đầu:

\[
F_0=0,\qquad F_1=1.
\]

Các số hạng đầu:

\[
0,\ 1,\ 1,\ 2,\ 3,\ 5,\ 8,\ 13,\ldots
\]

### 6.1. Giải bằng phương trình đặc trưng

Thử \(F_n=r^n\), ta có:

\[
r^n=r^{n-1}+r^{n-2}.
\]

Chia cho \(r^{n-2}\):

\[
r^2-r-1=0.
\]

Hai nghiệm:

\[
r_1=\frac{1+\sqrt5}{2},\qquad
r_2=\frac{1-\sqrt5}{2}.
\]

Vì hai nghiệm phân biệt, nghiệm tổng quát:

\[
F_n=Ar_1^n+Br_2^n.
\]

Dùng \(F_0=0\):

\[
A+B=0\quad\Longrightarrow\quad B=-A.
\]

Dùng \(F_1=1\):

\[
A(r_1-r_2)=1
\quad\Longrightarrow\quad
A=\frac1{\sqrt5}.
\]

Suy ra công thức Binet:

\[
\boxed{
F_n=\frac1{\sqrt5}
\left[
\left(\frac{1+\sqrt5}{2}\right)^n
-
\left(\frac{1-\sqrt5}{2}\right)^n
\right].
}
\]

Dù công thức có số vô tỉ, kết quả vẫn là số nguyên với mọi \(n\ge0\), vì nó bằng dãy được xác định bởi truy hồi nguyên và điều kiện đầu nguyên.

### 6.2. Tốc độ tăng trưởng

Ta có \(|r_2|<1\), nên \(r_2^n\to0\), trong khi \(r_1>1\). Vì vậy:

\[
F_n\sim\frac{r_1^n}{\sqrt5}.
\]

Do đó, dãy Fibonacci tăng theo cấp số nhân với cơ số xấp xỉ \(1{,}618\). Đây là ví dụ cho thấy nghiệm đặc trưng có mô-đun lớn nhất thường chi phối tốc độ tăng trưởng dài hạn.

## 7. Truy hồi tuyến tính không thuần nhất

Một truy hồi tuyến tính không thuần nhất có dạng:

\[
\boxed{
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}+g(n),
}
\]

trong đó \(g(n)\) là hàm đầu vào đã biết.

Nghiệm tổng quát thường được viết:

\[
\boxed{a_n=a_n^{(h)}+a_n^{(p)},}
\]

với:

- \(a_n^{(h)}\): nghiệm tổng quát của truy hồi thuần nhất tương ứng, khi đặt \(g(n)=0\).
- \(a_n^{(p)}\): một nghiệm riêng của truy hồi không thuần nhất.

Sau đó dùng điều kiện đầu để xác định các hằng số trong nghiệm thuần nhất.

### 7.1. Ví dụ: tổng chi phí tăng theo chỉ số vòng lặp

Giả sử chi phí tích lũy \(T(n)\) tăng thêm \(n\) đơn vị ở bước thứ \(n\):

\[
T(n)=T(n-1)+n,\qquad T(0)=0.
\]

Khai triển:

\[
T(n)=1+2+\cdots+n.
\]

Vì vậy:

\[
\boxed{T(n)=\frac{n(n+1)}2.}
\]

Kết quả có bậc tăng trưởng \(\Theta(n^2)\). Nếu \(T(n)\) biểu diễn số phép toán của một thuật toán, ta có thể kết luận thuật toán có chi phí bậc hai.

### 7.2. Phương pháp đoán nghiệm riêng

Với \(g(n)\) có dạng đơn giản, ta có thể đoán một nghiệm riêng rồi thay vào truy hồi để xác định hệ số.

Một số dạng thử thường dùng:

| Dạng \(g(n)\) | Dạng nghiệm riêng thường thử |
|---|---|
| Hằng số \(C\) | Hằng số \(A\) |
| Đa thức bậc \(d\) | Đa thức bậc \(d\) |
| \(q^n\) | \(Aq^n\) |
| Đa thức bậc \(d\) nhân \(q^n\) | \(q^n\) nhân đa thức bậc \(d\) |

Nếu dạng thử trùng với một thành phần của nghiệm thuần nhất, cần nhân thêm với \(n\) đủ số lần để tránh trùng. Đây là hiện tượng cộng hưởng (resonance).

Ví dụ, xét:

\[
a_n=2a_{n-1}+1,\qquad a_0=0.
\]

Nghiệm thuần nhất là \(A2^n\). Vì đầu vào \(g(n)=1\) là hằng số, thử nghiệm riêng \(C\):

\[
C=2C+1\quad\Longrightarrow\quad C=-1.
\]

Vậy nghiệm tổng quát là \(a_n=A2^n-1\). Dùng \(a_0=0\), ta có \(A=1\), nên:

\[
\boxed{a_n=2^n-1.}
\]

Nếu đầu vào là \(2^n\), dạng thử \(C2^n\) trùng với nghiệm thuần nhất; khi đó phải thử \(Cn2^n\) thay cho \(C2^n\).

## 8. Truy hồi mô tả thuật toán đệ quy

Nhiều thuật toán được định nghĩa bằng cách gọi lại chính nó trên đầu vào nhỏ hơn. Thời gian chạy \(T(n)\) thường thỏa mãn một truy hồi.

### 8.1. Thuật toán giảm kích thước một đơn vị

Giả sử một thuật toán xử lý đầu vào kích thước \(n\), sau đó gọi một lần cùng thuật toán với kích thước \(n-1\), và thực hiện thêm \(cn\) phép toán:

\[
T(n)=T(n-1)+cn,\qquad T(1)=d.
\]

Khai triển:

\[
T(n)=d+c(2+3+\cdots+n)
\]

nếu \(T(1)=d\) và quy ước chi phí mỗi bước từ 2 đến \(n\). Do tổng số nguyên đầu tiên có bậc \(n^2\), ta có:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Nếu chi phí bổ sung mỗi bước chỉ là hằng số \(c\), truy hồi sẽ là \(T(n)=T(n-1)+c\), cho \(T(n)=\Theta(n)\).

### 8.2. Thuật toán chia đôi

Giả sử thuật toán chia đầu vào thành hai bài toán con, mỗi bài toán có kích thước khoảng \(n/2\), rồi cần thêm \(cn\) phép toán để kết hợp kết quả:

\[
\boxed{T(n)=2T(n/2)+cn,\qquad T(1)=d.}
\]

Ở mỗi tầng của cây đệ quy, tổng kích thước công việc phụ là khoảng \(cn\). Số tầng xấp xỉ \(\log_2 n\), nên tổng chi phí là

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Đây là dạng truy hồi thường gặp ở các thuật toán chia để trị như Merge Sort.

### 8.3. Thuật toán chỉ tạo một bài toán con bằng nửa kích thước

Xét:

\[
T(n)=T(n/2)+c,\qquad T(1)=d.
\]

Sau \(k\) bước, kích thước còn khoảng \(n/2^k\). Dừng khi \(n/2^k\le1\), tức \(k\approx\log_2n\). Mỗi bước tốn hằng số \(c\), nên:

\[
\boxed{T(n)=\Theta(\log n).}
\]

Các ví dụ cho thấy cách chia bài toán con và chi phí kết hợp quyết định dạng tăng trưởng của thuật toán.

## 9. Cây đệ quy và định lý Master

Với truy hồi chia để trị dạng:

\[
\boxed{T(n)=aT(n/b)+f(n),}
\]

trong đó \(a\ge1\), \(b>1\), ta có thể dùng cây đệ quy hoặc định lý Master để ước lượng tốc độ tăng trưởng.

- \(a\): số bài toán con ở mỗi lần chia.
- \(n/b\): kích thước mỗi bài toán con.
- \(f(n)\): chi phí chia, kết hợp hoặc xử lý ngoài lời gọi đệ quy.

Đặt:

\[
p=\log_b a.
\]

Giá trị \(n^p\) mô tả tổng quy mô lá theo cây đệ quy cân bằng.

Với \(f(n)\) không âm và điều kiện chính quy phù hợp, định lý Master có ba trường hợp cơ bản:

**Trường hợp 1: chi phí ngoài đệ quy nhỏ hơn**

Nếu tồn tại \(\varepsilon>0\) sao cho

\[
f(n)=O(n^{p-\varepsilon}),
\]

thì

\[
\boxed{T(n)=\Theta(n^p).}
\]

Chi phí ở các lá chi phối.

**Trường hợp 2: chi phí cùng bậc**

Nếu

\[
f(n)=\Theta(n^p\log^k n),\qquad k\ge0,
\]

thì

\[
\boxed{T(n)=\Theta(n^p\log^{k+1}n).}
\]

Mỗi tầng có chi phí cùng bậc và số tầng tỷ lệ với \(\log n\).

**Trường hợp 3: chi phí ngoài đệ quy lớn hơn**

Nếu tồn tại \(\varepsilon>0\) sao cho

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

và điều kiện chính quy

\[
a f(n/b)\le c f(n)
\]

đúng với một hằng số \(c<1\) khi \(n\) đủ lớn, thì

\[
\boxed{T(n)=\Theta(f(n)).}
\]

Chi phí ở tầng trên chi phối tổng.

Định lý Master áp dụng cho dạng truy hồi chia đều nêu trên và cần thỏa các giả thiết tương ứng. Không nên áp dụng máy móc cho truy hồi có kích thước con không đều, số bài toán con thay đổi tùy dữ liệu hoặc hàm chi phí không thỏa điều kiện.

### 9.1. Ví dụ áp dụng

Với

\[
T(n)=2T(n/2)+n,
\]

ta có \(a=2,b=2\), nên \(p=\log_2 2=1\). Vì \(f(n)=n=\Theta(n^p)\), thuộc trường hợp 2 với \(k=0\):

\[
T(n)=\Theta(n\log n).
\]

Với

\[
T(n)=2T(n/2)+1,
\]

ta vẫn có \(p=1\), nhưng \(f(n)=1=O(n^{1-\varepsilon})\) với một \(\varepsilon>0\). Thuộc trường hợp 1:

\[
T(n)=\Theta(n).
\]

Với

\[
T(n)=T(n/2)+n,
\]

ta có \(a=1,b=2\), \(p=\log_2 1=0\), còn \(f(n)=n\) lớn hơn \(n^0\) theo một lũy thừa dương và thỏa điều kiện chính quy. Vì vậy:

\[
T(n)=\Theta(n).
\]

## 10. Kiểm chứng một công thức truy hồi

Sau khi tìm được công thức tường minh, cần kiểm tra nó có thực sự thỏa mãn truy hồi và điều kiện đầu hay không.

Một cách chứng minh phổ biến là **quy nạp toán học**:

1. **Cơ sở:** kiểm tra công thức đúng tại các chỉ số đầu đã cho.
2. **Giả thiết quy nạp:** giả sử công thức đúng cho những chỉ số trước cần dùng.
3. **Bước quy nạp:** thay giả thiết vào quan hệ truy hồi và chứng minh công thức đúng ở chỉ số tiếp theo.

Ví dụ, với

\[
a_n=a_{n-1}+2n-1,\qquad a_0=0,
\]

ta đoán:

\[
a_n=n^2.
\]

Kiểm tra cơ sở \(n=0\): \(a_0=0=0^2\).

Giả sử \(a_{n-1}=(n-1)^2\). Khi đó:

\[
\begin{aligned}
a_n
&=a_{n-1}+2n-1\\
&=(n-1)^2+2n-1\\
&=n^2.
\end{aligned}
\]

Vậy công thức \(a_n=n^2\) đúng với mọi \(n\ge0\).

Kiểm chứng bằng quy nạp đặc biệt hữu ích khi một công thức được đoán từ vài số hạng đầu hoặc được tìm bằng cách khai triển.

## 11. So sánh công thức tường minh và dạng tiệm cận

Không phải lúc nào cũng cần công thức chính xác. Trong phân tích thuật toán, ta thường quan tâm tốc độ tăng trưởng khi \(n\) lớn.

Ví dụ:

\[
T(n)=3n^2+5n+7.
\]

Công thức chính xác giữ cả hệ số và hạng bậc thấp. Nhưng khi phân tích tiệm cận:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Tương tự, nếu truy hồi cho kết quả:

\[
T(n)=2^n-1,
\]

thì \(T(n)=\Theta(2^n)\).

Cần phân biệt:

- **Công thức tường minh:** cho giá trị cụ thể của dãy theo \(n\).
- **Ký hiệu tiệm cận:** mô tả tốc độ tăng trưởng bỏ qua hệ số không đổi và hạng bậc thấp.
- **Giá trị xấp xỉ:** gần đúng về số học trong một miền \(n\) cụ thể.

Một truy hồi có thể được giải chính xác, nhưng với bài toán thuật toán lớn, kết quả \(\Theta\) thường đủ để so sánh quy mô.

## 12. Các lỗi thường gặp khi lập và giải truy hồi

- **Thiếu điều kiện đầu:** cùng một quy tắc có thể sinh ra nhiều dãy nếu chưa xác định đủ giá trị ban đầu.
- **Sai chỉ số:** nhầm \(a_0\) với \(a_1\), hoặc dùng \(T(n-1)\) trong khi bài toán giảm kích thước khác.
- **Thiếu số hạng:** mô hình bậc hai nhưng chỉ cung cấp một điều kiện đầu.
- **Nhầm trạng thái với chi phí:** số phần tử còn lại và số phép toán đã thực hiện là hai đại lượng khác nhau, có thể cần hai truy hồi riêng.
- **Bỏ qua chi phí ngoài lời gọi đệ quy:** khi lập truy hồi thời gian chạy, phải tính cả thao tác chia, kết hợp và xử lý hiện tại.
- **Dùng phương trình đặc trưng cho truy hồi phi tuyến:** phương pháp nghiệm đặc trưng ở bài này áp dụng cho truy hồi tuyến tính hệ số hằng.
- **Quên nghiệm lặp:** nghiệm đặc trưng bội \(m\) cần các thành phần \(n^jr^n\), không chỉ \(r^n\).
- **Áp dụng định lý Master sai dạng:** cần kiểm tra đúng số bài toán con, kích thước con, hàm \(f(n)\) và điều kiện chính quy.
- **Chỉ kiểm tra vài số hạng:** khớp với một số giá trị đầu không chứng minh công thức đúng cho mọi \(n\).
- **Đồng nhất công thức chính xác với bậc tiệm cận:** \(\Theta(n^2)\) không có nghĩa hàm bằng đúng \(n^2\).

## 13. Quy trình giải một bài toán truy hồi

Khi gặp một quá trình rời rạc hoặc thuật toán đệ quy, hãy làm theo trình tự:

1. Viết bằng lời trạng thái đang được theo dõi và ý nghĩa của chỉ số \(n\).
2. Xác định trạng thái hiện tại phụ thuộc vào những trạng thái trước nào.
3. Lập quan hệ truy hồi, ghi rõ miền chỉ số.
4. Xác định đủ điều kiện đầu từ tình huống ban đầu.
5. Nhận dạng loại truy hồi:
   - Bậc một có thể khai triển hoặc tìm điểm bất động.
   - Tuyến tính hệ số hằng có thể dùng phương trình đặc trưng.
   - Không thuần nhất cần tìm nghiệm riêng.
   - Chia để trị có thể dùng cây đệ quy hoặc định lý Master.
6. Giải ra công thức tường minh hoặc dạng tiệm cận.
7. Kiểm tra cơ sở và bước truy hồi.
8. Diễn giải kết quả theo đơn vị và ý nghĩa thực tế.
9. Kiểm tra các giả thiết: kích thước đầu vào, tính nguyên, giới hạn tài nguyên, trường hợp dừng và chi phí mỗi bước.

Với mô hình thực tế, công thức toán học chỉ có ý nghĩa khi trạng thái, điều kiện đầu và quy tắc chuyển phản ánh đúng quá trình đang mô tả.

## 14. Bài tập tự kiểm tra

**Bài 1.** Một dãy thỏa mãn

\[
a_n=a_{n-1}+4,\qquad a_0=3.
\]

Tìm công thức tường minh và tính \(a_{10}\).

**Bài 2.** Giải truy hồi

\[
a_n=2a_{n-1}+3,\qquad a_0=1.
\]

**Bài 3.** Giải truy hồi Fibonacci

\[
F_n=F_{n-1}+F_{n-2},\qquad F_0=0,\quad F_1=1
\]

bằng phương trình đặc trưng. Nêu tốc độ tăng trưởng tiệm cận.

**Bài 4.** Một thuật toán có truy hồi

\[
T(n)=T(n-1)+5n,\qquad T(1)=2.
\]

Dùng khai triển tổng để xác định bậc tăng trưởng.

**Bài 5.** Một thuật toán chia đầu vào thành hai phần bằng nhau, giải đệ quy cả hai phần và cần thêm \(n\) phép toán để kết hợp. Viết truy hồi và xác định bậc tăng trưởng.

**Bài 6.** Với

\[
a_n=2a_{n-1}-a_{n-2},\qquad a_0=1,\quad a_1=3,
\]

lập phương trình đặc trưng và tìm công thức tường minh.

**Bài 7.** Một hàng đợi có \(q_n\) công việc ở đầu chu kỳ \(n\), nhận thêm \(u_n\) công việc và xử lý \(v_n\) công việc trong chu kỳ. Viết truy hồi phù hợp và nêu một điều kiện cần lưu ý để số công việc không âm.

**Bài 8.** Khi dùng định lý Master cho

\[
T(n)=4T(n/2)+n^2,
\]

hãy xác định \(a,b,p\), trường hợp áp dụng và kết quả tiệm cận.

**Đáp án kiểm tra:**

- Bài 1:

\[
a_n=3+4n,\qquad a_{10}=43.
\]

- Bài 2: Truy hồi có nghiệm thuần nhất \(A2^n\). Thử nghiệm riêng hằng số \(C\):
  \[
  C=2C+3\Rightarrow C=-3.
  \]
  Dùng \(a_0=1\), ta có \(A-3=1\), nên \(A=4\). Vậy
  \[
  \boxed{a_n=4\cdot2^n-3.}
  \]

- Bài 3: Phương trình đặc trưng \(r^2-r-1=0\), có hai nghiệm \((1\pm\sqrt5)/2\). Công thức:
  \[
  F_n=\frac1{\sqrt5}
  \left[
  \left(\frac{1+\sqrt5}{2}\right)^n
  -
  \left(\frac{1-\sqrt5}{2}\right)^n
  \right].
  \]
  Do đó \(F_n=\Theta(\varphi^n)\), với \(\varphi=(1+\sqrt5)/2\).

- Bài 4:

\[
T(n)=2+5\sum_{k=2}^{n}k
=2+5\left(\frac{n(n+1)}2-1\right).
\]

Vì vậy \(T(n)=\Theta(n^2)\).

- Bài 5:

\[
T(n)=2T(n/2)+n.
\]

Theo định lý Master, \(a=2,b=2\), nên \(p=\log_2 2=1\). Ta có \(f(n)=n=\Theta(n^p)\), thuộc trường hợp 2, do đó

\[
T(n)=\Theta(n\log n).
\]

- Bài 6: Phương trình đặc trưng:
  \[
  r^2-2r+1=(r-1)^2=0.
  \]
  Nghiệm kép \(r=1\) nên \(a_n=A+Bn\). Từ \(a_0=1\), \(A=1\); từ \(a_1=3\), \(B=2\). Vậy
  \[
  \boxed{a_n=1+2n.}
  \]

- Bài 7: Truy hồi cơ bản:
  \[
  q_{n+1}=q_n+u_n-v_n.
  \]
  Cần bảo đảm \(v_n\le q_n+u_n\) nếu công việc mới được nhận trước khi xử lý; nếu xử lý trước khi nhận, điều kiện và thứ tự cập nhật cần mô hình hóa khác. Trong mọi trường hợp, hàng đợi không thể có số công việc âm.

- Bài 8: \(a=4,b=2\), nên \(p=\log_2 4=2\). Vì \(f(n)=n^2=\Theta(n^p)\), thuộc trường hợp 2 với \(k=0\). Kết quả:
  \[
  \boxed{T(n)=\Theta(n^2\log n).}
  \]

Quan hệ truy hồi biến một quá trình rời rạc thành quy tắc toán học có thể phân tích. Điều kiện đầu xác định trạng thái xuất phát; phương pháp khai triển, phương trình đặc trưng và cây đệ quy giúp tìm công thức hoặc tốc độ tăng trưởng. Khi áp dụng vào thuật toán và hệ thống, cần kiểm tra cả mô hình, điều kiện dừng lẫn ý nghĩa thực tế của từng biến để bảo đảm kết quả giải phản ánh đúng quá trình ban đầu.
