# Tổng điều hòa từ các bước nhảy phụ thuộc chỉ số

Trong một vòng lặp lồng nhau, số lần chạy của vòng trong không nhất thiết giống nhau ở mọi lượt của vòng ngoài. Nếu bước nhảy của vòng trong phụ thuộc vào chỉ số hiện tại của vòng ngoài, mỗi lượt có thể thực hiện khoảng \(n/i\) lần. Khi cộng số lần chạy qua mọi giá trị \(i\), ta thu được tổng điều hòa:

\[
H_n=\sum_{i=1}^{n}\frac1i.
\]

Tổng này tăng theo \(\log n\), vì vậy một vòng lặp có bước nhảy phụ thuộc chỉ số có thể tạo ra tổng thời gian \(\Theta(n\log n)\), dù nhìn riêng từng lượt vòng ngoài ta có thể thấy số lần lặp giảm dần. Bài học này chỉ ra cách đếm chính xác số vòng, chuyển phép đếm thành tổng, chứng minh cận trên và cận dưới, rồi mở rộng sang các bước nhảy có dạng khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận ra vòng lặp có bước nhảy phụ thuộc chỉ số của vòng ngoài.
- Đếm chính xác số lần lặp của một cấp vòng lặp có bước nhảy cố định trong mỗi lượt ngoài.
- Chuyển số lần lặp thành tổng có dạng điều hòa.
- Chứng minh \(H_n=\Theta(\log n)\) bằng so sánh tích phân.
- Chứng minh tổng \(\sum_{i=1}^{n}\lfloor n/i\rfloor\) có bậc \(\Theta(n\log n)\).
- Phân biệt bước nhảy phụ thuộc chỉ số với bước nhảy nhân theo giá trị hiện tại.
- Phân tích các biến thể có bước nhảy tỷ lệ với \(i\) hoặc \(i^p\).
- Xác định khi nào cận \(\Theta(n\log n)\) không còn đúng vì điều kiện dừng hoặc chi phí thân vòng lặp thay đổi.
- Trình bày phép đếm có xét dấu sàn, dấu trần và các trường hợp biên.

## 2. Mẫu vòng lặp tạo ra tổng điều hòa

Xét đoạn giả mã:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        do_constant_work()
        j = j + i
~~~

Vòng ngoài lần lượt nhận các giá trị \(i=1,2,\ldots,n\). Khi \(i\) đã cố định, vòng trong bắt đầu tại \(j=i\) và mỗi lần tăng \(j\) thêm đúng \(i\).

Các giá trị của \(j\) trong lượt ngoài thứ \(i\) là:

\[
i,2i,3i,\ldots,ki
\]

với điều kiện \(ki\le n\). Số nguyên dương lớn nhất \(k\) thỏa điều kiện đó là:

\[
k=\left\lfloor\frac ni\right\rfloor.
\]

Vì vậy, lượt ngoài có chỉ số \(i\) thực hiện đúng \(\lfloor n/i\rfloor\) lần thân vòng trong.

Tổng số lần thực hiện thân vòng trong là:

\[
T(n)=
\sum_{i=1}^{n}
\left\lfloor\frac ni\right\rfloor.
\]

Nếu mỗi lần thực hiện thân vòng trong có chi phí hằng số, thời gian chạy có cùng bậc với tổng này.

### 2.1. Bảng đếm với một đầu vào nhỏ

Với \(n=12\), số lần lặp của vòng trong ở từng lượt ngoài như sau:

| Chỉ số ngoài \(i\) | Các giá trị của \(j\) | Số lần lặp |
|---:|---|---:|
| 1 | 1, 2, 3, ..., 12 | 12 |
| 2 | 2, 4, 6, 8, 10, 12 | 6 |
| 3 | 3, 6, 9, 12 | 4 |
| 4 | 4, 8, 12 | 3 |
| 5 | 5, 10 | 2 |
| 6 | 6, 12 | 2 |
| 7 | 7 | 1 |
| 8 | 8 | 1 |
| 9 | 9 | 1 |
| 10 | 10 | 1 |
| 11 | 11 | 1 |
| 12 | 12 | 1 |

Tổng số lần lặp là:

