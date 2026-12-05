# Truy hồi phụ thuộc nhiều tham số

Không phải bài toán nào cũng được mô tả đầy đủ bằng một kích thước đầu vào duy nhất. Một thuật toán xử lý ma trận có thể phụ thuộc vào số hàng \(m\) và số cột \(n\); thuật toán trên đồ thị có thể phụ thuộc vào số đỉnh \(V\) và số cạnh \(E\); thuật toán xử lý hai chuỗi có thể phụ thuộc vào độ dài \(m\) và \(n\) của từng chuỗi. Khi đệ quy làm thay đổi các đại lượng này, hệ thức truy hồi phải giữ lại nhiều tham số.

Nếu gộp mọi tham số thành một biến quá sớm, ta có thể bỏ mất thông tin về hình dạng đầu vào, số bài toán con hoặc chi phí mỗi mức. Một cận \(O((m+n)^2)\) có thể đúng nhưng rất lỏng so với \(O(mn)\) khi hai kích thước chênh lệch lớn. Ngược lại, một kết quả chỉ đúng khi \(m=\Theta(n)\) không thể áp dụng cho mọi cặp \(m,n\).

Bài học này xây dựng cách mô hình hóa, khai triển và giải các hệ thức truy hồi nhiều tham số. Các ví dụ đi từ truy hồi giảm một chiều, cây đệ quy chia một tham số, đến truy hồi có hai nhánh giảm hai tham số. Qua đó, ta cũng thấy vì sao đệ quy thuần có thể tạo nhiều lời gọi trùng lặp, trong khi ghi nhớ kết quả hoặc quy hoạch động chỉ xử lý mỗi trạng thái một lần.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện các tham số độc lập chi phối kích thước một bài toán.
- Viết hệ thức truy hồi nhiều tham số cùng miền xác định và điều kiện cơ sở.
- Phân biệt kích thước từng chiều với một đại lượng tổng hợp như \(m+n\) hoặc \(mn\).
- Giải truy hồi bằng khai triển, tổng chi phí, quy nạp và cây đệ quy.
- Đếm số bài toán con và chi phí ở mỗi mức khi nhiều kích thước cùng thay đổi.
- Phân tích truy hồi có hai nhánh giảm các tham số khác nhau.
- Phân biệt cây lời gọi đệ quy với đồ thị trạng thái có dùng ghi nhớ kết quả.
- Chọn cách biểu diễn độ phức tạp phù hợp với miền quan hệ giữa các tham số.
- Nhận biết khi nào định lý Master một tham số không thể áp dụng trực tiếp.
- Kiểm tra điều kiện dừng, phép làm tròn và chi phí tại các trạng thái biên.

## 2. Vì sao cần nhiều tham số?

Một tham số \(n\) thường phù hợp khi mọi đầu vào được đo bằng một đại lượng kích thước chính. Nhưng có những bài toán có hai hoặc nhiều chiều quan trọng.

| Bài toán | Các tham số tự nhiên | Đại lượng chi phối |
|---|---|---|
| Duyệt ma trận | \(m\) hàng, \(n\) cột | Số ô \(mn\) |
| Xử lý khối ma trận | \(m,n,p\) | Kích thước các chiều và số phép toán |
| So sánh hai chuỗi | Độ dài \(m,n\) | Các trạng thái trên lưới \(m\times n\) |
| Duyệt đồ thị | \(V\) đỉnh, \(E\) cạnh | Số đỉnh và số cạnh |
| Tìm kiếm trong bảng hai chiều | Số hàng \(m\), số cột \(n\) | Hình dạng bảng và vị trí mục tiêu |

Nếu một thuật toán xử lý từng ô của ma trận, thời gian tự nhiên là \(\Theta(mn)\). Chỉ khi có giả thiết \(m=\Theta(n)\), ta mới có thể viết tương đương \(\Theta(n^2)\) với \(n\) đại diện cho một chiều.

### 2.1. Hai tham số không nhất thiết cùng cỡ

Xét ba đầu vào:

- Ma trận \(100\times100\): có \(10\,000\) ô.
- Ma trận \(10\times1\,000\): cũng có \(10\,000\) ô.
- Ma trận \(1\times10\,000\): cũng có \(10\,000\) ô.

Nếu thuật toán chỉ duyệt từng ô, cả ba trường hợp có cùng số phép thăm ô. Nhưng nếu thuật toán đệ quy theo chiều dài hơn, chia đôi theo từng chiều hoặc cần xử lý biên của mỗi hàng, hình dạng đầu vào có thể ảnh hưởng đến độ sâu và chi phí phụ.

Vì vậy, hãy giữ \(m,n\) riêng cho đến khi đã chứng minh quan hệ giữa chúng hoặc chứng minh rằng chỉ tích \(mn\) mới quan trọng.

### 2.2. Chọn một đại lượng tổng hợp khi cần

Đôi khi có thể đặt:

\[
N=m+n
\]

hoặc:

\[
N=mn.
\]

Đại lượng tổng hợp hữu ích khi thuật toán và chứng minh chỉ phụ thuộc vào nó. Tuy nhiên, hai cách gộp không tương đương trong mọi miền.

Ta luôn có:

\[
mn\le\frac{(m+n)^2}{4}.
\]

Do đó \(O(mn)\) suy ra \(O((m+n)^2)\). Nhưng chiều ngược lại không đúng nếu \(m,n\) có thể chênh lệch lớn. Với \(m=1,n=N-1\), ta có \(mn=\Theta(N)\), trong khi \((m+n)^2=\Theta(N^2)\).

Nếu đề bài bảo đảm \(m=\Theta(n)\), thì:

\[
mn=\Theta((m+n)^2)=\Theta(n^2).
\]

Quan hệ giữa các tham số là một phần của giả thiết, không được tự suy ra từ ký hiệu.

## 3. Định nghĩa truy hồi nhiều tham số

Một hệ thức truy hồi hai tham số mô tả chi phí \(T(m,n)\) bằng chi phí của các bài toán con có kích thước khác nhau theo từng chiều, cộng với công việc thực hiện tại trạng thái hiện tại.

Dạng tổng quát:

\[
T(m,n)
=
\sum_{r=1}^{q}T(m_r,n_r)
+f(m,n),
\]

trong đó:

- \(q\) là số lời gọi đệ quy tại trạng thái \((m,n)\).
- \((m_r,n_r)\) là kích thước bài toán con thứ \(r\).
- \(f(m,n)\) là chi phí không đệ quy tại trạng thái hiện tại.

Cần kèm theo các điều kiện cơ sở, chẳng hạn:

\[
T(0,n)=\Theta(1),\qquad
T(m,0)=\Theta(1).
\]

Các điều kiện này chỉ là ví dụ. Tùy thuật toán, cơ sở có thể là \(m\le1\), \(n\le1\), \(m+n\le c\), hoặc một miền biên khác.

### 3.1. Miền xác định

Trước khi giải, hãy nêu miền của các tham số. Thông thường:

\[
m,n\in\mathbb Z_{\ge0}.
\]

Nếu thuật toán chỉ nhận đầu vào không rỗng, có thể dùng \(m,n\ge1\) và mô tả riêng trường hợp rỗng.

Cũng cần nêu điều kiện để các lời gọi con nhỏ hơn theo một thước đo hợp lệ. Một thước đo thường dùng là:

\[
\mu(m,n)=m+n.
\]

Nếu mọi lời gọi đệ quy đều làm \(\mu\) giảm ít nhất 1 và \(\mu\ge0\), quá trình đệ quy chắc chắn kết thúc.

Trong một số thuật toán, có thể dùng \(mn\), \(\max(m,n)\), hoặc một thứ tự từ điển trên các tham số. Điều quan trọng là chứng minh mỗi lời gọi tiến gần miền cơ sở.

### 3.2. Không bỏ qua phép làm tròn

Kích thước bài toán là số nguyên, nên chia đôi thường tạo:

\[
\left\lfloor\frac m2\right\rfloor
\quad\text{và}\quad
\left\lceil\frac m2\right\rceil.
\]

Khi tìm bậc tiệm cận, hai kích thước này thường cùng bậc \(m/2\). Nhưng ở các trạng thái nhỏ, phải bảo đảm không tạo lời gọi có kích thước bằng trạng thái cũ hoặc không giảm.

Ví dụ, nếu \(m=1\), không nên gọi tiếp \(T(\lfloor m/2\rfloor,n)\) nếu thuật toán chưa định nghĩa trạng thái \(m=0\). Điều kiện cơ sở phải được kiểm tra trước khi thực hiện bước chia.

## 4. Truy hồi giảm một tham số, giữ nguyên tham số còn lại

Xét thuật toán xử lý \(m\) hàng, mỗi bước xử lý toàn bộ \(n\) cột của một hàng rồi đệ quy cho \(m-1\) hàng còn lại.

Hệ thức:

\[
T(m,n)=T(m-1,n)+\Theta(n)
\]

với:

\[
T(0,n)=\Theta(1).
\]

Khai triển:

\[
\begin{aligned}
T(m,n)
&=T(m-1,n)+\Theta(n)\\
&=T(m-2,n)+2\Theta(n)\\
&=\cdots\\
&=T(0,n)+m\Theta(n).
\end{aligned}
\]

Do đó:

\[
\boxed{T(m,n)=\Theta(mn+1)}.
\]

Với \(m,n\ge1\), có thể viết gọn:

\[
T(m,n)=\Theta(mn).
\]

### 4.1. Ví dụ mã giả

~~~text
process_rows(A, m, n):
    if m == 0:
        return

    process_one_row(A[m - 1], n)
    process_rows(A, m - 1, n)
~~~

