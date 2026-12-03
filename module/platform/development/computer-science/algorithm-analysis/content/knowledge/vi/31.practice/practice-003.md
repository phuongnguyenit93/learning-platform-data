# Đếm vòng lặp phụ thuộc và kiểm tra bằng ví dụ nhỏ

Khi phân tích vòng lặp lồng nhau, không phải lúc nào số lần lặp cũng bằng tích số vòng của từng vòng. Nếu giới hạn của vòng trong phụ thuộc vào biến vòng ngoài, cần đếm số lần lặp của vòng trong cho từng giá trị vòng ngoài rồi cộng lại.

Cách làm cốt lõi là chuyển cấu trúc vòng lặp thành một tổng:

\[
C(n)=\sum_{i=1}^{n}c_i
\]

Trong đó \(c_i\) là số lần vòng trong thực hiện khi vòng ngoài đang ở lượt \(i\). Sau khi lập tổng, ta rút gọn bằng công thức tổng, bất đẳng thức hoặc cấp số nhân để tìm bậc tiệm cận.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Thực hành tổng hợp**. Nội dung hướng dẫn cách đếm vòng lặp phụ thuộc, xử lý điều kiện dừng, kiểm tra công thức bằng ví dụ nhỏ và tránh các lỗi thường gặp khi phân tích độ phức tạp.

## 1. Vì sao không thể luôn nhân số vòng lặp?

Với hai vòng lặp độc lập:

~~~text
for i = 1 .. n:
    for j = 1 .. m:
        work()
~~~

Vòng ngoài chạy \(n\) lần, mỗi lượt vòng trong chạy \(m\) lần. Tổng số lần gọi work là:

\[
C(n,m)=nm
\]

Nhưng nếu giới hạn của vòng trong thay đổi theo \(i\):

~~~text
for i = 1 .. n:
    for j = 1 .. i:
        work()
~~~

thì lượt đầu chạy 1 lần, lượt thứ hai chạy 2 lần, lượt thứ ba chạy 3 lần, v.v. Tổng không phải \(n\cdot n\), mà là:

\[
C(n)=1+2+\cdots+n
\]

Vì vậy, trước khi nhân hai số vòng lặp, phải kiểm tra xem giới hạn và số lần lặp của vòng trong có cố định qua mọi lượt ngoài hay không.

## 2. Quy trình đếm vòng lặp phụ thuộc

Có thể dùng quy trình sau:

1. **Xác định biến điều khiển:** biến nào thay đổi ở vòng ngoài, biến nào ở vòng trong?
2. **Xác định điểm khởi tạo:** biến vòng trong có được đặt lại ở mỗi lượt ngoài không?
3. **Viết giới hạn theo biến ngoài:** ví dụ \(j\leq i\), \(j\leq i^2\) hoặc \(j\leq n-i\).
4. **Đếm số lần lặp cho một lượt cố định:** xem \(i\) là hằng số và tính \(c_i\).
5. **Cộng mọi lượt:** lập \(C(n)=\sum_i c_i\).
6. **Rút gọn tổng:** dùng công thức tổng, chặn trên/dưới hoặc cấp số nhân.
7. **Kiểm tra trường hợp biên:** \(n=0\), \(n=1\), vòng lặp rỗng và điều kiện có dấu bằng.
8. **Đối chiếu bằng ví dụ nhỏ:** lập bảng số lần lặp để phát hiện nhầm chỉ số hoặc bỏ sót lượt.

Nếu thân vòng lặp thực hiện \(d_i\) đơn vị công việc ở lượt \(i\), chi phí chính xác có thể là:

\[
T(n)=\sum_{i=1}^{n}c_i d_i
\]

Trong phân tích bậc tiệm cận, nếu thân vòng lặp có chi phí hằng số thì chỉ cần đếm số lần thực hiện thân.

## 3. Ví dụ 1: vòng trong chạy từ 1 đến i

Xét:

~~~python
count = 0
for i in range(1, n + 1):
    for j in range(1, i + 1):
        count += 1
~~~

Khi \(i\) cố định, \(j\) nhận các giá trị \(1,2,\ldots,i\), nên có đúng \(i\) lần thực hiện thân vòng lặp.

