# Trường hợp chi phí gần gốc chiếm ưu thế

Khi giải một hệ thức truy hồi bằng cây đệ quy, mỗi nút biểu diễn một bài toán con và mang theo chi phí cục bộ của lời gọi đó. Trong nhiều thuật toán chia để trị, kích thước bài toán giảm dần qua các mức, nhưng số nút lại tăng lên. Vì vậy, tổng chi phí ở các mức có thể giảm, giữ nguyên hoặc tăng khi đi từ gốc xuống lá. Trường hợp chi phí tại gốc và các mức gần gốc lớn hơn rõ rệt tổng chi phí ở những mức sâu hơn được gọi là trường hợp chi phí gần gốc chiếm ưu thế.

Bài học này thuộc chương **Master và mở rộng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó bài toán, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào trường hợp 3 của định lý Master, điều kiện để chi phí gốc chi phối, cách chứng minh bằng tổng hình học và những giới hạn cần kiểm tra trước khi áp dụng.

## 1. Hệ thức truy hồi chuẩn của định lý Master

Định lý Master thường được áp dụng cho truy hồi:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó:

- \(a\geq1\) là số bài toán con được tạo ra ở mỗi lời gọi.
- \(b>1\) là hệ số giảm kích thước; mỗi bài toán con có kích thước xấp xỉ \(n/b\).
- \(f(n)\) là chi phí cục bộ tại một lời gọi, không tính thời gian giải các bài toán con.
- \(T(n)\) là tổng thời gian của thuật toán, gồm chi phí cục bộ ở mọi lời gọi và các trường hợp cơ sở.

Trong cách phát biểu cơ bản, \(a\) và \(b\) là hằng số, \(n\) là kích thước đầu vào đủ lớn, và các giá trị làm tròn như \(\lfloor n/b\rfloor\) hoặc \(\lceil n/b\rceil\) không làm thay đổi kết quả tiệm cận nếu điều kiện dừng phù hợp.

Một ví dụ quen thuộc là Merge sort:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Mỗi lời gọi tạo hai bài toán con có kích thước bằng một nửa và cần thời gian tuyến tính để trộn kết quả. Định lý Master so sánh tốc độ tăng của \(f(n)\) với một hàm chuẩn:

\[
n^{\log_b a}.
\]

Đặt:

\[
p=\log_b a.
\]

Hàm \(n^p\) biểu diễn tổng quy mô lá của cây đệ quy, đến sai khác hằng số khi chia đều đến kích thước cơ sở. Nó là mốc để so sánh chi phí cục bộ.

## 2. Ba tình huống cơ bản

Với truy hồi \(T(n)=aT(n/b)+f(n)\), ta so sánh \(f(n)\) với \(n^p\), trong đó \(p=\log_ba\).

| Tình huống | Điều kiện điển hình | Kết quả |
|---|---|---|
| Chi phí ở lá chi phối | \(f(n)=O(n^{p-\varepsilon})\) với \(\varepsilon>0\) | \(T(n)=\Theta(n^p)\) |
| Các mức có chi phí cùng bậc | \(f(n)=\Theta(n^p\log^k n)\), \(k\geq0\), theo phiên bản định lý tương ứng | \(T(n)=\Theta(n^p\log^{k+1}n)\) |
| Chi phí gần gốc chi phối | \(f(n)=\Omega(n^{p+\varepsilon})\) và thỏa điều kiện đều đặn | \(T(n)=\Theta(f(n))\) |

Bài học này tập trung vào tình huống thứ ba. Khi \(f(n)\) lớn hơn \(n^p\) một lũy thừa dương, chi phí cục bộ ở gốc có thể lớn hơn tổng chi phí ở các mức sâu. Tuy nhiên, chỉ điều kiện \(f(n)=\Omega(n^{p+\varepsilon})\) chưa đủ cho phiên bản chuẩn của định lý; ta còn cần điều kiện đều đặn để bảo đảm chi phí giảm đủ nhanh khi đi xuống cây.

## 3. Phát biểu trường hợp chi phí gần gốc chiếm ưu thế

Xét:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a\geq1\), \(b>1\), \(p=\log_ba\), và \(f(n)\) không âm với \(n\) đủ lớn.

Nếu tồn tại hằng số \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{p+\varepsilon}),
\]

đồng thời tồn tại hằng số \(c<1\) sao cho với mọi \(n\) đủ lớn:

