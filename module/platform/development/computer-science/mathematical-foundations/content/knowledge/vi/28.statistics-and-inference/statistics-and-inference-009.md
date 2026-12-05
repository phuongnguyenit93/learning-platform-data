# Sai lầm loại I, sai lầm loại II và lực kiểm định

Kiểm định giả thuyết thống kê dùng dữ liệu mẫu để đánh giá một tuyên bố về tổng thể. Vì chỉ quan sát một mẫu ngẫu nhiên, quyết định kiểm định có thể đúng hoặc sai. Ta có thể bác bỏ một giả thuyết không đúng, nhưng cũng có thể bác bỏ nhầm một giả thuyết thực sự đúng; ngược lại, ta có thể không phát hiện được một khác biệt đang tồn tại.

Hai rủi ro này được mô tả bằng **sai lầm loại I** và **sai lầm loại II**. **Lực kiểm định** (power) đo khả năng phát hiện một hiệu ứng cụ thể khi hiệu ứng đó thực sự tồn tại. Ba khái niệm liên hệ trực tiếp với ngưỡng ý nghĩa, cỡ mẫu, độ biến thiên và độ lớn hiệu ứng. Hiểu chúng giúp thiết kế thí nghiệm có khả năng trả lời câu hỏi trước khi thu thập dữ liệu.

## 1. Khung kiểm định giả thuyết

### 1.1. Giả thuyết không và giả thuyết đối

Một kiểm định thường bắt đầu với hai giả thuyết:

- **Giả thuyết không** \(H_0\): mô tả trạng thái chuẩn, không có khác biệt hoặc không có hiệu ứng theo câu hỏi đang xét.
- **Giả thuyết đối** \(H_1\): mô tả khác biệt hoặc hiệu ứng mà ta muốn tìm bằng chứng.

Ví dụ, một hệ thống được cho là có thời gian phản hồi trung bình 200 ms. Ta muốn kiểm tra liệu phiên bản mới có làm thay đổi thời gian trung bình hay không:

\[
H_0:\mu=200,\qquad H_1:\mu\ne200.
\]

Nếu câu hỏi chỉ quan tâm phiên bản mới nhanh hơn:

\[
H_0:\mu\geq200,\qquad H_1:\mu<200.
\]

Trong thực hành, cách viết \(H_0:\mu=\mu_0\) thường được dùng để xác định phân phối tại biên khi xây dựng kiểm định một phía.

### 1.2. Thống kê kiểm định

Từ dữ liệu mẫu, ta tính một thống kê kiểm định \(T\), chẳng hạn:

- Trung bình mẫu.
- Tỷ lệ mẫu.
- Hiệu giữa hai trung bình.
- Thống kê z, t, chi bình phương hoặc F.

Phân phối của T dưới \(H_0\) cho biết những giá trị nào là bất thường nếu giả thuyết không đúng.

### 1.3. Quy tắc quyết định

Một kiểm định xác định trước vùng bác bỏ \(R\):

- Nếu \(T\in R\), bác bỏ \(H_0\).
- Nếu \(T\notin R\), không bác bỏ \(H_0\).

Quy tắc cũng có thể được diễn đạt qua p-value: bác bỏ \(H_0\) nếu p-value không lớn hơn mức ý nghĩa \(\alpha\).

Không bác bỏ \(H_0\) không có nghĩa đã chứng minh \(H_0\) đúng. Kết quả có thể đơn giản là chưa đủ thông tin để phát hiện khác biệt.

## 2. Bốn kết quả có thể có của kiểm định

Quyết định thống kê có hai khả năng: bác bỏ hoặc không bác bỏ \(H_0\). Thực tế cũng có hai trạng thái: \(H_0\) đúng hoặc \(H_1\) đúng. Kết hợp hai chiều này tạo thành bảng:

| Trạng thái thực tế | Bác bỏ \(H_0\) | Không bác bỏ \(H_0\) |
|---|---|---|
| \(H_0\) đúng | Sai lầm loại I | Quyết định đúng |
| \(H_1\) đúng | Quyết định đúng | Sai lầm loại II |

Hai loại sai lầm mô tả hai cách quyết định sai khác nhau:

- Loại I: báo có hiệu ứng trong khi thực tế không có hiệu ứng theo \(H_0\).
- Loại II: không phát hiện hiệu ứng trong khi một phương án thuộc \(H_1\) thực sự đúng.

## 3. Sai lầm loại I và mức ý nghĩa \(\alpha\)

### 3.1. Định nghĩa

Sai lầm loại I xảy ra khi kiểm định bác bỏ \(H_0\) dù \(H_0\) đúng.

Với một giả thuyết không đơn \(H_0\), mức sai lầm loại I tại tham số \(\theta\in H_0\) là:

\[
P_\theta(\text{bác bỏ }H_0).
\]

Mức ý nghĩa \(\alpha\) là giới hạn xác suất sai lầm loại I mà thiết kế kiểm định kiểm soát. Với giả thuyết không tổng quát, một kiểm định mức \(\alpha\) thường yêu cầu:

