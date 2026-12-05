# Điều kiện chính quy trong trường hợp f(n) chiếm ưu thế

Trong định lý Master, có một trường hợp mà chi phí xử lý tại mỗi lời gọi đệ quy \(f(n)\) lớn hơn đáng kể chi phí chuẩn của các lá \(n^{\log_b a}\). Khi đó, ta muốn kết luận tổng thời gian có cùng bậc với \(f(n)\). Tuy nhiên, chỉ biết \(f(n)\) lớn hơn hàm chuẩn một khoảng cách đa thức vẫn chưa đủ trong phiên bản định lý Master tổng quát thường dùng.

Ta còn cần **điều kiện chính quy** (regularity condition):

\[
a f(n/b)\le c f(n)
\]

với một hằng số \(c<1\), đúng với mọi \(n\) đủ lớn. Điều kiện này nói rằng tổng chi phí của toàn bộ các bài toán con ở mức kế tiếp không vượt quá một tỷ lệ cố định nhỏ hơn 1 so với chi phí tại nút cha. Vì vậy, tổng chi phí ở các mức trong giảm theo cấp số nhân khi đi xuống cây đệ quy.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, hệ thức truy hồi, phân tích vòng lặp, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này tập trung vào điều kiện chính quy trong trường hợp chi phí \(f(n)\) chi phối, cách chứng minh điều kiện, cách diễn giải và những tình huống không thể áp dụng máy móc.

## 1. Bối cảnh: trường hợp chi phí ngoài đệ quy chi phối

Xét truy hồi chia để trị:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó:

- \(a\ge1\) là số bài toán con ở mỗi lời gọi.
- \(b>1\) là hệ số giảm kích thước.
- \(f(n)\ge0\) là chi phí tại nút hiện tại, gồm chia bài toán, xử lý phụ và kết hợp kết quả.
- \(T(1)=\Theta(1)\) là chi phí trường hợp cơ sở.

Đặt:

\[
d=\log_b a.
\]

Số lá của cây đệ quy có bậc:

\[
a^{\log_b n}=n^{\log_b a}=n^d.
\]

Vì mỗi lá có chi phí hằng số, tổng chi phí lá là \(\Theta(n^d)\). Đại lượng \(n^d\) là hàm chuẩn để so sánh với \(f(n)\).

Trường hợp 3 của định lý Master cho kết quả:

\[
T(n)=\Theta(f(n))
\]

khi hai nhóm điều kiện sau cùng được thỏa:

1. \(f(n)\) lớn hơn hàm chuẩn một khoảng cách đa thức: tồn tại \(\varepsilon>0\) sao cho
   \[
   f(n)=\Omega(n^{d+\varepsilon}).
   \]
2. Điều kiện chính quy: tồn tại hằng số \(c<1\) sao cho
   \[
   a f(n/b)\le c f(n)
   \]
   với mọi \(n\) đủ lớn.

Cả \(\varepsilon\) và \(c\) đều là hằng số độc lập với \(n\). Không được chọn chúng thay đổi theo kích thước đầu vào.

## 2. Ý nghĩa trực quan của điều kiện chính quy

Ở nút gốc, chi phí xử lý tại nút là \(f(n)\).

Nút gốc tạo ra \(a\) bài toán con, mỗi bài toán có kích thước \(n/b\). Tổng chi phí xử lý ngay tại các nút con là:

\[
a f(n/b).
\]

Điều kiện chính quy yêu cầu:

\[
a f(n/b)\le c f(n),\qquad 0<c<1.
\]

Như vậy, tổng chi phí ở mức con không vượt quá \(c\) lần chi phí ở gốc. Áp dụng tiếp cho từng nút ở các mức sau, tổng chi phí của mức kế tiếp lại giảm ít nhất theo cùng tỷ lệ.

Ta có thể hình dung:

~~~text
Mức 0:       f(n)                         <= f(n)
             /   \
Mức 1:   tổng chi phí các nút con          <= c f(n)
           /   \   /   \
Mức 2:   tổng chi phí mức 2                <= c^2 f(n)
             ...
Mức i:   tổng chi phí mức i                <= c^i f(n)
~~~

Vì \(c<1\), các lũy thừa \(c^i\) tiến về 0. Tổng chi phí các nút trong bị chặn bởi một cấp số nhân hội tụ.

Điều kiện này không đơn thuần nói \(f(n)\) tăng nhanh. Nó nói rằng khi chia kích thước đầu vào, **tổng chi phí tại các bài toán con giảm theo một tỷ lệ cố định**.