\[
\boxed{a f(n/b)\leq c f(n),}
\]

thì:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

Điều kiện thứ hai được gọi là **điều kiện đều đặn** (regularity condition). Nó yêu cầu tổng chi phí cục bộ của tất cả bài toán con ở mức kế tiếp không vượt quá một tỉ lệ cố định nhỏ hơn 1 so với chi phí tại nút cha.

Hai điều kiện có vai trò khác nhau:

- \(f(n)=\Omega(n^{p+\varepsilon})\) bảo đảm chi phí gốc lớn hơn đa thức so với quy mô tổng ở lá.
- \(a f(n/b)\leq c f(n)\) bảo đảm chi phí cục bộ giảm theo cấp số nhân khi đi từ mức này sang mức kế tiếp.

Kết luận \(T(n)=\Theta(f(n))\) có nghĩa thời gian tổng cùng bậc với chi phí cục bộ tại gốc. Các mức gần gốc có thể đóng góp thêm một hệ số hằng số, nhưng tổng tất cả các mức không tạo ra bậc lớn hơn \(f(n)\).

## 4. Trực giác từ cây đệ quy

Ở mức 0 chỉ có gốc, kích thước \(n\), nên chi phí là:

\[
W_0=f(n).
\]

Ở mức 1 có \(a\) nút, mỗi nút kích thước \(n/b\). Tổng chi phí mức này:

\[
W_1=a f(n/b).
\]

Ở mức 2 có \(a^2\) nút, mỗi nút kích thước \(n/b^2\):

\[
W_2=a^2f(n/b^2).
\]

Tiếp tục, ở mức \(i\):

\[
W_i=a^i f(n/b^i).
\]

Nếu điều kiện đều đặn đúng, ta có:

\[
W_1\leq cW_0.
\]

Áp dụng lặp lại điều kiện này:

\[
W_2\leq cW_1\leq c^2W_0,
\]

và tổng quát:

\[
\boxed{W_i\leq c^i f(n).}
\]

Vì \(0\leq c<1\), chi phí theo mức bị chặn bởi một cấp số nhân giảm:

\[
f(n)+cf(n)+c^2f(n)+\cdots.
\]

Tổng vô hạn của cấp số nhân là:

\[
\frac{f(n)}{1-c}.
\]

Do đó, tổng chi phí cục bộ của tất cả các mức không vượt quá:

\[
O(f(n)).
\]

Chi phí gốc \(f(n)\) tự nó đã là một phần của thời gian tổng, nên:

\[
T(n)=\Omega(f(n)).
\]

Khi chứng minh thêm chi phí các lá cũng không vượt quá \(O(f(n))\), ta nhận được:

\[
T(n)=\Theta(f(n)).
\]

Điều kiện \(f(n)=\Omega(n^{p+\varepsilon})\) chính là yếu tố bảo đảm phần chi phí ở lá \(O(n^p)\) nhỏ hơn \(f(n)\) về mặt tiệm cận.

## 5. Vì sao phải so sánh với \(n^{\log_ba}\)?

Nếu cây chia đều đến khi mỗi bài toán có kích thước 1, số mức xấp xỉ:

\[
L=\log_b n.
\]

Ở mức \(L\), số nút là:

\[
a^L=a^{\log_b n}=n^{\log_ba}=n^p.
\]

Nếu mỗi lá có chi phí hằng số, tổng chi phí tại lá là \(\Theta(n^p)\).

Vì vậy, \(n^p\) là chi phí tổng ở đáy cây trong mô hình chuẩn. Nếu \(f(n)\) chỉ cùng bậc với \(n^p\), các mức có thể đóng góp tương đương và tổng có thể thêm hệ số logarit. Nếu \(f(n)\) lớn hơn \(n^p\) một lũy thừa dương và chi phí giảm đều qua các mức, gốc và các mức gần gốc sẽ chi phối.

Ví dụ, với:

\[
T(n)=2T(n/2)+n^2,
\]

ta có \(p=\log_2 2=1\). Chi phí lá là \(\Theta(n)\), trong khi chi phí gốc là \(n^2\). Gốc lớn hơn chi phí lá một bậc đa thức.

## 6. Ví dụ 1: \(T(n)=2T(n/2)+n^2\)

Xét truy hồi:

\[
T(n)=2T(n/2)+n^2,\qquad T(1)=\Theta(1).
\]

Ta xác định:

