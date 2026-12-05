# Thừa số logarit và các phiên bản mở rộng của Master

Định lý Master là công cụ quen thuộc để giải các hệ thức truy hồi chia để trị có dạng:

\[
T(n)=aT(n/b)+f(n).
\]

Khi \(f(n)\) là một hàm đa thức, việc so sánh \(f(n)\) với \(n^{\log_b a}\) thường đủ để xác định bậc tăng trưởng của \(T(n)\). Tuy nhiên, nhiều thuật toán có chi phí ở mỗi mức đệ quy chứa thêm thừa số logarit, chẳng hạn \(n\log n\), \(n/\log n\) hoặc \(n/(\log n)^2\). Những hàm này có thể nằm rất gần ngưỡng cân bằng giữa công việc ở nút gốc và tổng công việc ở các lá.

Phiên bản mở rộng của Master xử lý chính xác các trường hợp đó. Đặc biệt, khi:

\[
f(n)=\Theta\left(n^c(\log n)^k\right),
\qquad c=\log_b a,
\]

kết quả phụ thuộc vào \(k\):

- Nếu \(k>-1\), tổng công việc qua các mức tạo thêm một thừa số \(\log n\).
- Nếu \(k=-1\), tổng tạo ra \(\log\log n\).
- Nếu \(k<-1\), tổng các mức hội tụ và chi phí có bậc \(\Theta(n^c)\).

Ngưỡng \(-1\) xuất hiện từ tổng điều hòa tổng quát \(\sum j^k\), chứ không phải từ một quy tắc ghi nhớ tùy ý. Bài học này xây dựng kết quả bằng cây đệ quy, mở rộng cho \(f(n)=\Theta(n^d(\log n)^k)\), trình bày các ví dụ, điều kiện áp dụng và những tình huống cần dùng công cụ mạnh hơn Master.

Bài học thuộc chương **Master và mở rộng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi giải hệ thức truy hồi, cần nêu rõ kích thước đầu vào, chi phí ngoài lời gọi đệ quy, điều kiện cơ sở và giả định về tính cân bằng của các bài toán con. Không có ghi chú bổ sung cho bài học này.

## 1. Hệ thức truy hồi chia để trị

Một thuật toán chia để trị thường thực hiện ba hoạt động:

1. Chia bài toán kích thước \(n\) thành các bài toán con nhỏ hơn.
2. Giải từng bài toán con bằng đệ quy.
3. Kết hợp kết quả và thực hiện công việc ngoài lời gọi đệ quy.

Nếu có \(a\) bài toán con, mỗi bài toán có kích thước xấp xỉ \(n/b\), và công việc chia/kết hợp là \(f(n)\), ta có:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a\ge1\), \(b>1\).

Điều kiện cơ sở thường là:

\[
T(n)=\Theta(1)\quad\text{khi }n\le n_0,
\]

với \(n_0\) là một hằng số đủ nhỏ.

### 1.1. Ý nghĩa của từng thành phần

- \(a\): số bài toán con ở mỗi lời gọi.
- \(b\): hệ số giảm kích thước của mỗi bài toán con.
- \(T(n/b)\): chi phí xử lý một bài toán con.
- \(f(n)\): tổng chi phí tại nút hiện tại, không bao gồm các lời gọi đệ quy.

Ví dụ, Merge Sort chia mảng thành hai nửa, sắp xếp mỗi nửa và trộn hai kết quả:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Nhân hai ma trận theo cách chia khối có thể tạo bảy bài toán con kích thước \(n/2\), cùng chi phí kết hợp tuyến tính theo số phần tử:

\[
T(n)=7T(n/2)+\Theta(n^2).
\]

### 1.2. Độ sâu của cây đệ quy

Sau \(i\) mức, kích thước mỗi bài toán con xấp xỉ:

\[
\frac{n}{b^i}.
\]

Dừng khi kích thước đạt hằng số:

\[
\frac{n}{b^h}=\Theta(1).
\]

Suy ra:

\[
h=\Theta(\log_b n).
\]

Vì vậy, cây đệ quy có khoảng \(\log_b n\) mức trước khi chạm điều kiện cơ sở.

### 1.3. Tổng công việc ở các lá

Số lá là:

\[
a^h
=
a^{\log_b n}
=
n^{\log_b a}.
\]

Đặt:

\[
c=\log_b a.
\]

Khi mỗi lá tốn \(\Theta(1)\), tổng chi phí ở lá là:

\[
\Theta(n^c).
\]

Đại lượng \(n^c\) là chuẩn để so sánh với chi phí ngoài đệ quy \(f(n)\).

## 2. Định lý Master cổ điển

Xét:

\[
T(n)=aT(n/b)+f(n),
\qquad c=\log_b a.
\]

Dạng Master cổ điển thường được trình bày qua ba trường hợp.

### 2.1. Trường hợp 1: chi phí ngoài đệ quy nhỏ hơn

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{c-\varepsilon}),
\]