## 3. Chứng minh bằng cây đệ quy

Xét mức \(i\) của cây đệ quy. Nếu mỗi nút có \(a\) con và kích thước giảm từ \(n\) xuống \(n/b\), mức \(i\) có:

- \(a^i\) nút.
- Kích thước mỗi nút là \(n/b^i\).
- Tổng chi phí xử lý tại mức đó là:
  \[
  C_i=a^i f(n/b^i).
  \]

Từ điều kiện chính quy:

\[
a f(n/b)\le c f(n).
\]

Áp dụng lặp lại:

\[
a^2 f(n/b^2)\le c^2 f(n),
\]

và tổng quát:

\[
a^i f(n/b^i)\le c^i f(n).
\]

Do đó:

\[
C_i\le c^i f(n).
\]

Nếu cây có \(L=\Theta(\log n)\) mức trong, tổng chi phí các nút trong là:

\[
\begin{aligned}
\sum_{i=0}^{L-1}C_i
&\le f(n)\sum_{i=0}^{L-1}c^i\\
&\le f(n)\frac{1}{1-c}.
\end{aligned}
\]

Vì \(c<1\), \(1/(1-c)\) là một hằng số. Suy ra:

\[
\sum_{i=0}^{L-1}C_i=O(f(n)).
\]

Mặt khác, riêng nút gốc đã tốn \(\Omega(f(n))\). Vì vậy, tổng chi phí các nút trong là \(\Theta(f(n))\).

Ta còn phải xét các lá. Tổng chi phí lá là \(\Theta(n^d)\). Điều kiện khoảng cách đa thức cho:

\[
f(n)=\Omega(n^{d+\varepsilon}),
\]

nên:

\[
n^d=O(f(n)).
\]

Chi phí lá không lớn hơn bậc của chi phí nút trong. Kết hợp hai phần:

\[
\boxed{T(n)=\Theta(f(n)).}
\]

Đây là lý do trường hợp 3 cần cả khoảng cách đa thức lẫn điều kiện chính quy.

## 4. Kiểm tra điều kiện bằng tỷ số

Khi \(f(n)>0\), có thể xét tỷ số:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

Điều kiện chính quy đúng nếu tồn tại một hằng số \(c<1\) sao cho:

\[
R(n)\le c
\]

với mọi \(n\) đủ lớn.

Một cách kiểm tra thuận tiện là chứng minh:

\[
\limsup_{n\to\infty}R(n)<1.
\]

Khi giới hạn trên này nhỏ hơn 1, ta có thể chọn một hằng số \(c\) nằm giữa nó và 1.

Cần phân biệt:

- \(R(n)\to0\): điều kiện được thỏa.
- \(R(n)\to r\) với \(0<r<1\): điều kiện được thỏa.
- \(R(n)\to1\): không có hằng số cố định \(c<1\) thỏa điều kiện này.
- \(R(n)\) không bị chặn hoặc có các giá trị lớn hơn 1 tùy ý: điều kiện không được thỏa.
- \(R(n)<1\) tại từng \(n\), nhưng tiến dần đến 1: vẫn chưa đủ.

Ví dụ, nếu:

\[
R(n)=1-\frac{1}{\log n},
\]

thì \(R(n)<1\) với \(n\) đủ lớn, nhưng không tồn tại một hằng số cố định \(c<1\) chặn trên \(R(n)\) cho mọi \(n\) đủ lớn. Với mọi \(c<1\), khi \(n\) đủ lớn, \(1-1/\log n\) sẽ vượt \(c\).

## 5. Ví dụ cơ bản: f(n) là hàm lũy thừa

Xét:

\[
T(n)=aT(n/b)+n^p,
\]

với:

\[
p>\log_b a=d.
\]

Ta có:

\[
f(n)=n^p.
\]

Vì \(p>d\), đặt \(\varepsilon=p-d>0\), suy ra:

\[
f(n)=n^{d+\varepsilon}.
\]

Điều kiện khoảng cách đa thức được thỏa.

Kiểm tra điều kiện chính quy:

\[
\begin{aligned}
a f(n/b)
&=a(n/b)^p\\
&=\frac{a}{b^p}n^p\\
&=b^{d-p}f(n)\\
&=b^{-\varepsilon}f(n).
\end{aligned}
\]

Vì \(b>1\) và \(\varepsilon>0\):

