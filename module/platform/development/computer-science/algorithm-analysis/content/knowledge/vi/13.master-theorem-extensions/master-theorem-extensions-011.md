# Định lý Akra–Bazzi cho một số truy hồi chia không đều

Khi một thuật toán chia bài toán thành các bài toán con có kích thước khác nhau, định lý Master dạng cơ bản thường không áp dụng trực tiếp. Ví dụ, một thuật toán có thể xử lý một phần ba dữ liệu ở nhánh thứ nhất và hai phần ba dữ liệu ở nhánh thứ hai. Kích thước hai bài toán con không bằng nhau, dù tổng kích thước vẫn tỷ lệ với kích thước đầu vào.

Định lý Akra–Bazzi mở rộng cách phân tích này. Nó xử lý một số truy hồi có nhiều bài toán con với tỷ lệ kích thước khác nhau, bằng cách tìm một số mũ \(p\) từ phương trình đặc trưng và cộng chi phí ngoài đệ quy thông qua một tích phân.

Bài học trình bày dạng truy hồi, điều kiện áp dụng, cách tìm \(p\), công thức Akra–Bazzi và các ví dụ tính chi tiết. Ta cũng sẽ thấy định lý Master là trường hợp đặc biệt của Akra–Bazzi khi mọi bài toán con có cùng tỷ lệ kích thước.

## 1. Vì sao cần định lý Akra–Bazzi?

Định lý Master cơ bản thường xét truy hồi:

\[
T(n)=aT(n/b)+g(n),
\]

trong đó có \(a\) bài toán con, mỗi bài toán có kích thước bằng \(n/b\). Các bài toán con có cùng kích thước.

Trong thực tế, thuật toán có thể chia dữ liệu không đều:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Nhánh thứ nhất xử lý khoảng một phần ba dữ liệu, nhánh thứ hai xử lý khoảng hai phần ba. Định lý Master dạng cơ bản không khớp trực tiếp vì hai tỷ lệ giảm khác nhau.

Một ví dụ khác:

\[
T(n)=T(n/2)+T(n/4)+1.
\]

Thuật toán gọi hai bài toán con có kích thước lần lượt bằng một nửa và một phần tư đầu vào. Không thể gộp chúng thành \(aT(n/b)\) với một giá trị \(b\) duy nhất.

Akra–Bazzi được thiết kế để phân tích các truy hồi chia để trị có dạng không đều như vậy.

## 2. Dạng truy hồi Akra–Bazzi

Một dạng thường dùng của truy hồi là:

\[
\boxed{
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x)
}
\]

Trong đó:

- \(k\) là số loại bài toán con.
- \(a_i>0\) là hệ số cho biết số lần xuất hiện hoặc trọng số của loại bài toán con thứ \(i\).
- \(0<b_i<1\) là tỷ lệ kích thước của bài toán con thứ \(i\).
- \(h_i(x)\) là phần sai lệch nhỏ so với kích thước tỷ lệ \(b_i x\).
- \(g(x)\) là chi phí ngoài đệ quy tại lời gọi hiện tại.

Nếu mỗi nhánh chỉ xuất hiện một lần, ta thường có \(a_i=1\). Nếu có hai bài toán con cùng kích thước \(x/3\), có thể gộp chúng thành một hạng với hệ số \(a_i=2\).

### 2.1. Điều kiện và giả định thường dùng

Một phiên bản chuẩn của định lý có các giả định sau:

1. Các hệ số \(a_i\) là hằng số dương và các tỷ lệ \(b_i\) nằm trong khoảng \((0,1)\).
2. Các bài toán con nhỏ dần khi \(x\) tăng đủ lớn.
3. Sai lệch kích thước thỏa điều kiện nhỏ, thường được viết:
   \[
   h_i(x)=O\left(\frac{x}{\log^2 x}\right).
   \]
4. Chi phí ngoài đệ quy \(g(x)\) không âm, đủ đều và bị chặn bởi một hàm tăng không quá đa thức. Một giả thiết trơn thường dùng là:
   \[
   |g'(x)|=O\left(\frac{g(x)}{x}\right).
   \]
5. Truy hồi có điều kiện cơ sở hữu hạn và chi phí cơ sở bị chặn.

Các phát biểu trong tài liệu khác nhau có thể dùng những phiên bản điều kiện kỹ thuật hơi khác nhau. Khi áp dụng định lý, cần đối chiếu giả định của phiên bản đang học với truy hồi cụ thể.

