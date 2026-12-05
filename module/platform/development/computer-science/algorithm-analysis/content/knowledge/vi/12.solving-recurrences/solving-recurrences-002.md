# Đổi biến để đưa truy hồi về dạng dễ phân tích

Một hệ thức truy hồi đôi khi trông phức tạp chỉ vì kích thước bài toán được biểu diễn theo một biến chưa phù hợp. Ví dụ, nếu mỗi lời gọi xử lý một bài toán có kích thước bằng một nửa bài toán trước, số lần chia liên tiếp không tăng tuyến tính theo \(n\), mà tăng theo \(\log n\). Đặt một biến mới bằng logarit của kích thước có thể biến phép chia thành phép trừ một đơn vị, từ đó đưa truy hồi về dạng dễ khai triển hoặc áp dụng công cụ quen thuộc.

Đổi biến là kỹ thuật biến đổi cách biểu diễn kích thước để làm rõ cấu trúc của truy hồi. Ta phải đổi nhất quán mọi đối số đệ quy, chi phí ngoài lời gọi, điều kiện cơ sở và miền giá trị. Nếu chỉ đổi phần \(n\) trong một biểu thức mà quên đổi các thành phần còn lại, nghiệm thu được có thể sai.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, hệ thức truy hồi kết nối cấu trúc đệ quy với thời gian và bộ nhớ. Bài học này trình bày cách chọn biến logarit cho các truy hồi chia theo tỷ lệ hoặc lấy căn, cách xử lý truy hồi giảm theo một bước cố định, cách chuẩn hóa thêm một thừa số để giải truy hồi tuyến tính, và cách kiểm tra điều kiện cơ sở cùng phép làm tròn. Mục tiêu là chọn phép đổi biến dựa trên phép biến đổi kích thước mà thuật toán thực hiện.

## 1. Ý tưởng chung của phép đổi biến

Giả sử \(T(n)\) là chi phí của thuật toán trên đầu vào kích thước \(n\). Một truy hồi có dạng tổng quát:

\[
T(n)=F\big(T(g_1(n)),\ldots,T(g_k(n))\big)+h(n),
\]

trong đó \(g_i(n)\) là kích thước các bài toán con, còn \(h(n)\) là chi phí chia dữ liệu, kết hợp kết quả hoặc xử lý tại nút hiện tại.

Ta chọn một hàm biến đổi đơn điệu \(\phi\), đặt:

\[
n=\phi(m),\qquad S(m)=T(\phi(m)).
\]

Sau đó thay mọi lần xuất hiện của \(T(g_i(n))\) bằng biểu thức theo \(S\). Cụ thể, nếu:

\[
g_i(\phi(m))=\phi(q_i(m)),
\]

thì:

\[
T(g_i(\phi(m)))=S(q_i(m)).
\]

Đồng thời phải thay chi phí ngoài đệ quy:

\[
h(n)=h(\phi(m)).
\]

Kết quả là một truy hồi mới theo \(m\). Sau khi giải \(S(m)\), ta quay lại biến ban đầu bằng cách thay \(m=\phi^{-1}(n)\).

Một phép đổi biến hữu ích thường có các đặc điểm:

- Biến đổi phép chia hoặc phép lấy căn thành một phép toán đơn giản hơn.
- Làm cho kích thước bài toán con giảm theo một quy luật dễ đếm.
- Giữ được quan hệ tăng trưởng khi chuyển nghiệm về biến ban đầu.
- Cho phép mô tả rõ điều kiện cơ sở và miền áp dụng.

## 2. Đổi biến logarit cho truy hồi chia kích thước theo tỷ lệ

Xét truy hồi:

\[
T(n)=T(n/b)+c,\qquad b>1,
\]

với \(T(n)\) có giá trị cơ sở khi kích thước đủ nhỏ và \(c>0\) là hằng số.

Mỗi lời gọi chia kích thước cho \(b\). Sau \(k\) lần:

\[
\frac{n}{b^k}.
\]

Số lần cần thiết để kích thước giảm đến một hằng số thỏa:

\[
\frac{n}{b^k}\le n_0
\quad\Longleftrightarrow\quad
k\ge\log_b(n/n_0).
\]

