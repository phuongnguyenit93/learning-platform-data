# Kiểm tra nghiệm bằng thay ngược và đối chiếu các giá trị nhỏ

Sau khi lập được hệ thức truy hồi cho thời gian chạy, ta thường cần đoán hoặc tìm một công thức mô tả nghiệm. Một công thức nhìn có vẻ hợp lý vẫn có thể sai vì thiếu hằng số, sai trường hợp cơ sở, nhầm chỉ số hoặc bỏ qua phép làm tròn. Cách kiểm tra trực tiếp là **thay ngược** công thức ứng viên vào hệ thức truy hồi, rồi đối chiếu với các giá trị đầu tiên được tính từ định nghĩa.

Hai phép kiểm tra này bổ trợ cho nhau. Thay ngược cho biết công thức có tương thích với quy luật đệ quy hay không; tính các giá trị nhỏ giúp phát hiện lỗi biên, lỗi khởi tạo và sai lệch số học. Với nghiệm chính xác, cần kiểm tra cả hệ thức và điều kiện đầu. Với nghiệm tiệm cận như \(O(n\log n)\) hoặc \(\Theta(n)\), cần dùng bất đẳng thức và chứng minh quy nạp để xác nhận cận. Một số giá trị đầu đúng chưa phải là chứng minh cho mọi kích thước.

Bài học thuộc chương **Giải truy hồi** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần dùng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất để đánh giá thuật toán theo quy mô đầu vào. Bài học này tập trung vào việc kiểm tra nghiệm trước khi sử dụng nó để kết luận về tốc độ tăng trưởng. Sau bài học, người học có thể:

- Phân biệt nghiệm chính xác, nghiệm tiệm cận và cận trên hoặc cận dưới của truy hồi.
- Thay công thức ứng viên vào truy hồi và kiểm tra phần dư.
- Đối chiếu công thức với điều kiện đầu và một bảng giá trị nhỏ.
- Dùng quy nạp để chứng minh công thức chính xác hoặc cận tiệm cận.
- Nhận diện lỗi do hằng số, chỉ số, cơ số logarit, phép làm tròn và trường hợp cơ sở.
- Kiểm tra các nghiệm ứng viên của truy hồi tuyến tính và truy hồi chia để trị.
- Biết giới hạn của kiểm tra số nhỏ và tránh xem việc khớp vài điểm là bằng chứng đầy đủ.

## 1. Truy hồi luôn đi cùng điều kiện đầu

Một hệ thức truy hồi mô tả giá trị ở kích thước hiện tại thông qua các kích thước nhỏ hơn. Ví dụ:

\[
T(n)=T(n-1)+n,\qquad n\geq1
\]

Hệ thức này chưa xác định duy nhất một dãy nếu chưa biết giá trị ban đầu. Nếu \(T(0)=0\), ta có một dãy; nếu \(T(0)=5\), toàn bộ các giá trị sẽ khác đi một lượng 5.

Vì vậy, một bài toán truy hồi cần nêu rõ:

1. Miền của \(n\), chẳng hạn số nguyên không âm hoặc các lũy thừa của 2.
2. Quy luật truy hồi áp dụng từ kích thước nào.
3. Một hoặc nhiều điều kiện đầu, chẳng hạn \(T(0)=0\) hoặc \(T(1)=1\).
4. Đại lượng đang mô tả: số phép toán, thời gian, bộ nhớ hay một đại lượng khác.

Khi kiểm tra nghiệm, phải đối chiếu công thức với cả quy luật truy hồi lẫn mọi điều kiện đầu. Chỉ thay vào vế phải mà bỏ qua điều kiện đầu có thể chấp nhận một công thức sai.

## 2. Ba loại kết quả cần phân biệt

Một biểu thức được đề xuất làm nghiệm có thể mang một trong ba ý nghĩa:

| Loại kết quả | Điều cần kiểm tra | Ví dụ |
|---|---|---|
| Nghiệm chính xác | Đẳng thức truy hồi và tất cả điều kiện đầu | \(T(n)=n(n+1)/2\) |
| Nghiệm tiệm cận | Cận trên và cận dưới đúng từ một ngưỡng | \(T(n)=\Theta(n\log n)\) |
| Một cận | Chỉ cần chứng minh bất đẳng thức tương ứng | \(T(n)=O(n^2)\) |