\[
a=2,\qquad b=2,\qquad p=\log_2 2=1.
\]

Chi phí cục bộ:

\[
f(n)=n^2.
\]

### 6.1. Kiểm tra điều kiện đa thức

Chọn \(\varepsilon=1\). Khi đó:

\[
f(n)=n^2=\Omega(n^{1+1}).
\]

Điều kiện đa thức được thỏa mãn.

### 6.2. Kiểm tra điều kiện đều đặn

Ta tính:

\[
a f(n/b)
=2\left(\frac n2\right)^2
=\frac{n^2}{2}.
\]

Vì:

\[
\frac{n^2}{2}\leq\frac12n^2,
\]

ta có thể chọn \(c=1/2<1\). Điều kiện đều đặn được thỏa mãn.

### 6.3. Kết luận

Theo trường hợp chi phí gần gốc chi phối:

\[
\boxed{T(n)=\Theta(n^2).}
\]

### 6.4. Kiểm tra bằng tổng chi phí các mức

Ở mức \(i\), có \(2^i\) nút, mỗi nút có kích thước \(n/2^i\). Chi phí mức:

\[
W_i=2^i\left(\frac{n}{2^i}\right)^2
=\frac{n^2}{2^i}.
\]

Tổng chi phí cục bộ:

\[
\sum_{i=0}^{\log_2n-1}\frac{n^2}{2^i}
<2n^2.
\]

Chi phí lá là \(\Theta(n)\), nhỏ hơn \(n^2\). Tổng thời gian do đó là \(\Theta(n^2)\). Phần lớn công việc nằm ở gốc và các mức đầu.

## 7. Ví dụ 2: \(T(n)=3T(n/2)+n^2\)

Xét:

\[
T(n)=3T(n/2)+n^2.
\]

Ta có:

\[
a=3,\qquad b=2,\qquad p=\log_2 3\approx1.585.
\]

Chọn \(\varepsilon=2-\log_2 3>0\). Khi đó:

\[
f(n)=n^2=\Omega(n^{p+\varepsilon}).
\]

Điều kiện đều đặn:

\[
a f(n/b)
=3\left(\frac n2\right)^2
=\frac34n^2.
\]

Chọn \(c=3/4<1\). Cả hai điều kiện đều đúng, nên:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Ở mức \(i\), chi phí là:

\[
W_i=3^i\left(\frac{n}{2^i}\right)^2
=n^2\left(\frac34\right)^i.
\]

Đây là cấp số nhân giảm. Mặc dù số nút tăng gấp 3 ở mỗi mức, kích thước mỗi bài toán con giảm một nửa và chi phí bình phương giảm đủ nhanh để tổng chi phí của cả mức giảm theo tỉ lệ \(3/4\).

## 8. Ví dụ 3: \(T(n)=4T(n/2)+n^3\)

Xét:

\[
T(n)=4T(n/2)+n^3.
\]

Ta có:

\[
a=4,\qquad b=2,\qquad p=\log_2 4=2.
\]

Chọn \(\varepsilon=1\), vì:

\[
n^3=\Omega(n^{2+1}).
\]

Kiểm tra điều kiện đều đặn:

\[
4f(n/2)
=4\left(\frac n2\right)^3
=\frac12n^3.
\]

Chọn \(c=1/2\). Do đó:

\[
\boxed{T(n)=\Theta(n^3).}
\]

Chi phí mức \(i\):

\[
W_i=4^i\left(\frac{n}{2^i}\right)^3
=\frac{n^3}{2^i}.
\]

Chi phí giảm một nửa sau mỗi mức. Chi phí lá là \(\Theta(n^2)\), nhỏ hơn \(\Theta(n^3)\), nên không chi phối kết quả.

## 9. Ví dụ 4: chi phí lớn hơn chuẩn bởi một lũy thừa và thừa số logarit

Xét:

\[
T(n)=2T(n/2)+n^2\log n.
\]

Ở đây:

\[
a=2,\quad b=2,\quad p=1.
\]

Ta có thể chọn \(\varepsilon=1/2\), vì:

\[
n^2\log n=\Omega(n^{3/2}).
\]

Điều kiện đều đặn:

\[
2f(n/2)
=2\left(\frac n2\right)^2\log(n/2).
\]

Với \(n>2\):

\[
2f(n/2)
=\frac{n^2}{2}(\log n-\log2)
\leq\frac12n^2\log n.
\]