\[
c=b^{-\varepsilon}<1.
\]

Do đó điều kiện chính quy được thỏa, và:

\[
\boxed{T(n)=\Theta(n^p).}
\]

### 5.1. Ví dụ cụ thể

Xét:

\[
T(n)=2T(n/2)+n^2.
\]

Ta có:

\[
a=2,\quad b=2,\quad d=\log_2 2=1.
\]

Hàm chuẩn là \(n\). Chi phí ngoài đệ quy là \(f(n)=n^2\), lớn hơn \(n\) một khoảng cách đa thức với \(\varepsilon=1\).

Tỷ số:

\[
\begin{aligned}
R(n)
&=\frac{2f(n/2)}{f(n)}\\
&=\frac{2(n/2)^2}{n^2}\\
&=\frac12.
\end{aligned}
\]

Chọn \(c=1/2\). Kết luận:

\[
T(n)=\Theta(n^2).
\]

Trực quan, chi phí ở gốc là \(n^2\), tổng chi phí mức tiếp theo là \(n^2/2\), mức sau là \(n^2/4\), rồi tiếp tục giảm. Tổng các mức trong là một cấp số nhân có tổng \(O(n^2)\).

## 6. Ví dụ có thêm thừa số logarit

Xét:

\[
f(n)=n^p\log^k n,
\]

với \(p>d\) và \(k\) là hằng số không âm.

Đầu tiên, vì \(p=d+\varepsilon\) với \(\varepsilon>0\), ta có:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

nếu \(n\) đủ lớn.

Tiếp theo, xét tỷ số:

\[
\begin{aligned}
R(n)
&=\frac{a(n/b)^p\log^k(n/b)}
{n^p\log^k n}\\
&=\frac{a}{b^p}
\left(\frac{\log(n/b)}{\log n}\right)^k\\
&=b^{d-p}
\left(1-\frac{\log b}{\log n}\right)^k.
\end{aligned}
\]

Khi \(n\to\infty\):

\[
R(n)\longrightarrow b^{d-p}=b^{-\varepsilon}<1.
\]

Vì giới hạn nhỏ hơn 1, tồn tại \(c<1\) sao cho điều kiện chính quy đúng với \(n\) đủ lớn.

Do đó:

\[
T(n)=\Theta(n^p\log^k n).
\]

Ví dụ:

\[
T(n)=2T(n/2)+n^{3/2}\log n.
\]

Ở đây \(d=1\), \(p=3/2\), nên \(p-d=1/2>0\). Hàm ngoài đệ quy lớn hơn hàm chuẩn một khoảng cách đa thức và tỷ số regularity tiến tới \(2^{-1/2}<1\). Kết quả:

\[
T(n)=\Theta(n^{3/2}\log n).
\]

## 7. Vì sao n^d log n không thỏa điều kiện chính quy?

Xét:

\[
f(n)=n^d\log^k n
\]

với \(k\ge0\). Tỷ số regularity là:

\[
\begin{aligned}
R(n)
&=\frac{a(n/b)^d\log^k(n/b)}
{n^d\log^k n}\\
&=\frac{a}{b^d}
\left(\frac{\log(n/b)}{\log n}\right)^k\\
&=\left(1-\frac{\log b}{\log n}\right)^k.
\end{aligned}
\]

Vì \(a=b^d\), hệ số đa thức triệt tiêu. Khi \(n\to\infty\):

\[
R(n)\longrightarrow1.
\]

Do đó không có hằng số cố định \(c<1\) chặn trên tỷ số này cho mọi \(n\) đủ lớn. Điều kiện chính quy không được thỏa.

Điều này phù hợp với trường hợp cân bằng của định lý Master:

\[
T(n)=\Theta(n^d\log^{k+1}n),
\]

chứ không phải \(\Theta(f(n))\).

Ví dụ:

\[
T(n)=2T(n/2)+n\log n
\]

có \(d=1\), \(f(n)=n\log n\). Kết quả là:

\[
T(n)=\Theta(n\log^2 n).
\]

Ở đây chi phí mỗi mức không giảm theo một tỷ lệ cố định nhỏ hơn 1; nhiều mức vẫn đóng góp đáng kể.

## 8. Điều kiện chính quy không phải điều kiện đơn điệu

Một số tài liệu trình bày định lý Master với giả định \(f(n)\) không âm và không giảm. Điều kiện chính quy là một yêu cầu khác.