Nếu đề bài yêu cầu nghiệm chính xác, một công thức chỉ cùng bậc là chưa đủ. Ngược lại, nếu mục tiêu là độ phức tạp tiệm cận, không cần tìm mọi hạng tử và hằng số chính xác, miễn là chứng minh được cận cần thiết.

Ví dụ, hai hàm \(3n^2+5n+7\) và \(n^2\) không bằng nhau, nhưng cùng thuộc \(\Theta(n^2)\). Khi phân tích thuật toán, kết luận \(\Theta(n^2)\) có thể đủ; khi giải truy hồi chính xác, ta vẫn phải giữ các số hạng và điều kiện đầu.

## 3. Thay ngược một nghiệm ứng viên

Xét truy hồi tổng quát:

\[
T(n)=F(T(n_1),T(n_2),\ldots,T(n_k),n)
\]

Giả sử ta đoán được công thức \(G(n)\). Để kiểm tra:

1. Thay \(G(n_i)\) vào các vị trí \(T(n_i)\) ở vế phải.
2. Rút gọn vế phải.
3. So sánh kết quả với \(G(n)\).
4. Kiểm tra riêng các điều kiện đầu.

Với truy hồi tuyến tính đơn giản:

\[
T(n)=T(n-1)+g(n)
\]

ta thay \(G(n-1)\) vào:

\[
G(n)\stackrel{?}{=}G(n-1)+g(n)
\]

Nếu đẳng thức đúng trên toàn miền truy hồi và \(G\) thỏa điều kiện đầu, thì \(G\) là nghiệm chính xác. Nếu chỉ có bất đẳng thức, ta có thể đang kiểm tra một cận chứ chưa phải nghiệm chính xác.

### 3.1. Phần dư khi thay ngược

Để tổ chức phép kiểm tra, có thể định nghĩa phần dư:

\[
R_G(n)=G(n)-F(G(n_1),\ldots,G(n_k),n)
\]

- Nếu \(R_G(n)=0\) trên miền áp dụng, công thức thỏa đẳng thức truy hồi.
- Nếu \(R_G(n)\geq0\), công thức có thể là một ứng viên cho cận trên, nhưng còn phải xác định chiều bất đẳng thức và điều kiện đầu.
- Nếu \(R_G(n)\leq0\), công thức có thể là một ứng viên cho cận dưới.
- Nếu phần dư đổi dấu hoặc không có quan hệ phù hợp, ứng viên chưa được xác nhận theo cách đó.

Phần dư bằng 0 vẫn chưa đủ nếu điều kiện đầu sai. Ngược lại, phần dư khác 0 không nhất thiết bác bỏ một cận tiệm cận; nó chỉ cho biết công thức không phải nghiệm chính xác của đẳng thức.

## 4. Ví dụ: truy hồi cộng thêm chỉ số

Xét:

\[
T(n)=T(n-1)+n,\quad n\geq1,\qquad T(0)=0
\]

Ta đoán nghiệm:

\[
G(n)=\frac{n(n+1)}{2}
\]

Thay ngược:

\[
G(n-1)+n
=\frac{(n-1)n}{2}+n
=\frac{n(n-1)+2n}{2}
=\frac{n(n+1)}{2}
=G(n)
\]

Đẳng thức truy hồi được thỏa mãn. Kiểm tra điều kiện đầu:

\[
G(0)=\frac{0(0+1)}2=0=T(0)
\]

Do đó công thức ứng viên phù hợp với truy hồi và điều kiện đầu. Ta có thể chứng minh đây là nghiệm duy nhất bằng quy nạp theo \(n\): trường hợp \(n=0\) đúng; nếu công thức đúng tại \(n-1\), truy hồi cho đúng công thức tại \(n\).

### 4.1. Đối chiếu các giá trị nhỏ

Tính trực tiếp từ truy hồi:

| \(n\) | Tính từ truy hồi | \(T(n)\) |
|---:|---|---:|
| 0 | Điều kiện đầu | 0 |
| 1 | \(T(0)+1\) | 1 |
| 2 | \(T(1)+2\) | 3 |
| 3 | \(T(2)+3\) | 6 |
| 4 | \(T(3)+4\) | 10 |
| 5 | \(T(4)+5\) | 15 |

