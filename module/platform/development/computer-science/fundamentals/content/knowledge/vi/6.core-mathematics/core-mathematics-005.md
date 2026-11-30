# Dãy, tổng, tích và những quy luật tăng trưởng cơ bản

> **Chương:** Toán học cốt lõi  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Giả sử một chương trình phải xử lý một triệu bản ghi. Nếu số bước tăng **tuyến tính** theo số bản ghi, tăng dữ liệu gấp đôi thường khiến khối lượng công việc tăng khoảng gấp đôi. Nếu chương trình cần so sánh **mọi cặp bản ghi**, số công việc có thể tăng xấp xỉ gấp bốn. Còn nếu mỗi bước loại bỏ một nửa dữ liệu còn phải xét, số bước chỉ tăng thêm khoảng một khi kích thước đầu vào gấp đôi. Những khác biệt này bắt nguồn từ các quy luật của **dãy, tổng, tích và hàm tăng trưởng**.

Bài học cung cấp công cụ toán học để trả lời câu hỏi “Cần bao nhiêu bước khi dữ liệu lớn lên?”, không phụ thuộc vào một ngôn ngữ lập trình cụ thể. Đây là cầu nối từ toán học đến thuật toán, cấu trúc dữ liệu, độ phức tạp, hệ điều hành, mạng và cơ sở dữ liệu.

Sau bài này, bạn có thể:

1. Đọc và viết dãy số bằng chỉ số; phân biệt số hạng, độ dài và chỉ số bắt đầu.
2. Nhận diện cấp số cộng, cấp số nhân và các dãy được định nghĩa truy hồi.
3. Tính tổng bằng ký hiệu \(\sum\), tích bằng \(\prod\), cùng những công thức cơ bản.
4. Giải thích bằng trực giác hoặc chứng minh ngắn các tổng \(1+2+\cdots+n\), tổng cấp số nhân và tổng điều hòa.
5. Phân biệt tốc độ tăng trưởng \(1\), \(\log n\), \(n\), \(n\log n\), \(n^2\), \(2^n\) và \(n!\).
6. Dùng các công cụ đó để phân tích vòng lặp và những truy hồi đơn giản, đồng thời biết giới hạn của mô hình độ phức tạp.

## 1. Dãy là gì? Giá trị phụ thuộc vào vị trí

Một **dãy** (*sequence*) là tập hợp các giá trị có **thứ tự** và được đánh chỉ số. Ví dụ:

\[
2,\ 5,\ 8,\ 11,\ 14,\dots
\]

Ta có thể ký hiệu \(a_0=2\), \(a_1=5\), \(a_2=8\), ... và dùng công thức:

\[
a_k=2+3k,\qquad k=0,1,2,\dots
\]

**Chỉ số** \(k\) cho biết vị trí; **giá trị** \(a_k\) là phần tử tại vị trí đó. Không nên nhầm \(a_k\) với \(k\). Trong lập trình, mảng thường đánh chỉ số từ **0**, còn nhiều công thức toán học đánh chỉ số từ **1**; cả hai đều đúng nếu ghi rõ phạm vi.

| Chỉ số \(k\) | 0 | 1 | 2 | 3 | 4 |
|---:|---:|---:|---:|---:|---:|
| Số hạng \(a_k=2+3k\) | 2 | 5 | 8 | 11 | 14 |

### 1.1. Hai cách mô tả một dãy

**Công thức tường minh** cho phép tính trực tiếp số hạng theo chỉ số:

\[
a_k=2+3k.
\]

**Quy tắc truy hồi** xác định số hạng dựa vào số hạng trước:

\[
a_0=2,\qquad a_{k+1}=a_k+3.
\]

Hai cách cho cùng dãy. Công thức tường minh hữu ích khi muốn lấy ngay phần tử thứ \(k\); truy hồi gần với cách triển khai vòng lặp hoặc mô hình một trạng thái được cập nhật qua từng bước.

Ví dụ truy hồi không đơn giản như cấp số cộng là dãy Fibonacci:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}\ \ (n\ge2).
\]

Các số hạng đầu là **0, 1, 1, 2, 3, 5, 8, ...**. Công thức này mô tả quan hệ giữa các số hạng, nhưng **không tự nói** phải tính chúng bằng đệ quy hay vòng lặp: cùng một dãy có thể được tính bằng những thuật toán có chi phí rất khác nhau.

### 1.2. Dãy hữu hạn và dãy vô hạn

Một dãy hữu hạn có \(n\) phần tử, ví dụ \(a_0,a_1,\ldots,a_{n-1}\). Một dãy vô hạn tiếp tục cho mọi chỉ số trong miền đã quy định. Khi viết tổng hay tích, phải làm rõ số hạng bắt đầu và kết thúc.

Hai cách viết:

\[
\sum_{i=0}^{n-1} a_i \qquad\text{và}\qquad
\sum_{i=1}^{n} a_i
\]

đều có **n số hạng**, nhưng chúng lấy **các chỉ số khác nhau**. Nếu \(a_i=i\), tổng thứ nhất là \(0+1+\cdots+(n-1)\), còn tổng thứ hai là \(1+2+\cdots+n\). Sai lệch ở ranh giới chỉ số là nguồn phổ biến của lỗi *off-by-one* trong thuật toán.

## 2. Cấp số cộng: mỗi bước thêm một lượng cố định

**Cấp số cộng** (*arithmetic progression*) là dãy có hiệu giữa hai số hạng liên tiếp bằng một hằng số \(d\):

\[
a_{k+1}-a_k=d.
\]

Nếu bắt đầu tại \(a_0\), số hạng thứ \(k\) là:

\[
\boxed{a_k=a_0+kd.}
\]

Ví dụ dãy **3, 7, 11, 15, 19** có \(a_0=3\), \(d=4\); số hạng thứ năm theo cách đếm từ một (chỉ số \(k=4\)) là \(3+4\times4=19\).

### 2.1. Tổng n số hạng đầu của cấp số cộng

Với \(n\ge0\) số hạng \(a_0,\ldots,a_{n-1}\):

\[
S_n=a_0+a_1+\cdots+a_{n-1}
=\frac{n\bigl(2a_0+(n-1)d\bigr)}{2}.
\]

Cũng có thể viết:

\[
\boxed{S_n=\frac{n(a_0+a_{n-1})}{2}.}
\]

Cách hiểu trực quan: ghép số hạng đầu với số hạng cuối, số thứ hai với số áp cuối; mỗi cặp có cùng tổng \(a_0+a_{n-1}\). Công thức vẫn đúng khi \(n\) lẻ vì số hạng giữa bằng trung bình của đầu và cuối.

Với dãy **3, 7, 11, 15, 19**:

