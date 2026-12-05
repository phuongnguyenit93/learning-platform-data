# Ký hiệu tổng, tích và các quy ước biên

Khi mô tả một dãy phép tính, viết lần lượt từng số hạng sẽ nhanh chóng trở nên dài và khó kiểm tra. Ký hiệu tổng \(\sum\) và ký hiệu tích \(\prod\) cho phép biểu diễn gọn một phép cộng hoặc phép nhân gồm nhiều phần tử theo một quy tắc chung. Các ký hiệu này xuất hiện trong công thức toán học, chứng minh, xác suất, phân tích thuật toán và đặc tả vòng lặp.

Trong nền tảng toán học cho khoa học máy tính, điều quan trọng là đọc đúng chỉ số bắt đầu, chỉ số kết thúc và điều kiện lấy phần tử. Chỉ nhầm một đầu mút có thể làm sai kết quả đếm, công thức truy hồi hoặc số lần lặp của thuật toán. Bài học này trình bày ký hiệu tổng, tích, các phép biến đổi cơ bản và cách liên hệ quy ước biên trong toán học với khoảng chỉ số trong chương trình.

## 1. Ký hiệu tổng \(\sum\)

Cho dãy số \(a_m,a_{m+1},\ldots,a_n\), với \(m,n\) là số nguyên và \(m\le n\). Tổng các phần tử từ chỉ số \(m\) đến \(n\) được viết:

\[
\sum_{i=m}^{n} a_i
=a_m+a_{m+1}+\cdots+a_n.
\]

Trong ký hiệu này:

- \(\sum\) là ký hiệu tổng.
- \(i\) là chỉ số chạy, còn gọi là biến chỉ số.
- \(m\) là cận dưới, xác định chỉ số đầu tiên được lấy.
- \(n\) là cận trên, xác định chỉ số cuối cùng được lấy.
- \(a_i\) là số hạng ứng với chỉ số \(i\).

Theo quy ước thông dụng, cả cận dưới và cận trên đều được lấy. Nếu \(m\le n\), số số hạng là:

\[
n-m+1.
\]

**Ví dụ 1.** Tính tổng:

\[
\sum_{i=1}^{4}i=1+2+3+4=10.
\]

**Ví dụ 2.** Nếu \(a_i=i^2\), thì:

\[
\sum_{i=1}^{3}i^2=1^2+2^2+3^2=14.
\]

**Ví dụ 3.** Tổng một dãy có các phần tử giống nhau:

\[
\sum_{i=2}^{5} 7=7+7+7+7=28.
\]

Có bốn số hạng vì \(5-2+1=4\).

### 1.1. Chỉ số tổng là biến giả

Tên của chỉ số không quyết định giá trị tổng. Chỉ số chỉ đóng vai trò đánh dấu từng số hạng, nên có thể đổi tên nếu đổi nhất quán:

\[
\sum_{i=1}^{n}a_i
=\sum_{j=1}^{n}a_j.
\]

Biến chỉ số \(i\) hoặc \(j\) trong biểu thức tổng được gọi là biến giả (dummy index). Nó chỉ có phạm vi ý nghĩa bên trong ký hiệu tổng. Chẳng hạn, hai biểu thức sau giống nhau:

\[
\sum_{i=1}^{3}i^2
=\sum_{k=1}^{3}k^2.
\]

Tuy nhiên, phải phân biệt biến chỉ số với biến xuất hiện tự do trong số hạng. Nếu viết \(\sum_{i=1}^{n}x_i\), thì \(i\) là chỉ số được lấy tổng, còn \(n\) và dãy \(x_i\) xác định biểu thức. Không thể tùy ý đổi một ký hiệu khác trong số hạng nếu việc đó làm thay đổi giá trị.

## 2. Ký hiệu tích \(\prod\)

Ký hiệu tích dùng để nhân các phần tử của một dãy. Với \(m,n\) là số nguyên và \(m\le n\):

\[
\prod_{i=m}^{n}a_i
=a_m\cdot a_{m+1}\cdots a_n.
\]

Các thành phần của ký hiệu tương tự ký hiệu tổng: \(i\) là chỉ số, \(m\) là cận dưới, \(n\) là cận trên, và \(a_i\) là thừa số tại chỉ số \(i\). Hai cận cũng được lấy theo quy ước thông dụng.

**Ví dụ 1.**

\[
\prod_{i=1}^{4}i=1\cdot2\cdot3\cdot4=24.
\]

**Ví dụ 2.**

