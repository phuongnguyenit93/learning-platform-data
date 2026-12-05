# Dãy tăng trưởng, giới hạn và các phép so sánh tỉ số

Khi phân tích thuật toán, ta thường cần so sánh những hàm như \(n\), \(n\log n\), \(n^2\), \(2^n\) hoặc \(n!\). Với đầu vào nhỏ, hằng số và các chi tiết cài đặt có thể làm thứ tự chạy thực tế khác với dự đoán từ công thức. Khi kích thước đầu vào tăng, tốc độ tăng của các hàm mới cho biết thuật toán nào có khả năng mở rộng tốt hơn.

Giới hạn của dãy và phép so sánh tỉ số là những công cụ toán học giúp đưa ra kết luận đó một cách có hệ thống. Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta dùng chúng để đánh giá tính đúng đắn, thời gian, bộ nhớ, số phép toán và các tài nguyên khác theo quy mô đầu vào. Bài học này trình bày cách đọc giới hạn, so sánh hai dãy dương, nhận diện thứ bậc tăng trưởng, dùng tỉ số giữa các số hạng liên tiếp và tránh những kết luận vượt quá điều mà phép tính thực sự chứng minh.

## 1. Dãy và tốc độ tăng trưởng

Một dãy số là một hàm có miền chỉ số nguyên, thường viết:

\[
a_0,a_1,a_2,\ldots \quad\text{hoặc}\quad a_n.
\]

Trong phân tích thuật toán, \(a_n\) thường biểu diễn số phép toán, lượng bộ nhớ hoặc một đại lượng tài nguyên khi kích thước đầu vào là \(n\). Ta quan tâm đến hành vi khi \(n\) tăng không giới hạn, tức \(n\to\infty\).

Ví dụ:

- \(a_n=n\) mô tả tăng tuyến tính.
- \(a_n=n^2\) mô tả tăng bậc hai.
- \(a_n=2^n\) mô tả tăng theo hàm mũ.
- \(a_n=\log_2 n\) mô tả tăng logarit.

Hai hàm có thể khác nhau ở các giá trị nhỏ nhưng có thứ bậc tăng trưởng rõ ràng khi \(n\) đủ lớn. Chẳng hạn, \(n^2+100n+500\) có thêm các thành phần tuyến tính và hằng số, nhưng thành phần \(n^2\) chi phối khi \(n\) tăng.

Ta thường xét dãy không âm hoặc dương vì số phép toán và dung lượng bộ nhớ không âm. Khi so sánh bằng tỉ số, cần bảo đảm mẫu số khác 0 ở các chỉ số đang xét; với các kết luận tiệm cận, điều kiện này thường chỉ cần đúng từ một chỉ số đủ lớn trở đi.

## 2. Giới hạn của dãy

Ta nói dãy \(a_n\) hội tụ đến \(L\) nếu các số hạng tiến gần tùy ý đến \(L\) khi \(n\) đủ lớn. Ký hiệu:

\[
\lim_{n\to\infty}a_n=L.
\]

Phát biểu này có nghĩa là với mọi sai số \(\varepsilon>0\), tồn tại một chỉ số \(N\) sao cho:

\[
n\ge N\quad\Longrightarrow\quad |a_n-L|<\varepsilon.
\]

Trong phân tích thuật toán, ta cũng thường xét giới hạn vô cực:

\[
\lim_{n\to\infty}a_n=+\infty.
\]

Điều này có nghĩa là với mọi ngưỡng \(M>0\), tồn tại \(N\) sao cho \(n\ge N\) kéo theo \(a_n>M\). Dãy không cần tăng ở mọi bước; điều cần thiết là cuối cùng nó vượt mọi ngưỡng cố định.

### 2.1. Các quy tắc giới hạn cơ bản

Nếu hai giới hạn hữu hạn tồn tại, ta có:

\[
\begin{aligned}
\lim(a_n+b_n)&=\lim a_n+\lim b_n,\\
\lim(a_n-b_n)&=\lim a_n-\lim b_n,\\
\lim(a_nb_n)&=(\lim a_n)(\lim b_n).
\end{aligned}
\]

Nếu \(\lim b_n\ne0\), thì:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}
=\frac{\lim a_n}{\lim b_n}.
\]

Các quy tắc này chỉ được áp dụng khi điều kiện tương ứng được thỏa mãn. Những biểu thức như \(0/0\), \(\infty/\infty\), \(\infty-\infty\) là dạng chưa xác định, không phải kết quả. Ta cần biến đổi đại số, chia cho thành phần chi phối, dùng định lý phù hợp hoặc so sánh với một dãy đã biết.

### 2.2. Ví dụ giới hạn đơn giản

Xét:

\[
a_n=\frac{3n^2+5n+7}{n^2-2n+4}.
\]

Chia cả tử và mẫu cho \(n^2\):

\[
a_n=
\frac{3+5/n+7/n^2}{1-2/n+4/n^2}.
\]

Khi \(n\to\infty\), các số hạng \(1/n\) và \(1/n^2\) tiến về 0. Do đó:

\[
\lim_{n\to\infty}a_n=3.
\]

Kết quả cho biết tử và mẫu có cùng bậc tăng trưởng, và tỉ số tiến đến một hằng số dương.

Một ví dụ khác:

\[
\lim_{n\to\infty}\frac{n+1}{n^2}
=\lim_{n\to\infty}\left(\frac1n+\frac1{n^2}\right)=0.
\]

Vì mẫu tăng nhanh hơn tử, tỉ số tiến về 0.

## 3. So sánh hai hàm bằng giới hạn tỉ số

Cho hai hàm \(f(n)\) và \(g(n)\) dương từ một chỉ số đủ lớn. Xét:

\[
L=\lim_{n\to\infty}\frac{f(n)}{g(n)}.
\]

Nếu giới hạn tồn tại, ba trường hợp quan trọng là:

| Giới hạn | Kết luận | Ý nghĩa |
|---|---|---|
| \(L=0\) | \(f(n)=o(g(n))\) | \(f\) tăng chậm hơn \(g\) theo nghĩa tỉ số tiến về 0 |
| \(0<L<\infty\) | \(f(n)=\Theta(g(n))\) | Hai hàm cùng bậc tăng trưởng |
| \(L=+\infty\) | \(g(n)=o(f(n))\) | \(f\) tăng nhanh hơn \(g\) theo nghĩa tỉ số tăng vô hạn |

Đây là công cụ trực tiếp để so sánh tốc độ tăng trưởng. Điều kiện dương giúp tỉ số có ý nghĩa và tránh các vấn đề do dấu; nếu các hàm có thể âm, phải phát biểu bằng trị tuyệt đối hoặc xử lý dấu riêng.

### 3.1. Tỉ số tiến về 0

Xét:

\[
\lim_{n\to\infty}\frac{n\log n}{n^2}
=\lim_{n\to\infty}\frac{\log n}{n}=0.
\]

Do đó:

\[
n\log n=o(n^2).
\]

Nói cách khác, \(n\log n\) tăng chậm hơn \(n^2\). Một thuật toán có thời gian \(\Theta(n\log n)\) có tốc độ tăng tiệm cận thấp hơn thuật toán \(\Theta(n^2)\), nếu cả hai được đánh giá trên cùng loại đầu vào và cùng mô hình chi phí.

### 3.2. Tỉ số tiến về hằng số dương

Xét:

\[
\lim_{n\to\infty}\frac{4n^2+3n+1}{7n^2-2n+5}
=\frac47.
\]

Giới hạn là hằng số dương và hữu hạn, vì vậy:

\[
4n^2+3n+1=\Theta(7n^2-2n+5)=\Theta(n^2).
\]

Hai hàm có thể khác nhau về hệ số, nhưng hệ số hằng không làm thay đổi bậc tiệm cận.