Tổng số lần:

\[
\begin{aligned}
C(n)
&=\sum_{i=1}^{n}i\\
&=1+2+\cdots+n\\
&=\frac{n(n+1)}2
\end{aligned}
\]

Do đó:

\[
C(n)=\Theta(n^2)
\]

### Kiểm tra bằng ví dụ nhỏ

Với \(n=4\):

| Lượt ngoài \(i\) | Các giá trị \(j\) | Số lần |
|---:|---|---:|
| 1 | 1 | 1 |
| 2 | 1, 2 | 2 |
| 3 | 1, 2, 3 | 3 |
| 4 | 1, 2, 3, 4 | 4 |
| Tổng | | 10 |

Công thức cho:

\[
C(4)=\frac{4\cdot5}{2}=10
\]

Hai cách đếm khớp nhau. Ví dụ nhỏ giúp kiểm tra công thức và phát hiện lỗi cộng thiếu lượt đầu hoặc lượt cuối.

## 4. Ví dụ 2: vòng trong chạy đến i bình phương

Xét:

~~~text
for i = 1 .. n:
    for j = 1 .. i * i:
        work()
~~~

Ở lượt \(i\), vòng trong chạy đúng \(i^2\) lần. Tổng số lần thực hiện:

\[
C(n)=\sum_{i=1}^{n}i^2
\]

Dùng công thức tổng bình phương:

\[
C(n)=\frac{n(n+1)(2n+1)}6
\]

Khai triển theo bậc lớn nhất:

\[
C(n)=\frac13n^3+O(n^2)
\]

Do đó:

\[
C(n)=\Theta(n^3)
\]

### Kiểm tra với n = 3

Số lần theo từng lượt là:

- \(i=1\): \(1^2=1\).
- \(i=2\): \(2^2=4\).
- \(i=3\): \(3^2=9\).

Tổng:

\[
1+4+9=14
\]

Công thức:

\[
C(3)=\frac{3\cdot4\cdot7}{6}=14
\]

Kết quả khớp.

## 5. Ví dụ 3: giới hạn vòng trong giảm theo i

Xét:

~~~text
for i = 1 .. n:
    for j = 1 .. n - i + 1:
        work()
~~~

Khi \(i=1\), vòng trong chạy \(n\) lần. Khi \(i=2\), chạy \(n-1\) lần. Lượt cuối chạy một lần.

Tổng:

\[
\begin{aligned}
C(n)
&=n+(n-1)+\cdots+1\\
&=\frac{n(n+1)}2\\
&=\Theta(n^2)
\end{aligned}
\]

Vòng trong giảm dần không làm thay đổi bậc so với ví dụ tam giác tăng dần. Cả hai đều tạo tổng có \(n\) số hạng, với giá trị trung bình tỷ lệ với \(n\).

Cần chú ý điều kiện \(j\leq n-i+1\). Nếu viết nhầm \(j<n-i+1\), số lần mỗi lượt sẽ giảm một; công thức chính xác thay đổi, nhưng bậc \(\Theta(n^2)\) vẫn giữ nguyên.

## 6. Ví dụ 4: vòng ngoài nhân đôi, vòng trong chạy i lần

Xét:

~~~text
i = 1
while i <= n:
    for j = 1 .. i:
        work()
    i = i * 2
~~~

Vòng ngoài nhận các giá trị:

\[
1,2,4,8,\ldots,2^k
\]

với \(2^k\leq n<2^{k+1}\). Vì vậy số lượt ngoài là \(k+1=\Theta(\log n)\).

Nhưng vòng trong không chạy \(n\) lần ở mỗi lượt. Tổng số lần thực hiện là:

\[
C(n)=1+2+4+\cdots+2^k
\]

Đây là cấp số nhân:

\[
C(n)=2^{k+1}-1
\]

Từ \(2^k\leq n<2^{k+1}\), suy ra:

\[
C(n)<2n
\]

và vì \(2^k>n/2\) khi \(k=\lfloor\log_2 n\rfloor\), tổng cũng có cận dưới tỷ lệ với \(n\). Do đó:

