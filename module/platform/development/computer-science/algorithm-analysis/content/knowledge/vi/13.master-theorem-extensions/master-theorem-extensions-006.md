# Khoảng cách đa thức và lý do không chỉ so sánh lớn hơn hoặc nhỏ hơn

Khi áp dụng định lý Master cho truy hồi chia để trị, ta thường so sánh chi phí ngoài đệ quy \(f(n)\) với chi phí của các lá trong cây đệ quy, có bậc \(n^{\log_b a}\). Một lỗi phổ biến là chỉ hỏi \(f(n)\) lớn hơn hay nhỏ hơn \(n^{\log_b a}\). Hai từ “lớn hơn” và “nhỏ hơn” chưa đủ để chọn trường hợp của định lý.

Điều kiện quan trọng là **khoảng cách đa thức**: một hàm phải nhỏ hơn hoặc lớn hơn hàm chuẩn một lũy thừa \(n^\varepsilon\), với \(\varepsilon>0\) là hằng số độc lập với \(n\). Nếu hai hàm chỉ khác nhau bởi thừa số logarit, chúng có thể có thứ tự tiệm cận nhưng không có khoảng cách đa thức. Khi đó, chi phí ở nhiều mức của cây đệ quy có thể cộng dồn và tạo ra một hệ số logarit bổ sung, hoặc thậm chí \(\log\log n\).

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, hệ thức truy hồi, phân tích vòng lặp, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này tập trung vào điều kiện khoảng cách đa thức, các trường hợp của định lý Master và cách nhận biết những truy hồi nằm giữa các trường hợp cơ bản.

## 1. Mô hình truy hồi và hàm chuẩn

Xét truy hồi chia để trị dạng:

\[
T(n)=aT(n/b)+f(n),
\]

với:

- \(a\ge1\) là số bài toán con ở mỗi lời gọi.
- \(b>1\) là hệ số giảm kích thước.
- \(f(n)\ge0\) là chi phí chia bài toán, kết hợp kết quả và xử lý tại nút hiện tại.
- \(T(1)=\Theta(1)\) là trường hợp cơ sở.

Để đơn giản khi dựng cây đệ quy, có thể giả sử \(n\) là lũy thừa của \(b\). Với kích thước không đúng lũy thừa, phép làm tròn bằng floor hoặc ceil thường không đổi bậc kết quả nếu kích thước con vẫn giảm theo tỷ lệ tương đương và các điều kiện cần thiết được thỏa mãn.

Đặt:

\[
d=\log_b a.
\]

Ta có:

\[
a=b^d.
\]

Sau \(i\) mức, cây có \(a^i\) nút, mỗi nút xử lý bài toán kích thước \(n/b^i\). Khi đến lá, độ sâu xấp xỉ \(\log_b n\), số lá là:

\[
a^{\log_b n}=n^{\log_b a}=n^d.
\]

Vì mỗi lá có chi phí hằng số, tổng chi phí ở các lá là:

\[
\Theta(n^d).
\]

Đại lượng \(n^d\) là **hàm chuẩn** để so sánh với \(f(n)\). Nó đại diện cho tổng chi phí ở tầng lá, không phải một ngưỡng mà chỉ cần lớn hơn hoặc nhỏ hơn là có thể kết luận ngay.

## 2. Khoảng cách đa thức là gì?

Giả sử \(g(n)=n^d\) là hàm chuẩn.

Một hàm \(f(n)\) **nhỏ hơn hàm chuẩn một khoảng cách đa thức** nếu tồn tại hằng số \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{d-\varepsilon}).
\]

Tương đương, \(f(n)\) bị chặn trên bởi hàm chuẩn chia cho một lũy thừa dương của \(n\):

\[
f(n)=O\left(\frac{n^d}{n^\varepsilon}\right).
\]

Một hàm \(f(n)\) **lớn hơn hàm chuẩn một khoảng cách đa thức** nếu tồn tại hằng số \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{d+\varepsilon}).
\]