### 3.3. Tỉ số tiến về vô cực

Xét:

\[
\lim_{n\to\infty}\frac{n^3}{n\log n}
=\lim_{n\to\infty}\frac{n^2}{\log n}
=+\infty.
\]

Vì vậy \(n\log n=o(n^3)\). Hàm bậc ba cuối cùng lớn hơn hàm \(n\log n\) theo một hệ số tăng không giới hạn.

### 3.4. Quan hệ giữa \(O\), \(\Omega\), \(\Theta\) và \(o\)

Với các hàm không âm từ một điểm trở đi:

- \(f(n)=O(g(n))\) nghĩa là tồn tại hằng số \(c>0\) và \(n_0\) sao cho \(f(n)\le c g(n)\) khi \(n\ge n_0\).
- \(f(n)=\Omega(g(n))\) nghĩa là tồn tại \(c>0,n_0\) sao cho \(f(n)\ge c g(n)\) khi \(n\ge n_0\).
- \(f(n)=\Theta(g(n))\) nghĩa là đồng thời có cận trên và cận dưới như trên.
- \(f(n)=o(g(n))\) nghĩa là với mọi \(c>0\), cuối cùng \(f(n)<c g(n)\); khi tỉ số tồn tại, điều này tương đương \(\lim f(n)/g(n)=0\).

Nếu giới hạn tỉ số là một hằng số dương hữu hạn, ta có quan hệ \(\Theta\), chứ không nhất thiết là \(o\). Nếu giới hạn bằng 0, ta có \(o\), đồng thời cũng có \(O\). Đây là cách đọc giới hạn để chuyển sang ký pháp tiệm cận.

## 4. Thứ bậc tăng trưởng thường gặp

Với các hằng số \(k>0\), \(0<a<b\) và \(c>1\), thứ tự tăng trưởng điển hình là:

\[
1
\prec \log^k n
\prec n^a
\prec n^b
\prec c^n
\prec n!
\prec n^n.
\]

Ký hiệu \(\prec\) ở đây biểu thị hàm bên trái là \(o\) của hàm bên phải. Một số lưu ý:

- \(\log^k n\) nghĩa là \((\log n)^k\), không phải \(\log(n^k)\).
- Cơ số của logarit chỉ làm thay đổi một hệ số hằng: \(\log_a n=\log_b n/\log_b a\), với \(a,b>1\).
- Với cơ số mũ cố định lớn hơn 1, hàm mũ cuối cùng vượt mọi đa thức có bậc cố định.
- Giai thừa tăng nhanh hơn \(c^n\) với mọi hằng số \(c>1\).

### 4.1. Logarit nhỏ hơn mọi lũy thừa dương

Với \(a>0\) và \(k>0\):

\[
\lim_{n\to\infty}\frac{(\log n)^k}{n^a}=0.
\]

Một cách nhìn là đặt \(x=\log n\), khi đó \(n^a=e^{ax}\). Tỉ số trở thành \(x^k/e^{ax}\), và hàm mũ ở mẫu tăng nhanh hơn lũy thừa của \(x\). Vì vậy:

\[
(\log n)^k=o(n^a).
\]

Kết quả này giải thích vì sao một thừa số logarit thường không làm thay đổi bậc đa thức, nhưng vẫn có thể phân biệt hai thuật toán có độ phức tạp \(n\) và \(n\log n\).

### 4.2. Lũy thừa có bậc cao hơn tăng nhanh hơn

Với \(0<a<b\):

\[
\lim_{n\to\infty}\frac{n^a}{n^b}
=\lim_{n\to\infty}\frac1{n^{b-a}}=0.
\]

Do đó \(n^a=o(n^b)\). Nếu hai đa thức có bậc khác nhau và hệ số đầu khác 0, đa thức có bậc cao hơn chi phối khi \(n\) đủ lớn.