Nếu xử lý một hàng duyệt \(n\) phần tử và thực hiện công việc hằng số trên mỗi phần tử, mỗi lời gọi ngoài phần cơ sở tốn \(\Theta(n)\). Có \(m\) lời gọi như vậy, nên tổng thời gian \(\Theta(mn)\).

### 4.2. Chứng minh bằng quy nạp

Ta chứng minh \(T(m,n)=O(mn+n)\) khi \(m,n\ge1\).

Giả sử với \(m-1\):

\[
T(m-1,n)\le c((m-1)n+n)
\]

từ một ngưỡng phù hợp. Khi đó:

\[
\begin{aligned}
T(m,n)
&\le c((m-1)n+n)+dn\\
&=cmn+dn.
\end{aligned}
\]

Chọn hằng số \(c'\) đủ lớn để hấp thụ hệ số \(d\), ta có \(T(m,n)\le c'(mn+n)\).

Cận dưới được suy ra vì mỗi trong \(m\) hàng phải thực hiện ít nhất một công việc tỷ lệ với \(n\), nên \(T(m,n)=\Omega(mn)\). Do đó \(T(m,n)=\Theta(mn)\).

Trong bài toán cụ thể, có thể viết chứng minh ngắn hơn bằng cách cộng trực tiếp chi phí các hàng. Quy nạp hữu ích khi cần chứng minh một cận tổng quát cho truy hồi.

## 5. Truy hồi chia một chiều thành hai bài toán con

Xét một thuật toán chia tập \(m\) hàng thành hai phần gần bằng nhau, xử lý đệ quy từng phần và ở mỗi lời gọi thực hiện thêm công việc tỷ lệ với \(n\).

Ta có:

\[
T(m,n)=
T\left(\left\lfloor\frac m2\right\rfloor,n\right)
+
T\left(\left\lceil\frac m2\right\rceil,n\right)
+\Theta(n)
\]

với điều kiện cơ sở:

\[
T(1,n)=\Theta(n).
\]

### 5.1. Phân tích cây đệ quy

Mỗi nút thực hiện công việc \(\Theta(n)\). Quá trình chia tiếp tục cho đến khi mỗi bài toán con chỉ còn một hàng.

- Số lá là \(m\), vì \(m\) hàng ban đầu cuối cùng được chia thành \(m\) nhóm một hàng.
- Cây nhị phân đầy đủ có \(m-1\) nút trong.
- Tổng số nút là \(2m-1\).

Do đó, tổng chi phí ở các nút trong là:

\[
\Theta((m-1)n)=\Theta(mn).
\]

Tổng chi phí ở các lá là:

\[
m\cdot\Theta(n)=\Theta(mn).
\]

Cộng hai phần:

\[
\boxed{T(m,n)=\Theta(mn)}.
\]

### 5.2. Ý nghĩa

Độ sâu cây là \(\Theta(\log m)\), nhưng không thể lấy độ sâu rồi nhân với chi phí gốc \(\Theta(n)\) để kết luận \(\Theta(n\log m)\). Số nút tăng qua các mức. Ở mức sâu hơn, có nhiều bài toán con hơn; tổng công việc của toàn mức có thể tăng.

Với truy hồi chia đôi một tham số, hãy tính cả:

- Số nút ở mỗi mức.
- Kích thước mỗi bài toán con.
- Chi phí không đệ quy tại mỗi nút.
- Chi phí của các lá.

Chỉ khi tổng chi phí mỗi mức đã được xác định mới có thể cộng theo độ sâu.

## 6. Truy hồi có hai nhánh giảm hai tham số khác nhau

Một cấu trúc phổ biến xuất hiện khi thuật toán có thể loại bỏ một phần tử từ một trong hai chuỗi hoặc hai chiều của bảng trạng thái.

Xét:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1
\]

với:

\[
T(0,n)=1,\qquad T(m,0)=1.
\]

Mỗi lời gọi không phải cơ sở tạo ra hai lời gọi con. Một lời gọi giảm \(m\), lời gọi còn lại giảm \(n\).

### 6.1. Giải chính xác bằng hệ số nhị thức

Đặt:

\[
S(m,n)=T(m,n)+1.
\]

Từ truy hồi:

\[
\begin{aligned}
S(m,n)
&=T(m,n)+1\\
&=T(m-1,n)+T(m,n-1)+2\\
&=S(m-1,n)+S(m,n-1).
\end{aligned}
\]

Điều kiện biên trở thành:

\[
S(0,n)=2,\qquad S(m,0)=2.
\]

Đây chính là quy luật Pascal cho hệ số nhị thức. Vì vậy:

\[
S(m,n)=2\binom{m+n}{m}.
\]

Suy ra:

\[
\boxed{
T(m,n)=2\binom{m+n}{m}-1
}.
\]

### 6.2. Trường hợp hai tham số bằng nhau

Nếu \(m=n\), ta có:

\[
T(n,n)=2\binom{2n}{n}-1.
\]

Hệ số nhị thức trung tâm có xấp xỉ:

\[
\binom{2n}{n}
\sim\frac{4^n}{\sqrt{\pi n}}.
\]

Do đó:

\[
T(n,n)=\Theta\left(\frac{4^n}{\sqrt n}\right).
\]

Đây là tốc độ tăng theo hàm mũ. Cây đệ quy thuần có rất nhiều nhánh và nhiều lời gọi cùng giải một trạng thái \((m,n)\).

### 6.3. Khi hai tham số chênh lệch

Công thức:

\[
\binom{m+n}{m}
\]

cho thấy độ phức tạp phụ thuộc mạnh vào cả hai tham số và quan hệ giữa chúng. Nếu \(m\) cố định còn \(n\) tăng, hệ số nhị thức tăng theo một đa thức bậc \(m\) theo \(n\). Nếu \(m\) và \(n\) cùng tỷ lệ với nhau, số lời gọi tăng theo hàm mũ.

Vì vậy, không thể chỉ ghi một kết quả cho trường hợp \(m=n\) rồi coi đó là mô tả đầy đủ cho mọi cặp \(m,n\).

## 7. Ghi nhớ kết quả và quy hoạch động

Truy hồi ở phần trước có nhiều lời gọi lặp lại cùng trạng thái. Ví dụ:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1.
\]

Cả hai nhánh có thể cùng dẫn đến trạng thái \((m-1,n-1)\), và các nhánh sâu hơn tiếp tục gặp lại nhiều trạng thái giống nhau.

Nếu không lưu kết quả, thuật toán tính lại cùng một trạng thái nhiều lần. Nếu dùng ghi nhớ (memoization), mỗi cặp \((i,j)\) chỉ được tính một lần.

### 7.1. Đếm số trạng thái

Với:

\[
0\le i\le m,\qquad 0\le j\le n,
\]

có tất cả:

\[
(m+1)(n+1)=\Theta(mn)
\]

trạng thái.

Nếu mỗi trạng thái chỉ cần công việc hằng số ngoài các lời gọi đến trạng thái nhỏ hơn, thời gian tính bằng ghi nhớ là:

\[
\boxed{T_{\mathrm{memo}}(m,n)=\Theta(mn)}.
\]

Bộ nhớ lưu bảng cũng là:

\[
\Theta(mn).
\]

### 7.2. Mã giả quy hoạch động

~~~text
for i = 0 to m:
    dp[i][0] = base_value

for j = 0 to n:
    dp[0][j] = base_value

for i = 1 to m:
    for j = 1 to n:
        dp[i][j] = dp[i - 1][j] + dp[i][j - 1] + 1
~~~

Mỗi ô được tính một lần và dùng một số phép toán hằng số. Có \(mn\) ô bên trong, nên thời gian là \(\Theta(mn)\).

### 7.3. Cây lời gọi và đồ thị trạng thái

Cần phân biệt hai cấu trúc:

- **Cây lời gọi:** mỗi lần một hàm được gọi, ta tạo một nút mới, kể cả khi kích thước bài toán trùng với lời gọi trước.
- **Đồ thị trạng thái:** mỗi trạng thái \((i,j)\) là một nút duy nhất; nhiều trạng thái có thể cùng trỏ đến nó.

Ghi nhớ kết quả biến việc tính trên cây lời gọi thành việc xử lý mỗi nút của đồ thị trạng thái một lần. Đây là lý do một thuật toán đệ quy có thể có thời gian hàm mũ, còn phiên bản quy hoạch động có thời gian đa thức.

## 8. Truy hồi đồng thời giảm cả hai tham số

Không phải truy hồi nhiều tham số nào cũng có nhiều nhánh. Một thuật toán có thể chia đồng thời cả hai chiều nhưng chỉ gọi một bài toán con.

Xét:

\[
T(m,n)=T\left(
\left\lceil\frac m2\right\rceil,
\left\lceil\frac n2\right\rceil
\right)
+\Theta(m+n)
\]

với điều kiện cơ sở khi \(m\le1\) hoặc \(n\le1\), và chi phí cơ sở tỷ lệ với chiều còn lại.

Ở mỗi mức, cả hai kích thước giảm gần một nửa. Chi phí mức \(k\) có dạng:

\[
\Theta\left(\frac m{2^k}+\frac n{2^k}\right).
\]

Cộng qua các mức:

\[
\begin{aligned}
T(m,n)
&=\Theta(m+n)
+\Theta\left(\frac{m+n}{2}\right)
+\Theta\left(\frac{m+n}{4}\right)+\cdots\\
&=\Theta(m+n),
\end{aligned}
\]

vì tổng hình học bị chặn bởi một hằng số nhân với số hạng đầu.

Độ sâu đệ quy là:

\[
\Theta(\log\min(m,n))
\]

khi cả hai chiều đủ lớn. Tuy nhiên, tổng thời gian không phải \(\Theta((m+n)\log\min(m,n))\), vì chi phí mỗi mức giảm theo cấp số nhân.