Điều kiện này mạnh hơn \(f(n)=\Omega(n^d)\). Nó yêu cầu \(f\) lớn hơn hàm chuẩn ít nhất một thừa số \(n^\varepsilon\), chứ không chỉ lớn hơn theo một thừa số logarit hay một hằng số.

### 2.1. Vì sao phải có epsilon cố định?

Trong các điều kiện trên, \(\varepsilon\) phải là một hằng số dương không phụ thuộc vào \(n\). Không thể chọn một giá trị epsilon nhỏ dần theo kích thước đầu vào rồi gọi đó là khoảng cách đa thức.

Ví dụ:

\[
f(n)=\frac{n^d}{\log n}
\]

nhỏ hơn \(n^d\), nhưng không có \(\varepsilon>0\) cố định sao cho:

\[
\frac{n^d}{\log n}=O(n^{d-\varepsilon}).
\]

Thật vậy, tỷ số giữa hai hàm là:

\[
\frac{n^d/\log n}{n^{d-\varepsilon}}
=\frac{n^\varepsilon}{\log n},
\]

và tỷ số này tăng không bị chặn khi \(n\) tiến tới vô hạn. Vì vậy, \(n^d/\log n\) không nhỏ hơn \(n^d\) một khoảng cách đa thức.

Tương tự:

\[
f(n)=n^d\log n
\]

lớn hơn \(n^d\), nhưng không tồn tại \(\varepsilon>0\) cố định sao cho:

\[
n^d\log n=\Omega(n^{d+\varepsilon}).
\]

Bởi vì:

\[
\frac{n^d\log n}{n^{d+\varepsilon}}
=\frac{\log n}{n^\varepsilon}\longrightarrow0.
\]

Do đó, “nhỏ hơn” và “lớn hơn” theo thứ tự tiệm cận chưa đủ để thỏa điều kiện khoảng cách đa thức.

## 3. Ba trường hợp của định lý Master

Với truy hồi:

\[
T(n)=aT(n/b)+f(n),
\qquad d=\log_b a,
\]

có thể dùng ba trường hợp thường gặp sau. Các điều kiện được hiểu cho \(n\) đủ lớn và \(f(n)\) không âm.

| Trường hợp | Điều kiện so sánh | Kết quả |
|---|---|---|
| 1. Chi phí lá chi phối | \(f(n)=O(n^{d-\varepsilon})\) với \(\varepsilon>0\) | \(T(n)=\Theta(n^d)\) |
| 2. Cân bằng | \(f(n)=\Theta(n^d\log^k n)\) với \(k\ge0\) | \(T(n)=\Theta(n^d\log^{k+1}n)\) |
| 3. Chi phí nút trong chi phối | \(f(n)=\Omega(n^{d+\varepsilon})\), đồng thời thỏa điều kiện chính quy | \(T(n)=\Theta(f(n))\) |

Ở trường hợp 3, điều kiện chính quy thường được viết:

\[
a f(n/b)\le c f(n)
\]

với một hằng số \(c<1\) và mọi \(n\) đủ lớn. Điều kiện này bảo đảm chi phí ở các mức trên giảm đủ nhanh khi đi từ gốc xuống dưới.

Trường hợp 2 là vùng cân bằng. Khi \(k=0\), chi phí tại mỗi mức có bậc \(\Theta(n^d)\), và có \(\Theta(\log n)\) mức, nên tổng là \(\Theta(n^d\log n)\). Khi \(k>0\), chi phí ở các mức cao hơn có thêm hệ số logarit; tổng tạo ra thêm một lũy thừa logarit.

## 4. Trường hợp 1: nhỏ hơn một khoảng cách đa thức

Giả sử tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=O(n^{d-\varepsilon}).
\]

Ở mức \(i\) của cây đệ quy:

- Có \(a^i\) nút.
- Mỗi nút có kích thước \(n/b^i\).
- Chi phí tại mỗi nút là \(O((n/b^i)^{d-\varepsilon})\).

Tổng chi phí ở mức \(i\):

\[
\begin{aligned}
C_i
&=O\left(a^i\left(\frac{n}{b^i}\right)^{d-\varepsilon}\right)\\
&=O\left(n^{d-\varepsilon}
\left(\frac{a}{b^{d-\varepsilon}}\right)^i\right).
\end{aligned}
\]