Công thức \(n(n+1)/2\) cho đúng các giá trị trên. Bảng này là một phép kiểm tra nhanh; chứng minh thay ngược và quy nạp mới xác nhận công thức cho mọi \(n\) trong miền.

## 5. Ví dụ: truy hồi chia đôi có chi phí hằng số

Xét miền \(n=2^k\), với:

\[
T(n)=T(n/2)+1,\quad n>1,\qquad T(1)=1
\]

Đoán:

\[
G(n)=\log_2 n+1
\]

Thay ngược:

\[
G(n/2)+1
=\log_2(n/2)+1+1
=\log_2 n-1+2
=\log_2 n+1
=G(n)
\]

Điều kiện đầu cũng đúng:

\[
G(1)=\log_2 1+1=1=T(1)
\]

Vì thế nghiệm chính xác trên miền lũy thừa của 2 là:

\[
T(n)=\log_2 n+1
\]

### 5.1. Đối chiếu giá trị nhỏ

| \(n\) | Truy hồi | Công thức |
|---:|---:|---:|
| 1 | 1 | 1 |
| 2 | \(1+1=2\) | 2 |
| 4 | \(2+1=3\) | 3 |
| 8 | \(3+1=4\) | 4 |
| 16 | \(4+1=5\) | 5 |

Bảng cho thấy mỗi khi kích thước tăng gấp đôi, số bước tăng thêm 1. Đây là hành vi logarit.

Nếu \(n\) không phải lũy thừa của 2 và truy hồi dùng \(\lfloor n/2\rfloor\), công thức \(\log_2 n+1\) có thể không còn là nghiệm chính xác. Khi đó, cần xác định rõ quy tắc làm tròn và kiểm tra một công thức có sàn hoặc trần phù hợp, hoặc chỉ chứng minh cận \(\Theta(\log n)\).

## 6. Ví dụ: truy hồi chia đôi với chi phí tuyến tính

Xét:

\[
T(n)=T(n/2)+n,\quad n=2^k,\ n>1,\qquad T(1)=1
\]

Ta đoán:

\[
G(n)=2n-1
\]

Thay ngược:

\[
G(n/2)+n
=\left(2\frac n2-1\right)+n
=2n-1
=G(n)
\]

Điều kiện đầu:

\[
G(1)=2-1=1=T(1)
\]

Do đó:

\[
T(n)=2n-1=\Theta(n)
\]

### 6.1. Nhìn nghiệm qua khai triển

Thay truy hồi liên tiếp:

\[
\begin{aligned}
T(n)&=T(n/2)+n\\
&=T(n/4)+n/2+n\\
&=T(n/8)+n/4+n/2+n\\
&\ \vdots\\
&=T(1)+2+4+\cdots+n
\end{aligned}
\]

Tổng cấp số nhân:

\[
2+4+\cdots+n=2n-2
\]

Vì \(T(1)=1\), suy ra \(T(n)=2n-1\). Phép thay ngược xác nhận công thức; khai triển giúp hiểu vì sao tổng chi phí là tuyến tính.

## 7. Ví dụ chia để trị: \(2T(n/2)+n\)

Xét truy hồi trên miền \(n=2^k\):

\[
T(n)=2T(n/2)+n,\quad n>1,\qquad T(1)=1
\]

Một ứng viên chính xác là:

\[
G(n)=n\log_2 n+n
\]

Thay ngược:

\[
\begin{aligned}
2G(n/2)+n
&=2\left(\frac n2\log_2\frac n2+\frac n2\right)+n\\
&=n(\log_2 n-1)+n+n\\
&=n\log_2 n+n\\
&=G(n)
\end{aligned}
\]

Điều kiện đầu:

\[
G(1)=1\cdot\log_2 1+1=1=T(1)
\]

Vì vậy:

\[
T(n)=n\log_2 n+n=\Theta(n\log n)
\]

### 7.1. Bảng giá trị nhỏ