\[
S_5=\frac{5(3+19)}2=55.
\]

Trong lập trình, dãy tăng đều thường xuất hiện khi duyệt các chỉ số theo bước nhảy cố định, tăng bộ đếm, tạo lịch lấy mẫu hoặc phân chia một khoảng thành các mốc cách đều nhau.

## 3. Cấp số nhân: mỗi bước nhân một tỷ lệ cố định

**Cấp số nhân** (*geometric progression*) là dãy mà mỗi số hạng sau bằng số trước nhân với một hằng số \(r\):

\[
b_{k+1}=r b_k,\qquad b_k=b_0 r^k.
\]

Ví dụ với \(b_0=2\), \(r=3\), ta được **2, 6, 18, 54, ...**. Số hạng thứ tư (chỉ số 3) là \(2\times3^3=54\).

### 3.1. Tổng hữu hạn của cấp số nhân

Với \(n\) số hạng đầu, \(r\ne1\):

\[
G_n=b_0+b_0r+\cdots+b_0r^{n-1}
=b_0\,\frac{1-r^n}{1-r}.
\]

Một cách viết tương đương là:

\[
\boxed{G_n=b_0\,\frac{r^n-1}{r-1}\quad(r\ne1).}
\]

**Chứng minh ngắn:** lấy \(G_n=b_0+b_0r+\cdots+b_0r^{n-1}\), nhân hai vế với \(r\), rồi trừ:

\[
\begin{aligned}
rG_n&=b_0r+b_0r^2+\cdots+b_0r^n,\\
G_n-rG_n&=b_0-b_0r^n,\\
(1-r)G_n&=b_0(1-r^n).
\end{aligned}
\]

Chia cho \(1-r\) khi \(r\ne1\) cho công thức đã nêu.

Nếu **\(r=1\)**, tất cả số hạng bằng \(b_0\), nên **\(G_n=nb_0\)**. Không được thế \(r=1\) vào phân thức có mẫu \(1-r\).

Với **2, 6, 18, 54**, tổng là:

\[
G_4=2\frac{3^4-1}{3-1}=2\times40=80.
\]

### 3.2. Tổng các lũy thừa của 2

Trường hợp đặc biệt rất thường gặp:

\[
\boxed{1+2+4+\cdots+2^{k-1}=2^k-1,\qquad k\ge0.}
\]

Ví dụ \(1+2+4+8=15=2^4-1\). Đây là công thức giúp đếm tổng số nút của một cây nhị phân đầy đủ theo số tầng, hoặc tổng kích thước dữ liệu khi một bộ đệm được nhân đôi nhiều lần.

Khi \(r>1\), **số hạng cuối chi phối quy mô tổng**: đối với \(r\) cố định, \(G_n\) tăng cùng bậc với \(r^n\) khi \(b_0>0\). Khi \(0<r<1\), các số hạng nhỏ dần; tổng hữu hạn bị chặn và tiến gần một giá trị giới hạn:

\[
\sum_{k=0}^{\infty} b_0r^k=\frac{b_0}{1-r}
\quad\text{nếu }|r|<1.
\]

Đây là **tổng vô hạn** có điều kiện hội tụ, khác với tổng hữu hạn. Nếu \(|r|\ge1\), không thể áp dụng công thức tổng vô hạn này một cách tổng quát.

## 4. Ký hiệu tổng \(\sum\): viết gọn và đếm chính xác

Ký hiệu:

\[
\sum_{i=a}^{b} f(i)
\]

nghĩa là cộng các giá trị \(f(a),f(a+1),\ldots,f(b)\) khi \(a\le b\) và bước tăng mặc định là 1.

Ví dụ:

\[
\sum_{i=1}^{4}i^2
=1^2+2^2+3^2+4^2=30.
\]

Trong phân tích thuật toán, tổng dùng để mô tả số thao tác tích lũy qua các lần lặp. Nếu vòng thứ \(i\) thực hiện \(f(i)\) phép toán, tổng số phép toán là \(\sum f(i)\).

### 4.1. Các tính chất cơ bản

Với hằng số \(c\):

\[
\sum_{i=a}^{b}c\,f(i)
=c\sum_{i=a}^{b}f(i).
\]

Với hai hàm \(f,g\):

\[
\sum_{i=a}^{b}\bigl(f(i)+g(i)\bigr)
=\sum_{i=a}^{b}f(i)+\sum_{i=a}^{b}g(i).
\]

Và khi có \(n\) số hạng:

\[
\sum_{i=1}^{n}c=cn.
\]

Cẩn thận: nói chung **tổng không phân phối qua phép nhân** theo cách \(\sum f(i)g(i)=(\sum f(i))(\sum g(i))\). Vế phải chứa thêm nhiều tích chéo nên thường không bằng vế trái.

### 4.2. Tổng rỗng

Theo quy ước toán học thông dụng, nếu miền chỉ số **không có phần tử**, tổng bằng **0**:

\[
\sum_{i=1}^{0} f(i)=0.
\]

Điều này phù hợp với vòng lặp không chạy lần nào: nếu biến đếm bắt đầu bằng 0 và không thực hiện phép cộng nào, tổng vẫn là 0. Quy ước giúp các công thức và thuật toán xử lý trường hợp \(n=0\) gọn gàng.

## 5. Những tổng cơ bản phải nhận ra

### 5.1. Tổng các số nguyên từ 1 đến n

\[
\boxed{\sum_{i=1}^{n}i=\frac{n(n+1)}2.}
\]

Ví dụ:

\[
1+2+3+4+5=15=\frac{5\times6}2.
\]

**Lập luận ghép cặp:** đặt \(S=1+2+\cdots+n\); viết ngược lại \(S=n+(n-1)+\cdots+1\). Cộng theo vị trí có \(n\) cặp, mỗi cặp tổng \(n+1\):

\[
2S=n(n+1)\quad\Longrightarrow\quad S=\frac{n(n+1)}2.
\]

Công thức dùng trực tiếp khi đếm số cặp chỉ số \(i<j\) trong \(n\) phần tử: phần tử đầu ghép với \(n-1\) phần tử, phần tử thứ hai ghép với \(n-2\), ...:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2.
\]

Đây cũng là số cạnh của đồ thị vô hướng đầy đủ có \(n\) đỉnh, hoặc số cặp không có thứ tự lấy từ \(n\) phần tử phân biệt.

### 5.2. Tổng chỉ số bắt đầu từ 0

\[
\boxed{\sum_{i=0}^{n-1}i=\frac{n(n-1)}2,\qquad n\ge0.}
\]

Ví dụ n = 5: \(0+1+2+3+4=10\). Đừng dùng nhầm công thức \(n(n+1)/2\) cho vòng lặp chạy từ **0 đến n−1**.