\[
\sup_{\theta\in H_0}
P_\theta(\text{bác bỏ }H_0)\leq\alpha.
\]

Với giả thuyết không đơn, điều kiện thường được viết gọn:

\[
\boxed{
P(\text{bác bỏ }H_0\mid H_0\text{ đúng})\leq\alpha.
}
\]

### 3.2. Ý nghĩa của \(\alpha=0.05\)

Nếu kiểm định được thiết kế ở mức ý nghĩa 5%, điều đó có nghĩa: trong các lần lặp lại thí nghiệm khi \(H_0\) đúng và các giả định mô hình được thỏa mãn, xác suất bác bỏ nhầm \(H_0\) được kiểm soát ở mức không quá 5%.

Điều này **không** có nghĩa:

- Xác suất \(H_0\) đúng là 95%.
- Sau khi bác bỏ \(H_0\), xác suất kết luận sai là 5%.
- Mỗi kết quả kiểm định cụ thể có 5% khả năng sai.

\(\alpha\) là thuộc tính của quy tắc kiểm định dưới \(H_0\), không phải xác suất hậu nghiệm của giả thuyết sau khi nhìn dữ liệu.

### 3.3. Chọn mức ý nghĩa

Các mức thường gặp là 0,10; 0,05 và 0,01. Chọn mức nào phụ thuộc hậu quả của việc bác bỏ nhầm:

- Trong thử nghiệm khám phá ban đầu, có thể chấp nhận ngưỡng rộng hơn nếu kết quả sẽ được xác nhận độc lập.
- Trong kiểm tra an toàn hoặc quyết định có hậu quả lớn, có thể cần kiểm soát sai lầm loại I nghiêm ngặt hơn.
- Trong phân tích nhiều giả thuyết, cần xem xét mức sai lầm trên toàn bộ họ kiểm định.

Mức \(\alpha\) nên được xác định trước khi xem kết quả để tránh điều chỉnh ngưỡng theo dữ liệu.

### 3.4. P-value và \(\alpha\)

P-value là xác suất, giả sử \(H_0\) đúng, thu được thống kê kiểm định có mức độ cực đoan ít nhất như dữ liệu quan sát theo hướng được định nghĩa bởi kiểm định.

Quy tắc phổ biến:

\[
\text{Bác bỏ }H_0\quad\text{nếu}\quad p\text{-value}\leq\alpha.
\]

P-value không phải là xác suất \(H_0\) đúng, cũng không phải xác suất kết quả quan sát chỉ do ngẫu nhiên theo nghĩa thông thường. Nó được tính dưới giả định \(H_0\), với mô hình và quy tắc kiểm định đã chọn.

## 4. Sai lầm loại II và xác suất \(\beta\)

### 4.1. Định nghĩa

Sai lầm loại II xảy ra khi không bác bỏ \(H_0\) dù thực tế tham số thuộc một phương án của \(H_1\).

Với một giá trị tham số cụ thể \(\theta\in H_1\), xác suất sai lầm loại II là:

\[
\boxed{
\beta(\theta)
=P_\theta(\text{không bác bỏ }H_0).
}
\]

### 4.2. Vì sao \(\beta\) phụ thuộc hiệu ứng?

Giả thuyết đối thường gồm nhiều giá trị tham số. Một hiệu ứng rất nhỏ có thể khó phát hiện, trong khi hiệu ứng lớn dễ được phát hiện hơn. Vì vậy, không có một giá trị \(\beta\) duy nhất cho toàn bộ \(H_1\) trong mọi kiểm định.

Ta phải nêu rõ \(\beta\) được tính tại phương án nào, chẳng hạn:

\[
\mu=\mu_0+\delta
\]

với \(\delta\) là độ chênh lệch cụ thể cần phát hiện.

### 4.3. Không bác bỏ không đồng nghĩa chấp nhận

Nếu kết quả không có ý nghĩa thống kê, ta chỉ kết luận dữ liệu chưa cung cấp đủ bằng chứng để bác bỏ \(H_0\) theo kiểm định đã chọn.

Điều này có thể do:

- \(H_0\) thực sự đúng.
- Hiệu ứng tồn tại nhưng nhỏ.
- Cỡ mẫu chưa đủ lớn.
- Dữ liệu có biến thiên lớn.
- Phép đo kém chính xác.
- Mô hình hoặc thiết kế kiểm định chưa phù hợp.

Do đó, không nên diễn giải “không có ý nghĩa thống kê” thành “không có hiệu ứng”.

## 5. Lực kiểm định (power)

### 5.1. Định nghĩa

Với một phương án cụ thể \(\theta\in H_1\), lực kiểm định là xác suất bác bỏ \(H_0\) khi phương án đó thực sự đúng:

\[
\boxed{
\operatorname{Power}(\theta)
=1-\beta(\theta).
}
\]

Nếu \(\beta(\theta)=0.20\), lực kiểm định tại phương án đó bằng 0.80, tức 80%.

### 5.2. Ý nghĩa thực tế