Vì \(a=b^d\), ta có:

\[
\frac{a}{b^{d-\varepsilon}}=b^\varepsilon>1.
\]

Do đó chi phí mỗi mức tăng khi đi xuống cây, và các lá chi phối tổng. Tổng chi phí ở lá là \(\Theta(n^d)\), nên:

\[
T(n)=\Theta(n^d).
\]

### 4.1. Ví dụ

Xét:

\[
T(n)=4T(n/2)+n.
\]

Ở đây:

\[
a=4,\quad b=2,\quad d=\log_2 4=2.
\]

Hàm chuẩn là \(n^2\). Chi phí ngoài đệ quy là \(f(n)=n\), và:

\[
n=O(n^{2-1}).
\]

Ta có thể chọn \(\varepsilon=1\). Vì vậy, trường hợp 1 áp dụng:

\[
T(n)=\Theta(n^2).
\]

Chi phí tuyến tính tại mỗi nút nhỏ hơn chi phí tổng ở lá theo một khoảng cách đa thức; việc thêm \(n\) vào mỗi nút không thay đổi bậc tổng.

## 5. Trường hợp 3: lớn hơn một khoảng cách đa thức

Giả sử tồn tại \(\varepsilon>0\) sao cho:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

và có hằng số \(c<1\) thỏa:

\[
a f(n/b)\le c f(n)
\]

với \(n\) đủ lớn.

Ở gốc, chi phí là \(f(n)\). Tổng chi phí ở mức kế tiếp không vượt quá \(c f(n)\). Mức sau nữa không vượt quá \(c^2 f(n)\), và cứ tiếp tục như vậy.

Do đó tổng chi phí các nút trong được chặn bởi cấp số nhân:

\[
f(n)+cf(n)+c^2f(n)+\cdots
\le\frac{f(n)}{1-c}.
\]

Vì vậy, tổng chi phí các nút trong là \(O(f(n))\). Mặt khác, riêng nút gốc đã tốn \(\Omega(f(n))\), nên:

\[
T(n)=\Theta(f(n)).
\]

Điều kiện chính quy là cần thiết trong phát biểu này. Chỉ biết \(f(n)\) lớn hơn \(n^d\) một khoảng cách đa thức vẫn chưa đủ nếu chi phí ở các mức dưới có thể tăng trở lại hoặc không giảm theo tỷ lệ thích hợp.

### 5.1. Ví dụ

Xét:

\[
T(n)=2T(n/2)+n^2.
\]

Ta có:

\[
a=2,\quad b=2,\quad d=1.
\]

Hàm chuẩn là \(n\). Chi phí ngoài đệ quy:

\[
f(n)=n^2=\Omega(n^{1+1}),
\]

nên có khoảng cách đa thức với \(\varepsilon=1\).

Kiểm tra điều kiện chính quy:

\[
2f(n/2)
=2(n/2)^2
=\frac{n^2}{2}
=\frac12f(n).
\]

Có thể chọn \(c=1/2<1\). Vì vậy:

\[
T(n)=\Theta(n^2).
\]

## 6. Trường hợp 2: chi phí ở giữa hai cực

Nếu \(f(n)\) có cùng bậc đa thức với hàm chuẩn, nhưng có thêm thừa số logarit:

\[
f(n)=\Theta(n^d\log^k n),
\qquad k\ge0,
\]

thì chi phí ở mỗi mức có dạng:

\[
C_i=\Theta\left(n^d
\left(\log\frac{n}{b^i}\right)^k\right).
\]

Đặt \(L=\log_b n\). Khi \(i\) chạy từ 0 đến \(L\), logarit của kích thước giảm dần từ \(\Theta(\log n)\) về hằng số. Tổng chi phí có dạng:

\[
\Theta\left(
n^d\sum_{j=1}^{L}j^k
\right).
\]

Với \(k\ge0\):

\[
\sum_{j=1}^{L}j^k=\Theta(L^{k+1}).
\]

Suy ra:

\[
T(n)=\Theta(n^d\log^{k+1}n).
\]