Do đó có thể chọn \(c=1/2\). Suy ra:

\[
\boxed{T(n)=\Theta(n^2\log n).}
\]

Thừa số logarit không làm thay đổi kết luận khi \(f(n)\) đã lớn hơn \(n^p\) một lũy thừa dương và điều kiện đều đặn vẫn đúng.

## 10. Nhìn tổng chi phí theo từng mức

Một cách kiểm tra trực quan là lập bảng chi phí mức:

| Truy hồi | Chi phí mức \(W_i\) | Hành vi |
|---|---|---|
| \(2T(n/2)+n^2\) | \(n^2/2^i\) | Giảm theo tỉ lệ \(1/2\) |
| \(3T(n/2)+n^2\) | \(n^2(3/4)^i\) | Giảm theo tỉ lệ \(3/4\) |
| \(4T(n/2)+n^3\) | \(n^3/2^i\) | Giảm theo tỉ lệ \(1/2\) |
| \(2T(n/2)+n^2\log n\) | \(2^i(n/2^i)^2\log(n/2^i)\) | Bị chặn bởi cấp số nhân giảm |

Khi chi phí mức giảm hình học, tổng của tất cả các mức cùng bậc với mức đầu tiên. Đây là lý do có thể kết luận \(T(n)=\Theta(f(n))\).

Không nên chỉ nhìn chi phí gốc rồi kết luận ngay. Phải kiểm tra tổng chi phí các mức sau có thực sự giảm đủ nhanh hay không. Một số truy hồi có chi phí gốc lớn nhưng các mức sau không giảm theo một tỉ lệ cố định nhỏ hơn 1.

## 11. Ý nghĩa chính xác của điều kiện đều đặn

Điều kiện:

\[
a f(n/b)\leq c f(n),\qquad c<1
\]

không chỉ nói \(f(n/b)<f(n)\). Nó so sánh **tổng chi phí của toàn bộ \(a\) bài toán con** với chi phí cục bộ tại cha.

Ví dụ, nếu \(f(n/b)\) bằng \(0.8f(n)\) và có \(a=2\) bài toán con, tổng chi phí mức sau là \(1.6f(n)\), lớn hơn chi phí ở cha. Khi đó điều kiện đều đặn không thỏa.

Ngược lại, nếu:

\[
a f(n/b)=0.6f(n),
\]

thì tổng chi phí mức kế tiếp chỉ bằng tối đa 60% mức hiện tại. Sau nhiều mức, tổng đóng góp giảm theo cấp số nhân.

Điều kiện đều đặn là một cận trên đủ mạnh để áp dụng trường hợp 3. Nếu điều kiện không thỏa, không có nghĩa kết quả chắc chắn khác \(\Theta(f(n))\); chỉ có nghĩa phiên bản định lý này chưa chứng minh được kết luận. Ta có thể cần dùng cây đệ quy chi tiết, phép thế hoặc một định lý mở rộng phù hợp.

## 12. Vì sao chỉ điều kiện đa thức là chưa đủ?

Điều kiện:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

cho biết chi phí gốc lớn hơn chi phí chuẩn ở lá một khoảng cách đa thức. Nhưng nó không tự bảo đảm \(f(n)\) giảm đều khi kích thước giảm từ \(n\) xuống \(n/b\).

Nếu \(f\) dao động mạnh theo kích thước, có thể xuất hiện những mức con có chi phí cục bộ tương đối lớn. Khi đó, tổng chi phí không nhất thiết được chặn bởi một cấp số nhân giảm với công bội cố định nhỏ hơn 1.

Vì vậy, khi dùng trường hợp 3, phải xác nhận cả hai:

1. \(f(n)\) lớn hơn \(n^p\) một lũy thừa dương.
2. Tổng chi phí cục bộ của mức kế tiếp không vượt quá \(c f(n)\) với một \(c<1\), từ một ngưỡng đủ lớn trở đi.

Nếu chỉ kiểm tra điều kiện thứ nhất rồi áp dụng \(T(n)=\Theta(f(n))\), kết luận có thể thiếu căn cứ.

## 13. Cách chứng minh điều kiện đều đặn trong thực tế

Một quy trình thường dùng:

1. Viết rõ \(f(n)\).
2. Thay \(n\) bằng \(n/b\).
3. Nhân kết quả với \(a\).
4. Chia cho \(f(n)\), giả sử \(f(n)>0\) khi \(n\) đủ lớn.
5. Xét giới hạn hoặc tìm một cận trên cố định nhỏ hơn 1.

