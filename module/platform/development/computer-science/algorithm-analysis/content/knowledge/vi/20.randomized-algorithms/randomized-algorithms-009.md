# Thuật toán thử lại và chi phí theo xác suất thành công

Một thuật toán ngẫu nhiên có thể tạo ra một ứng viên, kiểm tra ứng viên đó rồi thử lại nếu chưa đạt yêu cầu. Cách tổ chức này xuất hiện trong lấy mẫu chấp nhận, tìm kiếm ứng viên thỏa điều kiện, khởi tạo cấu trúc ngẫu nhiên, giao thức truyền tin có truyền lại và nhiều thuật toán Las Vegas. Một lần thử có thể thất bại, nhưng nếu xác suất thành công đủ lớn và các lần thử có tính chất phù hợp, tổng thời gian kỳ vọng vẫn có thể được chặn tốt.

Giả sử mỗi lần thử thành công với xác suất \(p\), thất bại với xác suất \(q=1-p\), và các lần thử độc lập, có cùng phân phối. Số lần thử đến thành công đầu tiên có phân phối hình học:

\[
\mathbb E[T]=\frac1p,\qquad
\operatorname{Var}(T)=\frac{1-p}{p^2}.
\]

Nếu mỗi lần thử có chi phí trung bình \(c\), chi phí kỳ vọng đến khi thành công là \(c/p\), trong trường hợp chi phí mỗi lần thử độc lập với kết quả. Khi xác suất thành công nhỏ, thuật toán có thể phải thử nhiều lần; do đó chỉ báo cáo chi phí của một lần thử sẽ đánh giá thấp chi phí thực tế.

Bài học này thuộc chương **Thuật toán ngẫu nhiên** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào xác suất thành công, số lần thử, chi phí kỳ vọng, chính sách thử lại có giới hạn, xác suất hoàn thành trong ngân sách và những điều kiện cần để dùng mô hình hình học.

## 1. Mô hình một lần thử

Một thuật toán thử lại thường có bốn bước:

1. Sinh một lựa chọn hoặc ứng viên bằng ngẫu nhiên.
2. Kiểm tra ứng viên có thỏa điều kiện hay không.
3. Nếu thành công, trả kết quả và dừng.
4. Nếu thất bại, bắt đầu một lần thử khác.

Ví dụ:

- Sinh một vị trí ngẫu nhiên cho đến khi tìm được ô trống.
- Sinh một mẫu cho đến khi mẫu thỏa ràng buộc.
- Thử một khóa băm hoặc cấu hình ngẫu nhiên cho đến khi không xảy ra xung đột bị cấm.
- Sinh một lời giải ứng viên rồi kiểm tra bằng một bộ xác minh.
- Gửi lại gói tin khi chưa nhận được xác nhận.

Ta cần định nghĩa rõ “thành công”. Nó có thể là tìm được một đối tượng hợp lệ, tạo được cấu hình không xung đột, nhận được xác nhận hoặc vượt qua một phép kiểm tra. Nếu thuật toán không thể nhận biết lần thử có thành công hay không, nó không thể đơn giản dừng hoặc thử lại theo điều kiện này.

Gọi \(S_i\) là biến cố lần thử thứ \(i\) thành công và \(F_i\) là biến cố thất bại. Với một mô hình đồng nhất:

\[
\Pr(S_i)=p,\qquad
\Pr(F_i)=q=1-p.
\]

Giả sử \(0<p\leq1\). Nếu \(p=0\), không lần thử nào có thể thành công theo mô hình; vòng lặp thử lại không có cơ hội kết thúc.

## 2. Số lần thử đến thành công đầu tiên

Gọi \(T\) là số lần thử được thực hiện cho đến và bao gồm lần thành công đầu tiên. Khi đó:

- \(T=1\) nếu lần đầu thành công.
- \(T=2\) nếu lần đầu thất bại và lần thứ hai thành công.
- \(T=k\) nếu \(k-1\) lần đầu thất bại và lần thứ \(k\) thành công.

Với các lần thử độc lập có xác suất thành công \(p\):

\[
\Pr(T=k)=q^{k-1}p,\qquad k=1,2,\ldots
\]

Đây là phân phối hình học theo quy ước đếm số lần thử, bao gồm lần thành công.

Ví dụ, nếu \(p=1/4\), xác suất thành công đúng ở lần thứ ba là:

\[
\Pr(T=3)=\left(\frac34\right)^2\frac14
=\frac9{64}.
\]

## 3. Xác suất thành công trong tối đa \(r\) lần thử

Thuật toán thành công trong tối đa \(r\) lần nếu không phải tất cả \(r\) lần đều thất bại.

Xác suất thất bại trong cả \(r\) lần:

\[
\Pr(T>r)=q^r=(1-p)^r.
\]

Vì vậy:

\[
\boxed{
\Pr(T\leq r)=1-(1-p)^r.
}
\]

Khi \(r\) tăng, xác suất hoàn thành tăng và tiến đến 1 nếu \(p>0\).

Nếu cần xác suất thành công ít nhất \(1-\delta\), với \(0<\delta<1\), ta cần:

\[
1-(1-p)^r\geq1-\delta.
\]

Tương đương:

\[
(1-p)^r\leq\delta.
\]

Với \(0<p<1\), lấy logarit:

\[
r\ln(1-p)\leq\ln\delta.
\]

Vì \(\ln(1-p)<0\), chiều bất đẳng thức khi chia phải được đảo:

\[
\boxed{
r\geq\frac{\ln\delta}{\ln(1-p)}.
}
\]

Số lần thử nguyên nhỏ nhất thỏa mục tiêu là:

\[
r_{\min}=
\left\lceil
\frac{\ln\delta}{\ln(1-p)}
\right\rceil.
\]

Nếu \(p=1\), chỉ cần một lần thử. Nếu \(p=0\), không có số lần thử hữu hạn nào đạt xác suất thành công dương.

## 4. Kỳ vọng số lần thử

Có thể suy ra kỳ vọng từ phân phối hình học:

\[
\begin{aligned}
\mathbb E[T]
&=\sum_{k=1}^{\infty}kq^{k-1}p\\
&=p\sum_{k=1}^{\infty}kq^{k-1}\\
&=\frac{p}{(1-q)^2}\\
&=\frac1p.
\end{aligned}
\]

Ta dùng \(1-q=p\) và tổng chuỗi hình học đạo hàm:

\[
\sum_{k=1}^{\infty}kq^{k-1}
=\frac1{(1-q)^2},\qquad 0\leq q<1.
\]

Một cách khác dễ nhớ hơn là dùng số lần thất bại trước thành công. Gọi \(R=T-1\). Số lần thất bại kỳ vọng là:

\[
\mathbb E[R]=\frac{q}{p}.
\]

Do đó:

\[
\mathbb E[T]=1+\frac qp
=\frac{p+q}{p}
=\frac1p.
\]

Kết quả này cho thấy xác suất thành công càng nhỏ thì số lần thử kỳ vọng càng lớn.

## 5. Phương sai và độ biến động

Với phân phối hình học theo quy ước \(T=1,2,\ldots\):

\[
\boxed{
\operatorname{Var}(T)=\frac{1-p}{p^2}
=\frac q{p^2}.
}
\]

Độ lệch chuẩn:

\[
\sigma_T=\frac{\sqrt q}{p}.
\]

Khi \(p\) nhỏ, cả kỳ vọng và độ lệch chuẩn đều lớn. Vì vậy, hai hệ thống có cùng thời gian chạy trung bình vẫn có thể có mức độ biến động khác nhau nếu phân phối thời gian khác nhau.

Ví dụ:

| Xác suất thành công \(p\) | Số lần thử kỳ vọng \(1/p\) | Phương sai \(q/p^2\) |
|---:|---:|---:|
| 1 | 1 | 0 |
| 1/2 | 2 | 2 |
| 1/4 | 4 | 12 |
| 1/10 | 10 | 90 |
| 1/100 | 100 | 9.900 |

Không nên chỉ nhìn kỳ vọng khi hệ thống có giới hạn độ trễ. Phương sai, xác suất vượt ngân sách và các phân vị cao cũng có thể quan trọng.

## 6. Số lần thất bại kỳ vọng

Gọi \(R\) là số lần thất bại trước lần thành công đầu tiên. Vì \(R=T-1\):

\[
\boxed{
\mathbb E[R]=\frac{1-p}{p}.
}
\]

Nếu xác suất thành công \(p=0.2\), số lần thử tổng cộng kỳ vọng là 5, trong đó số lần thất bại kỳ vọng là 4.

Phân biệt hai đại lượng:

- Số lần thử tổng cộng bao gồm lần thành công.
- Số lần thử lại thường chỉ đếm các lần thất bại trước lần thành công.

Vì vậy, khi một tài liệu nói “số lần thử lại kỳ vọng”, cần xác định họ đang dùng \(1/p\) hay \((1-p)/p\).

## 7. Chi phí kỳ vọng khi mỗi lần thử có cùng chi phí

Giả sử mỗi lần thử tốn đúng \(c\) đơn vị thời gian hoặc công việc. Thuật toán dừng ngay sau lần thành công đầu tiên. Tổng chi phí:

\[
C=cT.
\]

Do tính tuyến tính của kỳ vọng:

\[
\boxed{
\mathbb E[C]=c\mathbb E[T]=\frac cp.
}
\]

Nếu \(c=O(f(n))\) và \(p\) phụ thuộc kích thước đầu vào \(n\), thì:

\[
\mathbb E[C]=O\left(\frac{f(n)}{p(n)}\right).
\]

Ví dụ:

- Một lần sinh và kiểm tra ứng viên tốn \(O(n)\).
- Xác suất ứng viên hợp lệ là \(p(n)=1/n\).

Khi đó:

\[
\mathbb E[C]=O(n)\cdot n=O(n^2).
\]

Không thể kết luận thuật toán có thời gian kỳ vọng \(O(n)\) chỉ vì một lần thử tốn \(O(n)\).

## 8. Chi phí thành công và thất bại khác nhau

Trong thực tế, một lần thử thất bại có thể dừng sớm, còn lần thành công phải thực hiện thêm bước xác minh hoặc lưu kết quả.

Giả sử:

- Mỗi lần thử thành công có chi phí trung bình \(c_s\).
- Mỗi lần thử thất bại có chi phí trung bình \(c_f\).
- Kết quả thành công có xác suất \(p\), thất bại có xác suất \(q=1-p\).
- Các cặp kết quả/chi phí của các lần thử độc lập và cùng phân phối.

Trước khi thành công, số lần thất bại kỳ vọng là \(q/p\). Có đúng một lần thử thành công. Vì vậy:

\[
\boxed{
\mathbb E[C]
=c_s+\frac qp c_f.
}
\]

Tương đương:

\[
\mathbb E[C]=\frac{pc_s+qc_f}{p}.
\]

Nếu \(c_s=c_f=c\), ta thu lại \(c/p\).

Nếu chi phí một lần thử phụ thuộc vào việc nó thành công hay thất bại, không được lấy một chi phí trung bình tùy ý rồi chia cho \(p\). Cần tính trung bình có điều kiện theo kết quả như công thức trên.

## 9. Chi phí thử thay đổi theo số lần

Có thể lần thử thứ \(i\) có chi phí xác định \(c_i\), chẳng hạn vì kích thước dữ liệu hoặc thời gian chờ tăng dần. Với xác suất thành công cố định \(p\), lần thử thứ \(i\) chỉ được thực hiện nếu \(i-1\) lần trước thất bại.

Xác suất lần thử \(i\) được bắt đầu:

\[
\Pr(T\geq i)=q^{i-1}.
\]

Do đó:

\[
\boxed{
\mathbb E[C]
=\sum_{i=1}^{\infty}q^{i-1}c_i.
}
\]

Nếu mỗi lần thử có chi phí \(c_i=c\), tổng là:

\[
\sum_{i=1}^{\infty}q^{i-1}c
=\frac c{1-q}
=\frac cp.
\]

Nếu chi phí tăng theo số lần thử, chuỗi có thể lớn hơn nhiều hoặc thậm chí phân kỳ. Ví dụ, nếu chi phí tăng theo cấp số nhân \(c_i=c_0a^{i-1}\), thì:

\[
\mathbb E[C]
=c_0\sum_{i=1}^{\infty}(aq)^{i-1}.
\]

Chuỗi hội tụ khi \(aq<1\), và khi đó:

\[
\mathbb E[C]=\frac{c_0}{1-aq}.
\]

Nếu \(aq\geq1\), kỳ vọng chi phí là vô hạn trong mô hình này, dù xác suất cuối cùng thành công vẫn bằng 1 khi \(p>0\).

## 10. Thử lại có giới hạn

Một thuật toán không nhất thiết phải thử đến khi thành công. Nó có thể dừng sau tối đa \(r\) lần rồi trả trạng thái thất bại, báo lỗi hoặc chuyển sang thuật toán dự phòng.

Gọi:

\[
T_r=\min(T,r)
\]

là số lần thử thực tế khi giới hạn tối đa \(r\).

Ta có:

\[
\Pr(T_r\geq i)=q^{i-1},
\qquad i=1,\ldots,r.
\]

Theo công thức kỳ vọng qua các xác suất sống sót:

\[
\begin{aligned}
\mathbb E[T_r]
&=\sum_{i=1}^{r}\Pr(T_r\geq i)\\
&=\sum_{i=1}^{r}q^{i-1}\\
&=\frac{1-q^r}{1-q}.
\end{aligned}
\]

Vì \(1-q=p\):

\[
\boxed{
\mathbb E[T_r]=\frac{1-q^r}{p}.
}
\]

Xác suất hết giới hạn mà chưa thành công:

\[
\boxed{\Pr(\text{hết lượt và thất bại})=q^r.}
\]

Nếu chi phí mỗi lần thử là \(c\), chi phí thử kỳ vọng:

\[
\boxed{
\mathbb E[C_{\mathrm{attempts}}]
=c\frac{1-q^r}{p}.
}
\]

Giới hạn số lần thử tạo ra một đánh đổi: chi phí tối đa được chặn, nhưng vẫn có xác suất không hoàn thành.

## 11. Kết hợp thử lại với phương án dự phòng

Sau \(r\) lần thất bại, thuật toán có thể chạy một phương án dự phòng có chi phí \(C_b\). Khi đó:

\[
C=cT_r+\mathbf 1_{\{T>r\}}C_b.
\]

Lấy kỳ vọng:

\[
\boxed{
\mathbb E[C]
=c\frac{1-q^r}{p}+q^r C_b.
}
\]

Nếu chi phí dự phòng cũng phụ thuộc trạng thái sau \(r\) lần thất bại, thay \(C_b\) bằng kỳ vọng có điều kiện:

\[
\mathbb E[C]
=c\frac{1-q^r}{p}
+q^r\mathbb E[C_b\mid T>r].
\]

Ví dụ, thuật toán thử sinh một cấu hình ngẫu nhiên tối đa 20 lần. Nếu vẫn thất bại, nó chuyển sang một thuật toán xác định chậm hơn nhưng chắc chắn tìm được cấu hình nếu cấu hình tồn tại.

Đây là cách thiết kế hữu ích khi muốn kết hợp tốc độ trung bình tốt của thuật toán ngẫu nhiên với giới hạn thời gian hoặc tính chắc chắn của phương án dự phòng.

## 12. Chọn số lần thử theo xác suất lỗi cho phép

Giả sử yêu cầu xác suất thất bại không vượt quá \(\delta\). Ta cần:

\[
q^r\leq\delta.
\]

Với \(0<p<1\):

\[
r\geq\frac{\ln\delta}{\ln q}.
\]

Chọn:

\[
r=\left\lceil\frac{\ln\delta}{\ln(1-p)}\right\rceil.
\]

Khi \(p\) nhỏ, có bất đẳng thức:

\[
(1-p)^r\leq e^{-pr}.
\]

Vì vậy một lựa chọn đủ an toàn là:

\[
\boxed{
r\geq\frac{\ln(1/\delta)}p.
}
\]

Đây là cận đơn giản, thường hơi bảo thủ so với công thức logarit chính xác.

Ví dụ, nếu mỗi lần thử thành công với xác suất ít nhất \(0.1\), muốn xác suất thất bại sau giới hạn không quá \(0.001\), có thể chọn:

\[
r\geq\frac{\ln 1000}{0.1}\approx69.08.
\]

Chọn 70 lần thử bảo đảm xác suất thất bại nhỏ hơn mục tiêu theo cận mũ. Nếu biết chính xác \(p\), có thể dùng công thức logarit để tìm số lượt nhỏ nhất.

## 13. Xác suất thành công khác nhau giữa các lần thử

Không phải mọi lần thử đều có cùng xác suất thành công. Gọi \(p_i\) là xác suất lần thử thứ \(i\) thành công với điều kiện tất cả các lần trước đã thất bại:

\[
p_i=\Pr(S_i\mid F_1,\ldots,F_{i-1}).
\]

Đặt:

\[
q_i=1-p_i.
\]

Xác suất còn phải thử đến lần \(i\):

\[
s_i=\Pr(T\geq i)
=\prod_{j=1}^{i-1}q_j,
\]

với quy ước \(s_1=1\).

Xác suất thành công đúng ở lần \(i\):

\[
\Pr(T=i)=s_i p_i.
\]

Xác suất chưa thành công sau \(r\) lần:

\[
\boxed{
\Pr(T>r)=\prod_{i=1}^{r}(1-p_i).
}
\]

Kỳ vọng số lần thử đến thành công, nếu chuỗi có thể tiếp tục vô hạn:

\[
\boxed{
\mathbb E[T]=\sum_{i=1}^{\infty}s_i
=\sum_{i=1}^{\infty}
\prod_{j=1}^{i-1}(1-p_j).
}
\]

Nếu chi phí xác định của lần thử \(i\) là \(c_i\), kỳ vọng tổng chi phí:

\[
\boxed{
\mathbb E[C]=\sum_{i=1}^{\infty}s_i c_i,
}
\]

miễn là chuỗi kỳ vọng hội tụ.

## 14. Xác suất thành công có điều kiện và trạng thái thích nghi

Định nghĩa \(p_i\) có điều kiện rất hữu ích khi thuật toán thay đổi trạng thái sau mỗi lần thất bại.

Ví dụ:

- Mỗi lần thử loại bỏ một ứng viên đã thất bại.
- Thuật toán cập nhật tham số hoặc chọn một vùng tìm kiếm mới.
- Mỗi lần gửi lại sử dụng một tuyến khác.
- Một thuật toán tìm kiếm ngẫu nhiên ghi nhớ các trạng thái đã thăm.

Trong các trường hợp này, các lần thử không nhất thiết độc lập. Nhưng nếu biết xác suất thành công có điều kiện \(p_i\) sau mọi lịch sử thất bại, công thức tích xác suất sống sót vẫn đúng.

Nếu có một cận dưới đồng đều:

\[
p_i\geq p_{\min}>0
\]

cho mọi lần thử và mọi lịch sử thất bại hợp lệ, thì:

\[
s_i\leq(1-p_{\min})^{i-1}.
\]

Suy ra:

\[
\boxed{\mathbb E[T]\leq\frac1{p_{\min}}.}
\]

Nếu mỗi lần thử tốn không quá \(c_{\max}\), thì:

\[
\boxed{\mathbb E[C]\leq\frac{c_{\max}}{p_{\min}}.}
\]

Đây là cách chứng minh kỳ vọng hữu hạn mà không cần giả định độc lập hoàn toàn.

## 15. Thành công gần như chắc chắn nhưng kỳ vọng vẫn vô hạn

Xác suất cuối cùng thành công bằng 1 không đủ để kết luận số lần thử kỳ vọng hữu hạn.

Xét mô hình có xác suất thành công có điều kiện:

\[
p_i=\frac1{i+1},\qquad i=1,2,\ldots
\]

Khi đó:

\[
q_i=\frac i{i+1}.
\]

Xác suất thất bại qua \(r\) lần:

\[
\begin{aligned}
\Pr(T>r)
&=\prod_{i=1}^{r}\frac i{i+1}\\
&=\frac1{r+1}.
\end{aligned}
\]

Khi \(r\to\infty\), xác suất này tiến về 0. Do đó thuật toán cuối cùng thành công với xác suất 1.

Tuy nhiên:

\[
\begin{aligned}
\mathbb E[T]
&=\sum_{i=1}^{\infty}\Pr(T\geq i)\\
&=1+\sum_{r=1}^{\infty}\frac1{r+1}\\
&=\infty.
\end{aligned}
\]

Vì chuỗi điều hòa phân kỳ, số lần thử kỳ vọng là vô hạn. Ví dụ này cho thấy cần phân biệt:

- **Kết thúc gần như chắc chắn:** xác suất không bao giờ thành công bằng 0.
- **Kỳ vọng thời gian hữu hạn:** tổng các xác suất còn phải chạy ở từng thời điểm hội tụ.

Hai tính chất không tương đương.

## 16. Ví dụ: lấy mẫu chấp nhận (rejection sampling)

Giả sử một thuật toán sinh ứng viên đều từ tập \(U\) có \(N\) phần tử. Chỉ có \(K\) phần tử thỏa điều kiện cần lấy.

Mỗi lần sinh:

1. Chọn một ứng viên đều từ \(U\).
2. Kiểm tra ứng viên có thuộc tập hợp lệ hay không.
3. Chấp nhận nếu hợp lệ; nếu không thì loại và sinh lại.

Xác suất chấp nhận:

\[
p=\frac KN.
\]

Số lần sinh kỳ vọng:

\[
\boxed{\mathbb E[T]=\frac NK.}
\]

Số lần bị từ chối kỳ vọng:

\[
\boxed{\mathbb E[R]=\frac{N-K}{K}.}
\]

Nếu sinh và kiểm tra mỗi ứng viên tốn \(c\), chi phí kỳ vọng:

\[
\mathbb E[C]=c\frac NK.
\]

Khi tập hợp lệ rất nhỏ so với toàn bộ tập ứng viên, \(K/N\) nhỏ và rejection sampling có thể rất tốn kém. Khi đó nên tìm một cách sinh trực tiếp từ tập hợp lệ nếu có thể.

## 17. Lấy mẫu có hoàn lại và không hoàn lại trong thử lại

Nếu mỗi lần thử lấy ngẫu nhiên có hoàn lại từ \(N\) phần tử và có \(K\) phần tử thành công, xác suất mỗi lần thành công là:

\[
p=\frac KN.
\]

Các lần lấy độc lập, nên số lần thử có phân phối hình học và kỳ vọng \(N/K\).

Nếu lấy không hoàn lại, xác suất thành công thay đổi sau mỗi lần. Nếu quần thể có \(K\) phần tử thành công, quá trình chắc chắn gặp thành công sau tối đa \(N-K+1\) lần, vì không thể lấy hết \(N-K\) phần tử thất bại mà không còn phần tử thành công.

Nếu thứ tự các phần tử là hoán vị ngẫu nhiên đồng xác suất, vị trí của phần tử thành công đầu tiên có kỳ vọng:

\[
\boxed{\mathbb E[T]=\frac{N+1}{K+1}.}
\]

Kết quả này khác \(N/K\) của lấy có hoàn lại. Khi \(K\) nhỏ, không hoàn lại tránh việc lấy lại một phần tử thất bại đã gặp trước đó.

## 18. Ví dụ: tìm một ô trống bằng chọn ngẫu nhiên

Giả sử một bảng có \(N\) ô, trong đó \(K\) ô đang trống. Một thuật toán chọn ngẫu nhiên một ô và kiểm tra xem ô đó còn trống không. Nếu ô đã được sử dụng, thuật toán thử lại.

Nếu mỗi lần chọn độc lập và có hoàn lại:

\[
p=\frac KN.
\]

Số lần thử kỳ vọng:

\[
\mathbb E[T]=\frac NK.
\]

Nếu bảng đầy dần trong quá trình chạy, \(K\) giảm sau mỗi lần cấp phát. Xác suất thành công không còn cố định. Một phân tích dùng \(p=K_0/N\) cho toàn bộ quá trình có thể sai vì nó bỏ qua trạng thái thay đổi.

Trong trường hợp cần cấp phát nhiều ô và không cho phép chọn lại ô đã kiểm tra, có thể dùng hoán vị ngẫu nhiên hoặc cấu trúc lưu các ô còn trống. Cách biểu diễn dữ liệu có thể loại bỏ nhiều lần thử thất bại.

## 19. Ví dụ: thuật toán Las Vegas

Thuật toán Las Vegas luôn trả về kết quả đúng khi kết thúc, nhưng thời gian chạy phụ thuộc vào lựa chọn ngẫu nhiên.

Một cách triển khai có thể:

1. Sinh một ứng viên bằng ngẫu nhiên.
2. Kiểm tra ứng viên có phải lời giải hợp lệ không.
3. Nếu hợp lệ, trả lời.
4. Nếu không, thử lại.

Nếu xác suất thành công mỗi lần là \(p(n)\) và chi phí một lần thử là \(c(n)\), thời gian kỳ vọng:

\[
\mathbb E[T(n)]=\frac{c(n)}{p(n)}
\]

trong mô hình chi phí mỗi lần thử độc lập với kết quả.

Điều kiện quan trọng là thuật toán phải có cách xác minh ứng viên. Nếu nó có thể trả lời sai mà không phát hiện, việc thử lại không còn bảo đảm kết quả luôn đúng.

Nếu \(p(n)\) có cận dưới nghịch đảo đa thức:

\[
p(n)\geq\frac1{\operatorname{poly}(n)},
\]

và chi phí mỗi lần thử là đa thức, thời gian kỳ vọng cũng là đa thức. Nếu \(p(n)\) nhỏ theo hàm mũ, thời gian kỳ vọng có thể lớn theo hàm mũ.

## 20. Phân biệt Las Vegas và Monte Carlo

Hai lớp thuật toán ngẫu nhiên thường gặp:

| Thuộc tính | Las Vegas | Monte Carlo |
|---|---|---|
| Độ đúng khi kết thúc | Luôn đúng | Có thể sai với xác suất giới hạn |
| Thời gian | Ngẫu nhiên | Thường có cận thời gian đã định |
| Cách xử lý rủi ro | Có thể thử lại đến khi tìm được kết quả đúng | Chấp nhận xác suất lỗi hoặc lặp để giảm lỗi |
| Đại lượng phân tích | Thời gian kỳ vọng, xác suất đuôi | Xác suất lỗi và thời gian chạy |