Lực kiểm định cao nghĩa là nếu hiệu ứng có độ lớn đã chỉ định thực sự tồn tại, kiểm định có xác suất cao phát hiện được nó.

Lực kiểm định thấp làm tăng nguy cơ bỏ sót hiệu ứng. Điều này đặc biệt đáng quan tâm khi một khác biệt nhỏ vẫn có hậu quả thực tế lớn.

### 5.3. Hàm lực kiểm định

Với tham số \(\theta\), gọi \(R\) là vùng bác bỏ. Hàm lực kiểm định:

\[
\boxed{
\pi(\theta)=P_\theta(T\in R).
}
\]

Khi \(\theta\in H_0\), hàm này mô tả xác suất bác bỏ nhầm. Khi \(\theta\in H_1\), nó mô tả lực kiểm định tại phương án đó.

Một đồ thị power curve biểu diễn \(\pi(\theta)\) theo độ lớn hiệu ứng. Đường cong thường tăng khi hiệu ứng cách xa giá trị giả thuyết không hơn, nhưng hình dạng cụ thể phụ thuộc kiểm định và mô hình.

## 6. Quan hệ giữa \(\alpha\), \(\beta\) và lực kiểm định

### 6.1. Bảng kết quả

| Đại lượng | Ý nghĩa | Được tính khi |
|---|---|---|
| \(\alpha\) | Xác suất sai lầm loại I hoặc mức kiểm soát của nó | \(H_0\) đúng |
| \(\beta(\theta)\) | Xác suất sai lầm loại II tại phương án \(\theta\) | \(\theta\in H_1\) |
| \(1-\beta(\theta)\) | Lực kiểm định tại phương án \(\theta\) | \(\theta\in H_1\) |

### 6.2. Đánh đổi khi giữ cỡ mẫu cố định

Với cùng một thống kê kiểm định và cỡ mẫu, giảm \(\alpha\) thường làm vùng bác bỏ nhỏ hơn. Điều đó khiến sai lầm loại I khó xảy ra hơn, nhưng cũng làm khó phát hiện hiệu ứng và thường tăng \(\beta\).

Ngược lại, tăng \(\alpha\) thường làm tăng lực kiểm định nhưng chấp nhận rủi ro loại I lớn hơn.

Đây là sự đánh đổi của quy tắc quyết định, không phải lý do để chọn \(\alpha\) tùy tiện. Ta thường muốn kiểm soát \(\alpha\) ở mức chấp nhận được rồi tăng cỡ mẫu hoặc cải thiện phép đo để tăng power.

### 6.3. Cỡ mẫu lớn có thể cải thiện cả hai

Khi tăng cỡ mẫu, sai số chuẩn thường giảm. Với cùng hiệu ứng thực tế, thống kê kiểm định có xu hướng cách xa phân phối dưới \(H_0\), nên có thể tăng power mà vẫn giữ \(\alpha\) cố định.

Tuy nhiên, tăng cỡ mẫu làm tăng chi phí, thời gian và có thể khiến khác biệt rất nhỏ trở nên có ý nghĩa thống kê dù không quan trọng về mặt thực tế.

## 7. Những yếu tố quyết định lực kiểm định

### 7.1. Cỡ mẫu

Trong nhiều mô hình, tăng số quan sát làm giảm sai số chuẩn:

\[
\operatorname{SE}(\overline X)=\frac{\sigma}{\sqrt n}
\]

khi các quan sát độc lập, cùng phân phối và có phương sai \(\sigma^2\).

Sai số chuẩn nhỏ giúp phân biệt hiệu ứng với nhiễu dễ hơn, do đó thường tăng power.

### 7.2. Độ lớn hiệu ứng

Hiệu ứng càng xa giá trị giả thuyết không, càng dễ phát hiện. Trong kiểm định trung bình, hiệu ứng thường được biểu diễn:

\[
\delta=|\mu_1-\mu_0|.
\]

Với cùng cỡ mẫu và độ lệch chuẩn, hiệu ứng lớn hơn thường tạo lực kiểm định cao hơn.

### 7.3. Độ biến thiên

Độ lệch chuẩn lớn làm sai số chuẩn lớn hơn, khiến tín hiệu khó tách khỏi nhiễu. Giảm biến thiên bằng phép đo ổn định, thiết kế ghép cặp phù hợp hoặc kiểm soát yếu tố gây nhiễu có thể cải thiện power.

### 7.4. Mức ý nghĩa

Với các yếu tố khác giữ nguyên, tăng \(\alpha\) thường làm tăng power; giảm \(\alpha\) thường làm giảm power. Khi có nhiều kiểm định, hiệu chỉnh mức ý nghĩa làm vấn đề này quan trọng hơn.

### 7.5. Kiểm định một phía hay hai phía

Nếu hướng hiệu ứng được xác định trước và câu hỏi thực sự chỉ quan tâm một phía, kiểm định một phía có thể tập trung vùng bác bỏ vào hướng đó và đạt power cao hơn tại cùng mức \(\alpha\).

