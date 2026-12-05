# Trường hợp cân bằng giữa các mức của cây đệ quy

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận biết điều kiện cân bằng giữa số bài toán con và chi phí xử lý tại mỗi nút.
- Giải thích vì sao tổng chi phí của các mức có cùng bậc trong trường hợp cân bằng.
- Dẫn xuất kết quả từ cây đệ quy thay vì chỉ ghi nhớ công thức định lý Master.
- Tính riêng chi phí các mức bên trong và chi phí tại lá.
- Áp dụng trường hợp cân bằng cho các truy hồi có chi phí tuyến tính, bậc hai hoặc bậc đa thức khác.
- Mở rộng phép tính khi chi phí mỗi nút có thêm thừa số logarit.
- Phân biệt các trường hợp có tổng là \(n^d\log n\), \(n^d\log^2 n\), \(n^d\log\log n\) hoặc \(n^d\).
- Kiểm tra giả định trước khi áp dụng công thức, đặc biệt với truy hồi không đều hoặc có số hạng phụ.

## 1. Trường hợp cân bằng là gì?

Một thuật toán chia để trị thường chia bài toán kích thước \(n\) thành một số bài toán con, giải chúng đệ quy rồi kết hợp kết quả. Một dạng truy hồi cơ bản là:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó:

- \(a\) là số bài toán con ở mỗi nút.
- \(n/b\) là kích thước mỗi bài toán con.
- \(f(n)\) là chi phí tại nút hiện tại, không tính thời gian giải các bài toán con.
- \(a\geq 1\), \(b>1\) là các hằng số.
- Các bài toán có kích thước dưới một ngưỡng cố định được giải trong thời gian hằng số.

Cây đệ quy giúp chia tổng thời gian thành chi phí ở từng mức. Ở mức càng sâu, số nút càng nhiều, nhưng mỗi nút xử lý bài toán nhỏ hơn. Hai xu hướng này có thể bù trừ cho nhau.

**Trường hợp cân bằng** xuất hiện khi phần tăng số nút vừa đủ bù cho phần giảm chi phí tại mỗi nút. Với chi phí nút có dạng đa thức \(f(n)=\Theta(n^d)\), điều kiện cân bằng là:

\[
a=b^d.
\]

Khi đó, tổng chi phí của mỗi mức bên trong đều có bậc \(\Theta(n^d)\). Nếu cây có \(\Theta(\log n)\) mức, tổng chi phí phần bên trong là:

\[
\Theta(n^d\log n).
\]

Đây là trường hợp cân bằng của định lý Master, thường được gọi là trường hợp 2 khi \(d=\log_b a\).

## 2. Tính chi phí tổng của một mức

Ở mức 0 có một nút, là bài toán gốc với kích thước \(n\).

Ở mức 1 có \(a\) nút, mỗi nút có kích thước \(n/b\).

Ở mức 2 có \(a^2\) nút, mỗi nút có kích thước \(n/b^2\).

Tổng quát, ở mức \(i\):

- Số nút: \(a^i\).
- Kích thước mỗi nút: \(n/b^i\).
- Chi phí tại một nút: \(f(n/b^i)\).
- Tổng chi phí của cả mức:

\[
C_i=a^i f\left(\frac{n}{b^i}\right).
\]

Đây là đại lượng cần so sánh giữa các mức. Số nút tăng không tự nó chứng minh tổng chi phí mức tăng; phải nhân số nút với chi phí của một nút.

Nếu \(f(n)=\Theta(n^d)\), ta có:

\[
\begin{aligned}
C_i
&=a^i\Theta\left((n/b^i)^d\right)\\
&=\Theta\left(a^i n^d/b^{id}\right)\\
&=\Theta\left(n^d(a/b^d)^i\right).
\end{aligned}
\]

Tỷ số:

\[
r=\frac{a}{b^d}
\]

cho biết tổng chi phí mức thay đổi như thế nào khi đi xuống cây.