\[
12+6+4+3+2+2+1+1+1+1+1+1=35.
\]

Bảng cho thấy số lần lặp giảm khi \(i\) tăng. Tuy nhiên, không thể chỉ lấy số lần lặp ở lượt đầu hoặc lượt cuối để đại diện cho toàn bộ vòng lặp. Cần cộng số lần lặp của tất cả lượt.

### 2.2. Vì sao xuất hiện \(n/i\)?

Trong lượt ngoài có chỉ số \(i\), mỗi bước của vòng trong nhảy qua \(i\) đơn vị. Khoảng từ \(i\) đến \(n\) vì vậy chứa xấp xỉ \(n/i\) bước nhảy.

Số lần lặp chính xác có dấu sàn:

\[
\left\lfloor\frac ni\right\rfloor.
\]

Khi tìm bậc tiệm cận, dấu sàn thường không làm thay đổi bậc tăng trưởng, nhưng phải chứng minh điều đó bằng cận trên và cận dưới.

## 3. Tổng điều hòa

Tổng điều hòa thứ \(n\) được định nghĩa:

\[
H_n=\sum_{i=1}^{n}\frac1i
=1+\frac12+\frac13+\cdots+\frac1n.
\]

Các số hạng giảm dần, nhưng tổng không hội tụ đến một hằng số. Nó tăng chậm theo logarit.

Với mọi \(n\ge1\), ta có các cận:

\[
\boxed{
\ln(n+1)\le H_n\le1+\ln n
}
\]

Do đó:

\[
\boxed{H_n=\Theta(\log n)}.
\]

Ở đây \(\log\) có thể dùng bất kỳ cơ số cố định lớn hơn 1, vì đổi cơ số chỉ nhân với một hằng số.

### 3.1. Chứng minh cận dưới bằng tích phân

Xét hàm:

\[
f(x)=\frac1x.
\]

Hàm dương và giảm trên khoảng \([1,+\infty)\). Với mỗi số nguyên \(i\ge1\), trên đoạn \([i,i+1]\), ta có:

\[
\frac1x\le\frac1i.
\]

Tích phân hai vế trên đoạn đó:

\[
\int_i^{i+1}\frac1x\,dx
\le\frac1i.
\]

Cộng các bất đẳng thức từ \(i=1\) đến \(n\):

\[
\int_1^{n+1}\frac1x\,dx
\le
\sum_{i=1}^{n}\frac1i.
\]

Suy ra:

\[
\ln(n+1)\le H_n.
\]

Vì \(\ln(n+1)=\Theta(\log n)\), đây là cận dưới \(\Omega(\log n)\).

### 3.2. Chứng minh cận trên bằng tích phân

Với \(i\ge2\), trên đoạn \([i-1,i]\), do hàm \(1/x\) giảm nên:

\[
\frac1i\le\frac1x.
\]

Tích phân trên đoạn đó:

\[
\frac1i\le
\int_{i-1}^{i}\frac1x\,dx.
\]

Cộng từ \(i=2\) đến \(n\):

\[
\sum_{i=2}^{n}\frac1i
\le
\int_1^n\frac1x\,dx.
\]

Cộng thêm số hạng đầu tiên:

\[
H_n
\le
1+\int_1^n\frac1x\,dx
=1+\ln n.
\]

Do đó \(H_n=O(\log n)\).

Kết hợp cận trên và cận dưới:

\[
\ln(n+1)\le H_n\le1+\ln n
\]

nên \(H_n=\Theta(\log n)\).

## 4. Chứng minh tổng số lần lặp là \(\Theta(n\log n)\)

Ta đã có:

\[
T(n)=\sum_{i=1}^{n}
\left\lfloor\frac ni\right\rfloor.
\]

Để tìm bậc tiệm cận, ta chứng minh hai phía.

### 4.1. Cận trên

Với mọi số thực \(x\):

\[
\lfloor x\rfloor\le x.
\]

Áp dụng cho từng số hạng:

\[
\begin{aligned}
T(n)
&=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor\\
&\le\sum_{i=1}^{n}\frac ni\\
&=n\sum_{i=1}^{n}\frac1i\\
&=nH_n.
\end{aligned}
\]