Nhưng không được chọn kiểm định một phía sau khi đã nhìn dữ liệu chỉ vì kết quả ở hướng thuận lợi. Nếu hiệu ứng ở hướng ngược lại cũng quan trọng, kiểm định hai phía phù hợp hơn.

### 7.6. Chất lượng thiết kế và dữ liệu

Thiết kế tốt giúp giảm nhiễu và sai số:

- Đo lường nhất quán.
- Phân nhóm ngẫu nhiên đúng cách.
- Hạn chế mất mẫu.
- Xác định trước tiêu chí loại dữ liệu.
- Dùng mô hình phù hợp với cấu trúc lặp hoặc ghép cặp.

Power tính từ một mô hình sai có thể không phản ánh khả năng phát hiện trong thực tế.

## 8. Ví dụ kiểm định trung bình với phân phối chuẩn

### 8.1. Mô hình

Giả sử \(X_1,\ldots,X_n\) độc lập, cùng phân phối chuẩn:

\[
X_i\sim N(\mu,\sigma^2),
\]

trong đó \(\sigma\) đã biết. Ta kiểm định một phía:

\[
H_0:\mu=\mu_0,\qquad H_1:\mu>\mu_0.
\]

Trung bình mẫu:

\[
\overline X=\frac1n\sum_{i=1}^{n}X_i
\]

có phân phối:

\[
\overline X\sim N\left(\mu,\frac{\sigma^2}{n}\right).
\]

### 8.2. Thống kê kiểm định

Đặt:

\[
Z=\frac{\overline X-\mu_0}{\sigma/\sqrt n}.
\]

Dưới \(H_0\):

\[
Z\sim N(0,1).
\]

Với kiểm định mức \(\alpha\), bác bỏ \(H_0\) nếu:

\[
Z>z_{1-\alpha},
\]

trong đó \(z_q\) là phân vị q của phân phối chuẩn tắc.

### 8.3. Tính lực kiểm định tại một hiệu ứng cụ thể

Giả sử giá trị thực là:

\[
\mu_1=\mu_0+\delta,\qquad\delta>0.
\]

Dưới phương án này:

\[
Z\sim N(\lambda,1),\qquad
\lambda=\frac{\delta\sqrt n}{\sigma}.
\]

Sai lầm loại II là xác suất không rơi vào vùng bác bỏ:

\[
\begin{aligned}
\beta(\mu_1)
&=P_{\mu_1}(Z\leq z_{1-\alpha})\\
&=\Phi(z_{1-\alpha}-\lambda).
\end{aligned}
\]

Vì vậy:

\[
\boxed{
\operatorname{Power}(\mu_1)
=1-\Phi\left(
z_{1-\alpha}-\frac{\delta\sqrt n}{\sigma}
\right).
}
\]

Ở đây \(\Phi\) là hàm phân phối tích lũy của chuẩn tắc.

### 8.4. Diễn giải

Biểu thức:

\[
\lambda=\frac{\delta\sqrt n}{\sigma}
\]

là độ lớn hiệu ứng chuẩn hóa theo sai số chuẩn. Nó tăng khi:

- Hiệu ứng \(\delta\) lớn hơn.
- Cỡ mẫu n lớn hơn.
- Độ lệch chuẩn \(\sigma\) nhỏ hơn.

Vì vậy, power tăng theo các thay đổi này trong mô hình đang xét.

### 8.5. Kiểm định hai phía

Với:

\[
H_0:\mu=\mu_0,\qquad H_1:\mu\ne\mu_0,
\]

vùng bác bỏ là:

\[
|Z|>z_{1-\alpha/2}.
\]

Với hiệu ứng chuẩn hóa \(\lambda=(\mu_1-\mu_0)\sqrt n/\sigma\), xác suất không bác bỏ là:

\[
\beta(\mu_1)
=\Phi(z_{1-\alpha/2}-\lambda)
-\Phi(-z_{1-\alpha/2}-\lambda).
\]

Power bằng \(1-\beta(\mu_1)\). Cả hai đuôi đều thuộc vùng bác bỏ, nên công thức khác kiểm định một phía.

## 9. Xác định cỡ mẫu từ power mong muốn

### 9.1. Mục tiêu thiết kế

Thay vì chọn cỡ mẫu tùy ý, ta thường xác định:

- Mức ý nghĩa \(\alpha\).
- Power mục tiêu \(1-\beta\).
- Hiệu ứng nhỏ nhất có ý nghĩa thực tế \(\delta\).
- Độ lệch chuẩn dự kiến \(\sigma\).

Sau đó tính cỡ mẫu đủ để đạt power mục tiêu tại hiệu ứng \(\delta\).

### 9.2. Công thức xấp xỉ cho kiểm định một phía

Với kiểm định trung bình chuẩn một phía, \(\sigma\) đã biết, công thức xấp xỉ:

\[
\boxed{
n\geq
\left(
\frac{\sigma(z_{1-\alpha}+z_{1-\beta})}{\delta}
\right)^2.
}
\]

Trong đó:

- \(z_{1-\alpha}\) là phân vị chuẩn ứng với ngưỡng bác bỏ.
- \(z_{1-\beta}\) là phân vị tương ứng với power mục tiêu.
- \(\delta\) là hiệu ứng cần phát hiện.

### 9.3. Công thức xấp xỉ cho kiểm định hai phía

Với kiểm định hai phía ở mức \(\alpha\), công thức thường dùng:

\[
\boxed{
n\geq
\left(
\frac{\sigma(z_{1-\alpha/2}+z_{1-\beta})}{\delta}
\right)^2.
}
\]

Đây là xấp xỉ thiết kế cho hiệu ứng theo một hướng đã chỉ định về độ lớn; tính power chính xác cần tính cả hai đuôi của phân phối dưới phương án thay thế.

### 9.4. Ví dụ thiết kế

Một nhóm muốn phát hiện mức giảm trung bình ít nhất 5 ms, độ lệch chuẩn dự kiến 12 ms, với \(\alpha=0.05\) và power mục tiêu 80%.

Ta đặt:

\[
\delta=5,\quad\sigma=12,\quad
\alpha=0.05,\quad1-\beta=0.80.
\]

Với kiểm định một phía, thay các phân vị chuẩn tương ứng vào:

\[
n\geq
\left(
\frac{12(z_{0.95}+z_{0.80})}{5}
\right)^2.
\]

Sau khi tính, cần làm tròn lên số nguyên và xem xét tăng thêm cho tỷ lệ mất mẫu hoặc dữ liệu không hợp lệ. Con số cuối cùng phải được kiểm tra lại bằng power chính xác hoặc mô phỏng nếu giả định chuẩn không phù hợp.

### 9.5. Vì sao phải chọn hiệu ứng có ý nghĩa thực tế?

Nếu chọn \(\delta\) rất nhỏ, công thức có thể yêu cầu cỡ mẫu rất lớn. Nhưng nếu hiệu ứng nhỏ đó không làm thay đổi quyết định thực tế, thiết kế có thể tốn kém mà không hữu ích.

Hiệu ứng dùng để tính power nên là mức khác biệt nhỏ nhất mà nhóm nghiên cứu cho là quan trọng, không chỉ là một giá trị dễ đạt power cao.

## 10. Lực kiểm định cho dữ liệu nhị thức

### 10.1. Mô hình tỷ lệ lỗi

Giả sử kiểm tra n sản phẩm và X là số sản phẩm lỗi:

\[
X\sim\operatorname{Binomial}(n,p).
\]

Ta muốn kiểm tra tỷ lệ lỗi có tăng so với mức chuẩn \(p_0\) hay không:

\[
H_0:p=p_0,\qquad H_1:p>p_0.
\]

Một kiểm định có thể bác bỏ \(H_0\) khi:

\[
X\geq c,
\]

với c là ngưỡng nguyên được chọn theo mức ý nghĩa.

### 10.2. Xác suất sai lầm loại I

Dưới \(H_0\), xác suất bác bỏ nhầm:

\[
\boxed{
\alpha_{\text{thực}}
=P_{p_0}(X\geq c)
=\sum_{k=c}^{n}
\binom nk p_0^k(1-p_0)^{n-k}.
}
\]

Vì X rời rạc, giá trị mức ý nghĩa thực tế có thể nhỏ hơn mức danh nghĩa \(\alpha\). Ta chọn c sao cho:

\[
\alpha_{\text{thực}}\leq\alpha.
\]

### 10.3. Sai lầm loại II và power

Tại một tỷ lệ lỗi cụ thể \(p_1>p_0\):

\[
\boxed{
\beta(p_1)=P_{p_1}(X<c)
=\sum_{k=0}^{c-1}
\binom nk p_1^k(1-p_1)^{n-k}.
}
\]

Lực kiểm định:

\[
\boxed{
\operatorname{Power}(p_1)=P_{p_1}(X\geq c)=1-\beta(p_1).
}
\]

### 10.4. Mã tính xác suất chính xác

Ví dụ Python dưới đây tính xác suất đuôi nhị thức để đánh giá một ngưỡng c đã chọn:

~~~python
from math import comb

def binomial_tail(n, p, cutoff):
    return sum(
        comb(n, k) * p**k * (1 - p)**(n - k)
        for k in range(cutoff, n + 1)
    )

def test_operating_characteristics(n, p0, p1, cutoff):
    alpha_actual = binomial_tail(n, p0, cutoff)
    power_at_p1 = binomial_tail(n, p1, cutoff)
    beta_at_p1 = 1 - power_at_p1
    return alpha_actual, beta_at_p1, power_at_p1
~~~

Hàm này không tự chọn c. Khi thiết kế, ta có thể duyệt các giá trị c để tìm ngưỡng có \(\alpha_{\text{thực}}\leq\alpha\), rồi kiểm tra power tại các giá trị \(p_1\) quan trọng.

## 11. Độ lớn hiệu ứng và ý nghĩa thực tế

### 11.1. Ý nghĩa thống kê không đồng nghĩa ý nghĩa thực tế