### 6.1. Ví dụ với k = 0

Xét:

\[
T(n)=2T(n/2)+n.
\]

Ta có \(d=1\) và \(f(n)=n=\Theta(n^d)\), tức \(k=0\). Mỗi mức tốn \(\Theta(n)\), có \(\Theta(\log n)\) mức:

\[
T(n)=\Theta(n\log n).
\]

### 6.2. Ví dụ với k = 1

Xét:

\[
T(n)=2T(n/2)+n\log n.
\]

Chi phí ngoài đệ quy lớn hơn \(n\), nhưng chỉ lớn hơn bởi một thừa số logarit, không phải một lũy thừa \(n^\varepsilon\).

Ở mức \(i\), tổng chi phí là:

\[
2^i\cdot\frac{n}{2^i}
\log\left(\frac{n}{2^i}\right)
=
n(\log n-i\log2).
\]

Cộng qua \(\Theta(\log n)\) mức cho kết quả:

\[
T(n)=\Theta(n\log^2 n).
\]

Đây là ví dụ điển hình cho thấy “\(f(n)\) lớn hơn \(n\)” không có nghĩa trường hợp 3 áp dụng. Khoảng cách logarit dẫn đến trường hợp cân bằng và tạo thêm một thừa số logarit.

## 7. Nhỏ hơn nhưng không có khoảng cách đa thức: n/log n

Xét truy hồi:

\[
T(n)=2T(n/2)+\frac{n}{\log n},
\]

với \(n\) là lũy thừa của 2 và các trường hợp cơ sở được xác định riêng cho kích thước nhỏ.

Ta có \(d=1\), hàm chuẩn là \(n\), và:

\[
f(n)=\frac{n}{\log n}=o(n).
\]

Tuy nhiên, \(f(n)\) không phải \(O(n^{1-\varepsilon})\) với bất kỳ \(\varepsilon>0\) cố định. Vì vậy, trường hợp 1 không áp dụng.

Ở mức \(i\), có \(2^i\) bài toán kích thước \(n/2^i\). Tổng chi phí mức đó là:

\[
C_i
=
2^i\frac{n/2^i}{\log(n/2^i)}
=
\frac{n}{\log n-i\log2}.
\]

Đặt \(m=\log_2 n\). Bỏ qua hằng số đổi cơ số, tổng chi phí các mức trong là:

\[
\Theta\left(
n\sum_{j=1}^{m}\frac1j
\right).
\]

Tổng điều hòa có bậc \(\Theta(\log m)\). Vì \(m=\Theta(\log n)\), ta được:

\[
T(n)=\Theta(n\log\log n).
\]

Chi phí lá là \(\Theta(n)\), nhỏ hơn tổng chi phí các mức trong. Kết quả là:

\[
\boxed{T(n)=\Theta(n\log\log n)}.
\]

Ví dụ này cho thấy một hàm nhỏ hơn \(n\) nhưng không nhỏ hơn \(n\) một khoảng cách đa thức có thể đóng góp đáng kể ở nhiều mức.

## 8. Ranh giới tinh hơn: n/log^alpha n

Ta có thể tổng quát ví dụ trên:

\[
T(n)=2T(n/2)+\frac{n}{\log^\alpha n},
\]

với \(\alpha>0\) và \(n\) là lũy thừa của 2.

Tổng chi phí ở các mức trong tỷ lệ với:

\[
n\sum_{j=1}^{\log n}\frac1{j^\alpha}.
\]

Có ba miền:

| Giá trị \(\alpha\) | Tổng các mức trong | Kết quả tổng thể |
|---|---|---|
| \(0<\alpha<1\) | \(\Theta(n\log^{1-\alpha}n)\) | \(\Theta(n\log^{1-\alpha}n)\) |
| \(\alpha=1\) | \(\Theta(n\log\log n)\) | \(\Theta(n\log\log n)\) |
| \(\alpha>1\) | \(O(n)\) | \(\Theta(n)\), do chi phí lá |

Khi \(\alpha>1\), tổng các mức trong bị chặn bởi \(O(n)\), nhưng cây có \(\Theta(n)\) lá với chi phí hằng số, nên tổng vẫn có cận dưới \(\Omega(n)\).

