# Truy hồi giảm một đơn vị và giảm theo hệ số

*Chương: Đệ quy và truy hồi*

Khi một thuật toán gọi lại chính nó trên một đầu vào nhỏ hơn, thời gian chạy thường được mô tả bằng một hệ thức truy hồi. Hai kiểu giảm kích thước rất phổ biến là:

- **Giảm một đơn vị:** bài toán kích thước \(n\) gọi một bài toán kích thước \(n-1\).
- **Giảm theo hệ số:** bài toán kích thước \(n\) gọi một bài toán có kích thước xấp xỉ \(n/b\), với \(b>1\) là hằng số.

Hai kiểu này đều chỉ tạo ra một bài toán con ở mỗi mức đệ quy. Tuy nhiên, độ sâu đệ quy và cách cộng chi phí qua các mức khác nhau rõ rệt. Giảm một đơn vị thường tạo ra khoảng \(n\) mức; giảm theo hệ số thường chỉ tạo ra khoảng \(\log_b n\) mức.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Phân tích hai kiểu truy hồi này giúp chuyển cấu trúc lời gọi đệ quy thành cận thời gian và bộ nhớ có thể kiểm chứng.

## 1. Hệ thức truy hồi mô tả điều gì?

Hệ thức truy hồi biểu diễn một đại lượng theo chính đại lượng đó ở kích thước nhỏ hơn. Trong phân tích thuật toán, đại lượng thường là thời gian chạy \(T(n)\), nhưng cũng có thể là số phép toán, số nút đệ quy hoặc bộ nhớ.

Một truy hồi thời gian thường có hai thành phần:

1. Chi phí thực hiện ở lời gọi hiện tại, không tính lời gọi đệ quy.
2. Chi phí của bài toán con được gọi.

Nếu mỗi lời gọi chỉ tạo một bài toán con, hai dạng cơ bản là:

\[
T(n)=T(n-1)+f(n)
\]

và:

\[
T(n)=T(\lceil n/b\rceil)+f(n),\qquad b>1.
\]

Ở đây \(f(n)\) là chi phí tại lời gọi hiện tại. Nó có thể là hằng số, tuyến tính, logarit hoặc một hàm khác tùy thao tác trước và sau lời gọi đệ quy.

Truy hồi phải đi kèm điều kiện cơ sở. Ví dụ:

\[
T(n)=
\begin{cases}
c_0,&n\le1,\\
T(n-1)+f(n),&n>1.
\end{cases}
\]

Nếu không có điều kiện cơ sở hoặc không chứng minh kích thước giảm đến điều kiện đó, ta chưa chứng minh thuật toán kết thúc.

## 2. Xác định kích thước bài toán trước khi lập truy hồi

Tham số \(n\) cần đo một đại lượng giảm qua các lời gọi. Tùy bài toán, nó có thể là:

- Số phần tử còn phải xử lý.
- Độ dài đoạn tìm kiếm.
- Số chữ số hoặc số bit còn lại.
- Số đỉnh hoặc cạnh trong cấu trúc con.
- Giá trị nguyên của một tham số, nếu thuật toán giảm trực tiếp giá trị đó.

Không phải lúc nào giá trị số của đầu vào cũng là thước đo phù hợp. Ví dụ, một số nguyên \(N\) được mã hóa nhị phân cần \(\Theta(\log N)\) bit. Thuật toán giảm giá trị \(N\) đi 1 có thể có \(N\) mức đệ quy, trong khi thuật toán chia đôi giá trị \(N\) có khoảng \(\log N\) mức. Nếu đo theo độ dài biểu diễn \(L=\Theta(\log N)\), hai kết luận phải được diễn đạt lại theo \(L\).

Khi phân tích, hãy ghi rõ \(n\) là số phần tử, giá trị số hay độ dài mã hóa. Điều này tránh nhầm giữa thời gian đa thức theo giá trị và thời gian đa thức theo kích thước đầu vào thực sự.

## 3. Truy hồi giảm một đơn vị