thì:

\[
T(n)=\Theta(n^c).
\]

Tổng chi phí ở các lá chi phối.

### 2.2. Trường hợp 2: hai thành phần cân bằng

Nếu:

\[
f(n)=\Theta(n^c),
\]

thì mỗi mức của cây có tổng công việc cùng bậc \(\Theta(n^c)\). Có \(\Theta(\log n)\) mức, nên:

\[
T(n)=\Theta(n^c\log n).
\]

### 2.3. Trường hợp 3: chi phí ngoài đệ quy lớn hơn

Nếu tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{c+\varepsilon}),
\]

và điều kiện đều đặn (regularity condition) được thỏa, chẳng hạn tồn tại \(q<1\) sao cho:

\[
a f(n/b)\le q f(n)
\]

với mọi \(n\) đủ lớn, thì:

\[
T(n)=\Theta(f(n)).
\]

Chi phí ở các mức trên của cây giảm theo cấp số nhân, nên nút gốc chi phối.

### 2.4. Vì sao dạng cổ điển chưa đủ?

Dạng cổ điển thường được áp dụng trực tiếp khi \(f(n)\) là một lũy thừa của \(n\), hoặc bằng lũy thừa đó nhân một logarit không âm theo phiên bản giáo trình.

Nhưng các hàm như:

\[
n\log n,\quad
\frac{n}{\log n},\quad
\frac{n}{(\log n)^2}
\]

đều nằm sát \(n\) về bậc đa thức. Không thể chỉ nói chúng lớn hơn hay nhỏ hơn \(n\) rồi bỏ qua tổng đóng góp qua \(\Theta(\log n)\) mức.

Phiên bản mở rộng giải quyết chính xác vùng biên này.

## 3. Chuẩn so sánh \(n^c\)

Trong truy hồi:

\[
T(n)=aT(n/b)+f(n),
\]

đặt \(c=\log_b a\). Khi đó:

\[
a=b^c.
\]

Ở mức \(i\), có \(a^i\) bài toán con, mỗi bài toán có kích thước \(n/b^i\). Tổng công việc ngoài đệ quy tại mức đó là:

\[
W_i=a^i f(n/b^i).
\]

Nếu:

\[
f(n)=n^d(\log n)^k,
\]

thì:

\[
W_i
=
a^i
\left(\frac{n}{b^i}\right)^d
\left(\log\frac{n}{b^i}\right)^k.
\]

Thu gọn phần đa thức:

\[
W_i
=
n^d\left(\frac{a}{b^d}\right)^i
\left(\log\frac{n}{b^i}\right)^k.
\]

Do \(a=b^c\):

\[
\frac{a}{b^d}=b^{c-d}.
\]

Dấu của \(c-d\) quyết định xu hướng của phần đa thức theo mức:

- \(d<c\): công việc mỗi mức tăng về phía lá.
- \(d>c\): công việc mỗi mức giảm khi đi xuống cây.
- \(d=c\): phần đa thức triệt tiêu; thừa số logarit quyết định tổng.

Đây là cơ sở của phiên bản mở rộng.

## 4. Master mở rộng cho \(n^d(\log n)^k\)

Xét truy hồi:

\[
T(n)=aT(n/b)+\Theta\left(n^d(\log n)^k\right),
\]

với \(a\ge1\), \(b>1\), \(d\) là hằng số và \(k\) là hằng số thực. Đặt:

\[
c=\log_b a.
\]

Giả sử chi phí không âm, điều kiện cơ sở là hằng số, kích thước các bài toán con giảm đều và các điều kiện thông thường của truy hồi chia để trị được thỏa.

Kết quả tổng quát:

\[
T(n)=
\begin{cases}
\Theta(n^c),&d<c,\\[4pt]
\Theta(n^d(\log n)^k),&d>c,\\[4pt]
\Theta(n^c(\log n)^{k+1}),&d=c,\ k>-1,\\[4pt]
\Theta(n^c\log\log n),&d=c,\ k=-1,\\[4pt]
\Theta(n^c),&d=c,\ k<-1.
\end{cases}
\]

Ở trường hợp \(d>c\), họ hàm \(n^d(\log n)^k\) thỏa điều kiện regularity với \(n\) đủ lớn. Với các hàm tổng quát khác, vẫn phải kiểm tra điều kiện này.

### 4.1. Trường hợp \(d<c\)

Chi phí ngoài đệ quy nhỏ hơn \(n^c\) theo một khoảng cách đa thức. Dù có nhân với một lũy thừa logarit cố định, khoảng cách đa thức vẫn chi phối.

Tổng công việc ở lá là \(\Theta(n^c)\), nên:

\[
T(n)=\Theta(n^c).
\]

### 4.2. Trường hợp \(d>c\)

Chi phí ở gốc là:

\[
f(n)=\Theta(n^d(\log n)^k).
\]