### 5.3. Tổng các số lẻ đầu tiên

\[
\boxed{\sum_{i=0}^{n-1}(2i+1)=n^2.}
\]

Ví dụ \(1+3+5+7=16=4^2\). Có thể hình dung mỗi số lẻ mới là **dải ô vuông** cần thêm để biến hình vuông cạnh \(n-1\) thành hình vuông cạnh \(n\).

### 5.4. Tổng bình phương

\[
\boxed{\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6.}
\]

Ví dụ \(1^2+2^2+3^2+4^2=1+4+9+16=30\). Với n lớn, tử số có bậc \(n^3\), nên tổng này tăng theo **\(\Theta(n^3)\)**.

### 5.5. Tổng lập phương

\[
\boxed{\sum_{i=1}^{n}i^3
=\left(\frac{n(n+1)}2\right)^2.}
\]

Ví dụ \(1+8+27=36=(1+2+3)^2\). Tổng lập phương tăng theo **\(\Theta(n^4)\)**.

### 5.6. Tổng rút gọn (*telescoping sum*)

Nếu số hạng có dạng hiệu của hai giá trị liên tiếp:

\[
\sum_{i=1}^{n}\bigl(g(i+1)-g(i)\bigr)
=g(n+1)-g(1),
\]

vì các số hạng ở giữa triệt tiêu nhau.

Ví dụ:

\[
\sum_{i=1}^{n}\frac{1}{i(i+1)}
=\sum_{i=1}^{n}\left(\frac1i-\frac1{i+1}\right)
=1-\frac1{n+1}.
\]

Tổng rút gọn thường xuất hiện khi phân tích sự thay đổi trạng thái: nếu mỗi bước làm đại lượng \(g\) tăng từ \(g(i)\) lên \(g(i+1)\), tổng độ tăng sau nhiều bước chỉ là **mức cuối trừ mức đầu**.

## 6. Tổng điều hòa và tăng trưởng logarit

**Tổng điều hòa** là:

\[
H_n=\sum_{i=1}^{n}\frac1i
=1+\frac12+\frac13+\cdots+\frac1n,\qquad n\ge1.
\]

Không có công thức đa thức đơn giản như tổng cấp số cộng. Dù có \(n\) số hạng, \(H_n\) tăng rất chậm. Có các chặn hữu ích:

\[
\boxed{\ln(n+1)\le H_n\le1+\ln n,\qquad n\ge1.}
\]

Các bất đẳng thức có thể thấy bằng cách so sánh diện tích dưới đường cong \(y=1/x\) với các hình chữ nhật chiều rộng 1. Vì hai chặn đều tăng như \(\ln n\), ta có:

\[
H_n=\Theta(\log n).
\]

Trong ký hiệu **\(\Theta\)**, cơ số logarit là một hằng số lớn hơn 1, nên \(\log_2 n\) và \(\ln n\) chỉ khác một hệ số hằng.

### 6.1. Vì sao tổng điều hòa xuất hiện trong thuật toán?

Giả sử một quá trình có nhiều nhóm công việc: ở bước thứ \(i\), chi phí trung bình tỷ lệ với \(1/i\). Tổng chi phí tương ứng \(H_n\), do đó tăng theo logarit thay vì tuyến tính. Một ví dụ khác là các chứng minh kỳ vọng về số lần cập nhật kỷ lục khi quét một hoán vị ngẫu nhiên, với các giả định xác suất phù hợp; xác suất phần tử thứ \(i\) là kỷ lục mới bằng \(1/i\), nên số lần cập nhật kỳ vọng là \(H_n\).

**Phân biệt:** \(\sum_{i=1}^{n}1/i\) là tổng **logarit**, còn \(\sum_{i=1}^{n}i\) là tổng **bậc hai**. Việc có ký hiệu \(\sum\) và \(n\) số hạng không cho biết ngay độ phức tạp; cần xem **giá trị từng số hạng**.

## 7. Ký hiệu tích \(\prod\): phép nhân lặp có quy luật

Ký hiệu:

\[
\prod_{i=a}^{b}f(i)
=f(a)\times f(a+1)\times\cdots\times f(b).
\]

Ví dụ:

\[
\prod_{i=1}^{4}i=1\times2\times3\times4=24.
\]

Các tính chất cần nhớ:

- Nếu một thừa số bằng **0**, toàn bộ tích bằng **0**.
- Nếu nhân cùng một số \(c\) đúng \(n\) lần, kết quả là **\(c^n\)**.
- Khi miền chỉ số rỗng, **tích rỗng bằng 1**, vì 1 là phần tử trung hòa của phép nhân; đây là đối ngẫu với tổng rỗng bằng 0.

### 7.1. Giai thừa (*factorial*)

\[
\boxed{n!=\prod_{i=1}^{n}i=1\times2\times\cdots\times n,\qquad n\ge1.}
\]

Quy ước \(0!=1\). Ví dụ:

\[
5!=1\times2\times3\times4\times5=120.
\]

Giai thừa là số cách **sắp xếp thứ tự \(n\) phần tử phân biệt**. Khi chọn phần tử đầu tiên có \(n\) lựa chọn, tiếp theo có \(n-1\), và cuối cùng còn 1: theo quy tắc nhân, số hoán vị là \(n!\).

Nếu chỉ chọn và sắp xếp \(k\) phần tử trong \(n\) phần tử phân biệt (\(0\le k\le n\)), số cách là:

\[
P(n,k)=\frac{n!}{(n-k)!}.
\]

Nếu chỉ **chọn tập con** gồm \(k\) phần tử mà không quan tâm thứ tự:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}.
\]

Ví dụ chọn 2 người từ 5 người: \(\binom52=10\) nhóm, còn chọn **trưởng nhóm và phó nhóm** theo thứ tự là \(P(5,2)=20\) cách.

### 7.2. Sự tăng trưởng của tích khác tổng

Tổng \(1+2+\cdots+n=\Theta(n^2)\), nhưng tích \(1\times2\times\cdots\times n=n!\) tăng nhanh hơn rất nhiều. Một vòng lặp **nhân dồn** đến giai thừa có thể chỉ chạy \(n\) vòng, dù **giá trị kết quả** lớn lên theo \(n!\).

Đây là phân biệt thiết yếu:

> **Tốc độ tăng của giá trị được tính ra** không tự động bằng **độ phức tạp thời gian để tính giá trị ấy**.

Ví dụ, thuật toán nhân lần lượt các số từ 1 đến n dùng **n phép nhân**. Nếu coi mỗi phép nhân có chi phí hằng số, ta đếm được \(O(n)\) bước. Nhưng với số nguyên độ chính xác tùy ý, các giá trị trung gian ngày càng có nhiều chữ số, chi phí mỗi phép nhân cũng tăng; một phân tích theo bit sẽ cần mô hình chi tiết hơn.

