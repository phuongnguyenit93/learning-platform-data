# Vòng lặp chia đôi và số bước theo logarit

Không phải vòng lặp nào cũng xử lý thêm một phần tử ở mỗi lượt. Có những thuật toán giảm một đại lượng còn một nửa sau mỗi bước, hoặc tăng một chỉ số lên gấp đôi để nhanh chóng đạt đến một ngưỡng. Số bước của các vòng lặp này thường tỷ lệ với logarit của kích thước đầu vào.

Ví dụ, tìm kiếm nhị phân liên tục loại bỏ khoảng một nửa miền tìm kiếm sau mỗi phép so sánh. Một vòng lặp nhân chỉ số với 2 cũng chỉ cần khoảng \(\log_2 n\) lần lặp để đưa chỉ số từ 1 lên ít nhất \(n\). Hiểu đúng cơ chế thay đổi theo tỉ lệ giúp phân biệt vòng lặp tuyến tính với vòng lặp logarit, đồng thời tránh các lỗi đếm số bước do làm tròn số nguyên hoặc điều kiện dừng.

Bài học thuộc chương **Vòng lặp** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Sau bài học, người học có thể:

- Nhận diện vòng lặp chia đôi, giảm theo một tỉ lệ cố định và tăng theo cấp số nhân.
- Thiết lập bất đẳng thức mô tả giá trị của biến sau \(k\) vòng lặp.
- Tính hoặc chặn số vòng lặp bằng logarit và xử lý chính xác điều kiện dừng.
- Phân tích tìm kiếm nhị phân và các thuật toán thu hẹp miền tìm kiếm.
- Phân biệt số vòng lặp với tổng công việc nếu chi phí mỗi lượt thay đổi.
- Phân tích vòng lặp lồng nhau có các biến thay đổi theo tỉ lệ.

## 1. Từ thay đổi cộng sang thay đổi nhân

Xét hai vòng lặp:

~~~text
i = 0
while i < n:
    process(i)
    i = i + 1
~~~

và:

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

Trong vòng lặp thứ nhất, biến \(i\) tăng thêm 1. Sau \(k\) lượt:

\[
i_k=k
\]

Muốn đạt \(i\geq n\), cần khoảng \(n\) lượt, nên số vòng lặp là \(\Theta(n)\).

Trong vòng lặp thứ hai, biến \(i\) được nhân 2. Sau \(k\) lượt:

\[
i_k=2^k
\]

Điều kiện dừng \(2^k\geq n\) tương đương:

\[
k\geq\log_2 n
\]

Vì \(k\) là số nguyên, số lượt là số nguyên nhỏ nhất thỏa điều kiện, tức \(\lceil\log_2 n\rceil\) với \(n>1\). Do đó số vòng lặp là \(\Theta(\log n)\).

Khác biệt cốt lõi nằm ở cách đại lượng thay đổi:

- Tăng hoặc giảm một lượng cố định thường dẫn đến số bước tuyến tính theo khoảng cách.
- Nhân hoặc chia cho một hệ số cố định lớn hơn 1 thường dẫn đến số bước logarit theo tỉ lệ giữa giá trị đầu và ngưỡng.

## 2. Vòng lặp chia đôi

Một vòng lặp chia đôi thường có dạng:

~~~text
x = n
while x > 1:
    process(x)
    x = floor(x / 2)
~~~

Giả sử \(n\) là số nguyên dương. Sau \(k\) lượt, giá trị của \(x\) là:

\[
x_k=\left\lfloor\frac{n}{2^k}\right\rfloor
\]

Vòng lặp dừng khi \(x_k\leq1\). Điều kiện này tương đương:

\[
\left\lfloor\frac{n}{2^k}\right\rfloor\leq1
\quad\Longleftrightarrow\quad
n<2^{k+1}
\]

Số lượt chính xác với phép chia nguyên lấy phần nguyên và điều kiện \(x>1\) là:

\[
k=\lfloor\log_2 n\rfloor
\]

