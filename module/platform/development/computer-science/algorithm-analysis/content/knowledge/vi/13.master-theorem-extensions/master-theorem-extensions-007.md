# Điều kiện chính quy trong trường hợp f(n) chiếm ưu thế

Định lý Master giúp giải nhiều truy hồi chia để trị có dạng \(T(n)=aT(n/b)+f(n)\). Trong trường hợp phần việc ngoài đệ quy \(f(n)\) tăng nhanh hơn đáng kể so với tổng chi phí ở các lời gọi con, ta kỳ vọng chi phí tại mức gốc sẽ chi phối toàn bộ thuật toán. Tuy nhiên, chỉ biết \(f(n)\) lớn hơn một lũy thừa của \(n\) vẫn chưa đủ để áp dụng trường hợp này của định lý.

Ta còn cần **điều kiện chính quy** (regularity condition): tồn tại một hằng số \(c<1\) sao cho \(a f(n/b)\leq c f(n)\) khi \(n\) đủ lớn. Điều kiện này bảo đảm tổng công việc ở các mức sâu hơn giảm theo cấp số nhân. Bài học giải thích ý nghĩa của điều kiện, cách kiểm tra bằng tỉ số, các ví dụ thỏa mãn và không thỏa mãn, cùng cách tránh áp dụng sai trường hợp 3 của định lý Master.

## 1. Dạng truy hồi và số mũ tới hạn

Xét truy hồi chia để trị chuẩn:

\[
T(n)=aT(n/b)+f(n)
\]

với các giả định cơ bản:

- \(a\geq1\) là số bài toán con ở mỗi lời gọi.
- \(b>1\) là hệ số giảm kích thước.
- \(f(n)\) là chi phí không đệ quy tại một lời gọi, không âm từ một ngưỡng đủ lớn.
- Các trường hợp cơ sở có chi phí bị chặn bởi hằng số dương.

Để trình bày đơn giản, trước hết giả sử \(n\) là lũy thừa của \(b\), nhờ đó mỗi mức giảm kích thước chính xác theo \(n/b\). Các dạng có floor hoặc ceiling thường được xử lý tương tự khi việc làm tròn chỉ thay đổi kích thước theo một lượng bị chặn và các điều kiện cần vẫn được bảo đảm.

Đặt:

\[
p=\log_b a
\]

Khi đó:

\[
a=b^p,\qquad a^i=(b^i)^p
\]

Đại lượng \(n^p=n^{\log_b a}\) là mốc tăng trưởng để so sánh chi phí \(f(n)\) với tổng chi phí của các bài toán con.

## 2. Trường hợp f(n) chiếm ưu thế trong định lý Master

Một dạng phát biểu phổ biến của trường hợp 3 định lý Master là:

Nếu tồn tại hằng số \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

và tồn tại hằng số \(c<1\), \(c>0\), cùng ngưỡng \(n_0\) sao cho:

\[
\boxed{a f(n/b)\leq c f(n)}
\qquad\text{với mọi }n\geq n_0,
\]

thì:

\[
\boxed{T(n)=\Theta(f(n))}
\]

Điều kiện thứ nhất yêu cầu \(f(n)\) lớn hơn \(n^p\) một khoảng đa thức. Điều kiện thứ hai yêu cầu chi phí ở mức kế tiếp, sau khi tính cả \(a\) bài toán con, giảm ít nhất theo một tỷ lệ cố định nhỏ hơn 1.

Hai điều kiện có vai trò khác nhau và phải được kiểm tra riêng. Không thể dùng điều kiện chính quy để thay thế khoảng cách đa thức; cũng không thể chỉ dùng khoảng cách đa thức để bỏ qua điều kiện chính quy.

## 3. Ý nghĩa của điều kiện chính quy

Ở mức gốc, chi phí không đệ quy là \(f(n)\). Ở mức tiếp theo, có \(a\) bài toán con kích thước \(n/b\), nên tổng chi phí không đệ quy tại mức đó là:

\[
a f(n/b)
\]

Điều kiện chính quy nói rằng:

\[
a f(n/b)\leq c f(n),\qquad c<1
\]

Nghĩa là tổng công việc không đệ quy ở mức tiếp theo không vượt quá \(c\) lần công việc tại mức gốc. Áp dụng lặp lại:

\[
\begin{aligned}
a f(n/b)&\leq c f(n)\\
a^2 f(n/b^2)&\leq c^2 f(n)\\
a^3 f(n/b^3)&\leq c^3 f(n)\\
&\ \vdots
\end{aligned}
\]