Xét:

\[
T(n)=T(n-1)+f(n),\qquad n>1,
\]

với \(T(1)=\Theta(1)\).

Khai triển vài bước:

\[
\begin{aligned}
T(n)&=T(n-1)+f(n)\\
&=T(n-2)+f(n-1)+f(n)\\
&=T(n-3)+f(n-2)+f(n-1)+f(n)\\
&\ \ \vdots\\
&=T(1)+\sum_{i=2}^{n}f(i).
\end{aligned}
\]

Do đó, giải truy hồi giảm một đơn vị tương đương với tính tổng chi phí của mọi kích thước từ 2 đến \(n\):

\[
\boxed{T(n)=\Theta(1)+\sum_{i=2}^{n}f(i).}
\]

Nếu \(f(i)\) không âm và cận tổng được xác định, ta có thể dùng các công thức tổng quen thuộc để suy ra tốc độ tăng trưởng.

### 3.1. Chi phí mỗi mức là hằng số

Nếu:

\[
T(n)=T(n-1)+\Theta(1),
\]

thì có \(n-1\) mức đệ quy không phải cơ sở, mỗi mức tốn chi phí hằng số:

\[
T(n)=\Theta(1)+\sum_{i=2}^{n}\Theta(1)
=\Theta(n).
\]

Ví dụ, tính tổng các phần tử bằng đệ quy:

~~~python
def tong(a, n):
    if n == 0:
        return 0
    return tong(a, n - 1) + a[n - 1]
~~~

Mỗi lời gọi xử lý một phần tử rồi gọi bài toán có kích thước nhỏ hơn 1. Nếu phép truy cập và phép cộng có chi phí hằng số, thời gian là \(\Theta(n)\).

### 3.2. Chi phí mỗi mức tuyến tính theo kích thước

Nếu:

\[
T(n)=T(n-1)+\Theta(n),
\]

thì:

\[
T(n)=\Theta(1)+\sum_{i=2}^{n}\Theta(i)
=\Theta\left(\frac{n(n+1)}2\right)
=\Theta(n^2).
\]

Đây là dạng truy hồi của insertion sort trong trường hợp xấu nhất: khi chèn phần tử mới, thuật toán có thể phải dịch chuyển một số phần tử tỷ lệ với kích thước phần đã sắp xếp.

~~~python
def insertion_sort(a):
    for i in range(1, len(a)):
        x = a[i]
        j = i - 1
        while j >= 0 and a[j] > x:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = x
~~~

Ở lượt xử lý phần tử thứ \(i\), số phép so sánh và dịch chuyển trong trường hợp xấu nhất là \(O(i)\). Tổng qua các lượt là:

\[
\sum_{i=1}^{n-1}O(i)=O(n^2).
\]

Với đầu vào đảo ngược, số dịch chuyển có cận dưới cùng bậc, nên thời gian xấu nhất là \(\Theta(n^2)\).

### 3.3. Chi phí mỗi mức là logarit

Nếu:

\[
T(n)=T(n-1)+\Theta(\log n),
\]

thì:

\[
T(n)=\Theta\left(\sum_{i=2}^{n}\log i\right)
=\Theta(n\log n).
\]

Vì mỗi số hạng không vượt \(\log n\), tổng có cận trên \(O(n\log n)\). Với ít nhất một nửa số chỉ số \(i\) nằm trong đoạn từ \(n/2\) đến \(n\), mỗi số hạng có giá trị \(\Omega(\log n)\), nên tổng cũng có cận dưới \(\Omega(n\log n)\).

### 3.4. Chi phí mỗi mức là lũy thừa

Với \(k\ge0\) là hằng số:

\[
T(n)=T(n-1)+\Theta(n^k)
\]

cho:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}i^k\right)
=\Theta(n^{k+1}).
\]

Ví dụ:

| Chi phí mỗi mức \(f(n)\) | Tổng qua \(n\) mức | Thời gian |
|---|---|---|
| \(\Theta(1)\) | \(\sum 1\) | \(\Theta(n)\) |
| \(\Theta(n)\) | \(\sum i\) | \(\Theta(n^2)\) |
| \(\Theta(n^2)\) | \(\sum i^2\) | \(\Theta(n^3)\) |
| \(\Theta(n^k)\), \(k\ge0\) | \(\sum i^k\) | \(\Theta(n^{k+1})\) |

### 3.5. Chi phí mỗi mức là nghịch đảo

Nếu:

\[
T(n)=T(n-1)+\Theta(1/n),
\]

thì:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}\frac1i\right)
=\Theta(\log n).
\]

Tổng \(\sum_{i=1}^{n}1/i\) là số điều hòa. Đây là ví dụ cho thấy giảm một đơn vị không nhất thiết dẫn đến thời gian tuyến tính; kết quả phụ thuộc tổng chi phí của các mức.

## 4. Truy hồi giảm theo hệ số

Xét:

\[
T(n)=T(\lceil n/b\rceil)+f(n),\qquad b>1,
\]

với \(b\) là hằng số và điều kiện cơ sở khi \(n\) đủ nhỏ.

Ngưỡng cơ sở phải được chọn sao cho mọi kích thước lớn hơn ngưỡng đều thật sự giảm sau một lời gọi. Chẳng hạn, với phép làm tròn lên, khi \(n\) còn nhỏ thì \(\lceil n/b\rceil\) có thể bằng \(n\) nếu \(b\) gần 1. Chọn một ngưỡng hằng đủ lớn để bảo đảm \(\lceil n/b\rceil<n\) ở mọi bước chưa phải cơ sở.

Sau một lời gọi, kích thước giảm xấp xỉ còn \(n/b\). Sau hai lời gọi, còn khoảng \(n/b^2\). Sau \(j\) lời gọi:

\[
n_j\approx\frac{n}{b^j}.
\]

Quá trình dừng khi:

\[
\frac{n}{b^j}\le1.
\]

Suy ra:

\[
j\ge\log_b n.
\]

Vì vậy độ sâu đệ quy là \(\Theta(\log_b n)=\Theta(\log n)\), khi \(b>1\) cố định.

Khai triển truy hồi cho ta:

\[
T(n)=f(n)+f(n/b)+f(n/b^2)+\cdots+\Theta(1),
\]

với cách viết bỏ qua làm tròn để nhìn rõ xu hướng. Cận chính xác dùng \(\lceil n/b\rceil\) hoặc \(\lfloor n/b\rfloor\), nhưng số mức vẫn có bậc logarit.

Điểm cần nhớ: chỉ có **một** bài toán con ở mỗi mức, nên ta cộng chi phí các mức. Không nhân chi phí mỗi mức với số nhánh như trong truy hồi chia để trị nhiều nhánh.

## 5. Chi phí mỗi mức là hằng số: logarit

Nếu:

\[
T(n)=T(\lceil n/b\rceil)+\Theta(1),
\]

thì có \(\Theta(\log_b n)\) mức, mỗi mức tốn hằng số:

\[
T(n)=\Theta(\log_b n)=\Theta(\log n).
\]

Ví dụ điển hình là tìm kiếm nhị phân. Mỗi bước so sánh phần tử giữa rồi loại bỏ một nửa đoạn tìm kiếm:

~~~python
def binary_search(a, x):
    left = 0
    right = len(a) - 1
    while left <= right:
        mid = (left + right) // 2
        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid - 1
    return -1
~~~

Mỗi bước chỉ giữ lại tối đa một nửa số phần tử ứng viên. Nếu \(n\) là số phần tử ban đầu, số bước trong trường hợp xấu nhất là \(O(\log_2 n)\). Cận dưới cùng bậc đạt được khi thuật toán tiếp tục chia đôi cho đến khi đoạn rỗng hoặc còn một phần tử, nên thời gian xấu nhất là \(\Theta(\log n)\).

## 6. Chi phí mỗi mức tuyến tính: tổng hình học

Một truy hồi quan trọng là:

\[
T(n)=T(n/b)+\Theta(n).
\]

Khai triển:

\[
T(n)=\Theta(n)+\Theta(n/b)+\Theta(n/b^2)+\cdots+\Theta(1).
\]

Các chi phí tạo thành cấp số nhân có công bội \(1/b<1\). Tổng:

\[
n+\frac nb+\frac n{b^2}+\cdots
\le n\left(1+\frac1b+\frac1{b^2}+\cdots\right).
\]

Với \(b>1\):

\[
1+\frac1b+\frac1{b^2}+\cdots
=\frac{1}{1-1/b}
=\frac b{b-1}.
\]

Do đó tổng không vượt một hằng số nhân với \(n\). Vì mức đầu tiên đã tốn \(\Theta(n)\), ta có:

\[
\boxed{T(n)=\Theta(n).}
\]

Đây là ví dụ quan trọng: dù có \(\Theta(\log n)\) mức đệ quy, tổng chi phí không phải \(n\log n\), vì chi phí mỗi mức giảm theo cấp số nhân.

## 7. Các dạng chi phí khác trong truy hồi giảm theo hệ số

Với:

\[
T(n)=T(n/b)+f(n),
\]

hãy cộng \(f\) trên các kích thước \(n,n/b,n/b^2,\ldots\).

### 7.1. \(f(n)=\Theta(1)\)

\[
T(n)=\Theta(1)+\Theta(1)+\cdots
\]

Có \(\Theta(\log n)\) mức, nên:

\[
T(n)=\Theta(\log n).
\]

### 7.2. \(f(n)=\Theta(n^k)\), với \(k>0\)

\[
T(n)=\Theta(n^k)+\Theta((n/b)^k)+\cdots.
\]

Tổng là cấp số nhân với công bội \(1/b^k<1\), nên mức đầu tiên chi phối:

\[
T(n)=\Theta(n^k).
\]

### 7.3. \(f(n)=\Theta(\log n)\)

Ở mức \(j\), kích thước xấp xỉ \(n/b^j\), nên chi phí:

\[
\log(n/b^j)=\log n-j\log b.
\]

Các chi phí giảm dần gần như:

\[
\log n,\ \log n-\log b,\ \log n-2\log b,\ldots, O(1).
\]

Có \(\Theta(\log n)\) mức và giá trị trung bình của các số hạng có bậc \(\Theta(\log n)\). Vì vậy:

\[
T(n)=\Theta((\log n)^2).
\]

### 7.4. Bảng tổng hợp

| Truy hồi | Cách cộng | Kết quả |
|---|---|---|
| \(T(n)=T(n/b)+\Theta(1)\) | Hằng số qua \(\log n\) mức | \(\Theta(\log n)\) |
| \(T(n)=T(n/b)+\Theta(\log n)\) | Tổng giảm tuyến tính theo số mức | \(\Theta((\log n)^2)\) |
| \(T(n)=T(n/b)+\Theta(n)\) | Tổng hình học \(n+n/b+\cdots\) | \(\Theta(n)\) |
| \(T(n)=T(n/b)+\Theta(n^k)\), \(k>0\) | Tổng hình học bị mức đầu chi phối | \(\Theta(n^k)\) |

Các kết quả này giả sử \(b>1\) cố định, mỗi mức chỉ có một lời gọi đệ quy và điều kiện cơ sở có chi phí hằng số.

## 8. Ví dụ: lũy thừa nhanh

Giả sử \(n\) là số nguyên không âm. Để tính \(a^n\), cách nhân lặp đơn giản cần tối đa \(n-1\) phép nhân. Có thể giảm số mũ theo hệ số bằng cách bình phương liên tiếp:

\[
a^n=
\begin{cases}
(a^{n/2})^2,&n\text{ chẵn},\\
a(a^{(n-1)/2})^2,&n\text{ lẻ}.
\end{cases}
\]

Mã giả:

~~~python
def power(a, n):
    if n == 0:
        return 1
    half = power(a, n // 2)
    if n % 2 == 0:
        return half * half
    return a * half * half
~~~

Mỗi lời gọi tạo đúng một lời gọi đệ quy với số mũ giảm còn \(\lfloor n/2\rfloor\), rồi thực hiện số phép nhân hằng số. Do đó:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1)
=\Theta(\log n)
\]

theo số phép nhân trong mô hình số học có chi phí hằng số.

Nếu \(n\) là số mũ có giá trị lớn, độ sâu là \(O(\log n)\). Nếu đầu vào biểu diễn \(n\) bằng nhị phân với \(L=\Theta(\log n)\) bit, số phép nhân là \(O(L)\).

Lưu ý: khi \(a\) là số nguyên lớn hoặc phân số chính xác, kích thước các số trung gian có thể tăng. Khi đó phép nhân không còn có chi phí hằng số; cần kết hợp số phép nhân với chi phí nhân các số có \(B\) bit.

## 9. Ví dụ: tìm kiếm nhị phân bằng truy hồi

Phiên bản đệ quy của tìm kiếm nhị phân có thể được mô tả:

~~~python
def binary_search_recursive(a, x, left, right):
    if left > right:
        return -1

    mid = (left + right) // 2
    if a[mid] == x:
        return mid
    if a[mid] < x:
        return binary_search_recursive(a, x, mid + 1, right)
    return binary_search_recursive(a, x, left, mid - 1)
~~~

Ở mỗi lời gọi, thuật toán chỉ tiếp tục trên một nửa đoạn. Trong trường hợp xấu nhất:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1).
\]

Suy ra \(T(n)=\Theta(\log n)\). Độ sâu ngăn xếp đệ quy cũng là \(O(\log n)\), vì mỗi lời gọi chỉ có một lời gọi con và chuỗi lời gọi dài bằng số lần chia đôi.

Nếu dùng phiên bản lặp, thời gian vẫn là \(O(\log n)\) nhưng bộ nhớ phụ trợ có thể là \(O(1)\), không cần ngăn xếp đệ quy.

## 10. So sánh giảm một đơn vị và giảm theo hệ số

Hai truy hồi có cùng chi phí hằng số mỗi lời gọi:

\[
T_1(n)=T_1(n-1)+\Theta(1)
\]

và:

\[
T_2(n)=T_2(n/2)+\Theta(1).
\]

Nhưng số mức khác nhau:

- \(T_1\) có \(\Theta(n)\) mức, nên \(T_1(n)=\Theta(n)\).
- \(T_2\) có \(\Theta(\log n)\) mức, nên \(T_2(n)=\Theta(\log n)\).

| Đặc điểm | Giảm một đơn vị | Giảm theo hệ số |
|---|---|---|
| Kích thước bài toán con | \(n-1\) | \(n/b\) hoặc \(\lceil n/b\rceil\) |
| Số mức | \(\Theta(n)\) | \(\Theta(\log n)\) |
| Tổng chi phí nếu mỗi mức \(O(1)\) | \(\Theta(n)\) | \(\Theta(\log n)\) |
| Ví dụ | Đệ quy tính tổng từng phần tử | Tìm kiếm nhị phân |
| Ngăn xếp nếu không tối ưu đuôi | \(O(n)\) | \(O(\log n)\) |

Không thể chỉ nhìn thấy “một lời gọi đệ quy” rồi kết luận thời gian tuyến tính hoặc logarit. Phải xem kích thước giảm bao nhiêu sau mỗi lời gọi và chi phí tại từng mức.

## 11. Giảm theo một lượng cố định lớn hơn 1

Một biến thể của giảm một đơn vị là:

\[
T(n)=T(n-d)+f(n),
\]

với \(d\ge1\) là hằng số. Số mức xấp xỉ \(n/d\), nên vẫn là \(\Theta(n)\) khi \(d\) cố định.