Các trường hợp này nằm ngoài ba công thức đơn giản nếu chỉ áp dụng phiên bản Master có \(k\ge0\). Cây đệ quy hoặc một phiên bản mở rộng của định lý giúp phân tích chính xác hơn.

## 9. Lớn hơn nhưng không có khoảng cách đa thức: n log n

Xét:

\[
T(n)=2T(n/2)+n\log n.
\]

Ta biết:

\[
n\log n=\omega(n),
\]

nhưng không có \(\varepsilon>0\) cố định sao cho:

\[
n\log n=\Omega(n^{1+\varepsilon}).
\]

Do đó, trường hợp 3 không áp dụng. Trường hợp 2 cho:

\[
T(n)=\Theta(n\log^2 n).
\]

Có thể nhìn trực tiếp bằng cây đệ quy. Ở gốc, chi phí là \(n\log n\). Ở mức tiếp theo, mỗi nút có kích thước \(n/2\), có hai nút, nên tổng chi phí là:

\[
2\cdot\frac n2\log(n/2)
=n(\log n-\log2).
\]

Các mức sau tiếp tục có tổng chi phí gần \(n\) nhân với một logarit giảm dần. Cộng \(\Theta(\log n)\) mức tạo ra \(\Theta(n\log^2 n)\).

## 10. So sánh bậc tiệm cận bằng giới hạn

Một cách kiểm tra khoảng cách đa thức là xét tỷ số:

\[
\frac{f(n)}{n^d}.
\]

- Nếu tỷ số bị chặn trên bởi \(O(n^{-\varepsilon})\) với \(\varepsilon>0\), có khoảng cách đa thức về phía nhỏ.
- Nếu tỷ số bị chặn dưới bởi \(\Omega(n^\varepsilon)\), có khoảng cách đa thức về phía lớn.
- Nếu tỷ số chỉ là \(\log^k n\), \(1/\log^k n\), hoặc một hàm tăng/giảm chậm hơn mọi lũy thừa dương của \(n\), thì không có khoảng cách đa thức theo nghĩa trên.

Ví dụ:

| \(f(n)\) so với \(n^d\) | Thứ tự | Khoảng cách đa thức? |
|---|---|---|
| \(n^{d-1}\) | Nhỏ hơn | Có, \(\varepsilon=1\) |
| \(n^d/\log n\) | Nhỏ hơn | Không |
| \(n^d\) | Cùng bậc | Không |
| \(n^d\log n\) | Lớn hơn | Không |
| \(n^{d+1/2}\) | Lớn hơn | Có, \(\varepsilon=1/2\) |

Cần lưu ý rằng chỉ so sánh tỷ số không thay thế các giả định khác của định lý. Đặc biệt, trường hợp 3 còn yêu cầu điều kiện chính quy.

## 11. Vì sao điều kiện chính quy ở trường hợp 3 quan trọng?

Điều kiện:

\[
a f(n/b)\le c f(n),\qquad c<1
\]

giúp bảo đảm tổng chi phí của các mức dưới không vượt quá một cấp số nhân giảm từ chi phí gốc.

Nếu \(f\) tăng đều như \(n^{d+\varepsilon}\), điều kiện thường được thỏa. Nhưng một hàm có thể lớn hơn \(n^d\) một khoảng cách đa thức ở nhiều điểm mà vẫn dao động mạnh, khiến một số kích thước con có chi phí rất lớn.

Vì vậy, chỉ biết:

\[
f(n)=\Omega(n^{d+\varepsilon})
\]

không đủ để kết luận \(T(n)=\Theta(f(n))\) cho mọi hàm tùy ý.

### 11.1. Kiểm tra với hàm lũy thừa

Nếu:

\[
f(n)=n^{d+\varepsilon},
\]

thì:

\[
\begin{aligned}
a f(n/b)
&=a(n/b)^{d+\varepsilon}\\
&=\frac{a}{b^{d+\varepsilon}}n^{d+\varepsilon}\\
&=b^{-\varepsilon}f(n).
\end{aligned}
\]

