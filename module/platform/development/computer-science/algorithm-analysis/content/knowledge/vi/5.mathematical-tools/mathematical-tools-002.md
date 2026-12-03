# Đổi cơ số logarit và điều kiện để bỏ hằng số

Trong phân tích thuật toán, ta thường gặp \(O(\log_2 n)\), \(O(\log_{10} n)\) hoặc \(O(\ln n)\). Các biểu thức này dùng cơ số khác nhau nên giá trị số của chúng không giống nhau. Tuy vậy, khi cơ số là một hằng số cố định lớn hơn 1, chúng mô tả cùng một bậc tăng trưởng tiệm cận.

Lý do nằm ở công thức đổi cơ số: đổi từ cơ số này sang cơ số khác chỉ nhân logarit với một hệ số cố định. Ký pháp tiệm cận như \(O\), \(\Omega\) và \(\Theta\) cho phép bỏ qua hệ số nhân dương không phụ thuộc kích thước đầu vào. Nhưng điều kiện “không phụ thuộc kích thước đầu vào” rất quan trọng: nếu cơ số thay đổi theo \(n\), hệ số đổi cơ số có thể không còn là hằng số và kết luận có thể sai.

Bài học này giải thích công thức đổi cơ số, chứng minh khi nào có thể bỏ hệ số, phân biệt hằng số nhân với các thành phần phụ thuộc \(n\), và áp dụng vào vòng lặp, tìm kiếm nhị phân cùng hệ thức truy hồi.

## 1. Điều kiện xác định của logarit

Trong số thực, biểu thức \(\log_b x\) được xác định khi:

\[
b>0,\qquad b\ne1,\qquad x>0.
\]

Trong phân tích thuật toán, ta thường chọn cơ số \(b>1\). Khi đó hàm \(\log_b x\) tăng theo \(x\), nhận giá trị dương khi \(x>1\), và phù hợp để biểu diễn số bước tăng theo quy mô đầu vào.

Nếu \(0<b<1\), hàm logarit vẫn được xác định với \(x>0\), nhưng là hàm giảm. Với \(x>1\), giá trị logarit âm. Vì số phép toán và số bước thường là đại lượng không âm, cơ số nhỏ hơn 1 ít được dùng để viết độ phức tạp.

Cơ số \(b=1\) không hợp lệ vì \(1^y=1\) với mọi \(y\), nên không thể xác định duy nhất số mũ để tạo ra một đối số bất kỳ.

Đối số cũng phải dương. Chẳng hạn, \(\log_2 0\) và \(\log_2(-8)\) không có giá trị thực. Trong thuật toán, kích thước đầu vào \(n\) thường là số nguyên dương; khi dùng \(\log n\) trong phân tích tiệm cận, ta quan tâm \(n\) đủ lớn.

## 2. Công thức đổi cơ số

Với \(a,b>0\), \(a\ne1\), \(b\ne1\) và \(x>0\), công thức đổi cơ số là:

\[
\boxed{\log_b x=\frac{\log_a x}{\log_a b}}.
\]

Ta có thể chứng minh công thức bằng định nghĩa logarit. Đặt:

\[
y=\log_b x.
\]

Theo định nghĩa:

\[
b^y=x.
\]

Lấy logarit cơ số \(a\) ở hai vế:

\[
\log_a(b^y)=\log_a x.
\]

Dùng quy tắc logarit của lũy thừa:

\[
y\log_a b=\log_a x.
\]

Vì \(b\ne1\), nên \(\log_a b\ne0\) khi \(a\) là cơ số hợp lệ. Chia hai vế cho \(\log_a b\), ta được:

\[
y=\frac{\log_a x}{\log_a b}.
\]

Thay \(y=\log_b x\), công thức đổi cơ số được chứng minh.

### Dạng dùng logarit tự nhiên

Chọn \(a=e\), ta có:

\[
\boxed{\log_b x=\frac{\ln x}{\ln b}}.
\]

Nếu máy tính chỉ có nút \(\ln\) hoặc \(\log_{10}\), công thức này cho phép tính logarit với cơ số bất kỳ.

Ví dụ:

\[
\log_4 64
=\frac{\ln64}{\ln4}
=\frac{6\ln2}{2\ln2}
=3.
\]

Cũng có thể đổi sang cơ số 2:

\[
\log_4 64
=\frac{\log_2 64}{\log_2 4}
=\frac{6}{2}
=3.
\]

### Tỷ số giữa hai logarit

Với hai cơ số cố định \(b,c>1\):

\[
\frac{\log_b n}{\log_c n}
=
\frac{\ln n/\ln b}{\ln n/\ln c}
=
\frac{\ln c}{\ln b}.
\]

Tỷ số này không phụ thuộc \(n\). Đây là cách nhìn trực tiếp cho thấy hai logarit khác cơ số chỉ khác nhau một hệ số cố định.

## 3. Vì sao có thể bỏ cơ số trong ký pháp tiệm cận?

Giả sử \(b,c>1\) là hai hằng số cố định. Từ công thức đổi cơ số:

\[
\log_b n
=\frac{\ln c}{\ln b}\log_c n.
\]

Đặt:

\[
K=\frac{\ln c}{\ln b}.
\]

Vì \(b,c>1\), ta có \(K>0\), và vì hai cơ số cố định nên \(K\) cũng là hằng số dương, không phụ thuộc \(n\).

Theo định nghĩa của \(\Theta\), nếu tồn tại các hằng số dương \(c_1,c_2\) và \(n_0\) sao cho:

\[
c_1g(n)\le f(n)\le c_2g(n)
\]

với mọi \(n\ge n_0\), thì \(f(n)=\Theta(g(n))\).

Ở đây, ta có đẳng thức:

\[
\log_b n=K\log_c n.
\]

Có thể chọn \(c_1=c_2=K\), nên:

\[
\boxed{\log_b n=\Theta(\log_c n)}.
\]

Do đó, với cơ số cố định lớn hơn 1:

\[
\log_2 n
=\Theta(\log_{10} n)
=\Theta(\ln n).
\]

Ta thường viết gọn \(O(\log n)\) mà không ghi cơ số trong các bài phân tích thuật toán. Việc bỏ cơ số chỉ hợp lệ vì sự khác biệt giữa các cơ số cố định được hấp thụ vào hệ số hằng số của ký pháp tiệm cận.

### Ví dụ số

Với \(n=1024\):

\[
\log_2 1024=10,
\]

trong khi:

\[
\log_{10}1024\approx3.01,\qquad
\ln1024\approx6.93.
\]

Ba giá trị khác nhau, nhưng khi \(n\) tăng, chúng luôn tỷ lệ với nhau bởi các hệ số cố định. Vì thế chúng có cùng bậc tiệm cận.

## 4. Hằng số nào được phép bỏ?

Trong phân tích tiệm cận, cần phân biệt hệ số hằng số với thành phần phụ thuộc kích thước đầu vào.

### Hệ số nhân dương cố định

Nếu \(K>0\) không phụ thuộc \(n\), thì:

\[
K\log n=\Theta(\log n).
\]

Tổng quát hơn, nếu \(f(n)=\Theta(g(n))\) và \(K>0\) là hằng số thì:

\[
Kf(n)=\Theta(g(n)).
\]

Ví dụ:

\[
7\log_2 n
=\Theta(\log n).
\]

Hệ số 7 không thay đổi theo \(n\), nên không làm thay đổi bậc tăng trưởng.

### Hằng số cộng

Với \(K\) cố định:

\[
\log n+K=\Theta(\log n).
\]

Khi \(n\) đủ lớn, \(\log n\) tăng không giới hạn, còn \(K\) không đổi. Vì vậy, số hạng hằng số không ảnh hưởng đến bậc tăng trưởng.

Ví dụ:

\[
5\log_2 n+12=\Theta(\log n).
\]

### Hệ số và số hạng phụ trong biểu thức lớn hơn

Ví dụ:

\[
4n\log_2 n+9n+20
=\Theta(n\log n).
\]

Ta có thể bỏ hệ số cố định 4, 9, 20 khi xác định bậc, đồng thời \(n\log n\) tăng nhanh hơn \(n\) và hằng số. Tuy nhiên, không phải mọi số hạng đều có thể bỏ tùy ý: cần xác định số hạng nào chi phối khi \(n\) đủ lớn.