Nếu \(f(n)=\Theta(1)\), thời gian là \(\Theta(n)\). Nếu \(f(n)=\Theta(n^k)\) với \(k\ge0\), tổng chi phí có bậc \(\Theta(n^{k+1})\), giống trường hợp giảm một đơn vị.

Điều kiện cơ sở cần xử lý các giá trị còn lại trong một khoảng có độ dài tối đa \(d\). Nếu \(n\) không chia hết cho \(d\), chuỗi kích thước sẽ đi qua một lớp dư cụ thể; điều đó không đổi bậc tiệm cận khi \(d\) cố định.

## 12. Làm tròn và kích thước nguyên

Kích thước bài toán thường là số nguyên, nên truy hồi giảm theo hệ số có thể dùng:

\[
T(n)=T(\lfloor n/b\rfloor)+f(n)
\]

hoặc:

\[
T(n)=T(\lceil n/b\rceil)+f(n).
\]

Hai dạng này có cùng bậc số mức khi \(b>1\) là hằng số. Phép làm tròn có thể thay đổi một số mức cuối và hằng số trong cận, nhưng không làm thay đổi \(\Theta(\log n)\) mức.

Để tránh vấn đề \(n/b\) không nguyên, có thể đặt điều kiện cơ sở \(n\le n_0\), với \(n_0\) là hằng số đủ lớn. Khi đó các giá trị nguyên nhỏ hơn được xử lý trực tiếp.

### 12.1. Cận số mức bằng bất đẳng thức

Với truy hồi \(n_{j+1}=\lfloor n_j/b\rfloor\), ta có \(n_j\le n/b^j\). Nếu chọn \(j=\lceil\log_b n\rceil\), thì \(n/b^j\le1\), nên kích thước đã đạt điều kiện cơ sở. Vì vậy số mức không vượt \(O(\log_b n)\).

Ngược lại, khi \(n_j\) còn lớn hơn hằng số, mỗi bước chỉ giảm theo một hệ số cố định, nên cần \(\Omega(\log n)\) bước để đi từ \(n\) xuống hằng số. Do đó độ sâu là \(\Theta(\log n)\).

## 13. Truy hồi một nhánh khác với chia để trị nhiều nhánh

Không được nhầm:

\[
T(n)=T(n/2)+\Theta(n)
\]

với:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở truy hồi thứ nhất, mỗi mức chỉ có một bài toán con. Chi phí là:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

Ở truy hồi thứ hai, mỗi mức có hai bài toán con. Tổng kích thước công việc ở mỗi mức là \(\Theta(n)\), và có \(\Theta(\log n)\) mức:

\[
T(n)=\Theta(n\log n).
\]

Đây là khác biệt giữa một chuỗi lời gọi đệ quy và một cây đệ quy phân nhánh. Hệ số đứng trước \(T(n/b)\) biểu thị số bài toán con; nếu hệ số là 2, ta không thể bỏ nó khi khai triển.

### 13.1. Ví dụ merge sort

Merge sort chia mảng thành hai nửa, sắp xếp cả hai nửa rồi trộn kết quả:

\[
T(n)=2T(n/2)+\Theta(n)=\Theta(n\log n).
\]

Binary search chỉ giữ lại một nửa có thể chứa mục tiêu:

\[
T(n)=T(n/2)+\Theta(1)=\Theta(\log n).
\]

Hai thuật toán đều giảm kích thước mỗi bài toán con theo hệ số 2, nhưng số bài toán con khác nhau, nên tổng thời gian khác nhau.

## 14. Độ sâu đệ quy và bộ nhớ ngăn xếp

Nếu mỗi lời gọi tạo đúng một lời gọi con và các khung lời gọi còn sống cho đến khi lời gọi con trả về, bộ nhớ ngăn xếp tỷ lệ với độ sâu đệ quy.

- Giảm một đơn vị: độ sâu \(\Theta(n)\), nên ngăn xếp thường là \(O(n)\).
- Giảm theo hệ số \(b>1\): độ sâu \(\Theta(\log n)\), nên ngăn xếp thường là \(O(\log n)\).