- \(r=1\): chi phí các mức bằng nhau về bậc.
- \(r>1\): chi phí các mức tăng theo độ sâu.
- \(0<r<1\): chi phí các mức giảm theo độ sâu.

Trường hợp bài học này tập trung là \(r=1\), tức \(a=b^d\).

## 3. Điều kiện cân bằng tương đương với số mũ tới hạn

Đặt:

\[
d=\log_b a.
\]

Theo tính chất logarit:

\[
a=b^d.
\]

Vì vậy, điều kiện \(a=b^d\) cũng có thể viết:

\[
d=\log_b a.
\]

Số mũ \(d\) là số mũ tới hạn của truy hồi. Nó xác định số lượng lá khi cây phân rã đều.

Nếu cây dừng khi kích thước bài toán còn hằng số, chiều cao cây là:

\[
L=\log_b n.
\]

Số lá:

\[
a^L
=a^{\log_b n}
=n^{\log_b a}
=n^d.
\]

Vì vậy, nếu mỗi lá có chi phí \(\Theta(1)\), tổng chi phí tại lá là:

\[
C_{\mathrm{leaf}}=\Theta(n^d).
\]

Kết quả này rất quan trọng: trong trường hợp cân bằng, chi phí lá nhỏ hơn một hệ số \(\log n\) so với tổng chi phí các mức bên trong. Do đó, lá không làm thay đổi bậc \(\Theta(n^d\log n)\).

## 4. Vì sao mỗi mức có cùng chi phí?

Khi \(a=b^d\), thay vào biểu thức chi phí mức:

\[
\begin{aligned}
C_i
&=\Theta\left(n^d(a/b^d)^i\right)\\
&=\Theta\left(n^d\cdot 1^i\right)\\
&=\Theta(n^d).
\end{aligned}
\]

Chỉ số mức \(i\) biến mất khỏi biểu thức. Điều đó có nghĩa là tổng công việc ở mỗi mức có cùng bậc, dù:

- Số nút tăng theo \(a^i\).
- Kích thước mỗi nút giảm theo \(b^i\).
- Công việc tại một nút giảm theo \(b^{id}\).

Số nút tăng đúng bằng tốc độ mà chi phí của từng nút giảm. Đây là ý nghĩa của sự cân bằng.

Có \(\Theta(\log n)\) mức bên trong. Do mỗi mức có chi phí \(\Theta(n^d)\), tổng là:

\[
C_{\mathrm{internal}}
=
\sum_{i=0}^{L-1}\Theta(n^d)
=
\Theta(n^d\log n).
\]

Cộng chi phí lá:

\[
T(n)
=
\Theta(n^d\log n)+\Theta(n^d)
=
\boxed{\Theta(n^d\log n)}.
\]

## 5. Ví dụ 1: Merge Sort

Merge Sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai nửa trong thời gian tuyến tính:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở đây:

- \(a=2\).
- \(b=2\).
- \(f(n)=\Theta(n)\), nên \(d=1\).
- \(b^d=2^1=2=a\).

Điều kiện cân bằng được thỏa mãn.

Tại mức \(i\), có \(2^i\) bài toán con, mỗi bài toán có kích thước \(n/2^i\). Chi phí trộn tại mỗi nút là \(\Theta(n/2^i)\). Tổng chi phí mức:

\[
C_i
=
2^i\Theta(n/2^i)
=
\Theta(n).
\]

Có \(\log_2 n\) mức bên trong. Chi phí lá là \(\Theta(n)\). Vì vậy:

\[
T(n)=\Theta(n\log n).
\]

