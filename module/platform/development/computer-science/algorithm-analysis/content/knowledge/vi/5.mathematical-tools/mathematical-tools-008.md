# Giai thừa, hệ số nhị thức và xấp xỉ Stirling

Trong phân tích thuật toán, nhiều công thức đếm chứa giai thừa và hệ số nhị thức. Giai thừa xuất hiện khi đếm số cách sắp xếp \(n\) phần tử, còn hệ số nhị thức xuất hiện khi chọn \(k\) phần tử từ \(n\) phần tử hoặc đếm số cách một thuật toán có thể chọn nhánh. Những biểu thức này tăng rất nhanh, nên cần công cụ toán học để ước lượng kích thước, so sánh tốc độ tăng và phân tích số bit cần lưu trữ.

Xấp xỉ Stirling là công cụ quan trọng để biến giai thừa thành một biểu thức dễ phân tích hơn. Kết hợp với các tính chất của hệ số nhị thức, nó giúp chứng minh cận dưới của thuật toán, ước lượng số trạng thái, phân tích xác suất và hiểu vì sao một số thuật toán vét cạn chỉ khả thi với đầu vào nhỏ.

Bài học thuộc chương **Công cụ toán** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Sau bài học, người học có thể:

- Định nghĩa và sử dụng giai thừa trong các bài toán đếm.
- Sử dụng công thức, tính chất đối xứng và hệ thức Pascal của hệ số nhị thức.
- Áp dụng xấp xỉ Stirling để ước lượng giai thừa và hệ số nhị thức khi \(n\) lớn.
- Chuyển biểu thức giai thừa sang logarit để so sánh tốc độ tăng và ước lượng số bit.
- Liên hệ các công cụ này với số hoán vị, số tập con, cây tìm kiếm và cận dưới của thuật toán.
- Phân biệt số phép toán số học với chi phí xử lý số nguyên có độ dài bit lớn.

## 1. Giai thừa và ý nghĩa tổ hợp

Với số nguyên không âm \(n\), giai thừa của \(n\), ký hiệu \(n!\), được định nghĩa:

\[
n!=
\begin{cases}
1, & n=0,\\
n(n-1)(n-2)\cdots 2\cdot1, & n\geq1.
\end{cases}
\]

Quy ước \(0!=1\) rất quan trọng trong các công thức tổ hợp. Nó thể hiện rằng có đúng một cách sắp xếp tập rỗng và một cách chọn tập con rỗng từ tập rỗng.

Giai thừa cũng thỏa mãn hệ thức:

\[
n!=n\cdot(n-1)!,\qquad n\geq1
\]

Ví dụ:

\[
4!=4\cdot3\cdot2\cdot1=24
\]

Nếu có \(n\) phần tử phân biệt và cần sắp xếp tất cả vào một hàng, vị trí đầu tiên có \(n\) lựa chọn, vị trí thứ hai còn \(n-1\) lựa chọn, tiếp tục như vậy. Theo quy tắc nhân, số hoán vị là:

\[
P(n)=n(n-1)\cdots1=n!
\]

Vì vậy, một thuật toán thử mọi hoán vị của \(n\) phần tử có \(n!\) trường hợp cần xem xét. Nếu mỗi trường hợp cần thời gian hằng số, riêng phần duyệt có thời gian \(\Theta(n!)\); nếu xử lý mỗi hoán vị còn tốn thời gian theo \(n\), cần nhân thêm chi phí cho một trường hợp. Đây là tốc độ tăng rất nhanh: thêm một phần tử mới làm số hoán vị tăng từ \(n!\) lên \((n+1)!=(n+1)n!\), tức nhân thêm hệ số \(n+1\).

### 1.1. Giai thừa tăng nhanh như thế nào?

Một vài giá trị đầu tiên:

| \(n\) | \(n!\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 7 | 5.040 |
| 8 | 40.320 |
| 10 | 3.628.800 |

Các giá trị ban đầu có vẻ nhỏ, nhưng mỗi bước nhân thêm một số tăng dần. Giai thừa tăng nhanh hơn mọi đa thức \(n^c\) với \(c\) cố định, và cuối cùng cũng tăng nhanh hơn mọi hàm mũ \(a^n\) với cơ số \(a>1\) cố định. Vì thế, thuật toán có thời gian \(O(n!)\) thường chỉ phù hợp với đầu vào rất nhỏ, trừ khi có cấu trúc đặc biệt giúp loại bỏ phần lớn trường hợp.

Không nên chỉ dựa vào một vài giá trị nhỏ để đánh giá tốc độ tăng. Các bất đẳng thức và xấp xỉ tiệm cận sẽ cho cách so sánh đáng tin cậy khi \(n\) lớn.

## 2. Hệ số nhị thức

Hệ số nhị thức \(\binom{n}{k}\), đọc là “n chọn k”, là số cách chọn một tập con gồm \(k\) phần tử từ một tập gồm \(n\) phần tử phân biệt, khi thứ tự chọn không quan trọng.

Với \(0\leq k\leq n\):

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}
\]

Nếu \(k<0\) hoặc \(k>n\), ta quy ước \(\binom{n}{k}=0\). Có thể hiểu công thức như sau: sắp xếp cả \(n\) phần tử tạo ra \(n!\) thứ tự; với cùng một tập gồm \(k\) phần tử được chọn, có \(k!\) cách đổi thứ tự bên trong nhóm được chọn và \((n-k)!\) cách đổi thứ tự bên trong nhóm còn lại mà không tạo ra lựa chọn mới. Vì vậy phải chia cho \(k!(n-k)!\).

Ví dụ, chọn 2 người từ 5 người:

\[
\binom{5}{2}=\frac{5!}{2!\,3!}
=\frac{120}{2\cdot6}=10
\]

Có 10 cặp khác nhau. Cặp An–Bình và Bình–An là cùng một lựa chọn, nên thứ tự không tạo ra kết quả mới.

### 2.1. Các tính chất quan trọng

**Hai biên của hàng.**

\[
\binom{n}{0}=\binom{n}{n}=1
\]

Có đúng một cách không chọn phần tử nào và một cách chọn tất cả phần tử.

**Tính đối xứng.**

\[
\binom{n}{k}=\binom{n}{n-k}
\]

Chọn \(k\) phần tử tương đương với quyết định \(n-k\) phần tử nào không được chọn. Tính chất này hữu ích khi \(k\) gần \(n\): ta có thể thay \(k\) bằng \(\min(k,n-k)\) để giảm số bước tính.

**Hệ thức Pascal.**

\[
\binom{n}{k}
=\binom{n-1}{k-1}+\binom{n-1}{k}
\]

Để chứng minh, chọn một phần tử đặc biệt. Mỗi tập con \(k\) phần tử hoặc có chứa phần tử đó, hoặc không chứa nó. Trường hợp có chứa cần chọn thêm \(k-1\) phần tử trong \(n-1\) phần tử còn lại; trường hợp không chứa cần chọn đủ \(k\) phần tử trong \(n-1\) phần tử. Hai trường hợp rời nhau và bao phủ mọi cách chọn.

**Tổng một hàng.**

\[
\sum_{k=0}^{n}\binom{n}{k}=2^n
\]

Mỗi phần tử trong tập \(n\) phần tử có hai lựa chọn độc lập: thuộc hoặc không thuộc một tập con. Do đó có \(2^n\) tập con. Cũng có thể suy ra công thức từ khai triển nhị thức:

\[
(1+1)^n=\sum_{k=0}^{n}\binom{n}{k}=2^n
\]

Tổng này là cơ sở để ước lượng số tập con và số trạng thái trong các thuật toán duyệt tập con.

### 2.2. Hệ số nhị thức lớn nhất

Từ hệ thức Pascal hoặc xét tỷ số hai hệ số liên tiếp:

\[
\frac{\binom{n}{k+1}}{\binom{n}{k}}
=\frac{n-k}{k+1}
\]