Vì \(H_n=O(\log n)\), suy ra:

\[
T(n)=O(n\log n).
\]

### 4.2. Cận dưới

Với mọi \(x\ge1\), ta có:

\[
\lfloor x\rfloor\ge\frac x2.
\]

Thật vậy, nếu \(1\le x<2\), vế trái bằng 1 và lớn hơn hoặc bằng \(x/2\). Nếu \(x\ge2\), ta có \(\lfloor x\rfloor\ge x-1\ge x/2\).

Với \(1\le i\le n\), ta có \(n/i\ge1\), nên:

\[
\left\lfloor\frac ni\right\rfloor
\ge\frac{n}{2i}.
\]

Cộng từ \(i=1\) đến \(n\):

\[
\begin{aligned}
T(n)
&\ge\sum_{i=1}^{n}\frac{n}{2i}\\
&=\frac n2H_n.
\end{aligned}
\]

Vì \(H_n=\Omega(\log n)\), suy ra:

\[
T(n)=\Omega(n\log n).
\]

### 4.3. Kết luận

Ta có cả hai cận:

\[
T(n)=O(n\log n)
\]

và:

\[
T(n)=\Omega(n\log n).
\]

Do đó:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Kết quả này giả định thân vòng trong có chi phí \(\Theta(1)\), vòng ngoài chạy từ 1 đến \(n\), và bước nhảy của vòng trong bằng chỉ số \(i\) của lượt ngoài hiện tại.

## 5. Một biến thể bắt đầu từ 0

Xét đoạn mã:

~~~text
for i = 1 to n:
    j = 0
    while j < n:
        do_constant_work()
        j = j + i
~~~

Trong lượt ngoài có chỉ số \(i\), các giá trị của \(j\) là:

\[
0,i,2i,\ldots,ki
\]

với \(ki<n\). Số lần lặp là:

\[
\left\lceil\frac ni\right\rceil.
\]

Tổng số lần lặp:

\[
T_0(n)=\sum_{i=1}^{n}\left\lceil\frac ni\right\rceil.
\]

Với \(x>0\):

\[
x\le\lceil x\rceil\le x+1.
\]

Do đó:

\[
nH_n
\le T_0(n)
\le nH_n+n.
\]

Vì \(nH_n=\Theta(n\log n)\), còn \(n=O(n\log n)\), nên:

\[
T_0(n)=\Theta(n\log n).
\]

Việc bắt đầu từ 0 và dùng điều kiện nhỏ hơn \(n\) làm thay đổi số lần lặp chính xác, nhưng không làm thay đổi bậc tiệm cận.

## 6. Bước nhảy tỷ lệ với chỉ số ngoài

Bước nhảy không nhất thiết phải bằng đúng \(i\). Nếu bước nhảy là một bội hằng số của \(i\), tổng điều hòa vẫn xuất hiện.

Xét:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        do_constant_work()
        j = j + 3 * i
~~~

Trong lượt ngoài thứ \(i\), các giá trị của \(j\) là:

\[
i,4i,7i,10i,\ldots
\]

Số nguyên không âm lớn nhất \(k\) thỏa:

\[
i+3ki\le n.
\]

Vì vậy, số lần lặp chính xác là:

\[
\left\lfloor\frac{n-i}{3i}\right\rfloor+1.
\]

Biểu thức này có bậc \(\Theta(n/i)\): khi \(i\) là một phần cố định của \(n\), cả hai đều là hằng số dương; khi \(i\) nhỏ hơn, số lần lặp tỷ lệ với \(n/i\). Cộng qua các lượt ngoài cho tổng có dạng:

\[
\sum_{i=1}^{n}\Theta\left(\frac ni\right)
=\Theta(nH_n)
=\Theta(n\log n).
\]

Tổng quát, nếu bước nhảy \(d(i)\) thỏa:

\[
d(i)=\Theta(i)
\]

và vòng trong đi qua một khoảng có độ dài \(\Theta(n)\), số lần lặp ở lượt \(i\) có bậc \(\Theta(n/i)\). Tổng thời gian là \(\Theta(n\log n)\) khi thân vòng lặp có chi phí hằng số và các điều kiện dừng tương ứng được thỏa mãn.