## 8. Các lớp tăng trưởng cơ bản

Trong khoa học máy tính, ta thường quan tâm **mức tăng tương đối khi kích thước đầu vào \(n\) tăng**, thay vì một con số đo được trên một máy cụ thể.

| Hàm mẫu | Tên gọi | Hình dung khi \(n\) lớn |
|---|---|---|
| \(1\) | Hằng số | Gần như không đổi theo n |
| \(\log_2 n\) | Logarit | Nhân đôi n chỉ cộng thêm 1 |
| \(n\) | Tuyến tính | Nhân đôi n thì giá trị gấp đôi |
| \(n\log_2 n\) | Tuyến tính nhân logarit | Tăng hơn tuyến tính một yếu tố logarit |
| \(n^2\) | Bậc hai | Nhân đôi n thì giá trị gấp bốn |
| \(n^3\) | Bậc ba | Nhân đôi n thì giá trị gấp tám |
| \(2^n\) | Hàm mũ | Tăng n thêm 1 thì giá trị gấp đôi |
| \(n!\) | Giai thừa | Tăng n thành n+1 thì giá trị nhân thêm n+1 |

Với \(n\) đủ lớn, các hàm này có thứ tự tăng trưởng:

\[
1\prec\log n\prec n\prec n\log n\prec n^2\prec n^3\prec2^n\prec n!,
\]

trong đó \(f\prec g\) có nghĩa \(f(n)/g(n)\to0\) khi \(n\to\infty\), với các hàm đang xét trên miền phù hợp.

### 8.1. Một bảng số cụ thể

| \(n\) | \(\log_2 n\) | \(n\) | \(n\log_2 n\) | \(n^2\) | \(2^n\) |
|---:|---:|---:|---:|---:|---:|
| 4 | 2 | 4 | 8 | 16 | 16 |
| 8 | 3 | 8 | 24 | 64 | 256 |
| 16 | 4 | 16 | 64 | 256 | 65.536 |
| 32 | 5 | 32 | 160 | 1.024 | 4.294.967.296 |

Trong bảng này dấu chấm ở **65.536**, **1.024** và **4.294.967.296** là dấu phân tách hàng nghìn, không phải dấu thập phân. Tăng trưởng hàm mũ nhanh chóng vượt xa bậc hai dù các giá trị ban đầu đôi khi bằng nhau.

### 8.2. Nhân đôi đầu vào: một cách so sánh trực giác

Với \(n\) lớn:

- **\(f(n)=n\):** \(f(2n)/f(n)=2\).
- **\(f(n)=n^2\):** tỷ số bằng 4.
- **\(f(n)=n^3\):** tỷ số bằng 8.
- **\(f(n)=\log_2 n\):** \(f(2n)=f(n)+1\), nên tỷ số dần tiến tới 1.
- **\(f(n)=n\log_2 n\):** \(f(2n)=2n(\log_2 n+1)\), nên tỷ số tiến dần tới 2.
- **\(f(n)=2^n\):** \(f(2n)/f(n)=2^n\), tăng rất nhanh theo n.

Đây là các quy luật của **hàm toán học**, không phải cam kết “chương trình chạy lâu hơn đúng từng ấy lần” trên máy thật. Thời gian chạy còn có hằng số, chi phí cấp phát, truy cập bộ nhớ, cấu trúc dữ liệu và trạng thái hệ thống.

## 9. Ký hiệu O, Ω và Θ: mô tả tốc độ tăng không cần biết chính xác thời gian

Với các hàm \(f(n),g(n)\) không âm khi \(n\) đủ lớn:

- **\(f(n)=O(g(n))\):** tồn tại hằng số \(C>0\) và ngưỡng \(n_0\) để \(f(n)\le Cg(n)\) với mọi \(n\ge n_0\). Đây là **chặn trên tiệm cận**.
- **\(f(n)=\Omega(g(n))\):** tồn tại hằng số \(c>0\) và ngưỡng \(n_0\) để \(f(n)\ge cg(n)\) với mọi \(n\ge n_0\). Đây là **chặn dưới tiệm cận**.
- **\(f(n)=\Theta(g(n))\):** đồng thời là \(O(g(n))\) và \(\Omega(g(n))\); hai hàm cùng **bậc tăng trưởng**.

Ví dụ:

\[
3n^2+5n+7=\Theta(n^2).
\]

Với \(n\ge1\), ta có \(3n^2\le 3n^2+5n+7\le15n^2\). Vì vậy, hai hệ số dương cố định chặn biểu thức bởi các bội số của \(n^2\).

Một hàm có thể thuộc **nhiều** lớp O: \(n=O(n)\) cũng đúng và \(n=O(n^2)\) cũng đúng. Khi nói một thuật toán “có độ phức tạp \(O(n^2)\)”, đó **không tự động là chặn chặt nhất**. Nếu đã chứng minh cả chặn trên và dưới cùng bậc, ký hiệu \(\Theta\) diễn tả chính xác hơn.

**Lưu ý về trường hợp:** nếu muốn nói trường hợp xấu nhất, trung bình hay tốt nhất, phải **nêu rõ**. Ký hiệu O chỉ nói về chặn trên của **hàm đang phân tích**; nó không tự mang nghĩa “trường hợp xấu nhất”.

## 10. Từ dãy và tổng đến đếm vòng lặp

Khi đọc một đoạn mã, hãy trả lời hai câu hỏi:

1. **Mỗi vòng hoặc mỗi bước làm bao nhiêu công việc?**
2. **Vòng hoặc bước ấy lặp bao nhiêu lần?**

Sau đó dùng tổng hoặc tích thích hợp để đếm. Các ví dụ dưới đây giả định phép toán cơ bản trên chỉ số có chi phí hằng số, không có I/O và \(n\) là số nguyên không âm.

### 10.1. Vòng lặp tuyến tính

~~~python
def count_once(n: int) -> int:
    count = 0
    for i in range(n):
        count += 1
    return count
~~~