Vì \(0<c<1\), các mức sâu hơn có chi phí giảm theo cấp số nhân. Tổng chi phí không đệ quy trên mọi mức bị chặn bởi:

\[
f(n)+cf(n)+c^2f(n)+\cdots
\]

Đây là cấp số nhân hội tụ:

\[
\sum_{i=0}^{\infty}c^i f(n)
=\frac{f(n)}{1-c}
=\Theta(f(n))
\]

Vì vậy, tổng chi phí ở các mức không vượt quá một hằng số nhân với \(f(n)\). Đồng thời, ngay tại gốc thuật toán đã thực hiện chi phí \(\Theta(f(n))\), nên tổng thời gian có cận dưới \(\Omega(f(n))\). Kết hợp hai phía, ta thu được \(\Theta(f(n))\), sau khi tính cả chi phí các lá.

## 4. Vì sao cần khoảng cách đa thức?

Điều kiện chính quy kiểm soát các mức trong của cây đệ quy. Nhưng tại mức lá, thuật toán có khoảng \(a^{\log_b n}=n^p\) lời gọi cơ sở. Nếu mỗi lá tốn chi phí hằng số, tổng chi phí lá là:

\[
\Theta(n^p)
\]

Điều kiện:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

đảm bảo:

\[
n^p=O(f(n))
\]

Do đó chi phí lá cũng không lớn hơn bậc của \(f(n)\). Nếu chỉ biết \(f(n)=\Omega(n^p)\), chi phí lá có thể cùng bậc hoặc lớn hơn theo hệ số logarit; khi đó kết luận \(T(n)=\Theta(f(n))\) có thể sai.

Như vậy, hai điều kiện bổ sung cho nhau:

- Khoảng cách đa thức bảo đảm chi phí lá được \(f(n)\) chi phối.
- Điều kiện chính quy bảo đảm tổng chi phí ở các mức bên trong được \(f(n)\) chi phối.

## 5. Cách kiểm tra điều kiện bằng tỉ số

Khi \(f(n)>0\) từ một ngưỡng đủ lớn, chia hai vế của điều kiện chính quy cho \(f(n)\):

\[
\frac{a f(n/b)}{f(n)}\leq c<1
\]

Đặt:

\[
R(n)=\frac{a f(n/b)}{f(n)}
\]

Ta cần tìm một hằng số \(c<1\) sao cho \(R(n)\leq c\) với mọi \(n\) đủ lớn.

Một cách thuận tiện là tính giới hạn:

\[
\lim_{n\to\infty}R(n)=L
\]

Nếu \(L<1\), điều kiện chính quy được thỏa mãn: chọn bất kỳ \(c\) cố định nào nằm giữa \(L\) và 1, rồi chọn \(n_0\) đủ lớn để \(R(n)\leq c\) khi \(n\geq n_0\).

Nếu \(R(n)\to1\), không tồn tại một hằng số cố định \(c<1\) chặn \(R(n)\) từ phía trên cho mọi \(n\) đủ lớn. Điều kiện chính quy không được thỏa mãn theo cách phát biểu này.

Nếu giới hạn không tồn tại, cần xét giới hạn trên:

\[
\limsup_{n\to\infty}R(n)
\]

Nếu giới hạn trên nhỏ hơn 1, vẫn có thể chọn được \(c<1\). Nếu giới hạn trên bằng hoặc lớn hơn 1, phép kiểm tra này không chứng minh được điều kiện chính quy.

Không nên chỉ thử vài giá trị nhỏ của \(n\) rồi kết luận. Điều kiện phải đúng từ một ngưỡng trở đi với cùng một hằng số \(c<1\).

## 6. Ví dụ 1: f(n)=n² thỏa mãn điều kiện chính quy

Xét:

\[
T(n)=3T(n/2)+n^2
\]

Ta có:

\[
a=3,\qquad b=2,\qquad p=\log_2 3
\]

Và \(f(n)=n^2\). Trước hết, kiểm tra khoảng cách đa thức. Vì:

\[
2>\log_2 3
\]

ta có thể chọn:

\[
\varepsilon=2-\log_2 3>0
\]

Do đó:

\[
f(n)=n^2=\Omega(n^{p+\varepsilon})
\]

Tiếp theo, kiểm tra điều kiện chính quy:

\[
\begin{aligned}
a f(n/b)
&=3(n/2)^2\\
&=\frac34n^2\\
&=\frac34 f(n)
\end{aligned}
\]