với \(n\geq1\). Chẳng hạn:

| \(n\) ban đầu | Dãy giá trị của \(x\) trước mỗi lượt | Số lượt |
|---:|---|---:|
| 1 | Không có lượt | 0 |
| 2 | 2 | 1 |
| 5 | 5, 2 | 2 |
| 8 | 8, 4, 2 | 3 |
| 13 | 13, 6, 3 | 3 |

Do đó:

\[
T(n)=\Theta(\log n)
\]

nếu mỗi lượt thực hiện công việc hằng số. Khi chỉ cần cận tiệm cận, việc phân biệt \(\lfloor\log_2 n\rfloor\) với \(\lceil\log_2 n\rceil\) không làm thay đổi bậc tăng. Nhưng khi viết số lượt chính xác hoặc xử lý trường hợp biên, quy tắc làm tròn phải được xác định.

### 2.1. Chia nguyên và chia thực

Trong chương trình, phép chia có thể là chia nguyên hoặc chia thực. Nếu \(x\) là số nguyên và cập nhật bằng phép chia nguyên, giá trị thường trở thành:

\[
x\leftarrow\left\lfloor x/2\right\rfloor
\]

Nếu dùng phép làm tròn lên:

\[
x\leftarrow\left\lceil x/2\right\rceil
\]

thì số lượt để đưa \(x\) về 1 hoặc nhỏ hơn có thể khác ở các giá trị không phải lũy thừa của 2. Chẳng hạn, với \(n=5\), chia lấy phần nguyên tạo dãy \(5,2,1\), cần 2 lượt; chia làm tròn lên tạo dãy \(5,3,2,1\), cần 3 lượt.

Cả hai đều có số bước \(\Theta(\log n)\). Phân tích tiệm cận không thay thế việc mô tả chính xác phép cập nhật và điều kiện dừng.

### 2.2. Dừng ở ngưỡng khác 1

Giả sử vòng lặp chia đôi đến khi \(x\leq q\), với \(q\geq1\) là một hằng số:

~~~text
x = n
while x > q:
    process(x)
    x = floor(x / 2)
~~~

Sau \(k\) lượt, bỏ qua ảnh hưởng làm tròn để lấy cận, ta có:

\[
x_k\leq\frac{n}{2^k}
\]

Để đạt \(x_k\leq q\), chỉ cần:

\[
\frac{n}{2^k}\leq q
\quad\Longrightarrow\quad
k\geq\log_2(n/q)
\]

Vì \(q\) cố định, số lượt là \(O(\log n)\). Nếu \(n\) lớn hơn \(q\) và mỗi bước thực sự giảm theo một nửa, số lượt cũng có cận dưới cùng bậc, nên là \(\Theta(\log n)\).

Nếu \(q\) cũng là tham số đầu vào, cần giữ tỉ số \(n/q\). Số bước phụ thuộc vào \(\log(n/q)\), không thể luôn rút gọn thành \(\Theta(\log n)\).

## 3. Vòng lặp nhân đôi

Một vòng lặp nhân đôi có dạng:

~~~text
i = 1
while i < n:
    process(i)
    i = 2 * i
~~~

Sau \(k\) lượt, \(i=2^k\). Vòng lặp dừng khi \(2^k\geq n\), nên số lượt là:

\[
k=\lceil\log_2 n\rceil
\]

với \(n>1\), và bằng 0 nếu \(n\leq1\). Do đó số lượt là \(\Theta(\log n)\) khi \(n\) tăng.

Vòng lặp nhân đôi thường xuất hiện khi:

- Tìm một cận trên bằng cách thử các giá trị 1, 2, 4, 8, ...
- Mở rộng phạm vi tìm kiếm cho đến khi tìm thấy một giá trị vượt ngưỡng.
- Xây dựng các mức kích thước theo lũy thừa của 2.
- Duyệt các bước nhảy tăng theo cấp số nhân.