Một thuật toán Monte Carlo có thể được lặp độc lập để giảm xác suất sai. Nhưng việc lặp có ích khi ta có cách kết hợp kết quả hoặc kiểm tra tính đúng.

Nếu thuật toán có lỗi một phía và có thể xác minh một ứng viên dương tính, có thể chạy lại đến khi có chứng cứ hợp lệ. Nếu lỗi hai phía và không có bộ xác minh, lấy kết quả của lần chạy cuối không tự động biến thuật toán thành Las Vegas.

## 21. Lặp để giảm xác suất lỗi

Giả sử một thuật toán độc lập có xác suất trả lời sai \(e<1/2\). Chạy \(r\) lần độc lập và lấy đa số phiếu.

Nếu mỗi lần chạy có cùng xác suất lỗi và lỗi độc lập, xác suất đa số sai có thể được chặn bằng bất đẳng thức Chernoff:

\[
\Pr(\text{đa số sai})
\leq
\exp\left(-2r\left(\frac12-e\right)^2\right).
\]

Do đó, muốn xác suất lỗi không quá \(\delta\), một cận đủ là:

\[
r\geq
\frac{\ln(1/\delta)}
{2(1/2-e)^2}.
\]

Đây là lặp để giảm lỗi bằng bỏ phiếu, khác với thử lại đến lần thành công đầu tiên. Trong trường hợp thử lại, thuật toán nhận biết thất bại và dừng khi gặp thành công; trong bỏ phiếu, cần chạy đủ số lần và kết hợp kết quả.

## 22. Xác suất thành công phải được chứng minh

Không thể chỉ nói “chọn ngẫu nhiên nên cuối cùng sẽ thành công”. Cần chứng minh một cận cho \(p\).

Các cách thường dùng:

- Đếm số kết quả thành công trên tổng số kết quả đồng xác suất.
- Dùng đối xứng để xác định xác suất của một lựa chọn.
- Dùng xác suất có điều kiện sau mỗi lần thất bại.
- Dùng bất đẳng thức xác suất để chặn dưới xác suất thành công.
- Phân tích cấu trúc dữ liệu và trạng thái để chứng minh số ứng viên hợp lệ.

Nếu xác suất thành công phụ thuộc đầu vào, phải nêu rõ cận theo \(n\). Một cận \(p(n)\geq c\) với hằng số \(c>0\) cho kỳ vọng số lần thử \(O(1)\). Một cận \(p(n)\geq1/n^d\) cho \(O(n^d)\) lần thử kỳ vọng.

Nếu chỉ biết xác suất thành công trung bình trên một phân phối đầu vào, kết luận là kỳ vọng theo phân phối đó. Nó không nhất thiết là cận cho mọi đầu vào riêng lẻ.

## 23. Xác suất thành công rất nhỏ

Giả sử:

\[
p(n)=2^{-n}.
\]

Khi đó:

\[
\mathbb E[T(n)]=2^n.
\]

Mỗi lần thử có thể rất rẻ, nhưng số lần thử kỳ vọng tăng theo hàm mũ. Thuật toán như vậy không có thời gian kỳ vọng đa thức chỉ vì từng lần thử là đa thức.

Ngược lại, nếu:

\[
p(n)=\frac1{n^d}
\]

và một lần thử có chi phí \(O(n^k)\), thì:

\[
\mathbb E[C(n)]=O(n^{k+d}).
\]

Đây là lý do cận dưới cho xác suất thành công quan trọng ngang với phân tích chi phí một lần thử.

## 24. Cận xác suất đuôi cho số lần thử

Với xác suất thành công cố định \(p\), ta có:

\[
\Pr(T>r)=q^r.
\]

Vì \(q=1-p\leq e^{-p}\):

\[
\boxed{
\Pr(T>r)\leq e^{-pr}.
}
\]

Cận này cho thấy xác suất phải thử quá \(r\) lần giảm theo hàm mũ.

Nếu muốn:

\[
\Pr(T>r)\leq n^{-c},
\]

chỉ cần chọn:

\[
r\geq\frac{c\ln n}{p}.
\]

Với \(p\) là hằng số, số lần thử \(O(\log n)\) đủ để xác suất vượt giới hạn giảm đa thức theo \(n\).

Kỳ vọng \(1/p\) và cận đuôi \(e^{-pr}\) trả lời hai câu hỏi khác nhau:

- Kỳ vọng: trung bình cần bao nhiêu lần thử.
- Cận đuôi: xác suất phải thử lâu hơn một ngưỡng cụ thể là bao nhiêu.

## 25. Chính sách backoff và chi phí chờ

Trong hệ thống phân tán, gửi lại ngay sau mỗi thất bại có thể làm tăng tải và khiến nhiều máy khách tiếp tục va chạm. Exponential backoff tăng thời gian chờ sau mỗi lần thất bại.

Giả sử sau lần thất bại thứ \(i\), hệ thống chờ \(d_i\) trước lần thử kế tiếp. Với xác suất thất bại độc lập \(q\), thời gian chờ thứ \(i\) chỉ xảy ra nếu \(i\) lần đầu đều thất bại:

\[
\Pr(\text{phải chờ }d_i)=q^i.
\]

Do đó:

\[
\boxed{
\mathbb E[W]=\sum_{i=1}^{\infty}q^i d_i.
}
\]

Nếu:

\[
d_i=d_0a^{i-1},\qquad a>1,
\]

thì:

\[
\mathbb E[W]
=d_0q\sum_{i=1}^{\infty}(aq)^{i-1}.
\]

Chuỗi hội tụ khi \(aq<1\), và:

\[
\mathbb E[W]=\frac{d_0q}{1-aq}.
\]

Nếu \(aq\geq1\), kỳ vọng thời gian chờ vô hạn trong mô hình backoff không giới hạn này. Vì vậy exponential backoff cần có giới hạn, trần thời gian hoặc chính sách dừng phù hợp với yêu cầu hệ thống.

Trong triển khai, backoff thường có jitter (nhiễu ngẫu nhiên) để nhiều máy khách không thức dậy cùng lúc. Khi có jitter, cần dùng kỳ vọng của thời gian chờ có điều kiện thay cho một dãy \(d_i\) cố định.

## 26. Thử lại có giới hạn và giới hạn độ trễ

Một hệ thống thực tế thường đặt:

- Số lần thử tối đa.
- Thời gian chờ tối đa giữa các lần thử.
- Deadline tổng cho toàn bộ thao tác.
- Phương án dự phòng khi hết lượt.

