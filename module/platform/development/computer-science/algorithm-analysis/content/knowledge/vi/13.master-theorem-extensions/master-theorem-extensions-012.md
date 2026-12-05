# Điều kiện áp dụng, số mũ cân bằng và thành phần tích phân của Akra–Bazzi

*Chương: Master và mở rộng*

Định lý Master là công cụ quen thuộc để giải các truy hồi có dạng \(T(n)=aT(n/b)+g(n)\): mỗi lời gọi tạo cùng một số bài toán con, và mỗi bài toán con có kích thước bằng cùng một tỷ lệ của bài toán cha. Nhiều thuật toán thực tế lại chia đầu vào thành các phần không bằng nhau. Một lời gọi có thể tạo bài toán con kích thước \(n/3\) và \(2n/3\), hoặc nhiều kích thước với các tỷ lệ khác nhau. Khi đó, định lý Akra–Bazzi cung cấp một khuôn khổ tổng quát hơn.

Akra–Bazzi xác định một số mũ cân bằng \(p\) từ số lượng và tỷ lệ co của các bài toán con, sau đó kết hợp \(p\) với chi phí ngoài đệ quy \(g(n)\) thông qua một tích phân. Số mũ \(p\) cho biết mức tăng trưởng nền do cấu trúc phân nhánh tạo ra; tích phân cho biết công việc tại các nút trong làm thay đổi kết quả đó như thế nào.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## 1. Vì sao cần Akra–Bazzi?

Xét hai truy hồi:

\[
T(n)=2T(n/2)+n
\]

và:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Truy hồi thứ nhất có hai bài toán con cùng kích thước \(n/2\). Truy hồi thứ hai cũng có hai bài toán con, nhưng một bài toán chỉ chiếm khoảng một phần ba, bài toán còn lại chiếm khoảng hai phần ba đầu vào. Cả hai đều có tổng kích thước các bài toán con bằng \(n\), nhưng hình dạng cây đệ quy khác nhau.

Định lý Master chuẩn được thiết kế cho một tỷ lệ co chung \(1/b\). Không thể thay \(n/3\) và \(2n/3\) bằng cùng một \(n/b\) rồi áp dụng máy móc. Akra–Bazzi xử lý được một số lượng hữu hạn các bài toán con có tỷ lệ co khác nhau, đồng thời cho phép các sai lệch nhỏ do làm tròn hoặc cách chia cụ thể.

Điểm cốt lõi của định lý gồm hai bước:

1. Tìm \(p\) sao cho tổng quy mô lũy thừa của các bài toán con cân bằng với quy mô của bài toán cha.
2. Tính tích phân của \(g(u)/u^{p+1}\) để xác định chi phí ngoài đệ quy tích lũy qua các mức.

## 2. Dạng truy hồi Akra–Bazzi

Một dạng thường dùng của truy hồi Akra–Bazzi là:

\[
\boxed{
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x)
}
\]

Trong đó:

- \(k\) là số loại bài toán con, là một hằng số hữu hạn.
- \(a_i>0\) là hệ số hoặc số lần xuất hiện của loại bài toán con thứ \(i\).
- \(b_i\) là tỷ lệ co cố định, thỏa \(0<b_i<1\).
- \(h_i(x)\) là sai lệch cộng thêm vào kích thước con, thường biểu diễn ảnh hưởng của làm tròn hoặc cách chia.
- \(g(x)\) là chi phí tại lời gọi hiện tại, ngoài chi phí của các lời gọi con.
- \(T(x)\) được xác định bởi các điều kiện cơ sở trên một miền kích thước đủ nhỏ.

Trong các thuật toán trên đầu vào nguyên, đối số của \(T\) phải là số nguyên. Các biểu thức như \(\lfloor x/3\rfloor\) hoặc \(\lceil 2x/3\rceil\) có thể được biểu diễn bằng \(b_i x+h_i(x)\), trong đó \(h_i(x)\) là sai lệch do làm tròn và thường có độ lớn \(O(1)\).

Ví dụ:

\[
T(n)=T(\lfloor n/3\rfloor)+T(\lceil 2n/3\rceil)+n
\]

có hai tỷ lệ co chính là \(1/3\) và \(2/3\), mỗi loại xuất hiện một lần, còn chi phí ngoài đệ quy là \(g(n)=n\).

## 3. Các điều kiện áp dụng quan trọng