\[
\prod_{i=1}^{3}(i+1)=2\cdot3\cdot4=24.
\]

**Ví dụ 3.** Tích bốn số 5:

\[
\prod_{i=2}^{5}5=5^4=625.
\]

Chỉ số tích cũng là biến giả. Vì vậy:

\[
\prod_{i=1}^{n}a_i
=\prod_{j=1}^{n}a_j.
\]

Ký hiệu \(\sum\) và \(\prod\) có cấu trúc chỉ số giống nhau, nhưng phép toán được thực hiện khác nhau: tổng cộng các số hạng, còn tích nhân các thừa số.

## 3. Tổng rỗng và tích rỗng

Một quy ước quan trọng là cho phép cận dưới lớn hơn cận trên. Với tổng và tích hữu hạn trên các chỉ số nguyên liên tiếp, nếu \(m>n\), không có chỉ số nào được lấy. Khi đó:

\[
\sum_{i=m}^{n}a_i=0,\qquad
\prod_{i=m}^{n}a_i=1
\quad\text{khi }m>n.
\]

Tổng không có số hạng được gọi là **tổng rỗng**, có giá trị 0. Tích không có thừa số được gọi là **tích rỗng**, có giá trị 1.

Hai giá trị này không tùy ý chọn. Chúng là phần tử đơn vị của phép toán tương ứng:

- Cộng với 0 không làm thay đổi một số: \(x+0=0+x=x\).
- Nhân với 1 không làm thay đổi một số: \(x\cdot1=1\cdot x=x\).

Nhờ quy ước này, nhiều công thức vẫn đúng ở trường hợp không có phần tử. Ví dụ:

\[
\sum_{i=1}^{0}i=0,\qquad
\prod_{i=1}^{0}i=1.
\]

Giai thừa được định nghĩa bởi:

\[
n!=\prod_{i=1}^{n}i\quad(n\ge1),\qquad 0!=1.
\]

Quy ước \(0!=1\) chính là trường hợp tích rỗng. Nó giúp các công thức tổ hợp, chẳng hạn công thức hệ số nhị thức, hoạt động nhất quán khi chọn 0 phần tử.

Trong chương trình, quy ước này tương ứng với vòng lặp không chạy lần nào: biến tích vẫn giữ giá trị khởi tạo 1, còn biến tổng vẫn giữ giá trị khởi tạo 0. Vì vậy, khi viết thuật toán tính tổng hoặc tích, phải khởi tạo biến tích bằng 1 thay vì 0.

## 4. Các quy tắc biến đổi tổng

Các quy tắc dưới đây áp dụng cho tổng hữu hạn với cùng một tập chỉ số. Chúng giúp rút gọn biểu thức và chứng minh công thức.

### 4.1. Tách tổng và tính tuyến tính

Có thể tách một tổng của hai dãy thành hai tổng:

\[
\sum_{i=m}^{n}(a_i+b_i)
=\sum_{i=m}^{n}a_i+\sum_{i=m}^{n}b_i.
\]

Một hằng số có thể đưa ra ngoài dấu tổng:

\[
\sum_{i=m}^{n}c\,a_i
=c\sum_{i=m}^{n}a_i.
\]

Kết hợp hai tính chất:

\[
\sum_{i=m}^{n}(c\,a_i+d\,b_i)
=c\sum_{i=m}^{n}a_i+d\sum_{i=m}^{n}b_i.
\]

Ví dụ:

\[
\sum_{i=1}^{3}(2i+1)
=2(1+2+3)+(1+1+1)=15.
\]

Đặc biệt, nếu \(m\le n\):

\[
\sum_{i=m}^{n}c=c(n-m+1).
\]

### 4.2. Chia tổng thành các đoạn

Với \(m\le k<n\), tổng trên một đoạn có thể chia tại \(k\):

\[
\sum_{i=m}^{n}a_i
=\sum_{i=m}^{k}a_i+\sum_{i=k+1}^{n}a_i.
\]

Ví dụ:

\[
\sum_{i=1}^{5}i
=\sum_{i=1}^{2}i+\sum_{i=3}^{5}i
=(1+2)+(3+4+5)=15.
\]

Đầu mút \(k\) chỉ xuất hiện ở đoạn thứ nhất; đoạn thứ hai bắt đầu từ \(k+1\). Nếu cả hai đoạn cùng lấy \(k\), phần tử đó sẽ bị đếm hai lần.

### 4.3. Đổi chỉ số