### Thành phần phụ thuộc \(n\) không phải hằng số

Không thể bỏ một hệ số nếu nó thay đổi theo \(n\). Chẳng hạn:

\[
n\log n
\]

không cùng bậc với \(n\), vì hệ số \(\log n\) tăng không giới hạn. Tương tự:

\[
(\log n)\log n=(\log n)^2
\]

không thể rút thành \(\Theta(\log n)\).

Quy tắc thực hành: trước khi bỏ một hệ số, hãy hỏi liệu nó có một giá trị cố định khi kích thước đầu vào thay đổi hay không.

## 5. Điều kiện quan trọng: cơ số phải cố định

Kết luận:

\[
\log_b n=\Theta(\log_c n)
\]

chỉ được suy ra theo cách trên khi \(b\) và \(c\) là các cơ số cố định, không phụ thuộc \(n\).

Nếu cơ số cũng thay đổi theo \(n\), hệ số đổi cơ số:

\[
\frac{1}{\ln b(n)}
\]

có thể thay đổi theo \(n\). Khi đó, nó không còn là hệ số hằng số.

### Ví dụ 1: cơ số bằng chính kích thước đầu vào

Xét:

\[
\log_n n=1.
\]

Trong khi đó:

\[
\log_2 n
\]

tăng không giới hạn khi \(n\) tăng. Hai biểu thức không cùng bậc:

\[
\log_n n=\Theta(1),\qquad
\log_2 n=\Theta(\log n).
\]

Không thể bỏ cơ số \(n\) và thay bằng cơ số 2 như thể chúng là hai hằng số.

### Ví dụ 2: cơ số tiến gần 1

Xét cơ số:

\[
b(n)=1+\frac{1}{n}.
\]

Khi đó:

\[
\log_{1+1/n}n
=\frac{\ln n}{\ln(1+1/n)}.
\]

Với \(n\) lớn, \(\ln(1+1/n)\sim1/n\). Do đó:

\[
\log_{1+1/n}n
\sim n\ln n.
\]

Biểu thức này có bậc \(\Theta(n\log n)\), khác với \(\Theta(\log n)\). Cơ số thay đổi đã làm hệ số đổi cơ số tăng theo \(n\).

### Ví dụ 3: cơ số là một hàm mũ của \(n\)

Nếu cơ số là \(b(n)=2^n\), thì:

\[
\log_{2^n}n
=\frac{\ln n}{n\ln2}
=\Theta\left(\frac{\log n}{n}\right).
\]

Đây là một tốc độ giảm về 0, không phải \(\Theta(\log n)\). Điều kiện cơ số cố định vì vậy là điều kiện thiết yếu, không phải chi tiết hình thức.

## 6. Phân biệt bỏ cơ số với bỏ các thành phần khác

Có một số phép biến đổi nhìn bề ngoài giống nhau nhưng dựa trên lý do khác nhau.

| Biểu thức | Có thể rút gọn tiệm cận? | Lý do |
|---|---|---|
| \(\log_2 n\) và \(\log_{10}n\) | Có, cùng \(\Theta(\log n)\). | Đổi cơ số tạo hệ số dương cố định. |
| \(8\log_2 n\) và \(\log_2 n\) | Có, cùng \(\Theta(\log n)\). | Hệ số nhân 8 là hằng số. |
| \(\log_2 n+100\) và \(\log_2 n\) | Có, cùng \(\Theta(\log n)\). | Số hạng cộng 100 là hằng số. |
| \(\log_n n\) và \(\log_2 n\) | Không. | Cơ số thứ nhất phụ thuộc \(n\). |
| \((\log_2 n)^2\) và \(\log_2 n\) | Không. | Hệ số \(\log n\) không cố định. |
| \(n\log_2 n\) và \(n\log_{10}n\) | Có, cùng \(\Theta(n\log n)\). | Hai logarit khác cơ số cố định. |
| \(n\log n+n\) và \(n\log n\) | Có, cùng \(\Theta(n\log n)\). | Số hạng \(n\) có bậc thấp hơn. |