| Mức | Số nút | Kích thước mỗi nút | Chi phí mỗi nút | Tổng chi phí mức |
|---:|---:|---:|---:|---:|
| 0 | \(1\) | \(n\) | \(n\) | \(n\) |
| 1 | \(2\) | \(n/2\) | \(n/2\) | \(n\) |
| 2 | \(4\) | \(n/4\) | \(n/4\) | \(n\) |
| 3 | \(8\) | \(n/8\) | \(n/8\) | \(n\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(n/2^i\) | \(n\) |
| Lá | \(n\) | Hằng số | Hằng số | \(n\) |

Số nút tăng gấp đôi, nhưng chi phí mỗi nút giảm một nửa. Tổng chi phí mức không đổi.

## 6. Ví dụ 2: bốn bài toán con và chi phí bậc hai

Xét truy hồi:

\[
T(n)=4T(n/2)+\Theta(n^2).
\]

Ta có:

- \(a=4\).
- \(b=2\).
- \(d=2\).
- \(b^d=2^2=4=a\).

Do đó, truy hồi cân bằng.

Ở mức \(i\), có \(4^i\) nút, mỗi nút có kích thước \(n/2^i\). Chi phí tại một nút là \(\Theta((n/2^i)^2)\). Tổng chi phí mức:

\[
\begin{aligned}
C_i
&=4^i\Theta((n/2^i)^2)\\
&=\Theta(4^i n^2/4^i)\\
&=\Theta(n^2).
\end{aligned}
\]

Có \(\Theta(\log n)\) mức bên trong, nên:

\[
C_{\mathrm{internal}}=\Theta(n^2\log n).
\]

Số lá là:

\[
4^{\log_2 n}=n^2.
\]

Mỗi lá tốn hằng số, nên tổng chi phí lá là \(\Theta(n^2)\). Kết quả cuối cùng:

\[
T(n)=\boxed{\Theta(n^2\log n)}.
\]

## 7. Ví dụ 3: tám bài toán con và chi phí bậc ba

Xét:

\[
T(n)=8T(n/2)+\Theta(n^3).
\]

Ta có \(a=8\), \(b=2\), \(d=3\), và:

\[
b^d=2^3=8=a.
\]

Ở mức \(i\), tổng chi phí là:

\[
\begin{aligned}
C_i
&=8^i\Theta((n/2^i)^3)\\
&=\Theta(8^i n^3/8^i)\\
&=\Theta(n^3).
\end{aligned}
\]

Vì có \(\Theta(\log n)\) mức, tổng chi phí bên trong là \(\Theta(n^3\log n)\). Số lá là \(8^{\log_2 n}=n^3\), nên chi phí lá là \(\Theta(n^3)\).

Suy ra:

\[
T(n)=\boxed{\Theta(n^3\log n)}.
\]

Các ví dụ trên cho thấy trường hợp cân bằng không chỉ xảy ra với chi phí tuyến tính. Nó có thể xuất hiện ở mọi bậc đa thức \(d\), miễn số bài toán con và tỷ lệ giảm kích thước thỏa \(a=b^d\).

## 8. Trường hợp cân bằng trong định lý Master

Định lý Master xét truy hồi:

\[
T(n)=aT(n/b)+f(n).
\]

Đặt:

\[
d=\log_b a.
\]

Một dạng quan trọng của trường hợp 2 là:

\[
f(n)=\Theta(n^d).
\]

Khi đó:

\[
T(n)=\Theta(n^d\log n).
\]

Cách nhìn bằng cây đệ quy giải thích công thức này: mỗi mức có tổng chi phí \(\Theta(n^d)\), và có \(\Theta(\log n)\) mức.

Điểm cần nhớ là \(d\) không phải một số mũ được chọn tùy ý. Nó được xác định bởi cấu trúc phân rã \(a,b\). Chi phí ngoài truy hồi phải có cùng bậc đa thức với \(n^d\) để đạt cân bằng cơ bản.

Ví dụ:

| Truy hồi | \(d=\log_b a\) | Chi phí nút \(f(n)\) | Kết quả |
|---|---:|---:|---|
| \(2T(n/2)+n\) | \(1\) | \(\Theta(n)\) | \(\Theta(n\log n)\) |
| \(4T(n/2)+n^2\) | \(2\) | \(\Theta(n^2)\) | \(\Theta(n^2\log n)\) |
| \(8T(n/2)+n^3\) | \(3\) | \(\Theta(n^3)\) | \(\Theta(n^3\log n)\) |
| \(9T(n/3)+n^2\) | \(2\) | \(\Theta(n^2)\) | \(\Theta(n^2\log n)\) |

Ở hàng cuối, \(a=9\), \(b=3\), nên \(d=\log_3 9=2\), và \(a=b^d=9\).

## 9. Mở rộng khi có thừa số logarit

Trong nhiều truy hồi, chi phí tại mỗi nút không chỉ là \(n^d\), mà còn có thêm thừa số logarit:

\[
f(n)=\Theta(n^d\log^k n).
\]

Khi \(d=\log_b a\), phần đa thức vẫn cân bằng. Tuy nhiên, thừa số logarit thay đổi theo kích thước bài toán con, nên tổng chi phí các mức không còn bằng hệt nhau.

Tại mức \(i\):

\[
\begin{aligned}
C_i
&=a^i\Theta\left((n/b^i)^d
\log^k(n/b^i)\right)\\
&=\Theta\left(n^d\log^k(n/b^i)\right),
\end{aligned}
\]

vì \(a=b^d\).

Nếu \(n=b^L\), ta có:

\[
\log_b(n/b^i)=L-i.
\]

Do đó:

\[
C_i=\Theta(n^d(L-i)^k),
\]

với cách hiểu logarit được lấy trên các kích thước lớn hơn ngưỡng cơ sở.

Tổng các mức tương ứng với:

\[
n^d\sum_{j=1}^{L}j^k.
\]

Với \(k\geq0\), tổng lũy thừa có bậc:

\[
\sum_{j=1}^{L}j^k=\Theta(L^{k+1}).
\]

Vì \(L=\Theta(\log n)\), ta thu được:

\[
T(n)=\boxed{\Theta(n^d\log^{k+1}n)}
\]

khi \(k\geq0\), với điều kiện cơ sở và các giả định phân rã chuẩn.

Đây là dạng mở rộng phổ biến của trường hợp cân bằng trong định lý Master.

## 10. Ví dụ: chi phí mức có thêm một logarit

Xét:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

Ta có \(d=\log_2 2=1\), nên phần đa thức của chi phí nút là \(n^1\), đúng bằng số mũ tới hạn.

Ở mức \(i\):

\[
C_i
=
2^i\Theta\left(
\frac{n}{2^i}\log\frac{n}{2^i}
\right).
\]

Rút gọn:

\[
C_i=\Theta(n(\log n-i))
\]

khi dùng log cơ số 2 và \(n\) là lũy thừa của 2.

Các mức gần gốc có chi phí lớn hơn vì logarit của kích thước bài toán còn lớn. Chi phí giảm dần theo độ sâu, nhưng phần đa thức \(n\) vẫn cân bằng giữa số nút và kích thước mỗi nút.

Cộng các mức:

\[
\begin{aligned}
C_{\mathrm{internal}}
&=\Theta\left(n\sum_{j=1}^{L}j\right)\\
&=\Theta(nL^2)\\
&=\Theta(n\log^2 n).
\end{aligned}
\]

Chi phí lá là \(\Theta(n)\), nhỏ hơn tổng bên trong. Vì vậy:

\[
T(n)=\boxed{\Theta(n\log^2 n)}.
\]

Lưu ý: đây không phải trường hợp mọi mức có cùng chi phí. Đây là trường hợp cân bằng ở phần đa thức, còn thừa số logarit tạo ra sự thay đổi có hệ thống giữa các mức.

## 11. Mở rộng với lũy thừa logarit âm

Có thể xét rộng hơn:

\[
f(n)=\Theta\left(\frac{n^d}{\log^p n}\right),
\]

với \(d=\log_b a\) và \(p\) là hằng số dương.

Tổng chi phí mức có dạng:

\[
C_i
=
\Theta\left(
\frac{n^d}{(L-i)^p}
\right).
\]

Đổi biến \(j=L-i\), tổng các mức tỷ lệ với:

\[
n^d\sum_{j=1}^{L}\frac{1}{j^p}.
\]

Tổng điều hòa tổng quát cho ba trường hợp:

| Giá trị \(p\) | Tổng \(\sum_{j=1}^{L}1/j^p\) | Kết quả |
|---|---|---|
| \(0<p<1\) | \(\Theta(L^{1-p})\) | \(\Theta(n^d\log^{1-p}n)\) |
| \(p=1\) | \(\Theta(\log L)\) | \(\Theta(n^d\log\log n)\) |
| \(p>1\) | \(\Theta(1)\) | \(\Theta(n^d)\) |

Trong trường hợp \(p>1\), tổng các mức bên trong bị chặn bởi một hằng số nhân với \(n^d\). Chi phí lá cũng là \(\Theta(n^d)\), nên hai thành phần cùng bậc.

Trong trường hợp \(p=1\), tổng tăng chậm theo \(\log L=\Theta(\log\log n)\). Đây là một kết quả khác với \(n^d\log n\), dù phần đa thức vẫn cân bằng.

Các công thức này cần hiểu logarit ở kích thước lớn hơn một ngưỡng cố định, chẳng hạn dùng \(\log(\max\{2,m\})\), để tránh biểu thức không xác định tại bài toán cơ sở.

## 12. Bảng tổng hợp các dạng cân bằng có logarit

Với \(d=\log_b a\) và chi phí ngoài truy hồi có dạng \(n^d\log^k n\), các mức đóng góp theo tổng lũy thừa logarit.

| Dạng chi phí nút | Tổng thời gian điển hình |
|---|---|
| \(\Theta(n^d)\) | \(\Theta(n^d\log n)\) |
| \(\Theta(n^d\log n)\) | \(\Theta(n^d\log^2 n)\) |
| \(\Theta(n^d\log^2 n)\) | \(\Theta(n^d\log^3 n)\) |
| \(\Theta(n^d\log^k n)\), \(k\geq0\) | \(\Theta(n^d\log^{k+1}n)\) |
| \(\Theta(n^d/\log n)\) | \(\Theta(n^d\log\log n)\) |
| \(\Theta(n^d/\log^p n)\), \(p>1\) | \(\Theta(n^d)\) |

Bảng chỉ áp dụng khi phần phân rã là cân bằng và các giả định của mô hình truy hồi được thỏa mãn. Không nên dùng bảng thay cho việc xác định \(a,b,d\), chi phí lá và điều kiện cơ sở.

## 13. Phân biệt cân bằng với hai trường hợp còn lại

Với \(f(n)=\Theta(n^d)\), đặt \(d=\log_b a\) và xét:

\[
r=\frac{a}{b^d}.
\]

| Quan hệ | Chi phí mỗi mức khi đi xuống | Phần chi phối |
|---|---|---|
| \(a=b^d\) | Không đổi về bậc | Tổng của tất cả các mức |
| \(a>b^d\) | Tăng | Các mức gần lá và chi phí lá |
| \(a<b^d\) | Giảm | Gốc và các mức đầu |

Trường hợp cân bằng có thêm thừa số \(\log n\) vì số mức tăng theo logarit và mỗi mức đều đóng góp cùng bậc.

Nếu chi phí mức tăng dần theo cấp số nhân, tổng bị chi phối bởi đầu cuối của cấp số nhân. Nếu giảm dần theo cấp số nhân, tổng bị chi phối bởi đầu gốc. Không nên áp dụng kết quả của trường hợp cân bằng cho hai trường hợp đó.

## 14. Khi nào công thức cân bằng không áp dụng trực tiếp?

Công thức chuẩn giả định truy hồi có dạng đều:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a,b\) là hằng số, các bài toán con có kích thước tương đương nhau và điều kiện cơ sở được xác định.