\[
C(n)=\Theta(n)
\]

Điểm quan trọng: vòng ngoài chạy \(\Theta(\log n)\) lượt, nhưng tổng chi phí của các vòng trong là \(\Theta(n)\), không phải \(\Theta(n\log n)\).

## 7. Ví dụ 5: vòng trong có số lượt là logarit của n/i

Xét:

~~~text
for i = 1 .. n:
    j = i
    while j <= n:
        work()
        j = j * 2
~~~

Với một \(i\) cố định, các giá trị của \(j\) là:

\[
i,2i,4i,8i,\ldots
\]

Số lần lặp là:

\[
c_i=\left\lfloor\log_2\frac ni\right\rfloor+1
\]

Tổng số lần thực hiện:

\[
C(n)=
\sum_{i=1}^{n}
\left(
\left\lfloor\log_2\frac ni\right\rfloor+1
\right)
\]

Ta có cận trên:

\[
C(n)
\leq
n+\sum_{i=1}^{n}\log_2\frac ni
\]

Dùng \(\sum_{i=1}^{n}\log(n/i)=\Theta(n)\), suy ra:

\[
C(n)=O(n)
\]

Mặt khác, mỗi \(i\) đều có ít nhất một lần lặp vì \(j=i\leq n\). Do đó \(C(n)\geq n\), nên:

\[
C(n)=\Theta(n)
\]

Ví dụ này cho thấy không thể kết luận \(\Theta(n\log n)\) chỉ vì mỗi lượt có một vòng while nhân đôi. Số lần lặp của while phụ thuộc vào điểm bắt đầu \(i\), và tổng của các logarit chỉ tuyến tính.

## 8. Vòng lặp phụ thuộc dữ liệu trong mảng

Không phải giới hạn vòng trong nào cũng chỉ phụ thuộc vào chỉ số \(i\). Nó có thể phụ thuộc vào giá trị dữ liệu.

Xét:

~~~text
total = 0
for i = 1 .. n:
    j = 0
    while j < A[i]:
        total = total + 1
        j = j + 1
~~~

Với mỗi \(i\), vòng while chạy \(A[i]\) lần nếu \(A[i]\geq0\). Tổng số lần:

\[
C(A)=\sum_{i=1}^{n}A[i]
\]

Nếu mọi phần tử thỏa \(0\leq A[i]\leq m\), ta có:

\[
C(A)\leq nm
\]

Do đó worst-case theo \(n,m\) là \(O(nm)\). Nhưng trên một mảng cụ thể, chi phí chính xác phụ thuộc tổng các phần tử chứ không chỉ phụ thuộc \(n\).

Nếu biết thêm:

\[
\sum_{i=1}^{n}A[i]=S
\]

thì có thể mô tả thời gian là \(\Theta(n+S)\) khi mỗi vòng ngoài có chi phí hằng số và vòng trong thực hiện \(S\) lần.

Khi phân tích dữ liệu phụ thuộc, phải xác định đang tìm worst-case theo một giới hạn giá trị, average-case theo phân phối hay chi phí cho một instance cụ thể.

## 9. Phân biệt số lượt vòng lặp và chi phí thân vòng lặp

Đếm số lần lặp là bước đầu, nhưng không phải lúc nào mỗi lượt cũng có chi phí hằng số.

Ví dụ:

~~~text
for i = 1 .. n:
    copy_prefix(A, i)
~~~

Nếu copy_prefix sao chép \(i\) phần tử, chi phí lượt \(i\) là \(O(i)\), không phải \(O(1)\).

Tổng chi phí:

\[
T(n)=\sum_{i=1}^{n}O(i)=O(n^2)
\]

Một cách viết tổng quát hơn:

\[
T(n)=\sum_{i=1}^{n}c_i d_i
\]

Trong đó:

- \(c_i\): số lần thân vòng lặp chạy ở lượt ngoài \(i\).
- \(d_i\): chi phí của một lần chạy thân tại lượt đó.

Nếu \(d_i\) thay đổi theo \(i\), phải tính cả hai thành phần.