Đây là bộ nhớ cho các khung lời gọi, chưa tính mảng đầu vào, bộ đệm hoặc vùng cấp phát khác.

Một số ngôn ngữ hoặc trình biên dịch có tối ưu hóa lời gọi đuôi (tail-call optimization). Nếu được bảo đảm và áp dụng, một dạng đệ quy đuôi có thể dùng ngăn xếp hằng số. Không nên giả định tối ưu này tồn tại nếu môi trường chạy không cam kết.

Ví dụ, phiên bản đệ quy tính tổng có thể giữ một biến tích lũy:

~~~python
def tong_duoi(a, n, acc=0):
    if n == 0:
        return acc
    return tong_duoi(a, n - 1, acc + a[n - 1])
~~~

Đây là dạng đệ quy đuôi về mặt cấu trúc, nhưng Python không tối ưu lời gọi đuôi; độ sâu và bộ nhớ ngăn xếp vẫn là \(O(n)\).

## 15. Phương pháp giải truy hồi theo tổng chi phí

Với truy hồi một nhánh, có thể dùng quy trình thống nhất:

1. **Xác định kích thước.** Ghi rõ \(n\) đo gì và có phải số nguyên không.
2. **Xác định điều kiện cơ sở.** Nêu ngưỡng dừng và chi phí tại đó.
3. **Viết kích thước bài toán con.** Là \(n-1\), \(n-d\), \(\lfloor n/b\rfloor\) hay \(\lceil n/b\rceil\)?
4. **Đếm số lời gọi.** Tìm số mức trước khi đạt điều kiện cơ sở.
5. **Tính chi phí mỗi mức.** Xác định \(f(n_i)\) tại kích thước \(n_i\).
6. **Khai triển truy hồi.** Gọi \(n_0=n\) là kích thước ban đầu và \(n_1,n_2,\ldots,n_L\) là kích thước sau mỗi lời gọi, trong đó \(n_L\) đã đạt điều kiện cơ sở. Khi đó viết \(T(n)=f(n_0)+f(n_1)+\cdots+f(n_{L-1})+T(n_L)\).
7. **Tính tổng.** Dùng tổng số học, tổng lũy thừa, tổng hình học hoặc số điều hòa.
8. **Kiểm tra cận dưới.** Nếu muốn kết luận \(\Theta\), phải chứng minh tổng không chỉ bị chặn trên mà còn có cận dưới cùng bậc.
9. **Phân tích ngăn xếp.** Dùng độ sâu đệ quy, không tự động đồng nhất với tổng thời gian.
10. **Kiểm tra mô hình phép toán.** Nếu thao tác trên số lớn hoặc chuỗi có chi phí tăng theo kích thước, đưa chi phí đó vào \(f(n)\).

## 16. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Thấy một lời gọi đệ quy nên kết luận \(O(n)\) | Số mức còn phụ thuộc cách giảm kích thước | Tính độ sâu và tổng chi phí |
| Với \(T(n)=T(n-1)+f(n)\), chỉ lấy \(f(n)\) | Bỏ qua chi phí của mọi lời gọi trước | Khai triển thành \(\sum_{i=1}^{n}f(i)\) |
| Với \(T(n)=T(n/2)+n\), kết luận \(O(n\log n)\) | Đã nhân chi phí mức đầu với số mức dù chi phí giảm hình học | Cộng \(n+n/2+n/4+\cdots=\Theta(n)\) |
| Với \(T(n)=2T(n/2)+n\), bỏ hệ số 2 | Bỏ mất một nhánh đệ quy | Giữ số bài toán con khi dựng cây truy hồi |
| Quên điều kiện cơ sở | Không chứng minh chuỗi lời gọi dừng | Ghi ngưỡng dừng và chứng minh kích thước tiến đến ngưỡng |
| Bỏ qua floor/ceil mà không giải thích | Có thể không xác định đúng miền kích thước | Nêu rằng làm tròn không đổi bậc khi hệ số giảm cố định |
| Đồng nhất thời gian với bộ nhớ ngăn xếp | Tổng chi phí và độ sâu là hai đại lượng khác nhau | Tính tổng \(f(n_i)\) và độ sâu riêng |
| Giả định đệ quy đuôi luôn dùng \(O(1)\) stack | Nhiều runtime không tối ưu lời gọi đuôi | Dựa vào bảo đảm của ngôn ngữ hoặc phân tích stack thực tế |
| Xem phép nhân số lớn là \(O(1)\) | Chi phí phụ thuộc số bit của toán hạng | Chuyển sang mô hình bit khi cần |