Khi đi xuống một mức, phần đa thức giảm xấp xỉ theo tỷ số:

\[
\frac{a}{b^d}=b^{c-d}<1.
\]

Thừa số logarit không làm thay đổi việc giảm theo cấp số nhân vì \(d-c\) là một hằng số dương. Tổng các mức do đó cùng bậc với mức gốc:

\[
T(n)=\Theta(n^d(\log n)^k).
\]

### 4.3. Trường hợp tới hạn \(d=c\)

Khi \(d=c\):

\[
\frac{a}{b^d}=1.
\]

Phần đa thức của tổng công việc mỗi mức không tăng cũng không giảm theo cấp số nhân. Ta cần cộng các thừa số logarit qua tất cả mức.

Đây là trường hợp có ba kết quả khác nhau tùy \(k\).

## 5. Chứng minh trường hợp tới hạn bằng cây đệ quy

Giả sử:

\[
T(n)=aT(n/b)+\Theta(n^c(\log n)^k),
\qquad c=\log_b a.
\]

Chiều cao cây là:

\[
h=\Theta(\log n).
\]

Ở mức \(i\), tổng công việc là:

\[
W_i
=
a^i
\left(\frac{n}{b^i}\right)^c
\left(\log\frac{n}{b^i}\right)^k.
\]

Vì \(a=b^c\):

\[
a^i\left(\frac{n}{b^i}\right)^c
=
b^{ci}\frac{n^c}{b^{ci}}
=
n^c.
\]

Do đó:

\[
W_i
=
\Theta\left(
n^c\left(\log\frac{n}{b^i}\right)^k
\right).
\]

Đặt \(j=h-i\), tức số mức còn lại đến lá. Khi đó kích thước bài toán tại mức \(i\) có bậc \(b^j\), nên logarit của kích thước có bậc \(j+1\). Vì vậy:

\[
W_i=\Theta(n^c(j+1)^k).
\]

Cộng qua mọi mức:

\[
T(n)
=
\Theta\left(
n^c\sum_{j=0}^{h}(j+1)^k
\right)
+
\Theta(n^c).
\]

Vì \(h=\Theta(\log n)\), kết quả phụ thuộc vào tổng:

\[
\sum_{j=1}^{h}j^k.
\]

### 5.1. Khi \(k>-1\)

Tổng lũy thừa có bậc:

\[
\sum_{j=1}^{h}j^k
=
\Theta(h^{k+1}).
\]

Thay \(h=\Theta(\log n)\):

\[
T(n)=\Theta(n^c(\log n)^{k+1}).
\]

### 5.2. Khi \(k=-1\)

Tổng trở thành tổng điều hòa:

\[
\sum_{j=1}^{h}\frac1j
=
\Theta(\log h).
\]

Do \(h=\Theta(\log n)\):

\[
T(n)=\Theta(n^c\log\log n).
\]

### 5.3. Khi \(k<-1\)

Chuỗi:

\[
\sum_{j=1}^{\infty}j^k
\]

hội tụ. Tổng công việc qua các mức là \(\Theta(n^c)\), cùng bậc với chi phí ở lá:

\[
T(n)=\Theta(n^c).
\]

Ngưỡng \(k=-1\) vì thế xuất phát trực tiếp từ tính hội tụ của chuỗi lũy thừa.

## 6. Ví dụ: \(n\log n\) tại ngưỡng cân bằng

Xét:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

Ta có:

\[
a=2,\quad b=2,\quad c=\log_2 2=1.
\]

Ở đây \(d=1=c\), \(k=1\). Vì \(k>-1\):

\[
T(n)=\Theta(n(\log n)^2).
\]

### 6.1. Nhìn qua cây đệ quy

Ở mức gốc, công việc là:

\[
\Theta(n\log n).
\]

Ở mức tiếp theo, có hai bài toán kích thước \(n/2\), tổng công việc:

\[
2\cdot\Theta\left(\frac n2\log\frac n2\right)
=
\Theta(n(\log n-1)).
\]

Mỗi mức giảm logarit một lượng hằng số, nhưng có \(\Theta(\log n)\) mức. Tổng gần như:

\[
n\left(\log n+(\log n-1)+\cdots+1\right)
=
\Theta(n(\log n)^2).
\]

### 6.2. So với Merge Sort

Merge Sort có:

\[
T(n)=2T(n/2)+\Theta(n)
=
\Theta(n\log n).
\]

Nếu chi phí kết hợp tại mỗi lời gọi tăng từ \(n\) thành \(n\log n\), tổng thời gian tăng thêm một thừa số logarit:

\[
\Theta(n\log n)
\longrightarrow
\Theta(n\log^2 n).
\]

## 7. Ví dụ: \(n/\log n\) tại ngưỡng cân bằng

Xét:

\[
T(n)=2T(n/2)+\Theta\left(\frac n{\log n}\right).
\]