Không phải mọi truy hồi đều thỏa giả thiết của Akra–Bazzi. Một dạng đủ điều kiện phổ biến yêu cầu:

1. **Số loại bài toán con hữu hạn:** \(k\) không tăng theo \(x\).
2. **Hệ số dương:** \(a_i>0\).
3. **Tỷ lệ co cố định:** \(0<b_i<1\), không phụ thuộc kích thước đầu vào.
4. **Sai lệch nhỏ:** thường yêu cầu \(|h_i(x)|=O(x/\log^2 x)\) khi \(x\) đủ lớn.
5. **Chi phí ngoài đệ quy phù hợp:** trong một dạng phát biểu phổ biến, \(g(x)\) liên tục, không âm từ một ngưỡng đủ lớn trở đi và bị chặn trên bởi một hàm đa thức.
6. **Điều kiện cơ sở và tính kết thúc:** các lời gọi cuối cùng phải đi vào miền cơ sở có chi phí hữu hạn.

Các tài liệu có thể trình bày định lý với những giả thiết kỹ thuật hơi khác nhau về tính liên tục, tính dương, tính khả tích hoặc độ tăng của \(g\) và \(h_i\). Khi sử dụng một phiên bản cụ thể, cần kiểm tra đúng giả thiết của phiên bản đó. Các điều kiện trên mô tả một khuôn khổ chuẩn thường dùng trong phân tích thuật toán.

### 3.1. Vì sao cần \(0<b_i<1\)?

Điều kiện này bảo đảm kích thước chính của mỗi bài toán con nhỏ hơn kích thước cha theo một tỷ lệ cố định. Nếu \(b_i=1\), kích thước có thể không giảm; nếu \(b_i>1\), bài toán con có thể lớn hơn bài toán cha. Khi đó cấu trúc cây và điều kiện kết thúc không còn được bảo đảm bởi dạng co này.

### 3.2. Vì sao sai lệch \(h_i(x)\) phải nhỏ?

Đối số \(b_i x+h_i(x)\) cho phép mô hình hóa các sai lệch so với phép co lý tưởng. Với đầu vào nguyên, việc lấy sàn hoặc trần chỉ làm thay đổi kích thước một lượng hằng số.

Điều kiện \(O(x/\log^2 x)\) là một điều kiện kỹ thuật đủ để sai lệch không làm thay đổi bậc tăng trưởng do tỷ lệ co chính quyết định. Không thể thay bằng một sai lệch tùy ý có thể chiếm tỷ lệ lớn của \(x\), vì khi đó kích thước con thực tế có thể có tốc độ giảm khác.

### 3.3. Vì sao cần điều kiện về g(x)?

Tích phân trong kết quả phải có nghĩa và phải mô tả được chi phí tích lũy. Nếu \(g\) âm lớn, dao động mạnh hoặc không đủ điều kiện khả tích, việc dùng trực tiếp công thức có thể không hợp lệ. Trong phân tích thời gian chạy, \(g(x)\) thường là số phép toán không âm; ta thường giả sử nó dương về mặt tiệm cận và có độ tăng bị kiểm soát.

## 4. Số mũ cân bằng p

Số mũ cân bằng \(p\) được xác định là nghiệm của phương trình:

\[
\boxed{\sum_{i=1}^{k}a_i b_i^p=1.}
\]

Với \(a_i>0\) và \(0<b_i<1\), hàm:

\[
F(p)=\sum_{i=1}^{k}a_i b_i^p
\]

liên tục và giảm nghiêm ngặt theo \(p\), vì mỗi \(b_i^p\) giảm khi \(p\) tăng. Khi \(p\to+\infty\), \(F(p)\to0\); khi \(p\to-\infty\), \(F(p)\to+\infty\). Vì vậy có đúng một nghiệm thực của phương trình \(F(p)=1\).

Nghiệm \(p\) có thể không phải số nguyên. Ta thường tìm nó bằng biến đổi đại số nếu có thể, hoặc dùng phương pháp số khi phương trình không có nghiệm đóng đơn giản.

### 4.1. Ý nghĩa cân bằng

Giả sử mỗi bài toán con có chi phí tỷ lệ với lũy thừa bậc \(p\) của kích thước. Tổng chi phí lũy thừa của các bài toán con ở một nút là:

\[
\sum_{i=1}^{k}a_i(b_i x)^p
=x^p\sum_{i=1}^{k}a_i b_i^p.
\]