\`range(n)\` với \(n\ge0\) có \(n\) giá trị: \(0,1,\ldots,n-1\). Vì vậy:

\[
T(n)=\sum_{i=0}^{n-1}1=n=\Theta(n).
\]

Với \(n=0\), vòng lặp không chạy, trả 0. Đây là trường hợp biên cần nhớ khi suy ra công thức.

### 10.2. Hai vòng lặp độc lập

~~~python
def count_separate(n: int) -> int:
    count = 0
    for i in range(n):
        count += 1
    for j in range(n):
        count += 1
    return count
~~~

Tổng là \(n+n=2n=\Theta(n)\), **không phải \(n^2\)**. Hai vòng đặt liên tiếp thì cộng chi phí; chỉ khi vòng này chạy bên trong vòng kia, ta mới thường có tích số lần lặp.

### 10.3. Hai vòng lặp lồng nhau hình chữ nhật

~~~python
def count_rectangle(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(n):
            count += 1
    return count
~~~

Với mỗi giá trị \(i\) có \(n\) lượt \(j\), và có \(n\) giá trị \(i\):

\[
T(n)=\sum_{i=0}^{n-1}\sum_{j=0}^{n-1}1
=\sum_{i=0}^{n-1}n=n^2=\Theta(n^2).
\]

### 10.4. Hai vòng lặp lồng nhau hình tam giác

~~~python
def count_triangle(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i):
            count += 1
    return count
~~~

Vòng trong chạy lần lượt **0,1,2,...,n−1** lần:

\[
T(n)=\sum_{i=0}^{n-1}i
=\frac{n(n-1)}2=\Theta(n^2).
\]

Với \(n=5\), tổng lượt thực hiện là \(0+1+2+3+4=10\), khác 25 của hình chữ nhật. **Cùng bậc \(\Theta(n^2)\)** không có nghĩa **cùng số thao tác chính xác**.

### 10.5. Vòng lặp nhân đôi

~~~python
def count_doublings(n: int) -> int:
    count = 0
    size = 1
    while size < n:
        count += 1
        size *= 2
    return count
~~~

Sau \(k\) vòng, \`size = 2**k\`. Khi \(n\ge2\), vòng dừng tại số nguyên \(k\) nhỏ nhất sao cho \(2^k\ge n\), tức:

\[
k=\lceil\log_2 n\rceil.
\]

Với \(n=8\), \`size\` lần lượt đổi \(1\to2\to4\to8\), nên có **3 vòng**. Với \(n=9\), cần **4 vòng**. Với \(n=0\) hoặc \(n=1\), vòng không chạy. Do đó, nếu mỗi vòng thực hiện công việc hằng số, ta có **\(\Theta(\log n)\) khi \(n\to\infty\)**.

### 10.6. Vòng lặp chia đôi

~~~python
def count_halvings(n: int) -> int:
    count = 0
    while n > 1:
        count += 1
        n //= 2
    return count
~~~

Với \(n\ge1\), số vòng là \(\lfloor\log_2 n\rfloor\). Ví dụ \(n=9\): \(9\to4\to2\to1\), chạy 3 vòng. Trường hợp \(n=0\) cũng trả 0, nhưng công thức \(\log_2 0\) **không xác định**; cần xử lý riêng thay vì áp dụng công thức máy móc.

**Ý tưởng chung:** nhân đôi hoặc chia đôi làm kích thước thay đổi theo cấp số nhân, nên **số bước cần để đạt một ngưỡng** thường tăng theo logarit.

## 11. Tổng chi phí qua nhiều mức: cây, chia để trị và cấp phát bộ nhớ

### 11.1. Cấu trúc cây nhị phân đầy đủ

Một cây có 1 nút ở mức 0, 2 nút ở mức 1, 4 nút ở mức 2, ... và \(2^{h}\) nút ở mức \(h\) có tổng:

\[
N=1+2+4+\cdots+2^h=2^{h+1}-1.
\]

Đây là công thức đếm **nút của cây nhị phân đầy đủ ở mọi mức từ 0 đến h**. Cây nhị phân bất kỳ có thể thiếu nút nên chỉ có tối đa \(2^{h+1}-1\) nút với quy ước chiều cao là mức sâu nhất \(h\).

Nếu cấu trúc cây **cân bằng** để số nút tăng gần gấp đôi theo độ sâu, chiều cao thường là \(\Theta(\log N)\). Nhưng nếu cây bị lệch thành một chuỗi, chiều cao có thể là \(\Theta(N)\); không được kết luận mọi cây nhị phân đều có chiều cao logarit.

### 11.2. Chia để trị với chi phí n mỗi tầng

Giả sử bài toán kích thước \(n=2^k\) được chia thành **hai bài toán con kích thước n/2**, và phần xử lý ngoài hai lời gọi con mất \(cn\) phép toán:

\[
T(n)=2T(n/2)+cn,\quad T(1)=d.
\]

Ở tầng 0 có một bài toán kích thước n, tổng chi phí ngoài đệ quy là \(cn\). Ở tầng 1 có hai bài toán kích thước n/2, tổng chi phí \(2c(n/2)=cn\). Ở tầng 2 có bốn bài toán kích thước n/4, tổng vẫn \(cn\). Có **k = log₂n** tầng chia từ kích thước n xuống 1, và ở tầng lá có \(n\) bài toán cơ sở, tổng chi phí \(dn\).

\[
T(n)=cn\log_2 n+dn=\Theta(n\log n).
\]

Đây là một mô hình nền tảng giúp hiểu nhiều thuật toán chia để trị, bao gồm **merge sort** với cách cài đặt và mô hình chi phí phù hợp. Không phải cứ dùng đệ quy là \(O(n\log n)\): số nhánh, kích thước bài toán con và công việc mỗi tầng quyết định kết quả.

### 11.3. Dung lượng tăng gấp đôi: tổng các lần sao chép

Giả sử một mảng động tăng dung lượng theo các mức **1, 2, 4, 8, ...**. Mỗi lần đầy, tạo vùng mới có dung lượng gấp đôi và chép các phần tử cũ. Trước khi chứa được \(n\) phần tử, tổng số phần tử đã chép qua **tất cả các lần mở rộng** bị chặn bởi:

\[
1+2+4+\cdots+2^{k-1}=2^k-1<2n
\]

nếu dung lượng cuối là \(2^k\), với \(n\ge2\), \(2^{k-1}<n\) và mô hình bắt đầu dung lượng 1. Chẳng hạn, khi thêm 9 phần tử, lần mở rộng cuối lên dung lượng 16 có thể khiến tổng số phần tử được chép là \(1+2+4+8=15\): lớn hơn 9 nhưng vẫn nhỏ hơn \(2\times9\). Do đó, tổng công việc chép qua quá trình thêm n phần tử là **\(O(n)\)**, dù **một lần thêm riêng lẻ** có thể tốn \(O(n)\) khi phải mở rộng.

Đây là trực giác của **chi phí trung bình phân bổ** (*amortized cost*): tổng \(O(n)\) công việc chép trải trên \(n\) lần thêm cho chi phí phân bổ \(O(1)\) trên mỗi lần thêm, cùng với chi phí ghi phần tử hằng số. Để đánh giá một thư viện cụ thể, vẫn phải xem chiến lược tăng dung lượng và bảo đảm hiệu năng mà nó công bố.

## 12. Truy hồi và ước lượng số phép toán

Truy hồi thường phát sinh khi một thuật toán thực hiện một ít công việc tại mỗi bước rồi gọi lại chính nó trên bài toán nhỏ hơn.

### 12.1. Mỗi bước giảm n đi 1

Nếu:

\[
T(n)=T(n-1)+c,\quad T(0)=d,
\]

thì mở rộng:

\[
T(n)=d+\underbrace{c+c+\cdots+c}_{n\text{ lần}}
=d+cn=\Theta(n)
\]

khi \(c>0\). Đây là mô hình đơn giản của thuật toán xử lý một phần tử rồi giảm kích thước còn lại đi 1.

### 12.2. Mỗi bước giảm n đi 1, nhưng tốn n phép toán

\[
T(n)=T(n-1)+cn,\quad T(0)=d.
\]

Mở rộng:

\[
T(n)=d+c\sum_{i=1}^{n}i
=d+c\frac{n(n+1)}2
=\Theta(n^2)
\]

khi \(c>0\). Sự khác biệt đến từ **khối lượng công việc của từng bước**, không chỉ số bước.

### 12.3. Mỗi bước giảm một nửa

\[
T(n)=T(\lfloor n/2\rfloor)+c,\quad T(1)=d
\]

với \(n\ge1\) cho **\(\Theta(\log n)\)** khi n lớn: số lần có thể chia đôi trước khi còn 1 tăng theo logarit. Dạng này thường xuất hiện trong tìm kiếm nhị phân, với giả định mỗi lần chọn phần tử giữa và xác định hướng đi tốn chi phí hằng số.

**Không được áp dụng mọi phương trình truy hồi mà quên điều kiện dừng.** Ví dụ, nếu không xác định \(T(0)\) hay \(T(1)\) và cách làm tròn kích thước, mã có thể không dừng với đầu vào nhỏ.

## 13. Chứng minh công thức bằng quy nạp

**Quy nạp toán học** là cách chứng minh một khẳng định đúng với mọi số nguyên \(n\) trong phạm vi đã xác định.

Ví dụ chứng minh:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}2,\qquad n\ge1.
\]

**Bước cơ sở:** với \(n=1\), vế trái bằng 1 và vế phải bằng \(1(1+1)/2=1\).

**Giả thiết quy nạp:** giả sử công thức đúng với một \(n=k\ge1\):

\[
1+2+\cdots+k=\frac{k(k+1)}2.
\]

**Bước quy nạp:** xét \(n=k+1\):

\[
\begin{aligned}
1+\cdots+k+(k+1)
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

Đây là công thức cần chứng minh với \(n=k+1\), nên theo nguyên lý quy nạp, công thức đúng cho mọi \(n\ge1\).

### 13.1. Vì sao quy nạp liên quan đến vòng lặp?

Một **bất biến vòng lặp** có cấu trúc tương tự:

1. Đúng trước vòng lặp đầu tiên (*cơ sở*).
2. Nếu đúng trước một bước, vẫn đúng sau khi thực hiện bước (*duy trì*).
3. Khi vòng lặp kết thúc, kết hợp với điều kiện dừng để suy ra kết quả.

Ví dụ, sau khi xử lý các chỉ số \(0,1,\dots,k-1\), biến \`total\` bằng \(\sum_{i=0}^{k-1}a_i\). Khẳng định này đúng ban đầu với \(k=0\) vì tổng rỗng bằng 0; sau bước cộng \(a_k\), nó đúng với \(k+1\). Khi \(k=n\), chương trình trả tổng toàn bộ dãy.

Quy nạp giúp **chứng minh tính đúng đắn của công thức hoặc thuật toán**; việc vài ví dụ chạy đúng không thay thế chứng minh cho mọi đầu vào hợp lệ.

## 14. Thực hành Python: tính dãy, tổng, tích và đếm bước

Các đoạn mã sau là **ví dụ học tập**; chúng minh họa các công thức, không phải kết quả thực thi đã được kiểm chứng trong bài này.

### 14.1. So sánh cách cộng trực tiếp và công thức

~~~python
def sum_first_n_loop(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    total = 0
    for i in range(1, n + 1):
        total += i
    return total


def sum_first_n_formula(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    return n * (n + 1) // 2


for n in (0, 1, 5, 10, 100):
    assert sum_first_n_loop(n) == sum_first_n_formula(n)
~~~

**Mô hình đếm bước:** hàm dùng vòng lặp thực hiện \(n\) phép cộng dồn, còn công thức dùng một số cố định phép nhân, cộng và chia nguyên — \(O(1)\) **theo số phép toán số học cơ bản**, nếu coi những phép toán ấy có chi phí hằng số. Với số nguyên Python lớn tùy ý, phép nhân và lượng bộ nhớ cho số lớn không có chi phí tuyệt đối hằng số theo độ dài bit.

### 14.2. Cấp số cộng và cấp số nhân

~~~python
def arithmetic_sequence(first: int, difference: int, count: int):
    if count < 0:
        raise ValueError("count must be non-negative")
    return [first + i * difference for i in range(count)]


def geometric_sequence(first: int, ratio: int, count: int):
    if count < 0:
        raise ValueError("count must be non-negative")
    return [first * ratio**i for i in range(count)]


assert arithmetic_sequence(3, 4, 5) == [3, 7, 11, 15, 19]
assert geometric_sequence(2, 3, 4) == [2, 6, 18, 54]
assert arithmetic_sequence(3, 4, 0) == []
~~~

Tạo danh sách \(n\) phần tử cần **\(\Omega(n)\) không gian cho chính các phần tử** trong mô hình phần tử có kích thước cố định. Nếu chỉ cần tính một số hạng \(a_k\), ta có thể dùng công thức trực tiếp mà không cần xây dựng cả dãy.

### 14.3. Tính giai thừa theo vòng lặp

~~~python
def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("factorial requires n >= 0")
    product = 1
    for i in range(2, n + 1):
        product *= i
    return product


assert factorial(0) == 1
assert factorial(1) == 1
assert factorial(5) == 120
~~~

Ở đây \`product\` bắt đầu bằng 1 vì **tích rỗng bằng 1**. Nếu bắt đầu bằng 0 thì mọi kết quả đều bằng 0, bất kể các thừa số sau là gì.

### 14.4. Đếm các phép so sánh cặp

~~~python
def count_unordered_pairs(n: int) -> int:
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            count += 1
    return count


for n in (0, 1, 2, 5, 10):
    assert count_unordered_pairs(n) == n * (n - 1) // 2
~~~

Với \(n\) phần tử phân biệt được đánh chỉ số, đoạn mã đếm từng cặp \(i<j\) đúng một lần. Công thức phù hợp với tổng **\((n-1)+(n-2)+\cdots+1\)**. Trường hợp \(n=0\) và \(n=1\) đều có 0 cặp.

## 15. Từ toán học đến lựa chọn thiết kế phần mềm

### 15.1. Thuật toán và cấu trúc dữ liệu

Nếu thường xuyên tìm kiếm một phần tử, việc lựa chọn cấu trúc dữ liệu có thể đổi quy luật tăng trưởng. Quét một danh sách chưa có cấu trúc hỗ trợ tra cứu thường cần xét đến **n phần tử** ở trường hợp xấu nhất; tìm kiếm nhị phân trên dãy **đã sắp xếp** chỉ cần số lượt so sánh tăng theo **\(\log n\)**. Nhưng chi phí sắp xếp ban đầu và cập nhật dữ liệu phải được tính nếu đang so sánh cả quy trình.

Một bảng băm có thể cho chi phí tra cứu kỳ vọng gần hằng số theo mô hình phù hợp, nhưng không được khẳng định mọi thao tác và mọi đầu vào đều \(O(1)\). Dãy và tổng giúp mô tả từng loại chi phí một cách có điều kiện.

### 15.2. Hệ điều hành và bộ nhớ

Một chương trình cấp phát bộ đệm tăng dần có thể tạo ra nhiều lần sao chép. Nếu mở rộng từng đơn vị dung lượng và sao chép toàn bộ dữ liệu ở mỗi lần, tổng công việc có thể như \(1+2+\cdots+n=\Theta(n^2)\). Nếu mở rộng theo lũy thừa 2, tổng sao chép có thể bị chặn theo **cấp số nhân**, cho chi phí tổng tuyến tính trong mô hình phù hợp.

Tuy nhiên, số thao tác sao chép không phải toàn bộ thời gian hệ điều hành quan sát được: cấp phát, phân trang, truy cập đĩa, bộ nhớ đệm và tải của hệ thống đều có thể làm thay đổi số đo.

### 15.3. Mạng máy tính

Giả sử gửi \(n\) gói và mỗi gói có phần chi phí xử lý cố định: tổng số lượt xử lý là tuyến tính. Nếu giao thức hoặc chương trình tạo ra một lượt trao đổi giữa **mọi cặp nút**, tổng số cặp là \(n(n-1)/2\), tăng bậc hai. Dãy và tổng giúp dự đoán quy mô trao đổi, nhưng để tính thời gian thực tế cần thêm độ trễ, thông lượng, số kết nối đồng thời và các giới hạn mạng.

### 15.4. Cơ sở dữ liệu

Quét tất cả \(n\) hàng để áp dụng một phép kiểm tra hằng số trên mỗi hàng có mô hình công việc **\(\Theta(n)\)** theo số hàng đọc. Kết hợp mỗi hàng của bảng A có \(n\) hàng với mỗi hàng của bảng B có \(m\) hàng có thể tạo **\(nm\)** cặp ứng viên trong mô hình lồng vòng; nhưng một hệ quản trị cơ sở dữ liệu thực có thể chọn kế hoạch khác (ví dụ sử dụng chỉ mục hoặc hash join).

Do đó, công thức \(n\), \(n\log n\) hoặc \(nm\) là mô hình cho **cách xử lý xác định**, không phải tuyên bố mọi truy vấn SQL tương ứng luôn chạy theo đúng một bậc chi phí.

## 16. Những lỗi tính toán và suy luận dễ gặp

| Sai lầm | Ví dụ | Cách sửa |
|---|---|---|
| Lệch chỉ số đầu/cuối | Dùng \(n(n+1)/2\) cho \(\sum_{i=0}^{n-1}i\) | Đếm số hạng và thay n nhỏ để kiểm tra |
| Nhầm dãy với tổng | \(a_n=2^n\) không có nghĩa \(\sum_{i=0}^{n}a_i=2^n\) | Phân biệt một số hạng và tổng nhiều số hạng |
| Nhầm tổng với tích | \(\sum i\) và \(\prod i\) có tốc độ tăng rất khác | Dùng đúng ký hiệu và phép toán |
| Quên trường hợp rỗng | Tổng rỗng và tích rỗng được gán cùng giá trị | Nhớ tổng rỗng = 0, tích rỗng = 1 |
| Áp dụng tổng cấp số nhân với \(r=1\) | Chia cho \(1-r=0\) | Xử lý riêng \(G_n=nb_0\) |
| Áp dụng \(\log 0\) | Đếm vòng chia đôi với \(n=0\) | Xử lý đầu vào biên ngoài công thức log |
| Thấy hai vòng lặp là kết luận \(n^2\) | Hai vòng liên tiếp, mỗi vòng n lần | Cộng chi phí các khối; xét phạm vi lồng nhau |
| Nhầm giá trị kết quả với thời gian | “Tính \(n!\) phải mất \(n!\) bước” | Phân tích số phép toán của thuật toán |
| Nhầm O với Θ | Biết chặn trên mà tuyên bố bậc chính xác | Chứng minh thêm chặn dưới nếu cần |
| Bỏ qua các giả định số học | Coi nhân số nguyên rất lớn luôn mất O(1) thời gian | Nêu mô hình chi phí theo phép toán hoặc theo bit |

**Mẹo tự kiểm tra công thức:** luôn thử \(n=0\) (nếu trong miền), \(n=1\) và một giá trị nhỏ như \(n=4\) bằng cách cộng/nhân trực tiếp. Các kiểm tra nhỏ không thay thế chứng minh, nhưng có thể nhanh chóng phát hiện lỗi chỉ số hoặc dấu.

## 17. Bài tập vận dụng

**Bài 1 — Dãy và chỉ số.** Cho \(a_0=5\), \(a_{k+1}=a_k+4\). Viết \(a_k\), năm số hạng đầu và tổng năm số hạng ấy.

**Bài 2 — Tổng cấp số nhân.** Tính \(3+6+12+24+48\) bằng công thức; nếu cần thêm một số hạng nữa thì số hạng mới là bao nhiêu?

**Bài 3 — Tổng cơ bản.** Tính \(\sum_{i=0}^{9}i\) và \(\sum_{i=1}^{10}i\). Giải thích vì sao kết quả khác nhau dù mỗi tổng có 10 số hạng.

**Bài 4 — Tổng số lẻ.** Tính \(1+3+\cdots+19\) mà không cộng từng số. Có bao nhiêu số hạng?

**Bài 5 — Tích và hoán vị.** Tính \(6!\). Có bao nhiêu cách chọn theo thứ tự 2 vị trí khác nhau từ 6 người, và bao nhiêu cách chọn nhóm 2 người không phân thứ tự?

**Bài 6 — Đếm vòng lặp.** Với \(n=6\), đoạn mã \`for i in range(n): for j in range(i): ...\` chạy thân vòng trong bao nhiêu lần? Hãy viết công thức theo n và bậc \(\Theta\).

**Bài 7 — Nhân đôi và chia đôi.** Cho \`size=1\`, lặp \`size*=2\` khi \`size<n\`. Với \(n=17\), vòng chạy mấy lần? Với \(n=16\)? Giải thích bằng lũy thừa của 2.

**Bài 8 — Tổng điều hòa.** Viết \(H_4\) dưới dạng phân số tối giản. Từ bất đẳng thức \(\ln(n+1)\le H_n\le1+\ln n\), hãy nêu bậc tăng trưởng của \(H_n\).

**Bài 9 — Truy hồi.** Với \(T(0)=1\), \(T(n)=T(n-1)+2n\), hãy tìm công thức \(T(n)\) và bậc tăng trưởng khi n lớn.

**Bài 10 — Chia để trị.** Với \(n=16\), truy hồi \(T(n)=2T(n/2)+n\), \(T(1)=1\): tổng chi phí ngoài đệ quy của mỗi tầng chia là bao nhiêu? Tính \(T(16)\).

**Bài 11 — Chọn mô hình đúng.** Một nhóm kỹ sư nói “Vòng lặp trả kết quả \(2^n\) nên thuật toán có độ phức tạp \(O(2^n)\)”. Nhận định ấy đã đủ bằng chứng chưa? Hãy đưa phản ví dụ.

**Bài 12 — Tư duy thiết kế.** Hệ thống duyệt từng cặp máy chủ trong mạng với \(n\) máy chủ. Nếu tăng số máy từ 100 lên 200, số cặp không thứ tự tăng bao nhiêu lần? So sánh tỷ số chính xác với tỷ số tiệm cận.

### Gợi ý và đáp án

1. \(a_k=5+4k\). Năm số hạng: **5, 9, 13, 17, 21**; tổng \(5(5+21)/2=\mathbf{65}\).
2. Đây là cấp số nhân \(b_0=3\), \(r=2\), \(n=5\). Tổng \(3(2^5-1)=\mathbf{93}\); số hạng tiếp theo là **96**.
3. \(\sum_{i=0}^{9}i=9\times10/2=\mathbf{45}\); \(\sum_{i=1}^{10}i=10\times11/2=\mathbf{55}\). Tổng thứ hai bỏ 0 nhưng thêm 10.
4. Có **10** số hạng lẻ từ 1 đến 19; tổng bằng \(10^2=\mathbf{100}\).
5. \(6!=\mathbf{720}\). Chọn thứ tự hai vị trí: \(6\times5=\mathbf{30}\) cách; chọn nhóm hai người: \(\binom62=\mathbf{15}\) cách.
6. \(0+1+2+3+4+5=\mathbf{15}\); tổng quát \(n(n-1)/2=\Theta(n^2)\).
7. Với \(n=17\), các giá trị sau từng vòng là \(2,4,8,16,32\): **5 vòng**. Với \(n=16\): **4 vòng**. Nói chung là \(\lceil\log_2 n\rceil\) khi \(n\ge2\).
8. \(H_4=1+\tfrac12+\tfrac13+\tfrac14=\mathbf{25/12}\); từ hai chặn logarit, suy ra \(\Theta(\log n)\).
9. \(T(n)=1+2\sum_{i=1}^{n}i=\mathbf{1+n(n+1)}=\Theta(n^2)\).
10. Mỗi tầng không phải lá có tổng chi phí **16**: lần lượt các bài toán kích thước 16, 8, 4, 2; có **4 tầng** như vậy. Tầng lá gồm 16 bài toán \(T(1)=1\), tổng 16; nên \(T(16)=4\times16+16=\mathbf{80}\).
11. Chưa đủ. Ví dụ chương trình chỉ trả \`2 ** n\` có thể có rất ít câu lệnh ở cấp mã nguồn; giá trị đầu ra tăng theo hàm mũ nhưng số bước của thuật toán phụ thuộc mô hình số học. Nếu phải ghi toàn bộ kết quả ở dạng nhị phân, cần tính cả số bit đầu ra (\(n+1\) bit cho \(2^n\)) và chi phí tạo/lưu.
12. Với 100 máy: \(100\times99/2=\mathbf{4.950}\) cặp. Với 200 máy: \(200\times199/2=\mathbf{19.900}\) cặp. Tỷ số chính xác \(19900/4950\approx\mathbf{4,02}\), tiến gần **4** khi n lớn, phù hợp tăng trưởng bậc hai.

## 18. Checklist tự đánh giá

- [ ] Tôi phân biệt được **số hạng \(a_k\)** với **chỉ số \(k\)** và tổng nhiều số hạng.
- [ ] Tôi nhận diện được **cấp số cộng**, **cấp số nhân** và viết công thức tường minh/truy hồi tương ứng.
- [ ] Tôi biết đọc giới hạn chỉ số trong \(\sum\) và \(\prod\), kể cả miền rỗng.
- [ ] Tôi tính được \(\sum i\), \(\sum i^2\), tổng số lẻ và tổng cấp số nhân hữu hạn.
- [ ] Tôi nhớ \(0!=1\) và phân biệt **tổng** với **tích** và **giai thừa**.
- [ ] Tôi biết vì sao tổng điều hòa tăng theo logarit.
- [ ] Tôi phân biệt \(O\), \(\Omega\) và \(\Theta\), cũng như chặn trên với bậc tăng trưởng chặt.
- [ ] Tôi biết đếm vòng lặp **liên tiếp**, **lồng nhau**, **tam giác**, **nhân đôi/chia đôi** bằng tổng hoặc logarit.
- [ ] Tôi tính được chi phí tổng qua các mức của một cây hoặc một truy hồi đơn giản.
- [ ] Tôi không nhầm tốc độ lớn lên của **giá trị kết quả** với chi phí **thực hiện phép tính**.
- [ ] Tôi nêu được giả định về chi phí phép toán và miền giá trị trước khi kết luận độ phức tạp.

**Điểm cốt lõi:** **dãy** mô tả giá trị biến đổi theo từng bước; **tổng** cộng dồn công việc; **tích** mô tả các lựa chọn hoặc hệ số được nhân liên tiếp. Nhờ các công cụ ấy, ta nhận ra quy luật tăng trưởng và giải thích vì sao các thuật toán có thể chênh lệch rất lớn khi đầu vào tăng. Nắm vững chúng giúp đi từ những phép đếm nhỏ đến phân tích thuật toán, cấu trúc dữ liệu, quản lý bộ nhớ, hoạt động mạng và xử lý dữ liệu trong hệ thống thực tế.