Ví dụ, nếu một thuật toán cần tìm một số nguyên \(x\) chưa biết nhưng biết \(x\geq1\), nó có thể thử 1, 2, 4, 8, ... cho đến khi gặp giá trị không nhỏ hơn \(x\). Giá trị thử đầu tiên vượt hoặc bằng \(x\) không lớn hơn \(2x\), nên quá trình tìm cận cần \(O(\log x)\) lần thử. Sau đó có thể tìm chính xác trong đoạn vừa khoanh bằng tìm kiếm nhị phân.

## 4. Tổng quát hóa: giảm theo một tỉ lệ cố định

Không nhất thiết phải chia đôi. Giả sử mỗi lượt biến \(x\) thành không quá \(q x\), với \(0<q<1\):

\[
x_{i+1}\leq qx_i
\]

Sau \(k\) lượt:

\[
x_k\leq q^k x_0
\]

Muốn \(x_k\leq t\), với \(0<t<x_0\), chỉ cần:

\[
q^k x_0\leq t
\]

Lấy logarit:

\[
k\ln q\leq\ln(t/x_0)
\]

Vì \(\ln q<0\), khi chia cho \(\ln q\), chiều bất đẳng thức đổi:

\[
k\geq\frac{\ln(x_0/t)}{\ln(1/q)}
=\log_{1/q}(x_0/t)
\]

Vậy số lượt cần thiết có cận:

\[
O\left(\log_{1/q}\frac{x_0}{t}\right)
\]

Nếu \(q\) là hằng số độc lập với đầu vào, cơ số logarit chỉ ảnh hưởng hệ số nhân:

\[
\log_{1/q}n=\frac{\ln n}{\ln(1/q)}=\Theta(\log n)
\]

Đây là lý do trong ký pháp tiệm cận, cơ số logarit lớn hơn 1 thường không quan trọng:

\[
\log_a n=\Theta(\log_b n)
\]

với mọi hằng số \(a,b>1\).

Nếu hệ số giảm \(q\) thay đổi theo \(n\), không được xem mẫu \(\ln(1/q)\) là hằng số. Chẳng hạn, giảm theo hệ số \(1-1/n\) gần bằng 1 có thể cần nhiều bước hơn logarit.

## 5. Phân tích số vòng lặp bằng bất biến dạng lũy thừa

Một cách có hệ thống để phân tích vòng lặp nhân hoặc chia là biểu diễn biến theo số lượt \(k\).

Với vòng lặp nhân đôi:

\[
i_k=i_0\cdot2^k
\]

Với vòng lặp nhân hệ số \(a>1\):

\[
i_k=i_0a^k
\]

Với vòng lặp chia đôi:

\[
x_k\approx x_0/2^k
\]

Sau đó thay biểu thức này vào điều kiện tiếp tục hoặc điều kiện dừng. Ví dụ, nếu vòng lặp tiếp tục khi \(i_k<n\), ta giải:

\[
i_0a^k<n
\]

\[
k<\log_a(n/i_0)
\]

Số lượt là \(O(\log(n/i_0))\), với \(i_0\) dương và \(a>1\) cố định.

Điều kiện dừng có thể là lớn hơn, lớn hơn hoặc bằng, nhỏ hơn hoặc bằng. Những khác biệt đó ảnh hưởng đến số lượt chính xác và phép làm tròn, nhưng thường không ảnh hưởng bậc \(\Theta(\log n)\) khi các tham số ban đầu và ngưỡng là hằng số.

## 6. Ví dụ quan trọng: tìm kiếm nhị phân

Tìm kiếm nhị phân tìm một giá trị trong mảng đã được sắp xếp. Ở mỗi bước, thuật toán so sánh giá trị cần tìm với phần tử giữa và loại bỏ nửa miền không thể chứa kết quả.