### 4.3. Hàm mũ vượt đa thức

Với \(c>1\) và \(k>0\), xét:

\[
\frac{n^k}{c^n}.
\]

Tỉ số giữa hai số hạng liên tiếp của dãy này là:

\[
\frac{(n+1)^k/c^{n+1}}{n^k/c^n}
=\frac{(1+1/n)^k}{c}
\longrightarrow \frac1c<1.
\]

Vì tỉ số cuối cùng nhỏ hơn một hằng số nhỏ hơn 1, dãy tiến về 0 theo cấp số nhân ở mức cận trên. Suy ra:

\[
n^k=o(c^n).
\]

### 4.4. Giai thừa và công thức Stirling

Giai thừa được định nghĩa:

\[
n!=1\cdot2\cdot3\cdots n.
\]

Công thức Stirling cho xấp xỉ:

\[
n!\sim \sqrt{2\pi n}\left(\frac ne\right)^n,
\]

trong đó \(a_n\sim b_n\) nghĩa là \(a_n/b_n\to1\). Công thức cho thấy giai thừa tăng nhanh hơn mọi hàm mũ \(c^n\) với \(c\) cố định, bởi cơ số \(n/e\) tăng theo \(n\).

Trong phân tích thuật toán, \(n!\) thường xuất hiện khi liệt kê mọi hoán vị hoặc xét không gian trạng thái gồm tất cả thứ tự của \(n\) đối tượng. Đây là tốc độ tăng rất lớn; chỉ tăng nhẹ \(n\) cũng có thể làm số trường hợp cần xét tăng mạnh.

## 5. So sánh các biểu thức bằng cách giữ lại thành phần chi phối

Giới hạn tỉ số thường đơn giản hơn nếu ta chia cả tử và mẫu cho thành phần tăng nhanh nhất hoặc biến đổi để làm lộ ra thành phần chi phối.

### 5.1. Đa thức

Cho:

\[
f(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_0,
\]

với \(a_k>0\). Chia cho \(n^k\):

\[
\frac{f(n)}{n^k}
=a_k+\frac{a_{k-1}}n+\cdots+\frac{a_0}{n^k}
\longrightarrow a_k.
\]

Vì \(a_k\) dương và hữu hạn, \(f(n)=\Theta(n^k)\). Bậc cao nhất quyết định tốc độ tăng; các số hạng bậc thấp hơn và hệ số hằng không làm đổi bậc.

### 5.2. Tổng của các thành phần không âm

Nếu \(f(n),g(n)\ge0\), ta có:

\[
\max(f(n),g(n))
\le f(n)+g(n)
\le 2\max(f(n),g(n)).
\]

Do đó:

\[
f(n)+g(n)=\Theta(\max(f(n),g(n)))
\]

khi các hàm được xét trên miền đủ lớn. Vì vậy:

\[
n^2+n\log n+100=\Theta(n^2).
\]

Quy tắc này đặc biệt hữu ích khi đếm các phần của thuật toán chạy tuần tự: tổng chi phí thường có bậc bằng thành phần lớn nhất nếu các thành phần không âm.

### 5.3. Tích các thành phần

Nếu \(f(n)=\Theta(g(n))\) và \(p(n)=\Theta(q(n))\), với các hàm không âm, thì:

\[
f(n)p(n)=\Theta(g(n)q(n)).
\]

Ví dụ, nếu một thuật toán thực hiện \(n\) vòng lặp và mỗi vòng xử lý \(O(\log n)\) phần tử, tổng công việc có thể là \(O(n\log n)\), với điều kiện số công việc mỗi vòng được giới hạn như đã nêu.

### 5.4. Cẩn thận với phép trừ

Không thể luôn bỏ số hạng nhỏ hơn trong một hiệu nếu có khả năng triệt tiêu. Ví dụ:

\[
n^2-(n^2-n)=n,
\]

chứ không phải \(\Theta(n^2)\). Khi cộng các hàm không âm, thành phần lớn nhất chi phối; khi trừ, cần rút gọn đại số hoặc xét dấu và mức triệt tiêu trước khi kết luận.

## 6. Phép so sánh tỉ số của các số hạng liên tiếp

Ngoài tỉ số \(f(n)/g(n)\), ta có thể xét:

\[
r_n=\frac{a_{n+1}}{a_n},
\]

với \(a_n>0\). Phép so sánh này cho biết mỗi số hạng thay đổi bao nhiêu lần so với số hạng trước.

Nếu:

\[
\lim_{n\to\infty}\frac{a_{n+1}}{a_n}=r,
\]

thì:

- Nếu \(r>1\), dãy cuối cùng tăng ít nhất theo một cấp số nhân có công bội lớn hơn 1; do đó \(a_n\) tăng không bị chặn.
- Nếu \(0\le r<1\), dãy tiến về 0.
- Nếu \(r=1\), phép thử này chưa cho biết dãy tăng trưởng theo bậc nào.

Nếu \(r>0\), giới hạn tỉ số liên tiếp còn cho tốc độ mũ căn bậc \(n\):

\[
\lim_{n\to\infty}a_n^{1/n}=r.
\]

Kết luận này xác định cơ số tăng trưởng theo cấp mũ, nhưng không tự động chứng minh \(a_n=\Theta(r^n)\). Các thừa số đa thức hoặc dưới mũ vẫn có thể tồn tại.

### 6.1. Ví dụ với hàm mũ

Cho \(a_n=3^n\). Khi đó:

\[
\frac{a_{n+1}}{a_n}
=\frac{3^{n+1}}{3^n}=3.
\]

Mỗi bước dãy nhân với 3, nên \(a_n\) tăng theo hàm mũ cơ số 3.

### 6.2. Ví dụ với đa thức

Cho \(a_n=n^k\), với \(k>0\). Khi đó:

\[
\frac{a_{n+1}}{a_n}
=\left(1+\frac1n\right)^k\longrightarrow1.
\]

Mặc dù \(n^k\) tăng không giới hạn, tỉ số liên tiếp tiến về 1. Điều này cho thấy kết luận \(r=1\) là chưa đủ để phân biệt tăng tuyến tính, bậc hai hay bậc cao hơn.

### 6.3. Ví dụ với giai thừa

Cho \(a_n=n!\). Ta có:

\[
\frac{a_{n+1}}{a_n}
=\frac{(n+1)!}{n!}=n+1\longrightarrow+\infty.
\]

Tỉ số liên tiếp tăng không giới hạn, phản ánh tốc độ tăng rất nhanh của giai thừa.

### 6.4. Khi tỉ số bằng 1: cần công cụ khác

Xét ba dãy:

\[
a_n=n,\qquad b_n=n^2,\qquad c_n=n\log n.
\]

Cả ba đều có tỉ số số hạng liên tiếp tiến về 1. Vì vậy, chỉ dùng \(a_{n+1}/a_n\) không thể phân biệt tốc độ tăng của chúng. Ta phải so sánh trực tiếp các tỉ số như \(n/n^2\), \(n\log n/n\) hoặc dùng các phép biến đổi khác.

## 7. Dùng logarit để so sánh tốc độ tăng

Với các hàm dương, logarit biến tích thành tổng và lũy thừa thành phép nhân:

\[
\log(f(n)g(n))=\log f(n)+\log g(n),
\]

\[
\log(f(n)^k)=k\log f(n).
\]

Điều này giúp so sánh những biểu thức lớn như \(n^n\), \(n!\) và \(c^n\).

Ví dụ:

\[
\log(n^n)=n\log n,\qquad
\log(c^n)=n\log c.
\]

Vì \(\log n\to\infty\) còn \(\log c\) là hằng số, nên \(n\log n\) cuối cùng lớn hơn \(n\log c\). Suy ra \(n^n\) tăng nhanh hơn \(c^n\) với mọi \(c>1\).

Với các hàm dương \(f,g\), so sánh \(\log f\) và \(\log g\) có thể giúp xác định tốc độ tăng theo cấp mũ. Tuy nhiên, nếu mục tiêu là chứng minh \(f/g\to L\) với \(L\) hữu hạn, ta vẫn cần quay lại tỉ số ban đầu hoặc xử lý hiệu \(\log f-\log g\) một cách chính xác.

## 8. Các giới hạn thường dùng trong phân tích thuật toán

Một số kết quả sau xuất hiện thường xuyên:

| Giới hạn | Kết luận |
|---|---|
| \(\lim_{n\to\infty}1/n^a=0\), \(a>0\) | Lũy thừa dương ở mẫu làm tỉ số tiến về 0 |
| \(\lim_{n\to\infty}(\log n)^k/n^a=0\), \(a,k>0\) | Logarit lũy thừa tăng chậm hơn đa thức dương |
| \(\lim_{n\to\infty}n^a/c^n=0\), \(c>1\) | Hàm mũ vượt đa thức |
| \(\lim_{n\to\infty}(1+1/n)^n=e\) | Giới hạn cơ bản liên quan đến số \(e\) |
| \(\lim_{n\to\infty}(1+c/n)^n=e^c\) | Dạng giới hạn mũ thường gặp |
| \(\lim_{n\to\infty}\log_a n/\log_b n=\log_a b\) | Đổi cơ số logarit chỉ tạo hệ số hằng |

Với \(a>0\), \(k>0\), \(c>1\), các kết quả về logarit và hàm mũ là công cụ quan trọng để chứng minh thứ bậc tăng trưởng. Chúng cũng giúp rút gọn các biểu thức trong hệ thức truy hồi và tổng vòng lặp.

### 8.1. Tổng điều hòa

Tổng:

\[
H_n=\sum_{i=1}^{n}\frac1i
\]

được gọi là số điều hòa thứ \(n\). Nó tăng không giới hạn nhưng rất chậm:

\[
H_n=\ln n+\gamma+o(1),
\]

trong đó \(\gamma\) là hằng số Euler–Mascheroni. Vì vậy \(H_n=\Theta(\log n)\).

Tổng điều hòa thường xuất hiện khi số thao tác ở bước thứ \(i\) tỷ lệ với \(1/i\), hoặc trong phân tích xác suất và cấu trúc dữ liệu. Khi cần bậc tiệm cận, ta thường dùng \(H_n=\Theta(\log n)\).

### 8.2. Tổng các lũy thừa

Với số nguyên \(k\ge0\):

\[
\sum_{i=1}^{n}i^k=\Theta(n^{k+1}).
\]

Ví dụ:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2=\Theta(n^2),
\]

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6=\Theta(n^3).
\]