Ta có \(c=1\), \(d=1\), \(k=-1\).

Áp dụng trường hợp tới hạn \(k=-1\):

\[
\boxed{T(n)=\Theta(n\log\log n)}.
\]

### 7.1. Giải thích bằng cây

Ở mức cách lá \(j\) tầng, tổng công việc có bậc:

\[
\Theta\left(\frac{n}{j+1}\right).
\]

Cộng qua các mức:

\[
n\sum_{j=1}^{\Theta(\log n)}\frac1j
=
\Theta(n\log\log n).
\]

Đây là ví dụ điển hình cho thấy không thể bỏ qua logarit ở mẫu.

### 7.2. Phân biệt với \(n\)

Hai hàm:

\[
n,\qquad \frac n{\log n}
\]

có cùng số mũ đa thức là 1, nhưng khi lặp qua \(\Theta(\log n)\) mức, tổng của hàm thứ hai chỉ tăng thêm \(\log\log n\), còn tổng của hàm thứ nhất tăng thêm \(\log n\).

## 8. Ví dụ: \(n/(\log n)^2\) tại ngưỡng cân bằng

Xét:

\[
T(n)=2T(n/2)+\Theta\left(\frac n{(\log n)^2}\right).
\]

Ở đây \(c=d=1\), \(k=-2<-1\).

Do:

\[
\sum_{j=1}^{\infty}\frac1{j^2}
\]

hội tụ, tổng chi phí các mức không vượt quá một hằng số nhân với \(n\). Chi phí lá cũng là \(\Theta(n)\).

Vì vậy:

\[
\boxed{T(n)=\Theta(n)}.
\]

Mặc dù mỗi nút có chi phí \(n/(\log n)^2\), các lá vẫn giữ vai trò quyết định tổng bậc.

## 9. Ví dụ: thừa số logarit dương lớn hơn ngưỡng

Xét:

\[
T(n)=2T(n/2)+\Theta(n\log^3 n).
\]

Ta có \(c=d=1\), \(k=3\). Vì \(k>-1\):

\[
T(n)=\Theta(n\log^4 n).
\]

Quy tắc trong trường hợp tới hạn là tăng số mũ logarit thêm một:

\[
(\log n)^k
\longrightarrow
(\log n)^{k+1}.
\]

## 10. Ví dụ: chi phí ngoài đệ quy lớn hơn chuẩn

Xét:

\[
T(n)=2T(n/2)+\Theta(n^2\log n).
\]

Ta có:

\[
c=1,\qquad d=2.
\]

Vì \(d>c\), chi phí ở gốc chi phối:

\[
T(n)=\Theta(n^2\log n).
\]

Có thể kiểm tra regularity:

\[
\frac{a f(n/2)}{f(n)}
=
\frac{2\cdot (n/2)^2\log(n/2)}
{n^2\log n}
=
\frac12\cdot\frac{\log(n/2)}{\log n}
\longrightarrow\frac12<1.
\]

Vì tỷ số tiến tới một hằng số nhỏ hơn 1, điều kiện đều đặn được thỏa với \(n\) đủ lớn.

## 11. Ví dụ: chi phí ngoài đệ quy nhỏ hơn chuẩn

Xét:

\[
T(n)=2T(n/2)+\Theta(\sqrt n\log^5 n).
\]

Ta có \(c=1\), \(d=1/2<c\). Khoảng cách đa thức giữa \(n^{1/2}\) và \(n\) lớn hơn bất kỳ thừa số logarit cố định nào.

Vì vậy:

\[
T(n)=\Theta(n).
\]

Các lá chi phối dù chi phí ở mỗi nút không phải hằng số.

## 12. Ví dụ: số bài toán con không phải lũy thừa của \(b\)

Xét:

\[
T(n)=3T(n/2)+\Theta(n\log n).
\]

Ta có:

\[
c=\log_2 3\approx1.585.
\]

Chi phí ngoài đệ quy có \(d=1<c\). Vì vậy:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

Thừa số \(\log n\) không đủ bù khoảng cách đa thức giữa \(n\) và \(n^{1.585}\).

Ví dụ này nhắc rằng phải tính \(c=\log_b a\) trước, không được mặc định chuẩn luôn là \(n\).

## 13. Cách nhìn qua tổng và tích phân

Phiên bản mở rộng có thể được hiểu qua tổng:

\[
\sum_{j=1}^{\log n}j^k.
\]

Tổng này có thể ước lượng bằng tích phân:

\[
\int_1^{\log n}x^k\,dx.
\]

Nếu \(k\ne-1\):

\[
\int x^k\,dx=\frac{x^{k+1}}{k+1}.
\]

Nếu \(k=-1\):

\[
\int\frac1x\,dx=\log x.
\]

Do đó:

- \(k>-1\): tích phân tăng như \((\log n)^{k+1}\).
- \(k=-1\): tích phân tăng như \(\log\log n\).
- \(k<-1\): tích phân hội tụ về một hằng số khi cận trên tiến ra vô hạn.