~~~text
BinarySearch(A, target):
    lo = 0
    hi = length(A) - 1
    while lo <= hi:
        mid = lo + floor((hi - lo) / 2)
        if A[mid] == target:
            return mid
        if A[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return NOT_FOUND
~~~

Giả sử ban đầu có \(n\) phần tử. Sau mỗi lần so sánh không tìm thấy kết quả, số phần tử ứng viên còn lại không vượt quá một nửa số phần tử trước đó, bỏ qua sai khác làm tròn. Sau \(k\) bước, số ứng viên bị chặn bởi:

\[
N_k\leq\frac{n}{2^k}
\]

Khi \(N_k<1\), miền tìm kiếm rỗng. Điều kiện đủ là:

\[
\frac{n}{2^k}<1
\quad\Longrightarrow\quad
k>\log_2 n
\]

Vì vậy số phép so sánh trong trường hợp xấu nhất là \(O(\log n)\). Với \(n\geq1\), cận chặt là \(\Theta(\log n)\), vì có những trường hợp cần tiếp tục chia đôi qua một số bước tỷ lệ với \(\log n\). Nếu phần tử nằm ngay giữa, thuật toán có thể kết thúc sau một phép so sánh; đó là trường hợp tốt nhất \(O(1)\).

### 6.1. Ví dụ đếm số bước

Với \(n=16\), số phần tử ứng viên tối đa qua các bước có thể được hình dung:

| Trước bước | Số ứng viên tối đa |
|---:|---:|
| 1 | 16 |
| 2 | 8 |
| 3 | 4 |
| 4 | 2 |
| 5 | 1 |

Sau khoảng \(\log_2 16=4\) lần chia đôi, miền còn một phần tử; cần thêm tối đa một lần so sánh để xác định hoặc loại bỏ phần tử đó. Cách đếm chính xác phụ thuộc việc tính bước kiểm tra phần tử cuối và cách cài đặt điều kiện vòng lặp. Bậc tiệm cận vẫn là \(\Theta(\log n)\).

### 6.2. Tính đúng đắn và số bước là hai lập luận khác nhau

Để chứng minh tìm kiếm nhị phân đúng, cần chỉ ra rằng nếu giá trị tồn tại thì nó luôn nằm trong đoạn chỉ số hiện tại \([lo,hi]\), và mỗi cập nhật loại bỏ phần không thể chứa giá trị. Đó là lập luận về bất biến và tính đúng đắn.

Để chứng minh thuật toán kết thúc nhanh, cần chỉ ra độ dài đoạn ứng viên giảm theo một tỉ lệ cố định sau mỗi bước. Đó là lập luận về số bước. Một bài phân tích đầy đủ nên kiểm tra cả hai: thuật toán loại bỏ đúng miền và miền giảm đủ nhanh.

## 7. Vòng lặp giảm một nửa nhưng công việc mỗi lượt không hằng số

Số lượt logarit không tự động có nghĩa tổng thời gian là \(O(\log n)\). Phải tính chi phí của thân vòng lặp.

Giả sử vòng lặp có giá trị \(x=n,n/2,n/4,\ldots\), nhưng mỗi lượt xử lý \(O(x)\) phần tử. Tổng công việc là:

\[
n+\frac n2+\frac n4+\cdots
<2n
\]

Do đó tổng thời gian là \(O(n)\), dù chỉ có \(O(\log n)\) lượt.

Ngược lại, nếu mỗi lượt thực hiện một thao tác hằng số, tổng thời gian là \(O(\log n)\). Nếu mỗi lượt sắp xếp hoặc quét một cấu trúc có chi phí phụ thuộc \(x\), cần lập tổng theo kích thước ở từng lượt.

Ví dụ:

~~~text
x = n
while x > 1:
    for j = 1 to x:
        process(j)
    x = floor(x / 2)
~~~

Tổng số lần thực hiện process bị chặn bởi:

\[
\sum_{i=0}^{\lfloor\log_2 n\rfloor}
\left\lfloor\frac{n}{2^i}\right\rfloor
=O(n)
\]

Đây là cấp số nhân giảm, có tổng nhỏ hơn \(2n\). Không được nhân số lượt \(O(\log n)\) với chi phí lớn nhất \(O(n)\) rồi kết luận \(O(n\log n)\) nếu chi phí thực tế ở các lượt giảm dần theo \(x\).

## 8. Vòng lặp lồng nhau với biến logarit

Khi có vòng lặp lồng nhau, cần xác định số lượt của từng vòng và liệu số lượt vòng trong có phụ thuộc vòng ngoài hay không.

### 8.1. Hai vòng đều có số lượt logarit

~~~text
i = 1
while i < n:
    j = 1
    while j < n:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

Vòng ngoài chạy \(\Theta(\log n)\) lượt. Mỗi lần vòng ngoài chạy, vòng trong cũng chạy \(\Theta(\log n)\) lượt. Vì vậy:

\[
T(n)=\Theta(\log n\cdot\log n)
=\Theta((\log n)^2)
\]

### 8.2. Vòng ngoài tuyến tính, vòng trong logarit

~~~text
for i = 1 to n:
    j = 1
    while j < n:
        process(i, j)
        j = 2 * j
~~~

Vòng ngoài chạy \(n\) lượt; mỗi lượt của vòng ngoài gọi vòng trong \(\Theta(\log n)\) lượt. Do đó:

\[
T(n)=\Theta(n\log n)
\]

### 8.3. Vòng trong phụ thuộc biến vòng ngoài

~~~text
i = 1
while i <= n:
    j = 1
    while j < i:
        process(i, j)
        j = 2 * j
    i = 2 * i
~~~

Vòng ngoài nhận các giá trị \(1,2,4,\ldots\), nên có \(\Theta(\log n)\) lượt. Ở lượt mà \(i=2^r\), vòng trong chạy khoảng \(r=\Theta(\log i)\) lượt. Tổng số lần thực hiện thân là:

\[
\sum_{r=0}^{\lfloor\log_2 n\rfloor}O(r)
=O((\log n)^2)
\]

Trong trường hợp có đủ các mức đến gần \(n\), tổng này cũng có cận dưới cùng bậc, nên là \(\Theta((\log n)^2)\). Đây là ví dụ cho thấy không thể chỉ đếm hai vòng riêng lẻ rồi nhân máy móc; phải cộng số lượt thực tế của vòng trong theo từng lượt ngoài.

## 9. Vòng lặp nhân đôi và tổng cấp số nhân

Không phải mọi vòng lặp có biến nhân đôi đều có tổng thời gian \(O(\log n)\). Điều đó chỉ đúng nếu công việc mỗi lượt là \(O(1)\).

Xét:

~~~text
i = 1
while i <= n:
    for j = 1 to i:
        process(j)
    i = 2 * i
~~~

Các giá trị của \(i\) là \(1,2,4,\ldots,2^r\), với \(2^r\leq n\). Số lượt ngoài là \(\Theta(\log n)\), nhưng tổng số lần thực hiện process là:

\[
1+2+4+\cdots+2^r
=2^{r+1}-1
=\Theta(2^r)
=\Theta(n)
\]

Ở đây \(2^r\) là lũy thừa của 2 lớn nhất không vượt quá \(n\), nên \(2^r=\Theta(n)\). Tổng thời gian là \(\Theta(n)\), không phải \(\Theta(\log n)\).

Một cách nhớ hữu ích:

- Đếm số lần lặp: dùng logarit khi biến nhân hoặc chia theo tỉ lệ cố định.
- Đếm tổng công việc: cộng chi phí của từng lượt; có thể xuất hiện cấp số nhân tăng hoặc giảm.

## 10. Các dạng vòng lặp liên quan

### 10.1. Giảm một nửa phần còn lại

~~~text
remaining = n
while remaining > 0:
    process_one_part()
    remaining = floor(remaining / 2)
~~~

Vòng lặp có \(O(\log n)\) lượt nếu mỗi lần cập nhật đưa giá trị về không quá một nửa. Với chia nguyên, khi \(n>0\), số lượt cho đến 0 là \(\lfloor\log_2 n\rfloor+1\).

### 10.2. Tăng theo hệ số cố định

~~~text
i = 1
while i < n:
    process(i)
    i = 3 * i
~~~

Sau \(k\) lượt, \(i=3^k\). Số lượt là \(\lceil\log_3 n\rceil\) khi \(n>1\), và thuộc \(\Theta(\log n)\).

### 10.3. Nhân đôi cho đến khi vượt một ngưỡng

~~~text
bound = 1
while bound < target:
    bound = 2 * bound
~~~

Nếu target là số nguyên dương, số lượt là \(\lceil\log_2 target\rceil\) khi target lớn hơn 1. Giá trị bound cuối cùng nhỏ hơn \(2\cdot target\), nên thuật toán không chỉ có số lượt logarit mà còn tạo ra một cận trên không vượt quá hai lần giá trị mục tiêu.

## 11. Tính logarit và đơn vị đo đầu vào

Trong phân tích thuật toán, logarit có thể có cơ số 2, 10 hoặc \(e\). Với cơ số là hằng số lớn hơn 1:

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Hệ số \(1/\log_b a\) là hằng số, nên:

\[
\log_a n=\Theta(\log_b n)
\]

Do đó, nếu chỉ xét bậc tiệm cận, ta thường viết \(O(\log n)\) mà không ghi cơ số. Nhưng trong tính số lượt chính xác, cơ số cần khớp với hệ số nhân hoặc chia của vòng lặp.

Đôi khi kích thước đầu vào được biểu diễn bằng số bit thay vì giá trị số. Một số nguyên \(N\) cần khoảng \(\log_2 N\) bit để biểu diễn. Vì vậy, vòng lặp chia đôi giá trị số \(N\) có số lượt \(O(\log N)\), tức tuyến tính theo số bit đầu vào. Phân biệt hai cách đo này rất quan trọng trong mô hình độ phức tạp bit.

Ví dụ, nếu một số nguyên có \(b\) bit thì giá trị của nó có thể lên đến gần \(2^b\). Chia đôi số đó cho đến 1 cần \(O(b)\) lượt, không phải \(O(\log b)\) lượt.

## 12. Lỗi thường gặp khi đếm vòng lặp logarit

- **Nhầm cập nhật cộng với cập nhật nhân.** \(i=i+1\) và \(i=2i\) có tốc độ tăng rất khác nhau.
- **Quên giá trị khởi tạo.** Nếu bắt đầu từ \(i_0\) thay vì 1, số bước phụ thuộc vào tỉ số \(n/i_0\).
- **Bỏ qua điều kiện dừng.** Dùng \(i<n\) và \(i\leq n\) có thể khác một lượt ở biên.
- **Không xét phép làm tròn.** Chia nguyên lấy phần nguyên và chia làm tròn lên có số bước chính xác khác nhau.
- **Kết luận thời gian \(O(\log n)\) chỉ từ số lượt.** Thân vòng lặp có thể tốn \(O(n)\), \(O(i)\) hoặc một chi phí khác.
- **Nhân số lượt vòng ngoài với số lượt vòng trong mà không xét phụ thuộc.** Vòng trong có thể chạy ít dần hoặc nhiều dần theo biến ngoài.
- **Quên miền đầu vào nhỏ.** Với \(n\leq1\), một số vòng lặp không chạy; công thức logarit cần được phát biểu với điều kiện thích hợp.
- **Nhầm logarit của giá trị với logarit của độ dài biểu diễn.** Nếu đầu vào đã được đo bằng số bit \(b\), logarit của giá trị có thể tỷ lệ với \(b\).
- **Xem một hệ số giảm gần 1 là hằng số giảm mạnh.** Nếu hệ số phụ thuộc \(n\), số lượt có thể không còn là \(\Theta(\log n)\).

## 13. Quy trình phân tích vòng lặp chia đôi

Khi gặp một vòng lặp thay đổi biến theo tỉ lệ, hãy làm theo các bước:

1. Ghi giá trị ban đầu của biến và điều kiện tiếp tục vòng lặp.
2. Viết công thức của biến sau \(k\) lượt, chẳng hạn \(i_k=i_0a^k\) hoặc \(x_k\leq x_0q^k\).
3. Thay công thức vào điều kiện dừng để lập bất đẳng thức theo \(k\).
4. Lấy logarit và chú ý đổi chiều bất đẳng thức khi chia cho logarit âm.
5. Làm tròn số lượt phù hợp với điều kiện nguyên và xử lý các trường hợp biên.
6. Đếm chi phí của thân vòng lặp ở từng lượt.
7. Nếu có vòng lặp lồng nhau, lập tổng theo số lượt thực tế thay vì nhân các cận một cách máy móc.
8. Phát biểu cận tiệm cận theo đúng tham số kích thước đầu vào.

## 14. Bài tập tự luyện

**Bài 1.** Một vòng lặp bắt đầu với \(x=n\), tiếp tục khi \(x>1\), và cập nhật \(x=\lfloor x/2\rfloor\). Hãy viết số lượt chính xác khi \(n\geq1\), rồi suy ra bậc thời gian nếu thân vòng lặp có chi phí hằng số.

**Gợi ý đáp án:** Số lượt là \(\lfloor\log_2 n\rfloor\). Với \(n=1\), số lượt bằng 0. Khi \(n\) tăng, số lượt là \(\Theta(\log n)\), nên thời gian cũng là \(\Theta(\log n)\) nếu mỗi lượt tốn \(O(1)\) và có cận dưới hằng số.

**Bài 2.** Một vòng lặp đặt \(i=3\), mỗi lượt cập nhật \(i=3i\), và dừng khi \(i\geq n\). Hãy ước lượng số lượt theo \(n\).

**Gợi ý đáp án:** Sau \(k\) lượt, \(i=3^{k+1}\). Cần \(3^{k+1}\geq n\), nên \(k\geq\log_3 n-1\). Số lượt là \(O(\log n)\) và với \(n\) tăng là \(\Theta(\log n)\).

**Bài 3.** Một vòng lặp chia đôi \(x\) từ \(n\) xuống 1. Ở mỗi lượt, thuật toán duyệt \(x\) phần tử. Hãy xác định tổng thời gian.

**Gợi ý đáp án:** Số lượt là \(\Theta(\log n)\), nhưng chi phí mỗi lượt lần lượt bị chặn bởi \(n,n/2,n/4,\ldots\). Tổng là:

\[
n+\frac n2+\frac n4+\cdots<2n
\]

Vì lượt đầu duyệt đủ \(n\) phần tử nên tổng thời gian có cận dưới \(\Omega(n)\). Kết hợp với cận trên ở trên, tổng thời gian là \(\Theta(n)\).

**Bài 4.** Một vòng lặp ngoài nhân đôi \(i\) từ 1 đến \(n\). Mỗi lượt ngoài chạy một vòng trong có \(i\) lần lặp. Hãy xác định tổng số lần thực hiện thân vòng trong.

**Gợi ý đáp án:** Các giá trị \(i\) là \(1,2,4,\ldots,2^r\), với \(2^r\leq n<2^{r+1}\). Tổng số lượt là \(1+2+\cdots+2^r=2^{r+1}-1=\Theta(n)\).

## Kết luận

Vòng lặp chia đôi hoặc nhân một biến với hệ số cố định thường có số lượt tỷ lệ với logarit của tỉ số giữa giá trị đầu và ngưỡng dừng. Muốn chứng minh, hãy biểu diễn biến sau \(k\) lượt bằng một lũy thừa, giải bất đẳng thức dừng và xử lý đúng phép làm tròn. Số lượt logarit chỉ dẫn đến thời gian logarit khi chi phí mỗi lượt là hằng số; nếu thân vòng lặp xử lý số phần tử thay đổi, phải cộng chi phí của mọi lượt. Cách phân tích này là nền tảng để hiểu tìm kiếm nhị phân, mở rộng phạm vi theo cấp số nhân và nhiều thuật toán thu hẹp miền tìm kiếm.