ta thấy các hệ số tăng khi \(k\) còn nhỏ hơn vùng giữa hàng và giảm sau vùng giữa. Vì vậy, hệ số lớn nhất nằm ở giữa:

- Nếu \(n\) chẵn, hệ số lớn nhất là \(\binom{n}{n/2}\).
- Nếu \(n\) lẻ, có hai hệ số lớn nhất bằng nhau tại \(k=(n-1)/2\) và \(k=(n+1)/2\).

Do tổng cả hàng bằng \(2^n\) và có \(n+1\) số hạng không âm, ta có cận:

\[
\binom{n}{k}\leq 2^n
\]

Đây là cận đơn giản, chưa chặt nhất cho hệ số ở giữa hàng, nhưng đủ để suy ra số bit của một hệ số nhị thức không vượt quá \(n+1\) bit.

## 3. Tính giai thừa và hệ số nhị thức

Các công thức toán học không tự quyết định cách cài đặt. Khi tính chính xác bằng chương trình, cần chọn thuật toán phù hợp với kích thước số và giới hạn kiểu dữ liệu.

### 3.1. Tính giai thừa bằng vòng lặp

~~~text
Factorial(n):
    result = 1
    for i = 2 to n:
        result = result * i
    return result
~~~

Vòng lặp thực hiện \(n-1\) phép nhân khi \(n\geq1\), nên có \(O(n)\) phép nhân số học theo mô hình đếm mỗi phép nhân là một đơn vị. Thuật toán dùng một số lượng biến phụ cố định, nên cần \(O(1)\) số nguyên phụ nếu bỏ qua số bit mà các số nguyên chiếm.

Với \(n=0\) hoặc \(n=1\), kết quả vẫn là 1 và vòng lặp không cần thực hiện phép nhân. Quy ước khởi tạo kết quả bằng 1 giúp xử lý đúng hai trường hợp này.

### 3.2. Tính hệ số nhị thức bằng quy hoạch động

Hệ thức Pascal cho phép tính một phần của tam giác Pascal:

~~~text
BinomialRow(n):
    for k = 0 to n:
        C[k] = 0
    C[0] = 1
    for i = 1 to n:
        for k = i downto 1:
            C[k] = C[k] + C[k - 1]
    return C
~~~

Vòng lặp trong chạy theo thứ tự giảm dần để giá trị ở vị trí \(C[k-1]\) vẫn thuộc hàng trước khi cập nhật. Nếu chạy tăng dần, giá trị vừa cập nhật có thể bị dùng lại trong cùng một hàng và làm sai kết quả.

Thuật toán xây dựng toàn bộ hàng thứ \(n\) dùng \(\Theta(n^2)\) phép cộng số học và \(O(n)\) ô lưu hệ số. Nếu chỉ cần một hệ số \(\binom{n}{k}\), có thể xây dựng bảng hai chiều với \(O(nk)\) phép cộng hoặc dùng mảng một chiều chỉ giữ đến chỉ số \(k\), vẫn cần \(O(nk)\) phép cộng nhưng chỉ dùng \(O(k)\) ô nhớ. Nhờ tính đối xứng, có thể thay \(k\) bằng \(\min(k,n-k)\).

### 3.3. Tính bằng công thức nhân

Có thể tính hệ số nhị thức theo công thức:

\[
\binom{n}{k}
=\prod_{i=1}^{k}\frac{n-k+i}{i}
\]