Phương pháp tích phân là cách giải thích trực quan; khi cần chứng minh chặt, dùng so sánh tổng–tích phân với hàm dương và đơn điệu thích hợp.

## 14. Mở rộng với \(\log\log n\)

Một số hàm chi phí chứa thêm logarit lặp:

\[
f(n)=\Theta\left(
n^c(\log n)^k(\log\log n)^q
\right).
\]

Tại ngưỡng \(d=c\), công việc mỗi mức cách lá \(j\) tầng có bậc:

\[
n^c j^k(\log j)^q
\]

với \(j\) đủ lớn.

Tổng cần xét là:

\[
n^c\sum_{j=2}^{\Theta(\log n)}j^k(\log j)^q.
\]

Một số kết quả hữu ích:

- Nếu \(k>-1\), tổng có bậc \((\log n)^{k+1}(\log\log n)^q\).
- Nếu \(k=-1\) và \(q>-1\), tổng có bậc \((\log\log n)^{q+1}\).
- Nếu \(k=-1\) và \(q=-1\), tổng có bậc \(\log\log\log n\).
- Nếu \(k=-1\) và \(q<-1\), tổng hội tụ.
- Nếu \(k<-1\), tổng hội tụ với mọi \(q\) cố định.

Vì vậy, với \(k=-1,q>-1\):

\[
T(n)=
\Theta\left(n^c(\log\log n)^{q+1}\right).
\]

Với \(k=-1,q=-1\):

\[
T(n)=\Theta(n^c\log\log\log n).
\]

Với \(k=-1,q<-1\) hoặc \(k<-1\):

\[
T(n)=\Theta(n^c).
\]

Các công thức này là phiên bản tiếp theo của cùng nguyên lý tổng ở các mức. Khi có nhiều tầng logarit hoặc hàm biến thiên chậm phức tạp, nên kiểm tra trực tiếp tổng/integral thay vì cố áp một trường hợp Master cổ điển.

## 15. Nhiều hạng chi phí ngoài đệ quy

Một số truy hồi có:

\[
T(n)=aT(n/b)+f_1(n)+f_2(n).
\]

Nếu các hàm không âm, có thể gộp thành:

\[
f(n)=f_1(n)+f_2(n).
\]

Hạng có tốc độ tăng lớn hơn thường chi phối tổng, nhưng ở các hạng cùng số mũ đa thức, logarit quyết định thứ tự.

Ví dụ:

\[
f(n)=n\log n+n(\log n)^{1/2}+n.
\]

Hạng đầu lớn nhất, nên:

\[
f(n)=\Theta(n\log n).
\]

Nếu:

\[
f(n)=\frac n{\log n}+\frac n{(\log n)^2},
\]

hạng đầu lớn hơn, do đó:

\[
f(n)=\Theta(n/\log n).
\]

Sau khi rút gọn \(f(n)\), áp dụng phiên bản Master tương ứng.

## 16. Điều kiện regularity và các giả định

Không phải mọi hàm \(f(n)\) đều có thể đưa vào ba trường hợp mở rộng một cách máy móc.

### 16.1. Điều kiện cơ sở

Cần xác định:

\[
T(n)=\Theta(1)
\]

cho \(n\) nhỏ hơn một ngưỡng cố định. Nếu chi phí cơ sở phụ thuộc dữ liệu hoặc kích thước khác, phải đưa vào mô hình.

### 16.2. Chi phí không âm

Cây đệ quy cộng chi phí các nút. Các hàm chi phí thông thường là không âm. Nếu có triệt tiêu đại số hoặc số hạng âm, không thể áp dụng lập luận tổng chi phí trực tiếp.

### 16.3. Kích thước chia đều

Dạng \(aT(n/b)\) giả định các bài toán con có kích thước gần bằng nhau. Nếu kích thước khác nhau đáng kể, cần phân tích riêng từng nhánh hoặc dùng định lý tổng quát hơn.

### 16.4. Regularity ở trường hợp chi phí lớn

Với dạng cổ điển, khi \(f(n)\) lớn hơn \(n^c\) theo khoảng cách đa thức, cần kiểm tra:

\[
a f(n/b)\le qf(n)
\]

với \(q<1\) đủ nhỏ.

Với \(f(n)=\Theta(n^d(\log n)^k)\), \(d>c\), tỷ số tiệm cận là \(a/b^d<1\), nên điều kiện này được thỏa trong mô hình chuẩn.

Với hàm dao động mạnh hoặc không đơn điệu, kết luận root-dominant có thể không đúng nếu chưa kiểm tra.

### 16.5. Số nguyên và làm tròn

Kích thước đầu vào thường là số nguyên. Biểu thức \(n/b\) có thể được thay bằng \(\lfloor n/b\rfloor\) hoặc \(\lceil n/b\rceil\). Với truy hồi cân bằng và điều kiện thông thường, việc làm tròn không làm đổi bậc tiệm cận.