Vì vậy số mức là \(\Theta(\log n)\). Ta có thể đưa lập luận này thành một phép đổi biến rõ ràng.

Đặt:

\[
m=\log_b n,\qquad n=b^m,
\]

và:

\[
S(m)=T(b^m).
\]

Khi đó:

\[
\begin{aligned}
S(m)
&=T(b^m)\\
&=T(b^m/b)+c\\
&=T(b^{m-1})+c\\
&=S(m-1)+c.
\end{aligned}
\]

Truy hồi mới giảm chỉ số đi một đơn vị. Khai triển:

\[
S(m)=S(m_0)+c(m-m_0)=\Theta(m).
\]

Thay \(m=\log_b n\), ta được:

\[
T(n)=\Theta(\log n).
\]

Đổi biến không làm thay đổi bản chất thuật toán; nó làm số lần chia liên tiếp trở thành số bước giảm đơn vị trong biến mới.

## 3. Ví dụ: truy hồi \(T(n)=T(n/2)+1\)

Giả sử \(n\) là lũy thừa của 2 và:

\[
T(n)=
\begin{cases}
d,&n=1,\\
T(n/2)+1,&n>1.
\end{cases}
\]

Đặt \(n=2^m\), \(S(m)=T(2^m)\). Điều kiện cơ sở \(n=1\) tương ứng \(m=0\), nên:

\[
S(0)=d.
\]

Với \(m>0\):

\[
S(m)=S(m-1)+1.
\]

Khai triển:

\[
S(m)=d+m.
\]

Vì \(m=\log_2 n\):

\[
T(n)=d+\log_2 n=\Theta(\log n).
\]

Nếu không giới hạn \(n\) là lũy thừa của 2, ta có thể dùng \(\lfloor n/2\rfloor\) hoặc \(\lceil n/2\rceil\). Số lần chia cho đến khi đạt một hằng số vẫn là \(\Theta(\log n)\), nhưng cần giữ phép làm tròn trong lập luận hoặc chứng minh bằng cách chặn giữa các kích thước lũy thừa của 2.

## 4. Đổi biến logarit khi kích thước bị lấy căn

Một dạng khác là:

\[
T(n)=T(\sqrt n)+c.
\]

Kích thước giảm bằng căn bậc hai. Dùng trực tiếp biến \(n\) khiến dãy đối số \(n,\sqrt n,n^{1/4},\ldots\) khó đếm hơn. Đặt:

\[
m=\log_2 n,\qquad S(m)=T(2^m).
\]

Ta có:

\[
\sqrt n=\sqrt{2^m}=2^{m/2}.
\]

Do đó:

\[
S(m)=S(m/2)+c.
\]

Số lần chia \(m\) cho 2 đến khi đạt một hằng số là \(\Theta(\log m)\). Suy ra:

\[
S(m)=\Theta(\log m).
\]

Thay \(m=\log_2 n\):

\[
T(n)=\Theta(\log\log n).
\]

Đây là ví dụ quan trọng: nếu mỗi lời gọi lấy căn kích thước, số mức đệ quy thường là logarit của logarit kích thước ban đầu.

## 5. Khi chi phí ngoài đệ quy cũng phụ thuộc vào kích thước

Đổi biến phải áp dụng cả cho \(h(n)\), không chỉ cho đối số của lời gọi đệ quy.

Xét:

\[
T(n)=T(n/2)+\log_2 n,
\]

với \(n=2^m\) và \(T(1)=d\). Đặt \(S(m)=T(2^m)\). Khi đó:

\[
S(m)=S(m-1)+m,\qquad S(0)=d.
\]

Khai triển:

\[
\begin{aligned}
S(m)
&=d+m+(m-1)+\cdots+1\\
&=d+\frac{m(m+1)}2\\
&=\Theta(m^2).
\end{aligned}
\]

Thay lại \(m=\log_2 n\):

\[
T(n)=\Theta((\log n)^2).
\]

Nếu quên đổi \(\log n\) thành \(m\), ta có thể nhầm chi phí mỗi mức là hằng số và kết luận sai thành \(\Theta(\log n)\). Khi đổi biến, mọi thành phần của truy hồi đều phải được biểu diễn trong biến mới.