- **Đơn điệu:** khi \(n\) tăng, \(f(n)\) không giảm.
- **Chính quy:** khi kích thước giảm từ \(n\) xuống \(n/b\), tổng chi phí các nút con giảm ít nhất theo một tỷ lệ cố định.

Một hàm có thể đơn điệu nhưng không thỏa regularity. Ví dụ:

\[
f(n)=n^d\log n
\]

tăng với \(n\) đủ lớn, nhưng tỷ số regularity tiến tới 1.

Ngược lại, khi một hàm không đơn điệu, điều kiện regularity vẫn có thể được kiểm tra trực tiếp bằng bất đẳng thức. Tuy nhiên, trong các bài toán có kích thước làm tròn hoặc nhánh không đều, phải dùng đúng kích thước con thực tế.

Không nên thay điều kiện chính quy bằng câu “\(f(n)\) tăng nhanh”. Tăng nhanh là mô tả trực giác; regularity là bất đẳng thức định lượng.

## 9. Phản ví dụ: lớn hơn đa thức nhưng không chính quy

Ta cần thấy vì sao điều kiện chính quy có vai trò thực sự. Chỉ có khoảng cách đa thức vẫn chưa đủ để kết luận chi phí ở gốc chi phối toàn cây.

Xét truy hồi trên các kích thước \(n=2^k\):

\[
T(n)=2T(n/2)+f(n),
\]

và định nghĩa:

\[
f(2^k)=
\begin{cases}
(2^k)^2,& k\text{ chẵn},\\
(2^k)^3,& k\text{ lẻ}.
\end{cases}
\]

Với mọi \(n=2^k\), ta có:

\[
f(n)\ge n^2.
\]

Trong truy hồi này \(a=2,b=2,d=1\), nên \(f(n)=\Omega(n^{1+1})\). Điều kiện khoảng cách đa thức được thỏa với \(\varepsilon=1\).

Nhưng khi \(k\) chẵn, \(f(n)=n^2\), còn \(k-1\) lẻ nên:

\[
f(n/2)=(n/2)^3.
\]

Tỷ số regularity là:

\[
\frac{2f(n/2)}{f(n)}
=\frac{2(n/2)^3}{n^2}
=\frac n4.
\]

Tỷ số này tăng không bị chặn, nên không tồn tại \(c<1\) thỏa điều kiện chính quy.

Hơn nữa, riêng hai bài toán con ở mức kế tiếp đã có tổng chi phí:

\[
2f(n/2)=\frac{n^3}{4},
\]

lớn hơn bậc \(f(n)=n^2\) tại nút gốc. Do đó \(T(n)\) không thể bị chặn trên bởi \(O(f(n))\) trên dãy kích thước có \(k\) chẵn.

Ví dụ này cho thấy điều kiện khoảng cách đa thức chỉ so sánh \(f(n)\) với chi phí lá. Nó không kiểm soát việc chi phí có thể tăng đột ngột khi chuyển sang kích thước bài toán con. Điều kiện chính quy bổ sung chính sự kiểm soát đó.

## 10. Điều kiện chính quy là đủ, không phải luôn cần thiết

Điều kiện regularity là điều kiện đủ trong phiên bản trường hợp 3 của định lý Master. Nếu một hàm không thỏa điều kiện này, ta không thể áp dụng trường hợp 3 theo phát biểu đó.

Tuy nhiên, điều này **không có nghĩa** kết quả \(T(n)=\Theta(f(n))\) chắc chắn sai. Có thể một truy hồi cụ thể vẫn có kết quả đó nhờ cấu trúc khác hoặc một chứng minh riêng.

Cần phân biệt ba kết luận:

1. **Đã chứng minh regularity:** có thể dùng trường hợp 3 nếu khoảng cách đa thức và các giả định còn lại cũng đúng.
2. **Không chứng minh được regularity:** chưa đủ cơ sở để dùng trường hợp 3; cần phân tích thêm.
3. **Regularity thực sự sai:** kết luận trường hợp 3 vẫn có thể đúng hoặc sai; phải giải truy hồi bằng cây đệ quy, phương pháp thế hoặc công cụ khác.

Không nên biến việc một điều kiện của định lý không được thỏa thành kết luận rằng thuật toán chắc chắn có độ phức tạp khác.

## 11. Truy hồi có floor, ceil hoặc các nhánh không đều

Trong mã nguồn, kích thước bài toán con thường là số nguyên. Nếu chia một bài toán thành hai phần có kích thước:

\[
n_1=\lfloor n/2\rfloor,
\qquad
n_2=\lceil n/2\rceil,
\]

thì tổng chi phí ở mức kế tiếp là:

\[
f(n_1)+f(n_2).
\]

Điều kiện chính quy phù hợp trực tiếp là:

\[
f(\lfloor n/2\rfloor)+f(\lceil n/2\rceil)
\le c f(n)
\]

với một hằng số \(c<1\) và \(n\) đủ lớn.

Với \(a\) nhánh có kích thước \(n_1,\ldots,n_a\), điều kiện tổng quát là:

\[
\sum_{j=1}^{a}f(n_j)\le c f(n).
\]

Nếu các nhánh có kích thước không vượt quá \(\lceil n/b\rceil\) và \(f\) không giảm, ta có thể kiểm tra một cận đủ:

\[
a f(\lceil n/b\rceil)\le c f(n).
\]

Đây là dạng cần chú ý khi thuật toán chia dữ liệu không đều. Không nên dùng \(a f(n/b)\) một cách máy móc nếu mã nguồn thực tế tạo ra kích thước con khác nhau.

### 11.1. Ví dụ với chia đôi và f(n) = n²

Với hai nhánh có kích thước floor và ceil:

\[
\begin{aligned}
&f(\lfloor n/2\rfloor)+f(\lceil n/2\rceil)\\
&=\lfloor n/2\rfloor^2+\lceil n/2\rceil^2.
\end{aligned}
\]

Nếu \(n=2k\), tổng bằng:

\[
2k^2=\frac{n^2}{2}.
\]

Nếu \(n=2k+1\), tổng bằng:

\[
k^2+(k+1)^2
=\frac{n^2+1}{2}.
\]

Với \(n\ge2\), biểu thức này không vượt quá một hằng số \(c<1\) nhân \(n^2\); chẳng hạn có thể chọn \(c=3/4\). Do đó điều kiện chính quy vẫn đúng khi chia không đều một phần tử.

## 12. Cách kiểm tra regularity trong bài giải

Khi cần áp dụng trường hợp 3, hãy trình bày đủ các bước:

**Bước 1 — Xác định hàm chuẩn.**

\[
d=\log_b a,\qquad g(n)=n^d.
\]

**Bước 2 — Chứng minh khoảng cách đa thức.**

Tìm một hằng số \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{d+\varepsilon}).
\]

**Bước 3 — Viết bất đẳng thức regularity.**

\[
a f(n/b)\le c f(n).
\]

**Bước 4 — Tính tỷ số.**

Nếu \(f(n)>0\), tính:

\[
R(n)=\frac{a f(n/b)}{f(n)}.
\]

**Bước 5 — Tìm một hằng số nhỏ hơn 1.**

Chứng minh tồn tại \(c<1\) sao cho \(R(n)\le c\) với mọi \(n\) đủ lớn. Nếu giới hạn của \(R(n)\) nhỏ hơn 1, có thể chọn \(c\) lớn hơn giới hạn nhưng vẫn nhỏ hơn 1.

**Bước 6 — Kết luận.**

Chỉ sau khi cả khoảng cách đa thức và regularity được chứng minh, mới kết luận:

\[
T(n)=\Theta(f(n)).
\]

Nếu không tìm được \(c<1\), hãy dừng việc áp dụng trường hợp 3 và chuyển sang phân tích cây đệ quy hoặc phương pháp thế.

## 13. Những lỗi thường gặp

- **Chỉ chứng minh \(f(n)\) lớn hơn \(n^d\).** Cần có khoảng cách đa thức với một \(\varepsilon>0\) cố định.
- **Quên điều kiện chính quy.** Trường hợp 3 yêu cầu tổng chi phí ở các con giảm theo một tỷ lệ cố định nhỏ hơn 1.
- **Chọn \(c\) phụ thuộc vào \(n\).** Một giá trị \(c(n)<1\) tiến dần đến 1 không thay thế được hằng số cố định \(c<1\).
- **Nhầm regularity với tính đơn điệu.** Hàm tăng vẫn có thể không thỏa regularity.
- **Nhầm điều kiện đủ với điều kiện cần.** Không thỏa regularity chỉ có nghĩa không được dùng trường hợp 3 theo dạng này; cần phân tích riêng.
- **Chỉ kiểm tra một vài giá trị nhỏ.** Bất đẳng thức phải đúng với mọi \(n\) đủ lớn.
- **Bỏ qua tổng chi phí ở mức con.** Cần so sánh \(a f(n/b)\) với \(f(n)\), không chỉ so sánh một lời gọi con.
- **Bỏ qua phần làm tròn.** Với các nhánh floor/ceil, dùng kích thước con thực tế hoặc một cận trên đã được chứng minh.
- **Quên chi phí lá.** Muốn kết luận \(T(n)=\Theta(f(n))\), phải chứng minh chi phí lá \(O(f(n))\), thường nhờ điều kiện khoảng cách đa thức.
- **Kết luận từ trực giác đồ thị.** Đồ thị hữu hạn có thể gợi ý nhưng không thay thế chứng minh bất đẳng thức tiệm cận.