Ta nên dùng \(k'=\min(k,n-k)\) để giảm số bước. Cách tính tuần tự có thể viết:

~~~text
Binomial(n, k):
    k = min(k, n - k)
    result = 1
    for i = 1 to k:
        result = result * (n - k + i) / i
    return result
~~~

Trong số học nguyên chính xác, phép chia ở mỗi bước của công thức cập nhật này cho kết quả nguyên. Tuy nhiên, khi cài đặt, biểu thức nhân trước rồi chia có thể tạo số trung gian lớn hơn kết quả cuối; kiểu số cố định có thể tràn trước khi phép chia được thực hiện. Có thể dùng số nguyên lớn hoặc rút gọn các thừa số bằng ước chung lớn nhất trước khi nhân.

Một phương pháp khác là dùng hệ thức:

\[
\binom{n}{k}
=\binom{n}{k-1}\frac{n-k+1}{k}
\]

với các phép chia chính xác ở từng bước. Dù chọn cách nào, cần kiểm tra miền \(0\leq k\leq n\) và quy ước kết quả cho trường hợp ngoài miền nếu giao diện chương trình cho phép.

## 4. Xấp xỉ Stirling

Khi \(n\) lớn, tính trực tiếp \(n!\) tạo ra một số rất lớn. Xấp xỉ Stirling cho phép thay giai thừa bằng biểu thức có lũy thừa và căn bậc hai:

\[
n!\sim\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

Ký hiệu \(a_n\sim b_n\) có nghĩa:

\[
\lim_{n\to\infty}\frac{a_n}{b_n}=1
\]

Nói cách khác, tỷ số giữa giai thừa và biểu thức xấp xỉ tiến đến 1 khi \(n\) tăng. Công thức không khẳng định hai giá trị bằng nhau với \(n\) hữu hạn.

Một dạng có kiểm soát sai số thường dùng là:

\[
n!=\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\left(1+O\left(\frac{1}{n}\right)\right)
\]

Vì sai số tương đối giảm theo cỡ \(1/n\), xấp xỉ ngày càng sát khi \(n\) lớn. Khi chỉ cần bậc tăng trưởng, có thể dùng dạng gọn:

\[
n!=\Theta\left(\sqrt{n}\left(\frac{n}{e}\right)^n\right)
\]

### 4.1. Dạng logarit của Stirling

Lấy logarit tự nhiên hai vế:

\[
\ln(n!)=
n\ln n-n+\frac{1}{2}\ln(2\pi n)
+O\left(\frac{1}{n}\right)
\]

Nếu chỉ xét các số hạng chính:

\[
\ln(n!)=n\ln n-n+O(\ln n)
\]

Đổi sang logarit cơ số 2:

\[
\log_2(n!)=
n\log_2 n-n\log_2 e
+\frac{1}{2}\log_2(2\pi n)
+O\left(\frac{1}{n}\right)
\]

Dạng logarit rất hữu ích vì logarit biến tích thành tổng:

\[
\ln(n!)=\sum_{i=1}^{n}\ln i
\]

Ta có thể tính logarit của giai thừa mà không tạo ra giá trị \(n!\) khổng lồ. Đây là cách thực tế để so sánh các giai thừa, tính xác suất rất nhỏ hoặc kiểm tra xem một kết quả có vượt phạm vi số nguyên máy hay không.

### 4.2. Ví dụ sử dụng Stirling

Giả sử một thuật toán liệt kê mọi hoán vị của \(n\) phần tử. Số trường hợp là \(n!\). Dùng Stirling:

\[
n!\approx\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

Phần chi phối là \((n/e)^n\), còn căn bậc hai là thừa số chậm hơn. Vì vậy, số trường hợp tăng theo cấp giai thừa, lớn hơn mọi hàm mũ cơ số cố định khi \(n\) đủ lớn.

Nếu chỉ muốn biết số bit cần để biểu diễn \(n!\), ta dùng:

\[
\operatorname{bits}(n!)=
\lfloor\log_2(n!)\rfloor+1
=\Theta(n\log n)
\]

Đây là kết quả quan trọng: chỉ riêng kết quả của phép tính giai thừa đã cần số bit tăng theo \(n\log n\). Do đó, không thể giả định một số nguyên giai thừa luôn chiếm một từ máy cố định khi \(n\) tăng không giới hạn.

## 5. Xấp xỉ hệ số nhị thức bằng Stirling

Thay công thức Stirling vào:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}
\]

và giả sử \(k\) cùng \(n-k\) đều tăng, ta thu được xấp xỉ:

\[
\binom{n}{k}\approx
\frac{1}{\sqrt{2\pi}}
\sqrt{\frac{n}{k(n-k)}}
\frac{n^n}{k^k(n-k)^{n-k}}
\]

Đặt \(p=k/n\), với \(0<p<1\). Khi đó:

\[
\binom{n}{pn}\approx
\frac{1}{\sqrt{2\pi n p(1-p)}}
\cdot
\frac{1}{p^{pn}(1-p)^{n(1-p)}}
\]

Một cách viết gọn hơn dùng hàm entropy nhị phân:

\[
H(p)=-p\ln p-(1-p)\ln(1-p)
\]

Khi \(p\) cố định trong khoảng \((0,1)\) và \(k=pn\) là số nguyên:

\[
\binom{n}{pn}\approx
\frac{e^{nH(p)}}{\sqrt{2\pi n p(1-p)}}
\]

Xấp xỉ này cho thấy hệ số nhị thức có tốc độ tăng mũ theo \(n\) khi tỷ lệ \(p\) cố định nằm bên trong khoảng \((0,1)\). Hệ số trước mũ đóng vai trò hiệu chỉnh theo cỡ \(1/\sqrt n\).

### 5.1. Hệ số ở giữa hàng

Khi \(n=2m\), hệ số lớn nhất là:

\[
\binom{2m}{m}
=\frac{(2m)!}{(m!)^2}
\]

Áp dụng Stirling:

\[
\binom{2m}{m}
\sim\frac{4^m}{\sqrt{\pi m}}
\]

Nếu viết theo \(n=2m\):

\[
\binom{n}{n/2}
\sim 2^n\sqrt{\frac{2}{\pi n}}
\]

Vì thế, hệ số nhị thức lớn nhất có cỡ \(2^n/\sqrt n\). Nó nhỏ hơn tổng \(2^n\) một hệ số căn bậc hai, nhưng vẫn tăng theo hàm mũ.

### 5.2. Ví dụ: xác suất số mặt ngửa

Tung đồng xu cân bằng \(n\) lần. Có \(2^n\) chuỗi kết quả có khả năng như nhau. Số chuỗi có đúng \(k\) lần ngửa là \(\binom{n}{k}\). Do đó:

\[
P(X=k)=\frac{\binom{n}{k}}{2^n}
\]

Với \(n=2m\) và \(k=m\), xác suất có đúng một nửa số lần ngửa xấp xỉ:

\[
P(X=m)
=\frac{\binom{2m}{m}}{2^{2m}}
\sim\frac{1}{\sqrt{\pi m}}
\]

Theo \(n\), biểu thức tương đương \(\sqrt{2/(\pi n)}\). Kết quả cho thấy xác suất đúng tại một giá trị trung tâm giảm theo \(1/\sqrt n\), dù số cách tạo ra kết quả trung tâm là rất lớn. Tổng xác suất của mọi giá trị \(k\) vẫn bằng 1.

## 6. Giai thừa, hệ số nhị thức và số bit

Trong mô hình RAM đơn giản, một phép cộng hoặc phép nhân số nguyên trong một từ máy thường được tính là \(O(1)\). Nhưng \(n!\) và các hệ số nhị thức có thể lớn hơn rất nhiều phạm vi của một từ máy. Khi cần tính chính xác, phải xét độ dài bit của các số trung gian.

### 6.1. Số bit của giai thừa

Độ dài bit của một số nguyên dương \(x\) là:

\[
\operatorname{bits}(x)=\lfloor\log_2 x\rfloor+1
\]

Từ Stirling:

\[
\log_2(n!)=n\log_2 n-n\log_2 e+O(\log n)
\]

vì vậy:

\[
\operatorname{bits}(n!)=\Theta(n\log n)
\]

Kết quả này có nghĩa dung lượng để lưu chính xác giai thừa tăng nhanh hơn tuyến tính theo số đầu vào \(n\). Nếu dùng số nguyên độ rộng cố định, phép tính sẽ tràn khi \(n\) vượt một ngưỡng phụ thuộc kiểu số.

### 6.2. Số bit của hệ số nhị thức

Do:

\[
1\leq\binom{n}{k}\leq2^n
\]

với \(0\leq k\leq n\), số bit của hệ số nhị thức không vượt quá \(n+1\). Với hệ số ở giữa hàng, xấp xỉ Stirling cho thấy giá trị có cỡ \(2^n/\sqrt n\), nên số bit là \(\Theta(n)\).

Điều này khác với giai thừa: \(n!\) cần \(\Theta(n\log n)\) bit, còn một hệ số nhị thức trong hàng thứ \(n\) cần nhiều nhất \(O(n)\) bit.

### 6.3. Vì sao số phép nhân chưa phải toàn bộ chi phí?

Thuật toán vòng lặp tính \(n!\) có \(n-1\) phép nhân số học. Đây là số phép toán trong mô hình đơn vị. Nhưng toán hạng và kết quả lớn dần qua từng bước. Phép nhân hai số có \(b\) bit không nhất thiết có chi phí hằng số; chi phí phụ thuộc thuật toán nhân và độ dài bit của hai toán hạng.

Vì vậy, khi phân tích chính xác:

- Có thể báo cáo số phép toán số học theo mô hình RAM từ máy có giới hạn rõ ràng.
- Nếu số nguyên có độ dài tăng theo \(n\), cần dùng mô hình độ phức tạp bit.
- Cần tính độ dài bit của số trung gian, phép nhân, phép chia và chi phí cấp phát bộ nhớ lớn.

Tương tự, quy hoạch động tính hệ số nhị thức bằng \(O(nk)\) phép cộng số học không có nghĩa tổng chi phí bit cũng là \(O(nk)\). Các số được cộng có thể dài đến \(O(n)\) bit. Việc cộng số nguyên nhiều bit cần thời gian phụ thuộc độ dài đó.

## 7. Ứng dụng trong phân tích thuật toán

### 7.1. Cận dưới cho sắp xếp bằng so sánh

Một thuật toán sắp xếp \(n\) phần tử phân biệt phải phân biệt \(n!\) thứ tự đầu vào có thể có. Trong mô hình cây quyết định so sánh, mỗi phép so sánh có tối đa hai kết quả. Cây có chiều cao \(h\) có nhiều nhất \(2^h\) lá. Muốn có ít nhất \(n!\) lá:

\[
2^h\geq n!
\]

Lấy logarit:

\[
h\geq\log_2(n!)
\]

Theo Stirling:

\[
\log_2(n!)=\Theta(n\log n)
\]

Do đó, mọi thuật toán sắp xếp dựa trên so sánh đều cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất. Đây là cận dưới của mô hình so sánh; thuật toán khai thác miền giá trị hoặc cấu trúc đặc biệt có thể dùng mô hình khác.

### 7.2. Duyệt tập con

Một tập gồm \(n\) phần tử có \(2^n\) tập con. Nếu thuật toán cần liệt kê từng tập con một cách tường minh, riêng số lượng kết quả đã là \(2^n\). Nếu mỗi tập con cần được xuất đầy đủ, tổng lượng dữ liệu xuất có thể còn lớn hơn vì mỗi tập con chứa một số phần tử khác nhau.

Hệ số nhị thức cho biết có bao nhiêu tập con với kích thước cố định \(k\). Nếu thuật toán chỉ xét các tập con có đúng \(k\) phần tử, số trường hợp là \(\binom{n}{k}\), thường nhỏ hơn \(2^n\), nhưng vẫn có thể tăng theo hàm mũ khi \(k\) ở gần giữa hàng.

### 7.3. Không gian trạng thái và xác suất

Hệ số nhị thức thường xuất hiện khi đếm số cách chọn vị trí, số lần thành công hoặc số trạng thái có cùng số thành phần được chọn. Trong phân tích xác suất, nó là thành phần của phân phối nhị thức. Trong thuật toán, nó giúp ước lượng số trạng thái cần duyệt hoặc số nhánh có cùng độ sâu.

Khi số trạng thái rất lớn, Stirling và logarit giúp tính gần đúng xác suất, entropy hoặc số bit thông tin mà không phải tạo tất cả trạng thái.

## 8. So sánh giai thừa với các tốc độ tăng khác

Một số lớp tốc độ tăng thường gặp:

\[
1,\quad \log n,\quad n,\quad n\log n,\quad
n^2,\quad 2^n,\quad n!
\]

Với \(n\) đủ lớn, thứ tự tăng dần của các lớp trên là như đã viết. Giai thừa cuối cùng vượt mọi hàm mũ có cơ số cố định. Có thể thấy trực tiếp bằng tỷ số:

\[
\frac{(n+1)!}{n!}=n+1
\]

Trong khi tỷ số giữa hai giá trị liên tiếp của \(a^n\) luôn là \(a\), tỷ số của giai thừa tăng không giới hạn. Điều này giải thích vì sao số hoán vị tăng nhanh hơn \(2^n\) khi \(n\) đủ lớn.

Không nên hiểu thứ tự tiệm cận là một dự đoán chính xác cho mọi kích thước nhỏ. Hằng số, chi phí triển khai và giới hạn bộ nhớ có thể khiến thuật toán có bậc thấp hơn chạy chậm hơn trên các đầu vào nhỏ. Ký pháp tiệm cận mô tả xu hướng khi kích thước tăng.

## 9. Cách dùng logarit để tránh số quá lớn

Giả sử cần so sánh hai biểu thức chứa giai thừa, chẳng hạn:

\[
A=\frac{n!}{a!\,b!},\qquad
B=\frac{r!}{c!\,d!}
\]

Thay vì tính trực tiếp các giai thừa, có thể so sánh logarit:

\[
\ln A=\ln(n!)-\ln(a!)-\ln(b!)
\]

\[
\ln B=\ln(r!)-\ln(c!)-\ln(d!)
\]

Vì hàm logarit tăng nghiêm ngặt, \(A>B\) khi và chỉ khi \(\ln A>\ln B\). Có thể tính \(\ln(n!)\) bằng tổng \(\sum_{i=1}^{n}\ln i\) hoặc dùng Stirling nếu chỉ cần xấp xỉ.

Khi dùng số thực dấu phẩy động, phép trừ các logarit gần nhau có thể làm mất độ chính xác tương đối. Nếu cần kết quả chính xác hoặc hai giá trị rất gần nhau, nên dùng số nguyên lớn, số học độ chính xác cao hoặc một phương pháp so sánh phân số chính xác.

Logarit cũng giúp ước lượng số bit. Nếu một kết quả có giá trị xấp xỉ \(x\), số bit cần lưu là khoảng \(\log_2 x\). Không cần tạo toàn bộ số \(x\) mới biết quy mô bộ nhớ cần thiết.

## 10. Những sai lầm thường gặp

- **Quên quy ước \(0!=1\).** Điều này làm sai các công thức tổ hợp ở biên.
- **Nhầm hoán vị với tổ hợp.** Hoán vị quan tâm thứ tự, còn tổ hợp chỉ quan tâm tập phần tử được chọn.
- **Quên điều kiện \(0\leq k\leq n\).** Công thức hệ số nhị thức chỉ áp dụng trong miền này nếu chưa mở rộng định nghĩa.
- **Tính \(\binom{n}{k}\) với \(k\) lớn hơn cần thiết.** Dùng tính đối xứng để thay \(k\) bằng \(\min(k,n-k)\).
- **Xem xấp xỉ Stirling là đẳng thức chính xác.** Đây là xấp xỉ tiệm cận; sai số tương đối giảm khi \(n\) tăng.
- **Bỏ qua hệ số căn bậc hai trong xấp xỉ.** Nếu cần cận chặt hoặc xác suất gần chính xác, số hạng \(\sqrt{2\pi n}\) có ý nghĩa.
- **Tính trực tiếp giai thừa rất lớn chỉ để so sánh.** Logarit thường đủ để so sánh quy mô và tránh tràn số.
- **Đếm phép nhân nhưng bỏ qua độ dài bit.** Với số nguyên lớn, một phép nhân có thể tốn nhiều hơn một đơn vị thời gian.
- **Suy ra thuật toán nhanh chỉ từ công thức đóng.** Biểu thức ngắn như \(n!\) vẫn biểu thị một số có kích thước rất lớn; cần phân biệt chi phí tính, lưu và xuất giá trị.

## 11. Quy trình áp dụng trong bài phân tích

Khi gặp biểu thức giai thừa hoặc hệ số nhị thức, hãy thực hiện:

1. Xác định ý nghĩa đếm: sắp xếp, chọn phần tử, chọn vị trí hay số trạng thái.
2. Kiểm tra miền giá trị và các trường hợp biên như \(n=0\), \(k=0\), \(k=n\).
3. Dùng tính đối xứng hoặc hệ thức Pascal để đơn giản hóa biểu thức nếu phù hợp.
4. Nếu \(n\) lớn, dùng Stirling để ước lượng tốc độ tăng hoặc lấy logarit để tránh tạo số khổng lồ.
5. Nếu kết quả được tính chính xác, ước lượng số bit và chọn kiểu số đủ lớn.
6. Nêu rõ đang đếm phép toán số học hay thao tác bit.
7. Chuyển kết quả về cận tiệm cận phù hợp với câu hỏi: \(O\), \(\Omega\) hay \(\Theta\).

## 12. Bài tập tự luyện

**Bài 1.** Một thuật toán liệt kê mọi cách sắp xếp của 6 phần tử phân biệt. Có bao nhiêu trường hợp cần xét? Nếu tăng lên 7 phần tử, số trường hợp tăng theo hệ số nào?

**Gợi ý đáp án:** Với 6 phần tử có \(6!=720\) hoán vị. Với 7 phần tử có \(7!=5.040\) hoán vị. Số trường hợp tăng theo hệ số \(7!/6!=7\).

**Bài 2.** Có bao nhiêu cách chọn 3 phần tử từ 8 phần tử phân biệt? Hãy dùng tính đối xứng để viết lại hệ số nhị thức với chỉ số nhỏ hơn.

**Gợi ý đáp án:**

\[
\binom{8}{3}=\binom{8}{8-3}
=\binom{8}{5}
=\frac{8\cdot7\cdot6}{3\cdot2\cdot1}=56
\]

**Bài 3.** Dùng Stirling để nêu bậc tăng của số bit cần lưu \(n!\).

**Gợi ý đáp án:** Từ \(\ln(n!)=n\ln n-n+O(\ln n)\), đổi sang logarit cơ số 2 cho \(\log_2(n!)=\Theta(n\log n)\). Số bit là \(\lfloor\log_2(n!)\rfloor+1\), nên cũng thuộc \(\Theta(n\log n)\).

**Bài 4.** Vì sao số phép cộng để xây dựng một hàng tam giác Pascal không đủ để mô tả đầy đủ thời gian chạy khi \(n\) lớn?

**Gợi ý đáp án:** Số phép cộng số học có thể là \(O(n^2)\) nếu xây dựng cả hàng bằng cách cập nhật các phần tử trước đó. Nhưng các hệ số ở giữa hàng có thể cần \(\Theta(n)\) bit. Một phép cộng các số nguyên dài như vậy có chi phí phụ thuộc số bit; cần phân tích theo mô hình bit thay vì xem mỗi phép cộng là \(O(1)\).

## Kết luận

Giai thừa đếm số cách sắp xếp và tăng rất nhanh; hệ số nhị thức đếm số cách chọn, có tính đối xứng, hệ thức Pascal và tổng một hàng bằng \(2^n\). Xấp xỉ Stirling biến giai thừa lớn thành biểu thức dễ phân tích, đồng thời cho phép tính logarit và số bit cần lưu. Trong phân tích thuật toán, các công cụ này hỗ trợ chứng minh cận dưới cho sắp xếp, ước lượng không gian trạng thái và đánh giá thuật toán vét cạn. Khi tính chính xác các giá trị lớn, cần xét chi phí bit và khả năng tràn số, thay vì chỉ đếm số phép toán số học.