Ví dụ này minh họa một nguyên tắc: độ sâu đệ quy và tổng công việc là hai đại lượng khác nhau.

## 9. Giải truy hồi nhiều tham số bằng khai triển

Khai triển truy hồi là cách thay một công thức bằng các bước đệ quy tiếp theo cho đến khi chạm điều kiện cơ sở.

Xét:

\[
T(m,n)=T(m-1,n)+n
\]

với \(T(0,n)=c\).

Khai triển lần lượt:

\[
\begin{aligned}
T(m,n)
&=T(m-1,n)+n\\
&=T(m-2,n)+2n\\
&=T(m-3,n)+3n\\
&=\cdots\\
&=T(0,n)+mn.
\end{aligned}
\]

Do đó:

\[
T(m,n)=c+mn=\Theta(mn)
\]

khi \(m,n\ge1\).

### 9.1. Khai triển theo một tham số trước

Nếu truy hồi chỉ giảm \(m\), giữ nguyên \(n\), ta có thể xem \(n\) như một tham số cố định trong quá trình khai triển.

Sau đó mới đánh giá biểu thức thu được theo cả \(m,n\).

Cách làm này hữu ích khi một tham số đóng vai trò số bước, còn tham số khác là chi phí của mỗi bước.

### 9.2. Khi cả hai tham số cùng thay đổi

Với truy hồi:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1,
\]

không thể chỉ khai triển theo \(m\) rồi coi \(n\) không đổi, vì nhánh thứ hai cũng thay đổi \(n\). Ta cần dùng cây lời gọi, hệ số nhị thức hoặc một đại lượng đo tổng \(m+n\).

Trước khi khai triển, hãy liệt kê đầy đủ các nhánh và kiểm tra tham số nào thay đổi trong từng nhánh.

## 10. Giải bằng quy nạp nhiều tham số

Chứng minh quy nạp cho hai tham số cần xác định cách giả thiết quy nạp bao phủ các trạng thái nhỏ hơn.

Một cách thường dùng là quy nạp theo tổng:

\[
s=m+n.
\]

Giả sử muốn chứng minh:

\[
T(m,n)\le c(m+1)(n+1)
\]

cho mọi \(m,n\ge0\).

Ta kiểm tra các trạng thái cơ sở trước. Với trạng thái bên trong, giả sử:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1.
\]

Nếu giả thiết quy nạp cho hai trạng thái có tổng nhỏ hơn, ta có:

\[
T(m-1,n)\le cm(n+1)
\]

và:

\[
T(m,n-1)\le c(m+1)n.
\]

Cộng lại:

\[
T(m,n)
\le c[m(n+1)+(m+1)n]+1.
\]

Hệ số của \(mn\) ở vế phải xấp xỉ \(2c\), trong khi biểu thức mục tiêu chỉ có hệ số \(c\). Vì vậy phép thế này không khép kín với dạng giả thiết đã chọn. Điều đó phù hợp với công thức hệ số nhị thức ở phần trước: khi \(m=n\), truy hồi có tăng trưởng hàm mũ, nên không thể có cận đa thức như giả thiết ban đầu. Nếu một phép quy nạp không khép kín, cần xem lại dạng cận hoặc chọn một hàm đo khác.

### 10.1. Chọn hàm đo phù hợp

Có thể dùng:

- \(m+n\), khi mỗi nhánh giảm ít nhất một tham số.
- \(\max(m,n)\), khi các chiều giảm đồng thời.
- \(mn\), khi kích thước diện tích giảm theo mỗi nhánh.
- Một cặp thứ tự từ điển, khi một tham số có thể giữ nguyên nhưng tham số ưu tiên giảm.

Quy nạp phải dựa trên một quan hệ thứ tự không có chu trình và mọi trạng thái con phải nhỏ hơn trạng thái cha theo quan hệ đó.

### 10.2. Giả thiết quy nạp mạnh

Trong truy hồi nhiều tham số, một nhánh có thể giảm \(m\) nhưng giữ \(n\), nhánh khác giảm \(n\) nhưng giữ \(m\). Khi chứng minh, thường cần giả thiết rằng mệnh đề đúng cho mọi cặp tham số có tổng nhỏ hơn \(m+n\), thay vì chỉ cho một giá trị liền trước.

Đây là quy nạp mạnh theo tổng kích thước.

## 11. Cây đệ quy trong không gian nhiều chiều

Một cây đệ quy nhiều tham số cần ghi kích thước của từng nút theo từng chiều.

Ví dụ, nếu một bài toán kích thước \((m,n)\) được chia thành \(a\) bài toán con có kích thước xấp xỉ \((m/b,n/c)\), thì ở mức \(k\):

- Số nút có thể là \(a^k\).
- Kích thước mỗi nút xấp xỉ \((m/b^k,n/c^k)\).
- Chi phí mỗi nút phụ thuộc vào cả hai kích thước.

Nếu chi phí mỗi nút là \(\Theta(m'n')\), tổng chi phí mức \(k\) có dạng:

\[
a^k\cdot
\Theta\left(\frac{mn}{(bc)^k}\right)
=
\Theta\left(mn\left(\frac{a}{bc}\right)^k\right).
\]

Tỉ số:

\[
\frac{a}{bc}
\]

cho biết tổng công việc mỗi mức tăng, giảm hay giữ nguyên theo cấp số nhân, với giả định phép chia và số nhánh giữ đúng dạng trên.

- Nếu \(a/(bc)<1\), các mức sau giảm nhanh; mức đầu thường chi phối.
- Nếu \(a/(bc)=1\), mỗi mức có công việc cùng bậc; phải nhân với số mức.
- Nếu \(a/(bc)>1\), các mức sau tăng; lá hoặc các mức sâu có thể chi phối.

Đây là cách phân tích theo diện tích bài toán con. Nếu chi phí không tỷ lệ với tích \(m'n'\), phải thay bằng biểu thức chi phí thực tế.

## 12. Quan hệ giữa các tham số và kết luận tiệm cận

Một kết quả nhiều tham số cần nêu rõ miền mà nó đúng.

Ví dụ:

\[
T(m,n)=\Theta(mn)
\]

là phát biểu trên miền \(m,n\ge1\), nếu tồn tại các hằng số độc lập với cả \(m,n\) để chặn hai phía từ một miền đủ lớn.

Nếu chỉ chứng minh được khi \(m=\Theta(n)\), hãy ghi điều kiện đó:

\[
T(m,n)=\Theta(n^2)
\qquad\text{khi }m=\Theta(n).
\]

Không nên viết kết quả này như thể đúng với mọi \(m,n\).

### 12.1. Các miền thường gặp

| Miền đầu vào | Quan hệ có thể dùng |
|---|---|
| \(m,n\ge1\), không ràng buộc | Giữ biểu thức theo cả \(m,n\) |
| \(m=\Theta(n)\) | Có thể thay \(mn\) bằng \(\Theta(n^2)\) |
| \(m\le n\) | Có thể đơn giản hóa một số cận bằng \(m+n=\Theta(n)\) |
| \(m=1\) | Bài toán suy biến thành một chiều |
| \(n=0\) hoặc \(m=0\) | Dùng điều kiện biên đã định nghĩa |

### 12.2. Không đổi tích thành bình phương nếu thiếu giả thiết

Vì:

\[
mn\le\frac{(m+n)^2}{4},
\]

cận \(O(mn)\) chắc chắn kéo theo \(O((m+n)^2)\). Nhưng nếu \(m=1\), \(n\) lớn, hai biểu thức có bậc lần lượt là \(n\) và \(n^2\).

Khi cần mô tả chính xác chi phí, giữ \(mn\) là tốt hơn. Chỉ đổi sang bình phương khi miền đầu vào cho phép kết luận tương đương.

## 13. Định lý Master và giới hạn của cách áp dụng một tham số

Định lý Master thường xét truy hồi dạng:

\[
T(n)=aT(n/b)+f(n).
\]

Nó giả định một tham số kích thước chính, số nhánh và tỷ lệ giảm được mô tả theo tham số đó.

Với truy hồi nhiều tham số, chẳng hạn:

\[
T(m,n)=
2T(m/2,n)+f(m,n),
\]

ta có thể áp dụng một lập luận tương tự theo \(m\) nếu \(n\) được giữ cố định và \(f(m,n)\) có thể được đánh giá nhất quán theo \(m\). Nhưng không được thay \(m,n\) bằng một biến \(N\) tùy ý rồi dùng Master mà không chứng minh rằng các kích thước con và chi phí tương ứng thực sự có dạng một tham số.

Một cách an toàn là:

1. Chọn tham số đang giảm.
2. Giữ các tham số còn lại như tham số phụ.
3. Viết chi phí không đệ quy theo tất cả tham số.
4. Phân tích cây đệ quy với kích thước từng chiều.
5. Chỉ rút về định lý một tham số khi đã chứng minh được quan hệ cần thiết.

Định lý Master là công cụ hữu ích, nhưng không tự động giải mọi truy hồi có nhiều biến.

## 14. Từ truy hồi sang thuật toán quy hoạch động

Khi nhiều nhánh đệ quy dẫn đến cùng trạng thái, cần xem xét số trạng thái khác nhau thay vì số lời gọi.

Giả sử trạng thái là cặp \((i,j)\), với:

\[
0\le i\le m,\qquad0\le j\le n.
\]

Nếu mỗi trạng thái phụ thuộc vào một số trạng thái nhỏ hơn và mỗi trạng thái được tính đúng một lần, số trạng thái là:

\[
(m+1)(n+1)=\Theta(mn).
\]

Nếu chi phí xử lý một trạng thái là \(O(1)\), thời gian tổng là \(O(mn)\). Nếu mỗi trạng thái duyệt thêm \(d(i,j)\) lựa chọn, tổng thời gian phải cộng chi phí đó trên toàn bộ bảng.