Vì \(b>1\) và \(\varepsilon>0\), ta có:

\[
c=b^{-\varepsilon}<1.
\]

Do đó điều kiện chính quy được thỏa.

### 11.2. Không được bỏ điều kiện trong một bài giải

Khi dùng trường hợp 3, cần ghi cả hai bước:

1. Chứng minh \(f(n)=\Omega(n^{d+\varepsilon})\) với một \(\varepsilon>0\).
2. Chứng minh tồn tại \(c<1\) sao cho \(a f(n/b)\le c f(n)\) khi \(n\) đủ lớn.

Nếu thiếu bước thứ hai, kết luận \(\Theta(f(n))\) chưa được biện minh bởi phiên bản định lý này.

## 12. Khi hàm f dao động hoặc không đơn điệu

Các phát biểu Master thường được trình bày cho hàm chi phí không âm và có hành vi tăng đủ đều. Nếu \(f(n)\) dao động mạnh, việc chỉ so sánh \(f(n)\) với \(n^d\) tại cùng một \(n\) có thể không mô tả được tổng chi phí ở các kích thước \(n/b,n/b^2,\ldots\).

Ví dụ, một hàm có thể rất nhỏ ở các lũy thừa của \(b\) nhưng rất lớn ở các kích thước nằm giữa. Cây đệ quy chỉ ghé thăm một dãy kích thước cụ thể; chi phí tại các điểm được ghé thăm mới quyết định tổng.

Trong tình huống này:

- Viết lại truy hồi với đúng miền kích thước mà thuật toán tạo ra.
- Tính chi phí theo từng mức hoặc từng nhánh.
- Tìm cận trên cho tổng chi phí.
- Tìm cận dưới bằng các mức hoặc nút có chi phí đủ lớn.
- Không áp dụng trường hợp 3 nếu chưa kiểm tra điều kiện chính quy.

Nếu không thể chứng minh điều kiện của định lý Master, cây đệ quy hoặc phương pháp thế thường là lựa chọn an toàn hơn.

## 13. Phân biệt “lớn hơn”, “nhỏ hơn” và “cách nhau đa thức”

Ba khái niệm cần được tách biệt:

**Nhỏ hơn theo little-o:**

\[
f(n)=o(n^d)
\]

chỉ có nghĩa tỷ số \(f(n)/n^d\) tiến về 0. Nó không nói tỷ số giảm nhanh như một lũy thừa âm của \(n\).

**Lớn hơn theo little-omega:**

\[
f(n)=\omega(n^d)
\]

chỉ có nghĩa tỷ số \(f(n)/n^d\) tăng không bị chặn. Nó không nói tỷ số tăng nhanh như một lũy thừa dương của \(n\).

**Khoảng cách đa thức:**

\[
f(n)=O(n^{d-\varepsilon})
\quad\text{hoặc}\quad
f(n)=\Omega(n^{d+\varepsilon})
\]

yêu cầu tốc độ nhỏ hơn hoặc lớn hơn đủ mạnh để cách nhau bởi một lũy thừa dương của \(n\).

Ví dụ:

\[
\frac{n}{\log n}=o(n),
\qquad
n\log n=\omega(n),
\]

nhưng hai hàm này đều không cách \(n\) một khoảng cách đa thức.

## 14. Quy trình áp dụng định lý Master

Với một truy hồi, có thể làm theo trình tự:

1. **Đưa truy hồi về dạng phù hợp.** Xác định \(a\), \(b\), \(f(n)\), trường hợp cơ sở và miền kích thước.
2. **Tính số mũ chuẩn.** Tính \(d=\log_b a\), từ đó có hàm chuẩn \(n^d\).
3. **So sánh tỷ số.** Xét \(f(n)/n^d\), không chỉ nhìn xem \(f\) lớn hay nhỏ.
4. **Tìm khoảng cách đa thức.** Kiểm tra có epsilon cố định để \(f=O(n^{d-\varepsilon})\) hoặc \(f=\Omega(n^{d+\varepsilon})\) hay không.
5. **Kiểm tra trường hợp cân bằng.** Nếu \(f(n)=\Theta(n^d\log^k n)\) với \(k\ge0\), dùng trường hợp 2.
6. **Kiểm tra điều kiện chính quy.** Nếu định dùng trường hợp 3, chứng minh \(a f(n/b)\le c f(n)\) với \(c<1\).
7. **Nếu không khớp, dựng cây đệ quy.** Tính tổng chi phí từng mức, bao gồm lá.
8. **Kết luận đúng loại cận.** Chỉ ghi \(\Theta\) khi có cả cận trên và cận dưới; nếu chỉ chứng minh một phía, ghi \(O\) hoặc \(\Omega\).

