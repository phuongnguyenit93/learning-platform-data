# Trường hợp biên dẫn đến log log n

Trong định lý Master, trường hợp cân bằng xuất hiện khi công việc ngoài các lời gọi đệ quy có cùng bậc với tổng công việc mà các bài toán con có thể gánh ở một mức. Nếu chi phí mỗi nút là \(\Theta(n^p)\), với \(p=\log_b a\), thì mỗi mức của cây đệ quy tốn \(\Theta(n^p)\). Có \(\Theta(\log n)\) mức, nên tổng thời gian là \(\Theta(n^p\log n)\).

Một trường hợp nằm sát ranh giới đó xảy ra khi chi phí mỗi nút nhỏ hơn một hệ số logarit:

\[
f(n)=\Theta\left(\frac{n^p}{\log n}\right).
\]

Khi cộng chi phí các mức, hệ số \(1/\log n\) thay đổi theo kích thước bài toán con. Tổng thu được không còn là một số hạng logarit thông thường mà là chuỗi điều hòa, có tổng tăng như \(\log\log n\). Vì vậy truy hồi có nghiệm:

\[
T(n)=\Theta(n^p\log\log n).
\]

Đây là trường hợp biên quan trọng khi mở rộng định lý Master. Bài học này dùng cây đệ quy để chứng minh kết quả, giải thích vì sao định lý Master cơ bản không phân loại trực tiếp được trường hợp này, và tổng quát hóa cho các lũy thừa khác nhau của logarit ở mẫu số.

Sau bài học, người học có thể:

- Xác định số mũ cân bằng \(p=\log_b a\) trong truy hồi Master.
- Tính chi phí tổng tại một mức của cây đệ quy.
- Giải thích vì sao \(f(n)=\Theta(n^p/\log n)\) tạo ra chuỗi điều hòa.
- Chứng minh kết quả \(\Theta(n^p\log\log n)\).
- Phân biệt trường hợp biên này với trường hợp cân bằng \(\Theta(n^p)\).
- Tổng quát hóa cho \(f(n)=\Theta(n^p/(\log n)^q)\).
- Nhận biết giới hạn của định lý Master cơ bản và chọn cách phân tích phù hợp.

## 1. Đặt bài toán và xác định số mũ cân bằng

Xét hệ thức truy hồi:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a>1\), \(b>1\) là các hằng số và trường hợp cơ sở có chi phí \(\Theta(1)\). Để đơn giản khi dựng cây, trước hết giả sử \(n=b^L\), với:

\[
L=\log_b n.
\]

Số bài toán con ở mỗi nút là \(a\), còn kích thước mỗi bài toán con giảm từ \(m\) xuống \(m/b\).

Sau \(i\) mức:

- Có \(a^i\) nút.
- Mỗi nút xử lý đầu vào kích thước \(n/b^i\).
- Chi phí ngoài lời gọi đệ quy tại mỗi nút là \(f(n/b^i)\).

Số mũ cân bằng được định nghĩa:

\[
p=\log_b a.
\]

Từ đó:

\[
a=b^p.
\]

Đại lượng \(n^p\) là tổng quy mô công việc đặc trưng khi mỗi mức có chi phí cân bằng. Thật vậy, nếu chi phí mỗi nút là \(\Theta(m^p)\), tổng chi phí tại mức \(i\) là:

\[
a^i\left(\frac{n}{b^i}\right)^p
=\frac{a^i n^p}{b^{ip}}
=n^p,
\]

vì \(a=b^p\). Do đó, mỗi mức có chi phí \(\Theta(n^p)\), và với \(\Theta(\log n)\) mức, ta thu được \(\Theta(n^p\log n)\).

## 2. Trường hợp biên: chi phí mỗi nút là n mũ p chia log n

Bây giờ xét trường hợp:

\[
T(n)=aT(n/b)+
\Theta\left(\frac{n^p}{\log n}\right),
\qquad p=\log_b a.
\]