## 17. Bài tập tự kiểm tra

### Bài 1

Giải truy hồi:

\[
T(n)=T(n-1)+3,\qquad T(1)=2.
\]

**Đáp án:** Có \(n-1\) bước cộng 3, nên \(T(n)=2+3(n-1)=\Theta(n)\).

### Bài 2

Giải truy hồi:

\[
T(n)=T(n-1)+n,\qquad T(1)=1.
\]

**Đáp án:** \(T(n)=1+\sum_{i=2}^{n}i=\Theta(n^2)\).

### Bài 3

Giải truy hồi:

\[
T(n)=T(\lfloor n/2\rfloor)+1,\qquad T(1)=1.
\]

**Đáp án:** Kích thước giảm một nửa mỗi mức, có \(\Theta(\log n)\) mức, mỗi mức tốn hằng số. Do đó \(T(n)=\Theta(\log n)\).

### Bài 4

Giải truy hồi:

\[
T(n)=T(n/2)+n,\qquad T(1)=1.
\]

**Đáp án:** Tổng chi phí là \(n+n/2+n/4+\cdots=\Theta(n)\), nên \(T(n)=\Theta(n)\).

### Bài 5

Một thuật toán có truy hồi \(T(n)=2T(n/2)+n\). Vì sao kết quả khác \(T(n)=T(n/2)+n\)?

**Đáp án:** Truy hồi đầu có hai bài toán con ở mỗi mức; truy hồi sau chỉ có một. Tổng công việc mỗi mức của truy hồi đầu là \(\Theta(n)\) qua \(\Theta(\log n)\) mức, nên \(\Theta(n\log n)\). Truy hồi sau có tổng hình học \(\Theta(n)\).

### Bài 6

Một lời gọi đệ quy giảm kích thước từ \(n\) xuống \(\lfloor n/3\rfloor\), và mỗi lời gọi dùng \(O(\log n)\) thời gian ngoài lời gọi con. Cận thời gian là gì?

**Đáp án:** Có \(\Theta(\log n)\) mức. Chi phí mức \(j\) là \(O(\log(n/3^j))\), giảm gần tuyến tính theo \(j\). Tổng là \(O((\log n)^2)\); nếu mỗi mức thực sự tốn \(\Theta(\log n_j)\), tổng có cận dưới cùng bậc và là \(\Theta((\log n)^2)\).

## 18. Kết luận

Truy hồi giảm một đơn vị tạo ra một chuỗi kích thước \(n,n-1,\ldots\), nên thời gian là tổng chi phí tại khoảng \(n\) mức. Nếu mỗi mức tốn hằng số, kết quả là \(\Theta(n)\); nếu mỗi mức tốn \(\Theta(n^k)\), tổng có bậc \(\Theta(n^{k+1})\) với \(k\ge0\).

Truy hồi giảm theo hệ số tạo ra chuỗi kích thước \(n,n/b,n/b^2,\ldots\), nên có \(\Theta(\log n)\) mức. Tổng thời gian phụ thuộc cách chi phí mỗi mức thay đổi: chi phí hằng số cho \(\Theta(\log n)\), chi phí tuyến tính tạo tổng hình học \(\Theta(n)\), còn chi phí logarit tạo \(\Theta((\log n)^2)\). Luôn phân biệt một bài toán con với nhiều bài toán con, tính cả chi phí mỗi mức, và phân tích độ sâu ngăn xếp riêng với thời gian chạy.