Nếu mỗi lần thử có chi phí tối đa \(c_{\max}\), có tối đa \(r\) lần thử và tổng thời gian chờ tối đa \(W_{\max}\), thời gian thực thi được chặn bởi:

\[
C_{\max}\leq r c_{\max}+W_{\max}+C_{\mathrm{fallback,max}}.
\]

Đây là cận cứng nếu từng thành phần có cận cứng. Nó khác với cận kỳ vọng \(c/p\), vốn không ngăn một chuỗi hiếm gặp kéo dài.

Nếu deadline cắt ngang một lần thử, mô hình chi phí cần tính phần công việc đã thực hiện trước khi dừng. Không thể luôn xem mỗi lần thử là nguyên tử có chi phí cố định.

## 27. Xác suất thành công có thể tăng hoặc giảm theo thời gian

Một chiến lược thử lại có thể cải thiện xác suất thành công sau mỗi lần thất bại, chẳng hạn loại bỏ vùng đã kiểm tra. Ngược lại, xác suất có thể giảm khi tài nguyên hợp lệ cạn dần.

Nếu \(p_i\) là xác suất thành công có điều kiện ở lần \(i\), xác suất thành công cuối cùng sau \(r\) lần là:

\[
1-\prod_{i=1}^{r}(1-p_i).
\]

Khi \(p_i\) tăng theo \(i\), công thức vẫn đúng. Không được thay toàn bộ \(p_i\) bằng \(p_1\) hoặc trung bình số học nếu chưa chứng minh một cận phù hợp.

Nếu mọi \(p_i\geq p_{\min}\), ta có cận:

\[
\Pr(T>r)\leq(1-p_{\min})^r.
\]

Nếu chỉ biết \(p_i\) trung bình theo một cách nào đó, cần xem xét phụ thuộc và lịch sử điều kiện trước khi suy ra xác suất sống sót.

## 28. So sánh thử lại với lấy mẫu không hoàn lại

Giả sử có \(N\) ứng viên, trong đó \(K\) ứng viên thành công.

**Có hoàn lại:** mỗi lần chọn độc lập, xác suất thành công \(p=K/N\). Số lần thử kỳ vọng là \(N/K\), nhưng có thể thử lặp một ứng viên thất bại nhiều lần.

**Không hoàn lại:** mỗi ứng viên chỉ được xét tối đa một lần. Nếu chọn thứ tự ngẫu nhiên, vị trí thành công đầu tiên có kỳ vọng \((N+1)/(K+1)\), và quá trình chắc chắn thành công không muộn hơn lần \(N-K+1\).

Không hoàn lại giảm lặp vô ích khi tập ứng viên hữu hạn và có thể đánh dấu ứng viên đã xét. Nhưng nó có thể cần bộ nhớ hoặc cấu trúc dữ liệu để tránh chọn trùng. Nếu quần thể quá lớn hoặc không thể lưu, lấy có hoàn lại có thể đơn giản hơn.

## 29. Tác động đến thời gian, bộ nhớ và I/O

Phân tích thử lại không chỉ gồm số lần lặp:

- **Thời gian CPU:** chi phí sinh ứng viên, kiểm tra, cập nhật trạng thái và thử lại.
- **Bộ nhớ:** danh sách ứng viên đã thử, tập chống trùng, trạng thái bộ sinh ngẫu nhiên hoặc bộ đệm.
- **I/O:** đọc lại dữ liệu, gửi gói tin, ghi log hoặc truy cập tài nguyên từ xa.
- **Đồng bộ:** nhiều tiến trình có thể thử đồng thời và cạnh tranh cùng tài nguyên.

Nếu một lần thử tạo ra dữ liệu lớn rồi thất bại, chi phí dọn dẹp cũng thuộc chi phí thực tế. Nếu lần thử sau tái sử dụng kết quả trung gian, chi phí có thể giảm; khi đó các lần thử không còn cùng chi phí và cần dùng tổng có trọng số theo xác suất sống sót.

Trong hệ thống phân tán, một yêu cầu có thể đã được máy chủ xử lý nhưng phản hồi bị mất. Gửi lại có thể thực hiện hành động lần thứ hai. Vì vậy retry cần khóa idempotency hoặc cơ chế khử trùng lặp nếu hành động không được phép lặp.

## 30. Mã giả thử lại không giới hạn

~~~text
RETRY-UNTIL-SUCCESS():
    while true:
        candidate = GENERATE-CANDIDATE()
        if VERIFY(candidate):
            return candidate
~~~

Để thuật toán có ý nghĩa:

- GENERATE-CANDIDATE phải có phân phối xác định trong mô hình.
- VERIFY phải nhận biết đúng ứng viên hợp lệ.
- Phải chứng minh xác suất thành công dương.
- Nếu dùng để chứng minh thời gian kỳ vọng hữu hạn, cần cận dưới đủ tốt cho xác suất thành công có điều kiện.

Nếu xác suất thành công dương nhưng rất nhỏ, thuật toán vẫn kết thúc gần như chắc chắn trong mô hình độc lập, song kỳ vọng có thể quá lớn để dùng thực tế.

## 31. Mã giả thử lại có giới hạn và dự phòng

~~~text
RETRY-WITH-LIMIT(r):
    for attempt = 1 to r:
        candidate = GENERATE-CANDIDATE()
        if VERIFY(candidate):
            return SUCCESS(candidate)

    return FALLBACK-OR-FAILURE()
~~~

Nếu mỗi lần thử độc lập với xác suất thành công \(p\), xác suất đi đến phương án dự phòng:

\[
q^r=(1-p)^r.
\]

Nếu phương án dự phòng luôn trả lời đúng và có thời gian hữu hạn, thuật toán tổng thể có thể có cận thời gian tối đa. Nếu phương án dự phòng chỉ báo thất bại, kết quả của thuật toán có thể không hoàn thành nhưng xác suất này được chặn bởi \(q^r\).

## 32. Ví dụ số về chi phí kỳ vọng

Một thuật toán sinh cấu hình có:

- Xác suất cấu hình hợp lệ mỗi lần: \(p=0.05\).
- Chi phí sinh và kiểm tra một cấu hình: \(c=4\) mili giây.

Số lần thử kỳ vọng:

\[
\mathbb E[T]=\frac1{0.05}=20.
\]

Thời gian kỳ vọng:

\[
\mathbb E[C]=20\cdot4=80\text{ ms}.
\]

Nếu giới hạn tối đa 60 lần thử, xác suất thất bại:

\[
\Pr(T>60)=0.95^{60}\approx0.0461.
\]

Xác suất thành công trong 60 lần:

\[
1-0.95^{60}\approx0.9539.
\]

Số lần thử kỳ vọng khi giới hạn 60:

\[
\mathbb E[T_{60}]
=\frac{1-0.95^{60}}{0.05}
\approx19.08.
\]

Thời gian thử kỳ vọng khoảng:

\[
4\cdot19.08\approx76.3\text{ ms}.
\]

Nếu hết 60 lượt, thuật toán có thể chuyển sang phương án dự phòng. Cần tính thêm chi phí dự phòng với trọng số xác suất \(0.95^{60}\).

## 33. So sánh kỳ vọng và phân vị thời gian

Với \(p=0.1\), số lần thử kỳ vọng là 10. Nhưng xác suất cần hơn 10 lần vẫn là:

\[
\Pr(T>10)=0.9^{10}\approx0.3487.
\]

Gần 35% chuỗi thử có thể cần hơn 10 lần. Vì vậy, kỳ vọng 10 không có nghĩa hầu hết mọi lần chạy đều kết thúc trong 10 lần.

Để đạt xác suất hoàn thành ít nhất 99%, cần:

\[
r\geq\frac{\ln0.01}{\ln0.9}\approx43.71.
\]

Chọn 44 lần thử. Số lượt này lớn hơn nhiều so với kỳ vọng, nhưng bảo đảm xác suất thất bại nhỏ hơn 1%.

Khi thiết kế dịch vụ, cần xác định mục tiêu là:

- Thời gian trung bình.
- Phân vị 95%, 99% hoặc cao hơn.
- Xác suất vượt deadline.
- Cận thời gian tối đa.

Một thuật toán có kỳ vọng thấp vẫn có thể không phù hợp nếu đuôi phân phối quá dài.

## 34. Phân tích theo đầu vào xấu nhất và theo phân phối

Giả sử \(p(x)\) là xác suất thành công khi đầu vào là \(x\). Thời gian kỳ vọng có điều kiện theo đầu vào:

\[
\mathbb E[T\mid x]=\frac1{p(x)}
\]

trong mô hình mỗi lần thử đồng nhất.

Nếu đầu vào được lấy từ phân phối \(\mathcal D\), thời gian kỳ vọng tổng thể là:

\[
\mathbb E_{x\sim\mathcal D}
\left[\mathbb E[T\mid x]\right]
=\mathbb E_{x\sim\mathcal D}\left[\frac1{p(x)}\right].
\]

Không thể thay biểu thức này bằng:

\[
\frac1{\mathbb E_{x\sim\mathcal D}[p(x)]}
\]

trong trường hợp tổng quát. Hàm nghịch đảo là phi tuyến; đầu vào có xác suất thành công rất nhỏ có thể làm kỳ vọng thời gian tăng mạnh.

Nếu cần bảo đảm cho mọi đầu vào, hãy tìm:

\[
p_{\min}(n)=\min_{x:\,|x|=n}p(x).
\]

Khi \(p_{\min}(n)>0\), ta có:

\[
\mathbb E[T\mid x]\leq\frac1{p_{\min}(n)}
\]

cho mọi đầu vào kích thước \(n\).

## 35. Cận dưới cho thời gian của thuật toán thử lại

Nếu mỗi lần thử chỉ có xác suất thành công \(p\), mọi thuật toán phải quan sát đủ thông tin để phân biệt lần thử thành công với thất bại. Trong mô hình thử độc lập và dừng ở thành công đầu tiên, số lần thử có phân phối hình học; do đó:

\[
\mathbb E[T]=\frac1p.
\]

Đây không phải cận dưới cho mọi thuật toán giải cùng bài toán. Một thuật toán khác có thể sinh trực tiếp lời giải hợp lệ, cải thiện \(p\), hoặc tránh thử lại. Công thức là chi phí chính xác của chính chiến lược lặp độc lập này.

Khi so sánh với một thuật toán xác định hoặc một thuật toán ngẫu nhiên khác, phải so sánh cùng mô hình đầu vào, cùng yêu cầu đúng đắn và cùng chi phí xác minh.

## 36. Đo thực nghiệm xác suất thành công

Để ước lượng \(p\), có thể chạy \(M\) lần thử độc lập và ghi nhận \(X\) lần thành công:

\[
\widehat p=\frac XM.
\]

Ước lượng này có kỳ vọng \(p\) và phương sai:

\[
\operatorname{Var}(\widehat p)=\frac{p(1-p)}M.
\]

Sai số chuẩn ước lượng:

\[
SE(\widehat p)
=\sqrt{\frac{\widehat p(1-\widehat p)}M}.
\]

Nếu số lần thành công rất ít hoặc bằng 0, xấp xỉ chuẩn có thể không phù hợp. Cần dùng khoảng tin cậy nhị thức hoặc cận xác suất phù hợp thay vì kết luận \(p=0\) chỉ từ một mẫu thử không thành công.

Khi ước lượng thời gian kỳ vọng, nên đo riêng:

- Thời gian sinh ứng viên.
- Thời gian xác minh.
- Số lần thử đến thành công.
- Thời gian chờ và chi phí I/O.
- Tỷ lệ thử lại theo đầu vào và trạng thái.

Một phép đo tổng thời gian đơn lẻ khó cho biết nguyên nhân làm thuật toán chậm.

## 37. Những rủi ro khi dùng số liệu thực nghiệm

- **Mẫu quá nhỏ:** không quan sát thấy một lần thất bại hiếm không có nghĩa xác suất thất bại bằng 0.
- **Đầu vào không đại diện:** xác suất thành công có thể thay đổi theo phân phối dữ liệu.
- **Thử nghiệm không độc lập:** bộ sinh ngẫu nhiên hoặc trạng thái dùng chung có thể tạo tương quan.
- **Chỉ đo lần thành công:** bỏ các lần thất bại làm thời gian trung bình bị đánh giá thấp.
- **Không tính thời gian chờ:** retry trong hệ thống mạng có thể bị chi phối bởi backoff.
- **Bỏ chi phí xác minh:** ứng viên phải được kiểm tra trước khi chấp nhận.
- **Dùng trung bình thay cho phân vị:** thời gian có đuôi dài có thể làm trải nghiệm thực tế kém dù trung bình thấp.

## 38. Quy trình phân tích thuật toán thử lại

Khi gặp thuật toán có vòng lặp thử lại:

1. **Định nghĩa thành công:** điều kiện nào khiến thuật toán dừng?
2. **Mô tả một lần thử:** sinh gì, kiểm tra gì, chi phí nào phát sinh?
3. **Tính xác suất:** tìm \(p\) hoặc xác suất có điều kiện \(p_i\).
4. **Kiểm tra giả định:** các lần thử độc lập, đồng nhất hay phụ thuộc trạng thái?
5. **Tính phân phối số lần thử:** hình học nếu \(p\) cố định; tích xác suất sống sót nếu \(p_i\) thay đổi.
6. **Tính kỳ vọng:** dùng \(1/p\) hoặc tổng xác suất còn phải thử.
7. **Tính chi phí:** nhân với chi phí mỗi lần thử chỉ khi giả định phù hợp; nếu chi phí thay đổi, cộng theo xác suất lần thử được thực hiện.
8. **Xem thế năng trạng thái:** nếu thất bại loại bỏ ứng viên hoặc thay đổi cấu trúc, đưa trạng thái đó vào \(p_i\) và chi phí.
9. **Xác định chính sách dừng:** vô hạn, tối đa \(r\), deadline hay phương án dự phòng.
10. **Tính xác suất thất bại:** với \(p\) cố định là \(q^r\); với \(p_i\) là tích các \(1-p_i\).
11. **Phân tích đuôi:** tính xác suất vượt ngân sách, không chỉ kỳ vọng.
12. **Tính bộ nhớ và I/O:** trạng thái đã thử, dữ liệu sinh lại, thông điệp gửi lại và chi phí dọn dẹp.
13. **Kiểm tra đúng đắn:** bộ xác minh có nhận biết chính xác thành công không?
14. **Đo thực nghiệm:** ước lượng \(p\), phân phối thời gian và phân vị trên dữ liệu đại diện.

## 39. Những lỗi thường gặp

- **Chỉ tính chi phí một lần thử:** phải tính số lần thử kỳ vọng hoặc chi phí có giới hạn.
- **Dùng \(1/p\) khi các lần thử không đồng nhất:** cần dùng tích xác suất sống sót và tổng kỳ vọng.
- **Nhầm số lần thử với số lần thử lại:** \(1/p\) bao gồm lần thành công, còn số thất bại kỳ vọng là \((1-p)/p\).
- **Cho rằng xác suất thành công dương là đủ:** cần cận đủ mạnh nếu muốn kỳ vọng hữu hạn hoặc đa thức.
- **Nhầm kết thúc gần như chắc chắn với kỳ vọng hữu hạn:** xác suất kết thúc bằng 1 không bảo đảm kỳ vọng số lần thử hữu hạn.
- **Bỏ chi phí thành công khác chi phí thất bại:** dùng \(c_s+(q/p)c_f\) khi hai chi phí có điều kiện khác nhau.
- **Bỏ chi phí tăng theo số lần thử:** cần cộng \(q^{i-1}c_i\), không nhân một chi phí cố định nếu chi phí thay đổi.
- **Quên xác suất hết giới hạn:** sau \(r\) lần, xác suất chưa thành công là \(q^r\).
- **Đặt số lần thử theo cảm tính:** dùng mục tiêu xác suất lỗi \(\delta\) để tính \(r\).
- **Coi thử lại luôn an toàn:** thao tác gửi lại có thể bị thực hiện hai lần nếu hệ thống không có tính idempotent.
- **Nhầm Las Vegas với Monte Carlo:** một bên luôn đúng khi kết thúc, bên kia cho phép xác suất sai.
- **Dùng kỳ vọng làm cận độ trễ tối đa:** cần phân tích xác suất đuôi hoặc đặt giới hạn số lần thử.
- **Bỏ qua trạng thái thay đổi:** loại ứng viên thất bại có thể làm \(p_i\) tăng; tài nguyên cạn dần có thể làm \(p_i\) giảm.
- **Ước lượng \(p\) từ quá ít lần chạy:** không quan sát thành công không chứng minh xác suất bằng 0.

## 40. Tự kiểm tra

**Câu 1.** Nếu mỗi lần thử độc lập có xác suất thành công \(p\), số lần thử đến thành công đầu tiên có kỳ vọng bao nhiêu?

**Đáp án:** \(1/p\), theo phân phối hình học đếm cả lần thành công.

**Câu 2.** Số lần thất bại kỳ vọng trước thành công đầu tiên là bao nhiêu?

**Đáp án:** \((1-p)/p\).

**Câu 3.** Xác suất chưa thành công sau \(r\) lần thử là bao nhiêu?

**Đáp án:** \((1-p)^r\).

**Câu 4.** Nếu mỗi lần thử tốn \(c\) và độc lập với kết quả, chi phí kỳ vọng đến thành công là bao nhiêu?

**Đáp án:** \(c/p\).

**Câu 5.** Nếu chi phí thành công là \(c_s\), chi phí thất bại là \(c_f\), kỳ vọng tổng chi phí là gì?

**Đáp án:** \(c_s+((1-p)/p)c_f\), với các lần thử độc lập cùng phân phối.

**Câu 6.** Khi xác suất thành công thay đổi theo lần thử, xác suất chưa thành công sau \(r\) lần là gì?

**Đáp án:** \(\prod_{i=1}^{r}(1-p_i)\), trong đó \(p_i\) là xác suất thành công có điều kiện sau các lần trước thất bại.

**Câu 7.** Vì sao kết thúc gần như chắc chắn không đồng nghĩa kỳ vọng thời gian hữu hạn?

**Đáp án:** Xác suất sống sót có thể tiến về 0 nhưng tổng các xác suất sống sót vẫn phân kỳ; khi đó thuật toán kết thúc với xác suất 1 nhưng kỳ vọng số lần thử là vô hạn.

**Câu 8.** Muốn xác suất thất bại sau tối đa \(r\) lần không quá \(\delta\), cần điều kiện nào?

**Đáp án:** \((1-p)^r\leq\delta\), tương đương \(r\geq\ln(\delta)/\ln(1-p)\) khi \(0<p<1\).

## Kết luận

Thuật toán thử lại phải được phân tích bằng cả xác suất thành công và chi phí của mỗi lần thử. Với các lần thử độc lập, cùng xác suất thành công \(p\), số lần thử đến thành công có phân phối hình học, kỳ vọng \(1/p\), còn xác suất thất bại sau \(r\) lần là \((1-p)^r\). Nếu chi phí mỗi lần thử là \(c\) và độc lập với kết quả, chi phí kỳ vọng là \(c/p\); nếu chi phí thành công và thất bại khác nhau, phải dùng chi phí có điều kiện. Khi xác suất thay đổi theo trạng thái, dùng xác suất thành công có điều kiện \(p_i\) và cộng xác suất sống sót. Thử lại có giới hạn cho phép kiểm soát xác suất lỗi và thời gian tối đa, nhưng cần tính cả phương án dự phòng. Một phân tích đầy đủ phải phân biệt kết thúc gần như chắc chắn với kỳ vọng hữu hạn, Las Vegas với Monte Carlo, kỳ vọng với xác suất đuôi, đồng thời tính chi phí xác minh, bộ nhớ, I/O và tác động của việc gửi lại.