Ở mức \(i\), kích thước bài toán con là \(n/b^i\). Chi phí của một nút tại mức này là:

\[
f(n/b^i)
=\Theta\left(
\frac{(n/b^i)^p}{\log(n/b^i)}
\right).
\]

Có \(a^i\) nút, nên tổng chi phí mức \(i\) là:

\[
\begin{aligned}
W_i
&=a^i f(n/b^i)\\
&=\Theta\left(
\frac{a^i(n/b^i)^p}{\log(n/b^i)}
\right).
\end{aligned}
\]

Dùng \(a=b^p\), phần tử ở tử số rút gọn:

\[
a^i(n/b^i)^p=n^p.
\]

Vì \(n=b^L\), ta có:

\[
\log_b(n/b^i)=L-i.
\]

Cơ số logarit chỉ tạo ra một hệ số hằng số, nên có thể viết:

\[
\boxed{W_i=\Theta\left(\frac{n^p}{L-i}\right)}.
\]

Điểm khác biệt so với trường hợp cân bằng thông thường nằm ở mẫu số \(L-i\). Khi đi xuống cây, kích thước bài toán con nhỏ dần, logarit của kích thước cũng nhỏ dần; vì thế chi phí tổng tại các mức tăng dần khi tiến gần đến lá.

## 3. Cộng chi phí các mức tạo thành chuỗi điều hòa

Cây đệ quy có \(L=\log_b n\) mức trước khi đến các lá. Tổng chi phí của các nút trong là:

\[
\begin{aligned}
W_{\text{internal}}
&=\sum_{i=0}^{L-1}W_i\\
&=\Theta\left(
n^p\sum_{i=0}^{L-1}\frac{1}{L-i}
\right).
\end{aligned}
\]

Đổi chỉ số \(j=L-i\), ta được:

\[
W_{\text{internal}}
=\Theta\left(
n^p\sum_{j=1}^{L}\frac1j
\right).
\]

Tổng:

\[
H_L=\sum_{j=1}^{L}\frac1j
\]

được gọi là số điều hòa thứ \(L\). Ta biết:

\[
H_L=\Theta(\log L).
\]

Có thể thấy điều này bằng cách so sánh tổng với tích phân:

\[
\int_1^{L+1}\frac{dx}{x}
\le H_L
\le 1+\int_1^L\frac{dx}{x}.
\]

Hai vế đều có bậc \(\Theta(\log L)\). Vì \(L=\log_b n\), suy ra:

\[
\log L=\Theta(\log\log n).
\]

Do đó:

\[
W_{\text{internal}}
=\Theta(n^p\log\log n).
\]

Đây là nguồn gốc của số hạng \(\log\log n\): không phải do số mức của cây chỉ còn log-log, mà do tổng chi phí của các mức tạo thành chuỗi điều hòa.

## 4. Chi phí ở lá và kết quả cuối cùng

Ở độ sâu \(L\), mỗi bài toán con có kích thước 1. Số lá là:

\[
a^L=a^{\log_b n}
=n^{\log_b a}
=n^p.
\]

Mỗi lá có chi phí cơ sở \(\Theta(1)\), nên:

\[
W_{\text{leaves}}=\Theta(n^p).
\]

Chi phí lá nhỏ hơn bậc \(\Theta(n^p\log\log n)\) của các nút trong cây khi \(n\) đủ lớn. Vì vậy tổng thời gian là:

\[
\begin{aligned}
T(n)
&=W_{\text{internal}}+W_{\text{leaves}}\\
&=\Theta(n^p\log\log n)+\Theta(n^p)\\
&=\boxed{\Theta(n^p\log\log n)}.
\end{aligned}
\]

Kết quả áp dụng với \(a,b\) cố định, \(p=\log_b a\), chi phí ngoài lời gọi con có bậc \(\Theta(n^p/\log n)\), và các điều kiện cơ sở phù hợp.

## 5. Ví dụ 1: hai bài toán con, chia đôi kích thước

Xét:

\[
T(n)=2T(n/2)+\Theta(n/\log n).
\]

Ta có \(a=2\), \(b=2\), do đó:

\[
p=\log_2 2=1.
\]

Chi phí ngoài lời gọi con là:

\[
f(n)=\Theta(n/\log n)
=\Theta(n^p/\log n).
\]

Đây chính là trường hợp biên. Theo kết quả vừa chứng minh:

\[
\boxed{T(n)=\Theta(n\log\log n)}.
\]

Có thể kiểm tra trực tiếp ở mức \(i\):

- Số nút: \(2^i\).
- Kích thước mỗi nút: \(n/2^i\).
- Chi phí mỗi nút: \(\Theta((n/2^i)/\log(n/2^i))\).

Tổng chi phí mức:

\[
W_i
=\Theta\left(
\frac{n}{\log(n/2^i)}
\right).
\]

Cộng từ mức đầu đến sát lá tạo ra \(n\) nhân với tổng điều hòa, tức \(\Theta(n\log\log n)\).

## 6. Ví dụ 2: bốn bài toán con, chia đôi kích thước

Xét:

\[
T(n)=4T(n/2)+\Theta(n^2/\log n).
\]

Ở đây \(a=4\), \(b=2\), nên:

\[
p=\log_2 4=2.
\]

Ta có:

\[
f(n)=\Theta(n^2/\log n)
=\Theta(n^p/\log n).
\]

Vì vậy:

\[
\boxed{T(n)=\Theta(n^2\log\log n)}.
\]

Ở mỗi mức, số nút tăng theo \(4^i\), nhưng kích thước mỗi bài toán con giảm theo \(2^i\). Do \(4^i=(2^i)^2\), phần số nút và bình phương kích thước triệt tiêu đúng như số mũ cân bằng \(p=2\). Chỉ còn mẫu số logarit thay đổi theo mức, tạo ra chuỗi điều hòa.

## 7. So sánh với trường hợp cân bằng thông thường

Hai truy hồi sau chỉ khác nhau một hệ số logarit ở chi phí mỗi nút:

\[
T_1(n)=aT_1(n/b)+\Theta(n^p)
\]

và:

\[
T_2(n)=aT_2(n/b)+
\Theta\left(\frac{n^p}{\log n}\right),
\]

với \(p=\log_b a\).

Ở truy hồi thứ nhất, tổng chi phí mỗi mức là \(\Theta(n^p)\). Có \(\Theta(\log n)\) mức, nên:

\[
T_1(n)=\Theta(n^p\log n).
\]

Ở truy hồi thứ hai, chi phí mỗi mức là:

\[
\Theta\left(\frac{n^p}{L-i}\right).
\]

Cộng các mức tạo thành chuỗi điều hòa:

\[
T_2(n)=\Theta(n^p\log\log n).
\]

| Đặc điểm | Cân bằng thông thường | Trường hợp biên |
|---|---|---|
| Chi phí mỗi nút | \(\Theta(n^p)\) | \(\Theta(n^p/\log n)\) |
| Chi phí mức \(i\) | \(\Theta(n^p)\) | \(\Theta(n^p/(L-i))\) |
| Tổng qua các mức | \(\Theta(n^p\log n)\) | \(\Theta(n^p\log\log n)\) |
| Tổng dạng | Số mức nhân chi phí mỗi mức | \(n^p\) nhân tổng điều hòa |

Không thể chỉ lấy chi phí ở mức gốc rồi nhân với số mức trong trường hợp biên, vì chi phí mỗi mức không còn bằng nhau.

## 8. Tổng quát hóa: chia cho lũy thừa của log n

Xét rộng hơn:

\[
T(n)=aT(n/b)+
\Theta\left(\frac{n^p}{(\log n)^q}\right),
\qquad q\ge0,
\]

với \(p=\log_b a\).

Tương tự phần trước, tổng chi phí mức \(i\) là:

\[
W_i
=\Theta\left(
\frac{n^p}{(L-i)^q}
\right).
\]

Cộng qua các mức:

\[
W_{\text{internal}}
=\Theta\left(
n^p\sum_{j=1}^{L}\frac1{j^q}
\right).
\]

Tổng \(\sum_{j=1}^{L}1/j^q\) có ba hành vi:

- Nếu \(0\le q<1\), tổng tăng như \(\Theta(L^{1-q})\).
- Nếu \(q=1\), tổng điều hòa tăng như \(\Theta(\log L)\).
- Nếu \(q>1\), tổng bị chặn bởi một hằng số, tức \(\Theta(1)\).

Thay \(L=\Theta(\log n)\), đồng thời cộng chi phí lá \(\Theta(n^p)\), ta có:

\[
T(n)=
\begin{cases}
\Theta\left(n^p(\log n)^{1-q}\right),
&0\le q<1,\\[4pt]
\Theta(n^p\log\log n),
&q=1,\\[4pt]
\Theta(n^p),
&q>1.
\end{cases}
\]

Bảng sau giúp nhận ra ranh giới:

| Chi phí mỗi nút \(f(n)\) | Tổng thời gian |
|---|---|
| \(\Theta(n^p)\) | \(\Theta(n^p\log n)\) |
| \(\Theta(n^p/\sqrt{\log n})\) | \(\Theta(n^p\sqrt{\log n})\) |
| \(\Theta(n^p/\log n)\) | \(\Theta(n^p\log\log n)\) |
| \(\Theta(n^p/(\log n)^2)\) | \(\Theta(n^p)\) |

\(q=1\) là ranh giới giữa tổng phân kỳ chậm và tổng bị chặn. Chính tại đó, số hạng log-log xuất hiện.

## 9. Vì sao định lý Master cơ bản không phân loại trực tiếp trường hợp này?

Định lý Master cơ bản thường trình bày ba vùng so sánh \(f(n)\) với \(n^p\):

1. \(f(n)\) nhỏ hơn \(n^p\) theo một khoảng cách đa thức cố định.
2. \(f(n)=\Theta(n^p)\), tức trường hợp cân bằng.
3. \(f(n)\) lớn hơn \(n^p\) theo một khoảng cách đa thức và thỏa điều kiện chính quy.

Với:

\[
f(n)=\Theta(n^p/\log n),
\]

ta thấy \(f(n)\) nhỏ hơn \(n^p\), nhưng không nhỏ hơn \(n^p\) theo một thừa số \(n^\varepsilon\) với \(\varepsilon>0\) cố định. Thật vậy:

\[
\frac{n^p/\log n}{n^{p-\varepsilon}}
=\frac{n^\varepsilon}{\log n}
\longrightarrow\infty.
\]

Vì vậy điều kiện của trường hợp 1 không thỏa. Mặt khác, \(f(n)\) cũng không phải \(\Theta(n^p)\), nên không thuộc trường hợp cân bằng cơ bản.

Một mở rộng cho trường hợp cân bằng có thể xử lý \(f(n)=\Theta(n^p(\log n)^k)\) với \(k\ge0\), cho kết quả \(\Theta(n^p(\log n)^{k+1})\). Nhưng ở đây số mũ logarit là \(-1\), nằm đúng tại biên mà tổng theo mức trở thành chuỗi điều hòa. Cần cộng chi phí từng mức hoặc dùng một định lý mở rộng có giả thiết bao phủ trường hợp này.

## 10. Vai trò của số hạng cơ sở và phép làm tròn

Phân tích cây ở trên giả sử \(n=b^L\) để kích thước mỗi mức có dạng chính xác \(n/b^i\). Với kích thước nguyên bất kỳ, truy hồi thường dùng:

\[
T(n)=aT(\lfloor n/b\rfloor)+f(n)
\]

hoặc dùng ceiling. Phép làm tròn làm thay đổi kích thước ở một lượng nhỏ, nhưng không thay đổi số mức \(\Theta(\log n)\) và cũng không làm mất dạng tổng điều hòa.