## 14. Bài tập tự kiểm tra

1. Phát biểu điều kiện chính quy cho truy hồi \(T(n)=aT(n/b)+f(n)\).
2. Điều kiện \(a f(n/b)\le c f(n)\) cần những đặc điểm nào của hằng số \(c\)?
3. Vì sao tổng chi phí ở mức \(i\) được chặn bởi \(c^i f(n)\)?
4. Với \(f(n)=n^p\) và \(p>\log_b a\), hãy tính tỷ số regularity.
5. Với \(f(n)=n^d\log n\), tỷ số regularity tiến tới giá trị nào?
6. Vì sao điều kiện khoảng cách đa thức vẫn cần thiết bên cạnh regularity?
7. Nếu \(R(n)<1\) với mọi \(n\) lớn nhưng \(R(n)\to1\), điều kiện regularity có được thỏa không?
8. Regularity không được thỏa có chứng minh kết quả \(T(n)=\Theta(f(n))\) sai không?
9. Với hai nhánh floor/ceil, hãy viết điều kiện regularity phù hợp.
10. Khi không chứng minh được regularity, nên tiếp tục phân tích bằng cách nào?

**Đáp án gợi ý**

1. Tồn tại hằng số \(c<1\) sao cho \(a f(n/b)\le c f(n)\) với mọi \(n\) đủ lớn.
2. \(c\) phải là hằng số không phụ thuộc \(n\), không âm và nhỏ hơn 1.
3. Ở mức đầu, tổng chi phí không vượt \(c f(n)\); áp dụng cùng bất đẳng thức cho từng nút ở mức sau làm tổng giảm thêm hệ số \(c\) mỗi mức.
4. \(R(n)=a(n/b)^p/n^p=b^{\log_b a-p}=b^{-(p-d)}<1\).
5. Tỷ số tiến tới 1, nên không có hằng số cố định \(c<1\) chặn trên nó cho mọi \(n\) đủ lớn.
6. Regularity kiểm soát tổng chi phí các nút trong; khoảng cách đa thức bảo đảm chi phí lá \(n^d\) không lớn hơn bậc \(f(n)\).
7. Không. Vì với mọi \(c<1\), tỷ số cuối cùng sẽ vượt \(c\).
8. Không. Đây là điều kiện đủ của định lý; khi không thỏa, cần dùng cây đệ quy, phương pháp thế hoặc chứng minh riêng.
9. \(f(\lfloor n/2\rfloor)+f(\lceil n/2\rceil)\le c f(n)\), với \(c<1\) cố định và \(n\) đủ lớn.
10. Tính tổng chi phí theo từng mức hoặc dùng phương pháp thế; không kết luận theo trường hợp 3 khi thiếu điều kiện.

## 15. Ghi nhớ

Điều kiện chính quy kiểm soát tốc độ giảm của **tổng chi phí các bài toán con** so với chi phí tại nút cha. Khi \(a f(n/b)\le c f(n)\) với một hằng số \(c<1\), chi phí các mức trong tạo thành một cấp số nhân có tổng \(O(f(n))\). Nếu đồng thời \(f(n)=\Omega(n^{d+\varepsilon})\), chi phí lá cũng bị chặn bởi \(O(f(n))\), và nút gốc cung cấp cận dưới \(\Omega(f(n))\). Vì vậy \(T(n)=\Theta(f(n))\).

Khi áp dụng trường hợp 3 của định lý Master, hãy chứng minh riêng khoảng cách đa thức và điều kiện chính quy. Nếu tỷ số regularity tiến tới 1, dao động hoặc không có một cận cố định nhỏ hơn 1, hãy phân tích cây đệ quy thay vì ép truy hồi vào trường hợp này.
