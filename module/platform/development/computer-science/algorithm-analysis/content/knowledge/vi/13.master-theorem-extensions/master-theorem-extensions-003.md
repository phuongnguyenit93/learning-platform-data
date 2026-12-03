# Trường hợp chi phí ở lá chiếm ưu thế

Khi giải hệ thức truy hồi bằng cây đệ quy, tổng thời gian chạy là tổng chi phí tại mọi nút: các lời gọi ở giữa cây và các lời gọi dừng tại lá. Trong một số truy hồi, phần công việc tại các mức bên trong nhỏ hơn đáng kể so với tổng chi phí ở lá. Khi đó, **chi phí ở lá chiếm ưu thế** và quyết định bậc tăng trưởng của toàn bộ thuật toán.

Đây là trường hợp thứ nhất của định lý Master cho truy hồi chia đều:

\[
T(n)=aT(n/b)+f(n).
\]

Nếu chi phí cục bộ \(f(n)\) nhỏ hơn \(n^{\log_b a}\) một lũy thừa dương, tổng chi phí ở các nút trong không vượt quá bậc chi phí tại lá. Khi ấy:

\[
T(n)=\Theta(n^{\log_b a}).
\]

Bài học này xây dựng kết luận đó từ cây truy hồi, chỉ rõ điều kiện cần thiết, và minh họa vì sao điều kiện “nhỏ hơn đa thức một bậc cố định” quan trọng hơn nhận xét đơn giản rằng \(f(n)\) chỉ là \(o(n^{\log_b a})\).

## 1. Mô hình truy hồi và chi phí ở lá

Xét hệ thức:

\[
T(n)=aT(n/b)+f(n),\qquad n>n_0,
\]

với các giả định:

- \(a\ge1\) là số nguyên cố định, biểu diễn số lời gọi con.
- \(b>1\) là hằng số cố định, biểu diễn hệ số thu nhỏ kích thước.
- \(f(n)\ge0\) là chi phí cục bộ của một lời gọi kích thước \(n\), không tính chi phí của các lời gọi con.
- Khi kích thước không vượt quá ngưỡng cố định \(n_0\), bài toán được giải trực tiếp với chi phí \(\Theta(1)\).

Ở mỗi lời gọi kích thước \(n\), thuật toán thực hiện công việc \(f(n)\), rồi tạo ra \(a\) lời gọi con kích thước \(n/b\). Quá trình lặp lại đến khi chạm điều kiện cơ sở.

Đặt:

\[
d=\log_b a.
\]

Giá trị \(d\) xác định số mũ tăng trưởng của số lá trong cây truy hồi cân bằng. Với ngưỡng cơ sở cố định, số lá có bậc:

\[
L=\Theta(n^d).
\]

Nếu mỗi lá tốn \(\Theta(1)\), tổng chi phí tại tất cả lá là:

\[
T_{\mathrm{leaves}}(n)=\Theta(n^d).
\]

Đây là phần chi phí nền mà mọi lời gọi phải trả khi các bài toán con đạt đến trường hợp cơ sở.

## 2. Độ cao và số lá của cây truy hồi

Để thấy số lá tăng như thế nào, trước hết giả sử \(n\) là lũy thừa của \(b\) và ngưỡng cơ sở là 1. Sau mỗi mức, kích thước bài toán giảm còn một phần \(b\):

\[
n,\quad \frac nb,\quad \frac n{b^2},\quad\ldots,\quad 1.
\]

Sau \(h\) lần chia:

\[
\frac{n}{b^h}=1
\quad\Longrightarrow\quad
h=\log_b n.
\]

Mỗi nút tạo \(a\) nút con, nên số nút ở mức \(i\) là \(a^i\). Ở mức lá \(h\), số lá là:

\[
L=a^h
=a^{\log_b n}
=n^{\log_b a}
=n^d.
\]

Với \(n\) không phải lũy thừa chính xác của \(b\), hoặc với ngưỡng cơ sở cố định \(n_0>1\), độ cao thay đổi một lượng làm tròn hoặc hằng số. Bậc tiệm cận vẫn là:

\[
h=\Theta(\log n),\qquad L=\Theta(n^d).
\]

Có thể hình dung cây truy hồi như sau:

~~~text
                         T(n)
                    /     |     \
                 ...    ...    ...
                /                 \
          a^i nút ở mức i
                  ...
            a^h lá ở mức h
~~~

Công thức số lá giả định cây phân nhánh đều: mọi lời gọi tạo cùng số nhánh và các nhánh có cùng kích thước đến ngưỡng cơ sở. Nếu cây không đều, cần phân tích số lá theo cấu trúc thực tế thay vì áp dụng máy móc \(a^h\).