Trong nhiều bài toán thuật toán, ta dùng dạng đơn giản hơn:

\[
T(n)=\sum_{i=1}^{k}a_iT(b_i n)+g(n),
\]

tức \(h_i(n)=0\). Với kích thước nguyên, floor hoặc ceiling thường tạo sai lệch bị chặn \(O(1)\), thuộc lớp sai lệch nhỏ nói trên khi \(n\) đủ lớn và các điều kiện còn lại được thỏa mãn.

### 2.2. Ý nghĩa của từng thành phần

Ví dụ:

\[
T(n)=2T(n/3)+T(2n/3)+n.
\]

Có thể viết theo dạng tổng:

\[
T(n)=2T\left(\frac n3\right)
+1\cdot T\left(\frac{2n}{3}\right)+n.
\]

Các tham số là:

| Loại bài toán con | \(a_i\) | \(b_i\) |
|---|---:|---:|
| Kích thước \(n/3\) | 2 | \(1/3\) |
| Kích thước \(2n/3\) | 1 | \(2/3\) |

Chi phí tại nút hiện tại là \(g(n)=n\).

Việc viết rõ \(a_i\), \(b_i\) giúp tránh nhầm số lượng bài toán con với tỷ lệ kích thước của chúng.

## 3. Tìm số mũ p bằng phương trình đặc trưng

Bước trung tâm của Akra–Bazzi là tìm nghiệm thực \(p\) của phương trình:

\[
\boxed{
\sum_{i=1}^{k}a_i b_i^p=1
}
\]

Ta gọi đây là phương trình xác định số mũ Akra–Bazzi.

### 3.1. Vì sao phương trình có nghiệm duy nhất?

Đặt:

\[
\Phi(p)=\sum_{i=1}^{k}a_i b_i^p.
\]

Vì \(0<b_i<1\), mỗi hàm \(b_i^p\) giảm nghiêm ngặt theo \(p\). Do \(a_i>0\), tổng \(\Phi(p)\) cũng liên tục và giảm nghiêm ngặt.

Ngoài ra:

- Khi \(p\to+\infty\), \(b_i^p\to0\), nên \(\Phi(p)\to0\).
- Khi \(p\to-\infty\), \(b_i^p\to+\infty\), nên \(\Phi(p)\to+\infty\).

Vì vậy phương trình \(\Phi(p)=1\) có đúng một nghiệm thực.

Trong nhiều truy hồi thuật toán, tổng các hệ số \(a_i\) lớn hơn 1, nên \(\Phi(0)=\sum a_i>1\) và nghiệm \(p\) dương. Nghiệm không nhất thiết là số nguyên.

### 3.2. Vai trò của p

Số mũ \(p\) mô tả mức tăng trưởng do cấu trúc phân nhánh và tỷ lệ kích thước bài toán con tạo ra.

Nó không được chọn bằng cách nhìn vào chi phí \(g(n)\). Ta tìm \(p\) chỉ từ các hệ số \(a_i\) và tỷ lệ \(b_i\):

\[
\sum a_i b_i^p=1.
\]

Sau đó mới kết hợp \(p\) với \(g(n)\) trong công thức tích phân để xác định chi phí tổng thể.

### 3.3. Cách tìm p khi không có nghiệm đóng

Một số phương trình có nghiệm dễ nhận ra, chẳng hạn \(p=1\). Những phương trình khác không có nghiệm biểu diễn đơn giản bằng căn hoặc logarit.

Ta có thể giải số bằng chia đôi:

1. Xác định hai giá trị \(p_{\text{low}}\), \(p_{\text{high}}\) sao cho \(\Phi(p_{\text{low}})>1\) và \(\Phi(p_{\text{high}})<1\).
2. Tính trung điểm \(p_{\text{mid}}\).
3. Nếu \(\Phi(p_{\text{mid}})>1\), tăng cận dưới lên \(p_{\text{mid}}\); nếu nhỏ hơn 1, giảm cận trên xuống \(p_{\text{mid}}\).
4. Lặp lại cho đến khi đạt độ chính xác cần thiết.

Vì \(\Phi\) giảm nghiêm ngặt, phương pháp chia đôi hội tụ đến nghiệm duy nhất.

## 4. Công thức Akra–Bazzi

Sau khi tìm được \(p\) từ:

\[
\sum_{i=1}^{k}a_i b_i^p=1,
\]