Đổi cơ số xử lý sự khác biệt do cơ số. Ký pháp tiệm cận còn cho phép bỏ hệ số nhân cố định và số hạng bậc thấp hơn. Đây là những lập luận liên quan nhưng không nên nhầm lẫn.

## 7. Ứng dụng trong phân tích vòng lặp và thuật toán

### Vòng lặp chia đôi

Giả sử một thuật toán liên tục giảm kích thước dữ liệu từ \(n\) xuống một nửa cho đến khi còn tối đa 1 phần tử. Sau \(t\) bước, kích thước không quá:

\[
\frac{n}{2^t}.
\]

Điều kiện dừng:

\[
\frac{n}{2^t}\le1
\quad\Longleftrightarrow\quad
t\ge\log_2 n.
\]

Số bước chính xác phụ thuộc cách làm tròn và điều kiện dừng, nhưng có bậc \(\Theta(\log_2 n)\). Vì cơ số 2 là hằng số:

\[
\Theta(\log_2 n)=\Theta(\log_{10}n)=\Theta(\ln n).
\]

Do đó có thể ghi thời gian là \(\Theta(\log n)\).

### Vòng lặp nhân đôi

~~~python
i = 1
while i < n:
    i *= 2
~~~

Sau \(t\) vòng lặp, \(i=2^t\). Điều kiện dừng là \(2^t\ge n\), nên:

\[
t=\lceil\log_2 n\rceil
\]

với \(n>1\). Khi \(n\) tăng, số vòng lặp có bậc \(\Theta(\log n)\). Nếu đổi cơ số của logarit, bậc không thay đổi.

### Cây đệ quy cân bằng

Nếu mỗi lần gọi đệ quy chia bài toán thành hai phần có kích thước bằng nhau, chiều cao cây là khoảng \(\log_2 n\). Ta cũng có thể viết \(\log_4 n\) hoặc \(\ln n\) khi chỉ quan tâm bậc tiệm cận, vì các cơ số đều cố định lớn hơn 1.

Tuy nhiên, đổi cơ số chỉ cho biết chiều cao có bậc logarit. Nó không cho biết tổng số nút hoặc tổng công việc của cây. Ví dụ, cây nhị phân cân bằng có thể có \(\Theta(n)\) lá và \(\Theta(n)\) nút dù chiều cao chỉ là \(\Theta(\log n)\). Khi phân tích thời gian, phải xét số nút và chi phí tại từng nút, không chỉ chiều cao.

## 8. Số bước nguyên: floor, ceiling và sai khác hằng số

Số vòng lặp thường là số nguyên, trong khi logarit có thể là số thực. Vì vậy, ta thường gặp:

\[
\lfloor\log_b n\rfloor,\qquad
\lceil\log_b n\rceil.
\]

Với \(b>1\) cố định và \(n\) đủ lớn:

\[
\log_b n-1
<
\lfloor\log_b n\rfloor
\le\log_b n
\]

và:

\[
\log_b n
\le\lceil\log_b n\rceil
<
\log_b n+1.
\]

Sai khác giữa giá trị logarit và phần nguyên của nó nhỏ hơn 1, nên:

\[
\lfloor\log_b n\rfloor
=\Theta(\log n),
\]

\[
\lceil\log_b n\rceil
=\Theta(\log n).
\]

Đây là lý do ta thường bỏ dấu floor hoặc ceiling khi chỉ báo cáo độ phức tạp tiệm cận. Nhưng nếu cần số vòng lặp chính xác cho một đầu vào cụ thể, không được bỏ chúng.

## 9. Khi có nhiều tham số, hằng số phải độc lập với tham số nào?

Một hệ số có thể là hằng số theo \(n\), nhưng lại phụ thuộc vào một tham số khác. Vì vậy, khi phân tích thuật toán nhiều tham số, cần nêu rõ đang xem tham số nào cố định.

Ví dụ, với \(b>1\) là hằng số:

\[
\log_b n=\frac{1}{\ln b}\ln n.
\]

Nếu \(b\) được cố định trước, \(1/\ln b\) là hằng số theo \(n\). Nhưng nếu \(b\) là một tham số đầu vào có thể thay đổi cùng \(n\), không thể mặc nhiên hấp thụ hệ số này.