Với \(p\) được chọn theo phương trình cân bằng:

\[
\sum_{i=1}^{k}a_i(b_i x)^p=x^p.
\]

Do đó, \(x^p\) là thang đo mà tổng quy mô lũy thừa của các bài toán con bằng đúng quy mô lũy thừa của bài toán cha. Đây là lý do \(p\) được gọi là số mũ cân bằng.

### 4.2. p phụ thuộc vào cấu trúc phân nhánh

Số mũ \(p\) phụ thuộc các hệ số \(a_i\) và tỷ lệ co \(b_i\). Nó không phụ thuộc trực tiếp vào \(g(x)\). Khi thay đổi chi phí ngoài đệ quy nhưng giữ nguyên cấu trúc bài toán con, nghiệm \(p\) không đổi; kết quả thời gian vẫn có thể đổi vì tích phân thay đổi.

## 5. Công thức Akra–Bazzi

Với truy hồi thỏa các giả thiết phù hợp của định lý, nghiệm có dạng:

\[
\boxed{
T(x)=\Theta\left(
x^p\left(1+\int_{1}^{x}
\frac{g(u)}{u^{p+1}}\,du\right)
\right)
}
\]

trong đó \(p\) là nghiệm duy nhất của:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

Nếu miền cơ sở bắt đầu ở một hằng số \(x_0>1\), có thể dùng cận dưới \(x_0\) thay cho 1. Thay đổi cận dưới dương cố định chỉ làm thay đổi một hằng số trong biểu thức khi các giả thiết thông thường được thỏa.

Công thức gồm hai phần:

- \(x^p\): thang tăng trưởng do cấu trúc phân nhánh và tỷ lệ co quyết định.
- \(1+\int_1^x g(u)/u^{p+1}\,du\): phần điều chỉnh do chi phí tại các nút trong tích lũy qua các mức.

Không nên chỉ lấy \(x^p\) rồi bỏ tích phân. Trong một số truy hồi, tích phân tạo thêm hệ số logarit hoặc thậm chí khiến chi phí \(g(x)\) chi phối kết quả.

## 6. Cách đọc thành phần tích phân

Xét:

\[
I(x)=\int_1^x\frac{g(u)}{u^{p+1}}\,du.
\]

Ta so sánh tốc độ tăng của \(g(u)\) với \(u^p\). Có ba tình huống trực quan:

- Nếu \(g(u)\) tăng chậm hơn \(u^p\) đủ nhiều, tích phân có thể hội tụ về một hằng số. Khi đó \(x^p\) chi phối.
- Nếu \(g(u)\) cùng bậc \(u^p\), tích phân thường tăng theo logarit. Khi đó xuất hiện một thừa số logarit bổ sung.
- Nếu \(g(u)\) tăng nhanh hơn \(u^p\), tích phân tăng theo một lũy thừa của \(x\), và kết quả thường cùng bậc với \(g(x)\).

Để áp dụng chính xác, ta thay dạng \(g(u)\) vào tích phân thay vì chỉ dựa vào trực giác.

## 7. Trường hợp g(n)=Theta(n^q)

Giả sử:

\[
g(n)=\Theta(n^q)
\]

với \(q\) là hằng số. Khi đó:

\[
I(n)=\Theta\left(\int_1^n u^{q-p-1}\,du\right).
\]

Ta xét dấu của \(q-p\).

### 7.1. Nếu q nhỏ hơn p

Khi \(q<p\), số mũ \(q-p-1<-1\). Tích phân:

\[
\int_1^n u^{q-p-1}\,du
=\frac{1-n^{q-p}}{p-q}
=\Theta(1).
\]

Vì vậy:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Chi phí ngoài đệ quy nhỏ hơn thang cân bằng, nên nó không tạo thêm một lũy thừa lớn hơn.

### 7.2. Nếu q bằng p

Khi \(q=p\):

\[
I(n)=\Theta\left(\int_1^n\frac1u\,du\right)
=\Theta(\log n).
\]

Do đó:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

Đây là trường hợp tới hạn: chi phí ngoài đệ quy cùng bậc với thang cân bằng, nên mỗi mức đóng góp tương đương và tổng qua số mức logarit tạo thêm \(\log n\).

### 7.3. Nếu q lớn hơn p

Khi \(q>p\):

