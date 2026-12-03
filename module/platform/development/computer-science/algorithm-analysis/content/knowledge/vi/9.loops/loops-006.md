# Vòng lặp chia đôi và số bước theo logarit

Một vòng lặp không nhất thiết xử lý từng phần tử của đầu vào. Có những vòng lặp sau mỗi lần chạy lại giảm kích thước công việc còn lại theo một tỷ lệ cố định, chẳng hạn chia đôi một đoạn tìm kiếm hoặc chia đôi một số nguyên. Khi đó số lần lặp tăng theo logarit của kích thước ban đầu.

Đặc điểm quan trọng là **mỗi bước loại bỏ một phần cố định của công việc còn lại**. Nếu sau mỗi bước kích thước giảm còn một nửa, sau \(k\) bước nó chỉ còn khoảng \(n/2^k\). Muốn phần còn lại giảm đến hằng số, ta cần khoảng \(\log_2 n\) bước.

Bài học này trình bày cách nhận diện vòng lặp chia đôi, đếm chính xác số bước trong các biến thể thường gặp, phân tích vòng lặp lồng nhau và phân biệt logarit theo giá trị số với kích thước biểu diễn đầu vào.

## 1. Vì sao chia đôi tạo ra số bước logarit?

Giả sử kích thước công việc ban đầu là \(n\). Sau mỗi vòng lặp, kích thước còn lại giảm một nửa:

\[
n,\quad \frac n2,\quad \frac n{2^2},\quad
\frac n{2^3},\quad\ldots
\]

Sau \(k\) bước, kích thước xấp xỉ:

\[
n_k=\frac{n}{2^k}
\]

Vòng lặp dừng khi phần còn lại không vượt quá một hằng số, chẳng hạn 1:

\[
\frac{n}{2^k}\leq 1
\]

Suy ra:

\[
2^k\geq n
\quad\Longrightarrow\quad
k\geq\log_2 n
\]

Số bước nguyên nhỏ nhất thỏa điều kiện là:

\[
k=\lceil\log_2 n\rceil
\]

Vì vậy, số lần lặp là \(\Theta(\log n)\).

Dấu trần hoặc dấu sàn phụ thuộc điều kiện dừng và cách cập nhật biến. Các biến thể có thể khác nhau một bước, nhưng nếu hệ số chia là hằng số lớn hơn 1 thì bậc tiệm cận vẫn là logarit.

## 2. Đếm chính xác một số vòng lặp chia đôi phổ biến

Hãy xét các vòng lặp với số nguyên dương \(n\). Khi dùng phép chia nguyên, phần lẻ bị loại bỏ sau mỗi bước; cần phân biệt điều này với phép chia số thực.

### Chia nguyên và dừng khi còn lớn hơn 1

~~~python
x = n
steps = 0

while x > 1:
    x //= 2
    steps += 1
~~~

Sau \(k\) bước:

\[
x_k=\left\lfloor\frac{n}{2^k}\right\rfloor
\]

Vòng lặp dừng khi \(x_k\leq1\). Với \(n\) nguyên dương, số bước chính xác là:

\[
\boxed{\text{steps}=\lfloor\log_2 n\rfloor}
\]

Ví dụ:

| \(n\) | Dãy giá trị sau mỗi lần chia nguyên | Số bước |
|---:|---|---:|
| 1 | 1 | 0 |
| 2 | 2 → 1 | 1 |
| 3 | 3 → 1 | 1 |
| 4 | 4 → 2 → 1 | 2 |
| 5 | 5 → 2 → 1 | 2 |
| 8 | 8 → 4 → 2 → 1 | 3 |
| 10 | 10 → 5 → 2 → 1 | 3 |

Nếu \(n=2^m\), vòng lặp chạy đúng \(m\) lần. Nếu \(n\) nằm giữa hai lũy thừa liên tiếp của 2, số bước bằng số mũ của lũy thừa nhỏ hơn.

### Chia nguyên và dừng khi còn lớn hơn 0

~~~python
x = n
steps = 0

while x > 0:
    x //= 2
    steps += 1
~~~

Lần này vòng lặp còn thực hiện bước đưa 1 về 0. Số bước chính xác là:

\[
\boxed{\text{steps}=\lfloor\log_2 n\rfloor+1}
\]