Một khác biệt rất nhỏ có thể đạt ý nghĩa thống kê nếu cỡ mẫu đủ lớn. Ngược lại, một khác biệt đáng kể về mặt vận hành có thể không đạt ý nghĩa thống kê nếu cỡ mẫu quá nhỏ hoặc dữ liệu biến thiên lớn.

Vì vậy, cần phân biệt:

- **Ý nghĩa thống kê:** dữ liệu đủ không tương thích với \(H_0\) theo ngưỡng kiểm định.
- **Ý nghĩa thực tế:** độ lớn hiệu ứng có đủ quan trọng để thay đổi quyết định hay không.

### 11.2. Kích thước hiệu ứng

Kích thước hiệu ứng biểu diễn độ lớn khác biệt theo đơn vị gốc hoặc đơn vị chuẩn hóa. Với hai trung bình, một thước đo chuẩn hóa thường dùng là:

\[
d=\frac{\mu_1-\mu_0}{\sigma}.
\]

Độ lớn hiệu ứng giúp so sánh kết quả giữa các thang đo khác nhau và là đầu vào quan trọng cho phân tích power.

### 11.3. Khoảng tin cậy

Trong kiểm định hai phía tương ứng với khoảng tin cậy mức \(1-\alpha\), giá trị giả thuyết không nằm ngoài khoảng tin cậy thường tương đương với việc bác bỏ \(H_0\) ở mức \(\alpha\), dưới cùng mô hình và phương pháp.

Khoảng tin cậy bổ sung thông tin về độ lớn hiệu ứng và độ bất định. Nó thường hữu ích hơn một kết luận nhị phân có/không có ý nghĩa thống kê.

## 12. Nhiều kiểm định và sai lầm loại I

### 12.1. Vấn đề kiểm định nhiều lần

Nếu thực hiện nhiều kiểm định ở cùng mức \(\alpha\), xác suất có ít nhất một sai lầm loại I trong cả nhóm có thể lớn hơn \(\alpha\).

Ví dụ, nếu m kiểm định độc lập đều có \(H_0\) đúng và mỗi kiểm định có xác suất bác bỏ nhầm bằng \(\alpha\), xác suất có ít nhất một bác bỏ nhầm là:

\[
\boxed{
1-(1-\alpha)^m.
}
\]

Với m lớn, xác suất này có thể tăng đáng kể.

### 12.2. Sai lầm loại I toàn họ

Family-wise error rate (FWER) là xác suất có ít nhất một sai lầm loại I trong một họ kiểm định:

\[
\operatorname{FWER}
=P(\text{có ít nhất một }H_0\text{ đúng bị bác bỏ}).
\]

Nếu muốn kiểm soát FWER ở mức \(\alpha\), một cách đơn giản là hiệu chỉnh Bonferroni:

\[
\boxed{\alpha_{\text{mỗi kiểm định}}=\frac{\alpha}{m}.}
\]

Theo bất đẳng thức hợp, FWER không vượt quá \(\alpha\), kể cả khi các kiểm định phụ thuộc.

### 12.3. Tác động đến power

Hiệu chỉnh nhiều kiểm định làm ngưỡng cho từng kiểm định nghiêm ngặt hơn. Với cỡ mẫu cố định, power của từng kiểm định thường giảm.

Có thể cần:

- Tăng cỡ mẫu.
- Xác định trước một số giả thuyết chính.
- Dùng thủ tục hiệu chỉnh phù hợp như Holm.
- Phân biệt phân tích xác nhận và phân tích khám phá.

### 12.4. FWER và FDR

False discovery rate (FDR) là kỳ vọng tỷ lệ phát hiện sai trong số các giả thuyết bị bác bỏ. FDR khác FWER:

- FWER kiểm soát xác suất có ít nhất một phát hiện sai.
- FDR kiểm soát tỷ lệ phát hiện sai trung bình theo định nghĩa của thủ tục.

Các phương pháp kiểm soát FDR như Benjamini–Hochberg thường hữu ích trong phân tích nhiều đặc trưng, nhưng không thay thế trực tiếp FWER trong mọi bối cảnh.

## 13. Lập kế hoạch power trước khi thu thập dữ liệu

Một kế hoạch kiểm định có thể thực hiện theo quy trình:

1. **Xác định câu hỏi:** đại lượng nào cần so sánh hoặc ước lượng?
2. **Đặt \(H_0,H_1\):** nêu rõ kiểm định một phía hay hai phía.
3. **Chọn \(\alpha\):** cân nhắc hậu quả của sai lầm loại I.
4. **Chọn hiệu ứng mục tiêu:** xác định khác biệt nhỏ nhất có ý nghĩa thực tế.
5. **Ước lượng biến thiên:** dùng dữ liệu thí điểm, nghiên cứu trước hoặc hiểu biết miền.
6. **Chọn power mục tiêu:** thường cân nhắc các mức 80% hoặc 90%, tùy chi phí bỏ sót hiệu ứng.
7. **Tính cỡ mẫu:** dùng công thức phù hợp với mô hình hoặc phần mềm đã kiểm chứng.
8. **Điều chỉnh mất mẫu:** tăng số tuyển ban đầu nếu dự kiến có dữ liệu không hoàn chỉnh.
9. **Kiểm tra giả định:** phân phối, độc lập, phương sai, cách lấy mẫu và phương pháp kiểm định.
10. **Ghi trước kế hoạch:** lưu giả thuyết, tiêu chí loại dữ liệu, ngưỡng và phân tích chính trước khi xem kết quả.