Các tổng này giúp phân tích vòng lặp lồng nhau hoặc thuật toán mà chi phí mỗi lượt phụ thuộc vào chỉ số vòng lặp.

## 9. Khi giới hạn tỉ số không tồn tại

Không phải mọi cặp hàm đều có một giới hạn tỉ số đơn giản. Xét hai dãy dương:

\[
f(n)=
\begin{cases}
n^2,&n\text{ chẵn},\\
n,&n\text{ lẻ},
\end{cases}
\qquad
g(n)=n.
\]

Khi \(n\) chẵn, \(f(n)/g(n)=n\), còn khi \(n\) lẻ, tỉ số bằng 1. Tỉ số không hội tụ đến một giới hạn duy nhất.

Trong trường hợp đó, không được tự chọn một trong các giới hạn theo ý muốn. Ta có thể:

- Tìm cận trên và cận dưới trực tiếp.
- Xét các dãy con để chứng minh giới hạn không tồn tại.
- Dùng giới hạn trên và giới hạn dưới (limsup, liminf) nếu phù hợp.
- Tách các trường hợp đầu vào theo tính chất cấu trúc.

Ví dụ trên có \(f(n)\ge n\), nên \(f(n)=\Omega(n)\), đồng thời \(f(n)\le n^2\), nên \(f(n)=O(n^2)\). Nhưng không thể kết luận \(f(n)=\Theta(n)\) hay \(\Theta(n^2)\) từ các biểu thức này; thực tế tỉ số \(f(n)/n\) không bị chặn trên, còn \(f(n)/n^2\) không bị chặn dưới bởi một hằng số dương.

