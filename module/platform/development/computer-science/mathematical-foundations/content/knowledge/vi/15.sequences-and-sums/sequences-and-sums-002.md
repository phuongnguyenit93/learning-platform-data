# Cách mô tả dãy bằng công thức và quy tắc truy hồi

Dãy số xuất hiện khi ta mô tả một giá trị thay đổi theo thời gian, theo bước tính hoặc theo kích thước đầu vào. Ví dụ, số dư tài khoản sau mỗi tháng, số phần tử được xử lý sau mỗi vòng lặp và số lời gọi trong một thuật toán đệ quy đều có thể được biểu diễn bằng dãy.

Có hai cách mô tả thường gặp. **Công thức tường minh** tính trực tiếp số hạng tại một vị trí từ chỉ số của nó. **Quy tắc truy hồi** xác định số hạng mới dựa trên một hoặc nhiều số hạng trước đó, cùng với các giá trị ban đầu. Hiểu cả hai cách giúp ta chuyển giữa mô hình toán học, chứng minh bằng quy nạp và cài đặt thuật toán.

## 1. Dãy là một hàm trên tập chỉ số

Một **dãy** là một hàm có miền xác định là tập chỉ số thường có dạng:

\[
\mathbb{N}_0=\{0,1,2,\ldots\}
\]

hoặc:

\[
\mathbb{N}_1=\{1,2,3,\ldots\}
\]

Nếu các số hạng thuộc tập \(A\), ta có thể viết:

\[
a:\mathbb{N}_0\to A
\]

và ký hiệu giá trị tại chỉ số \(n\) là \(a_n\) hoặc \(a(n)\). Dãy được viết:

\[
a_0,a_1,a_2,\ldots
\]

Nếu bắt đầu từ 1, ta viết \(a_1,a_2,a_3,\ldots\). Cả hai quy ước đều hợp lệ; điều quan trọng là phải nêu rõ chỉ số bắt đầu.

Ví dụ, dãy:

\[
2,5,8,11,14,\ldots
\]

có thể được mô tả bởi:

\[
a_n=2+3n,\qquad n\ge0
\]

hoặc nếu chỉ số bắt đầu từ 1:

\[
a_n=3n-1,\qquad n\ge1
\]

Hai biểu thức tạo cùng thứ tự giá trị nhưng gắn số hạng với chỉ số khác nhau. Khi dùng dãy trong chứng minh hoặc chương trình, sai lệch chỉ số có thể làm kết quả lệch một bước.

Một dãy cũng có thể hữu hạn, chẳng hạn \(a_0,\ldots,a_m\), khi miền chỉ số chỉ gồm hữu hạn giá trị. Trong bài học này, ví dụ chủ yếu dùng dãy vô hạn.

## 2. Công thức tường minh

**Công thức tường minh** (explicit formula hoặc closed form) cho phép tính \(a_n\) trực tiếp từ \(n\), không cần lần lượt tính các số hạng trước.

Ví dụ:

\[
a_n=4n+1,\qquad n\ge0
\]

Ta có:

\[
a_0=1,\quad a_1=5,\quad a_2=9,\quad a_3=13
\]

Muốn tính số hạng thứ 100 theo chỉ số bắt đầu từ 0, chỉ cần thay \(n=100\):

\[
a_{100}=4\cdot100+1=401
\]

### Dãy số học

Dãy số học là dãy mà hiệu giữa hai số hạng liên tiếp không đổi:

\[
a_{n+1}-a_n=d
\]

Trong đó \(d\) là công sai. Nếu dãy bắt đầu tại \(a_0\), công thức tường minh là:

\[
a_n=a_0+nd
\]

Ví dụ, với \(a_0=7\), \(d=3\):

\[
a_n=7+3n
\]

Dãy là \(7,10,13,16,\ldots\).

### Dãy hình học

Dãy hình học là dãy mà tỉ số giữa hai số hạng liên tiếp không đổi (khi phép chia có nghĩa):

\[
a_{n+1}=r a_n
\]

Trong đó \(r\) là công bội. Nếu bắt đầu tại \(a_0\), công thức là:

\[
a_n=a_0r^n
\]

Ví dụ, với \(a_0=3\), \(r=2\):