Power analysis có thể được thực hiện trước thí nghiệm để quyết định cỡ mẫu, hoặc sau khi thiết kế để đánh giá khả năng phát hiện của một kiểm định đã xác định. Phân tích trước thường có giá trị thiết kế cao hơn vì cho phép điều chỉnh nghiên cứu.

## 14. Ví dụ: thử nghiệm A/B cho một tính năng

### 14.1. Câu hỏi

Một sản phẩm có tỷ lệ người dùng hoàn tất thao tác là \(p_0\). Nhóm phát triển muốn biết phiên bản B có cải thiện tỷ lệ này so với phiên bản A hay không.

Có thể đặt:

\[
H_0:p_B-p_A=0,
\qquad
H_1:p_B-p_A>0.
\]

### 14.2. Các loại sai lầm

- Loại I: kết luận phiên bản B cải thiện tỷ lệ hoàn tất trong khi thực tế không có cải thiện theo \(H_0\).
- Loại II: bỏ lỡ một cải thiện thực sự của phiên bản B.

Loại I có thể khiến nhóm triển khai một thay đổi không có ích hoặc gây hại. Loại II có thể khiến nhóm bỏ qua một cải tiến có giá trị.

### 14.3. Xác định hiệu ứng mục tiêu

Nhóm có thể xác định mức tăng tối thiểu cần phát hiện, ví dụ:

\[
\delta=p_B-p_A.
\]

Power phải được tính tại một \(\delta\) cụ thể. Nếu không chỉ rõ hiệu ứng mục tiêu, câu nói “power 80%” chưa đầy đủ.

### 14.4. Phân bổ mẫu

Số người dùng mỗi nhóm ảnh hưởng đến sai số chuẩn của chênh lệch tỷ lệ. Nếu phân bổ không cân bằng, tổng cỡ mẫu có thể cần lớn hơn để đạt cùng độ chính xác.

Ngoài ra, người dùng có thể tương tác nhiều lần hoặc bị ảnh hưởng bởi nhóm khác. Nếu các quan sát không độc lập, cần mô hình hóa cấu trúc cụm hoặc lặp thay vì dùng công thức hai tỷ lệ độc lập một cách máy móc.

### 14.5. Diễn giải kết quả

Nếu p-value lớn hơn \(\alpha\), ta không bác bỏ \(H_0\). Điều đó không chứng minh hai phiên bản tương đương. Muốn kết luận tương đương hoặc không kém hơn, cần thiết kế kiểm định tương đương/non-inferiority với biên được xác định trước.

## 15. Power quan sát sau khi phân tích

### 15.1. Cẩn trọng với post-hoc power

Sau khi có dữ liệu, đôi khi người phân tích tính “power quan sát” bằng cách thay hiệu ứng quan sát được vào công thức power. Cách làm này thường không bổ sung thông tin độc lập với p-value và ước lượng hiệu ứng đã quan sát.

Nếu kết quả không có ý nghĩa thống kê, việc tính power hậu nghiệm từ hiệu ứng quan sát thường tạo ra con số thấp nhưng không giải thích thêm vì sao nghiên cứu chưa phát hiện hiệu ứng.

### 15.2. Nên báo cáo gì?

Sau kiểm định, nên báo cáo:

- Ước lượng hiệu ứng.
- Khoảng tin cậy.
- Thống kê kiểm định và p-value.
- Cỡ mẫu và dữ liệu bị loại.
- Mức ý nghĩa và giả thuyết đã định trước.
- Phân tích độ nhạy hoặc power thiết kế nếu có ích cho diễn giải.

Nếu không phát hiện khác biệt, hãy xem khoảng tin cậy có loại trừ được những hiệu ứng đủ lớn về mặt thực tế hay không.

## 16. Những hiểu nhầm thường gặp