Cần phân tích cẩn thận nếu gặp các tình huống sau:

- Số bài toán con thay đổi theo kích thước đầu vào.
- Các bài toán con có kích thước khác nhau đáng kể.
- Số hạng phụ không phải \(n^d\) hoặc dạng logarit đã nêu.
- Chi phí cơ sở không phải hằng số.
- Có các nhánh đệ quy chỉ xuất hiện trong một số trường hợp đầu vào.
- Số mức không còn là \(\Theta(\log n)\).
- Chi phí ở các nút cùng mức không đồng nhất.

Ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n)
\]

không phải cây đều với \(a\) bài toán con cùng kích thước \(n/b\). Có thể phân tích bằng cây không đều, nhưng cần cộng kích thước và chi phí thực tế ở từng nút. Không được gán \(a=2\), \(b=2\) rồi áp dụng điều kiện cân bằng như thể hai con đều có kích thước \(n/2\).

## 15. Cận trên và cận dưới trong lập luận cân bằng

Để kết luận \(\Theta(n^d\log n)\), cần có cả cận trên và cận dưới.

**Cận trên:** nếu mỗi mức có chi phí không vượt quá \(O(n^d)\) và có \(O(\log n)\) mức, tổng chi phí bên trong không vượt quá:

\[
O(n^d\log n).
\]