Khi giới hạn không tồn tại, ký pháp \(O\), \(\Omega\), \(\Theta\) vẫn có thể được chứng minh bằng các bất đẳng thức trực tiếp. Không bắt buộc phải có giới hạn tỉ số để dùng ký pháp tiệm cận.

## 10. Quy tắc dùng giới hạn trong phân tích thuật toán

Khi so sánh hai hàm chi phí, có thể làm theo quy trình:

1. **Xác định miền và dấu.** Kiểm tra \(f(n)\), \(g(n)\) có không âm và \(g(n)>0\) từ một chỉ số đủ lớn hay không.
2. **Viết đúng tỉ số.** Muốn chứng minh \(f\) nhỏ hơn \(g\), xét \(f/g\), không đảo ngược mẫu số.
3. **Rút gọn đại số.** Chia cho lũy thừa cao nhất, tách logarit hoặc đưa về dạng đã biết.
4. **Tính giới hạn.** Xác định giới hạn là 0, hằng số dương, vô cực hay không tồn tại.
5. **Suy ra quan hệ tiệm cận.** Dùng \(o\), \(\Theta\), \(O\) hoặc \(\Omega\) đúng với kết quả.
6. **Nêu điều kiện.** Ghi rõ các hằng số dương, miền \(n\) đủ lớn và mô hình chi phí nếu kết luận được dùng cho thuật toán.
7. **Kiểm tra trường hợp biên.** Xử lý \(n=0\), logarit, mẫu số bằng 0 hoặc miền đầu vào hữu hạn riêng nếu bài toán yêu cầu.

Ví dụ, để so sánh \(f(n)=n^2+3n\) và \(g(n)=n\log n\), ta có:

\[
\frac{f(n)}{g(n)}
=\frac{n^2+3n}{n\log n}
=\frac{n+3}{\log n}\longrightarrow+\infty.
\]

Vì vậy \(n\log n=o(n^2+3n)\), hay hai hàm có thứ tự tăng trưởng khác nhau và hàm bậc hai chi phối.

## 11. L'Hôpital và giới hạn của hàm thực

Trong một số bài toán, ta có thể chuyển dãy thành hàm thực \(F(x)\) và xét giới hạn khi \(x\to\infty\). Quy tắc L'Hôpital cho phép tính giới hạn của tỉ số trong một số điều kiện: tử và mẫu khả vi trong một lân cận thích hợp, mẫu có đạo hàm không bằng 0, và tỉ số ban đầu thuộc dạng \(0/0\) hoặc \(\infty/\infty\), cùng các điều kiện tồn tại giới hạn của tỉ số đạo hàm.

Ví dụ:

\[
\lim_{x\to\infty}\frac{\ln x}{x}
=\lim_{x\to\infty}\frac{1/x}{1}=0.
\]

Do đó giới hạn tương ứng trên số nguyên cũng bằng 0:

\[
\lim_{n\to\infty}\frac{\ln n}{n}=0.
\]

Không nên áp dụng L'Hôpital trực tiếp cho dãy rời rạc nếu chưa xây dựng hàm thực phù hợp và kiểm tra các điều kiện. Với nhiều biểu thức, chia cho lũy thừa cao nhất hoặc dùng bất đẳng thức đơn giản sẽ ngắn và dễ kiểm chứng hơn.

## 12. Những lỗi thường gặp