- **Xem \(\alpha\) là xác suất \(H_0\) đúng:** \(\alpha\) là xác suất bác bỏ nhầm dưới \(H_0\).
- **Xem \(\beta\) là một hằng số cho mọi \(H_1\):** \(\beta\) phụ thuộc giá trị tham số hoặc độ lớn hiệu ứng cụ thể.
- **Đồng nhất power với xác suất kết quả có ý nghĩa sau khi xem dữ liệu:** power là xác suất bác bỏ dưới một phương án thực tế được chỉ định.
- **Kết luận \(H_0\) đúng khi không bác bỏ:** dữ liệu có thể chưa đủ mạnh để phát hiện hiệu ứng.
- **Chọn \(\alpha\) sau khi xem p-value:** làm mất ý nghĩa kiểm soát sai lầm loại I đã định trước.
- **Chỉ tăng power bằng cách tăng \(\alpha\):** có thể tăng rủi ro loại I; tăng cỡ mẫu hoặc giảm biến thiên thường là hướng thiết kế tốt hơn.
- **Không chỉ rõ hiệu ứng mục tiêu:** power không có ý nghĩa đầy đủ nếu không nêu phương án thay thế.
- **Nhầm ý nghĩa thống kê với ý nghĩa thực tế:** hiệu ứng rất nhỏ vẫn có thể có p-value nhỏ khi cỡ mẫu lớn.
- **Dùng kiểm định một phía sau khi thấy hướng dữ liệu:** hướng kiểm định phải được xác định từ câu hỏi trước khi phân tích.
- **Bỏ qua kiểm định nhiều lần:** nhiều phép thử làm tăng nguy cơ phát hiện sai trong toàn bộ họ kiểm định.
- **Dùng công thức cỡ mẫu sai mô hình:** công thức chuẩn độc lập có thể không phù hợp với dữ liệu cụm, ghép cặp hoặc lặp lại.
- **Dựa vào post-hoc power để giải thích kết quả âm tính:** nên xem hiệu ứng và khoảng tin cậy, đồng thời đánh giá thiết kế và độ bất định.

## 17. Tự kiểm tra

1. Sai lầm loại I xảy ra trong tình huống nào?
2. Sai lầm loại II xảy ra trong tình huống nào?
3. Mức ý nghĩa \(\alpha\) kiểm soát đại lượng gì?
4. Vì sao \(\alpha=0.05\) không có nghĩa xác suất \(H_0\) đúng là 95%?
5. Lực kiểm định liên hệ với \(\beta\) như thế nào?
6. Vì sao \(\beta\) phải được xác định tại một phương án thay thế cụ thể?
7. Nêu bốn yếu tố có thể làm thay đổi power.
8. Vì sao tăng cỡ mẫu thường làm tăng power?
9. Khác nhau giữa kiểm định một phía và hai phía là gì?
10. Tại sao cần xác định hiệu ứng nhỏ nhất có ý nghĩa thực tế trước khi tính cỡ mẫu?
11. Nhiều kiểm định làm thay đổi FWER như thế nào?
12. Vì sao không bác bỏ \(H_0\) không chứng minh hai nhóm tương đương?

**Gợi ý trả lời:**

1. Bác bỏ \(H_0\) khi \(H_0\) thực sự đúng.
2. Không bác bỏ \(H_0\) khi một phương án thuộc \(H_1\) thực sự đúng.
3. Xác suất bác bỏ nhầm \(H_0\), hoặc giới hạn trên của xác suất đó với giả thuyết không tổng quát.
4. Vì \(\alpha\) là xác suất của quyết định bác bỏ dưới điều kiện \(H_0\) đúng, không phải xác suất hậu nghiệm của \(H_0\).
5. \(\operatorname{Power}=1-\beta\).
6. Vì hiệu ứng nhỏ và lớn có khả năng được phát hiện khác nhau.
7. Cỡ mẫu, hiệu ứng, độ biến thiên, mức ý nghĩa, hướng kiểm định và chất lượng thiết kế.
8. Cỡ mẫu lớn thường làm sai số chuẩn nhỏ hơn, giúp tách hiệu ứng khỏi nhiễu.
9. Một phía tập trung vùng bác bỏ theo một hướng; hai phía phân bổ vùng bác bỏ cho cả hai hướng.
10. Để thiết kế có khả năng phát hiện một khác biệt thực sự quan trọng, tránh chọn mục tiêu tùy tiện.
11. Xác suất có ít nhất một bác bỏ nhầm thường tăng theo số kiểm định; cần kiểm soát FWER hoặc FDR phù hợp.
12. Có thể thiếu power; kết luận tương đương cần biên tương đương và kiểm định được thiết kế riêng.

## 18. Kết nối với các chủ đề tiếp theo

Sai lầm loại I mô tả rủi ro bác bỏ nhầm giả thuyết không; sai lầm loại II mô tả rủi ro bỏ sót một phương án thực sự khác biệt. Lực kiểm định bằng \(1-\beta\), đo khả năng phát hiện một hiệu ứng cụ thể. Các đại lượng này phụ thuộc vào quy tắc kiểm định, mức ý nghĩa, cỡ mẫu, độ lớn hiệu ứng và biến thiên của dữ liệu.

Một thiết kế tốt xác định trước giả thuyết, mức ý nghĩa, hiệu ứng mục tiêu và power mong muốn. Khi diễn giải kết quả, cần xem cả ước lượng hiệu ứng và khoảng tin cậy, phân biệt ý nghĩa thống kê với ý nghĩa thực tế, đồng thời kiểm soát rủi ro khi thực hiện nhiều kiểm định. Những nguyên tắc này tạo nền tảng cho thiết kế thí nghiệm, so sánh mô hình và suy luận thống kê đáng tin cậy.