## 15. Bảng ví dụ tổng hợp

Các ví dụ sau đều dùng \(T(n)=2T(n/2)+f(n)\), nên \(d=\log_2 2=1\) và hàm chuẩn là \(n\).

| Chi phí \(f(n)\) | Quan hệ với \(n\) | Kết quả |
|---|---|---|
| \(1\) | Nhỏ hơn đa thức | \(\Theta(n)\) |
| \(n^{1/2}\) | Nhỏ hơn đa thức | \(\Theta(n)\) |
| \(n\) | Cùng bậc | \(\Theta(n\log n)\) |
| \(n\log n\) | Lớn hơn nhưng không có khoảng cách đa thức | \(\Theta(n\log^2 n)\) |
| \(n/\log n\) | Nhỏ hơn nhưng không có khoảng cách đa thức | \(\Theta(n\log\log n)\) |
| \(n/\log^2 n\) | Nhỏ hơn nhưng không có khoảng cách đa thức | \(\Theta(n)\) |
| \(n^{3/2}\) | Lớn hơn đa thức, chính quy | \(\Theta(n^{3/2})\) |
| \(n^2\) | Lớn hơn đa thức, chính quy | \(\Theta(n^2)\) |

Bảng này giả sử các hàm được xác định hợp lý ở kích thước nhỏ, chẳng hạn thay \(\log n\) bằng \(\log(n+2)\) khi cần tránh mẫu số bằng 0. Các kết quả trung gian có thể được suy ra bằng cây đệ quy; chúng không phải tất cả đều thuộc ba trường hợp cơ bản của phiên bản Master đơn giản.

## 16. Những sai lầm thường gặp

- **Chỉ so sánh \(f(n)>n^d\) hay \(f(n)<n^d\).** Cần kiểm tra có khoảng cách đa thức hay chỉ khác bởi logarit.
- **Chọn epsilon phụ thuộc \(n\).** Epsilon trong điều kiện khoảng cách đa thức phải là hằng số dương.
- **Dùng trường hợp 1 cho \(n^d/\log n\).** Hàm này nhỏ hơn \(n^d\) nhưng không nhỏ hơn một lũy thừa đa thức cố định.
- **Dùng trường hợp 3 cho \(n^d\log n\).** Hàm lớn hơn \(n^d\), nhưng không lớn hơn một khoảng cách đa thức và điều kiện chính quy dạng chuẩn cũng không có cận \(c<1\) cố định.
- **Quên điều kiện chính quy.** Trường hợp 3 yêu cầu thêm điều kiện giảm hình học của chi phí các mức.
- **Bỏ qua chi phí lá.** Ngay cả khi tổng chi phí nút trong nhỏ, lá vẫn có thể đóng góp \(\Theta(n^d)\).
- **Chỉ xét một mức.** Tổng thời gian là tổng chi phí của tất cả các mức và lá.
- **Áp dụng Master cho truy hồi không đúng dạng.** Nếu số nhánh, kích thước con hoặc chi phí thay đổi, cần chứng minh điều kiện hoặc dùng cây đệ quy.
- **Nhầm little-o với khoảng cách đa thức.** \(o(n^d)\) yếu hơn \(O(n^{d-\varepsilon})\).
- **Kết luận \(\Theta\) từ một cận.** Phải có cả cận trên và cận dưới.

## 17. Bài tập tự kiểm tra