Ta chọn \(c=3/4<1\). Cả hai điều kiện đều được thỏa mãn, nên:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Ở đây tổng chi phí tại mỗi mức giảm ít nhất theo tỷ lệ \(3/4\). Vì thế công việc tại gốc chi phối tổng công việc của cây đệ quy.

## 7. Ví dụ 2: f(n)=n² log n

Xét:

\[
T(n)=2T(n/2)+n^2\log_2 n
\]

Ta có \(a=2\), \(b=2\), nên \(p=\log_2 2=1\). Đặt:

\[
f(n)=n^2\log_2 n
\]

Với mọi \(\varepsilon\) thỏa \(0<\varepsilon<1\), ta có:

\[
n^2\log n=\Omega(n^{1+\varepsilon})
\]

vì \(n^{1-\varepsilon}\log n\) tăng không giới hạn. Do đó điều kiện khoảng cách đa thức được thỏa mãn.

Kiểm tra điều kiện chính quy:

\[
\begin{aligned}
\frac{a f(n/b)}{f(n)}
&=\frac{2(n/2)^2\log_2(n/2)}
{n^2\log_2 n}\\
&=\frac12\left(1-\frac{1}{\log_2 n}\right)
\end{aligned}
\]

Với \(n\geq2\), tỉ số này không vượt quá \(1/2\). Có thể chọn \(c=1/2\). Vì cả hai điều kiện đều đúng:

\[
\boxed{T(n)=\Theta(n^2\log n)}
\]

Lưu ý rằng số mũ của \(n\) trong \(f(n)\) là 2, lớn hơn số mũ tới hạn \(p=1\). Hệ số logarit không làm mất khoảng cách đa thức.

## 8. Ví dụ 3: f(n)=n log n không thỏa trường hợp 3

Xét:

\[
T(n)=2T(n/2)+n\log_2 n
\]

Vẫn có \(a=2\), \(b=2\), \(p=1\), nhưng:

\[
f(n)=n\log_2 n
\]

Hàm này không lớn hơn \(n^{1+\varepsilon}\) với bất kỳ \(\varepsilon>0\) cố định nào. Vì vậy điều kiện khoảng cách đa thức không được thỏa mãn.

Tỉ số chính quy là:

\[
\begin{aligned}
R(n)
&=\frac{2(n/2)\log_2(n/2)}
{n\log_2 n}\\
&=1-\frac{1}{\log_2 n}
\end{aligned}
\]

Khi \(n\) tăng:

\[
\lim_{n\to\infty}R(n)=1
\]

Do tỉ số tiến đến 1, không thể chọn một hằng số cố định \(c<1\) để chặn nó từ phía trên cho mọi \(n\) đủ lớn. Điều kiện chính quy cũng không được thỏa mãn.

Không thể dùng trường hợp 3 để kết luận \(T(n)=\Theta(n\log n)\). Thực tế, truy hồi này thuộc trường hợp 2 của định lý Master:

\[
T(n)=\Theta(n\log^2 n)
\]

Ví dụ này cho thấy nếu \(f(n)\) chỉ lớn hơn \(n^p\) bởi một hệ số logarit, tổng công việc qua nhiều mức có thể tạo thêm một hệ số logarit nữa.

## 9. Ví dụ 4: khoảng cách đa thức chưa đủ nếu f tăng thất thường

Điều kiện \(f(n)=\Omega(n^{p+\varepsilon})\) không tự động kéo theo điều kiện chính quy. Để thấy lý do, xét truy hồi trên các kích thước \(n=2^k\):

\[
T(n)=2T(n/2)+f(n)
\]

Đặt:

\[
f(2^k)=
\begin{cases}
(2^k)^2, & k\text{ chẵn}\\
3(2^k)^2, & k\text{ lẻ}
\end{cases}
\]

Ta luôn có \(f(n)\geq n^2\), trong khi \(p=\log_2 2=1\). Vì vậy \(f(n)=\Omega(n^{1+\varepsilon})\), chẳng hạn với \(\varepsilon=1/2\).

Nhưng tỉ số chính quy thay đổi theo tính chẵn lẻ của \(k\). Nếu \(k\) chẵn:

\[
\frac{2f(2^{k-1})}{f(2^k)}
=\frac{2\cdot3(2^{k-1})^2}{(2^k)^2}
=\frac32
\]

Tỉ số bằng \(3/2>1\) ở vô hạn giá trị \(n\). Vì thế không tồn tại \(c<1\) thỏa điều kiện chính quy từ một ngưỡng trở đi.