### 6.1. Bước nhảy là \(i+c\)

Với một hằng số \(c\ge0\), bước nhảy \(d(i)=i+c\) vẫn có bậc \(\Theta(i)\) khi \(i\) đủ lớn. Số lần lặp ở lượt \(i\), khi bắt đầu tại \(j=i\), là:

\[
\left\lfloor\frac{n-i}{i+c}\right\rfloor+1.
\]

Một số lượt đầu có chỉ số nhỏ cố định, mỗi lượt đóng góp \(O(n)\), nên tổng của chúng là \(O(n)\). Với các lượt còn lại, số lần lặp có bậc \(\Theta(n/i)\). Vì:

\[
\sum_{i=i_0}^{n}\frac ni=\Theta(n\log n)
\]

với mọi ngưỡng cố định \(i_0\ge1\), tổng số lần lặp vẫn là \(\Theta(n\log n)\).

### 6.2. Bước nhảy có hệ số phụ thuộc \(n\)

Nếu bước nhảy là \(d(i,n)=n+i\), thì bước nhảy đã có cỡ ít nhất \(n\). Vòng trong có thể chỉ chạy một lần hoặc không chạy, tùy điểm bắt đầu và điều kiện dừng.

Khi đó không thể thay bước nhảy bằng \(i\) để áp dụng tổng điều hòa. Cần viết lại số lần lặp từ điều kiện dừng thực tế.

## 7. Khái quát với bước nhảy \(i^p\)

Một cách mở rộng hữu ích là cho bước nhảy tăng theo lũy thừa của chỉ số ngoài.

Giả sử trong lượt ngoài \(i\), vòng trong bắt đầu tại số nguyên dương \(d_i\), mỗi lần tăng thêm \(d_i\), và:

\[
d_i=\Theta(i^p)
\]

với \(p\ge0\) cố định. Khi \(d_i\le n\), số lần lặp chính xác là:

\[
\left\lfloor\frac{n}{d_i}\right\rfloor.
\]

Nếu \(d_i>n\), lượt đó không thực hiện vòng trong. Tổng số lần lặp là:

\[
S_p(n)=\sum_{\substack{1\le i\le n\\d_i\le n}}
\left\lfloor\frac{n}{d_i}\right\rfloor,
\]

với \(d_i=\Theta(i^p)\). Các hằng số ẩn trong ký hiệu \(\Theta\) được giữ cố định khi \(n\) tăng.

Các trường hợp chính:

| Dạng bước nhảy | Tổng số lần lặp điển hình | Bậc tiệm cận |
|---|---|---|
| \(d_i=\Theta(1)\) | \(\sum \Theta(n)\) | \(\Theta(n^2)\) |
| \(d_i=\Theta(i^p)\), \(0\le p<1\) | \(\sum \Theta(n/i^p)\) | \(\Theta(n^{2-p})\) |
| \(d_i=\Theta(i)\) | \(nH_n\) | \(\Theta(n\log n)\) |
| \(d_i=\Theta(i^p)\), \(p>1\) | Các lượt có \(i\lesssim n^{1/p}\) | \(\Theta(n)\) |

### 7.1. Trường hợp \(0\le p<1\)

Vì \(d_i=\Theta(i^p)\), tồn tại các hằng số dương \(a,b\) và một ngưỡng cố định \(i_0\) sao cho \(a i^p\le d_i\le b i^p\) với mọi \(i\ge i_0\). Khi \(0\le p<1\), với \(i_0\le i\le n\):

\[
\frac{n}{d_i}\ge\frac{n}{b i^p}
\ge\frac{n^{1-p}}{b}.
\]

Vế phải tăng vô hạn theo \(n\), nên với \(n\) đủ lớn, mọi lượt \(i_0\le i\le n\) đều có \(d_i\le n\), và dấu sàn chỉ làm thay đổi biểu thức một hệ số hằng. Do đó:

\[
\left\lfloor\frac{n}{d_i}\right\rfloor
=\Theta\left(\frac{n}{i^p}\right)
\]

trên miền chỉ số này.

Ta cần đánh giá:

\[
n\sum_{i=1}^{n}\frac1{i^p}.
\]