Tức là khảo sát:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

Nếu:

\[
\limsup_{n\to\infty}R(n)<1,
\]

thì tồn tại \(c<1\) sao cho \(R(n)\leq c\) với mọi \(n\) đủ lớn. Khi đó điều kiện đều đặn được thỏa mãn.

Ví dụ với \(f(n)=n^q\), \(q>p\):

\[
R(n)=\frac{a(n/b)^q}{n^q}
=\frac{a}{b^q}.
\]

Do \(a=b^p\):

\[
R(n)=b^{p-q}<1.
\]

Vì \(q>p\) và \(b>1\), điều kiện đều đặn tự động đúng cho hàm lũy thừa này.

Với \(f(n)=n^q\log^r n\), \(q>p\) và \(r\) là hằng số thực, ta có:

\[
R(n)
=\frac{a}{b^q}
\left(\frac{\log(n/b)}{\log n}\right)^r.
\]

Tỉ số logarit tiến đến 1 khi \(n\to\infty\), nên:

\[
\lim_{n\to\infty}R(n)=b^{p-q}<1.
\]

Vì vậy các hàm dạng này cũng thỏa điều kiện đều đặn khi \(q>p\), với \(n\) đủ lớn.

## 14. Xử lý làm tròn và điều kiện cơ sở

Trong mã thực tế, kích thước bài toán con thường là:

\[
\lfloor n/b\rfloor
\quad\text{hoặc}\quad
\lceil n/b\rceil.
\]

Định lý Master cơ bản thường bỏ qua sai khác làm tròn khi chúng không ảnh hưởng bậc tiệm cận. Nhưng cần kiểm tra:

- Mỗi bài toán con có kích thước nhỏ hơn bài toán cha khi \(n\) đủ lớn.
- Trường hợp cơ sở bao phủ mọi kích thước nhỏ.
- Các phép chia không tạo vòng lặp ở kích thước biên.
- Chi phí \(f(n)\) và điều kiện đều đặn vẫn đúng sau khi xét làm tròn, hoặc có thể chặn bằng các hàm cùng bậc.

Nếu truy hồi có dạng \(T(n)=aT(\lfloor n/b\rfloor)+f(n)\), thường có thể dùng các cận trên và dưới gần nhau để giữ nguyên kết quả. Với truy hồi chia không đều hoặc số bài toán con thay đổi theo \(n\), cần phân tích riêng thay vì áp dụng trực tiếp dạng chuẩn.

## 15. So sánh với hai trường hợp còn lại

Ba tình huống giúp định hướng xem chi phí tập trung ở đâu:

### 15.1. Chi phí lá chi phối

Nếu:

\[
f(n)=O(n^{p-\varepsilon}),
\]

chi phí cục bộ nhỏ hơn tổng chi phí ở đáy cây. Số lá \(\Theta(n^p)\) có thể chi phối:

\[
T(n)=\Theta(n^p).
\]

### 15.2. Các mức đóng góp cùng bậc

Nếu:

\[
f(n)=\Theta(n^p),
\]

thì mỗi mức thường có tổng chi phí \(\Theta(n^p)\). Có \(\Theta(\log n)\) mức, nên:

\[
T(n)=\Theta(n^p\log n).
\]

Các biến thể có thừa số logarit trong \(f(n)\) cần dùng phiên bản định lý Master mở rộng tương ứng.

### 15.3. Chi phí gần gốc chi phối

Nếu \(f(n)\) lớn hơn \(n^p\) một lũy thừa dương và thỏa điều kiện đều đặn, chi phí mức giảm theo cấp số nhân:

\[
T(n)=\Theta(f(n)).
\]

Việc phân loại đúng giúp tránh dùng định lý sai trường hợp. Cần xác định \(p=\log_ba\) trước, sau đó so sánh \(f(n)\) với \(n^p\), cuối cùng kiểm tra các điều kiện bổ sung.

## 16. Khi nào không áp dụng trực tiếp trường hợp 3?

Không nên áp dụng máy móc khi:

- Truy hồi không có dạng \(aT(n/b)+f(n)\), chẳng hạn kích thước các bài toán con không bằng nhau.
- Số lượng bài toán con phụ thuộc vào \(n\) hoặc dữ liệu.
- \(f(n)\) có thể nhận giá trị âm tùy ý ở các kích thước lớn, hoặc không có cận tăng trưởng ổn định.
- Chỉ biết \(f(n)=\Omega(n^{p+\varepsilon})\) nhưng chưa chứng minh điều kiện đều đặn.
- Chi phí của các lời gọi con có sự phụ thuộc khiến thời gian không phải tổng đơn giản.
- Mô hình chi phí có I/O, cấp phát hoặc thao tác số học lớn mà \(f(n)\) chưa tính đến.

Trong các trường hợp này, cây đệ quy vẫn là công cụ hữu ích. Ta có thể tính chi phí từng mức, chặn tổng bằng chuỗi, dùng phép thế để chứng minh cận hoặc tìm một định lý tổng quát hơn.

## 17. Tác động đến bộ nhớ và thực thi song song

Kết luận:

\[
T(n)=\Theta(f(n))
\]

là kết luận về **thời gian chạy**. Nó không tự động cho biết bộ nhớ phụ là \(\Theta(f(n))\).

Với cây đệ quy cân bằng của truy hồi chuẩn, độ sâu thường là \(\Theta(\log n)\), nên stack có thể là \(\Theta(\log n)\) nếu mỗi khung có kích thước hằng số. Nhưng nếu thuật toán cấp phát dữ liệu phụ ở mỗi mức, tổng bộ nhớ còn phụ thuộc thời gian sống và kích thước vùng dữ liệu đó.

Trong mô hình song song, tổng công việc \(W(n)\) có thể bằng thời gian tuần tự, còn span \(S(n)\) đi theo đường phụ thuộc dài nhất. Chi phí gần gốc lớn có thể tạo phần công việc tuần tự đáng kể tại đầu cây và giới hạn mức tăng tốc. Định lý Master cho thời gian tuần tự không tự động giải quyết bài toán lập lịch hoặc bộ nhớ của các tác vụ song song.

Khi đánh giá một thuật toán hoàn chỉnh, cần báo cáo riêng:

- Thời gian tuần tự.
- Độ sâu đệ quy và bộ nhớ stack.
- Bộ nhớ phụ được cấp phát.
- Work và span nếu có thực thi song song.
- Chi phí đọc/ghi nếu dữ liệu không nằm hoàn toàn trong bộ nhớ chính.

## 18. Quy trình áp dụng trường hợp chi phí gần gốc chi phối

Khi gặp một truy hồi, hãy làm theo các bước:

1. **Đưa về dạng chuẩn:** xác định \(a\), \(b\), \(f(n)\) và điều kiện cơ sở.
2. **Tính số mũ chuẩn:** tính \(p=\log_ba\).
3. **So sánh chi phí:** xác định \(f(n)\) có phải \(\Omega(n^{p+\varepsilon})\) với một \(\varepsilon>0\) hay không.
4. **Kiểm tra dấu và tính ổn định:** bảo đảm \(f(n)\) không âm từ một ngưỡng đủ lớn.
5. **Kiểm tra đều đặn:** tính \(R(n)=a f(n/b)/f(n)\).
6. **Tìm công bội:** chứng minh tồn tại \(c<1\) sao cho \(R(n)\leq c\) khi \(n\) đủ lớn.
7. **Cộng chi phí các mức:** dùng \(W_i=a^if(n/b^i)\) và chặn bởi \(c^if(n)\).
8. **Kiểm tra chi phí lá:** xác nhận \(O(n^p)=O(f(n))\).
9. **Kết luận:** ghép cận trên với cận dưới từ chi phí gốc để được \(\Theta(f(n))\).
10. **Nêu giới hạn:** ghi rõ giả định về chia đều, chi phí cục bộ, làm tròn và mô hình thực thi.

## 19. Những lỗi thường gặp