| \(n\) | Tính từ truy hồi | \(G(n)=n\log_2n+n\) |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | \(2(1)+2=4\) | 4 |
| 4 | \(2(4)+4=12\) | 12 |
| 8 | \(2(12)+8=32\) | 32 |
| 16 | \(2(32)+16=80\) | 80 |

Các giá trị khớp với công thức. Mỗi mức của cây đệ quy có tổng công việc tuyến tính theo \(n\), và có \(\log_2 n\) mức, nên tổng là \(n\log_2 n\), cộng chi phí ở lá.

## 8. Một ứng viên sai có thể bị phát hiện như thế nào?

Vẫn xét:

\[
T(n)=2T(n/2)+n
\]

Một người học có thể đoán \(G(n)=n^2\) vì truy hồi có hai bài toán con. Thay ngược:

\[
2G(n/2)+n
=2(n/2)^2+n
=\frac{n^2}{2}+n
\]

Biểu thức này không bằng \(n^2\) nói chung. Vì vậy \(n^2\) không phải nghiệm chính xác của truy hồi.

Đối chiếu bảng giá trị cũng nhanh chóng cho thấy sai lệch:

| \(n\) | Giá trị truy hồi | \(n^2\) |
|---:|---:|---:|
| 1 | 1 | 1 |
| 2 | 4 | 4 |
| 4 | 12 | 16 |
| 8 | 32 | 64 |

Hai giá trị đầu khớp nhưng các giá trị sau không khớp. Đây là ví dụ quan trọng: kiểm tra một hoặc hai đầu vào nhỏ có thể không phát hiện được công thức sai.

Ứng viên \(n^2\) còn không cùng bậc với nghiệm thực \(n\log n+n\), nên không thể dùng làm cận \(\Theta\). Tuy nhiên, \(n^2\) vẫn là một cận trên \(O(n^2)\) cho truy hồi này. Muốn dùng nó như cận trên, phải chứng minh bất đẳng thức, không được gọi nó là nghiệm chính xác.

## 9. Thay ngược để kiểm tra cận tiệm cận

Với nghiệm tiệm cận, ta thường không có đẳng thức chính xác. Mục tiêu là chứng minh:

\[
c_1f(n)\leq T(n)\leq c_2f(n)
\]

với các hằng số dương \(c_1,c_2\) và mọi \(n\) đủ lớn. Đây là cách chứng minh \(T(n)=\Theta(f(n))\).

Ta thường dùng quy nạp mạnh. Giả sử truy hồi có dạng:

\[
T(n)=aT(n/b)+g(n)
\]

với \(a\geq1\), \(b>1\), và miền kích thước phù hợp. Để chứng minh cận trên, giả sử:

\[
T(m)\leq C f(m)
\]

cho các kích thước nhỏ hơn \(n\), rồi thay vào truy hồi:

\[
T(n)\leq aC f(n/b)+g(n)
\]

Ta cần chọn \(C\) sao cho vế phải không vượt quá \(C f(n)\), đồng thời xử lý các kích thước cơ sở. Với cận dưới, làm tương tự theo chiều bất đẳng thức ngược lại.

Việc thay ngược một hàm ứng viên vào truy hồi là bước đại số; quy nạp chứng minh bất đẳng thức đó đúng cho toàn bộ miền. Hai phần phải đi cùng nhau khi chứng minh cận tiệm cận.

## 10. Ví dụ chứng minh cận bằng quy nạp

Xét:

\[
T(n)=2T(n/2)+1,\quad n=2^k,\ n>1,\qquad T(1)=1
\]

Ta đoán \(T(n)=2n-1\).

**Kiểm tra thay ngược:**

\[
2(2(n/2)-1)+1=2n-1
\]

**Kiểm tra điều kiện đầu:**

\[
2\cdot1-1=1=T(1)
\]

**Chứng minh bằng quy nạp:** trường hợp \(n=1\) đúng. Giả sử \(T(n/2)=2(n/2)-1=n-1\). Khi đó:

\[
T(n)=2(n-1)+1=2n-1
\]

Vậy công thức đúng với mọi \(n\) là lũy thừa của 2. Suy ra \(T(n)=\Theta(n)\).