Với \(0\le p<1\), tổng lũy thừa nghịch đảo có bậc:

\[
\sum_{i=1}^{n}\frac1{i^p}
=\Theta(n^{1-p}).
\]

Các chỉ số nhỏ hơn \(i_0\) chỉ đóng góp \(O(n)\), thấp hơn bậc \(n^{2-p}\). Do đó:

\[
S_p(n)=\Theta(n^{2-p}).
\]

Khi \(p=0\), bước nhảy là hằng số và kết quả trở thành \(\Theta(n^2)\). Khi \(p\) tiến đến 1 từ dưới, bậc tiến đến dạng \(n\log n\).

### 7.2. Trường hợp \(p=1\)

Với \(p=1\), tồn tại các hằng số \(a,b>0\) sao cho \(ai\le d_i\le bi\) khi \(i\) đủ lớn. Có thể tăng \(b\) để bảo đảm \(b\ge1\). Ta xét hai phía.

Cận trên: với mọi lượt có \(d_i\le n\):

\[
\left\lfloor\frac{n}{d_i}\right\rfloor
\le\frac{n}{a i}.
\]

Các chỉ số nhỏ bị bỏ khỏi điều kiện \(ai\le d_i\) chỉ có số lượng hữu hạn và mỗi chỉ số đóng góp \(O(n)\). Vì vậy:

\[
S_1(n)\le O(n)+\frac na H_n
=O(n\log n).
\]

Cận dưới: với \(i\le n/(2b)\) và \(i\) đủ lớn, ta có \(d_i\le bi\le n/2\). Do đó \(n/d_i\ge2\), nên:

\[
\left\lfloor\frac{n}{d_i}\right\rfloor
\ge\frac{n}{2d_i}
\ge\frac{n}{2bi}.
\]

Cộng trên các chỉ số từ một ngưỡng cố định đến \(\lfloor n/(2b)\rfloor\):

\[
S_1(n)
\ge
\frac{n}{2b}
\sum_{i=i_0}^{\lfloor n/(2b)\rfloor}\frac1i
=\Omega(n\log n).
\]

Kết hợp hai phía:

\[
S_1(n)=\Theta(n\log n).
\]

Đây là trường hợp tổng điều hòa.

### 7.3. Trường hợp \(p>1\)

Cận trên, dùng \(d_i\ge a i^p\) với các chỉ số đủ lớn, đồng thời tính riêng hữu hạn chỉ số nhỏ:

\[
S_p(n)
\le
O(n)+\frac na\sum_{i=1}^{n}\frac1{i^p}
\le
O(n)+\frac na\sum_{i=1}^{\infty}\frac1{i^p}.
\]

Vì \(p>1\), chuỗi lũy thừa nghịch đảo hội tụ, nên tổng vô hạn là một hằng số. Do đó:

\[
S_p(n)=O(n).
\]

Cận dưới đến từ lượt \(i=1\), vốn có \(d_1=\Theta(1)\) và \(\Theta(n)\) lần lặp. Vì vậy:

\[
S_p(n)=\Omega(n).
\]

Kết hợp:

\[
S_p(n)=\Theta(n).
\]

Điều này cho thấy khi bước nhảy tăng nhanh hơn tuyến tính theo chỉ số ngoài, tổng công việc của vòng trong có thể giảm xuống bậc tuyến tính.

## 8. Phân biệt bước nhảy cộng và bước nhảy nhân

Hai vòng lặp sau có quy luật khác nhau:

~~~text
j = i
while j <= n:
    do_constant_work()
    j = j + i
~~~

và:

~~~text
j = i
while j <= n:
    do_constant_work()
    j = 2 * j
~~~

Trong đoạn thứ nhất, bước nhảy cộng là \(i\), nên các giá trị của \(j\) tạo thành cấp số cộng:

\[
i,2i,3i,\ldots
\]

Số lần lặp là \(\Theta(n/i)\).

Trong đoạn thứ hai, giá trị của \(j\) nhân đôi sau mỗi vòng:

\[
i,2i,4i,8i,\ldots
\]

Số lần lặp là:

\[
\Theta\left(\log\frac ni\right)
\]

khi \(i\le n\).