\[
I(n)=\Theta\left(\int_1^n u^{q-p-1}\,du\right)
=\Theta(n^{q-p}).
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n^q).}
\]

Chi phí tại nút hiện tại tăng nhanh hơn thang cân bằng, nên nó chi phối tổng.

### 7.4. Bảng ba trường hợp

| So sánh | Tích phân | Kết quả |
|---|---|---|
| \(q<p\) | Hội tụ về hằng số | \(\Theta(n^p)\) |
| \(q=p\) | \(\Theta(\log n)\) | \(\Theta(n^p\log n)\) |
| \(q>p\) | \(\Theta(n^{q-p})\) | \(\Theta(n^q)\) |

Đây là dạng cơ bản của Akra–Bazzi khi \(g(n)\) là một lũy thừa thuần.

## 8. Khi g(n)=Theta(n^q (log n)^r)

Nhiều thuật toán có chi phí ngoài đệ quy chứa cả lũy thừa và logarit:

\[
g(n)=\Theta(n^q(\log n)^r).
\]

Thay vào tích phân:

Với \(r\) có thể âm, ta viết cận dưới là một hằng số \(x_0>1\) để \((\log u)^r\) được xác định và hữu hạn trên miền tích phân. Thay cận dưới dương cố định không làm thay đổi bậc tiệm cận.

\[
I(n)=\Theta\left(
\int_{x_0}^n u^{q-p-1}(\log u)^r\,du
\right).
\]

Với \(q\ne p\), phần lũy thừa quyết định tính hội tụ hoặc tốc độ tăng:

- Nếu \(q<p\), tích phân hội tụ về hằng số đối với mọi \(r\) cố định.
- Nếu \(q>p\), tích phân có bậc \(\Theta(n^{q-p}(\log n)^r)\).

Vì vậy:

\[
T(n)=
\begin{cases}
\Theta(n^p),&q<p,\\
\Theta(n^q(\log n)^r),&q>p.
\end{cases}
\]

Trường hợp \(q=p\) cần xét riêng:

\[
I(n)=\Theta\left(
\int_{x_0}^n\frac{(\log u)^r}{u}\,du
\right).
\]

Đặt \(v=\log u\), ta có \(dv=du/u\), nên tích phân tương đương:

\[
\int_{\log x_0}^{\log n}v^r\,dv.
\]

Với \(r>-1\):

\[
I(n)=\Theta((\log n)^{r+1}),
\]

và:

\[
T(n)=\Theta(n^p(\log n)^{r+1}).
\]

Với \(r=-1\), tích phân tăng như \(\log\log n\), nên:

\[
T(n)=\Theta(n^p\log\log n).
\]

Với \(r<-1\), tích phân hội tụ về hằng số, nên:

\[
T(n)=\Theta(n^p).
\]

Trong các ứng dụng nhập môn, \(r\) thường là số nguyên không âm; các trường hợp \(r=-1\) và \(r<-1\) cho thấy vì sao cần kiểm tra tích phân thay vì chỉ ghi thêm một logarit theo thói quen.

## 9. Ví dụ 1: chia không đều thành một phần ba và hai phần ba

Xét:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Ta có:

- \(a_1=a_2=1\).
- \(b_1=1/3\).
- \(b_2=2/3\).
- \(g(n)=n\).

Số mũ cân bằng thỏa:

\[
\left(\frac13\right)^p+\left(\frac23\right)^p=1.
\]

Ta nhận thấy \(p=1\) là nghiệm vì:

\[
\frac13+\frac23=1.
\]

Do đó số mũ cân bằng là \(p=1\). Chi phí ngoài đệ quy có \(g(n)=\Theta(n^1)\), tức \(q=p\). Theo trường hợp tới hạn:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Ví dụ này minh họa việc hai bài toán con có kích thước không bằng nhau vẫn có thể được phân tích chính xác bằng Akra–Bazzi.

## 10. Ví dụ 2: hai tỷ lệ co và chi phí tuyến tính

Xét:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

Phương trình xác định \(p\):

\[
\left(\frac12\right)^p+\left(\frac13\right)^p=1.
\]

Không có nghiệm đóng đơn giản, nhưng có thể xác định khoảng của nghiệm:

- Tại \(p=0\), tổng bằng \(2>1\).
- Tại \(p=1\), tổng bằng \(1/2+1/3=5/6<1\).

Vì vế trái giảm liên tục, nghiệm duy nhất thỏa \(0<p<1\).