Nếu chỉ cần cận, có thể chứng minh \(n\leq T(n)\leq2n-1\) bằng quy nạp: dùng giả thiết \(T(n/2)\leq n-1\) cho cận trên và \(T(n/2)\geq n/2\) cho cận dưới. Cách này suy ra \(\Theta(n)\) mà không cần trình bày lại toàn bộ phép khai triển nghiệm.

## 11. Kiểm tra các truy hồi có phép làm tròn

Trong thuật toán, kích thước bài toán con thường là \(\lfloor n/2\rfloor\) hoặc \(\lceil n/2\rceil\). Khi đó, công thức được kiểm tra phải phù hợp với miền số nguyên.

Ví dụ:

\[
T(n)=T(\lfloor n/2\rfloor)+1,\quad n>1,\qquad T(1)=1
\]

Đối với \(n\) bất kỳ, số lần chia nguyên lấy phần nguyên để đưa \(n\) về 1 là \(\lfloor\log_2 n\rfloor\). Do đó:

\[
T(n)=\lfloor\log_2 n\rfloor+1
\]

Kiểm tra với \(n=5\):

\[
5\rightarrow2\rightarrow1
\]

Có hai lời gọi chưa ở cơ sở, nên \(T(5)=3\). Công thức cho:

\[
\lfloor\log_2 5\rfloor+1=2+1=3
\]

Nếu thay bằng \(\lceil\log_2 n\rceil+1\), ta nhận được 4 khi \(n=5\), sai một đơn vị.

Với truy hồi có hai nhánh:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+n
\]

cần kiểm tra riêng cả hai kích thước con. Chỉ thay \(n/2\) cho cả hai nhánh có thể bỏ qua sai khác ở các giá trị lẻ. Sai khác này thường không làm đổi bậc tiệm cận, nhưng có thể làm công thức chính xác sai.

## 12. Đối chiếu giá trị nhỏ một cách có hệ thống

Thay vì thử ngẫu nhiên, hãy lập bảng từ điều kiện đầu và lần lượt áp dụng truy hồi. Với mỗi kích thước, ghi rõ:

1. Giá trị các bài toán con được dùng.
2. Chi phí cục bộ ở kích thước hiện tại.
3. Tổng các thành phần để có giá trị mới.
4. Giá trị do công thức ứng viên dự đoán.
5. Hiệu giữa hai giá trị.

Ví dụ cho \(T(n)=2T(n/2)+n\), \(T(1)=1\):

| \(n\) | \(2T(n/2)\) | Chi phí ngoài \(n\) | \(T(n)\) | Ứng viên \(n\log_2n+n\) |
|---:|---:|---:|---:|---:|
| 1 | — | — | 1 | 1 |
| 2 | 2 | 2 | 4 | 4 |
| 4 | 8 | 4 | 12 | 12 |
| 8 | 24 | 8 | 32 | 32 |
| 16 | 64 | 16 | 80 | 80 |

Bảng giúp phát hiện:

- Thiếu hoặc thừa một hằng số.
- Nhầm \(T(0)\) với \(T(1)\).
- Nhầm số mức với số lần gọi.
- Sai cơ số hoặc sai cách làm tròn logarit.
- Bỏ sót một nhánh hoặc chi phí ngoài lời gọi đệ quy.

Nên chọn cả kích thước nhỏ nhất, kích thước ngay trên trường hợp cơ sở, một kích thước lẻ và một vài kích thước là lũy thừa của 2 khi truy hồi có chia đôi. Những điểm này thường bộc lộ lỗi biên và lỗi làm tròn.

## 13. Kiểm tra nghiệm bằng cách khai triển truy hồi

Thay ngược thường dễ hơn khi đã có công thức ứng viên. Nếu chưa đoán được nghiệm, khai triển vài lần có thể giúp nhận ra mẫu.

Với:

\[
T(n)=T(n-1)+n,\quad T(0)=0
\]

ta có:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=T(n-3)+(n-2)+(n-1)+n\\
&=\cdots\\
&=T(0)+1+2+\cdots+n
\end{aligned}
\]

Sử dụng tổng:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

ta đoán được nghiệm. Sau đó thay ngược để xác nhận đại số và điều kiện đầu.

Với:

\[
T(n)=2T(n/2)+n
\]