Ví dụ, với \(n=8\), dãy là \(8\to4\to2\to1\to0\), có 4 bước. Sự khác nhau giữa điều kiện \(x>1\) và \(x>0\) chỉ thêm một bước ở cuối, không thay đổi bậc \(\Theta(\log n)\).

### Chia làm tròn lên và dừng khi còn lớn hơn 1

Một biến thể cập nhật bằng phép chia làm tròn lên:

~~~python
x = n
steps = 0

while x > 1:
    x = (x + 1) // 2
    steps += 1
~~~

Sau \(k\) bước, \(x_k=\lceil n/2^k\rceil\). Vòng lặp dừng khi \(n/2^k\leq1\), nên:

\[
\boxed{\text{steps}=\lceil\log_2 n\rceil}
\]

Với \(n=5\), dãy là \(5\to3\to2\to1\), có 3 bước. Trong khi đó, phép chia nguyên làm tròn xuống cho \(5\to2\to1\), chỉ có 2 bước.

### Chia số thực và dừng khi còn lớn hơn 1

~~~python
x = n
steps = 0

while x > 1:
    x /= 2
    steps += 1
~~~

Với số thực dương và phép chia chính xác, số bước là số nguyên nhỏ nhất \(k\) sao cho \(n/2^k\leq1\), tức:

\[
\boxed{\text{steps}=\lceil\log_2 n\rceil}
\]

Trong chương trình thực tế, số thực có độ chính xác hữu hạn và có thể phát sinh sai số. Khi phân tích thuật toán trên số nguyên, nên mô tả rõ phép chia nguyên hay phép chia thực.

## 3. Chia cho một hệ số cố định bất kỳ

Xét vòng lặp chia nguyên cho \(b\), trong đó \(b>1\) là một số nguyên cố định:

~~~python
x = n
while x > 1:
    x //= b
~~~

Sau \(k\) bước, giá trị còn lại có bậc xấp xỉ \(n/b^k\). Điều kiện dừng tương đương kích thước còn lại đã xuống dưới một hằng số. Vì vậy:

\[
b^k=\Theta(n)
\]

và:

\[
k=\Theta(\log_b n)
\]

Theo công thức đổi cơ số:

\[
\log_b n=\frac{\log_2 n}{\log_2 b}
\]

Vì \(b\) cố định, \(1/\log_2 b\) là hằng số. Do đó:

\[
\boxed{\Theta(\log_b n)=\Theta(\log n)}
\]

Ví dụ, chia cho 3 làm giảm nhanh hơn chia cho 2, nhưng cả hai đều có số bước tăng theo logarit.

| Hệ số chia \(b\) | Giá trị sau \(k\) bước | Số bước tiệm cận |
|---:|---|---|
| 2 | \(n/2^k\) | \(\Theta(\log_2 n)\) |
| 3 | \(n/3^k\) | \(\Theta(\log_3 n)\) |
| 10 | \(n/10^k\) | \(\Theta(\log_{10} n)\) |

Điều kiện \(b\) là hằng số rất quan trọng. Nếu hệ số chia phụ thuộc vào \(n\), không thể tự động dùng kết luận trên. Chẳng hạn, chia cho \(n\) trong một bước có thể làm số bước chỉ còn hằng số.

## 4. Vòng lặp tăng gấp đôi cũng có số bước logarit

Vòng lặp có thể tăng biến theo cấp số nhân thay vì giảm kích thước:

~~~python
i = 1
steps = 0

while i < n:
    i *= 2
    steps += 1
~~~

Sau \(k\) bước:

\[
i_k=2^k
\]

Vòng lặp dừng khi \(2^k\geq n\). Vì vậy, với \(n>1\):

\[
\boxed{\text{steps}=\lceil\log_2 n\rceil}
\]

Nếu điều kiện là \(i\leq n\), vòng lặp chỉ dừng khi \(2^k>n\), nên số bước là:

\[
\boxed{\text{steps}=\lfloor\log_2 n\rfloor+1}
\]

Ví dụ:

| Điều kiện | \(n=8\) | Số bước |
|---|---|---:|
| \(i<n\) | 1 → 2 → 4 → 8 | 3 |
| \(i\leq n\) | 1 → 2 → 4 → 8 → 16 | 4 |