## 6. Truy hồi lấy căn với chi phí tuyến tính theo logarit

Xét:

\[
T(n)=T(\sqrt n)+\log_2 n.
\]

Đặt \(n=2^m\) và \(S(m)=T(2^m)\). Ta nhận được:

\[
S(m)=S(m/2)+m.
\]

Khai triển theo kích thước:

\[
S(m)=m+\frac m2+\frac m4+\cdots+O(1).
\]

Đây là cấp số nhân có tổng bị chặn bởi \(2m\), nên:

\[
S(m)=\Theta(m).
\]

Do đó:

\[
T(n)=\Theta(\log n).
\]

So sánh với ví dụ trước:

- \(T(n)=T(n/2)+\log n\) tạo ra tổng \(m+(m-1)+\cdots+1=\Theta(m^2)\).
- \(T(n)=T(\sqrt n)+\log n\) tạo ra tổng \(m+m/2+m/4+\cdots=\Theta(m)\).

Sự khác biệt đến từ cách kích thước trong biến logarit giảm: trừ một đơn vị hay chia đôi.

## 7. Dạng tổng quát cho phép chia theo lũy thừa

Nếu kích thước bài toán con là \(n^\alpha\), với \(0<\alpha<1\), đặt:

\[
m=\log_b n,\qquad n=b^m,\qquad S(m)=T(b^m)
\]

Khi đó:

\[
n^\alpha=(b^m)^\alpha=b^{\alpha m},
\]

nên truy hồi biến thành:

\[
S(m)=S(\alpha m)+h(b^m)
\]

nếu chỉ có một bài toán con và chi phí ngoài đệ quy là \(h(n)\).

Số lần lặp phép biến đổi \(m\mapsto\alpha m\) cho đến khi đạt hằng số là nghiệm của:

\[
\alpha^k m=O(1).
\]

Lấy log:

\[
k\log(1/\alpha)=\Theta(\log m).
\]

Vì \(m=\Theta(\log n)\), số mức là:

\[
\Theta(\log\log n).
\]

Nếu chi phí mỗi mức là hằng số, nghiệm thời gian là \(\Theta(\log\log n)\). Nếu chi phí mỗi mức thay đổi, phải cộng các chi phí sau khi đổi biến.

## 8. Đổi biến kết hợp chuẩn hóa thừa số tăng trưởng

Một số truy hồi sau khi đổi biến vẫn còn hệ số nhân ở các lời gọi đệ quy. Ta có thể chuẩn hóa thêm bằng cách chia hàm cần tìm cho một hàm đã chọn.

Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=d,
\]

với \(n=2^m\). Đặt:

\[
S(m)=T(2^m).
\]

Khi đó:

\[
S(m)=2S(m-1)+2^m.
\]

Hệ số 2 trước \(S(m-1)\) khiến việc khai triển trực tiếp tạo ra các lũy thừa 2. Ta chuẩn hóa bằng:

\[
V(m)=\frac{S(m)}{2^m}.
\]

Chia truy hồi cho \(2^m\):

\[
\begin{aligned}
V(m)
&=\frac{2S(m-1)}{2^m}+1\\
&=\frac{S(m-1)}{2^{m-1}}+1\\
&=V(m-1)+1.
\end{aligned}
\]

Do đó \(V(m)=\Theta(m)\), nên:

\[
S(m)=2^mV(m)=\Theta(m2^m).
\]

Vì \(2^m=n\) và \(m=\log_2 n\):

\[
T(n)=\Theta(n\log n).
\]

Phép biến đổi này có hai bước riêng:

1. Đổi \(n=2^m\) để phép chia đôi trở thành giảm một đơn vị.
2. Chia cho \(2^m\) để loại bỏ hệ số nhân trong phần truy hồi đồng nhất.

Đây là một dạng chuẩn hóa thường dùng khi truy hồi có hệ số nhân khớp với tốc độ tăng của một hàm cơ sở.

## 9. Đổi biến để xử lý bước giảm cố định

Không phải truy hồi nào cũng chia kích thước theo tỷ lệ. Xét:

\[
T(n)=T(n-c)+g(n),
\]

trong đó \(c\) là số nguyên dương cố định.