\[
a_n=3\cdot2^n
\]

Dãy là \(3,6,12,24,48,\ldots\).

### Khi nào công thức tường minh hữu ích?

- Tính nhanh một số hạng ở chỉ số lớn.
- Ước lượng tốc độ tăng hoặc giảm của dãy.
- So sánh hai mô hình mà không cần sinh toàn bộ các số hạng.
- Phân tích bộ nhớ và thời gian khi thuật toán cần truy cập một giá trị tại chỉ số bất kỳ.

Không phải dãy nào cũng có công thức tường minh đơn giản. Với những dãy được tạo từ trạng thái trước đó, quy tắc truy hồi có thể tự nhiên và dễ mô tả hơn.

## 3. Quy tắc truy hồi và điều kiện ban đầu

Một **quy tắc truy hồi** (recurrence relation) định nghĩa số hạng hiện tại dựa trên một hoặc nhiều số hạng trước đó.

Ví dụ:

\[
a_0=5,\qquad a_{n+1}=a_n+4\quad(n\ge0)
\]

Ta tính lần lượt:

\[
a_0=5,\quad a_1=9,\quad a_2=13,\quad a_3=17,\ldots
\]

Quy tắc \(a_{n+1}=a_n+4\) cho biết cách chuyển từ số hạng này sang số hạng tiếp theo. Điều kiện \(a_0=5\) xác định điểm bắt đầu.

**Điều kiện ban đầu** (initial condition) là các số hạng được cho trước để quy tắc truy hồi có thể tạo ra một dãy xác định. Chỉ nêu quy tắc mà không có đủ điều kiện ban đầu thường chưa xác định được duy nhất một dãy.

Ví dụ, cùng quy tắc:

\[
a_{n+1}=2a_n
\]

có thể tạo ra nhiều dãy:

- Nếu \(a_0=1\), ta được \(1,2,4,8,\ldots\).
- Nếu \(a_0=3\), ta được \(3,6,12,24,\ldots\).
- Nếu \(a_0=0\), mọi số hạng đều bằng 0.

Vì vậy, quy tắc truy hồi và điều kiện ban đầu phải được đọc như một bộ đặc tả.

### Truy hồi bậc một và bậc cao hơn

Truy hồi bậc một dùng số hạng ngay trước đó:

\[
a_{n+1}=F(a_n,n)
\]

Truy hồi bậc hai có thể dùng hai số hạng trước:

\[
a_n=F(a_{n-1},a_{n-2},n)
\]

Tổng quát, truy hồi bậc \(k\) thường dùng \(k\) số hạng đứng trước. Để xác định dãy theo chiều tăng chỉ số, thông thường cần cho \(k\) giá trị ban đầu liên tiếp.

Ví dụ:

\[
a_0=1,\quad a_1=1,\quad
a_n=a_{n-1}+a_{n-2}\quad(n\ge2)
\]

Quy tắc này cần hai giá trị ban đầu vì mỗi số hạng mới phụ thuộc vào hai số hạng trước.

## 4. Ví dụ: chuyển giữa công thức và truy hồi

### Dãy số học

Cho:

\[
a_n=7+3n,\qquad n\ge0
\]

Ta có:

\[
a_0=7
\]

và:

\[
a_{n+1}=7+3(n+1)=a_n+3
\]

Do đó, một cách mô tả tương đương là:

\[
\boxed{a_0=7,\qquad a_{n+1}=a_n+3}
\]

### Dãy hình học

Cho:

\[
a_n=5\cdot2^n,\qquad n\ge0
\]

Số hạng đầu là \(a_0=5\), và:

\[
a_{n+1}=5\cdot2^{n+1}=2a_n
\]

Vì vậy:

\[
\boxed{a_0=5,\qquad a_{n+1}=2a_n}
\]

### Dãy tổng tích lũy

Giả sử \(S_n\) là tổng của \(n+1\) số hạng đầu tiên của một dãy \(a_n\):

\[
S_n=\sum_{i=0}^{n}a_i
\]

Khi đó:

\[
S_0=a_0,\qquad S_n=S_{n-1}+a_n\quad(n\ge1)
\]