Hàm ví dụ này tăng thất thường và không phải dạng chi phí trơn thường gặp trong thuật toán thực tế. Nó minh họa rằng khoảng cách đa thức và điều kiện chính quy là hai giả định độc lập. Khi \(f(n)\) có dao động hoặc cấu trúc bất thường, cần kiểm tra trực tiếp tỉ số thay vì suy ra từ bậc tăng trưởng.

## 10. Điều kiện chính quy và tính chất đa thức

Một lớp hàm phổ biến tự động thỏa điều kiện chính quy là:

\[
f(n)=n^k(\log n)^q
\]

với \(k,q\) là các hằng số cố định và \(k>p=\log_b a\). Khi đó:

\[
\begin{aligned}
\frac{a f(n/b)}{f(n)}
&=a\frac{(n/b)^k(\log(n/b))^q}
{n^k(\log n)^q}\\
&=\frac{a}{b^k}
\left(\frac{\log(n/b)}{\log n}\right)^q
\end{aligned}
\]

Khi \(n\) tiến đến vô hạn:

\[
\left(\frac{\log(n/b)}{\log n}\right)^q
\longrightarrow1
\]

Do đó:

\[
\lim_{n\to\infty}\frac{a f(n/b)}{f(n)}
=\frac{a}{b^k}
=b^{p-k}
<1
\]

Vì giới hạn nhỏ hơn 1, tồn tại một hằng số \(c<1\) phù hợp. Đồng thời, vì \(k>p\), có thể chọn \(0<\varepsilon<k-p\) để:

\[
n^k(\log n)^q=\Omega(n^{p+\varepsilon})
\]

với \(n\) đủ lớn. Vì vậy, các hàm dạng này thỏa hai điều kiện của trường hợp 3 khi \(k>p\).

Nếu \(k=p\), giới hạn tỉ số là 1. Khi đó không có khoảng cách đa thức và điều kiện chính quy dạng trên thường không thỏa. Cần xem xét trường hợp khác của định lý Master hoặc một phương pháp giải khác.

## 11. Phân biệt điều kiện chính quy với tính đơn điệu

Tính đơn điệu của \(f(n)\) có thể giúp so sánh \(f(n/b)\) với \(f(n)\), nhưng tính đơn điệu riêng lẻ không đủ để chứng minh điều kiện chính quy.

Nếu \(f\) không giảm, ta biết:

\[
f(n/b)\leq f(n)
\]

và do đó:

\[
a f(n/b)\leq a f(n)
\]

Nhưng hệ số \(a\) lớn hơn hoặc bằng 1, nên bất đẳng thức này chưa cho một hệ số \(c<1\). Điều kiện chính quy đòi hỏi \(f\) tăng đủ nhanh để bù số lượng \(a\) bài toán con.

Ngược lại, việc một hàm không đơn điệu không tự động có nghĩa là điều kiện chính quy thất bại. Điều cần kiểm tra là tỉ số \(a f(n/b)/f(n)\) có bị chặn bởi một hằng số nhỏ hơn 1 từ một ngưỡng trở đi hay không.

## 12. Cách áp dụng trường hợp 3 một cách có kiểm soát

Khi gặp truy hồi \(T(n)=aT(n/b)+f(n)\), hãy kiểm tra theo trình tự:

1. **Xác định tham số:** ghi rõ \(a\), \(b\), điều kiện cơ sở và miền kích thước.
2. **Tính số mũ tới hạn:** \(p=\log_b a\).
3. **Kiểm tra khoảng cách đa thức:** tìm một \(\varepsilon>0\) sao cho \(f(n)=\Omega(n^{p+\varepsilon})\).
4. **Lập tỉ số chính quy:** tính \(R(n)=a f(n/b)/f(n)\).
5. **Tìm hằng số cố định:** chứng minh tồn tại \(c<1\) và \(n_0\) sao cho \(R(n)\leq c\) với mọi \(n\geq n_0\).
6. **Kiểm tra chi phí lá:** xác nhận \(n^p=O(f(n))\), điều này được bảo đảm bởi khoảng cách đa thức.
7. **Kết luận:** chỉ khi cả hai điều kiện đều đúng mới áp dụng \(T(n)=\Theta(f(n))\) từ trường hợp 3.

Nếu tỉ số tiến đến 1, lớn hơn 1 hoặc dao động vượt 1 ở vô hạn giá trị, không được khẳng định điều kiện chính quy. Hãy kiểm tra các trường hợp khác của định lý Master, dùng cây đệ quy hoặc khai triển truy hồi để giải.