Các vòng lặp tăng gấp đôi thường xuất hiện khi tìm ngưỡng, mở rộng phạm vi tìm kiếm hoặc duyệt các mức kích thước theo lũy thừa của 2.

## 5. Ví dụ thực tế: tìm kiếm nhị phân

Tìm kiếm nhị phân trên một mảng đã sắp xếp giữ một đoạn có thể chứa phần tử cần tìm. Mỗi lần so sánh với phần tử giữa, thuật toán loại bỏ khoảng một nửa đoạn còn lại.

~~~python
def binary_search(values, target):
    left = 0
    right = len(values) - 1

    while left <= right:
        mid = left + (right - left) // 2

        if values[mid] == target:
            return mid
        if values[mid] < target:
            left = mid + 1
        else:
            right = mid - 1

    return -1
~~~

Gọi \(n\) là số phần tử ban đầu. Sau mỗi vòng, độ dài đoạn tìm kiếm còn lại không vượt quá một nửa độ dài trước đó, bỏ qua sai khác làm tròn. Sau \(k\) vòng, đoạn còn lại có kích thước không vượt quá:

\[
\left\lfloor\frac{n}{2^k}\right\rfloor
\]

Để đoạn rỗng, cần không quá \(\lfloor\log_2 n\rfloor+1\) vòng với \(n\geq1\). Vì mỗi vòng thực hiện số thao tác hằng số:

\[
T(n)=O(\log n)
\]

Trong trường hợp xấu nhất, số vòng cũng có bậc \(\log n\), nên:

\[
\boxed{T(n)=\Theta(\log n)}
\]

Bộ nhớ phụ của phiên bản lặp là \(O(1)\), vì chỉ cần các biến chỉ số. Phiên bản đệ quy có thể dùng thêm \(O(\log n)\) frame ngăn xếp do độ sâu lời gọi.

Cần phân biệt chi phí tìm kiếm với chi phí sắp xếp mảng. Nếu mảng chưa được sắp xếp và phải sắp xếp trước, tổng thời gian sẽ bao gồm cả bước tiền xử lý đó.

## 6. Vòng lặp lồng nhau: không phải cứ có vòng logarit là tổng bằng logarit

Khi vòng lặp logarit nằm bên trong hoặc bên ngoài một vòng lặp khác, cần cộng số lần thực hiện thân vòng lặp. Không nên chỉ đếm số vòng lặp rồi nhân máy móc.

### Vòng ngoài logarit, vòng trong tuyến tính

~~~python
i = n
while i > 0:
    for j in range(n):
        process(i, j)
    i //= 2
~~~

Vòng ngoài chạy \(\Theta(\log n)\) lần. Mỗi lần, vòng trong chạy \(n\) lần. Vì vậy:

\[
T(n)=n\cdot\Theta(\log n)
=\boxed{\Theta(n\log n)}
\]

### Cả hai vòng đều có số bước logarit

~~~python
i = n
while i > 1:
    j = 1
    while j < i:
        process(i, j)
        j *= 2
    i //= 2
~~~

Vòng ngoài có khoảng \(\log_2 n\) lần lặp. Khi \(n=2^m\), kích thước \(i\) lần lượt là:

\[
2^m,2^{m-1},\ldots,2
\]

Với mỗi giá trị \(i=2^r\), vòng trong chạy \(r\) lần. Tổng số thao tác là:

\[
m+(m-1)+\cdots+1
=\frac{m(m+1)}2
\]

Do \(m=\log_2 n\):

\[
\boxed{T(n)=\Theta((\log n)^2)}
\]

### Vòng ngoài tăng gấp đôi, vòng trong chạy theo i

~~~python
i = 1
while i < n:
    for j in range(i):
        process(i, j)
    i *= 2
~~~

Các giá trị \(i\) là \(1,2,4,\ldots,2^{m-1}\), với \(2^m\geq n\). Tổng số lần thực hiện thân vòng trong là:

\[
1+2+4+\cdots+2^{m-1}
=2^m-1
\]

Vì \(2^m\) có cùng bậc với \(n\):

\[
\boxed{T(n)=\Theta(n)}
\]

Dù vòng ngoài chỉ chạy \(\Theta(\log n)\) lần, tổng công việc của vòng trong là tuyến tính. Đây là ví dụ cho thấy phải tính tổng số thao tác thực tế.

### Vòng ngoài chia đôi, vòng trong chạy i lần