Nếu chi phí lá là \(O(n^d)\), tổng vẫn là \(O(n^d\log n)\).

**Cận dưới:** nếu có \(\Omega(\log n)\) mức mà mỗi mức có chi phí ít nhất \(\Omega(n^d)\), tổng chi phí bên trong ít nhất là:

\[
\Omega(n^d\log n).
\]

Kết hợp hai phía:

\[
T(n)=\Theta(n^d\log n).
\]

Chỉ chứng minh mỗi mức có cận trên \(O(n^d)\) chưa đủ để kết luận \(\Theta\). Muốn có ký hiệu Theta, phải bảo đảm các mức thực sự đóng góp ít nhất một lượng cùng bậc và số mức đủ lớn.

## 16. Quy trình giải một truy hồi cân bằng

Khi gặp một truy hồi nghi ngờ thuộc trường hợp cân bằng, hãy thực hiện:

1. **Viết rõ truy hồi:** xác định \(a\), \(b\), \(f(n)\) và điều kiện cơ sở.
2. **Tính số mũ tới hạn:** \(d=\log_b a\).
3. **So sánh chi phí nút:** kiểm tra \(f(n)\) có cùng bậc với \(n^d\) hay có thêm thừa số logarit.
4. **Tính chi phí một mức:** dùng \(C_i=a^i f(n/b^i)\).
5. **Kiểm tra tính cân bằng:** với \(f(n)=\Theta(n^d)\), xác nhận \(a/b^d=1\).
6. **Tính chiều cao:** xác định số mức trước khi chạm điều kiện cơ sở.
7. **Cộng chi phí các mức:** nếu bằng nhau, nhân với số mức; nếu có logarit, tính tổng tương ứng.
8. **Tính chi phí lá:** xác định số lá và chi phí mỗi lá.
9. **Kết hợp các thành phần:** lấy bậc lớn nhất của tổng các phần không âm.
10. **Nêu giả định:** ghi rõ kích thước con, làm tròn, cơ sở và điều kiện áp dụng.