- **Quên tính \(p=\log_ba\):** so sánh \(f(n)\) với \(n^p\) khi chưa xác định \(p\) có thể phân loại sai trường hợp.
- **Chỉ kiểm tra \(f(n)\) lớn hơn \(n^p\):** trường hợp 3 cần lớn hơn một lũy thừa dương, không chỉ lớn hơn bởi một thừa số logarit bất kỳ.
- **Bỏ điều kiện đều đặn:** \(f(n)=\Omega(n^{p+\varepsilon})\) chưa đủ để kết luận nếu chưa kiểm tra tổng chi phí mức con.
- **Kiểm tra \(f(n/b)<f(n)\) thay cho điều kiện đúng:** phải so sánh \(a f(n/b)\) với \(f(n)\), vì có \(a\) bài toán con.
- **Dùng \(c=1\):** điều kiện cần một hằng số \(c<1\), để tổng chi phí các mức bị chặn bởi chuỗi hình học hội tụ.
- **Coi chi phí gốc là toàn bộ thời gian:** các mức con vẫn đóng góp; kết quả \(\Theta(f(n))\) dựa trên việc chứng minh tổng đóng góp của chúng là \(O(f(n))\).
- **Nhầm chi phí thời gian với bộ nhớ:** trường hợp 3 không trực tiếp xác định stack hoặc heap.
- **Áp dụng cho truy hồi chia không đều:** dạng chuẩn của định lý cần cấu trúc bài toán con phù hợp; truy hồi không đều có thể cần cây đệ quy riêng.
- **Bỏ qua chi phí I/O và phép toán số lớn:** nếu mô hình thực tế làm các thao tác cục bộ đắt hơn, cần cập nhật \(f(n)\).

## 20. Tự kiểm tra

**Câu 1.** Với truy hồi \(T(n)=aT(n/b)+f(n)\), đại lượng chuẩn dùng để so sánh với \(f(n)\) là gì?

**Đáp án:** \(n^{\log_ba}\), trong đó \(a\) là số bài toán con và \(b\) là hệ số giảm kích thước.

**Câu 2.** Điều kiện đa thức của trường hợp chi phí gần gốc chi phối là gì?

**Đáp án:** Phải có một \(\varepsilon>0\) sao cho \(f(n)=\Omega(n^{\log_ba+\varepsilon})\).

**Câu 3.** Điều kiện đều đặn yêu cầu điều gì?

**Đáp án:** Tồn tại \(c<1\) sao cho \(a f(n/b)\leq c f(n)\) với mọi \(n\) đủ lớn.

**Câu 4.** Vì sao phải nhân \(f(n/b)\) với \(a\) khi kiểm tra điều kiện đều đặn?

**Đáp án:** Vì ở mức kế tiếp có \(a\) bài toán con, mỗi bài toán có chi phí cục bộ \(f(n/b)\); tổng chi phí mức đó là \(a f(n/b)\).

**Câu 5.** Với \(T(n)=2T(n/2)+n^2\), kết quả là gì?

**Đáp án:** \(p=\log_2 2=1\), điều kiện đa thức và đều đặn đều đúng, nên \(T(n)=\Theta(n^2)\).

**Câu 6.** Nếu điều kiện đều đặn không được chứng minh, có thể tự động kết luận định lý trường hợp 3 sai không?

**Đáp án:** Không. Chỉ là chưa thể dùng phiên bản định lý này; cần phân tích cây đệ quy hoặc chứng minh bằng phương pháp khác.

**Câu 7.** Vì sao tổng chi phí các mức có thể cùng bậc với chi phí gốc?

**Đáp án:** Vì điều kiện đều đặn chặn chi phí mức \(i\) bởi \(c^if(n)\) với \(c<1\), nên tổng các mức bị chặn bởi một cấp số nhân có tổng \(O(f(n))\).

**Câu 8.** Kết luận \(T(n)=\Theta(f(n))\) có cho biết bộ nhớ phụ cũng là \(\Theta(f(n))\) không?

**Đáp án:** Không. Đây là kết luận về thời gian. Bộ nhớ phải được phân tích riêng qua độ sâu stack, kích thước khung, dữ liệu heap và các vùng nhớ còn sống.

## Kết luận

Trong trường hợp chi phí gần gốc chi phối, \(f(n)\) lớn hơn \(n^{\log_ba}\) một lũy thừa dương và tổng chi phí cục bộ của các bài toán con giảm theo một tỉ lệ cố định nhỏ hơn 1. Khi đó, chi phí các mức tạo thành một cấp số nhân giảm, tổng của chúng cùng bậc với chi phí tại gốc, còn chi phí lá nhỏ hơn. Vì vậy \(T(n)=\Theta(f(n))\). Để áp dụng đúng trường hợp 3 của định lý Master, phải xác định \(a,b\), kiểm tra điều kiện đa thức và điều kiện đều đặn, rồi mới kết luận. Kết quả thời gian này cần được tách khỏi phân tích bộ nhớ, I/O và khả năng song song của thuật toán.