~~~python
i = n
while i > 0:
    for j in range(i):
        process(i, j)
    i //= 2
~~~

Tổng số thao tác là:

\[
n+\left\lfloor\frac n2\right\rfloor
+\left\lfloor\frac n4\right\rfloor+\cdots
\]

Bỏ qua phần làm tròn, tổng bị chặn bởi:

\[
n+\frac n2+\frac n4+\cdots < 2n
\]

Vì vòng đầu đã thực hiện \(n\) thao tác, tổng là:

\[
\boxed{T(n)=\Theta(n)}
\]

## 7. Công việc trong mỗi bước có thể làm thay đổi tổng thời gian

Số lần lặp chỉ là một phần của phân tích. Nếu công việc ở mỗi vòng thay đổi theo kích thước còn lại, cần cộng chi phí của từng vòng.

Giả sử biến \(x\) lần lượt nhận các giá trị gần:

\[
n,\frac n2,\frac n4,\ldots,1
\]

**Mỗi vòng làm việc hằng số.** Có \(\Theta(\log n)\) vòng, nên tổng là \(\Theta(\log n)\).

**Mỗi vòng làm việc tỷ lệ với \(x\).** Tổng là:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n)
\]

**Mỗi vòng làm việc tỷ lệ với \(x^p\), với \(p>0\) cố định.** Tổng là:

\[
n^p+\frac{n^p}{2^p}+\frac{n^p}{4^p}+\cdots
=\Theta(n^p)
\]

**Mỗi vòng làm việc tỷ lệ với \(\log x\).** Các chi phí lần lượt có bậc \(\log n,\log n-1,\log n-2,\ldots\). Tổng là:

\[
\log n+(\log n-1)+\cdots+1
=\Theta((\log n)^2)
\]

Bảng dưới đây tóm tắt một số trường hợp:

| Chi phí mỗi vòng | Tổng thời gian |
|---|---|
| \(O(1)\) | \(\Theta(\log n)\) |
| \(\Theta(x)\) | \(\Theta(n)\) |
| \(\Theta(x^p)\), \(p>0\) cố định | \(\Theta(n^p)\) |
| \(\Theta(\log x)\) | \(\Theta((\log n)^2)\) |

Do đó, một vòng lặp có \(\Theta(\log n)\) lần lặp không nhất thiết có tổng thời gian \(\Theta(\log n)\). Kết luận đó chỉ đúng khi công việc mỗi vòng bị chặn bởi hằng số và tổng chi phí cũng đạt cận tương ứng.

## 8. Dùng bất biến vòng lặp để mô tả giá trị sau k bước

Một cách chứng minh số bước là theo dõi giá trị của biến sau \(k\) lần lặp.

Với vòng lặp chia nguyên cho 2:

~~~python
x = n
while x > 1:
    x //= 2
~~~

Bất biến là:

\[
x_k=\left\lfloor\frac{n}{2^k}\right\rfloor
\]

Trong đó \(x_k\) là giá trị sau \(k\) lần cập nhật. Bất biến đúng khi \(k=0\), vì \(x_0=n\). Nếu đúng tại \(k\), lần cập nhật tiếp theo cho:

\[
\begin{aligned}
x_{k+1}
&=\left\lfloor\frac{x_k}{2}\right\rfloor\\
&=\left\lfloor
\frac{\lfloor n/2^k\rfloor}{2}
\right\rfloor\\
&=\left\lfloor\frac{n}{2^{k+1}}\right\rfloor
\end{aligned}
\]

Vì vậy, bất biến được duy trì.

Vòng lặp dừng ở bước nhỏ nhất \(k\) thỏa:

\[
\left\lfloor\frac{n}{2^k}\right\rfloor\leq1
\]

Với \(k>0\), tính tối thiểu còn cho biết bước ngay trước đó chưa dừng, tức \(\lfloor n/2^{k-1}\rfloor>1\). Kết hợp hai điều kiện này (và xét riêng \(n=1,k=0\)), ta được:

\[
2^k\leq n<2^{k+1}
\]

Suy ra \(k=\lfloor\log_2 n\rfloor\).

Bất biến vừa mô tả trạng thái của vòng lặp, vừa giúp chứng minh chính xác số lần cập nhật. Cách làm này hữu ích khi điều kiện dừng phức tạp hơn một phép so sánh đơn giản.