## 17. Những lỗi thường gặp

- **Chỉ nhìn số bài toán con.** Phải nhân số nút với chi phí của từng nút.
- **Nhầm \(d\) với một số mũ tùy chọn.** \(d=\log_b a\) được xác định từ cấu trúc phân rã.
- **Cho rằng \(a=b^d\) đủ để mọi mức bằng nhau với mọi \(f(n)\).** Điều này chỉ đúng trực tiếp khi chi phí nút có dạng \(\Theta(n^d)\); thừa số logarit làm thay đổi chi phí theo mức.
- **Quên số mức.** Chi phí một mức nhân với \(\Theta(\log n)\) khi có nhiều mức bằng nhau.
- **Quên chi phí lá.** Phải kiểm tra số lá và chi phí cơ sở.
- **Nhầm tổng \(\Theta(n^d\log n)\) với \(\Theta(n^d)\).** Cận của một mức không phải cận của cả cây.
- **Áp dụng công thức cho cây không đều.** Cần cộng chi phí từng nút khi kích thước con khác nhau.
- **Dùng công thức logarit mà không xử lý miền cơ sở.** Với lũy thừa logarit âm, phải tránh đánh giá log tại kích thước 1.
- **Kết luận Theta chỉ từ cận trên.** Cần lập luận cả cận dưới.
- **Bỏ qua điều kiện cơ sở.** Số lá và chi phí mỗi lá có thể ảnh hưởng kết quả nếu chúng không theo giả định chuẩn.