Tương tự, trong mô hình I/O, một biểu thức có thể được phân tích theo \(N\) trong khi \(M\) và \(B\) được xem là cố định; hoặc phân tích đồng thời theo cả ba tham số. Cách diễn giải ký pháp tiệm cận phụ thuộc vào lựa chọn đó.

Khi viết \(O(f(n,M,B))\), các hằng số ẩn trong ký pháp phải độc lập với các tham số đang được xem là biến. Nếu chỉ phân tích theo \(n\), có thể cho phép hằng số phụ thuộc \(M,B\), nhưng cần nói rõ điều kiện này khi nó quan trọng.

## 10. Hằng số trong lý thuyết và thời gian chạy thực tế

Ký pháp tiệm cận bỏ qua hệ số nhân cố định để mô tả tốc độ tăng khi đầu vào đủ lớn. Điều này không có nghĩa hệ số luôn không quan trọng khi triển khai.

Xét hai thuật toán:

\[
T_1(n)=100n,\qquad T_2(n)=n\log_2 n.
\]

Thuật toán thứ nhất có bậc \(\Theta(n)\), thuật toán thứ hai có bậc \(\Theta(n\log n)\). Về tiệm cận, \(T_1\) tăng chậm hơn. Nhưng ở kích thước nhỏ, hệ số 100 có thể khiến \(T_1(n)\) lớn hơn \(T_2(n)\). Khi \(n\) đủ lớn, thành phần \(\log n\) tăng và thứ tự có thể đảo ngược.

Tương tự, hai thuật toán đều có \(\Theta(n\log n)\) nhưng một thuật toán có hằng số thực thi nhỏ hơn, truy cập bộ nhớ tốt hơn hoặc ít cấp phát hơn có thể nhanh hơn đáng kể trên dữ liệu thực tế.

Vì thế, hãy dùng ký pháp tiệm cận để so sánh xu hướng tăng trưởng và dùng đo thực nghiệm để đánh giá thời gian trên phần cứng, ngôn ngữ, trình biên dịch và dữ liệu cụ thể.

## 11. Quy trình kiểm tra trước khi bỏ cơ số hoặc hằng số

Khi rút gọn một biểu thức logarit trong phân tích thuật toán, hãy kiểm tra theo trình tự:

1. **Điều kiện xác định:** đối số phải dương; cơ số phải dương và khác 1.
2. **Cơ số có cố định không?** Nếu cơ số phụ thuộc \(n\), phải giữ nó trong biểu thức hoặc phân tích riêng.
3. **Hệ số đổi cơ số có độc lập với \(n\) không?** Dùng công thức \(\log_b n=\ln n/\ln b\) để kiểm tra.
4. **Đang xét tham số nào?** Với biểu thức nhiều tham số, xác định tham số nào biến thiên và tham số nào được cố định.
5. **Hệ số là hằng số nhân hay hàm của \(n\)?** Chỉ hệ số không phụ thuộc tham số đang xét mới được hấp thụ như hằng số.
6. **Có số hạng bậc thấp hơn không?** Chỉ bỏ chúng sau khi chứng minh chúng không chi phối khi \(n\) đủ lớn.
7. **Có cần giá trị chính xác không?** Nếu cần số bước thực tế, giữ cơ số, floor, ceiling và các hệ số liên quan.

Ví dụ, từ:

\[
T(n)=6\log_2 n+4
\]

ta kết luận:

\[
T(n)=\Theta(\log n)
\]

vì 6 và 4 là hằng số, còn \(\log_2 n\) cùng bậc với logarit ở mọi cơ số cố định lớn hơn 1.

Nhưng từ:

\[
T(n)=\log_n n
\]

ta chỉ có:

\[
T(n)=1=\Theta(1),
\]

không thể đổi cơ số \(n\) thành 2 để kết luận \(\Theta(\log n)\).

Khi công bố độ phức tạp, hãy ghi rõ mô hình, kích thước đầu vào và các giả định về tham số. Việc bỏ cơ số hoặc hệ số chỉ là bước rút gọn hợp lệ sau khi chứng minh chúng không thay đổi bậc tăng trưởng trong miền đang phân tích.