Có thể thay chỉ số bằng một biến mới để đưa cận về dạng thuận tiện. Ví dụ, đặt \(j=i+c\), trong đó \(c\) là hằng số nguyên. Khi \(i\) chạy từ \(m\) đến \(n\), \(j\) chạy từ \(m+c\) đến \(n+c\):

\[
\sum_{i=m}^{n}a_{i+c}
=\sum_{j=m+c}^{n+c}a_j.
\]

Ví dụ:

\[
\sum_{i=0}^{3}(i+1)
=\sum_{j=1}^{4}j=10.
\]

Khi đổi chỉ số, phải đổi đồng thời:

1. Biểu thức số hạng.
2. Cận dưới.
3. Cận trên.

Nếu chỉ đổi tên chỉ số giả mà không thay cận, giá trị không đổi. Nếu dịch chỉ số, cận cũng phải dịch tương ứng. Đây là nguyên nhân phổ biến gây sai lệch một đơn vị trong chứng minh và công thức đếm.

## 5. Các quy tắc biến đổi tích

Tích cũng có thể chia thành các đoạn chỉ số:

\[
\prod_{i=m}^{n}a_i
=\left(\prod_{i=m}^{k}a_i\right)
\left(\prod_{i=k+1}^{n}a_i\right)
\quad(m\le k<n).
\]

Nếu nhân mỗi thừa số với cùng một hằng số \(c\), và có \(n-m+1\) thừa số, ta có:

\[
\prod_{i=m}^{n}(c\,a_i)
=c^{n-m+1}\prod_{i=m}^{n}a_i.
\]

Ví dụ:

\[
\prod_{i=1}^{3}(2i)
=2^3(1\cdot2\cdot3)=48.
\]

Không có quy tắc phân phối tích qua phép cộng tương tự tính tuyến tính của tổng. Nói chung:

\[
\prod_{i=1}^{n}(a_i+b_i)
\ne
\left(\prod_{i=1}^{n}a_i\right)
+
\left(\prod_{i=1}^{n}b_i\right).
\]

Chẳng hạn với \(n=2\), vế trái là \((a_1+b_1)(a_2+b_2)\), có cả các tích chéo. Vì vậy, không được tách tích của một tổng thành tổng của các tích theo cách trên.

## 6. Một số công thức tổng và tích thường gặp

Các công thức sau hữu ích khi tính toán và phân tích thuật toán. Với \(n\) là số nguyên không âm:

### 6.1. Tổng các số tự nhiên liên tiếp

\[
\sum_{i=1}^{n}i
=1+2+\cdots+n
=\frac{n(n+1)}{2}.
\]

Ví dụ, \(1+2+\cdots+100=100\cdot101/2=5050\).

### 6.2. Tổng bình phương

\[
\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}{6}.
\]

Với \(n=3\), công thức cho \(3\cdot4\cdot7/6=14\), đúng với \(1^2+2^2+3^2\).

### 6.3. Tổng cấp số nhân

Với \(r\ne1\):

\[
\sum_{i=0}^{n-1}r^i
=1+r+r^2+\cdots+r^{n-1}
=\frac{1-r^n}{1-r}.
\]

Nếu \(r=1\), tổng có \(n\) số hạng đều bằng 1 nên kết quả là \(n\). Trường hợp này phải tách riêng vì công thức phân thức có mẫu \(1-r=0\).

### 6.4. Giai thừa và tích liên tiếp

Với \(n\ge1\):

\[
n!=\prod_{i=1}^{n}i.
\]

Ví dụ \(5!=1\cdot2\cdot3\cdot4\cdot5=120\). Giai thừa xuất hiện trong hoán vị, tổ hợp và số cách sắp xếp. Quy ước \(0!=1\) được dùng nhất quán với tích rỗng.

## 7. Tổng nhiều lớp và cận phụ thuộc chỉ số

Một tổng có thể chứa một tổng khác. Ví dụ:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}1.
\]

Với mỗi \(i\), tổng bên trong có \(i\) số hạng bằng 1, nên biểu thức bằng:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

Đây cũng là số cặp số nguyên \((i,j)\) thỏa mãn \(1\le j\le i\le n\). Cận của \(j\) phụ thuộc vào \(i\), vì vậy cần đọc tổng bên trong sau khi cố định một giá trị của chỉ số bên ngoài.

Với các tổng hữu hạn, nếu miền chỉ số là một hình chữ nhật độc lập, có thể đổi thứ tự lấy tổng:

\[
\sum_{i=m}^{n}\sum_{j=p}^{q}a_{i,j}
=\sum_{j=p}^{q}\sum_{i=m}^{n}a_{i,j}.
\]