định lý Akra–Bazzi cho:

\[
\boxed{
T(n)=\Theta\left(
n^p\left(
1+\int_1^n\frac{g(u)}{u^{p+1}}\,du
\right)
\right)
}
\]

Công thức được áp dụng khi truy hồi và các hàm thỏa các điều kiện của định lý.

Ta có thể tách thành hai phần:

- \(n^p\): thành phần tăng trưởng gắn với cấu trúc phân nhánh.
- \(\displaystyle 1+\int_1^n \frac{g(u)}{u^{p+1}}du\): phần tích lũy chi phí ngoài đệ quy qua các mức kích thước.

Số hạng 1 bảo đảm biểu thức vẫn có ý nghĩa khi tích phân bị chặn bởi một hằng số.

### 4.1. Trực giác về tích phân

Trong cây đệ quy, các bài toán con có kích thước khác nhau nên một mức không nhất thiết có cùng độ sâu hoặc cùng kích thước nút. Việc chỉ đếm một kích thước duy nhất ở mỗi mức có thể gây sai lệch.

Phương trình xác định \(p\) chuẩn hóa đóng góp của các nhánh. Tích phân sau đó cộng chi phí \(g(u)\) ở các thang kích thước từ hằng số đến \(n\), với trọng số \(u^{-(p+1)}\).

Đây là lý do Akra–Bazzi có thể xử lý các cách chia không đều mà định lý Master cơ bản không mô tả trực tiếp.

## 5. Ví dụ 1: Chia một phần ba và hai phần ba, chi phí tuyến tính

Xét:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Ta xác định:

\[
a_1=a_2=1,\qquad
b_1=\frac13,\qquad
b_2=\frac23,
\qquad g(n)=n.
\]

### 5.1. Tìm p

Phương trình đặc trưng:

\[
\left(\frac13\right)^p+
\left(\frac23\right)^p=1.
\]

Thử \(p=1\):

\[
\frac13+\frac23=1.
\]

Vậy nghiệm duy nhất là:

\[
p=1.
\]

### 5.2. Tính tích phân

Thay \(p=1\) và \(g(u)=u\):

\[
\begin{aligned}
T(n)
&=\Theta\left(
n\left(1+\int_1^n\frac{u}{u^2}\,du\right)
\right)\\
&=\Theta\left(
n\left(1+\int_1^n\frac1u\,du\right)
\right)\\
&=\Theta(n(1+\ln n)).
\end{aligned}
\]

Vì \(\ln n\) tăng không bị chặn:

\[
\boxed{T(n)=\Theta(n\log n)}.
\]

Cơ số logarit không ảnh hưởng đến bậc tiệm cận.

### 5.3. Diễn giải

Mỗi lời gọi xử lý một lượng công việc tuyến tính theo kích thước hiện tại. Hai nhánh có kích thước khác nhau, nhưng phương trình đặc trưng cho \(p=1\). Chi phí tuyến tính tại mỗi thang kích thước tích lũy thành một hệ số logarit.

## 6. Ví dụ 2: Hai kích thước bài toán con khác nhau và chi phí hằng số

Xét:

\[
T(n)=T(n/2)+T(n/4)+1.
\]

Ta có:

\[
a_1=a_2=1,\qquad
b_1=\frac12,\qquad
b_2=\frac14,
\qquad g(n)=1.
\]

### 6.1. Tìm p

Phương trình đặc trưng:

\[
\left(\frac12\right)^p+
\left(\frac14\right)^p=1.
\]

Đặt:

\[
y=2^{-p}.
\]

Vì \(4^{-p}=(2^{-p})^2=y^2\), phương trình trở thành:

\[
y+y^2=1.
\]

Giải phương trình bậc hai:

\[
y=\frac{-1+\sqrt5}{2}=\frac1\varphi,
\]

trong đó \(\varphi=(1+\sqrt5)/2\). Do \(y=2^{-p}\):

\[
2^{-p}=\frac1\varphi.
\]

Suy ra:

\[
\boxed{p=\log_2\varphi\approx0.694}.
\]

### 6.2. Tính tích phân

Vì \(g(u)=1\):

\[
\begin{aligned}
\int_1^n\frac{g(u)}{u^{p+1}}\,du
&=\int_1^n u^{-p-1}\,du\\
&=\frac{1-n^{-p}}{p}.
\end{aligned}
\]

Với \(p>0\), biểu thức này bị chặn trên bởi \(1/p\), nên:

\[
1+\int_1^n u^{-p-1}\,du=\Theta(1).
\]

Do đó:

\[
\boxed{
T(n)=\Theta(n^p)
=\Theta(n^{\log_2\varphi})
}.
\]

Số mũ khoảng 0.694 là một số thực không nguyên. Đây là ví dụ cho thấy truy hồi chia không đều có thể tạo ra bậc tăng trưởng không phải số nguyên.

## 7. Ví dụ 3: Cùng cấu trúc nhánh nhưng chi phí tuyến tính

Giữ nguyên hai kích thước bài toán con ở ví dụ 2, nhưng thay chi phí ngoài đệ quy bằng \(g(n)=n\):

\[
T(n)=T(n/2)+T(n/4)+n.
\]

Phương trình xác định \(p\) không đổi:

\[
p=\log_2\varphi\approx0.694.
\]

Công thức Akra–Bazzi:

\[
T(n)=\Theta\left(
n^p\left(1+\int_1^n\frac{u}{u^{p+1}}\,du\right)
\right).
\]

Rút gọn biểu thức dưới tích phân:

\[
\frac{u}{u^{p+1}}=u^{-p}.
\]

Vì \(0<p<1\):

\[
\begin{aligned}
\int_1^n u^{-p}\,du
&=\frac{n^{1-p}-1}{1-p}\\
&=\Theta(n^{1-p}).
\end{aligned}
\]

Do đó:

\[
\begin{aligned}
T(n)
&=\Theta(n^p\cdot n^{1-p})\\
&=\boxed{\Theta(n)}.
\end{aligned}
\]

Trong ví dụ này, cấu trúc phân nhánh có số mũ \(p<1\), nhưng chi phí tuyến tính tại mỗi nút đủ lớn để chi phối tổng thời gian.

## 8. Ba trường hợp tổng quát khi g(n) là lũy thừa

Một dạng thường gặp là:

\[
g(n)=\Theta(n^q),
\]

với \(q\) là hằng số. Công thức Akra–Bazzi trở thành:

\[
T(n)=\Theta\left(
n^p\left(1+\int_1^n u^{q-p-1}\,du\right)
\right).
\]

Kết quả phụ thuộc vào quan hệ giữa \(q\) và \(p\).

### 8.1. Trường hợp q nhỏ hơn p

Nếu \(q<p\), số mũ trong tích phân nhỏ hơn \(-1\):

\[
q-p-1<-1.
\]

Tích phân:

\[
\int_1^n u^{q-p-1}\,du
\]

bị chặn trên bởi một hằng số khi \(n\) tăng. Vì vậy:

\[
\boxed{T(n)=\Theta(n^p)}.
\]

Chi phí ngoài đệ quy nhỏ hơn thành phần do cây phân nhánh tạo ra.

### 8.2. Trường hợp q bằng p

Nếu \(q=p\), tích phân có dạng:

\[
\int_1^n\frac1u\,du=\ln n.
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n^p\log n)}.
\]

Chi phí tại mỗi thang kích thước cân bằng với thành phần phân nhánh, tạo thêm một hệ số logarit.

### 8.3. Trường hợp q lớn hơn p

Nếu \(q>p\), ta có:

\[
\int_1^n u^{q-p-1}\,du
=\Theta(n^{q-p}).
\]

Do đó:

\[
T(n)=\Theta(n^p n^{q-p})
=\boxed{\Theta(n^q)}.
\]

Chi phí ngoài đệ quy chi phối kết quả.

### 8.4. Bảng tổng hợp

| Quan hệ giữa \(q\) và \(p\) | Kết quả |
|---|---|
| \(q<p\) | \(\Theta(n^p)\) |
| \(q=p\) | \(\Theta(n^p\log n)\) |
| \(q>p\) | \(\Theta(n^q)\) |

Bảng này có hình thức giống ba trường hợp của định lý Master. Điểm khác biệt là \(p\) được tìm từ phương trình \(\sum a_i b_i^p=1\), không phải luôn bằng \(\log_b a\).

## 9. Khi chi phí có thêm logarit

Một dạng tổng quát hơn là:

\[
g(n)=\Theta(n^q(\log n)^r),
\]

với \(r\geq0\) cố định.

Khi đó:

\[
\frac{g(u)}{u^{p+1}}
=
\Theta(u^{q-p-1}(\log u)^r).
\]

Ta xét ba trường hợp:

- Nếu \(q<p\), tích phân hội tụ về một hằng số, nên \(T(n)=\Theta(n^p)\).
- Nếu \(q=p\), tích phân là \(\int_1^n(\log u)^r/u\,du=\Theta((\log n)^{r+1})\), nên \(T(n)=\Theta(n^p(\log n)^{r+1})\).
- Nếu \(q>p\), tích phân có bậc \(\Theta(n^{q-p}(\log n)^r)\), nên \(T(n)=\Theta(n^q(\log n)^r)\).

Đặc biệt, khi \(g(n)=n^p\log n\), kết quả có thêm hai lũy thừa logarit:

\[
T(n)=\Theta(n^p(\log n)^2).
\]

## 10. Quan hệ với định lý Master

Định lý Master cơ bản là trường hợp đặc biệt của Akra–Bazzi khi mọi bài toán con có cùng tỷ lệ kích thước.

Xét:

\[
T(n)=aT(n/b)+g(n).
\]

Trong dạng Akra–Bazzi, có một loại bài toán con với:

\[
a_1=a,\qquad b_1=\frac1b.
\]

Phương trình xác định \(p\):

\[
a\left(\frac1b\right)^p=1.
\]

Suy ra:

\[
a=b^p
\quad\Longrightarrow\quad
\boxed{p=\log_b a}.
\]

Đây chính là số mũ quen thuộc trong định lý Master.

Nếu \(g(n)=\Theta(n^q)\), Akra–Bazzi cho:

- \(q<p\): \(T(n)=\Theta(n^p)\).
- \(q=p\): \(T(n)=\Theta(n^p\log n)\).
- \(q>p\): \(T(n)=\Theta(n^q)\).

Các kết quả trùng với ba trường hợp cơ bản của định lý Master trong các điều kiện tương ứng.

Vì vậy, có thể xem Akra–Bazzi là một mở rộng hữu ích khi các bài toán con có kích thước không đồng đều.

## 11. So sánh với cây đệ quy

Cây đệ quy vẫn là công cụ trực giác tốt để hiểu chi phí, nhưng với cách chia không đều, các nút cùng một mức có thể có kích thước rất khác nhau.

Ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Ở mức đầu có một bài toán kích thước \(n\). Ở mức tiếp theo có hai bài toán kích thước \(n/3\) và \(2n/3\). Tổng kích thước của hai bài toán con vẫn là \(n\).

Nếu chi phí tại mỗi nút tỷ lệ với kích thước, tổng chi phí của một mức có thể vẫn tỷ lệ với \(n\), trong khi số lượng nút và hình dạng cây thay đổi theo nhánh. Số mức và cách các nhánh kết thúc không đồng đều.

Phương trình Akra–Bazzi với \(p=1\) cho biết phần phân nhánh có bậc tuyến tính; tích phân của chi phí tuyến tính tạo hệ số \(\log n\). Kết quả là \(\Theta(n\log n)\).

Với các truy hồi khác, việc cộng chi phí theo mức bằng tay có thể phức tạp. Akra–Bazzi cung cấp một công thức thống nhất thay cho việc phải theo dõi từng nhánh.

## 12. Quy trình áp dụng Akra–Bazzi

Khi gặp một truy hồi chia không đều, có thể làm theo các bước:

1. Viết truy hồi dưới dạng \(T(n)=\sum a_iT(b_i n+h_i(n))+g(n)\).
2. Xác định từng hệ số \(a_i\) và tỷ lệ kích thước \(b_i\).
3. Kiểm tra \(a_i>0\), \(0<b_i<1\), điều kiện sai lệch \(h_i\) và tính đều của \(g\).
4. Viết phương trình \(\sum a_i b_i^p=1\).
5. Giải nghiệm \(p\) bằng đại số hoặc phương pháp số.
6. Thay \(p\) và \(g(u)\) vào tích phân:
   \[
   \int_1^n\frac{g(u)}{u^{p+1}}\,du.
   \]
7. Tính bậc của tích phân, chú ý trường hợp tích phân hội tụ, tăng logarit hoặc tăng theo lũy thừa.
8. Nhân với \(n^p\) và rút gọn thành kết quả \(\Theta\).
9. Kiểm tra lại điều kiện cơ sở và miền kích thước đầu vào.

Không nên bỏ qua bước kiểm tra giả định. Công thức tích phân không phải là một quy tắc thay thế vô điều kiện cho mọi truy hồi.