khai triển theo từng mức cho thấy mỗi mức đóng góp tổng cộng \(n\), trong khi số mức là \(\log_2 n\). Vì thế ta đoán phần tăng chính là \(n\log_2 n\), rồi cộng chi phí ở các lá để tìm nghiệm chính xác.

Khai triển và thay ngược là hai thao tác khác nhau:

- **Khai triển:** đi từ truy hồi đến một biểu thức tổng hoặc một mẫu để đoán nghiệm.
- **Thay ngược:** đi từ công thức ứng viên trở lại truy hồi để xác nhận nó phù hợp.

## 14. Kiểm tra truy hồi tuyến tính bậc một

Xét dạng:

\[
T(n)=T(n-1)+g(n)
\]

Ta có thể kiểm tra ứng viên bằng sai phân:

\[
G(n)-G(n-1)\stackrel{?}{=}g(n)
\]

Ví dụ, nếu \(g(n)=2n-1\) và \(T(0)=0\), thử:

\[
G(n)=n^2
\]

Ta tính:

\[
G(n)-G(n-1)
=n^2-(n-1)^2
=2n-1
\]

Đúng với phần tăng của truy hồi; đồng thời \(G(0)=0\). Do đó:

\[
T(n)=n^2
\]

Nếu ứng viên là \(G(n)=n^2+5\), sai phân vẫn bằng \(2n-1\), nhưng \(G(0)=5\neq0\). Công thức này giải phương trình sai phân nhưng không thỏa điều kiện đầu của bài toán. Đây là lý do phải kiểm tra điều kiện đầu riêng.

## 15. Kiểm tra truy hồi tuyến tính có nhiều lời gọi trước

Với truy hồi:

\[
T(n)=T(n-1)+T(n-2)+1
\]

ta không thể kiểm tra chỉ bằng một sai phân. Phải thay cả hai giá trị ứng viên:

\[
G(n)\stackrel{?}{=}G(n-1)+G(n-2)+1
\]

Nếu ứng viên liên quan đến dãy Fibonacci, cần kiểm tra chính xác chỉ số và điều kiện đầu. Chẳng hạn, các quy ước \(F_0=0,F_1=1\) và \(F_1=1,F_2=1\) dẫn đến cách viết chỉ số khác nhau.

Với truy hồi tuyến tính có hệ số hằng, có thể đoán nghiệm từ phương trình đặc trưng. Dù tìm bằng phương pháp nào, thay ngược vẫn là bước xác nhận:

1. Thay công thức vào từng hạng \(T(n-i)\).
2. Rút gọn các lũy thừa hoặc biểu thức.
3. Kiểm tra hệ số và hằng số tự do.
4. Đối chiếu tất cả điều kiện đầu cần thiết.

Nếu nghiệm có dạng tổ hợp nhiều thành phần, cần thay toàn bộ tổ hợp; chỉ kiểm tra một nghiệm riêng lẻ có thể bỏ sót thành phần cần để khớp điều kiện đầu.

## 16. Kiểm tra cận trên và cận dưới

Khi không cần nghiệm chính xác, ta có thể kiểm tra một cận ứng viên.

Giả sử:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

Với \(n\) là lũy thừa của 2, ta chứng minh cận trên mạnh hơn bằng giả thiết quy nạp:

\[
T(m)\leq C(m\log_2m+m)
\]

Thay vào:

\[
\begin{aligned}
T(n)
&\leq 2C\left(\frac n2\log_2\frac n2+\frac n2\right)+n\\
&=Cn(\log_2n-1)+Cn+n\\
&=Cn\log_2n+n\\
&\leq C(n\log_2n+n)
\end{aligned}
\]

Trường hợp cơ sở \(m=1\) đúng vì \(T(1)=1\leq C\) khi \(C\geq1\). Vậy \(T(n)=O(n\log n+n)=O(n\log n)\) với \(n\geq2\).

Với cận dưới, dùng quy nạp tương tự. Vì \(T(1)=1\), giả sử \(T(m)\geq m\log_2m+m\) cho các kích thước nhỏ hơn. Khi đó:

\[
T(n)\geq
2\left(\frac n2\log_2\frac n2+\frac n2\right)+n
=n\log_2n+n
\]