Cần xác định rõ:

- Ngưỡng kích thước nhỏ nhất được xem là trường hợp cơ sở.
- Chi phí cơ sở có bị chặn bởi hằng số hay không.
- \(f(n)=\Theta(n^p/\log n)\) được hiểu trên miền đủ lớn, chẳng hạn \(n\ge2\).
- Các hằng số \(a,b\) có cố định và kích thước bài toán con có giảm đúng theo tỷ lệ yêu cầu không.

Chi phí lá là \(\Theta(n^p)\), nên không thể bỏ qua trong mọi phân tích. Trong trường hợp biên \(q=1\), nó thấp hơn tổng chi phí nút trong bởi một thừa số \(\log\log n\), nhưng vẫn là một thành phần của tổng.

## 11. Thời gian và bộ nhớ không có cùng kết luận

Cây đệ quy của truy hồi \(T(n)=aT(n/b)+f(n)\) có độ sâu \(\Theta(\log n)\). Nếu thực thi đệ quy theo kiểu depth-first và mỗi khung lời gọi dùng bộ nhớ hằng số, ngăn xếp lời gọi thường cần \(O(\log n)\) bộ nhớ.

Trong khi đó, tổng thời gian ở trường hợp biên là \(\Theta(n^p\log\log n)\). Không được lấy số mức hoặc bộ nhớ ngăn xếp để suy ra tổng thời gian.

Nếu các bài toán con được chạy song song, số lời gọi đang hoạt động cùng lúc và bộ nhớ đỉnh có thể lớn hơn cách thực thi tuần tự. Khi đánh giá một triển khai thực tế, cần phân tích riêng:

- Tổng công việc của toàn bộ cây.
- Độ sâu và bộ nhớ ngăn xếp.
- Số bài toán con chạy đồng thời.
- Dữ liệu tạm được giữ tại các nút.
- Chi phí cấp phát, sao chép và I/O.

## 12. Quy trình nhận diện trường hợp log log n

Khi gặp một truy hồi chia để trị có vẻ gần với trường hợp cân bằng, hãy thực hiện:

1. **Đưa truy hồi về dạng chuẩn.** Xác định \(a\), \(b\), \(f(n)\) và trường hợp cơ sở.
2. **Tính số mũ cân bằng.** Đặt \(p=\log_b a\).
3. **So sánh \(f(n)\) với \(n^p\).** Kiểm tra có dạng \(n^p/\log n\), \(n^p/(\log n)^q\), hay một dạng khác không.
4. **Tính chi phí một mức.** Nhân số nút \(a^i\) với chi phí của một nút ở kích thước \(n/b^i\).
5. **Rút gọn bằng \(a=b^p\).** Xem phần lũy thừa triệt tiêu như thế nào.
6. **Cộng chi phí các mức.** Nếu xuất hiện \(\sum 1/j\), dùng kết quả chuỗi điều hòa \(H_L=\Theta(\log L)\).
7. **Đổi \(L\) về \(n\).** Với \(L=\Theta(\log n)\), ta có \(\log L=\Theta(\log\log n)\).
8. **Cộng chi phí lá.** Kiểm tra xem nó cùng bậc hay thấp hơn tổng các mức trong.
9. **Kiểm tra giả thiết.** Xử lý phép làm tròn, miền \(n\), chi phí cơ sở và các điều kiện của định lý được dùng.

## 13. Các lỗi thường gặp

**Nhân chi phí mức gốc với số mức.** Ở trường hợp biên, chi phí mức \(i\) là \(\Theta(n^p/(L-i))\), không phải hằng số \(\Theta(n^p/\log n)\) giống nhau ở mọi mức.

**Kết luận \(\Theta(n^p\log n)\) như trường hợp cân bằng thông thường.** Chi phí mỗi nút đã giảm một thừa số logarit. Tổng qua các mức là chuỗi điều hòa nên chỉ tạo ra \(\log\log n\).