Nếu đặt đoạn thứ hai bên trong vòng ngoài \(i=1,\ldots,n\), tổng số lần lặp là:

\[
\sum_{i=1}^{n}\Theta\left(\log\frac ni+1\right).
\]

Tổng này có bậc \(\Theta(n)\), vì:

\[
\sum_{i=1}^{n}\log\frac ni
=
n\log n-\log(n!)
=\Theta(n)
\]

theo công thức Stirling hoặc so sánh tích phân.

Vì vậy, không được nhìn thấy biến \(i\) trong câu lệnh cập nhật rồi kết luận có tổng điều hòa. Cần xác định biến được cộng thêm một lượng hay được nhân với một hệ số.

## 9. Diễn giải bằng các cặp chia hết

Tổng:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

cũng có một cách diễn giải tổ hợp.

Với mỗi \(i\), có \(\lfloor n/i\rfloor\) bội dương của \(i\) không vượt quá \(n\):

\[
i,2i,3i,\ldots.
\]

Do đó \(T(n)\) đếm số cặp số nguyên dương \((i,k)\) thỏa:

\[
1\le i\le n,\qquad 1\le k,\qquad ik\le n.
\]

Tương đương, nó đếm số cặp \((i,j)\) sao cho:

\[
1\le i\le j\le n,\qquad i\mid j.
\]

Cách nhìn này hữu ích trong các chương trình liệt kê bội số, phân tích ước số hoặc duyệt các cặp có quan hệ chia hết.

Ví dụ, nếu với mỗi số \(i\), chương trình duyệt qua tất cả bội của \(i\) không vượt quá \(n\), tổng số lượt duyệt là \(\Theta(n\log n)\). Đây là cùng một phép đếm với vòng lặp có bước nhảy \(j\mathrel{+}=i\).

## 10. Khi thân vòng lặp không có chi phí hằng số

Các kết quả trên giả định mỗi lần chạy thân vòng trong có chi phí \(\Theta(1)\). Nếu chi phí phụ thuộc \(i\), \(j\) hoặc trạng thái dữ liệu, phải đưa chi phí đó vào tổng.

Giả sử chi phí thân vòng trong ở lượt ngoài \(i\) là \(w(i)\), không phụ thuộc \(j\). Khi đó:

\[
T(n)=
\sum_{i=1}^{n}
w(i)\left\lfloor\frac ni\right\rfloor.
\]

Ví dụ, nếu \(w(i)=i\), ta có:

\[
T(n)=
\sum_{i=1}^{n}
i\left\lfloor\frac ni\right\rfloor.
\]

Vì:

\[
i\left\lfloor\frac ni\right\rfloor
\le n,
\]

nên \(T(n)\le n^2\). Đồng thời, với mỗi \(i\le n/2\), số hạng có cỡ ít nhất một hằng số nhân \(n\), nên tổng có cận dưới \(\Omega(n^2)\). Do đó \(T(n)=\Theta(n^2)\).

Nếu chi phí thân phụ thuộc cả \(i\) và \(j\), cần viết:

\[
T(n)=
\sum_{i=1}^{n}
\sum_{\substack{j=i,\,2i,\ldots\\j\le n}}
w(i,j).
\]

Sau đó mới chọn cách chặn tổng phù hợp.

## 11. Quy trình phân tích một vòng lặp có bước nhảy phụ thuộc chỉ số

Có thể dùng quy trình sau để tránh đoán bậc tăng trưởng từ hình thức mã nguồn:

1. **Xác định biến vòng ngoài.** Ghi miền giá trị của chỉ số \(i\) và số lượt ngoài.
2. **Cố định một lượt ngoài.** Xem \(i\) là hằng số trong khi phân tích vòng trong.
3. **Viết dãy giá trị của biến vòng trong.** Xác định giá trị đầu, bước nhảy và điều kiện dừng.
4. **Giải bất đẳng thức dừng.** Tìm số nguyên lớn nhất hoặc nhỏ nhất thỏa điều kiện.
5. **Đếm chính xác số lần lặp.** Dùng dấu sàn hoặc dấu trần đúng với điều kiện vòng lặp.
6. **Lập tổng theo chỉ số ngoài.** Cộng số lần lặp của mọi lượt.
7. **Tách chi phí thân vòng lặp.** Nếu thân không có chi phí hằng số, nhân hoặc cộng chi phí tương ứng.
8. **Tìm cận trên.** Có thể dùng \(\lfloor x\rfloor\le x\), tổng điều hòa hoặc so sánh tích phân.
9. **Tìm cận dưới.** Chọn một miền chỉ số đủ lớn hoặc dùng \(\lfloor x\rfloor\ge x/2\) khi \(x\ge1\).
10. **Kết luận bậc tiệm cận.** Chỉ viết \(\Theta\) khi hai cận cùng bậc.
11. **Kiểm tra điều kiện biên.** Bước nhảy phải dương để vòng lặp tiến triển; xét riêng \(n=0\) hoặc \(n=1\) nếu cần.

## 12. Những lỗi thường gặp

- **Nhân số lượt ngoài với số lượt trong lớn nhất.** Cách này thường cho cận \(O(n^2)\), nhưng quá lỏng vì số lượt trong giảm theo \(i\).
- **Dùng \(n/i\) như số lần lặp chính xác.** Số lần lặp chính xác thường là dấu sàn hoặc dấu trần.
- **Quên cộng qua mọi giá trị \(i\).** Chi phí của một lượt ngoài không phải chi phí toàn thuật toán.
- **Coi tổng điều hòa là hằng số.** \(H_n\) tăng không bị chặn và có bậc \(\Theta(\log n)\).
- **Kết luận \(\Theta(n\log n)\) chỉ từ cận trên.** Cần chứng minh thêm cận dưới.
- **Nhầm bước nhảy cộng với bước nhảy nhân.** Cập nhật \(j=j+i\) tạo cấp số cộng; cập nhật \(j=2j\) tạo cấp số nhân.
- **Cho phép bước nhảy bằng 0.** Vòng lặp có thể không bao giờ tiến tới điều kiện dừng.
- **Bỏ qua dấu của điều kiện dừng.** Điều kiện \(j<n\) và \(j\le n\) có thể tạo số lần lặp khác nhau một đơn vị.
- **Giữ kết luận khi thân vòng lặp có chi phí khác nhau.** Phải tính cả chi phí của từng lần thực hiện.
- **Áp dụng công thức tổng điều hòa khi bước nhảy không tỷ lệ với \(i\).** Nếu bước nhảy là \(i^p\), cần đánh giá tổng lũy thừa nghịch đảo tương ứng.
- **Không xác định biến nào được giữ cố định.** Trong lượt ngoài, bước nhảy \(i\) là cố định; nếu vòng trong thay đổi chính \(i\), mô hình phân tích phải khác.

## 13. Bài tập tự kiểm tra

### Bài 1: Đếm số lần lặp

Xét đoạn mã:

~~~text
for i = 1 to n:
    j = i
    while j <= n:
        work()
        j = j + i
~~~

Viết tổng số lần thực hiện thân vòng trong.

**Lời giải.** Với mỗi \(i\), biến \(j\) nhận các giá trị \(i,2i,\ldots,ki\) với \(ki\le n\). Do đó có \(\lfloor n/i\rfloor\) lần lặp. Tổng là:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor.
\]

### Bài 2: Tìm bậc tiệm cận

Dùng tổng điều hòa để chứng minh tổng ở Bài 1 có bậc \(\Theta(n\log n)\).

**Lời giải.** Cận trên:

\[
T(n)\le nH_n=O(n\log n).
\]

Vì \(n/i\ge1\), ta có \(\lfloor n/i\rfloor\ge n/(2i)\). Do đó:

\[
T(n)\ge\frac n2H_n=\Omega(n\log n).
\]

Suy ra \(T(n)=\Theta(n\log n)\).

### Bài 3: Thay đổi điểm bắt đầu

Vòng trong bắt đầu từ \(j=0\), chạy khi \(j<n\), và tăng \(j\) thêm \(i\). Số lần lặp ở lượt ngoài \(i\) là bao nhiêu?

**Lời giải.** Các giá trị là \(0,i,2i,\ldots,ki<n\). Số lần lặp là:

\[
\left\lceil\frac ni\right\rceil.
\]