Tuy nhiên, cần nêu rõ quy ước nếu các kích thước nhỏ gây ra trường hợp đặc biệt.

## 17. Khi Master mở rộng không áp dụng trực tiếp

### 17.1. Kích thước bài toán con không bằng nhau

Ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Hai bài toán con có kích thước khác nhau, không thể viết trực tiếp thành \(aT(n/b)\) với một \(b\) duy nhất.

Có thể dùng cây đệ quy hoặc định lý Akra–Bazzi.

### 17.2. Số bài toán con thay đổi

Nếu số nhánh phụ thuộc \(n\), chẳng hạn:

\[
T(n)=\sqrt n\,T(\sqrt n)+f(n),
\]

mô hình Master chuẩn không phù hợp.

### 17.3. Kích thước giảm không theo tỷ lệ cố định

Nếu mỗi bước giảm \(n\) thành \(n-\sqrt n\) hoặc \(n-1\), cần dùng phương pháp khác như tổng trực tiếp, thế và chứng minh quy nạp hoặc phương trình vi phân rời rạc.

### 17.4. Hàm chi phí dao động

Nếu \(f(n)\) không có dạng \(\Theta(n^d(\log n)^k)\) và dao động mạnh, so sánh số mũ có thể không đủ. Hãy dựng cây đệ quy và cộng chi phí thực tế theo mức.

## 18. Định lý Akra–Bazzi như một công cụ tổng quát hơn

Với truy hồi có nhiều kích thước bài toán con khác nhau:

\[
T(x)=\sum_{i=1}^{m}a_iT(b_ix+h_i(x))+g(x),
\]

trong đó \(a_i>0\), \(0<b_i<1\), và các hàm nhiễu \(h_i(x)\) bị chặn thích hợp, định lý Akra–Bazzi cung cấp một cách giải tổng quát hơn.

Tìm \(p\) thỏa:

\[
\sum_{i=1}^{m}a_ib_i^p=1.
\]

Dưới các điều kiện chính quy của định lý, nghiệm có dạng:

\[
T(x)=
\Theta\left(
x^p
\left(
1+\int_{1}^{x}\frac{g(u)}{u^{p+1}}\,du
\right)
\right).
\]

Công thức tích phân cũng giải thích vì sao logarit xuất hiện: khi hàm dưới dấu tích phân gần \(1/u\), tích phân tạo ra \(\log x\); nếu xuất hiện \(1/(u\log u)\), ta có \(\log\log x\).

Akra–Bazzi không phải một phép thay thế không điều kiện. Cần kiểm tra các giả định về hệ số, tỷ lệ giảm, hàm nhiễu và tính chính quy trước khi dùng.

## 19. Quy trình giải một truy hồi có thừa số logarit

Có thể áp dụng quy trình sau:

1. Viết rõ dạng truy hồi và điều kiện cơ sở.
2. Xác định \(a\), \(b\), \(f(n)\).
3. Tính \(c=\log_b a\).
4. Biểu diễn \(f(n)\) dưới dạng \(n^d(\log n)^k\), hoặc dạng gần tương đương.
5. So sánh \(d\) với \(c\).
6. Nếu \(d<c\), kiểm tra khoảng cách đa thức và kết luận lá chi phối.
7. Nếu \(d>c\), kiểm tra điều kiện regularity và kết luận gốc chi phối.
8. Nếu \(d=c\), kiểm tra \(k>-1\), \(k=-1\) hay \(k<-1\).
9. Nếu có \(\log\log n\), dùng tổng lũy thừa có logarit hoặc tích phân.
10. Nếu các bài toán con không cân bằng, xem xét cây đệ quy hoặc Akra–Bazzi.
11. Kiểm tra kết quả bằng cách thay ngược vào truy hồi hoặc so sánh với cây.
12. Ghi rõ các giả định về làm tròn, chi phí cơ sở và tính không âm.

### 19.1. Bảng quyết định nhanh

Đặt \(c=\log_b a\), \(f(n)=\Theta(n^d(\log n)^k)\).

| Quan hệ | Điều kiện | Nghiệm |
|---|---|---|
| \(d<c\) | \(k\) cố định | \(\Theta(n^c)\) |
| \(d>c\) | Regularity; họ hàm chuẩn thỏa khi \(d>c\) | \(\Theta(n^d(\log n)^k)\) |
| \(d=c\) | \(k>-1\) | \(\Theta(n^c(\log n)^{k+1})\) |
| \(d=c\) | \(k=-1\) | \(\Theta(n^c\log\log n)\) |
| \(d=c\) | \(k<-1\) | \(\Theta(n^c)\) |

## 20. Kiểm tra kết quả bằng thế ngược

Sau khi đoán nghiệm, có thể kiểm tra bằng cách thay vào truy hồi.