**Áp dụng trường hợp 1 của Master cơ bản.** \(n^p/\log n\) không nhỏ hơn \(n^p\) theo một thừa số \(n^\varepsilon\) cố định. Điều kiện đa thức nhỏ hơn không thỏa.

**Bỏ qua số mũ \(p\).** Phải tính \(p=\log_b a\) trước. Nếu dùng nhầm \(n\) thay cho \(n^p\), chi phí mỗi mức sẽ không được rút gọn đúng.

**Nhầm chuỗi điều hòa với chuỗi hình học.** Tổng \(\sum 1/j\) tăng như \(\log L\), trong khi tổng hình học có công bội nhỏ hơn 1 bị chặn. Hai dạng tổng cho kết quả khác nhau.

**Quên chi phí lá.** Lá đóng góp \(\Theta(n^p)\). Ở trường hợp \(q=1\), thành phần này thấp hơn \(\Theta(n^p\log\log n)\), nhưng cần được so sánh rõ ràng.

**Bỏ qua cơ số logarit.** Đổi cơ số logarit chỉ nhân với hằng số dương, nên không đổi lớp \(\Theta\), nhưng cần giữ quy ước nhất quán trong các phép biến đổi.

## 14. Tự kiểm tra cách hiểu

**Tình huống 1.** Với \(T(n)=2T(n/2)+n/\log n\), số mũ cân bằng \(p\) bằng bao nhiêu và thời gian là gì? Ta có \(p=\log_2 2=1\), nên \(T(n)=\Theta(n\log\log n)\).

**Tình huống 2.** Với \(T(n)=4T(n/2)+n^2/\log n\), vì sao kết quả là \(\Theta(n^2\log\log n)\)? Vì \(p=\log_2 4=2\); chi phí mức \(i\) là \(\Theta(n^2/(L-i))\), tổng theo chuỗi điều hòa.

**Tình huống 3.** Nếu \(f(n)=\Theta(n^p)\), tổng thời gian có phải \(\Theta(n^p\log\log n)\) không? Không. Chi phí mỗi mức là \(\Theta(n^p)\), nên có \(\Theta(\log n)\) mức và tổng là \(\Theta(n^p\log n)\).

**Tình huống 4.** Nếu \(f(n)=\Theta(n^p/(\log n)^2)\), tổng chi phí các mức có bậc nào? Chuỗi \(\sum 1/j^2\) hội tụ, nên tổng các nút trong là \(\Theta(n^p)\); chi phí lá cũng \(\Theta(n^p)\), do đó \(T(n)=\Theta(n^p)\).

**Tình huống 5.** Vì sao \(n^p/\log n\) không thuộc trường hợp 1 cơ bản? Vì với mọi \(\varepsilon>0\), tỷ số \((n^p/\log n)/n^{p-\varepsilon}=n^\varepsilon/\log n\) tăng không giới hạn, nên không có cận \(O(n^{p-\varepsilon})\).

**Tình huống 6.** Thành phần \(\log\log n\) xuất hiện từ số mức hay từ tổng chi phí? Nó xuất hiện từ tổng chuỗi điều hòa qua các mức. Số mức của cây vẫn là \(\Theta(\log n)\).

## Kết luận

Với truy hồi cân bằng \(T(n)=aT(n/b)+f(n)\), đặt \(p=\log_b a\). Khi \(f(n)=\Theta(n^p/\log n)\), tổng chi phí mức \(i\) là \(\Theta(n^p/(L-i))\), với \(L=\log_b n\). Cộng các mức tạo thành chuỗi điều hòa \(\sum_{j=1}^{L}1/j=\Theta(\log L)\), nên tổng thời gian là \(\Theta(n^p\log\log n)\). Đây là trường hợp biên giữa tổng cân bằng \(\Theta(n^p\log n)\) và tổng bị chặn \(\Theta(n^p)\) khi mẫu số chứa lũy thừa logarit lớn hơn 1.