## 3. Điều kiện để chi phí ở lá chiếm ưu thế

Định lý Master cho trường hợp chi phí ở lá chiếm ưu thế khi tồn tại một hằng số \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{d-\varepsilon}),
\qquad d=\log_b a.
\]

Khi đó:

\[
\boxed{T(n)=\Theta(n^d)
=\Theta(n^{\log_b a})}.
\]

Điều kiện này nói rằng chi phí cục bộ tại một nút nhỏ hơn \(n^d\) ít nhất một bậc lũy thừa cố định. Nó mạnh hơn điều kiện \(f(n)=o(n^d)\). Sự khác biệt này sẽ được làm rõ bằng một ví dụ ở phần 8.

Tại sao phải so sánh với \(n^d\)? Vì \(n^d\) chính là bậc số lá. Nếu mỗi lá có chi phí hằng số, tổng chi phí lá là \(\Theta(n^d)\). Ta cần chứng minh tổng chi phí của mọi nút trong không vượt quá cùng bậc đó.

## 4. Chứng minh bằng tổng chi phí từng mức

Ở mức \(i\) của cây:

- Có \(a^i\) nút.
- Mỗi nút xử lý bài toán kích thước \(n/b^i\).
- Chi phí cục bộ mỗi nút là \(f(n/b^i)\).

Vì vậy, tổng chi phí ở mức \(i\) là:

\[
W_i=a^i f(n/b^i).
\]

Giả sử:

\[
f(m)\le c\,m^{d-\varepsilon}
\]

với mọi \(m\) đủ lớn, trong đó \(c>0\) và \(\varepsilon>0\) là hằng số. Thay vào công thức mức:

Ta áp dụng bất đẳng thức này cho các mức mà kích thước bài toán còn đủ lớn. Chỉ có một số hằng mức cuối nằm dưới ngưỡng đó; vì kích thước các bài toán ở những mức này bị chặn, chi phí cục bộ của mỗi nút bị chặn bởi hằng số và tổng số nút của chúng là \(O(a^h)=O(n^d)\). Vì vậy, phần mức cuối cũng không vượt quá bậc chi phí lá.

\[
\begin{aligned}
W_i
&\le c\,a^i\left(\frac{n}{b^i}\right)^{d-\varepsilon}\\
&=c\,n^{d-\varepsilon}
\left(\frac{a}{b^{d-\varepsilon}}\right)^i.
\end{aligned}
\]

Do \(d=\log_b a\), ta có \(a=b^d\). Suy ra:

\[
\frac{a}{b^{d-\varepsilon}}
=\frac{b^d}{b^{d-\varepsilon}}
=b^\varepsilon.
\]

Vì \(b>1\) và \(\varepsilon>0\), nên \(b^\varepsilon>1\). Do đó:

\[
W_i\le c\,n^{d-\varepsilon}b^{\varepsilon i}.
\]

Chi phí mức tăng theo cấp số nhân khi đi xuống gần các lá. Tổng chi phí các mức bên trong bị chặn bởi:

\[
\begin{aligned}
\sum_{i=0}^{h-1}W_i
&\le c\,n^{d-\varepsilon}
\sum_{i=0}^{h-1}b^{\varepsilon i}\\
&=O\left(n^{d-\varepsilon}b^{\varepsilon h}\right).
\end{aligned}
\]

Vì \(b^h=\Theta(n)\) khi ngưỡng cơ sở cố định, nên:

\[
\sum_{i=0}^{h-1}W_i=O(n^d).
\]

Trong khi đó, tổng chi phí tại lá là \(\Theta(n^d)\). Ghép hai phía:

\[
T(n)
=
O(n^d)+\Theta(n^d)
=
\Theta(n^d).
\]

Như vậy, các nút trong chỉ đóng góp tối đa cùng bậc với chi phí lá, còn chi phí lá đã cung cấp cận dưới \(\Omega(n^d)\). Toàn bộ thuật toán có:

\[
\boxed{T(n)=\Theta(n^{\log_b a})}.
\]

Lập luận này là lý do trực tiếp cho tên gọi “trường hợp chi phí ở lá chiếm ưu thế”.

## 5. Ví dụ 1: \(T(n)=4T(n/2)+n\)

Xét truy hồi:

\[
T(n)=4T(n/2)+n,\qquad T(1)=\Theta(1).
\]

Ta có:

\[
a=4,\qquad b=2,\qquad
d=\log_2 4=2.
\]

Chi phí cục bộ:

\[
f(n)=n.
\]

Chọn \(\varepsilon=1\), ta có:

\[
f(n)=n=O(n^{2-1}).
\]

Điều kiện chi phí ở lá chiếm ưu thế được thỏa mãn. Vì vậy:

\[
T(n)=\Theta(n^2).
\]

### Kiểm tra trực tiếp bằng cây truy hồi

Giả sử \(n=2^h\). Ở mức \(i\):

- Số nút là \(4^i\).
- Kích thước mỗi bài toán là \(n/2^i\).
- Chi phí mỗi nút là \(n/2^i\).

Tổng chi phí mức \(i\):

\[
W_i=4^i\cdot\frac{n}{2^i}
=n\,2^i.
\]

Các mức lần lượt có chi phí:

\[
n,\quad 2n,\quad 4n,\quad\ldots,\quad n^2/2.
\]

Tổng chi phí các mức trong là một tổng cấp số nhân:

\[
n(1+2+4+\cdots+2^{h-1})
=\Theta(n^2).
\]

Số lá là:

\[
L=4^h=4^{\log_2 n}=n^2.
\]

Mỗi lá tốn \(\Theta(1)\), nên tổng chi phí lá là \(\Theta(n^2)\). Do cả chi phí trong và chi phí lá đều không vượt quá bậc này, ta thu được:

\[
T(n)=\Theta(n^2).
\]

Ví dụ cho thấy dù mỗi lời gọi có chi phí tuyến tính, số lượng lời gọi ở các mức gần lá tăng nhanh đến mức tổng chi phí đạt bậc \(n^2\).

## 6. Ví dụ 2: \(T(n)=2T(n/2)+1\)

Xét:

\[
T(n)=2T(n/2)+1,\qquad T(1)=\Theta(1).
\]

Ta có:

\[
a=2,\qquad b=2,\qquad d=\log_2 2=1.
\]

Và:

\[
f(n)=1=O(n^{1-1})=O(1).
\]

Chọn \(\varepsilon=1\), điều kiện được thỏa mãn. Do đó:

\[
T(n)=\Theta(n).
\]

Có thể thấy kết quả qua cây:

- Độ cao: \(h=\log_2 n\).
- Số lá: \(2^h=n\).
- Mỗi lá có chi phí hằng số, tổng chi phí lá là \(\Theta(n)\).
- Số nút ở các mức trong là \(1+2+\cdots+n/2=\Theta(n)\), mỗi nút có chi phí cục bộ 1.

Vậy tổng chi phí toàn cây là \(\Theta(n)\). Ở ví dụ này, chi phí lá và tổng chi phí các nút trong cùng bậc, nên nói “lá chiếm ưu thế” có nghĩa là chi phí lá đủ để quyết định cận dưới và toàn bộ cây không vượt quá bậc đó; không nhất thiết chi phí lá phải lớn hơn mọi nút trong cộng lại theo một hệ số tăng vô hạn.

## 7. Vì sao số lá tạo ra cận dưới?

Mỗi lá đại diện cho một bài toán cơ sở mà thuật toán phải xử lý. Nếu mỗi lá cần ít nhất một lượng công việc hằng số dương, tổng chi phí lá là:

\[
T_{\mathrm{leaves}}(n)\ge cL
\]

với một hằng số \(c>0\). Khi \(L=\Theta(n^d)\), ta có:

\[
T(n)=\Omega(n^d).
\]

Đây là cận dưới tự nhiên từ cây truy hồi. Dù các nút trong có làm rất ít việc, thuật toán vẫn phải xử lý tất cả các lá được sinh ra.

Để kết luận \(\Theta(n^d)\), ta còn cần cận trên \(O(n^d)\). Điều kiện \(f(n)=O(n^{d-\varepsilon})\) bảo đảm tổng chi phí ở các nút trong cũng nằm trong cận trên đó.

Vì thế, chứng minh trường hợp lá chiếm ưu thế có hai phần:

1. **Cận dưới:** số lá \(\Theta(n^d)\), mỗi lá tốn \(\Theta(1)\), nên tổng chi phí ít nhất \(\Omega(n^d)\).
2. **Cận trên:** tổng chi phí các mức trong là \(O(n^d)\), và chi phí lá là \(O(n^d)\), nên tổng không vượt quá \(O(n^d)\).

Kết hợp hai phía cho cận chặt \(\Theta(n^d)\).

## 8. Vì sao \(f(n)=o(n^d)\) vẫn chưa đủ?

Điều kiện của trường hợp lá chiếm ưu thế yêu cầu:

\[
f(n)=O(n^{d-\varepsilon})
\]

