# Định nghĩa Θ và điều kiện có cận chặt

Ký hiệu \(\Theta\) dùng để mô tả **tốc độ tăng trưởng chặt** của một hàm khi kích thước đầu vào đủ lớn. Khi nói \(f(n)=\Theta(g(n))\), ta khẳng định \(f(n)\) vừa bị chặn trên vừa bị chặn dưới bởi các bội hằng số dương của \(g(n)\), kể từ một ngưỡng đầu vào nào đó.

Trong phân tích thuật toán, điều này cho phép kết luận một hàm thời gian hoặc bộ nhớ có cùng bậc tăng trưởng với một hàm chuẩn như \(n\), \(n\log n\) hay \(n^2\). Muốn dùng \(\Theta\) chính xác, cần chứng minh cả hai phía của bất đẳng thức và nêu rõ hàm chi phí đang xét, chẳng hạn thời gian trường hợp xấu nhất hay thời gian kỳ vọng.

## 1. Định nghĩa hình thức của Θ

Cho hai hàm \(f(n)\) và \(g(n)\) không âm từ một ngưỡng đủ lớn trở đi, trong đó \(g(n)>0\) khi \(n\) đủ lớn. Ta nói:

\[
f(n)=\Theta(g(n))
\]

nếu tồn tại ba hằng số dương \(c_1,c_2,n_0\) sao cho với mọi \(n\ge n_0\):

\[
\boxed{0\le c_1g(n)\le f(n)\le c_2g(n)}
\]

Trong đó:

- \(c_1>0\) là hằng số tạo cận dưới.
- \(c_2>0\) là hằng số tạo cận trên.
- \(n_0\) là ngưỡng từ đó hai bất đẳng thức phải đúng với mọi kích thước đầu vào.

Ba hằng số này không được thay đổi theo \(n\). Chúng có thể phụ thuộc vào thuật toán, mô hình tính toán hoặc các tham số cố định của bài toán, nhưng sau khi đã chọn thì phải giữ nguyên khi \(n\) tăng.

Có thể hình dung \(f(n)\) nằm giữa hai đường \(c_1g(n)\) và \(c_2g(n)\) kể từ \(n_0\). Hai đường có thể cách nhau bởi một hệ số hằng số, nhưng chúng tăng cùng bậc.

Điều kiện cốt lõi của cận chặt là:

\[
c_1g(n)\le f(n)\le c_2g(n)\qquad(n\ge n_0).
\]

Cả cận dưới và cận trên đều phải đúng sau cùng một ngưỡng đủ lớn.

Định nghĩa chỉ quan tâm hành vi khi \(n\) đủ lớn. Giá trị của hàm tại một số hữu hạn kích thước nhỏ không làm thay đổi kết luận \(\Theta\), miễn là các điều kiện vẫn đúng từ một ngưỡng nào đó trở đi.

## 2. Ví dụ chứng minh một hàm thuộc Θ

Xét:

\[
f(n)=3n^2+5n+7.
\]

Ta muốn chứng minh \(f(n)=\Theta(n^2)\). Theo định nghĩa, cần tìm \(c_1,c_2,n_0>0\) sao cho:

\[
c_1n^2\le3n^2+5n+7\le c_2n^2
\]

với mọi \(n\ge n_0\).

**Cận dưới:** vì \(5n+7\ge0\) với \(n\ge1\), nên:

\[
3n^2\le3n^2+5n+7.
\]

Có thể chọn \(c_1=3\).

**Cận trên:** với \(n\ge1\), ta có \(n\le n^2\) và \(1\le n^2\). Do đó:

\[
\begin{aligned}
3n^2+5n+7
&\le3n^2+5n^2+7n^2\\
&=15n^2.
\end{aligned}
\]

Có thể chọn \(c_2=15\).

Chọn \(n_0=1\), ta có:

\[
3n^2\le f(n)\le15n^2
\qquad\text{với mọi }n\ge1.
\]

Vậy:

\[
\boxed{3n^2+5n+7=\Theta(n^2)}.
\]

Các hằng số \(3\) và \(15\) không phải lựa chọn duy nhất. Chỉ cần tìm được một bộ hằng số dương và một ngưỡng thỏa mãn định nghĩa là đủ chứng minh.

### Ví dụ với hàm có logarit

Xét:

\[
f(n)=n\log_2 n+4n.
\]

Với \(n\ge2\), \(\log_2 n\ge1\), nên:

\[
n\log_2 n
\le f(n)
\le n\log_2 n+4n\log_2 n
=5n\log_2 n.
\]

Ta có thể chọn \(c_1=1\), \(c_2=5\), \(n_0=2\). Do đó:

\[
\boxed{n\log_2 n+4n=\Theta(n\log n)}.
\]

Cơ số của logarit không ảnh hưởng đến lớp \(\Theta\) khi cơ số là hằng số lớn hơn 1.