Quy tắc truy hồi thể hiện trực tiếp ý nghĩa tích lũy: tổng mới bằng tổng trước đó cộng số hạng vừa được thêm vào.

## 5. Dãy Fibonacci

Dãy Fibonacci là ví dụ kinh điển của truy hồi bậc hai:

\[
F_0=0,\qquad F_1=1
\]

\[
F_n=F_{n-1}+F_{n-2},\qquad n\ge2
\]

Tính lần lượt:

| \(n\) | \(F_n\) | Cách tính |
|---:|---:|---|
| 0 | 0 | Điều kiện ban đầu |
| 1 | 1 | Điều kiện ban đầu |
| 2 | 1 | \(F_1+F_0=1+0\) |
| 3 | 2 | \(F_2+F_1=1+1\) |
| 4 | 3 | \(F_3+F_2=2+1\) |
| 5 | 5 | \(F_4+F_3=3+2\) |
| 6 | 8 | \(F_5+F_4=5+3\) |
| 7 | 13 | \(F_6+F_5=8+5\) |

Quy tắc truy hồi mô tả dãy ngắn gọn và phản ánh quan hệ giữa các số hạng. Nó cũng gợi ra cách tính lặp: chỉ cần giữ hai số hạng gần nhất để tính số tiếp theo.

~~~text
fib(n):
    if n == 0:
        return 0
    if n == 1:
        return 1

    previous = 0
    current = 1
    for i from 2 to n:
        next = previous + current
        previous = current
        current = next
    return current
~~~

Thuật toán lặp trên tính \(F_n\) trong \(O(n)\) phép cộng và dùng \(O(1)\) biến phụ (không tính kích thước bit của các số nguyên). Một cài đặt đệ quy trực tiếp gọi lại hai nhánh có thể tính lặp nhiều giá trị Fibonacci và tốn thời gian tăng theo hàm mũ nếu không ghi nhớ kết quả.

## 6. Từ truy hồi đến công thức tường minh

Một cách thường dùng để tìm công thức tường minh là khai triển truy hồi qua nhiều bước, nhận ra quy luật rồi kiểm tra bằng quy nạp.

Xét:

\[
a_0=2,\qquad a_{n+1}=a_n+3
\]

Khai triển:

\[
a_1=2+3
\]

\[
a_2=(2+3)+3=2+2\cdot3
\]

\[
a_3=2+3+3+3=2+3\cdot3
\]

Ta dự đoán:

\[
a_n=2+3n
\]

Để chứng minh, dùng quy nạp:

**Cơ sở:** với \(n=0\), \(a_0=2=2+3\cdot0\).

**Bước quy nạp:** giả sử \(a_n=2+3n\). Khi đó:

\[
a_{n+1}=a_n+3=(2+3n)+3
=2+3(n+1)
\]

Mệnh đề đúng với \(n+1\). Vậy công thức đúng với mọi \(n\ge0\).

### Truy hồi cộng một hằng số

Với:

\[
a_0=A,\qquad a_{n+1}=a_n+c
\]

ta có:

\[
a_n=A+cn
\]

### Truy hồi nhân với một hằng số

Với:

\[
a_0=A,\qquad a_{n+1}=r a_n
\]

ta có:

\[
a_n=Ar^n
\]

### Truy hồi vừa nhân vừa cộng

Xét:

\[
a_0=A,\qquad a_{n+1}=r a_n+c
\]

Khai triển một vài bước:

\[
a_1=rA+c
\]

\[
a_2=r(rA+c)+c=r^2A+rc+c
\]

\[
a_3=r^3A+r^2c+rc+c
\]

Với \(r\ne1\), tổng cấp số nhân cho:

\[
a_n=r^nA+c(1+r+\cdots+r^{n-1})
\]

Do đó:

\[
a_n=r^nA+c\frac{r^n-1}{r-1}
\]

Nếu \(r=1\), công thức trở thành:

\[
a_n=A+cn
\]

Công thức này hữu ích trong mô hình tăng trưởng có phần giữ lại theo tỉ lệ \(r\) và một lượng tăng cố định \(c\) ở mỗi bước.

## 7. Quy tắc truy hồi trong phân tích thuật toán