Ví dụ, nếu mỗi trạng thái duyệt tối đa \(k\) lựa chọn, thời gian là:

\[
O(kmn).
\]

Nếu \(k\) là hằng số, kết quả là \(O(mn)\).

### 14.1. Tối ưu bộ nhớ

Một bảng \(m\times n\) cần \(\Theta(mn)\) ô. Nhưng nếu mỗi hàng chỉ phụ thuộc vào hàng ngay trước đó và các ô bên trái trong cùng hàng, có thể chỉ giữ hai hàng hoặc một hàng cập nhật đúng thứ tự.

Khi đó bộ nhớ có thể giảm xuống:

\[
O(n)
\]

hoặc \(O(\min(m,n))\) nếu đổi vai trò hai chiều phù hợp.

Thời gian vẫn có thể là \(\Theta(mn)\). Tối ưu bộ nhớ không tự động làm giảm số trạng thái cần tính.

## 15. Quy trình giải một truy hồi nhiều tham số

Khi gặp hệ thức có hai hoặc nhiều biến, hãy làm theo thứ tự:

1. **Định nghĩa tham số.** Mỗi biến đo một chiều hoặc một đặc trưng nào của đầu vào?
2. **Nêu miền xác định.** Các biến là số nguyên không âm, số dương hay bị ràng buộc bởi quan hệ nào?
3. **Viết điều kiện cơ sở.** Xác định đầy đủ các biên của miền.
4. **Kiểm tra tiến triển.** Chọn một thước đo như tổng tham số và chứng minh mỗi nhánh giảm.
5. **Viết từng bài toán con.** Không gộp các chiều trước khi hiểu chúng thay đổi thế nào.
6. **Xác định chi phí tại nút.** Công việc không đệ quy có thể là \(m\), \(n\), \(mn\), \(m+n\) hoặc một hàm khác.
7. **Chọn phương pháp.** Khai triển, quy nạp mạnh, cây đệ quy hoặc đếm trạng thái.
8. **Theo dõi kích thước mỗi chiều.** Ghi riêng số nút và kích thước ở từng mức.
9. **Xem xét lời gọi trùng lặp.** Nếu cùng trạng thái xuất hiện nhiều lần, phân biệt đệ quy thuần với ghi nhớ.
10. **Tìm cận trên và cận dưới.** Hai phía phải đúng trên cùng miền tham số.
11. **Rút gọn theo quan hệ đã cho.** Chỉ thay \(m\) bằng \(n\) hoặc \(mn\) bằng \(n^2\) khi giả thiết cho phép.
12. **Kiểm tra các trường hợp suy biến.** Xét \(m=0\), \(n=0\), một chiều bằng 1 hoặc hai chiều chênh lệch lớn.

## 16. Những lỗi thường gặp

- **Gộp hai tham số thành một quá sớm.** Có thể làm mất ảnh hưởng của hình dạng đầu vào.
- **Dùng \(n\) cho cả hai chiều mà không nêu giả thiết.** Chỉ hợp lệ khi hai chiều có quan hệ phù hợp.
- **Quên điều kiện cơ sở trên một chiều.** Truy hồi có thể không được định nghĩa ở biên.
- **Không chứng minh đệ quy kết thúc.** Cần một thước đo giảm qua mỗi lời gọi.
- **Chỉ đếm độ sâu cây.** Tổng công việc còn phụ thuộc số nút mỗi mức và chi phí mỗi nút.
- **Coi mọi lời gọi con là trạng thái khác nhau.** Đệ quy thuần có thể tính lại một trạng thái nhiều lần.
- **Dùng số trạng thái để suy ra thời gian mà bỏ qua chi phí mỗi trạng thái.** Mỗi trạng thái có thể phải duyệt nhiều lựa chọn.
- **Áp dụng Master một tham số trực tiếp.** Cần chứng minh các kích thước và chi phí có thể quy về một tham số.
- **Bỏ qua dấu sàn và dấu trần ở biên.** Phép chia nguyên có thể làm một nhánh không giảm nếu không xử lý cơ sở đúng.
- **Chứng minh cận chỉ trên đường \(m=n\).** Kết luận đó không tự động đúng trên toàn miền \(m,n\).
- **Nhầm thời gian với bộ nhớ.** Bảng trạng thái có thể cần \(O(mn)\) bộ nhớ, nhưng có thể tối ưu xuống \(O(\min(m,n))\) trong một số truy hồi.
- **Không nói rõ trường hợp đầu vào.** Cận tốt nhất, xấu nhất và kỳ vọng có thể khác nhau theo từng tham số.

## 17. Bài tập tự kiểm tra

### Bài 1: Truy hồi giảm một chiều

Cho:

\[
T(m,n)=T(m-1,n)+n,\qquad T(0,n)=1.
\]

Tìm bậc tiệm cận theo cả hai tham số.

**Lời giải.** Khai triển \(m\) lần:

\[
T(m,n)=1+mn.
\]

Với \(m,n\ge1\):

\[
T(m,n)=\Theta(mn).
\]

### Bài 2: Chia một chiều thành hai phần

Cho:

\[
T(m,n)=
T(\lfloor m/2\rfloor,n)
+
T(\lceil m/2\rceil,n)
+n
\]

và \(T(1,n)=\Theta(n)\). Tìm bậc tiệm cận.

**Lời giải.** Cây đệ quy có \(m\) lá, mỗi lá xử lý một hàng với chi phí \(\Theta(n)\). Cây nhị phân có \(m-1\) nút trong, mỗi nút cũng có chi phí \(\Theta(n)\). Tổng số nút là \(2m-1\), nên:

\[
T(m,n)=\Theta(mn).
\]

### Bài 3: Truy hồi hai nhánh

Cho:

\[
T(m,n)=T(m-1,n)+T(m,n-1)+1
\]

với \(T(0,n)=T(m,0)=1\). Viết công thức chính xác cho \(T(m,n)\).

**Lời giải.** Đặt \(S(m,n)=T(m,n)+1\). Khi đó:

\[
S(m,n)=S(m-1,n)+S(m,n-1)
\]

và các giá trị biên bằng 2. Theo quy luật Pascal:

\[
S(m,n)=2\binom{m+n}{m}.
\]

Suy ra:

\[
T(m,n)=2\binom{m+n}{m}-1.
\]

### Bài 4: Ghi nhớ trạng thái

Với truy hồi ở Bài 3, nếu dùng bảng ghi nhớ và mỗi cặp \((i,j)\) chỉ tính một lần, có bao nhiêu trạng thái và thời gian là bao nhiêu?

**Lời giải.** Các trạng thái có \(0\le i\le m\) và \(0\le j\le n\), nên có:

\[
(m+1)(n+1)=\Theta(mn)
\]

trạng thái. Mỗi trạng thái làm công việc hằng số ngoài hai lần tra cứu trạng thái con, nên thời gian là \(\Theta(mn)\) và bộ nhớ là \(\Theta(mn)\).

### Bài 5: Quan hệ giữa hai tham số

Một thuật toán có thời gian \(\Theta(mn)\). Có thể viết \(\Theta(n^2)\) không?

**Lời giải.** Chỉ khi có giả thiết như \(m=\Theta(n)\). Nếu \(m=1\), thời gian là \(\Theta(n)\), không phải \(\Theta(n^2)\). Vì vậy phải giữ hai tham số hoặc nêu rõ quan hệ giữa chúng.

### Bài 6: Chi phí mỗi mức

Một truy hồi có một bài toán con với kích thước gần \((m/2,n/2)\), và chi phí tại mỗi nút là \(\Theta(m+n)\). Giải thích vì sao tổng thời gian là \(\Theta(m+n)\).

**Lời giải.** Ở mức \(k\), chi phí là \(\Theta((m+n)/2^k)\). Tổng qua các mức là một tổng hình học:

\[
(m+n)\left(1+\frac12+\frac14+\cdots\right)
=\Theta(m+n).
\]

### Bài 7: Chọn thước đo kết thúc

Với truy hồi có hai nhánh \((m-1,n)\) và \((m,n-1)\), thước đo nào chứng minh quá trình kết thúc?

**Lời giải.** Chọn \(\mu(m,n)=m+n\). Mỗi nhánh giảm tổng tham số đúng 1. Vì tổng không âm, sau hữu hạn bước mọi nhánh sẽ chạm biên \(m=0\) hoặc \(n=0\).

## 18. Kết luận

Truy hồi nhiều tham số cần giữ rõ từng chiều của đầu vào, vì mỗi lời gọi con có thể thay đổi các tham số theo những cách khác nhau. Một hệ thức đầy đủ phải có miền xác định, điều kiện cơ sở, chi phí tại trạng thái hiện tại và quy tắc tạo các trạng thái con. Có thể giải bằng khai triển, quy nạp mạnh, cây đệ quy hoặc đếm số trạng thái, tùy cấu trúc phụ thuộc.

Các ví dụ cho thấy truy hồi giảm một chiều có thể tạo chi phí \(\Theta(mn)\); chia một tham số thành hai phần cần đếm số nút ở từng mức; còn truy hồi hai nhánh giảm hai tham số có thể tạo số lời gọi hàm mũ nếu tính lại trạng thái. Ghi nhớ kết quả hoặc quy hoạch động có thể giảm công việc xuống số trạng thái khác nhau, thường là \(\Theta(mn)\) trong bảng hai chiều.

Khi kết luận, hãy nêu rõ miền quan hệ giữa các tham số. Chỉ rút gọn \(\Theta(mn)\) thành \(\Theta(n^2)\) khi đã có giả thiết \(m=\Theta(n)\), và luôn phân biệt số lời gọi, số trạng thái, tổng công việc, độ sâu đệ quy và bộ nhớ lưu trạng thái.