với một \(\varepsilon>0\) cố định. Không thể thay điều kiện này bằng nhận xét yếu hơn \(f(n)=o(n^d)\) rồi kết luận ngay rằng lá chiếm ưu thế.

Xét truy hồi:

\[
T(n)=2T(n/2)+\frac{n}{\log_2 n},
\qquad T(1)=\Theta(1),
\]

với \(n\) là lũy thừa của 2 và truy hồi được áp dụng cho \(n\ge2\).

Ở đây:

\[
a=2,\quad b=2,\quad d=1,
\]

và:

\[
f(n)=\frac{n}{\log_2 n}=o(n).
\]

Tuy nhiên, không tồn tại \(\varepsilon>0\) cố định sao cho:

\[
\frac{n}{\log n}=O(n^{1-\varepsilon}).
\]

Thật vậy, tỷ số:

\[
\frac{n/\log n}{n^{1-\varepsilon}}
=\frac{n^\varepsilon}{\log n}
\]

tăng không bị chặn khi \(n\) tiến đến vô hạn.

### Cộng chi phí từng mức

Đặt \(n=2^h\). Ở mức \(i\):

- Có \(2^i\) nút.
- Kích thước mỗi bài toán là \(2^{h-i}\).
- Chi phí mỗi nút là \(2^{h-i}/(h-i)\).

Vì thế:

\[
W_i
=2^i\cdot\frac{2^{h-i}}{h-i}
=\frac{n}{h-i}.
\]

Tổng chi phí các mức trong là:

\[
\begin{aligned}
\sum_{i=0}^{h-1}W_i
&=n\left(1+\frac12+\frac13+\cdots+\frac1h\right)\\
&=\Theta(n\log h)\\
&=\Theta(n\log\log n).
\end{aligned}
\]

Trong khi đó, số lá là \(2^h=n\), nên chi phí lá chỉ là \(\Theta(n)\). Tổng thời gian do các mức trong đóng góp thêm hệ số \(\log\log n\):

\[
T(n)=\Theta(n\log\log n).
\]

Ví dụ này chứng minh rằng \(f(n)=o(n^d)\) chưa đủ để kết luận \(T(n)=\Theta(n^d)\). Khoảng cách đa thức cố định trong điều kiện Master Case 1 có vai trò thiết yếu.

## 9. Phân biệt trường hợp lá chiếm ưu thế với các trường hợp khác

Với truy hồi:

\[
T(n)=aT(n/b)+f(n),
\qquad d=\log_b a,
\]

ta thường so sánh \(f(n)\) với \(n^d\):

| Quan hệ giữa \(f(n)\) và \(n^d\) | Hành vi điển hình | Kết luận |
|---|---|---|
| \(f(n)=O(n^{d-\varepsilon})\) với \(\varepsilon>0\) | Chi phí các lá quyết định bậc tổng thể | \(T(n)=\Theta(n^d)\) |
| \(f(n)=\Theta(n^d\log^k n)\), \(k\ge0\) | Mỗi mức có chi phí cùng bậc đa thức, có thêm hệ số logarit | \(T(n)=\Theta(n^d\log^{k+1}n)\) trong trường hợp chuẩn |
| \(f(n)\) lớn hơn \(n^d\) một khoảng đa thức và thỏa điều kiện đều đặn | Chi phí ở các mức trên, đặc biệt gần gốc, chi phối | Thường \(T(n)=\Theta(f(n))\) theo trường hợp tương ứng của định lý Master |

Bảng này tóm tắt các trường hợp chuẩn của định lý Master. Với trường hợp \(f(n)\) lớn hơn \(n^d\), cần kiểm tra điều kiện đều đặn như:

\[
a f(n/b)\le c f(n)
\]

với một hằng số \(c<1\) và mọi \(n\) đủ lớn. Không được suy ra kết luận chỉ từ việc nhìn số mũ.

Nếu \(f(n)\) nằm giữa các trường hợp chuẩn hoặc có dạng dao động, định lý Master cơ bản có thể không áp dụng trực tiếp. Khi đó, cần dùng cây truy hồi, phương pháp thế, định lý Akra–Bazzi hoặc một phương pháp phù hợp khác.

## 10. Vai trò của điều kiện cơ sở và chi phí lá

Kết luận \(T(n)=\Theta(n^d)\) dựa trên giả định mỗi lá có chi phí \(\Theta(1)\) và số lá là \(\Theta(n^d)\). Nếu thay đổi điều kiện cơ sở, cần xem lại các giả định này.

Ví dụ:

- Nếu ngưỡng cơ sở \(n_0\) là hằng số, mỗi bài toán lá có kích thước bị chặn bởi một hằng số. Chi phí giải trực tiếp thường là \(\Theta(1)\).
- Nếu ngưỡng cơ sở phụ thuộc \(n\), độ cao và số lá có thể thay đổi theo \(n\).
- Nếu xử lý trực tiếp mỗi lá tốn chi phí không hằng số, phải nhân số lá với chi phí mỗi lá.
- Nếu thuật toán dừng ở các kích thước khác nhau, cây có thể không cân bằng và số lá không còn là \(a^h\).

Ví dụ, nếu mỗi lá có chi phí \(\Theta(q(n))\), tổng chi phí lá là:

\[
T_{\mathrm{leaves}}(n)=\Theta(Lq(n)).
\]

Khi đó, không thể dùng kết luận \(\Theta(n^d)\) mà chưa kiểm tra lại chi phí tại lá và các mức trong.

Điều kiện cơ sở cũng phải đúng về mặt thuật toán. Một truy hồi có thể được giải đại số nhưng không mô tả chương trình nếu trường hợp dừng không đạt được hoặc chi phí cơ sở được mô hình hóa sai.

## 11. Quy trình kiểm tra trường hợp chi phí ở lá chiếm ưu thế

Khi gặp truy hồi \(T(n)=aT(n/b)+f(n)\), có thể làm theo các bước:

1. **Xác định truy hồi và điều kiện cơ sở.** Ghi rõ \(a\), \(b\), \(f(n)\), ngưỡng \(n_0\) và chi phí ở lá.
2. **Tính số mũ chuẩn:** \(d=\log_b a\).
3. **Đếm độ cao cây:** với ngưỡng cơ sở cố định, \(h=\Theta(\log_b n)\).
4. **Đếm số lá:** \(L=\Theta(a^h)=\Theta(n^d)\) trong cây phân nhánh đều.
5. **So sánh chi phí cục bộ:** kiểm tra có tồn tại \(\varepsilon>0\) sao cho \(f(n)=O(n^{d-\varepsilon})\) không.
6. **Cộng chi phí theo mức:** dùng \(W_i=a^if(n/b^i)\) và chứng minh tổng các mức trong là \(O(n^d)\).
7. **Dùng chi phí lá làm cận dưới:** nếu mỗi lá tốn \(\Theta(1)\), ta có \(\Omega(n^d)\).
8. **Kết luận cận chặt:** kết hợp cận trên và cận dưới để có \(T(n)=\Theta(n^d)\).
9. **Kiểm tra điều kiện áp dụng:** nếu chỉ có \(f(n)=o(n^d)\), hoặc cây không đều, hoặc chi phí lá không hằng số, hãy phân tích riêng thay vì áp dụng máy móc.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| \(f(n)=o(n^d)\) là đủ để lá chiếm ưu thế. | Cần khoảng cách đa thức cố định: \(f(n)=O(n^{d-\varepsilon})\) với \(\varepsilon>0\). |
| Số lá bằng tổng thời gian chạy. | Số lá chỉ cho chi phí lá; còn phải cộng chi phí tại các nút trong. |
| Có \(n^d\) lá thì mọi truy hồi đều có nghiệm \(\Theta(n^d)\). | Chỉ đúng khi chi phí các nút trong không vượt quá bậc \(n^d\); cần kiểm tra điều kiện của \(f(n)\). |
| Chi phí ở lá luôn là hằng số. | Điều này phụ thuộc ngưỡng cơ sở cố định và cách giải trực tiếp bài toán cơ sở. |
| Độ cao logarit có nghĩa tổng thời gian logarit. | Số mức chỉ là độ sâu; mỗi mức có thể chứa rất nhiều nút và công việc. |
| Định lý Master áp dụng cho mọi truy hồi chia để trị. | Phải đúng dạng truy hồi và thỏa các giả định của trường hợp được dùng. |
| Chỉ cần chứng minh cận trên để kết luận \(\Theta\). | Cần thêm cận dưới; trong trường hợp này, số lá thường cung cấp cận dưới tự nhiên. |

Trường hợp chi phí ở lá chiếm ưu thế xuất hiện khi số bài toán cơ sở tăng đủ nhanh, còn công việc cục bộ ở mỗi nút nhỏ hơn một khoảng đa thức cố định so với \(n^{\log_b a}\). Khi đó, số lá quyết định bậc tăng trưởng tổng thể. Để kết luận chính xác, hãy đếm lá, kiểm tra chi phí từng mức và nêu rõ điều kiện cơ sở; đừng thay điều kiện đa thức của định lý bằng một suy đoán yếu hơn từ vài giá trị hoặc từ ký hiệu \(o\) đơn thuần.