Trường hợp cơ sở đúng với dấu bằng, nên:

\[
T(n)=\Omega(n\log n+n)=\Omega(n\log n)
\]

Kết hợp cận trên và cận dưới, ta được \(T(n)=\Theta(n\log n)\). Thay ngược kiểm tra cấu trúc đại số; quy nạp xác nhận bất đẳng thức trên toàn miền.

## 17. Khi nào bảng giá trị nhỏ không đủ?

Một bảng giá trị hữu hạn không thể chứng minh một công thức đúng với mọi \(n\) vô hạn. Có vô số hàm trùng nhau trên các điểm đã thử nhưng khác nhau ở những điểm lớn hơn.

Ví dụ, hai hàm:

\[
f(n)=n^2,\qquad
g(n)=n^2+\prod_{i=0}^{5}(n-i)
\]

trùng nhau tại \(n=0,1,2,3,4,5\), vì tích trong \(g(n)\) bằng 0 ở các điểm đó. Nhưng từ các giá trị lớn hơn, hai hàm khác nhau.

Do đó, đối chiếu giá trị nhỏ có vai trò:

- Phát hiện lỗi tính toán hoặc lỗi điều kiện đầu.
- Kiểm tra tính nhất quán của công thức ứng viên.
- Gợi ý dạng nghiệm hoặc chỉ số đúng.
- Tạo ví dụ phản chứng cho một ứng viên sai.

Nó không thay thế phép chứng minh đại số hoặc quy nạp. Một ứng viên vượt qua bảng kiểm tra vẫn cần được xác nhận trên toàn miền.

## 18. Quy trình kiểm tra một nghiệm truy hồi

Khi được cung cấp hoặc tự đoán một công thức \(G(n)\), hãy thực hiện theo trình tự:

1. **Ghi lại miền truy hồi:** \(n\) là số nguyên nào, có phải lũy thừa của 2 không, và truy hồi áp dụng từ đâu.
2. **Ghi tất cả điều kiện đầu:** không bỏ sót \(T(0)\), \(T(1)\) hoặc nhiều giá trị cơ sở.
3. **Tính một số giá trị nhỏ:** dùng chính truy hồi để lập bảng độc lập với công thức ứng viên.
4. **Thay ngược:** thay \(G\) vào mọi lời gọi con ở vế phải.
5. **Rút gọn:** kiểm tra đẳng thức hoặc xác định chiều bất đẳng thức.
6. **Kiểm tra phần dư:** xem sai khác có bằng 0, không âm hay không dương theo mục tiêu.
7. **Đối chiếu điều kiện đầu:** công thức phải khớp mọi giá trị cơ sở nếu muốn là nghiệm chính xác.
8. **Chứng minh:** dùng quy nạp hoặc một lập luận tương đương để xác nhận trên toàn miền.
9. **Rút ra bậc tăng:** chỉ sau khi nghiệm hoặc cận được xác nhận, mới bỏ các hạng tử cấp thấp và hằng số theo ký pháp tiệm cận.
10. **Ghi giả định:** nêu rõ xử lý sàn, trần, cơ số logarit và mô hình chi phí.

Nếu ứng viên không vượt qua phép thay ngược, hãy xác định nguyên nhân trước khi đoán lại: sai dạng hàm, thiếu hằng số, sai chỉ số hay sai miền áp dụng.

## 19. Những lỗi thường gặp

- **Chỉ kiểm tra vài giá trị nhỏ rồi kết luận đúng.** Các công thức khác nhau có thể trùng nhau trên một tập hữu hạn điểm.
- **Thay ngược nhưng quên điều kiện đầu.** Nghiệm của phần truy hồi chưa chắc là nghiệm của bài toán cụ thể.
- **Nhầm nghiệm chính xác với cận tiệm cận.** Cùng bậc không có nghĩa hai biểu thức bằng nhau.
- **Bỏ qua miền kích thước.** Công thức trên lũy thừa của 2 có thể không đúng chính xác với mọi số nguyên.
- **Bỏ qua sàn và trần.** \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\) có thể dẫn đến giá trị nhỏ khác nhau.
- **Sai số hạng hằng.** Một hằng số cộng không ảnh hưởng bậc \(\Theta\), nhưng có thể làm nghiệm chính xác sai.
- **Dùng bảng được tạo từ chính công thức ứng viên.** Bảng kiểm tra phải được tính độc lập từ điều kiện đầu và truy hồi.
- **Không phân biệt phần dư bằng 0 với phần dư bị chặn.** Đẳng thức chính xác và bất đẳng thức tiệm cận là hai yêu cầu khác nhau.
- **Bỏ qua trường hợp cơ sở nhiều giá trị.** Truy hồi có thể giảm hai mức hoặc chia thành nhiều kích thước con và cần nhiều điều kiện đầu.
- **Rút gọn quá sớm.** Loại bỏ hạng tử trước khi kiểm tra có thể che mất sai lệch quan trọng.