## 3. Θ liên hệ với O và Ω như thế nào?

Ba ký hiệu thường được dùng cùng nhau:

- \(O(g(n))\): cận trên tiệm cận. Tồn tại \(c>0,n_0\) sao cho \(f(n)\le cg(n)\) với mọi \(n\ge n_0\).
- \(\Omega(g(n))\): cận dưới tiệm cận. Tồn tại \(c>0,n_0\) sao cho \(f(n)\ge cg(n)\) với mọi \(n\ge n_0\).
- \(\Theta(g(n))\): cận chặt tiệm cận. Đồng thời tồn tại cận trên và cận dưới như định nghĩa ở phần 1.

Vì vậy, với các hàm không âm thỏa điều kiện xác định:

\[
\boxed{f(n)=\Theta(g(n))
\iff
f(n)=O(g(n))\ \text{và}\ f(n)=\Omega(g(n))}
\]

**O(g(n)) — cận trên:**

\[
f(n)\le c_2g(n).
\]

Hàm \(f\) không tăng nhanh hơn \(g\) quá một hệ số hằng số.

**Ω(g(n)) — cận dưới:**

\[
f(n)\ge c_1g(n).
\]

Hàm \(f\) tăng ít nhất theo cận dưới đã chọn.

**Θ(g(n)) — cận chặt:**

\[
c_1g(n)\le f(n)\le c_2g(n).
\]

Hai hàm có cùng tốc độ tăng trưởng tiệm cận.

Ví dụ, \(n^2+3n\) thuộc \(O(n^2)\), \(\Omega(n^2)\) và do đó thuộc \(\Theta(n^2)\). Chỉ chứng minh \(O(n^2)\) chưa đủ để kết luận \(\Theta(n^2)\), bởi một hàm tăng chậm hơn như \(n\) cũng thuộc \(O(n^2)\).

## 4. Θ không có nghĩa là hai hàm bằng nhau

Khi viết \(f(n)=\Theta(g(n))\), dấu bằng biểu thị quan hệ cùng bậc tăng trưởng, không phải bằng nhau tại từng giá trị \(n\).

Ví dụ:

\[
3n^2+5n+7=\Theta(n^2)
\]

không có nghĩa \(3n^2+5n+7=n^2\). Nó có nghĩa tồn tại các hằng số dương để kẹp hàm thứ nhất giữa hai bội của \(n^2\) khi \(n\) đủ lớn.

Một hàm có thể thuộc nhiều biểu thức đại diện cùng lớp \(\Theta\). Chẳng hạn:

\[
n^2=\Theta(5n^2),\qquad
n^2=\Theta(n^2+n).
\]

Các biểu thức này chỉ khác nhau bởi những thành phần không làm thay đổi tốc độ tăng trưởng tiệm cận.

Ngược lại, không thể bỏ một thành phần có bậc lớn hơn khi nó làm thay đổi tốc độ tăng. Ví dụ:

\[
n^3+n^2=\Theta(n^3),
\]

nhưng không thuộc \(\Theta(n^2)\), vì tỷ số \((n^3+n^2)/n^2=n+1\) không bị chặn trên bởi một hằng số.

## 5. Cách chứng minh cận chặt trong thực hành

Khi muốn chứng minh \(f(n)=\Theta(g(n))\), có thể làm theo trình tự:

1. **Xác định miền và tính không âm.** Nêu rõ \(n\) là số nguyên dương, số phần tử hay kích thước khác; bảo đảm \(g(n)>0\) từ một ngưỡng nào đó.
2. **Đề xuất hàm chuẩn \(g(n)\).** Dựa vào các thành phần chi phối như \(n\), \(n\log n\), \(n^2\), \(2^n\).
3. **Chứng minh cận trên.** Tìm \(c_2,n_0\) để \(f(n)\le c_2g(n)\).
4. **Chứng minh cận dưới.** Tìm \(c_1,n_0\) để \(f(n)\ge c_1g(n)\).
5. **Chọn ngưỡng chung.** Nếu hai phía dùng hai ngưỡng khác nhau, lấy ngưỡng lớn hơn trong hai giá trị đó.
6. **Kết luận bằng định nghĩa.** Nêu rõ các hằng số và ngưỡng đã chọn.

Không nhất thiết phải tìm hằng số nhỏ nhất hoặc ngưỡng nhỏ nhất. Một bộ giá trị đơn giản, đúng với mọi \(n\) từ một ngưỡng trở đi là đủ.

### Dùng giới hạn để hỗ trợ chứng minh

Với các hàm dương, nếu giới hạn:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=L
\]

tồn tại và \(0<L<\infty\), thì:

\[
f(n)=\Theta(g(n)).
\]

Lý do là tỷ số cuối cùng nằm giữa hai hằng số dương, chẳng hạn \(L/2\) và \(3L/2\), khi \(n\) đủ lớn.