Nếu \(c=1\), truy hồi đã giảm một đơn vị. Nếu \(c>1\), có thể tách các chỉ số theo phần dư modulo \(c\). Với mỗi \(r\in\{0,1,\ldots,c-1\}\), đặt:

\[
S_r(m)=T(cm+r).
\]

Khi đó:

\[
\begin{aligned}
S_r(m)
&=T(cm+r)\\
&=T(cm+r-c)+g(cm+r)\\
&=S_r(m-1)+g(cm+r).
\end{aligned}
\]

Ta thu được \(c\) truy hồi giảm một đơn vị, mỗi truy hồi ứng với một lớp phần dư. Điều kiện cơ sở của từng lớp phải lấy từ giá trị nhỏ nhất trong lớp đó thuộc miền hợp lệ.

Ví dụ:

\[
T(n)=T(n-3)+n,\qquad n>3.
\]

Với một lớp phần dư cố định \(r\), đặt \(S_r(m)=T(3m+r)\). Ta có:

\[
S_r(m)=S_r(m-1)+(3m+r).
\]

Khai triển tổng các số hạng tuyến tính cho:

\[
S_r(m)=\Theta(m^2).
\]

Vì \(m=\Theta(n)\) khi \(c=3\) cố định, suy ra:

\[
T(n)=\Theta(n^2),
\]

miễn là các điều kiện cơ sở hữu hạn và chi phí cơ sở không âm, hữu hạn. Phân tích theo từng lớp phần dư bảo đảm không bỏ sót các kích thước không chia hết cho 3.

## 10. Dịch biến để đơn giản hóa điều kiện cơ sở

Đôi khi truy hồi bắt đầu từ một ngưỡng \(n_0\) thay vì 0 hoặc 1. Ta có thể dịch biến:

\[
m=n-n_0,\qquad S(m)=T(m+n_0).
\]

Nếu:

\[
T(n)=T(n-1)+c,\qquad n>n_0,
\]

với \(T(n_0)=d\), thì:

\[
S(m)=S(m-1)+c,\qquad S(0)=d.
\]

Khi đó:

\[
S(m)=d+cm.
\]

Thay \(m=n-n_0\), ta được:

\[
T(n)=d+c(n-n_0)=\Theta(n)
\]

khi \(c>0\). Phép dịch biến giúp đặt điểm bắt đầu tại 0 và làm rõ số bước đệ quy.

Nếu truy hồi giảm theo một số bước cố định \(c>1\), cần kết hợp dịch biến với việc xét lớp phần dư như phần trước. Dịch biến đơn thuần không làm \(T(n-c)\) trở thành \(S(m-1)\) nếu ta vẫn đặt \(m=n-n_0\) mà không điều chỉnh bước.

## 11. Chọn phép đổi biến từ cấu trúc đối số

Bảng sau tóm tắt một số dạng thường gặp:

| Đối số trong lời gọi | Phép đổi biến gợi ý | Đối số mới |
|---|---|---|
| \(n/b\), \(b>1\) | \(m=\log_b n\) | \(m-1\) |
| \(\sqrt n\) | \(m=\log n\) | \(m/2\) |
| \(n^\alpha\), \(0<\alpha<1\) | \(m=\log n\) | \(\alpha m\) |
| \(n-c\), \(c\) cố định | \(S_r(m)=T(cm+r)\) theo lớp dư | \(m-1\) |
| \(n-n_0\) với ngưỡng cố định | \(m=n-n_0\) | \(m-1\) |

Đây là gợi ý, không phải quy tắc máy móc. Cần chọn biến sao cho tất cả các đối số con được biểu diễn thuận tiện và chi phí ngoài đệ quy không trở nên phức tạp hơn.

## 12. Điều kiện cơ sở sau khi đổi biến

Điều kiện cơ sở phải được biến đổi cùng hàm. Nếu:

\[
T(n)=d\quad\text{khi }n\le n_0
\]

và đặt \(m=\log_b n\), thì miền cơ sở mới là:

\[
m\le\log_b n_0.
\]

Nếu \(n_0=1\), điểm cơ sở tương ứng \(m=0\). Nếu \(n_0>1\), ngưỡng mới không nhất thiết bằng 0.