## 18. Tự kiểm tra

### Câu 1

Với truy hồi \(T(n)=2T(n/2)+n\), vì sao chi phí mỗi mức bằng \(\Theta(n)\)?

**Đáp án:** Mức \(i\) có \(2^i\) nút, mỗi nút làm \(\Theta(n/2^i)\) công việc. Nhân hai đại lượng cho \(\Theta(n)\).

### Câu 2

Với truy hồi \(T(n)=4T(n/2)+n^2\), số mũ tới hạn \(d\) là bao nhiêu và kết quả là gì?

**Đáp án:** \(d=\log_2 4=2\). Vì \(f(n)=\Theta(n^2)\), truy hồi cân bằng và \(T(n)=\Theta(n^2\log n)\).

### Câu 3

Nếu \(f(n)=\Theta(n^d\log n)\) và \(d=\log_b a\), kết quả mở rộng là gì?

**Đáp án:** Tổng chi phí các mức là \(\Theta(n^d\log^2 n)\), vì các mức đóng góp theo tổng các lũy thừa logarit từ 1 đến \(\log n\).

### Câu 4

Vì sao \(T(n)=2T(n/2)+n/\log n\) có thể có kết quả \(\Theta(n\log\log n)\)?

**Đáp án:** Phần đa thức cân bằng với \(d=1\). Chi phí mức tỷ lệ với \(n/j\), trong đó \(j\) là khoảng cách theo mức đến lá. Tổng điều hòa \(\sum 1/j\) tăng theo \(\log\log n\); chi phí lá là \(\Theta(n)\), nhỏ hơn tổng đó.

### Câu 5

Điều kiện \(a=b^d\) có đủ để áp dụng kết quả cân bằng cho truy hồi có hai bài toán con kích thước \(n/3\) và \(2n/3\) không?

**Đáp án:** Không. Hai bài toán con không có cùng kích thước \(n/b\), nên công thức chi phí mức \(a^i f(n/b^i)\) không áp dụng trực tiếp. Cần phân tích cây không đều.

## Kết luận

Trường hợp cân bằng xuất hiện khi số bài toán con tăng vừa đủ bù cho mức giảm chi phí tại mỗi nút. Với truy hồi đều và \(f(n)=\Theta(n^d)\), điều kiện \(a=b^d\), tương đương \(d=\log_b a\), làm cho tổng chi phí mỗi mức có bậc \(\Theta(n^d)\). Cây có \(\Theta(\log n)\) mức, nên tổng thời gian là \(\Theta(n^d\log n)\), sau khi kiểm tra riêng chi phí lá. Khi chi phí nút có thêm lũy thừa logarit, cần cộng chi phí từng mức để thu được các dạng mở rộng như \(n^d\log^{k+1}n\) hoặc \(n^d\log\log n\). Luôn xác định đúng cấu trúc truy hồi, chi phí mức và điều kiện cơ sở trước khi áp dụng công thức Master.