Ví dụ:

\[
\lim_{n\to\infty}
\frac{3n^2+5n+7}{n^2}
=3.
\]

Giới hạn dương và hữu hạn, do đó \(3n^2+5n+7=\Theta(n^2)\).

Nếu giới hạn bằng 0, điều đó có thể cho thấy \(f\) tăng chậm hơn \(g\); nếu giới hạn là vô cực, \(f\) tăng nhanh hơn \(g\). Tuy nhiên, khi giới hạn không tồn tại, chưa thể kết luận hai hàm không cùng bậc; cần quay lại định nghĩa và kiểm tra trực tiếp.

## 6. Áp dụng Θ khi đếm thao tác của thuật toán

Ký hiệu \(\Theta\) thường được dùng sau khi ta đã xây dựng hàm chi phí cho một thuật toán. Phải nói rõ hàm đó biểu diễn thời gian trường hợp xấu nhất, tốt nhất, trung bình hay một đại lượng khác.

### Ví dụ: hai vòng lặp có số lần lặp phụ thuộc nhau

Xét đoạn mã:

~~~python
count = 0
for i in range(1, n + 1):
    for j in range(1, i + 1):
        count += 1
~~~

Với mỗi \(i\), vòng trong chạy \(i\) lần. Tổng số lần thực hiện câu lệnh là:

\[
T(n)=1+2+\cdots+n
=\frac{n(n+1)}{2}.
\]

Với \(n\ge1\):

\[
\frac12n^2
\le\frac{n(n+1)}2
\le n^2.
\]

Chọn \(c_1=1/2\), \(c_2=1\), \(n_0=1\), ta kết luận:

\[
\boxed{T(n)=\Theta(n^2)}.
\]

Ví dụ này cũng cho thấy không thể chỉ nhìn thấy hai vòng lặp lồng nhau rồi kết luận máy móc. Cần đếm số lần lặp thực tế của vòng trong. Nếu vòng trong luôn chạy \(n\) lần, tổng số lần có thể là \(n^2\); nếu nó chạy từ 1 đến \(i\), tổng là \(n(n+1)/2\), vẫn thuộc \(\Theta(n^2)\).

### Ví dụ: một vòng lặp chia đôi

~~~python
steps = 0
while n > 1:
    n //= 2
    steps += 1
~~~

Nếu \(n\) ban đầu là số nguyên dương và mỗi bước lấy phần nguyên sau khi chia 2, số vòng lặp là \(\lfloor\log_2 n\rfloor\). Vì vậy, với kích thước đầu vào tăng:

\[
T(n)=\Theta(\log n).
\]

Để có cận chặt, ta cần cả hai phía: số lần chia đôi không vượt quá một hằng số nhân với \(\log n\), đồng thời phải cần ít nhất một hằng số nhân với \(\log n\) bước để đưa một số lớn về 1.

## 7. Phải gắn Θ với trường hợp phân tích nào?

Một thuật toán có thể có các hàm chi phí khác nhau tùy đầu vào. Vì vậy, nói “thuật toán có \(\Theta(n^2)\)” mà không xác định trường hợp phân tích có thể gây hiểu nhầm.

Ví dụ, Insertion Sort có:

- Trường hợp tốt nhất trên dãy đã sắp xếp: \(\Theta(n)\) phép so sánh.
- Trường hợp xấu nhất trên dãy giảm dần với các khóa phân biệt: \(\Theta(n^2)\) phép so sánh.

Cả hai kết luận đều đúng, nhưng đang mô tả hai hàm chi phí khác nhau. Nếu \(T_{\mathrm{worst}}(n)\) là số phép so sánh lớn nhất trên mọi đầu vào kích thước \(n\), thì:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

Nếu \(T_{\mathrm{best}}(n)\) là số phép so sánh ít nhất trên các đầu vào kích thước \(n\), thì:

\[
T_{\mathrm{best}}(n)=\Theta(n).
\]

Đối với thuật toán ngẫu nhiên, có thể có kết luận \(\Theta(n\log n)\) cho số phép so sánh kỳ vọng, trong khi cận xấu nhất vẫn là \(\Theta(n^2)\). Khi công bố kết quả, phải nêu rõ đang xét kỳ vọng, trường hợp xấu nhất hay một đại lượng khác.

## 8. Không phải mọi hàm đều có một cận Θ đơn giản đã đoán trước

Xét hàm:

\[
f(n)=
\begin{cases}
n^2,& n\text{ chẵn},\\
n,& n\text{ lẻ}.
\end{cases}
\]

Ta có \(f(n)\le n^2\) với mọi \(n\ge1\), nên \(f(n)=O(n^2)\). Nhưng không tồn tại \(c_1>0\) sao cho \(c_1n^2\le f(n)\) với mọi \(n\) đủ lớn, vì tại các số lẻ, \(f(n)=n\) và tỷ số \(f(n)/n^2=1/n\) tiến về 0.