Khi dùng \(m=\log_b n\), \(m\) có thể không phải số nguyên. Nếu chỉ muốn trình bày truy hồi rời rạc đơn giản, ta có thể giới hạn trước ở \(n=b^m\). Với kích thước nguyên bất kỳ, cần giữ floor/ceiling hoặc dùng cận so sánh.

Không được tùy ý thay điều kiện cơ sở của truy hồi cũ bằng một giá trị mới. Phép đổi biến phải bảo toàn ánh xạ giữa các trạng thái cơ sở và các trạng thái mới.

## 13. Xử lý floor, ceiling và kích thước không thuận tiện

Trong thuật toán thực tế, chia đôi thường tạo ra:

\[
\lfloor n/2\rfloor,\qquad \lceil n/2\rceil.
\]

Nếu \(n\) là lũy thừa của 2, việc đổi \(n=2^m\) cho công thức chính xác. Với \(n\) bất kỳ, hai kích thước con vẫn xấp xỉ \(n/2\), và số mức thường là \(\Theta(\log n)\).

Một cách lập luận là chọn \(k\) sao cho:

\[
2^k\le n<2^{k+1}.
\]

Khi đó \(k=\lfloor\log_2 n\rfloor\). Nếu truy hồi chia kích thước gần đôi mỗi lần, độ sâu nằm trong khoảng tương ứng với \(k\) và \(k+1\), sai khác một hằng số. Vì thế bậc logarit được giữ nguyên.

Tuy nhiên, không phải mọi truy hồi có floor/ceiling đều có thể bỏ qua làm tròn. Nếu các nhánh có hành vi khác nhau theo tính chẵn lẻ hoặc phần dư, cần xét riêng các trường hợp. Phép đổi biến phải bảo toàn miền và cấu trúc của mọi lời gọi.

## 14. Khi nào đổi biến không giúp ích?

Không phải truy hồi nào cũng trở nên đơn giản hơn sau phép đổi biến. Ví dụ:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

Đặt \(n=2^m\) biến nhánh \(n/2\) thành \(m-1\), nhưng nhánh \(n/3\) thành:

\[
\log_2(n/3)=m-\log_2 3.
\]

Truy hồi mới có hai độ dịch khác nhau và có thể khó giải hơn cách phân tích cây đệ quy trực tiếp. Trong trường hợp này, nên so sánh các phương pháp thay vì cố áp dụng đổi biến.

Một số dấu hiệu đổi biến không có lợi:

- Các nhánh dùng nhiều phép biến đổi kích thước không tương thích.
- Chi phí \(h(n)\) sau đổi biến trở nên phức tạp hơn.
- Điều kiện cơ sở mới khó mô tả hoặc tạo nhiều lớp trường hợp.
- Phép đổi biến không đơn điệu hoặc không có ánh xạ ngược rõ ràng trên miền cần xét.
- Truy hồi ban đầu đã thuộc dạng có công cụ giải trực tiếp, như định lý Master với điều kiện thỏa mãn.

Mục tiêu không phải luôn tạo ra một biến mới, mà là chọn biểu diễn làm phép phân tích ngắn và đáng tin cậy hơn.

## 15. So sánh kết quả trước và sau khi đổi biến

Sau khi giải truy hồi mới, phải quay về biến ban đầu. Một số phép chuyển đổi tiệm cận thường gặp:

| Kết quả theo \(m\) | Quan hệ \(m=\log_b n\) | Kết quả theo \(n\) |
|---|---|---|
| \(\Theta(m)\) | \(m=\Theta(\log n)\) | \(\Theta(\log n)\) |
| \(\Theta(\log m)\) | \(m=\Theta(\log n)\) | \(\Theta(\log\log n)\) |
| \(\Theta(m^2)\) | \(m=\Theta(\log n)\) | \(\Theta((\log n)^2)\) |
| \(\Theta(m\log m)\) | \(m=\Theta(\log n)\) | \(\Theta(\log n\log\log n)\) |
| \(\Theta(2^m)\) | \(2^m=n\) | \(\Theta(n)\) |
| \(\Theta(m2^m)\) | \(2^m=n\) | \(\Theta(n\log n)\) |