Thời gian chạy của thuật toán đệ quy thường được mô tả bằng một truy hồi. Thay vì mô tả giá trị dữ liệu, dãy \(T(n)\) mô tả số bước hoặc chi phí khi đầu vào có kích thước \(n\).

Ví dụ, một thuật toán giảm kích thước đầu vào còn một nửa và thực hiện thêm một lượng công việc hằng số có thể có:

\[
T(n)=T(n/2)+c
\]

với \(n\) là lũy thừa của 2 và điều kiện cơ sở \(T(1)=d\). Khai triển:

\[
T(n)=T(n/2)+c
=T(n/4)+2c
=\cdots
\]

Sau \(\log_2 n\) lần giảm, kích thước còn 1. Vì vậy:

\[
T(n)=d+c\log_2 n
\]

và:

\[
T(n)=\Theta(\log n)
\]

Ví dụ này cho thấy truy hồi là công cụ để mô tả chi phí của thuật toán. Khi phân tích một thuật toán, cần xác định rõ kích thước bài toán con, số lượng lời gọi đệ quy, chi phí ngoài lời gọi và điều kiện cơ sở.

Một truy hồi có thể mô tả thời gian chạy, bộ nhớ, số lời gọi hoặc số lượng đối tượng được tạo ra. Các đại lượng khác nhau có thể có những truy hồi khác nhau cho cùng một thuật toán.

## 8. Cách kiểm tra một định nghĩa truy hồi

Khi nhận một dãy được cho bằng truy hồi, hãy kiểm tra:

1. **Miền chỉ số:** quy tắc áp dụng từ \(n\) nào? Dãy bắt đầu ở 0 hay 1?
2. **Bậc truy hồi:** số hạng mới phụ thuộc vào bao nhiêu số hạng trước?
3. **Điều kiện ban đầu:** đã cung cấp đủ số hạng để bắt đầu tính chưa?
4. **Tính xác định:** mỗi bước có tạo đúng một số hạng mới không?
5. **Tính hợp lệ:** phép toán có xác định trên miền giá trị đã chọn không?
6. **Một vài số hạng đầu:** tính thủ công để phát hiện lỗi lệch chỉ số hoặc sai điều kiện ban đầu.

Ví dụ, quy tắc:

\[
a_n=a_{n-1}+a_{n-2}
\]

không xác định được dãy nếu chưa cho hai giá trị ban đầu và chưa nêu chỉ số bắt đầu áp dụng.

## 9. Cài đặt dãy bằng vòng lặp và đệ quy

Một quy tắc truy hồi có thể được triển khai theo hai hướng phổ biến.

### Tính lặp từ dưới lên

Ta bắt đầu từ các điều kiện ban đầu, sau đó tính các số hạng theo thứ tự tăng của chỉ số. Cách này thường tránh tính lại cùng một giá trị.

~~~text
a[0] = initialValue
for n from 0 to target - 1:
    a[n + 1] = nextValue(a[n], n)
~~~

Nếu chỉ cần một số hạng gần nhất, có thể lưu một số biến thay vì toàn bộ mảng.

### Tính đệ quy từ trên xuống

Ta định nghĩa hàm tính \(a_n\) bằng cách gọi các giá trị trước đó:

~~~text
sequence(n):
    if n is a base index:
        return initial value
    return recurrence(sequence(n - 1), ...)
~~~

Cách viết này gần với định nghĩa toán học, nhưng cần xem xét số lần gọi, độ sâu ngăn xếp và khả năng tính lặp. Có thể dùng bộ nhớ đệm (memoization) để lưu các kết quả đã tính.

### Chọn cách triển khai

| Cách tính | Điểm mạnh | Điều cần chú ý |
|---|---|---|
| Công thức tường minh | Tính trực tiếp số hạng | Có thể khó tìm hoặc có phép tính số học lớn |
| Lặp từ dưới lên | Tránh tính lặp, kiểm soát bộ nhớ | Cần duyệt qua các chỉ số trước đó |
| Đệ quy trực tiếp | Thể hiện cấu trúc truy hồi tự nhiên | Có thể gọi lặp và dùng nhiều ngăn xếp |
| Đệ quy có ghi nhớ | Giữ cách viết đệ quy và tránh tính lại | Cần bộ nhớ lưu kết quả |