Khi miền chỉ số phụ thuộc lẫn nhau, đổi thứ tự có thể cần viết lại cận. Không thể chỉ hoán đổi hai dấu tổng mà giữ nguyên mọi cận nếu điều kiện của các chỉ số đã thay đổi.

## 8. Quy ước biên trong toán học và lập trình

Đây là phần đặc biệt quan trọng khi chuyển công thức thành vòng lặp. Ký hiệu tổng và tích với hai cận nguyên thường lấy **cả hai đầu mút**:

\[
\sum_{i=l}^{r}a_i
=a_l+a_{l+1}+\cdots+a_r
\quad(l\le r).
\]

Số chỉ số được lấy là \(r-l+1\). Trong nhiều ngôn ngữ lập trình và thư viện, khoảng chỉ số lại thường được biểu diễn theo dạng **nửa mở** \([l,r)\): lấy \(l\), nhưng không lấy \(r\). Khi đó:

\[
[l,r)=\{l,l+1,\ldots,r-1\},
\]

và có \(r-l\) phần tử nếu \(l\le r\). Mối liên hệ với ký hiệu tổng là:

\[
\sum_{i=l}^{r-1}a_i.
\]

Hai cách viết mô tả hai quy ước biên khác nhau:

| Cách viết | Chỉ số được lấy | Số phần tử khi khoảng không rỗng |
|---|---|---:|
| Cận đóng \([l,r]\) | \(l,l+1,\ldots,r\) | \(r-l+1\) |
| Cận nửa mở \([l,r)\) | \(l,l+1,\ldots,r-1\) | \(r-l\) |

### 8.1. Ví dụ chuyển tổng sang vòng lặp

Giả sử cần tính:

\[
S=\sum_{i=2}^{5}i=2+3+4+5=14.
\]

Vòng lặp dùng điều kiện nhỏ hơn hoặc bằng cận trên:

~~~java
int sum = 0;
for (int i = 2; i <= 5; i++) {
    sum += i;
}
~~~

Nếu dùng điều kiện \(i<5\), vòng lặp chỉ lấy 2, 3, 4 và bỏ sót số hạng 5. Ngược lại, nếu cận trên đã là cận loại trừ thì phải dùng \(i<r\):

~~~java
int sum = 0;
for (int i = 2; i < 6; i++) {
    sum += i;
}
~~~

Hai đoạn mã trên đều tính tổng từ 2 đến 5. Điều kiện dừng phải phù hợp với ý nghĩa của cận.

### 8.2. Khoảng nửa mở và chỉ số mảng

Mảng có \(n\) phần tử thường có chỉ số từ 0 đến \(n-1\). Vì thế, duyệt toàn bộ mảng có thể viết:

~~~java
for (int i = 0; i < n; i++) {
    // xử lý phần tử a[i]
}
~~~

Khoảng \([0,n)\) có đúng \(n\) vị trí. Khi cần duyệt một đoạn từ vị trí \(l\) đến trước vị trí \(r\), dùng \([l,r)\); số phần tử là \(r-l\). Cách biểu diễn này thuận tiện khi chia đoạn liền nhau: \([l,k)\) và \([k,r)\) không chồng lấn, không bỏ sót phần tử và ghép lại thành \([l,r)\).

### 8.3. Trường hợp khoảng rỗng

Khoảng nửa mở \([l,l)\) không chứa phần tử nào. Vòng lặp:

~~~java
for (int i = l; i < l; i++) {
    // không chạy
}
~~~

sẽ không thực hiện thân vòng lặp. Nếu biến tích được khởi tạo bằng 1, kết quả giữ nguyên là 1; nếu biến tổng được khởi tạo bằng 0, kết quả giữ nguyên là 0. Điều này khớp với quy ước tích rỗng và tổng rỗng.

## 9. Dùng ký hiệu tổng để phân tích thuật toán

Ký hiệu tổng giúp đếm số thao tác của các vòng lặp lồng nhau. Xét thuật toán có vòng lặp ngoài chạy \(i=1,\ldots,n\), còn vòng lặp trong chạy \(j=1,\ldots,i\):

~~~text
count = 0
for i = 1 to n:
    for j = 1 to i:
        count = count + 1
~~~

Ở lượt \(i\), vòng lặp trong chạy \(i\) lần. Tổng số lần thực hiện câu lệnh bên trong là:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\frac{n^2+n}{2}.
\]