1. Với \(T(n)=4T(n/2)+n\), hãy xác định \(a\), \(b\), \(d\) và trường hợp Master.
2. Với \(T(n)=2T(n/2)+n^2\), kiểm tra điều kiện khoảng cách đa thức và điều kiện chính quy.
3. Vì sao \(n/\log n\) nhỏ hơn \(n\) nhưng không thỏa điều kiện trường hợp 1?
4. Vì sao \(n\log n\) lớn hơn \(n\) nhưng không thỏa điều kiện khoảng cách đa thức của trường hợp 3?
5. Giải \(T(n)=2T(n/2)+n\log n\).
6. Giải \(T(n)=2T(n/2)+n/\log n\) bằng tổng chi phí theo mức.
7. Với \(T(n)=2T(n/2)+n/\log^2 n\), vì sao kết quả vẫn là \(\Theta(n)\)?
8. Nêu điều kiện chính quy và giải thích vai trò của hằng số \(c<1\).
9. Nếu \(f(n)=\Omega(n^{d+\varepsilon})\) nhưng không chứng minh được điều kiện chính quy, có thể kết luận ngay \(T(n)=\Theta(f(n))\) theo trường hợp 3 không?
10. Khi không thuộc trường hợp nào của phiên bản Master đang dùng, nên làm gì?

**Đáp án gợi ý**

1. \(a=4\), \(b=2\), \(d=2\). Vì \(f(n)=n=O(n^{2-1})\), trường hợp 1 cho \(T(n)=\Theta(n^2)\).
2. \(d=1\), \(f(n)=n^2=\Omega(n^{1+1})\). Ta có \(2f(n/2)=n^2/2\), nên điều kiện chính quy đúng với \(c=1/2\); kết quả \(\Theta(n^2)\).
3. Vì với mọi \(\varepsilon>0\), tỷ số \((n/\log n)/n^{1-\varepsilon}=n^\varepsilon/\log n\) tăng không bị chặn.
4. Vì với mọi \(\varepsilon>0\), tỷ số \(n\log n/n^{1+\varepsilon}=\log n/n^\varepsilon\) tiến về 0.
5. \(d=1\), \(f(n)=n\log n\), tương ứng \(k=1\) trong trường hợp 2; kết quả \(\Theta(n\log^2 n)\).
6. Tổng chi phí các mức trong tỷ lệ với \(n\sum_{j=1}^{\log n}1/j=\Theta(n\log\log n)\); lá tốn \(\Theta(n)\), nên tổng là \(\Theta(n\log\log n)\).
7. Tổng các mức trong tỷ lệ với \(n\sum_{j=1}^{\log n}1/j^2=O(n)\), còn lá tốn \(\Theta(n)\); kết quả là \(\Theta(n)\).
8. Cần \(a f(n/b)\le c f(n)\) với \(c<1\). Điều kiện này làm tổng chi phí các mức giảm theo cấp số nhân, nên bị chặn bởi hằng số nhân với chi phí ở gốc.
9. Không. Trường hợp 3 của định lý yêu cầu cả khoảng cách đa thức và điều kiện chính quy.
10. Dựng cây đệ quy, tính tổng chi phí từng mức và lá, hoặc dùng phương pháp thế/phiên bản định lý mở rộng với điều kiện đã được chứng minh.

## 18. Ghi nhớ

Định lý Master không chia mọi hàm thành hai nhóm đơn giản: lớn hơn và nhỏ hơn \(n^{\log_b a}\). Trường hợp 1 và 3 đòi hỏi một khoảng cách đa thức với epsilon dương cố định; trường hợp 3 còn cần điều kiện chính quy. Những hàm chỉ khác hàm chuẩn bởi logarit có thể làm chi phí tích lũy qua nhiều mức và tạo ra kết quả như \(n\log n\), \(n\log^2 n\) hoặc \(n\log\log n\).

Khi giải truy hồi, hãy tính \(d=\log_b a\), so sánh tỷ số \(f(n)/n^d\), kiểm tra khoảng cách đa thức và điều kiện chính quy, rồi mới chọn trường hợp. Nếu không thỏa điều kiện, hãy quay về cây đệ quy để cộng chi phí ở từng mức và cả lá.