## 10. Xử lý vòng while và điều kiện dừng

Với vòng while, hãy mô tả giá trị của biến điều khiển sau mỗi lượt.

Ví dụ:

~~~text
j = 1
while j < n:
    work()
    j = j * 3
~~~

Sau \(t\) lượt:

\[
j=3^t
\]

Vòng lặp dừng khi:

\[
3^t\geq n
\]

Số lượt nhỏ nhất thỏa điều kiện là:

\[
t=\lceil\log_3 n\rceil
\]

Vì vậy thời gian là \(\Theta(\log n)\).

Nếu cập nhật bằng \(j=j+1\), số lượt có thể là \(\Theta(n)\). Nếu cập nhật bằng \(j=j^2\), số lượt tăng rất nhanh và thường có dạng \(\Theta(\log\log n)\) với \(j\) ban đầu đủ lớn. Cách an toàn là viết quan hệ truy hồi của biến điều khiển rồi giải điều kiện dừng.

### Cẩn thận với thứ tự cập nhật

Hai đoạn sau có thể khác nhau:

~~~text
while j <= n:
    j = j * 2
    work()
~~~

và:

~~~text
while j <= n:
    work()
    j = j * 2
~~~

Nếu thân vòng lặp hoặc phép cập nhật làm thay đổi biến được kiểm tra, cần xác định rõ giá trị được kiểm tra trước hay sau thao tác. Với ví dụ nhân đôi bắt đầu từ \(j=1\), cả hai có cùng số lần kiểm tra thành công trong một số trường hợp, nhưng không nên mặc định mọi đoạn mã có cùng thứ tự là tương đương.

## 11. Kiểm tra công thức bằng ví dụ nhỏ

Sau khi lập tổng, hãy kiểm tra một vài giá trị nhỏ của \(n\).

Ví dụ với vòng lặp tam giác:

\[
C(n)=\frac{n(n+1)}2
\]

Bảng kiểm tra:

| \(n\) | Số lượt theo từng vòng ngoài | Tổng đếm | Công thức |
|---:|---|---:|---:|
| 0 | Không có lượt | 0 | 0 |
| 1 | 1 | 1 | 1 |
| 2 | 1, 2 | 3 | 3 |
| 3 | 1, 2, 3 | 6 | 6 |
| 4 | 1, 2, 3, 4 | 10 | 10 |

Nếu công thức không khớp với bảng nhỏ, cần kiểm tra:

- Vòng lặp bắt đầu từ 0 hay 1?
- Điều kiện là \(j<n\) hay \(j\leq n\)?
- Có lượt cuối cùng bị bỏ qua không?
- Biến vòng trong có được khởi tạo lại mỗi lượt không?
- Có lệnh break hoặc continue làm thay đổi số lần chạy không?

Ví dụ nhỏ là công cụ phát hiện lỗi đếm, nhưng không thay thế chứng minh tổng quát.

## 12. Kiểm tra bằng bộ đếm trong chương trình

Khi có thể chạy chương trình, hãy thêm một bộ đếm để đo số lần thân vòng lặp thực hiện.

~~~python
count = 0

for i in range(1, n + 1):
    for j in range(1, i + 1):
        count += 1
~~~

Với \(n=4\), chương trình ghi nhận \(count=10\). So sánh kết quả này với công thức:

\[
\frac{n(n+1)}2
\]

Có thể thử \(n=1,2,3,4,8\) để kiểm tra việc triển khai có khớp công thức hay không.

Bộ đếm nên đặt đúng vị trí cần đo. Nếu đặt ngoài vòng trong, nó đếm số lượt vòng ngoài; nếu đặt trong thân vòng trong, nó đếm số lần thực hiện thân vòng trong. Nếu thân có nhiều nhánh, có thể dùng các bộ đếm riêng để phân biệt số lần mỗi nhánh chạy.

## 13. Những lỗi thường gặp khi đếm vòng lặp phụ thuộc