Khi \(n\) tăng, số thao tác tăng theo bậc hai, nên \(T(n)\in\Theta(n^2)\). Nếu nhầm cận trong thành \(j=1,\ldots,i-1\), số thao tác sẽ là:

\[
\sum_{i=1}^{n}(i-1)=\frac{n(n-1)}{2}.
\]

Hai biểu thức khác nhau về giá trị chính xác, dù đều có bậc tăng trưởng \(\Theta(n^2)\). Khi cần chứng minh số thao tác chính xác, không được bỏ qua sai khác ở cận.

## 10. Các lỗi thường gặp

1. **Quên tính cận trên.** Với \(\sum_{i=1}^{n}a_i\), chỉ số \(n\) được lấy. Nếu muốn dừng trước \(n\), phải viết cận hoặc điều kiện rõ ràng theo quy ước nửa mở.
2. **Đếm sai số phần tử.** Khoảng đóng \([l,r]\) có \(r-l+1\) phần tử; khoảng nửa mở \([l,r)\) có \(r-l\) phần tử.
3. **Đổi chỉ số nhưng quên đổi cận.** Khi đặt \(j=i+c\), cả cận dưới lẫn cận trên phải được dịch thêm \(c\).
4. **Khởi tạo tích bằng 0.** Tích cần khởi tạo bằng phần tử đơn vị 1; nếu khởi tạo bằng 0, mọi kết quả sau đó đều bằng 0.
5. **Áp dụng tính tuyến tính cho tích.** Tổng có thể tách theo phép cộng, nhưng tích không phân phối theo cách tương tự.
6. **Quên trường hợp rỗng.** Khi cận dưới lớn hơn cận trên, cần áp dụng quy ước tổng rỗng bằng 0 và tích rỗng bằng 1 nếu đang dùng quy ước tổng/tích hữu hạn chuẩn.
7. **Dùng công thức có điều kiện mà bỏ qua trường hợp đặc biệt.** Công thức cấp số nhân có mẫu \(1-r\), nên phải xét riêng \(r=1\).

## 11. Bài tập tự kiểm tra

**Câu 1.** Khai triển và tính \(\sum_{i=3}^{6}(2i-1)\).

**Câu 2.** Có bao nhiêu số hạng trong \(\sum_{i=4}^{12}a_i\)?

**Câu 3.** Tính \(\prod_{i=1}^{4}(i+1)\).

**Câu 4.** Theo quy ước tổng rỗng và tích rỗng, giá trị của \(\sum_{i=5}^{2}a_i\) và \(\prod_{i=5}^{2}a_i\) là bao nhiêu?

**Câu 5.** Đổi chỉ số để viết \(\sum_{i=0}^{n-1}a_{i+1}\) với chỉ số bắt đầu từ 1.

**Câu 6.** Một vòng lặp có điều kiện \(i<10\), bắt đầu tại \(i=3\) và tăng mỗi lần 1, chạy bao nhiêu lần và tương ứng với khoảng chỉ số nào?

**Câu 7.** Một vòng lặp ngoài chạy \(i=1,\ldots,n\), vòng lặp trong chạy \(j=1,\ldots,i-1\). Hãy biểu diễn tổng số lần chạy của vòng trong bằng ký hiệu tổng và rút gọn.

### Gợi ý đáp án

1. \(5+7+9+11=32\).
2. \(12-4+1=9\) số hạng.
3. \(2\cdot3\cdot4\cdot5=120\).
4. Tổng rỗng bằng 0; tích rỗng bằng 1.
5. Đặt \(j=i+1\), được \(\sum_{j=1}^{n}a_j\).
6. Chạy 7 lần với các giá trị \(3,4,5,6,7,8,9\), tức khoảng \([3,10)\).
7. Số lần chạy là \(\sum_{i=1}^{n}(i-1)=n(n-1)/2\).

## Kết luận

Ký hiệu \(\sum\) mô tả phép cộng các số hạng theo chỉ số, còn \(\prod\) mô tả phép nhân các thừa số. Cận dưới và cận trên của hai ký hiệu này thường được hiểu là bao gồm cả hai đầu mút; khi cận dưới lớn hơn cận trên, tổng rỗng bằng 0 và tích rỗng bằng 1. Khi chuyển công thức sang chương trình, cần phân biệt khoảng đóng \([l,r]\) với khoảng nửa mở \([l,r)\), kiểm tra số phần tử và xử lý đúng trường hợp không có phần tử. Những quy ước này giúp viết công thức, chứng minh và đếm thao tác thuật toán chính xác.