Do đó:

\[
f(n)\ne\Theta(n^2).
\]

Hàm này cũng không thuộc \(\Theta(n)\), vì ở các số chẵn, tỷ số \(f(n)/n=n\) không bị chặn trên bởi một hằng số.

Ví dụ này nhắc ta rằng cận chặt phải đúng cho **mọi** kích thước \(n\) từ một ngưỡng trở đi, không chỉ đúng trên một dãy con hoặc một số kích thước được chọn.

## 9. Các quy tắc suy luận thường dùng

Khi các hàm không âm và điều kiện xác định phù hợp, một số quy tắc giúp rút gọn chứng minh:

- **Nhân với hằng số dương:** nếu \(f(n)=\Theta(g(n))\) và \(a>0\) là hằng số, thì \(af(n)=\Theta(g(n))\).
- **Cộng thành phần bậc thấp hơn:** nếu \(f(n)=\Theta(g(n))\) và \(h(n)=O(g(n))\), thì \(f(n)+h(n)=\Theta(g(n))\).
- **Tổng hai hàm không âm:** \(f(n)+h(n)=\Theta(\max\{f(n),h(n)\})\).
- **Tích:** nếu \(f(n)=\Theta(g(n))\) và \(h(n)=\Theta(k(n))\), với các hàm không âm, thì \(f(n)h(n)=\Theta(g(n)k(n))\).

Ví dụ:

\[
5n^3+2n^2+100n=\Theta(n^3),
\]

vì thành phần \(n^3\) chi phối các thành phần bậc thấp hơn khi \(n\) đủ lớn.

Các quy tắc này giúp rút gọn biểu thức, nhưng cần kiểm tra điều kiện không âm và các hàm được so sánh có dương từ một ngưỡng nào đó. Nếu có phép trừ hoặc triệt tiêu giữa các thành phần, không nên áp dụng quy tắc tổng một cách máy móc.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chứng minh \(f(n)=O(g(n))\) là đủ để kết luận \(f(n)=\Theta(g(n))\). | Còn phải chứng minh cận dưới \(\Omega(g(n))\). |
| \(f(n)=\Theta(g(n))\) nghĩa là hai hàm bằng nhau. | Chúng chỉ bị kẹp giữa các bội hằng số dương của nhau từ một ngưỡng trở đi. |
| Hằng số \(c_1,c_2\) có thể phụ thuộc vào \(n\). | Chúng phải cố định, không thay đổi khi \(n\) tăng. |
| Cận phải đúng từ \(n=1\). | Chỉ cần đúng với mọi \(n\ge n_0\) cho một ngưỡng phù hợp. |
| Cận chặt luôn mô tả trường hợp xấu nhất. | \(\Theta\) có thể mô tả tốt nhất, trung bình, kỳ vọng hoặc trường hợp xấu nhất tùy hàm chi phí được định nghĩa. |
| \(\Theta(n^2)\) chứng minh thuật toán là tối ưu. | Nó chỉ mô tả tốc độ tăng của hàm chi phí đang xét; tối ưu cần so sánh với cận dưới của bài toán trong cùng mô hình. |
| Bỏ mọi thành phần ngoài số hạng bậc cao nhất mà không kiểm tra. | Cần bảo đảm các thành phần bị bỏ qua không triệt tiêu hoặc làm thay đổi cận trong miền đang xét. |

## 11. Mẫu trình bày một chứng minh Θ

Khi viết lời giải, có thể dùng cấu trúc ngắn sau:

**Mục tiêu:** Chứng minh \(f(n)=\Theta(g(n))\).

**Cận dưới:** Chỉ ra rằng với \(n\ge n_1\):

\[
f(n)\ge c_1g(n)
\]

với \(c_1>0\).

**Cận trên:** Chỉ ra rằng với \(n\ge n_2\):

\[
f(n)\le c_2g(n)
\]

với \(c_2>0\).

**Chọn ngưỡng chung:**

\[
n_0=\max(n_1,n_2).
\]

Khi đó, với mọi \(n\ge n_0\):

\[
c_1g(n)\le f(n)\le c_2g(n).
\]

Theo định nghĩa, \(f(n)=\Theta(g(n))\).

Khi phân tích một thuật toán, trước tiên hãy xác định hàm chi phí và trường hợp cần xét. Sau đó tìm một hàm chuẩn để mô tả tốc độ tăng, chứng minh cả cận trên lẫn cận dưới và ghi rõ các hằng số cùng ngưỡng áp dụng. Đó là cách sử dụng \(\Theta\) như một cận chặt có căn cứ toán học, thay vì chỉ chọn một ký hiệu dựa trên trực giác.