## 9. Cơ số logarit và ký hiệu tiệm cận

Trong phân tích độ phức tạp, các cơ số logarit cố định lớn hơn 1 tương đương nhau về bậc tiệm cận:

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Vì \(a,b\) là hằng số, hệ số \(1/\log_b a\) cũng là hằng số. Do đó:

\[
\log_2 n=\Theta(\log_3 n)=\Theta(\log_{10}n)
\]

Ta thường viết gọn \(O(\log n)\) hoặc \(\Theta(\log n)\) mà không ghi cơ số.

Tuy nhiên, khi cần đếm chính xác số vòng lặp hoặc so sánh số bước thực tế, cơ số vẫn có ý nghĩa. Chia cho 4 thường cần ít vòng hơn chia cho 2, dù hai thuật toán cùng thuộc \(\Theta(\log n)\).

Không được bỏ qua việc hệ số thay đổi theo đầu vào. Chẳng hạn, nếu mỗi vòng chia cho một giá trị tăng theo \(n\), số bước có thể không còn là \(\Theta(\log n)\).

## 10. Liên hệ giữa logarit và kích thước biểu diễn đầu vào

Trong phân tích thuật toán, cần phân biệt **giá trị số học của đầu vào** với **số bit dùng để biểu diễn đầu vào**.

Một số nguyên dương \(N\) có độ dài biểu diễn nhị phân:

\[
B=\lfloor\log_2 N\rfloor+1
\]

bit. Vì vậy:

\[
B=\Theta(\log N)
\]

Nếu một vòng lặp chia đôi số nguyên \(N\) chạy \(\Theta(\log N)\) lần, thì số lần lặp cũng là \(\Theta(B)\), tức tuyến tính theo số bit của số nguyên đầu vào.

Ví dụ, thuật toán lặp chia đôi một số nguyên rất lớn có thể có thời gian tỷ lệ với số chữ số nhị phân của nó. Trong khi đó, nếu \(n\) là số phần tử của một mảng, \(O(\log n)\) được hiểu theo độ dài mảng.

Cần nêu rõ mô hình phép toán. Phân tích RAM thông thường giả sử phép chia một số nguyên máy có chi phí \(O(1)\). Nếu số nguyên có độ dài tùy ý và phép chia phải xử lý nhiều bit, chi phí mỗi lần chia có thể phụ thuộc độ dài bit. Khi đó, số lần lặp là \(O(\log N)\), nhưng tổng chi phí bit có thể lớn hơn.

## 11. Các lỗi thường gặp khi đếm vòng lặp chia đôi

**Kết luận số bước là \(\log_2 n\) mà không xét điều kiện dừng.** Điều kiện \(x>1\), \(x>0\), \(i<n\) và \(i\leq n\) có thể khác nhau một bước.

**Nhầm chia nguyên với chia thực.** Với \(n=5\), chia nguyên cho 2 tạo dãy \(5\to2\to1\), còn chia thực tạo \(5\to2.5\to1.25\to0.625\) trước khi dừng.

**Bỏ qua phép làm tròn.** Sàn và trần có thể thay đổi số bước chính xác, dù thường không đổi bậc tiệm cận.

**Cho rằng vòng lặp logarit luôn có thời gian logarit.** Nếu mỗi vòng xử lý \(x\) phần tử hoặc thực hiện công việc tăng theo \(x\), cần tính tổng chi phí.

**Nhân số vòng lặp lồng nhau một cách máy móc.** Nếu vòng trong phụ thuộc biến của vòng ngoài, phải lập tổng như \(1+2+4+\cdots\) hoặc \(\log n+(\log n-1)+\cdots\).

**Bỏ qua giá trị đầu và trường hợp biên.** Với \(n=1\), vòng lặp có thể chạy 0 lần. Với \(n=0\), cần xác định có được phép làm đầu vào hay không.

**Không kiểm tra tràn số ở vòng lặp nhân đôi.** Trong kiểu số nguyên có độ rộng cố định, phép nhân \(i\leftarrow2i\) có thể vượt miền biểu diễn trước khi điều kiện dừng được kiểm tra. Cần dùng kiểu đủ rộng hoặc kiểm tra trước khi nhân.

**Đồng nhất số lần lặp với chi phí bit.** Với số nguyên lớn tùy ý, phép chia có thể không phải thao tác hằng số.