Ở đây \(g(n)=n\), nên \(q=1>p\). Trường hợp \(q>p\) cho:

\[
\boxed{T(n)=\Theta(n).}
\]

Không cần tính p thành số thập phân để có kết luận này; chỉ cần chứng minh \(p<1\).

## 11. Ví dụ 3: chi phí ngoài đệ quy ở đúng ngưỡng cân bằng

Giữ cấu trúc phân nhánh của ví dụ trước:

\[
T(n)=T(n/2)+T(n/3)+n^p,
\]

trong đó \(p\) là nghiệm của:

\[
2^{-p}+3^{-p}=1.
\]

Vì \(g(n)=\Theta(n^p)\), ta đang ở trường hợp \(q=p\). Tích phân là:

\[
\int_1^n\frac{u^p}{u^{p+1}}\,du
=\int_1^n\frac1u\,du
=\Theta(\log n).
\]

Do đó:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

Đây là ví dụ cho thấy chỉ cần thay đổi \(g(n)\) từ \(n\) thành \(n^p\), cấu trúc bài toán con và số mũ cân bằng không đổi nhưng kết quả thời gian đổi từ \(\Theta(n)\) sang \(\Theta(n^p\log n)\).

## 12. Ví dụ 4: trường hợp chi phí ngoài đệ quy nhỏ hơn ngưỡng

Với cùng cấu trúc:

\[
T(n)=T(n/2)+T(n/3)+1,
\]

ta có \(g(n)=\Theta(1)=\Theta(n^0)\). Vì nghiệm cân bằng \(p>0\), nên \(q=0<p\).

Tích phân:

\[
\int_1^n\frac1{u^{p+1}}\,du
=\frac{1-n^{-p}}{p}
=\Theta(1).
\]

Do đó:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Trong ví dụ này, tổng chi phí được quyết định bởi cấu trúc phân nhánh, không phải chi phí hằng số tại mỗi nút.

## 13. Trường hợp chi phí chứa logarit tại ngưỡng

Giả sử một truy hồi có số mũ cân bằng \(p\) và:

\[
g(n)=\Theta\left(\frac{n^p}{\log n}\right).
\]

Tích phân có dạng:

\[
\int_{x_0}^n
\frac{u^p/\log u}{u^{p+1}}\,du
=\int_{x_0}^n\frac1{u\log u}\,du,
\]

với \(x_0>1\) là hằng số để logarit dương. Ta có:

\[
\int_{x_0}^n\frac1{u\log u}\,du
=\Theta(\log\log n).
\]

Vì vậy:

\[
T(n)=\Theta(n^p\log\log n).
\]

Nếu thay \(g(n)\) bằng \(n^p/(\log n)^2\), tích phân:

\[
\int_{x_0}^n\frac1{u(\log u)^2}\,du
\]

hội tụ về một hằng số. Khi đó kết quả trở lại \(\Theta(n^p)\). Hai ví dụ này cho thấy các thừa số logarit trong \(g(n)\) có thể tạo ra những hiệu chỉnh tinh tế ở trường hợp cân bằng.

## 14. Akra–Bazzi là mở rộng của định lý Master

Xét truy hồi Master:

\[
T(n)=aT(n/b)+g(n),
\]

với \(a>0,b>1\). Đây là trường hợp Akra–Bazzi có một loại bài toán con:

\[
a_1=a,\qquad b_1=1/b,\qquad h_1(n)=0.
\]

Phương trình số mũ cân bằng:

\[
a(1/b)^p=1.
\]

Suy ra:

\[
p=\log_b a.
\]

Thay vào công thức Akra–Bazzi:

\[
T(n)=\Theta\left(
n^p\left(1+\int_1^n\frac{g(u)}{u^{p+1}}\,du\right)
\right).
\]

Với \(g(n)=\Theta(n^q)\), ta thu được ba trường hợp:

- \(q<p\): \(\Theta(n^p)\).
- \(q=p\): \(\Theta(n^p\log n)\).
- \(q>p\): \(\Theta(n^q)\).

Đó chính là ba miền tăng trưởng cơ bản trong định lý Master. Akra–Bazzi mở rộng cách phân tích sang các tỷ lệ co khác nhau, thay vì chỉ một tỷ lệ chung.

## 15. Tìm p bằng đại số và phương pháp số

Phương trình:

\[
F(p)=\sum_{i=1}^{k}a_i b_i^p-1=0
\]

thường không có nghiệm biểu diễn bằng công thức đóng. Có thể dùng các tính chất sau:

1. \(F(p)\) liên tục.
2. \(F(p)\) giảm nghiêm ngặt vì \(0<b_i<1\).
3. Nghiệm là duy nhất.
4. Có thể tìm một khoảng \([p_{\min},p_{\max}]\) sao cho \(F(p_{\min})\ge0\) và \(F(p_{\max})\le0\).
5. Dùng chia đôi (bisection) để tìm gần đúng nếu cần số cụ thể.

Trong chứng minh tiệm cận, thường không cần giá trị thập phân chính xác. Chỉ cần so sánh \(p\) với số mũ \(q\) của \(g(n)\). Ví dụ, nếu \(g(n)=n\), chỉ cần chứng minh \(p<1\) hoặc \(p=1\) là đủ để chọn trường hợp tích phân.

### 15.1. Ví dụ tìm khoảng nghiệm

Với:

\[
2^{-p}+3^{-p}=1,
\]

ta có:

\[
F(0)=2-1=1>0,
\]

và:

\[
F(1)=\frac12+\frac13-1=-\frac16<0.
\]

Do \(F\) giảm liên tục, nghiệm duy nhất nằm trong khoảng \((0,1)\).

### 15.2. Đổi biến để giải số

Để tính \(b_i^p\), có thể viết:

\[
b_i^p=e^{p\ln b_i}.
\]

Khi \(k\) nhỏ, mỗi lần đánh giá \(F(p)\) cần \(O(k)\) phép tính hàm mũ. Chia đôi khoảng nghiệm sau \(t\) bước làm độ rộng khoảng giảm theo \(2^{-t}\). Đây là cách tính gần đúng phục vụ dự đoán hoặc minh họa; chứng minh lý thuyết vẫn dựa vào nghiệm duy nhất và các bất đẳng thức cần thiết.

## 16. Cách áp dụng công thức theo từng bước

Khi gặp truy hồi có kích thước con không bằng nhau, hãy làm theo quy trình:

1. **Viết truy hồi đúng cấu trúc.** Tách từng loại bài toán con và chi phí ngoài đệ quy.
2. **Đọc hệ số \(a_i\).** Xác định số lần xuất hiện hoặc trọng số của từng loại con.
3. **Đọc tỷ lệ \(b_i\).** Viết kích thước con dưới dạng \(b_i n+h_i(n)\).
4. **Kiểm tra điều kiện.** Xác nhận số nhánh hữu hạn, \(a_i>0\), \(0<b_i<1\), sai lệch đủ nhỏ, \(g\) phù hợp và có điều kiện cơ sở.
5. **Lập phương trình cân bằng.** Giải \(\sum_i a_i b_i^p=1\).
6. **Xác định dạng \(g(n)\).** Chẳng hạn \(n^q\), \(n^q\log^r n\), hoặc một hàm khác.
7. **Thay vào tích phân.** Tính \(\int_1^n g(u)/u^{p+1}\,du\).
8. **Xét hội tụ hoặc tốc độ tăng của tích phân.** Không bỏ qua trường hợp biên \(q=p\).
9. **Nhân với \(n^p\).** Kết hợp phần nền và phần tích phân để có cận cuối.
10. **Kiểm tra ý nghĩa kết quả.** So sánh với cấu trúc cây, chi phí nút, số lá và các trường hợp đặc biệt.

## 17. Những trường hợp không nên áp dụng máy móc

Akra–Bazzi không phải công thức thay thế mọi cách giải truy hồi. Cần dừng lại nếu:

- Số lượng lời gọi con \(k\) tăng theo \(n\).
- Một tỷ lệ co \(b_i\) phụ thuộc mạnh vào \(n\), không có hằng số giới hạn phù hợp.
- Có nhánh không giảm kích thước hoặc có thể gọi lại cùng trạng thái.
- Sai lệch \(h_i(n)\) có độ lớn tương đương \(n\) và làm thay đổi tỷ lệ co.
- \(g(n)\) âm, dao động hoặc không thỏa điều kiện chính quy của phiên bản định lý đang dùng.
- Các lời gọi con không thể mô tả bằng một số hữu hạn loại tỷ lệ co cố định.
- Điều kiện cơ sở không bảo đảm kết thúc.