Không có một cách triển khai tốt nhất cho mọi dãy. Lựa chọn phụ thuộc vào việc cần một số hạng hay nhiều số hạng, có công thức tường minh hay không, kích thước đầu vào và giới hạn bộ nhớ.

## 10. Những lỗi thường gặp

- **Không nêu chỉ số bắt đầu:** \(a_0\) và \(a_1\) có thể là hai giá trị khác nhau.
- **Thiếu điều kiện ban đầu:** truy hồi không đủ dữ liệu để xác định dãy duy nhất.
- **Thiếu một giá trị ban đầu cho truy hồi bậc cao:** truy hồi bậc hai thường cần hai giá trị liên tiếp.
- **Sai miền áp dụng:** công thức \(a_n=a_{n-1}+a_{n-2}\) chỉ bắt đầu sau khi hai số hạng trước đã được xác định.
- **Nhầm công thức tường minh với truy hồi:** công thức tường minh dùng chỉ số để tính trực tiếp; truy hồi dùng các số hạng trước.
- **Ngoại suy từ vài số hạng đầu:** nhiều dãy khác nhau có thể bắt đầu bằng cùng một đoạn hữu hạn.
- **Không kiểm tra công thức tìm được:** sau khi đoán công thức từ truy hồi, cần chứng minh, thường bằng quy nạp.
- **Tính lặp lại trong đệ quy:** lời gọi đệ quy trực tiếp có thể tính lại cùng một số hạng nhiều lần.
- **Bỏ qua độ lớn số:** số phép toán có thể tuyến tính theo \(n\), nhưng số bit cần lưu cho \(a_n\) vẫn có thể tăng theo \(n\).

## 11. Tự kiểm tra

**Bài 1.** Cho \(a_n=6+2n\), \(n\ge0\). Tính \(a_0,a_1,a_4\).

\[
a_0=6,\qquad a_1=8,\qquad a_4=14
\]

**Bài 2.** Cho \(a_0=3\), \(a_{n+1}=2a_n\). Hãy viết bốn số hạng đầu và công thức tường minh.

Dãy là \(3,6,12,24,\ldots\), với:

\[
a_n=3\cdot2^n
\]

**Bài 3.** Truy hồi \(F_n=F_{n-1}+F_{n-2}\) cần bao nhiêu điều kiện ban đầu?

Cần hai điều kiện ban đầu liên tiếp, chẳng hạn \(F_0\) và \(F_1\), vì mỗi số hạng mới phụ thuộc vào hai số hạng trước.

**Bài 4.** Tìm công thức tường minh cho:

\[
a_0=4,\qquad a_{n+1}=a_n+5
\]

Ta có:

\[
a_n=4+5n
\]

**Bài 5.** Giải truy hồi:

\[
T(1)=1,\qquad T(n)=T(n/2)+2
\]

với \(n\) là lũy thừa của 2.

Mỗi lần giảm một nửa kích thước, chi phí tăng thêm 2. Có \(\log_2n\) lần giảm để đến 1, nên:

\[
T(n)=1+2\log_2n=\Theta(\log n)
\]

**Bài 6.** Vì sao chỉ biết ba số hạng đầu chưa đủ để xác định duy nhất một dãy?

Vì có thể tồn tại nhiều công thức hoặc quy tắc truy hồi khác nhau tạo ra cùng ba số hạng đầu nhưng khác nhau ở các chỉ số tiếp theo. Cần đặc tả đầy đủ công thức hoặc quy tắc cùng miền chỉ số và điều kiện ban đầu.

Công thức tường minh và quy tắc truy hồi là hai cách nhìn bổ sung cho cùng một dãy. Công thức tường minh thuận tiện khi cần truy cập trực tiếp một số hạng; truy hồi mô tả rõ cách trạng thái tiến triển từ bước này sang bước tiếp theo. Khi kết hợp định nghĩa chính xác, điều kiện ban đầu, quy nạp và phân tích chi phí, ta có thể dùng dãy để mô hình hóa dữ liệu, chứng minh tính đúng đắn và phân tích thuật toán.