Tổng vẫn có bậc \(\Theta(n\log n)\), vì:

\[
nH_n\le
\sum_{i=1}^{n}\left\lceil\frac ni\right\rceil
\le nH_n+n.
\]

### Bài 4: Bước nhảy gấp đôi

Trong mỗi lượt ngoài \(i\), vòng trong bắt đầu tại \(j=i\), sau đó nhân \(j\) với 2 cho đến khi \(j>n\). Số lần lặp của vòng trong có bậc nào?

**Lời giải.** Các giá trị là \(i,2i,4i,\ldots\). Sau \(k\) lần, giá trị là \(2^ki\). Điều kiện tiếp tục là \(2^ki\le n\), nên số lần lặp là \(\Theta(\log(n/i)+1)\). Đây là bài toán cấp số nhân, khác với bước nhảy cộng \(i\).

### Bài 5: Bước nhảy bình phương

Giả sử ở lượt ngoài \(i\), bước nhảy của vòng trong là \(i^2\), và số lần lặp có dạng \(\lfloor n/i^2\rfloor\). Chứng minh tổng có bậc \(\Theta(n)\).

**Lời giải.** Cận trên:

\[
\sum_{i=1}^{n}\left\lfloor\frac n{i^2}\right\rfloor
\le n\sum_{i=1}^{\infty}\frac1{i^2}
=O(n),
\]

vì chuỗi nghịch đảo bình phương hội tụ. Cận dưới đến từ số hạng \(i=1\), bằng \(n\), nên tổng là \(\Omega(n)\). Kết hợp hai phía, tổng là \(\Theta(n)\).

### Bài 6: Chi phí thân vòng lặp phụ thuộc chỉ số

Với vòng lặp ở Bài 1, giả sử mỗi lần chạy thân có chi phí \(i\). Viết tổng chi phí và tìm một cận tiệm cận.

**Lời giải.**

\[
T(n)=\sum_{i=1}^{n}i\left\lfloor\frac ni\right\rfloor.
\]

Mỗi số hạng không vượt quá \(n\), nên \(T(n)\le n^2\). Với \(1\le i\le n/2\), ta có \(n/i\ge2\) và:

\[
i\left\lfloor\frac ni\right\rfloor
\ge i\frac{n}{2i}
=\frac n2.
\]

Có \(\Theta(n)\) chỉ số như vậy, nên \(T(n)=\Omega(n^2)\). Kết luận:

\[
T(n)=\Theta(n^2).
\]

### Bài 7: Nhận diện lỗi phân tích

Một người phân tích cho rằng vòng ngoài chạy \(n\) lần, mỗi lần vòng trong chạy không quá \(n\) lần, nên thuật toán có thời gian \(\Theta(n^2)\). Vì sao kết luận này chưa đúng?

**Lời giải.** Lập luận đó chỉ cho cận trên \(O(n^2)\). Nó không chứng minh cận dưới \(\Omega(n^2)\), và còn bỏ qua việc số lần lặp của vòng trong phụ thuộc vào \(i\). Với bước nhảy \(j\mathrel{+}=i\), tổng chính xác là \(\sum_i\lfloor n/i\rfloor\), có bậc \(\Theta(n\log n)\).

## 14. Kết luận

Khi bước nhảy của vòng trong phụ thuộc vào chỉ số vòng ngoài, số lần lặp của mỗi lượt có thể giảm theo tỷ lệ nghịch với chỉ số đó. Với bước nhảy bằng \(i\), số lần lặp là \(\lfloor n/i\rfloor\), nên tổng số lần thực hiện thân vòng trong là:

\[
\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(nH_n)
=\Theta(n\log n).
\]

Muốn phân tích đúng, hãy cố định chỉ số ngoài, giải điều kiện dừng để đếm số lần lặp chính xác, rồi cộng qua tất cả lượt. Tổng điều hòa xuất hiện khi số lần lặp có dạng \(n/i\); các bước nhảy khác có thể tạo ra tổng lũy thừa nghịch đảo hoặc tổng hình học. Luôn kiểm tra điểm bắt đầu, điều kiện dừng, tính dương của bước nhảy và chi phí thân vòng lặp trước khi kết luận bậc thời gian.