Trong những trường hợp đó, có thể cần phân tích cây đệ quy trực tiếp, dùng phép thế, phương pháp tổng chi phí, truy hồi nhiều tham số hoặc một định lý khác. Không nên ép truy hồi về dạng Akra–Bazzi bằng cách bỏ các thành phần khó mô hình hóa.

## 18. Phân biệt thời gian và bộ nhớ khi dùng Akra–Bazzi

Công thức Akra–Bazzi ở trên thường được dùng để giải truy hồi thời gian. Nó cộng chi phí của tất cả lời gọi con vì các lời gọi được tính trong tổng công việc.

Bộ nhớ đỉnh không nhất thiết bằng tổng thời gian hoặc tổng số nút. Nếu các lời gọi con được thực thi tuần tự và giải phóng dữ liệu trung gian trước khi sang nhánh tiếp theo, bộ nhớ ngăn xếp có thể tỷ lệ với độ cao cây cộng bộ nhớ của nhánh đang xử lý. Nếu các nhánh chạy song song, nhiều bài toán con có thể cùng giữ dữ liệu sống, làm bộ nhớ đỉnh tăng.

Ví dụ, với:

\[
T(n)=2T(n/2)+O(n),
\]

thời gian là \(O(n\log n)\). Nếu hai lời gọi được thực hiện tuần tự và mỗi mức dùng số biến phụ trợ hằng số ngoài vùng trộn, ngăn xếp có độ sâu \(O(\log n)\). Nhưng merge sort vẫn cần \(O(n)\) bộ nhớ tạm để trộn. Nếu chạy song song hai nhánh, cần xét thêm dữ liệu của hai nhánh còn sống đồng thời.

Do đó, sau khi giải truy hồi thời gian, hãy lập một mô hình bộ nhớ riêng: stack, vùng tạm, đầu ra, dữ liệu dùng chung và số lời gọi hoạt động đồng thời.

## 19. Kết hợp Akra–Bazzi với đo thực nghiệm

Định lý cho cận tiệm cận theo một mô hình chi phí. Thực nghiệm giúp đánh giá hằng số, chi phí cấp phát, truy cập bộ nhớ và ảnh hưởng của kích thước hữu hạn.

Khi so sánh các cách chia không đều:

- Đo riêng số lượng và kích thước bài toán con thực tế.
- Ghi số lời gọi, số nút theo độ sâu và tổng kích thước được xử lý.
- Đo chi phí ngoài đệ quy \(g(n)\), chẳng hạn thời gian trộn hoặc phân hoạch.
- Thử nhiều kích thước đầu vào, kể cả các kích thước không chia hết cho mẫu số.
- So sánh thời gian thực tế với xu hướng mà truy hồi dự đoán.
- Giữ riêng kết luận tiệm cận và quan sát trên máy cụ thể.

Nếu phép chia tạo ra các phần có kích thước lệch đáng kể so với \(b_i n\), hãy kiểm tra sai lệch đó có nằm trong giả thiết định lý hay không. Đo thực nghiệm không thay thế bước kiểm tra giả thiết.

## 20. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng Master chuẩn cho các tỷ lệ co khác nhau | Dạng chuẩn giả định cùng một tỷ lệ co | Dùng Akra–Bazzi nếu thỏa điều kiện |
| Tính \(p\) bằng cách cộng số nhánh | \(p\) phụ thuộc cả hệ số và tỷ lệ co | Giải \(\sum a_i b_i^p=1\) |
| Cho rằng \(p\) phụ thuộc \(g(n)\) | \(p\) chỉ phụ thuộc cấu trúc bài toán con | Tính \(p\) trước, xét \(g\) trong tích phân |
| Bỏ thành phần tích phân | Có thể bỏ mất thừa số logarit hoặc chi phí chi phối | Tính \(\int g(u)/u^{p+1}\,du\) |
| Xử lý sai trường hợp \(q=p\) | Đây là trường hợp biên tạo logarit | Tính riêng tích phân \(\int du/u\) |
| Quên sai lệch do làm tròn | Đối số con không luôn đúng bằng \(b_i n\) | Biểu diễn bằng \(b_i n+h_i(n)\) và kiểm tra điều kiện |
| Dùng công thức khi có nhánh không co | Cây có thể không tiến đến cơ sở | Chứng minh mọi tỷ lệ co hợp lệ |
| Dùng kết quả thời gian để kết luận bộ nhớ | Tổng công việc và bộ nhớ sống khác nhau | Phân tích stack, vùng tạm và thực thi song song riêng |
| Tin rằng nghiệm \(p\) luôn có dạng đóng | Nhiều phương trình không giải được bằng đại số sơ cấp | Dùng tính đơn điệu để chặn nghiệm hoặc giải số |