## 12. Quy trình phân tích vòng lặp chia đôi

Khi gặp một vòng lặp có biến tăng hoặc giảm theo cấp số nhân, hãy làm theo các bước:

1. Xác định kích thước đầu vào \(n\) và miền giá trị hợp lệ.
2. Ghi rõ giá trị của biến sau mỗi lần cập nhật.
3. Biểu diễn giá trị sau \(k\) bước, thường là \(n/b^k\), \(b^k\) hoặc phiên bản có sàn/trần.
4. Viết điều kiện dừng dưới dạng bất đẳng thức.
5. Giải bất đẳng thức để tìm số bước \(k\).
6. Xét làm tròn, trường hợp \(n=0\), \(n=1\), và các lũy thừa chính xác.
7. Tính chi phí công việc trong mỗi vòng.
8. Nếu có vòng lặp lồng nhau, lập tổng theo từng giá trị của biến ngoài.
9. Nêu rõ cơ số có cố định hay phụ thuộc đầu vào.
10. Phân biệt độ phức tạp theo giá trị \(n\) và theo số bit biểu diễn \(n\) nếu đầu vào là số nguyên lớn.

Một mẫu phân tích ngắn có thể trình bày:

\[
\begin{aligned}
x_k&=\left\lfloor\frac{n}{2^k}\right\rfloor\\
\text{dừng khi }x_k&\leq1\\
k&=\lfloor\log_2 n\rfloor\\
T(n)&=\Theta(\log n)
\end{aligned}
\]

Nếu công việc mỗi vòng là \(g(x_k)\), thay vì kết luận ngay \(T(n)=\Theta(\log n)\), hãy tính:

\[
T(n)=\sum_{k=0}^{K-1}g(x_k)
\]

với \(K\) là số lần lặp.

## 13. Tự kiểm tra

**Câu 1.** Vòng lặp chia nguyên \(x=n\), lặp khi \(x>1\) và cập nhật \(x=x//2\) chạy bao nhiêu lần với \(n\geq1\)?

**Gợi ý:** Số bước chính xác là \(\lfloor\log_2 n\rfloor\).

**Câu 2.** Nếu đổi điều kiện thành \(x>0\), số bước thay đổi thế nào?

**Gợi ý:** Có thêm bước đưa 1 về 0, nên số bước là \(\lfloor\log_2 n\rfloor+1\).

**Câu 3.** Vòng lặp bắt đầu từ \(i=1\), nhân đôi mỗi lần và dừng khi \(i\geq n\) có số bước tiệm cận nào?

**Gợi ý:** Cần số nguyên nhỏ nhất \(k\) sao cho \(2^k\geq n\), tức \(\lceil\log_2 n\rceil\) với \(n>1\).

**Câu 4.** Vì sao chia cho 3 và chia cho 2 đều có số bước logarit?

**Gợi ý:** Sau \(k\) bước, kích thước còn lại tỷ lệ với \(n/b^k\), trong đó \(b>1\) là hằng số.

**Câu 5.** Vòng ngoài chia đôi và vòng trong chạy \(n\) lần mỗi lượt có tổng thời gian bao nhiêu?

**Gợi ý:** Có \(\Theta(\log n)\) lượt ngoài, mỗi lượt có \(n\) thao tác, nên \(\Theta(n\log n)\).

**Câu 6.** Vòng ngoài tăng gấp đôi \(i=1,2,4,\ldots\), vòng trong chạy \(i\) lần. Vì sao tổng thời gian là \(\Theta(n)\)?

**Gợi ý:** Tổng là \(1+2+4+\cdots+2^{m-1}=\Theta(n)\), một cấp số nhân.

**Câu 7.** Một số nguyên \(N\) có \(B\) bit. Vòng lặp chia đôi \(N\) có số bước theo \(B\) như thế nào?

**Gợi ý:** \(B=\lfloor\log_2 N\rfloor+1\), nên số bước là \(\Theta(B)\).

**Câu 8.** Khi nào không thể kết luận một vòng lặp chia cho một hệ số có số bước \(\Theta(\log n)\)?

**Gợi ý:** Khi hệ số chia không cố định lớn hơn 1, hoặc khi cách cập nhật/điều kiện dừng làm thay đổi tốc độ giảm theo đầu vào.