## 20. Bài tập tự luyện

**Bài 1.** Cho:

\[
T(n)=T(n-1)+2n-1,\quad n\geq1,\qquad T(0)=0
\]

Kiểm tra ứng viên \(G(n)=n^2\) bằng thay ngược và đối chiếu ba giá trị đầu tiên.

**Gợi ý đáp án:** Ta có:

\[
G(n-1)+2n-1=(n-1)^2+2n-1=n^2=G(n)
\]

Điều kiện đầu \(G(0)=0\) đúng. Các giá trị đầu là \(T(0)=0,T(1)=1,T(2)=4,T(3)=9\), khớp \(n^2\). Quy nạp theo \(n\) xác nhận công thức cho mọi \(n\geq0\).

**Bài 2.** Cho:

\[
T(n)=T(n/2)+1,\quad n=2^k,\ n>1,\qquad T(1)=1
\]

Một bạn đề xuất \(G(n)=\log_2 n\). Hãy tìm lỗi bằng cách kiểm tra điều kiện đầu và thay ngược.

**Gợi ý đáp án:** Thay ngược cho \(n>1\):

\[
G(n/2)+1=\log_2(n/2)+1=\log_2 n
\]

Phần truy hồi đúng, nhưng \(G(1)=0\neq T(1)=1\). Công thức chính xác phải là \(\log_2 n+1\).

**Bài 3.** Cho:

\[
T(n)=2T(n/2)+n,\quad n=2^k,\qquad T(1)=1
\]

Kiểm tra ứng viên \(G(n)=n^2\). Ứng viên này có thể là nghiệm chính xác không? Nó có thể là cận trên \(O(n^2)\) không?

**Gợi ý đáp án:** Thay ngược:

\[
2G(n/2)+n=n^2/2+n\neq n^2
\]

nên không phải nghiệm chính xác. Tuy nhiên nghiệm thực là \(n\log_2 n+n\), và với \(n\geq1\), biểu thức này bị chặn trên bởi một hằng số nhân với \(n^2\). Vì vậy \(O(n^2)\) là một cận trên hợp lệ nhưng lỏng.

**Bài 4.** Một truy hồi chỉ được định nghĩa cho \(n=1,2,4,8,\ldots\), với điều kiện đầu \(T(1)=1\). Vì sao không thể dùng ngay bảng \(n=1,2,3,4,5\) để xác nhận nghiệm chính xác?

**Gợi ý đáp án:** Các giá trị 3 và 5 nằm ngoài miền truy hồi đã công bố. Cần tính và kiểm tra trên miền hợp lệ, chẳng hạn \(1,2,4,8,16\). Nếu muốn mở rộng truy hồi cho mọi số nguyên, phải định nghĩa rõ cách chia và làm tròn trước.

## Kết luận

Thay ngược và đối chiếu giá trị nhỏ là hai bước kiểm tra quan trọng khi giải hệ thức truy hồi. Thay ngược xác nhận công thức có phù hợp với quy luật đệ quy; điều kiện đầu xác định đúng dãy cần tìm; bảng giá trị nhỏ giúp phát hiện lỗi biên, hằng số và chỉ số. Với nghiệm chính xác, cần chứng minh đẳng thức và điều kiện đầu, thường bằng quy nạp. Với cận tiệm cận, cần chứng minh bất đẳng thức trên toàn miền. Một vài điểm khớp chỉ là bằng chứng kiểm tra ban đầu, không thể thay cho chứng minh tổng quát.