## 13. Những trường hợp cần thận trọng

Akra–Bazzi rất hữu ích nhưng không áp dụng tự động cho mọi hệ thức.

- Nếu kích thước bài toán con không có dạng tỷ lệ \(b_i n\) cộng sai lệch nhỏ, cần xem xét phương pháp khác.
- Nếu \(b_i\) phụ thuộc mạnh vào \(n\), phương trình đặc trưng cố định có thể không mô tả được cấu trúc.
- Nếu chi phí \(g(n)\) âm hoặc có triệt tiêu, giả định không âm và cách dùng công thức có thể không còn phù hợp.
- Nếu hàm chi phí biến động quá mạnh, điều kiện trơn của phiên bản định lý đang dùng có thể bị vi phạm.
- Nếu có nhiều loại bài toán con nhưng mỗi loại có cấu trúc trạng thái khác nhau, một truy hồi vô hướng có thể chưa đủ để mô tả hệ thống.
- Nếu điều kiện dừng hoặc phép làm tròn tạo ra hành vi bất thường ở nhiều kích thước, cần chứng minh riêng ảnh hưởng của chúng.

Khi không chắc chắn về điều kiện, hãy nêu rõ giả định hoặc dùng cây đệ quy, phép thế hay phương pháp khác để kiểm tra kết quả.

## 14. Những lỗi thường gặp

- **Dùng định lý Master cơ bản cho các bài toán con có tỷ lệ khác nhau.** Dạng \(aT(n/b)\) không mô tả trực tiếp mọi truy hồi chia không đều.
- **Nhầm \(a_i\) với \(b_i\).** \(a_i\) là số lượng hoặc trọng số nhánh; \(b_i\) là tỷ lệ kích thước.
- **Tìm \(p\) từ \(g(n)\).** Phương trình xác định \(p\) chỉ dùng \(a_i\) và \(b_i\).
- **Chọn p bằng mắt.** Cần thay vào và kiểm tra \(\sum a_i b_i^p=1\).
- **Quên số hạng \(1+\) trong công thức.** Thành phần này quan trọng khi tích phân bị chặn.
- **Tính sai số mũ của mẫu.** Công thức dùng \(u^{p+1}\), không phải \(u^p\).
- **Không chia trường hợp theo quan hệ giữa q và p.** Tích phân có hành vi khác nhau khi \(q<p\), \(q=p\) và \(q>p\).
- **Bỏ qua điều kiện kỹ thuật.** Không phải mọi truy hồi có hình thức giống công thức đều thỏa định lý.
- **Dừng ở kết quả theo p mà không giải thích p.** Cần cho biết p là nghiệm của phương trình nào và có giá trị ra sao.

## 15. Câu hỏi tự kiểm tra

1. Vì sao định lý Master cơ bản không áp dụng trực tiếp cho \(T(n)=T(n/3)+T(2n/3)+n\)?
2. Trong dạng Akra–Bazzi, \(a_i\), \(b_i\), \(h_i(n)\) và \(g(n)\) biểu diễn điều gì?
3. Phương trình xác định số mũ \(p\) là gì?
4. Vì sao phương trình \(\sum a_i b_i^p=1\) có nghiệm thực duy nhất khi \(a_i>0\), \(0<b_i<1\)?
5. Công thức tích phân của Akra–Bazzi là gì?
6. Với \(T(n)=T(n/3)+T(2n/3)+n\), vì sao \(p=1\) và kết quả là \(\Theta(n\log n)\)?
7. Với \(T(n)=T(n/2)+T(n/4)+1\), làm thế nào suy ra \(p=\log_2\varphi\)?
8. Khi \(g(n)=\Theta(n^q)\), kết quả thay đổi ra sao trong ba trường hợp \(q<p\), \(q=p\) và \(q>p\)?
9. Định lý Master cơ bản được suy ra từ Akra–Bazzi như thế nào?
10. Vì sao phải kiểm tra điều kiện về sai lệch kích thước và tính đều của chi phí ngoài đệ quy?

Định lý Akra–Bazzi giúp phân tích truy hồi khi thuật toán chia đầu vào thành nhiều phần có tỷ lệ kích thước khác nhau. Khi xác định đúng các hệ số nhánh, tìm nghiệm \(p\), kiểm tra điều kiện áp dụng và tính tích phân, ta có thể suy ra tốc độ tăng trưởng tổng thể mà không cần giả định mọi bài toán con đều có cùng kích thước.