Ví dụ:

\[
T(n)=2T(n/2)+n\log n.
\]

Đoán:

\[
T(n)=\Theta(n\log^2 n).
\]

Nếu thay một hàm đại diện \(n\log^2 n\):

\[
2\cdot\frac n2\log^2(n/2)+n\log n
=
n(\log n-\log2)^2+n\log n.
\]

Khai triển:

\[
n\log^2 n
-2n(\log2)\log n
+n(\log2)^2
+n\log n.
\]

Hạng lớn nhất vẫn là \(n\log^2 n\). Điều này phù hợp với nghiệm dự đoán.

Thế ngược giúp kiểm tra bậc, nhưng một phép thế đơn lẻ không thay thế chứng minh chặn trên và chặn dưới. Khi cần chứng minh \(\Theta\), phải chứng minh cả hai phía hoặc dựa vào định lý đã nêu với đầy đủ giả định.

## 21. Các ví dụ tổng hợp

| Truy hồi | \(c=\log_b a\) | \(d,k\) | Kết quả |
|---|---:|---:|---|
| \(2T(n/2)+n\log n\) | 1 | \(d=1,k=1\) | \(\Theta(n\log^2 n)\) |
| \(2T(n/2)+n/\log n\) | 1 | \(d=1,k=-1\) | \(\Theta(n\log\log n)\) |
| \(2T(n/2)+n/\log^2 n\) | 1 | \(d=1,k=-2\) | \(\Theta(n)\) |
| \(2T(n/2)+n^2\log n\) | 1 | \(d=2,k=1\) | \(\Theta(n^2\log n)\) |
| \(2T(n/2)+\sqrt n\log^5 n\) | 1 | \(d=1/2,k=5\) | \(\Theta(n)\) |
| \(3T(n/2)+n\log n\) | \(\log_2 3\) | \(d=1\) | \(\Theta(n^{\log_2 3})\) |
| \(4T(n/2)+n^2/\log n\) | 2 | \(d=2,k=-1\) | \(\Theta(n^2\log\log n)\) |
| \(4T(n/2)+n^2/\log^3 n\) | 2 | \(d=2,k=-3\) | \(\Theta(n^2)\) |

Các kết quả giả định truy hồi cân bằng, chi phí không âm và điều kiện cơ sở hằng số.

## 22. Những lỗi thường gặp

- **Chỉ so sánh số mũ đa thức.** Khi \(d=c\), phải xét thêm số mũ logarit.
- **Luôn cộng thêm một logarit.** Quy tắc này chỉ đúng khi \(d=c\) và \(k>-1\).
- **Bỏ qua trường hợp \(k=-1\).** Đây là trường hợp tạo \(\log\log n\).
- **Cho rằng mọi \(k<0\) đều dẫn đến \(n^c\).** Chỉ khi \(k<-1\); \(k=-1\) tạo thêm \(\log\log n\).
- **Nhầm \(n/\log n\) với \(n/\log^2 n\).** Hai truy hồi có nghiệm khác nhau: \(n\log\log n\) và \(n\).
- **Dùng Master khi kích thước bài toán con không đều.** Cần cây đệ quy hoặc Akra–Bazzi.
- **Bỏ điều kiện regularity.** Trường hợp \(f(n)\) lớn cần kiểm tra sự giảm của chi phí giữa các mức.
- **Quên chi phí ở lá.** Tổng công việc các lá có thể quyết định nghiệm khi tổng các mức hội tụ.
- **Nhầm logarit cơ số khác nhau.** Đổi cơ số chỉ nhân một hằng số, không đổi bậc tiệm cận.
- **Xử lý \(\log\log n\) ở đầu vào nhỏ không cẩn thận.** Các công thức tiệm cận chỉ xét \(n\) đủ lớn; điều kiện cơ sở xử lý miền nhỏ.
- **Coi thế ngược là chứng minh đầy đủ.** Cần có chặn trên và dưới hoặc áp dụng định lý đúng điều kiện.
- **Bỏ qua các hạng cộng.** Phải rút gọn tổng các chi phí không âm trước khi so sánh.
- **Nhầm work tại một mức với tổng work.** Nghiệm là tổng của tất cả mức cộng với lá.
- **Áp dụng công thức log lặp không kiểm tra hội tụ.** Với \(\log\log n\), cần xét thêm số mũ của \(\log\log n\).
- **Quên định nghĩa \(c=\log_b a\).** Chuẩn so sánh thay đổi theo số nhánh và tỷ lệ giảm.

## 23. Bài tập tự kiểm tra