Vì cơ số logarit chỉ làm thay đổi một hệ số hằng số:

\[
\log_b n=\frac{\ln n}{\ln b}=\Theta(\log n),
\]

nên trong ký pháp \(\Theta\), có thể dùng cơ số logarit thuận tiện. Nhưng khi biến đổi một công thức chính xác hoặc một điều kiện cơ sở, phải giữ cơ số nhất quán.

## 16. Quy trình giải truy hồi bằng đổi biến

Có thể dùng quy trình sau:

1. **Viết truy hồi đầy đủ.** Ghi hàm cần phân tích, miền \(n\), điều kiện cơ sở và chi phí ngoài đệ quy.
2. **Quan sát phép biến đổi kích thước.** Xác định đối số giảm theo tỷ lệ, lấy căn, giảm bước cố định hay có dạng khác.
3. **Chọn biến mới.** Dùng logarit để biến phép chia theo tỷ lệ thành phép trừ; dùng dịch hoặc tách lớp phần dư cho bước giảm cố định.
4. **Định nghĩa hàm mới.** Ví dụ \(S(m)=T(b^m)\), không chỉ ghi \(n=b^m\) rồi thay rời rạc.
5. **Đổi mọi thành phần.** Thay tất cả đối số đệ quy, chi phí \(h(n)\), miền và điều kiện cơ sở.
6. **Giải truy hồi mới.** Dùng khai triển, tổng, cây đệ quy hoặc định lý phù hợp.
7. **Chuẩn hóa nếu cần.** Nếu còn hệ số nhân khó xử lý, thử chia cho nghiệm của phần đồng nhất hoặc một hàm tăng trưởng phù hợp.
8. **Quay về biến \(n\).** Thay \(m=\phi^{-1}(n)\) và rút gọn ký pháp tiệm cận.
9. **Kiểm tra giả định.** Xem lại floor/ceiling, tính nguyên, tính đơn điệu, ngưỡng dừng và các lớp phần dư.
10. **Đối chiếu với thuật toán.** Đảm bảo nghiệm mô tả đúng số lời gọi, chi phí tại mỗi nút và bộ nhớ ngăn xếp.

## 17. Ví dụ tổng hợp: so sánh ba truy hồi

Giả sử \(n=2^m\), các chi phí cơ sở là hằng số và các hàm chi phí không âm.

**Trường hợp A**

\[
T_A(n)=T_A(n/2)+1.
\]

Đặt \(S_A(m)=T_A(2^m)\):

\[
S_A(m)=S_A(m-1)+1=\Theta(m).
\]

Do đó:

\[
T_A(n)=\Theta(\log n).
\]

**Trường hợp B**

\[
T_B(n)=T_B(\sqrt n)+1.
\]

Đặt \(S_B(m)=T_B(2^m)\):

\[
S_B(m)=S_B(m/2)+1=\Theta(\log m).
\]

Do đó:

\[
T_B(n)=\Theta(\log\log n).
\]

**Trường hợp C**

\[
T_C(n)=2T_C(n/2)+n.
\]

Đặt \(S_C(m)=T_C(2^m)\):

\[
S_C(m)=2S_C(m-1)+2^m.
\]

Chuẩn hóa \(V_C(m)=S_C(m)/2^m\):

\[
V_C(m)=V_C(m-1)+1=\Theta(m).
\]

Do đó:

\[
T_C(n)=\Theta(n\log n).
\]

Ba ví dụ có thể nhìn thấy ngay sau khi chọn đúng biến: chia đôi tạo số mức logarit, lấy căn tạo số mức logarit kép, còn hai nhánh chia đôi với chi phí tuyến tính ở mỗi mức tạo \(n\log n\).

## 18. Những lỗi thường gặp