## 13. Những lỗi thường gặp

**Chỉ kiểm tra \(f(n)\) lớn hơn \(n^p\).** Trường hợp 3 còn yêu cầu một khoảng cách đa thức \(n^\varepsilon\) và điều kiện chính quy.

**Chọn \(c\) phụ thuộc vào \(n\).** Điều kiện yêu cầu một hằng số cố định \(c<1\), không phải \(c(n)\) tiến dần đến 1.

**Chấp nhận \(c=1\).** Nếu chỉ chứng minh \(a f(n/b)\leq f(n)\), tổng chi phí qua các mức chưa chắc hội tụ thành một cấp số nhân giảm. Trường hợp 3 yêu cầu nghiêm ngặt \(c<1\).

**Kiểm tra tỉ số tại vài giá trị nhỏ.** Điều kiện phải đúng với mọi \(n\) đủ lớn. Cần chứng minh bằng giới hạn, bất đẳng thức hoặc một lập luận tổng quát.

**Nhầm số lượng bài toán con với thời gian chạy song song.** Trong truy hồi tuần tự, tổng chi phí của \(a\) bài toán con được tính bằng \(aT(n/b)\). Không được bỏ hệ số \(a\) khi kiểm tra điều kiện chính quy.

**Dùng điều kiện chính quy thay cho khoảng cách đa thức.** Hai điều kiện phục vụ hai phần khác nhau của cây đệ quy; thiếu một điều kiện thì chưa thể viện dẫn trường hợp 3.

**Áp dụng định lý khi dạng truy hồi không phù hợp.** Truy hồi có kích thước con không đều, hệ số thay đổi hoặc trạng thái phụ thuộc dữ liệu có thể cần một phiên bản mở rộng hay phương pháp khác.

## 14. Bài tập tự kiểm tra

**Bài 1.** Với \(T(n)=3T(n/2)+n^2\), hãy tính \(p\) và tỉ số chính quy.

Đáp án:

\[
p=\log_2 3,\qquad
\frac{3(n/2)^2}{n^2}=\frac34
\]

Chọn \(c=3/4<1\). Vì \(2>\log_2 3\), điều kiện khoảng cách đa thức cũng đúng; suy ra \(T(n)=\Theta(n^2)\).

**Bài 2.** Với \(T(n)=2T(n/2)+n\log_2 n\), tỉ số chính quy tiến đến giá trị nào?

Đáp án:

\[
R(n)=1-\frac{1}{\log_2 n}\longrightarrow1
\]

Không có hằng số cố định \(c<1\) thỏa điều kiện từ một ngưỡng trở đi; trường hợp 3 không áp dụng.

**Bài 3.** Tại sao \(f(n)=n^2\log n\) thỏa điều kiện khoảng cách đa thức khi \(p=1\)?

Đáp án: Chọn một \(\varepsilon\) cố định trong khoảng \(0<\varepsilon<1\). Khi đó \(n^2\log n/n^{1+\varepsilon}=n^{1-\varepsilon}\log n\) tăng không giới hạn, nên \(f(n)=\Omega(n^{1+\varepsilon})\).

**Bài 4.** Nếu \(f(n)\) không giảm, có thể kết luận điều kiện chính quy đúng không?

Đáp án: Không. Tính không giảm chỉ cho \(f(n/b)\leq f(n)\), từ đó có hệ số \(a\geq1\), chưa tạo được hằng số \(c<1\).

**Bài 5.** Nếu \(R(n)\to0{,}8\), có thể chọn \(c=0{,}9\) không?

Đáp án: Có. Vì giới hạn là \(0{,}8<0{,}9<1\), tồn tại \(n_0\) sao cho \(R(n)\leq0{,}9\) với mọi \(n\geq n_0\).

## 15. Kết luận

Trong trường hợp \(f(n)\) chiếm ưu thế của định lý Master, kết luận \(T(n)=\Theta(f(n))\) cần cả khoảng cách đa thức \(f(n)=\Omega(n^{\log_b a+\varepsilon})\) và điều kiện chính quy \(a f(n/b)\leq c f(n)\) với một hằng số \(c<1\).

Điều kiện chính quy bảo đảm tổng công việc ở các mức sâu hơn giảm hình học; khoảng cách đa thức bảo đảm chi phí tại các lá không vượt quá bậc của chi phí ở gốc. Khi kiểm tra truy hồi, hãy tính số mũ tới hạn, chứng minh riêng hai điều kiện và chỉ áp dụng trường hợp 3 sau khi cả hai đều được xác nhận.