1. Với \(T(n)=aT(n/b)+f(n)\), \(a\), \(b\) và \(f(n)\) biểu diễn điều gì?
2. Đặt \(c=\log_b a\). Số lá của cây đệ quy có bậc nào?
3. Phát biểu ba trường hợp Master cổ điển.
4. Vì sao thừa số logarit cần được xét riêng khi \(d=c\)?
5. Giải \(T(n)=2T(n/2)+n\log n\).
6. Giải \(T(n)=2T(n/2)+n/\log n\).
7. Giải \(T(n)=2T(n/2)+n/\log^2 n\).
8. Giải \(T(n)=2T(n/2)+n\log^4 n\).
9. Giải \(T(n)=2T(n/2)+n^2\log^3 n\).
10. Giải \(T(n)=2T(n/2)+\sqrt n\log^7 n\).
11. Giải \(T(n)=3T(n/2)+n\log^2 n\).
12. Khi \(k=-1\), tổng điều hòa tạo ra đại lượng nào theo \(n\)?
13. Vì sao \(k<-1\) dẫn đến tổng các mức hội tụ?
14. Tại sao \(k>-1\) làm tăng thêm một thừa số logarit?
15. Viết công thức tổng công việc tại mức \(i\) của cây đệ quy.
16. Điều kiện regularity dùng để bảo đảm điều gì?
17. Khi nào nên dùng Akra–Bazzi thay cho Master?
18. Với \(f(n)=n^c(\log n)^{-1}(\log\log n)^2\), nghiệm có bậc nào?
19. Vì sao logarit cơ số 2 và cơ số 10 không làm đổi kết quả \(\Theta\)?
20. Nêu quy trình giải một truy hồi có thừa số logarit.

**Đáp án gợi ý**

1. \(a\) là số bài toán con; \(b\) là hệ số giảm kích thước; \(f(n)\) là công việc ngoài lời gọi đệ quy.
2. \(\Theta(a^{\log_b n})=\Theta(n^{\log_b a})=\Theta(n^c)\).
3. \(f\) nhỏ hơn \(n^c\): lá chi phối; cùng bậc: nhân thêm \(\log n\); lớn hơn đa thức và regularity: gốc chi phối.
4. Vì phần đa thức của công việc mỗi mức triệt tiêu; tổng còn lại là tổng các lũy thừa logarit theo khoảng cách đến lá.
5. \(c=d=1,k=1\), nên \(\Theta(n\log^2 n)\).
6. \(c=d=1,k=-1\), nên \(\Theta(n\log\log n)\).
7. \(c=d=1,k=-2\), nên \(\Theta(n)\).
8. \(c=d=1,k=4\), nên \(\Theta(n\log^5 n)\).
9. \(c=1,d=2>c\), nên \(\Theta(n^2\log^3 n)\).
10. \(c=1,d=1/2<c\), nên \(\Theta(n)\).
11. \(c=\log_2 3>1=d\), nên \(\Theta(n^{\log_2 3})\).
12. \(\log\log n\).
13. Vì chuỗi \(\sum j^k\) hội tụ khi \(k<-1\).
14. Vì \(\sum_{j=1}^{h}j^k=\Theta(h^{k+1})\), với \(h=\Theta(\log n)\).
15. \(W_i=a^i f(n/b^i)\).
16. Bảo đảm chi phí các mức giảm đủ nhanh để tổng các mức dưới cùng bậc với chi phí ở gốc.
17. Khi kích thước các bài toán con không bằng nhau hoặc có nhiều tỷ lệ giảm khác nhau.
18. Ở ngưỡng \(d=c\), \(k=-1,q=2>-1\), nên \(\Theta(n^c(\log\log n)^3)\).
19. Hai cơ số chỉ khác nhau bởi một hằng số nhân.
20. Viết truy hồi và base case; tính \(c\); đưa \(f\) về dạng \(n^d\log^k n\); so sánh \(d,c\); nếu bằng nhau xét \(k\); kiểm tra điều kiện; xác minh bằng cây hoặc thế ngược.

## 24. Ghi nhớ

Với truy hồi cân bằng:

\[
T(n)=aT(n/b)+\Theta(n^d(\log n)^k),
\qquad c=\log_b a,
\]

hãy so sánh \(d\) với \(c\) trước. Nếu \(d<c\), lá chi phối và nghiệm là \(\Theta(n^c)\). Nếu \(d>c\), chi phí ở gốc chi phối dưới điều kiện regularity và nghiệm là \(\Theta(n^d(\log n)^k)\).

Điểm mở rộng quan trọng nằm ở \(d=c\). Khi đó:

\[
T(n)=
\begin{cases}
\Theta(n^c(\log n)^{k+1}),&k>-1,\\
\Theta(n^c\log\log n),&k=-1,\\
\Theta(n^c),&k<-1.
\end{cases}
\]

Ba trường hợp xuất phát từ tổng \(\sum j^k\) trên các mức của cây. Nếu xuất hiện logarit lặp, kích thước bài toán con không đều hoặc hàm chi phí dao động, hãy phân tích tổng/integral trực tiếp hoặc dùng công cụ tổng quát như Akra–Bazzi sau khi kiểm tra giả định.