- **Nhân số lượt ngoài với giới hạn lớn nhất của vòng trong:** bỏ qua việc vòng trong thay đổi theo từng lượt.
- **Không khởi tạo lại biến vòng trong:** có thể đếm sai khi biến được giữ giữa các lượt.
- **Nhầm số lần lặp với giá trị cuối của biến:** giá trị cuối không nhất thiết bằng số lần chạy.
- **Bỏ qua điều kiện biên:** dùng \(<\) thay cho \(\leq\) có thể làm sai công thức chính xác.
- **Cho rằng vòng ngoài log n và vòng trong n luôn tạo \(n\log n\):** nếu giới hạn vòng trong là giá trị hình học thay đổi, tổng có thể chỉ là \(\Theta(n)\).
- **Không tính chi phí thân vòng lặp:** thân có thể thực hiện công việc tỷ lệ với \(i\).
- **Không phân biệt worst-case và average-case:** vòng lặp phụ thuộc dữ liệu có thể có số lượt khác nhau theo instance.
- **Bỏ qua break hoặc continue:** các lệnh này có thể thay đổi số lần thực hiện thân.
- **Dùng ví dụ nhỏ thay cho chứng minh:** kiểm tra vài giá trị không bảo đảm công thức đúng với mọi \(n\).
- **Rút gọn tổng sai:** cần kiểm tra công thức tổng hoặc dùng cận trên/dưới có căn cứ.

## 14. Tự kiểm tra

**Câu 1.** Với hai vòng lặp độc lập, vòng ngoài chạy \(n\) lần và vòng trong chạy \(m\) lần mỗi lượt, tổng số lần thực hiện thân là bao nhiêu?

Đáp án: \(nm\).

**Câu 2.** Với vòng trong chạy từ 1 đến \(i\), tổng số lần là bao nhiêu?

Đáp án:

\[
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2)
\]

**Câu 3.** Với vòng trong chạy từ 1 đến \(i^2\), tổng số lần có bậc nào?

Đáp án:

\[
\sum_{i=1}^{n}i^2=\Theta(n^3)
\]

**Câu 4.** Nếu vòng ngoài nhận các giá trị \(1,2,4,\ldots,2^k\) và vòng trong chạy \(i\) lần, tổng số lần thực hiện là bao nhiêu?

Đáp án:

\[
1+2+4+\cdots+2^k=2^{k+1}-1=\Theta(n)
\]

với \(2^k\leq n<2^{k+1}\).

**Câu 5.** Vì sao phải tính \(c_i\) cho từng lượt ngoài trước khi cộng tổng?

Đáp án: vì số lần vòng trong có thể phụ thuộc vào biến vòng ngoài; mỗi lượt có thể có số lần khác nhau.

**Câu 6.** Nếu thân vòng lặp có chi phí \(O(i)\) và chạy \(i\) lần ở lượt ngoài \(i\), tổng chi phí bậc nào?

Đáp án:

\[
\sum_{i=1}^{n}i\cdot O(i)=O(n^3)
\]

**Câu 7.** Ví dụ nhỏ có thể giúp phát hiện lỗi nào?

Đáp án: sai chỉ số bắt đầu/kết thúc, bỏ lượt cuối, không reset biến và nhầm số lần chạy với giá trị cuối.

**Câu 8.** Bộ đếm cần đặt ở đâu để đếm số lần thân vòng trong thực hiện?

Đáp án: bên trong thân vòng trong, tại vị trí được thực hiện mỗi lần cần đếm.

## 15. Kết nối với phân tích thuật toán

Vòng lặp phụ thuộc đòi hỏi ta đếm theo từng lượt thay vì nhân số vòng lặp một cách máy móc. Việc viết số lần chạy thành tổng giúp xử lý vòng tam giác, giới hạn bình phương, cấp số nhân, vòng while và điều kiện phụ thuộc dữ liệu bằng cùng một phương pháp.

Ví dụ nhỏ và bộ đếm thực nghiệm giúp kiểm tra công thức, nhưng kết luận tiệm cận vẫn cần chứng minh tổng quát. Khi kết hợp việc xác định giới hạn, lập tổng, tính chi phí thân và kiểm tra trường hợp biên, ta có thể phân tích chính xác hơn các chương trình có vòng lặp lồng nhau và điều kiện dừng phức tạp.