- **Đồng nhất giới hạn bằng 1 với cùng bậc.** Nếu \(f/g\to1\), ta có \(f\sim g\), nhưng nếu giới hạn bằng một hằng số dương khác 1 thì vẫn chỉ kết luận được \(\Theta\).
- **Kết luận từ tỉ số liên tiếp bằng 1.** Rất nhiều dãy tăng khác nhau đều có \(a_{n+1}/a_n\to1\).
- **Khẳng định \(a_n=\Theta(r^n)\) chỉ từ tỉ số liên tiếp.** Giới hạn tỉ số có thể cho cơ số tăng trưởng mũ nhưng vẫn có thừa số phụ.
- **Bỏ qua điều kiện mẫu số.** Tỉ số \(f/g\) chỉ được xét khi \(g\) khác 0 ở miền đang xét.
- **Xử lý sai dạng chưa xác định.** \(0/0\) hoặc \(\infty/\infty\) không tự cho ra một giá trị giới hạn.
- **Bỏ qua khả năng dao động.** Tỉ số có thể không hội tụ dù hai hàm vẫn có cận tiệm cận.
- **Dùng phép trừ như phép cộng.** Các số hạng lớn có thể triệt tiêu, nên phải rút gọn trước khi xác định thành phần chi phối.
- **Nhầm số phép toán với thời gian thực.** Giới hạn so sánh hàm chi phí trong một mô hình; thời gian đo còn phụ thuộc phần cứng, bộ nhớ và I/O.

## 13. Tự kiểm tra

**Câu 1.** Nếu \(\lim_{n\to\infty}f(n)/g(n)=0\), với \(g(n)>0\) từ một chỉ số đủ lớn, ta kết luận được gì?

**Đáp án:** \(f(n)=o(g(n))\), và do đó \(f(n)=O(g(n))\).

**Câu 2.** Nếu \(\lim f(n)/g(n)=5\), hai hàm có quan hệ gì?

**Đáp án:** \(f(n)=\Theta(g(n))\), vì giới hạn là hằng số dương hữu hạn. Không thể kết luận \(f=o(g)\).

**Câu 3.** Vì sao \(n^2=o(3^n)\)?

**Đáp án:** Tỉ số \(n^2/3^n\) có tỉ số giữa hai số hạng liên tiếp tiến đến \(1/3<1\), nên tỉ số ban đầu tiến về 0.

**Câu 4.** Nếu \(a_{n+1}/a_n\to1\), ta có thể kết luận dãy \(a_n\) bị chặn không?

**Đáp án:** Không. Ví dụ \(a_n=n^2\) không bị chặn nhưng tỉ số liên tiếp \((n+1)^2/n^2\) tiến đến 1.

**Câu 5.** Khi nào \(n^2+4n+10\) có cùng bậc với \(n^2\)?

**Đáp án:** Với \(n\to\infty\), tỉ số \((n^2+4n+10)/n^2\to1\), nên hai hàm cùng bậc \(\Theta(n^2)\), thậm chí tương đương tiệm cận.

**Câu 6.** Nếu giới hạn \(f(n)/g(n)\) không tồn tại, có thể so sánh tiệm cận hai hàm không?

**Đáp án:** Có. Ta vẫn có thể chứng minh các cận \(O\), \(\Omega\), \(\Theta\) bằng bất đẳng thức, hoặc dùng limsup, liminf và phân tích các trường hợp.

---

Giới hạn tỉ số cho phép chuyển một phép so sánh đại số thành kết luận về thứ bậc tăng trưởng. Hãy phân biệt tỉ số của hai hàm với tỉ số giữa hai số hạng liên tiếp, kiểm tra điều kiện áp dụng và chỉ kết luận những gì giới hạn thực sự chứng minh. Khi kết hợp các công cụ này với phân tích vòng lặp, hệ thức truy hồi và mô hình tài nguyên, ta có thể so sánh thuật toán một cách rõ ràng theo quy mô đầu vào.