- **Chỉ thay \(n\) mà không định nghĩa hàm mới.** Cần ghi rõ \(S(m)=T(\phi(m))\) để tránh nhầm biến.
- **Quên đổi chi phí ngoài đệ quy.** \(\log n\) trở thành \(m\) khi \(m=\log n\), không còn là một hằng số.
- **Đổi đối số đệ quy sai.** Nếu \(n=b^m\), thì \(n/b=b^{m-1}\), còn \(\sqrt n=b^{m/2}\).
- **Quên đổi điều kiện cơ sở.** Miền cơ sở theo \(n\) phải được ánh xạ sang miền cơ sở theo \(m\).
- **Nhầm \(\log n\) với \(\log\log n\).** Truy hồi giảm \(n\) theo tỷ lệ tạo \(\Theta(\log n)\) mức; truy hồi giảm \(\log n\) theo tỷ lệ có thể tạo \(\Theta(\log\log n)\) mức.
- **Bỏ qua số lá.** Truy hồi có nhiều nhánh có thể có chi phí cơ sở tổng cộng lớn dù mỗi lá chỉ tốn hằng số.
- **Dùng phép đổi biến logarit cho mọi truy hồi.** Nếu các nhánh biến đổi kích thước không tương thích, truy hồi mới có thể khó hơn.
- **Bỏ qua floor và ceiling.** Kích thước đầu vào nguyên không nhất thiết chia hết cho cơ số.
- **Không quay về biến ban đầu.** Kết quả \(\Theta(m^2)\) chỉ hoàn tất lời giải sau khi thay \(m=\log n\).
- **Coi đổi biến là bằng chứng cho mô hình chi phí.** Phép biến đổi giải một truy hồi đã lập; nó không thay thế việc chứng minh truy hồi phản ánh đúng thuật toán.

## 19. Tự kiểm tra

**Câu 1.** Với \(T(n)=T(n/2)+1\), nên chọn biến nào để phép chia đôi trở thành giảm một đơn vị?

**Đáp án:** Đặt \(m=\log_2 n\) và \(S(m)=T(2^m)\). Khi đó \(S(m)=S(m-1)+1\).

**Câu 2.** Nếu \(T(n)=T(\sqrt n)+1\), kết quả tiệm cận là gì?

**Đáp án:** Đặt \(m=\log n\), ta được \(S(m)=S(m/2)+1\), có nghiệm \(\Theta(\log m)\). Vì vậy \(T(n)=\Theta(\log\log n)\).

**Câu 3.** Trong truy hồi \(T(n)=T(n/2)+\log n\), chi phí ngoài đệ quy trở thành gì khi đặt \(m=\log_2 n\)?

**Đáp án:** Nó trở thành \(m\), nên \(S(m)=S(m-1)+m\) và nghiệm là \(\Theta(m^2)=\Theta((\log n)^2)\).

**Câu 4.** Vì sao \(T(n)=2T(n/2)+n\) cần thêm bước chuẩn hóa sau khi đổi \(n=2^m\)?

**Đáp án:** Truy hồi mới \(S(m)=2S(m-1)+2^m\) vẫn có hệ số nhân 2. Đặt \(V(m)=S(m)/2^m\) biến nó thành \(V(m)=V(m-1)+1\).

**Câu 5.** Với \(T(n)=T(n-3)+n\), vì sao cần xét các lớp phần dư modulo 3?

**Đáp án:** Mỗi lời gọi giữ nguyên phần dư của \(n\) khi chia cho 3. Tách \(S_r(m)=T(3m+r)\) giúp mỗi lớp trở thành truy hồi giảm một đơn vị và không bỏ sót chỉ số.

**Câu 6.** Nếu kết quả sau đổi biến là \(S(m)=\Theta(m\log m)\) và \(m=\log n\), nghiệm theo \(n\) là gì?

**Đáp án:** \(T(n)=\Theta(\log n\log\log n)\).

---

Đổi biến giúp đưa phép biến đổi kích thước trong truy hồi về một dạng dễ đếm hơn. Hãy chọn biến từ cấu trúc đối số, định nghĩa hàm mới rõ ràng, đổi cả chi phí và điều kiện cơ sở, giải truy hồi trong biến mới rồi quay về \(n\). Với các phép chia theo tỷ lệ, logarit thường biến phép chia thành phép trừ; với phép lấy căn, nó biến thành phép co theo tỷ lệ; với bước giảm cố định, dịch biến hoặc tách lớp phần dư giúp chuẩn hóa chỉ số. Mỗi phép biến đổi cần được kiểm tra trên đúng miền đầu vào và mô hình chi phí của thuật toán.