## 21. Bài tập tự kiểm tra

### Bài 1

Với truy hồi:

\[
T(n)=T(n/3)+T(2n/3)+n,
\]

hệ số \(p\) cân bằng là bao nhiêu và thời gian là gì?

**Đáp án:** Phương trình là \((1/3)^p+(2/3)^p=1\). \(p=1\) là nghiệm. Vì \(g(n)=n^p\), tích phân tăng \(\Theta(\log n)\), nên \(T(n)=\Theta(n\log n)\).

### Bài 2

Với:

\[
T(n)=T(n/2)+T(n/3)+n,
\]

hãy chứng minh \(p<1\) và tìm cận thời gian.

**Đáp án:** \(F(0)=2>1\), còn \(F(1)=1/2+1/3=5/6<1\), nên nghiệm duy nhất \(p\) nằm trong \((0,1)\). Vì \(g(n)=n^1\) có số mũ lớn hơn \(p\), kết quả là \(\Theta(n)\).

### Bài 3

Nếu \(g(n)=\Theta(n^p)\), thành phần tích phân có bậc nào?

**Đáp án:** Tích phân trở thành \(\int_1^n du/u=\Theta(\log n)\), nên \(T(n)=\Theta(n^p\log n)\).

### Bài 4

Nếu \(g(n)=\Theta(n^p/\log n)\), kết quả là gì?

**Đáp án:** Tích phân là \(\int du/(u\log u)=\Theta(\log\log n)\), nên \(T(n)=\Theta(n^p\log\log n)\).

### Bài 5

Với truy hồi Master \(T(n)=aT(n/b)+g(n)\), phương trình Akra–Bazzi cho \(p\) rút gọn thành gì?

**Đáp án:** \(a(1/b)^p=1\), nên \(p=\log_b a\). Đây là số mũ trong định lý Master.

### Bài 6

Vì sao không thể kết luận Akra–Bazzi áp dụng cho truy hồi có một nhánh kích thước \(n+1\)?

**Đáp án:** Nhánh đó không co vì tỷ lệ không nằm trong \(0<b_i<1\). Kích thước còn tăng, nên điều kiện kết thúc và cấu trúc phân rã cần cho định lý không được bảo đảm.

### Bài 7

Một truy hồi thỏa điều kiện Akra–Bazzi có nghiệm cân bằng \(p=2\), còn \(g(n)=\Theta(n\log n)\). Kết quả là gì?

**Đáp án:** \(q=1<p=2\). Tích phân \(\int_1^n u\log u/u^3\,du=\int_1^n \log u/u^2\,du\) hội tụ về hằng số, nên \(T(n)=\Theta(n^2)\).

## 22. Kết luận

Akra–Bazzi giải các truy hồi có hữu hạn loại bài toán con với những tỷ lệ co khác nhau, miễn là các hệ số, tỷ lệ co, sai lệch và chi phí ngoài đệ quy thỏa các điều kiện của phiên bản định lý được dùng. Số mũ cân bằng \(p\) là nghiệm duy nhất của \(\sum_i a_i b_i^p=1\), phản ánh sự cân bằng giữa tổng quy mô lũy thừa của các bài toán con và bài toán cha.

Kết quả cuối cùng được xác định bởi:

\[
T(n)=\Theta\left(n^p\left(1+\int_1^n\frac{g(u)}{u^{p+1}}\,du\right)\right).
\]

Tích phân cho biết chi phí ngoài đệ quy nhỏ hơn, bằng hay lớn hơn thang cân bằng. Khi \(g(n)=n^q\), ba trường hợp \(q<p\), \(q=p\) và \(q>p\) lần lượt cho \(\Theta(n^p)\), \(\Theta(n^p\log n)\) và \(\Theta(n^q)\). Với thừa số logarit, cần tính tích phân cẩn thận, nhất là tại trường hợp biên. Luôn kiểm tra giả thiết trước khi áp dụng định lý và phân tích bộ nhớ riêng với thời gian chạy.
